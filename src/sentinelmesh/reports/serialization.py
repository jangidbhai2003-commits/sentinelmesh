from __future__ import annotations

import json
from typing import Any, Protocol

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.reports.redaction import redact_report


class SerializableReport(Protocol):
    def to_dict(self) -> dict[str, Any]:
        """Return a public dictionary representation."""


def report_to_dict(report: SerializableReport | dict[str, Any], *, redact: bool = True) -> dict[str, Any]:
    """Convert a report object into a JSON-safe dictionary."""
    if isinstance(report, dict):
        payload = dict(report)
    elif hasattr(report, "to_dict"):
        payload = report.to_dict()
    else:
        raise ValidationError("report must be a dictionary or expose to_dict()")

    if not isinstance(payload, dict):
        raise ValidationError("report payload must be a dictionary")

    return redact_report(payload) if redact else payload


def report_to_json(report: SerializableReport | dict[str, Any], *, redact: bool = True, indent: int = 2) -> str:
    """Serialize a report into stable JSON."""
    if not isinstance(indent, int) or indent < 0:
        raise ValidationError("indent must be a non-negative integer")

    return json.dumps(
        report_to_dict(report, redact=redact),
        indent=indent,
        sort_keys=True,
    )


def report_from_json(raw: str) -> dict[str, Any]:
    """Parse a report JSON string into a dictionary."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValidationError("report JSON must be a non-empty string")

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError("report JSON is invalid") from exc

    if not isinstance(payload, dict):
        raise ValidationError("report JSON must contain an object")

    return payload