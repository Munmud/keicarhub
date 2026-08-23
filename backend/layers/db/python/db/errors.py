"""Typed exceptions for the db layer (replaces the Node err.name tag convention).

Handlers map these to HTTP status codes: ValidationError -> 400, NotFoundError -> 404,
ConflictError -> 409. InternalLeakError is a programmer-error tripwire (500).
"""


class ValidationError(ValueError):
    """Bad input: missing/invalid fields, illegal enum values, illegal transitions."""


class NotFoundError(LookupError):
    """Entity does not exist (order/listing/customer id)."""


class ConflictError(RuntimeError):
    """Concurrent modification — the caller should reload and retry."""


class InternalLeakError(RuntimeError):
    """An internal_* field reached a public surface — never ship this response."""
