import re
import subprocess
import tempfile
import wave
from collections.abc import Callable, Iterable
from hashlib import file_digest
from importlib import import_module
from io import BytesIO
from pathlib import Path
from threading import Lock
from typing import Any, BinaryIO, Protocol, cast

from app.api.schemas import Mode, ModelState, ModelStatus, Segment, TranscribeResult
from app.config import Settings
from app.core import lexicon
from app.core.numbers import normalize_spoken

SAMPLE_RATE = 16000
MAX_SECONDS = 3600
BEAM_SIZES: dict[Mode, int] = {"": 5, "1": 1, "p": 1, "r": 3}
MEDICAL_TERMS = ", ".join(lexicon.WHISPER_TERMS)[:600]


SPLIT_SECONDS = 8.0


def sentences(segment: "WhisperSegment") -> list[tuple[float, float, str]]:
    # Segmen panjang dipecah di akhir kalimat. Pada audio dua kanal, segmen yang menelan
    # beberapa giliran merusak urutan tanya-jawab setelah kedua kanal diurutkan menurut
    # waktu mulai. Waktu tiap kalimat diperkirakan menurut posisi karakter; stempel waktu
    # kata tidak dipakai karena mengubah decoding Whisper (kalimat hilang atau berulang).
    text = segment.text.strip()
    parts = [part for part in re.split(r"(?<=[.!?])\s+", text) if part]
    if segment.end - segment.start < SPLIT_SECONDS or len(parts) < 2:
        return [(segment.start, segment.end, segment.text)]
    span = segment.end - segment.start
    pieces: list[tuple[float, float, str]] = []
    offset = 0
    for part in parts:
        begin = segment.start + span * offset / len(text)
        offset += len(part) + 1
        pieces.append((begin, segment.start + span * min(1.0, offset / len(text)), part))
    return pieces


class STTError(Exception):
    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class WhisperSegment(Protocol):
    @property
    def start(self) -> float: ...

    @property
    def end(self) -> float: ...

    @property
    def text(self) -> str: ...


class WhisperModel(Protocol):
    def transcribe(
        self,
        audio: str | BinaryIO,
        *,
        language: str,
        beam_size: int,
        vad_filter: bool,
        initial_prompt: str,
        hotwords: str,
        condition_on_previous_text: bool,
    ) -> tuple[Iterable[WhisperSegment], object]: ...


def load_model(path: Path, settings: Settings) -> WhisperModel:
    for name in ("model.bin", "config.json", "tokenizer.json"):
        if not (path / name).is_file():
            raise FileNotFoundError(name)
    factory = import_module("faster_whisper").WhisperModel
    return cast(
        WhisperModel,
        factory(
            str(path),
            device=settings.stt_device,
            compute_type=settings.stt_compute_type,
            local_files_only=True,
            num_workers=1,
        ),
    )


def decode_pcm(source: Path, target: Path, ffmpeg: str, timeout: int) -> int:
    command = [
        ffmpeg,
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "matroska,webm,ogg,wav,mp3,mov,mp4,m4a,flac,aac",
        "-i",
        str(source),
        "-map",
        "0:a:0",
        "-t",
        str(MAX_SECONDS + 0.1),
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-c:a",
        "pcm_s16le",
        "-f",
        "wav",
        "-y",
        str(target),
    ]
    try:
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise STTError("audio_decode_timeout", 504) from None
    except OSError:
        raise STTError("audio_decoder_unavailable", 503) from None
    if result.returncode != 0:
        raise STTError("invalid_audio", 422)
    try:
        with wave.open(str(target), "rb") as decoded:
            frames = decoded.getnframes()
    except (OSError, wave.Error, EOFError):
        raise STTError("invalid_audio", 422) from None
    if frames > SAMPLE_RATE * MAX_SECONDS:
        raise STTError("audio_too_long", 413)
    if frames == 0:
        raise STTError("empty_audio", 422)
    return frames * 1000 // SAMPLE_RATE


