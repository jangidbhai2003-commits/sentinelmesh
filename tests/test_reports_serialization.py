import json

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.reports.redaction import is_sensitive_key, redact_mapping
from sentinelmesh.reports.serialization import report_from_json, report_to_dict, report_to_json


class DemoReport:
    def to_dict(self):
        return {
            "service": "payments-api",
            "token": "secret-token",
            "nested": {
                "api_key": "secret-api-key",
                "safe": "value",
            },
        }


def test_is_sensitive_key_matches_common_secret_names():
    assert is_sensitive_key("token")
    assert is_sensitive_key("x-api-key")
    assert is_sensitive_key("database_password")


def test_redact_mapping_recursively_redacts_sensitive_values():
    payload = {
        "service": "payments-api",
        "token": "secret",
        "nested": {
            "password": "hidden",
            "safe": "visible",
        },
        "items": [{"api_key": "hidden"}],
    }

    redacted = redact_mapping(payload)

    assert redacted["token"] == "[REDACTED]"
    assert redacted["nested"]["password"] == "[REDACTED]"
    assert redacted["nested"]["safe"] == "visible"
    assert redacted["items"][0]["api_key"] == "[REDACTED]"


def test_report_to_dict_accepts_report_objects():
    payload = report_to_dict(DemoReport())

    assert payload["token"] == "[REDACTED]"
    assert payload["nested"]["api_key"] == "[REDACTED]"


def test_report_to_json_outputs_stable_json():
    raw = report_to_json({"b": 2, "a": 1}, redact=False, indent=0)

    assert json.loads(raw) == {"a": 1, "b": 2}


def test_report_from_json_parses_object_payload():
    assert report_from_json('{"ok": true}') == {"ok": True}


def test_report_from_json_rejects_non_object_payload():
    with pytest.raises(ValidationError):
        report_from_json("[1, 2, 3]")


def test_report_to_json_rejects_negative_indent():
    with pytest.raises(ValidationError):
        report_to_json({"ok": True}, indent=-1)