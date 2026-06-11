from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventKind, EventSeverity
from sentinelmesh.storage.query import EventCursor, EventQuery, EventSort


def test_event_cursor_round_trips_through_encoded_value():
    cursor = EventCursor(
        observed_at=datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc),
        event_id="evt.1234567890abcdef1234",
    )

    decoded = EventCursor.decode(cursor.encode())

    assert decoded == cursor


def test_event_cursor_rejects_invalid_encoded_value():
    with pytest.raises(ValidationError):
        EventCursor.decode("not-valid-cursor")


def test_event_query_normalizes_summary_filter():
    query = EventQuery(summary_contains="  HIGH LATENCY  ")

    assert query.summary_contains == "high latency"


def test_event_query_rejects_invalid_time_range():
    observed_from = datetime(2026, 6, 9, 11, 0, tzinfo=timezone.utc)
    observed_until = datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc)

    with pytest.raises(ValidationError):
        EventQuery(observed_from=observed_from, observed_until=observed_until)


def test_event_query_rejects_empty_service_filter():
    with pytest.raises(ValidationError):
        EventQuery(service=" ")


def test_event_query_rejects_invalid_tag_filter_value():
    with pytest.raises(ValidationError):
        EventQuery(tags={"region": 3})  # type: ignore[dict-item]


def test_event_query_clamps_limit():
    query = EventQuery(limit=10_000)

    assert query.limit == 500


def test_event_query_debug_dict_uses_public_values():
    query = EventQuery(
        service="payments-api",
        environment="prod",
        kinds=(EventKind.ALERT,),
        severities=(EventSeverity.CRITICAL,),
        sort=EventSort.OBSERVED_AT_DESC,
        limit=25,
    )

    debug = query.to_debug_dict()

    assert debug["service"] == "payments-api"
    assert debug["environment"] == "prod"
    assert debug["kinds"] == ["alert"]
    assert debug["severities"] == ["critical"]
    assert debug["sort"] == "observed_at_desc"
    assert debug["limit"] == 25