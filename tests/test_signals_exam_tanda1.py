# SPDX-License-Identifier: MIT
"""Validacion regla 11 - Primera tanda de examenes UPC Senyals i Sistemes (230913).

Fuentes (PDFs aportados por el usuario, \"primera tanda\", 12 ficheros = 11 examenes
unicos; 2024.pdf y 2025.pdf son el mismo final 9-ene-2025 con/sin enunciado):
2020-01-13, 2020-01-10, 2021-01-12 (solo solucion Ej1), 2021-06-16,
2021 (fragmento Ej2 sistemas), 2021 (fragmento Problema 3 musica),
2022-01-07, 2023-01-19, 2023-05-31, 2024-01-16 y 2025-01-09.

Regla seguida en cada caso: el test solo transcribe el enunciado (datos en sus
unidades) y la respuesta oficial; quien resuelve es el motor por sus entradas
publicas. Las discrepancias con la solucion oficial se asertan como tales y se
documentan (erratas), no se fuerzan.

Numeracion nueva ES-41..: no se renumera ES-01..ES-40 existente.
"""

import cmath
import math

from fractions import Fraction

import pytest

from academic_core.domain.signals.sampling import nyquist_min_rate_hz
from academic_core.domain.signals.sampling import sample_rect_train

from academic_core.application.signals_service import SignalsService as Svc
from academic_core.domain.signals.conv import fold_frequency
from academic_core.domain.signals.conv_view import (
    continuous_convolution_rect_pulses,
    linear_convolve_discrete,
)
from academic_core.domain.signals.harmonic_selection import modulated_rect_harmonic_selector
from academic_core.domain.signals.library import (
    Tone,
    cosine_t,
    modulated_rect_t,
    pulse_pL,
    rect_pulse_t,
    sample_tones,
    triangle_wave_t,
)
from academic_core.domain.signals.memoryless_systems import half_wave_rectify
from academic_core.domain.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    make_inverse_canceler,
)
from academic_core.domain.signals.matched import (
    auto_correlation,
    cross_correlation,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import (
    FDMChannel,
    check_fdm_spectral_overlap,
    fdm_dsb_sampling_check,
    fdm_min_sampling_hz,
    fdm_total_bandwidth_hz,
    sampled_spectrum_period_hz,
)
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
    fourier_series_t,
)


def _sig(values, origin=0.0, step=1.0, kind=SignalKind.DIGITAL):
    return Signal(kind=kind, axis=Axis(origin, step, len(values)), values=tuple(values))


def _coeffs(T0, fn, K):
    rep = FourierSeriesAnalyzer(T0).analyze_function(fn, max_harmonic_K=K)
    return dict(rep.c_k)


# --------------------------------------------------------------------- 2025-01-09

def test_es41_final_2025_reverberator_errata_en_apartado_7():
    """Final 9-1-2025 Ej1: y[n]=x[n]+0.8y[n-50], x[n]=3+2cos(2pi n/4).

    Oficial: H(0)=5, H(1/4)=1/1.8=0.5556, polos |p|=0.9955 (x50), S|h|=5 e
    y[n]=15+1.667cos(...). El 1.667 oficial usa 3/1.8 (amplitud 3) en vez de
    2/1.8=1.111: errata aritmetica de la solucion; el motor da 1.111.
    """
    rv = ReverberatorIIR(a=0.8, L=50)
    assert rv.freq_response(0.0) == pytest.approx(5.0, abs=1e-9)
    assert rv.freq_response(0.25) == pytest.approx(1.0 / 1.8, abs=1e-9)
    assert rv.pole_magnitude == pytest.approx(0.9955, abs=1e-4)
    assert len(rv.poles()) == 50
    h = rv.impulse_response(count=101).values
    assert h[0] == pytest.approx(1.0)
    assert h[50] == pytest.approx(0.8)
    assert h[100] == pytest.approx(0.64)
    x = [3.0 + 2.0 * math.cos(2.0 * math.pi * n / 4.0) for n in range(4200)]
    y = rv.process(x)
    # n=4000: cos(2pi*4000/4)=1; regimen permanente 15 + 2/1.8 (no 15+1.667 oficial)
    assert y[4000] == pytest.approx(15.0 + 2.0 / 1.8, abs=1e-3)
    assert abs(y[4000] - (15.0 + 1.667)) > 0.4  # discrepancia con la errata oficial
    canc, stable = make_inverse_canceler(a=0.8, L=50)
    assert stable is True and canc.a == -0.8 and canc.L == 50
    z = canc.process(y)
    assert max(abs(z[i] - x[i]) for i in range(4100, 4200)) < 1e-6
    assert rv.impulse_response(count=5001).absolute_sum() == pytest.approx(5.0, abs=1e-6)  # S|h| = 5


