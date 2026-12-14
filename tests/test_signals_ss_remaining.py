# SPDX-License-Identifier: MIT
"""Tests de cierre SS-1/9/10/13 y BL-RF-12.

Oraculos: valores puntuales escritos a mano (parser), integracion
numerica Simpson en el test (Fourier cerrada y convolucion continua),
DFT directa backend (inferencia del eco) y formula de Friis cerrada.
"""

import cmath
import math

import pytest

from academic_core.domain.circuits.circuits.rf_sistemas import calc_ruido_rf
from academic_core.domain.circuits.signals.backend import backend
from academic_core.domain.circuits.signals.conv_view import (
    continuous_convolution_rect_pulses,
    periodic_rect_autocorrelation,
)
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
from academic_core.domain.circuits.signals.signal_expressions import (
    evaluate_continuous_expression,
    evaluate_signal_expression,
)
from academic_core.domain.circuits.signals.spectral_read import infer_echo_from_dft_magnitudes
from academic_core.domain.circuits.signals.transfer_function import fourier_coeffs_closed_form


# ---------------------------------------------------------------- SS-1 parser

def test_ss1_expression_parser_discrete():
    r = evaluate_signal_expression("2*delta[n-3] + 0.5^n*u[n]", 0, 5)
    assert r.signal.values == pytest.approx((1.0, 0.5, 0.25, 2.125, 0.0625, 0.03125))
    r2 = evaluate_signal_expression("p_4[n-2]", 0, 6)
    assert r2.signal.values == pytest.approx((0, 0, 1, 1, 1, 1, 0))
    r3 = evaluate_signal_expression("cos(0.5*n)*u[n]", 0, 2)
    assert r3.signal.values == pytest.approx((1.0, math.cos(0.5), math.cos(1.0)))
    r4 = evaluate_signal_expression("u[n] - u[n-3]", 0, 4)
    assert r4.signal.values == pytest.approx((1, 1, 1, 0, 0))
    r5 = evaluate_signal_expression("tooth_4[n]", 0, 5)
    assert r5.signal.values == pytest.approx((1.0, 0.75, 0.5, 0.25, 0.0, 0.0))
    r6 = evaluate_signal_expression("exp(-0.5*n)*u[n]", 0, 2)
    assert r6.signal.values == pytest.approx((1.0, math.exp(-0.5), math.exp(-1.0)))
    with pytest.raises(Exception):
        evaluate_signal_expression("cos(0.5*n) + sin(n+1)*t", 0, 3)  # mezcla n/t
    with pytest.raises(Exception):
        evaluate_signal_expression("foo[n]", 0, 3)
    with pytest.raises(Exception):
        evaluate_signal_expression("2*delta[n-]", 0, 3)


def test_ss1_continuous_expression():
    r = evaluate_continuous_expression("cos(2*t)*u[t]", [0.0, 0.25, 0.5])
    assert r.signal.values == pytest.approx((1.0, math.cos(0.5), math.cos(1.0)))
    assert r.signal.axis.step == pytest.approx(0.25)


# ---------------------------------------------------------------- SS-9 Fourier

def _numeric_coeffs(xfun, period, K, npts=4001):
    w0 = 2 * math.pi / period
    h = period / (npts - 1)
    xs = [i * h for i in range(npts)]
    vals = [xfun(t) for t in xs]
    out = {}
    for k in range(-K, K + 1):
        s = 0.0j
        for i, (t, xv) in enumerate(zip(xs, vals)):
            w = 1 if i in (0, npts - 1) else (4 if i % 2 else 2)
            s += w * xv * cmath.exp(complex(0, -k * w0 * t))
        out[k] = s * h / 3 / period
    return out


def test_ss9_closed_form_rect_pulse():
    T = 2.0
    def x(t):
        tt = t % T
        return 2.0 if (tt <= 0.3 or tt >= T - 0.3) else 0.0
    closed = fourier_coeffs_closed_form("rect_pulse", T, 5, amplitude=2.0, tau=0.3)
    num = _numeric_coeffs(x, T, 5, npts=40001)
    for k in closed:
        assert closed[k] == pytest.approx(num[k], abs=2e-4)


