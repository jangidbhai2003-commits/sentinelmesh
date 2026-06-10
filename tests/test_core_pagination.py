import pytest

from sentinelmesh.core.pagination import Page, clamp_limit
from sentinelmesh.core.result import Result


def test_clamp_limit_uses_default_when_missing():
    assert clamp_limit(None, default=25, maximum=100) == 25


def test_clamp_limit_caps_large_values():
    assert clamp_limit(1000, default=25, maximum=100) == 100


def test_clamp_limit_rejects_zero():
    with pytest.raises(ValueError):
        clamp_limit(0)


def test_clamp_limit_rejects_non_integer():
    with pytest.raises(ValueError):
        clamp_limit("10")  # type: ignore[arg-type]


def test_page_has_more_when_cursor_present():
    page = Page(items=("a", "b"), next_cursor="cursor-2", total_before_limit=10)

    assert page.has_more()


def test_page_has_no_more_when_cursor_missing():
    page = Page(items=("a",), next_cursor=None, total_before_limit=1)

    assert not page.has_more()


def test_result_success_has_value_and_no_error():
    result = Result.success("ok")

    assert result.ok
    assert result.value == "ok"
    assert result.error is None


def test_result_failure_has_error_and_not_ok():
    result = Result.failure("bad input")

    assert not result.ok
    assert result.value is None
    assert result.error == "bad input"


def test_result_failure_requires_non_empty_error():
    with pytest.raises(ValueError):
        Result.failure(" ")