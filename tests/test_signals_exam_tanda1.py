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

import pytest

from academic_core.application.signals_service import SignalsService as Svc
from academic_core.domain.circuits.signals.conv import fold_frequency
from academic_core.domain.circuits.signals.conv_view import (
    continuous_convolution_rect_pulses,
    linear_convolve_discrete,
)
from academic_core.domain.circuits.signals.library import cosine_n, pulse_pL
from academic_core.domain.circuits.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    make_inverse_canceler,
)
from academic_core.domain.circuits.signals.matched import (
    auto_correlation,
    cross_correlation,
)
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
from academic_core.domain.circuits.signals.modulation import (
    FDMChannel,
    check_fdm_spectral_overlap,
)
from academic_core.domain.circuits.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.circuits.signals.spectrum import compute_spectrum
from academic_core.domain.circuits.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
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


def test_es42_final_2025_rectificador_puerta_y_potencias():
    """Final 9-1-2025 Ej2: x(t)=8cos(2pi*5000t), rectificador de media onda.

    Oficial: Px=32, Py=16, Ty=200us; puerta p(t) de periodo Ty con T1=Ty/2:
    a0=1/2, ak=0 (k par != 0), ak=(1/2)sinc(k/2) (k impar).
    """
    # Coeficientes de la puerta (escala Ty=2 s: solo importan las razones)
    c = _coeffs(2.0, lambda t: 1.0 if 0.0 <= t < 1.0 else 0.0, 3)
    assert c[0] == pytest.approx(0.5, abs=3e-3)
    assert c[1] == pytest.approx(complex(0.0, -1.0 / math.pi), abs=3e-3)
    assert abs(c[2]) < 3e-3
    assert c[3] == pytest.approx(complex(0.0, -1.0 / (3.0 * math.pi)), abs=3e-3)
    # Potencias con el muestreo del enunciado (fs=1 MHz, 200 muestras/periodo)
    x = cosine_n(A=8.0, F=5000.0 / 1_000_000.0, count=20000)
    assert x.average_power == pytest.approx(32.0, abs=0.05)
    y = Signal(
        kind=x.kind,
        axis=x.axis,
        values=tuple(max(0.0, float(v)) for v in x.values),
    )
    assert y.average_power == pytest.approx(16.0, abs=0.05)
    assert y.mean() == pytest.approx(8.0 / math.pi, abs=0.03)


def test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas():
    """Final 9-1-2025 Ej3.4/3.9: Bxi=20kHz, f1>=B, f2>=3B (figura 3.1).

    Oficial Ej3.4: fm>=6B=120kHz (condicion 3B/fm<=1/2 sobre portadoras).
    El comprobador de bandas completas del motor exige tambien que la banda
    superior f2+B quepa bajo Nyquist: fm=120kHz solapa por aliasing y
    fm=160kHz es valida. Se documenta la discrepancia, no se fuerza la oficial.
    Ej3.9: del nulo k=789 al maximo k=771 (N=1000) el motor lee L en [55,57]:
    la oficial aproxima L=55.
    """
    chs = [
        FDMChannel("x1", bandwidth_hz=20000.0, carrier_hz=20000.0),
        FDMChannel("x2", bandwidth_hz=20000.0, carrier_hz=60000.0),
    ]
    assert check_fdm_spectral_overlap(chs, fm_hz=120000.0).is_valid is False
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
    assert abs(comp.freq_response(0.0)) ** 2 == pytest.approx(4.0 / 9.0)
    assert abs(comp.freq_response(0.25)) ** 2 == pytest.approx(4.0)
    z = comp.process(y)
    assert max(abs(z[i] - x[i]) for i in range(60, 80)) < 1e-4


