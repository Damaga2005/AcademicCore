# SPDX-License-Identifier: MIT
"""Validacion regla 11 - Tercera tanda de controles/parciales UPC Senyals i Sistemes.

Fuentes (PDFs aportados por el usuario, "tercera tanda"; 10 PDF = 8 examenes unicos,
porque el parcial 30-10-2024 viene partido en enunciado EE + soluciones P3 + Ej1/Ej2):
Primer Parcial 28-10-2022 Ej1 (solo Ej1), 1er control 24-03-2023, 1er control G10
28-10-2021, 1er control G20 2-11-2021, 1er control G10 26-10-2022 (SOLO enunciado),
Parcial 30-10-2024 (230913 EE), 1er control G30 22-10-2014, Examen Parcial 3-11-2025 QT.

Regla: el test transcribe enunciado + respuesta oficial; resuelve el motor.
Los dos ejercicios del control de 2022 sin solucion en el PDF se marcan como
derivados de la definicion (oraculo cerrado independiente), NO como respuesta
oficial. Catalogo trazable: docs/labs/SIGNALS_EXAMENES_TANDA3.md.
"""

import cmath
import math

import pytest
from academic_core.domain.signals.symbolic_piecewise import PiecewiseSignal
from academic_core.domain.signals.symbolic_core import equivalent
import sympy as sp

from academic_core.domain.signals.symbolic_sequences import (
    SymbolicSequence,
)

from academic_core.domain.signals.conv_view import (
    continuous_convolution_rect_pulses,
    linear_convolve_discrete,
)
from academic_core.domain.signals.library import cosine_t, exponential_t, pulse_pL, rect_pulse_t
from academic_core.domain.signals.memoryless_systems import signum
from academic_core.domain.signals.lti import EchoFIR, ReverberatorIIR
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
    delta_train_response,
)


def _sig(values, origin=0.0, step=1.0, kind=SignalKind.DIGITAL):
    return Signal(kind=kind, axis=Axis(origin, step, len(values)), values=tuple(values))


def _coeffs(T0, fn, K):
    rep = FourierSeriesAnalyzer(T0).analyze_function(fn, max_harmonic_K=K)
    return dict(rep.c_k)


def _at(sig, x):
    vals = [float(v) for v in sig.values]
    lags = [sig.axis.origin + i * sig.axis.step for i in range(len(vals))]
    i = min(range(len(lags)), key=lambda j: abs(lags[j] - x))
    return vals[i]


def _lam(u):
    return max(0.0, 1.0 - abs(u))


# --------------------------------------------------------------- 2022-10-28 Ej1

def test_es87_parcial2022_cascada_h1_delta5_h1():
    """Primer Parcial 28-10-2022 Ej1 (solo viene el Ej1): h=h1*delta[n-5]*h1,
    h1[n]=e^{-alpha n}u[n]. Oficial e/f: h2=h1*h1, h2[n]=e^{-alpha n}(n+1)u[n];
    h[n]=e^{-alpha(n-5)}(n-4)u[n-5] (primer no nulo en n=5);
    x[n]=-delta[n-4] => y[n]=-h[n-4]=-e^{-alpha(n-9)}(n-8)u[n-9].

    Regla 11 (2026-12-19, motor simbolico): alpha queda simbolico (antes la
    prueba elegia alpha=0.5). El motor convoluciona (``SymbolicSequence``:
    sumas cerradas de SymPy) y la igualdad con la oficial es exacta
    (``equals``: por tramos entre inicios y en cada inicio).
    """
    n = sp.Symbol("n", integer=True)
    alpha = sp.Symbol("alpha", positive=True)
    h1 = SymbolicSequence.causal(sp.exp(-alpha * n), n, start=0)
    h2 = h1.convolve(h1)
    assert h2.equals(SymbolicSequence.causal(sp.exp(-alpha * n) * (n + 1), n, start=0))
    h = h1.convolve(SymbolicSequence.impulse(n, coef=1, at=5)).convolve(h1)
    assert h.equals(SymbolicSequence.causal(sp.exp(-alpha * (n - 5)) * (n - 4), n, start=5))
    assert h.first_nonzero_index() == 5
    y = SymbolicSequence.impulse(n, coef=-1, at=4).convolve(h)
    assert y.equals(SymbolicSequence.causal(-sp.exp(-alpha * (n - 9)) * (n - 8), n, start=9))


# --------------------------------------------------------------- 2023-03-24