def test_es42_final_2025_rectificador_puerta_y_potencias():
    """Final 9-1-2025 Ej2: x(t)=8cos(2pi*5000t), rectificador de media onda.
    Oficial: Px=32, Py=16, Ty=200us; puerta p(t) de periodo Ty con T1=Ty/2:
    a0=1/2, ak=0 (k par != 0), ak=(1/2)sinc(k/2) (k impar).

    Regla 11 (2026-12-19): el motor rectifica (``half_wave_rectify``), mide
    potencias y periodo (``average_power``, ``fundamental_period``) en tiempo
    continuo (dt = Ty/1000) y analiza la puerta, centrada como en la expresion
    real oficial de ak, con su periodo real Ty.
    """
    Ty = 200e-6
    c = _coeffs(Ty, lambda t: 1.0 if (t % Ty) < Ty / 4.0 or (t % Ty) >= 3.0 * Ty / 4.0 else 0.0, 3)
    assert c[0] == pytest.approx(0.5, abs=3e-3)
    for k in (1, 3):
        assert c[k] == pytest.approx(0.5 * math.sin(math.pi * k / 2.0) / (math.pi * k / 2.0), abs=3e-3)
    assert abs(c[2]) < 3e-3
    x = cosine_t(A=8.0, f=5000.0, dt=Ty / 1000.0, duration=4.0 * Ty)
    assert x.average_power == pytest.approx(32.0, abs=1e-6)
    y = half_wave_rectify(x)
    assert y.average_power == pytest.approx(16.0, abs=1e-3)
    assert y.fundamental_period(max_period_samples=2000, tol=1e-6) == pytest.approx(Ty, rel=1e-9)


def test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas():
    """Final 9-1-2025 Ej3.4/3.9: Bxi=20kHz, f1>=B, f2>=3B (figura 3.1).

    Oficial Ej3.4: fm>=6B=120kHz (condicion 3B/fm<=1/2 sobre portadoras).
    Regla 11 (2026-12-19): el criterio DSB del motor (``fdm_dsb_sampling_check``:
    con la portadora superior en fm/2 su banda se pliega sobre si misma y el
    mensaje se recupera, x[n]=m[n](-1)^n) reproduce la oficial y da fm minima
    120 kHz (``fdm_min_sampling_hz``). El comprobador conservador de banda
    completa tambien la acepta: con la portadora justo en fm/2 las dos copias
    coinciden. Entre 120 y 160kHz, con f2 quieta en 60kHz, se pisa.
    Ej3.9: del nulo k=789 al maximo k=771 (N=1000) el motor lee L en [55,57]:
    la oficial aproxima L=55.
    """
    chs = [
        FDMChannel("x1", bandwidth_hz=20000.0, carrier_hz=20000.0),
        FDMChannel("x2", bandwidth_hz=20000.0, carrier_hz=60000.0),
    ]
    assert fdm_dsb_sampling_check(chs, fm_hz=120000.0).is_valid is True
    assert fdm_min_sampling_hz(chs) == pytest.approx(120000.0)
    assert check_fdm_spectral_overlap(chs, fm_hz=120000.0).is_valid is True
    assert check_fdm_spectral_overlap(chs, fm_hz=140000.0).is_valid is False
    assert check_fdm_spectral_overlap(chs, fm_hz=160000.0).is_valid is True
    inv = solve_inverse_spectrum(
        N=1000,
        peaks=[(104, 54.0), (230, 54.0), (771, 54.0), (896, 54.0)],
        nulls=[789],
    )
    assert inv.L_interval[0] <= 55 <= inv.L_interval[1]
    assert abs(inv.L - 55) <= 1


# --------------------------------------------------------------------- 2023-05-31

def test_es44_final_2023q2_eco_fir_y_compensador():
    """Final 31-5-2023 Ej2: eco h[n]=delta[n]+a delta[n-10], a=1/2.

    Oficial: |H(F)|^2=5/4+cos(2pi*10F); |H(0)|^2=|H(0.5)|^2=9/4, |H(0.25)|^2=1/4;
    10 ceros |z|=0.9339 (exacto: 0.5^(1/10)=0.93303; la oficial redondea mal);
    x[n]=-2+6cos(2pi n/4) -> y[n]=-3+3cos(2pi n/4); compensador
    H1(z)=2/(2+z^-10) con |H1(F)|^2=4/(5+4cos(2pi*10F)) que recupera x[n].
    """
    eco = EchoFIR(a=0.5, L=10)
    assert eco.mag_squared(0.0) == pytest.approx(2.25)
    assert eco.mag_squared(0.5) == pytest.approx(2.25)
    assert eco.mag_squared(0.25) == pytest.approx(0.25)
    assert len(eco.zeros()) == 10
    assert abs(eco.zeros()[0]) == pytest.approx(0.5 ** (1.0 / 10.0), abs=1e-9)
    x = [-2.0 + 6.0 * math.cos(2.0 * math.pi * n / 4.0) for n in range(80)]
    y = eco.process(x)
    for n in (40, 41, 42, 43):
        assert y[n] == pytest.approx(-3.0 + 3.0 * math.cos(2.0 * math.pi * n / 4.0), abs=1e-9)
    comp = ReverberatorIIR(a=-0.5, L=10)  # H1(z)=1/(1+0.5 z^-10)=2/(2+z^-10)
    assert comp.mag_squared(0.0) == pytest.approx(4.0 / 9.0)
    assert comp.mag_squared(0.25) == pytest.approx(4.0)
    z = comp.process(y)
    assert max(abs(z[i] - x[i]) for i in range(60, 80)) < 1e-4


