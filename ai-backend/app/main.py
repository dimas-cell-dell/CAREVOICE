import asyncio
import sqlite3
from contextlib import suppress
from functools import partial
from hashlib import sha256
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette import status
from starlette.websockets import WebSocket

from app.api.boundary import MAX_AUDIO_BYTES, AIBoundary
from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResult,
    CodeRef,
    CodeSystem,
    Mode,
    ModelStatus,
    Status,
    TranscribeResult,
)
from app.api.stream import fake_stream, local_stream
from app.config import Settings
from app.core.analyze import analyze as analyze_local
from app.core.codes import CodeMappingTimeout, fixture_ranker, map_codes, select_with_ollama
from app.core.fake import FIXTURES, FakeProvider
from app.core.llm import LLMError, OllamaClient
from app.core.stt import STTEngine, STTError
from app.core.terminology import FIXTURE_EMBEDDING, FixtureEmbedder, Terminology, VerifiedEmbedder

MANUAL_PROMPT_VERSION = sha256(b"manual-until-local-analysis").hexdigest()


async def invalid_request(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "invalid_request"}, status_code=422)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()  # type: ignore[call-arg]
    provider = FakeProvider()
    stt = STTEngine(settings) if settings.ai_provider == "local" else None
    llm = (
        OllamaClient(settings.ollama_url, settings.ollama_model)
        if (stt is not None and settings.analysis_provider == "ollama")
        else None
    )
    terminology = None
    fixture_terms = False
    if stt is not None and settings.terminology_database is not None:
        with suppress(sqlite3.Error):
            file = settings.terminology_database
            probe = Terminology(file, FixtureEmbedder())
            embedding_version = probe.embedding_model()
            fixture_terms = embedding_version == FIXTURE_EMBEDDING
            terminology = (
                probe
                if fixture_terms
                else Terminology(
                    file,
                    VerifiedEmbedder(
                        OllamaClient(settings.ollama_url, settings.terminology_embedding_model),
                        embedding_version,
                    ),
                )
            )
    transcribe_slot = asyncio.Semaphore()
    transcribe_work: set[asyncio.Task[TranscribeResult]] = set()

    def release_transcription(task: asyncio.Task[TranscribeResult]) -> None:
        transcribe_work.discard(task)
        if not task.cancelled():
            task.exception()
        transcribe_slot.release()

    async def recognize_live(audio: bytes, mode: Mode) -> str:
        assert stt is not None
        try:
            async with asyncio.timeout(5):
                await transcribe_slot.acquire()
        except TimeoutError:
            raise STTError("stt_busy", 503) from None
        task = asyncio.create_task(asyncio.to_thread(stt.transcribe_pcm, audio, mode))
        transcribe_work.add(task)
        task.add_done_callback(release_transcription)
        try:
            async with asyncio.timeout(22):
                result = await asyncio.shield(task)
        except TimeoutError:
            raise STTError("stt_live_timeout", 504) from None
        return " ".join(segment.text for segment in result.segments)

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        AIBoundary,
        service_key=settings.ai_service_key.get_secret_value(),
        rate_per_minute=settings.ai_rate_per_minute,
    )
    app.add_exception_handler(RequestValidationError, invalid_request)
    router = APIRouter(prefix="/ai/v1")

    @router.get("/health")
    async def health() -> Status:
        if stt is not None:
            tables = []
            if terminology is not None:
                with suppress(sqlite3.Error):
                    tables = await asyncio.to_thread(terminology.status)
            return Status(
                reachable=True,
                stt=stt.health(),
                llm=ModelStatus(
                    model=llm.model if llm is not None else "manual",
                    version=llm.digest[:12] if llm is not None else "fase-2",
                    digest=llm.digest if llm is not None else MANUAL_PROMPT_VERSION,
                    device="cpu",
                    status=llm.state if llm is not None else "unloaded",
                ),
                terminology=tables,
            )
        return provider.health()

    @router.post("/warmup", status_code=status.HTTP_204_NO_CONTENT)
    async def warmup(tasks: BackgroundTasks) -> None:
        if stt is None:
            provider.loaded = True
        else:

            async def load_model() -> None:
                async with transcribe_slot:
                    if llm is not None:
                        # Qwen dan Whisper bergantian di VRAM 8 GB; prime LLM lebih dulu
                        # lalu muat Whisper untuk transkripsi berikutnya.
                        await asyncio.to_thread(stt.unload)
                        with suppress(LLMError):
                            await asyncio.to_thread(llm.prime)
                    await asyncio.to_thread(stt.warmup)

            tasks.add_task(load_model)

    @router.post("/unload", status_code=status.HTTP_204_NO_CONTENT)
    async def unload(tasks: BackgroundTasks) -> None:
        if stt is None:
            provider.loaded = False
        else:

            async def release_models() -> None:
                async with transcribe_slot:
                    await asyncio.to_thread(stt.unload)
                    if llm is not None:
                        with suppress(LLMError):
                            await asyncio.to_thread(llm.unload)

            tasks.add_task(release_models)

    @router.post("/transcribe", response_model_exclude_none=True)
    async def transcribe(
        file: Annotated[UploadFile, File()], mode: Annotated[Mode, Form()] = ""
    ) -> TranscribeResult:
        try:
            if not file.size:
                raise HTTPException(422, "empty_audio")
            if file.size > MAX_AUDIO_BYTES:
                raise HTTPException(413, "audio_too_large")
            if stt is None:
                return provider.transcribe()
            try:
                async with asyncio.timeout(1100 if mode == "" else 50):
                    await transcribe_slot.acquire()
                    try:
                        audio = await file.read()
                        work = asyncio.create_task(asyncio.to_thread(stt.transcribe, audio, mode))
                    except BaseException:
                        transcribe_slot.release()
                        raise
                    transcribe_work.add(work)
                    work.add_done_callback(release_transcription)
                    return await asyncio.shield(work)
            except TimeoutError:
                raise HTTPException(504, "stt_timeout") from None
            except STTError as error:
                raise HTTPException(error.status_code, error.code) from None
        finally:
            await file.close()

    @router.post("/analyze")
    async def analyze(request: AnalyzeRequest) -> AnalyzeResult:
        if llm is not None and stt is not None:
            async with transcribe_slot:
                await asyncio.to_thread(stt.unload)
                result = await asyncio.to_thread(
                    partial(
                        analyze_local,
                        budget_seconds=settings.analysis_budget_seconds,
                        prompt_name=settings.extract_prompt,
                        parallel=settings.analysis_parallel,
                        with_summary=settings.analysis_summary,
                    ),
                    request,
                    llm,
                    settings.ollama_model,
                )
                if terminology is not None and not result.manual:
                    ranker = fixture_ranker if fixture_terms else partial(select_with_ollama, llm)
                    try:
                        result.codes = await asyncio.to_thread(
                            map_codes, terminology, result.items, ranker
                        )
                        result.codes_error = ""
                    except (sqlite3.Error, LLMError, ValidationError, CodeMappingTimeout):
                        result.codes_error = "terminology_mapping_failed"
                    finally:
                        if not fixture_terms and llm.state != "unloaded":
                            with suppress(LLMError):
                                await asyncio.to_thread(llm.unload)
                return result
        if stt is not None:
            return AnalyzeResult(
                model="manual",
                prompt_version=MANUAL_PROMPT_VERSION,
                attempts=0,
                manual=True,
                dropped=0,
                low_quality=False,
                items=[],
                missed=[],
                codes=[],
                codes_error="",
                soap=[],
            )
        return provider.analyze(request)

    @router.get("/terminology/{system}/search")
    async def search(
        system: CodeSystem,
        q: Annotated[str, Query(min_length=2, max_length=256)],
        limit: Annotated[int, Query(ge=1, le=25)] = 10,
    ) -> list[CodeRef]:
        needle = q.strip().casefold()
        if len(needle) < 2:
            raise HTTPException(422, "invalid_query")
        if stt is not None:
            if terminology is None:
                raise HTTPException(503, "terminology_not_loaded")
            try:
                async with transcribe_slot:
                    if not fixture_terms:
                        await asyncio.to_thread(stt.unload)
                    matches = await asyncio.to_thread(terminology.search, system, q, limit)
                return [CodeRef(code=match.code, display=match.display) for match in matches]
            except (sqlite3.Error, LLMError):
                raise HTTPException(503, "terminology_search_failed") from None
        entry = FIXTURES[system]
        return (
            [entry] if needle in entry.display.casefold() or needle in entry.code.casefold() else []
        )

    @router.get("/terminology/{system}/codes/{code}")
    async def lookup(system: CodeSystem, code: str) -> CodeRef:
        if stt is not None:
            if terminology is None:
                raise HTTPException(503, "terminology_not_loaded")
            try:
                indexed = await asyncio.to_thread(terminology.lookup, system, code)
            except sqlite3.Error:
                raise HTTPException(503, "terminology_lookup_failed") from None
            if indexed is None:
                raise HTTPException(404, "not_found")
            return indexed
        entry = FIXTURES[system]
        if code != entry.code:
            raise HTTPException(404, "not_found")
        return entry

    @router.websocket("/stream")
    async def stream(socket: WebSocket) -> None:
        if stt is not None:
            await local_stream(socket, recognize_live)
            return
        await fake_stream(socket, provider)

    app.include_router(router)
    return app
