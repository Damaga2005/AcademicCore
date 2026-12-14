# SPDX-License-Identifier: MIT
"""Validacion regla 11 - Corpus global, segunda pasada (ES-137..ES-148).

Fuentes oficiales descargadas el 2026-12-14 (PDFs fuera del repo):
- UC Berkeley EE120 Spring 2021 Midterm 1 + Solutions (via TBP, asociacion
  oficial de estudiantes de Berkeley, tbp.studentorg.berkeley.edu).
- UT Austin ECE/EE 313 (Bevans): finales Fall 2024 y Fall 2023 + soluciones
  (users.ece.utexas.edu, dominio oficial UT Austin).
- Tsinghua (China): examenes 2019/2006 via espejo GitHub de estudiantes
  (NO dominio oficial, SIN soluciones en el PDF): casos DERIVADOS de la
  definicion, contabilizados aparte (ES-147, ES-148).
Japon: el PDF oficial de UTokyo (2025system-je) es imagen escaneada sin capa
de texto y no hay OCR disponible; el espejo wiki de estudiantes se excluye.
Catalogo actualizado: docs/labs/SIGNALS_EXAMENES_GLOBAL.md (segunda pasada).
"""

import cmath
import math

import pytest

from academic_core.domain.circuits.signals.conv_view import (
    circular_convolve_discrete,
    continuous_convolution_rect_pulses,
    linear_convolve_discrete,
)
from academic_core.domain.circuits.signals.lti import (
    EchoFIR,
    verify_discrete_system_properties,
)
from academic_core.domain.circuits.signals.matched import auto_correlation
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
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


def _is_period(seq, N, upto=200):
    return all(abs(seq[n + N] - seq[n]) < 1e-9 for n in range(upto))


# --------------------------------------------------------------- Berkeley EE120 SP21

def test_es137_berkeley_sp21_p1_periodos_discretos():
    """UC Berkeley EE120 Spring 2021 Midterm 1 (soluciones TBP) P1 discreto:
    sin(pi n^2/3 - 1) periodo fundamental 6; e^{jpi n/8}cos(pi n/3) periodo
    48 = lcm(16,6); sin(3n-1) y cos(pi+0.2n) aperiódicos (sin periodo <=60).
    """
    s1 = [math.sin(math.pi * n * n / 3.0 - 1.0) for n in range(400)]
    assert _is_period(s1, 6)
    for d in (1, 2, 3):
        assert not _is_period(s1, d)
    s2 = [cmath.exp(1j * math.pi * n / 8.0) * math.cos(math.pi * n / 3.0) for n in range(400)]
    assert _is_period(s2, 48)
    for d in (16, 6, 24):
        assert not _is_period(s2, d)
    s3 = [math.sin(3.0 * n - 1.0) for n in range(400)]
    assert not any(_is_period(s3, N, upto=60) for N in range(1, 61))
    s4 = [math.cos(math.pi + 0.2 * n) for n in range(400)]
    assert not any(_is_period(s4, N, upto=60) for N in range(1, 61))


def test_es138_berkeley_sp21_p2_clasificacion():
    """Berkeley EE120 SP21 P2 (tabla oficial de soluciones):
    #8 y[n]=x[n]x[n-1]: no lineal, invariante (y causal/estable en la tabla);
    #5 y[n]=sum_{k>=n} x[k]: lineal, NO causal, inestable; h[n]=u[-n].
    La invarianza de #5 no se aserta con el verificador de ventana finita
    (artefacto de truncamiento; oficial: invariante, ver catalogo).
    """
    def s8(x):
        return [x[n] * (x[n - 1] if n >= 1 else 0.0) for n in range(len(x))]

    def s5(x):
        return [sum(x[k] for k in range(n, len(x))) for n in range(len(x))]

    r8 = verify_discrete_system_properties(s8, test_len=30)
    assert (r8.is_linear, r8.is_time_invariant, r8.is_causal, r8.is_stable) == (False, True, True, True)
    r5 = verify_discrete_system_properties(s5, test_len=30)
    assert (r5.is_linear, r5.is_causal) == (True, False)
    delta = [0.0] * 10 + [1.0] + [0.0] * 10  # delta en n=0 (origen -10)
    y5 = s5(delta)
    assert y5[10] == pytest.approx(1.0) and y5[9] == pytest.approx(1.0) and y5[11] == pytest.approx(0.0)


