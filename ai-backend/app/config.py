from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    ai_service_key: SecretStr
    ai_provider: Literal["fake", "local"]
    api_host_port: int = Field(default=8000, ge=1, le=65535)
    ai_rate_per_minute: int = Field(default=240, ge=1)
    allow_remote_llm: bool = False
    # Model final dipakai transkrip unggahan (mode "") yang menjadi dasar SOAP. ADR 012/014.
    stt_model: Literal["large-v3-turbo", "large-v3"] = "large-v3"
    stt_model_path: Path | None = None
    # Model live opsional untuk mode "p", "1", dan "r" (hanya tampilan). Kosong = model final.
    stt_live_model: Literal["large-v3-turbo", "large-v3"] | None = None
    stt_live_model_path: Path | None = None
    stt_live_final_beam: int = Field(default=1, ge=1, le=10)
    stt_model_cache: Path = Path(".local/models")
    stt_device: Literal["cuda", "cpu"] = "cuda"
    stt_compute_type: Literal["int8_float16", "int8"] = "int8_float16"
    stt_condition_previous: bool = True
    stt_split_sentences: bool = False
    # v1 = daftar istilah lama untuk initial_prompt dan hotwords; v2 = kalimat alami + hotword
    # berprioritas. v2 belum diukur pada GPU sehingga bukan bawaan.
    stt_prompt: Literal["v1", "v2"] = "v1"
    # Parameter dekoding transkrip final. Kosong = bawaan faster-whisper (perilaku lama).
    stt_temperature: tuple[float, ...] | None = None
    stt_compression_ratio_threshold: float | None = Field(default=None, gt=0)
    stt_log_prob_threshold: float | None = None
    stt_no_speech_threshold: float | None = Field(default=None, ge=0, le=1)
    stt_repetition_penalty: float | None = Field(default=None, ge=1, le=2)
    stt_no_repeat_ngram_size: int | None = Field(default=None, ge=0, le=10)
    # Parameter VAD Silero untuk semua mode. Kosong = bawaan faster-whisper.
    stt_vad_threshold: float | None = Field(default=None, gt=0, lt=1)
    stt_vad_min_silence_ms: int | None = Field(default=None, ge=0, le=10000)
    stt_vad_speech_pad_ms: int | None = Field(default=None, ge=0, le=2000)
    stt_ffmpeg: str = "ffmpeg"
    stt_scratch: Path | None = None
    analysis_provider: Literal["manual", "ollama"] = "manual"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b-instruct-q4_K_M"
    analysis_budget_seconds: float = Field(default=780, ge=5, le=1000)
    extract_prompt: Literal["v1", "v2"] = "v1"
    analysis_parallel: int = Field(default=1, ge=1, le=4)
    # Ringkasan transkrip (Revisi B) memakai LLM yang sama setelah ekstraksi.
    analysis_summary: bool = True
    ollama_executable: str = "ollama"
    terminology_database: Path | None = None
    terminology_embedding_model: str = "bge-m3:latest"

    @field_validator("ai_service_key")
    @classmethod
    def validate_key(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value()
        if len(key) < 16 or key.startswith("CHANGE_ME") or not key.isascii():
            raise ValueError("Kunci layanan wajib berupa minimal 16 karakter ASCII")
        return value

    @field_validator("allow_remote_llm")
    @classmethod
    def validate_provider_scope(cls, value: bool) -> bool:
        if value:
            raise ValueError("Penyedia jarak jauh belum tersedia")
        return value

    @field_validator("ollama_url")
    @classmethod
    def validate_ollama_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1", "ollama"}
            or parsed.path not in {"", "/"}
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("OLLAMA_URL harus menunjuk ke origin HTTP lokal")
        _port = parsed.port
        return value.rstrip("/")

    @field_validator("ollama_model", "terminology_embedding_model")
    @classmethod
    def validate_ollama_model(cls, value: str) -> str:
        if "://" in value or value.casefold().endswith((":cloud", "-cloud")):
            raise ValueError("Gunakan tag model Ollama yang tersimpan lokal")
        return value

    @model_validator(mode="after")
    def validate_local_stt(self) -> Self:
        if self.ai_provider == "local" and self.stt_model_path is None:
            raise ValueError("STT_MODEL_PATH wajib diisi untuk penyedia lokal")
        if (self.stt_live_model is None) != (self.stt_live_model_path is None):
            raise ValueError(
                "STT_LIVE_MODEL dan STT_LIVE_MODEL_PATH diisi bersama atau dikosongkan"
            )
        for label, path in (
            (self.stt_model, self.stt_model_path),
            (self.stt_live_model, self.stt_live_model_path),
        ):
            # Cegah label large-v3 menempel pada bobot turbo (laporan dan audit jadi keliru).
            if label == "large-v3" and path is not None and "turbo" in str(path).casefold():
                raise ValueError("Label model large-v3 tidak cocok dengan direktori bobot turbo")
        if self.stt_device == "cpu" and self.stt_compute_type != "int8":
            raise ValueError("CPU memerlukan STT_COMPUTE_TYPE=int8")
        return self
