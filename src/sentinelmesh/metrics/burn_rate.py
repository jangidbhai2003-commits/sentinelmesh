from __future__ import annotations

from dataclasses import dataclass

from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.windows import MetricBucket


@dataclass(frozen=True, slots=True)
class SLOTarget:
    """Service-level objective target.

    Example:
    target_percent=99.9 means allowed error ratio is 0.001.
    """

    name: str
    target_percent: float

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValidationError("SLO target name must be a non-empty string")

        if not isinstance(self.target_percent, int | float):
            raise ValidationError("SLO target percent must be numeric")

        if self.target_percent <= 0 or self.target_percent >= 100:
            raise ValidationError("SLO target percent must be greater than 0 and less than 100")

        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "target_percent", float(self.target_percent))

    @property
    def allowed_error_ratio(self) -> float:
        return (100.0 - self.target_percent) / 100.0


@dataclass(frozen=True, slots=True)
class BurnRateResult:
    """Burn-rate calculation for one SLO window."""

    target: SLOTarget
    total_events: int
    bad_events: int
    error_ratio: float
    burn_rate: float

    def exhausted(self, threshold: float = 1.0) -> bool:
        if not isinstance(threshold, int | float):
            raise ValidationError("threshold must be numeric")
        return self.burn_rate >= threshold

    def to_dict(self) -> dict[str, float | int | str | bool]:
        return {
            "target": self.target.name,
            "target_percent": self.target.target_percent,
            "total_events": self.total_events,
            "bad_events": self.bad_events,
            "error_ratio": self.error_ratio,
            "burn_rate": self.burn_rate,
            "exhausted": self.exhausted(),
        }


def calculate_burn_rate(*, total_events: int, bad_events: int, target: SLOTarget) -> BurnRateResult:
    """Calculate how quickly the error budget is being consumed."""
    if not isinstance(target, SLOTarget):
        raise ValidationError("target must be an SLOTarget")

    if not isinstance(total_events, int) or not isinstance(bad_events, int):
        raise ValidationError("event counts must be integers")

    if total_events < 0 or bad_events < 0:
        raise ValidationError("event counts must be non-negative")

    if bad_events > total_events:
        raise ValidationError("bad events cannot exceed total events")

    error_ratio = 0.0 if total_events == 0 else bad_events / total_events
    burn_rate = 0.0 if total_events == 0 else error_ratio / target.allowed_error_ratio

    return BurnRateResult(
        target=target,
        total_events=total_events,
        bad_events=bad_events,
        error_ratio=float(error_ratio),
        burn_rate=float(burn_rate),
    )


def calculate_bucket_burn_rate(
    *,
    bucket: MetricBucket,
    target: SLOTarget,
    bad_threshold: float,
) -> BurnRateResult:
    """Treat bucket samples at or above bad_threshold as bad events."""
    if not isinstance(bucket, MetricBucket):
        raise ValidationError("bucket must be a MetricBucket")

    if not isinstance(bad_threshold, int | float):
        raise ValidationError("bad_threshold must be numeric")

    values = bucket.values()
    bad_events = sum(1 for value in values if value >= bad_threshold)

    return calculate_burn_rate(
        total_events=len(values),
        bad_events=bad_events,
        target=target,
    )


def calculate_multi_window_burn_rates(
    *,
    buckets: tuple[MetricBucket, ...] | list[MetricBucket],
    target: SLOTarget,
    bad_threshold: float,
) -> tuple[BurnRateResult, ...]:
    """Calculate burn rates for multiple metric windows."""
    if not isinstance(buckets, tuple | list):
        raise ValidationError("buckets must be a list or tuple")

    return tuple(
        calculate_bucket_burn_rate(
            bucket=bucket,
            target=target,
            bad_threshold=bad_threshold,
        )
        for bucket in buckets
    )