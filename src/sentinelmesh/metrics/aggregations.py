from __future__ import annotations

from dataclasses import dataclass

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.windows import MetricBucket


def sum_values(values: tuple[float, ...] | list[float]) -> float:
    return float(sum(_numeric_values(values)))


def average_values(values: tuple[float, ...] | list[float]) -> float | None:
    numeric = _numeric_values(values)
    if not numeric:
        return None
    return float(sum(numeric) / len(numeric))


def min_value(values: tuple[float, ...] | list[float]) -> float | None:
    numeric = _numeric_values(values)
    if not numeric:
        return None
    return float(min(numeric))


def max_value(values: tuple[float, ...] | list[float]) -> float | None:
    numeric = _numeric_values(values)
    if not numeric:
        return None
    return float(max(numeric))


def percentile(values: tuple[float, ...] | list[float], rank: float) -> float | None:
    """Calculate a percentile using linear interpolation."""
    numeric = sorted(_numeric_values(values))

    if not numeric:
        return None

    if not isinstance(rank, int | float):
        raise ValidationError("percentile rank must be numeric")

    if rank < 0 or rank > 100:
        raise ValidationError("percentile rank must be between 0 and 100")

    if len(numeric) == 1:
        return float(numeric[0])

    position = (len(numeric) - 1) * (rank / 100)
    lower = int(position)
    upper = min(lower + 1, len(numeric) - 1)
    fraction = position - lower

    return float(numeric[lower] + (numeric[upper] - numeric[lower]) * fraction)


@dataclass(frozen=True, slots=True)
class BucketSummary:
    """Aggregated statistics for one metric bucket."""

    sample_count: int
    total: float
    average: float | None
    minimum: float | None
    maximum: float | None
    p95: float | None

    def to_dict(self) -> dict[str, float | int | None]:
        return {
            "sample_count": self.sample_count,
            "total": self.total,
            "average": self.average,
            "minimum": self.minimum,
            "maximum": self.maximum,
            "p95": self.p95,
        }


def summarize_bucket(bucket: MetricBucket) -> BucketSummary:
    if not isinstance(bucket, MetricBucket):
        raise ValidationError("bucket must be a MetricBucket")

    values = bucket.values()

    return BucketSummary(
        sample_count=len(values),
        total=sum_values(values),
        average=average_values(values),
        minimum=min_value(values),
        maximum=max_value(values),
        p95=percentile(values, 95),
    )


def summarize_buckets(buckets: tuple[MetricBucket, ...] | list[MetricBucket]) -> tuple[BucketSummary, ...]:
    return tuple(summarize_bucket(bucket) for bucket in buckets)


def _numeric_values(values: tuple[float, ...] | list[float]) -> tuple[float, ...]:
    if not isinstance(values, tuple | list):
        raise ValidationError("values must be a list or tuple")

    numeric = []

    for value in values:
        if not isinstance(value, int | float):
            raise ValidationError("all values must be numeric")
        numeric.append(float(value))

    return tuple(numeric)