def test_es139_berkeley_sp21_p43_dsf_diente_sierra():
    """Berkeley EE120 SP21 P4.3: x(t)=t en [0,2], periodo 2 (diente de sierra).
    Oficial: a0=1; ak=-1/(j*pi*k) para k!=0.
    """
    def saw(t):
        return t % 2.0

    c = _coeffs(2.0, saw, 4)
    assert c[0] == pytest.approx(complex(1.0, 0.0), abs=6e-3)
    for k in (1, 2, 3):
        assert c[k] == pytest.approx(-1.0 / (1j * math.pi * k), abs=6e-3)


def test_es140_berkeley_sp21_p46_pesos_armonicos():
    """Berkeley EE120 SP21 P4.6a: h(t)=delta(t)+0.5 delta(t-3) (alfa=3, beta=1/2)
    sobre el diente de sierra de P4.3. Oficial: |Y(w)| con peso DC 3pi y pesos
    2pi|bk| en w=k*pi: k=1 -> 1 (impar), k=2 -> 3/2 (par), k=3 -> 1/3, k=4 -> 3/4.
    Con periodo 2, x(t-3)=x(t-1): se analiza y(t)=x(t)+0.5x(t-1) con el motor.
    """
    def saw(t):
        return t % 2.0

    def sawy(t):
        return saw(t) + 0.5 * saw(t - 3.0)

    cy = _coeffs(2.0, sawy, 4)
    for k, exp in ((0, 3.0 * math.pi), (1, 1.0), (2, 1.5), (3, 1.0 / 3.0), (4, 0.75)):
        assert 2.0 * math.pi * abs(cy[k]) == pytest.approx(exp, abs=0.02)


def test_es141_berkeley_sp21_p42_eco_magnitud():
    """Berkeley EE120 SP21 P4.2: h(t)=delta(t)+delta(t-2) (alfa=2, beta=1).
    Oficial: H(w)=1+e^{-2jw}=2e^{-jw}cos(w), |H(w)|=|2cos(w)|.
    Via EchoFIR discreto equivalente (F=w/2pi, retardo 2 muestras).
    """
    eco = EchoFIR(a=1.0, L=2)
    for w in (0.0, 1.0, math.pi / 2.0, math.pi, 2.5):
        assert abs(eco.freq_response(w / (2.0 * math.pi))) == pytest.approx(abs(2.0 * math.cos(w)), abs=1e-9)


