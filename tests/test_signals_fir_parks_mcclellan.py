# SPDX-License-Identifier: MIT
"""Tests del diseno Parks-McClellan (fir_parks_mcclellan.py).

Oraculos: rizados de la plantilla (delta_p/delta_a), equioscilacion del
error ponderado entre bandas, respuesta en magnitud evaluada por DFT
directa en el test, y scipy.signal.remez si esta disponible.
"""

import math

import pytest

from academic_core.domain.signals.fir_design import design_fir_window
from academic_core.domain.signals.fir_parks_mcclellan import (
    design_fir_parks_mcclellan,
    design_fir_parks_mcclellan_bands,
    find_minimal_parks_mcclellan_length,
    fir_magnitude_response,
)
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.windows import WindowKind


def _lp_template():
    return FilterTemplate.from_tolerances(FilterType.LOWPASS, 0.2, 0.3, 0.01, 0.001)


def _mag_at(b, F):
    return abs(sum(hn * complex(math.cos(-2 * math.pi * F * n), math.sin(-2 * math.pi * F * n)) for n, hn in enumerate(b)))


def test_parks_mcclellan_lowpass_meets_template_and_equiripple():
    tmpl = _lp_template()
    res = design_fir_parks_mcclellan(tmpl, 31)
    assert res.converged
    pass_err, stop_err = res.band_errors[0].max_abs_error, res.band_errors[1].max_abs_error
    assert pass_err <= tmpl.delta_p
    assert stop_err <= tmpl.delta_a
    # Equioscilacion ponderada: Wp*pass ~ Wa*stop (mismo delta ponderado).
    wp = 1.0 / tmpl.delta_p
    wa = 1.0 / tmpl.delta_a
    assert wp * pass_err == pytest.approx(wa * stop_err, rel=0.15)
    # Simetria Tipo I y retardo lineal.
    assert res.b_coefficients == pytest.approx(res.b_coefficients[::-1], abs=1e-12)
    assert res.order_M == 30
    # Magnitud en F=0 ~ 1 y en F=0.5 ~ 0 (oraculo DFT directa en el test).
    assert _mag_at(res.b_coefficients, 0.0) == pytest.approx(1.0, abs=0.01)
    assert _mag_at(res.b_coefficients, 0.5) < 0.01


def test_parks_mcclellan_beats_window_method_same_length():
    tmpl = _lp_template()
    pm = design_fir_parks_mcclellan(tmpl, 31)
    win = design_fir_window(0.25, 31, WindowKind.HAMMING, FilterType.LOWPASS)
    freqs_pass = [0.2 * i / 200 for i in range(201)]
    freqs_stop = [0.3 + 0.2 * i / 200 for i in range(201)]
    pm_stop = max(fir_magnitude_response(pm.b_coefficients, freqs_stop))
    win_stop = max(fir_magnitude_response(win.b_coefficients, freqs_stop))
    assert pm_stop < win_stop / 5.0


def test_parks_mcclellan_type_ii_even_length_and_forced_zero():
    tmpl = _lp_template()
    res = design_fir_parks_mcclellan(tmpl, 32)
    assert res.converged
    assert _mag_at(res.b_coefficients, 0.5) == pytest.approx(0.0, abs=1e-9)
    # Paso alto con L par es imposible (cero forzado en pi).
    hp_bands = [(0.0, 0.2, 0.0, 1.0), (0.3, 0.5, 1.0, 1.0)]
    with pytest.raises(Exception):
        design_fir_parks_mcclellan_bands(hp_bands, 32)


def test_parks_mcclellan_highpass_template():
    tmpl = FilterTemplate.from_tolerances(FilterType.HIGHPASS, 0.3, 0.2, 0.01, 0.001)
    res = design_fir_parks_mcclellan(tmpl, 31)
    assert res.converged
    assert res.band_errors[0].max_abs_error <= tmpl.delta_a
    assert res.band_errors[1].max_abs_error <= tmpl.delta_p
    with pytest.raises(Exception):
        design_fir_parks_mcclellan(FilterTemplate.from_tolerances(FilterType.BANDPASS, 0.2, 0.3, 0.01, 0.001), 31)


def test_parks_mcclellan_bandpass_bands():
    bands = [(0.0, 0.15, 0.0, 10.0), (0.2, 0.3, 1.0, 1.0), (0.35, 0.5, 0.0, 10.0)]
    res = design_fir_parks_mcclellan_bands(bands, 41)
    assert res.converged
    assert res.band_errors[1].max_abs_error < 0.03


def test_parks_mcclellan_validation():
    with pytest.raises(Exception):
        design_fir_parks_mcclellan_bands([(0.0, 0.3, 1.0, 1.0), (0.2, 0.5, 0.0, 1.0)], 21)
    with pytest.raises(Exception):
        design_fir_parks_mcclellan_bands([(0.0, 0.6, 1.0, 1.0)], 21)
    with pytest.raises(Exception):
        design_fir_parks_mcclellan_bands([(0.0, 0.5, 1.0, 0.0)], 21)
    with pytest.raises(Exception):
        fir_magnitude_response([1.0], [0.6])


def test_find_minimal_length_meets_template():
    tmpl = FilterTemplate.from_tolerances(FilterType.LOWPASS, 0.2, 0.3, 0.02, 0.002)
    res = find_minimal_parks_mcclellan_length(tmpl)
    assert res.length_L % 2 == 1
    assert res.band_errors[0].max_abs_error <= tmpl.delta_p
    assert res.band_errors[1].max_abs_error <= tmpl.delta_a
    # Una longitud mucho menor no puede cumplir la plantilla.
    short = design_fir_parks_mcclellan(tmpl, 11)
    assert short.band_errors[1].max_abs_error > tmpl.delta_a


def test_parks_mcclellan_matches_scipy_when_available():
    ss = pytest.importorskip("scipy.signal")
    tmpl = _lp_template()
    ours = design_fir_parks_mcclellan(tmpl, 31)
    # Pesos relativos Wa/Wp = delta_p/delta_a = 10.
    ref = ss.remez(31, [0, 0.2, 0.3, 0.5], [1, 0], weight=[1, 10])
    assert ours.b_coefficients == pytest.approx([float(x) for x in ref], abs=2e-3)

def test_parks_mcclellan_converge_con_longitudes_pares_e_impares_y_pesos_dispares():
    """Con el reparto inicial uniforme delta puede salir 0; antes se seguia gracias al signo del redondeo."""
    import random

    rng = random.Random(5)
    for _ in range(120):
        L, a = rng.randint(9, 60), rng.uniform(0.05, 0.3)
        b = min(0.47, a + rng.uniform(1.5, 5) / L)
        bands = [(0.0, a, 1.0, rng.choice([1, 10, 100])), (b, 0.5, 0.0, rng.choice([1, 10, 100, 1000]))]
        res = design_fir_parks_mcclellan_bands(bands, L)
        assert res.converged, (L, bands)
        assert res.weighted_error_max <= res.delta * 1.002 + 1e-9
