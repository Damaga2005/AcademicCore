# SPDX-License-Identifier: MIT
"""Tests del catalogo IIR completo (iir_prototypes.py).

Oraculos: identidad de prototipo en bandas (|H(jw)| en bordes conocidos),
respuesta Butterworth -3 dB en el corte, estabilidad |p|<1, y
scipy.signal (butter/cheby1/cheby2/ellip + *ap) cuando esta disponible.
"""

import math

import pytest

from academic_core.domain.circuits.signals.iir_design import IIRFamily
from academic_core.domain.circuits.signals.iir_prototypes import (
    analog_iir_prototype,
    design_iir,
    design_iir_digital,
    elliptic_k_complete,
    estimate_chebyshev2_order,
    iir_magnitude_response,
    jacobi_sncndn,
)
from academic_core.domain.circuits.signals.template import FilterTemplate, FilterType


def test_jacobi_sn_identities():
    for m in (0.1, 0.5, 0.9):
        K = elliptic_k_complete(m)
        # sn(K)=1, cn(K)=0, dn(0)=1, sn^2+cn^2=1 en puntos arbitrarios.
        sn, cn, dn = jacobi_sncndn(K, m)
        assert sn == pytest.approx(1.0, abs=1e-9)
        assert cn == pytest.approx(0.0, abs=1e-9)
        sn2, cn2, dn2 = jacobi_sncndn(0.37 * K, m)
        assert sn2 ** 2 + cn2 ** 2 == pytest.approx(1.0, abs=1e-12)
        assert dn2 ** 2 == pytest.approx(1.0 - m * sn2 ** 2, abs=1e-12)
        assert dn2 == pytest.approx(math.sqrt(1.0 - m * sn2 ** 2))


def test_analog_prototypes_dc_and_edges():
    # Butterworth: |H(j)| = 1/sqrt(2) en el corte normalizado.
    b = analog_iir_prototype(IIRFamily.BUTTERWORTH, 4)
    assert b.magnitude_at(0.0) == pytest.approx(1.0)
    assert b.magnitude_at(1.0) == pytest.approx(1.0 / math.sqrt(2.0), rel=1e-9)
    assert all(p.real < 0 for p in b.poles)
    # Cheby I orden par: DC = 1/sqrt(1+eps^2), y |H(j)| = 1/sqrt(1+eps^2) en el borde.
    eps_sq = 10.0 ** 0.1 - 1.0
    c1 = analog_iir_prototype(IIRFamily.CHEBYSHEV_I, 4, 1.0, 40.0)
    assert c1.magnitude_at(0.0) == pytest.approx(1.0 / math.sqrt(1.0 + eps_sq), rel=1e-9)
    assert c1.magnitude_at(1.0) == pytest.approx(1.0 / math.sqrt(1.0 + eps_sq), rel=1e-9)
    # Cheby I orden impar: DC = 1.
    c1o = analog_iir_prototype(IIRFamily.CHEBYSHEV_I, 5, 1.0, 40.0)
    assert c1o.magnitude_at(0.0) == pytest.approx(1.0, rel=1e-9)
    # Cheby II: en el borde de parada la atenuacion es (aprox.) la pedida.
    c2 = analog_iir_prototype(IIRFamily.CHEBYSHEV_II, 4, 1.0, 40.0)
    assert c2.magnitude_at(1.0) <= 10.0 ** (-40.0 / 20.0) * 1.01
    assert c2.magnitude_at(0.0) == pytest.approx(1.0, rel=1e-9)
    # Eliptico: rizado en paso y atenuacion en parada por construccion.
    el = analog_iir_prototype(IIRFamily.CAUER_ELLIPTIC, 4, 1.0, 40.0)
    assert el.magnitude_at(1.0) == pytest.approx(1.0 / math.sqrt(1.0 + eps_sq), rel=1e-6)
    stop = el.magnitude_at(2.0)
    assert stop >= 10.0 ** (-40.0 / 20.0) * 0.5  # banda de parada ~ -40 dB (primer lobulo)


def test_estimate_chebyshev2_order_search():
    tmpl = FilterTemplate.from_db(FilterType.LOWPASS, 0.2, 0.3, 1.0, 40.0)
    n = estimate_chebyshev2_order(tmpl)
    assert n >= 1
    # Con ese orden el diseno cumple la plantilla en paso y parada.
    res = design_iir(IIRFamily.CHEBYSHEV_II, tmpl, order=n)
    mags = iir_magnitude_response(res, [0.2 * i / 50 for i in range(51)] + [0.3 + 0.2 * i / 50 for i in range(51)])
    pass_min = min(mags[:51])
    stop_max = max(mags[51:])
    assert pass_min >= 10.0 ** (-1.0 / 20.0) * 0.99
    assert stop_max <= 10.0 ** (-40.0 / 20.0) * 1.05


