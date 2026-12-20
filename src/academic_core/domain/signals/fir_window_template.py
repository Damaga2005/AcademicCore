"""Window-method FIR design that meets a filter template (SS-16, Topic 10).

``design_fir_window(template)`` takes its length from the Parks-McClellan
(Herrmann) estimate, which is the length of an *equiripple* filter: a
windowed filter of that length does not, in general, meet the template (at
the SignalsLab defaults Fp = 0.15, Fa = 0.25, αp = 0.5 dB, αa = 40 dB, a
Hamming filter of the PM length L = 15 reaches -15.6 dB in the stop band).
Found by the stimulus-outcome audit of 2026-12-20 (fourth pass).

This module picks the length the way the window method is taught: the
starting length comes from the window's transition width ΔF·L ≈ k
(rectangular 0.9, Hann 3.1, Hamming 3.3, Blackman 5.5; Kaiser from Kaiser's
formula), the window must reach the stop-band attenuation (rectangular 21,
Hann 44, Hamming 53, Blackman 74 dB; usual window-method tables), and the
designed response is then measured on a dense grid. The length grows (in
steps of 2, keeping Type I) until the measured ripples meet δp and δa. It
fails closed when the window cannot reach αa or no length up to ``max_taps``
meets the template.

Template criterion (the same as ``find_minimal_parks_mcclellan_length``):
| |H(F)| - 1 | <= δp in the pass band and |H(F)| <= δa in the stop band.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.fir_design import FIRDesignResult, design_fir_window
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.windows import WindowKind

#: window -> (transition width ΔF·L, minimum stop-band attenuation in dB)
WINDOW_DESIGN_TABLE: Dict[WindowKind, Tuple[float, float]] = {
    WindowKind.RECTANGULAR: (0.9, 21.0),
    WindowKind.HANN: (3.1, 44.0),
    WindowKind.HAMMING: (3.3, 53.0),
    WindowKind.BLACKMAN: (5.5, 74.0),
}


@dataclass(frozen=True)
class WindowTemplateDesign:
    """A window-method FIR that meets the template, with the measured ripples."""

    design: FIRDesignResult
    window_kind: WindowKind
    beta: Optional[float]
    start_length: int
    passband_error: float      # max | |H| - 1 | over the pass band (measured)
    stopband_level: float      # max |H| over the stop band (measured)
    delta_p: float
    delta_a: float

    @property
    def meets_template(self) -> bool:
        return self.passband_error <= self.delta_p and self.stopband_level <= self.delta_a

    @property
    def stopband_attenuation_db(self) -> float:
        return -20.0 * math.log10(self.stopband_level) if self.stopband_level > 0 else math.inf


def kaiser_beta(attenuation_db: float) -> float:
    """Kaiser's empirical β for a stop-band attenuation A (dB)."""
    A = attenuation_db
    if A > 50.0:
        return 0.1102 * (A - 8.7)
    if A >= 21.0:
        return 0.5842 * (A - 21.0) ** 0.4 + 0.07886 * (A - 21.0)
    return 0.0


def _magnitude(b, F: float) -> float:
    re = sum(c * math.cos(2.0 * math.pi * F * n) for n, c in enumerate(b))
    im = sum(c * math.sin(2.0 * math.pi * F * n) for n, c in enumerate(b))
    return math.hypot(re, im)


def measure_template_errors(b, template: FilterTemplate, points: int = 1024) -> Tuple[float, float]:
    """(max | |H|-1 | in the pass band, max |H| in the stop band) on a dense grid."""
    lo_type = template.filter_type == FilterType.LOWPASS
    pass_band = (0.0, template.Fp) if lo_type else (template.Fp, 0.5)
    stop_band = (template.Fa, 0.5) if lo_type else (0.0, template.Fa)

    def grid(a, z):
        return [a + (z - a) * k / (points - 1) for k in range(points)]
    p_err = max(abs(_magnitude(b, F) - 1.0) for F in grid(*pass_band))
    s_lvl = max(_magnitude(b, F) for F in grid(*stop_band))
    return p_err, s_lvl


def design_fir_window_for_template(template: FilterTemplate, window_kind: WindowKind = WindowKind.HAMMING,
                                   max_taps: int = 1025, grid_points: int = 1024) -> WindowTemplateDesign:
    """Shortest odd-length window-method FIR (from the window's table length
    upwards) whose measured ripples meet ``template``. Low-pass and high-pass."""
    if template.filter_type not in (FilterType.LOWPASS, FilterType.HIGHPASS):
        raise SignalsError(SignalsStatus.INVALID, "Método de ventanas con plantilla: solo paso bajo o paso alto")
    dF = abs(template.Fa - template.Fp)
    if not (dF > 0.0):
        raise SignalsError(SignalsStatus.INVALID, "La banda de transición |Fa - Fp| debe ser > 0")
    need_db = -20.0 * math.log10(min(template.delta_p, template.delta_a))
    beta = None
    if window_kind == WindowKind.KAISER:
        beta = kaiser_beta(need_db)
        L = int(math.ceil((need_db - 8.0) / (2.285 * 2.0 * math.pi * dF))) + 1
    elif window_kind in WINDOW_DESIGN_TABLE:
        k, att = WINDOW_DESIGN_TABLE[window_kind]
        if att < need_db:
            raise SignalsError(
                SignalsStatus.INVALID,
                f"La ventana {window_kind.value} alcanza unos {att:.0f} dB; la plantilla pide {need_db:.1f} dB "
                "(rizado mínimo de δp y δa): elige otra ventana",
            )
        L = int(math.ceil(k / dF))
    else:
        L = int(math.ceil(WINDOW_DESIGN_TABLE[WindowKind.RECTANGULAR][0] / dF))
    L = max(3, L)
    if L % 2 == 0:
        L += 1
    start = L
    cutoff = (template.Fp + template.Fa) / 2.0
    while L <= max_taps:
        res = design_fir_window(cutoff, L, window_kind, template.filter_type, beta if beta is not None else 5.0)
        p_err, s_lvl = measure_template_errors(res.b_coefficients, template, grid_points)
        if p_err <= template.delta_p and s_lvl <= template.delta_a:
            return WindowTemplateDesign(res, window_kind, beta, start, p_err, s_lvl, template.delta_p, template.delta_a)
        L += 2
    raise SignalsError(SignalsStatus.INVALID,
                       f"Ninguna longitud <= {max_taps} con la ventana {window_kind.value} cumple la plantilla")
