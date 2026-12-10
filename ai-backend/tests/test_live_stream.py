from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from starlette.websockets import WebSocketDisconnect

from app.api.schemas import Mode, Segment, TranscribeResult
from app.api.stream import Utterance
from app.config import Settings
from app.core.stt import STTEngine, STTError
from app.main import create_app

KEY = "fixture-pratinjau-fiktif-2026"
HEADERS = {"X-AI-Service-Key": KEY}


def test_agreement_preserves_committed_prefix() -> None:
    turn = Utterance(3)
    assert turn.partial("Pasien masih sakit") == ("", "Pasien masih sakit")
    assert turn.partial("pasien masih demam") == ("pasien masih", "demam")
    assert turn.partial("Nyeri berulang malam") is None
    assert turn.final("Nyeri berulang malam") == "pasien masih demam"
    assert turn.final("Pasien masih batuk") == "pasien masih batuk"


def test_local_stream_pcm_to_partial_and_final(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[int, Mode]] = []

    def transcribe(_engine: STTEngine, pcm: bytes, mode: Mode) -> TranscribeResult:
        calls.append((len(pcm), mode))
        text = "Uji fiktif" if len(pcm) < 30_000 else "Uji fiktif selesai"
        return TranscribeResult(
            model="fixture",
            language="id",
            segments=[
                Segment(idx=0, start_ms=0, end_ms=100, text=text),
            ],
        )

    monkeypatch.setattr(STTEngine, "transcribe_pcm", transcribe)
    app = create_app(
        Settings(ai_service_key=SecretStr(KEY), ai_provider="local", stt_model_path=tmp_path)
    )
    with TestClient(app).websocket_connect("/ai/v1/stream", headers=HEADERS) as stream:
        assert stream.receive_json() == {"t": "ready"}
        assert stream.receive_json() == {"t": "status", "state": "loading"}
        stream.send_bytes(b"\0\1")
        assert stream.receive_json() == {"t": "error", "code": "invalid_frame"}
        stream.send_json({"t": "start", "ch": 0, "id": 3})
        stream.send_json({"t": "start", "ch": 1, "id": 4})
        stream.send_json({"t": "end", "ch": 1, "id": 4})
        assert stream.receive_json() == {"t": "drop", "ch": 1, "id": 4}
        frame = b"\0" + b"\0\1" * 1600
        for _ in range(6):
            stream.send_bytes(frame)
        assert stream.receive_json() == {"t": "status", "state": "ready"}
        assert stream.receive_json() == {
            "t": "partial",
            "ch": 0,
            "id": 3,
            "stable": "",
            "tail": "Uji fiktif",
        }
        for _ in range(8):
            stream.send_bytes(frame)
        assert stream.receive_json() == {
            "t": "partial",
            "ch": 0,
            "id": 3,
            "stable": "Uji fiktif",
            "tail": "selesai",
        }
        stream.send_json({"t": "end", "ch": 0, "id": 9})
        stream.send_json({"t": "end", "ch": 0, "id": 3})
        assert stream.receive_json() == {
            "t": "final",
            "ch": 0,
            "id": 3,
            "text": "Uji fiktif selesai",
        }
        stream.send_json({"t": "bye"})
    assert calls == [(19200, "p"), (44800, "p"), (44800, "1")]


def test_local_stream_model_failure_closes_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_engine: STTEngine, _pcm: bytes, _mode: Mode) -> TranscribeResult:
        raise STTError("fixture-model-unavailable", 503)

    monkeypatch.setattr(STTEngine, "transcribe_pcm", fail)
    app = create_app(
        Settings(ai_service_key=SecretStr(KEY), ai_provider="local", stt_model_path=tmp_path)
    )
    with TestClient(app).websocket_connect("/ai/v1/stream", headers=HEADERS) as stream:
        assert stream.receive_json() == {"t": "ready"}
        assert stream.receive_json()["state"] == "loading"
        stream.send_json({"t": "start", "ch": 0, "id": 3})
        stream.send_bytes(b"\0\0\1")
        stream.send_json({"t": "end", "ch": 0, "id": 3})
        assert stream.receive_json() == {"t": "error", "code": "stt_unavailable"}
        with pytest.raises(WebSocketDisconnect) as disconnected:
            stream.receive_json()
        assert disconnected.value.code == 4503
