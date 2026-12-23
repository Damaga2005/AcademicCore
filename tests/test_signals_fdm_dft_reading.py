"""Independent checks of ``fdm_dft_reading.solve_fdm_branch_gains``.

Oracle: the multiplex is synthesised here with numpy and its N-point FFT is
read at the peak bins; the engine must recover the gains used. Fail-closed
cases: ambiguous attribution, tone on the filter edge, inconsistent peaks,
re-synthesis mismatch, invalid arguments.
"""

import math

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fdm_dft_reading import FdmBranch, solve_fdm_branch_gains

N, L, FM = 4000, 200, 40000.0


def _multiplex(gains, tones, carriers, cutoff):
    n = np.arange(L)
    y = np.zeros(L)
    for g, t, c in zip(gains, tones, carriers):
        x = sum(a * np.cos(2 * np.pi * f / FM * n) for f, a in t if abs(f) < cutoff)
        y += g * x * (np.ones(L) if c is None else np.array([c(k) for k in n]))
    return np.abs(np.fft.fft(y, N))


@pytest.mark.parametrize("gains", [(1.0, 2.0, 3.0), (5.5, 0.25, 7.0), (2.0, 2.0, 0.5)])
def test_recovers_gains_against_numpy_fft(gains):
    tones = [((2000.0, 1.0), (7000.0, 3.0))] * 3
    carriers = [None, lambda k: math.cos(2 * math.pi * k / 4), lambda k: (-1) ** k]
    Y = _multiplex(gains, tones, carriers, 5000.0)
    bins = [200, 1200, 1800]  # F=0.05, 0.25+0.05, 0.5-0.05 with N=4000
    peaks = [(k, float(Y[k])) for k in bins]
    r = solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=peaks,
                               branches=[FdmBranch(t, c) for t, c in zip(tones, carriers)],
                               prefilter_rect_width_hz=10000.0)
    assert r.gains == pytest.approx(gains, rel=1e-9)
    assert [b for _, b in r.attribution] == [0, 1, 2]
    assert r.passed_tones_hz == ((2000.0,),) * 3


def test_branch_without_peak_has_no_gain_and_consistent_double_peak():
    t = ((2000.0, 1.0),)
    c = lambda k: math.cos(2 * math.pi * k / 4)  # noqa: E731
    Y = _multiplex((3.0, 2.0), [t, t], [None, c], 1e9)
    r = solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(800, float(Y[800])), (1200, float(Y[1200]))],
                               branches=[FdmBranch(t), FdmBranch(t, c)])
    assert r.gains[0] is None and r.gains[1] == pytest.approx(2.0, rel=1e-9)


def test_ambiguous_attribution_fails_closed():
    t = ((2000.0, 1.0),)
    with pytest.raises(SignalsError) as e:
        solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(200, 100.0)],
                               branches=[FdmBranch(t), FdmBranch(t)])
    assert e.value.status.value == "INCONSISTENT"


def test_no_contribution_and_inconsistent_peaks_fail_closed():
    t = ((2000.0, 1.0),)
    with pytest.raises(SignalsError, match="no branch contributes"):  # no branch at k=1000
        solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(1000, 10.0)], branches=[FdmBranch(t)])
    with pytest.raises(SignalsError, match="inconsistent gains"):  # k=200 / k=3800 (mirror) disagree by 2 %
        solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(200, 100.0), (3800, 102.0)],
                               branches=[FdmBranch(t)])


def test_resynthesis_mismatch_fails_closed():
    # dominance relaxed so the 2nd branch's leak at k=200 is tolerated in
    # attribution, but the re-synthesised sum does not match the reading
    t1, t2 = ((2000.0, 1.0),), ((2100.0, 1.0),)
    with pytest.raises(SignalsError) as e:
        solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(200, 100.0), (210, 100.0)],
                               branches=[FdmBranch(t1), FdmBranch(t2)], dominance=1.0)
    assert "re-synthesis" in str(e.value) or "inconsistent" in str(e.value)


def test_tone_just_above_cutoff_is_removed():
    t = ((2000.0, 1.0), (5000.5, 1.0))
    r = solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(200, 100.0)], branches=[FdmBranch(t)],
                               prefilter_rect_width_hz=10000.0)
    assert r.passed_tones_hz == ((2000.0,),)


def test_filter_edge_and_invalid_arguments():
    t = ((5000.0, 1.0),)
    with pytest.raises(SignalsError):
        solve_fdm_branch_gains(N=N, L=L, fm_hz=FM, peaks=[(500, 1.0)], branches=[FdmBranch(t)],
                               prefilter_rect_width_hz=10000.0)
    ok = [FdmBranch(((2000.0, 1.0),))]
    for kw in (dict(L=0), dict(L=N + 1), dict(fm_hz=0.0), dict(prefilter_rect_width_hz=-1.0),
               dict(peaks=[(N, 1.0)]), dict(peaks=[(200, 0.0)]), dict(peaks=[]), dict(branches=[])):
        args = dict(N=N, L=L, fm_hz=FM, peaks=[(200, 100.0)], branches=ok)
        args.update(kw)
        with pytest.raises(SignalsError):
            solve_fdm_branch_gains(**args)
