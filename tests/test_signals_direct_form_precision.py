"""Direct-form (b, a) precision analysis (ES-30 context, SS-17).

Evidence used here is independent of the flag's own formula:
- NumPy roots of the polynomial actually stored by the engine (``a_poly``);
- the impulse response of the engine's direct-form II filter (``sv_iir_d2``), which
  diverges when the stored polynomial is unstable;
- a check that the realised root shifts never exceed the per-pole bound.
All of it covers only the named templates and the finite grid below.
"""

import math

import numpy as np
import pytest

from academic_core.domain.signals.direct_form_precision import (
    DIRECT_FORM_WARNING,
    analyze_direct_form_precision,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.iir_design import design_butterworth_iir, sv_iir_d2
from academic_core.domain.signals.template import FilterTemplate, FilterType


def _bw(fp, fa, aa, ap=1.0):
    return design_butterworth_iir(
        FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=fp, Fa=fa, alpha_p_db=ap, alpha_a_db=aa, fm_hz=1.0)
    )


def _grid():
    for fp in (0.003, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4):
        for ratio in (1.1, 1.2, 1.3, 1.5, 2.0):
            if fp * ratio >= 0.5:
                continue
            for aa in (20.0, 40.0, 60.0):
                r = _bw(fp, fp * ratio, aa)
                if r.order <= 120:
                    yield r


def test_no_realised_instability_is_missed_on_the_grid():
    """Every design on the grid whose stored a_poly has a root with |z| > 1 (NumPy) is
    flagged. Conservative flags are allowed (it is a worst-case bound) and counted."""
    designs = list(_grid())
    unstable = [r for r in designs if max(abs(np.roots(r.a_poly))) > 1.0]
    flagged = [r for r in designs if r.direct_form_precision.may_be_unstable]
    assert len(designs) >= 140
    assert len(unstable) >= 40  # the grid really contains failing direct forms
    missed = [r.order for r in unstable if not r.direct_form_precision.may_be_unstable]
    assert missed == []
    assert len(flagged) >= len(unstable)


def test_demonstrated_divergence_of_the_engine_direct_form():
    """Fp = 0.01, Fa = 0.013, 40 dB: order 21, designed |p|max < 1 but the stored (b, a)
    is unstable: the DF-II impulse response grows by hundreds of orders of magnitude."""
    r = _bw(0.01, 0.013, 40.0)
    assert r.order == 21 and r.is_stable
    d = r.direct_form_precision
    assert d.may_be_unstable and d.warning == DIRECT_FORM_WARNING
    assert d.realised_max_root > 1.0
    y, _ = sv_iir_d2([1.0] + [0.0] * 1500, r.b_poly, r.a_poly)
    late = max(abs(v) for v in y[1000:] if math.isfinite(v))
    assert late > 1e100


@pytest.mark.parametrize("fp, fa, aa", [(0.1, 0.2, 20.0), (0.2, 0.4, 40.0), (0.25, 0.45, 40.0), (0.3, 0.45, 20.0), (0.4, 0.49, 20.0)])
def test_low_order_designs_are_not_flagged(fp, fa, aa):
    r = _bw(fp, fa, aa)
    assert r.order <= 7
    d = r.direct_form_precision
    assert not d.may_be_unstable and d.warning is None
    assert d.worst_case_pole_modulus < 1.0
    y, _ = sv_iir_d2([1.0] + [0.0] * 600, r.b_poly, r.a_poly)
    assert max(abs(v) for v in y[500:]) < 1e-6


def test_stored_coefficients_are_within_the_backward_error_bound():
    """Independent reference: the exact (60-digit, mpmath) product of the real factors
    (1 - p z^-1) and (1 - 2 Re p z^-1 + |p|^2 z^-2) of the designed poles (upper
    half-plane representative of each pair, as the SOS are built). The engine's stored a_poly must differ from it by no more than
    the analyzer's coefficient bound, on every design of the grid."""
    mpmath = pytest.importorskip("mpmath")
    mpmath.mp.dps = 60
    checked = 0
    for r in _grid():
        exact = [mpmath.mpf(1)]
        for p in r.poles:
            if abs(p.imag) < 1e-9:
                f = [mpmath.mpf(1), -mpmath.mpf(p.real)]
            elif p.imag > 0:
                re, im = mpmath.mpf(p.real), mpmath.mpf(p.imag)
                f = [mpmath.mpf(1), -2 * re, re * re + im * im]
            else:  # conjugate partner: its factor is the one built from the upper pole
                continue
            out = [mpmath.mpf(0)] * (len(exact) + len(f) - 1)
            for i, x in enumerate(exact):
                for j, y in enumerate(f):
                    out[i + j] += x * y
            exact = out
        bounds = r.direct_form_precision.coefficient_error_bounds
        assert len(bounds) == len(r.a_poly) == len(exact)
        for stored, ex, b in zip(r.a_poly, exact, bounds):
            assert abs(mpmath.mpf(stored) - ex) <= b
        checked += 1
    assert checked >= 140


