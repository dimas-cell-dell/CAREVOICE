from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Speaker = Literal["dokter", "pasien", "tidak_diketahui"]
Mode = Literal["", "1", "p", "r"]
ClinicalField = Literal[
    "keluhan_utama",
    "keluhan_lain",
    "riwayat",
    "alergi",
    "tanda_vital",
    "pemeriksaan_fisik",
    "penunjang",
    "diagnosis",
    "obat",
    "tindakan",
    "edukasi",
    "rencana",
]
ItemStatus = Literal["dinyatakan_dokter", "dilaporkan_pasien", "dinegasi", "direncanakan"]
Verdict = Literal["diterima", "ditandai", "ditolak"]
MissedKind = Literal["obat", "angka_satuan", "istilah_vocab"]
CodeSystem = Literal["ICD10", "ICD9CM", "KFA", "LOINC"]
CodeState = Literal["saran", "terisi", "kosong"]
CodeReason = Literal[
    "",
    "dugaan_tidak_dikodekan",
    "dinegasi_tidak_dikodekan",
    "direncanakan_tidak_dikodekan",
    "bukan_diagnosis_dokter",
    "llm_tidak_ada_yang_cocok",
    "tidak_ada_kandidat",
    "keyakinan_rendah",
    "kandidat_mirip",
    "bukan_peringkat_pertama",
    "butir_ditandai",
    "kode_tidak_ada_di_tabel",
]
Section = Literal["S", "O", "A", "P"]
ModelState = Literal["loaded", "unloaded", "loading", "error"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Segment(Contract):
    idx: int = Field(ge=0)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)
    speaker: Speaker | None = None
    text: str = Field(min_length=1, max_length=20_000)

    @model_validator(mode="after")
    def validate_time(self) -> Self:
        if self.end_ms < self.start_ms:
            raise ValueError("Waktu akhir segmen mendahului waktu awal")
        return self


class AnalyzeSegment(Segment):
    speaker: Speaker


class TranscribeResult(Contract):
    model: str
    language: Literal["id"]
    segments: list[Segment]


class AnalyzeRequest(Contract):
    segments: list[AnalyzeSegment] = Field(min_length=1, max_length=5000)

    @model_validator(mode="after")
    def validate_indexes(self) -> Self:
        if len({segment.idx for segment in self.segments}) != len(self.segments):
            raise ValueError("Indeks segmen harus unik")
        return self


class Item(Contract):
    field: ClinicalField
    status: ItemStatus
    teks: str
    nama: str = ""
    dosis: str = ""
    evidence: str
    segment_idxs: list[int]
    start_ms: int
    end_ms: int
    verdict: Verdict
    reasons: list[str] = Field(default_factory=list)


class Missed(Contract):
    kind: MissedKind
    mention: str
    segment_idx: int
    start_ms: int
    end_ms: int


class CodeRef(Contract):
    code: str
    display: str


class Candidate(CodeRef):
    sim: float


class CodeSuggestion(Contract):
    item_index: int = Field(ge=0)
    system: CodeSystem
    system_version: str
    candidates: list[Candidate] = Field(max_length=5)
    suggested_code: str
    suggested_display: str
    confidence: float | None = Field(default=None, ge=0, le=1)
    state: CodeState
    reason: CodeReason = ""
    final_code: str = ""


class SOAPSentence(Contract):
    section: Section
    idx: int = Field(ge=0)
    text: str
    evidence_item_indexes: list[int]
    is_ai_suspicion: bool = False
    flagged: bool = False


class AnalyzeResult(Contract):
    model: str
    prompt_version: str
    attempts: int
    manual: bool
    dropped: int
    low_quality: bool
    items: list[Item]
    missed: list[Missed]
    codes: list[CodeSuggestion]
    codes_error: str
    soap: list[SOAPSentence]


class ModelStatus(Contract):
    model: str
    version: str
    digest: str
    device: Literal["cpu", "cuda"]
    status: ModelState


class TerminologyStatus(Contract):
    code: CodeSystem
    version: str
    count: int = Field(ge=0)


class Status(Contract):
    reachable: bool
    stt: ModelStatus
    llm: ModelStatus
    terminology: list[TerminologyStatus]
