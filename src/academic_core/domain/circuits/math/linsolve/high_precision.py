"""High-precision complex linear solve (F8-D2, HIGH_PRECISION mode).

Pipeline: equilibrate (two-sided diagonal scaling, see ``scaling.py``) →
Gauss-Jordan elimination with deterministic partial pivoting (maximum
modulus, ties broken by lowest row index) → structural rank analysis →
solution recovery ``x = D_R x'`` → residual and backward error evaluated
on the ORIGINAL system → explicit status policy.

Pivot comparisons use ``squared_modulus`` (monotonic with the modulus,
cheaper, no roots): ordering is identical, and only the final reported
ratio takes a square root.

D2 solver policy (documented thresholds, not mathematical truths):

* ``BE_TOL = 1E-30`` — a computed solution is accepted as SOLVED only if
  its backward error does not exceed this. Rationale: the working floor
  is ~1E-50; O(N^3) accumulation over dozens of rows costs a handful of
  digits, so 1E-30 demands strong evidence while staying far above the
  noise floor.
* ``PIVOT_FLOOR = 1E-40`` — on the equilibrated (O(1)) system, a pivot
  smaller than this relative to the matrix scale is too close to the
  working floor to certify: the elimination may have rounded a true
  zero, or rounding may have created a fake nonzero. Either way the
  rank evidence is inconclusive → NUMERICALLY_UNCERTAIN, never a
  fabricated SINGULAR/INCONSISTENT.
* ``RHS_FLOOR_REL = 1E-40`` — a structurally zero row whose right-hand
  side is nonzero but below ``RHS_FLOOR_REL * max|b'|`` is treated as
  noise-ambiguous → NUMERICALLY_UNCERTAIN rather than INCONSISTENT.

Structural facts (exact-zero pivots / rows in the working-precision
computation) classify SINGULAR vs INCONSISTENT exactly as in the exact
mode — with the documented caveat that they describe the rounded
problem, which is precisely why the uncertainty guards above exist.

What is reported when the evidence is inconclusive: the computed
solution (when one exists), the residual, the backward error, the
pivot ratio, the growth factor, and diagnostics explaining which check
failed. NUMERICALLY_UNCERTAIN is a verdict about evidence, not a
missing value.
"""

from __future__ import annotations

import threading
from decimal import Decimal

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex, _mk
from academic_core.domain.circuits.math.linsolve.result import SolveStatus
from academic_core.domain.circuits.math.linsolve.scaling import equilibrate, unscale
from academic_core.domain.circuits.math.trig import make_context

BE_TOL = Decimal("1E-30")
PIVOT_FLOOR = Decimal("1E-40")
RHS_FLOOR_REL = Decimal("1E-40")


def _max_entry_sqmod(rows: tuple[tuple[DecimalComplex, ...], ...]) -> Decimal:
    best = Decimal(0)
    for row in rows:
        for e in row:
            m = e.squared_modulus()
            if m > best:
                best = m
    return best


# CI-16 E4 (§19.4 «reutilización de factorización»): the elimination of ``A`` (scales,
# pivot order, multipliers) depends on ``A`` alone. When the same ``A`` comes back (a
# fixed-step linear transient solves it once per step), the recorded operations are
# **replayed on the new b in the same order**, so every result field is bit-identical to a
# full solve. The residual, backward error and status are still computed per call on the
# original system: the verification is not cached. One entry per thread, full rank only.
# The key is the **representation** of every entry of ``A`` (``Decimal.as_tuple``: sign,
# digits, exponent), not its value: ``Decimal("1.0") == Decimal("1.00")`` and ``-0 == 0``
# are true, and reusing operations recorded for another representation could change the
# exponent of a result. Plus the context's precision and rounding.
_CACHE = threading.local()


def _representation(A) -> tuple:
    return tuple(tuple((e.re.as_tuple(), e.im.as_tuple()) for e in row) for row in A)


def _same_representation(A, B) -> bool:
    """Short-circuiting exact representation check (Decimal.as_tuple)."""
    if len(A) != len(B):
        return False
    for row_a, row_b in zip(A, B):
        if len(row_a) != len(row_b):
            return False
        for ea, eb in zip(row_a, row_b):
            if ea is eb:
                continue
            if ea.re.as_tuple() != eb.re.as_tuple() or ea.im.as_tuple() != eb.im.as_tuple():
                return False
    return True


