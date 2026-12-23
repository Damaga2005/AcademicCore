# SPDX-License-Identifier: MIT
"""General Transfer Function representations for Z-plane and S-plane (SS-5, SS-11).

Provides canonical mathematical analysis for:
- Discrete LTI systems H(z) = B(z) / A(z):
  Poles, zeros, stability, ROC, impulse/step response, difference equation recursion,
  frequency response H(e^{jw}), and Bode plot data.
- Continuous LTI systems H(s) = N(s) / D(s):
  Poles, zeros, Hurwitz stability, and analog Bode plot data.
- Fourier Series decomposition and Parseval power calculation for periodic signals.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple, Union

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import F_to_f
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


# ---------------------------------------------------------------------------
# Polynomial Root Finding (Pure Python with backend fallback)
# ---------------------------------------------------------------------------

def find_polynomial_roots(
    coeffs: Sequence[Union[float, complex]]
) -> List[complex]:
    """Find all complex roots of polynomial P(x) = c[0]*x^n + ... + c[n].

    Uses NumPy if available, with an exact Durand-Kerner iterative fallback.
    """
    require_finite("find_polynomial_roots", locals())
    if backend.has_numpy:
        import numpy as np  # type: ignore
        r = np.roots(coeffs)
        roots_c = [
            complex(z.real if abs(z.real) > 1e-14 else 0.0, z.imag if abs(z.imag) > 1e-14 else 0.0)
            for z in r.tolist()
        ]
        return sorted(roots_c, key=lambda z: (round(z.real, 6), round(z.imag, 6)))

    # Strip leading zero coefficients
    c_list = [complex(x) for x in coeffs]
    while len(c_list) > 1 and abs(c_list[0]) < 1e-15:
        c_list = c_list[1:]

    n = len(c_list) - 1
    if n <= 0:
        return []

    a0 = c_list[0]
    # Normalize monic: z^n + c[0]*z^{n-1} + ... + c[-1]
    c = [x / a0 for x in c_list[1:]]

    if n == 1:
        return [-c[0]]

    if n == 2:
        b = c[0]
        c_const = c[1]
        disc = cmath.sqrt(b * b - 4.0 * c_const)
        return [(-b + disc) / 2.0, (-b - disc) / 2.0]

    # Durand-Kerner method for n >= 3
    def p_eval(z: complex) -> complex:
        val = complex(1.0, 0.0)
        for coeff in c:
            val = val * z + coeff
        return val

    # Aberth circle packing initial points
    r0 = 1.0 + max(abs(x) for x in c)
    roots = [
        r0 * cmath.exp(1j * (2.0 * cmath.pi * k / n + cmath.pi / (2.0 * n)))
        for k in range(n)
    ]

    for _ in range(100):
        max_diff = 0.0
        for i in range(n):
            denom = complex(1.0, 0.0)
            for j in range(n):
                if i != j:
                    denom *= (roots[i] - roots[j])
            if abs(denom) < 1e-25:
                continue
            delta = p_eval(roots[i]) / denom
            roots[i] -= delta
            max_diff = max(max_diff, abs(delta))
        if max_diff < 1e-13:
            break

    # Clean near-zero imaginary parts
    clean_roots = []
    for r in roots:
        re = r.real if abs(r.real) > 1e-14 else 0.0
        im = r.imag if abs(r.imag) > 1e-14 else 0.0
        clean_roots.append(complex(re, im))

    return sorted(clean_roots, key=lambda z: (round(z.real, 6), round(z.imag, 6)))


# ---------------------------------------------------------------------------
# Structured Graphical Data Payloads
# ---------------------------------------------------------------------------

@fail_closed
def poles_are_stable(poles, z_plane: bool = True, tol: float = 1e-9) -> bool:
    """BIBO stability read from the poles of a causal rational system.

    z-plane: every pole strictly inside the unit circle, ``|p| < 1 - tol``;
    s-plane: every pole strictly in the left half plane, ``Re(p) < -tol``.
    A pole on the boundary (within ``tol``) or non-finite is unstable; no
    poles (FIR / constant) is stable. Added 2026-12-20 (SIG-GAP-03: the
    pole-zero widget decided this itself, with ``tol`` = 0 on screen and
    1e-9 in its SVG export).
    """
    for p in poles:
        z = complex(p)
        if not cmath.isfinite(z):
            return False
        if (abs(z) >= 1.0 - tol) if z_plane else (z.real >= -tol):
            return False
    return True


@fail_closed
def group_root_multiplicities(roots, tol: float = 1e-3):
    """Cluster numerically computed roots into (root, multiplicity) pairs.

    Two roots belong to one cluster when ``|a - b| <= tol * max(1, |b|)``
    against the cluster's first member; the reported root is the cluster
    mean. The default 1e-3 absorbs the eps**(1/m) spread that root finders
    give an m-fold root (about 1e-5 for m = 3 in double precision) while
    keeping distinct roots apart when they differ by more than 0.1 %.
    Non-finite roots are kept as singletons. Order of first appearance.

    Added 2026-12-20 (SIG-GAP-03: the pole-zero widget grouped by
    ``round(., 3)`` and its SVG exporter by ``|a - b| < 1e-9``, which split
    double roots).
    """
    clusters: List[List[complex]] = []
    for r in roots:
        z = complex(r)
        if cmath.isfinite(z):
            for c in clusters:
                ref = c[0]
                if cmath.isfinite(ref) and abs(z - ref) <= tol * max(1.0, abs(ref)):
                    c.append(z)
                    break
            else:
                clusters.append([z])
        else:
            clusters.append([z])
    return [(sum(c) / len(c) if len(c) > 1 else c[0], len(c)) for c in clusters]


@dataclass(frozen=True)
class PoleZeroPlotData:
    """Coordinates and properties for plotting Z-plane or S-plane pole-zero constellation."""

    poles: List[Tuple[float, float]]  # (real, imag)
    zeros: List[Tuple[float, float]]  # (real, imag)
    unit_circle: List[Tuple[float, float]]  # (real, imag) points
    is_stable: bool
    roc_infimum: float
    domain: str = "z"  # "z" or "s"


@dataclass(frozen=True)
class BodePlotData:
    """Frequency response magnitude and phase arrays for UI rendering."""

    freqs_norm: List[float]  # Normalized frequencies F in [-0.5, 0.5] or [0, 0.5]
    freqs_hz: Optional[List[float]]  # Frequencies in Hz if fm_hz is provided
    mag_linear: List[float]  # |H(f)|
    mag_db: List[float]  # 20 * log10(|H(f)|)
    phase_deg: List[float]  # Phase in degrees in [-180, 180]
    phase_rad: List[float]  # Phase in radians


# ---------------------------------------------------------------------------
# Discrete Transfer Function H(z) = B(z) / A(z)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PoleZeroMultiplicityEntry:
    """Polo/cero agrupado por valor con su multiplicidad y forma polar."""

    value: complex
    multiplicity: int
    magnitude: float
    angle_deg: float


@dataclass(frozen=True)
class PoleZeroMultiplicityReport:
    """Polos y ceros agrupados con multiplicidad (SS-4)."""

    poles: List[PoleZeroMultiplicityEntry]
    zeros: List[PoleZeroMultiplicityEntry]


@dataclass(frozen=True)
class AbsImpulseSumReport:
    """Suma absoluta de h[n] con cola acotada geometricamente (SS-5)."""

    sum_value: float
    lower_bound: float
    upper_bound: float
    tail_bound: float
    n_terms: int
    is_stable: bool


@dataclass(frozen=True)
class ToneResponse:
    """Output tones (amplitude, F, 'cos'|'sin', phase rad) of ``response_to_tones``."""

    tones: Tuple[Tuple[float, float, str, float], ...]

    def value_at(self, n: int) -> float:
        total = 0.0
        for A, F, kind, ph in self.tones:
            arg = 2.0 * math.pi * F * n + ph
            total += A * (math.cos(arg) if kind == "cos" else math.sin(arg))
        return total


@dataclass(frozen=True)
class FrequencyExtremaReport:
    """Extremos exactos de |H(F)| (SS-7) via raices de la derivada."""

    max_magnitude: float
    max_F: float
    min_magnitude: float
    min_F: float
    num_candidates: int


@dataclass(frozen=True)
class InverseSystemReport:
    """Sistema inverso 1/H(z): causalidad y estabilidad razonadas (SS-6)."""

    inverse_b: Tuple[float, ...]
    inverse_a: Tuple[float, ...]
    is_proper_causal: bool
    is_causal_stable: bool
    zeros_inside: int
    zeros_on_unit_circle: int
    zeros_outside: int
    description: str


def _group_roots_with_multiplicity(roots: List[complex], tol: float = 1e-4) -> List[PoleZeroMultiplicityEntry]:
    # tol=1e-4: las raices multiples calculadas por Durand-Kerner se
    # dispersan ~eps^(1/m) (p. ej. ~6e-6 para multiplicidad triple); el
    # valor representativo es el centroide del grupo, mucho mas preciso
    # que cualquier raiz individual. Agrupacion por encadenamiento.
    entries: List[PoleZeroMultiplicityEntry] = []
    sums: List[complex] = []
    last_root = None
    for r in sorted(roots, key=lambda z: (round(z.real, 6), round(z.imag, 6))):
        if entries and last_root is not None and abs(r - last_root) <= tol * max(1.0, abs(r)):
            sums[-1] += r
            e = entries[-1]
            mean = sums[-1] / (e.multiplicity + 1)
            entries[-1] = PoleZeroMultiplicityEntry(
                value=mean, multiplicity=e.multiplicity + 1,
                magnitude=abs(mean), angle_deg=math.degrees(cmath.phase(mean)) if abs(mean) > 0 else 0.0,
            )
        else:
            sums.append(r)
            entries.append(PoleZeroMultiplicityEntry(
                value=r, multiplicity=1, magnitude=abs(r),
                angle_deg=math.degrees(cmath.phase(r)) if abs(r) > 0 else 0.0,
            ))
        last_root = r
    return entries


def _mag2_cos_polynomial(coeffs: Sequence[complex]) -> List[float]:
    """|C(e^jw)|^2 como polinomio algebraico en x=cos(w) (coeficientes reales).

    Devuelve coeficientes ascendentes en x. Requiere coeficientes reales.
    """
    c = [complex(v) for v in coeffs]
    if any(abs(v.imag) > 1e-12 for v in c):
        raise SignalsError(SignalsStatus.INVALID, "Extremos exactos solo para coeficientes reales")
    cr = [v.real for v in c]
    # |C|^2 = r0 + sum_{k>=1} r_k cos(k w), r_k = 2*sum_i c_i c_{i+k}
    r = [sum(v * v for v in cr)]
    for k in range(1, len(cr)):
        r.append(2.0 * sum(cr[i] * cr[i + k] for i in range(len(cr) - k)))
    # cos(k w) = T_k(x); acumular en base monomial x^m.
    poly = [0.0] * len(r)
    # Chebyshev T_k como polinomios ascendentes.
    t_prev = [1.0]
    polys = [t_prev]
    if len(r) > 1:
        t_cur = [0.0, 1.0]
        polys.append(t_cur)
        for _k in range(2, len(r)):
            t_next = [0.0] * (len(t_cur) + 1)
            for i, coef in enumerate(t_cur):
                t_next[i + 1] += 2.0 * coef
            for i, coef in enumerate(t_prev):
                t_next[i] -= coef
            polys.append(t_next)
            t_prev, t_cur = t_cur, t_next
    for k, rk in enumerate(r):
        for i, coef in enumerate(polys[k]):
            poly[i] += rk * coef
    return poly



def _trim_leading(c: List) -> List:
    """Drop (numerically) zero leading coefficients of a descending polynomial."""
    i = 0
    while i < len(c) - 1 and abs(c[i]) < 1e-15:
        i += 1
    return list(c[i:])


def _poly_add_desc(p: List, q: List) -> List:
    n = max(len(p), len(q))
    p = [0.0] * (n - len(p)) + list(p)
    q = [0.0] * (n - len(q)) + list(q)
    return [a + b for a, b in zip(p, q)]


def _solve_complex(A: List[List[complex]], b: List[complex]) -> List[complex]:
    """Gaussian elimination with partial pivoting (small dense complex systems)."""
    n = len(b)
    M = [list(map(complex, row)) + [complex(v)] for row, v in zip(A, b)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-300:
            raise SignalsError(SignalsStatus.DIVERGENT, "singular partial-fraction system")
        M[col], M[piv] = M[piv], M[col]
        for r in range(col + 1, n):
            f = M[r][col] / M[col][col]
            for c in range(col, n + 1):
                M[r][c] -= f * M[col][c]
    x = [0j] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][c] * x[c] for c in range(r + 1, n))) / M[r][r]
    return x

def _poly_mul_asc(p: Sequence[float], q: Sequence[float]) -> List[float]:
    out = [0.0] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return out


def _poly_derivative_asc(p: Sequence[float]) -> List[float]:
    if len(p) <= 1:
        return [0.0]
    return [i * p[i] for i in range(1, len(p))]

@dataclass(frozen=True)
class FrequencyPoint:
    """H evaluated at one frequency given in the statement's own units.

    ``value`` is the complex response; the derived readings (modulus, squared
    modulus, phase in rad/deg, gain in dB re 1) are computed here by the engine
    so that a caller never has to do arithmetic on the response itself.
    ``gain_db`` is -inf for an exact zero of transmission.
    """

    frequency: float
    unit: str
    value: complex

    @property
    def magnitude(self) -> float:
        return abs(self.value)

    @property
    def mag_squared(self) -> float:
        return abs(self.value) ** 2

    @property
    def phase_rad(self) -> float:
        return cmath.phase(self.value)

    @property
    def phase_deg(self) -> float:
        return math.degrees(cmath.phase(self.value))

    @property
    def gain_db(self) -> float:
        m = abs(self.value)
        return 20.0 * math.log10(m) if m > 0.0 else float("-inf")


def _finite_frequency(x: float, name: str) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError) as exc:
        raise SignalsError(SignalsStatus.INVALID, f"{name} must be a real number") from exc
    if not math.isfinite(v):
        raise SignalsError(SignalsStatus.INVALID, f"{name} must be finite")
    return v


class TransferFunctionZ:
    """Discrete-time LTI transfer function H(z) = sum(b_k * z^-k) / sum(a_k * z^-k).

    Follows standard signal processing convention:
    - b: numerator coefficients [b_0, b_1, ..., b_M] for powers z^-k
    - a: denominator coefficients [a_0, a_1, ..., a_N] for powers z^-k (a_0 != 0)
    """

    def __init__(
        self,
        b: Sequence[Union[float, complex]],
        a: Sequence[Union[float, complex]] = (1.0,),
        fm_hz: Optional[float] = None,
    ) -> None:
        if len(b) == 0:
            raise SignalsError(SignalsStatus.INVALID, "Numerator b cannot be empty")
        if len(a) == 0 or abs(a[0]) < 1e-15:
            raise SignalsError(SignalsStatus.INVALID, "Denominator a cannot be empty and a[0] != 0")

        # Normalize by a[0]
        a0 = complex(a[0])
        self.b = tuple(complex(x) / a0 for x in b)
        self.a = tuple(complex(x) / a0 for x in a)
        self.fm_hz = fm_hz

    @property
    def order_M(self) -> int:
        return len(self.b) - 1

    @property
    def order_N(self) -> int:
        return len(self.a) - 1

    def zeros(self) -> List[complex]:
        """Compute zeros in the z-plane (roots of B(z) * z^max(M,N))."""
        # B(z) = b_0 + b_1 z^-1 + ... + b_M z^-M = (b_0 z^M + ... + b_M) / z^M
        roots_b = find_polynomial_roots(list(self.b))
        # Additional zeros at z=0 if N > M
        if self.order_N > self.order_M:
            roots_b.extend([complex(0.0, 0.0)] * (self.order_N - self.order_M))
        return sorted(roots_b, key=lambda z: (round(z.real, 6), round(z.imag, 6)))

    def poles(self) -> List[complex]:
        """Compute poles in the z-plane (roots of A(z) * z^N)."""
        roots_a = find_polynomial_roots(list(self.a))
        # Additional poles at z=0 if M > N
        if self.order_M > self.order_N:
            roots_a.extend([complex(0.0, 0.0)] * (self.order_M - self.order_N))
        return sorted(roots_a, key=lambda z: (round(z.real, 6), round(z.imag, 6)))

    @property
    def is_stable(self) -> bool:
        """System is BIBO stable if all poles lie strictly inside the unit circle (|p| < 1)."""
        p_list = self.poles()
        if not p_list:
            return True
        return all(abs(p) < (1.0 - 1e-7) for p in p_list)

    @property
    def roc_infimum(self) -> float:
        """Infimum radius for causal Region of Convergence: {z : |z| > R_max}."""
        p_list = self.poles()
        if not p_list:
            return 0.0
        return max(abs(p) for p in p_list)

    @engine_entry
    def evaluate_z(self, z: complex) -> complex:
        """Evaluate H(z) at complex point z."""
        return self._evaluate_z(z)

    def _evaluate_z(self, z: complex) -> complex:
        """:meth:`evaluate_z` without the entry checks, for the engine's own loops."""
        # Horner-like evaluation for negative powers of z
        z_inv = 1.0 / z if abs(z) > 1e-15 else complex(1e15, 0.0)
        num = complex(0.0, 0.0)
        for coeff in reversed(self.b):
            num = num * z_inv + coeff
        den = complex(0.0, 0.0)
        for coeff in reversed(self.a):
            den = den * z_inv + coeff
        if abs(den) < 1e-15:
            return complex(float("inf"), 0.0)
        return num / den

    def parallel(self, other: "TransferFunctionZ") -> "TransferFunctionZ":
        """H1(z) + H2(z) (systems in parallel, outputs added): b = b1*a2 + b2*a1, a = a1*a2."""
        def mul(p, q):
            out = [0.0] * (len(p) + len(q) - 1)
            for i, x in enumerate(p):
                for j, y in enumerate(q):
                    out[i + j] += x * y
            return out

        def add(p, q):
            n = max(len(p), len(q))
            return [(p[i] if i < len(p) else 0.0) + (q[i] if i < len(q) else 0.0) for i in range(n)]

        if not isinstance(other, TransferFunctionZ):
            raise SignalsError(SignalsStatus.INVALID, "parallel needs another TransferFunctionZ")
        b = add(mul(list(self.b), list(other.a)), mul(list(other.b), list(self.a)))
        a = mul(list(self.a), list(other.a))
        return TransferFunctionZ(b=b, a=a, fm_hz=self.fm_hz)

    @engine_entry
    def response_at(self, F: float) -> FrequencyPoint:
        """H(e^{j 2pi F}) at normalized frequency F (cycles/sample)."""
        F = _finite_frequency(F, "F")
        return FrequencyPoint(F, "cycles/sample", self._evaluate_z(cmath.exp(complex(0.0, 2.0 * math.pi * F))))

    @engine_entry
    def modulated_by_cosine(self, F0: float) -> "TransferFunctionZ":
        """System with impulse response h1[n] = h[n] cos(2 pi F0 n).

        H1(z) = (H(z e^{-j2pi F0}) + H(z e^{j2pi F0})) / 2 (each rotation scales
        the k-th coefficient by e^{+-j2pi F0 k}). When 2*F0 is an integer the
        cosine is exactly (+-1)^n and the coefficients are scaled by
        (+-1)^k without doubling the order. Added 2026-12-19 (ES-10).
        """
        F0 = _finite_frequency(F0, "F0")
        twice = 2.0 * F0
        if abs(twice - round(twice)) < 1e-12:
            sign = -1.0 if int(round(twice)) % 2 else 1.0
            b = [c * sign ** k for k, c in enumerate(self.b)]
            a = [c * sign ** k for k, c in enumerate(self.a)]
            return TransferFunctionZ(b=b, a=a, fm_hz=self.fm_hz)

        def rotated(sgn: float) -> "TransferFunctionZ":
            w = [cmath.exp(complex(0.0, sgn * 2.0 * math.pi * F0 * k)) for k in range(max(len(self.b), len(self.a)))]
            return TransferFunctionZ(b=[0.5 * c * w[k] for k, c in enumerate(self.b)],
                                     a=[c * w[k] for k, c in enumerate(self.a)], fm_hz=self.fm_hz)

        out = rotated(1.0).parallel(rotated(-1.0))
        scale = max([abs(c) for c in out.b + out.a] + [1.0])
        if all(abs(c.imag) <= 1e-12 * scale for c in out.b + out.a):
            out = TransferFunctionZ(b=[c.real for c in out.b], a=[c.real for c in out.a], fm_hz=self.fm_hz)
        return out

    def passband_character(self) -> str:
        """'lowpass' if |H(F)| on [0, 0.5] is largest at F=0 and smallest at
        F=0.5, 'highpass' for the reverse, 'other' otherwise (band-pass/stop,
        flat). Uses the exact extrema of ``frequency_response_extrema``."""
        ext = self.frequency_response_extrema()
        # Flat guard: rounding could place max at 0.5 and min at 0 for an
        # all-pass; in the cases tested the tie-breaking already yields
        # 'other' (mutating this guard survives), kept as explicit intent.
        if abs(ext.max_magnitude - ext.min_magnitude) <= 1e-12 * max(ext.max_magnitude, 1.0):
            return "other"
        if ext.max_F == 0.0 and ext.min_F == 0.5:
            return "lowpass"
        if ext.max_F == 0.5 and ext.min_F == 0.0:
            return "highpass"
        return "other"

    @engine_entry
    def response_to_tones(self, tones: Sequence[Tuple[float, float, str]]) -> "ToneResponse":
        """Steady-state output to x[n] = sum A cos(2 pi F n) / A sin(2 pi F n).

        ``tones`` are ``(A, F, 'cos' | 'sin')`` as the statement writes them
        (a constant c is ``(c, 0, 'cos')``). Each tone is an eigenfunction of
        a stable LTI system with real coefficients: the output tone is
        A |H(F)| cos/sin(2 pi F n + arg H(F)). Raises UNSTABLE if the system
        is not BIBO stable (no steady state) and INVALID for complex
        coefficients. Added 2026-12-19 (ES-10).
        """
        if any(abs(c.imag) > 1e-12 for c in self.b + self.a):
            raise SignalsError(SignalsStatus.INVALID, "response_to_tones needs real coefficients")
        if not self.is_stable:
            raise SignalsError(SignalsStatus.UNSTABLE, "no steady state: the system is not BIBO stable")
        out = []
        for A, F, kind in tones:
            if kind not in ("cos", "sin"):
                raise SignalsError(SignalsStatus.INVALID, f"tone kind must be 'cos' or 'sin', got {kind!r}")
            H = self.response_at(F).value
            out.append((float(A) * abs(H), float(F), kind, cmath.phase(H) if abs(H) > 0 else 0.0))
        return ToneResponse(tuple(out))

    @engine_entry
    def mirrored_sum(self, F: float) -> complex:
        """H(F) + H(1 - F): real for a real impulse response (H(1-F) = conj H(F))."""
        F = _finite_frequency(F, "F")
        return self.response_at(F).value + self.response_at(1.0 - F).value

    def response_at_omega(self, omega: float) -> FrequencyPoint:
        """H(e^{j omega}) at digital angular frequency omega (rad/sample)."""
        omega = _finite_frequency(omega, "omega")
        return FrequencyPoint(omega, "rad/sample", self._evaluate_z(cmath.exp(complex(0.0, omega))))

    @engine_entry
    def frequency_response(
        self, num_points: int = 512, whole_circle: bool = False
    ) -> BodePlotData:
        """Calculate frequency response H(e^{j 2pi F}) for F in [0, 0.5] or [-0.5, 0.5]."""
        if num_points <= 1:
            num_points = 512
        if whole_circle:
            f_norm = backend.linspace(-0.5, 0.5, num_points)
        else:
            f_norm = backend.linspace(0.0, 0.5, num_points)

        mag_lin: List[float] = []
        mag_db: List[float] = []
        phase_deg: List[float] = []
        phase_rad: List[float] = []
        freqs_hz = [F_to_f(f, self.fm_hz) for f in f_norm] if self.fm_hz else None

        for F in f_norm:
            w = 2.0 * math.pi * F
            z = cmath.rect(1.0, w)
            h_val = self._evaluate_z(z)
            m = abs(h_val)
            ph = cmath.phase(h_val)
            mag_lin.append(m)
            # Clip dB to prevent log(0)
            db = 20.0 * math.log10(max(m, 1e-12))
            mag_db.append(db)
            phase_rad.append(ph)
            phase_deg.append(math.degrees(ph))

        return BodePlotData(
            freqs_norm=f_norm,
            freqs_hz=freqs_hz,
            mag_linear=mag_lin,
            mag_db=mag_db,
            phase_deg=phase_deg,
            phase_rad=phase_rad,
        )

    def filter(self, x: Sequence[Union[float, complex]]) -> List[Union[float, complex]]:
        """Apply discrete LTI difference equation recursion to input sequence x."""
        require_finite("filter", locals())
        n_pts = len(x)
        is_complex = (
            any(abs(c.imag) > 1e-12 for c in self.b)
            or any(abs(c.imag) > 1e-12 for c in self.a)
            or any(isinstance(v, complex) for v in x)
        )
        len_b = len(self.b)
        len_a = len(self.a)

        if is_complex:
            y_c: List[complex] = [0.0 + 0.0j] * n_pts
            for n in range(n_pts):
                val_c = 0.0 + 0.0j
                for k in range(len_b):
                    if n - k >= 0:
                        val_c += self.b[k] * x[n - k]
                for k in range(1, len_a):
                    if n - k >= 0:
                        val_c -= self.a[k] * y_c[n - k]
                y_c[n] = val_c
            return y_c  # type: ignore[return-value]

        y = [0.0] * n_pts
        for n in range(n_pts):
            val = 0.0
            for k in range(len_b):
                if n - k >= 0:
                    val += self.b[k].real * float(x[n - k])
            for k in range(1, len_a):
                if n - k >= 0:
                    val -= self.a[k].real * y[n - k]
            y[n] = val
        return y

    @engine_entry
    def impulse_response(self, length: int = 64) -> List[float]:
        """Compute first `length` samples of impulse response h[n] = H{delta[n]}."""
        delta = [1.0 if i == 0 else 0.0 for i in range(length)]
        return self.filter(delta)

    def step_response(self, length: int = 64) -> List[float]:
        """Compute first `length` samples of step response s[n] = H{u[n]}."""
        u = [1.0 for _ in range(length)]
        return self.filter(u)

    def pole_zero_plot_data(self, circle_points: int = 128) -> PoleZeroPlotData:
        """Generate structured data for pole-zero constellation plotting."""
        require_finite("pole_zero_plot_data", locals(), positive=("circle_points",))
        p_list = [(p.real, p.imag) for p in self.poles()]
        z_list = [(z.real, z.imag) for z in self.zeros()]
        # Unit circle points
        unit_circ = [
            (math.cos(2.0 * math.pi * k / circle_points), math.sin(2.0 * math.pi * k / circle_points))
            for k in range(circle_points + 1)
        ]
        return PoleZeroPlotData(
            poles=p_list,
            zeros=z_list,
            unit_circle=unit_circ,
            is_stable=self.is_stable,
            roc_infimum=self.roc_infimum,
            domain="z",
        )

    def residues(self) -> ResidueZResult:
        """Compute partial fraction expansion residues and closed-form analytical h[n] formula."""
        return residuez(b=self.b, a=self.a)




    def pole_zero_multiplicity(self) -> PoleZeroMultiplicityReport:
        """Polos/ceros agrupados con multiplicidad y forma polar r·e^{jθ} (SS-4)."""
        return PoleZeroMultiplicityReport(
            poles=_group_roots_with_multiplicity(self.poles()),
            zeros=_group_roots_with_multiplicity(self.zeros()),
        )

    def sum_abs_impulse_response_certified(self, tol: float = 1e-9, max_terms: int = 200000) -> AbsImpulseSumReport:
        """Σ|h[n]| con cota de cola geométrica certificada (SS-5).

        Suma exacta por bloques hasta que la cola estimada (razón
        geométrica entre bloques sucesivos) baja de `tol`. Si algún polo
        está en/sobre el círculo unidad, la suma diverge: se devuelve
        is_stable=False con cotas infinitas.
        """
        require_finite("sum_abs_impulse_response_certified", locals())
        if tol <= 0:
            raise SignalsError(SignalsStatus.INVALID, "tol debe ser > 0")
        poles = self.poles()
        if any(abs(p) >= 1.0 - 1e-12 for p in poles):
            return AbsImpulseSumReport(sum_value=float("inf"), lower_bound=float("inf"), upper_bound=float("inf"), tail_bound=float("inf"), n_terms=0, is_stable=False)
        total = 0
        block = 256
        prev_block_sum = None
        partial = 0.0
        while total < max_terms:
            h = self.impulse_response(total + block)
            block_sum = sum(abs(v) for v in h[total:])
            partial += block_sum
            total += block
            if prev_block_sum is not None and prev_block_sum > 0:
                ratio = block_sum / prev_block_sum
                if ratio < 1.0:
                    tail = block_sum * ratio / (1.0 - ratio)
                    if tail < tol * max(1.0, partial):
                        return AbsImpulseSumReport(sum_value=partial + tail, lower_bound=partial, upper_bound=partial + tail, tail_bound=tail, n_terms=total, is_stable=True)
            prev_block_sum = block_sum
            block *= 2
        # Sin convergencia en el presupuesto: cota superior honesta infinita.
        return AbsImpulseSumReport(sum_value=partial, lower_bound=partial, upper_bound=float("inf"), tail_bound=float("inf"), n_terms=total, is_stable=True)

    def frequency_response_extrema(self) -> FrequencyExtremaReport:
        """Máximo/mínimo exactos de |H(F)| en F∈[0, 0.5] (SS-7).

        |H|² es un cociente de polinomios trigonométricos en cos(ω);
        los extremos interiores son raíces de la derivada (polinomio en
        x=cosω) más los extremos ω=0, π. Solo coeficientes reales.
        """
        # Polinomios algebraicos en x = cos(w): P(x)=|B|², Q(x)=|A|².
        P = _mag2_cos_polynomial(self.b)
        Q = _mag2_cos_polynomial(self.a)
        dP = _poly_derivative_asc(P)
        dQ = _poly_derivative_asc(Q)
        num = _poly_mul_asc(dP, Q)
        den = _poly_mul_asc(P, dQ)
        size = max(len(num), len(den))
        num += [0.0] * (size - len(num))
        den += [0.0] * (size - len(den))
        deriv = [a - b for a, b in zip(num, den)]
        # Quitar ceros iniciales (constante) y finales (grado).
        candidates_F: List[float] = [0.0, 0.5]
        if len(deriv) > 1:
            desc = list(reversed(deriv))
            while desc and abs(desc[0]) < 1e-15:
                desc = desc[1:]
            if len(desc) > 1:
                for root in find_polynomial_roots(desc):
                    if abs(root.imag) < 1e-6 and -1.0 - 1e-9 <= root.real <= 1.0 + 1e-9:
                        x = max(-1.0, min(1.0, root.real))
                        candidates_F.append(math.acos(x) / (2.0 * math.pi))
        best_max = (-1.0, 0.0)
        best_min = (float("inf"), 0.0)
        for F in candidates_F:
            mag = abs(self._evaluate_z(cmath.exp(complex(0.0, 2.0 * math.pi * F))))
            if mag > best_max[0]:
                best_max = (mag, F)
            if mag < best_min[0]:
                best_min = (mag, F)
        return FrequencyExtremaReport(
            max_magnitude=best_max[0], max_F=best_max[1],
            min_magnitude=best_min[0], min_F=best_min[1],
            num_candidates=len(candidates_F),
        )

    def inverse_system_report(self) -> InverseSystemReport:
        """Sistema inverso 1/H(z) con causalidad/estabilidad razonadas (SS-6)."""
        zeros = self.zeros()
        inside = sum(1 for z in zeros if abs(z) < 1.0 - 1e-9)
        on_circle = sum(1 for z in zeros if abs(abs(z) - 1.0) <= 1e-9)
        outside = sum(1 for z in zeros if abs(z) > 1.0 + 1e-9)
        proper_causal = self.order_M <= self.order_N and abs(self.b[0]) > 1e-15
        causal_stable = proper_causal and on_circle == 0 and outside == 0
        if causal_stable:
            desc = "Inverso causal y estable: H es de fase minima (ceros estrictamente dentro del circulo unidad)."
        elif not proper_causal:
            desc = "Causal pero no propio (o b0=0): 1/H necesita adelantos/anticipacion; no es causal."
        elif on_circle > 0:
            desc = "Inverso causal marginalmente inestable: hay ceros sobre el circulo unidad."
        else:
            desc = "Inverso causal inestable: hay ceros fuera del circulo unidad (inverso anticausal estable en su ROC)."
        return InverseSystemReport(
            inverse_b=tuple(float(v.real) if abs(v.imag) < 1e-15 else v for v in self.a),
            inverse_a=tuple(float(v.real) if abs(v.imag) < 1e-15 else v for v in self.b),
            is_proper_causal=proper_causal,
            is_causal_stable=causal_stable,
            zeros_inside=inside,
            zeros_on_unit_circle=on_circle,
            zeros_outside=outside,
            description=desc,
        )

    @classmethod
    def from_frequency_placement(cls, fs_hz: float, pole_freqs_hz: Sequence[float] = (),
                                 zero_freqs_hz: Sequence[float] = (),
                                 pole_radius: float = 0.9) -> "TransferFunctionZ":
        """Pole-zero placement design from frequencies in Hz (real-coefficient H(z)).

        Each zero frequency f puts zeros on the unit circle at angle w = 2 pi f / fs
        (a conjugate pair, or a single real zero at z = 1 for f = 0 and z = -1 for
        f = fs/2) to null that band; each pole frequency puts poles at
        ``pole_radius`` * e^{+-jw} (0 < r < 1 for BIBO stability) to pass it.
        ``pole_radius`` is a free design parameter, not deduced from the data.
        """
        fs = _finite_frequency(fs_hz, "fs_hz")
        r = _finite_frequency(pole_radius, "pole_radius")
        if fs <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "fs_hz must be > 0")
        if not 0.0 < r < 1.0:
            raise SignalsError(SignalsStatus.INVALID, "pole_radius must be in (0, 1) for a stable design")

        def factor(f: float, radius: float) -> List[float]:
            f = _finite_frequency(f, "frequency")
            if not 0.0 <= f <= fs / 2.0:
                raise SignalsError(SignalsStatus.INVALID, "frequencies must lie in [0, fs/2]")
            if f == 0.0:
                return [1.0, -radius]
            if f == fs / 2.0:
                return [1.0, radius]
            w = 2.0 * math.pi * f / fs
            return [1.0, -2.0 * radius * math.cos(w), radius * radius]

        b: List[float] = [1.0]
        a: List[float] = [1.0]
        for f in zero_freqs_hz:
            b = _poly_mul_asc(b, factor(f, 1.0))
        for f in pole_freqs_hz:
            a = _poly_mul_asc(a, factor(f, r))
        return cls(b=b, a=a, fm_hz=fs)

    @classmethod
    def from_poles_zeros(cls, poles: Sequence[complex], zeros: Sequence[complex] = (),
                         gain: float = 1.0, fm_hz: Optional[float] = None) -> "TransferFunctionZ":
        """H(z) = g * prod(1 - z_i z^-1) / prod(1 - p_i z^-1) (coefficients in z^-1).

        Fails closed (INCONSISTENT) when the roots are not closed under
        conjugation, i.e. the expanded coefficients would be complex: silently
        keeping the real part would describe a different system. Added
        2026-12-19 (SIG-GAP-03: the LTI tab expanded the roots itself and kept
        the real parts).
        """
        require_finite("from_poles_zeros", locals())
        g = _finite_frequency(gain, "gain")

        def expand(roots: Sequence[complex]) -> List[float]:
            c: List[complex] = [complex(1.0)]
            for r in roots:
                r = complex(r)
                if not (math.isfinite(r.real) and math.isfinite(r.imag)):
                    raise SignalsError(SignalsStatus.INVALID, "poles and zeros must be finite")
                c = _poly_mul_asc(c, [1.0, -r])
            scale = max(1.0, max(abs(v) for v in c))
            if any(abs(v.imag) > 1e-9 * scale for v in c):
                raise SignalsError(SignalsStatus.INCONSISTENT,
                                   "complex roots must come in conjugate pairs for real coefficients")
            return [v.real for v in c]

        return cls(b=[g * v for v in expand(zeros)], a=expand(poles), fm_hz=fm_hz)

    @classmethod
    @engine_entry
    def second_order_bandpass_iir(cls, fs_hz: float, center_hz: float,
                                  stopbands_hz: Sequence[Tuple[float, float]],
                                  *, pole_radius: float) -> "TransferFunctionZ":
        """Second-order real IIR band-pass by pole-zero placement from band edges.

        Poles: r e^{+-j w_c}, w_c = 2 pi center/fs.  Zeros (two in total, real
        coefficients): a stopband containing 0 Hz gets the real zero z = 1, one
        containing fs/2 the real zero z = -1, and any other stopband needs a
        conjugate pair on the unit circle at its centre.  Raises when the stopbands
        need more than two zeros (a second-order filter cannot null them all).
        ``pole_radius`` is a free design parameter (0 < r < 1) with no default:
        the statement does not fix it, so the caller must state its choice.
        """
        fs = _finite_frequency(fs_hz, "fs_hz")
        if fs <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "fs_hz must be > 0")
        zero_f: List[float] = []
        used = 0
        for lo_f, hi_f in stopbands_hz:
            lo_f = _finite_frequency(lo_f, "stopband edge")
            hi_f = _finite_frequency(hi_f, "stopband edge")
            if not 0.0 <= lo_f <= hi_f <= fs / 2.0:
                raise SignalsError(SignalsStatus.INVALID, "stopbands must satisfy 0 <= lo <= hi <= fs/2")
            if lo_f == 0.0:
                zero_f.append(0.0)
                used += 1
            elif hi_f == fs / 2.0:
                zero_f.append(fs / 2.0)
                used += 1
            else:
                zero_f.append(0.5 * (lo_f + hi_f))
                used += 2
        if used > 2:
            raise SignalsError(SignalsStatus.NOT_FOUND,
                               "these stopbands need more than two zeros: not a second-order design")
        c = _finite_frequency(center_hz, "center_hz")
        if not 0.0 < c < fs / 2.0:
            raise SignalsError(SignalsStatus.INVALID, "center_hz must lie in (0, fs/2)")
        return cls.from_frequency_placement(fs, [c], zero_f, pole_radius)

    @classmethod
    def from_difference_equation(cls, text: str, fm_hz: Optional[float] = None) -> "TransferFunctionZ":
        """Construye H(z) desde una ecuación en diferencias en texto (SS-2).

        Acepta formas como ``y[n] = x[n] + 0.8*y[n-50]`` o
        ``y[n] = 2*x[n] - 0.5*x[n-1] + 0.25*y[n-1]`` (coeficientes
        decimales/científicos, signo y *)*. Los términos avanzados
        (retardo negativo) se rechazan. Devuelve TransferFunctionZ con
        b[k] de x[n-k] y a[k] = -coef_y[k] (a[0]=1).
        """
        if not isinstance(text, str) or "=" not in text:
            raise SignalsError(SignalsStatus.INVALID, "Se espera una ecuacion 'y[n] = ...'")
        lhs, rhs = text.split("=", 1)
        if lhs.replace(" ", "") != "y[n]":
            raise SignalsError(SignalsStatus.INVALID, "El lado izquierdo debe ser y[n]")
        compact = rhs.replace(" ", "").replace("\t", "")
        if not compact:
            raise SignalsError(SignalsStatus.INVALID, "Lado derecho vacio")
        # Escaneo de terminos con signo.
        import re as _re

        term_re = _re.compile(r"([+-]?)(?:(\d+(?:\.\d*)?|\.\d+)(?:[eE]([+-]?\d+))?\*?)?([xy])\[n(?:([+-])(\d+))?\]")
        pos = 0
        b_map: dict[int, float] = {}
        y_map: dict[int, float] = {}
        n_terms = 0
        while pos < len(compact):
            m = term_re.match(compact, pos)
            if not m:
                raise SignalsError(SignalsStatus.INVALID, f"Termino no reconocido en la ecuacion: {compact[pos:pos+24]!r}")
            sign_s, coef_s, exp_s, var, delay_sign, delay_s = m.groups()
            coef = float(coef_s) if coef_s else 1.0
            if exp_s:
                coef *= 10.0 ** int(exp_s)
            if sign_s == "-":
                coef = -coef
            delay = 0
            if delay_s is not None:
                delay = int(delay_s) * (1 if delay_sign == "-" else -1)
                # [n-k] -> retardo k (signo '-' en el corchete); [n+k] -> adelanto -k.
                # La regex captura el signo dentro del corchete: '-' = retardo.
                if delay_sign == "+":
                    delay = -int(delay_s)
            if delay < 0:
                raise SignalsError(SignalsStatus.INVALID, "Terminos avanzados (adelantos) no soportados en TF causal")
            if var == "x":
                b_map[delay] = b_map.get(delay, 0.0) + coef
            else:
                if delay == 0:
                    raise SignalsError(SignalsStatus.INVALID, "y[n] en el lado derecho sin retardo")
                y_map[delay] = y_map.get(delay, 0.0) + coef
            n_terms += 1
            pos = m.end()
        if n_terms == 0 or not b_map:
            raise SignalsError(SignalsStatus.INVALID, "La ecuacion no contiene terminos de entrada x")
        max_b = max(b_map)
        b = [b_map.get(k, 0.0) for k in range(max_b + 1)]
        max_a = max(y_map) if y_map else 0
        a = [1.0] + [-y_map.get(k, 0.0) for k in range(1, max_a + 1)]
        return cls(b=b, a=a, fm_hz=fm_hz)

