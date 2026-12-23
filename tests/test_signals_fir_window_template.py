"""Window-method FIR sized for a template (fir_window_template, 2026-12-20).

Independent checks: the ripples are re-measured with a 32768-point numpy FFT
(the engine measures on its own 1024-point band grids); minimality is checked
by designing EVERY shorter odd length with the same window and cut-off and
measuring it on that independent grid (a denser grid can only find larger
errors, so a failure there is a real failure); the Kaiser β is compared
with scipy.signal.kaiser_beta; the windowed taps are compared with
scipy.signal.firwin where the window definitions coincide.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from academic_core.application.signals_service import SignalsService as S
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fir_design import design_fir_window
from academic_core.domain.signals.fir_window_template import (
    WINDOW_DESIGN_TABLE, design_fir_window_for_template, kaiser_beta)
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.windows import WindowKind


def tmpl(fp, fa, ap, aa, kind=FilterType.LOWPASS):
    return FilterTemplate.from_db(filter_type=kind, Fp=fp, Fa=fa, alpha_p_db=ap, alpha_a_db=aa)


def errors(b, t, n=1 << 15):
    H = np.abs(np.fft.rfft(np.asarray(b, dtype=float), n))
    F = np.arange(len(H)) / n
    if t.filter_type == FilterType.LOWPASS:
        pas, stop = F <= t.Fp, F >= t.Fa
    else:
        pas, stop = F >= t.Fp, F <= t.Fa
    return float(np.max(np.abs(H[pas] - 1.0))), float(np.max(H[stop]))


CASES = [
    (tmpl(0.15, 0.25, 0.5, 40.0), WindowKind.HAMMING),
    (tmpl(0.15, 0.25, 0.5, 40.0), WindowKind.HANN),
    (tmpl(0.1, 0.15, 0.1, 60.0), WindowKind.BLACKMAN),
    (tmpl(0.2, 0.23, 0.2, 50.0), WindowKind.HAMMING),
    (tmpl(0.1, 0.2, 1.0, 70.0), WindowKind.KAISER),
    (tmpl(0.3, 0.2, 0.5, 45.0, FilterType.HIGHPASS), WindowKind.HAMMING),
    (tmpl(0.15, 0.2, 0.05, 52.0), WindowKind.HAMMING),
    (tmpl(0.12, 0.2, 0.3, 43.0), WindowKind.HANN),
]


@pytest.mark.parametrize("t,win", CASES)
def test_design_meets_the_template_on_an_independent_grid(t, win):
    r = design_fir_window_for_template(t, win)
    assert r.meets_template
    p_err, s_lvl = errors(r.design.b_coefficients, t)
    assert p_err <= t.delta_p * 1.001 and s_lvl <= t.delta_a * 1.001, (p_err, t.delta_p, s_lvl, t.delta_a)
    assert r.design.length_L % 2 == 1


@pytest.mark.parametrize("t,win", CASES)
def test_every_shorter_odd_length_does_not_meet_it(t, win):
    """True minimum: no odd length 3..L-2 (same window, cut-off and beta)
    meets the template on the independent FFT grid."""
    r = design_fir_window_for_template(t, win)
    L = r.design.length_L
    cutoff = (t.Fp + t.Fa) / 2
    beta = r.beta if r.beta is not None else 5.0
    for Ls in range(3, L - 1, 2):
        shorter = design_fir_window(cutoff, Ls, win, t.filter_type, beta)
        p_err, s_lvl = errors(shorter.b_coefficients, t)
        assert p_err > t.delta_p or s_lvl > t.delta_a, (Ls, L)


def test_minimum_differs_from_the_table_estimate_in_both_directions():
    """The table length is only an estimate: the measured minimum is below it
    on some cases and above it on others (so the scan is exercised)."""
    pairs = [(r.design.length_L, r.start_length)
             for r in (design_fir_window_for_template(t, w) for t, w in CASES)]
    assert any(L < s for L, s in pairs) and any(L > s for L, s in pairs)


@pytest.mark.parametrize("win", [WindowKind.RECTANGULAR, WindowKind.HANN, WindowKind.HAMMING, WindowKind.BLACKMAN])
def test_start_length_follows_the_window_table(win):
    t = tmpl(0.15, 0.25, 3.0, 20.0)  # loose enough for every window (needs ~20 dB)
    r = design_fir_window_for_template(t, win)
    k = WINDOW_DESIGN_TABLE[win][0]
    L0 = math.ceil(k / 0.1)
    assert r.start_length == (L0 if L0 % 2 else L0 + 1)


def test_window_that_cannot_reach_the_attenuation_is_refused():
    with pytest.raises(SignalsError, match="21 dB"):
        design_fir_window_for_template(tmpl(0.15, 0.25, 0.5, 40.0), WindowKind.RECTANGULAR)
    with pytest.raises(SignalsError, match="53 dB"):
        design_fir_window_for_template(tmpl(0.15, 0.25, 0.5, 80.0), WindowKind.HAMMING)


def test_invalid_templates_fail_closed():
    with pytest.raises(SignalsError):
        design_fir_window_for_template(tmpl(0.15, 0.25, 0.5, 40.0), WindowKind.HAMMING, max_taps=21)


@pytest.mark.parametrize("A", [10.0, 21.0, 30.0, 45.0, 50.0, 50.01, 60.0, 90.0])
def test_kaiser_beta_matches_scipy(A):
    from scipy.signal import kaiser_beta as ref
    assert kaiser_beta(A) == pytest.approx(ref(A), rel=1e-12, abs=1e-12)


def test_default_tab_template_now_meets_and_the_pm_length_did_not():
    t = tmpl(0.15, 0.25, 0.5, 40.0)
    old = S.design_fir(t, WindowKind.HAMMING)  # the PM length, as the tab used to do
    assert old.length_L == 15
    p_err, s_lvl = errors(old.b_coefficients, t)
    assert s_lvl > t.delta_a  # -15.6 dB against -40 dB
    new = S.design_fir_window_for_template(t, WindowKind.HAMMING)
    assert new.design.length_L == 31 and new.meets_template  # table estimate 33


# Differential oracle (NOT rule 11: no official solved window-method exercise
# exists in the course catalogue or the sources searched; see
# docs/labs/SIGNALS_PENDING_GAPS.md). scipy is an independent implementation.
FIRWIN_NAMES = [(WindowKind.RECTANGULAR, "boxcar"), (WindowKind.HANN, "hann"),
                (WindowKind.HAMMING, "hamming"), (WindowKind.BLACKMAN, "blackman"),
                (WindowKind.KAISER, None)]


@pytest.mark.parametrize("win,name", FIRWIN_NAMES)
@pytest.mark.parametrize("ftype", [FilterType.LOWPASS, FilterType.HIGHPASS])
@pytest.mark.parametrize("L,fc", [(3, 0.1), (15, 0.2), (33, 0.2), (61, 0.37), (101, 0.05)])
def test_windowed_taps_match_scipy_firwin(win, name, ftype, L, fc):
    from scipy.signal import firwin
    beta = 5.65
    ref = firwin(L, 2.0 * fc, window=("kaiser", beta) if name is None else name,
                 scale=False, pass_zero=(ftype == FilterType.LOWPASS))
    b = np.asarray(design_fir_window(fc, L, win, ftype, beta).b_coefficients)
    assert np.max(np.abs(b - ref)) < 1e-12


@pytest.mark.parametrize("fp,fa,ap,aa", [(0.1, 0.2, 1.0, 70.0), (0.15, 0.25, 0.5, 40.0),
                                         (0.2, 0.23, 0.2, 50.0), (0.1, 0.12, 0.1, 80.0),
                                         (0.3, 0.2, 0.5, 45.0)])
def test_kaiser_start_length_and_beta_match_scipy_kaiserord(fp, fa, ap, aa):
    from scipy.signal import kaiserord
    kind = FilterType.HIGHPASS if fp > fa else FilterType.LOWPASS
    t = tmpl(fp, fa, ap, aa, kind)
    need = -20.0 * math.log10(min(t.delta_p, t.delta_a))
    N, beta = kaiserord(need, 2.0 * abs(fa - fp))
    r = design_fir_window_for_template(t, WindowKind.KAISER)
    assert r.start_length == (N if N % 2 else N + 1)
    assert r.beta == pytest.approx(beta, rel=1e-12)
    assert r.meets_template


def test_official_kaiser_example_metu_ee430():
    """Regla 11.  METU EE430 lecture notes (Kamisli), §6.3.3 p. 135, «Ex: DT filter specifications:
    ωp = 0.4π, ωs = 0.6π, δp1 = δp2 = 0.01, δs = 0.001».  Printed answer: «Formulas give β = 5.653 and
    M = 37» (M is the order; α = M/2 = 18.5).  Edges are given to the engine in its unit F = ω/2π.
    https://users.metu.edu.tr/kamisli/lecture_notes/ee430_lectures.pdf (consulted 2026-12-22).
    Tolerance: half a unit of the last printed digit."""
    t = FilterTemplate.from_tolerances(FilterType.LOWPASS, Fp=0.2, Fa=0.3, delta_p=0.01, delta_a=0.001)
    got = design_fir_window_for_template(t, WindowKind.KAISER)
    assert abs(got.beta - 5.653) <= 0.0005
    assert got.kaiser_order == 37
