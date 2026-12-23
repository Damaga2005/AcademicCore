# SPDX-License-Identifier: MIT
"""continuous_window_spectrum y closest_key_tone_pair (2026-12-20). Oráculos
independientes: W(f) integrado numéricamente con scipy.integrate.quad; el primer nulo
contra la fórmula cerrada (Π de anchura a: 1/a; Λ de semianchura a: 1/a), y la tecla
de tonos más próximos por recorrido exhaustivo de la tabla ITU-T Q.23."""
import math

import pytest
from scipy.integrate import quad

from academic_core.domain.signals.continuous_window_spectrum import continuous_window_spectrum
from academic_core.domain.signals.dtmf import DTMF_HIGH_FREQS, DTMF_LOW_FREQS, closest_key_tone_pair
from academic_core.domain.signals.errors import SignalsError


def _w(shape, k, T, t):
    z = k * t / T
    return (1.0 if abs(z) < 0.5 else 0.0) if shape == "Π" else max(0.0, 1.0 - abs(z))


@pytest.mark.parametrize("shape,k,T", [("Π", 1, 15e-3), ("Λ", 2, 15e-3), ("Λ", 1, 1.0), ("Π", 3, 2e-3),
                                       ("Λ", 0.5, 1e-3), ("Π", 1, 7.0)])
def test_first_null_matches_the_closed_form_and_quad(shape, k, T):
    r = continuous_window_spectrum(shape, k, T)
    a = T / k  # anchura (Π) o semianchura (Λ)
    assert r.first_null_hz == pytest.approx(1 / a, rel=1e-6)
    assert r.main_lobe_width_hz == pytest.approx(2 / a, rel=1e-6)
    half = a / 2 if shape == "Π" else a
    for f in (0.0, 0.3 / a, 0.77 / a, 1.6 / a):
        re = quad(lambda t: _w(shape, k, T, t) * math.cos(2 * math.pi * f * t), -half, half, points=[0.0])[0]
        assert abs(r.dc_value if f == 0 else complex(sp_eval(r, f, T))) == pytest.approx(abs(re), abs=1e-9 * a)


def sp_eval(r, f, T):
    import sympy as sp
    fs, Ts = sp.Symbol("f", real=True), sp.Symbol("T", positive=True)
    return complex(sp.N(r.spectrum.subs({fs: f, Ts: T})))


@pytest.mark.parametrize("args", [("hann", 1, 1.0), ("Π", 1, 0.0), ("Π", 1, -1.0), ("Π", 0, 1.0),
                                  ("Λ", -2, 1.0), ("Π", 1, float("inf"))])
def test_invalid_windows_fail_closed(args):
    with pytest.raises(SignalsError):
        continuous_window_spectrum(*args)


def test_closest_key_tone_pair_by_exhaustive_scan():
    best = min((hi - lo, lo, hi) for lo in DTMF_LOW_FREQS for hi in DTMF_HIGH_FREQS)
    r = closest_key_tone_pair()
    assert (r.separation_hz, r.f_low_hz, r.f_high_hz) == best and r.keys == ("*",)


def test_closest_key_tone_pair_reports_ties_and_refuses_empty_pads():
    r = closest_key_tone_pair({"x": (100.0, 150.0), "y": (200.0, 250.0), "z": (0.0, 90.0)})
    assert r.keys == ("x", "y") and r.separation_hz == 50.0
    with pytest.raises(SignalsError):
        closest_key_tone_pair({})