def test_es45_final_2023q2_pulso_rectangular_h_y_salida():
    """Final 31-5-2023 Ej1: T=25ms, h(t)=2Pi((t-T/2)/T), x(t)=20Pi(t/(2T)).

    Oficial: H(f)=2T sinc(Tf)e^{-j pi f T}, |H(0)|=0.05, ceros en k*40Hz;
    x=5+4cos(2pi*80t) -> y=0.25; con x(t)=20Pi(t/(2T)):
    y(t)=Lambda(t/T)+Lambda((t-T)/T), Ey=0.0417, Py=0.
    (La H(f) se contrasta por DTFT del pulso muestreado, con tolerancia de
    muestreo dt=T/1000 declarada; la convolucion es la exacta SS-10 del motor.)
    """
    T = 0.025
    ts = [-T, -0.5 * T, 0.0, 0.5 * T, T, 1.5 * T, 2.0 * T, 2.5 * T]
    got = continuous_convolution_rect_pulses(ts, (2.0, 0.0, T), (20.0, -T, T))
    assert got == pytest.approx([0.0, 0.5, 1.0, 1.0, 1.0, 0.5, 0.0, 0.0], abs=1e-12)
    # Energia de la salida evaluada por el motor sobre una rejilla fina (dt=0.1ms)
    fine = [-2.0 * T + i * 0.0001 for i in range(1001)]
    yfine = continuous_convolution_rect_pulses(fine, (2.0, 0.0, T), (20.0, -T, T))
    ysig = _sig(yfine, origin=fine[0], step=0.0001, kind=SignalKind.ANALOG_MODEL)
    assert ysig.energy() == pytest.approx(1.0 / 24.0, abs=3e-3)
    # H(f) oficial por DTFT del pulso h muestreado por el motor
    from academic_core.domain.circuits.signals import dtft_evaluate

    dt = T / 1000.0
    hsamp = [2.0] * 1001
    nidx = list(range(1001))
    H = dtft_evaluate(hsamp, [0.0, 80.0 * dt, 40.0 * dt], nidx)  # dto: F normalizada = f*dt
    scale = dt  # conversion suma de Riemann -> integral (definicion del muestreo)
    assert abs(H[0]) * scale == pytest.approx(0.05, abs=1e-4)
    assert abs(H[1]) * scale < 3e-4  # cero en 80 Hz = 2/T
    assert abs(H[2]) * scale < 3e-4  # primer cero en 40 Hz = 1/T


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
    """Final 16-1-2024 Ej2 Parte II (f-h): y(t) muestreada a Tm=T/4 (N0=16),
    h[n]=p5[-n] no causal y estable (suma|h|=5); zb[n]=p5*p5[-n] triangular
    [1,2,3,4,5,4,3,2,1] en n=-4..4; G[0]=5 con N=16.
    """
    yb = pulse_pL(5, n0=0)    # un periodo de y[n]: 1 en n=0..4
    hb = pulse_pL(5, n0=-4)   # h[n]=p5[-n]: 1 en n=-4..0
    res = linear_convolve_discrete(yb, hb)
    assert res.signal.axis.origin == -4.0
    assert [float(v) for v in res.signal.values] == pytest.approx(
        [1.0, 2.0, 3.0, 4.0, 5.0, 4.0, 3.0, 2.0, 1.0]
    )
    assert compute_spectrum(hb, N=16).magnitudes[0] == pytest.approx(5.0)
    assert sum(abs(float(v)) for v in hb.values) == 5.0


def test_es49_final_2024q1_sistema_01n_salidas_y_z():
    """Final 16-1-2024 Ej3: h[n]=0.1^n u[n].

    Oficial: |H(F)|^2=1/(1.01-0.2cos(2piF)); minimo en F=1/2+k, H(1/2)=1/1.1;
    x[n]=cos(pi n)e^{j2piF0n}: F0=0 -> (-1)^n/1.1; F0=1/2 -> 1/0.9;
    Z(F)=Im{H(F)+H(1-F)}=0. (El texto oficial escribe por errata "Fmin=0" y
    "H(Fmin)=0" tras calcular 1/2 y 1/1.1; los valores asertados son los suyos.)
    """
    tz = TransferFunctionZ(b=[1.0], a=[1.0, -0.1])
    ext = tz.frequency_response_extrema()
    assert ext.min_F == pytest.approx(0.5)
    assert ext.min_magnitude == pytest.approx(1.0 / 1.1)
    for F in (0.0, 0.25, 0.5, 0.13):
        H = tz.evaluate_z(cmath.exp(complex(0.0, 2.0 * math.pi * F)))
        assert abs(H) ** 2 == pytest.approx(1.0 / (1.01 - 0.2 * math.cos(2.0 * math.pi * F)), abs=1e-9)
        H1mF = tz.evaluate_z(cmath.exp(complex(0.0, 2.0 * math.pi * (1.0 - F))))
        assert (H + H1mF).imag == pytest.approx(0.0, abs=1e-12)
    y_alt = tz.filter([(-1.0) ** n for n in range(40)])
    assert y_alt[39] == pytest.approx(-1.0 / 1.1, abs=1e-6)
    y_const = tz.filter([1.0] * 40)
    assert y_const[39] == pytest.approx(1.0 / 0.9, abs=1e-6)


