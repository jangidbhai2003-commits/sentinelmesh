from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sentinelmesh.core.clock import ensure_utc, format_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.ids import StableId, fingerprint
from sentinelmesh.ingestion.envelope import EventEnvelope
from sentinelmesh.rules.engine import RuleEvaluation


@dataclass(frozen=True, slots=True)
class IncidentFingerprint:
    """Stable grouping key for events that should update the same incident."""

    fingerprint_id: StableId
    source: str
    service: str
    environment: str
    rule_id: str
    dedupe_key: str
    first_seen_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.fingerprint_id, StableId):
            raise ValidationError("fingerprint_id must be a StableId")

        for field_name in ("source", "service", "environment", "rule_id", "dedupe_key"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValidationError(f"{field_name} must be a non-empty string")
            object.__setattr__(self, field_name, value.strip())

        object.__setattr__(self, "first_seen_at", ensure_utc(self.first_seen_at))

    @classmethod
    def from_event_and_rule(
        cls,
        *,
        event: EventEnvelope,
        evaluation: RuleEvaluation,
    ) -> "IncidentFingerprint":
        if not isinstance(event, EventEnvelope):
            raise ValidationError("event must be an EventEnvelope")

        if not isinstance(evaluation, RuleEvaluation):
            raise ValidationError("evaluation must be a RuleEvaluation")

        basis = "|".join(event.dedupe_basis())
        rule_id = str(evaluation.rule.rule_id)

        fingerprint_id = fingerprint(
            [
                event.source,
                event.service,
                event.environment,
                rule_id,
                basis,
            ],
            prefix="grp",
        )

        return cls(
            fingerprint_id=fingerprint_id,
            source=event.source,
            service=event.service,
            environment=event.environment,
            rule_id=rule_id,
            dedupe_key=basis,
            first_seen_at=event.observed_at,
        )

    def matches(self, other: "IncidentFingerprint") -> bool:
        if not isinstance(other, IncidentFingerprint):
            raise ValidationError("other must be an IncidentFingerprint")

        return self.fingerprint_id == other.fingerprint_id

    def within_window(self, observed_at: datetime, *, window_seconds: int) -> bool:
        if not isinstance(window_seconds, int) or window_seconds <= 0:
            raise ValidationError("window_seconds must be a positive integer")

        candidate = ensure_utc(observed_at)
        return candidate <= self.first_seen_at + timedelta(seconds=window_seconds)

    def to_dict(self) -> dict[str, object]:
        return {
            "fingerprint_id": str(self.fingerprint_id),
            "source": self.source,
            "service": self.service,
            "environment": self.environment,
            "rule_id": self.rule_id,
            "dedupe_key": self.dedupe_key,
            "first_seen_at": format_rfc3339(self.first_seen_at),
        }