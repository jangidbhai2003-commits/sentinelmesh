from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.series import MetricSample
from sentinelmesh.metrics.windows import FixedWindowSpec, MetricBucket, bucket_samples


def sample(minute: int, second: int = 0, value: float = 1.0) -> MetricSample:
    return MetricSample(
        name="latency-ms",
        service="payments-api",
        environment="prod",
        observed_at=datetime(2026, 6, 9, 10, minute, second, tzinfo=timezone.utc),
        value=value,
        unit="ms",
    )


def test_fixed_window_spec_floors_timestamp_to_window_start():
    spec = FixedWindowSpec(width_seconds=60)

    assert spec.floor(datetime(2026, 6, 9, 10, 15, 45, tzinfo=timezone.utc)).second == 0


def test_fixed_window_spec_rejects_non_positive_width():
    with pytest.raises(ValidationError):
        FixedWindowSpec(width_seconds=0)


def test_metric_bucket_rejects_sample_outside_range():
    with pytest.raises(ValidationError):
        MetricBucket(
            start=datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc),
            end=datetime(2026, 6, 9, 10, 1, tzinfo=timezone.utc),
            samples=(sample(2),),
        )


def test_bucket_samples_groups_values_by_window():
    buckets = bucket_samples(
        [
            sample(0, 5, 10),
            sample(0, 50, 20),
            sample(1, 10, 30),
        ],
        FixedWindowSpec(width_seconds=60),
    )

    assert len(buckets) == 2
    assert buckets[0].values() == (10.0, 20.0)
    assert buckets[1].values() == (30.0,)


def test_bucket_samples_can_include_empty_windows_between_samples():
    buckets = bucket_samples(
        [
            sample(0, 5, 10),
            sample(2, 10, 30),
        ],
        FixedWindowSpec(width_seconds=60),
        include_empty=True,
    )

    assert len(buckets) == 3
    assert buckets[0].values() == (10.0,)
    assert buckets[1].values() == ()
    assert buckets[2].values() == (30.0,)


def test_bucket_samples_returns_empty_tuple_for_empty_input():
    assert bucket_samples([], FixedWindowSpec(width_seconds=60)) == ()


def test_metric_bucket_to_dict_uses_public_shape():
    bucket = bucket_samples([sample(0, 5, 10)], FixedWindowSpec(width_seconds=60))[0]

    assert bucket.to_dict() == {
        "start": "2026-06-09T10:00:00Z",
        "end": "2026-06-09T10:01:00Z",
        "sample_count": 1,
        "values": [10.0],
    }