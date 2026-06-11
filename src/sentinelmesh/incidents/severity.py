from __future__ import annotations

from enum import Enum

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventSeverity


class IncidentSeverity(str, Enum):
    """Public incident severity levels ordered from lowest to highest."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


_SEVERITY_RANK = {
    IncidentSeverity.LOW: 10,
    IncidentSeverity.MEDIUM: 20,
    IncidentSeverity.HIGH: 30,
    IncidentSeverity.CRITICAL: 40,
}


def severity_rank(severity: IncidentSeverity) -> int:
    if not isinstance(severity, IncidentSeverity):
        raise ValidationError("severity must be an IncidentSeverity")

    return _SEVERITY_RANK[severity]


def max_severity(*severities: IncidentSeverity) -> IncidentSeverity:
    """Return the highest severity from one or more incident severities."""
    if not severities:
        raise ValidationError("at least one severity is required")

    for severity in severities:
        if not isinstance(severity, IncidentSeverity):
            raise ValidationError("all severities must be IncidentSeverity values")

    return max(severities, key=severity_rank)


def from_event_severity(severity: EventSeverity) -> IncidentSeverity:
    """Map event severity into incident severity."""
    if not isinstance(severity, EventSeverity):
        raise ValidationError("event severity must be an EventSeverity")

    mapping = {
        EventSeverity.INFO: IncidentSeverity.LOW,
        EventSeverity.WARNING: IncidentSeverity.MEDIUM,
        EventSeverity.ERROR: IncidentSeverity.HIGH,
        EventSeverity.CRITICAL: IncidentSeverity.CRITICAL,
    }

    return mapping[severity]


def should_escalate(current: IncidentSeverity, incoming: IncidentSeverity) -> bool:
    """Return whether an incoming severity should escalate an incident."""
    return severity_rank(incoming) > severity_rank(current)