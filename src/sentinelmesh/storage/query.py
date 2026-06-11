from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from sentinelmesh.core.clock import ensure_utc, format_rfc3339, parse_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.pagination import clamp_limit
from sentinelmesh.ingestion.envelope import EventKind, EventSeverity


class EventSort(str, Enum):
    """Supported event query sort orders."""

    OBSERVED_AT_ASC = "observed_at_asc"
    OBSERVED_AT_DESC = "observed_at_desc"


@dataclass(frozen=True, slots=True)
class EventCursor:
    """Opaque cursor for stable event pagination."""

    observed_at: datetime
    event_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.event_id, str) or not self.event_id.strip():
            raise ValidationError("cursor event_id must be a non-empty string")

        object.__setattr__(self, "observed_at", ensure_utc(self.observed_at))
        object.__setattr__(self, "event_id", self.event_id.strip())

    def encode(self) -> str:
        payload = {
            "observed_at": format_rfc3339(self.observed_at),
            "event_id": self.event_id,
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii")

    @classmethod
    def decode(cls, value: str) -> "EventCursor":
        if not isinstance(value, str) or not value.strip():
            raise ValidationError("cursor must be a non-empty string")

        try:
            decoded = base64.urlsafe_b64decode(value.encode("ascii"))
            payload = json.loads(decoded.decode("utf-8"))
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise ValidationError("cursor is not valid") from exc

        if not isinstance(payload, dict):
            raise ValidationError("cursor payload must be an object")

        if "observed_at" not in payload or "event_id" not in payload:
            raise ValidationError("cursor payload is missing required fields")

        return cls(
            observed_at=parse_rfc3339(payload["observed_at"]),
            event_id=payload["event_id"],
        )


@dataclass(frozen=True, slots=True)
class EventQuery:
    """Public event query contract used by storage backends."""

    service: str | None = None
    environment: str | None = None
    sources: tuple[str, ...] = ()
    kinds: tuple[EventKind, ...] = ()
    severities: tuple[EventSeverity, ...] = ()
    observed_from: datetime | None = None
    observed_until: datetime | None = None
    tags: dict[str, str] = field(default_factory=dict)
    summary_contains: str | None = None
    sort: EventSort = EventSort.OBSERVED_AT_ASC
    limit: int = 50
    cursor: str | None = None

    def __post_init__(self) -> None:
        if self.service is not None and not self.service.strip():
            raise ValidationError("service filter must not be empty")

        if self.environment is not None and not self.environment.strip():
            raise ValidationError("environment filter must not be empty")

        if not isinstance(self.sort, EventSort):
            raise ValidationError("sort must be an EventSort")

        normalized_limit = clamp_limit(self.limit, default=50, maximum=500)
        object.__setattr__(self, "limit", normalized_limit)

        if self.observed_from is not None:
            object.__setattr__(self, "observed_from", ensure_utc(self.observed_from))

        if self.observed_until is not None:
            object.__setattr__(self, "observed_until", ensure_utc(self.observed_until))

        if self.observed_from and self.observed_until:
            if self.observed_from >= self.observed_until:
                raise ValidationError("observed_from must be earlier than observed_until")

        normalized_tags: dict[str, str] = {}
        for key, value in self.tags.items():
            if not isinstance(key, str) or not key.strip():
                raise ValidationError("tag filter keys must be non-empty strings")
            if not isinstance(value, str):
                raise ValidationError("tag filter values must be strings")
            normalized_tags[key.strip()] = value.strip()

        object.__setattr__(self, "tags", normalized_tags)

        if self.summary_contains is not None:
            if not isinstance(self.summary_contains, str) or not self.summary_contains.strip():
                raise ValidationError("summary_contains must be non-empty when provided")
            object.__setattr__(self, "summary_contains", self.summary_contains.strip().lower())

    def decoded_cursor(self) -> EventCursor | None:
        if self.cursor is None:
            return None
        return EventCursor.decode(self.cursor)

    def to_debug_dict(self) -> dict[str, Any]:
        """Return a readable representation useful in logs and tests."""
        return {
            "service": self.service,
            "environment": self.environment,
            "sources": list(self.sources),
            "kinds": [kind.value for kind in self.kinds],
            "severities": [severity.value for severity in self.severities],
            "observed_from": format_rfc3339(self.observed_from) if self.observed_from else None,
            "observed_until": format_rfc3339(self.observed_until) if self.observed_until else None,
            "tags": dict(self.tags),
            "summary_contains": self.summary_contains,
            "sort": self.sort.value,
            "limit": self.limit,
            "cursor": self.cursor,
        }