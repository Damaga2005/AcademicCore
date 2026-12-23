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
