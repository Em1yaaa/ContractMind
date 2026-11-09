from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

from app.core.config import Settings, get_settings


def test_structured_database_settings_escape_special_password_characters():
    password = "p@ss:/#% word+中文"
    settings = Settings(
        _env_file=None,
        app_env="development",
        database_url="",
        db_host="127.0.0.1",
        db_port=3306,
        db_name="smart_contract_review",
        db_user="contract_app",
        db_password=password,
    )

    parsed = make_url(settings.database_url)
    assert parsed.drivername == "mysql+pymysql"
    assert parsed.host == "127.0.0.1"
    assert parsed.port == 3306
    assert parsed.database == "smart_contract_review"
    assert parsed.username == "contract_app"
    assert parsed.password == password
    assert parsed.query["charset"] == "utf8mb4"


def test_structured_database_settings_reject_partial_configuration():
    with pytest.raises(ValueError, match="DB_USER, DB_PASSWORD"):
        Settings(
            _env_file=None,
            app_env="development",
            database_url="",
            db_host="127.0.0.1",
            db_name="smart_contract_review",
            db_user="",
            db_password="",
        )


def test_get_settings_uses_explicit_environment_file(monkeypatch, tmp_path: Path):
    server_env = tmp_path / ".env.server"
    server_env.write_text(
        "\n".join(
            (
                "APP_ENV=server",
                "APP_HOST=0.0.0.0",
                "APP_PORT=8001",
                "FRONTEND_PORT=5174",
                "DB_HOST=127.0.0.1",
                "DB_PORT=3306",
                "DB_NAME=server_snapshot",
                "DB_USER=contract_app",
                "DB_PASSWORD=server-test-password",
                "JWT_SECRET_KEY=server-test-secret-key-with-32-characters",
            )
        ),
        encoding="utf-8",
    )

    for name in (
        "APP_ENV",
        "APP_HOST",
        "APP_PORT",
        "FRONTEND_PORT",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "JWT_SECRET_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CONTRACTMIND_ENV_FILE", str(server_env))

    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.app_env == "server"
        assert settings.app_host == "0.0.0.0"
        assert settings.app_port == 8001
        assert settings.frontend_port == 5174
        parsed = make_url(settings.database_url)
        assert parsed.database == "server_snapshot"
        assert parsed.username == "contract_app"
    finally:
        get_settings.cache_clear()