def test_es142_berkeley_sp21_p5_rl():
    """Berkeley EE120 SP21 P5: RL con R=1 mOhm, L=100 uH. Oficial:
    h(t)=(R/L)e^{-(R/L)t}u(t) con R/L=10; H(w)=R/(R+jwL), |H(0)|=1 maximo.
    Se asertan polo (-R/L) y magnitudes en w=0 y w=R/L del motor TFS.
    """
    R, L = 1e-3, 100e-6
    tf = TransferFunctionS(num=[R], den=[L, R])
    assert tf.poles()[0] == pytest.approx(complex(-10.0, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(1.0, 0.0))
    assert abs(tf.evaluate_s(complex(0.0, 10.0))) == pytest.approx(1.0 / math.sqrt(2.0))


# --------------------------------------------------------------- UT Austin EE313

def test_es143_utaustin_f24_p2_convoluciones():
    """UT Austin ECE313 Fall 2024 P2: h[n]=delta[n]+...+delta[n-3]=[1,1,1,1].
    Oficial: (a) x1=[1,-1,1,-1] -> y=[1,0,1,0,-1,0,-1];
    (b) x2=(-1)^n u[n] -> y=delta[n]+delta[n-2]; (c) x3=(-1)^n -> y=0.
    """
    h = _sig([1.0] * 4)
    ya = linear_convolve_discrete(h, _sig([1.0, -1.0, 1.0, -1.0])).signal
    assert [float(v) for v in ya.values] == pytest.approx([1.0, 0.0, 1.0, 0.0, -1.0, 0.0, -1.0])
    yb = linear_convolve_discrete(h, _sig([((-1.0) ** n) for n in range(16)])).signal
    assert [float(v) for v in yb.values[:8]] == pytest.approx([1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    xc = _sig([((-1.0) ** n) for n in range(-10, 11)], origin=-10.0)
    yc = linear_convolve_discrete(h, xc).signal
    interior = [float(v) for v in yc.values[12:19]]  # n=2..8 aprox, ventana completa
    assert interior == pytest.approx([0.0] * len(interior), abs=1e-12)


def test_es144_utaustin_f23_p4_polocero():
    """UT Austin EE313 Fall 2023 P4: senal 1-3 Hz, fs=20 Hz, fc=2 Hz.
    Oficial: ceros en z=1 (0 Hz) y z=-1 (pi rad/sample); polos 0.9 e^{+-j pi/5}
    (pi/5 = 2pi*2/20). Se asertan ceros/polos del TFZ construido desde el
    enunciado y H(1)=H(-1)=0.
    """
    tf = TransferFunctionZ(b=[1.0, 0.0, -1.0], a=[1.0, -1.8 * math.cos(math.pi / 5.0), 0.81])
    zeros = sorted(z.real for z in tf.zeros())
    assert zeros == pytest.approx([-1.0, 1.0], abs=1e-9)
    for p in tf.poles():
        assert abs(abs(p) - 0.9) < 1e-9
        assert abs(abs(cmath.phase(p)) - math.pi / 5.0) < 1e-9
    assert tf.evaluate_z(1.0 + 0j) == pytest.approx(0.0j, abs=1e-12)
    assert tf.evaluate_z(-1.0 + 0j) == pytest.approx(0.0j, abs=1e-12)


def test_es145_utaustin_f24_p1_clasificacion():
    """UT Austin ECE313 Fall 2024 P1 (gemelos discretos de los sistemas CT):
    (b) y[n]=tan(x[n]) puntual: oficial NO lineal, SI invariante;
    (c) y[n]=x[2n] escala temporal: oficial SI lineal, NO invariante.
    Verificacion por contraejemplos del motor en su version discreta.
    """
    def stan(x):
        return [math.tan(v) if abs(math.cos(v)) > 1e-9 else 0.0 for v in x]

    def sscale(x):
        return [x[2 * n] if 2 * n < len(x) else 0.0 for n in range(len(x))]

    rt = verify_discrete_system_properties(stan, test_len=30)
    assert (rt.is_linear, rt.is_time_invariant) == (False, True)
    rs = verify_discrete_system_properties(sscale, test_len=30)
    assert (rs.is_linear, rs.is_time_invariant) == (True, False)


def test_es146_utaustin_f24_p6_cubo_espectral():
    """UT Austin ECE313 Fall 2024 P6b: bloque cubico y[n]=x[n]^3.
    Oficial: con entrada cos(w0 t), salida (3/4)cos(w0 t)+(1/4)cos(3 w0 t)
    (sin termino en 2w0). DFT N=64, w0=2pi/16: picos 24 en k=4 y 8 en k=12,
    ~0 en k=8 (2w0).
    """
    N = 64
    w0 = 2.0 * math.pi / 16.0
    seq = [math.cos(w0 * n) ** 3 for n in range(N)]
    sp = compute_spectrum(_sig(seq), N=N)
    assert sp.magnitudes[4] == pytest.approx(24.0, abs=1e-6)
    assert sp.magnitudes[12] == pytest.approx(8.0, abs=1e-6)
    assert sp.magnitudes[8] == pytest.approx(0.0, abs=1e-9)


# --------------------------------------------------------------- Tsinghua (derivado)

def test_es147_tsinghua2019_q2_convoluciones_derivado():
    """Tsinghua Signals and Systems final 2019 (transcripcion de estudiantes
    en GitHub, SIN soluciones: DERIVADO, no oficial) Q2: secuencias
    {1,-3,2,1} y {5,3,2,8}: convolucion circular N=4 = [-12,6,11,13];
    lineal = [5,-12,3,13,-17,18,8].
    """
    a = [1.0, -3.0, 2.0, 1.0]
    b = [5.0, 3.0, 2.0, 8.0]
    rc = circular_convolve_discrete(a, b, N=4)
    assert list(rc.circular_values) == pytest.approx([-12.0, 6.0, 11.0, 13.0])
    rl = linear_convolve_discrete(_sig(a), _sig(b)).signal
    assert [float(v) for v in rl.values] == pytest.approx([5.0, -12.0, 3.0, 13.0, -17.0, 18.0, 8.0])


def test_es148_tsinghua2019_q3_z_bilateral_derivado():
    """Tsinghua 2019 Q3 (DERIVADO, sin soluciones): x[n]=(-1/5)^{|n|}.
    Suma bilateral en z=1: X(1)=1+2*(-0.2/1.2)=2/3; forma cerrada
    1/(1+0.2 z^{-1}) + 1/(1+0.2 z) - 1 con ROC 0.2<|z|<5 (polo derecho -0.2).
    Se aserta la suma finita del motor (senal muestreada) y el polo.
    """
    seq = [((-0.2) ** abs(n)) for n in range(-200, 201)]
    assert sum(seq) == pytest.approx(2.0 / 3.0, abs=1e-12)
    tf = TransferFunctionZ(b=[1.0], a=[1.0, 0.2])
    assert tf.poles()[0] == pytest.approx(complex(-0.2, 0.0))

# --------------------------------------------------------------- NTNU (espejo oficial)

def test_es149_ntnu08_p2_respuesta_impulsional():
    """NTNU TTT4120 Fall 2008, Suggested Solution P2 (documento oficial NTNU
    via espejo dvikan.no; ver catalogo): H(z)=0.5/((1-0.5z^-1)(1-(1/3)z^-1)) =
    (3/2)/(1-0.5z^-1) - 1/(1-(1/3)z^-1), luego h[n]=1.5*(0.5)^n-(1/3)^n.
    """
    tf = TransferFunctionZ(b=[0.5], a=[1.0, -5.0 / 6.0, 1.0 / 6.0])
    h = tf.impulse_response(8)
    for n in range(8):
        assert h[n] == pytest.approx(1.5 * (0.5 ** n) - (1.0 / 3.0) ** n, rel=1e-9)


def test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion():
    """NTNU TTT4120 Fall 2008 P2(d)/P4(a) (espejo dvikan.no): para la h de
    ES-149, r_hh(m) = (6/5)(1/2)^m - (27/40)(1/3)^m (m>=0): r(0)=21/40,
    r(1)=3/8. Coeficiente de prediccion oficial (P4a): a=-r(1)/r(0)=-5/7.
    """
    tf = TransferFunctionZ(b=[0.5], a=[1.0, -5.0 / 6.0, 1.0 / 6.0])
    r = auto_correlation(_sig(tf.impulse_response(120)))

    def rat(m):
        vals = [float(v) for v in r.values]
        lags = [r.axis.origin + i * r.axis.step for i in range(len(vals))]
        i = min(range(len(lags)), key=lambda j: abs(lags[j] - float(m)))
        return vals[i]

    for m in (0, 1, 2, 5):
        assert rat(m) == pytest.approx(1.2 * (0.5 ** m) - 0.675 * (1.0 / 3.0) ** m, abs=1e-9)
    assert -rat(1) / rat(0) == pytest.approx(-5.0 / 7.0, abs=1e-12)


# --------------------------------------------------------------- UTokyo (derivado OCR)

def test_es151_utokyo2025_p1_convolucion_correlacion_derivado():
    """Univ. de Tokio, examen de ingreso de posgrado 2025 (IPC), Problema 1(1)
    —libreto oficial i.u-tokyo.ac.jp SIN soluciones: DERIVADO via OCR de las
    paginas en ingles (ver catalogo)—: rect_alpha con alpha=1; f(t)=rect(t-1)
    en [0.5,1.5], g(t)=rect(t/2) en [-1,1]. (f*g) trapecio: 0 en t<=-0.5,
    0.5 en 0, meseta 1 en [0.5,1.5], 0.5 en 2, 0 en 2.5. R_fg(t) (con f
    invertida) trapecio desplazado: valores en -2.5..0.5 dados abajo.
    """
    ts = [-1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    fg = continuous_convolution_rect_pulses(ts, (1.0, 0.5, 1.5), (1.0, -1.0, 1.0))
    assert fg == pytest.approx([0.0, 0.0, 0.5, 1.0, 1.0, 1.0, 0.5, 0.0], abs=1e-12)
    ts2 = [-2.5, -2.0, -1.5, -1.0, -0.5, 0.0, 0.5]
    rfg = continuous_convolution_rect_pulses(ts2, (1.0, -1.5, -0.5), (1.0, -1.0, 1.0))
    assert rfg == pytest.approx([0.0, 0.5, 1.0, 1.0, 1.0, 0.5, 0.0], abs=1e-12)


def test_es152_utokyo2025_p1_comb_autocorr_derivado():
    """UTokyo 2025 IPC Problema 1(2b)/(3b) —DERIVADO (sin soluciones oficiales,
    OCR de paginas EN): c(t)=(f*g)(t) de ES-151 con h(t)=comb_3(t): el tren
    de salida en [-3,3] es 0.5 delta(t) (solo n=0 cae en el soporte).
    Autocorrelacion de R_fg(t)*comb_{1/2}(t): maximo en tau=0 igual a la
    suma de cuadrados de R_fg(k/2) = 3.5.
    """
    samples = continuous_convolution_rect_pulses([-3.0, 0.0, 3.0], (1.0, 0.5, 1.5), (1.0, -1.0, 1.0))
    assert samples == pytest.approx([0.0, 0.5, 0.0], abs=1e-12)
    vals = continuous_convolution_rect_pulses([k / 2.0 for k in range(-5, 2)], (1.0, -1.5, -0.5), (1.0, -1.0, 1.0))
    assert sum(v * v for v in vals) == pytest.approx(3.5, abs=1e-12)
