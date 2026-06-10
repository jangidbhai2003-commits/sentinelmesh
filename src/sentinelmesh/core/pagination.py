from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Page:
    """A single page of ordered records."""

    items: tuple[object, ...]
    next_cursor: str | None
    total_before_limit: int

    def has_more(self) -> bool:
        return self.next_cursor is not None


def clamp_limit(limit: int | None, *, default: int = 50, maximum: int = 500) -> int:
    """Clamp a requested page limit into a safe range."""
    if limit is None:
        return default

    if not isinstance(limit, int):
        raise ValueError("limit must be an integer")

    if limit <= 0:
        raise ValueError("limit must be positive")

    return min(limit, maximum)