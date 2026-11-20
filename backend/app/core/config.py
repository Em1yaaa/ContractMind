import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")
    app_env: str = "development"
    app_debug: bool = False
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    frontend_port: int = 5173
    app_timezone: str = "Asia/Shanghai"
    database_url: str = "sqlite:///./storage/dev.db"
    db_driver: str = "mysql+pymysql"
    db_host: str = ""
    db_port: int = Field(3306, ge=1, le=65535)
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    jwt_secret_key: str = ""
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(480, ge=1, le=1440)
    demo_admin_username: str = ""
    demo_admin_password: str = ""
    llm_provider: Literal["mock", "qwen", "local"] = "local"
    llm_allow_mock_fallback: bool = False
    qwen_api_key: str = ""
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = ""
    qwen_vision_model: str = ""
    local_llm_base_url: str = "http://127.0.0.1:8001/v1"
    local_llm_api_key: str = ""
    local_llm_model: str = ""
    local_llm_temperature: float = Field(0.6, ge=0, le=2)
    local_llm_supports_thinking: bool = False
    local_llm_supports_json: bool = False
    local_llm_risk_enable_thinking: bool = False
    local_llm_context_length: int | None = Field(None, ge=2048)
    local_llm_supports_vision: bool = False
    local_vision_model: str = ""
    vision_provider: Literal["none", "qwen", "local"] = "none"
    llm_supports_json: bool = True
    llm_supports_vision: bool = False
    llm_context_length: int = Field(32768, ge=2048)
    llm_timeout: float = Field(60, gt=0)
    llm_max_retries: int = Field(2, ge=0, le=5)
    llm_temperature: float = Field(0.1, ge=0, le=2)
    llm_max_tokens: int = Field(4096, ge=256)
    llm_classification_max_tokens: int = Field(1000, ge=256)
    llm_element_max_tokens: int = Field(2000, ge=256)
    llm_risk_max_tokens: int = Field(2200, ge=256)
    llm_comparison_max_tokens: int = Field(900, ge=256)
    llm_summary_max_tokens: int = Field(1400, ge=256)
    llm_suggestion_max_tokens: int = Field(2000, ge=256)
    llm_chat_max_tokens: int = Field(1800, ge=256)
    llm_visual_max_tokens: int = Field(800, ge=256)
    llm_classification_enable_thinking: bool = False
    llm_element_enable_thinking: bool = False
    llm_risk_enable_thinking: bool = True
    llm_comparison_enable_thinking: bool = False
    llm_summary_enable_thinking: bool = False
    llm_chat_enable_thinking: bool = True
    llm_visual_enable_thinking: bool = False
    llm_risk_thinking_budget: int = Field(1000, ge=1, le=32768)
    llm_chat_thinking_budget: int = Field(1200, ge=1, le=32768)
    llm_risk_max_completion_tokens: int = Field(3200, ge=256)
    llm_chat_max_completion_tokens: int = Field(3000, ge=256)
    llm_chunk_size: int = Field(6000, ge=500, le=32000)
    llm_chunk_overlap: int = Field(300, ge=0)
    llm_risk_batch_max_clauses: int = Field(4, ge=1, le=10)
    llm_risk_batch_max_chars: int = Field(4500, ge=500, le=16000)
    llm_risk_max_concurrency: int = Field(2, ge=1, le=4)
    llm_risk_recheck_enabled: bool = True
    llm_risk_recheck_max_batches: int = Field(2, ge=0, le=4)
    llm_risk_recheck_max_clauses: int = Field(3, ge=1, le=4)
    llm_comparison_max_concurrency: int = Field(3, ge=1, le=6)
    ocr_provider: Literal["paddle", "rapid", "tesseract", "none"] = "rapid"
    ocr_fallback_provider: Literal["rapid", "none"] = "none"
    ocr_lang: str = "ch"
    max_upload_size_mb: int = Field(30, ge=1, le=100)
    max_image_upload_count: int = Field(50, ge=2, le=100)
    max_image_batch_size_mb: int = Field(100, ge=1, le=500)
    max_document_pages: int = Field(100, ge=1, le=500)
    storage_root: Path = Path("storage")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"
    qcc_api_key: str = Field(default="", repr=False)
    qcc_timeout: float = Field(default=20, ge=5, le=40)

    @model_validator(mode="after")
    def resolve_paths(self) -> "Settings":
        self.storage_root = (ROOT / self.storage_root).resolve()
        if self.db_name or self.db_user or self.db_host or self.db_password:
            missing = [
                name
                for name, value in (
                    ("DB_HOST", self.db_host),
                    ("DB_NAME", self.db_name),
                    ("DB_USER", self.db_user),
                    ("DB_PASSWORD", self.db_password),
                )
                if not value
            ]
            if missing:
                raise ValueError("Structured database configuration is incomplete: " + ", ".join(missing))
            self.database_url = URL.create(
                drivername=self.db_driver,
                username=self.db_user,
                password=self.db_password,
                host=self.db_host,
                port=self.db_port,
                database=self.db_name,
                query={"charset": "utf8mb4"},
            ).render_as_string(hide_password=False)
        if self.database_url.startswith("sqlite:///./"):
            self.database_url = "sqlite:///" + (ROOT / self.database_url[12:]).resolve().as_posix()
        if self.llm_chunk_overlap >= self.llm_chunk_size:
            raise ValueError("LLM_CHUNK_OVERLAP must be smaller than LLM_CHUNK_SIZE")
        if self.llm_risk_max_completion_tokens < (
            self.llm_risk_max_tokens + self.llm_risk_thinking_budget
        ):
            raise ValueError(
                "LLM_RISK_MAX_COMPLETION_TOKENS must cover answer and thinking budgets"
            )
        if self.llm_chat_max_completion_tokens < (
            self.llm_chat_max_tokens + self.llm_chat_thinking_budget
        ):
            raise ValueError(
                "LLM_CHAT_MAX_COMPLETION_TOKENS must cover answer and thinking budgets"
            )
        if self.app_env in {"production", "server"} and len(self.jwt_secret_key) < 32:
            raise ValueError("Production/server requires a JWT_SECRET_KEY of at least 32 characters")
        return self

    def prepare_dirs(self) -> None:
        for name in ("contracts", "pages", "crops", "reports", "temp"):
            (self.storage_root / name).mkdir(parents=True, exist_ok=True)
        (ROOT / "logs").mkdir(exist_ok=True)

    def max_tokens_for(self, task_name: str) -> int:
        """Return the centrally configured output budget for one model task."""
        budgets = {
            "contract_classification": self.llm_classification_max_tokens,
            "element_extraction": self.llm_element_max_tokens,
            "risk_analysis": self.llm_risk_max_tokens,
            "risk_recheck": self.llm_risk_max_tokens,
            "risk_suggestion": self.llm_suggestion_max_tokens,
            "clause_comparison": self.llm_comparison_max_tokens,
            "missing_clause": self.llm_comparison_max_tokens,
            "review_summary": self.llm_summary_max_tokens,
            "contract_chat": self.llm_chat_max_tokens,
            "visual_compliance": self.llm_visual_max_tokens,
        }
        return min(budgets.get(task_name, self.llm_max_tokens), self.llm_max_tokens)

    def generation_options_for(self, task_name: str, provider: str | None = None) -> dict:
        """Return one task's Qwen thinking policy and provider-neutral answer budget."""
        thinking = {
            "contract_classification": self.llm_classification_enable_thinking,
            "element_extraction": self.llm_element_enable_thinking,
            "risk_analysis": self.llm_risk_enable_thinking,
            "clause_comparison": self.llm_comparison_enable_thinking,
            "missing_clause": self.llm_comparison_enable_thinking,
            "review_summary": self.llm_summary_enable_thinking,
            "contract_chat": self.llm_chat_enable_thinking,
            "visual_compliance": self.llm_visual_enable_thinking,
        }
        enabled = thinking.get(task_name, False)
        if provider == "local" and task_name == "risk_analysis":
            enabled = self.local_llm_risk_enable_thinking
        max_tokens = self.max_tokens_for(task_name)
        max_completion_tokens = {
            "risk_analysis": self.llm_risk_max_completion_tokens,
            "contract_chat": self.llm_chat_max_completion_tokens,
        }.get(task_name, max_tokens)
        thinking_budget = {
            "risk_analysis": self.llm_risk_thinking_budget,
            "contract_chat": self.llm_chat_thinking_budget,
        }.get(task_name)
        return {
            "max_tokens": max_tokens,
            "max_completion_tokens": max_completion_tokens,
            "enable_thinking": enabled,
            "thinking_budget": thinking_budget if enabled else None,
        }


@lru_cache
def get_settings() -> Settings:
    configured_file = os.environ.get("CONTRACTMIND_ENV_FILE")
    return Settings(_env_file=Path(configured_file) if configured_file else ROOT / ".env")
