"""Pointwise (sample-by-sample) systems used in exam statements.

Each operator accepts either a :class:`Signal` (and returns a Signal on the same
axis) or a plain sequence of samples (and returns a list), so it can be fed both
to signal analysis and to :func:`lti.verify_discrete_system_properties`.

- :func:`half_wave_rectify`: y = max(0, x) (memoryless, non-linear).
- :func:`square_law`: y = x^2 (memoryless, non-linear).
- :func:`power_law`: y = x^p, integer p >= 1.
- :func:`signum`: y = sign(x) (hard limiter).
- :func:`alternate_sign`: y[n] = (-1)^n x[n] (linear, time-varying; shifts the
  spectrum by F = 1/2, i.e. spectral inversion / lowpass-to-highpass).

Added 2026-12-19 so the engine, not the test, applies the system of the
statement (rule 11).
"""

from __future__ import annotations

import math
from typing import Callable, Sequence, Union

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Signal, SignalKind
from .errors import engine_entry

SignalOrSeq = Union[Signal, Sequence[float]]


def _real(v) -> float:
    if isinstance(v, complex):
        if v.imag != 0.0:
            raise SignalsError(SignalsStatus.INVALID, "this system is defined for real signals")
        v = v.real
    x = float(v)
    if not math.isfinite(x):
        raise SignalsError(SignalsStatus.INVALID, "samples must be finite")
    return x


def _apply(x: SignalOrSeq, op: Callable[[int, float], float]) -> SignalOrSeq:
    if isinstance(x, Signal):
        vals = tuple(op(i, _real(v)) for i, v in enumerate(x.values))
        return Signal(kind=x.kind, axis=x.axis, values=vals, fm=x.fm, name=x.name)
    return [op(i, _real(v)) for i, v in enumerate(x)]


def half_wave_rectify(x: SignalOrSeq) -> SignalOrSeq:
    """y = max(0, x)."""
    return _apply(x, lambda _i, v: v if v > 0.0 else 0.0)


def square_law(x: SignalOrSeq) -> SignalOrSeq:
    """y = x^2."""
    return _apply(x, lambda _i, v: v * v)


@engine_entry
def power_law(x: SignalOrSeq, p: int) -> SignalOrSeq:
    """y = x^p for an integer p >= 1 (e.g. the cubic block y = x^3)."""
    if int(p) != p or p < 1:
        raise SignalsError(SignalsStatus.INVALID, "p must be an integer >= 1")
    return _apply(x, lambda _i, v: v ** int(p))


def signum(x: SignalOrSeq) -> SignalOrSeq:
    """y = sign(x): +1 for x > 0, -1 for x < 0, 0 at x = 0."""
    return _apply(x, lambda _i, v: 1.0 if v > 0.0 else (-1.0 if v < 0.0 else 0.0))


def alternate_sign(x: SignalOrSeq) -> SignalOrSeq:
    """y[n] = (-1)^n x[n], with n the sample index (axis coordinate for a Signal).

    For a Signal the axis must be integer-valued with unit step (a discrete-time
    sequence), so n is read from the axis, not from the list position.
    """
    if isinstance(x, Signal):
        if x.kind == SignalKind.ANALOG_MODEL or abs(x.axis.step - 1.0) > 1e-12 \
                or abs(x.axis.origin - round(x.axis.origin)) > 1e-12:
            raise SignalsError(SignalsStatus.INVALID, "alternate_sign needs a sequence on an integer axis")
        n0 = int(round(x.axis.origin))
        return _apply(x, lambda i, v: -v if (n0 + i) % 2 else v)
    return _apply(x, lambda i, v: -v if i % 2 else v)
