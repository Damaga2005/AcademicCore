"""Shared helpers for the symbolic (SymPy) part of the SignalsLab engine.

Design decision (user, 2026-12-19): SymPy is allowed *inside* the engine, but
only in the ``symbolic_*`` modules, so that exam answers given as formulas in
the statement's parameters (alpha, K, T, N, ...) are produced by the engine
instead of by a numeric instance chosen in a test.  SymPy is imported lazily:
if it is missing, the symbolic functions raise ``UNAVAILABLE`` (fail closed) and
the rest of the laboratory keeps working.

Independence note: tests of these modules must not use SymPy as the oracle of
its own result.  They compare with the official formula (Rule 11) and use
numeric oracles (NumPy/SciPy or the numeric engine) for property tests.
"""

from __future__ import annotations

from academic_core.domain.signals.errors import SignalsError, SignalsStatus


def sympy_module():
    try:
        import sympy  # noqa: PLC0415 - lazy by design
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise SignalsError(SignalsStatus.UNAVAILABLE, "SymPy is not installed: symbolic engine unavailable") from exc
    return sympy


def is_zero(expr) -> bool:
    """True only when SymPy *proves* ``expr == 0``; undecided counts as False."""
    sp = sympy_module()
    e = sp.simplify(sp.expand(expr))
    if e == 0:
        return True
    e2 = sp.simplify(sp.expand(e.rewrite(sp.exp)))
    return e2 == 0


def equivalent(a, b) -> bool:
    """Symbolic equality proved by SymPy (fail closed: undecided -> False)."""
    return is_zero(a - b)
