import re
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import get_settings


def project_timezone(name: str | None = None) -> tzinfo:
    configured = (name or get_settings().app_timezone).strip()
    if configured == "Asia/Shanghai":
        # Windows Python installations may not ship the IANA tzdata package.
        return timezone(timedelta(hours=8), name="Asia/Shanghai")
    if configured.upper() in {"UTC", "UTC+0", "UTC+00:00"}:
        return UTC
    offset = re.fullmatch(r"UTC([+-])(\d{1,2})(?::?(\d{2}))?", configured.upper())
    if offset:
        hours, minutes = int(offset.group(2)), int(offset.group(3) or 0)
        delta = timedelta(hours=hours, minutes=minutes)
        return timezone(delta if offset.group(1) == "+" else -delta, name=configured)
    try:
        return ZoneInfo(configured)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=8), name="Asia/Shanghai")


def project_datetime(value: datetime | str) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    source = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    return source.astimezone(project_timezone())


def display_datetime(value: datetime | str | None) -> str:
    if not value:
        return "处理中"
    try:
        return project_datetime(value).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return str(value)


def project_isoformat(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    try:
        return project_datetime(value).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return str(value)
