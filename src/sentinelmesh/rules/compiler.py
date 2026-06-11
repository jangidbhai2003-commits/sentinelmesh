from __future__ import annotations

from typing import Any

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.rules.conditions import ConditionOperator, ConditionTarget, RuleCondition
from sentinelmesh.rules.policy import ConditionGroupMode, RulePolicy, RuleScope


def compile_condition(payload: dict[str, Any]) -> RuleCondition:
    """Compile a dictionary into a RuleCondition."""
    if not isinstance(payload, dict):
        raise ValidationError("condition definition must be a dictionary")

    required = {"target", "operator"}
    missing = required.difference(payload)
    if missing:
        raise ValidationError(f"condition definition missing fields: {sorted(missing)}")

    try:
        target = ConditionTarget(payload["target"])
        operator = ConditionOperator(payload["operator"])
    except ValueError as exc:
        raise ValidationError("condition target or operator is not supported") from exc

    return RuleCondition(
        target=target,
        operator=operator,
        expected=payload.get("expected"),
        key=payload.get("key"),
    )


def compile_policy(payload: dict[str, Any]) -> RulePolicy:
    """Compile a dictionary into a RulePolicy."""
    if not isinstance(payload, dict):
        raise ValidationError("rule definition must be a dictionary")

    required = {"name", "scope", "conditions"}
    missing = required.difference(payload)
    if missing:
        raise ValidationError(f"rule definition missing fields: {sorted(missing)}")

    conditions_payload = payload["conditions"]

    if not isinstance(conditions_payload, list):
        raise ValidationError("rule conditions must be a list")

    try:
        scope = RuleScope(payload["scope"])
        group_mode = ConditionGroupMode(payload.get("group_mode", "all"))
    except ValueError as exc:
        raise ValidationError("rule scope or group mode is not supported") from exc

    conditions = tuple(compile_condition(condition) for condition in conditions_payload)

    return RulePolicy.create(
        name=payload["name"],
        scope=scope,
        conditions=conditions,
        group_mode=group_mode,
        enabled=payload.get("enabled", True),
        description=payload.get("description", ""),
    )


def compile_policies(payloads: list[dict[str, Any]]) -> tuple[RulePolicy, ...]:
    """Compile a list of policy dictionaries."""
    if not isinstance(payloads, list):
        raise ValidationError("policy definitions must be a list")

    return tuple(compile_policy(payload) for payload in payloads)