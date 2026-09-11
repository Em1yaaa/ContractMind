import json
import logging
from logging.handlers import RotatingFileHandler

from app.core.config import ROOT, get_settings


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        output = {"time": self.formatTime(record), "level": record.levelname, "event": record.getMessage()}
        # Allowlist structured fields only. No raw exception, headers or request body.
        for key in (
            "request_id",
            "user_id",
            "contract_id",
            "task_id",
            "stage",
            "provider",
            "model",
            "duration",
            "token_usage",
            "error_code",
        ):
            if hasattr(record, key):
                output[key] = getattr(record, key)
        return json.dumps(output, ensure_ascii=False)


def configure_logging() -> None:
    logger = logging.getLogger("scr")
    if logger.handlers:
        return
    logger.setLevel(get_settings().log_level)
    handler = RotatingFileHandler(
        ROOT / "logs" / "app.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    # Third-party HTTP debug logs can include credentials/URLs.
    for name in ("httpx", "httpcore", "sqlalchemy.engine"):
        logging.getLogger(name).setLevel(logging.WARNING)
