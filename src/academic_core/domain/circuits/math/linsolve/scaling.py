"""Explicit two-sided diagonal equilibration (F8-D2, HIGH_PRECISION only).

Transform
---------

For ``A x = b`` with ``A`` an n x n ``DecimalComplex`` matrix, build
positive real diagonal matrices ``D_L`` and ``D_R`` (stored as plain
``Decimal`` scale vectors ``row_scale`` / ``col_scale``):

* ``row_scale[i] = 1 / max_j |A[i][j]|`` (``1`` when row ``i`` is exactly
  zero — a zero row carries no scale information and is left for the
  structural rank analysis);
* with ``A1 = D_L A``, ``col_scale[j] = 1 / max_i |A1[i][j]|``
  (``1`` for exactly-zero columns);
* ``A' = D_L A D_R``, ``b' = D_L b``; solve ``A' x' = b'``;
* recover ``x = D_R x'``.

All factors are ``Decimal`` values computed under the explicit working
context. They are approximations (like everything on the decimal side),
but that is harmless: scaling is a *numerical tool*, and any rounding
it introduces is accounted for in the backward error of the final
solution, which is evaluated on the ORIGINAL system.

Why the solution is preserved
-----------------------------

``x = D_R x'`` recovers the solution by substitution:
``A (D_R x') = D_L^{-1} (D_L A D_R) x' = D_L^{-1} b' = b``.
No physics is involved; this is pure algebra, valid for any system.

Why the rank is preserved
-------------------------

``D_L`` and ``D_R`` are diagonal with strictly positive (hence nonzero)
entries, therefore invertible. Left/right multiplication by invertible
matrices preserves rank: ``rank(A') = rank(A)`` and
``rank([A' | b']) = rank([A | b])`` as mathematical facts. (Numerically,
pivot *decisions* change — that is the purpose of scaling.)

Why units do not matter
-----------------------

Changing the unit of equation ``i`` multiplies row ``i`` by a factor
``k_i``; changing the unit of unknown ``j`` divides column ``j`` by
``u_j``. Both are absorbed into ``D_L``/``D_R`` up to the working
rounding, so the recovered ``x`` is invariant: the solver never sees
physical units, only the dimensionless equilibrated system whose
entries are O(1) unless the original data was exactly zero.

Exact mode never scales: exact arithmetic needs no equilibration, and
routing ``Decimal`` scale factors into the exact path would contaminate
it. ``equilibrate`` therefore accepts decimal matrices only.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex, _mk
from academic_core.domain.circuits.math.trig import make_context

_ZERO_DC = _mk(Decimal(0), Decimal(0))


def _row_scales(A: tuple[tuple[DecimalComplex, ...], ...]) -> tuple[Decimal, ...]:
    ctx = make_context()
    c_div = ctx.divide
    c_sqrt = ctx.sqrt
    one = Decimal(1)
    zero = Decimal(0)
    scales = []
    for row in A:
        best_sq = zero
        best_e = None
        for e in row:
            if e.re or e.im:
                sq = e.squared_modulus()
                if sq > best_sq:
                    best_sq = sq
                    best_e = e
        if best_e is None:
            scales.append(one)
        elif not best_e.im:
            scales.append(c_div(one, best_e.re.copy_abs()))
        else:
            scales.append(c_div(one, c_sqrt(best_sq)))
    return tuple(scales)


def _col_scales(A: tuple[tuple[DecimalComplex, ...], ...]) -> tuple[Decimal, ...]:
    ctx = make_context()
    c_div = ctx.divide
    c_sqrt = ctx.sqrt
    n = len(A)
    zero = Decimal(0)
    one = Decimal(1)
    max_sq = [zero] * n
    best_e: list[DecimalComplex | None] = [None] * n
    for row in A:
        for j, e in enumerate(row):
            if e.re or e.im:
                sq = e.squared_modulus()
                if sq > max_sq[j]:
                    max_sq[j] = sq
                    best_e[j] = e
    out = []
    for j in range(n):
        be = best_e[j]
        if be is None:
            out.append(one)
        elif not be.im:
            out.append(c_div(one, be.re.copy_abs()))
        else:
            out.append(c_div(one, c_sqrt(max_sq[j])))
    return tuple(out)


def equilibrate(
    A: tuple[tuple[DecimalComplex, ...], ...],
    b: tuple[DecimalComplex, ...],
) -> tuple[tuple, tuple, tuple[Decimal, ...], tuple[Decimal, ...]]:
    """Return ``(A2, b2, row_scale, col_scale)`` with ``A2 = D_L A D_R``.

    For exact-zero rows/columns the corresponding scale factor is ``1``
    (documented above); such rows/columns are structural facts for the
    rank analysis, not scaling failures.
    """
    ctx = make_context()
    c_mul = ctx.multiply
    n = len(A)
    row_scale = _row_scales(A)
    z = _ZERO_DC
    a1 = tuple(
        tuple(
            z if (not e.re and not e.im) else _mk(c_mul(rs, e.re), c_mul(rs, e.im))
            for e in row
        )
        for rs, row in zip(row_scale, A)
    )
    col_scale = _col_scales(a1)
    a2 = tuple(
        tuple(
            z if (not e.re and not e.im) else _mk(c_mul(e.re, cs), c_mul(e.im, cs))
            for e, cs in zip(row, col_scale)
        )
        for row in a1
    )
    b2 = tuple(
        _mk(c_mul(rs, bi.re), c_mul(rs, bi.im))
        for rs, bi in zip(row_scale, b)
    )
    return a2, b2, row_scale, col_scale


def unscale(
    x2: tuple[DecimalComplex, ...],
    col_scale: tuple[Decimal, ...],
) -> tuple[DecimalComplex, ...]:
    """Recover ``x = D_R x'`` from the scaled solution."""
    ctx = make_context()
    c_mul = ctx.multiply
    return tuple(
        _mk(c_mul(xj.re, cs), c_mul(xj.im, cs))
        for xj, cs in zip(x2, col_scale)
    )