# ---------------------------------------------------------------------------
# Continuous Transfer Function H(s) = N(s) / D(s)
# ---------------------------------------------------------------------------

class TransferFunctionS:
    """Continuous-time LTI transfer function H(s) = N(s) / D(s).

    - num: numerator coefficients [b_0, b_1, ..., b_M] for descending powers s^M, ..., s^0
    - den: denominator coefficients [a_0, a_1, ..., a_N] for descending powers s^N, ..., s^0
    """

    def __init__(
        self,
        num: Sequence[Union[float, complex]],
        den: Sequence[Union[float, complex]] = (1.0,),
    ) -> None:
        if len(num) == 0:
            raise SignalsError(SignalsStatus.INVALID, "Numerator cannot be empty")
        if len(den) == 0 or abs(den[0]) < 1e-15:
            raise SignalsError(SignalsStatus.INVALID, "Denominator cannot be empty and den[0] != 0")

        a0 = complex(den[0])
        self.num = tuple(complex(x) / a0 for x in num)
        self.den = tuple(complex(x) / a0 for x in den)

    def zeros(self) -> List[complex]:
        return find_polynomial_roots(list(self.num))

    def poles(self) -> List[complex]:
        return find_polynomial_roots(list(self.den))

    @property
    def is_stable(self) -> bool:
        """Continuous system is BIBO stable if all poles lie in Left Half Plane (Re(p) < 0)."""
        p_list = self.poles()
        if not p_list:
            return True
        return all(p.real < -1e-7 for p in p_list)

    @engine_entry
    def evaluate_s(self, s: complex) -> complex:
        """Evaluate H(s) at complex frequency s."""
        num_val = complex(0.0, 0.0)
        for coeff in self.num:
            num_val = num_val * s + coeff
        den_val = complex(0.0, 0.0)
        for coeff in self.den:
            den_val = den_val * s + coeff
        if abs(den_val) < 1e-15:
            return complex(float("inf"), 0.0)
        return num_val / den_val

    @engine_entry
    def response_at_hz(self, f: float) -> FrequencyPoint:
        """H(j 2pi f) at frequency f in Hz."""
        f = _finite_frequency(f, "f")
        return FrequencyPoint(f, "Hz", self.evaluate_s(complex(0.0, 2.0 * math.pi * f)))

    @classmethod
    def from_exponential_impulse(cls, A: float, tau: float) -> "TransferFunctionS":
        """H(s) of h(t) = A e^{-t/tau} u(t): A / (s + 1/tau) (Laplace, ROC Re s > -1/tau).

        Lets a statement that gives the impulse response be transcribed as it is.
        tau must be finite and > 0 (causal, stable exponential).
        """
        a = _finite_frequency(A, "A")
        t = _finite_frequency(tau, "tau")
        if t <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "tau must be > 0")
        return cls(num=[a], den=[1.0, 1.0 / t])

    @classmethod
    def rl_lowpass(cls, R: float, L: float) -> "TransferFunctionS":
        """Series R-L driven by a voltage source, output across R: H(s) = R / (R + s L)."""
        r = _finite_frequency(R, "R")
        l_ = _finite_frequency(L, "L")
        if r <= 0.0 or l_ <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "R and L must be > 0")
        return cls(num=[r], den=[l_, r])

    @classmethod
    def bandpass_from_asymptotes(cls, low_coeff: float, high_coeff: float,
                                 omega_ref: float, mag_at_ref: float) -> "TransferFunctionS":
        """Causal, stable H(s) = K s / (s^2 + a s + b) from magnitude asymptotes.

        Data as a statement gives them: |H(jw)| ~ ``low_coeff`` * w as w -> 0,
        |H(jw)| ~ ``high_coeff`` / w as w -> inf, and |H(j omega_ref)| = ``mag_at_ref``.
        Slope +1 at low frequency forces a single zero at s = 0; slope -1 at high
        frequency forces relative degree 1, so the lowest-order rational form is
        K s / (s^2 + a s + b) (assumption: no extra pole/zero pairs).  Then
        K = high_coeff, b = K / low_coeff and, from the reference point,
        a = sqrt((K w0 / M)^2 - (b - w0^2)^2) / w0, taking a > 0 (stable).
        Raises INVALID when the data admit no such stable system.
        """
        c0 = _finite_frequency(low_coeff, "low_coeff")
        ci = _finite_frequency(high_coeff, "high_coeff")
        w0 = _finite_frequency(omega_ref, "omega_ref")
        m = _finite_frequency(mag_at_ref, "mag_at_ref")
        if c0 <= 0.0 or ci <= 0.0 or w0 <= 0.0 or m <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "asymptote coefficients, omega_ref and mag_at_ref must be > 0")
        k = ci
        b = k / c0
        disc = (k * w0 / m) ** 2 - (b - w0 * w0) ** 2
        if disc <= 0.0:
            raise SignalsError(SignalsStatus.INVALID,
                               "no stable K s/(s^2+a s+b) meets these asymptotes and |H(j omega_ref)|")
        a = math.sqrt(disc) / w0
        return cls(num=[k, 0.0], den=[1.0, a, b])

    @classmethod
    @engine_entry
    def bandpass_from_bode_reading(cls, low_point: Tuple[float, float], high_point: Tuple[float, float],
                                   omega_ref: float, mag_at_ref: float) -> "TransferFunctionS":
        """As :meth:`bandpass_from_asymptotes`, reading the asymptotes as points of a Bode plot.

        ``low_point = (w1, m1)`` lies on the +1-slope asymptote (|H| = c0 w, so
        c0 = m1/w1); ``high_point = (w2, m2)`` on the -1-slope one (|H| = ci/w, so
        ci = m2 w2); ``(omega_ref, mag_at_ref)`` is a point of the true curve.
        """
        w1, m1 = (_finite_frequency(v, "low_point") for v in low_point)
        w2, m2 = (_finite_frequency(v, "high_point") for v in high_point)
        if w1 <= 0.0 or m1 <= 0.0 or w2 <= 0.0 or m2 <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "Bode points must be positive")
        return cls.bandpass_from_asymptotes(m1 / w1, m2 * w2, omega_ref, mag_at_ref)

    @classmethod
    @engine_entry
    def from_straight_line_magnitude(cls, low_gain: float, zero_corners: Sequence[float] = (),
                                     pole_corners: Sequence[float] = ()) -> "TransferFunctionS":
        """Minimum-phase H(s) from a straight-line |H| plot.

        ``low_gain`` is the asymptotic magnitude as w -> 0 (> 0), each corner in
        ``zero_corners`` raises the slope by +1 and each in ``pole_corners`` lowers
        it by 1.  Assumes real LHP zeros/poles and positive DC gain (the plot fixes
        only the magnitude; other sign/RHP choices give the same |H|):
        H(s) = low_gain * prod(s/z + 1) / prod(s/p + 1).
        """
        g = _finite_frequency(low_gain, "low_gain")
        if g <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "low_gain must be > 0")
        # multiply by (s/c + 1) in descending powers of s
        num, den = [g], [1.0]
        for z in zero_corners:
            z = _finite_frequency(z, "zero corner")
            if z <= 0.0:
                raise SignalsError(SignalsStatus.INVALID, "corners must be > 0")
            num = [a + b for a, b in zip([c / z for c in num] + [0.0], [0.0] + num)]
        for p in pole_corners:
            p = _finite_frequency(p, "pole corner")
            if p <= 0.0:
                raise SignalsError(SignalsStatus.INVALID, "corners must be > 0")
            den = [a + b for a, b in zip([c / p for c in den] + [0.0], [0.0] + den)]
        lead = den[0]
        return cls(num=[c / lead for c in num], den=[c / lead for c in den])

    @classmethod
    def from_state_space(cls, A: Sequence[Sequence[float]], B: Sequence[float],
                         C: Sequence[float], D: float = 0.0) -> "TransferFunctionS":
        """SISO G(s) = C (sI - A)^-1 B + D from a state-space model.

        Uses the Faddeev-LeVerrier recursion: det(sI - A) = sum c_k s^k and
        adj(sI - A) = sum_{k=1..n} M_k s^(n-k), with M_1 = I,
        M_k = A M_(k-1) + c_(n-k+1) I, c_(n-k) = -tr(A M_k)/k.  No pole-zero
        cancellation is performed (the order stays n).
        """
        n = len(A)
        if n == 0 or any(len(row) != n for row in A):
            raise SignalsError(SignalsStatus.INVALID, "A must be a non-empty square matrix")
        if len(B) != n or len(C) != n:
            raise SignalsError(SignalsStatus.INVALID, "B and C must have n entries (SISO)")
        Am = [[_finite_frequency(x, "A") for x in row] for row in A]
        Bv = [_finite_frequency(x, "B") for x in B]
        Cv = [_finite_frequency(x, "C") for x in C]
        d = _finite_frequency(D, "D")

        def matmul(X, Y):
            return [[sum(X[i][k] * Y[k][j] for k in range(n)) for j in range(n)] for i in range(n)]

        eye = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
        c = [0.0] * (n + 1)  # c[k] multiplies s^k
        c[n] = 1.0
        Ms = []
        M = eye
        for k in range(1, n + 1):
            if k > 1:
                AM = matmul(Am, M)
                M = [[AM[i][j] + (c[n - k + 1] if i == j else 0.0) for j in range(n)] for i in range(n)]
            Ms.append(M)
            AMk = matmul(Am, M)
            c[n - k] = -sum(AMk[i][i] for i in range(n)) / k
        den = [c[k] for k in range(n, -1, -1)]  # descending
        num = [0.0] * (n + 1)
        for k, Mk in enumerate(Ms, start=1):  # Mk multiplies s^(n-k)
            val = sum(Cv[i] * sum(Mk[i][j] * Bv[j] for j in range(n)) for i in range(n))
            num[k] += val  # index k in descending list <-> power n-k
        num = [x + d * y for x, y in zip(num, den)]
        while len(num) > 1 and abs(num[0]) < 1e-14:
            num.pop(0)
        return cls(num=num, den=den)

    @classmethod
    def first_order_from_gain_tau(cls, static_gain: float, tau: float) -> "TransferFunctionS":
        """G(s) = K / (tau s + 1), written monic: (K/tau) / (s + 1/tau). tau finite and > 0."""
        k = _finite_frequency(static_gain, "static_gain")
        t = _finite_frequency(tau, "tau")
        if t <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "tau must be > 0")
        return cls(num=[k / t], den=[1.0, 1.0 / t])

    @classmethod
    def first_order_from_step(cls, step_amplitude: float, final_value: float,
                              t63: float) -> "TransferFunctionS":
        """Identify G(s) = b / (s + a) from a step response read off a plot.

        A step of height ``step_amplitude`` settles at ``final_value`` and reaches
        63 % of it at ``t63`` (= the time constant): K = final / step, tau = t63.
        """
        u = _finite_frequency(step_amplitude, "step_amplitude")
        if u == 0.0:
            raise SignalsError(SignalsStatus.INVALID, "step_amplitude must be non-zero")
        return cls.first_order_from_gain_tau(_finite_frequency(final_value, "final_value") / u, t63)

    def step_final_value(self, amplitude: float = 1.0) -> float:
        """lim y(t) for a step of the given height: amplitude * H(0) (final value theorem).

        Fails closed when a pole lies on or right of the imaginary axis (the limit
        does not exist or is not given by the theorem).
        """
        a = _finite_frequency(amplitude, "amplitude")
        if any(p.real >= -1e-12 for p in self.poles()):
            raise SignalsError(SignalsStatus.DIVERGENT, "final value theorem needs all poles in Re s < 0")
        h0 = self.evaluate_s(0j)
        return float((a * h0).real)

    # ------------------------------------------------------------------ inverse Laplace
    def _pole_clusters(self, rel_tol: float = 1e-4) -> List[Tuple[complex, int]]:
        """Poles grouped by proximity (numerical roots of a repeated pole spread out)."""
        clusters: List[List[complex]] = []
        for p in self.poles():
            for c in clusters:
                ref = sum(c) / len(c)
                if abs(p - ref) <= rel_tol * max(1.0, abs(ref)) * 10.0:
                    c.append(p)
                    break
            else:
                clusters.append([p])
        return [(sum(c) / len(c), len(c)) for c in clusters]

    def partial_fractions(self) -> List[Tuple[complex, int, complex]]:
        """Partial-fraction expansion of a strictly proper H(s): [(p, j, c)] with
        H(s) = sum c / (s - p)^j. Coefficients come from a linear system on
        sample points (robust to the spread of repeated numerical roots)."""
        num = _trim_leading(list(self.num))
        den = _trim_leading(list(self.den))
        if len(num) >= len(den):
            raise SignalsError(SignalsStatus.INVALID,
                               "inverse Laplace here needs a strictly proper H(s) (no impulses)")
        clusters = self._pole_clusters()
        unknowns = [(p, j) for p, m in clusters for j in range(1, m + 1)]
        n = len(unknowns)
        scale = max([1.0] + [abs(p) for p, _ in clusters])
        pts = [scale * (1.5 + 0.37 * k) * cmath.exp(1j * (0.3 + 2.1 * k)) for k in range(n)]
        A = [[1.0 / (s_k - p) ** j for p, j in unknowns] for s_k in pts]
        rhs = [self.evaluate_s(s_k) for s_k in pts]
        coeffs = _solve_complex(A, rhs)
        return [(p, j, c) for (p, j), c in zip(unknowns, coeffs)]

    def inverse_laplace_at(self, t: float) -> float:
        """h(t) for the right-sided (causal) inverse of a strictly proper H(s):
        sum c t^(j-1)/(j-1)! e^(p t) for t >= 0, 0 for t < 0. Real for real coefficients."""
        tt = _finite_frequency(t, "t")
        if tt < 0.0:
            return 0.0
        total = 0j
        for p, j, c in self.partial_fractions():
            total += c * tt ** (j - 1) / math.factorial(j - 1) * cmath.exp(p * tt)
        return float(total.real)

    # ------------------------------------------------------- differential equations
    @classmethod
    def from_differential_equation(cls, y_coeffs: Sequence[float],
                                   x_coeffs: Sequence[float]) -> "TransferFunctionS":
        """H(s) of sum a_i d^i y/dt^i = sum b_i d^i x/dt^i, coefficients given from
        the highest derivative down (as the statement writes them), zero initial
        conditions: H = (sum b_i s^i) / (sum a_i s^i)."""
        a = [_finite_frequency(c, "y coefficient") for c in y_coeffs]
        b = [_finite_frequency(c, "x coefficient") for c in x_coeffs]
        a = _trim_leading(a)
        if not a:
            raise SignalsError(SignalsStatus.INVALID, "the y side cannot be identically zero")
        return cls(num=b, den=a)

    def response_to(self, input_laplace: "TransferFunctionS") -> "TransferFunctionS":
        """Y(s) = H(s) X(s) for an input given by its Laplace transform (zero state)."""
        num = _poly_mul_asc(list(reversed(self.num)), list(reversed(input_laplace.num)))
        den = _poly_mul_asc(list(reversed(self.den)), list(reversed(input_laplace.den)))
        return TransferFunctionS(num=list(reversed(num)), den=list(reversed(den)))

    def as_differential_equation(self, max_denominator: int = 10**6) -> Tuple[List[int], List[int]]:
        """(y coefficients, x coefficients), highest derivative first, scaled to the
        smallest integers with a positive leading y coefficient.  Raises when a
        coefficient is not (close to) real and rational."""
        from fractions import Fraction
        from math import gcd

        fr = []
        for c in list(self.den) + list(self.num):
            if abs(complex(c).imag) > 1e-12:
                raise SignalsError(SignalsStatus.INVALID, "complex coefficient: no real differential equation")
            f = Fraction(complex(c).real).limit_denominator(max_denominator)
            if abs(float(f) - complex(c).real) > 1e-9 * max(1.0, abs(complex(c).real)):
                raise SignalsError(SignalsStatus.NOT_FOUND, "coefficient is not rational within max_denominator")
            fr.append(f)
        lcm = 1
        for f in fr:
            lcm = lcm * f.denominator // gcd(lcm, f.denominator)
        # The constructor normalizes den[0] = 1, so ints[0] = lcm > 0, and the
        # integers are already coprime: for each prime p | lcm, the coefficient
        # whose denominator carries the highest power of p gives an integer not
        # divisible by p.  No further gcd/sign step is needed.
        ints = [int(f * lcm) for f in fr]
        nd = len(self.den)
        return ints[:nd], ints[nd:]

    # ------------------------------------------------------------------ feedback
    def feedback(self, gain: float = 1.0) -> "TransferFunctionS":
        """Closed loop with gain K in the forward path and unity negative feedback:
        K G / (1 + K G) = K N / (D + K N)."""
        k = _finite_frequency(gain, "gain")
        num = [k * c for c in self.num]
        den = _poly_add_desc(list(self.den), num)
        den = _trim_leading(den)
        if not den or abs(den[0]) < 1e-15:
            raise SignalsError(SignalsStatus.DIVERGENT, "closed loop is degenerate for this gain")
        return TransferFunctionS(num=num, den=den)

    def stable_gain_intervals(self, k_min: float = -1e6, k_max: float = 1e6) -> List[Tuple[float, float]]:
        """Open intervals of K in [k_min, k_max] for which D + K N is Hurwitz (feedback stable).

        Candidates for a change of stability are the K that put a closed-loop root
        on the imaginary axis (K = -D(jw)/N(jw) at the real roots of
        Im[D(jw) conj N(jw)]) and the K that cancel the leading coefficient; each
        open sub-interval is then classified at its midpoint. Fails closed when the
        candidate polynomial is identically zero (e.g. N proportional to D).
        """
        lo = _finite_frequency(k_min, "k_min")
        hi = _finite_frequency(k_max, "k_max")
        if not lo < hi:
            raise SignalsError(SignalsStatus.INVALID, "need k_min < k_max")
        D = list(self.den)
        N = list(self.num)
        n = max(len(D), len(N))
        D = [0.0] * (n - len(D)) + D
        N = [0.0] * (n - len(N)) + N
        cands = set()
        # leading-coefficient cancellation(s)
        if abs(N[0]) > 1e-15:
            cands.add(-D[0].real / N[0].real if isinstance(D[0], complex) else -D[0] / N[0])
        # imaginary-axis crossings
        def jw_poly(c):  # descending in s -> ascending in w with complex coefficients
            deg = len(c) - 1
            return [complex(c[deg - m]) * (1j ** m) for m in range(deg + 1)]
        Dw, Nw = jw_poly(D), [x.conjugate() for x in jw_poly(N)]
        prod = [0j] * (len(Dw) + len(Nw) - 1)
        for i, a in enumerate(Dw):
            for j, b in enumerate(Nw):
                prod[i + j] += a * b
        im = [c.imag for c in prod]
        while im and abs(im[-1]) < 1e-14:
            im.pop()
        if not im:
            raise SignalsError(SignalsStatus.DIVERGENT, "N and D are proportional on the jw axis")
        if len(im) == 1:
            roots_w: List[complex] = []
        else:
            roots_w = find_polynomial_roots(list(reversed(im)))
        for w in roots_w:
            if abs(w.imag) > 1e-7 * max(1.0, abs(w)):
                continue
            s_ = complex(0.0, w.real)
            nv = sum(c * s_ ** (n - 1 - i) for i, c in enumerate(N))
            if abs(nv) < 1e-12:
                continue
            dv = sum(c * s_ ** (n - 1 - i) for i, c in enumerate(D))
            kc = -dv / nv
            if abs(kc.imag) <= 1e-7 * max(1.0, abs(kc)):
                cands.add(kc.real)
        pts = sorted({lo, hi} | {c for c in cands if lo < c < hi})

        def stable(k: float) -> bool:
            ch = _trim_leading([d + k * m for d, m in zip(D, N)])
            if len(ch) < n or abs(ch[0]) < 1e-12:
                return False  # order drop: a root escaped to infinity
            if len(ch) == 1:
                return True
            return all(r.real < -1e-9 for r in find_polynomial_roots(ch))

        out: List[Tuple[float, float]] = []
        for a_, b_ in zip(pts[:-1], pts[1:]):
            if stable(0.5 * (a_ + b_)):
                if out and abs(out[-1][1] - a_) < 1e-15:
                    out[-1] = (out[-1][0], b_)
                else:
                    out.append((a_, b_))
        return out

    def half_power_hz(self) -> float:
        """f_3dB: lowest f > 0 with |H|^2 = |H(0)|^2 / 2 (drop of 10*log10(2) dB)."""
        return self.cutoff_hz(drop_db=10.0 * math.log10(2.0))

    @fail_closed
    def cutoff_hz(self, drop_db: float = 3.0, f_max_hz: float = 1e12) -> float:
        """Lowest f > 0 (Hz) where |H(j2pi f)| falls drop_db below |H(0)|.

        drop_db=3 gives the half-power frequency; drop_db=60 the "1000 times
        below the maximum" frequency of a lowpass. Located by a log-spaced scan
        for the first sample at or below the level, then bisection inside that
        interval (relative precision ~1e-12). Fails closed (raises) when |H(0)| is
        zero or infinite, or when the level is not reached below f_max_hz.
        """
        require_finite("cutoff_hz", locals())
        d = _finite_frequency(drop_db, "drop_db")
        if d <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "drop_db must be > 0")
        ref = abs(self.evaluate_s(0j))
        if not math.isfinite(ref) or ref == 0.0:
            raise SignalsError(SignalsStatus.INVALID, "cutoff needs a finite, non-zero |H(0)|")
        level = ref * 10.0 ** (-d / 20.0)

        def mag(f: float) -> float:
            return abs(self.evaluate_s(complex(0.0, 2.0 * math.pi * f)))

        f_lo_scan = 1e-12
        steps_per_decade = 200
        n_steps = int(math.ceil(math.log10(f_max_hz / f_lo_scan) * steps_per_decade))
        prev = f_lo_scan
        if mag(prev) <= level:
            raise SignalsError(SignalsStatus.INVALID, "level already reached at the lowest scanned frequency")
        for i in range(1, n_steps + 1):
            f = f_lo_scan * 10.0 ** (i / steps_per_decade)
            if mag(f) <= level:
                lo, hi = prev, f
                for _ in range(200):
                    mid = 0.5 * (lo + hi)
                    if mag(mid) <= level:
                        hi = mid
                    else:
                        lo = mid
                    if hi - lo <= 1e-13 * hi:
                        break
                return 0.5 * (lo + hi)
            prev = f
        raise SignalsError(SignalsStatus.INVALID, f"|H| does not drop {d} dB below f_max_hz={f_max_hz}")

    def response_at_omega(self, omega: float) -> FrequencyPoint:
        """H(j omega) at angular frequency omega in rad/s."""
        omega = _finite_frequency(omega, "omega")
        return FrequencyPoint(omega, "rad/s", self.evaluate_s(complex(0.0, omega)))

    @fail_closed
    def frequency_response(
        self, omega_min: float = 0.1, omega_max: float = 1000.0, num_points: int = 500
    ) -> BodePlotData:
        """Calculate continuous Bode plot data over logarithmic frequency grid."""
        require_finite("frequency_response", locals())
        if omega_min <= 0 or omega_max <= omega_min:
            raise SignalsError(SignalsStatus.INVALID, "omega_min must be > 0 and omega_max > omega_min")

        log_min = math.log10(omega_min)
        log_max = math.log10(omega_max)
        log_omegas = backend.linspace(log_min, log_max, num_points)
        omegas = [10.0 ** x for x in log_omegas]
        freqs_hz = [w / (2.0 * math.pi) for w in omegas]

        mag_lin: List[float] = []
        mag_db: List[float] = []
        phase_deg: List[float] = []
        phase_rad: List[float] = []

        for w in omegas:
            s = complex(0.0, w)
            h_val = self.evaluate_s(s)
            m = abs(h_val)
            ph = cmath.phase(h_val)
            mag_lin.append(m)
            mag_db.append(20.0 * math.log10(max(m, 1e-12)))
            phase_rad.append(ph)
            phase_deg.append(math.degrees(ph))

        return BodePlotData(
            freqs_norm=[w / (2.0 * math.pi) for w in omegas],
            freqs_hz=freqs_hz,
            mag_linear=mag_lin,
            mag_db=mag_db,
            phase_deg=phase_deg,
            phase_rad=phase_rad,
        )


