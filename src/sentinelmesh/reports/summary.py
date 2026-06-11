from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from sentinelmesh.core.clock import format_rfc3339, utc_now
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.incidents.lifecycle import Incident, IncidentStatus
from sentinelmesh.incidents.severity import IncidentSeverity
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity


def _count_values(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}

    for value in values:
        counts[value] = counts.get(value, 0) + 1

    return dict(sorted(counts.items()))


@dataclass(frozen=True, slots=True)
class IncidentReport:
    """Summary of incident volume and lifecycle state."""

    total_incidents: int
    by_status: dict[str, int] = field(default_factory=dict)
    by_severity: dict[str, int] = field(default_factory=dict)
    open_incidents: int = 0
    generated_at: str = field(default_factory=lambda: format_rfc3339(utc_now()))

    def to_dict(self) -> dict[str, object]:
        return {
            "total_incidents": self.total_incidents,
            "by_status": dict(self.by_status),
            "by_severity": dict(self.by_severity),
            "open_incidents": self.open_incidents,
            "generated_at": self.generated_at,
        }


@dataclass(frozen=True, slots=True)
class ReliabilityReport:
    """Combined event and incident report for local reliability review."""

    total_events: int
    by_event_kind: dict[str, int] = field(default_factory=dict)
    by_event_severity: dict[str, int] = field(default_factory=dict)
    by_service: dict[str, int] = field(default_factory=dict)
    incident_report: IncidentReport = field(default_factory=lambda: IncidentReport(total_incidents=0))
    generated_at: str = field(default_factory=lambda: format_rfc3339(utc_now()))

    def to_dict(self) -> dict[str, object]:
        return {
            "total_events": self.total_events,
            "by_event_kind": dict(self.by_event_kind),
            "by_event_severity": dict(self.by_event_severity),
            "by_service": dict(self.by_service),
            "incident_report": self.incident_report.to_dict(),
            "generated_at": self.generated_at,
        }


def build_incident_report(incidents: Iterable[Incident]) -> IncidentReport:
    """Build an incident lifecycle summary."""
    incident_list = tuple(incidents)

    for incident in incident_list:
        if not isinstance(incident, Incident):
            raise ValidationError("incident reports require Incident values")

    by_status = _count_values(incident.status.value for incident in incident_list)
    by_severity = _count_values(incident.severity.value for incident in incident_list)
    open_incidents = sum(1 for incident in incident_list if incident.status is not IncidentStatus.RESOLVED)

    return IncidentReport(
        total_incidents=len(incident_list),
        by_status=by_status,
        by_severity=by_severity,
        open_incidents=open_incidents,
    )


def build_reliability_report(
    *,
    events: Iterable[EventEnvelope],
    incidents: Iterable[Incident],
) -> ReliabilityReport:
    """Build a combined reliability report from events and incidents."""
    event_list = tuple(events)

    for event in event_list:
        if not isinstance(event, EventEnvelope):
            raise ValidationError("reliability reports require EventEnvelope values")

    return ReliabilityReport(
        total_events=len(event_list),
        by_event_kind=_count_values(event.kind.value for event in event_list),
        by_event_severity=_count_values(event.severity.value for event in event_list),
        by_service=_count_values(event.service for event in event_list),
        incident_report=build_incident_report(incidents),
    )


def empty_reliability_report() -> ReliabilityReport:
    """Return an empty report with stable public sections."""
    return ReliabilityReport(
        total_events=0,
        by_event_kind={kind.value: 0 for kind in EventKind},
        by_event_severity={severity.value: 0 for severity in EventSeverity},
        by_service={},
        incident_report=IncidentReport(
            total_incidents=0,
            by_status={status.value: 0 for status in IncidentStatus},
            by_severity={severity.value: 0 for severity in IncidentSeverity},
            open_incidents=0,
        ),
    )