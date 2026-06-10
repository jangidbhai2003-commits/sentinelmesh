from __future__ import annotations

from datetime import datetime, timezone

from sentinelmesh.core.errors import ClockError


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    """Return a timezone-aware UTC datetime."""
    if not isinstance(value, datetime):
        raise ClockError("expected a datetime value")

    if value.tzinfo is None:
        raise ClockError("naive datetimes are not accepted")

    return value.astimezone(timezone.utc)


def parse_rfc3339(value: str) -> datetime:
    """Parse an RFC3339-compatible timestamp into UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ClockError("timestamp must be a non-empty string")

    candidate = value.strip()

    if candidate.endswith("Z"):
        candidate = f"{candidate[:-1]}+00:00"

    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise ClockError(f"invalid timestamp: {value}") from exc

    return ensure_utc(parsed)


def format_rfc3339(value: datetime) -> str:
    """Format a datetime as a stable UTC RFC3339 timestamp."""
    normalized = ensure_utc(value)
    return normalized.isoformat().replace("+00:00", "Z")


def compare_datetimes(left: datetime, right: datetime) -> int:
    """Compare two datetimes after normalizing them to UTC."""
    normalized_left = ensure_utc(left)
    normalized_right = ensure_utc(right)

    if normalized_left < normalized_right:
        return -1
    if normalized_left > normalized_right:
        return 1
    return 0