# ---------------------------------------------------------------------------
# Fourier Series Decomposition
# ---------------------------------------------------------------------------

@engine_entry
def delta_train_response(taps, omega: float) -> complex:
    """H(w) = sum g exp(-j w d) of the continuous impulse train h(t) = sum g delta(t - d).

    ``taps``: iterable of (gain g, delay d in seconds). Echo/multipath channels of
    the statements (e.g. h(t) = delta(t) + delta(t - 2)) are transcribed as taps.
    """
    w = _finite_frequency(omega, "omega")
    total = 0j
    n = 0
    for g, d in taps:
        gg = complex(g)
        dd = _finite_frequency(d, "delay")
        total += gg * cmath.exp(-1j * w * dd)
        n += 1
    if n == 0:
        raise SignalsError(SignalsStatus.INVALID, "at least one tap is required")
    return total


@engine_entry
def fourier_series_t(coeffs, T0: float, dt: float, periods: int = 1):
    """x(t) = sum_k c_k exp(j 2 pi k t / T0) sampled on [0, periods*T0) with step dt.

    ``coeffs``: mapping k -> c_k (give both k and -k for a real signal). Returns an
    analog-model Signal (real when every imaginary part is below 1e-12 max|c_k|).
    """
    from academic_core.domain.signals.model import Axis as _Axis, Signal as _Signal, SignalKind as _Kind
    T = _finite_frequency(T0, "T0")
    h = _finite_frequency(dt, "dt")
    if T <= 0.0 or h <= 0.0:
        raise SignalsError(SignalsStatus.INVALID, "T0 and dt must be > 0")
    if int(periods) != periods or periods <= 0:
        raise SignalsError(SignalsStatus.INVALID, "periods must be a positive integer")
    items = [(int(k), complex(c)) for k, c in dict(coeffs).items()]
    if not items:
        raise SignalsError(SignalsStatus.INVALID, "need at least one coefficient")
    count = int(round(periods * T / h))
    vals = [sum(c * cmath.exp(2j * math.pi * k * (i * h) / T) for k, c in items) for i in range(count)]
    tol = 1e-12 * max(1.0, max(abs(c) for _, c in items))
    out = tuple(v.real for v in vals) if all(abs(v.imag) <= tol for v in vals) else tuple(vals)
    return _Signal(kind=_Kind.ANALOG_MODEL, axis=_Axis(origin=0.0, step=h, count=count, unit="s"),
                   values=out, fm=1.0 / h, name="Fourier series synthesis")


