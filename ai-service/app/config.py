from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "contractmind-ai-service"
    app_env: str = "development"
    ocr_max_file_size: int = 50 * 1024 * 1024
    ocr_max_pixels: int = 40_000_000
    competition_model_route: str = "QWEN_API_ONLY"
    llm_provider: str = "qwen_api"
    qwen_api_key: str = ""
    qwen_model: str = "qwen-plus"
    qwen_api_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_timeout_seconds: float = 90.0
    qwen_max_retries: int = 2
    llm_json_repair_attempts: int = 1
    llm_max_input_chars: int = 200_000
    llm_prompt_input_chars: int = 30_000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
