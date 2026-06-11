from __future__ import annotations

from typing import Any

from sentinelmesh.core.clock import format_rfc3339, utc_now
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope
from sentinelmesh.storage.memory import InMemoryEventRepository
from sentinelmesh.storage.query import EventQuery

SNAPSHOT_VERSION = 1


def export_events(repo: InMemoryEventRepository) -> dict[str, Any]:
    """Export repository events into a versioned snapshot."""
    if not isinstance(repo, InMemoryEventRepository):
        raise ValidationError("snapshot export expects an InMemoryEventRepository")

    events = repo.list(EventQuery(limit=500)).items

    return {
        "version": SNAPSHOT_VERSION,
        "generated_at": format_rfc3339(utc_now()),
        "event_count": len(events),
        "events": [event.to_dict() for event in events],
    }


def restore_events(snapshot: dict[str, Any]) -> InMemoryEventRepository:
    """Restore an in-memory repository from a versioned snapshot."""
    if not isinstance(snapshot, dict):
        raise ValidationError("snapshot must be a dictionary")

    if snapshot.get("version") != SNAPSHOT_VERSION:
        raise ValidationError("unsupported snapshot version")

    events_payload = snapshot.get("events")
    if not isinstance(events_payload, list):
        raise ValidationError("snapshot events must be a list")

    repo = InMemoryEventRepository()

    for item in events_payload:
        if not isinstance(item, dict):
            raise ValidationError("snapshot event entries must be dictionaries")
        repo.upsert(EventEnvelope.from_dict(item))

    if snapshot.get("event_count") != repo.count():
        raise ValidationError("snapshot event_count does not match restored events")

    return repo