@dataclass(frozen=True)
class FourierSeriesReport:
    """Coefficients and spectral distribution for periodic signal."""

    T0: float
    f0: float
    c_k: List[Tuple[int, complex]]  # harmonic index k, complex coefficient c_k
    harmonic_powers: List[Tuple[int, float]]  # index k, |c_k|^2
    total_power_parseval: float
    dc_component: float

    def relative_magnitude(self, k: int, ref_k: int = 0) -> float:
        """|c_k| / |c_ref_k| (e.g. a1/a0 of a gating train). Raises if c_ref_k is ~0."""
        ck = dict(self.c_k)
        if k not in ck or ref_k not in ck:
            raise SignalsError(SignalsStatus.INVALID, "harmonic not analysed")
        ref = abs(ck[ref_k])
        if ref <= 1e-12:
            raise SignalsError(SignalsStatus.DIVERGENT, "reference coefficient is zero")
        return abs(ck[k]) / ref

    def amplitude(self, k: int) -> float:
        """Amplitude of harmonic k of a real signal: |c_0| for k = 0, 2|c_k| for k >= 1."""
        if int(k) != k or k < 0:
            raise SignalsError(SignalsStatus.INVALID, "k must be an integer >= 0")
        ck = dict(self.c_k)
        if int(k) not in ck:
            raise SignalsError(SignalsStatus.INVALID, "harmonic not analysed")
        return abs(ck[int(k)]) if k == 0 else 2.0 * abs(ck[int(k)])

    def nonzero_harmonics(self, rel_tol: float = 1e-6) -> List[int]:
        """Indices k >= 1 whose |c_k| exceeds ``rel_tol`` times the largest |c_k| (k >= 1)."""
        require_finite("nonzero_harmonics", locals())
        if not rel_tol > 0.0:
            raise SignalsError(SignalsStatus.INVALID, "rel_tol must be > 0")
        pos = [(k, abs(c)) for k, c in self.c_k if k >= 1]
        top = max((m for _, m in pos), default=0.0)
        if top == 0.0:
            return []
        return sorted(k for k, m in pos if m > rel_tol * top)

    def nonzero_harmonic_frequencies_hz(self, rel_tol: float = 1e-6) -> List[float]:
        """k * f0 for every harmonic returned by :meth:`nonzero_harmonics`."""
        require_finite("nonzero_harmonic_frequencies_hz", locals())
        return [k * self.f0 for k in self.nonzero_harmonics(rel_tol)]

    def ft_impulse_weight(self, k: int) -> float:
        """Area 2*pi*|c_k| of the Dirac at w = k*w0 in |X(w)| of the periodic signal."""
        ck = dict(self.c_k)
        if int(k) != k or int(k) not in ck:
            raise SignalsError(SignalsStatus.INVALID, "harmonic not analysed")
        return 2.0 * math.pi * abs(ck[int(k)])

    def through_transfer_function(self, tf) -> "FourierSeriesReport":
        """Series of the output of a continuous LTI system H(s): c_k^y = c_k H(j 2 pi k f0)."""
        new_c = [(k, c * tf.evaluate_s(complex(0.0, 2.0 * math.pi * k * self.f0))) for k, c in self.c_k]
        powers = [(k, abs(c) ** 2) for k, c in new_c]
        return FourierSeriesReport(T0=self.T0, f0=self.f0, c_k=new_c, harmonic_powers=powers,
                                   total_power_parseval=sum(p for _, p in powers),
                                   dc_component=dict(new_c)[0].real if 0 in dict(new_c) else 0.0)

    def through_impulse_response(self, h) -> "FourierSeriesReport":
        """Series of y = x * h for a sampled analog impulse response h (a Signal):
        c_k^y = c_k H(k f0), with H from ``h.fourier_transform_at_hz``."""
        new_c = [(k, c * h.fourier_transform_at_hz(k * self.f0)) for k, c in self.c_k]
        powers = [(k, abs(c) ** 2) for k, c in new_c]
        return FourierSeriesReport(T0=self.T0, f0=self.f0, c_k=new_c, harmonic_powers=powers,
                                   total_power_parseval=sum(p for _, p in powers),
                                   dc_component=dict(new_c)[0].real if 0 in dict(new_c) else 0.0)

    @engine_entry
    def through_impulse_train(self, taps) -> "FourierSeriesReport":
        """Series of y = x * h for h(t) = sum g delta(t - d): c_k^y = c_k H(k w0),
        with H(w) = :func:`delta_train_response`."""
        w0 = 2.0 * math.pi * self.f0
        new_c = [(k, c * delta_train_response(taps, k * w0)) for k, c in self.c_k]
        powers = [(k, abs(c) ** 2) for k, c in new_c]
        return FourierSeriesReport(T0=self.T0, f0=self.f0, c_k=new_c, harmonic_powers=powers,
                                   total_power_parseval=sum(p for _, p in powers),
                                   dc_component=dict(new_c)[0].real if 0 in dict(new_c) else 0.0)

    def power_in_band(self, k_min: int, k_max: int) -> float:
        """Sum of |c_k|^2 for k_min <= |k| <= k_max: the average power left by an ideal
        filter that keeps exactly those harmonics (k_min=0 includes DC).

        Raises if the band asks for harmonics beyond the analysed ones.
        """
        if int(k_min) != k_min or int(k_max) != k_max or k_min < 0 or k_max < k_min:
            raise SignalsError(SignalsStatus.INVALID, "need integers 0 <= k_min <= k_max")
        kmax_avail = max(abs(k) for k, _ in self.harmonic_powers)
        if k_max > kmax_avail:
            raise SignalsError(SignalsStatus.INVALID, f"harmonics analysed only up to |k|={kmax_avail}")
        return sum(p for k, p in self.harmonic_powers if k_min <= abs(k) <= k_max)


