from hashlib import sha256

from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResult,
    Candidate,
    CodeRef,
    CodeSuggestion,
    CodeSystem,
    Item,
    Missed,
    ModelStatus,
    Section,
    Segment,
    SOAPSentence,
    Status,
    TerminologyStatus,
    TranscribeResult,
)

MODEL = "medvoice-fake"
VERSION = "fixture-v1"
LIVE_TEXT = "Percakapan simulasi fiktif."
OBSERVATION = "Pemeriksaan contoh fiktif disebutkan."
OMISSION = "Istilah simulasi terlewat."
FIXTURES: dict[CodeSystem, CodeRef] = {
    "ICD10": CodeRef(code="FAKE-ICD10-001", display="CONTOH FIKTIF — diagnosis"),
    "ICD9CM": CodeRef(code="FAKE-ICD9CM-001", display="CONTOH FIKTIF — tindakan"),
    "KFA": CodeRef(code="FAKE-KFA-001", display="CONTOH FIKTIF — obat"),
    "LOINC": CodeRef(code="FAKE-LOINC-001", display="CONTOH FIKTIF — pemeriksaan"),
}
DIGEST = sha256(f"{MODEL}/{VERSION}/{OBSERVATION}/{OMISSION}".encode()).hexdigest()
SECTIONS: tuple[Section, ...] = ("S", "O", "A", "P")


class FakeProvider:
    def __init__(self) -> None:
        self.loaded = False

    def health(self) -> Status:
        stt = ModelStatus(
            model=MODEL,
            version=VERSION,
            digest=DIGEST,
            device="cpu",
            status="loaded" if self.loaded else "unloaded",
        )
        return Status(
            reachable=True,
            stt=stt,
            llm=stt,
            terminology=[
                TerminologyStatus(code=system, version=VERSION, count=1) for system in FIXTURES
            ],
        )

    def transcribe(self) -> TranscribeResult:
        self.loaded = True
        return TranscribeResult(
            model=MODEL,
            language="id",
            segments=[
                Segment(idx=0, start_ms=0, end_ms=900, text=OBSERVATION),
                Segment(idx=1, start_ms=900, end_ms=1800, text=OMISSION),
            ],
        )

    def analyze(self, request: AnalyzeRequest) -> AnalyzeResult:
        self.loaded = True
        source = next(
            (segment for segment in request.segments if segment.text == OBSERVATION),
            request.segments[0],
        )
        item = Item(
            field="penunjang",
            status="dilaporkan_pasien" if source.speaker != "dokter" else "dinyatakan_dokter",
            teks=source.text,
            evidence=source.text,
            segment_idxs=[source.idx],
            start_ms=source.start_ms,
            end_ms=source.end_ms,
            verdict="diterima",
        )
        fixture = FIXTURES["LOINC"]
        suggestion = CodeSuggestion(
            item_index=0,
            system="LOINC",
            system_version=VERSION,
            candidates=[Candidate(code=fixture.code, display=fixture.display, sim=1.0)],
            suggested_code=fixture.code,
            suggested_display=fixture.display,
            state="saran",
        )
        return AnalyzeResult(
            model=MODEL,
            prompt_version=DIGEST,
            attempts=1,
            manual=False,
            dropped=0,
            low_quality=False,
            items=[item],
            missed=[
                Missed(
                    kind="istilah_vocab",
                    mention=segment.text,
                    segment_idx=segment.idx,
                    start_ms=segment.start_ms,
                    end_ms=segment.end_ms,
                )
                for segment in request.segments
                if segment.text == OMISSION
            ],
            codes=[suggestion] if source.text == OBSERVATION else [],
            codes_error="",
            # Ringkasan fiktif hanya menyalin segmen sumber agar tetap setia pada transkrip.
            summary=f"Ringkasan simulasi fiktif. {source.text}",
            summary_status="ok",
            soap=[
                SOAPSentence(
                    section=section,
                    idx=0,
                    text=item.teks if section == "O" else "Tidak disebutkan",
                    evidence_item_indexes=[0] if section == "O" else [],
                )
                for section in SECTIONS
            ],
        )