def test_ss9_closed_form_triangular_sawtooth_exponential():
    T = 2.0
    def x_tri(t):
        # Par con pico A=1 en t=0 (mod T): 1 - 4|t|/T para |t|<=T/2 centrado en 0.
        tt = (t + T / 2) % T - T / 2
        return 1.0 - 4.0 * abs(tt) / T if False else (1.0 - 2.0 * abs(tt) / (T / 2)) if abs(tt) <= T / 2 else 0.0
    # Definicion en el motor: pico A en t=0, -A en t=T/2: x = A*(1 - 4|t_c|/T) con t_c centrado en [-T/2,T/2]... se verifica contra la definicion impar-equivalente de abajo.
    def x_tri2(t):
        tt = (t + T / 2) % T - T / 2  # en [-1,1]
        return 1.0 - 2.0 * abs(tt)  # pico 1 en 0 (tt=0), -1 en |tt|=1
    closed = fourier_coeffs_closed_form("triangular", T, 5, amplitude=1.0)
    num = _numeric_coeffs(x_tri2, T, 5)
    for k in closed:
        assert closed[k] == pytest.approx(num[k], abs=2e-4)
    def x_saw(t):
        return 2.0 * ((t % T) / T)
    closed_s = fourier_coeffs_closed_form("sawtooth", T, 4, amplitude=2.0)
    num_s = _numeric_coeffs(x_saw, T, 4)
    for k in closed_s:
        assert closed_s[k] == pytest.approx(num_s[k], abs=2e-4)
    def x_exp(t):
        return math.exp(-(t % T) / 0.4)
    closed_e = fourier_coeffs_closed_form("exponential", T, 4, tau=0.4)
    num_e = _numeric_coeffs(x_exp, T, 4)
    for k in closed_e:
        assert closed_e[k] == pytest.approx(num_e[k], abs=2e-4)
    with pytest.raises(Exception):
        fourier_coeffs_closed_form("rect_pulse", T, 2, tau=5.0)


# ---------------------------------------------------------------- SS-10 continua

def test_ss10_continuous_rect_convolution_exact_and_numeric():
    pulse1 = (2.0, 0.0, 1.5)
    pulse2 = (1.0, 0.5, 2.0)
    ts = [-1.0, 0.0, 0.5, 1.0, 2.0, 2.5, 3.0, 3.5, 4.0]
    got = continuous_convolution_rect_pulses(ts, pulse1, pulse2)

    def numeric(t):
        # Integracion trapezoidal fina de la definicion.
        lo, hi = 0.0, 1.5
        n = 20001
        h = (hi - lo) / (n - 1)
        s = 0.0
        for i in range(n):
            u = lo + i * h
            w = 1 if i in (0, n - 1) else (4 if i % 2 else 2)
            x1 = 2.0 if 0.0 <= u <= 1.5 else 0.0
            x2 = 1.0 if 0.5 <= t - u <= 2.0 else 0.0
            s += w * x1 * x2
        return s * h / 3
    for t, g in zip(ts, got):
        assert g == pytest.approx(numeric(t), abs=2e-3)
    # Soporte exacto [0.5, 3.5].
    assert got[0] == 0.0 and got[-1] == 0.0


def test_ss10_periodic_rect_autocorrelation():
    taus = [0.0, 0.25, 0.5, 1.0, 2.0]
    got = periodic_rect_autocorrelation(taus, period=4.0, width=1.0, amplitude=2.0)
    assert got == pytest.approx((1.0, 0.75, 0.5, 0.0, 0.0))
    with pytest.raises(Exception):
        periodic_rect_autocorrelation(taus, period=1.0, width=2.0)


# ---------------------------------------------------------------- SS-13 eco

def test_ss13_infer_echo_from_dft_magnitudes():
    # Sistema eco a=0.8, L=50; respuesta impulsional ventana rectangular N=512.
    N, a, L = 512, 0.8, 50
    y = [0.0] * N
    y[0] = 1.0
    for mlt in range(1, 11):
        if mlt * L < N:
            y[mlt * L] = a ** mlt
    mags = [abs(v) for v in backend.fft([complex(v) for v in y], n=N)]
    inf = infer_echo_from_dft_magnitudes(mags, N)
    assert inf.L_est == pytest.approx(L, abs=2)
    assert inf.a_abs == pytest.approx(a, abs=0.03)
    assert inf.L_interval[0] <= L <= inf.L_interval[1]


# ---------------------------------------------------------------- BL-RF-12

def test_bl_rf12_friis_cascade_canonical_values():
    # Friis: F = F1 + (F2-1)/G1 con etapas (NF=3dB,G=10dB),(NF=6dB,G=0dB).
    r = calc_ruido_rf([(3, 10), (6, 0)], b="1 MHz")
    assert r.ok
    f_expected = 10 ** 0.3 + (10 ** 0.6 - 1.0) / 10.0
    assert float(r.valor["F"]) == pytest.approx(f_expected, rel=1e-12)
    assert float(r.valor["NF"]) == pytest.approx(10 * math.log10(f_expected), rel=1e-9)
    # Te = T0*(F-1) con T0=290 por defecto.
    assert float(r.valor["Te"]) == pytest.approx(290.0 * (f_expected - 1.0), rel=1e-9)