# --------------------------------------------------------------------- 2021-06-16

def test_es50_final_2021_06_exponencial_menos40db_y_muestreo():
    """Final 16-06-2021 Ej1: h(t)=e^{-t/T}u(t), T=10ms.

    Oficial: H(f)=1/(1/T+j2pi f); G_dB(0)=-40dB; -60dB a fa=15.9kHz;
    fs>=32kHz, se elige 50kHz; alpha_digital=e^{-Tm/T}=0.9980.
    """
    tf = TransferFunctionS(num=[1.0], den=[1.0, 100.0])  # 1/(s+100)
    assert tf.poles()[0] == pytest.approx(-100.0)
    H0 = tf.evaluate_s(0j)
    assert abs(H0) == pytest.approx(0.01)
    assert Svc.calculate_db(0.01).db_amplitude == pytest.approx(-40.0)
    fa = 15900.0  # valor oficial redondeado (15.9 kHz)
    Hfa = tf.evaluate_s(complex(0.0, 2.0 * math.pi * fa))
    ratio = abs(Hfa) / abs(H0)
    assert ratio == pytest.approx(1.001e-3, rel=2e-3)  # -59.99 dB
    assert Svc.calculate_db(ratio).db_amplitude == pytest.approx(-60.0, abs=0.05)
    # Version muestreada en Tm=1/50kHz: h(Tm)=e^{-Tm/T}=0.9980 (oficial alpha)
    from academic_core.domain.circuits.signals.library import exponential_t

    hs = exponential_t(A=1.0, tau=0.01, dt=1.0 / 50000.0, t_start=0.0, t_end=2.0 / 50000.0)
    assert float(hs.values[1]) == pytest.approx(0.9980, abs=5e-5)


def test_es51_final_2021_06_tren_alternado_coeficientes():
    """Final 16-06-2021 Ej2: x(t)=suma (-1)^n Pi((t-2nT0)/T0), periodo 4T0.

    Oficial: Px=1/2; ak=(1/2)sinc(k/4) (k impar), 0 (k par):
    a1=0.4502, a3=0.1501, a5=0.0900, a7=0.0643 (magnitudes).
    Tras h1=(1/T0)Pi(t/T0): bk=(1/2)sinc^2(k/4) segun su propia formula, pero
    la lista impresa oficial (0.2026, 0.0225, ...) vale la mitad: errata por
    factor 2 que el motor pone de manifiesto (b1 correcto = 0.4053).
    """
    def xb(t):
        t = t % 4.0
        if t < 0.5 or t >= 3.5:
            return 1.0
        if 1.5 <= t < 2.5:
            return -1.0
        return 0.0

    c = _coeffs(4.0, xb, 7)
    assert abs(c[0]) < 3e-3
    for k, exp in ((1, 0.4502), (3, 0.1501), (5, 0.0900), (7, 0.0643)):
        assert abs(c[k]) == pytest.approx(exp, abs=3e-3)
    assert abs(c[2]) < 3e-3 and abs(c[4]) < 3e-3

    def lam(u):
        return max(0.0, 1.0 - abs(u))

    def yb(t):
        t = t % 4.0
        return lam(t) + lam(t - 4.0) - lam(t - 2.0)

    b = _coeffs(4.0, yb, 7)
    for k, exp in ((1, 0.4053), (3, 0.0450), (5, 0.0162), (7, 0.0083)):
        assert abs(b[k]) == pytest.approx(exp, abs=3e-3)
    # Potencia media de x (Px=1/2 oficial) sobre un periodo muestreado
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
    vals = tuple(
        2.0 * math.cos(2.0 * math.pi * 0.125 * n) + 1.0 * math.cos(2.0 * math.pi * 0.25 * n)
        for n in range(40)
    )
    sp = compute_spectrum(_sig(vals), N=80)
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
    tf = TransferFunctionS(num=[10.0], den=[10.0, 1.0])  # 10/(10s+1)
    assert tf.evaluate_s(0j) == pytest.approx(10.0, abs=1e-12)
    assert Svc.calculate_db(10.0).db_amplitude == pytest.approx(20.0)
    H = tf.evaluate_s(complex(0.0, 2.0 * math.pi * 0.2))
    assert abs(H) == pytest.approx(0.7933, abs=1e-4)
    assert math.degrees(cmath.phase(H)) == pytest.approx(-85.45, abs=0.1)  # -1.4914 rad