class STTEngine:
    def __init__(
        self, settings: Settings, factory: Callable[[Path, Settings], WhisperModel] = load_model
    ) -> None:
        self.settings = settings
        self.factory = factory
        self.lock = Lock()
        self.model: WhisperModel | None = None
        self.state: ModelState = "unloaded"
        self.digest = "unresolved"
        self.weights_stat: tuple[Path, int, int] | None = None

    def health(self) -> ModelStatus:
        return ModelStatus(
            model=self.settings.stt_model,
            version=self.digest[:12],
            digest=self.digest,
            device=self.settings.stt_device,
            status=self.state,
        )

    def _load(self) -> WhisperModel:
        if self.model is not None:
            return self.model
        self.state = "loading"
        try:
            path = self.settings.stt_model_path
            if path is None:
                raise FileNotFoundError
            weight_path = path / "model.bin"
            info = weight_path.stat()
            current = (weight_path, info.st_size, info.st_mtime_ns)
            if self.weights_stat != current:
                with weight_path.open("rb") as weights:
                    self.digest = file_digest(weights, "sha256").hexdigest()
                self.weights_stat = current
            model = self.factory(path, self.settings)
        except Exception:
            self.state = "error"
            raise STTError("stt_model_unavailable", 503) from None
        self.model = model
        self.state = "loaded"
        return model

    def warmup(self) -> None:
        with self.lock:
            try:
                self._load()
            except STTError:
                pass

    def unload(self) -> None:
        with self.lock:
            self.model = None
            self.state = "unloaded"

    def transcribe(self, audio: bytes, mode: Mode) -> TranscribeResult:
        with self.lock, tempfile.TemporaryDirectory(dir=self.settings.stt_scratch) as directory:
            source = Path(directory) / "source"
            pcm = Path(directory) / "pcm.wav"
            source.write_bytes(audio)
            duration = decode_pcm(source, pcm, self.settings.stt_ffmpeg, 180 if mode == "" else 15)
            return self._recognize(str(pcm), mode, duration)

    def transcribe_pcm(self, audio: bytes, mode: Mode) -> TranscribeResult:
        if not audio or len(audio) % 2:
            raise STTError("invalid_pcm", 422)
        with self.lock, BytesIO() as container:
            with wave.open(container, "wb") as writer:
                writer.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                writer.writeframes(audio)
            container.seek(0)
            return self._recognize(container, mode, len(audio) * 1000 // (2 * SAMPLE_RATE))

    def _recognize(self, audio: str | BinaryIO, mode: Mode, duration: int) -> TranscribeResult:
        model = self._load()
        split = mode == "" and self.settings.stt_split_sentences
        options: dict[str, Any] = {
            "language": "id",
            "beam_size": BEAM_SIZES[mode],
            "vad_filter": True,
            "initial_prompt": MEDICAL_TERMS,
            "hotwords": MEDICAL_TERMS,
            "condition_on_previous_text": mode == "" and self.settings.stt_condition_previous,
        }
        try:
            recognized, _ = model.transcribe(audio, **options)
            segments: list[Segment] = []
            last_start = last_end = 0
            for segment in recognized:
                for piece_start, piece_end, piece in (
                    sentences(segment) if split else [(segment.start, segment.end, segment.text)]
                ):
                    text = piece.strip()
                    if mode == "":
                        # Hanya transkrip final; pratinjau tetap mentah agar awalan stabil.
                        text = normalize_spoken(text)
                    if not text or (
                        segments and mode == "" and segments[-1].text.casefold() == text.casefold()
                    ):
                        # Whisper kadang mengulang kalimat yang sama berturut-turut.
                        continue
                    start = max(last_start, min(duration, round(piece_start * 1000)))
                    end = max(last_end, start, min(duration, round(piece_end * 1000)))
                    segments.append(
                        Segment(idx=len(segments), start_ms=start, end_ms=end, text=text)
                    )
                    last_start, last_end = start, end
        except Exception:
            self.model = None
            self.state = "error"
            raise STTError("stt_inference_failed", 503) from None
        return TranscribeResult(
            model=f"{self.settings.stt_model}@{self.digest[:12]}",
            language="id",
            segments=segments,
        )
