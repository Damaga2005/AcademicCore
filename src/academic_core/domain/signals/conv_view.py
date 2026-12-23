"""Convolution visualization and analysis module (SS-2, SS-3, SS-14).

Handles support tracking, transient/permanent regime analysis,
and circular vs linear convolution overlap detection.
"""

from __future__ import annotations

from collections.abc import Sequence

from dataclasses import dataclass
from typing import List, Tuple

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import linear_conv_bounds
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Signal, SignalKind
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed


@dataclass(frozen=True)
class ConvolutionRegime:
    """Interval of convolution indicating transient or steady state."""

    start_idx: int
    end_idx: int
    name: str  # 'zero', 'transient', 'permanent', 'decay'
    formula_latex: str


@dataclass(frozen=True)
class DiscreteConvResult:
    """Result of linear discrete convolution with support and regimes."""

    signal: Signal
    n_ini: int
    n_fin: int
    length: int
    regimes: List[ConvolutionRegime]
    sum_y: float
    sum_product_check: bool  # sum(y) == sum(x) * sum(h)

    @property
    def n_axis(self) -> List[int]:
        """Sample indices n_ini, ..., n_fin of the output y[n].

        Added 2026-12-20 (SIG-GAP-03: the convolution tab built this axis as
        ``res.n_ini + k``)."""
        return list(range(self.n_ini, self.n_ini + self.length))


def linear_convolve_discrete(x: Signal, h: Signal) -> DiscreteConvResult:
    """Perform discrete linear convolution with exact support and verification."""
    if x.kind != SignalKind.DIGITAL or h.kind != SignalKind.DIGITAL:
        raise SignalsError(SignalsStatus.INVALID, "Both signals must be DIGITAL")

    n_ini, n_fin, Ly = linear_conv_bounds(
        int(x.axis.origin), x.axis.count, int(h.axis.origin), h.axis.count
    )
    y_sig = x.convolve(h)

    # Verification: sum(y) == sum(x) * sum(h)
    sum_x = sum(x.values)
    sum_h = sum(h.values)
    sum_y = sum(y_sig.values)
    check = abs(sum_y - (sum_x * sum_h)) < 1e-6

    regimes: List[ConvolutionRegime] = []
    # Identify basic overlap regimes if x and h are positive pulses
    if x.axis.count > 0 and h.axis.count > 0:
        L_min = min(x.axis.count, h.axis.count)
        L_max = max(x.axis.count, h.axis.count)
        # Stage 1: Entrance / partial overlap (only if L_min > 1)
        if L_min > 1:
            regimes.append(
                ConvolutionRegime(
                    start_idx=n_ini,
                    end_idx=n_ini + L_min - 2,
                    name="transient_rise",
                    formula_latex=r"0 \le n < L_{\min}-1",
                )
            )
        # Stage 2: Full overlap / plateau
        if L_max >= L_min:
            regimes.append(
                ConvolutionRegime(
                    start_idx=n_ini + L_min - 1,
                    end_idx=n_ini + L_max - 1,
                    name="plateau",
                    formula_latex=r"L_{\min}-1 \le n \le L_{\max}-1",
                )
            )
        # Stage 3: Exit / decay (only if L_min > 1)
        if L_min > 1:
            regimes.append(
                ConvolutionRegime(
                    start_idx=n_ini + L_max,
                    end_idx=n_fin,
                    name="transient_decay",
                    formula_latex=r"L_{\max} \le n < L_x + L_h - 1",
                )
            )

    return DiscreteConvResult(
        signal=y_sig,
        n_ini=n_ini,
        n_fin=n_fin,
        length=Ly,
        regimes=regimes,
        sum_y=float(sum_y.real if isinstance(sum_y, complex) else sum_y),
        sum_product_check=check,
    )


