"""Error hierarchy for Signals and Systems module."""

from __future__ import annotations

from enum import Enum


class SignalsStatus(str, Enum):
    """Normalized status codes for Signals domain."""

    OK = "OK"
    INVALID = "INVALID"
    UNSTABLE = "UNSTABLE"
    NON_CAUSAL = "NON_CAUSAL"
    DIVERGENT = "DIVERGENT"
    DIMENSION_MISMATCH = "DIMENSION_MISMATCH"
    NUMERICAL_ERROR = "NUMERICAL_ERROR"
    NOT_FOUND = "NOT_FOUND"
    INCONSISTENT = "INCONSISTENT"
    EMPTY = "EMPTY"
    UNAVAILABLE = "UNAVAILABLE"  # optional backend (e.g. SymPy) not installed


class SignalsError(Exception):
    """Exception raised by Signals and Systems domain operations."""

    def __init__(self, status: SignalsStatus, message: str) -> None:
        super().__init__(f"[{status.value}] {message}")
        self.status = status
        self.message = message
