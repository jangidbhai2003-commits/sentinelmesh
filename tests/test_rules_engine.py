from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.metrics.series import MetricSample
from sentinelmesh.metrics.windows import FixedWindowSpec, bucket_samples
from sentinelmesh.rules.compiler import compile_condition, compile_policies, compile_policy
from sentinelmesh.rules.conditions import ConditionOperator, ConditionTarget, RuleCondition
from sentinelmesh.rules.engine import RuleEngine
from sentinelmesh.rules.policy import ConditionGroupMode, RulePolicy, RuleScope


def event(severity: EventSeverity = EventSeverity.CRITICAL) -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc),
        severity=severity,
        summary="High latency in checkout",
        tags={"region": "ap-south-1"},
    )


def metric_bucket():
    samples = [
        MetricSample(
            name="latency-ms",
            service="payments-api",
            environment="prod",
            observed_at=datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc),
            value=100,
            unit="ms",
        ),
        MetricSample(
            name="latency-ms",
            service="payments-api",
            environment="prod",
            observed_at=datetime(2026, 6, 9, 10, 0, 30, tzinfo=timezone.utc),
            value=300,
            unit="ms",
        ),
    ]
    return bucket_samples(samples, FixedWindowSpec(width_seconds=60))[0]


def critical_event_policy() -> RulePolicy:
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


def test_compile_condition_from_dictionary():
    condition = compile_condition(
        {
            "target": "event.severity",
            "operator": "equals",
            "expected": "critical",
        }
    )

    assert condition.target is ConditionTarget.EVENT_SEVERITY
    assert condition.operator is ConditionOperator.EQUALS
    assert condition.expected == "critical"


def test_compile_policy_from_dictionary():
    policy = compile_policy(
        {
            "name": "Critical payment alert",
            "scope": "event",
            "group_mode": "all",
            "conditions": [
                {
                    "target": "event.service",
                    "operator": "equals",
                    "expected": "payments-api",
                }
            ],
        }
    )

    assert policy.scope is RuleScope.EVENT
    assert len(policy.conditions) == 1


def test_compile_policies_rejects_non_list_value():
    with pytest.raises(ValidationError):
        compile_policies({"bad": "value"})  # type: ignore[arg-type]


def test_rule_engine_matches_event_policy():
    engine = RuleEngine([critical_event_policy()])

    results = engine.evaluate_event(event())

    assert len(results) == 1
    assert results[0].matched
    assert results[0].reason == "all conditions matched"


def test_rule_engine_returns_no_match_for_failed_event_policy():
    engine = RuleEngine([critical_event_policy()])

    results = engine.evaluate_event(event(EventSeverity.WARNING))

    assert len(results) == 1
    assert not results[0].matched
    assert results[0].reason == "at least one condition failed"


def test_rule_engine_uses_any_group_mode():
    policy = RulePolicy.create(
        name="Payment event partial match",
        scope=RuleScope.EVENT,
        group_mode=ConditionGroupMode.ANY,
        conditions=(
            RuleCondition(
                target=ConditionTarget.EVENT_SERVICE,
                operator=ConditionOperator.EQUALS,
                expected="orders-api",
            ),
            RuleCondition(
                target=ConditionTarget.EVENT_ENVIRONMENT,
                operator=ConditionOperator.EQUALS,
                expected="prod",
            ),
        ),
    )

    result = RuleEngine([policy]).evaluate_event(event())[0]

    assert result.matched
    assert result.reason == "at least one condition matched"


def test_rule_engine_skips_disabled_policy():
    policy = critical_event_policy().disabled_copy()

    result = RuleEngine([policy]).evaluate_event(event())[0]

    assert not result.matched
    assert result.reason == "rule disabled"


def test_rule_engine_matches_metric_policy():
    policy = RulePolicy.create(
        name="High average latency",
        scope=RuleScope.METRIC,
        conditions=(
            RuleCondition(
                target=ConditionTarget.METRIC_AVERAGE,
                operator=ConditionOperator.GREATER_THAN_OR_EQUAL,
                expected=200,
            ),
        ),
    )

    result = RuleEngine([policy]).evaluate_metric_bucket(metric_bucket())[0]

    assert result.matched


def test_rule_engine_filters_event_and_metric_scopes():
    event_policy = critical_event_policy()
    metric_policy = RulePolicy.create(
        name="High p95 latency",
        scope=RuleScope.METRIC,
        conditions=(
            RuleCondition(
                target=ConditionTarget.METRIC_P95,
                operator=ConditionOperator.GREATER_THAN,
                expected=250,
            ),
        ),
    )

    engine = RuleEngine([event_policy, metric_policy])

    assert len(engine.evaluate_event(event())) == 1
    assert len(engine.evaluate_metric_bucket(metric_bucket())) == 1


def test_matching_event_rules_returns_only_matches():
    engine = RuleEngine([critical_event_policy()])

    matches = engine.matching_event_rules(event())

    assert len(matches) == 1
    assert matches[0].matched


def test_rule_evaluation_to_dict_uses_public_shape():
    result = RuleEngine([critical_event_policy()]).evaluate_event(event())[0]
    payload = result.to_dict()

    assert payload["rule_name"] == "Critical event"
    assert payload["matched"] is True
    assert payload["reason"] == "all conditions matched"
    assert "evaluated_at" in payload


def test_rule_engine_rejects_non_policy_values():
    with pytest.raises(ValidationError):
        RuleEngine(["bad"])  # type: ignore[list-item]


def test_rule_engine_rejects_non_event_input():
    with pytest.raises(ValidationError):
        RuleEngine([critical_event_policy()]).evaluate_event("bad")  # type: ignore[arg-type]