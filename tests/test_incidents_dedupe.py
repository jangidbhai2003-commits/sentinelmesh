from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.incidents.dedupe import IncidentFingerprint
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.rules.conditions import ConditionOperator, ConditionTarget, RuleCondition
from sentinelmesh.rules.engine import RuleEngine
from sentinelmesh.rules.policy import RulePolicy, RuleScope


def event(summary: str = "High latency") -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc),
        severity=EventSeverity.CRITICAL,
        summary=summary,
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


def matched_evaluation():
    return RuleEngine([policy()]).evaluate_event(event())[0]


def test_fingerprint_is_stable_for_same_event_and_rule():
    first = IncidentFingerprint.from_event_and_rule(
        event=event(),
        evaluation=matched_evaluation(),
    )
    second = IncidentFingerprint.from_event_and_rule(
        event=event(),
        evaluation=matched_evaluation(),
    )

    assert first.fingerprint_id == second.fingerprint_id
    assert first.matches(second)


def test_fingerprint_changes_when_dedupe_basis_changes():
    first = IncidentFingerprint.from_event_and_rule(
        event=event("High latency"),
        evaluation=matched_evaluation(),
    )
    second = IncidentFingerprint.from_event_and_rule(
        event=event("High error rate"),
        evaluation=matched_evaluation(),
    )

    assert first.fingerprint_id != second.fingerprint_id


def test_fingerprint_window_accepts_event_inside_window():
    fingerprint = IncidentFingerprint.from_event_and_rule(
        event=event(),
        evaluation=matched_evaluation(),
    )

    assert fingerprint.within_window(
        datetime(2026, 6, 9, 10, 5, tzinfo=timezone.utc),
        window_seconds=600,
    )


def test_fingerprint_window_rejects_event_after_window():
    fingerprint = IncidentFingerprint.from_event_and_rule(
        event=event(),
        evaluation=matched_evaluation(),
    )

    assert not fingerprint.within_window(
        datetime(2026, 6, 9, 10, 30, tzinfo=timezone.utc),
        window_seconds=600,
    )


def test_fingerprint_to_dict_uses_public_shape():
    fingerprint = IncidentFingerprint.from_event_and_rule(
        event=event(),
        evaluation=matched_evaluation(),
    )

    payload = fingerprint.to_dict()

    assert payload["source"] == "prometheus"
    assert payload["service"] == "payments-api"
    assert payload["environment"] == "prod"
    assert payload["rule_id"] == str(policy().rule_id)
    assert "fingerprint_id" in payload
    assert "first_seen_at" in payload


def test_fingerprint_rejects_invalid_comparison_value():
    fingerprint = IncidentFingerprint.from_event_and_rule(
        event=event(),
        evaluation=matched_evaluation(),
    )

    with pytest.raises(ValidationError):
        fingerprint.matches("bad")  # type: ignore[arg-type]