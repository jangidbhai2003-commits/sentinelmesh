from datetime import datetime, timezone

import pytest

from sentinelmesh.core.clock import parse_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.storage.memory import InMemoryEventRepository
from sentinelmesh.storage.snapshots import export_events, restore_events


def event(service: str, minute: int) -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service=service,
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc),
        severity=EventSeverity.WARNING,
        summary=f"{service} alert",
    )


def test_export_events_returns_versioned_snapshot():
    repo = InMemoryEventRepository(
        [
            event("payments-api", 1),
            event("orders-api", 2),
        ]
    )

    snapshot = export_events(repo)

    assert snapshot["version"] == 1
    assert snapshot["event_count"] == 2
    assert len(snapshot["events"]) == 2
    assert parse_rfc3339(snapshot["generated_at"])


def test_restore_events_round_trips_exported_snapshot():
    repo = InMemoryEventRepository(
        [
            event("payments-api", 1),
            event("orders-api", 2),
        ]
    )

    restored = restore_events(export_events(repo))

    assert restored.count() == 2
    assert restored.all_event_ids() == repo.all_event_ids()


def test_export_events_rejects_unknown_repository_type():
    with pytest.raises(ValidationError):
        export_events(object())  # type: ignore[arg-type]


def test_restore_events_rejects_unknown_snapshot_version():
    with pytest.raises(ValidationError):
        restore_events({"version": 999, "event_count": 0, "events": []})


def test_restore_events_rejects_non_list_events():
    with pytest.raises(ValidationError):
        restore_events({"version": 1, "event_count": 0, "events": {}})


def test_restore_events_rejects_event_count_mismatch():
    repo = InMemoryEventRepository([event("payments-api", 1)])
    snapshot = export_events(repo)
    snapshot["event_count"] = 99

    with pytest.raises(ValidationError):
        restore_events(snapshot)