def test_es45_final_2023q2_pulso_rectangular_h_y_salida():
    """Final 31-5-2023 Ej1: T=25ms, h(t)=2Pi((t-T/2)/T), x(t)=20Pi(t/(2T)).
    Oficial: H(f)=2T sinc(Tf)e^{-j pi f T}, |H(0)|=0.05, ceros en k*40Hz;
    x=5+4cos(2pi*80t) -> y=0.25; con x(t)=20Pi(t/(2T)):
    y(t)=Lambda(t/T)+Lambda((t-T)/T), Ey=0.0417.

    Regla 11 (2026-12-19): H(f) la evalua el motor sobre h(t) muestreado
    (``fourier_transform_at_hz``, sin factor de escala en la prueba) y la salida
    para x=5+4cos(2pi 80t) sale de filtrar su serie (``through_impulse_response``).
    Py=0 por ``asymptotic_average_power`` (soporte finito).
    """
    T = 0.025
    ts = [-T, -0.5 * T, 0.0, 0.5 * T, T, 1.5 * T, 2.0 * T, 2.5 * T]
    got = continuous_convolution_rect_pulses(ts, (2.0, 0.0, T), (20.0, -T, T))
    assert got == pytest.approx([0.0, 0.5, 1.0, 1.0, 1.0, 0.5, 0.0, 0.0], abs=1e-12)
    fine = [-2.0 * T + i * 0.0001 for i in range(1001)]
    yfine = continuous_convolution_rect_pulses(fine, (2.0, 0.0, T), (20.0, -T, T))
    ysig = _sig(yfine, origin=fine[0], step=0.0001, kind=SignalKind.ANALOG_MODEL)
    assert ysig.energy() == pytest.approx(0.0417, abs=3e-3)
    assert ysig.asymptotic_average_power() == 0.0
    h = rect_pulse_t(A=2.0, t0=T / 2.0, T=T, dt=T / 1000.0)
    assert abs(h.fourier_transform_at_hz(0.0)) == pytest.approx(0.05, abs=1e-12)
    for f in (40.0, 80.0, 120.0):
        assert abs(h.fourier_transform_at_hz(f)) == pytest.approx(0.0, abs=1e-12)
    xs = FourierSeriesAnalyzer(1.0 / 80.0).analyze_function(
        lambda t: 5.0 + 4.0 * math.cos(2.0 * math.pi * 80.0 * t), max_harmonic_K=2)
    ys = xs.through_impulse_response(h)
    assert ys.dc_component == pytest.approx(0.25, abs=1e-9)
    assert ys.amplitude(1) == pytest.approx(0.0, abs=1e-9)
    # H(f) = 2T sinc(Tf) e^{-j pi f T}, con su fase, en f = 20 Hz (formula oficial transcrita)
    oficial = 2.0 * T * math.sin(math.pi * T * 20.0) / (math.pi * T * 20.0) * cmath.exp(-1j * math.pi * 20.0 * T)
    assert h.fourier_transform_at_hz(20.0) == pytest.approx(oficial, abs=1e-4)


def test_es46_final_2023q2_lectura_espectral_fundamental():
    """Final 31-5-2023 Ej3.3a: DFT N=4096, fm=1.1kHz, pico en k=186.

    Oficial: fx=49.95 Hz. El motor lee el tono del pico dado en la figura.
    (Lx=444 y Tw=0.436 s oficiales: 444/1100=0.404 s, no 0.436; discrepancia
    registrada en el catalogo, sin asertar Tw.)
    """
    inv = solve_inverse_spectrum(N=4096, peaks=[(186, 136.826)], fm=1100.0)
    assert inv.tones[0].f_hz == pytest.approx(49.95, abs=0.05)


# --------------------------------------------------------------------- 2024-01-16

