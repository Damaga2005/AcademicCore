# SPDX-License-Identifier: MIT
"""F8-P1 state feedback, observer and Lyapunov (CI-CT-11/12, section 13.3.8).

All the linear algebra here is exact over ``Fraction`` and only the results
are converted to ``Decimal`` (50-digit working context), so pole placement,
duality and the Lyapunov equation never carry a ``float``.

* :func:`place_poles` — coefficient matching in controllable canonical form.
* :func:`ackermann_gain` — Ackermann's formula ``K = e_n C^-1 phi_d(A)``.
* :func:`observer_gain` — observer by duality (``A^T``, ``C^T``).
* :func:`lyapunov` / :func:`lyapunov_stability` — ``A^T P + P A = -Q`` solved
  as a linear system in the entries of ``P`` (Kronecker), ``P > 0`` by Sylvester.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context

Matrix = tuple  # tuple of tuples of Fraction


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


def _frac_matrix(values: Sequence[Sequence[object]], label: str) -> Matrix:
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
        out_row: list = []
        for item in row:
            if isinstance(item, Fraction):
                out_row.append(item)
            else:
                out_row.append(Fraction(_req_decimal(item, label)))
        rows.append(tuple(out_row))
    return tuple(rows)


def _ident(n: int) -> Matrix:
    return tuple(tuple(Fraction(1) if i == j else Fraction(0) for j in range(n))
                 for i in range(n))


def _zeros(n: int) -> Matrix:
    return tuple(tuple(Fraction(0) for _ in range(n)) for _ in range(n))


def _madd(a: Matrix, b: Matrix) -> Matrix:
    return tuple(tuple(x + y for x, y in zip(ra, rb)) for ra, rb in zip(a, b))


def _mmul(a: Matrix, b: Matrix) -> Matrix:
    n, m, k = len(a), len(b[0]), len(b)
    if len(a[0]) != k or len(b) != k:
        raise ControlError(ControlStatus.INVALID, "matrix size mismatch")
    return tuple(
        tuple(sum((a[i][t] * b[t][j] for t in range(k)), Fraction(0)) for j in range(m))
        for i in range(n)
    )


def _mscale(a: Matrix, alpha: Fraction) -> Matrix:
    return tuple(tuple(x * alpha for x in row) for row in a)


def _transpose(a: Matrix) -> Matrix:
    return tuple(tuple(a[i][j] for i in range(len(a))) for j in range(len(a[0])))


def _eye(n: int) -> list:
    return [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]


def _gauss(m: list, rhs: list) -> list:
    """Solve ``m x = rhs`` exactly; raise SINGULAR on a singular system."""
    n = len(m)
    a = [row[:] + [rhs[i]] for i, row in enumerate(m)]
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if a[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            raise ControlError(ControlStatus.SINGULAR, "singular linear system")
        a[col], a[pivot] = a[pivot], a[col]
        piv = a[col][col]
        a[col] = [v / piv for v in a[col]]
        for r in range(n):
            if r == col:
                continue
            factor = a[r][col]
            if factor != 0:
                a[r] = [v - factor * w for v, w in zip(a[r], a[col])]
    return [a[i][n] for i in range(n)]


def _inv_fraction(m: Matrix) -> Matrix:
    n = len(m)
    rows = [list(r) for r in m]
    inv = _eye(n)
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if rows[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            raise ControlError(ControlStatus.SINGULAR, "controllability matrix singular")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        inv[col], inv[pivot] = inv[pivot], inv[col]
        piv = rows[col][col]
        rows[col] = [v / piv for v in rows[col]]
        inv[col] = [v / piv for v in inv[col]]
        for r in range(n):
            if r == col:
                continue
            factor = rows[r][col]
            if factor != 0:
                rows[r] = [v - factor * w for v, w in zip(rows[r], rows[col])]
                inv[r] = [v - factor * w for v, w in zip(inv[r], inv[col])]
    return tuple(tuple(r) for r in inv)


def _char_poly_coeffs(matrix: Matrix) -> tuple:
    """Monic characteristic coefficients ``[1, a1, ..., an]`` over Fraction."""
    n = len(matrix)
    m_prev = _zeros(n)
    p_prev = Fraction(1)
    coeffs = [Fraction(1)]
    for k in range(1, n + 1):
        m_k = _madd(_mmul(matrix, m_prev), _mscale(_ident(n), p_prev))
        tr = sum(_mmul(matrix, m_k)[i][i] for i in range(n))
        p_k = -tr / k
        coeffs.append(p_k)
        m_prev = m_k
        p_prev = p_k
    return tuple(coeffs)


def _controllability(matrix: Matrix, b: Matrix) -> Matrix:
    n = len(matrix)
    cols = [tuple(row[0] for row in b)]
    power = _ident(n)
    for _ in range(1, n):
        power = _mmul(matrix, power)
        col = tuple(sum((power[i][j] * b[j][0] for j in range(n)), Fraction(0))
                    for i in range(n))
        cols.append(col)
    return tuple(tuple(cols[j][i] for j in range(n)) for i in range(n))


def _poly_from_poles(poles: Sequence[object]) -> tuple:
    """Monic polynomial of ``poles``: real numbers or ``(re, im)`` pairs, which must come with their conjugates."""
    coeffs = [(Fraction(1), Fraction(0))]
    for pole in poles:
        if isinstance(pole, (tuple, list)):
            if len(pole) != 2:
                raise ControlError(ControlStatus.INVALID, "a complex pole is a (re, im) pair")
            re, im = pole
        else:
            re, im = pole, 0
        re, im = (v if isinstance(v, Fraction) else Fraction(_req_decimal(v, "pole")) for v in (re, im))
        new = [(Fraction(0), Fraction(0))] * (len(coeffs) + 1)
        for i, (x, y) in enumerate(coeffs):
            new[i] = (new[i][0] + x, new[i][1] + y)
            new[i + 1] = (new[i + 1][0] - x * re + y * im, new[i + 1][1] - x * im - y * re)
        coeffs = new
    if any(y for _x, y in coeffs):
        raise ControlError(ControlStatus.INVALID, "complex poles must come in conjugate pairs")
    return tuple(x for x, _y in coeffs)


def _decimal_row(row: Sequence[Fraction]) -> tuple:
    ctx = make_context()
    return tuple(ctx.divide(Decimal(f.numerator), Decimal(f.denominator)) for f in row)


def _decimal_fraction(value: Fraction) -> Decimal:
    ctx = make_context()
    return ctx.divide(Decimal(value.numerator), Decimal(value.denominator))


def _decimal_matrix(m: Matrix) -> tuple:
    return tuple(_decimal_row(row) for row in m)


def _check_pair(matrix: Matrix, b: Matrix) -> int:
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ControlError(ControlStatus.INVALID, "A must be square")
    if len(b) != n or any(len(row) != 1 for row in b):
        raise ControlError(ControlStatus.INVALID, "B must be n x 1")
    return n


def place_poles(a: Sequence[Sequence[object]], b: Sequence[Sequence[object]],
                poles: Sequence[object]) -> tuple:
    """Feedback ``K`` (1 x n) placing ``eig(A - B K)`` at ``poles``.

    Uses coefficient matching in the controllable canonical basis reached by
    the controllability matrix, then transforms the gain back.
    """
    matrix = _frac_matrix(a, "A")
    bvec = _frac_matrix(b, "B")
    n = _check_pair(matrix, bvec)
    if isinstance(poles, (str, bytes)) or not isinstance(poles, (tuple, list, set)):
        raise ControlError(ControlStatus.INVALID, "poles must be a sequence")
    pole_seq = list(poles)
    if len(pole_seq) != n:
        raise ControlError(ControlStatus.INVALID, "need one desired pole per state")
    desired = _poly_from_poles(pole_seq)
    current = _char_poly_coeffs(matrix)
    ctrb = _controllability(matrix, bvec)
    ctrb_inv = _inv_fraction(ctrb)
    # In the reachable basis T = [B, AB, ...] the closed-loop coefficients obey
    # the cascade k_1 = d_1 - c_1 and k_j = d_j - c_j - sum_{i<j} c_i k_{j-i};
    # skipping the sum only coincides with Ackermann when A is already in that
    # basis (c_1 = ... = 0).
    coefs_a = [current[i + 1] for i in range(n)]
    coefs_d = [desired[i + 1] for i in range(n)]
    gain_c = []
    for j in range(1, n + 1):
        valor = coefs_d[j - 1] - coefs_a[j - 1]
        for i in range(1, j):
            valor -= coefs_a[i - 1] * gain_c[j - i - 1]
        gain_c.append(valor)
    scaled = _mmul((tuple(gain_c),), ctrb_inv)
    return _decimal_row(scaled[0])


def ackermann_gain(a: Sequence[Sequence[object]], b: Sequence[Sequence[object]],
                   poles: Sequence[object]) -> tuple:
    """Ackermann's formula ``K = e_n C^-1 phi_d(A)`` (1 x n)."""
    matrix = _frac_matrix(a, "A")
    bvec = _frac_matrix(b, "B")
    n = _check_pair(matrix, bvec)
    if isinstance(poles, (str, bytes)) or not isinstance(poles, (tuple, list, set)):
        raise ControlError(ControlStatus.INVALID, "poles must be a sequence")
    pole_seq = list(poles)
    if len(pole_seq) != n:
        raise ControlError(ControlStatus.INVALID, "need one desired pole per state")
    desired = _poly_from_poles(pole_seq)
    ctrb_inv = _inv_fraction(_controllability(matrix, bvec))
    # phi_d(A) = A^n + a1 A^{n-1} + ... + an I  (Horner over matrices).
    phi = _mscale(_ident(n), desired[0])
    for i in range(1, n + 1):
        phi = _madd(_mmul(phi, matrix), _mscale(_ident(n), desired[i]))
    selector = tuple(Fraction(1) if j == n - 1 else Fraction(0) for j in range(n))
    gain = _mmul(_mmul((selector,), ctrb_inv), phi)
    return _decimal_row(gain[0])


