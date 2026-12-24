"""F8-P1 Routh-Hurwitz exact stability (NEW).

Exact Fraction table, no iteration. Zero-row -> auxiliary polynomial
plus derivative row (honest, tagged). First-column zero -> small
positive EPS substitution (explicitly tagged). No silent division.

Parametric / discrete layer (spec 13.3.4, CI-CT-04):
    * ``hurwitz_determinants`` -- exact Hurwitz determinants (Fraction).
    * ``routh_gain_range``     -- symbolic Routh table in the gain K,
      first-column sign inequalities solved exactly where possible.
    * ``jury_of_poly``         -- Jury discrete test (|z| < 1).

Everything is exact (Decimal/Fraction); no float, no silent division.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.poly import (
    Polynomial,
    durand_kerner_roots,
    make_polynomial,
    validate_roots,
)
from academic_core.domain.circuits.control.tf import TransferFunctionTF
from academic_core.domain.circuits.math import make_context

EPS_SUBSTITUTE = Fraction(1, 1000000)

# Sanity ceiling for the explicit Jury array (O(n^2) determinants).
JURY_MAX_DEGREE = 10
# Real-root / breakpoint bookkeeping tolerance (Decimal, never float).
BREAKPOINT_TOL = Decimal("1e-15")


def _decimal_to_fraction(value: Decimal) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, "Routh needs Decimal coefficients")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, "Routh needs finite coefficients")
    return Fraction(value)


@dataclass(frozen=True)
class RouthResult:
    table: tuple
    first_column: tuple
    sign_changes: int
    rhp_count: int
    verdict: str
    used_epsilon: bool
    used_auxiliary: bool
    aux_degree: int
    detail: str = ""


def _build_table(fracs: list) -> tuple:
    n = len(fracs) - 1
    ncols = (n + 2) // 2
    rows: list = []
    r0 = [Fraction(0)] * ncols
    r1 = [Fraction(0)] * ncols
    for j in range(ncols):
        i0 = 2 * j
        i1 = 2 * j + 1
        r0[j] = fracs[i0] if i0 < len(fracs) else Fraction(0)
        r1[j] = fracs[i1] if i1 < len(fracs) else Fraction(0)
    rows.append(r0)
    if n >= 1:
        rows.append(r1)
    used_eps = False
    used_aux = False
    aux_deg = 0
    for i in range(2, n + 1):
        prev = rows[i - 1]
        prev2 = rows[i - 2]
        if all(v == 0 for v in prev):
            # Zero row: auxiliary polynomial from prev2, differentiate it.
            used_aux = True
            order = n - (i - 2)
            aux_deg = order
            # Coefficients of aux poly in descending powers stepping by 2.
            # Derivative row: multiply each entry by its power.
            new_row = [Fraction(0)] * ncols
            for j in range(ncols):
                power = order - 2 * j
                if power > 0 and j < len(prev2):
                    new_row[j] = prev2[j] * power
            rows.append(new_row)
            prev = new_row
            prev2 = rows[i - 2]
        pivot = prev[0]
        if pivot == 0:
            used_eps = True
            pivot = EPS_SUBSTITUTE
            fixed = list(prev)
            fixed[0] = EPS_SUBSTITUTE
            rows[i - 1] = fixed
            prev = fixed
        new_row = [Fraction(0)] * ncols
        for j in range(ncols - 1):
            a = prev[0]
            b = prev2[j + 1] if j + 1 < len(prev2) else Fraction(0)
            c = prev2[0]
            d = prev[j + 1] if j + 1 < len(prev) else Fraction(0)
            new_row[j] = (a * b - c * d) / a if a != 0 else Fraction(0)
        new_row[ncols - 1] = Fraction(0)
        rows.append(new_row)
    return tuple(tuple(r) for r in rows), used_eps, used_aux, aux_deg


def _sign_changes(first_col: list) -> int:
    signs: list = []
    for v in first_col:
        if v > 0:
            signs.append(1)
        elif v < 0:
            signs.append(-1)
        else:
            signs.append(0)
    # Epsilon rows never leave literal zeros (replaced above); a residual
    # zero here means a structurally zero first column -> count conservatively.
    compact = [s for s in signs if s != 0]
    changes = 0
    for a, b in zip(compact, compact[1:]):
        if a != b:
            changes += 1
    return changes


def routh_of_poly(poly: Polynomial) -> RouthResult:
    if not isinstance(poly, Polynomial):
        raise ControlError(ControlStatus.INVALID, "Routh needs a Polynomial")
    if len(poly.coeffs) == 1 and poly.coeffs[0] == 0:
        raise ControlError(ControlStatus.INVALID, "Routh needs a nonzero polynomial")
    fracs = [_decimal_to_fraction(c) for c in poly.coeffs]
    table, used_eps, used_aux, aux_deg = _build_table(fracs)
    first_col = [row[0] for row in table]
    changes = _sign_changes(first_col)
    if changes > 0:
        verdict = "UNSTABLE"
    elif used_aux or fracs[-1] == 0:          # a zero constant term is a root at the origin: no zero row, but not stable
        verdict = "MARGINAL"
    else:
        verdict = "STABLE"
    table_str = tuple(tuple(str(v) for v in row) for row in table)
    first_str = tuple(str(v) for v in first_col)
    detail = "ok"
    if used_eps:
        detail = "epsilon-substitution applied to zero first-column entry"
    if used_aux:
        detail = "auxiliary-polynomial row applied to zero row"
    return RouthResult(
        table=table_str,
        first_column=first_str,
        sign_changes=changes,
        rhp_count=changes,
        verdict=verdict,
        used_epsilon=used_eps,
        used_auxiliary=used_aux,
        aux_degree=aux_deg,
        detail=detail,
    )


def routh_of_tf(h: TransferFunctionTF) -> RouthResult:
    if not isinstance(h, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "Routh needs a TF")
    return routh_of_poly(h.den)


@dataclass(frozen=True)
class PoleInventory:
    poles: tuple
    routh: RouthResult
    rhp_dk: int
    agreement: bool
    status: ControlStatus
    detail: str = ""


def _count_rhp(roots: tuple, tol: Decimal = Decimal("1e-24")) -> int:
    total = 0
    for z in roots:
        if z.re > tol:
            total += 1
    return total


def pole_inventory(h: TransferFunctionTF) -> PoleInventory:
    if not isinstance(h, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "inventory needs a TF")
    res = durand_kerner_roots(h.den)
    if res.status != ControlStatus.COMPLETED:
        rh = routh_of_tf(h)
        return PoleInventory(
            poles=res.roots, routh=rh, rhp_dk=-1, agreement=False,
            status=res.status, detail="root core non-converged",
        )
    validation = validate_roots(h.den, res)
    if not validation.count_ok or not validation.residuals_ok:
        rh = routh_of_tf(h)
        return PoleInventory(
            poles=res.roots, routh=rh, rhp_dk=-1, agreement=False,
            status=ControlStatus.NUMERIC_ERROR, detail="root validation failed",
        )
    rh = routh_of_tf(h)
    rhp = _count_rhp(res.roots)
    agree = rhp == rh.rhp_count
    status = ControlStatus.COMPLETED if agree else ControlStatus.INCONSISTENT
    detail = "DK/Routh agree" if agree else "DK/Routh disagree"
    return PoleInventory(
        poles=res.roots, routh=rh, rhp_dk=rhp, agreement=agree,
        status=status, detail=detail,
    )


# ==========================================================================
# Exact helpers over Fraction polynomials in one indeterminate (ascending).
# ==========================================================================

_ZERO_P = (Fraction(0),)
_ONE_P = (Fraction(1),)


def _ptrim(coeffs: tuple) -> tuple:
    """Strip high-degree zeros from an ascending Fraction polynomial."""
    end = len(coeffs)
    while end > 1 and coeffs[end - 1] == 0:
        end -= 1
    return tuple(coeffs[:end])


def _piszero(coeffs: tuple) -> bool:
    return all(c == 0 for c in coeffs)


def _pdeg(coeffs: tuple) -> int:
    return len(coeffs) - 1


def _psub(a: tuple, b: tuple) -> tuple:
    width = len(a) if len(a) >= len(b) else len(b)
    out = [Fraction(0)] * width
    for i, c in enumerate(a):
        out[i] += c
    for i, c in enumerate(b):
        out[i] -= c
    return _ptrim(tuple(out))


def _pmul(a: tuple, b: tuple) -> tuple:
    if _piszero(a) or _piszero(b):
        return _ZERO_P
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        if ca == 0:
            continue
        for j, cb in enumerate(b):
            if cb != 0:
                out[i + j] += ca * cb
    return _ptrim(tuple(out))


def _pneg(a: tuple) -> tuple:
    return _ptrim(tuple(-c for c in a))


def _pscale(a: tuple, factor: Fraction) -> tuple:
    return _ptrim(tuple(c * factor for c in a))


def _pdivmod(a: tuple, b: tuple) -> tuple:
    """Exact long division of ascending Fraction polynomials (b nonzero)."""
    if _piszero(b):
        raise ControlError(ControlStatus.INVALID, "polynomial division by zero")
    if _piszero(a):
        return (_ZERO_P, _ZERO_P)
    deg_b = _pdeg(b)
    lead_b = b[-1]
    quo = [Fraction(0)] * max(0, len(a) - len(b) + 1)
    rem = list(a)
    while len(rem) > 1 and rem[-1] == 0:
        rem.pop()
    while len(rem) - 1 >= deg_b and not (len(rem) == 1 and rem[0] == 0):
        shift = len(rem) - 1 - deg_b
        factor = rem[-1] / lead_b
        quo[shift] = factor
        for i in range(len(b)):
            rem[shift + i] -= factor * b[i]
        while len(rem) > 1 and rem[-1] == 0:
            rem.pop()
    return _ptrim(tuple(quo)), _ptrim(tuple(rem))


def _pgcd_monic(a: tuple, b: tuple) -> tuple:
    """Monic gcd over Q[K] (Euclidean). gcd(0,0) = 0."""
    a, b = _ptrim(a), _ptrim(b)
    while not _piszero(b):
        _, rem = _pdivmod(a, b)
        a, b = b, rem
    if _piszero(a):
        return _ZERO_P
    return _pscale(a, Fraction(1) / a[-1])


def _content(a: tuple) -> Fraction:
    """Positive rational content gcd of the coefficients (0 for zero poly)."""
    if _piszero(a):
        return Fraction(0)
    den_lcm = 1
    for c in a:
        den_lcm = den_lcm * c.denominator // _int_gcd(den_lcm, c.denominator)
    ints = [int(c * den_lcm) for c in a]
    g = 0
    for v in ints:
        g = _int_gcd(g, abs(v))
    return Fraction(g, den_lcm)


def _int_gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a


def _frac_gcd(a: Fraction, b: Fraction) -> Fraction:
    num = _int_gcd(a.numerator, b.numerator)
    den = a.denominator * b.denominator // _int_gcd(a.denominator, b.denominator)
    return Fraction(num, den)


def _rf_make(num: tuple, den: tuple) -> tuple:
    """Reduced rational function (P, Q): monic-gcd, common content, Q lead > 0."""
    num, den = _ptrim(num), _ptrim(den)
    if _piszero(den):
        raise ControlError(ControlStatus.INVALID, "rational function has zero denominator")
    if _piszero(num):
        return (_ZERO_P, _ONE_P)
    g = _pgcd_monic(num, den)
    if _pdeg(g) >= 1:
        num, _ = _pdivmod(num, g)
        den, _ = _pdivmod(den, g)
    common = _frac_gcd(_content(num), _content(den))
    if common != 1:
        num = _pscale(num, Fraction(1) / common)
        den = _pscale(den, Fraction(1) / common)
    if den[-1] < 0:
        num = _pneg(num)
        den = _pneg(den)
    return (num, den)


def _rf_sub(a: tuple, b: tuple) -> tuple:
    return _rf_make(_psub(_pmul(a[0], b[1]), _pmul(b[0], a[1])), _pmul(a[1], b[1]))


def _rf_mul(a: tuple, b: tuple) -> tuple:
    return _rf_make(_pmul(a[0], b[0]), _pmul(a[1], b[1]))


def _rf_div(a: tuple, b: tuple) -> tuple:
    if _piszero(b[0]):
        raise ControlError(ControlStatus.SINGULAR, "symbolic Routh pivot vanished")
    return _rf_make(_pmul(a[0], b[1]), _pmul(a[1], b[0]))


_RF_ZERO = (_ZERO_P, _ONE_P)


def _rf_is_zero(a: tuple) -> bool:
    return _piszero(a[0])


def _p_to_str(a: tuple) -> str:
    """Ascending, sign-aware polynomial string in K (e.g. '6 - K')."""
    terms = []
    for power, coeff in enumerate(a):
        if coeff == 0:
            continue
        mag = abs(coeff)
        if power == 0:
            body = str(mag)
        elif power == 1:
            body = "K" if mag == 1 else str(mag) + "K"
        else:
            body = "K^" + str(power) if mag == 1 else str(mag) + "K^" + str(power)
        if not terms:
            terms.append(("-" if coeff < 0 else "") + body)
        else:
            terms.append((" - " if coeff < 0 else " + ") + body)
    return "".join(terms) if terms else "0"


def _rf_to_str(a: tuple) -> str:
    num_s = _p_to_str(a[0])
    den_s = _p_to_str(a[1])
    if den_s == "1":
        return num_s
    if _pdeg(a[0]) == 0:
        return num_s + "/" + den_s
    if _pdeg(a[1]) >= 1:
        den_s = "(" + den_s + ")"
    return "(" + num_s + ")/" + den_s


# ==========================================================================
# 1) Exact Hurwitz determinants.
# ==========================================================================


@dataclass(frozen=True)
class HurwitzResult:
    determinants: tuple
    all_positive: bool
    leading_positive: bool
    matrix: tuple
    verdict: str
    status: ControlStatus
    detail: str = ""


def _hurwitz_matrix(fracs: tuple) -> tuple:
    """n x n Hurwitz matrix from descending coeffs (a_0 s^n + ... + a_n)."""
    n = len(fracs) - 1
    if n <= 0:
        return ()
    grid = [[Fraction(0)] * n for _ in range(n)]
    for r in range(n):
        first_col = r // 2
        parity = 1 if r % 2 == 0 else 0
        k = 0
        while True:
            col = first_col + k
            idx = parity + 2 * k
            if col >= n or idx > n:
                break
            grid[r][col] = fracs[idx]
            k += 1
    return tuple(tuple(row) for row in grid)


def _det_frac(matrix: tuple) -> Fraction:
    """Exact determinant by Gaussian elimination over Fraction."""
    n = len(matrix)
    if n == 0:
        return Fraction(1)
    work = [list(row) for row in matrix]
    sign = Fraction(1)
    det = Fraction(1)
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if work[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            return Fraction(0)
        if pivot != col:
            work[col], work[pivot] = work[pivot], work[col]
            sign = -sign
        pv = work[col][col]
        det *= pv
        for r in range(col + 1, n):
            if work[r][col] == 0:
                continue
            factor = work[r][col] / pv
            for c in range(col, n):
                work[r][c] -= factor * work[col][c]
    return sign * det


def hurwitz_determinants(poly: Polynomial) -> HurwitzResult:
    """Exact Hurwitz determinants Δ_1..Δ_n and the stability verdict.

    Stable iff a_0 > 0 and every leading principal minor Δ_k > 0
    (equivalently: all roots in the open left half-plane). Coefficients
    are Decimal; the matrix and determinants are exact Fraction.
    """
    if not isinstance(poly, Polynomial):
        raise ControlError(ControlStatus.INVALID, "Hurwitz needs a Polynomial")
    if len(poly.coeffs) == 1 and poly.coeffs[0] == 0:
        raise ControlError(ControlStatus.INVALID, "Hurwitz needs a nonzero polynomial")
    fracs = tuple(_decimal_to_fraction(c) for c in poly.coeffs)
    n = len(fracs) - 1
    matrix = _hurwitz_matrix(fracs)
    dets = []
    for k in range(1, n + 1):
        block = tuple(tuple(row[:k]) for row in matrix[:k])
        dets.append(_det_frac(block))
    leading_positive = fracs[0] > 0
    all_positive = leading_positive and all(d > 0 for d in dets)
    if n == 0:
        all_positive = leading_positive
    status = ControlStatus.COMPLETED
    detail = "exact Hurwitz minors (Fraction)"
    if all_positive:
        verdict = "STABLE"
    elif any(d == 0 for d in dets) or fracs[0] == 0:
        verdict = "MARGINAL"
    else:
        verdict = "UNSTABLE"
    return HurwitzResult(
        determinants=tuple(dets),
        all_positive=all_positive,
        leading_positive=leading_positive,
        matrix=matrix,
        verdict=verdict,
        status=status,
        detail=detail,
    )


# ==========================================================================
# Exact real roots of a Fraction polynomial (ascending), for sign analysis.
# ==========================================================================


def _frac_to_decimal(value: Fraction) -> Decimal:
    ctx = make_context()
    return ctx.divide(Decimal(value.numerator), Decimal(value.denominator))


def _exact_rational_sqrt(x: Fraction) -> Fraction | None:
    if x < 0:
        return None
    rn = _isqrt_exact(x.numerator)
    rd = _isqrt_exact(x.denominator)
    if rn is None or rd is None:
        return None
    return Fraction(rn, rd)


def _isqrt_exact(n: int) -> int | None:
    if n < 0:
        return None
    r = _int_isqrt(n)
    return r if r * r == n else None


def _int_isqrt(n: int) -> int:
    if n < 2:
        return n
    x = 1 << ((n.bit_length() + 1) // 2)
    while True:
        y = (x + n // x) // 2
        if y >= x:
            return x
        x = y


def _to_decimal_poly(p: tuple) -> Polynomial:
    """Ascending Fraction poly -> descending Decimal Polynomial (for DK)."""
    desc = list(reversed(p))
    return Polynomial(coeffs=tuple(_frac_to_decimal(c) for c in desc))


def _real_roots_frac(p: tuple) -> list:
    """Real roots as list of (exact Fraction or None, Decimal approx)."""
    p = _ptrim(p)
    deg = _pdeg(p)
    if deg <= 0:
        return []
    if deg == 1:
        root = Fraction(-p[0], p[1])
        return [(root, _frac_to_decimal(root))]
    if deg == 2:
        c0, c1, c2 = p[0], p[1], p[2]
        disc = c1 * c1 - 4 * c2 * c0
        if disc < 0:
            return []
        if disc == 0:
            root = Fraction(-c1, 2 * c2)
            return [(root, _frac_to_decimal(root))]
        sq = _exact_rational_sqrt(disc)
        two_c = 2 * c2
        if sq is not None:
            r1 = Fraction(-c1 + sq, two_c)
            r2 = Fraction(-c1 - sq, two_c)
            out = [(r1, _frac_to_decimal(r1)), (r2, _frac_to_decimal(r2))]
            return sorted(out, key=lambda t: t[1])
        ctx = make_context()
        sd = ctx.sqrt(_frac_to_decimal(disc))
        b = _frac_to_decimal(c1)
        a = _frac_to_decimal(c2)
        r1 = ctx.divide(ctx.add(ctx.minus(b), sd), ctx.multiply(Decimal(2), a))
        r2 = ctx.divide(ctx.subtract(ctx.minus(b), sd), ctx.multiply(Decimal(2), a))
        return sorted([(None, r1), (None, r2)], key=lambda t: t[1])
    res = durand_kerner_roots(_to_decimal_poly(p))
    if res.status != ControlStatus.COMPLETED and not res.roots:
        raise ControlError(res.status, "root core non-converged for K-inequality")
    out = []
    ctx = make_context()
    for z in res.roots:
        bound = ctx.multiply(Decimal("1e-18"), ctx.add(Decimal(1), z.re.copy_abs()))
        if z.im.copy_abs() <= bound:
            out.append((None, z.re))
    return sorted(out, key=lambda t: t[1])


def _p_eval(p: tuple, x: object) -> object:
    """Horner evaluation of an ascending Fraction poly at Fraction/Decimal x."""
    acc = Fraction(0) if isinstance(x, Fraction) else Decimal(0)
    for coeff in reversed(p):
        c = coeff if isinstance(x, Fraction) else _frac_to_decimal(coeff)
        acc = acc * x + c
    return acc


def _rf_sign_at(rf: tuple, x: object) -> int | None:
    """Sign of P(x)/Q(x) with exact Fraction polys; None on a pole."""
    pv = _p_eval(rf[0], x)
    qv = _p_eval(rf[1], x)
    if qv == 0:
        return None
    if pv == 0:
        return None
    return 1 if (pv > 0) == (qv > 0) else -1


def _collect_breakpoints(entries: list) -> list:
    found = []
    for rf in entries:
        for p in (rf[0], rf[1]):
            for exact, approx in _real_roots_frac(p):
                found.append((exact, approx))
    found.sort(key=lambda t: t[1])
    merged = []
    for exact, approx in found:
        if merged and (approx - merged[-1][1]).copy_abs() <= BREAKPOINT_TOL:
            if merged[-1][0] is None and exact is not None:
                merged[-1] = (exact, merged[-1][1])
            continue
        merged.append((exact, approx))
    return merged


def _rf_eval_value(rf: tuple, k: object) -> object | None:
    qv = _p_eval(rf[1], k)
    if qv == 0:
        return None
    pv = _p_eval(rf[0], k)
    if isinstance(k, Fraction):
        return pv / qv
    ctx = make_context()
    return ctx.divide(pv, qv)


def _build_rf_table(coeff_rf: list) -> list:
    n = len(coeff_rf) - 1
    ncols = (n + 2) // 2
    rows = []
    r0 = [_RF_ZERO] * ncols
    r1 = [_RF_ZERO] * ncols
    for j in range(ncols):
        i0 = 2 * j
        i1 = 2 * j + 1
        r0[j] = coeff_rf[i0] if i0 < len(coeff_rf) else _RF_ZERO
        r1[j] = coeff_rf[i1] if i1 < len(coeff_rf) else _RF_ZERO
    rows.append(r0)
    if n >= 1:
        rows.append(r1)
    for i in range(2, n + 1):
        prev = rows[i - 1]
        prev2 = rows[i - 2]
        new_row = []
        for j in range(ncols):
            a = prev[0]
            b = prev2[j + 1] if j + 1 < len(prev2) else _RF_ZERO
            c = prev2[0]
            d = prev[j + 1] if j + 1 < len(prev) else _RF_ZERO
            num = _rf_sub(_rf_mul(a, b), _rf_mul(c, d))
            try:
                new_row.append(_rf_div(num, a))
            except ControlError:
                new_row.append(_RF_ZERO)
        rows.append(new_row)
    return rows


def _range_str(lo, hi) -> str:
    lo_s = "-inf" if isinstance(lo, str) else str(lo)
    hi_s = "inf" if isinstance(hi, str) else str(hi)
    if isinstance(lo, str) and isinstance(hi, str):
        return "-inf < K < inf"
    if isinstance(lo, str):
        return "K < " + hi_s
    if isinstance(hi, str):
        return "K > " + lo_s
    return lo_s + " < K < " + hi_s


@dataclass(frozen=True)
class GainRangeResult:
    ranges: tuple
    k_crit: object
    first_column: tuple
    aux_poly: Polynomial
    aux_roots: tuple
    stable: bool
    steps: tuple
    status: ControlStatus
    detail: str = ""


def _as_poly(value: object, label: str) -> Polynomial:
    if isinstance(value, Polynomial):
        return value
    if isinstance(value, (tuple, list)):
        return make_polynomial(value)
    raise ControlError(ControlStatus.INVALID, label + " must be a Polynomial or sequence")


def _zero_polynomial() -> Polynomial:
    return Polynomial(coeffs=(Decimal(0),))


def _aux_from_zero_row(rows: list, n: int, k_crit: object) -> Polynomial | None:
    """Auxiliary polynomial at K = k_crit from the row above a zero row."""
    for i in range(2, n + 1):
        vals = []
        ok = True
        for entry in rows[i]:
            v = _rf_eval_value(entry, k_crit)
            if v is None:
                ok = False
                break
            vals.append(v)
        if not ok:
            continue
        if all(v == 0 for v in vals):
            above = rows[i - 1]
            order = n - (i - 1)
            coeffs: list = []
            for power in range(order, -1, -1):
                j = (order - power) // 2
                if (order - power) % 2 == 0 and j < len(above):
                    v = _rf_eval_value(above[j], k_crit)
                else:
                    v = Decimal(0)
                if v is None:
                    v = Decimal(0)
                coeffs.append(v if isinstance(v, Decimal) else _frac_to_decimal(v))
            return Polynomial(coeffs=tuple(coeffs))
    return None


def routh_gain_range(den: object, num: object) -> GainRangeResult:
    """Stability range in K for L(s) = K num(s) / den(s) (unity feedback).

    Builds the Routh table of den(s) + K num(s) symbolically in K: every
    entry is a rational function of K with Fraction coefficients. The
    first-column sign inequalities are solved on the intervals cut by
    the real roots of the entries (exact roots when rational/perfect
    square; otherwise Durand-Kerner). No float anywhere.
    """
    den_p = _as_poly(den, "den")
    num_p = _as_poly(num, "num")
    if len(den_p.coeffs) == 1 and den_p.coeffs[0] == 0:
        raise ControlError(ControlStatus.INVALID, "gain range needs a nonzero denominator")
    den_c = [_decimal_to_fraction(c) for c in den_p.coeffs]
    num_c = [_decimal_to_fraction(c) for c in num_p.coeffs]
    n = max(len(den_c), len(num_c)) - 1
    if n < 1:
        raise ControlError(ControlStatus.INVALID, "gain range needs degree >= 1")
    den_c = [Fraction(0)] * (n + 1 - len(den_c)) + den_c
    num_c = [Fraction(0)] * (n + 1 - len(num_c)) + num_c
    steps: list = []
    coeff_rf = []
    for i in range(n + 1):
        d_i = den_c[i]
        n_i = num_c[i]
        if n_i == 0:
            coeff_rf.append(_rf_make((d_i,), _ONE_P))
            desc = str(d_i)
        else:
            coeff_rf.append(_rf_make((d_i, n_i), _ONE_P))
            desc = str(d_i) + " + " + str(n_i) + "K"
        steps.append("c_" + str(i) + "(K) = " + desc)
    rows = _build_rf_table(coeff_rf)
    first_col = [row[0] for row in rows]
    for idx, row in enumerate(rows):
        power = n - idx
        body = ", ".join(_rf_to_str(e) for e in row)
        steps.append("s^" + str(power) + ": [" + body + "]")
    fc_str = tuple(_rf_to_str(e) for e in first_col)
    steps.append("first column: [" + ", ".join(fc_str) + "]")
    if any(_rf_is_zero(e) for e in first_col):
        steps.append("an entry of the first column is identically zero")
        return GainRangeResult(
            ranges=(), k_crit=None, first_column=fc_str,
            aux_poly=_zero_polynomial(), aux_roots=(), stable=False,
            steps=tuple(steps), status=ControlStatus.UNSUPPORTED,
            detail="degenerate first column (zero row for all K)",
        )
    breakpoints = _collect_breakpoints(first_col)
    edges = [None] + [bp[1] for bp in breakpoints] + [None]
    intervals = []
    for idx in range(len(edges) - 1):
        lo, hi = edges[idx], edges[idx + 1]
        if lo is None and hi is None:
            sample = Decimal(0)
        elif lo is None:
            sample = hi - 1
        elif hi is None:
            sample = lo + 1
        else:
            sample = (lo + hi) / 2
        signs = [_rf_sign_at(e, sample) for e in first_col]
        intervals.append((lo, hi, signs))
    stable_intervals = []
    for lo, hi, signs in intervals:
        if signs and all(s is not None for s in signs) and all(s == signs[0] for s in signs):
            stable_intervals.append((lo, hi))
    ranges = []
    current = None
    for lo, hi in stable_intervals:
        if current is not None and current[1] == lo:
            current = (current[0], hi)
        else:
            if current is not None:
                ranges.append(current)
            current = (lo, hi)
    if current is not None:
        ranges.append(current)
    out_ranges = []
    for lo, hi in ranges:
        lo_val = "-inf" if lo is None else _endpoint_value(lo, breakpoints)
        hi_val = "inf" if hi is None else _endpoint_value(hi, breakpoints)
        out_ranges.append((lo_val, hi_val))
    finite_hi = [r[1] for r in out_ranges if isinstance(r[1], Fraction)]
    k_crit = max(finite_hi) if finite_hi else None
    aux_poly = _zero_polynomial()
    aux_roots = ()
    if k_crit is not None:
        candidate = _aux_from_zero_row(rows, n, k_crit)
        if candidate is not None:
            aux_poly = candidate
            res = durand_kerner_roots(aux_poly)
            if res.status == ControlStatus.COMPLETED:
                aux_roots = res.roots
    stable = bool(out_ranges)
    for e in first_col:
        desc = _solve_one_str(e)
        steps.append(_rf_to_str(e) + " keeps the sign of the first entry -> " + desc)
    if stable:
        steps.append("stable for " + ", ".join(_range_str(*r) for r in out_ranges))
    else:
        steps.append("no value of K gives a stable closed loop")
    status = ControlStatus.COMPLETED
    detail = "symbolic Routh table in K (Fraction coefficients)"
    if k_crit is not None and not isinstance(k_crit, Fraction):
        detail += "; boundary reported as high-precision Decimal"
    return GainRangeResult(
        ranges=tuple(out_ranges),
        k_crit=k_crit,
        first_column=fc_str,
        aux_poly=aux_poly,
        aux_roots=tuple(aux_roots),
        stable=stable,
        steps=tuple(steps),
        status=status,
        detail=detail,
    )


def _endpoint_value(approx: Decimal, breakpoints: list) -> object:
    best = None
    for exact, bp_approx in breakpoints:
        if (bp_approx - approx).copy_abs() <= BREAKPOINT_TOL:
            if exact is not None:
                return exact
            best = bp_approx
    return best if best is not None else approx


def _solve_one_str(rf: tuple) -> str:
    bps = _collect_breakpoints([rf])
    edges = [None] + [bp[1] for bp in bps] + [None]
    parts = []
    for idx in range(len(edges) - 1):
        lo, hi = edges[idx], edges[idx + 1]
        if lo is None and hi is None:
            sample = Decimal(0)
        elif lo is None:
            sample = hi - 1
        elif hi is None:
            sample = lo + 1
        else:
            sample = (lo + hi) / 2
        s = _rf_sign_at(rf, sample)
        if s is not None and s > 0:
            lo_v = "-inf" if lo is None else _endpoint_value(lo, bps)
            hi_v = "inf" if hi is None else _endpoint_value(hi, bps)
            parts.append(_range_str(lo_v, hi_v))
    if not parts:
        return "never"
    if len(parts) == 1 and parts[0] == "-inf < K < inf":
        return "always"
    return " or ".join(parts)


# ==========================================================================
# 3) Jury discrete test (|z| < 1).
# ==========================================================================


@dataclass(frozen=True)
class JuryResult:
    table: tuple
    conditions: tuple
    stable: bool
    degree: int
    status: ControlStatus
    detail: str = ""


def _jury_rows(a_desc: list) -> list:
    """Jury array rows (b, c, ...) built from descending coefficients."""
    rows = [tuple(a_desc)]
    cur = list(a_desc)
    while len(cur) >= 2:
        m = len(cur)
        nxt = []
        for k in range(m - 1):
            nxt.append(cur[0] * cur[k] - cur[m - 1] * cur[m - 1 - k])
        rows.append(tuple(nxt))
        cur = nxt
    return rows


def _abs_lt(x: Fraction, y: Fraction) -> bool:
    return abs(x) < abs(y)


def jury_of_poly(poly: Polynomial) -> JuryResult:
    """Jury discrete stability test for |z| < 1.

    General Jury array with the canonical conditions F(1) > 0,
    (-1)^n F(-1) > 0, |a_n| < a_0 and the row inequalities
    |b_0| > |b_{n-1}|, |c_0| > |c_{n-2}|, ... Coefficients are exact
    Fraction; the leading coefficient is normalised to positive.
    Beyond ``JURY_MAX_DEGREE`` the result is UNSUPPORTED (no guess).
    """
    if not isinstance(poly, Polynomial):
        raise ControlError(ControlStatus.INVALID, "Jury needs a Polynomial")
    if len(poly.coeffs) == 1 and poly.coeffs[0] == 0:
        raise ControlError(ControlStatus.INVALID, "Jury needs a nonzero polynomial")
    n = len(poly.coeffs) - 1
    if n > JURY_MAX_DEGREE:
        return JuryResult(
            table=(), conditions=(), stable=False, degree=n,
            status=ControlStatus.UNSUPPORTED,
            detail="Jury ceiling exceeded (degree > " + str(JURY_MAX_DEGREE) + ")",
        )
    coeffs = [_decimal_to_fraction(c) for c in poly.coeffs]
    normalized = False
    if coeffs[0] < 0:
        coeffs = [-c for c in coeffs]
        normalized = True
    if n == 0:
        return JuryResult(
            table=((str(coeffs[0]),),),
            conditions=("degree 0: no poles, |z| < 1 holds vacuously",),
            stable=True, degree=0, status=ControlStatus.COMPLETED,
            detail="constant polynomial",
        )
    rows = _jury_rows(coeffs)
    table = tuple(tuple(str(v) for v in row) for row in rows)
    conditions: list = []
    ok = True
    f_one = sum(coeffs)
    conditions.append("F(1) = " + str(f_one) + " > 0")
    ok = ok and f_one > 0
    # The Jury condition is (-1)^n F(-1) > 0; with c_i multiplying z^{n-i}
    # this equals sum_i (-1)^i c_i (F(-1) alone has the wrong sign for odd n).
    f_neg = sum(((-1) ** i) * c for i, c in enumerate(coeffs))
    conditions.append("(-1)^n F(-1) = " + str(f_neg) + " > 0")
    ok = ok and f_neg > 0
    conditions.append("|a_n| = " + str(abs(coeffs[-1])) + " < a_0 = "
                      + str(coeffs[0]))
    ok = ok and _abs_lt(coeffs[-1], coeffs[0])
    for row_index in range(1, len(rows)):
        row = rows[row_index]
        if len(row) < 2:
            continue
        left, right = abs(row[0]), abs(row[-1])
        conditions.append("|r_0| = " + str(left) + " > |r_last| = " + str(right))
        ok = ok and left > right
    detail = "general Jury array (Fraction)"
    if normalized:
        detail += "; leading coefficient normalised to positive"
    return JuryResult(
        table=table,
        conditions=tuple(conditions),
        stable=ok,
        degree=n,
        status=ControlStatus.COMPLETED,
        detail=detail,
    )
