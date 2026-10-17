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

from academic_core.domain.engineering.signals.backend import backend
from academic_core.domain.engineering.signals.conv import F_to_f, f_to_F, mag_to_db
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus


# ---------------------------------------------------------------------------
# Polynomial Root Finding (Pure Python with backend fallback)
# ---------------------------------------------------------------------------

def find_polynomial_roots(
    coeffs: Sequence[Union[float, complex]]
) -> List[complex]:
    """Find all complex roots of polynomial P(x) = c[0]*x^n + ... + c[n].

    Uses NumPy if available, with an exact Durand-Kerner iterative fallback.
    """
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

    def evaluate_z(self, z: complex) -> complex:
        """Evaluate H(z) at complex point z."""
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
            h_val = self.evaluate_z(z)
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

    def frequency_response(
        self, omega_min: float = 0.1, omega_max: float = 1000.0, num_points: int = 500
    ) -> BodePlotData:
        """Calculate continuous Bode plot data over logarithmic frequency grid."""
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

@dataclass(frozen=True)
class FourierSeriesReport:
    """Coefficients and spectral distribution for periodic signal."""

    T0: float
    f0: float
    c_k: List[Tuple[int, complex]]  # harmonic index k, complex coefficient c_k
    harmonic_powers: List[Tuple[int, float]]  # index k, |c_k|^2
    total_power_parseval: float
    dc_component: float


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
    ) -> FourierSeriesReport:
        """Compute complex Fourier coefficients c_k = (1/T0) * int_0^T0 f(t) * e^{-j 2pi k f0 t} dt."""
        if max_harmonic_K < 0:
            max_harmonic_K = 0

        dt = self.T0 / quad_points

        if backend.has_numpy:
            import numpy as np  # type: ignore
            t_samples = [i * dt for i in range(quad_points)]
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
            t_samples = [i * dt for i in range(quad_points)]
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

