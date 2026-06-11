import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.incidents.severity import (
    IncidentSeverity,
    from_event_severity,
    max_severity,
    severity_rank,
    should_escalate,
)
from sentinelmesh.ingestion.envelope import EventSeverity


def test_incident_severity_rank_orders_levels():
    assert severity_rank(IncidentSeverity.LOW) < severity_rank(IncidentSeverity.MEDIUM)
    assert severity_rank(IncidentSeverity.HIGH) < severity_rank(IncidentSeverity.CRITICAL)


def test_max_severity_returns_highest_value():
    assert max_severity(IncidentSeverity.LOW, IncidentSeverity.CRITICAL, IncidentSeverity.MEDIUM) is IncidentSeverity.CRITICAL


def test_max_severity_rejects_empty_input():
    with pytest.raises(ValidationError):
        max_severity()


def test_event_severity_maps_to_incident_severity():
    assert from_event_severity(EventSeverity.INFO) is IncidentSeverity.LOW
    assert from_event_severity(EventSeverity.WARNING) is IncidentSeverity.MEDIUM
    assert from_event_severity(EventSeverity.ERROR) is IncidentSeverity.HIGH
    assert from_event_severity(EventSeverity.CRITICAL) is IncidentSeverity.CRITICAL


def test_should_escalate_only_when_incoming_is_higher():
    assert should_escalate(IncidentSeverity.MEDIUM, IncidentSeverity.HIGH)
    assert not should_escalate(IncidentSeverity.HIGH, IncidentSeverity.MEDIUM)
    assert not should_escalate(IncidentSeverity.HIGH, IncidentSeverity.HIGH)