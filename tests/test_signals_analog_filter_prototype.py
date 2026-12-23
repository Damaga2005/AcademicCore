# SPDX-License-Identifier: MIT
"""AnalogFilterPrototype: the template is checked on |H(j2 pi f)| evaluated here from poles,
zeros and gain, Butterworth against its closed formula, and minimality of the order."""

import math

import numpy as np
import pytest

from academic_core.domain.signals.analog_filter_prototype import FAMILIES, analog_filter_prototype
from academic_core.domain.signals.errors import SignalsError

TEMPLATES = [(3000.0, 4000.0, 3.0, 40.0), (1000.0, 2500.0, 0.5, 60.0), (4000.0, 3000.0, 1.0, 40.0),
             (20000.0, 5000.0, 0.1, 50.0)]


def _atten_db(p, f):
    s = 2j * math.pi * np.asarray(f)
    H = p.gain * np.ones_like(s)
    for z in p.zeros:
        H = H * (s - z)
    for q in p.poles:
        H = H / (s - q)
    return -20 * np.log10(np.abs(H))


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("tpl", TEMPLATES)
def test_template_is_met_on_both_bands_and_poles_are_stable(family, tpl):
    fp, fa, ap, aa = tpl
    p = analog_filter_prototype(family, fp, fa, ap, aa)
    low = fp < fa
    passband = np.linspace(1.0, fp, 4001) if low else np.geomspace(fp, 50 * fp, 4001)
    stopband = np.geomspace(fa, 50 * fa, 4001) if low else np.linspace(1.0, fa, 4001)
    assert _atten_db(p, passband).max() <= ap + 1e-6
    assert _atten_db(p, stopband).min() >= aa - 1e-6
    assert all(q.real < 0 for q in p.poles) and len(p.poles) == p.order
    assert sum(1 if s.q is None else 2 for s in p.sections) == p.order
    for f in (fp / 3, fp, fa, fa * 3):
        assert p.attenuation_db_at_hz(f) == pytest.approx(_atten_db(p, f), abs=1e-6)


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("tpl", TEMPLATES)
def test_order_is_minimal(family, tpl):
    fp, fa, ap, aa = tpl
    n = analog_filter_prototype(family, fp, fa, ap, aa).order
    low = analog_filter_prototype(family, fp, fa, ap, aa, order=n - 1)
    passband = np.linspace(1.0, fp, 4001) if fp < fa else np.geomspace(fp, 50 * fp, 4001)
    stopband = np.geomspace(fa, 50 * fa, 4001) if fp < fa else np.linspace(1.0, fa, 4001)
    meets = _atten_db(low, passband).max() <= ap + 1e-6 and _atten_db(low, stopband).min() >= aa - 1e-6
    assert not meets


