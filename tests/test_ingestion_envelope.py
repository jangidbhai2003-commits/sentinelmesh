from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventEnvelope, EventKind, EventSeverity


def make_event() -> EventEnvelope:
    return EventEnvelope.create(
        source="Prometheus",
        service="Payments API",
        environment="Prod",
        kind=EventKind.METRIC,
        observed_at=datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc),
        severity=EventSeverity.WARNING,
        summary="  latency above threshold  ",
        attributes={"value": 932.5},
        tags={"region": " ap-south-1 "},
    )


def test_event_envelope_create_normalizes_public_fields():
    envelope = make_event()

    assert envelope.source == "prometheus"
    assert envelope.service == "payments-api"
    assert envelope.environment == "prod"
    assert envelope.summary == "latency above threshold"
    assert envelope.tags == {"region": "ap-south-1"}


def test_event_envelope_to_dict_is_stable_public_shape():
    envelope = EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.METRIC,
        observed_at=datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc),
        severity=EventSeverity.CRITICAL,
        summary="error budget burn exceeded",
        attributes={"burn_rate": 14.2},
        tags={"team": "payments"},
    )

    serialized = envelope.to_dict()

    assert serialized == {
        "event_id": str(envelope.event_id),
        "source": "prometheus",
        "service": "payments-api",
        "environment": "prod",
        "kind": "metric",
        "observed_at": "2026-06-09T10:15:30Z",
        "severity": "critical",
        "summary": "error budget burn exceeded",
        "attributes": {"burn_rate": 14.2},
        "tags": {"team": "payments"},
    }


def test_event_envelope_round_trips_from_dict():
    envelope = make_event()

    restored = EventEnvelope.from_dict(envelope.to_dict())

    assert restored == envelope


def test_event_envelope_from_dict_rejects_missing_fields():
    payload = make_event().to_dict()
    payload.pop("summary")

    with pytest.raises(ValidationError):
        EventEnvelope.from_dict(payload)


def test_event_envelope_event_id_is_deterministic_for_same_payload():
    first = make_event()
    second = make_event()

    assert first.event_id == second.event_id


def test_event_envelope_rejects_invalid_source_slug_when_constructed_directly():
    valid = make_event()

    with pytest.raises(ValidationError):
        EventEnvelope(
            event_id=valid.event_id,
            source="bad source",
            service=valid.service,
            environment=valid.environment,
            kind=valid.kind,
            observed_at=valid.observed_at,
            severity=valid.severity,
            summary=valid.summary,
        )


def test_event_envelope_rejects_non_string_tag_values():
    valid = make_event()

    with pytest.raises(ValidationError):
        EventEnvelope(
            event_id=valid.event_id,
            source=valid.source,
            service=valid.service,
            environment=valid.environment,
            kind=valid.kind,
            observed_at=valid.observed_at,
            severity=valid.severity,
            summary=valid.summary,
            tags={"bad": 3},  # type: ignore[dict-item]
        )


def test_event_envelope_dedupe_basis_excludes_timestamp_and_severity():
    first = EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, 15, 30, tzinfo=timezone.utc),
        severity=EventSeverity.WARNING,
        summary="high error rate",
    )
    second = EventEnvelope.create(
        source="prometheus",
        service="payments-api",
        environment="prod",
        kind=EventKind.ALERT,
        observed_at=datetime(2026, 6, 9, 10, 16, 30, tzinfo=timezone.utc),
        severity=EventSeverity.CRITICAL,
        summary="high error rate",
    )

    assert first.dedupe_basis() == second.dedupe_basis()


def test_event_envelope_with_severity_returns_new_envelope():
    original = make_event()

    changed = original.with_severity(EventSeverity.CRITICAL)

    assert changed.severity is EventSeverity.CRITICAL
    assert changed.summary == original.summary
    assert changed.event_id != original.event_id