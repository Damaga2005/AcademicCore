"""Branch gains of a discrete-time FDM multiplex read from a windowed DFT.

Exam pattern (UPC 230913 Segon Parcial 18-12-2024, Ej1.6): several analog
signals are band-limited by an ideal low-pass ``H(f) = Pi(f / W)``, sampled
at ``fm``, each branch is multiplied by its own carrier sequence (``1``,
``B cos(2 pi n/4)``, ``C (-1)^n``...) and summed; the figure shows
``|Y_L[k]|`` (``N``-point DFT of ``y[n] p_L[n]``) and the constants of the
branches are asked.

The engine builds every branch with unit gain from the statement (input
tones, prefilter, carrier as written), evaluates its DFT at the read bins,
attributes each read peak to the only branch that contributes there and
returns ``gain = |Y[k]| / |unit contribution|``.  It fails closed when a peak
gets comparable contributions from several branches (attribution ambiguous),
from none, or when two peaks of one branch disagree, and finally re-synthesises
the whole multiplex with the found gains and checks every read magnitude.

Assumption (documented, not deduced): the DFT magnitude cannot see the sign
of a gain, so gains are reported as magnitudes (the official constants are
positive). The re-synthesis check uses them with positive sign.

Added in the 2026-12-19 rule-11 pass (ES-82).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from .errors import engine_entry

Carrier = Optional[Callable[[int], float]]


@dataclass(frozen=True)
class FdmBranch:
    """One branch of the multiplex as drawn: input tones and carrier.

    ``tones`` are ``(f_hz, amplitude)`` cosines of the analog input;
    ``carrier`` is the sequence multiplying the sampled branch (``None`` = 1,
    i.e. a plain gain block).
    """

    tones: Tuple[Tuple[float, float], ...]
    carrier: Carrier = None


@dataclass(frozen=True)
class FdmGainReading:
    gains: Tuple[Optional[float], ...]  # None: no read peak belongs to the branch
    attribution: Tuple[Tuple[int, int], ...]  # (k, branch index)
    passed_tones_hz: Tuple[Tuple[float, ...], ...]
    steps: Tuple[str, ...]


def _dft_at(seq: Sequence[float], k: int, N: int) -> complex:
    w = -2j * math.pi * k / N
    return sum(v * cmath.exp(w * n) for n, v in enumerate(seq))


def _branch_samples(branch: FdmBranch, cutoff_hz: Optional[float], fm_hz: float, L: int):
    passed = []
    for f, a in branch.tones:
        if cutoff_hz is not None:
            if math.isclose(abs(f), cutoff_hz, rel_tol=1e-12, abs_tol=1e-9):
                raise SignalsError(SignalsStatus.INVALID,
                                   f"tone {f} Hz lies on the ideal filter edge: response undefined")
            if abs(f) > cutoff_hz:
                continue
        passed.append((float(f), float(a)))
    x = [sum(a * math.cos(2.0 * math.pi * f / fm_hz * n) for f, a in passed) for n in range(L)]
    if branch.carrier is not None:
        x = [v * float(branch.carrier(n)) for n, v in enumerate(x)]
    return x, tuple(f for f, _ in passed)


@engine_entry
def solve_fdm_branch_gains(
    *,
    N: int,
    L: int,
    fm_hz: float,
    peaks: Sequence[Tuple[int, float]],
    branches: Sequence[FdmBranch],
    prefilter_rect_width_hz: Optional[float] = None,
    dominance: float = 0.05,
    rel_tol: float = 1e-3,
) -> FdmGainReading:
    """Gains of each branch from ``(k, |Y_L[k]|)`` readings.

    ``prefilter_rect_width_hz`` is the ``W`` of ``H(f) = Pi(f/W)`` as written
    (pass band ``|f| < W/2``); ``None`` means no prefilter.  A peak is
    attributed to a branch only if every other branch contributes at most
    ``dominance`` times as much there.
    """
    if N <= 0 or L <= 0 or L > N:
        raise SignalsError(SignalsStatus.INVALID, "need 0 < L <= N")
    if fm_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "fm must be positive")
    if not branches or not peaks:
        raise SignalsError(SignalsStatus.INVALID, "need branches and peak readings")
    if prefilter_rect_width_hz is not None and prefilter_rect_width_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "prefilter width must be positive")
    cutoff = None if prefilter_rect_width_hz is None else prefilter_rect_width_hz / 2.0
    steps: List[str] = []
    units, passed_all = [], []
    for i, b in enumerate(branches):
        x, passed = _branch_samples(b, cutoff, fm_hz, L)
        units.append(x)
        passed_all.append(passed)
        steps.append(f"rama {i}: tonos que pasan el filtro {list(passed)} Hz")
    found: List[List[float]] = [[] for _ in branches]
    attribution = []
    for k, mag in peaks:
        if not (0 <= int(k) < N) or int(k) != k:
            raise SignalsError(SignalsStatus.INVALID, f"bin {k} outside 0..N-1")
        if mag <= 0:
            raise SignalsError(SignalsStatus.INVALID, f"peak magnitude at k={k} must be positive")
        contrib = [abs(_dft_at(x, int(k), N)) for x in units]
        best = max(range(len(contrib)), key=contrib.__getitem__)
        top = contrib[best]
        if top <= 1e-9 * L:
            raise SignalsError(SignalsStatus.INCONSISTENT, f"no branch contributes at k={k}")
        others = [c for j, c in enumerate(contrib) if j != best]
        if others and max(others) > dominance * top:
            raise SignalsError(SignalsStatus.INCONSISTENT,
                               f"k={k}: several branches contribute ({contrib}); attribution ambiguous")
        found[best].append(mag / top)
        attribution.append((int(k), best))
        steps.append(f"k={k}: rama {best}, |unidad|={top:.6g}, ganancia={mag / top:.6g}")
    gains: List[Optional[float]] = []
    for i, g in enumerate(found):
        if not g:
            gains.append(None)
            continue
        if max(g) - min(g) > rel_tol * max(g):
            raise SignalsError(SignalsStatus.INCONSISTENT, f"branch {i}: inconsistent gains {g}")
        gains.append(sum(g) / len(g))
    y = [sum((gains[i] or 0.0) * units[i][n] for i in range(len(units))) for n in range(L)]
    for k, mag in peaks:
        pred = abs(_dft_at(y, int(k), N))
        if abs(pred - mag) > rel_tol * mag:
            raise SignalsError(SignalsStatus.INCONSISTENT,
                               f"re-synthesis mismatch at k={k}: {pred:.6g} vs read {mag}")
    steps.append("re-síntesis con las ganancias halladas: coincide con todas las lecturas")
    return FdmGainReading(tuple(gains), tuple(attribution), tuple(passed_all), tuple(steps))
