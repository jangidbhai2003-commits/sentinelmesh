from __future__ import annotations

from typing import Protocol

from sentinelmesh.core.pagination import Page
from sentinelmesh.ingestion.envelope import EventEnvelope
from sentinelmesh.storage.query import EventQuery


class EventRepository(Protocol):
    """Storage contract for normalized events."""

    def upsert(self, event: EventEnvelope) -> EventEnvelope:
        """Insert or replace one event."""

    def get(self, event_id: str) -> EventEnvelope | None:
        """Return one event by id."""

    def list(self, query: EventQuery | None = None) -> Page:
        """Return events matching a query."""

    def delete(self, event_id: str) -> bool:
        """Delete one event by id. Return whether it existed."""

    def count(self, query: EventQuery | None = None) -> int:
        """Count events matching a query."""