class FourierSeriesAnalyzer:
    """Fourier series decomposition of periodic continuous functions."""

    def __init__(self, T0: float) -> None:
        if T0 <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Period T0 must be > 0")
        self.T0 = float(T0)
        self.f0 = 1.0 / self.T0

    def analyze_function(
        self,
        func: Callable[[float], float],
        max_harmonic_K: int = 10,
        quad_points: int = 1000,
        t_start: float = 0.0,
    ) -> FourierSeriesReport:
        """Compute c_k = (1/T0) * int_{t_start}^{t_start+T0} f(t) e^{-j 2pi k f0 t} dt.

        ``t_start`` lets the period be the one the statement writes (e.g. [-pi, pi)),
        so ``func`` only needs to be defined there; the phase reference stays t = 0.
        """
        if max_harmonic_K < 0:
            raise SignalsError(SignalsStatus.INVALID, f"max_harmonic_K debe ser >= 0 (recibido {max_harmonic_K!r})")
        t_start = float(t_start)
        if not math.isfinite(t_start):
            raise SignalsError(SignalsStatus.INVALID, "t_start must be finite")

        dt = self.T0 / quad_points

        if backend.has_numpy:
            import numpy as np  # type: ignore
            t_samples = [t_start + i * dt for i in range(quad_points)]
            f_samples = [func(t) for t in t_samples]
            t_arr = np.asarray(t_samples, dtype=float)
            f_arr = np.asarray(f_samples, dtype=float)
            k_arr = np.arange(-max_harmonic_K, max_harmonic_K + 1, dtype=float)
            phases = -2.0 * math.pi * self.f0 * np.outer(k_arr, t_arr)
            # Matrix multiplication integrates all harmonics simultaneously
            ck_arr = (np.exp(1j * phases) @ f_arr) * (dt / self.T0)
            c_k_list = [(int(k), complex(c)) for k, c in zip(k_arr, ck_arr)]
            powers = [(int(k), float(abs(c) ** 2)) for k, c in zip(k_arr, ck_arr)]
        else:
            t_samples = [t_start + i * dt for i in range(quad_points)]
            f_samples = [func(t) for t in t_samples]
            c_k_list = []
            powers = []
            for k in range(-max_harmonic_K, max_harmonic_K + 1):
                two_pi_k_f0 = 2.0 * math.pi * k * self.f0
                integral = complex(0.0, 0.0)
                for t, val in zip(t_samples, f_samples):
                    integral += val * cmath.exp(-1j * two_pi_k_f0 * t) * dt
                ck = integral / self.T0
                c_k_list.append((k, ck))
                powers.append((k, abs(ck) ** 2))

        total_power = sum(p for _, p in powers)
        c0 = [ck for idx, ck in c_k_list if idx == 0][0].real

        return FourierSeriesReport(
            T0=self.T0,
            f0=self.f0,
            c_k=c_k_list,
            harmonic_powers=powers,
            total_power_parseval=total_power,
            dc_component=c0,
        )

    @engine_entry
    def analyze_signal(self, signal, max_harmonic_K: int = 10) -> FourierSeriesReport:
        """Fourier series of a sampled analog-model signal over its first period.

        The record must start one period's worth of samples: T0 / dt must be an
        integer P and the signal must hold at least P samples; c_k is the
        rectangle (= trapezoid, by periodicity) rule over those P samples, with
        the phase reference at t = 0.
        """
        from academic_core.domain.signals.model import Signal as _Signal, SignalKind as _Kind
        if not isinstance(signal, _Signal) or signal.kind != _Kind.ANALOG_MODEL:
            raise SignalsError(SignalsStatus.INVALID, "analyze_signal needs an analog-model Signal")
        if int(max_harmonic_K) != max_harmonic_K or max_harmonic_K < 0:
            raise SignalsError(SignalsStatus.INVALID, "max_harmonic_K must be an integer >= 0")
        dt = signal.axis.step
        P_real = self.T0 / dt
        P = int(round(P_real))
        if P < 2 or abs(P_real - P) > 1e-6 * max(1.0, P_real):
            raise SignalsError(SignalsStatus.INVALID, "T0 must be an integer number (>= 2) of sampling steps")
        if len(signal.values) < P:
            raise SignalsError(SignalsStatus.INVALID, "the record is shorter than one period")
        vals = [complex(v) for v in signal.values[:P]]
        t0 = signal.axis.origin
        c_k_list = []
        powers = []
        for k in range(-int(max_harmonic_K), int(max_harmonic_K) + 1):
            w = -2j * math.pi * k * self.f0
            ck = sum(v * cmath.exp(w * (t0 + i * dt)) for i, v in enumerate(vals)) / P
            c_k_list.append((k, ck))
            powers.append((k, abs(ck) ** 2))
        c0 = dict(c_k_list)[0].real
        return FourierSeriesReport(
            T0=self.T0,
            f0=self.f0,
            c_k=c_k_list,
            harmonic_powers=powers,
            total_power_parseval=sum(p for _, p in powers),
            dc_component=c0,
        )

    @engine_entry
    def synthesize(
        self, report: FourierSeriesReport, t_points: Sequence[float]
    ) -> List[float]:
        """Reconstruct truncated Fourier series approximation x_hat(t) = sum c_k * e^{j 2pi k f0 t}."""
        result = []
        two_pi_f0 = 2.0 * math.pi * report.f0
        for t in t_points:
            val = complex(0.0, 0.0)
            for k, ck in report.c_k:
                val += ck * cmath.exp(1j * (k * two_pi_f0 * t))
            result.append(val.real)
        return result