def test_realised_roots_of_low_order_designs_are_within_the_first_order_bound():
    """Roots of the stored polynomial computed in 60 digits (mpmath, no root-finder
    error) move from the designed poles by at most twice the first-order bound
    (factor 2: the bound neglects second-order terms). Non-flagged designs, order <= 16."""
    mpmath = pytest.importorskip("mpmath")
    mpmath.mp.dps = 60
    checked = 0
    for r in _grid():
        d = r.direct_form_precision
        if d.may_be_unstable or r.order > 16:
            continue
        roots = mpmath.polyroots([mpmath.mpf(c) for c in r.a_poly], maxsteps=400, extraprec=400)
        for p, b in zip(r.poles, d.pole_shift_bounds):
            nearest = min(abs(complex(z) - p) for z in roots)
            assert nearest <= 2.0 * b + 1e-15
        checked += 1
    assert checked >= 30


def test_second_order_sections_remain_stable_where_direct_form_fails():
    r = _bw(0.01, 0.013, 40.0)
    x = [1.0] + [0.0] * 1500
    y = x
    for s in r.sos:
        y, _ = sv_iir_d2(y, list(s.b), list(s.a))
    assert max(abs(v) for v in y[1000:]) < 1e-3


@pytest.mark.parametrize(
    "poles, msg",
    [
        ([], "no poles"),
        ([0.5, 1.2], "inside the unit circle"),
        ([0.5, 0.5], "repeated pole"),
        ([0.3 + 0.4j], "conjugate"),
    ],
)
def test_invalid_inputs_are_rejected(poles, msg):
    with pytest.raises(SignalsError, match=msg):
        analyze_direct_form_precision(poles)


def test_single_real_pole_bound_is_tiny():
    d = analyze_direct_form_precision([0.9])
    assert d.order == 1 and not d.may_be_unstable
    assert d.pole_shift_bounds[0] < 1e-14
    assert d.stability_margin == pytest.approx(0.1)


def test_regression_every_designed_pole_reaches_the_sos_and_the_direct_form():
    """Defect fixed 2026-12-20: an odd-order real pole computed with a tiny negative
    imaginary part was dropped (order 13 gave a 12th-order a_poly)."""
    for r in _grid():
        assert len(r.a_poly) - 1 == r.order
        sos_order = sum(2 if s.a[2] != 0 else 1 for s in r.sos)
        assert sos_order == r.order


def test_regression_sos_dc_gain_is_one_even_when_the_direct_form_is_unusable():
    """Defect fixed 2026-12-20: the DC normalisation used sum(b_poly)/sum(a_poly), which
    cancels catastrophically at high order (the order-21 cascade had a gain ~1e10).
    Independent check: product of the sections' gains at z = 1 and the DF-II impulse
    response sum of the SOS cascade."""
    for fp, fa, aa in [(0.01, 0.013, 40.0), (3700 / 16000, 4000 / 16000, 60.0), (0.2, 0.4, 40.0)]:
        r = _bw(fp, fa, aa)
        g = 1.0
        for s in r.sos:
            g *= sum(s.b) / sum(s.a)
        assert g == pytest.approx(1.0, rel=1e-9)
        y = [1.0] + [0.0] * 4000
        for s in r.sos:
            y, _ = sv_iir_d2(y, list(s.b), list(s.a))
        assert sum(y) == pytest.approx(1.0, rel=1e-6)


def test_flag_threshold_is_the_unit_circle():
    """Documented contract: flagged iff max(|p| + bound) >= 1. The grid holds designs just
    above the threshold (1 <= worst < 1.5) and just below it, so a shifted threshold
    changes the outcome."""
    near_above = near_below = 0
    for r in _grid():
        d = r.direct_form_precision
        assert d.may_be_unstable == (d.worst_case_pole_modulus >= 1.0)
        assert (d.warning is not None) == d.may_be_unstable
        if 1.0 <= d.worst_case_pole_modulus < 1.5:
            near_above += 1
            assert d.may_be_unstable
        if 0.95 <= d.worst_case_pole_modulus < 1.0:
            near_below += 1
            assert not d.may_be_unstable
    assert near_above >= 1 and near_below >= 1