def test_es47_final_2024q1_coeficientes_fourier_periodicas():
    """Final 16-1-2024 Ej2 Parte I: pulsos periodicos de base Pi((t-T/2)/T).

    Oficial (T=1): x periodo 2T: c0=1/2, c1=-0.32j, c2=0;
    y periodo 4T: d0=1/4, d1=0.225 e^{-j pi/4}, d2=-0.16j.
    """
    cx = _coeffs(2.0, lambda t: 1.0 if 0.0 <= t < 1.0 else 0.0, 2)
    assert cx[0] == pytest.approx(0.5, abs=3e-3)
    assert cx[1] == pytest.approx(complex(0.0, -1.0 / math.pi), abs=3e-3)
    assert abs(cx[2]) < 3e-3
    cy = _coeffs(4.0, lambda t: 1.0 if 0.0 <= t < 1.0 else 0.0, 2)
    assert cy[0] == pytest.approx(0.25, abs=3e-3)
    exp_d1 = 0.2251 * cmath.exp(complex(0.0, -math.pi / 4.0))
    assert cy[1] == pytest.approx(exp_d1, abs=3e-3)
    assert cy[2] == pytest.approx(complex(0.0, -0.1592), abs=3e-3)


def test_es48_final_2024q1_muestreo_convolucion_triangular():
    """Final 16-1-2024 Ej2 Parte II f-h (PDF oficial 230088 SSIS 2023-24 Q1; la
    cabecera dice 16/01/2023, errata de año). y(t) periodica de periodo Ty=4T con
    pulso basico Pi((t-T/2)/T) (lectura de la figura que da la solucion), Pi
    cerrado (|t|<=T/2, NOTA DE AYUDA), muestreada a Tm=T/4; z[n]=sum_{l=0}^{4}
    y[n+l]. Oficial: f) y[n]=sum_m p5[n-16m]; g) h[n]=p5[-n], no causal, estable
    (suma|h|=5); h) zb[n]=p5[n]*p5[-n]=[1,2,3,4,5,4,3,2,1] en n=-4..4, N0=16;
    i) G[0]=5 con N=16.

    Regla 11 (2026-12-19): el apartado f lo hace ahora el motor
    (``sample_rect_train`` con aritmetica racional en unidades de T: la
    respuesta no depende de T). h[n] la refleja el motor (``reflect``).
    """
    tren = sample_rect_train(start=0, width=1, period=4, step=Fraction(1, 4), closed=True)
    assert tren.period_samples == 16
    assert tren.as_pulse() == (0, 5)  # p5[n] en cada periodo de 16 muestras
    p5 = pulse_pL(5, n0=0)
    hb = p5.reflect()
    res = linear_convolve_discrete(p5, hb)
    assert res.signal.axis.origin == -4.0
    assert [float(v) for v in res.signal.values] == pytest.approx(
        [1.0, 2.0, 3.0, 4.0, 5.0, 4.0, 3.0, 2.0, 1.0]
    )
    assert compute_spectrum(hb, N=16).magnitudes[0] == pytest.approx(5.0)
    assert hb.absolute_sum() == pytest.approx(5.0)
    assert hb.axis.origin < 0  # h[n] != 0 para n<0: no causal


def test_es49_final_2024q1_sistema_01n_salidas_y_z():
    """Final 16-1-2024 Ej3: h[n]=0.1^n u[n].
    Oficial: |H(F)|^2=1/(1.01-0.2cos(2piF)); minimo en F=1/2+k, H(1/2)=1/1.1;
    x[n]=cos(pi n)e^{j2piF0n}: F0=0 -> (-1)^n/1.1; F0=1/2 -> 1/0.9.
    (El texto oficial escribe por errata "Fmin=0" y "H(Fmin)=0" tras calcular
    1/2 y 1/1.1; los valores asertados son los suyos.)

    Regla 11 (2026-12-19): x[n] se transcribe tal cual (cos(pi n)e^{j2piF0 n});
    la prueba ya no la simplifica. Z(F)=Im{H(F)+H(1-F)}=0 con ``mirrored_sum``.
    """
    tz = TransferFunctionZ(b=[1.0], a=[1.0, -0.1])
    ext = tz.frequency_response_extrema()
    assert ext.min_F == pytest.approx(0.5)
    assert ext.min_magnitude == pytest.approx(1.0 / 1.1)
    for F in (0.0, 0.25, 0.5, 0.13):
        assert tz.response_at(F).mag_squared == pytest.approx(
            1.0 / (1.01 - 0.2 * math.cos(2.0 * math.pi * F)), abs=1e-9)
        assert tz.mirrored_sum(F).imag == pytest.approx(0.0, abs=1e-12)
    for F0, oficial_n39 in ((0.0, -1.0 / 1.1), (0.5, 1.0 / 0.9)):
        xn = [math.cos(math.pi * n) * cmath.exp(2j * math.pi * F0 * n) for n in range(40)]
        y = tz.filter(xn)
        assert complex(y[39]) == pytest.approx(complex(oficial_n39, 0.0), abs=1e-6)


# --------------------------------------------------------------------- 2021-06-16

