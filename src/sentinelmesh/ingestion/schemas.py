from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sentinelmesh.core.clock import parse_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventKind, EventSeverity


@dataclass(frozen=True, slots=True)
class RawEvent:
    """Raw event payload before source-specific normalization."""

    source: str
    payload: dict[str, Any]

    def __post_init__(self) -> None:
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValidationError("raw event source must be a non-empty string")

        if not isinstance(self.payload, dict):
            raise ValidationError("raw event payload must be a dictionary")

        object.__setattr__(self, "source", self.source.strip())


@dataclass(frozen=True, slots=True)
class NormalizedPayload:
    """Intermediate payload used before creating an EventEnvelope."""

    source: str
    service: str
    environment: str
    kind: EventKind
    observed_at: datetime
    severity: EventSeverity
    summary: str
    attributes: dict[str, Any] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_mapping(
        cls,
        *,
        source: str,
        payload: dict[str, Any],
        kind: EventKind,
        timestamp_field: str,
        service_field: str = "service",
        environment_field: str = "environment",
        summary_field: str = "summary",
        severity_field: str = "severity",
        attributes: dict[str, Any] | None = None,
        tags: dict[str, str] | None = None,
    ) -> "NormalizedPayload":
        required_fields = [
            timestamp_field,
            service_field,
            environment_field,
            summary_field,
            severity_field,
        ]

        for field_name in required_fields:
            if field_name not in payload:
                raise ValidationError(f"missing required field: {field_name}")

        return cls(
            source=require_text(source, "source"),
            service=require_text(payload[service_field], service_field),
            environment=require_text(payload[environment_field], environment_field),
            kind=kind,
            observed_at=parse_rfc3339(require_text(payload[timestamp_field], timestamp_field)),
            severity=parse_severity(payload[severity_field]),
            summary=require_text(payload[summary_field], summary_field),
            attributes=attributes or {},
            tags=tags or {},
        )


def require_text(value: Any, field_name: str) -> str:
    """Return a stripped string or raise a validation error."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} must be a non-empty string")

    return value.strip()


def parse_severity(value: Any) -> EventSeverity:
    """Parse severity names used by external systems."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("severity must be a non-empty string")

    normalized = value.strip().lower()

    aliases = {
        "debug": EventSeverity.INFO,
        "notice": EventSeverity.INFO,
        "info": EventSeverity.INFO,
        "warn": EventSeverity.WARNING,
        "warning": EventSeverity.WARNING,
        "err": EventSeverity.ERROR,
        "error": EventSeverity.ERROR,
        "fatal": EventSeverity.CRITICAL,
        "critical": EventSeverity.CRITICAL,
        "page": EventSeverity.CRITICAL,
    }

    if normalized not in aliases:
        raise ValidationError(f"unsupported severity: {value}")

    return aliases[normalized]


def extract_tags(payload: dict[str, Any], field_name: str = "tags") -> dict[str, str]:
    """Extract public string tags from a raw payload."""
    raw_tags = payload.get(field_name, {})

    if raw_tags is None:
        return {}

    if not isinstance(raw_tags, dict):
        raise ValidationError(f"{field_name} must be a dictionary")

    tags: dict[str, str] = {}

    for key, value in raw_tags.items():
        if not isinstance(key, str) or not key.strip():
            raise ValidationError("tag keys must be non-empty strings")

        if value is None:
            continue

        tags[key.strip()] = str(value).strip()

    return tags


def extract_attributes(payload: dict[str, Any], *, exclude: set[str]) -> dict[str, Any]:
    """Return payload fields that were not consumed by normalization."""
    attributes: dict[str, Any] = {}

    for key, value in payload.items():
        if key in exclude:
            continue
        attributes[key] = value

    return attributes