def hp_solve(
    A: tuple[tuple[DecimalComplex, ...], ...],
    b: tuple[DecimalComplex, ...],
) -> dict:
    """Solve ``A x = b`` in high precision.

    Returns a dict with status, solution (on the original system) or
    None, rank estimates, residual, residual_norm, backward_error,
    growth_factor, scales, and notes. Inputs are never mutated.
    """
    ctx = make_context()
    rec = getattr(_CACHE, "entry", None)
    if rec is not None and rec[0] == (ctx.prec, ctx.rounding):
        # Fast O(1) path for repeated fixed-step transient solves with the exact same immutable A
        if rec[2] is A or _same_representation(A, rec[2]):
            return _replay(rec[1], A, b, ctx)
    out, record = _hp_solve_full(A, b, ctx)
    if record is not None:
        _CACHE.entry = ((ctx.prec, ctx.rounding), record, A)
    return out


def _replay(rec: dict, A, b, ctx) -> dict:
    """The recorded elimination of ``A`` applied to ``b``: same ops, same order, same values."""
    n = len(A)
    row_scale, col_scale = rec["row_scale"], rec["col_scale"]
    growth_sq = rec["growth_A_sq"]
    c_mul = ctx.multiply
    if rec.get("es_real") and all(not bi.im for bi in b):
        zero_d = Decimal(0)
        c_div = ctx.divide
        c_sub = ctx.subtract
        bcol_r = [c_mul(row_scale[i], b[i].re) for i in range(n)]
        for v in bcol_r:
            if v:
                m = c_mul(v, v)
                if m > growth_sq:
                    growth_sq = m
        for row, best, piv, factors in rec["ops"]:
            bcol_r[row], bcol_r[best] = bcol_r[best], bcol_r[row]
            vb = bcol_r[row]
            if vb:
                nv = c_div(vb, piv.re)
                bcol_r[row] = nv
                m = c_mul(nv, nv)
                if m > growth_sq:
                    growth_sq = m
                for r, factor in factors:
                    nv_r = c_sub(bcol_r[r], c_mul(factor.re, nv))
                    bcol_r[r] = nv_r
                    if nv_r:
                        m = c_mul(nv_r, nv_r)
                        if m > growth_sq:
                            growth_sq = m
        growth = ctx.sqrt(growth_sq) if growth_sq != 0 else zero_d
        x_prime = [DecimalComplex.zero()] * n
        for col, r in rec["pivot_row_of_col"].items():
            x_prime[col] = _mk(bcol_r[r], zero_d)
        return _full_rank_tail(A, b, x_prime, row_scale, col_scale, growth, rec["amax"],
                               rec["pivot_sqmods"], [rec["note0"]], ctx)
    bcol = [_mk(c_mul(row_scale[i], b[i].re), c_mul(row_scale[i], b[i].im)) for i in range(n)]
    for e in bcol:
        m = e.squared_modulus()
        if m > growth_sq:
            growth_sq = m
    for row, best, piv, factors in rec["ops"]:
        bcol[row], bcol[best] = bcol[best], bcol[row]
        vb = bcol[row]
        if vb.re or vb.im:
            nv = vb / piv
            bcol[row] = nv
            m = nv.squared_modulus()
            if m > growth_sq:
                growth_sq = m
            for r, factor in factors:
                bcol[r] = bcol[r] - factor * nv
                m = bcol[r].squared_modulus()
                if m > growth_sq:
                    growth_sq = m
    growth = ctx.sqrt(growth_sq) if growth_sq != 0 else Decimal(0)
    x_prime = [DecimalComplex.zero()] * n
    for col, r in rec["pivot_row_of_col"].items():
        x_prime[col] = bcol[r]
    return _full_rank_tail(A, b, x_prime, row_scale, col_scale, growth, rec["amax"],
                           rec["pivot_sqmods"], [rec["note0"]], ctx)


