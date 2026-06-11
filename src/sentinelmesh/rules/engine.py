from __future__ import annotations

from dataclasses import dataclass

from sentinelmesh.core.clock import format_rfc3339, utc_now
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope
from sentinelmesh.metrics.windows import MetricBucket
from sentinelmesh.rules.policy import ConditionGroupMode, RulePolicy, RuleScope


@dataclass(frozen=True, slots=True)
class RuleEvaluation:
    """Result of evaluating one rule policy."""

    rule: RulePolicy
    matched: bool
    reason: str
    evaluated_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": str(self.rule.rule_id),
            "rule_name": self.rule.name,
            "matched": self.matched,
            "reason": self.reason,
            "evaluated_at": self.evaluated_at,
        }


class RuleEngine:
    """Evaluate rule policies against normalized events or metric buckets."""

    def __init__(self, policies: tuple[RulePolicy, ...] | list[RulePolicy]) -> None:
        if not isinstance(policies, tuple | list):
            raise ValidationError("policies must be a list or tuple")

        for policy in policies:
            if not isinstance(policy, RulePolicy):
                raise ValidationError("policies must contain RulePolicy values")

        self._policies = tuple(policies)

    def policies(self) -> tuple[RulePolicy, ...]:
        return self._policies

    def evaluate_event(self, event: EventEnvelope) -> tuple[RuleEvaluation, ...]:
        if not isinstance(event, EventEnvelope):
            raise ValidationError("event evaluation requires an EventEnvelope")

        policies = [policy for policy in self._policies if policy.scope is RuleScope.EVENT]
        return tuple(self._evaluate_policy(policy, event=event, bucket=None) for policy in policies)

    def evaluate_metric_bucket(self, bucket: MetricBucket) -> tuple[RuleEvaluation, ...]:
        if not isinstance(bucket, MetricBucket):
            raise ValidationError("metric evaluation requires a MetricBucket")

        policies = [policy for policy in self._policies if policy.scope is RuleScope.METRIC]
        return tuple(self._evaluate_policy(policy, event=None, bucket=bucket) for policy in policies)

    def matching_event_rules(self, event: EventEnvelope) -> tuple[RuleEvaluation, ...]:
        return tuple(result for result in self.evaluate_event(event) if result.matched)

    def matching_metric_rules(self, bucket: MetricBucket) -> tuple[RuleEvaluation, ...]:
        return tuple(result for result in self.evaluate_metric_bucket(bucket) if result.matched)

    def _evaluate_policy(
        self,
        policy: RulePolicy,
        *,
        event: EventEnvelope | None,
        bucket: MetricBucket | None,
    ) -> RuleEvaluation:
        if not policy.enabled:
            return RuleEvaluation(
                rule=policy,
                matched=False,
                reason="rule disabled",
                evaluated_at=format_rfc3339(utc_now()),
            )

        condition_results = []

        for condition in policy.conditions:
            if policy.scope is RuleScope.EVENT:
                if event is None:
                    raise ValidationError("event rule requires an event")
                condition_results.append(condition.matches_event(event))
            elif policy.scope is RuleScope.METRIC:
                if bucket is None:
                    raise ValidationError("metric rule requires a bucket")
                condition_results.append(condition.matches_bucket(bucket))
            else:
                raise ValidationError("unsupported rule scope")

        if policy.group_mode is ConditionGroupMode.ALL:
            matched = all(condition_results)
            reason = "all conditions matched" if matched else "at least one condition failed"
        elif policy.group_mode is ConditionGroupMode.ANY:
            matched = any(condition_results)
            reason = "at least one condition matched" if matched else "no conditions matched"
        else:
            raise ValidationError("unsupported condition group mode")

        return RuleEvaluation(
            rule=policy,
            matched=matched,
            reason=reason,
            evaluated_at=format_rfc3339(utc_now()),
        )