def test_es50_final_2021_06_exponencial_menos40db_y_muestreo():
    """Final 16-06-2021 Ej1: h(t)=e^{-t/T}u(t), T=10ms.

    Oficial: H(f)=1/(1/T+j2pi f); G_dB(0)=-40dB; -60dB a fa=15.9kHz;
    fs>=32kHz, se elige 50kHz; alpha_digital=e^{-Tm/T}=0.9980.
    """
    tf = TransferFunctionS.from_exponential_impulse(A=1.0, tau=0.01)  # h=e^{-t/T}, T=10 ms
    assert tf.poles()[0] == pytest.approx(-100.0)
    H0 = tf.evaluate_s(0j)
    assert abs(H0) == pytest.approx(0.01)
    assert Svc.calculate_db(0.01).db_amplitude == pytest.approx(-40.0)
    assert tf.response_at_hz(0.0).gain_db == pytest.approx(-40.0)  # G_dB(0) oficial
    # -60 dB respecto al maximo: fa oficial 15.9 kHz (redondeo de 15.915 kHz)
    assert tf.cutoff_hz(drop_db=60.0) == pytest.approx(15900.0, abs=50.0)
    # Version muestreada en Tm=1/50kHz: h(Tm)=e^{-Tm/T}=0.9980 (oficial alpha)
    from academic_core.domain.signals.library import exponential_t

    hs = exponential_t(A=1.0, tau=0.01, dt=1.0 / 50000.0, t_start=0.0, t_end=2.0 / 50000.0)
    assert float(hs.values[1]) == pytest.approx(0.9980, abs=5e-5)
    # fs >= 32 kHz (oficial redondea 31.83 kHz)
    assert nyquist_min_rate_hz([tf.cutoff_hz(drop_db=60.0)]) == pytest.approx(32000.0, abs=200.0)


def test_es51_final_2021_06_tren_alternado_coeficientes():
    """Final 16-06-2021 Ej2: x(t)=suma (-1)^n Pi((t-2nT0)/T0), periodo 4T0.
    Oficial: Px=1/2; ak=(1/2)sinc(k/4) (k impar), 0 (k par):
    a1=0.4502, a3=0.1501, a5=0.0900, a7=0.0643 (magnitudes).
    Tras h1=(1/T0)Pi(t/T0): bk=(1/2)sinc^2(k/4) segun su propia formula, pero
    la lista impresa oficial (0.2026, 0.0225, ...) vale la mitad: errata por
    factor 2 que el motor pone de manifiesto (b1 correcto = 0.4053).

    Regla 11 (2026-12-19): y = x*h1 la hace el motor filtrando la serie por h1
    muestreada (``through_impulse_response``); la prueba ya no escribe y(t)
    como suma de triangulos. T0 = 1 s como unidad de tiempo (las magnitudes no
    dependen de T0).
    """
    def xb(t):
        t = t % 4.0
        if t < 0.5 or t >= 3.5:
            return 1.0
        if 1.5 <= t < 2.5:
            return -1.0
        return 0.0
    rep = FourierSeriesAnalyzer(4.0).analyze_function(xb, max_harmonic_K=7, quad_points=4000)
    c = dict(rep.c_k)
    assert abs(c[0]) < 3e-3
    for k, oficial in ((1, 0.4502), (3, 0.1501), (5, 0.0900), (7, 0.0643)):
        assert abs(c[k]) == pytest.approx(oficial, abs=3e-3)
    assert abs(c[2]) < 3e-3 and abs(c[4]) < 3e-3
    h1 = rect_pulse_t(A=1.0, t0=0.0, T=1.0, dt=1e-4)
    b = dict(rep.through_impulse_response(h1).c_k)
    for k, correcto in ((1, 0.4053), (3, 0.0450), (5, 0.0162), (7, 0.0083)):
        assert abs(b[k]) == pytest.approx(correcto, abs=3e-3)
    dt = 0.001
    xs = _sig([xb(i * dt) for i in range(4000)], step=dt)
    assert xs.average_power == pytest.approx(0.5, abs=2e-3)


def test_es52_final_2021_06_identificacion_dos_tonos():
    """Final 16-06-2021 Ej3.4: DFT N=40 de la ventana L=20, fs=10kHz,
    picos k1=6 (|X|=30) y k2=10 (|X|=50) en la figura.

    Oficial: F1=0.15 -> f1=1.5kHz, A=3; F2=0.25 -> f2=2.5kHz, B=5.
    El motor lee los tonos desde los datos de la figura (sin usar A/B/f como entrada).
    """
    inv = solve_inverse_spectrum(
        N=40, peaks=[(6, 30.0), (10, 50.0)], fm=10000.0, L_hint=20
    )
    t1, t2 = inv.tones[0], inv.tones[1]
    assert (t1.amplitude, t1.f_hz) == pytest.approx((3.0, 1500.0))
    assert (t2.amplitude, t2.f_hz) == pytest.approx((5.0, 2500.0))


