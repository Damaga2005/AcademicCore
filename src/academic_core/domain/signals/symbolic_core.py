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
from .errors import engine_entry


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


def _probe_values(sym, k):
    """A value for ``sym`` that respects its assumptions (k-th probe)."""
    import random  # noqa: PLC0415

    rng = random.Random(1000 * k + sum(map(ord, sym.name)))  # deterministic across processes
    if sym.is_integer:
        v = rng.randint(1, 9)
        if sym.is_negative:
            return -v
        if sym.is_nonzero is not False and not (sym.is_positive or sym.is_nonnegative):
            return v if rng.random() < 0.5 else -v
        return v
    v = rng.uniform(0.3, 3.0)
    if sym.is_negative:
        return -v
    if sym.is_positive or sym.is_nonnegative:
        return v
    return v if rng.random() < 0.5 else -v


@engine_entry
def numerically_zero(expr, probes: int = 6, rel_tol: float = 1e-9) -> bool:
    """Independent check of a symbolic zero: evaluate ``expr`` with Python's
    mpmath (via ``lambdify``, not SymPy's simplifier) at probe
    points that respect the symbols' assumptions.  Needs at least two points
    that evaluate; any point off zero -> False."""
    import cmath  # noqa: PLC0415

    sp = sympy_module()
    expr = sp.sympify(expr)
    syms = sorted(expr.free_symbols, key=lambda x: x.name)
    if not syms:
        try:
            return abs(complex(sp.N(expr, 30))) <= rel_tol
        except (TypeError, ValueError):
            return False
    try:
        f = sp.lambdify(syms, expr, modules="mpmath")
    except Exception:  # noqa: BLE001 - an expression we cannot evaluate is not confirmed
        return False
    ok = 0
    for k in range(probes):
        vals = [_probe_values(x, k) for x in syms]
        try:
            v = complex(f(*vals))
        except Exception:  # noqa: BLE001 - a point that does not evaluate is skipped
            continue
        if not cmath.isfinite(v):
            continue
        scale = 1.0 + max(abs(x) for x in vals)
        if abs(v) > rel_tol * scale * 1e3:
            return False
        ok += 1
    return ok >= 2


def equivalent(a, b) -> bool:
    """Equality proved by SymPy *and* confirmed numerically at probe points
    (fail closed: undecided or contradicted -> False)."""
    d = a - b
    return is_zero(d) and numerically_zero(d)
