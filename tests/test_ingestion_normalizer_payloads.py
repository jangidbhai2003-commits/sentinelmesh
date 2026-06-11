import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventKind, EventSeverity
from sentinelmesh.ingestion.normalizer import EventNormalizer
from sentinelmesh.ingestion.schemas import RawEvent


def test_normalize_prometheus_alert_payload():
    normalizer = EventNormalizer()

    envelope = normalizer.normalize(
        RawEvent(
            source="prom",
            payload={
                "labels": {
                    "alertname": "HighLatency",
                    "service": "payments-api",
                    "environment": "prod",
                    "severity": "critical",
                    "region": "ap-south-1",
                },
                "annotations": {
                    "summary": "p95 latency above threshold",
                },
                "startsAt": "2026-06-09T10:15:30Z",
                "generatorURL": "https://prometheus.example/graph",
            },
        )
    )

    assert envelope.source == "prometheus"
    assert envelope.service == "payments-api"
    assert envelope.environment == "prod"
    assert envelope.kind is EventKind.ALERT
    assert envelope.severity is EventSeverity.CRITICAL
    assert envelope.summary == "p95 latency above threshold"
    assert envelope.tags == {"region": "ap-south-1"}
    assert envelope.attributes["alert_name"] == "HighLatency"
    assert envelope.attributes["generatorURL"] == "https://prometheus.example/graph"


def test_normalize_prometheus_uses_alert_name_when_summary_missing():
    normalizer = EventNormalizer()

    envelope = normalizer.normalize(
        RawEvent(
            source="prometheus",
            payload={
                "labels": {
                    "alertname": "HighErrorRate",
                    "service": "checkout",
                    "environment": "prod",
                    "severity": "warning",
                },
                "annotations": {},
                "startsAt": "2026-06-09T10:15:30Z",
            },
        )
    )

    assert envelope.summary == "HighErrorRate"
    assert envelope.severity is EventSeverity.WARNING


def test_normalize_prometheus_rejects_missing_labels():
    normalizer = EventNormalizer()

    with pytest.raises(ValidationError):
        normalizer.normalize(
            RawEvent(
                source="prometheus",
                payload={
                    "annotations": {"summary": "missing labels"},
                    "startsAt": "2026-06-09T10:15:30Z",
                },
            )
        )


def test_normalize_loki_log_payload():
    normalizer = EventNormalizer()

    envelope = normalizer.normalize(
        RawEvent(
            source="loki",
            payload={
                "timestamp": "2026-06-09T10:15:30Z",
                "service": "billing-worker",
                "environment": "staging",
                "level": "error",
                "message": "retry queue exhausted",
                "labels": {"job": "billing"},
                "trace_id": "abc123",
            },
        )
    )

    assert envelope.source == "loki"
    assert envelope.kind is EventKind.LOG
    assert envelope.severity is EventSeverity.ERROR
    assert envelope.summary == "retry queue exhausted"
    assert envelope.tags == {"job": "billing"}
    assert envelope.attributes == {"trace_id": "abc123"}


def test_normalize_synthetic_ok_status():
    normalizer = EventNormalizer()

    envelope = normalizer.normalize(
        RawEvent(
            source="synthetic",
            payload={
                "checked_at": "2026-06-09T10:15:30Z",
                "service": "public-api",
                "environment": "prod",
                "status": "ok",
                "endpoint": "/health",
                "latency_ms": 42,
                "tags": {"region": "ap-south-1"},
            },
        )
    )

    assert envelope.kind is EventKind.HEALTH
    assert envelope.severity is EventSeverity.INFO
    assert envelope.summary == "health check passed for /health"
    assert envelope.attributes["endpoint"] == "/health"
    assert envelope.attributes["latency_ms"] == 42


def test_normalize_synthetic_failed_status():
    normalizer = EventNormalizer()

    envelope = normalizer.normalize(
        RawEvent(
            source="healthcheck",
            payload={
                "checked_at": "2026-06-09T10:15:30Z",
                "service": "public-api",
                "environment": "prod",
                "status": "timeout",
                "endpoint": "/health",
            },
        )
    )

    assert envelope.severity is EventSeverity.CRITICAL
    assert envelope.summary == "health check failed for /health"


def test_normalize_synthetic_rejects_negative_latency():
    normalizer = EventNormalizer()

    with pytest.raises(ValidationError):
        normalizer.normalize(
            RawEvent(
                source="synthetic",
                payload={
                    "checked_at": "2026-06-09T10:15:30Z",
                    "service": "public-api",
                    "environment": "prod",
                    "status": "ok",
                    "endpoint": "/health",
                    "latency_ms": -1,
                },
            )
        )


def test_normalize_pagerduty_payload():
    normalizer = EventNormalizer()

    envelope = normalizer.normalize(
        RawEvent(
            source="pd",
            payload={
                "incident": {
                    "id": "P123",
                    "service": "orders-api",
                    "environment": "prod",
                    "title": "Orders API error budget exhausted",
                    "created_at": "2026-06-09T10:15:30Z",
                    "urgency": "high",
                    "status": "triggered",
                    "tags": {"team": "orders"},
                },
                "webhook_id": "webhook-1",
            },
        )
    )

    assert envelope.source == "pagerduty"
    assert envelope.kind is EventKind.ALERT
    assert envelope.severity is EventSeverity.CRITICAL
    assert envelope.summary == "Orders API error budget exhausted"
    assert envelope.attributes["external_incident_id"] == "P123"
    assert envelope.attributes["status"] == "triggered"
    assert envelope.attributes["webhook_id"] == "webhook-1"
    assert envelope.tags == {"team": "orders"}


def test_normalize_many_preserves_order():
    normalizer = EventNormalizer()

    events = normalizer.normalize_many(
        [
            RawEvent(
                source="loki",
                payload={
                    "timestamp": "2026-06-09T10:15:30Z",
                    "service": "billing",
                    "environment": "prod",
                    "level": "warning",
                    "message": "first event",
                },
            ),
            RawEvent(
                source="loki",
                payload={
                    "timestamp": "2026-06-09T10:16:30Z",
                    "service": "billing",
                    "environment": "prod",
                    "level": "error",
                    "message": "second event",
                },
            ),
        ]
    )

    assert [event.summary for event in events] == ["first event", "second event"]


def test_normalize_many_rejects_non_list_batch():
    normalizer = EventNormalizer()

    with pytest.raises(ValidationError):
        normalizer.normalize_many(("not", "a", "list"))  # type: ignore[arg-type]


def test_normalize_rejects_non_raw_event():
    normalizer = EventNormalizer()

    with pytest.raises(ValidationError):
        normalizer.normalize({"source": "loki"})  # type: ignore[arg-type]