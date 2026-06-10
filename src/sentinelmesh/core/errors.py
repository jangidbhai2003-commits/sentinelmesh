from __future__ import annotations


class SentinelMeshError(Exception):
    """Base error for all SentinelMesh failures."""


class ValidationError(SentinelMeshError):
    """Raised when user-provided data violates a public contract."""


class ClockError(SentinelMeshError):
    """Raised when timestamps cannot be interpreted safely."""


class IdentifierError(SentinelMeshError):
    """Raised when an identifier cannot be created from the provided input."""