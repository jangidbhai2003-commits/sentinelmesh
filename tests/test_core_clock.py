from datetime import datetime, timezone, timedelta

import pytest

from sentinelmesh.core.clock import compare_datetimes, ensure_utc, format_rfc3339, parse_rfc3339
from sentinelmesh.core.errors import ClockError


def test_parse_rfc3339_accepts_z_suffix():
    parsed = parse_rfc3339("2026-06-09T10:15:30Z")
    assert parsed == datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc)


def test_parse_rfc3339_normalizes_offset_to_utc():
    parsed = parse_rfc3339("2026-06-09T15:45:30+05:30")
    assert parsed == datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc)


def test_parse_rfc3339_rejects_empty_string():
    with pytest.raises(ClockError):
        parse_rfc3339("")


def test_parse_rfc3339_rejects_invalid_timestamp():
    with pytest.raises(ClockError):
        parse_rfc3339("not-a-time")


def test_ensure_utc_rejects_naive_datetime():
    with pytest.raises(ClockError):
        ensure_utc(datetime(2026, 6, 9, 10, 15, 30))


def test_ensure_utc_rejects_non_datetime():
    with pytest.raises(ClockError):
        ensure_utc("2026-06-09T10:15:30Z")  # type: ignore[arg-type]


def test_format_rfc3339_uses_z_suffix():
    formatted = format_rfc3339(datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc))
    assert formatted == "2026-06-09T10:15:30Z"


def test_format_rfc3339_converts_offset_to_utc():
    value = datetime(2026, 6, 9, 15, 45, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    assert format_rfc3339(value) == "2026-06-09T10:15:30Z"


def test_compare_datetimes_returns_ordering():
    first = datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc)
    second = datetime(2026, 6, 9, 10, 16, 30, tzinfo=timezone.utc)

    assert compare_datetimes(first, second) == -1
    assert compare_datetimes(second, first) == 1
    assert compare_datetimes(first, first) == 0