# --------------------------------------------------------------------- 2020-01-10

def test_es55_final_2020_01_10_tremolo_dft_pico():
    """Final 10-1-2020 Ej1.9-10 (fuente: solucion oficial del PDF).

    y(t)=(1/2)(1-z(t))cos(2pi*400t) con z(t)=0.0203cos(2pi*10t) ya filtrada
    (apartados 5-6 oficiales); fs=8kHz; segmento de 10 periodos (L=8000),
    DFT N=5L=40000. Oficial: maximo en k=2000 con valor 2000.
    """
    Ly = 8000
    yvals = tuple(
        0.5 * (1.0 - 0.0203 * math.cos(2.0 * math.pi * 10.0 * n / 8000.0))
        * math.cos(2.0 * math.pi * 400.0 * n / 8000.0)
        for n in range(Ly)
    )
    sp = compute_spectrum(_sig(yvals), N=40000)
    assert sp.magnitudes[2000] == pytest.approx(2000.0, abs=1e-6)
    assert max(range(1900, 2101), key=lambda k: sp.magnitudes[k]) == 2000


def test_es56_final_2020_01_10_pulsos_ortogonales_discreto():
    """Final 10-1-2020 Ej2.6-9: secuencias muestreadas p1[n]={1,0,1},
    p2[n]={-1,0,1} (n=-1,0,1); h2[n]=p2[-n] periodificada con N=8:
    {0,-1,0,0,0,0,0,1}. Oficial: H2[k]=2j sin(pi k/4); si s=p2[n],
    A=8*R_{p2p1}(0)=0 y B=8*R_{p2p2}(0)=16 (decision ortogonal/energia=2).

    La correlacion continua R_{p1p2}(tau) de Ej2.2 tiene opciones oficiales
    que no coinciden entre si (errata conocida ES-35): aqui solo se aserta la
    parte discreta, inequívoca en la solucion.
    """
    p1 = _sig([1.0, 0.0, 1.0], origin=-1.0)
    p2 = _sig([-1.0, 0.0, 1.0], origin=-1.0)
    r12 = cross_correlation(p2, p1)
    r22 = cross_correlation(p2, p2)
    i0 = round(-r12.axis.origin)
    assert float(r12.values[i0]) == pytest.approx(0.0, abs=1e-12)
    assert float(r22.values[i0]) == pytest.approx(2.0, abs=1e-12)
    h2per = _sig([0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0])
    sp = compute_spectrum(h2per, N=8)
    expect_mag = [0.0, math.sqrt(2.0), 2.0, math.sqrt(2.0), 0.0,
                  math.sqrt(2.0), 2.0, math.sqrt(2.0)]
    assert list(sp.magnitudes) == pytest.approx(expect_mag, abs=1e-9)
    assert sp.values[1] == pytest.approx(complex(0.0, math.sqrt(2.0)), abs=1e-9)
    assert sp.values[2] == pytest.approx(complex(0.0, 2.0), abs=1e-9)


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
    m = sp.magnitudes
    assert max(range(33), key=lambda k: m[k]) == 7
    assert max(range(12, 33), key=lambda k: m[k]) == 17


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
    """Final 19-1-2023 Ej2a/b: z(t)=x(t)+y(t)cos(2pi*3Bt), B=1kHz.

    Oficial: ancho de banda de z(t) = 5B = 5kHz; muestreada a fm=10kHz la
    transformada Z_m(f) es periodica de periodo fm=10kHz (sin aliasing).
    Se contrasta la condicion de Nyquist del motor para fmax=5kHz a fm=10kHz
    y que a fm=9kHz si hay aliasing.
    """
    assert Svc.check_sampling(f_max=5000.0, fm=10000.0).has_aliasing is False
    assert Svc.check_sampling(f_max=5000.0, fm=9000.0).has_aliasing is True