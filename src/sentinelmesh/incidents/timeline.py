from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from sentinelmesh.core.clock import ensure_utc, format_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.ids import StableId, fingerprint


class IncidentAction(str, Enum):
    CREATED = "created"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    REOPENED = "reopened"
    ESCALATED = "escalated"
    ANNOTATED = "annotated"


@dataclass(frozen=True, slots=True)
class TimelineEvent:
    """One immutable incident timeline entry."""

    event_id: StableId
    action: IncidentAction
    occurred_at: datetime
    actor: str
    note: str
    sequence: int

    def __post_init__(self) -> None:
        if not isinstance(self.event_id, StableId):
            raise ValidationError("timeline event_id must be a StableId")

        if not isinstance(self.action, IncidentAction):
            raise ValidationError("timeline action must be an IncidentAction")

        if not isinstance(self.actor, str) or not self.actor.strip():
            raise ValidationError("timeline actor must be a non-empty string")

        if not isinstance(self.note, str) or not self.note.strip():
            raise ValidationError("timeline note must be a non-empty string")

        if not isinstance(self.sequence, int) or self.sequence < 1:
            raise ValidationError("timeline sequence must be a positive integer")

        object.__setattr__(self, "occurred_at", ensure_utc(self.occurred_at))
        object.__setattr__(self, "actor", self.actor.strip())
        object.__setattr__(self, "note", self.note.strip())

    @classmethod
    def create(
        cls,
        *,
        action: IncidentAction,
        occurred_at: datetime,
        actor: str,
        note: str,
        sequence: int,
    ) -> "TimelineEvent":
        occurred_at = ensure_utc(occurred_at)
        event_id = fingerprint(
            [
                action.value,
                format_rfc3339(occurred_at),
                actor.strip(),
                note.strip(),
                str(sequence),
            ],
            prefix="tln",
        )

        return cls(
            event_id=event_id,
            action=action,
            occurred_at=occurred_at,
            actor=actor,
            note=note,
            sequence=sequence,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": str(self.event_id),
            "action": self.action.value,
            "occurred_at": format_rfc3339(self.occurred_at),
            "actor": self.actor,
            "note": self.note,
            "sequence": self.sequence,
        }


@dataclass(frozen=True, slots=True)
class IncidentTimeline:
    """Ordered immutable timeline of incident events."""

    events: tuple[TimelineEvent, ...] = ()

    def __post_init__(self) -> None:
        for event in self.events:
            if not isinstance(event, TimelineEvent):
                raise ValidationError("timeline entries must be TimelineEvent values")

        ordered = tuple(sorted(self.events, key=lambda event: (event.occurred_at, event.sequence)))

        seen_sequences = set()
        for event in ordered:
            if event.sequence in seen_sequences:
                raise ValidationError("timeline sequence values must be unique")
            seen_sequences.add(event.sequence)

        object.__setattr__(self, "events", ordered)

    def append(
        self,
        *,
        action: IncidentAction,
        occurred_at: datetime,
        actor: str,
        note: str,
    ) -> "IncidentTimeline":
        next_sequence = len(self.events) + 1

        event = TimelineEvent.create(
            action=action,
            occurred_at=occurred_at,
            actor=actor,
            note=note,
            sequence=next_sequence,
        )

        return IncidentTimeline(self.events + (event,))

    def latest(self) -> TimelineEvent | None:
        if not self.events:
            return None
        return self.events[-1]

    def to_list(self) -> list[dict[str, object]]:
        return [event.to_dict() for event in self.events]