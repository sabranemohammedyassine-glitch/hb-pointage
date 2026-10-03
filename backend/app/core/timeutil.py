from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo, available_timezones

from app.core.config import get_settings


def utcnow() -> datetime:
    return datetime.now(UTC)


def local_date(at: datetime, tz: str | None = None) -> date:
    """Business date of an instant in a site/company time zone (DR-05)."""
    return at.astimezone(ZoneInfo(tz or get_settings().default_tz)).date()


def today_local(tz: str | None = None) -> date:
    return local_date(utcnow(), tz)


def is_valid_timezone(name: str) -> bool:
    return name in available_timezones()