def test_es88_control2023_media_movil_tonos_y_trapecio():
    """1er control 24-03-2023 Ej1 (T=20 ms): h(t)=(1/T)Pi(t/T), H(f)=sinc(Tf),
    ceros en k*50 Hz (k!=0), H(0)=1, H(25)=0.6366, H(150)=0. Oficial Ej1.5:
    x=-2+4cos(2pi150t)+2sin(2pi25t) => y=-2+1.2732sin(2pi25t). Ej1.6:
    x=5Pi((t-T)/(2T)) => trapecio 0/2.5/5/5/2.5/0 y energia Ey=0.833.

    Regla 11 (2026-12-19): el nucleo lo genera el motor (``rect_pulse_t``), H(f)
    sale de ``fourier_transform_at_hz`` y la salida del Ej1.5 de filtrar la serie
    de x (``through_impulse_response``); la prueba ya no discretiza h ni escribe
    y(t). Py=0 por ``asymptotic_average_power`` (soporte finito).
    """
    T = 0.02
    h = rect_pulse_t(A=1.0 / T, t0=0.0, T=T, dt=1e-5)
    assert abs(h.fourier_transform_at_hz(0.0)) == pytest.approx(1.0, abs=1e-9)
    assert abs(h.fourier_transform_at_hz(25.0)) == pytest.approx(0.6366, abs=1e-4)
    for f in (50.0, 100.0, 150.0):
        assert abs(h.fourier_transform_at_hz(f)) == pytest.approx(0.0, abs=1e-9)
    xs = FourierSeriesAnalyzer(1.0 / 25.0).analyze_function(
        lambda t: -2.0 + 4.0 * math.cos(2.0 * math.pi * 150.0 * t) + 2.0 * math.sin(2.0 * math.pi * 25.0 * t),
        max_harmonic_K=6)
    ys = xs.through_impulse_response(h)
    assert ys.dc_component == pytest.approx(-2.0, abs=1e-9)
    assert ys.amplitude(1) == pytest.approx(1.2732, abs=1e-4)
    assert ys.amplitude(6) == pytest.approx(0.0, abs=1e-9)
    ts = [-0.02, 0.0, 0.01, 0.02, 0.03, 0.04, 0.05]
    trap = continuous_convolution_rect_pulses(ts, (5.0, 0.0, 2 * T), (1.0 / T, -T / 2.0, T / 2.0))
    assert trap == pytest.approx([0.0, 2.5, 5.0, 5.0, 5.0, 2.5, 0.0], abs=1e-9)
    dt = 0.0001
    dense = [-0.02 + i * dt for i in range(801)]
    yv = continuous_convolution_rect_pulses(dense, (5.0, 0.0, 2 * T), (1.0 / T, -T / 2.0, T / 2.0))
    esig = _sig(yv, origin=-0.02, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert esig.energy() == pytest.approx(0.833, abs=2e-3)
    assert esig.asymptotic_average_power() == 0.0


def test_es89_control2023_recursivo_menos_medio():
    """1er control 24-03-2023 Ej2.1-3 (a=-1/2): y[n]=x[n]-(1/2)y[n-1];
    h[n]=suma (-1/2)^k delta[n-k]; H(F)=2/(2+e^{-j2piF}),
    |H|^2=4/(5+4cos2piF): |H(0)|^2=4/9, |H(0.25)|^2=4/5, H(0.5)=2 (paso-altes).
    x[n]=6-2sin(pi n)=6 => y=4 en regimen permanente.
    """
    tf = TransferFunctionZ(b=[1.0], a=[1.0, 0.5])
    assert tf.response_at(0.0).mag_squared == pytest.approx(4.0 / 9.0)
    assert tf.response_at(0.5).value == pytest.approx(complex(2.0, 0.0))
    assert tf.response_at(0.25).mag_squared == pytest.approx(0.8)
    assert list(tf.impulse_response(4)) == pytest.approx([1.0, -0.5, 0.25, -0.125])
    y = tf.filter([6.0 - 2.0 * math.sin(math.pi * n) for n in range(50)])
    assert y[-1] == pytest.approx(4.0, abs=1e-6)


def test_es90_control2023_filtro_modulado_paso_bajas():
    """1er control 24-03-2023 Ej2.4-6: h1[n]=h[n]cos(pi n)=h[n](-1)^n;
    H1(F)=2/(2-e^{-j2piF}), |H1|^2=4/(5-4cos2piF): H1(0)=2, H1(0.5)=2/3
    (paso-bajas). Sin modulador: h1[n]=suma (1/2)^k delta[n-k].
    x[n]=2+6cos(pi n) => y[n]=4+4cos(pi n) (8 en n par, 0 en n impar).
    ERRATA oficial (p.7): escribe y[n]=x[n]+b*x[n-1]; la recurrencia
    correcta es y[n]=x[n]+b*y[n-1] (la que valida el motor).
    """
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -0.5])
    assert tf.response_at(0.0).value == pytest.approx(complex(2.0, 0.0))
    assert tf.response_at(0.5).value == pytest.approx(complex(2.0 / 3.0, 0.0))
    assert tf.response_at(0.25).mag_squared == pytest.approx(0.8)
    assert list(tf.impulse_response(4)) == pytest.approx([1.0, 0.5, 0.25, 0.125])
    y = tf.filter([2.0 + 6.0 * math.cos(math.pi * n) for n in range(50)])
    assert y[44:50] == pytest.approx([8.0, 0.0, 8.0, 0.0, 8.0, 0.0], abs=1e-6)


