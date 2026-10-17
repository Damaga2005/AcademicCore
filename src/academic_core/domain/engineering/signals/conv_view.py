"""Convolution visualization and analysis module (SS-2, SS-3, SS-14).

Handles support tracking, transient/permanent regime analysis,
and circular vs linear convolution overlap detection.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

from academic_core.domain.engineering.signals.backend import backend
from academic_core.domain.engineering.signals.conv import linear_conv_bounds
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind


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


def exponential_step_regimes(a: float, L: int, count: int = 50) -> Tuple[List[float], List[ConvolutionRegime]]:
    """Exact analytical formula for y[n] = (a^n * u[n]) * p_L[n].

    For 0 <= n < L: y[n] = (1 - a^{n+1}) / (1 - a)   [Transient]
    For n >= L:     y[n] = (a^{-(L-1)} - a) / (1 - a) * a^n [Permanent]
    """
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


def circular_convolve_discrete(
    x_vals: List[float | complex], h_vals: List[float | complex], N: int
) -> CircularConvResult:
    """Compute N-point circular convolution of two sequences.

    Detects if N >= Lx + Lh - 1 for exact linear match, or if time aliasing occurs.
    """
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