@fail_closed
def exponential_step_regimes(a: float, L: int, count: int = 50) -> Tuple[List[float], List[ConvolutionRegime]]:
    """Exact analytical formula for y[n] = (a^n * u[n]) * p_L[n].

    For 0 <= n < L: y[n] = (1 - a^{n+1}) / (1 - a)   [Transient]
    For n >= L:     y[n] = (a^{-(L-1)} - a) / (1 - a) * a^n [Permanent]
    """
    require_finite("exponential_step_regimes", locals())
    if L <= 0 or count <= 0:
        raise SignalsError(SignalsStatus.INVALID, "L and count must be positive integers")
    if abs(a - 1.0) < 1e-12:
        raise SignalsError(SignalsStatus.INVALID, "a cannot be 1 in exponential formula")

    vals = [0.0] * count
    if abs(a) < 1e-12:
        # a == 0: x[n] = delta[n], so y[n] = delta[n] * p_L[n] = p_L[n]
        for n in range(min(L, count)):
            vals[n] = 1.0
        regimes = [
            ConvolutionRegime(
                start_idx=0,
                end_idx=min(L - 1, count - 1),
                name="transient",
                formula_latex=r"y[n] = p_L[n]",
            )
        ]
        if count > L:
            regimes.append(
                ConvolutionRegime(
                    start_idx=L,
                    end_idx=count - 1,
                    name="permanent",
                    formula_latex=r"y[n] = 0",
                )
            )
        return vals, regimes

    denom = 1.0 - a
    scale_perm = (1.0 - (a ** L)) / denom

    for n in range(count):
        if n < L:
            vals[n] = (1.0 - a ** (n + 1)) / denom
        else:
            vals[n] = scale_perm * (a ** (n - L + 1))

    regimes = [
        ConvolutionRegime(
            start_idx=0,
            end_idx=min(L - 1, count - 1),
            name="transient",
            formula_latex=r"y[n] = \frac{1 - a^{n+1}}{1 - a}",
        ),
    ]
    if count > L:
        regimes.append(
            ConvolutionRegime(
                start_idx=L,
                end_idx=count - 1,
                name="permanent",
                formula_latex=r"y[n] = \frac{a^{-(L-1)} - a}{1 - a} a^n",
            )
        )
    return vals, regimes


@dataclass(frozen=True)
class CircularConvResult:
    """Result of circular convolution and comparison with linear convolution."""

    circular_values: List[float | complex]
    linear_values: List[float | complex]
    N: int
    L_linear: int
    has_aliasing: bool
    aliased_samples_count: int


@fail_closed
def circular_convolve_discrete(
    x_vals: List[float | complex], h_vals: List[float | complex], N: int
) -> CircularConvResult:
    """Compute N-point circular convolution of two sequences.

    Detects if N >= Lx + Lh - 1 for exact linear match, or if time aliasing occurs.
    """
    require_finite("circular_convolve_discrete", locals())
    if N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "N must be > 0")
    Lx = len(x_vals)
    Lh = len(h_vals)
    L_lin = Lx + Lh - 1
    has_aliasing = N < L_lin

    # Linear convolution reference
    y_lin = backend.convolve(x_vals, h_vals)

    # Circular convolution calculation directly
    z_circ: List[float | complex] = [0.0] * N
    for n in range(N):
        acc: float | complex = 0.0
        for m in range(N):
            xm = x_vals[m] if m < Lx else 0.0
            idx = (n - m) % N
            hm = h_vals[idx] if idx < Lh else 0.0
            acc += xm * hm
        z_circ[n] = acc

    aliased_count = max(0, L_lin - N)

    return CircularConvResult(
        circular_values=z_circ,
        linear_values=y_lin,
        N=N,
        L_linear=L_lin,
        has_aliasing=has_aliasing,
        aliased_samples_count=aliased_count,
    )


@fail_closed
def continuous_convolution_rect_pulses(
    t_points: Sequence[float],
    pulse1: Tuple[float, float, float],
    pulse2: Tuple[float, float, float],
) -> List[float]:
    """Convolución continua exacta de dos pulsos rectangulares (SS-10).

    Cada pulso es (amplitud, inicio, fin). El resultado en t es
    A1*A2 * longitud del solape entre [a1,b1] y [t-b2, t-a2]: forma
    trapezoidal/triangular por tramos, exacta en cada t (sin integración
    numérica). Soporte: [a1+a2, b1+b2].
    """
    require_finite("continuous_convolution_rect_pulses", locals(), nonempty=("pulse1", "pulse2"))
    a1_amp, a1, b1 = (float(pulse1[0]), float(pulse1[1]), float(pulse1[2]))
    a2_amp, a2, b2 = (float(pulse2[0]), float(pulse2[1]), float(pulse2[2]))
    if not (a1 < b1 and a2 < b2):
        raise SignalsError(SignalsStatus.INVALID, "Cada pulso requiere inicio < fin")
    out: List[float] = []
    for t in t_points:
        lo = max(a1, float(t) - b2)
        hi = min(b1, float(t) - a2)
        overlap = max(0.0, hi - lo)
        out.append(a1_amp * a2_amp * overlap)
    return out


