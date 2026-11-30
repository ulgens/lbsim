"""
Domain exception hierarchy mapped to HTTP responses in `main.py`.
"""


class DomainError(Exception):
    """Base class for domain-level errors."""


class NotFoundError(DomainError):
    """The requested resource does not exist."""


class ConflictError(DomainError):
    """The request conflicts with current state (e.g. a duplicate id)."""


class InputError(DomainError):
    """The input is semantically invalid (e.g. path/body id mismatch)."""
