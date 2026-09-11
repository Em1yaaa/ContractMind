from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")
    app_env: str = "development"
    app_debug: bool = False
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    frontend_port: int = 5173
    database_url: str = "sqlite:///./storage/dev.db"
    jwt_secret_key: str = ""
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(480, ge=1, le=1440)
    demo_admin_username: str = ""
    demo_admin_password: str = ""
    llm_provider: Literal["mock", "qwen", "local"] = "mock"
    llm_allow_mock_fallback: bool = False
    qwen_api_key: str = ""
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = ""
    qwen_vision_model: str = ""
    local_llm_base_url: str = "http://127.0.0.1:8001/v1"
    local_llm_api_key: str = ""
    local_llm_model: str = ""
    local_vision_model: str = ""
    vision_provider: Literal["none", "qwen", "local"] = "none"
    llm_supports_json: bool = True
    llm_supports_vision: bool = False
    llm_context_length: int = Field(32768, ge=2048)
    llm_timeout: float = Field(60, gt=0)
    llm_max_retries: int = Field(2, ge=0, le=5)
    llm_temperature: float = Field(0.1, ge=0, le=2)
    llm_max_tokens: int = Field(4096, ge=256)
    llm_chunk_size: int = Field(6000, ge=500, le=32000)
    llm_chunk_overlap: int = Field(300, ge=0)
    ocr_provider: Literal["paddle", "rapid", "tesseract", "none"] = "paddle"
    ocr_fallback_provider: Literal["rapid", "none"] = "rapid"
    ocr_lang: str = "ch"
    max_upload_size_mb: int = Field(30, ge=1, le=100)
    max_document_pages: int = Field(100, ge=1, le=500)
    storage_root: Path = Path("storage")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"

    @model_validator(mode="after")
    def resolve_paths(self) -> "Settings":
        self.storage_root = (ROOT / self.storage_root).resolve()
        if self.database_url.startswith("sqlite:///./"):
            self.database_url = "sqlite:///" + (ROOT / self.database_url[12:]).resolve().as_posix()
        if self.llm_chunk_overlap >= self.llm_chunk_size:
            raise ValueError("LLM_CHUNK_OVERLAP must be smaller than LLM_CHUNK_SIZE")
        if self.app_env == "production" and len(self.jwt_secret_key) < 32:
            raise ValueError("Production requires a JWT_SECRET_KEY of at least 32 characters")
        return self

    def prepare_dirs(self) -> None:
        for name in ("contracts", "pages", "crops", "reports", "temp"):
            (self.storage_root / name).mkdir(parents=True, exist_ok=True)
        (ROOT / "logs").mkdir(exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
