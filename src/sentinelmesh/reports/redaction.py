from __future__ import annotations

from typing import Any

from sentinelmesh.core.errors import ValidationError

DEFAULT_SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "password",
        "secret",
        "token",
        "api_key",
        "apikey",
        "access_key",
        "private_key",
    }
)


def is_sensitive_key(key: str, *, sensitive_keys: frozenset[str] = DEFAULT_SENSITIVE_KEYS) -> bool:
    """Return whether a public payload key should be redacted."""
    if not isinstance(key, str):
        raise ValidationError("redaction keys must be strings")

    normalized = key.strip().lower().replace("-", "_")

    return normalized in sensitive_keys or any(part in normalized for part in sensitive_keys)


def redact_mapping(
    payload: dict[str, Any],
    *,
    replacement: str = "[REDACTED]",
    sensitive_keys: frozenset[str] = DEFAULT_SENSITIVE_KEYS,
) -> dict[str, Any]:
    """Recursively redact sensitive values from a mapping."""
    if not isinstance(payload, dict):
        raise ValidationError("payload must be a dictionary")

    redacted: dict[str, Any] = {}

    for key, value in payload.items():
        if not isinstance(key, str):
            raise ValidationError("payload keys must be strings")

        if is_sensitive_key(key, sensitive_keys=sensitive_keys):
            redacted[key] = replacement
        elif isinstance(value, dict):
            redacted[key] = redact_mapping(
                value,
                replacement=replacement,
                sensitive_keys=sensitive_keys,
            )
        elif isinstance(value, list):
            redacted[key] = [
                redact_mapping(item, replacement=replacement, sensitive_keys=sensitive_keys)
                if isinstance(item, dict)
                else item
                for item in value
            ]
        else:
            redacted[key] = value

    return redacted


def redact_report(report: dict[str, Any]) -> dict[str, Any]:
    """Redact a report payload before writing it to logs or disk."""
    return redact_mapping(report)