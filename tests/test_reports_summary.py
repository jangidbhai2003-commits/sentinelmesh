from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.incidents.dedupe import IncidentFingerprint
from sentinelmesh.incidents.lifecycle import Incident
from sentinelmesh.incidents.severity import IncidentSeverity
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.reports.summary import build_incident_report, build_reliability_report, empty_reliability_report
from sentinelmesh.rules.conditions import ConditionOperator, ConditionTarget, RuleCondition
from sentinelmesh.rules.engine import RuleEngine
from sentinelmesh.rules.policy import RulePolicy, RuleScope


def now(minute: int = 0):
    return datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc)


def event(service: str, severity: EventSeverity = EventSeverity.CRITICAL) -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service=service,
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=now(),
        severity=severity,
        summary=f"{service} alert",
    )


def policy() -> RulePolicy:
    return RulePolicy.create(
        name="Critical event",
        scope=RuleScope.EVENT,
        conditions=(
            RuleCondition(
                target=ConditionTarget.EVENT_SEVERITY,
                operator=ConditionOperator.EQUALS,
                expected="critical",
            ),
        ),
    )


def incident(service: str = "payments-api") -> Incident:
    base_event = event(service)
    evaluation = RuleEngine([policy()]).evaluate_event(base_event)[0]
    fingerprint = IncidentFingerprint.from_event_and_rule(event=base_event, evaluation=evaluation)

    return Incident.open(
        fingerprint=fingerprint,
        title=f"{service} incident",
        severity=IncidentSeverity.HIGH,
        actor="system",
        now=now(),
    )


def test_build_incident_report_counts_status_and_severity():
    first = incident("payments-api")
    second = incident("orders-api").resolve(actor="alice", now=now(5))

    report = build_incident_report([first, second])

    assert report.total_incidents == 2
    assert report.by_status == {"open": 1, "resolved": 1}
    assert report.by_severity == {"high": 2}
    assert report.open_incidents == 1


def test_build_reliability_report_counts_events_by_service_and_severity():
    report = build_reliability_report(
        events=[
            event("payments-api", EventSeverity.CRITICAL),
            event("payments-api", EventSeverity.WARNING),
            event("orders-api", EventSeverity.ERROR),
        ],
        incidents=[incident("payments-api")],
    )

    payload = report.to_dict()

    assert payload["total_events"] == 3
    assert payload["by_service"] == {"orders-api": 1, "payments-api": 2}
    assert payload["by_event_severity"] == {"critical": 1, "error": 1, "warning": 1}
    assert payload["incident_report"]["open_incidents"] == 1


def test_empty_reliability_report_has_stable_sections():
    report = empty_reliability_report().to_dict()

    assert report["total_events"] == 0
    assert "alert" in report["by_event_kind"]
    assert "critical" in report["by_event_severity"]
    assert report["incident_report"]["total_incidents"] == 0


def test_report_rejects_non_event_values():
    with pytest.raises(ValidationError):
        build_reliability_report(events=["bad"], incidents=())  # type: ignore[list-item]


def test_report_rejects_non_incident_values():
    with pytest.raises(ValidationError):
        build_incident_report(["bad"])  # type: ignore[list-item]