def observer_gain(a: Sequence[Sequence[object]], c: Sequence[Sequence[object]],
                  poles: Sequence[object]) -> tuple:
    """Observer gain ``L`` (n x 1) placing ``eig(A - L C)`` at ``poles``.

    Designed by duality on ``(A^T, C^T)``; ``L = K^T``.
    """
    matrix = _frac_matrix(a, "A")
    cvec = _frac_matrix(c, "C")
    n = len(matrix)
    if len(cvec) != 1 or len(cvec[0]) != n:
        raise ControlError(ControlStatus.INVALID, "C must be 1 x n")
    dual_k = place_poles(_transpose(matrix), _transpose(cvec), poles)
    return tuple((value,) for value in dual_k)


@dataclass(frozen=True)
class IntegralAction:
    """Integral action by augmented state: the augmented model and its gain.

    ``a``/``b``/``c`` are the augmented matrices (the integral state is the
    last one) and ``k`` the augmented feedback ``u = -k [x; xi]``.  ``kx`` and
    ``ki`` are the same gain written in the usual control law
    ``u = -kx x + ki xi`` (so ``ki`` carries the opposite sign of ``k[n]``).
    """

    a: tuple
    b: tuple
    c: tuple
    k: tuple
    kx: tuple
    ki: tuple
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "a": [[str(v) for v in fila] for fila in self.a],
            "b": [[str(v) for v in fila] for fila in self.b],
            "c": [[str(v) for v in fila] for fila in self.c],
            "k": [str(v) for v in self.k],
            "kx": [str(v) for v in self.kx],
            "ki": [str(v) for v in self.ki],
            "status": self.status.value,
            "detail": self.detail,
        }


