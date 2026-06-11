from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.burn_rate import (
    SLOTarget,
    calculate_bucket_burn_rate,
    calculate_burn_rate,
    calculate_multi_window_burn_rates,
)
from sentinelmesh.metrics.series import MetricSample
from sentinelmesh.metrics.windows import FixedWindowSpec, bucket_samples


def sample(minute: int, value: float) -> MetricSample:
    return MetricSample(
        name="request-success",
        service="payments-api",
        environment="prod",
        observed_at=datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc),
        value=value,
        unit="ratio",
    )


def test_slo_target_exposes_allowed_error_ratio():
    target = SLOTarget(name="payments availability", target_percent=99.9)

    assert round(target.allowed_error_ratio, 4) == 0.001


def test_slo_target_rejects_invalid_percent():
    with pytest.raises(ValidationError):
        SLOTarget(name="bad target", target_percent=100)


def test_calculate_burn_rate_for_error_budget():
    target = SLOTarget(name="api availability", target_percent=99.0)

    result = calculate_burn_rate(total_events=1000, bad_events=20, target=target)

    assert result.error_ratio == 0.02
    assert round(result.burn_rate, 2) == 2.0
    assert result.exhausted()


def test_calculate_burn_rate_handles_zero_events():
    target = SLOTarget(name="api availability", target_percent=99.0)

    result = calculate_burn_rate(total_events=0, bad_events=0, target=target)

    assert result.error_ratio == 0.0
    assert result.burn_rate == 0.0
    assert not result.exhausted()


def test_calculate_burn_rate_rejects_bad_events_above_total():
    target = SLOTarget(name="api availability", target_percent=99.0)

    with pytest.raises(ValidationError):
        calculate_burn_rate(total_events=10, bad_events=11, target=target)


def test_bucket_burn_rate_counts_values_above_threshold():
    target = SLOTarget(name="request success", target_percent=99.0)
    bucket = bucket_samples(
        [sample(0, 0.99), sample(0, 0.97), sample(0, 0.95)],
        FixedWindowSpec(width_seconds=60),
    )[0]

    result = calculate_bucket_burn_rate(
        bucket=bucket,
        target=target,
        bad_threshold=0.98,
    )

    assert result.total_events == 3
    assert result.bad_events == 1


def test_multi_window_burn_rates_preserve_window_order():
    target = SLOTarget(name="request success", target_percent=99.0)
    buckets = bucket_samples(
        [sample(0, 0.99), sample(1, 0.95)],
        FixedWindowSpec(width_seconds=60),
    )

    results = calculate_multi_window_burn_rates(
        buckets=buckets,
        target=target,
        bad_threshold=0.98,
    )

    assert [result.bad_events for result in results] == [1, 0]


def test_burn_rate_result_to_dict_uses_public_shape():
    target = SLOTarget(name="api availability", target_percent=99.0)
    result = calculate_burn_rate(total_events=100, bad_events=1, target=target)

    assert result.to_dict() == {
        "target": "api availability",
        "target_percent": 99.0,
        "total_events": 100,
        "bad_events": 1,
        "error_ratio": 0.01,
        "burn_rate": 1.0,
        "exhausted": True,
    }