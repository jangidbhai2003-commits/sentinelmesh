from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from sentinelmesh.core.clock import ensure_utc, format_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.ids import StableId, fingerprint
from sentinelmesh.incidents.dedupe import IncidentFingerprint
from sentinelmesh.incidents.severity import IncidentSeverity, max_severity, should_escalate
from sentinelmesh.incidents.timeline import IncidentAction, IncidentTimeline


class IncidentStatus(str, Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


@dataclass(frozen=True, slots=True)
class Incident:
    """Immutable incident lifecycle record."""

    incident_id: StableId
    fingerprint: IncidentFingerprint
    title: str
    severity: IncidentSeverity
    status: IncidentStatus
    created_at: datetime
    updated_at: datetime
    timeline: IncidentTimeline

    def __post_init__(self) -> None:
        if not isinstance(self.incident_id, StableId):
            raise ValidationError("incident_id must be a StableId")

        if not isinstance(self.fingerprint, IncidentFingerprint):
            raise ValidationError("fingerprint must be an IncidentFingerprint")

        if not isinstance(self.title, str) or not self.title.strip():
            raise ValidationError("incident title must be a non-empty string")

        if not isinstance(self.severity, IncidentSeverity):
            raise ValidationError("incident severity must be an IncidentSeverity")

        if not isinstance(self.status, IncidentStatus):
            raise ValidationError("incident status must be an IncidentStatus")

        if not isinstance(self.timeline, IncidentTimeline):
            raise ValidationError("incident timeline must be an IncidentTimeline")

        created_at = ensure_utc(self.created_at)
        updated_at = ensure_utc(self.updated_at)

        if updated_at < created_at:
            raise ValidationError("updated_at cannot be earlier than created_at")

        object.__setattr__(self, "title", self.title.strip())
        object.__setattr__(self, "created_at", created_at)
        object.__setattr__(self, "updated_at", updated_at)

    @classmethod
    def open(
        cls,
        *,
        fingerprint: IncidentFingerprint,
        title: str,
        severity: IncidentSeverity,
        actor: str,
        now: datetime,
    ) -> "Incident":
        if not isinstance(fingerprint, IncidentFingerprint):
            raise ValidationError("fingerprint must be an IncidentFingerprint")

        if not isinstance(severity, IncidentSeverity):
            raise ValidationError("severity must be an IncidentSeverity")

        now = ensure_utc(now)

        incident_id = fingerprint_from_group(fingerprint)

        timeline = IncidentTimeline().append(
            action=IncidentAction.CREATED,
            occurred_at=now,
            actor=actor,
            note=f"Incident opened: {title.strip()}",
        )

        return cls(
            incident_id=incident_id,
            fingerprint=fingerprint,
            title=title,
            severity=severity,
            status=IncidentStatus.OPEN,
            created_at=now,
            updated_at=now,
            timeline=timeline,
        )

    def acknowledge(self, *, actor: str, now: datetime, note: str = "Incident acknowledged") -> "Incident":
        if self.status is IncidentStatus.RESOLVED:
            raise ValidationError("resolved incidents cannot be acknowledged")

        return self._replace(
            status=IncidentStatus.ACKNOWLEDGED,
            updated_at=now,
            timeline=self.timeline.append(
                action=IncidentAction.ACKNOWLEDGED,
                occurred_at=now,
                actor=actor,
                note=note,
            ),
        )

    def resolve(self, *, actor: str, now: datetime, note: str = "Incident resolved") -> "Incident":
        if self.status is IncidentStatus.RESOLVED:
            raise ValidationError("incident is already resolved")

        return self._replace(
            status=IncidentStatus.RESOLVED,
            updated_at=now,
            timeline=self.timeline.append(
                action=IncidentAction.RESOLVED,
                occurred_at=now,
                actor=actor,
                note=note,
            ),
        )

    def reopen(self, *, actor: str, now: datetime, note: str = "Incident reopened") -> "Incident":
        if self.status is not IncidentStatus.RESOLVED:
            raise ValidationError("only resolved incidents can be reopened")

        return self._replace(
            status=IncidentStatus.OPEN,
            updated_at=now,
            timeline=self.timeline.append(
                action=IncidentAction.REOPENED,
                occurred_at=now,
                actor=actor,
                note=note,
            ),
        )

    def apply_incoming_severity(
        self,
        *,
        incoming: IncidentSeverity,
        actor: str,
        now: datetime,
    ) -> "Incident":
        if not isinstance(incoming, IncidentSeverity):
            raise ValidationError("incoming severity must be an IncidentSeverity")

        updated_severity = max_severity(self.severity, incoming)

        if not should_escalate(self.severity, incoming):
            return self._replace(updated_at=now)

        return self._replace(
            severity=updated_severity,
            updated_at=now,
            timeline=self.timeline.append(
                action=IncidentAction.ESCALATED,
                occurred_at=now,
                actor=actor,
                note=f"Incident escalated from {self.severity.value} to {incoming.value}",
            ),
        )

    def annotate(self, *, actor: str, now: datetime, note: str) -> "Incident":
        return self._replace(
            updated_at=now,
            timeline=self.timeline.append(
                action=IncidentAction.ANNOTATED,
                occurred_at=now,
                actor=actor,
                note=note,
            ),
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "incident_id": str(self.incident_id),
            "fingerprint_id": str(self.fingerprint.fingerprint_id),
            "title": self.title,
            "severity": self.severity.value,
            "status": self.status.value,
            "created_at": format_rfc3339(self.created_at),
            "updated_at": format_rfc3339(self.updated_at),
            "timeline": self.timeline.to_list(),
        }

    def _replace(
        self,
        *,
        severity: IncidentSeverity | None = None,
        status: IncidentStatus | None = None,
        updated_at: datetime | None = None,
        timeline: IncidentTimeline | None = None,
    ) -> "Incident":
        return Incident(
            incident_id=self.incident_id,
            fingerprint=self.fingerprint,
            title=self.title,
            severity=severity or self.severity,
            status=status or self.status,
            created_at=self.created_at,
            updated_at=ensure_utc(updated_at or self.updated_at),
            timeline=timeline or self.timeline,
        )


def fingerprint_from_group(fingerprint_value: IncidentFingerprint) -> StableId:
    if not isinstance(fingerprint_value, IncidentFingerprint):
        raise ValidationError("fingerprint_value must be an IncidentFingerprint")

    return fingerprint(
        [
            str(fingerprint_value.fingerprint_id),
            fingerprint_value.service,
            fingerprint_value.environment,
        ],
        prefix="inc",
    )