@fail_closed
def periodic_rect_autocorrelation(
    tau_points: Sequence[float],
    period: float,
    width: float,
    amplitude: float = 1.0,
) -> List[float]:
    """Autocorrelación periódica de un tren de pulsos rectangulares (SS-10).

    x(t) = A en |t| < width/2 (mod T), 0 fuera. R(τ) = (A²/T) * longitud
    de solape circular del pulso consigo desplazado τ: triangular en
    τ∈[-width, width] (módulo T), con copias en τ±T.
    """
    require_finite("periodic_rect_autocorrelation", locals())
    if period <= 0 or not (0.0 < width <= period):
        raise SignalsError(SignalsStatus.INVALID, "Se requiere 0 < width <= period")
    out: List[float] = []
    for tau in tau_points:
        total_overlap = 0.0
        for shift in (-period, 0.0, period):
            # Pulso en [-width/2, width/2]; desplazado: [shift-width/2, shift+width/2].
            # Solape con tau + [-width/2, width/2] -> intervalo [tau-width/2, tau+width/2].
            lo = max(-width / 2.0, float(tau) - width / 2.0 + shift)
            hi = min(width / 2.0, float(tau) + width / 2.0 + shift)
            total_overlap += max(0.0, hi - lo)
        out.append(amplitude * amplitude * total_overlap / period)
    return out

# ---------------------------------------------------------------------------
# Animated convolution frames (§19.2 "Convolución animada", SIG-GAP-01,
# 2026-12-18)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ConvolutionFrame:
    """One step ``n`` of y[n] = Σ_k x[k] h[n−k] (the sliding-sum picture).

    ``k`` spans the union of the supports of x[k] and h[n−k]; ``x_k``,
    ``h_flip`` (= h[n−k]) and ``product`` are aligned with it (0 outside each
    support). ``y_partial`` holds y[m] for m = n_ini … n (the output drawn so
    far) and ``y_n`` = Σ product.
    """

    n: int
    k: Tuple[int, ...]
    x_k: Tuple[float, ...]
    h_flip: Tuple[float, ...]
    product: Tuple[float, ...]
    y_n: float
    n_out: Tuple[int, ...]
    y_partial: Tuple[float, ...]
    breakpoints: Tuple[int, ...]  # n where the overlap starts/ends changing regime


def convolution_frames(x_vals: Sequence[float], h_vals: Sequence[float],
                       x_origin: int = 0, h_origin: int = 0) -> List[ConvolutionFrame]:
    """All frames n = n_ini … n_fin of the linear convolution of finite
    real sequences ``x`` (starting at ``x_origin``) and ``h`` (``h_origin``).

    Breakpoints are the n at which an edge of h[n−k] crosses an edge of
    x[k]: n_ini, n_ini + min(Lx, Lh) − 1, n_ini + max(Lx, Lh) − 1, n_fin.
    """
    xs = [float(v) for v in x_vals]
    hs = [float(v) for v in h_vals]
    if not xs or not hs:
        raise SignalsError(SignalsStatus.INVALID, "x y h deben tener al menos una muestra")
    if not all(v == v and abs(v) != float("inf") for v in xs + hs):
        raise SignalsError(SignalsStatus.INVALID, "x y h deben ser finitas")
    lx, lh = len(xs), len(hs)
    n_ini, n_fin, _ = linear_conv_bounds(int(x_origin), lx, int(h_origin), lh)
    bps = tuple(sorted({n_ini, n_ini + min(lx, lh) - 1, n_ini + max(lx, lh) - 1, n_fin}))

    def x_at(k: int) -> float:
        i = k - x_origin
        return xs[i] if 0 <= i < lx else 0.0

    def h_at(m: int) -> float:
        i = m - h_origin
        return hs[i] if 0 <= i < lh else 0.0

    frames: List[ConvolutionFrame] = []
    y_hist: List[float] = []
    for n in range(n_ini, n_fin + 1):
        k_lo = min(x_origin, n - (h_origin + lh - 1))
        k_hi = max(x_origin + lx - 1, n - h_origin)
        ks = tuple(range(k_lo, k_hi + 1))
        xk = tuple(x_at(k) for k in ks)
        hf = tuple(h_at(n - k) for k in ks)
        prod = tuple(a * b for a, b in zip(xk, hf))
        y_n = float(sum(prod))
        y_hist.append(y_n)
        frames.append(ConvolutionFrame(n, ks, xk, hf, prod, y_n,
                                       tuple(range(n_ini, n + 1)), tuple(y_hist), bps))
    return frames
