"""Error hierarchy for Signals and Systems module."""

from __future__ import annotations

import cmath
import math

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


def require_member(value: object, enum_cls, name: str) -> None:
    """Refuse a value that is not a member of ``enum_cls``: an ``if``/``elif`` chain must not let an unknown
    mode fall into its ``else`` branch and answer as if it were another one."""
    if value not in tuple(enum_cls):
        raise SignalsError(SignalsStatus.INVALID, f"{name} desconocido: {value!r}")


#: parameters where an infinite value has a meaning (noiseless channel, no upper limit, "any tolerance")
_INF_HAS_MEANING = frozenset({"snr_db", "eb_n0_db", "max_twist_db", "twist_db", "ceiling_db", "k_min", "k_max", "tol",
                              "rel_tol", "threshold_db"})


_isfinite = math.isfinite
_cisfinite = cmath.isfinite


def _finite(value, allow_inf: bool, depth: int = 0) -> bool:
    if isinstance(value, (float, complex)):
        if value != value:  # NaN, also inside a complex
            return False
        return allow_inf or abs(value) != math.inf
    if depth < 2 and isinstance(value, (list, tuple)):
        for item in value:
            cls = item.__class__
            if cls is float:
                if not _isfinite(item) and not _finite(item, allow_inf):
                    return False
            elif cls is complex:
                if not _cisfinite(item) and not _finite(item, allow_inf):
                    return False
            elif cls is not int and not _finite(item, allow_inf, depth + 1):
                return False
        return True
    kind = getattr(getattr(value, "dtype", None), "kind", None)
    if kind in ("f", "c"):
        import numpy

        return not numpy.isnan(value).any() and (allow_inf or not numpy.isinf(value).any())
    return True


def require_finite(function: str, arguments: dict, *, positive=(), nonempty=()) -> None:
    """Entry guard of a public engine function, called as its first statement with ``locals()``: no NaN (nor
    infinity, except where it means something), the ``positive`` arguments are > 0 and the ``nonempty`` ones
    have at least one element.

    Without it a NaN travels through the arithmetic and comes out as a result, and a zero rate or an empty
    sequence ends in a bare ``ZeroDivisionError`` / ``IndexError`` (audit of 2026-12-22).
    """
    for name, value in arguments.items():
        cls = value.__class__
        if not (cls is int or (cls is float and _isfinite(value))) and not _finite(value, name in _INF_HAS_MEANING):
            raise SignalsError(SignalsStatus.INVALID, f"{function}: {name} no es finito")
        if name in positive and value is not None and not value > 0:
            raise SignalsError(SignalsStatus.INVALID, f"{function}: {name} debe ser > 0 (recibido {value!r})")
        if name in nonempty and value is not None and len(value) == 0:
            raise SignalsError(SignalsStatus.EMPTY, f"{function}: {name} esta vacio")