# --------------------------------------------------------------------- 2022-01-07

def test_es53_final_2022_usuarios_dft_y_umbrales():
    """Final 7-1-2022 Ej3: A1=2 f1=2MHz, A2=1 f2=4MHz, L=40, fm=16MHz.

    Oficial Ej3.4: DFT N=80 con picos en k=10,20,60,70 de magnitudes
    A1*L/2=40 (k=10,70) y A2*L/2=20 (k=20,60); umbrales gamma1=20, gamma2=10.
    """
    x = sample_tones([Tone(2.0, 2e6), Tone(1.0, 4e6)], fm_hz=16e6, count=40)  # L=40
    sp = compute_spectrum(x, N=80)
    assert sp.magnitudes[10] == pytest.approx(40.0, abs=1e-9)
    assert sp.magnitudes[70] == pytest.approx(40.0, abs=1e-9)
    assert sp.magnitudes[20] == pytest.approx(20.0, abs=1e-9)
    assert sp.magnitudes[60] == pytest.approx(20.0, abs=1e-9)


def test_es54_final_2022_canal_exponencial_db_y_duracion():
    """Final 7-1-2022 Ej1.1b/2b/6: canal h(t)=e^{-t/10}u(t) con retardo T.

    Oficial: duracion efectiva 46 s; H(0)=10 (20 dB ref 1);
    H(0.2)=0.7933 e^{-j1.4914} (-2 dB ref 1). Ej1.5 (tau=200 s, otra entrada)
    se contrasta por convolucion muestreada en el catalogo.
    """
    assert Svc.effective_duration(10.0, 100.0) == pytest.approx(46.05, abs=0.02)
    tf = TransferFunctionS.from_exponential_impulse(A=1.0, tau=10.0)  # h=e^{-t/10}
    assert tf.evaluate_s(0j) == pytest.approx(10.0, abs=1e-12)
    assert Svc.calculate_db(10.0).db_amplitude == pytest.approx(20.0)
    H = tf.response_at_hz(0.2)  # f = 0.2 Hz del enunciado
    assert H.magnitude == pytest.approx(0.7933, abs=1e-4)
    assert H.phase_rad == pytest.approx(-1.4914, abs=1e-4)  # fase oficial en rad
    assert H.gain_db == pytest.approx(-2.0, abs=0.05)  # -2 dB ref 1 (oficial)


# --------------------------------------------------------------------- 2020-01-10

def _tremolo_2020_statement_chain():
    """UPC Final 10-1-2020 Ej1, transcrito del enunciado: y=(alpha+beta z)x,
    beta=alpha-1, alpha=0.5, x=cos(2pi 400 t), z=z0*h, z0 triangular de
    periodo To=0.1 s entre +1 (t=0) y -1 (t=To/2), h=Pi(t/Tr)cos(2pi fh t)
    con Tr, fh a elegir para quitar las componentes de z0 por encima de 20 Hz
    (se conserva la fundamental). Solo encadena llamadas al motor."""
    alpha, To, fx = 0.5, 0.1, 400.0
    z0 = triangle_wave_t(A=1.0, T0=To, dt=1e-5)
    z0_rep = FourierSeriesAnalyzer(T0=To).analyze_signal(z0, max_harmonic_K=9)
    design = modulated_rect_harmonic_selector(z0_rep.nonzero_harmonic_frequencies_hz(rel_tol=1e-4),
                                              keep_hz=z0_rep.f0)
    h = modulated_rect_t(T=design.Tr_s, f=design.fh_hz, dt=1e-5)
    z_rep = z0_rep.through_impulse_response(h)

    def tremolo(z_signal, kind, fm):
        pts = list(z_signal.axis.points())
        vals = tuple((alpha + (alpha - 1.0) * v) * math.cos(2.0 * math.pi * fx * t)
                     for v, t in zip(z_signal.values, pts))
        return Signal(kind=kind, axis=z_signal.axis, values=vals, fm=fm)

    return alpha, To, z0_rep, design, h, z_rep, dict(z_rep.c_k), tremolo

def test_es55_final_2020_01_10_tremolo_dft_pico():
    """UPC Final 10-1-2020 Ej1.9-10 (PDF oficial con solucion): implementacion
    digital a fm=8 kHz; segmento de 10 periodos de y(t). Oficial: Ly=8000;
    con DFT de N=5Ly el maximo esta en k=2000 con valor Ly/4=2000.

    Regla 11 (2026-12-19): z(t) ya no se copia de los apartados oficiales
    (0.0203): sale del motor desde el enunciado (z0 triangular, filtro
    disenado por el motor), igual que en ES-19; Ty lo da el motor y el pico
    lo localiza ``positive_frequency_peak`` (antes argmax en la prueba).
    """
    _alpha, To, _z0, _design, _h, _z_rep, zc, tremolo = _tremolo_2020_statement_chain()
    fm = 8000.0
    y3 = tremolo(fourier_series_t(zc, T0=To, dt=1.0 / fm, periods=3), SignalKind.DIGITAL, fm)
    Ty = y3.fundamental_period(max_period_samples=1200)
    y10 = tremolo(fourier_series_t(zc, T0=Ty, dt=1.0 / fm, periods=10), SignalKind.DIGITAL, fm)
    Ly = y10.axis.count
    assert Ly == 8000
    k_max, peak = compute_spectrum(y10, N=5 * Ly).positive_frequency_peak()
    assert k_max == 2000
    assert peak == pytest.approx(2000.0, abs=1e-6)


