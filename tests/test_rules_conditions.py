from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.metrics.series import MetricSample
from sentinelmesh.metrics.windows import FixedWindowSpec, bucket_samples
from sentinelmesh.rules.conditions import (
    ConditionOperator,
    ConditionTarget,
    RuleCondition,
    compare_condition,
)


def event() -> EventEnvelope:
    return EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc),
        severity=EventSeverity.CRITICAL,
        summary="High latency in checkout path",
        attributes={"runbook": "latency-guide"},
        tags={"region": "ap-south-1"},
    )


def bucket():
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
            observed_at=datetime(2026, 6, 9, 10, 0, 20, tzinfo=timezone.utc),
            value=250,
            unit="ms",
        ),
    ]
    return bucket_samples(samples, FixedWindowSpec(width_seconds=60))[0]


def test_event_condition_matches_service():
    condition = RuleCondition(
        target=ConditionTarget.EVENT_SERVICE,
        operator=ConditionOperator.EQUALS,
        expected="payments-api",
    )

    assert condition.matches_event(event())


def test_event_condition_matches_summary_contains_case_insensitive_text():
    condition = RuleCondition(
        target=ConditionTarget.EVENT_SUMMARY,
        operator=ConditionOperator.CONTAINS,
        expected="CHECKOUT",
    )

    assert condition.matches_event(event())


def test_event_condition_matches_tag_by_key():
    condition = RuleCondition(
        target=ConditionTarget.EVENT_TAG,
        operator=ConditionOperator.EQUALS,
        key="region",
        expected="ap-south-1",
    )

    assert condition.matches_event(event())


def test_event_condition_checks_attribute_existence():
    condition = RuleCondition(
        target=ConditionTarget.EVENT_ATTRIBUTE,
        operator=ConditionOperator.EXISTS,
        key="runbook",
    )

    assert condition.matches_event(event())


def test_condition_rejects_tag_target_without_key():
    with pytest.raises(ValidationError):
        RuleCondition(
            target=ConditionTarget.EVENT_TAG,
            operator=ConditionOperator.EQUALS,
            expected="prod",
        )


def test_condition_rejects_expected_value_for_exists_operator():
    with pytest.raises(ValidationError):
        RuleCondition(
            target=ConditionTarget.EVENT_TAG,
            operator=ConditionOperator.EXISTS,
            key="region",
            expected="ap-south-1",
        )


def test_metric_condition_matches_average_threshold():
    condition = RuleCondition(
        target=ConditionTarget.METRIC_AVERAGE,
        operator=ConditionOperator.GREATER_THAN,
        expected=150,
    )

    assert condition.matches_bucket(bucket())


def test_metric_condition_matches_sample_count():
    condition = RuleCondition(
        target=ConditionTarget.METRIC_SAMPLE_COUNT,
        operator=ConditionOperator.GREATER_THAN_OR_EQUAL,
        expected=2,
    )

    assert condition.matches_bucket(bucket())


def test_metric_condition_rejects_event_target_for_bucket():
    condition = RuleCondition(
        target=ConditionTarget.EVENT_SERVICE,
        operator=ConditionOperator.EQUALS,
        expected="payments-api",
    )

    with pytest.raises(ValidationError):
        condition.matches_bucket(bucket())


def test_compare_condition_supports_not_equals():
    assert compare_condition("prod", ConditionOperator.NOT_EQUALS, "staging")


def test_compare_condition_returns_false_for_missing_actual_value():
    assert not compare_condition(None, ConditionOperator.EQUALS, "prod")


def test_compare_condition_rejects_non_numeric_threshold_comparison():
    with pytest.raises(ValidationError):
        compare_condition("slow", ConditionOperator.GREATER_THAN, 10)