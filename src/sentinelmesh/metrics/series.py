from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable

from sentinelmesh.core.clock import ensure_utc, format_rfc3339
from sentinelmesh.core.errors import ValidationError
from sentinelmesh.core.ids import slugify


@dataclass(frozen=True, slots=True)
class MetricSample:
    """One numeric metric value observed at a specific time."""

    name: str
    service: str
    environment: str
    observed_at: datetime
    value: float
    unit: str = "count"
    tags: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", slugify([self.name]))
        object.__setattr__(self, "service", slugify([self.service]))
        object.__setattr__(self, "environment", slugify([self.environment]))
        object.__setattr__(self, "observed_at", ensure_utc(self.observed_at))

        if not isinstance(self.value, int | float):
            raise ValidationError("metric sample value must be numeric")

        object.__setattr__(self, "value", float(self.value))

        if not isinstance(self.unit, str) or not self.unit.strip():
            raise ValidationError("metric sample unit must be a non-empty string")

        object.__setattr__(self, "unit", self.unit.strip())

        normalized_tags: dict[str, str] = {}
        for key, value in self.tags.items():
            if not isinstance(key, str) or not key.strip():
                raise ValidationError("metric tag keys must be non-empty strings")
            if not isinstance(value, str):
                raise ValidationError("metric tag values must be strings")
            normalized_tags[key.strip()] = value.strip()

        object.__setattr__(self, "tags", normalized_tags)

    def identity(self) -> tuple[str, str, str, str]:
        """Return the logical series identity for this sample."""
        return (self.name, self.service, self.environment, self.unit)

    def to_dict(self) -> dict[str, object]:
        """Serialize this sample into a stable public dictionary."""
        return {
            "name": self.name,
            "service": self.service,
            "environment": self.environment,
            "observed_at": format_rfc3339(self.observed_at),
            "value": self.value,
            "unit": self.unit,
            "tags": dict(self.tags),
        }


@dataclass(frozen=True, slots=True)
class MetricSeries:
    """Ordered collection of samples belonging to one metric identity."""

    name: str
    service: str
    environment: str
    unit: str
    samples: tuple[MetricSample, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", slugify([self.name]))
        object.__setattr__(self, "service", slugify([self.service]))
        object.__setattr__(self, "environment", slugify([self.environment]))

        if not isinstance(self.unit, str) or not self.unit.strip():
            raise ValidationError("metric series unit must be a non-empty string")

        object.__setattr__(self, "unit", self.unit.strip())

        expected_identity = (self.name, self.service, self.environment, self.unit)

        sorted_samples = tuple(sorted(self.samples, key=lambda sample: sample.observed_at))

        for sample in sorted_samples:
            if sample.identity() != expected_identity:
                raise ValidationError("metric sample identity does not match series identity")

        object.__setattr__(self, "samples", sorted_samples)

    @classmethod
    def from_samples(cls, samples: Iterable[MetricSample]) -> "MetricSeries":
        """Build a series from samples that all share one identity."""
        ordered = tuple(samples)
        if not ordered:
            raise ValidationError("at least one metric sample is required")

        first = ordered[0]
        return cls(
            name=first.name,
            service=first.service,
            environment=first.environment,
            unit=first.unit,
            samples=ordered,
        )

    def values(self) -> tuple[float, ...]:
        return tuple(sample.value for sample in self.samples)

    def observed_range(self) -> tuple[datetime, datetime]:
        if not self.samples:
            raise ValidationError("cannot get range for an empty metric series")

        return (self.samples[0].observed_at, self.samples[-1].observed_at)

    def filter_tags(self, required_tags: dict[str, str]) -> "MetricSeries":
        """Return samples containing all requested tag pairs."""
        if not isinstance(required_tags, dict):
            raise ValidationError("required_tags must be a dictionary")

        filtered = []

        for sample in self.samples:
            matched = True
            for key, value in required_tags.items():
                if sample.tags.get(key) != value:
                    matched = False
                    break

            if matched:
                filtered.append(sample)

        return MetricSeries(
            name=self.name,
            service=self.service,
            environment=self.environment,
            unit=self.unit,
            samples=tuple(filtered),
        )