def test_es56_final_2020_01_10_pulsos_ortogonales_discreto():
    """Final 10-1-2020 Ej2.6-9: secuencias muestreadas p1[n]={1,0,1},
    p2[n]={-1,0,1} (n=-1,0,1); h2[n]=p2[-n] periodificada con N=8.
    Oficial: H2[k]=2j sin(pi k/4); si s=p2[n], A=8*R_{p2p1}(0)=0 y
    B=8*R_{p2p2}(0)=16 (R(0)=0 y 2). La correlacion continua de Ej2.2 tiene
    opciones oficiales que no coinciden entre si (errata conocida ES-35): aqui
    solo se aserta la parte discreta.

    Regla 11 (2026-12-19): reflexion y periodificacion por el motor
    (``reflect``, ``periodize``); R(0) leida con ``value_at(0)``.
    """
    p1 = _sig([1.0, 0.0, 1.0], origin=-1.0)
    p2 = _sig([-1.0, 0.0, 1.0], origin=-1.0)
    assert float(cross_correlation(p2, p1).value_at(0.0)) == pytest.approx(0.0, abs=1e-12)
    assert float(cross_correlation(p2, p2).value_at(0.0)) == pytest.approx(2.0, abs=1e-12)
    sp = compute_spectrum(p2.reflect().periodize(8), N=8)
    for k in range(8):
        assert sp.values[k] == pytest.approx(2j * math.sin(math.pi * k / 4.0), abs=1e-9)


# --------------------------------------------------------------------- 2020-01-13

def test_es57_final_2020_01_13_dos_tonos_ventana_66():
    """Final 13-1-2020 Ej2c: x[n]=cos(2pi*0.1n)+cos(2pi*0.25n), ventana L=66.

    Oficial: los maximos de |X[k]| (DFT de 66) estan en k1=7 y k2=17
    (F1~=0.1061, F2~=0.2566 frente a 0.1 y 0.25 reales).
    """
    vals = tuple(
        math.cos(2.0 * math.pi * 0.1 * n) + math.cos(2.0 * math.pi * 0.25 * n)
        for n in range(66)
    )
    sp = compute_spectrum(_sig(vals), N=66)
    picos = sorted(k for k, _ in sp.find_peaks(threshold_fraction=0.5) if k <= 33)
    assert picos == [7, 17]


# --------------------------------------------------------------------- 2023-01-19