def test_es91_control2023_tren_triangular_dsf_y_constante():
    """1er control 24-03-2023 Ej3: x(t)=suma 2Lambda((t-3kT)/(2T)), T=5/3 ms
    (periodo 3T del sumatorio, fp=200 Hz). Oficial: Ck=(4/3)sinc^2(2k/3):
    C0=4/3, C1=0.2280, C2=0.0570, C3=0, C4=0.0142, C5=0.0091.
    Filtro h=600Pi(200(t-1/400)): H(f)=3sinc(f/200)e^{-jpi f/200}; H(k*200)=0
    para k!=0 y H(0)=3 => y(t)=4 constante.

    Regla 11 (2026-12-19): x con su T real; H por ``fourier_transform_at_hz``
    del pulso del enunciado y y(t) por ``through_impulse_response`` (componente
    continua 4 y armonicos nulos); la prueba ya no reescala ni convoluciona.
    """
    T = (5.0 / 3.0) * 1e-3
    def xt(t):
        tt = t % (3.0 * T)
        return 2.0 * (_lam(tt / (2.0 * T)) + _lam((tt - 3.0 * T) / (2.0 * T)))
    rep = FourierSeriesAnalyzer(3.0 * T).analyze_function(xt, max_harmonic_K=6, quad_points=3000)
    c = dict(rep.c_k)
    tabla = {0: 1.3333, 1: 0.2280, 2: 0.0570, 3: 0.0, 4: 0.0142, 5: 0.0091, 6: 0.0}
    for k, oficial in tabla.items():
        assert abs(c[k]) == pytest.approx(oficial, abs=6e-3)
    h = rect_pulse_t(A=600.0, t0=1.0 / 400.0, T=1.0 / 200.0, dt=1e-6)
    assert abs(h.fourier_transform_at_hz(0.0)) == pytest.approx(3.0, abs=1e-9)
    for k in range(1, 6):
        assert abs(h.fourier_transform_at_hz(200.0 * k)) == pytest.approx(0.0, abs=1e-9)
    y = rep.through_impulse_response(h)
    assert y.dc_component == pytest.approx(4.0, abs=1e-3)
    for k in range(1, 7):
        assert y.amplitude(k) == pytest.approx(0.0, abs=1e-9)


# --------------------------------------------------------------- G10 2021-10-28

