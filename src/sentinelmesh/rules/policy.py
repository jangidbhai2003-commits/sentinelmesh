from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.ids import StableId, fingerprint, slugify
from sentinelmesh.rules.conditions import RuleCondition


class ConditionGroupMode(str, Enum):
    ALL = "all"
    ANY = "any"


class RuleScope(str, Enum):
    EVENT = "event"
    METRIC = "metric"


@dataclass(frozen=True, slots=True)
class RulePolicy:
    """A named rule policy made of one or more conditions."""

    rule_id: StableId
    name: str
    scope: RuleScope
    conditions: tuple[RuleCondition, ...]
    group_mode: ConditionGroupMode = ConditionGroupMode.ALL
    enabled: bool = True
    description: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.rule_id, StableId):
            raise ValidationError("rule_id must be a StableId")

        if not isinstance(self.name, str) or not self.name.strip():
            raise ValidationError("rule name must be a non-empty string")

        if not isinstance(self.scope, RuleScope):
            raise ValidationError("rule scope must be a RuleScope")

        if not isinstance(self.group_mode, ConditionGroupMode):
            raise ValidationError("condition group mode must be a ConditionGroupMode")

        if not self.conditions:
            raise ValidationError("rule policy requires at least one condition")

        for condition in self.conditions:
            if not isinstance(condition, RuleCondition):
                raise ValidationError("rule conditions must be RuleCondition values")

        if not isinstance(self.enabled, bool):
            raise ValidationError("enabled must be a boolean")

        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "description", self.description.strip())

    @classmethod
    def create(
        cls,
        *,
        name: str,
        scope: RuleScope,
        conditions: tuple[RuleCondition, ...],
        group_mode: ConditionGroupMode = ConditionGroupMode.ALL,
        enabled: bool = True,
        description: str = "",
    ) -> "RulePolicy":
        normalized_name = slugify([name])
        rule_id = fingerprint(
            [
                normalized_name,
                scope.value,
                group_mode.value,
                str(len(conditions)),
            ],
            prefix="rule",
        )

        return cls(
            rule_id=rule_id,
            name=name,
            scope=scope,
            conditions=conditions,
            group_mode=group_mode,
            enabled=enabled,
            description=description,
        )

    def disabled_copy(self) -> "RulePolicy":
        return RulePolicy(
            rule_id=self.rule_id,
            name=self.name,
            scope=self.scope,
            conditions=self.conditions,
            group_mode=self.group_mode,
            enabled=False,
            description=self.description,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": str(self.rule_id),
            "name": self.name,
            "scope": self.scope.value,
            "group_mode": self.group_mode.value,
            "enabled": self.enabled,
            "description": self.description,
            "condition_count": len(self.conditions),
        }