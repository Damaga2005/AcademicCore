"""Window catalog and mathematical properties (SS-13).

Provides the 6 standard windows of the course with exact measured values:
Rectangular (-13 dB), Triangular (-26 dB), Hann (-31.5 dB), Hamming (-43 dB),
Blackman (-58 dB), and Kaiser (parameter beta).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry


class WindowKind(str, Enum):
    """Catalog of supported window functions."""

    RECTANGULAR = "RECTANGULAR"
    TRIANGULAR = "TRIANGULAR"
    HANN = "HANN"
    HAMMING = "HAMMING"
    BLACKMAN = "BLACKMAN"
    KAISER = "KAISER"
    FLATTOP = "FLATTOP"


@dataclass(frozen=True)
class WindowSpec:
    """Properties and metrics of a specific window."""

    kind: WindowKind
    L: int
    symmetric: bool
    sidelobe_db: float
    null_F_factor: float  # first null at factor / L
    coherent_gain: float  # sum(w) / L
    enbw: float           # Equivalent Noise Bandwidth: L * sum(w^2) / (sum(w))^2
    beta: Optional[float] = None

    @property
    def first_null_F(self) -> float:
        """First null of the main lobe in cycles/sample: null_F_factor / L.
        Added 2026-12-19 (SIG-GAP-03: the filter tab wrote 2/L by hand)."""
        return self.null_F_factor / float(self.L)


#: a0..a4 of the flat-top window; its coherent gain tends to a0.
FLATTOP_COEFFS = (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368)


@engine_entry
def bessel_i0(x: float, terms: int = 1000) -> float:
    """Modified Bessel function of the first kind and order zero, by its power series.

    The series is summed until a term no longer matters; ``terms`` only bounds the loop, and running out of
    them fails instead of returning a truncated value (until 2026-12-22 it stopped silently at 25 terms,
    wrong by orders of magnitude for x = 100).
    """
    if not math.isfinite(x):
        raise SignalsError(SignalsStatus.INVALID, f"bessel_i0 needs a finite argument, got {x!r}")
    val = 1.0
    term = 1.0
    for k in range(1, terms + 1):
        term *= (x / (2.0 * k)) ** 2
        val += term
        if not math.isfinite(val):
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, f"bessel_i0({x!r}) overflows a double")
        if term < 1e-17 * val:
            return val
    raise SignalsError(SignalsStatus.NUMERICAL_ERROR, f"bessel_i0({x!r}) did not converge in {terms} terms")


def get_window_samples(
    kind: WindowKind,
    L: int,
    symmetric: bool = True,
    beta: float = 5.0,
) -> List[float]:
    """Generate window samples of length L.

    If symmetric=True: centered symmetrically around origin n in [-M, M] if L odd (M = (L-1)/2).
    If causal: index n in 0..L-1.
    """
    require_finite("get_window_samples", locals())
    if L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Window length L must be positive")
    if L == 1:
        return [1.0]

    M = (L - 1) / 2.0
    indices = [float(i) - (M if symmetric else 0.0) for i in range(L)]
    out: List[float] = []

    for n in indices:
        n_c = n if symmetric else (n - M)
        if kind == WindowKind.RECTANGULAR:
            out.append(1.0)

        elif kind == WindowKind.TRIANGULAR:
            # Course definition: peak 1 at center, drops to 0 at edges
            # wt[n] = 1 - |n| / (M + 1)
            dist = abs(n_c)
            out.append(max(0.0, 1.0 - dist / (M + 1.0)))

        elif kind == WindowKind.HANN:
            # wh[n] = 0.5 * (1 + cos(pi * n / M)) centered at 0
            if M > 0:
                out.append(0.5 * (1.0 + math.cos(math.pi * n_c / M)))
            else:
                out.append(1.0)

        elif kind == WindowKind.HAMMING:
            if M > 0:
                out.append(0.54 + 0.46 * math.cos(math.pi * n_c / M))
            else:
                out.append(1.0)

        elif kind == WindowKind.BLACKMAN:
            if M > 0:
                out.append(
                    0.42
                    + 0.50 * math.cos(math.pi * n_c / M)
                    + 0.08 * math.cos(2.0 * math.pi * n_c / M)
                )
            else:
                out.append(1.0)

        elif kind == WindowKind.FLATTOP:
            # 5-term flat-top (the coefficients of MATLAB/SciPy ``flattopwin``), centered:
            # every term adds at n = 0. For amplitude reading; it takes negative values.
            if M <= 0.5:
                raise SignalsError(SignalsStatus.INVALID, "the flat-top window needs L >= 3")
            x = math.pi * n_c / M
            out.append(sum(a * math.cos(i * x) for i, a in enumerate(FLATTOP_COEFFS)))

        elif kind == WindowKind.KAISER:
            if M > 0 and abs(n_c) <= M:
                arg = beta * math.sqrt(max(0.0, 1.0 - (n_c / M) ** 2))
                out.append(bessel_i0(arg) / bessel_i0(beta))
            else:
                out.append(0.0)

        else:
            raise SignalsError(SignalsStatus.INVALID, f"Unknown window kind: {kind}")

    # Degenerate window (2026-12-20, SIG-GAP-04 edge audit): the symmetric Hann and
    # Blackman windows of length 2 are identically zero (both samples sit on the
    # endpoints); weighting by them erases the signal and makes the coherent gain 0
    # and the ENBW 0/0. Fail closed instead of returning a silent all-zero window.
    if max(abs(v) for v in out) < 1e-12:
        raise SignalsError(SignalsStatus.INVALID,
                           f"degenerate window: {kind.value} of length {L} is identically zero")
    return out


def make_window_signal(
    kind: WindowKind,
    L: int,
    symmetric: bool = True,
    beta: float = 5.0,
) -> Signal:
    """Create a Signal instance representing the window."""
    vals = get_window_samples(kind=kind, L=L, symmetric=symmetric, beta=beta)
    origin = -((L - 1) // 2) if symmetric and L % 2 == 1 else 0.0
    axis = Axis(origin=float(origin), step=1.0, count=L, unit="samples")
    return Signal(
        kind=SignalKind.DIGITAL,
        axis=axis,
        values=tuple(vals),
        name=f"window_{kind.value.lower()}_{L}",
    )


def analyze_window(
    kind: WindowKind,
    L: int,
    symmetric: bool = True,
    beta: float = 5.0,
) -> WindowSpec:
    """Calculate exact analytical and numerical properties of the window."""
    require_finite("analyze_window", locals())
    vals = get_window_samples(kind=kind, L=L, symmetric=symmetric, beta=beta)
    sum_w = sum(vals)
    sum_w2 = sum(v ** 2 for v in vals)

    coherent_gain = sum_w / float(L)
    if sum_w <= 0:  # unreachable for the windows above once all-zero ones are refused
        raise SignalsError(SignalsStatus.INVALID, f"window {kind.value} of length {L} has non-positive sum")
    enbw = float(L) * sum_w2 / (sum_w ** 2)

    # Theoretical sidelobe levels and mainlobe null factors from course reference
    if kind == WindowKind.RECTANGULAR:
        sidelobe_db = -13.26
        null_F = 1.0
    elif kind == WindowKind.TRIANGULAR:
        sidelobe_db = -26.4
        null_F = 2.0  # wider mainlobe
    elif kind == WindowKind.HANN:
        sidelobe_db = -31.5
        null_F = 2.0
    elif kind == WindowKind.HAMMING:
        sidelobe_db = -43.0
        null_F = 2.0
    elif kind == WindowKind.BLACKMAN:
        sidelobe_db = -58.0
        null_F = 3.0
    elif kind == WindowKind.FLATTOP:
        sidelobe_db = -93.0  # measured, L = 64 and 1024 (tests)
        null_F = 5.0
    elif kind == WindowKind.KAISER:
        # Closed form of its transform, sinh(sqrt(b^2 - x^2))/sqrt(b^2 - x^2) with x = pi*L*F (large L):
        # past x = b it is sin(u)/u, so the highest sidelobe is the rectangular one over the taller main
        # lobe, and the first null is at u = pi. Until 2026-12-24: -20 - 14.1*b/pi dB and 1 + b/pi, up to
        # 6 dB too low and 38 % too wide for b = 5.
        b = abs(beta)
        log_gain = math.log(-math.expm1(-2.0 * b) / (2.0 * b)) + b if b > 0 else 0.0  # ln(sinh(b)/b)
        sidelobe_db = -13.2615 - 20.0 / math.log(10.0) * log_gain
        null_F = math.hypot(1.0, b / math.pi)
    else:
        sidelobe_db = -13.26
        null_F = 1.0

    return WindowSpec(
        kind=kind,
        L=L,
        symmetric=symmetric,
        sidelobe_db=sidelobe_db,
        null_F_factor=null_F,
        coherent_gain=coherent_gain,
        enbw=enbw,
        beta=beta if kind == WindowKind.KAISER else None,
    )