def test_es92_g10_2021_exponencial_h_y_f3db():
    """1er control G10 28-10-2021 Ej1.1/2/4: h(t)=e^{-t/2}u(t). Oficial:
    causal, estable (integral |h|=H(0)=2), 1/100 del maximo en t1=9.2103 s;
    H(f)=2/(1+j4pif), |H|^2=4/(1+(4pif)^2); max/1000 en f1=79.58 Hz.
    ERRATA oficial: f3dB impresa 0.796 Hz; 1/(4pi)=0.0796 Hz (el motor da
    |H(f3dB)|^2=2, mitad de 4: se aserta el correcto).
    """
    tf = TransferFunctionS.from_exponential_impulse(A=1.0, tau=2.0)  # h=e^{-t/2}u(t)
    assert tf.poles()[0] == pytest.approx(complex(-0.5, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(2.0, 0.0))
    assert tf.response_at_hz(79.58).magnitude == pytest.approx(0.002, abs=1e-6)
    # f3dB del motor: 0.0796 Hz; la oficial imprime 0.796 (errata x10, ver docstring)
    assert tf.half_power_hz() == pytest.approx(0.0796, abs=1e-4)
    assert tf.cutoff_hz(drop_db=60.0) == pytest.approx(79.58, abs=0.01)  # max/1000 (oficial)
    hs = exponential_t(A=1.0, tau=2.0, dt=0.001, t_start=0.0, t_end=12.0)
    assert hs.first_time_below(0.01) == pytest.approx(9.2103, abs=0.002)


def test_es93_g10_2021_exp_por_rectangulo():
    """1er control G10 28-10-2021 Ej1.3: fo=0, x(t)=Pi(t/10) (rect [-5,5]).
    Oficial: y(t)=2(1-e^{-(t+5)/2})Pi(t/10)+24.2e^{-t/2}u(t-5)
    (24.2 = 2(e^{5/2}-e^{-5/2})). Convolucion muestreada dt=0.01.
    """
    dt = 0.01
    xs = _sig([1.0 if -5.0 <= -15.0 + i * dt < 5.0 else 0.0 for i in range(4000)],
              origin=-15.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    hs = _sig([math.exp(-(i * dt) / 2.0) for i in range(3000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    y = xs.convolve(hs)

    def yexp(t):
        if t < -5.0:
            return 0.0
        if t <= 5.0:
            return 2.0 * (1.0 - math.exp(-(t + 5.0) / 2.0))
        return 2.0 * math.exp(-t / 2.0) * (math.exp(2.5) - math.exp(-2.5))

    for t in (-6.0, 0.0, 2.5, 5.0, 8.0, 12.0):
        assert _at(y, t) == pytest.approx(yexp(t), abs=0.02)


def test_es94_g10_2021_modulador_filtrado_aprox6():
    """1er control G10 28-10-2021 Ej1.6/7: x=6cos(2pi50t)+4sin(2pi200t),
    modulada por cos(2pi fo t), fo=50 Hz, y filtrada por h(t)=e^{-t/2}u(t).
    Oficial: tonos en 0 (amp. 3), 100, 150, 250 Hz; H(0)=2 y |H(100)|=0.0016,
    |H(150)|=0.0011, |H(250)|=0.0006; y(t) ~ 6 constante.

    Regla 11 (2026-12-19): el motor descompone la senal modulada (serie de
    Fourier de x(t)cos(2pi fo t), sistema del enunciado) y la filtra
    (``through_transfer_function``); la prueba ya no calcula 3*H(0).
    """
    tf = TransferFunctionS.from_exponential_impulse(A=1.0, tau=2.0)
    for f, oficial in ((100.0, 0.0016), (150.0, 0.0011), (250.0, 0.0006)):
        assert tf.response_at_hz(f).magnitude == pytest.approx(oficial, abs=6e-5)
    v = FourierSeriesAnalyzer(1.0 / 50.0).analyze_function(
        lambda t: (6.0 * math.cos(2.0 * math.pi * 50.0 * t) + 4.0 * math.sin(2.0 * math.pi * 200.0 * t))
        * math.cos(2.0 * math.pi * 50.0 * t), max_harmonic_K=5)
    assert v.dc_component == pytest.approx(3.0, abs=1e-9)
    assert v.nonzero_harmonic_frequencies_hz() == pytest.approx([100.0, 150.0, 250.0])
    y = v.through_transfer_function(tf)
    assert y.dc_component == pytest.approx(6.0, abs=1e-9)


def test_es95_g10_2021_ecualizador_dos_bandas():
    """1er control G10 28-10-2021 Ej2 (A=0.8, B=0.2): y1=A(x[n]+x[n-1])
    (paso-bajas), y2=B(x[n]-x[n-1]) (paso-altes). Con x[n]=2+sin(pi n/2)
    +4cos(pi n): oficial y1=3.2+1.1314sin(pi n/2-pi/4);
    y2=0.2828sin(pi n/2+pi/4)+1.6cos(pi n);
    y=3.2+1.1662sin(pi n/2-0.5404)+1.6cos(pi n).
    """
    x = [2.0 + math.sin(math.pi * n / 2.0) + 4.0 * math.cos(math.pi * n) for n in range(40)]
    h1 = TransferFunctionZ(b=[0.8, 0.8], a=[1.0])
    h2 = TransferFunctionZ(b=[0.2, -0.2], a=[1.0])
    y1, y2, y = h1.filter(x), h2.filter(x), h1.parallel(h2).filter(x)

    def e1(n):
        return 3.2 + 1.1314 * math.sin(math.pi * n / 2.0 - math.pi / 4.0)

    def e2(n):
        return 0.2828 * math.sin(math.pi * n / 2.0 + math.pi / 4.0) + 1.6 * math.cos(math.pi * n)

    def ey(n):
        return 3.2 + 1.1662 * math.sin(math.pi * n / 2.0 - 0.5404) + 1.6 * math.cos(math.pi * n)

    for n in range(5, 40):
        assert y1[n] == pytest.approx(e1(n), abs=2e-3)
        assert y2[n] == pytest.approx(e2(n), abs=2e-3)
        assert y[n] == pytest.approx(ey(n), abs=2e-3)


# --------------------------------------------------------------- G20 2021-11-02

def test_es96_g20_2021_exponencial_h_y_f3db():
    """1er control G20 2-11-2021 Ej1.1/2/4: h(t)=100e^{-200t}u(t). Oficial:
    causal, estable (integral |h|=H(0)=0.5), 1/100 del maximo en t1=23 ms;
    H(f)=100/(200+j2pif); f1 (max/1000) =31.831 kHz; f3dB=100/pi=31.83 Hz.
    """
    tf = TransferFunctionS.from_exponential_impulse(A=100.0, tau=0.005)  # h=100e^{-200t}u(t)
    assert tf.poles()[0] == pytest.approx(complex(-200.0, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(0.5, 0.0))
    assert tf.response_at_hz(31831.0).magnitude == pytest.approx(0.0005, abs=2e-7)
    assert tf.half_power_hz() == pytest.approx(31.83, abs=0.01)  # f3dB oficial 100/pi
    assert tf.cutoff_hz(drop_db=60.0) == pytest.approx(31831.0, rel=1e-4)  # f1 oficial
    hs = exponential_t(A=100.0, tau=0.005, dt=1e-6, t_start=0.0, t_end=0.03)
    assert hs.first_time_below(0.01) == pytest.approx(0.023, abs=2e-4)


def test_es97_g20_2021_exp_por_rectangulo():
    """1er control G20 2-11-2021 Ej1.3: fo=0, x(t)=Pi(25t) (rect [-0.02,0.02]).
    Oficial: y=0.5(1-e^{-200(t+0.02)})Pi(25t)+27.3e^{-200t}u(t-0.02)
    (27.3 = 0.5(e^4-e^{-4})). Convolucion muestreada dt=2e-5.
    """
    dt = 2e-5
    xs = _sig([1.0 if abs(-0.1 + i * dt) < 0.02 else 0.0 for i in range(12500)],
              origin=-0.1, step=dt, kind=SignalKind.ANALOG_MODEL)
    hs = _sig([100.0 * math.exp(-200.0 * i * dt) for i in range(5000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    y = xs.convolve(hs)

    def yexp(t):
        if t < -0.02:
            return 0.0
        if t <= 0.02:
            return 0.5 * (1.0 - math.exp(-200.0 * (t + 0.02)))
        return 0.5 * (math.exp(4.0) - math.exp(-4.0)) * math.exp(-200.0 * t)

    for t in (-0.03, 0.0, 0.01, 0.02, 0.03, 0.05):
        assert _at(y, t) == pytest.approx(yexp(t), abs=0.01)


def test_es98_g20_2021_modulador_filtrado_casi_nulo():
    """1er control G20 2-11-2021 Ej1.6/7: x=4sin(2pi16k t)+3cos(2pi50k t),
    fo=16 kHz. Tras modular: tonos en 32k, 34k, 66k Hz. Oficial: Y(f)~0
    (|H|<1/2000) con |H(32000)|=0.4973e-3, |H(34000)|=0.4681e-3,
    |H(66000)|=0.2411e-3 (se asertan los tres).
    """
    tf = TransferFunctionS.from_exponential_impulse(A=100.0, tau=0.005)
    for f, exp in ((32000.0, 0.4973e-3), (34000.0, 0.4681e-3), (66000.0, 0.2411e-3)):
        hv = tf.response_at_hz(f)
        assert hv.magnitude == pytest.approx(exp, abs=6e-7)
        assert hv.magnitude < 5e-4


def test_es99_g20_2021_ecualizador_bandas_intercambiadas():
    """1er control G20 2-11-2021 Ej2 (A=0.8, B=0.2, signos contrarios a G10):
    y1=A(x[n]-x[n-1]) (paso-altes), y2=B(x[n]+x[n-1]) (paso-bajas).
    Con x[n]=1+2sin(pi n/2)+cos(pi n): oficial
    y1=2.27sin(pi n/2+pi/4)+1.6cos(pi n); y2=0.4+0.57sin(pi n/2-pi/4);
    y=0.4+2.3324sin(pi n/2+0.5404)+1.6cos(pi n). (2.27/0.57 son el
    redondeo oficial de 1.6sqrt2=2.2627 y 0.4sqrt2=0.5657.)
    """
    x = [1.0 + 2.0 * math.sin(math.pi * n / 2.0) + math.cos(math.pi * n) for n in range(40)]
    h1 = TransferFunctionZ(b=[0.8, -0.8], a=[1.0])
    h2 = TransferFunctionZ(b=[0.2, 0.2], a=[1.0])
    y1, y2, y = h1.filter(x), h2.filter(x), h1.parallel(h2).filter(x)

    def e1(n):
        return 2.2627 * math.sin(math.pi * n / 2.0 + math.pi / 4.0) + 1.6 * math.cos(math.pi * n)

    def e2(n):
        return 0.4 + 0.5657 * math.sin(math.pi * n / 2.0 - math.pi / 4.0)

    def ey(n):
        return 0.4 + 2.3324 * math.sin(math.pi * n / 2.0 + 0.5404) + 1.6 * math.cos(math.pi * n)

    for n in range(5, 40):
        assert y1[n] == pytest.approx(e1(n), abs=2e-3)
        assert y2[n] == pytest.approx(e2(n), abs=2e-3)
        assert y[n] == pytest.approx(ey(n), abs=2e-3)


# --------------------------------------------------------------- 2022 G10 (solo enunciado)

def test_es100_g10_2022_media_movil_5_derivado():
    """1er control G10 26-10-2022 Ej1: SOLO enunciado en el PDF (sin solucion
    oficial). y[n]=(1/5)sum_{m=n-4..n} x[m]: h[n]=(1/5)p5[n] (causal,
    estable, suma|h|=1), H(0)=1, H(F)=0 en F=k/5 (k=1..4), respuesta al
    escalon en rampa 0.2,0.4,...,1. Valores derivados de la definicion
    (oraculo cerrado), no respuesta oficial: ver catalogo.
    """
    tf = TransferFunctionZ(b=[0.2] * 5, a=[1.0])
    assert list(tf.impulse_response(6)) == pytest.approx([0.2] * 5 + [0.0])
    assert tf.evaluate_z(1.0 + 0j) == pytest.approx(complex(1.0, 0.0))
    assert abs(tf.evaluate_z(cmath.exp(2j * math.pi * 0.2))) < 1e-12
    assert tf.filter([1.0] * 8) == pytest.approx([0.2, 0.4, 0.6, 0.8, 1.0, 1.0, 1.0, 1.0])


def test_es101_g10_2022_inversion_banda_digital_derivado():
    """1er control G10 26-10-2022 Ej2: SOLO enunciado (sin solucion oficial).
    Inversion de banda B=8 kHz: f -> B-f (2 kHz->6 kHz, 3 kHz->5 kHz).
    Implementacion digital con fs=2B=16 kHz: multiplicar por (-1)^n
    desplaza el espectro F=0.5 (10/11 kHz se pliegan a -6/-5 kHz).
    Se aserta la igualdad de secuencias muestreadas, derivada de la
    definicion, no oficial.
    """
    ns = list(range(64))
    xb = [2.0 * math.cos(2.0 * math.pi * 2.0 * n / 16.0) + math.cos(2.0 * math.pi * 3.0 * n / 16.0) for n in ns]
    yb = [((-1) ** n) * v for n, v in enumerate(xb)]
    ye = [2.0 * math.cos(2.0 * math.pi * 6.0 * n / 16.0) + math.cos(2.0 * math.pi * 5.0 * n / 16.0) for n in ns]
    assert yb == pytest.approx(ye, abs=1e-9)


# --------------------------------------------------------------- 2024-10-30 (EE/P3)

def test_es102_parcial2024_suma_11_terminos():
    """Parcial 30-10-2024 Ej1 (230913 EE; solucion SST 2024-10-30):
    y[n]=sum_{m=n-10..n} x[m], h[n]=p11[n] (0<=n<=10), causal y estable
    (suma|h|=11<inf). |H(0)|=11, ceros en F=k/11.
    x[n]=0.5^n u[n]: transitorio 2(1-0.5^{n+1}) (0<=n<=10) y permanente
    2047*0.5^n (n>10). ERRATA oficial: imprime 2.47e3 en vez de 2047
    (se aserta el correcto).
    Ap.6: x[n]=5(-1)^n (fm=4 kHz, fx=2 kHz) => y[n]=x[n] (ventana impar).
    """
    tf = TransferFunctionZ(b=[1.0] * 11, a=[1.0])
    assert list(tf.impulse_response(12)) == pytest.approx([1.0] * 11 + [0.0])
    assert tf.response_at(0.0).value == pytest.approx(complex(11.0, 0.0))
    for k in (1, 2, 5):  # ceros oficiales en F = k/11
        assert tf.response_at(k / 11).magnitude < 1e-9
    y = tf.filter([0.5 ** n for n in range(60)])
    assert y[0] == pytest.approx(1.0)
    assert y[10] == pytest.approx(2.0 * (1.0 - 0.5 ** 11))
    assert y[20] == pytest.approx(2047.0 * 0.5 ** 20)
    ya = tf.filter([5.0 * ((-1) ** n) for n in range(30)])
    assert ya[10:16] == pytest.approx([5.0, -5.0, 5.0, -5.0, 5.0, -5.0])
    h = _sig(tf.impulse_response(40))
    assert h.absolute_sum() == pytest.approx(11.0)  # estable (h causal por construccion)


def test_es103_parcial2024_signo_y_filtro_rect_modulado():
    """Parcial 30-10-2024 Ej2 (solucion SST Ej2): z=sign(x),
    x(t)=10cos(2pi*2k t) => z(t) cuadrada +-1 de periodo 0.5 ms.
    h(t)=2Pi((t-T/2)/T)cos(2pi(2/T)t), T=1 ms. Oficial: H(2kHz)=1e-3 y el
    resto de armonicos impares cae en ceros de H => y(t)=(4/pi)1e-3
    cos(2pi2000t); con entrada directa x: y=10e-3 cos(2pi2000t).

    Regla 11 (2026-12-19): el motor aplica sign (``signum``), construye h con
    sus generadores y filtra la serie (``through_impulse_response``).
    Tolerancias: 1e-8 en amplitud (muestreo dt=1 us de la cuadrada y de h).
    """
    T = 1e-3
    dt = 1e-6
    rect = rect_pulse_t(A=2.0, t0=T / 2.0, T=T, dt=dt)
    h = rect * cosine_t(A=1.0, f=2.0 / T, dt=dt, duration=rect.axis.count * dt, t_start=rect.axis.origin)
    x = cosine_t(A=10.0, f=2000.0, dt=dt, duration=0.0005)
    yz = FourierSeriesAnalyzer(0.0005).analyze_signal(signum(x), max_harmonic_K=9).through_impulse_response(h)
    assert yz.amplitude(1) == pytest.approx((4.0 / math.pi) * 1e-3, abs=1e-8)
    for k in (0, 2, 3, 4, 5, 6, 7, 8, 9):
        assert yz.amplitude(k) == pytest.approx(0.0, abs=1e-8)
    yx = FourierSeriesAnalyzer(0.0005).analyze_signal(x, max_harmonic_K=3).through_impulse_response(h)
    assert yx.amplitude(1) == pytest.approx(10e-3, abs=1e-8)


def test_es104_parcial2024_dtmf_digital_pulsos():
    """Parcial 30-10-2024 Ej3 (soluciones P3): digito 6 continuo, fi=1477 Hz.
    Analogico: yi(t)=1/2 constante tras el paso-bajos (Bh<707 Hz), Pyi=1/4.
    Digital (definicion del enunciado yi[n]=pLy[n], Ly=1000; h2[n]=pL2[n],
    L2=100): z=p1000*p100 con rampa 1+n (0<=n<100), meseta 100
    (100<=n<1000), bajada 1100-(n+1); maximo 100 en 99<=n<=999.
    NOTA: el factor analogico 1/2 no se arrastra a la parte digital
    (el enunciado define yi[n]=pLy de altura 1): ver catalogo.
    """
    yi = _sig([0.5] * 1000, step=0.001, kind=SignalKind.ANALOG_MODEL)
    assert yi.average_power == pytest.approx(0.25)
    r = linear_convolve_discrete(pulse_pL(1000), pulse_pL(100))
    z = r.signal
    assert _at(z, 0.0) == pytest.approx(1.0)
    assert _at(z, 50.0) == pytest.approx(51.0)
    assert _at(z, 100.0) == pytest.approx(100.0)
    assert _at(z, 999.0) == pytest.approx(100.0)
    assert _at(z, 1000.0) == pytest.approx(99.0)
    assert _at(z, 1098.0) == pytest.approx(1.0)
    assert r.n_fin == 1098


def test_es105_parcial2024_dtmf_recursivo_maximo10():
    """Parcial 30-10-2024 Ej3.2c: filtro alternativo z[n]=yi[n]+0.9z[n-1]
    con yi[n]=p1000[n]: z[n]=10(1-0.9^{n+1}) en el pulso; maximo 10 en
    nmax=999 (valor y posicion oficiales).
    """
    rev = ReverberatorIIR(a=0.9, L=1)
    assert rev.is_stable is True
    z = rev.process([1.0] * 1000)
    assert z[999] == pytest.approx(10.0, abs=1e-9)
    assert z[0] == pytest.approx(1.0)


# --------------------------------------------------------------- 2014 G30 y 2025 QT (eco)

def test_es106_g30_2014_eco_triangular_energias():
    """1er control G30 22-10-2014 Ej3/4: y=x(t)+a x(t-To), a=1/2,
    x(t)=2Lambda(2t/To). Oficial: Ex=4To/3, Ey=5To/3, Px=Py=0 (soporte finito).

    Regla 11 (2026-12-19, motor simbolico): To simbolico (antes To=1 elegido
    por la prueba). Energias por integracion exacta de ``PiecewiseSignal``.
    """
    t = sp.Symbol("t", real=True)
    To = sp.Symbol("T_o", positive=True)
    x = PiecewiseSignal.triangle(2, center=0, half_width=To / 2, t=t, scale=To)
    y = x + x.delayed(To).scaled(sp.Rational(1, 2))
    assert equivalent(x.energy(), 4 * To / 3)
    assert equivalent(y.energy(), 5 * To / 3)
    assert x.average_power() == 0 and y.average_power() == 0


def test_es107_g30_2014_cancelador_digital_y_a_menos2():
    """1er control G30 22-10-2014 Ej6/8/9: inverso b=-a=-1/2, T1=To;
    digital fm=200 Hz, To=1/2 s => D=100, hd[n]=suma (-1/2)^k delta[n-100k];
    hd[1000]=1/1024<0.001. Con a=-2 (b=2) el cancelador es inestable.

    Regla 11 (2026-12-19): D lo da el motor desde To y fm (``from_delay``); se
    quito la recuperacion con la instancia To=1 elegida por la prueba.
    """
    rev = ReverberatorIIR.from_delay(-0.5, delay_s=0.5, fm_hz=200.0)
    assert rev.L == 100
    assert rev.is_stable is True
    hd = rev.impulse_response(1001).values
    assert hd[0] == pytest.approx(1.0)
    assert hd[100] == pytest.approx(-0.5)
    assert hd[1000] == pytest.approx(1.0 / 1024.0)
    assert ReverberatorIIR.from_delay(2.0, delay_s=0.5, fm_hz=200.0).is_stable is False


def test_es108_qt2025_eco_rectangular_y_H():
    """Examen Parcial QT 3-11-2025 Ej1.3/4/5: y=x+ax(t-To), a=1/2,
    x(t)=2Pi(t/To). Oficial: H1(f)=1+(1/2)e^{-j2piTo f}, |H1|^2=5/4+cos(2piTo f);
    con To=1 ms: max 1.5 en f=1000M Hz, min 0.5 en f=500+1000M Hz.

    Regla 11 (2026-12-19): H1 la evalua el motor sobre el eco continuo
    (``delta_train_response`` con To=1 ms del enunciado). Ex=4To y Ey=5To se
    comparan con To=1 ms (dato del enunciado): x con ``rect_pulse_t`` y el eco
    con ``EchoFIR.from_delay``; Px=Py=0 por ``asymptotic_average_power``.
    Tolerancia 0.2 % (bordes del pulso muestreados con dt=To/1000).
    """
    To = 1e-3
    x = rect_pulse_t(A=2.0, t0=0.0, T=To, dt=To / 1000.0, t_start=-To, t_end=3.0 * To)
    y = _sig(EchoFIR.from_delay(0.5, delay_s=To, fm_hz=1000.0 / To).process(list(x.values)),
             origin=x.axis.origin, step=x.axis.step, kind=SignalKind.ANALOG_MODEL)
    assert x.energy() == pytest.approx(4.0 * To, rel=2e-3)
    assert y.energy() == pytest.approx(5.0 * To, rel=2e-3)
    assert x.asymptotic_average_power() == 0.0 and y.asymptotic_average_power() == 0.0
    taps = [(1.0, 0.0), (0.5, To)]
    for f in (0.0, 1000.0, 3000.0):
        assert abs(delta_train_response(taps, 2.0 * math.pi * f)) == pytest.approx(1.5, abs=1e-12)
    for f in (500.0, 1500.0):
        assert abs(delta_train_response(taps, 2.0 * math.pi * f)) == pytest.approx(0.5, abs=1e-12)
    for f in (250.0, 123.0):
        oficial_mod2 = 1.25 + math.cos(2.0 * math.pi * To * f)
        assert abs(delta_train_response(taps, 2.0 * math.pi * f)) == pytest.approx(math.sqrt(oficial_mod2), abs=1e-12)


def test_es109_qt2025_cuadrada_dsf_y_fundamental():
    """Examen Parcial QT 3-11-2025 Ej2: x(t) cuadrada +-2 (A=2), T=5 ms,
    periodo Tp=4T=20 ms, fp=50 Hz. Oficial: Ck=0 si k par (incl. C0);
    |C1|=1.2732, |C3|=0.4244, |C5|=0.2546, |C7|=0.1819 (Px=4 exacto);
    paso-bajos con 50<Bh<150 Hz aisla el fundamental:
    y(t)=2.5465cos(2pi50t), Py=2C1^2=3.2423.
    """
    def xfun(t):
        tt = t % 4.0
        return 2.0 if (tt < 1.0 or tt >= 3.0) else -2.0

    c = _coeffs(4.0, xfun, 8)
    tabla = {0: 0.0, 1: 1.2732, 2: 0.0, 3: 0.4244, 4: 0.0, 5: 0.2546, 6: 0.0, 7: 0.1819, 8: 0.0}
    for k, exp in tabla.items():
        assert abs(c[k]) == pytest.approx(exp, abs=6e-3)
    dt = 0.002
    xs = _sig([xfun(i * dt) for i in range(2000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.average_power == pytest.approx(4.0, abs=2e-3)
    rep = FourierSeriesAnalyzer(4.0).analyze_function(xfun, max_harmonic_K=8)
    assert rep.power_in_band(1, 1) == pytest.approx(3.2423, abs=6e-3)  # Py: paso-bajos ideal con solo k=+-1
    assert rep.amplitude(1) == pytest.approx(2.5465, abs=6e-3)  # y(t) = 2.5465 cos(2 pi 50 t)
