from pathlib import Path

import httpx
import pytest
from pydantic import TypeAdapter

from app.api.schemas import AnalyzeRequest, Segment, TranscribeResult
from app.core.fake import FakeProvider
from eval.capture_local import Recording, channels, measure, write_observations
from eval.run_eval import GoldCase, check_thresholds, fixture_observation, require_reviewed, score

DATASET = Path(__file__).resolve().parents[1] / "eval" / "datasets" / "gold_cpu_fiktif.json"


def test_eval_gate_fails_on_missing_item_and_link() -> None:
    cases = TypeAdapter(list[GoldCase]).validate_json(DATASET.read_bytes())
    observation = fixture_observation()
    expected = score(cases, [observation])
    assert expected["item_recall"] == 1.0
    assert expected["codes_top_1"] == 1.0
    assert expected["confidence_ece"] is None

    observation.result.items.clear()
    regression = score(cases, [observation])
    assert regression["soap_unsupported_auto"] == 1.0
    assert regression["codes_top_1"] == 0.0
    assert regression["omission_rate"] == 1.0
    with pytest.raises(ValueError, match=r"item_recall=.*melewati ambang"):
        check_thresholds(regression, {"item_recall": {"min": 1.0}})


def test_eval_reviewed_mode_requires_role_play_dataset() -> None:
    cases = TypeAdapter(list[GoldCase]).validate_json(DATASET.read_bytes())
    with pytest.raises(ValueError, match="30 role-play"):
        require_reviewed(cases)
    with pytest.raises(ValueError, match="belum ditetapkan"):
        check_thresholds({}, {})


def test_capture_two_channels_merges_in_time_order(tmp_path: Path) -> None:
    (tmp_path / "dokter.wav").write_bytes(b"dokter-fiktif")
    (tmp_path / "pasien.wav").write_bytes(b"pasien-fiktif")
    case = Recording(id="FIKTIF-KANAL", source="fiktif", dokter="dokter.wav", pasien="pasien.wav")

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/transcribe"):
            doctor = b"dokter-fiktif" in request.read()
            start = 800 if doctor else 0
            result = TranscribeResult(
                model="fixture",
                language="id",
                segments=[
                    Segment(
                        idx=0,
                        start_ms=start,
                        end_ms=start + 700,
                        text="Dokter" if doctor else "Pasien",
                    ),
                ],
            )
            return httpx.Response(200, content=result.model_dump_json())
        parsed = AnalyzeRequest.model_validate_json(request.read())
        assert [(segment.idx, segment.speaker) for segment in parsed.segments] == [
            (0, "pasien"),
            (1, "dokter"),
        ]
        return httpx.Response(200, content=FakeProvider().analyze(parsed).model_dump_json())

    with httpx.Client(
        base_url="http://127.0.0.1/ai/v1", transport=httpx.MockTransport(respond)
    ) as client:
        observation = measure(client, case, tmp_path, False)
    assert observation.transcript == "Pasien Dokter" and observation.stt_models == ["fixture"]
    assert observation.peak_vram_mib is None
    target = tmp_path / "observations.json"
    write_observations(target, [observation])
    assert "FIKTIF-KANAL" in target.read_text(encoding="utf-8")
    nested = tmp_path / "input"
    nested.mkdir()
    with pytest.raises(ValueError, match="berada di luar direktori"):
        channels(Recording(id="FIKTIF-PATH", source="fiktif", mixed="../pasien.wav"), nested)