def _hp_solve_full(A, b, ctx) -> tuple[dict, dict | None]:
    n = len(A)
    notes: list[str] = []
    a2, b2, row_scale, col_scale = equilibrate(A, b)
    notes.append(
        "scaling: two-sided diagonal equilibration A'=D_L A D_R, b'=D_L b; "
        "solution recovered as x=D_R x'"
    )
    es_real_a = all(not e.im for row in a2 for e in row)
    es_real = es_real_a and all(not e.im for e in b2)
    if es_real:
        zero_d = Decimal(0)
        c_mul = ctx.multiply
        c_div = ctx.divide
        c_sub = ctx.subtract
        aug_r_mat: list[list[Decimal]] = [[e.re for e in a2[i]] + [b2[i].re] for i in range(n)]
        initial_sq = Decimal(0)
        for i in range(n):
            row_i = aug_r_mat[i]
            for k in range(n):
                v = row_i[k]
                if v:
                    m = c_mul(v, v)
                    if m > initial_sq:
                        initial_sq = m
        growth_sq = initial_sq
        growth_A_sq = initial_sq
        gA_exp = growth_A_sq.adjusted() if growth_A_sq else -10**9
        for i in range(n):
            v = aug_r_mat[i][n]
            if v:
                m = c_mul(v, v)
                if m > growth_sq:
                    growth_sq = m
        g_exp = growth_sq.adjusted() if growth_sq else -10**9
        ops: list = []
        pivot_row_of_col: dict[int, int] = {}
        pivot_sqmods: list[Decimal] = []
        row = 0
        for col in range(n):
            best = None
            bestm = zero_d
            for r in range(row, n):
                v = aug_r_mat[r][col]
                if v:
                    m = c_mul(v, v)
                    if best is None or m > bestm:
                        best, bestm = r, m
            if best is None or bestm == 0:
                continue
            aug_r_mat[row], aug_r_mat[best] = aug_r_mat[best], aug_r_mat[row]
            aug_row = aug_r_mat[row]
            piv = aug_row[col]
            nz_piv_a: list[tuple[int, Decimal]] = []
            for k in range(n):
                v = aug_row[k]
                if v:
                    nv = c_div(v, piv)
                    aug_row[k] = nv
                    nz_piv_a.append((k, nv))
                    if 2 * nv.adjusted() + 2 > gA_exp:
                        m = c_mul(nv, nv)
                        if m > growth_A_sq:
                            growth_A_sq = m
                            gA_exp = m.adjusted()
                            if m > growth_sq:
                                growth_sq = m
                                g_exp = gA_exp
            vb = aug_row[n]
            if vb:
                nv_b = c_div(vb, piv)
                aug_row[n] = nv_b
                if 2 * nv_b.adjusted() + 2 > g_exp:
                    m_b = c_mul(nv_b, nv_b)
                    if m_b > growth_sq:
                        growth_sq = m_b
                        g_exp = m_b.adjusted()
            else:
                nv_b = zero_d
            factors = []
            for r in range(n):
                if r == row:
                    continue
                aug_r = aug_r_mat[r]
                factor = aug_r[col]
                if factor:
                    factors.append((r, _mk(factor, zero_d)))
                    for k, pv in nz_piv_a:
                        nv = c_sub(aug_r[k], c_mul(factor, pv))
                        aug_r[k] = nv
                        if nv and 2 * nv.adjusted() + 2 > gA_exp:
                            m = c_mul(nv, nv)
                            if m > growth_A_sq:
                                growth_A_sq = m
                                gA_exp = m.adjusted()
                                if m > growth_sq:
                                    growth_sq = m
                                    g_exp = gA_exp
                    if nv_b:
                        nv_rb = c_sub(aug_r[n], c_mul(factor, nv_b))
                        aug_r[n] = nv_rb
                        if nv_rb and 2 * nv_rb.adjusted() + 2 > g_exp:
                            m_rb = c_mul(nv_rb, nv_rb)
                            if m_rb > growth_sq:
                                growth_sq = m_rb
                                g_exp = m_rb.adjusted()
            ops.append((row, best, _mk(piv, zero_d), tuple(factors)))
            pivot_row_of_col[col] = row
            pivot_sqmods.append(bestm)
            row += 1
        aug = (
            None
            if row == n
            else [[_mk(v, zero_d) for v in aug_r_mat[i]] for i in range(n)]
        )
    else:
        zero_d = Decimal(0)
        c_mul = ctx.multiply
        c_div = ctx.divide
        c_add = ctx.add
        c_sub = ctx.subtract
        aug_re: list[list[Decimal]] = [[e.re for e in a2[i]] + [b2[i].re] for i in range(n)]
        aug_im: list[list[Decimal]] = [[e.im for e in a2[i]] + [b2[i].im] for i in range(n)]
        initial_sq = zero_d
        for i in range(n):
            r_re, r_im = aug_re[i], aug_im[i]
            for k in range(n):
                vr, vi = r_re[k], r_im[k]
                if vr or vi:
                    m = c_add(c_mul(vr, vr), c_mul(vi, vi)) if vi else c_mul(vr, vr)
                    if m > initial_sq:
                        initial_sq = m
        growth_sq = initial_sq
        growth_A_sq = initial_sq
        gA_exp = growth_A_sq.adjusted() if growth_A_sq else -10**9
        for i in range(n):
            vr, vi = aug_re[i][n], aug_im[i][n]
            if vr or vi:
                m = c_add(c_mul(vr, vr), c_mul(vi, vi)) if vi else c_mul(vr, vr)
                if m > growth_sq:
                    growth_sq = m
        g_exp = growth_sq.adjusted() if growth_sq else -10**9
        ops = []
        pivot_row_of_col = {}
        pivot_sqmods = []
        row = 0
        for col in range(n):
            best = None
            bestm = zero_d
            for r in range(row, n):
                vr, vi = aug_re[r][col], aug_im[r][col]
                if vr or vi:
                    m = c_add(c_mul(vr, vr), c_mul(vi, vi)) if vi else c_mul(vr, vr)
                    if best is None or m > bestm:
                        best, bestm = r, m
            if best is None or bestm == 0:
                continue
            aug_re[row], aug_re[best] = aug_re[best], aug_re[row]
            aug_im[row], aug_im[best] = aug_im[best], aug_im[row]
            row_re, row_im = aug_re[row], aug_im[row]
            pr, pi = row_re[col], row_im[col]
            piv_dc = _mk(pr, pi)
            piv_den = c_add(c_mul(pr, pr), c_mul(pi, pi)) if pi else None
            nz_piv_c: list[tuple[int, Decimal, Decimal]] = []
            for k in range(n):
                vr, vi = row_re[k], row_im[k]
                if vr or vi:
                    if piv_den is None:
                        if not vi:
                            nr, ni = c_div(vr, pr), zero_d
                        else:
                            nr, ni = c_div(vr, pr), c_div(vi, pr)
                    else:
                        nr = c_div(c_add(c_mul(vr, pr), c_mul(vi, pi)), piv_den)
                        ni = c_div(c_sub(c_mul(vi, pr), c_mul(vr, pi)), piv_den)
                    row_re[k], row_im[k] = nr, ni
                    nz_piv_c.append((k, nr, ni))
                    if ni:
                        e_hi = nr.adjusted() if (nr and nr.adjusted() > ni.adjusted()) else ni.adjusted()
                        if 2 * e_hi + 3 > gA_exp:
                            m = c_add(c_mul(nr, nr), c_mul(ni, ni))
                            if m > growth_A_sq:
                                growth_A_sq = m
                                gA_exp = m.adjusted()
                                if m > growth_sq:
                                    growth_sq = m
                                    g_exp = gA_exp
                    elif nr and 2 * nr.adjusted() + 2 > gA_exp:
                        m = c_mul(nr, nr)
                        if m > growth_A_sq:
                            growth_A_sq = m
                            gA_exp = m.adjusted()
                            if m > growth_sq:
                                growth_sq = m
                                g_exp = gA_exp
            vbr, vbi = row_re[n], row_im[n]
            if vbr or vbi:
                piv_b_dc = _mk(vbr, vbi) / piv_dc
                pbr, pbi = piv_b_dc.re, piv_b_dc.im
                row_re[n], row_im[n] = pbr, pbi
                m_b = piv_b_dc.squared_modulus()
                if m_b > growth_sq:
                    growth_sq = m_b
                    g_exp = m_b.adjusted()
            else:
                piv_b_dc = None
                pbr = pbi = zero_d
            factors = []
            for r in range(n):
                if r == row:
                    continue
                r_re, r_im = aug_re[r], aug_im[r]
                fr, fi = r_re[col], r_im[col]
                if fr or fi:
                    factor_dc = _mk(fr, fi)
                    factors.append((r, factor_dc))
                    if not fi:
                        for k, pvr, pvi in nz_piv_c:
                            nr = c_sub(r_re[k], c_mul(fr, pvr))
                            if pvi:
                                ni = c_sub(r_im[k], c_mul(fr, pvi))
                            else:
                                ni = r_im[k]
                            r_re[k], r_im[k] = nr, ni
                            if ni:
                                e_hi = nr.adjusted() if (nr and nr.adjusted() > ni.adjusted()) else ni.adjusted()
                                if 2 * e_hi + 3 > gA_exp:
                                    m = c_add(c_mul(nr, nr), c_mul(ni, ni))
                                    if m > growth_A_sq:
                                        growth_A_sq = m
                                        gA_exp = m.adjusted()
                                        if m > growth_sq:
                                            growth_sq = m
                                            g_exp = gA_exp
                            elif nr and 2 * nr.adjusted() + 2 > gA_exp:
                                m = c_mul(nr, nr)
                                if m > growth_A_sq:
                                    growth_A_sq = m
                                    gA_exp = m.adjusted()
                                    if m > growth_sq:
                                        growth_sq = m
                                        g_exp = gA_exp
                    else:
                        for k, pvr, pvi in nz_piv_c:
                            if not pvi:
                                nr = c_sub(r_re[k], c_mul(fr, pvr))
                                ni = c_sub(r_im[k], c_mul(fi, pvr))
                            else:
                                nr = c_sub(r_re[k], c_sub(c_mul(fr, pvr), c_mul(fi, pvi)))
                                ni = c_sub(r_im[k], c_add(c_mul(fr, pvi), c_mul(fi, pvr)))
                            r_re[k], r_im[k] = nr, ni
                            if ni:
                                e_hi = nr.adjusted() if (nr and nr.adjusted() > ni.adjusted()) else ni.adjusted()
                                if 2 * e_hi + 3 > gA_exp:
                                    m = c_add(c_mul(nr, nr), c_mul(ni, ni))
                                    if m > growth_A_sq:
                                        growth_A_sq = m
                                        gA_exp = m.adjusted()
                                        if m > growth_sq:
                                            growth_sq = m
                                            g_exp = gA_exp
                            elif nr and 2 * nr.adjusted() + 2 > gA_exp:
                                m = c_mul(nr, nr)
                                if m > growth_A_sq:
                                    growth_A_sq = m
                                    gA_exp = m.adjusted()
                                    if m > growth_sq:
                                        growth_sq = m
                                        g_exp = gA_exp
                    if piv_b_dc is not None:
                        rb_dc = _mk(r_re[n], r_im[n]) - factor_dc * piv_b_dc
                        nbr, nbi = rb_dc.re, rb_dc.im
                        r_re[n], r_im[n] = nbr, nbi
                        if nbi:
                            e_hi = nbr.adjusted() if (nbr and nbr.adjusted() > nbi.adjusted()) else nbi.adjusted()
                            if 2 * e_hi + 3 > g_exp:
                                m_rb = c_add(c_mul(nbr, nbr), c_mul(nbi, nbi))
                                if m_rb > growth_sq:
                                    growth_sq = m_rb
                                    g_exp = m_rb.adjusted()
                        elif nbr and 2 * nbr.adjusted() + 2 > g_exp:
                            m_rb = c_mul(nbr, nbr)
                            if m_rb > growth_sq:
                                growth_sq = m_rb
                                g_exp = m_rb.adjusted()
            ops.append((row, best, piv_dc, tuple(factors)))
            pivot_row_of_col[col] = row
            pivot_sqmods.append(bestm)
            row += 1
        aug = (
            None
            if row == n
            else [[_mk(aug_re[i][k], aug_im[i][k]) for k in range(n + 1)] for i in range(n)]
        )
    rank_aug = row
    bmax = Decimal(0)
    for e in b2:
        m = e.modulus()
        if m > bmax:
            bmax = m
    rhs_floor = RHS_FLOOR_REL * bmax
    growth = ctx.sqrt(growth_sq) if growth_sq != 0 else Decimal(0)
    amax = ctx.sqrt(initial_sq) if initial_sq != 0 else Decimal(0)

    def _base(**over):
        out = dict(
            rank_A=None, rank_augmented=None, solution=None, residual=None,
            residual_norm=None, backward_error=None, growth_factor=growth,
            row_scale=row_scale, col_scale=col_scale, notes=tuple(notes),
        )
        out.update(over)
        return out

    if rank_aug < n:
        rank_A = rank_aug
        inconsistent = False
        uncertain_rows = False
        for r in range(rank_aug, n):
            if all(aug[r][k].is_zero_exact() for k in range(n)):
                rhs_mod = aug[r][n].modulus()
                if rhs_mod == 0:
                    continue
                if rhs_mod <= rhs_floor:
                    uncertain_rows = True
                else:
                    inconsistent = True
        if inconsistent and not uncertain_rows and not pivot_sqmods_tiny(pivot_sqmods, initial_sq):
            notes.append(
                "structural inconsistency: zero row in A-part with clearly "
                "nonzero right-hand side and no conflicting uncertainty evidence"
            )
            return _base(status=SolveStatus.INCONSISTENT, rank_A=rank_A,
                         rank_augmented=rank_aug + 1, notes=tuple(notes)), None
        if inconsistent or uncertain_rows:
            notes.append(
                "rank-deficient elimination with contradictory or "
                "noise-level right-hand sides: cannot certify singularity "
                "vs inconsistency at working precision"
            )
            return _base(status=SolveStatus.NUMERICALLY_UNCERTAIN, rank_A=rank_A,
                         rank_augmented=rank_aug + (1 if inconsistent else 0),
                         notes=tuple(notes)), None
        notes.append("structural rank deficiency with consistent right-hand side")
        return _base(status=SolveStatus.SINGULAR, rank_A=rank_A,
                     rank_augmented=rank_aug, notes=tuple(notes)), None

    # Full rank: recover solution and check the evidence.
    x_prime = [DecimalComplex.zero()] * n
    if es_real:
        for col, r in pivot_row_of_col.items():
            x_prime[col] = _mk(aug_r_mat[r][n], zero_d)
    else:
        for col, r in pivot_row_of_col.items():
            x_prime[col] = _mk(aug_re[r][n], aug_im[r][n])
    record = {"row_scale": row_scale, "col_scale": col_scale, "growth_A_sq": growth_A_sq,
              "ops": tuple(ops), "pivot_row_of_col": dict(pivot_row_of_col),
              "pivot_sqmods": tuple(pivot_sqmods), "amax": amax, "note0": notes[0],
              "es_real": es_real_a}
    return _full_rank_tail(A, b, x_prime, row_scale, col_scale, growth, amax,
                           list(pivot_sqmods), notes, ctx), record


