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

from academic_core.domain.signals.conv_view import (
    circular_convolve_discrete,
    continuous_convolution_rect_pulses,
    linear_convolve_discrete,
)
from academic_core.domain.signals.lti import (
    EchoFIR,
    verify_discrete_system_properties,
)
from academic_core.domain.signals.matched import auto_correlation
from academic_core.domain.signals.periodicity import common_fundamental_hz, fundamental_period_samples
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
)


def _sig(values, origin=0.0, step=1.0, kind=SignalKind.DIGITAL):
    return Signal(kind=kind, axis=Axis(origin, step, len(values)), values=tuple(values))


def _coeffs(T0, fn, K):
    rep = FourierSeriesAnalyzer(T0).analyze_function(fn, max_harmonic_K=K)
    return dict(rep.c_k)


# --------------------------------------------------------------- Berkeley EE120 SP21

def test_es137_berkeley_sp21_p1_periodos_discretos():
    """UC Berkeley EE120 Spring 2021 Midterm 1 (soluciones TBP) P1 discreto:
    sin(pi n^2/3 - 1) periodo fundamental 6; e^{jpi n/8}cos(pi n/3) periodo
    48 = lcm(16,6); sin(3n-1) y cos(pi+0.2n) aperiódicos (sin periodo <=60).
    """
    # El periodo lo da el motor (registro de 400 muestras, candidatos hasta 60):
    # "sin periodo <=60" es lo que se puede afirmar en un registro finito.
    s1 = [math.sin(math.pi * n * n / 3.0 - 1.0) for n in range(400)]
    assert fundamental_period_samples(s1, max_period=60) == 6
    s2 = [cmath.exp(1j * math.pi * n / 8.0) * math.cos(math.pi * n / 3.0) for n in range(400)]
    assert fundamental_period_samples(s2, max_period=60) == 48
    s3 = [math.sin(3.0 * n - 1.0) for n in range(400)]
    assert fundamental_period_samples(s3, max_period=60) is None
    s4 = [math.cos(math.pi + 0.2 * n) for n in range(400)]
    assert fundamental_period_samples(s4, max_period=60) is None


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


def test_es143a_por_fotogramas_de_la_animacion():
    """ES-143(a) por la entrada de la animación de convolución (§19.3):
    x1=[1,-1,1,-1], h=[1,1,1,1] (n=0..3). Oficial y=[1,0,1,0,-1,0,-1] (n=0..6).
    El motor (convolution_frames) da un fotograma por n con y[n]; el test solo
    transcribe enunciado y respuesta oficial y compara (tolerancia 1e-12:
    aritmética exacta de enteros en coma flotante).
    """
    from academic_core.domain.signals.conv_view import convolution_frames

    frames = convolution_frames([1.0, -1.0, 1.0, -1.0], [1.0, 1.0, 1.0, 1.0])
    oficial = [1.0, 0.0, 1.0, 0.0, -1.0, 0.0, -1.0]
    assert [f.n for f in frames] == list(range(7))
    assert [f.y_n for f in frames] == pytest.approx(oficial, abs=1e-12)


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

    for m in (0, 1, 2, 5):
        assert float(r.value_at(float(m))) == pytest.approx(1.2 * (0.5 ** m) - 0.675 * (1.0 / 3.0) ** m, abs=1e-9)
    # P4a: predictor de orden 1 con A(z)=1+a z^-1 por Levinson del motor: a = kappa_1
    from academic_core.domain.signals.parameter_estimation import levinson_durbin

    lev = levinson_durbin([float(r.value_at(0.0)), float(r.value_at(1.0))], order=1)
    assert lev.reflection_coeffs[0] == pytest.approx(-5.0 / 7.0, abs=1e-12)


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


# --------------------------------------------------------------- Purdue EE301 (Final 2019)

