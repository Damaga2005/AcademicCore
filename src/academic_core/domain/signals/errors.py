"""Error hierarchy for Signals and Systems module."""

from __future__ import annotations

import cmath
import functools
import inspect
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


#: no physical quantity of the lab gets near these; beyond them the arithmetic overflows into inf/NaN
_MAX_MAGNITUDE = 1e307
#: a non-zero scalar smaller than this is a subnormal artefact: it ends in NaN or in a loop that never ends
_MIN_MAGNITUDE = 1e-300

_isfinite = math.isfinite
_cisfinite = cmath.isfinite
#: parameters that set how much work or memory a call takes, and the largest value accepted for them
_MAX_SIZE = 10_000_000
_SIZE_NAMES = frozenset("""N L n count num num_points n_points points n_samples length size order num_taps filter_len
    factor factor_L factor_M up_factor_L down_factor_M periods num_steps num_bits num_symbols n_symbols n_frames
    hop_size frame_len window_length channel_len burn_in sps samples_per_symbol n_sub padding_left padding_right
    rows cols grid_w grid_h grid_points period n_end max_order levels n_levels n_bins n_trials trials
    n_trials_per_hypothesis n_realizations n_iterations num_harmonics max_harmonic_K num_traces n_rx n_tx
    zero_padding search_lobes points_per_lobe span test_len max_lag probes""".split())


def _finite(value, allow_inf: bool, depth: int = 0) -> bool:
    if isinstance(value, (float, complex)):
        if value != value:  # NaN, also inside a complex
            return False
        size = abs(value)
        return size <= _MAX_MAGNITUDE or (allow_inf and size == math.inf)
    if depth < 2 and isinstance(value, (list, tuple)):
        if value:  # plain numeric sequences are settled by three C-level passes; any doubt falls to the loop
            first = value[0].__class__
            try:
                if first is float:
                    if _isfinite(sum(value)) and -_MAX_MAGNITUDE <= min(value) and max(value) <= _MAX_MAGNITUDE:
                        return True
                elif first is complex:
                    if _cisfinite(sum(value)) and max(map(abs, value)) <= _MAX_MAGNITUDE:
                        return True
            except (TypeError, ValueError, ArithmeticError):
                pass
        for item in value:
            cls = item.__class__
            if cls is float:
                if not -_MAX_MAGNITUDE <= item <= _MAX_MAGNITUDE and not _finite(item, allow_inf):
                    return False
            elif cls is complex:
                if not abs(item) <= _MAX_MAGNITUDE and not _finite(item, allow_inf):
                    return False
            elif cls is not int and not _finite(item, allow_inf, depth + 1):
                return False
        return True
    kind = getattr(getattr(value, "dtype", None), "kind", None)
    if kind in ("f", "c"):
        import numpy

        size = numpy.abs(value)
        if size.max(initial=0.0) <= _MAX_MAGNITUDE:  # a NaN makes the maximum NaN, so it fails here too
            return True
        return bool(((size <= _MAX_MAGNITUDE) | (numpy.isinf(size) & allow_inf)).all())
    return True


def require_finite(function: str, arguments: dict, *, positive=(), nonempty=()) -> None:
    """Entry guard of a public engine function, called as its first statement with ``locals()``: no NaN (nor
    infinity, except where it means something), no magnitude above ``_MAX_MAGNITUDE``, no size parameter above
    ``_MAX_SIZE``, the ``positive`` arguments are > 0 and the ``nonempty`` ones have at least one element.

    Without it a NaN travels through the arithmetic and comes out as a result, and a zero rate or an empty
    sequence ends in a bare ``ZeroDivisionError`` / ``IndexError`` (audit of 2026-12-22).
    """
    for name, value in arguments.items():
        cls = value.__class__
        if cls is int:
            if value > _MAX_SIZE and name in _SIZE_NAMES:
                raise SignalsError(SignalsStatus.INVALID, f"{function}: {name} demasiado grande ({value})")
        elif not (cls is float and _MIN_MAGNITUDE <= value <= _MAX_MAGNITUDE):
            if cls is float and 0.0 < abs(value) < _MIN_MAGNITUDE or not _finite(value, name in _INF_HAS_MEANING):
                raise SignalsError(SignalsStatus.INVALID,
                                   f"{function}: {name} no es finito o su magnitud no es utilizable")
        if name in positive and value is not None and not value > 0:
            raise SignalsError(SignalsStatus.INVALID, f"{function}: {name} debe ser > 0 (recibido {value!r})")
        if name in nonempty and value is not None and len(value) == 0:
            raise SignalsError(SignalsStatus.EMPTY, f"{function}: {name} esta vacio")


def require_size(function: str, count) -> None:
    """Refuse a derived length (duration x sample rate, ...) that would exhaust memory or time."""
    if not count <= _MAX_SIZE:
        raise SignalsError(SignalsStatus.INVALID, f"{function}: la longitud pedida ({count:.3g}) supera {_MAX_SIZE}")


_BUILTIN_FAILURES = (ValueError, ArithmeticError, IndexError, KeyError, MemoryError)
_TRANSLATED_TYPES: dict = {}


def _translated(function: str, exc: BaseException) -> BaseException:
    """``exc`` as a :class:`SignalsError` that is still an instance of its original class, so existing
    ``except ValueError`` / ``except ZeroDivisionError`` handlers keep working.  Typed errors of this
    package (``ControlError``) pass through."""
    original = type(exc)
    if original.__module__.startswith("academic_core"):
        return exc
    cls = _TRANSLATED_TYPES.get(original)
    if cls is None:
        try:
            cls = type(f"Signals{original.__name__}", (SignalsError, original), {})
        except TypeError:  # incompatible built-in layout (e.g. UnicodeError)
            cls = SignalsError
        _TRANSLATED_TYPES[original] = cls
    status = SignalsStatus.NUMERICAL_ERROR if isinstance(exc, ArithmeticError) else SignalsStatus.INVALID
    return cls(status, f"{function}: {exc}")


def fail_closed(func):
    """A public entry point never leaks a bare built-in exception: it raises a :class:`SignalsError`."""
    name = func.__qualname__

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except SignalsError:
            raise
        except _BUILTIN_FAILURES as exc:
            failure = _translated(name, exc)
            if failure is exc:
                raise
            raise failure from exc

    return wrapper


def engine_entry(func):
    """:func:`fail_closed` plus :func:`require_finite` on the arguments, for functions that do not call it."""
    name = func.__qualname__
    names = tuple(inspect.signature(func).parameters)

    @functools.wraps(func)
    def checked(*args, **kwargs):
        require_finite(name, {**dict(zip(names, args)), **kwargs})
        return func(*args, **kwargs)

    return fail_closed(checked)