def integral_action(a: Sequence[Sequence[object]], b: Sequence[Sequence[object]],
                    c: Sequence[Sequence[object]], poles: Sequence[object]) -> IntegralAction:
    """Integral action by augmenting the state with the output integral.

    The augmented model is ``z = [x; xi]`` with ``x_dot = A x + B u`` and
    ``xi_dot = r - C x``, that is ``A_a = [[A, 0], [-C, 0]]`` and
    ``B_a = [[B], [0]]``.  The gain is Ackermann's on the augmented pair, so
    the desired poles include the integral one.  One pole per augmented state
    is required and the augmented pair must be controllable.
    """
    matriz = _frac_matrix(a, "A")
    entrada = _frac_matrix(b, "B")
    salida = _frac_matrix(c, "C")
    n = _check_pair(matriz, entrada)
    if len(salida) != 1 or len(salida[0]) != n:
        raise ControlError(ControlStatus.INVALID, "C must be 1 x n")
    if isinstance(poles, (str, bytes)) or not isinstance(poles, (tuple, list, set)):
        raise ControlError(ControlStatus.INVALID, "poles must be a sequence")
    lista_polos = list(poles)
    if len(lista_polos) != n + 1:
        raise ControlError(ControlStatus.INVALID,
                           "one desired pole per augmented state (n + 1) is required")
    cero = Fraction(0)
    a_aug = tuple(list(matriz[i]) + [cero] for i in range(n))
    a_aug = a_aug + (tuple([-salida[0][j] for j in range(n)] + [cero]),)
    b_aug = tuple([entrada[i][0]] for i in range(n)) + ((cero,),)
    ganancia = ackermann_gain(a_aug, b_aug, lista_polos)
    kx = ganancia[:n]
    ki = -ganancia[n]
    c_aug = (tuple(list(salida[0]) + [cero]),)
    return IntegralAction(
        a=_decimal_matrix(a_aug), b=_decimal_matrix(b_aug), c=_decimal_matrix(c_aug),
        k=ganancia, kx=kx, ki=(ki,),
        detail="augmented state [x; xi] with xi_dot = r - C x; "
               "u = -Kx x + Ki xi")


