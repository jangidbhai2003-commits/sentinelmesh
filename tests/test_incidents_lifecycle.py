from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.incidents.dedupe import IncidentFingerprint
from sentinelmesh.incidents.lifecycle import Incident, IncidentStatus, fingerprint_from_group
from sentinelmesh.incidents.severity import IncidentSeverity
from sentinelmesh.incidents.timeline import IncidentAction, IncidentTimeline, TimelineEvent
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.rules.conditions import ConditionOperator, ConditionTarget, RuleCondition
from sentinelmesh.rules.engine import RuleEngine
from sentinelmesh.rules.policy import RulePolicy, RuleScope


def now(minute: int = 0):
    return datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc)


def event() -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=now(0),
        severity=EventSeverity.CRITICAL,
        summary="High latency",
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


def fingerprint() -> IncidentFingerprint:
    evaluation = RuleEngine([policy()]).evaluate_event(event())[0]
    return IncidentFingerprint.from_event_and_rule(event=event(), evaluation=evaluation)


def incident() -> Incident:
    return Incident.open(
        fingerprint=fingerprint(),
        title="Payments API latency",
        severity=IncidentSeverity.HIGH,
        actor="system",
        now=now(0),
    )


def test_timeline_append_orders_events_by_sequence():
    timeline = IncidentTimeline()
    timeline = timeline.append(
        action=IncidentAction.CREATED,
        occurred_at=now(0),
        actor="system",
        note="created",
    )
    timeline = timeline.append(
        action=IncidentAction.ANNOTATED,
        occurred_at=now(1),
        actor="alice",
        note="investigating",
    )

    assert [event.sequence for event in timeline.events] == [1, 2]
    assert timeline.latest().action is IncidentAction.ANNOTATED


def test_timeline_event_rejects_empty_note():
    with pytest.raises(ValidationError):
        TimelineEvent.create(
            action=IncidentAction.CREATED,
            occurred_at=now(0),
            actor="system",
            note=" ",
            sequence=1,
        )


def test_incident_open_creates_initial_timeline_event():
    opened = incident()

    assert opened.status is IncidentStatus.OPEN
    assert opened.timeline.events[0].action is IncidentAction.CREATED
    assert opened.timeline.events[0].actor == "system"


def test_incident_acknowledge_moves_to_acknowledged():
    acknowledged = incident().acknowledge(actor="alice", now=now(1))

    assert acknowledged.status is IncidentStatus.ACKNOWLEDGED
    assert acknowledged.timeline.latest().action is IncidentAction.ACKNOWLEDGED


def test_incident_resolve_moves_to_resolved():
    resolved = incident().resolve(actor="alice", now=now(2))

    assert resolved.status is IncidentStatus.RESOLVED
    assert resolved.timeline.latest().action is IncidentAction.RESOLVED


def test_resolved_incident_can_be_reopened():
    reopened = incident().resolve(actor="alice", now=now(2)).reopen(actor="bob", now=now(3))

    assert reopened.status is IncidentStatus.OPEN
    assert reopened.timeline.latest().action is IncidentAction.REOPENED


def test_open_incident_cannot_be_reopened():
    with pytest.raises(ValidationError):
        incident().reopen(actor="bob", now=now(3))


def test_resolved_incident_cannot_be_acknowledged():
    resolved = incident().resolve(actor="alice", now=now(2))

    with pytest.raises(ValidationError):
        resolved.acknowledge(actor="bob", now=now(3))


def test_incident_escalates_when_incoming_severity_is_higher():
    escalated = incident().apply_incoming_severity(
        incoming=IncidentSeverity.CRITICAL,
        actor="system",
        now=now(4),
    )

    assert escalated.severity is IncidentSeverity.CRITICAL
    assert escalated.timeline.latest().action is IncidentAction.ESCALATED


def test_incident_does_not_add_escalation_event_for_lower_severity():
    current = incident()
    unchanged = current.apply_incoming_severity(
        incoming=IncidentSeverity.MEDIUM,
        actor="system",
        now=now(4),
    )

    assert unchanged.severity is IncidentSeverity.HIGH
    assert len(unchanged.timeline.events) == len(current.timeline.events)


def test_incident_annotation_adds_timeline_event():
    annotated = incident().annotate(actor="alice", now=now(5), note="checking database saturation")

    assert annotated.timeline.latest().action is IncidentAction.ANNOTATED
    assert annotated.timeline.latest().note == "checking database saturation"


def test_incident_to_dict_uses_public_shape():
    payload = incident().to_dict()

    assert payload["title"] == "Payments API latency"
    assert payload["severity"] == "high"
    assert payload["status"] == "open"
    assert "incident_id" in payload
    assert "fingerprint_id" in payload
    assert len(payload["timeline"]) == 1


def test_fingerprint_from_group_is_stable():
    first = fingerprint_from_group(fingerprint())
    second = fingerprint_from_group(fingerprint())

    assert first == second