def _full_rank_tail(A, b, x_prime, row_scale, col_scale, growth, amax, pivot_sqmods,
                    notes: list, ctx) -> dict:
    """From the scaled solution to the verified result (shared by full solve and replay)."""
    n = len(A)

    def _base(**over):
        out = dict(
            rank_A=None, rank_augmented=None, solution=None, residual=None,
            residual_norm=None, backward_error=None, growth_factor=growth,
            row_scale=row_scale, col_scale=col_scale, notes=tuple(notes),
        )
        out.update(over)
        return out

    x = unscale(tuple(x_prime), col_scale)
    residual = _residual(A, b, x, ctx)
    residual_norm = _max_mod_seq(residual, ctx)
    backward_error = _backward_error(A, b, x, residual, residual_norm, ctx)
    pmin_sq = pivot_sqmods[0]
    for p in pivot_sqmods[1:]:
        if p < pmin_sq:
            pmin_sq = p
    pmin = ctx.sqrt(pmin_sq)
    pivot_ratio = ctx.divide(pmin, amax) if amax != 0 else Decimal(0)
    notes.append(f"pivot_ratio_min={pmin} relative to scaled matrix scale {amax}")
    notes.append(f"backward_error={backward_error} (tolerance {BE_TOL})")
    if pivot_ratio < PIVOT_FLOOR:
        notes.append(
            f"pivot ratio {pivot_ratio} below floor {PIVOT_FLOOR}: "
            "rank evidence inconclusive at working precision"
        )
        return _base(status=SolveStatus.NUMERICALLY_UNCERTAIN, solution=x,
                     rank_A=n, rank_augmented=n, residual=residual,
                     residual_norm=residual_norm, backward_error=backward_error,
                     pivot_ratio=pivot_ratio, notes=tuple(notes))
    if backward_error is None or backward_error > BE_TOL:
        notes.append(
            "backward error exceeds acceptance tolerance: solution does "
            "not check out at working precision"
        )
        return _base(status=SolveStatus.NUMERICALLY_UNCERTAIN, solution=x,
                     rank_A=n, rank_augmented=n, residual=residual,
                     residual_norm=residual_norm, backward_error=backward_error,
                     pivot_ratio=pivot_ratio, notes=tuple(notes))
    return _base(status=SolveStatus.SOLVED, solution=x, rank_A=n,
                 rank_augmented=n, residual=residual, residual_norm=residual_norm,
                 backward_error=backward_error, pivot_ratio=pivot_ratio,
                 notes=tuple(notes))