# ---------------------------------------------------------------------------
# Partial Fraction Expansion (Residues) for Z-domain: residuez
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ResidueZResult:
    """Partial fraction expansion of H(z) = B(z) / A(z).

    H(z) = sum_{k} r_k / (1 - p_k * z^-1) + sum_{j} direct_terms[j] * z^-j.
    """

    residues: List[complex]
    poles: List[complex]
    direct_terms: List[float]
    formula_text: str
    is_stable: bool


def residuez(
    b: Sequence[Union[float, complex]],
    a: Sequence[Union[float, complex]],
) -> ResidueZResult:
    """Compute partial fraction expansion of H(z) = B(z) / A(z) in powers of z^-1.

    Returns residues r, poles p, direct polynomial terms k, and analytical closed-form h[n] formula.
    """
    require_finite("residuez", locals())
    if len(b) == 0 or len(a) == 0:
        raise SignalsError(SignalsStatus.INVALID, "b and a cannot be empty")
    a0 = complex(a[0])
    if abs(a0) < 1e-15:
        raise SignalsError(SignalsStatus.INVALID, "a[0] cannot be zero")

    b_norm = [complex(x) / a0 for x in b]
    a_norm = [complex(x) / a0 for x in a]

    poles = find_polynomial_roots(a_norm)
    n_poles = len(poles)

    direct_terms: List[float] = []
    rem_b = list(b_norm)

    if len(b_norm) >= len(a_norm):
        deg_diff = len(b_norm) - len(a_norm)
        direct_terms = [0.0] * (deg_diff + 1)
        for i in range(deg_diff + 1):
            factor = rem_b[i] / a_norm[0]
            direct_terms[i] = factor.real
            for j in range(len(a_norm)):
                rem_b[i + j] -= factor * a_norm[j]
        rem_b = rem_b[deg_diff + 1 :]

    while len(rem_b) < n_poles:
        rem_b.append(complex(0.0, 0.0))

    residues: List[complex] = []
    for i, p_i in enumerate(poles):
        if abs(p_i) < 1e-12:
            residues.append(complex(0.0, 0.0))
            continue

        num_at_p = complex(0.0, 0.0)
        p_inv = 1.0 / p_i
        for k_idx, bk in enumerate(rem_b):
            num_at_p += bk * (p_inv ** k_idx)

        denom_at_p = complex(1.0, 0.0)
        for j, p_j in enumerate(poles):
            if i != j:
                denom_at_p *= (1.0 - p_j * p_inv)

        if abs(denom_at_p) > 1e-15:
            r_i = num_at_p / denom_at_p
        else:
            # Handle pole multiplicity/clustering via tiny perturbation
            p_pert = p_i * (1.0 + 1e-6)
            p_pert_inv = 1.0 / p_pert
            num_pert = sum(bk * (p_pert_inv ** k_idx) for k_idx, bk in enumerate(rem_b))
            denom_pert = complex(1.0, 0.0)
            for j, p_j in enumerate(poles):
                if i != j:
                    denom_pert *= (1.0 - p_j * p_pert_inv)
            r_i = num_pert / denom_pert if abs(denom_pert) > 1e-15 else complex(0.0, 0.0)
        residues.append(r_i)

    formula_parts: List[str] = []

    def _add_term(term_str: str, is_negative: bool = False) -> None:
        if not formula_parts:
            formula_parts.append(f"-{term_str}" if is_negative else term_str)
        else:
            formula_parts.append(f" - {term_str}" if is_negative else f" + {term_str}")

    for j, k_val in enumerate(direct_terms):
        if abs(k_val) > 1e-6:
            tag = "delta[n]" if j == 0 else f"delta[n - {j}]"
            _add_term(f"{abs(k_val):.4f} * {tag}", is_negative=(k_val < 0))

    visited = set()
    for i, (p, r) in enumerate(zip(poles, residues)):
        if i in visited:
            continue
        if abs(r) < 1e-6:
            continue
        conj_idx = None
        for j in range(i + 1, len(poles)):
            if j not in visited and abs(poles[j] - p.conjugate()) < 1e-5 and abs(residues[j] - r.conjugate()) < 1e-5:
                conj_idx = j
                break

        if conj_idx is not None and abs(p.imag) > 1e-5:
            visited.add(i)
            visited.add(conj_idx)
            A_r = 2.0 * abs(r)
            r_pole = abs(p)
            theta = cmath.phase(p)
            phi = cmath.phase(r)
            phi_str = f" + {phi:.4f}" if phi >= 0 else f" - {abs(phi):.4f}"
            _add_term(
                f"{A_r:.4f} * ({r_pole:.4f})^n * cos({theta:.4f} * n{phi_str}) * u[n]",
                is_negative=False,
            )
        else:
            visited.add(i)
            if abs(r.imag) < 1e-5:
                r_val = r.real
                p_val = p.real
                _add_term(
                    f"{abs(r_val):.4f} * ({p_val:.4f})^n * u[n]",
                    is_negative=(r_val < 0),
                )
            else:
                _add_term(
                    f"({r.real:.4f} + {r.imag:.4f}j) * ({p.real:.4f} + {p.imag:.4f}j)^n * u[n]",
                    is_negative=False,
                )

    formula_str = "h[n] = " + "".join(formula_parts) if formula_parts else "h[n] = 0"
    is_stable = all(abs(p) < (1.0 - 1e-7) for p in poles)

    return ResidueZResult(
        residues=residues,
        poles=poles,
        direct_terms=direct_terms,
        formula_text=formula_str,
        is_stable=is_stable,
    )


