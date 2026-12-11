import re
from pathlib import Path
from typing import get_args

import pytest

from app.api import schemas

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "BE-MEDVOICE"
FRONTEND = ROOT / "FE-MEDVOICE"


@pytest.mark.parametrize(
    ("go_name", "model"),
    [
        ("Segment", schemas.Segment),
        ("Segment", schemas.AnalyzeSegment),
        ("TranscribeResult", schemas.TranscribeResult),
        ("AnalyzeRequest", schemas.AnalyzeRequest),
        ("Item", schemas.Item),
        ("Missed", schemas.Missed),
        ("Candidate", schemas.Candidate),
        ("CodeSuggestion", schemas.CodeSuggestion),
        ("SOAPSentence", schemas.SOAPSentence),
        ("AnalyzeResult", schemas.AnalyzeResult),
        ("CodeRef", schemas.CodeRef),
        ("Status", schemas.Status),
    ],
)
def test_go_json_fields(go_name: str, model: type[schemas.Contract]) -> None:
    source = (BACKEND / "internal/pkg/aiclient/aiclient.go").read_text(encoding="utf-8")
    definition = re.search(rf"^type {go_name} struct \{{(.*?)^}}", source, re.M | re.S)
    assert definition, f"Struct Go {go_name} tidak ditemukan"
    body = definition[1]
    if go_name == "Status":
        terminologies = re.search(r"Terminology \[\]struct \{(.*?)\}", body, re.S)
        assert terminologies
        assert set(re.findall(r'`json:"([^",]+)', terminologies[1])) == set(
            schemas.TerminologyStatus.model_json_schema()["properties"]
        )
        body = body.replace(terminologies[1], "")
    assert set(re.findall(r'`json:"([^",]+)', body)) == set(model.model_json_schema()["properties"])


@pytest.mark.parametrize(
    ("constraint", "enum", "go_only"),
    [
        ("transcript_segment_speaker_check", schemas.Speaker, set()),
        ("extraction_item_status_check", schemas.ItemStatus, set()),
        ("extraction_item_verdict_check", schemas.Verdict, set()),
        ("code_suggestion_system_check", schemas.CodeSystem, {"KPTL"}),
        ("code_suggestion_state_check", schemas.CodeState, {"dipilih_dokter"}),
        ("soap_sentence_section_check", schemas.Section, set()),
    ],
)
def test_database_enum(constraint: str, enum: object, go_only: set[str]) -> None:
    sql = (BACKEND / "migrations/000003_create_consult.up.sql").read_text(encoding="utf-8")
    check = re.search(rf"\b{constraint}\s+CHECK\s*\([^\n]+?\bIN\s*\(([^)]+)\)", sql)
    assert check, f"CHECK SQL {constraint} tidak ditemukan"
    assert set(get_args(enum)) | go_only == set(re.findall(r"'([^']+)'", check[1]))


def test_frontend_enums() -> None:
    fields = (FRONTEND / "src/fields.js").read_text(encoding="utf-8")
    assert set(get_args(schemas.ClinicalField)) == set(re.findall(r"^\s+(\w+): \{", fields, re.M))
    codes = (FRONTEND / "src/components/CodesPanel.vue").read_text(encoding="utf-8")
    reasons = re.search(r"const REASON = \{(.*?)\};", codes, re.S)
    assert reasons
    assert set(get_args(schemas.CodeReason)) - {""} == set(re.findall(r"\b(\w+):", reasons[1]))
    migration = (BACKEND / "migrations/000003_create_consult.up.sql").read_text(encoding="utf-8")
    table = re.search(r"CREATE TABLE consult\.missed_item \((.*?)^\);", migration, re.M | re.S)
    assert table
    kinds = re.search(r"^\s*kind\s+text\s+NOT NULL,\s*-- ([^\n]+)", table[1], re.M)
    assert kinds
    assert set(get_args(schemas.MissedKind)) == {value.strip() for value in kinds[1].split("|")}


def test_summary_status_matches_migration_and_vue() -> None:
    sql = (BACKEND / "migrations/000010_consult_summary.up.sql").read_text(encoding="utf-8")
    check = re.search(r"transcript_summary_status_check\s+CHECK\s*\([^\n]+?\bIN\s*\(([^)]+)\)", sql)
    assert check, "CHECK SQL transcript_summary_status_check tidak ditemukan"
    statuses = set(get_args(schemas.SummaryStatus))
    assert statuses == set(re.findall(r"'([^']+)'", check[1]))
    domain = (BACKEND / "internal/features/consult/consult.domain.go").read_text(encoding="utf-8")
    assert statuses == set(re.findall(r'^\s+Summary\w+\s+= "([^"]+)"', domain, re.M))
    vue = (FRONTEND / "src/components/TranscriptSummary.vue").read_text(encoding="utf-8")
    states = re.search(r"const STATE = \{(.*?)\};", vue, re.S)
    assert states
    assert statuses == set(re.findall(r"\b(\w+):", states[1]))