def test_es58_final_2023q1_pulso_bifasico_autocorrelacion():
    """Final 19-1-2023 Ej1a/b: pr(t)=+1 en [0,T/2], -1 en [T/2,T] (figura 1a),
    h(t)=pr(T-t). v(t)=pr*h=Rpr(t-T) con Rpr la autocorrelacion de pr.

    Se contrasta con T=1 s (escala del enunciado): Epr=Rpr(0)=T=1, Ppr=0
    (pulso finito) y Rpr(0.25)=0.25, Rpr(0.5)=-0.5, Rpr(0.75)=-0.25, Rpr(1)=0.
    La solucion oficial manuscrita de este ejercicio no es legible en la capa
    de texto del PDF; los valores son los de la definicion de autocorrelacion.
    """
    dt = 0.01
    ts = [-0.5 + i * dt for i in range(201)]
    vals = tuple(1.0 if 0.0 <= t < 0.5 else (-1.0 if 0.5 <= t < 1.0 else 0.0) for t in ts)
    pr = _sig(vals, origin=-0.5, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert pr.energy() == pytest.approx(1.0, abs=1e-9)
    ac = auto_correlation(pr)
    lags = [ac.axis.origin + i * ac.axis.step for i in range(len(ac.values))]
    avals = [float(v) for v in ac.values]

    def at(x):
        i = min(range(len(lags)), key=lambda j: abs(lags[j] - x))
        return avals[i]

    assert at(0.0) == pytest.approx(1.0, abs=1e-6)
    assert at(0.25) == pytest.approx(0.25, abs=1e-6)
    assert at(0.5) == pytest.approx(-0.5, abs=1e-6)
    assert at(0.75) == pytest.approx(-0.25, abs=1e-6)
    assert at(1.0) == pytest.approx(0.0, abs=1e-6)


def test_es59_final_2023q1_dft_p5_delta_desconocidas():
    """Final 19-1-2023 Ej3: x[n]=p5[n]+delta[n-2] (p5 causal 0..4), DFT N=8.

    El enunciado da X[k]=[a, -(2+sqrt2)j, 0, (2-sqrt2)j, e, b, c, d].
    Oficial (apartado d.1 y simetrias; solucion manuscrita): a=X[0]=6, e=X[4]=2,
    b=X[5]=-(2-sqrt2)j, c=X[6]=0, d=X[7]=(2+sqrt2)j.
    """
    vals = (1.0, 1.0, 2.0, 1.0, 1.0, 0.0, 0.0, 0.0)
    sp = compute_spectrum(_sig(vals), N=8)
    s2 = math.sqrt(2.0)
    expect = [
        6.0 + 0j,
        complex(0.0, -(2.0 + s2)),
        0j,
        complex(0.0, (2.0 - s2)),
        2.0 + 0j,
        complex(0.0, -(2.0 - s2)),
        0j,
        complex(0.0, (2.0 + s2)),
    ]
    for got, exp in zip(sp.values, expect):
        assert got == pytest.approx(exp, abs=1e-9)


# --------------------------------------------------------------------- fragmentos

def test_es60_problema3_musica_aliasing_picos_dft():
    """Problema 3 (fragmento 2021-3) apartado g: tonos F=0.52, 0.66, 0.78 > 1/2.

    Oficial: al muestrear aparecen plegados a 0.48, 0.34, 0.22 y con N=2048
    los maximos de la DFT estan en k=983, 696, 451. (Las amplitudes A0,i del
    enunciado original no estan en el fragmento; las posiciones de pico no
    dependen de ellas y aqui se toma A=1, solo para fijar la escala ~L/2.)
    """
    assert fold_frequency(0.52) == pytest.approx(0.48, abs=1e-12)
    assert fold_frequency(0.66) == pytest.approx(0.34, abs=1e-12)
    assert fold_frequency(0.78) == pytest.approx(0.22, abs=1e-12)
    vals = tuple(
        math.cos(2.0 * math.pi * 0.52 * n)
        + math.cos(2.0 * math.pi * 0.66 * n)
        + math.cos(2.0 * math.pi * 0.78 * n)
        for n in range(256)
    )
    sp = compute_spectrum(_sig(vals), N=2048)
    m = sp.magnitudes
    for kexp in (983, 696, 451):
        assert m[kexp] > m[kexp - 1] and m[kexp] > m[kexp + 1]
        assert m[kexp] == pytest.approx(128.0, abs=6.0)


def test_es61_fragmento_sistemas_1_y_2_propiedades():
    """Fragmento 2021-2 (Ej2 sistemas) apartado a.

    Sistema 1: y1(t)=|x(t)| (sqrt(x^2)): NO lineal, SI invariante.
    Sistema 2: y2(t)=2x(t)cos(2pi f0 t): SI lineal, NO invariante.
    El motor (verify_system) produce los veredictos desde la definicion
    transcrita de cada sistema.
    """
    r1 = Svc.verify_system(lambda xs: [abs(v) for v in xs], test_length=20)
    assert r1.is_linear is False
    assert r1.is_time_invariant is True
    r2 = Svc.verify_system(
        lambda xs: [2.0 * v * math.cos(2.0 * math.pi * 0.1 * i) for i, v in enumerate(xs)],
        test_length=20,
    )
    assert r2.is_linear is True
    assert r2.is_time_invariant is False


def test_es62_final_2023q1_muestreo_banda_5b():
    """UPC Final 19-1-2023 Ej2a/b (PDF oficial con solucion): x(t) de banda B,
    y(t) de banda 2B, z(t)=x(t)+y(t)cos(2pi 3B t), B=1 kHz; muestreo ideal a
    fm=10 kHz. Oficial: ancho de banda de z = 5B = 5 kHz; Z_m(f) periodica de
    periodo fm = 10 kHz.

    Regla 11 (2026-12-19): el test transcribe B, 2B, la portadora 3B y fm;
    el motor da el ancho de banda del multiplex, el periodo de Z_m y que a
    10 kHz no hay solapamiento (a 9 kHz si).
    """
    B = 1000.0
    channels = [FDMChannel(name="x", bandwidth_hz=B, carrier_hz=0.0),
                FDMChannel(name="y", bandwidth_hz=2.0 * B, carrier_hz=3.0 * B)]
    assert fdm_total_bandwidth_hz(channels) == pytest.approx(5000.0)
    assert sampled_spectrum_period_hz(10000.0) == pytest.approx(10000.0)
    assert check_fdm_spectral_overlap(channels, 10000.0).is_valid is True
    assert check_fdm_spectral_overlap(channels, 9000.0).is_valid is False
