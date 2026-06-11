from __future__ import annotations

from enum import Enum

from sentinelmesh.core.errors import ValidationError


class SourceType(str, Enum):
    PROMETHEUS = "prometheus"
    LOKI = "loki"
    SYNTHETIC = "synthetic"
    PAGERDUTY = "pagerduty"


def parse_source_type(value: str) -> SourceType:
    """Parse a source type from a user-facing source name."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("source type must be a non-empty string")

    normalized = value.strip().lower()

    aliases = {
        "prom": SourceType.PROMETHEUS,
        "prometheus": SourceType.PROMETHEUS,
        "alertmanager": SourceType.PROMETHEUS,
        "loki": SourceType.LOKI,
        "logs": SourceType.LOKI,
        "log": SourceType.LOKI,
        "synthetic": SourceType.SYNTHETIC,
        "synthetics": SourceType.SYNTHETIC,
        "healthcheck": SourceType.SYNTHETIC,
        "health": SourceType.SYNTHETIC,
        "pagerduty": SourceType.PAGERDUTY,
        "pd": SourceType.PAGERDUTY,
    }

    if normalized not in aliases:
        raise ValidationError(f"unsupported source type: {value}")

    return aliases[normalized]


def supported_sources() -> tuple[str, ...]:
    """Return supported canonical source names in stable display order."""
    return tuple(source.value for source in SourceType)


def is_supported_source(value: str) -> bool:
    """Return whether a source name or alias is supported."""
    try:
        parse_source_type(value)
    except ValidationError:
        return False
    return True