def _random_pole_sets(n_sets=400, seed=2026):
    """Conjuntos de polos estables sembrados (no Butterworth): 2-24 pares conjugados con
    radios en [0,6, 0,999] y ángulos en una banda (0, w] de anchura aleatoria (agrupados
    cuando w es pequeño), con un polo real la mitad de las veces."""
    g = np.random.default_rng(seed)
    for _ in range(n_sets):
        npairs = int(g.integers(2, 25))
        w = float(g.uniform(0.02, math.pi))
        r = g.uniform(0.6, 0.999, npairs)
        th = g.uniform(0.001, w, npairs)
        poles = [complex(a * math.cos(b), a * math.sin(b)) for a, b in zip(r, th)]
        poles += [p.conjugate() for p in poles]
        if g.random() < 0.5:
            poles.append(complex(float(g.uniform(-0.99, 0.99)), 0.0))
        yield poles


def test_no_realised_instability_is_missed_on_random_pole_sets():
    """Fuera de la familia Butterworth: 400 conjuntos aleatorios; todo conjunto cuyo
    polinomio expandido en doble precisión (``coefficients``) tiene raíces con |z| > 1
    (NumPy) queda avisado."""
    n = unstable = flagged = 0
    for poles in _random_pole_sets():
        d = analyze_direct_form_precision(poles)
        realised = max(abs(np.roots(d.coefficients))) > 1.0
        assert not (realised and not d.may_be_unstable), poles
        n += 1
        unstable += realised
        flagged += d.may_be_unstable
    assert n == 400 and unstable >= 50 and flagged >= unstable


def test_coefficient_bound_holds_on_random_pole_sets():
    """Los coeficientes expandidos por el analizador difieren del producto exacto (mpmath,
    60 dígitos) de sus propios factores reales como mucho en la cota declarada."""
    mpmath = pytest.importorskip("mpmath")
    mpmath.mp.dps = 60
    for idx, poles in enumerate(_random_pole_sets(n_sets=60, seed=77)):
        d = analyze_direct_form_precision(poles)
        exact = [mpmath.mpf(1)]
        done = []
        for p in poles:
            if abs(p.imag) <= 1e-9 * max(1.0, abs(p)):
                f = [mpmath.mpf(1), -mpmath.mpf(p.real)]
            elif any(abs(q - p.conjugate()) < 1e-12 for q in done):
                continue
            else:
                # factor tal como se redondea al construirlo (primer polo de cada par); la
                # cota cubre entonces el error de las convoluciones sucesivas
                f = [mpmath.mpf(1), mpmath.mpf(-2.0 * p.real), mpmath.mpf(abs(p) ** 2)]
            done.append(p)
            out = [mpmath.mpf(0)] * (len(exact) + len(f) - 1)
            for i, x in enumerate(exact):
                for j, y in enumerate(f):
                    out[i + j] += x * y
            exact = out
        for c, e, b in zip(d.coefficients, exact, d.coefficient_error_bounds):
            assert abs(mpmath.mpf(c) - e) <= b, idx


def test_es30_template_does_not_diverge_in_double_with_independent_expansions_either():
    """Para la plantilla de ES-30 (orden 65) tampoco divergen otras expansiones en doble
    precisión: numpy.poly de los polos del motor y scipy.signal.butter(output='ba')
    (análogo a butter de MATLAB). Así, en ES-30 el aviso es de «puede» por naturaleza, no
    por una debilidad del motor; el analizador sí avisa (cota de primer orden ≥ 1)."""
    ss = pytest.importorskip("scipy.signal")
    r = design_butterworth_iir(FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=3700 / 16000,
                                                      Fa=4000 / 16000, alpha_p_db=1.0, alpha_a_db=60.0, fm_hz=16000.0))
    assert r.order == 65 and r.direct_form_precision.may_be_unstable
    assert max(abs(np.roots(np.poly(r.poles).real))) < 1.0
    _, a = ss.butter(65, 2 * 3700 / 16000, output="ba")
    assert max(abs(np.roots(a))) < 1.0