@fail_closed
def fourier_coeffs_closed_form(
    kind: str,
    period: float,
    num_harmonics: int,
    amplitude: float = 1.0,
    tau: Optional[float] = None,
) -> dict:
    """Coeficientes exponenciales c_k (k=-K..K) en forma cerrada (SS-9).

    Definiciones por periodo (w0 = 2pi/T):
    - ``rect_pulse``: x=A en |t|<tau (mod T), 0 fuera.
      c_k = A*(2*tau/T)*sinc(2*k*tau/T), sinc(x)=sin(pi*x)/(pi*x).
    - ``triangular``: onda triangular par de pico A en t=0 y -A en t=T/2.
      c_k = 0 si k par; c_k = 4A/(pi^2 k^2) (real, positivo) si k impar.
    - ``sawtooth``: rampa 0..A en [0,T). c_0=A/2; c_k = j*A/(2*pi*k) (k!=0).
    - ``exponential``: exp(-t/tau_decay) en [0,T) con tau_decay=tau (s).
      c_k = (1/T)*(1-exp(-T/tau_tau))/(1/tau_tau + j*k*w0).
    Devuelve dict {k: c_k} para k=-K..K. Verificado por integracion
    numerica independiente en los tests.
    """
    require_finite("fourier_coeffs_closed_form", locals())
    if period <= 0 or num_harmonics < 0:
        raise SignalsError(SignalsStatus.INVALID, "period > 0 y num_harmonics >= 0 requeridos")
    kind_u = kind.lower().strip()
    w0 = 2.0 * math.pi / period
    out: dict = {}
    for k in range(-num_harmonics, num_harmonics + 1):
        if kind_u == "rect_pulse":
            if tau is None or not (0.0 < tau < period / 2.0):
                raise SignalsError(SignalsStatus.INVALID, "rect_pulse requiere 0 < tau < T/2")
            arg = 2.0 * k * tau / period
            sinc_v = 1.0 if arg == 0.0 else math.sin(math.pi * arg) / (math.pi * arg)
            out[k] = complex(amplitude * (2.0 * tau / period) * sinc_v, 0.0)
        elif kind_u == "triangular":
            if k == 0 or k % 2 == 0:
                out[k] = 0.0j
            else:
                out[k] = complex(4.0 * amplitude / (math.pi ** 2 * k * k), 0.0)
        elif kind_u == "sawtooth":
            if k == 0:
                out[k] = complex(amplitude / 2.0, 0.0)
            else:
                out[k] = complex(0.0, amplitude / (2.0 * math.pi * k))
        elif kind_u == "exponential":
            if tau is None or tau <= 0:
                raise SignalsError(SignalsStatus.INVALID, "exponential requiere tau > 0 (constante de decaimiento)")
            out[k] = (1.0 / period) * (1.0 - math.exp(-period / tau)) / (1.0 / tau + complex(0.0, k * w0))
        else:
            raise SignalsError(SignalsStatus.INVALID, f"Tipo de señal base desconocido: {kind!r} (rect_pulse, triangular, sawtooth, exponential)")
    return out

