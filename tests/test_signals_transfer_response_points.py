"""Lectura de H en una frecuencia dada en las unidades del enunciado.

``TransferFunctionZ.response_at(F)`` / ``response_at_omega(omega)`` y
``TransferFunctionS.response_at_hz(f)`` / ``response_at_omega(omega)`` devuelven
un ``FrequencyPoint`` con el valor complejo y sus lecturas (módulo, |H|^2,
fase, dB). Evidencia independiente: identidades cerradas de sistemas de primer
orden y FIR (no reutilizan ``evaluate_z``/``evaluate_s``), coherencia entre
unidades (F, omega, Hz) y entradas inválidas.
"""

import cmath
import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.transfer_function import (
    FrequencyPoint,
    TransferFunctionS,
    TransferFunctionZ,
)


@pytest.mark.parametrize("a", [0.5, -0.5, 0.9, -0.1])
@pytest.mark.parametrize("F", [0.0, 0.1, 0.25, 0.4, 0.5, 0.73])
def test_first_order_z_matches_closed_form(a, F):
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -a])
    p = tf.response_at(F)
    assert p.unit == "cycles/sample"
    closed = 1.0 / (1.0 + a * a - 2.0 * a * math.cos(2.0 * math.pi * F))
    assert p.mag_squared == pytest.approx(closed, rel=1e-12)
    assert p.magnitude == pytest.approx(math.sqrt(closed), rel=1e-12)
    assert p.gain_db == pytest.approx(10.0 * math.log10(closed), abs=1e-9)
    # misma frecuencia expresada en rad/muestra
    q = tf.response_at_omega(2.0 * math.pi * F)
    assert q.unit == "rad/sample"
    assert q.value == pytest.approx(p.value, abs=1e-12)


def test_fir_difference_phase_is_linear():
    # h = delta - delta[n-1]: H = 2j sin(w/2) e^{-jw/2}; fase pi/2 - w/2 en (0, 2pi)
    tf = TransferFunctionZ(b=[1.0, -1.0], a=[1.0])
    for w in (0.3, 1.0, 2.0, 3.0):
        p = tf.response_at_omega(w)
        assert p.magnitude == pytest.approx(2.0 * math.sin(w / 2.0), rel=1e-12)
        assert p.phase_rad == pytest.approx(math.pi / 2.0 - w / 2.0, abs=1e-12)
        assert p.phase_deg == pytest.approx(math.degrees(math.pi / 2.0 - w / 2.0), abs=1e-9)


def test_exact_zero_gives_minus_infinite_db():
    tf = TransferFunctionZ(b=[1.0, 1.0], a=[1.0])  # cero en z = -1 (F = 1/2)
    p = tf.response_at(0.5)
    assert p.magnitude == pytest.approx(0.0, abs=1e-15)
    if p.magnitude == 0.0:
        assert p.gain_db == float("-inf")
    assert FrequencyPoint(1.0, "Hz", 0j).gain_db == float("-inf")


@pytest.mark.parametrize("tau", [0.01, 2.0])
@pytest.mark.parametrize("f", [0.0, 1.0, 15.9, 1000.0])
def test_rc_lowpass_hz_matches_closed_form(tau, f):
    # H(s) = 1/(1 + s tau): |H|^2 = 1/(1 + (2 pi f tau)^2), fase -atan(2 pi f tau)
    tf = TransferFunctionS(num=[1.0], den=[tau, 1.0])
    p = tf.response_at_hz(f)
    x = 2.0 * math.pi * f * tau
    assert p.unit == "Hz"
    assert p.mag_squared == pytest.approx(1.0 / (1.0 + x * x), rel=1e-12)
    assert p.phase_rad == pytest.approx(-math.atan(x), abs=1e-12)
    q = tf.response_at_omega(2.0 * math.pi * f)
    assert q.unit == "rad/s"
    assert q.value == pytest.approx(p.value, abs=1e-15)


def test_cutoff_reads_minus_3db():
    tau = 0.005
    tf = TransferFunctionS(num=[1.0], den=[tau, 1.0])
    p = tf.response_at_hz(1.0 / (2.0 * math.pi * tau))
    assert p.mag_squared == pytest.approx(0.5, rel=1e-12)
    assert p.gain_db == pytest.approx(-3.0103, abs=1e-4)
    assert cmath.phase(p.value) == pytest.approx(-math.pi / 4.0, abs=1e-12)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), "x", None])
def test_invalid_frequencies_are_rejected(bad):
    tz = TransferFunctionZ(b=[1.0], a=[1.0, -0.5])
    ts = TransferFunctionS(num=[1.0], den=[1.0, 1.0])
    for call in (tz.response_at, tz.response_at_omega, ts.response_at_hz, ts.response_at_omega):
        with pytest.raises(SignalsError):
            call(bad)
