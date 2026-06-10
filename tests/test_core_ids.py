import pytest

from sentinelmesh.core.errors import IdentifierError
from sentinelmesh.core.ids import StableId, fingerprint, is_valid_slug, slugify, stable_join


def test_is_valid_slug_accepts_public_identifier():
    assert is_valid_slug("payments.api-prod")


def test_is_valid_slug_rejects_spaces():
    assert not is_valid_slug("payments api")


def test_is_valid_slug_rejects_too_short_value():
    assert not is_valid_slug("a")


def test_stable_id_rejects_invalid_value():
    with pytest.raises(IdentifierError):
        StableId("bad value")


def test_slugify_normalizes_text_parts():
    assert slugify(["Payments API", "Prod"]) == "payments-api.prod"


def test_slugify_rejects_empty_parts():
    with pytest.raises(IdentifierError):
        slugify(["   "])


def test_slugify_rejects_non_string_parts():
    with pytest.raises(IdentifierError):
        slugify(["valid", 12])  # type: ignore[list-item]


def test_slugify_shortens_long_values_with_digest():
    value = slugify(["a" * 120])

    assert len(value) <= 64
    assert value.startswith("a")
    assert "." in value


def test_fingerprint_is_deterministic():
    first = fingerprint(["service", "prod", "latency"], prefix="rule")
    second = fingerprint(["service", "prod", "latency"], prefix="rule")

    assert first == second
    assert str(first).startswith("rule.")


def test_fingerprint_changes_when_parts_change():
    first = fingerprint(["service", "prod", "latency"], prefix="rule")
    second = fingerprint(["service", "prod", "errors"], prefix="rule")

    assert first != second


def test_stable_join_joins_non_empty_parts():
    assert stable_join(["service", "prod", "latency"]) == "service/prod/latency"


def test_stable_join_rejects_empty_text():
    with pytest.raises(IdentifierError):
        stable_join(["service", " "])