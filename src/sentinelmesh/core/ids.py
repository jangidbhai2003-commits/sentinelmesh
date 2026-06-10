from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from sentinelmesh.core.errors import IdentifierError

_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]$")


@dataclass(frozen=True, slots=True)
class StableId:
    """A stable identifier used for events, incidents, and rules."""

    value: str

    def __post_init__(self) -> None:
        if not is_valid_slug(self.value):
            raise IdentifierError(f"invalid stable identifier: {self.value!r}")

    def __str__(self) -> str:
        return self.value


def is_valid_slug(value: str) -> bool:
    """Return whether a value is safe as a public stable identifier."""
    if not isinstance(value, str):
        return False
    return bool(_SLUG_PATTERN.fullmatch(value))


def slugify(parts: list[str] | tuple[str, ...]) -> str:
    """Create a readable slug from public string parts."""
    if not parts:
        raise IdentifierError("at least one slug part is required")

    cleaned: list[str] = []

    for part in parts:
        if not isinstance(part, str):
            raise IdentifierError("slug parts must be strings")

        lowered = part.strip().lower()
        lowered = re.sub(r"[^a-z0-9._-]+", "-", lowered)
        lowered = re.sub(r"-{2,}", "-", lowered)
        lowered = lowered.strip("-._")

        if lowered:
            cleaned.append(lowered)

    if not cleaned:
        raise IdentifierError("slug parts did not contain usable text")

    candidate = ".".join(cleaned)

    if len(candidate) > 64:
        digest = hashlib.sha1(candidate.encode("utf-8")).hexdigest()[:10]
        candidate = f"{candidate[:50].rstrip('.-_')}.{digest}"

    if not is_valid_slug(candidate):
        raise IdentifierError(f"could not create valid slug from: {parts!r}")

    return candidate


def fingerprint(parts: list[str] | tuple[str, ...], *, prefix: str) -> StableId:
    """Create a deterministic compact identifier from ordered parts."""
    if not is_valid_slug(prefix):
        raise IdentifierError("prefix must be a valid slug")

    if not parts:
        raise IdentifierError("at least one fingerprint part is required")

    joined = "\x1f".join(str(part) for part in parts)
    digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:20]
    return StableId(f"{prefix}.{digest}")


def stable_join(parts: list[str] | tuple[str, ...]) -> str:
    """Join non-empty text parts into a stable display path."""
    if not parts:
        raise IdentifierError("at least one part is required")

    normalized: list[str] = []

    for part in parts:
        if not isinstance(part, str) or not part.strip():
            raise IdentifierError("all parts must be non-empty strings")
        normalized.append(part.strip())

    return "/".join(normalized)