def test_design_iir_lowpass_all_families_meet_template():
    tmpl = FilterTemplate.from_db(FilterType.LOWPASS, 0.2, 0.3, 1.0, 40.0)
    for fam in IIRFamily:
        res = design_iir(fam, tmpl)
        assert res.is_stable
        assert all(abs(p) < 1.0 for p in res.poles)
        assert len(res.sos) == (res.order_M + 1) // 2
        pass_mags = iir_magnitude_response(res, [0.2 * i / 40 for i in range(41)])
        stop_mags = iir_magnitude_response(res, [0.3 + 0.2 * i / 40 for i in range(41)])
        assert min(pass_mags) >= 10.0 ** (-1.0 / 20.0) * 0.98, fam
        assert max(stop_mags) <= 10.0 ** (-40.0 / 20.0) * 1.1, fam


def test_design_iir_highpass_butterworth_cutoff():
    tmpl = FilterTemplate.from_db(FilterType.HIGHPASS, 0.3, 0.2, 1.0, 40.0)
    res = design_iir(IIRFamily.BUTTERWORTH, tmpl)
    assert res.is_stable
    at_cutoff = iir_magnitude_response(res, [0.3])[0]
    # En el borde de paso se cumple el rizado rp=1 dB (no -3 dB):
    # la frecuencia de corte -3 dB queda por encima de Fp.
    assert at_cutoff == pytest.approx(10.0 ** (-1.0 / 20.0), abs=0.02)
    assert iir_magnitude_response(res, [0.0])[0] == pytest.approx(0.0, abs=1e-9)
    assert iir_magnitude_response(res, [0.5])[0] == pytest.approx(1.0, abs=1e-6)


def test_design_iir_bandpass_and_bandstop():
    bp = design_iir_digital(IIRFamily.BUTTERWORTH, 4, "bandpass", (0.1, 0.3))
    assert bp.is_stable
    assert len(bp.poles) == 8
    center_f = math.atan(math.sqrt(math.tan(math.pi * 0.1) * math.tan(math.pi * 0.3))) / math.pi
    assert iir_magnitude_response(bp, [center_f])[0] == pytest.approx(1.0, abs=1e-6)
    assert iir_magnitude_response(bp, [0.0])[0] == pytest.approx(0.0, abs=1e-9)
    assert iir_magnitude_response(bp, [0.5])[0] == pytest.approx(0.0, abs=1e-9)

    bs = design_iir_digital(IIRFamily.CHEBYSHEV_I, 4, "bandstop", (0.2, 0.3), 1.0, 40.0)
    assert bs.is_stable
    center_f2 = math.atan(math.sqrt(math.tan(math.pi * 0.2) * math.tan(math.pi * 0.3))) / math.pi
    assert iir_magnitude_response(bs, [center_f2])[0] == pytest.approx(0.0, abs=1e-6)
    assert iir_magnitude_response(bs, [0.5])[0] == pytest.approx(10.0 ** (-1.0 / 20.0), rel=0.05)


def test_design_iir_validation():
    tmpl = FilterTemplate.from_db(FilterType.LOWPASS, 0.2, 0.3, 1.0, 40.0)
    with pytest.raises(Exception):
        design_iir_digital(IIRFamily.BUTTERWORTH, 4, "lowpass", 0.6)
    with pytest.raises(Exception):
        design_iir_digital(IIRFamily.BUTTERWORTH, 4, "notch", (0.2, 0.3))
    with pytest.raises(Exception):
        design_iir_digital(IIRFamily.BUTTERWORTH, 4, "bandpass", (0.3, 0.2))
    with pytest.raises(Exception):
        design_iir(IIRFamily.BUTTERWORTH, FilterTemplate.from_db(FilterType.LOWPASS, 0.2, 0.3, 1.0, 40.0), order=0)


def test_iir_matches_scipy_when_available():
    ss = pytest.importorskip("scipy.signal")
    tmpl = FilterTemplate.from_db(FilterType.LOWPASS, 0.2, 0.3, 1.0, 40.0)
    freqs = [i * 0.005 for i in range(101)]
    cases = [
        # Butterworth: nuestro diseno coloca el corte -3 dB por encima de Fp
        # para cumplir rp en Fp; el oraculo scipy usa esa misma frecuencia.
        (IIRFamily.BUTTERWORTH, lambda n: ss.butter(n, math.atan(math.tan(math.pi * 0.2) * (10.0 ** 0.1 - 1.0) ** (-1.0 / (2.0 * n))) / math.pi, btype="low", fs=1.0, output="sos")),
        (IIRFamily.CHEBYSHEV_I, lambda n: ss.cheby1(n, 1.0, 0.2, btype="low", fs=1.0, output="sos")),
        (IIRFamily.CHEBYSHEV_II, lambda n: ss.cheby2(n, 40.0, 0.3, btype="low", fs=1.0, output="sos")),
        (IIRFamily.CAUER_ELLIPTIC, lambda n: ss.ellip(n, 1.0, 40.0, 0.2, btype="low", fs=1.0, output="sos")),
    ]
    for fam, make in cases:
        res = design_iir(fam, tmpl)
        ref_sos = make(res.order_M)
        _, href = ss.sosfreqz(ref_sos, worN=freqs, fs=1.0)
        ours = iir_magnitude_response(res, freqs)
        err = max(abs(a - abs(b)) for a, b in zip(ours, href))
        assert err < 1e-6, (fam, err)