from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.aggregations import (
    average_values,
    max_value,
    min_value,
    percentile,
    sum_values,
    summarize_bucket,
    summarize_buckets,
)
from sentinelmesh.metrics.series import MetricSample
from sentinelmesh.metrics.windows import FixedWindowSpec, bucket_samples


def sample(minute: int, value: float) -> MetricSample:
    return MetricSample(
        name="latency-ms",
        service="payments-api",
        environment="prod",
        observed_at=datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc),
        value=value,
        unit="ms",
    )


def test_basic_aggregation_helpers():
    values = [10, 20, 30]

    assert sum_values(values) == 60.0
    assert average_values(values) == 20.0
    assert min_value(values) == 10.0
    assert max_value(values) == 30.0


def test_empty_aggregations_return_safe_values():
    assert sum_values([]) == 0.0
    assert average_values([]) is None
    assert min_value([]) is None
    assert max_value([]) is None
    assert percentile([], 95) is None


def test_percentile_interpolates_between_values():
    assert percentile([10, 20, 30, 40], 50) == 25.0


def test_percentile_rejects_rank_outside_range():
    with pytest.raises(ValidationError):
        percentile([1, 2, 3], 101)


def test_aggregations_reject_non_numeric_values():
    with pytest.raises(ValidationError):
        sum_values([1, "bad"])  # type: ignore[list-item]


def test_summarize_bucket_returns_public_stats():
    bucket = bucket_samples(
        [sample(0, 10), sample(0, 20), sample(0, 30)],
        FixedWindowSpec(width_seconds=60),
    )[0]

    summary = summarize_bucket(bucket)

    assert summary.to_dict() == {
        "sample_count": 3,
        "total": 60.0,
        "average": 20.0,
        "minimum": 10.0,
        "maximum": 30.0,
        "p95": 29.0,
    }


def test_summarize_buckets_handles_empty_bucket():
    buckets = bucket_samples(
        [sample(0, 10), sample(2, 30)],
        FixedWindowSpec(width_seconds=60),
        include_empty=True,
    )

    summaries = summarize_buckets(buckets)

    assert summaries[1].sample_count == 0
    assert summaries[1].average is None