def pivot_sqmods_tiny(pivot_sqmods: list[Decimal], initial_sq: Decimal) -> bool:
    """True if any pivot is below the floor relative to matrix scale."""
    if not pivot_sqmods or initial_sq == 0:
        return False
    ctx = make_context()
    amax = ctx.sqrt(initial_sq)
    for p in pivot_sqmods:
        if ctx.divide(ctx.sqrt(p), amax) < PIVOT_FLOOR:
            return True
    return False


def _residual(A, b, x, ctx=None) -> tuple[DecimalComplex, ...]:
    """r = A x - b on the original system, under the working context (skipping exact zeros)."""
    if ctx is None:
        ctx = make_context()
    n = len(A)
    zero_d = Decimal(0)
    c_mul = ctx.multiply
    c_add = ctx.add
    c_sub = ctx.subtract
    all_real = (
        all(not e.im for e in x)
        and all(not e.im for e in b)
        and all(not e.im for row in A for e in row)
    )
    out = []
    if all_real:
        x_re = [e.re for e in x]
        for i in range(n):
            acc = zero_d
            row_i = A[i]
            for j in range(n):
                ar = row_i[j].re
                if ar:
                    xr = x_re[j]
                    if xr:
                        acc = c_add(acc, c_mul(ar, xr))
            out.append(_mk(c_sub(acc, b[i].re), zero_d))
    else:
        for i in range(n):
            acc_r = zero_d
            acc_i = zero_d
            row_i = A[i]
            for j in range(n):
                aij = row_i[j]
                ar, ai = aij.re, aij.im
                if ar or ai:
                    xj = x[j]
                    xr, xi = xj.re, xj.im
                    if xr or xi:
                        if not ai and not xi:
                            acc_r = c_add(acc_r, c_mul(ar, xr))
                        else:
                            acc_r = c_add(acc_r, c_sub(c_mul(ar, xr), c_mul(ai, xi)))
                            acc_i = c_add(acc_i, c_add(c_mul(ar, xi), c_mul(ai, xr)))
            bi = b[i]
            out.append(_mk(c_sub(acc_r, bi.re), c_sub(acc_i, bi.im)))
    return tuple(out)


