# SPDX-License-Identifier: MIT
"""F8-P1 discretisation and matrix exponential (CI-CT-10/13, sections 13.3.8-9).

* :func:`matrix_exponential` — ``e^{A t}`` by Lagrange interpolation on the
  (real, distinct) eigenvalues, so ``e^{A·0} = I`` and
  ``det e^{At} = e^{tr(A) t}`` hold by construction.
* :func:`zoh` — zero-order hold: ``Phi = e^{A T}``, ``Gamma = (int_0^T e^{A tau}
  d tau) B`` (golden ``1/(s+1)`` -> ``Phi = e^{-T}``, ``Gamma = 1 - e^{-T}``).
* :func:`tustin` — bilinear (Tustin) substitution ``s = c (z-1)/(z+1)`` with
  optional prewarping ``c = omega_p / tan(omega_p T / 2)``.
* :func:`is_discrete_stable` — ``|z| < 1`` by the Jury table.

The transcendental values use the shared high-precision ``Decimal`` layer; no
``float`` anywhere. Repeated or complex eigenvalues are declared unsupported.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.response import decimal_exp
from academic_core.domain.engineering.control.stability import jury_of_poly
from academic_core.domain.engineering.control.poly import Polynomial
from academic_core.domain.engineering.control.statespace import StateSpace, ss_eigenvalues
from academic_core.domain.engineering.control.tf import (
    TransferFunctionTF,
    make_tf,
    tf_to_zpk,
)
from academic_core.domain.engineering.math import (
    DecimalComplex,
    decimal_cos,
    decimal_sin,
    make_context,
)

Matrix = tuple
EIG_TOL = Decimal("1e-25")
#: Imaginary part below this is treated as "real" for matched pole-zero mapping.
COMPLEX_TOL = Decimal("1e-40")


def _req_decimal(value: object, label: str) -> Decimal:
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Decimal):
        out = value
    elif isinstance(value, int):
        out = Decimal(value)
    elif isinstance(value, str):
        try:
            out = Decimal(value.strip())
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad string") from exc
    else:
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal/int/str")
    if not out.is_finite():
        raise ControlError(ControlStatus.INVALID, label + " must be finite")
    return out


def _matrix(values: Sequence[Sequence[object]], label: str) -> Matrix:
    if not isinstance(values, (tuple, list)) or len(values) == 0:
        raise ControlError(ControlStatus.INVALID, label + " needs non-empty rows")
    rows: list = []
    width: int | None = None
    for row in values:
        if not isinstance(row, (tuple, list)) or len(row) == 0:
            raise ControlError(ControlStatus.INVALID, label + " needs non-empty rows")
        if width is None:
            width = len(row)
        if len(row) != width:
            raise ControlError(ControlStatus.INVALID, label + " must be rectangular")
        rows.append(tuple(_req_decimal(item, label) for item in row))
    return tuple(rows)


def _ident(n: int) -> Matrix:
    return tuple(tuple(Decimal(1) if i == j else Decimal(0) for j in range(n)) for i in range(n))


def _zeros(n: int) -> Matrix:
    return tuple(tuple(Decimal(0) for _ in range(n)) for _ in range(n))


def _madd(a: Matrix, b: Matrix, ctx) -> Matrix:
    return tuple(tuple(ctx.add(x, y) for x, y in zip(ra, rb)) for ra, rb in zip(a, b))


def _mscale(a: Matrix, alpha: Decimal, ctx) -> Matrix:
    return tuple(tuple(ctx.multiply(x, alpha) for x in row) for row in a)


def _mmul(a: Matrix, b: Matrix, ctx) -> Matrix:
    n, m, k = len(a), len(b[0]), len(b)
    if len(a[0]) != k or len(b) != k:
        raise ControlError(ControlStatus.INVALID, "matrix size mismatch")
    def entry(i: int, j: int) -> Decimal:
        acc = Decimal(0)
        for t in range(k):
            acc = ctx.add(acc, ctx.multiply(a[i][t], b[t][j]))
        return acc

    return tuple(tuple(entry(i, j) for j in range(m)) for i in range(n))


def _sub_scaled_ident(a: Matrix, lam: Decimal, ctx) -> Matrix:
    n = len(a)
    return tuple(tuple(ctx.subtract(a[i][j], lam) if i == j else a[i][j] for j in range(n))
                 for i in range(n))


def _real_distinct_eigenvalues(a: Matrix) -> tuple:
    n = len(a)
    b = [[0] for _ in range(n)]
    c = [[1] + [0] * (n - 1)]
    roots = ss_eigenvalues(StateSpace.create(a, b, c, [[0]]))
    ctx = make_context()
    real: list = []
    for root in roots:
        if root.im.copy_abs() > EIG_TOL:
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "complex eigenvalues are not supported yet")
        real.append(root.re)
    for i in range(n):
        for j in range(i + 1, n):
            if ctx.subtract(real[i], real[j]).copy_abs() < EIG_TOL:
                raise ControlError(ControlStatus.UNSUPPORTED,
                                   "repeated eigenvalues are not supported yet")
    return tuple(real)


def _lagrange_basis(a: Matrix, eigs: tuple) -> tuple:
    ctx = make_context()
    n = len(a)
    basis: list = []
    for i, lam_i in enumerate(eigs):
        block = _ident(n)
        denom = Decimal(1)
        for j, lam_j in enumerate(eigs):
            if i == j:
                continue
            block = _mmul(block, _sub_scaled_ident(a, lam_j, ctx), ctx)
            denom = ctx.multiply(denom, ctx.subtract(lam_i, lam_j))
        basis.append(_mscale(block, ctx.divide(Decimal(1), denom), ctx))
    return tuple(basis)


def _modal_eigenvalues_or_none(matrix: Matrix) -> tuple | None:
    """Real distinct eigenvalues, or ``None`` when the modal path does not apply."""
    try:
        return _real_distinct_eigenvalues(matrix)
    except ControlError as exc:
        if exc.status == ControlStatus.UNSUPPORTED:
            return None
        raise


def _expm_series(matrix: Matrix, t: Decimal) -> Matrix:
    """``e^{M t}`` by scaling-and-squaring over the Taylor series.

    Needs no eigen-decomposition, so it covers complex, repeated and defective
    spectra (Jordan blocks).  Extra working digits absorb the rounding the
    squarings accumulate.
    """
    n = len(matrix)
    ctx = make_context(20)
    scaled = _mscale(matrix, t, ctx)
    norm = max((sum((v.copy_abs() for v in row), Decimal(0)) for row in scaled), default=Decimal(0))
    squarings = 0
    while norm > Decimal("0.5"):
        norm = ctx.divide(norm, Decimal(2))
        squarings += 1
    if squarings:
        scaled = _mscale(scaled, ctx.divide(Decimal(1), Decimal(2) ** squarings), ctx)
    total = _ident(n)
    term = _ident(n)
    tol = Decimal(10) ** -(ctx.prec - 2)
    for k in range(1, 400):
        term = _mscale(_mmul(term, scaled, ctx), ctx.divide(Decimal(1), Decimal(k)), ctx)
        total = _madd(total, term, ctx)
        if max(v.copy_abs() for row in term for v in row) < tol:
            break
    else:
        raise ControlError(ControlStatus.MAX_ITERATIONS, "matrix exponential series did not converge")
    for _ in range(squarings):
        total = _mmul(total, total, ctx)
    out = make_context()
    return tuple(tuple(out.plus(v) for v in row) for row in total)


def matrix_exponential(a: Sequence[Sequence[object]], t: object) -> Matrix:
    """``e^{A t}``: modal form for real distinct eigenvalues, Taylor series otherwise."""
    matrix = _matrix(a, "A")
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ControlError(ControlStatus.INVALID, "A must be square")
    time = _req_decimal(t, "t")
    ctx = make_context()
    eigs = _modal_eigenvalues_or_none(matrix)
    if eigs is None:
        return _expm_series(matrix, time)
    basis = _lagrange_basis(matrix, eigs)
    total = _zeros(n)
    for lam, block in zip(eigs, basis):
        factor = decimal_exp(ctx.multiply(lam, time), ctx)
        total = _madd(total, _mscale(block, factor, ctx), ctx)
    return total


def _integral_of_exponential(a: Matrix, t: Decimal, ctx) -> Matrix | None:
    """``int_0^t e^{A tau} d tau`` for real, distinct eigenvalues (``None`` otherwise)."""
    matrix = a
    n = len(matrix)
    eigs = _modal_eigenvalues_or_none(matrix)
    if eigs is None:
        return None
    basis = _lagrange_basis(matrix, eigs)
    total = _zeros(n)
    for lam, block in zip(eigs, basis):
        if lam == 0:
            factor = t
        else:
            factor = ctx.divide(ctx.subtract(decimal_exp(ctx.multiply(lam, t), ctx), Decimal(1)), lam)
        total = _madd(total, _mscale(block, factor, ctx), ctx)
    return total


def _zoh_series(matrix: Matrix, bvec: Matrix, t: Decimal) -> tuple:
    """``(Phi, Gamma)`` from ``exp([[A, B], [0, 0]] t)`` (Van Loan), any spectrum."""
    n = len(matrix)
    zero = Decimal(0)
    big = tuple(
        tuple(matrix[i]) + (bvec[i][0],) for i in range(n)
    ) + (tuple(zero for _ in range(n + 1)),)
    e = _expm_series(big, t)
    phi = tuple(tuple(e[i][:n]) for i in range(n))
    gamma = tuple((e[i][n],) for i in range(n))
    return phi, gamma


@dataclass(frozen=True)
class ZohDiscretization:
    """Discrete model ``x[k+1] = Phi x[k] + Gamma u[k]`` from a zero-order hold."""

    phi: Matrix
    gamma: Matrix
    t: Decimal
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "phi": [[str(v) for v in row] for row in self.phi],
            "gamma": [[str(v) for v in row] for row in self.gamma],
            "t": str(self.t),
            "status": self.status.value,
            "detail": self.detail,
        }


def zoh(a: Sequence[Sequence[object]], b: Sequence[Sequence[object]],
        t: object) -> ZohDiscretization:
    """Zero-order-hold discretisation ``(Phi, Gamma)`` of ``(A, B)`` at ``t``."""
    matrix = _matrix(a, "A")
    bvec = _matrix(b, "B")
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ControlError(ControlStatus.INVALID, "A must be square")
    if len(bvec) != n or any(len(row) != 1 for row in bvec):
        raise ControlError(ControlStatus.INVALID, "B must be n x 1")
    time = _req_decimal(t, "t")
    if time <= 0:
        raise ControlError(ControlStatus.INVALID, "t > 0 required")
    ctx = make_context()
    integral = _integral_of_exponential(matrix, time, ctx)
    if integral is None:
        phi, gamma = _zoh_series(matrix, bvec, time)
        return ZohDiscretization(phi=phi, gamma=gamma, t=time)
    phi = matrix_exponential(matrix, time)
    gamma = _mmul(integral, bvec, ctx)
    return ZohDiscretization(phi=phi, gamma=gamma, t=time)


@dataclass(frozen=True)
class TustinResult:
    """Bilinear (Tustin) discretisation of a continuous ``H(s)``."""

    tf: TransferFunctionTF
    t: Decimal
    c: Decimal
    prewarp: Decimal | None = None
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "num": [str(v) for v in self.tf.num.coeffs],
            "den": [str(v) for v in self.tf.den.coeffs],
            "t": str(self.t),
            "c": str(self.c),
            "prewarp": "" if self.prewarp is None else str(self.prewarp),
            "status": self.status.value,
            "detail": self.detail,
        }


def _poly_mul(p: list, q: list, ctx) -> list:
    out = [Decimal(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] = ctx.add(out[i + j], ctx.multiply(a, b))
    return out


def _poly_add(p: list, q: list, ctx) -> list:
    size = max(len(p), len(q))
    out = [Decimal(0)] * size
    for i in range(size):
        left = p[i] if i < len(p) else Decimal(0)
        right = q[i] if i < len(q) else Decimal(0)
        out[i] = ctx.add(left, right)
    return out


def _poly_pow(p: list, power: int, ctx) -> list:
    out = [Decimal(1)]
    for _ in range(power):
        out = _poly_mul(out, p, ctx)
    return out


def _substitute(cm: list, c: Decimal, ctx) -> list:
    """Ascending ``P(c(z-1)/(z+1)) * (z+1)^deg P`` as an ascending polynomial."""
    degree = len(cm) - 1
    u = [ctx.minus(c), c]      # c z - c
    v = [Decimal(1), Decimal(1)]  # z + 1
    total = [Decimal(0)]
    for k, coeff in enumerate(cm):
        term = _poly_pow(u, k, ctx)
        term = _poly_mul(term, _poly_pow(v, degree - k, ctx), ctx)
        term = [ctx.multiply(coeff, value) for value in term]
        total = _poly_add(total, term, ctx)
    return total


def tustin(h: TransferFunctionTF, t: object, prewarp: object | None = None) -> TustinResult:
    """Bilinear discretisation ``s = c (z-1)/(z+1)`` (prewarped if asked)."""
    if not isinstance(h, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "tustin needs a TF")
    time = _req_decimal(t, "t")
    if time <= 0:
        raise ControlError(ControlStatus.INVALID, "t > 0 required")
    ctx = make_context()
    if prewarp is None:
        c = ctx.divide(Decimal(2), time)
        wp = None
    else:
        wp = _req_decimal(prewarp, "prewarp")
        if wp <= 0:
            raise ControlError(ControlStatus.INVALID, "prewarp > 0 required")
        half = ctx.divide(ctx.multiply(wp, time), Decimal(2))
        tangent = ctx.divide(decimal_sin(half, ctx), decimal_cos(half, ctx))
        if tangent == 0:
            raise ControlError(ControlStatus.INVALID, "prewarp tangent is zero")
        c = ctx.divide(wp, tangent)
    num_cm = list(reversed(h.num.coeffs))
    den_cm = list(reversed(h.den.coeffs))
    v = [Decimal(1), Decimal(1)]  # z + 1
    num_num = _substitute(num_cm, c, ctx)
    den_num = _substitute(den_cm, c, ctx)
    # N(s(z)) = num_num / v^{deg N}, D(s(z)) = den_num / v^{deg D}: common denominator.
    num_z = _poly_mul(num_num, _poly_pow(v, len(den_cm) - 1, ctx), ctx)
    den_z = _poly_mul(den_num, _poly_pow(v, len(num_cm) - 1, ctx), ctx)
    num_desc = [v for v in reversed(_trim(num_z))]
    den_desc = [v for v in reversed(_trim(den_z))]
    if len(den_desc) < 2 or all(v == 0 for v in den_desc):
        raise ControlError(ControlStatus.INVALID, "discrete denominator degenerated")
    tf = make_tf(tuple(num_desc), tuple(den_desc))
    return TustinResult(tf=tf, t=time, c=c, prewarp=wp)


def _trim(ascending: list) -> list:
    out = list(ascending)
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


def is_discrete_stable(den: Sequence[object]) -> bool:
    """``|z| < 1`` for every root of the descending polynomial ``den`` (Jury)."""
    coeffs = tuple(_req_decimal(v, "den") for v in den)
    if len(coeffs) < 2 or coeffs[0] == 0:
        raise ControlError(ControlStatus.INVALID, "den needs degree >= 1")
    result = jury_of_poly(Polynomial(coeffs=coeffs))
    if result.status != ControlStatus.COMPLETED:
        raise ControlError(result.status, "Jury did not complete")
    return result.stable


# --------------------------------------------------------------------------
# Matched pole-zero (MPZ) discretisation
# --------------------------------------------------------------------------

def _poly_eval(asc: list, x: Decimal, ctx) -> Decimal:
    acc = Decimal(0)
    for coeff in reversed(asc):
        acc = ctx.add(ctx.multiply(acc, x), coeff)
    return acc


def _poly_eval_complex(asc: list, z: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex(Decimal(0), Decimal(0))
    for coeff in reversed(asc):
        acc = acc * z + DecimalComplex(coeff, Decimal(0))
    return acc


def _discrete_map(s_value: DecimalComplex, time: Decimal, ctx) -> DecimalComplex:
    """Map ``s`` to ``z = e^{sT}`` exactly for a real ``s``, else complex."""
    if s_value.im.copy_abs() <= COMPLEX_TOL:
        return DecimalComplex(decimal_exp(ctx.multiply(s_value.re, time), ctx),
                              Decimal(0))
    exp_re = decimal_exp(ctx.multiply(s_value.re, time), ctx)
    arg = ctx.multiply(s_value.im, time)
    return DecimalComplex(ctx.multiply(exp_re, decimal_cos(arg, ctx)),
                          ctx.multiply(exp_re, decimal_sin(arg, ctx)))


def _is_real(z: DecimalComplex) -> bool:
    return z.im.copy_abs() <= COMPLEX_TOL


def _as_number(z: DecimalComplex):
    """Return ``z`` as a ``Decimal`` when real, else as ``DecimalComplex``."""
    return z.re if _is_real(z) else z


def _poly_from_complex_roots(roots: Sequence[DecimalComplex], ctx) -> list:
    """Ascending real coefficients of ``prod_k (z - roots[k])``.

    Complex roots must come in conjugate pairs; each pair contributes the real
    quadratic factor ``z^2 - 2 Re(r) z + |r|^2``. An unpaired complex root is
    declared ``UNSUPPORTED`` (a real polynomial cannot have one).
    """
    asc = [Decimal(1)]
    pending = list(roots)
    used = [False] * len(pending)
    for index, root in enumerate(pending):
        if used[index]:
            continue
        if _is_real(root):
            asc = _poly_mul(asc, [ctx.minus(root.re), Decimal(1)], ctx)
            used[index] = True
            continue
        partner = None
        for other in range(index + 1, len(pending)):
            if used[other]:
                continue
            candidate = pending[other]
            if (ctx.add(candidate.im, root.im).copy_abs() <= COMPLEX_TOL
                    and ctx.subtract(candidate.re, root.re).copy_abs() <= COMPLEX_TOL):
                partner = other
                break
        if partner is None:
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "unpaired complex root in pole/zero map")
        conjugate = pending[partner]
        total = ctx.add(conjugate.re, root.re)               # = 2 Re(r)
        magnitude = ctx.add(ctx.multiply(root.re, root.re),
                            ctx.multiply(root.im, root.im))   # = |r|^2
        asc = _poly_mul(asc, [magnitude, ctx.minus(total), Decimal(1)], ctx)
        used[index] = True
        used[partner] = True
    return asc


@dataclass(frozen=True)
class MatchedPoleZeroResult:
    """Matched pole-zero discretisation ``H_d(z)`` of a continuous ``H(s)``."""

    tf: TransferFunctionTF
    t: Decimal
    gain: Decimal
    poles: tuple
    zeros: tuple
    match_at: Decimal | None = None
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "num": [str(v) for v in self.tf.num.coeffs],
            "den": [str(v) for v in self.tf.den.coeffs],
            "t": str(self.t),
            "gain": str(self.gain),
            "poles": [str(v) for v in self.poles],
            "zeros": [str(v) for v in self.zeros],
            "match_at": "" if self.match_at is None else str(self.match_at),
            "status": self.status.value,
            "detail": self.detail,
        }


def matched_pole_zero(h: TransferFunctionTF, t: object,
                      match_at: object | None = None) -> MatchedPoleZeroResult:
    """Map poles/zeros by ``z = e^{sT}``, add ``z = -1`` zeros and fix the gain.

    Every pole ``p`` and finite zero ``c`` of ``H(s)`` maps to ``e^{pT}`` and
    ``e^{cT}``; the ``n - m`` zeros at infinity become ``n - m`` zeros at
    ``z = -1``. The gain is chosen so that the discrete transfer function
    matches ``H(0)`` at ``z = 1`` -- or ``|H(j omega)|`` at ``z = e^{j omega T}``
    when ``match_at = omega`` is given (required when ``H`` has a pole at the
    origin). Complex poles/zeros are supported and combined into real
    quadratic factors (conjugate pairs); the reported ``poles``/``zeros`` keep
    real numbers as ``Decimal`` and complex ones as ``DecimalComplex``.
    """
    if not isinstance(h, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "matched_pole_zero needs a TF")
    time = _req_decimal(t, "t")
    if time <= 0:
        raise ControlError(ControlStatus.INVALID, "t > 0 required")
    ctx = make_context()
    zpk = tf_to_zpk(h)
    degree = len(zpk.poles) - len(zpk.zeros)
    if degree < 0:
        raise ControlError(ControlStatus.INVALID, "H(s) must be proper")

    z_poles = [_discrete_map(pole, time, ctx) for pole in zpk.poles]
    z_zeros = [_discrete_map(zero, time, ctx) for zero in zpk.zeros]
    z_zeros = z_zeros + [DecimalComplex(Decimal(-1), Decimal(0))] * degree

    num_asc = _poly_from_complex_roots(z_zeros, ctx)
    den_asc = _poly_from_complex_roots(z_poles, ctx)

    if match_at is None:
        if any(pole.is_zero(COMPLEX_TOL) for pole in zpk.poles):
            raise ControlError(ControlStatus.INVALID,
                               "H has a pole at s=0: pass match_at (frequency)")
        h_at_zero = h.evaluate(DecimalComplex(Decimal(0), Decimal(0))).re
        unit_at_one = ctx.divide(_poly_eval(num_asc, Decimal(1), ctx),
                                 _poly_eval(den_asc, Decimal(1), ctx))
        gain = ctx.divide(h_at_zero, unit_at_one)
        frequency = None
    else:
        frequency = _req_decimal(match_at, "match_at")
        if frequency <= 0:
            raise ControlError(ControlStatus.INVALID, "match_at > 0 required")
        w = frequency
        continuous = h.evaluate(DecimalComplex(Decimal(0), w)).modulus()
        grid = DecimalComplex(decimal_cos(ctx.multiply(w, time), ctx),
                              decimal_sin(ctx.multiply(w, time), ctx))
        unit_mag = _poly_eval_complex(num_asc, grid).modulus()
        unit_mag = ctx.divide(unit_mag, _poly_eval_complex(den_asc, grid).modulus())
        gain = ctx.divide(continuous, unit_mag)

    num_desc = tuple(v for v in reversed(num_asc))
    den_desc = tuple(v for v in reversed(den_asc))
    scaled_num = tuple(ctx.multiply(gain, v) for v in num_desc)
    tf = make_tf(scaled_num, den_desc)
    return MatchedPoleZeroResult(
        tf=tf, t=time, gain=gain,
        poles=tuple(_as_number(v) for v in z_poles),
        zeros=tuple(_as_number(v) for v in z_zeros),
        match_at=frequency,
        detail="z = e^{sT} pole/zero map, "
               + str(degree) + " zero(s) added at z = -1, gain matched "
               + ("at DC (z = 1)" if frequency is None
                  else "at omega = " + str(frequency)),
    )
