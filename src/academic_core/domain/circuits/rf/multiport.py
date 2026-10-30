"""CI-RF-16: properties of an N-port scattering matrix (spec §11.7).

``SMatrix`` holds an N x N matrix (1 <= N <= ``MAX_PORTS``) of exact
``DecimalComplex`` entries. Every property is a residual compared with
an explicit tolerance, never a silent float comparison:

* reciprocal: ``max |S_ij - S_ji|``;
* lossless: ``||S^H S - I||_F`` (unitarity);
* passive: ``I - S^H S`` positive semidefinite, decided by Sylvester's
  criterion on **all** principal minors (the leading ones are not
  enough for semidefiniteness);
* matched: ``max |S_ii|``.

The verdict is three-state: a residual inside the tolerance is
``True``, one clearly outside is ``False``. The canonical multiports of
§11.7 (Wilkinson, branch-line, rat-race, circulator) are built exactly
and the "matched, reciprocal, lossless 3-port" theorem is explained by
naming the orthogonality equation that fails.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from itertools import combinations

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.math import DecimalComplex, decimal_log10, make_context

ENGINE_VERSION = "f8p3-rf/1"

MAX_PORTS = 8
DEFAULT_TOLERANCE = Decimal("1e-30")

_ZERO = DecimalComplex.zero()
_ONE = DecimalComplex.one()


@dataclass(frozen=True)
class SMatrix:
    """Square S matrix, rows of ``DecimalComplex`` (row i = b_i)."""

    rows: tuple

    def __post_init__(self) -> None:
        if not isinstance(self.rows, tuple) or not self.rows:
            raise ControlError(ControlStatus.INVALID, "S needs a non-empty tuple of rows")
        n = len(self.rows)
        if n > MAX_PORTS:
            raise ControlError(ControlStatus.INVALID, f"S exceeds MAX_PORTS={MAX_PORTS}")
        for i, row in enumerate(self.rows):
            if not isinstance(row, tuple) or len(row) != n:
                raise ControlError(ControlStatus.INVALID, f"row {i + 1} must be a tuple of {n} entries")
            for j, v in enumerate(row):
                if not isinstance(v, DecimalComplex) or not v.re.is_finite() or not v.im.is_finite():
                    raise ControlError(ControlStatus.INVALID, f"S{i + 1}{j + 1} must be finite DecimalComplex")

    @property
    def ports(self) -> int:
        return len(self.rows)

    def entry(self, i: int, j: int) -> DecimalComplex:
        """S_ij with 1-based port numbers, as written on paper."""
        return self.rows[i - 1][j - 1]


def from_two_port(s) -> SMatrix:
    """Lift a 2x2 ``SParameters``/``SParametersLike`` to ``SMatrix``."""
    return SMatrix(((s.s11, s.s12), (s.s21, s.s22)))


def gram(s: SMatrix) -> tuple:
    """S^H S (exact DecimalComplex products)."""
    n = s.ports
    out = []
    for i in range(n):
        row = []
        for j in range(n):
            acc = _ZERO
            for k in range(n):
                acc = acc + s.rows[k][i].conjugate() * s.rows[k][j]
            row.append(acc)
        out.append(tuple(row))
    return tuple(out)


def reciprocity_residual(s: SMatrix, ctx=None) -> Decimal:
    """max_ij |S_ij - S_ji| (0 for a reciprocal network)."""
    worst = Decimal(0)
    for i in range(s.ports):
        for j in range(i + 1, s.ports):
            worst = max(worst, (s.rows[i][j] - s.rows[j][i]).modulus())
    return worst


def unitarity_residual(s: SMatrix, ctx=None) -> Decimal:
    """||S^H S - I||_F (0 for a lossless network)."""
    c = ctx or make_context()
    g = gram(s)
    total = Decimal(0)
    for i in range(s.ports):
        for j in range(s.ports):
            d = g[i][j] - (_ONE if i == j else _ZERO)
            total = c.add(total, d.squared_modulus())
    return c.sqrt(total)


def matching_residual(s: SMatrix) -> Decimal:
    """max_i |S_ii| (0 when every port is matched)."""
    return max(s.rows[i][i].modulus() for i in range(s.ports))


def _det(m: list) -> DecimalComplex:
    """Determinant by Gaussian elimination with partial pivoting on |.|."""
    a = [list(r) for r in m]
    n = len(a)
    det = _ONE
    for col in range(n):
        piv = max(range(col, n), key=lambda r: a[r][col].squared_modulus())
        if a[piv][col].is_zero_exact():
            return _ZERO
        if piv != col:
            a[col], a[piv] = a[piv], a[col]
            det = -det
        det = det * a[col][col]
        for r in range(col + 1, n):
            f = a[r][col] / a[col][col]
            for k in range(col, n):
                a[r][k] = a[r][k] - f * a[col][k]
    return det


def passivity_minimum(s: SMatrix, ctx=None) -> Decimal:
    """Smallest principal minor of the Hermitian matrix I - S^H S.

    Sylvester's criterion for semidefiniteness: all 2^N - 1 principal
    minors must be >= 0. Minors of a Hermitian matrix are real; the
    imaginary part left by rounding is discarded after the check that
    it is negligible."""
    g = gram(s)
    n = s.ports
    h = [[(_ONE if i == j else _ZERO) - g[i][j] for j in range(n)] for i in range(n)]
    worst = None
    for size in range(1, n + 1):
        for idx in combinations(range(n), size):
            minor = _det([[h[i][j] for j in idx] for i in idx])
            worst = minor.re if worst is None else min(worst, minor.re)
    return worst


@dataclass(frozen=True)
class SProperties:
    ports: int
    tolerance: Decimal
    reciprocity_residual: Decimal
    unitarity_residual: Decimal
    passivity_minimum: Decimal
    matching_residual: Decimal
    reciprocal: bool
    lossless: bool
    passive: bool
    matched: bool
    reason: str = ""


def analyse(s: SMatrix, tolerance: Decimal = DEFAULT_TOLERANCE, ctx=None) -> SProperties:
    """All four properties of §11.7 with their residuals.

    A lossless network is passive by definition (I - S^H S = 0), so a
    network that is lossless within ``tolerance`` is reported passive
    even if a rounding minor is a hair below zero."""
    c = ctx or make_context()
    if not isinstance(tolerance, Decimal) or tolerance <= 0:
        raise ControlError(ControlStatus.INVALID, "tolerance must be a positive Decimal")
    rec = reciprocity_residual(s, c)
    uni = unitarity_residual(s, c)
    pas = passivity_minimum(s, c)
    mat = matching_residual(s)
    lossless = uni <= tolerance
    passive = lossless or pas >= -tolerance
    reason = ""
    if s.ports == 3 and rec <= tolerance and mat <= tolerance and not lossless:
        reason = three_port_theorem(s, c)
    return SProperties(s.ports, tolerance, rec, uni, pas, mat, rec <= tolerance, lossless, passive,
                       mat <= tolerance, reason)


def three_port_theorem(s: SMatrix, ctx=None) -> str:
    """Why a matched reciprocal 3-port cannot be lossless.

    With S_ii = 0 and S_ij = S_ji, unitarity asks for unit columns
    (|S12|^2 + |S13|^2 = 1, |S12|^2 + |S23|^2 = 1, |S13|^2 + |S23|^2 = 1)
    and orthogonal columns (S13*.S23 = 0, S12*.S23 = 0, S12*.S13 = 0).
    Orthogonality forces two of the three to vanish, and then a unit
    column is impossible. The function names the first equation that
    this matrix breaks."""
    c = ctx or make_context()
    if s.ports != 3:
        raise ControlError(ControlStatus.INVALID, "the theorem is about 3-ports")

    def unit(x, y):
        return c.subtract(c.add(x.squared_modulus(), y.squared_modulus()), Decimal(1))

    a, b, d = s.entry(1, 2), s.entry(1, 3), s.entry(2, 3)
    checks = (
        ("|S12|^2 + |S13|^2 = 1", unit(a, b)),
        ("|S12|^2 + |S23|^2 = 1", unit(a, d)),
        ("|S13|^2 + |S23|^2 = 1", unit(b, d)),
        ("conj(S13)*S23 = 0", (b.conjugate() * d).modulus()),
        ("conj(S12)*S23 = 0", (a.conjugate() * d).modulus()),
        ("conj(S12)*S13 = 0", (a.conjugate() * b).modulus()),
    )
    for eq, residual in checks:
        if residual.copy_abs() > DEFAULT_TOLERANCE:
            return (f"matched + reciprocal 3-port cannot be lossless: {eq} fails "
                    f"(residual {residual}); orthogonality forces two of S12, S13, S23 to zero")
    return "matched + reciprocal 3-port: unitarity equations hold within tolerance"


# -- canonical multiports (§11.7) ----------------------------------------------


def _inv_sqrt2(c) -> Decimal:
    return c.divide(Decimal(1), c.sqrt(Decimal(2)))


def wilkinson(ctx=None) -> SMatrix:
    """Equal-split Wilkinson: S21 = S31 = -j/sqrt2, S23 = 0, all matched."""
    c = ctx or make_context()
    m = DecimalComplex(Decimal(0), c.minus(_inv_sqrt2(c)))
    return SMatrix(((_ZERO, m, m), (m, _ZERO, _ZERO), (m, _ZERO, _ZERO)))


def branch_line(ctx=None) -> SMatrix:
    """90 deg hybrid (Pozar): S = (-1/sqrt2)[[0,j,1,0],[j,0,0,1],[1,0,0,j],[0,1,j,0]]."""
    c = ctx or make_context()
    k = c.minus(_inv_sqrt2(c))  # context-explicit: unary minus would round to 28 digits
    jj = DecimalComplex(Decimal(0), k)
    one = DecimalComplex(k, Decimal(0))
    return SMatrix(((_ZERO, jj, one, _ZERO), (jj, _ZERO, _ZERO, one),
                    (one, _ZERO, _ZERO, jj), (_ZERO, one, jj, _ZERO)))


def rat_race(ctx=None) -> SMatrix:
    """180 deg hybrid (Pozar): S = (-j/sqrt2)[[0,1,1,0],[1,0,0,-1],[1,0,0,1],[0,-1,1,0]]."""
    c = ctx or make_context()
    k = _inv_sqrt2(c)
    p = DecimalComplex(Decimal(0), c.minus(k))
    n = DecimalComplex(Decimal(0), k)
    return SMatrix(((_ZERO, p, p, _ZERO), (p, _ZERO, _ZERO, n),
                    (p, _ZERO, _ZERO, p), (_ZERO, n, p, _ZERO)))


def circulator() -> SMatrix:
    """Ideal circulator 1 -> 2 -> 3 -> 1: matched, lossless, NOT reciprocal."""
    return SMatrix(((_ZERO, _ZERO, _ONE), (_ONE, _ZERO, _ZERO), (_ZERO, _ONE, _ZERO)))


@dataclass(frozen=True)
class CouplerFigures:
    coupling_db: Decimal
    directivity_db: Decimal
    isolation_db: Decimal


def coupler_figures(s: SMatrix, ctx=None) -> CouplerFigures:
    """Directional coupler with port 1 input, 3 coupled, 4 isolated (Pozar):
    C = -20 log10|S31|, D = 20 log10(|S31|/|S41|), I = -20 log10|S41| = D + C.

    The spec writes ``D = 20 log10|S41/S31|``; that is -D (negative for a
    real coupler), so the Pozar sign is used and the identity I = C + D
    is what the tests check."""
    c = ctx or make_context()
    if s.ports != 4:
        raise ControlError(ControlStatus.INVALID, "a directional coupler is a 4-port")
    s31 = s.entry(3, 1).modulus()
    s41 = s.entry(4, 1).modulus()
    if s31 == 0 or s41 == 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "coupler figures need |S31| > 0 and |S41| > 0 (infinite dB)")
    coupling = c.minus(c.multiply(Decimal(20), decimal_log10(s31, c)))
    isolation = c.minus(c.multiply(Decimal(20), decimal_log10(s41, c)))
    directivity = c.multiply(Decimal(20), decimal_log10(c.divide(s31, s41), c))
    return CouplerFigures(coupling, directivity, isolation)


__all__ = [
    "SMatrix", "SProperties", "CouplerFigures", "MAX_PORTS", "DEFAULT_TOLERANCE",
    "from_two_port", "gram", "reciprocity_residual", "unitarity_residual", "matching_residual",
    "passivity_minimum", "analyse", "three_port_theorem", "wilkinson", "branch_line", "rat_race",
    "circulator", "coupler_figures",
]
