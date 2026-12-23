# SPDX-License-Identifier: MIT
"""Spectrum, first null and main-lobe width of continuous-time windows written
as in a statement: ``Π(k·t/T)`` or ``Λ(k·t/T)``.

Topic: P5-style window analysis (``w₁ = Π(t/T)``, ``w₂ = Λ(2t/T)``). The window
is built as a symbolic piecewise signal (``symbolic_piecewise``), its Fourier
transform W(f) is integrated symbolically, and the first null is located
numerically on f > 0: local minima of |W(f)| on a grid are refined by golden
section and accepted only when |W| < 1e-9·|W(0)| (a genuine zero, single or
double). The main lobe of these even windows spans (−f₁, f₁): width 2·f₁.

Added 2026-12-20 (SIG-GAP-04, rule-11 rework of ES-31 and ES-32).

Limits: only Π and Λ with argument ``k·t/T`` (centred, unit amplitude); the
null search covers f ≤ ``search_lobes``·k/T and fails closed if no zero is
found there.
"""
from __future__ import annotations

import cmath  # noqa: F401  (lambdify target)
import math
from dataclasses import dataclass

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.symbolic_core import sympy_module
from academic_core.domain.signals.symbolic_piecewise import PiecewiseSignal
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

_KINDS = {"rect": "Π", "Π": "Π", "pi": "Π", "tri": "Λ", "Λ": "Λ", "lambda": "Λ"}


@dataclass(frozen=True)
class ContinuousWindowSpectrum:
    shape: str  # "Π" or "Λ"
    spectrum: object  # W(f), SymPy (generic branch f != 0)
    dc_value: float  # W(0) = area of the window
    first_null_hz: float
    main_lobe_width_hz: float


def _golden_min(fun, a: float, b: float, iters: int = 100) -> float:
    g = (math.sqrt(5.0) - 1.0) / 2.0
    c, d = b - g * (b - a), a + g * (b - a)
    for _ in range(iters):
        if fun(c) < fun(d):
            b = d
        else:
            a = c
        c, d = b - g * (b - a), a + g * (b - a)
    return (a + b) / 2.0


@fail_closed
def continuous_window_spectrum(shape: str, k, T: float, search_lobes: int = 8,
                               points_per_lobe: int = 64) -> ContinuousWindowSpectrum:
    """Window ``shape(k·t/T)`` with ``shape`` Π (``"rect"``) or Λ (``"tri"``), T in s."""
    require_finite("continuous_window_spectrum", locals(), positive=("points_per_lobe", "search_lobes"))
    sp = sympy_module()
    if shape not in _KINDS:
        raise SignalsError(SignalsStatus.INVALID, f"unknown window shape {shape!r}: use Π/rect or Λ/tri")
    name = _KINDS[shape]
    if not (isinstance(T, (int, float)) and math.isfinite(T) and T > 0):
        raise SignalsError(SignalsStatus.INVALID, "T must be a positive finite number of seconds")
    kq = sp.nsimplify(sp.sympify(k), rational=True)
    if not (kq.is_Rational and kq > 0):
        raise SignalsError(SignalsStatus.INVALID, "k must be a positive rational number")
    t, f, Ts = sp.Symbol("t", real=True), sp.Symbol("f", real=True), sp.Symbol("T", positive=True)
    # Π(k t/T): width T/k; Λ(k t/T): half width T/k
    w = (PiecewiseSignal.rect(1, 0, Ts / kq, t, Ts) if name == "Π"
         else PiecewiseSignal.triangle(1, 0, Ts / kq, t, Ts))
    W = sp.simplify(w.fourier_transform(f))
    dc = float(sp.N(w.integral().subs(Ts, T)))
    Wn = sp.lambdify(f, W.subs(Ts, sp.nsimplify(T, rational=True)), "cmath")  # cmath printer rejects Floats

    def mag(x: float) -> float:
        return abs(complex(Wn(x)))

    unit = float(kq) / T  # natural frequency scale k/T
    n = search_lobes * points_per_lobe
    grid = [unit * search_lobes * (i + 0.5) / n for i in range(n)]
    vals = [mag(x) for x in grid]
    step = grid[1] - grid[0]
    for i in range(1, n - 1):
        if vals[i] <= vals[i - 1] and vals[i] <= vals[i + 1]:
            x = _golden_min(mag, grid[i] - step, grid[i] + step)
            if mag(x) < 1e-9 * abs(dc):
                return ContinuousWindowSpectrum(name, W, dc, x, 2.0 * x)
    raise SignalsError(SignalsStatus.NOT_FOUND, f"no spectral null found below {search_lobes}·k/T")