def ma1_spectral_factors(constant: float, cos_coeff: float, response_at_pi: Optional[float] = None,
                         tol: float = 1e-9) -> List[Tuple[float, float]]:
    """Real first-order FIR factors b0 + b1 e^{-jW} of S(W) = constant + cos_coeff cos(W).

    |H|^2 = b0^2 + b1^2 + 2 b0 b1 cos W, so b0^2 + b1^2 = constant and
    2 b0 b1 = cos_coeff. Returns the real solutions with b0 > 0 (minimum and
    maximum phase), optionally only those with H(pi) = b0 - b1 = response_at_pi.
    Empty when S is not a valid (non-negative) spectrum of that form.
    """
    require_finite("ma1_spectral_factors", locals())
    a = _finite_frequency(constant, "constant")
    c = _finite_frequency(cos_coeff, "cos_coeff")
    # (b0 + b1)^2 = a + c ; (b0 - b1)^2 = a - c
    if a + c < -tol or a - c < -tol:
        return []
    sp = math.sqrt(max(a + c, 0.0))
    sm = math.sqrt(max(a - c, 0.0))
    sols = set()
    for p_ in (sp, -sp):
        for m_ in (sm, -sm):
            b0, b1 = (p_ + m_) / 2.0, (p_ - m_) / 2.0
            if b0 > tol:
                sols.add((round(b0, 12), round(b1, 12)))
    out = sorted(sols, reverse=True)
    if response_at_pi is not None:
        r = _finite_frequency(response_at_pi, "response_at_pi")
        out = [(b0, b1) for b0, b1 in out if abs((b0 - b1) - r) <= 1e-9 * max(1.0, abs(r))]
    return out