@dataclass(frozen=True)
class LyapunovResult:
    """Solution of ``A^T P + P A = -Q`` with its Sylvester verdict."""

    p: tuple
    q: tuple
    stable: bool
    minors: tuple
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "p": [[str(v) for v in row] for row in self.p],
            "q": [[str(v) for v in row] for row in self.q],
            "stable": self.stable,
            "minors": [str(v) for v in self.minors],
            "status": self.status.value,
            "detail": self.detail,
        }


def _leading_minors(matrix: Matrix) -> tuple:
    minors = []
    for k in range(1, len(matrix) + 1):
        sub = [[matrix[i][j] for j in range(k)] for i in range(k)]
        minors.append(_det_fraction(sub))
    return tuple(minors)


def _det_fraction(m: list) -> Fraction:
    n = len(m)
    a = [row[:] for row in m]
    det = Fraction(1)
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if a[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            return Fraction(0)
        if pivot != col:
            a[col], a[pivot] = a[pivot], a[col]
            det = -det
        det *= a[col][col]
        piv = a[col][col]
        for r in range(col + 1, n):
            factor = a[r][col] / piv
            if factor != 0:
                a[r] = [v - factor * w for v, w in zip(a[r], a[col])]
    return det


def lyapunov(a: Sequence[Sequence[object]], q: Sequence[Sequence[object]]) -> LyapunovResult:
    """Solve ``A^T P + P A = -Q`` for the symmetric ``P`` (Kronecker system)."""
    matrix = _frac_matrix(a, "A")
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ControlError(ControlStatus.INVALID, "A must be square")
    qmat = _frac_matrix(q, "Q")
    if len(qmat) != n or any(len(row) != n for row in qmat):
        raise ControlError(ControlStatus.INVALID, "Q must be n x n")

    size = n * n
    sys_rows: list = []
    rhs: list = []
    for i in range(n):
        for j in range(n):
            row = [Fraction(0)] * size
            for k in range(n):
                row[k * n + j] += matrix[k][i]      # (A^T P)[i][j]
                row[i * n + k] += matrix[k][j]      # (P A)[i][j]
            sys_rows.append(row)
            rhs.append(-qmat[i][j])
    solution = _gauss(sys_rows, rhs)
    p = tuple(tuple(solution[i * n + j] for j in range(n)) for i in range(n))
    minors = _leading_minors(p)
    stable = all(m > 0 for m in minors)
    return LyapunovResult(p=_decimal_matrix(p), q=_decimal_matrix(qmat),
                          stable=stable, minors=tuple(_decimal_fraction(m) for m in minors))


def lyapunov_stability(a: Sequence[Sequence[object]]) -> LyapunovResult:
    """Solve with ``Q = I``: ``A`` Hurwitz iff the returned ``P`` is positive definite."""
    matrix = _frac_matrix(a, "A")
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ControlError(ControlStatus.INVALID, "A must be square")
    return lyapunov(a, _ident(n))
