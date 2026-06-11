from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.metrics.aggregations import BucketSummary, summarize_bucket
from sentinelmesh.metrics.windows import MetricBucket


class ConditionOperator(str, Enum):
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    CONTAINS = "contains"
    GREATER_THAN = "greater_than"
    GREATER_THAN_OR_EQUAL = "greater_than_or_equal"
    LESS_THAN = "less_than"
    LESS_THAN_OR_EQUAL = "less_than_or_equal"
    EXISTS = "exists"


class ConditionTarget(str, Enum):
    EVENT_SOURCE = "event.source"
    EVENT_SERVICE = "event.service"
    EVENT_ENVIRONMENT = "event.environment"
    EVENT_KIND = "event.kind"
    EVENT_SEVERITY = "event.severity"
    EVENT_SUMMARY = "event.summary"
    EVENT_TAG = "event.tag"
    EVENT_ATTRIBUTE = "event.attribute"
    METRIC_SAMPLE_COUNT = "metric.sample_count"
    METRIC_TOTAL = "metric.total"
    METRIC_AVERAGE = "metric.average"
    METRIC_MINIMUM = "metric.minimum"
    METRIC_MAXIMUM = "metric.maximum"
    METRIC_P95 = "metric.p95"


@dataclass(frozen=True, slots=True)
class RuleCondition:
    """One condition that can be evaluated against an event or metric bucket."""

    target: ConditionTarget
    operator: ConditionOperator
    expected: Any = None
    key: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.target, ConditionTarget):
            raise ValidationError("condition target must be a ConditionTarget")

        if not isinstance(self.operator, ConditionOperator):
            raise ValidationError("condition operator must be a ConditionOperator")

        if self.target in {ConditionTarget.EVENT_TAG, ConditionTarget.EVENT_ATTRIBUTE}:
            if not isinstance(self.key, str) or not self.key.strip():
                raise ValidationError("tag and attribute conditions require a key")
            object.__setattr__(self, "key", self.key.strip())

        if self.operator is ConditionOperator.EXISTS and self.expected is not None:
            raise ValidationError("exists conditions must not define expected")

        if self.operator is not ConditionOperator.EXISTS and self.expected is None:
            raise ValidationError("non-exists conditions require expected")

    def matches_event(self, event: EventEnvelope) -> bool:
        if not isinstance(event, EventEnvelope):
            raise ValidationError("event conditions require an EventEnvelope")

        actual = self._event_value(event)
        return compare_condition(actual, self.operator, self.expected)

    def matches_bucket(self, bucket: MetricBucket) -> bool:
        if not isinstance(bucket, MetricBucket):
            raise ValidationError("metric conditions require a MetricBucket")

        summary = summarize_bucket(bucket)
        actual = self._metric_value(summary)
        return compare_condition(actual, self.operator, self.expected)

    def _event_value(self, event: EventEnvelope) -> Any:
        if self.target is ConditionTarget.EVENT_SOURCE:
            return event.source

        if self.target is ConditionTarget.EVENT_SERVICE:
            return event.service

        if self.target is ConditionTarget.EVENT_ENVIRONMENT:
            return event.environment

        if self.target is ConditionTarget.EVENT_KIND:
            return event.kind.value

        if self.target is ConditionTarget.EVENT_SEVERITY:
            return event.severity.value

        if self.target is ConditionTarget.EVENT_SUMMARY:
            return event.summary

        if self.target is ConditionTarget.EVENT_TAG:
            return event.tags.get(self.key or "")

        if self.target is ConditionTarget.EVENT_ATTRIBUTE:
            return event.attributes.get(self.key or "")

        raise ValidationError(f"condition target {self.target.value} is not valid for events")

    def _metric_value(self, summary: BucketSummary) -> Any:
        if self.target is ConditionTarget.METRIC_SAMPLE_COUNT:
            return summary.sample_count

        if self.target is ConditionTarget.METRIC_TOTAL:
            return summary.total

        if self.target is ConditionTarget.METRIC_AVERAGE:
            return summary.average

        if self.target is ConditionTarget.METRIC_MINIMUM:
            return summary.minimum

        if self.target is ConditionTarget.METRIC_MAXIMUM:
            return summary.maximum

        if self.target is ConditionTarget.METRIC_P95:
            return summary.p95

        raise ValidationError(f"condition target {self.target.value} is not valid for metric buckets")


def compare_condition(actual: Any, operator: ConditionOperator, expected: Any) -> bool:
    """Compare one actual value against a rule operator."""

    if operator is ConditionOperator.EXISTS:
        return actual is not None

    if actual is None:
        return False

    if operator is ConditionOperator.EQUALS:
        return _normalize_scalar(actual) == _normalize_scalar(expected)

    if operator is ConditionOperator.NOT_EQUALS:
        return _normalize_scalar(actual) != _normalize_scalar(expected)

    if operator is ConditionOperator.CONTAINS:
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        return expected.lower() in actual.lower()

    if operator is ConditionOperator.GREATER_THAN:
        return _numeric(actual) > _numeric(expected)

    if operator is ConditionOperator.GREATER_THAN_OR_EQUAL:
        return _numeric(actual) >= _numeric(expected)

    if operator is ConditionOperator.LESS_THAN:
        return _numeric(actual) < _numeric(expected)

    if operator is ConditionOperator.LESS_THAN_OR_EQUAL:
        return _numeric(actual) <= _numeric(expected)

    raise ValidationError(f"unsupported condition operator: {operator}")


def _normalize_scalar(value: Any) -> Any:
    if isinstance(value, EventSeverity | EventKind):
        return value.value
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _numeric(value: Any) -> float:
    if not isinstance(value, int | float):
        raise ValidationError("numeric comparison requires numeric values")
    return float(value)