def _max_mod_seq(seq, ctx) -> Decimal:
    best_sq = Decimal(0)
    best_e = None
    for e in seq:
        if e.re or e.im:
            sq = e.squared_modulus()
            if sq > best_sq:
                best_sq = sq
                best_e = e
    if best_e is None:
        return Decimal(0)
    return best_e.re.copy_abs() if not best_e.im else ctx.sqrt(best_sq)


def _backward_error(A, b, x, residual, residual_norm, ctx) -> Decimal | None:
    """||r|| / (||A|| ||x|| + ||b||) with max-modulus norms.

    Dimensionless by construction. ``scale == 0`` with an exactly-zero
    residual means the computed solution solves the unperturbed problem
    exactly → 0. A nonzero residual with zero scale cannot arise from
    the elimination paths above; it yields None (never NaN/Infinity —
    no division by zero is ever executed).
    """
    best_a_sq = Decimal(0)
    best_a = None
    for row in A:
        for e in row:
            if e.re or e.im:
                sq = e.squared_modulus()
                if sq > best_a_sq:
                    best_a_sq = sq
                    best_a = e
    a_norm = Decimal(0) if best_a is None else (best_a.re.copy_abs() if not best_a.im else ctx.sqrt(best_a_sq))
    x_norm = _max_mod_seq(x, ctx)
    b_norm = _max_mod_seq(b, ctx)
    scale = ctx.add(ctx.multiply(a_norm, x_norm), b_norm)
    if scale == 0:
        if residual_norm == 0:
            return Decimal(0)
        return None
    return ctx.divide(residual_norm, scale)
