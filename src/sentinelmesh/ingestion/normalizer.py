from __future__ import annotations

from typing import Any

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity
from sentinelmesh.ingestion.schemas import (
    NormalizedPayload,
    RawEvent,
    extract_attributes,
    extract_tags,
    require_text,
)
from sentinelmesh.ingestion.sources import SourceType, parse_source_type


class EventNormalizer:
    """Normalize external observability payloads into SentinelMesh envelopes."""

    def normalize(self, raw: RawEvent) -> EventEnvelope:
        """Normalize one raw event into an event envelope."""
        if not isinstance(raw, RawEvent):
            raise ValidationError("normalize expects a RawEvent")

        source_type = parse_source_type(raw.source)

        if source_type is SourceType.PROMETHEUS:
            normalized = self._normalize_prometheus(raw.payload)
        elif source_type is SourceType.LOKI:
            normalized = self._normalize_loki(raw.payload)
        elif source_type is SourceType.SYNTHETIC:
            normalized = self._normalize_synthetic(raw.payload)
        elif source_type is SourceType.PAGERDUTY:
            normalized = self._normalize_pagerduty(raw.payload)
        else:
            raise ValidationError(f"unsupported source type: {raw.source}")

        return EventEnvelope.create(
            source=normalized.source,
            service=normalized.service,
            environment=normalized.environment,
            kind=normalized.kind,
            observed_at=normalized.observed_at,
            severity=normalized.severity,
            summary=normalized.summary,
            attributes=normalized.attributes,
            tags=normalized.tags,
        )

    def normalize_many(self, raw_events: list[RawEvent]) -> list[EventEnvelope]:
        """Normalize a batch of raw events while preserving input order."""
        if not isinstance(raw_events, list):
            raise ValidationError("raw events must be provided as a list")

        return [self.normalize(raw_event) for raw_event in raw_events]

    def _normalize_prometheus(self, payload: dict[str, Any]) -> NormalizedPayload:
        labels = payload.get("labels")
        annotations = payload.get("annotations", {})

        if not isinstance(labels, dict):
            raise ValidationError("labels must be a dictionary")

        if not isinstance(annotations, dict):
            raise ValidationError("annotations must be a dictionary")

        service = require_text(labels.get("service"), "labels.service")
        environment = require_text(labels.get("environment"), "labels.environment")
        alert_name = require_text(labels.get("alertname"), "labels.alertname")
        starts_at = require_text(payload.get("startsAt"), "startsAt")
        severity = self._severity_from_prometheus(labels.get("severity", "warning"))

        summary = annotations.get("summary") or annotations.get("description") or alert_name
        summary = require_text(summary, "annotations.summary")

        tags = {
            key.strip(): str(value).strip()
            for key, value in labels.items()
            if key not in {"service", "environment", "severity", "alertname"}
            and isinstance(key, str)
            and key.strip()
            and value is not None
        }

        attributes = extract_attributes(payload, exclude={"labels", "annotations", "startsAt"})
        attributes["alert_name"] = alert_name

        return NormalizedPayload.from_mapping(
            source="prometheus",
            payload={
                "service": service,
                "environment": environment,
                "timestamp": starts_at,
                "summary": summary,
                "severity": severity.value,
            },
            kind=EventKind.ALERT,
            timestamp_field="timestamp",
            attributes=attributes,
            tags=tags,
        )

    def _normalize_loki(self, payload: dict[str, Any]) -> NormalizedPayload:
        consumed_fields = {
            "timestamp",
            "service",
            "environment",
            "level",
            "message",
            "labels",
            "tags",
        }

        tags = extract_tags(payload, "labels")
        tags.update(extract_tags(payload, "tags"))

        attributes = extract_attributes(payload, exclude=consumed_fields)

        return NormalizedPayload.from_mapping(
            source="loki",
            payload={
                "service": payload.get("service"),
                "environment": payload.get("environment"),
                "timestamp": payload.get("timestamp"),
                "summary": payload.get("message"),
                "severity": payload.get("level", "info"),
            },
            kind=EventKind.LOG,
            timestamp_field="timestamp",
            attributes=attributes,
            tags=tags,
        )

    def _normalize_synthetic(self, payload: dict[str, Any]) -> NormalizedPayload:
        consumed_fields = {
            "checked_at",
            "service",
            "environment",
            "status",
            "endpoint",
            "latency_ms",
            "tags",
        }

        status = require_text(payload.get("status"), "status").lower()
        endpoint = require_text(payload.get("endpoint"), "endpoint")

        if status in {"ok", "healthy", "pass"}:
            severity = EventSeverity.INFO
            summary = f"health check passed for {endpoint}"
        elif status in {"degraded", "slow"}:
            severity = EventSeverity.WARNING
            summary = f"health check degraded for {endpoint}"
        elif status in {"failed", "down", "timeout"}:
            severity = EventSeverity.CRITICAL
            summary = f"health check failed for {endpoint}"
        else:
            raise ValidationError(f"unsupported synthetic status: {status}")

        attributes = extract_attributes(payload, exclude=consumed_fields)
        attributes["endpoint"] = endpoint

        if "latency_ms" in payload:
            latency = payload["latency_ms"]
            if not isinstance(latency, int | float) or latency < 0:
                raise ValidationError("latency_ms must be a non-negative number")
            attributes["latency_ms"] = latency

        return NormalizedPayload.from_mapping(
            source="synthetic",
            payload={
                "service": payload.get("service"),
                "environment": payload.get("environment"),
                "timestamp": payload.get("checked_at"),
                "summary": summary,
                "severity": severity.value,
            },
            kind=EventKind.HEALTH,
            timestamp_field="timestamp",
            attributes=attributes,
            tags=extract_tags(payload),
        )

    def _normalize_pagerduty(self, payload: dict[str, Any]) -> NormalizedPayload:
        incident = payload.get("incident")

        if not isinstance(incident, dict):
            raise ValidationError("incident must be a dictionary")

        service = require_text(incident.get("service"), "incident.service")
        environment = require_text(incident.get("environment"), "incident.environment")
        title = require_text(incident.get("title"), "incident.title")
        created_at = require_text(incident.get("created_at"), "incident.created_at")
        urgency = require_text(incident.get("urgency", "high"), "incident.urgency").lower()

        if urgency == "high":
            severity = EventSeverity.CRITICAL
        elif urgency in {"low", "medium"}:
            severity = EventSeverity.WARNING
        else:
            raise ValidationError(f"unsupported pagerduty urgency: {urgency}")

        attributes = extract_attributes(payload, exclude={"incident"})
        attributes["external_incident_id"] = incident.get("id")
        attributes["status"] = incident.get("status")

        return NormalizedPayload.from_mapping(
            source="pagerduty",
            payload={
                "service": service,
                "environment": environment,
                "timestamp": created_at,
                "summary": title,
                "severity": severity.value,
            },
            kind=EventKind.ALERT,
            timestamp_field="timestamp",
            attributes=attributes,
            tags=extract_tags(incident),
        )

    def _severity_from_prometheus(self, value: Any) -> EventSeverity:
        if value is None:
            return EventSeverity.WARNING

        if not isinstance(value, str):
            raise ValidationError("labels.severity must be a string")

        normalized = value.strip().lower()

        if normalized in {"info", "notice"}:
            return EventSeverity.INFO
        if normalized in {"warning", "warn"}:
            return EventSeverity.WARNING
        if normalized in {"error", "err"}:
            return EventSeverity.ERROR
        if normalized in {"critical", "page", "fatal"}:
            return EventSeverity.CRITICAL

        raise ValidationError(f"unsupported prometheus severity: {value}")