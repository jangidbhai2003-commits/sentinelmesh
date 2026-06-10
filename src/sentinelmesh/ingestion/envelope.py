from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from sentinelmesh.core.clock import ensure_utc, format_rfc3339, parse_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.ids import StableId, fingerprint, is_valid_slug, slugify


class EventKind(str, Enum):
    METRIC = "metric"
    LOG = "log"
    TRACE = "trace"
    HEALTH = "health"
    ALERT = "alert"


class EventSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    """Normalized observability event used by the rest of the system."""

    event_id: StableId
    source: str
    service: str
    environment: str
    kind: EventKind
    observed_at: datetime
    severity: EventSeverity
    summary: str
    attributes: dict[str, Any] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.event_id, StableId):
            raise ValidationError("event_id must be a StableId")

        if not is_valid_slug(self.source):
            raise ValidationError("source must be a stable slug")

        if not is_valid_slug(self.service):
            raise ValidationError("service must be a stable slug")

        if not is_valid_slug(self.environment):
            raise ValidationError("environment must be a stable slug")

        if not isinstance(self.kind, EventKind):
            raise ValidationError("kind must be an EventKind")

        if not isinstance(self.severity, EventSeverity):
            raise ValidationError("severity must be an EventSeverity")

        normalized_time = ensure_utc(self.observed_at)
        object.__setattr__(self, "observed_at", normalized_time)

        if not isinstance(self.summary, str) or not self.summary.strip():
            raise ValidationError("summary must be a non-empty string")

        object.__setattr__(self, "summary", self.summary.strip())

        if not isinstance(self.attributes, dict):
            raise ValidationError("attributes must be a dictionary")

        if not isinstance(self.tags, dict):
            raise ValidationError("tags must be a dictionary")

        normalized_tags: dict[str, str] = {}
        for key, value in self.tags.items():
            if not isinstance(key, str) or not key.strip():
                raise ValidationError("tag keys must be non-empty strings")
            if not isinstance(value, str):
                raise ValidationError("tag values must be strings")
            normalized_tags[key.strip()] = value.strip()

        object.__setattr__(self, "tags", normalized_tags)

    @classmethod
    def create(
        cls,
        *,
        source: str,
        service: str,
        environment: str,
        kind: EventKind,
        observed_at: datetime,
        severity: EventSeverity,
        summary: str,
        attributes: dict[str, Any] | None = None,
        tags: dict[str, str] | None = None,
    ) -> "EventEnvelope":
        """Create an envelope with a deterministic event identifier."""
        normalized_time = ensure_utc(observed_at)
        normalized_source = slugify([source])
        normalized_service = slugify([service])
        normalized_environment = slugify([environment])
        normalized_summary = summary.strip() if isinstance(summary, str) else summary

        event_id = fingerprint(
            [
                normalized_source,
                normalized_service,
                normalized_environment,
                kind.value,
                format_rfc3339(normalized_time),
                severity.value,
                normalized_summary,
            ],
            prefix="evt",
        )

        return cls(
            event_id=event_id,
            source=normalized_source,
            service=normalized_service,
            environment=normalized_environment,
            kind=kind,
            observed_at=normalized_time,
            severity=severity,
            summary=summary,
            attributes=attributes or {},
            tags=tags or {},
        )

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "EventEnvelope":
        """Create an envelope from a serialized public dictionary."""
        required = {
            "event_id",
            "source",
            "service",
            "environment",
            "kind",
            "observed_at",
            "severity",
            "summary",
            "attributes",
            "tags",
        }

        missing = required.difference(payload)
        if missing:
            raise ValidationError(f"missing event envelope fields: {sorted(missing)}")

        return cls(
            event_id=StableId(payload["event_id"]),
            source=payload["source"],
            service=payload["service"],
            environment=payload["environment"],
            kind=EventKind(payload["kind"]),
            observed_at=parse_rfc3339(payload["observed_at"]),
            severity=EventSeverity(payload["severity"]),
            summary=payload["summary"],
            attributes=dict(payload["attributes"]),
            tags=dict(payload["tags"]),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the envelope into a stable public dictionary."""
        return {
            "event_id": str(self.event_id),
            "source": self.source,
            "service": self.service,
            "environment": self.environment,
            "kind": self.kind.value,
            "observed_at": format_rfc3339(self.observed_at),
            "severity": self.severity.value,
            "summary": self.summary,
            "attributes": dict(self.attributes),
            "tags": dict(self.tags),
        }

    def dedupe_basis(self) -> tuple[str, str, str, str, str]:
        """Return fields that identify logically similar events."""
        return (
            self.source,
            self.service,
            self.environment,
            self.kind.value,
            self.summary,
        )

    def with_severity(self, severity: EventSeverity) -> "EventEnvelope":
        """Return a copy of this envelope with a different severity."""
        return EventEnvelope.create(
            source=self.source,
            service=self.service,
            environment=self.environment,
            kind=self.kind,
            observed_at=self.observed_at,
            severity=severity,
            summary=self.summary,
            attributes=dict(self.attributes),
            tags=dict(self.tags),
        )