def test_butterworth_closed_formula_and_sections():
    fp, fa, ap, aa = 1000.0, 2000.0, 3.0, 40.0
    p = analog_filter_prototype("butterworth", fp, fa, ap, aa)
    n = p.order
    assert n == math.ceil(math.log10((10 ** 4 - 1) / (10 ** 0.3 - 1)) / (2 * math.log10(2)))
    fc = fp / (10 ** (ap / 10) - 1) ** (1 / (2 * n))
    for f in (10.0, fc, fa, 9000.0):
        assert p.prototype_magnitude_at_hz(f) == pytest.approx((1 + (f / fc) ** (2 * n)) ** -0.5, rel=1e-9)
    assert [s.w0_rad_s for s in p.sections] == pytest.approx([2 * math.pi * fc] * len(p.sections))
    qs = sorted(s.q for s in p.sections if s.q is not None)
    assert qs == pytest.approx(sorted(1 / (2 * math.sin((2 * k - 1) * math.pi / (2 * n))) for k in range(1, n // 2 + 1)))


@pytest.mark.parametrize("bad", [("bessel", 1000.0, 2000.0, 1.0, 40.0), ("butterworth", 1000.0, 1000.0, 1.0, 40.0),
                                 ("butterworth", -1.0, 1000.0, 1.0, 40.0), ("butterworth", 1000.0, 2000.0, 40.0, 1.0),
                                 ("butterworth", 1000.0, 1001.0, 1.0, 80.0), ("butterworth", 1000.0, float("nan"), 1.0, 40.0)])
def test_invalid_templates_fail(bad):
    with pytest.raises(SignalsError):
        analog_filter_prototype(*bad)


def test_section_split_tolerates_roundoff_and_ignores_zeros_at_the_origin():
    from academic_core.domain.signals.analog_filter_prototype import _sections

    real = _sections([complex(-1000.0, 1e-9)], [], "lowpass")
    assert [(s.w0_rad_s, s.q) for s in real] == [(pytest.approx(1000.0), None)]
    pair = _sections([complex(-0.3, 0.954), complex(-0.3, -0.954)], [0j, 5j, -5j], "highpass")
    assert [(s.zero_w_rad_s, s.kind) for s in pair] == [(5.0, "highpass-notch")]


def test_magnitude_is_the_quotient_of_the_products_for_any_zeros():
    from academic_core.domain.signals.analog_filter_prototype import AnalogFilterPrototype

    p = AnalogFilterPrototype("butterworth", "lowpass", 2, 1.0, 2.0, 1.0, 40.0, zeros=(-3 + 1j,),
                              poles=(-1 + 2j, -4 + 0j), gain=2.5, h_ref=1.0, sections=())
    s = 2j * math.pi * 0.7
    assert p.prototype_magnitude_at_hz(0.7) == pytest.approx(abs(2.5 * (s + 3 - 1j) / ((s + 1 - 2j) * (s + 4))))


@pytest.mark.parametrize("family", FAMILIES)
def test_bandpass_meets_template_and_is_stable(family):
    p = analog_filter_prototype(family, 1000.0, 500.0, 1.0, 35.0, fp2_hz=2000.0, fa2_hz=4000.0)
    assert p.response == "bandpass"
    assert p.order == 2 * p.prototype_order
    assert all(q.real < 0 for q in p.poles)
    passband = np.linspace(1000.0, 2000.0, 1001)
    stop1 = np.linspace(50.0, 500.0, 501)
    stop2 = np.geomspace(4000.0, 40000.0, 501)
    assert _atten_db(p, passband).max() <= 1.0 + 1e-5
    assert _atten_db(p, stop1).min() >= 35.0 - 1e-5
    assert _atten_db(p, stop2).min() >= 35.0 - 1e-5


@pytest.mark.parametrize("family", FAMILIES)
def test_bandstop_meets_template_and_is_stable(family):
    p = analog_filter_prototype(family, 500.0, 1000.0, 1.0, 35.0, fp2_hz=4000.0, fa2_hz=2000.0)
    assert p.response == "bandstop"
    assert p.order == 2 * p.prototype_order
    assert all(q.real < 0 for q in p.poles)
    pass1 = np.linspace(10.0, 500.0, 501)
    pass2 = np.geomspace(4000.0, 40000.0, 501)
    stop = np.linspace(1000.0, 2000.0, 1001)
    assert _atten_db(p, pass1).max() <= 1.0 + 1e-5
    assert _atten_db(p, pass2).max() <= 1.0 + 1e-5
    assert _atten_db(p, stop).min() >= 35.0 - 1e-5


def test_bessel_with_explicit_order_lp_and_bp():
    p = analog_filter_prototype("bessel", 1000.0, 4000.0, 3.0, 20.0, order=4)
    assert p.family == "bessel" and p.response == "lowpass" and p.order == 4
    assert all(q.real < 0 for q in p.poles)
    # Bessel-Thomson normalized to -3 dB at fp
    assert p.attenuation_db_at_hz(1000.0) == pytest.approx(3.0103, abs=0.05)
    assert p.attenuation_db_at_hz(0.0) == pytest.approx(0.0, abs=1e-6)

    bp = analog_filter_prototype("bessel", 1000.0, 400.0, 3.0, 20.0, order=2, fp2_hz=2000.0, fa2_hz=5000.0)
    assert bp.response == "bandpass" and bp.order == 4
    assert all(q.real < 0 for q in bp.poles)


def test_realize_analog_filter_delegates_to_circuits():
    from academic_core.domain.signals.analog_filter_prototype import realize_analog_filter

    p = analog_filter_prototype("butterworth", 1000.0, 3000.0, 1.0, 30.0)
    real = realize_analog_filter(p, tecnologia="rc")
    assert real.prototype == p
    assert len(real.stages) >= 1
    assert real.mna_verified is True
    assert real.ap_real_db <= 1.0 + 1e-3
    assert real.as_real_db >= 30.0 - 1e-3

    pbp = analog_filter_prototype("chebyshev1", 1000.0, 500.0, 1.0, 25.0, fp2_hz=2000.0, fa2_hz=4000.0)
    real_bp = realize_analog_filter(pbp, tecnologia="rc")
    assert real_bp.mna_verified is True
    assert len(real_bp.stages) >= 2

