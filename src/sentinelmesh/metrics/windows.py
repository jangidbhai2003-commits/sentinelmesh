from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sentinelmesh.core.clock import ensure_utc, format_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.metrics.series import MetricSample


@dataclass(frozen=True, slots=True)
class FixedWindowSpec:
    """Fixed-width metric bucket definition."""

    width_seconds: int

    def __post_init__(self) -> None:
        if not isinstance(self.width_seconds, int):
            raise ValidationError("window width must be an integer number of seconds")

        if self.width_seconds <= 0:
            raise ValidationError("window width must be positive")

    def floor(self, value: datetime) -> datetime:
        observed_at = ensure_utc(value)
        epoch = int(observed_at.timestamp())
        floored = epoch - (epoch % self.width_seconds)
        return datetime.fromtimestamp(floored, tz=timezone.utc)

    def end_for(self, start: datetime) -> datetime:
        return ensure_utc(start) + timedelta(seconds=self.width_seconds)


@dataclass(frozen=True, slots=True)
class MetricBucket:
    """Samples grouped into one fixed time window."""

    start: datetime
    end: datetime
    samples: tuple[MetricSample, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        start = ensure_utc(self.start)
        end = ensure_utc(self.end)

        if start >= end:
            raise ValidationError("bucket start must be earlier than bucket end")

        for sample in self.samples:
            if not isinstance(sample, MetricSample):
                raise ValidationError("bucket samples must be MetricSample values")
            if sample.observed_at < start or sample.observed_at >= end:
                raise ValidationError("sample does not fall inside bucket range")

        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)
        object.__setattr__(self, "samples", tuple(sorted(self.samples, key=lambda sample: sample.observed_at)))

    def values(self) -> tuple[float, ...]:
        return tuple(sample.value for sample in self.samples)

    def to_dict(self) -> dict[str, object]:
        return {
            "start": format_rfc3339(self.start),
            "end": format_rfc3339(self.end),
            "sample_count": len(self.samples),
            "values": list(self.values()),
        }


def bucket_samples(
    samples: tuple[MetricSample, ...] | list[MetricSample],
    spec: FixedWindowSpec,
    *,
    include_empty: bool = False,
) -> tuple[MetricBucket, ...]:
    """Group samples into fixed-width UTC windows."""
    if not isinstance(spec, FixedWindowSpec):
        raise ValidationError("spec must be a FixedWindowSpec")

    ordered = tuple(sorted(samples, key=lambda sample: sample.observed_at))

    if not ordered:
        return ()

    grouped: dict[datetime, list[MetricSample]] = {}

    for sample in ordered:
        if not isinstance(sample, MetricSample):
            raise ValidationError("samples must contain MetricSample values")
        start = spec.floor(sample.observed_at)
        grouped.setdefault(start, []).append(sample)

    starts = sorted(grouped)

    if include_empty:
        filled_starts = []
        current = starts[0]
        final = starts[-1]

        while current <= final:
            filled_starts.append(current)
            current = spec.end_for(current)

        starts = filled_starts

    buckets = []

    for start in starts:
        buckets.append(
            MetricBucket(
                start=start,
                end=spec.end_for(start),
                samples=tuple(grouped.get(start, ())),
            )
        )

    return tuple(buckets)