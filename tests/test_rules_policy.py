import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.rules.conditions import ConditionOperator, ConditionTarget, RuleCondition
from sentinelmesh.rules.policy import ConditionGroupMode, RulePolicy, RuleScope


def condition() -> RuleCondition:
    return RuleCondition(
        target=ConditionTarget.EVENT_SEVERITY,
        operator=ConditionOperator.EQUALS,
        expected="critical",
    )


def test_rule_policy_create_generates_stable_rule_id():
    first = RulePolicy.create(
        name="Critical payment alert",
        scope=RuleScope.EVENT,
        conditions=(condition(),),
    )
    second = RulePolicy.create(
        name="Critical payment alert",
        scope=RuleScope.EVENT,
        conditions=(condition(),),
    )

    assert first.rule_id == second.rule_id
    assert first.name == "Critical payment alert"


def test_rule_policy_rejects_empty_condition_list():
    with pytest.raises(ValidationError):
        RulePolicy.create(
            name="bad rule",
            scope=RuleScope.EVENT,
            conditions=(),
        )


def test_rule_policy_disabled_copy_preserves_identity():
    policy = RulePolicy.create(
        name="Critical payment alert",
        scope=RuleScope.EVENT,
        conditions=(condition(),),
    )

    disabled = policy.disabled_copy()

    assert disabled.rule_id == policy.rule_id
    assert disabled.enabled is False


def test_rule_policy_to_dict_uses_public_shape():
    policy = RulePolicy.create(
        name="Critical payment alert",
        scope=RuleScope.EVENT,
        conditions=(condition(),),
        group_mode=ConditionGroupMode.ANY,
        description="Match critical event severity",
    )

    assert policy.to_dict() == {
        "rule_id": str(policy.rule_id),
        "name": "Critical payment alert",
        "scope": "event",
        "group_mode": "any",
        "enabled": True,
        "description": "Match critical event severity",
        "condition_count": 1,
    }


def test_rule_policy_rejects_non_boolean_enabled_value():
    with pytest.raises(ValidationError):
        RulePolicy.create(
            name="bad enabled",
            scope=RuleScope.EVENT,
            conditions=(condition(),),
            enabled="yes",  # type: ignore[arg-type]
        )