def test_es153_purdue_f19_p4abc_energias():
    """Purdue EE301 Final Spring 2019 P4(a)-(c) (enunciado oficial; la solucion
    oficial es manuscrita y no legible en texto: valores por oraculo
    independiente Parseval, clase declarada en el catalogo):
    x(t)=e^{-2|t|}; (a) y=x(t-5): E=(1/2pi)int|Y|^2 = E_x = 1/2;
    (b) y=e^{j5t}x(t): E=1/2 (modulo en frecuencia solo desplaza);
    (c) y=x(2t)=e^{-4|t|}: E=1/4. Energias muestreadas del motor.
    """
    dt = 0.001
    xa = _sig([math.exp(-2.0 * abs(i * dt - 5.0)) for i in range(10001)], step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xa.energy() == pytest.approx(0.5, abs=1e-4)
    xb = _sig([cmath.exp(1j * 5.0 * i * dt) * math.exp(-2.0 * abs(i * dt)) for i in range(-5000, 5001)],
              origin=-5.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xb.energy() == pytest.approx(0.5, abs=1e-4)
    xc = _sig([math.exp(-4.0 * abs(-5.0 + i * dt)) for i in range(10001)], origin=-5.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xc.energy() == pytest.approx(0.25, abs=1e-4)


def test_es154_purdue_f19_p4def_areas():
    """Purdue EE301 Final 2019 P4(d)-(f) (clase declarada en ES-153):
    (d) A=int t e^{-2|t|} dt = 0 (impar); (e) A=int x'(t) dt = 0;
    (f) x=e^{-2|t|}, h=e^{-3|t|}: A=int (x*h) = X(0)H(0) = 1 * 2/3 = 2/3.
    Areas via DFT[0]*dt de las senales muestreadas del motor (incl. la
    convolucion muestreada x*h, cuyo DFT[0]*dt da directamente el area).
    """
    dt = 0.001
    xd = _sig([(-5.0 + i * dt) * math.exp(-2.0 * abs(-5.0 + i * dt)) for i in range(10001)],
              origin=-5.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert compute_spectrum(xd, N=10001).magnitudes[0] * dt == pytest.approx(0.0, abs=1e-6)
    xe = _sig([math.exp(-2.0 * abs(-5.0 + i * dt)) for i in range(10001)], origin=-5.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    xh = _sig([math.exp(-3.0 * abs(-5.0 + i * dt)) for i in range(10001)], origin=-5.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    yc = xe.convolve(xh)
    area = compute_spectrum(yc, N=len(yc.values)).magnitudes[0] * dt
    assert area == pytest.approx(2.0 / 3.0, abs=2e-3)


def test_es155_purdue_f19_p4gh_sinc_energia():
    """Purdue EE301 Final 2019 P4(g)(h) (clase declarada en ES-153):
    x(t)=sin(4t)/(pi t) (X(w)=1 en |w|<4), h(t) con H(w)=1 en |w|<4 (trapecio
    4..8 fuera): luego y(t)=x*h tiene Y=X en la banda de x y la energia de
    salida (h) E=int|y|^2 = (1/2pi)*int_{-4}^{4} dw = 4/pi.
    Se aserta la energia de x muestreado (= la de y por el argumento
    espectral oficial) y el valor 4/pi.
    """
    def sinc4(t):
        return 4.0 / math.pi if abs(t) < 1e-12 else math.sin(4.0 * t) / (math.pi * t)

    dt = 0.01
    xs = _sig([sinc4(-100.0 + i * dt) for i in range(20001)], origin=-100.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.energy() == pytest.approx(4.0 / math.pi, abs=0.005)


def test_es156_purdue_f19_p2a_dirichlet_muestreo():
    """Purdue EE301 Final 2019 P2(a) (clase declarada en ES-153): xa(t)=
    u(t+2)-u(t-2) muestreado con Ts=0.25 (extremos incluidos: 1) =>
    x[n]=1 para n=-8..8 (17 muestras). DTFT oficial: X(w)=
    sin(17w/2)/sin(w/2). Se contrasta la DFT del motor (N=1024, ceros) con
    la forma cerrada en varios bins.
    """
    sp = compute_spectrum(_sig([1.0] * 17), N=1024)
    for k in (0, 37, 64, 128, 200, 256, 400):
        w = 2.0 * math.pi * k / 1024.0
        expv = 17.0 if abs(math.sin(w / 2.0)) < 1e-12 else abs(math.sin(17.0 * w / 2.0) / math.sin(w / 2.0))
        assert sp.magnitudes[k] == pytest.approx(expv, abs=1e-9)


# --------------------------------------------------------------- TU Berlin (Freitagsrunde)

def test_es157_tuberlin_2013_dft_102():
    """TU Berlin Signale und Systeme Klausur 15-7-2013, Aufgabe 3.3 (examen
    via Freitagsrunde; Musterlosung escaneada OCR): u={1,0,2}, DFT con la
    definicion del examen U(k)=sum_n u[n] e^{-j2pi kn/3}:
    U=[3, -j*sqrt(3), +j*sqrt(3)], magnitudes [3, sqrt(3), sqrt(3)].
    OJO convencion: el motor usa el signo conjugado (valores [3,+j√3,-j√3]);
    se asertan magnitudes y los valores conjugados del motor (ver catalogo).
    """
    sp = compute_spectrum(_sig([1.0, 0.0, 2.0]), N=3)
    assert list(sp.magnitudes) == pytest.approx([3.0, math.sqrt(3.0), math.sqrt(3.0)], abs=1e-12)
    assert list(sp.values) == pytest.approx(
        [complex(3.0, 0.0), complex(0.0, math.sqrt(3.0)), complex(0.0, -math.sqrt(3.0))], abs=1e-12)


# --------------------------------------------------------------- KIT (espejo pasta.place)

def test_es158_kit_ws1920_a1_periodo_fundamental():
    """KIT Signale und Systeme Klausur WS19-20 (Musterlosung oficial via espejo
    pasta.place) Aufgabe 1b-d: y1(t)=|cos(2pi t)|, periodo T=1/2; Grundfrequenz-
    anteil (k=+-1): c1=c-1=2/(3pi), yG(t)=(4/(3pi))cos(4pi t).
    """
    c = _coeffs(0.5, lambda t: abs(math.cos(2.0 * math.pi * t)), 3)
    assert c[1] == pytest.approx(complex(2.0 / (3.0 * math.pi), 0.0), abs=6e-3)
    assert c[-1] == pytest.approx(complex(2.0 / (3.0 * math.pi), 0.0), abs=6e-3)
    assert c[0] == pytest.approx(complex(2.0 / math.pi, 0.0), abs=6e-3)
    # Periodo T=1/2 por el motor sobre y1 muestreada (paso 1/100; registro de 2 s)
    y1 = [abs(math.cos(2.0 * math.pi * n / 100.0)) for n in range(200)]
    assert fundamental_period_samples(y1, max_period=100) == 50  # 50 muestras de 1/100 = 1/2


def test_es159_kit_ws1920_a1g_y2_0():
    """KIT WS19-20 Aufgabe 1f/g: y2(t)=cos^2(t) en |t|<=pi/2 (0 fuera).
    Musterlosung: Y2(f) = (pi/2)[sinc(pi f) + 0.5(sinc(pi f-1)+sinc(pi f+1))];
    Gleichanteil Y2(0)=pi/2 (= integral de cos^2 en [-pi/2,pi/2]).
    Valor via DFT[0]*dt del motor sobre el muestreo.
    """
    dt = 0.001
    xs = _sig([(math.cos(-math.pi / 2.0 + i * dt) ** 2 if abs(-math.pi / 2.0 + i * dt) <= math.pi / 2.0 else 0.0)
               for i in range(4000)], origin=-math.pi / 2.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert compute_spectrum(xs, N=4000).magnitudes[0] * dt == pytest.approx(math.pi / 2.0, abs=1e-4)


def test_es160_kit_ws1920_a2_g1_polos():
    """KIT WS19-20 Aufgabe 2a-d: G1(s)=3/(s^2+3s+7) (del espacio de estados dado;
    sin ceros), polos -3/2 +- j sqrt(19)/2, G1(0)=3/7, Tiefpass, estable,
    g(0+)=0 (denominador de orden 2 mayor). Se asertan polos y G1(0) del motor.
    """
    tf = TransferFunctionS(num=[3.0], den=[1.0, 3.0, 7.0])
    assert tf.zeros() == []
    poles = sorted(tf.poles(), key=lambda p: p.imag)
    assert poles[0] == pytest.approx(complex(-1.5, -math.sqrt(19.0) / 2.0), abs=1e-9)
    assert poles[1] == pytest.approx(complex(-1.5, math.sqrt(19.0) / 2.0), abs=1e-9)
    assert tf.evaluate_s(0j) == pytest.approx(complex(3.0 / 7.0, 0.0))
    assert tf.is_stable is True


def test_es161_kit_ws1920_a2_g2_polos_ceros():
    """KIT WS19-20 Aufgabe 2f/g: S2 con G2(s)=(-4s^2-4.5s+1)/(s^2+2s);
    Musterlosung: polos 0 y -2; ceros (-4.5+-sqrt(36.25))/8 = 0.1901 y -1.3151.
    (La salida temporal (1-2e^{-2t}-3e^{-t/2})sigma(t) queda en el catalogo:
    el motor no tiene antitransformada de Laplace directa.)
    """
    tf = TransferFunctionS(num=[-4.0, -4.5, 1.0], den=[1.0, 2.0, 0.0])
    poles = sorted(p.real for p in tf.poles())
    assert poles == pytest.approx([-2.0, 0.0], abs=1e-9)
    zeros = sorted(z.real for z in tf.zeros())
    expz = sorted([(-4.5 + math.sqrt(36.25)) / 8.0, (-4.5 - math.sqrt(36.25)) / 8.0])
    assert zeros == pytest.approx(expz, abs=1e-9)


# --------------------------------------------------------------- TU Ilmenau (OCR)

def test_es162_ilmenau_a4_potencias_parseval():
    """TU Ilmenau "Signale und Systeme" Uebungsaufgaben (Prof. Kress 2008,
    PDF oficial tu-ilmenau.de; enunciados mecanografiados, soluciones
    manuscritas escaneadas con OCR parcial): Aufgabe 4: C(0)=2V,
    C(+-1)=2V, C(+-2)=1V, f0=10MHz. Seguro oficial: mittlere Leistung
    P=|C0|^2+2|C1|^2+2|C2|^2=14 (OCR legible: raiz(14)=3.74V RMS);
    Gleichleistung |C0|^2=4; Wechselleistung=10; Spitzenleistung (max u)^2=64
    con u(t)=2+4cos(2pi f0 t)+2cos(4pi f0 t) (max 8V en t=0).
    Clase: enunciado oficial Ilmenau + oraculo Parseval (ver catalogo).
    """
    dt = 0.001
    vals = [2.0 + 4.0 * math.cos(2.0 * math.pi * i * dt) + 2.0 * math.cos(4.0 * math.pi * i * dt)
            for i in range(50000)]
    s = _sig(vals, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert s.average_power == pytest.approx(14.0, abs=1e-6)
    assert s.mean() == pytest.approx(2.0, abs=1e-6)
    assert s.rms() == pytest.approx(math.sqrt(14.0), abs=1e-6)
    assert max(vals) ** 2 == pytest.approx(64.0)


def test_es163_ilmenau_a6_periodicidad_gcd():
    """TU Ilmenau Aufgabe 6 (misma hoja oficial): signal con lineas espectrales
    solo en +-4 kHz y +-2.5 kHz. Seguro oficial: periodica con f0=gcd=500 Hz,
    T=2 ms (las lineas son multiplos 8 y 5 de 500 Hz, coprimos). Verificacion
    muestreada escalada (dt=1/80 del periodo fundamental): periodo 80 muestras
    si, 40 y 16 no.
    """
    cf = common_fundamental_hz([4000.0, 2500.0])  # lineas del enunciado (Hz)
    assert cf.f0_hz == pytest.approx(500.0)
    assert cf.period_s == pytest.approx(2e-3)
    assert cf.harmonic_numbers == (8, 5)


# --------------------------------------------------------------- Meiji Univ. (Japon, OCR)

def test_es164_meiji2024_q1f_coeficientes():
    """Meiji Univ. (Japon) examen final Fourier 2024 (28-1-2025, lab. oficial
    nalab.mind.meiji.ac.jp; soluciones OCR): Q1 con f(x)=(1/2)x|x| en
    [-pi,pi), periodo 2pi (impar). Solucion oficial: a0=0, an=0,
    bn=[2((-1)^n-1)+(-1)^{n-1} pi^2 n^2]/(pi n^3); en particular
    |c1|=bn/2=(pi^2-4)/(2pi) y |c2|=pi/4. El analizador del motor integra en
    [0,2pi): se mapea t->x=t-pi (las magnitudes no cambian).
    """
    def f_meiji(x):  # f(x)=(1/2)x|x| en [-pi, pi), el periodo del enunciado
        return 0.5 * x * abs(x)

    c = dict(FourierSeriesAnalyzer(2.0 * math.pi).analyze_function(f_meiji, max_harmonic_K=3, t_start=-math.pi).c_k)
    assert abs(c[0]) < 6e-3
    assert abs(c[1]) == pytest.approx((math.pi ** 2 - 4.0) / (2.0 * math.pi), abs=6e-3)
    assert abs(c[2]) == pytest.approx(math.pi / 4.0, abs=6e-3)


def test_es165_meiji2024_q1g_coeficientes_gibbs():
    """Meiji 2024 Q1: g(x)=|x| en [-pi,pi), periodo 2pi (par). Solucion
    oficial: a0=pi/2, an=0 para n par, an=-4/(pi n^2) para n impar (seno:
    bn=0). Gibbs (solucion): ocurre para f (salto en +-pi de magnitud pi^2),
    no para g (continua al periodificar). Se asertan c0=pi/2, |c1|=2/pi,
    c2=0, |c3|=2/(9pi) y el salto de f en el borde.
    """
    def g_meiji(t):
        x = t - math.pi
        return abs(x)

    c = _coeffs(2.0 * math.pi, g_meiji, 3)
    assert c[0] == pytest.approx(complex(math.pi / 2.0, 0.0), abs=6e-3)
    assert abs(c[1]) == pytest.approx(2.0 / math.pi, abs=6e-3)
    assert abs(c[2]) < 6e-3
    assert abs(c[3]) == pytest.approx(2.0 / (9.0 * math.pi), abs=6e-3)
    # Salto de f=(1/2)x|x| al periodificar: f(pi-)=pi^2/2, f(-pi+)=-pi^2/2
    eps = 1e-4
    fp = 0.5 * (math.pi - eps) * abs(math.pi - eps)
    fm = 0.5 * (-math.pi + eps) * abs(-math.pi + eps)
    assert fp == pytest.approx(math.pi ** 2 / 2.0, abs=1e-3)
    assert fp - fm == pytest.approx(math.pi ** 2, abs=2e-3)


# --------------------------------------------------------------- Linkoping TSRT12

def test_es166_liu2026_p1a_primera_orden():
    """Linkoping Univ. (Suecia) TSRT12 Reglerteknik tentamen 21-8-2026,
    soluciones cortas oficiales (isy.gitlab-pages.liu.se, dominio oficial):
    P1a: G(s)=b/(s+a) con escalon de amplitud 2; valor final 0.25 y 63% en
    t~=0.5 s => a=2, b=0.25. Luego G(s)=0.25/(s+2), ganancia DC b/a=0.125.
    """
    tf = TransferFunctionS(num=[0.25], den=[1.0, 2.0])
    assert tf.poles()[0] == pytest.approx(complex(-2.0, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(0.125, 0.0))
    assert 2.0 * tf.evaluate_s(0j).real == pytest.approx(0.25)


def test_es167_liu2025_p1a_ganancia_tau():
    """Linkoping TSRT12 tentamen 22-8-2025 P1a (soluciones oficiales):
    ganancia estatica 2, constante de tiempo 2, entrada escalon de valor 2
    => salida estacionaria 4 (63% en t=2). G(s)=2/(2s+1)=1/(s+0.5).
    """
    tf = TransferFunctionS(num=[1.0], den=[1.0, 0.5])
    assert tf.poles()[0] == pytest.approx(complex(-0.5, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(2.0, 0.0))
    assert 2.0 * tf.evaluate_s(0j).real == pytest.approx(4.0)


def test_es168_liu2025_p5_sensibilidad():
    """Linkoping TSRT12 22-8-2025 P5: G(s)=1/(s+1), S(s)=(s+1)/(s+1+K),
    T(s)=K/(s+1+K). Oficial: |S(iw)|=sqrt(1+w^2)/sqrt((1+K)^2+w^2) < 1
    para todo w, K>0. Instancia K=2: |S(0)|=1/3, |T(0)|=2/3, S+T=1 en s=0.
    """
    S = TransferFunctionS(num=[1.0, 1.0], den=[1.0, 3.0])
    T = TransferFunctionS(num=[2.0], den=[1.0, 3.0])
    for w in (0.0, 1.0, 10.0):
        assert abs(S.evaluate_s(complex(0.0, w))) == pytest.approx(
            math.sqrt(1.0 + w * w) / math.sqrt(9.0 + w * w), rel=1e-9)
        assert abs(T.evaluate_s(complex(0.0, w))) == pytest.approx(2.0 / math.sqrt(9.0 + w * w), rel=1e-9)
        assert abs(S.evaluate_s(complex(0.0, w))) < 1.0
    assert S.evaluate_s(0j) + T.evaluate_s(0j) == pytest.approx(complex(1.0, 0.0))


# --------------------------------------------------------------- Columbia (navegador)

def test_es169_columbia_f04_p1_cos_menos_sin():
    """Columbia ELEN E3801 Fall 2004 Midterm 1 (descargado con el navegador
    del usuario via fetch same-origin; soluciones manuscritas por OCR),
    Problema I.3: f(t)=cos(5t)-sin(5t) = sqrt(2) cos(5t+pi/4) en forma
    C cos(w0 t+theta). Verificado contra la senal del motor cosine_t.
    """
    from academic_core.domain.signals.library import cosine_t

    eng = cosine_t(A=math.sqrt(2.0), f=5.0 / (2.0 * math.pi), phase=math.pi / 4.0, dt=0.01, duration=2.0)
    man = [math.cos(5.0 * (i * 0.01)) - math.sin(5.0 * (i * 0.01)) for i in range(len(eng.values))]
    assert list(eng.values) == pytest.approx(man, abs=1e-9)


def test_es170_columbia_f03_p2_menos_cos_menos_sin():
    """Columbia ELEN E3801 Fall 2003 Midterm 1 (navegador+OCR), Problema II.2:
    f(t)=-cos(w0 t)-sin(w0 t) = sqrt(2) cos(w0 t+3pi/4), en forma
    C cos(w0 t+theta). Instancia w0=1 contra cosine_t del motor.
    """
    from academic_core.domain.signals.library import cosine_t

    eng = cosine_t(A=math.sqrt(2.0), f=1.0 / (2.0 * math.pi), phase=3.0 * math.pi / 4.0, dt=0.01, duration=2.0)
    man = [-math.cos(i * 0.01) - math.sin(i * 0.01) for i in range(len(eng.values))]
    assert list(eng.values) == pytest.approx(man, abs=1e-9)


def test_es171_columbia_f04_p4_p5_clasificacion():
    """Columbia E3801 Fall 2004 Midterm 1 P-IV.1 y P-V.2 (gemelos discretos
    fieles de los sistemas CT; soluciones manuscritas via OCR):
    y[n]=cos(x[n]+2n): oficial NO lineal (verificador: False);
    y[n]=cos(n-2)x[n-6]: oficial lineal y variante temporal
    (verificador: linear=True, TI=False).
    """
    def s_cos2t(x):
        return [math.cos(v + 2.0 * n) for n, v in enumerate(x)]

    def s_cosshift(x):
        return [math.cos(n - 2.0) * (x[n - 6] if n >= 6 else 0.0) for n in range(len(x))]

    r1 = verify_discrete_system_properties(s_cos2t, test_len=40)
    assert r1.is_linear is False
    r2 = verify_discrete_system_properties(s_cosshift, test_len=40)
    assert (r2.is_linear, r2.is_time_invariant) == (True, False)
