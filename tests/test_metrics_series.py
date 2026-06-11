from datetime import datetime, timezone

import pytest

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.series import MetricSample, MetricSeries


def sample(minute: int, *, value: float = 10.0, tags: dict[str, str] | None = None) -> MetricSample:
    return MetricSample(
        name="HTTP Requests",
        service="Payments API",
        environment="Prod",
        observed_at=datetime(2026, 6, 9, 10, minute, tzinfo=timezone.utc),
        value=value,
        unit="requests",
        tags=tags or {},
    )


def test_metric_sample_normalizes_identity_fields():
    metric = sample(1)

    assert metric.name == "http-requests"
    assert metric.service == "payments-api"
    assert metric.environment == "prod"
    assert metric.value == 10.0


def test_metric_sample_rejects_non_numeric_value():
    with pytest.raises(ValidationError):
        MetricSample(
            name="requests",
            service="payments",
            environment="prod",
            observed_at=datetime(2026, 6, 9, 10, 1, tzinfo=timezone.utc),
            value="bad",  # type: ignore[arg-type]
        )


def test_metric_sample_serializes_public_shape():
    metric = sample(1, value=5.5, tags={"region": "ap-south-1"})

    assert metric.to_dict() == {
        "name": "http-requests",
        "service": "payments-api",
        "environment": "prod",
        "observed_at": "2026-06-09T10:01:00Z",
        "value": 5.5,
        "unit": "requests",
        "tags": {"region": "ap-south-1"},
    }


def test_metric_series_sorts_samples_by_time():
    series = MetricSeries.from_samples([sample(3), sample(1), sample(2)])

    assert [item.observed_at.minute for item in series.samples] == [1, 2, 3]


def test_metric_series_rejects_mixed_identity_samples():
    bad = MetricSample(
        name="errors",
        service="payments-api",
        environment="prod",
        observed_at=datetime(2026, 6, 9, 10, 2, tzinfo=timezone.utc),
        value=1,
        unit="requests",
    )

    with pytest.raises(ValidationError):
        MetricSeries.from_samples([sample(1), bad])


def test_metric_series_values_return_ordered_values():
    series = MetricSeries.from_samples([sample(2, value=20), sample(1, value=10)])

    assert series.values() == (10.0, 20.0)


def test_metric_series_observed_range_uses_first_and_last_sample():
    series = MetricSeries.from_samples([sample(2), sample(5), sample(1)])

    start, end = series.observed_range()

    assert start.minute == 1
    assert end.minute == 5


def test_metric_series_filter_tags_keeps_matching_samples():
    series = MetricSeries.from_samples(
        [
            sample(1, tags={"region": "ap-south-1"}),
            sample(2, tags={"region": "us-east-1"}),
            sample(3, tags={"region": "ap-south-1"}),
        ]
    )

    filtered = series.filter_tags({"region": "ap-south-1"})

    assert [item.observed_at.minute for item in filtered.samples] == [1, 3]