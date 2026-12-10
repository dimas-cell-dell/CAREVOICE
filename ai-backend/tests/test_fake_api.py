import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from starlette.testclient import WebSocketDenialResponse

from app.api.schemas import AnalyzeResult, TranscribeResult
from app.config import Settings
from app.main import create_app

PREFIX = "/ai/v1"
KEY = "kunci-layanan-fixture-2026"
AUTH = {"X-AI-Service-Key": KEY}


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(ai_service_key=SecretStr(KEY), ai_provider="fake")))


@pytest.mark.parametrize("headers", [{}, {"X-AI-Service-Key": "salah"}])
def test_auth_is_required(client: TestClient, headers: dict[str, str]) -> None:
    assert client.get(f"{PREFIX}/health", headers=headers).status_code == 401
    response = client.post(f"{PREFIX}/analyze", headers=headers, content=b"{")
    assert response.status_code == 401
    with (
        pytest.raises(WebSocketDenialResponse) as denial,
        client.websocket_connect(f"{PREFIX}/stream", headers=headers),
    ):
        pytest.fail("WebSocket tanpa kunci yang valid diterima")
    assert denial.value.status_code == 401


def test_model_lifecycle(client: TestClient) -> None:
    def status() -> str:
        response = client.get(f"{PREFIX}/health", headers=AUTH)
        assert response.status_code == 200
        data = response.json()
        assert data["reachable"] is True
        assert all(table["count"] == 1 for table in data["terminology"])
        assert data["llm"]["status"] == data["stt"]["status"]
        return str(data["stt"]["status"])

    assert status() == "unloaded"
    for _ in range(2):
        assert client.post(f"{PREFIX}/warmup", headers=AUTH).status_code == 204
    assert status() == "loaded"
    for _ in range(2):
        assert client.post(f"{PREFIX}/unload", headers=AUTH).status_code == 204
    assert status() == "unloaded"


def test_service_rate_limit() -> None:
    settings = Settings(ai_service_key=SecretStr(KEY), ai_provider="fake", ai_rate_per_minute=1)
    with TestClient(create_app(settings)) as client:
        assert client.get(f"{PREFIX}/health").status_code == 401
        assert client.get(f"{PREFIX}/health", headers=AUTH).status_code == 200
        assert client.get(f"{PREFIX}/health", headers=AUTH).status_code == 429


@pytest.mark.parametrize("mode", ["", "1", "p", "r"])
def test_fake_pipeline(client: TestClient, mode: str) -> None:
    response = client.post(
        f"{PREFIX}/transcribe",
        headers=AUTH,
        data={"mode": mode},
        files={"file": ("mixed.wav", b"contoh fiktif", "audio/wav")},
    )
    assert response.status_code == 200
    transcript = TranscribeResult.model_validate(response.json())
    segments = [
        segment.model_dump() | {"speaker": "tidak_diketahui"} for segment in transcript.segments
    ]
    response = client.post(f"{PREFIX}/analyze", headers=AUTH, json={"segments": segments})
    assert response.status_code == 200
    analysis = AnalyzeResult.model_validate(response.json())
    assert analysis.manual is False
    assert analysis.items[0].evidence == transcript.segments[0].text
    assert analysis.items[0].segment_idxs == [transcript.segments[0].idx]
    assert analysis.missed[0].segment_idx == transcript.segments[1].idx
    assert [sentence.section for sentence in analysis.soap] == list("SOAP")
    assert analysis.soap[1].evidence_item_indexes == [0]
    code = analysis.codes[0].suggested_code
    assert code.startswith("FAKE-")
    assert client.get(f"{PREFIX}/terminology/LOINC/codes/{code}", headers=AUTH).status_code == 200
    response = client.get(f"{PREFIX}/terminology/LOINC/search?q=fiktif", headers=AUTH)
    assert [row["code"] for row in response.json()] == [code]
    assert client.get(f"{PREFIX}/terminology/LOINC/codes/absen", headers=AUTH).status_code == 404


def test_errors_keep_input_out_of_response(client: TestClient) -> None:
    sensitive = "teks uji fiktif jangan tampil"
    response = client.post(f"{PREFIX}/analyze", headers=AUTH, json={"segments": sensitive})
    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_request"}
    assert sensitive not in response.text
    response = client.post(
        f"{PREFIX}/transcribe",
        headers=AUTH | {"Content-Length": str(300 << 20)},
    )
    assert response.status_code == 413


def test_websocket_preview(client: TestClient) -> None:
    with client.websocket_connect(f"{PREFIX}/stream", headers=AUTH) as stream:
        assert stream.receive_json() == {"t": "ready"}
        assert stream.receive_json() == {"t": "status", "state": "ready"}
        stream.send_json({"t": "start", "ch": 0, "id": 1})
        for _ in range(3):
            stream.send_bytes(b"\0" + b"\0\1" * 1600)
        partial = stream.receive_json()
        assert partial["t"] == "partial"
        assert (partial["ch"], partial["id"]) == (0, 1)
        stream.send_json({"t": "end", "ch": 0, "id": 1})
        assert stream.receive_json() == {"t": "final", "ch": 0, "id": 1, "text": partial["tail"]}
        stream.send_json({"t": "start", "ch": 1, "id": 2})
        stream.send_json({"t": "end", "ch": 1, "id": 2})
        assert stream.receive_json() == {"t": "drop", "ch": 1, "id": 2}
        stream.send_json({"t": "bye"})
