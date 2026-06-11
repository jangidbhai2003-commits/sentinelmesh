import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.ingestion.envelope import EventSeverity
from sentinelmesh.ingestion.schemas import RawEvent, extract_tags, parse_severity, require_text
from sentinelmesh.ingestion.sources import (
    SourceType,
    is_supported_source,
    parse_source_type,
    supported_sources,
)


def test_parse_source_type_accepts_common_aliases():
    assert parse_source_type("prom") is SourceType.PROMETHEUS
    assert parse_source_type("alertmanager") is SourceType.PROMETHEUS
    assert parse_source_type("logs") is SourceType.LOKI
    assert parse_source_type("healthcheck") is SourceType.SYNTHETIC
    assert parse_source_type("pd") is SourceType.PAGERDUTY


def test_parse_source_type_rejects_unknown_source():
    with pytest.raises(ValidationError):
        parse_source_type("cloudwatch")


def test_supported_sources_are_stable_strings():
    assert supported_sources() == ("prometheus", "loki", "synthetic", "pagerduty")


def test_is_supported_source_handles_aliases_and_unknown_values():
    assert is_supported_source("prometheus")
    assert is_supported_source("pd")
    assert not is_supported_source("unknown-source")


def test_parse_severity_accepts_common_aliases():
    assert parse_severity("debug") is EventSeverity.INFO
    assert parse_severity("warn") is EventSeverity.WARNING
    assert parse_severity("err") is EventSeverity.ERROR
    assert parse_severity("page") is EventSeverity.CRITICAL


def test_parse_severity_rejects_unknown_value():
    with pytest.raises(ValidationError):
        parse_severity("maybe-bad")


def test_require_text_strips_valid_input():
    assert require_text("  payments-api  ", "service") == "payments-api"


def test_require_text_rejects_empty_input():
    with pytest.raises(ValidationError):
        require_text(" ", "service")


def test_extract_tags_converts_scalar_values_to_strings():
    tags = extract_tags({"tags": {"region": "ap-south-1", "shard": 3}})

    assert tags == {"region": "ap-south-1", "shard": "3"}


def test_extract_tags_ignores_none_values():
    tags = extract_tags({"tags": {"region": "ap-south-1", "empty": None}})

    assert tags == {"region": "ap-south-1"}


def test_extract_tags_rejects_non_mapping_tags():
    with pytest.raises(ValidationError):
        extract_tags({"tags": ["bad"]})


def test_raw_event_rejects_non_mapping_payload():
    with pytest.raises(ValidationError):
        RawEvent(source="prometheus", payload=["bad"])  # type: ignore[arg-type]


def test_raw_event_strips_source_name():
    raw = RawEvent(source="  prometheus  ", payload={})

    assert raw.source == "prometheus"