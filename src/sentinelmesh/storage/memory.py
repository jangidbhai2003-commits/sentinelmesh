from __future__ import annotations

from collections.abc import Iterable

from sentinelmesh.core.pagination import Page
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope
from sentinelmesh.storage.query import EventCursor, EventQuery, EventSort


class InMemoryEventRepository:
    """Deterministic in-memory event repository.

    This backend is intentionally simple but strict. It is useful for tests,
    local CLI workflows, and future task fixtures.
    """

    def __init__(self, events: Iterable[EventEnvelope] | None = None) -> None:
        self._events: dict[str, EventEnvelope] = {}

        if events is not None:
            for event in events:
                self.upsert(event)

    def upsert(self, event: EventEnvelope) -> EventEnvelope:
        if not isinstance(event, EventEnvelope):
            raise ValidationError("event must be an EventEnvelope")

        self._events[str(event.event_id)] = event
        return event

    def get(self, event_id: str) -> EventEnvelope | None:
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValidationError("event_id must be a non-empty string")

        return self._events.get(event_id.strip())

    def delete(self, event_id: str) -> bool:
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValidationError("event_id must be a non-empty string")

        normalized = event_id.strip()

        if normalized not in self._events:
            return False

        del self._events[normalized]
        return True

    def count(self, query: EventQuery | None = None) -> int:
        return len(self._matching_events(query or EventQuery()))

    def list(self, query: EventQuery | None = None) -> Page:
        active_query = query or EventQuery()
        events = self._matching_events(active_query)
        total_before_limit = len(events)

        cursor = active_query.decoded_cursor()
        if cursor is not None:
            events = self._after_cursor(events, cursor, active_query.sort)

        limited = events[: active_query.limit]
        remaining = events[active_query.limit :]

        next_cursor = None
        if remaining and limited:
            last = limited[-1]
            next_cursor = EventCursor(
                observed_at=last.observed_at,
                event_id=str(last.event_id),
            ).encode()

        return Page(
            items=tuple(limited),
            next_cursor=next_cursor,
            total_before_limit=total_before_limit,
        )

    def all_event_ids(self) -> tuple[str, ...]:
        """Return stored event ids in deterministic order."""
        return tuple(sorted(self._events))

    def _matching_events(self, query: EventQuery) -> list[EventEnvelope]:
        events = list(self._events.values())

        filtered = [event for event in events if self._matches(event, query)]

        reverse = query.sort is EventSort.OBSERVED_AT_DESC
        return sorted(
            filtered,
            key=lambda event: (event.observed_at, str(event.event_id)),
            reverse=reverse,
        )

    def _matches(self, event: EventEnvelope, query: EventQuery) -> bool:
        if query.service is not None and event.service != query.service:
            return False

        if query.environment is not None and event.environment != query.environment:
            return False

        if query.sources and event.source not in query.sources:
            return False

        if query.kinds and event.kind not in query.kinds:
            return False

        if query.severities and event.severity not in query.severities:
            return False

        if query.observed_from is not None and event.observed_at < query.observed_from:
            return False

        if query.observed_until is not None and event.observed_at >= query.observed_until:
            return False

        for key, value in query.tags.items():
            if event.tags.get(key) != value:
                return False

        if query.summary_contains is not None:
            if query.summary_contains not in event.summary.lower():
                return False

        return True

    def _after_cursor(
        self,
        events: list[EventEnvelope],
        cursor: EventCursor,
        sort: EventSort,
    ) -> list[EventEnvelope]:
        for index, event in enumerate(events):
            if event.observed_at == cursor.observed_at and str(event.event_id) == cursor.event_id:
                return events[index + 1 :]

        return []