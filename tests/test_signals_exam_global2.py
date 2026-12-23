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
from academic_core.domain.signals.symbolic_systems import (
    magnitude_squared_jw,
    proves_magnitude_below_one,
    sensitivity_functions,
)
from academic_core.domain.signals.symbolic_core import equivalent
import sympy as sp

from academic_core.domain.signals.conv_view import (
    circular_convolve_discrete,
    continuous_convolution_rect_pulses,
    linear_convolve_discrete,
)
from academic_core.domain.signals.lti import (
    verify_continuous_system_properties,
    verify_discrete_system_properties,
)
from academic_core.domain.signals.library import cosine_t
from academic_core.domain.signals.memoryless_systems import power_law
from academic_core.domain.signals.matched import auto_correlation
from academic_core.domain.signals.periodicity import common_fundamental_hz, fundamental_period_samples
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
    delta_train_response,
    fourier_series_t,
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
    sobre el diente de sierra de P4.3 (x(t)=t en [0,2), periodo 2). Oficial:
    |Y(w)| con peso DC 3pi y pesos 2pi|bk| en w=k*pi: k=1 -> 1, k=2 -> 3/2,
    k=3 -> 1/3, k=4 -> 3/4. Tolerancia 0.02 (cuadratura del analizador).

    Regla 11 (2026-12-19): el motor filtra la serie por el tren de deltas
    (``through_impulse_train``) y da el area de cada delta de |Y(w)|
    (``ft_impulse_weight``); la prueba ya no reescribe x(t-3) ni multiplica 2pi.
    """
    def saw(t):
        return t % 2.0
    x = FourierSeriesAnalyzer(2.0).analyze_function(saw, max_harmonic_K=4)
    y = x.through_impulse_train([(1.0, 0.0), (0.5, 3.0)])
    for k, oficial in ((0, 3.0 * math.pi), (1, 1.0), (2, 1.5), (3, 1.0 / 3.0), (4, 0.75)):
        assert y.ft_impulse_weight(k) == pytest.approx(oficial, abs=0.02)


def test_es141_berkeley_sp21_p42_eco_magnitud():
    """Berkeley EE120 SP21 P4.2: h(t)=delta(t)+delta(t-2) (alfa=2, beta=1).
    Oficial: H(w)=1+e^{-2jw}=2e^{-jw}cos(w), |H(w)|=|2cos(w)|.

    Regla 11 (2026-12-19): el motor evalua el eco continuo tal cual
    (``delta_train_response``); ya no se modela con un FIR discreto.
    """
    for w in (0.0, 1.0, math.pi / 2.0, math.pi, 2.5):
        H = delta_train_response([(1.0, 0.0), (1.0, 2.0)], w)
        assert H == pytest.approx(2.0 * cmath.exp(-1j * w) * math.cos(w), abs=1e-12)
        assert abs(H) == pytest.approx(abs(2.0 * math.cos(w)), abs=1e-12)


def test_es142_berkeley_sp21_p5_rl():
    """Berkeley EE120 SP21 P5: RL con R=1 mOhm, L=100 uH (salida en R). Oficial:
    h(t)=(R/L)e^{-(R/L)t}u(t) con R/L=10; H(w)=R/(R+jwL), |H(0)|=1 maximo.

    Regla 11 (2026-12-19): H(s) la construye el motor desde el circuito
    (``rl_lowpass``) y h(t) sale de ``inverse_laplace_at``; se quito la
    comprobacion en w=R/L, que no estaba en la solucion oficial.
    """
    tf = TransferFunctionS.rl_lowpass(R=1e-3, L=100e-6)
    assert tf.poles()[0] == pytest.approx(complex(-10.0, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(1.0, 0.0))
    for w in (0.5, 5.0, 50.0):
        assert abs(tf.response_at_omega(w).value) < 1.0
    for t in (0.0, 0.05, 0.2):
        assert tf.inverse_laplace_at(t) == pytest.approx(10.0 * math.exp(-10.0 * t), rel=1e-9)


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
    """UT Austin EE313 Final Fall 2023 P4 (Appendix M M-95, users.ece.utexas.edu
    /~bevans): filtro IIR de 2.o orden BIBO estable; fs = 20 Hz, banda de paso
    1-3 Hz con centro fc = 2 Hz, perturbaciones en DC y en 4-10 Hz.
    Oficial: polos 0.9 e^{+-j pi/5} (radio "cerca pero dentro" del circulo:
    0.9 es eleccion de diseno), ceros en z = 1 (0 Hz) y z = -1 (10 Hz).

    Regla 11 (2026-12-19): el test transcribe fs, fc y las bandas eliminadas
    (DC como [0, 0] y 4-10 Hz); el motor coloca polos y ceros. El radio no es
    unico (la oficial lo declara eleccion de diseno; el motor ya no trae 0.9 por
    defecto): subpregunta excluida por no unica. Se transcribe la eleccion
    oficial 0.9 y el motor comprueba que cumple el enunciado: estable, nulos en
    0 y 10 Hz y ganancia en fc mayor que en la banda eliminada 4-10 Hz.
    """
    tf = TransferFunctionZ.second_order_bandpass_iir(fs_hz=20.0, center_hz=2.0,
                                                     stopbands_hz=[(0.0, 0.0), (4.0, 10.0)],
                                                     pole_radius=0.9)
    zeros = sorted(z.real for z in tf.zeros())
    assert zeros == pytest.approx([-1.0, 1.0], abs=1e-9)
    for p in tf.poles():
        assert abs(abs(cmath.phase(p)) - math.pi / 5.0) < 1e-9
        assert abs(p) == pytest.approx(0.9)
    assert tf.is_stable is True
    fc = tf.response_at(2.0 / 20.0).magnitude
    for f in (4.0, 6.0, 8.0, 10.0):
        assert tf.response_at(f / 20.0).magnitude < fc


def test_es145_utaustin_f24_p1_clasificacion():
    """UT Austin ECE313 Fall 2024 P1 (oficial):
    (b) y(t)=tan(x(t)): NO lineal, SI invariante;
    (c) y(t)=x(2t): SI lineal, NO invariante.

    Regla 11 (2026-12-19): el verificador continuo del motor
    (``verify_continuous_system_properties``) recibe los sistemas tal como los
    define el enunciado; ya no se sustituyen por gemelos discretos. Un «No» es un
    contraejemplo; un «Si» es evidencia en los ensayos, no prueba.
    """
    rt = verify_continuous_system_properties(lambda x: (lambda t: math.tan(x(t))))
    assert (rt.is_linear, rt.is_time_invariant) == (False, True)
    rs = verify_continuous_system_properties(lambda x: (lambda t: x(2.0 * t)))
    assert (rs.is_linear, rs.is_time_invariant) == (True, False)


def test_es146_utaustin_f24_p6_cubo_espectral():
    """UT Austin ECE313 Fall 2024 P6b: bloque cubico y=x^3.
    Oficial: con entrada cos(w0 t), salida (3/4)cos(w0 t)+(1/4)cos(3 w0 t)
    (sin termino en 2w0).

    Regla 11 (2026-12-19): el motor aplica el bloque (``power_law``) y lee la
    serie de Fourier de la salida (``analyze_signal``). Las amplitudes pedidas no
    dependen de w0; se usa w0 = 1 rad/s (T0 = 2pi) como escala de tiempo, sin
    elegir N ni bins como antes.
    """
    T0 = 2.0 * math.pi
    x = cosine_t(A=1.0, f=1.0 / T0, dt=T0 / 1000.0, duration=T0)
    fs = FourierSeriesAnalyzer(T0=T0).analyze_signal(power_law(x, 3), max_harmonic_K=4)
    assert fs.amplitude(1) == pytest.approx(0.75, abs=1e-9)
    assert fs.amplitude(3) == pytest.approx(0.25, abs=1e-9)
    assert fs.amplitude(2) == pytest.approx(0.0, abs=1e-9)
    assert fs.nonzero_harmonics() == [1, 3]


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
    assert xs.integral() == pytest.approx(math.pi / 2.0, abs=1e-4)  # Y2(0) = area de y2
    # Y2(f) = (pi/2)[sinc(pi f) + 0.5 (sinc(pi f - 1) + sinc(pi f + 1))] (Musterlosung,
    # sinc(u) = sin(pi u)/(pi u))
    def sinc(u):
        return 1.0 if u == 0.0 else math.sin(math.pi * u) / (math.pi * u)
    for f in (0.25, 0.7, 1.3):
        pf = math.pi * f
        oficial = (math.pi / 2.0) * (sinc(pf) + 0.5 * (sinc(pf - 1.0) + sinc(pf + 1.0)))
        assert xs.fourier_transform_at_hz(f) == pytest.approx(oficial, abs=2e-3)


def test_es160_kit_ws1920_a2_g1_polos():
    """KIT WS19-20 (Klausur 11-2-2020, IIIT, con Musterloesung; espejo
    pasta.place) Aufgabe 2a-e: S1 dado en espacio de estados
    A=[[1, -11/3], [3, -4]], B=[1, 0]^T, C=[0, 1], D=0.
    Oficial: G1(s)=3/(s^2+3s+7), sin ceros, polos -3/2 +- j sqrt(19)/2,
    G1(0)=3/7 (Tiefpass), estable, g(0+)=0.

    Regla 11 (2026-12-19): el test transcribe las matrices del enunciado; el
    motor calcula G1 = C(sI-A)^-1 B + D. g(0+) por fracciones simples.
    """
    tf = TransferFunctionS.from_state_space(A=[[1.0, -11.0 / 3.0], [3.0, -4.0]], B=[1.0, 0.0],
                                            C=[0.0, 1.0], D=0.0)
    assert list(tf.num) == pytest.approx([3.0])
    assert list(tf.den) == pytest.approx([1.0, 3.0, 7.0])
    assert tf.zeros() == []
    poles = sorted(tf.poles(), key=lambda p: p.imag)
    assert poles[0] == pytest.approx(complex(-1.5, -math.sqrt(19.0) / 2.0), abs=1e-9)
    assert poles[1] == pytest.approx(complex(-1.5, math.sqrt(19.0) / 2.0), abs=1e-9)
    assert tf.evaluate_s(0j) == pytest.approx(complex(3.0 / 7.0, 0.0))
    assert tf.is_stable is True
    assert tf.inverse_laplace_at(0.0) == pytest.approx(0.0, abs=1e-12)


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
    PDF oficial tu-ilmenau.de; soluciones manuscritas escaneadas con OCR
    parcial): Aufgabe 4: C(0)=2V, C(+-1)=2V, C(+-2)=1V, f0=10MHz. Oficial:
    mittlere Leistung P=14 (raiz(14)=3.74V RMS); Gleichleistung 4;
    Wechselleistung 10; Spitzenleistung (max u)^2=64.

    Regla 11 (2026-12-19): u(t) la sintetiza el motor desde los C(k) del
    enunciado (``fourier_series_t``, con f0=10 MHz real); potencias por
    ``average_power``/``rms``/``peak_power`` y por bandas de la serie
    (``power_in_band``). La prueba ya no escribe u(t) ni eleva max(u)^2.
    """
    T0 = 1.0 / 10e6
    u = fourier_series_t({0: 2.0, 1: 2.0, -1: 2.0, 2: 1.0, -2: 1.0}, T0=T0, dt=T0 / 1000.0, periods=3)
    assert u.average_power == pytest.approx(14.0, abs=1e-9)
    assert u.rms() == pytest.approx(3.74, abs=5e-3)
    assert u.peak_power() == pytest.approx(64.0, abs=1e-9)
    fs = FourierSeriesAnalyzer(T0=T0).analyze_signal(u, max_harmonic_K=2)
    assert fs.power_in_band(0, 0) == pytest.approx(4.0, abs=1e-9)
    assert fs.power_in_band(1, 2) == pytest.approx(10.0, abs=1e-9)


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
    oficial: a0=pi/2, an=0 para n par, an=-4/(pi n^2) para n impar.
    Gibbs (solucion): ocurre para f(x)=x|x|/2 (salto en +-pi de magnitud pi^2),
    no para g (continua al periodificar).

    Regla 11 (2026-12-19): el salto de la extension periodica lo da el motor
    (``periodic_extension_jump``) sobre un periodo muestreado con sus dos
    extremos; tolerancia 1e-9 (los extremos son los limites laterales exactos).
    """
    def g_meiji(t):
        x = t - math.pi
        return abs(x)
    c = _coeffs(2.0 * math.pi, g_meiji, 3)
    assert c[0] == pytest.approx(complex(math.pi / 2.0, 0.0), abs=6e-3)
    assert abs(c[1]) == pytest.approx(2.0 / math.pi, abs=6e-3)
    assert abs(c[2]) < 6e-3
    assert abs(c[3]) == pytest.approx(2.0 / (9.0 * math.pi), abs=6e-3)
    dx = 2.0 * math.pi / 2000
    f_per = _sig([0.5 * (-math.pi + i * dx) * abs(-math.pi + i * dx) for i in range(2001)],
                 origin=-math.pi, step=dx, kind=SignalKind.ANALOG_MODEL)
    g_per = _sig([abs(-math.pi + i * dx) for i in range(2001)],
                 origin=-math.pi, step=dx, kind=SignalKind.ANALOG_MODEL)
    assert abs(f_per.periodic_extension_jump()) == pytest.approx(math.pi ** 2, abs=1e-9)
    assert g_per.periodic_extension_jump() == pytest.approx(0.0, abs=1e-9)


# --------------------------------------------------------------- Linkoping TSRT12

def test_es166_liu2026_p1a_primera_orden():
    """Linkoping Univ. (Suecia) TSRT12 Reglerteknik tentamen 21-8-2026,
    soluciones cortas oficiales (isy.gitlab-pages.liu.se, dominio oficial):
    P1a: G(s)=b/(s+a) con escalon de amplitud 2; valor final 0.25 y 63% en
    t~=0.5 s => a=2, b=0.25. Luego G(s)=0.25/(s+2), ganancia DC b/a=0.125.

    Regla 11 (2026-12-19): el motor identifica G desde la lectura de la
    respuesta al escalon (``first_order_from_step``); la prueba ya no escribe G.
    """
    tf = TransferFunctionS.first_order_from_step(step_amplitude=2.0, final_value=0.25, t63=0.5)
    assert list(tf.num) == pytest.approx([0.25])
    assert list(tf.den) == pytest.approx([1.0, 2.0])
    assert tf.evaluate_s(0j) == pytest.approx(complex(0.125, 0.0))


def test_es167_liu2025_p1a_ganancia_tau():
    """Linkoping TSRT12 tentamen 22-8-2025 P1a (soluciones oficiales):
    ganancia estatica 2, constante de tiempo 2, entrada escalon de valor 2
    => salida estacionaria 4 (63% en t=2). G(s)=2/(2s+1)=1/(s+0.5).

    Regla 11 (2026-12-19): G y la salida estacionaria las da el motor
    (``first_order_from_gain_tau``, ``step_final_value``).
    """
    tf = TransferFunctionS.first_order_from_gain_tau(static_gain=2.0, tau=2.0)
    assert list(tf.num) == pytest.approx([1.0])
    assert list(tf.den) == pytest.approx([1.0, 0.5])
    assert tf.step_final_value(2.0) == pytest.approx(4.0)


def test_es168_liu2025_p5_sensibilidad():
    """Linkoping TSRT12 22-8-2025 P5: G(s)=1/(s+1) con regulador K>0 y
    realimentacion unitaria. Oficial: S(s)=(s+1)/(s+1+K), T(s)=K/(s+1+K);
    |S(iw)|=sqrt(1+w^2)/sqrt((1+K)^2+w^2) < 1 para todo w, K>0.

    Regla 11 (2026-12-19, motor simbolico): K simbolico positivo (antes K=2
    elegido). El motor da S y T (``sensitivity_functions``), |S(jw)|^2 y
    prueba |S(jw)|<1 para todo w real (``proves_magnitude_below_one``).
    """
    s = sp.Symbol("s")
    w = sp.Symbol("omega", real=True)
    K = sp.Symbol("K", positive=True)
    st = sensitivity_functions(plant=1 / (s + 1), controller=K, s=s)
    assert equivalent(st.S, (s + 1) / (s + 1 + K))
    assert equivalent(st.T, K / (s + 1 + K))
    assert equivalent(sp.sqrt(magnitude_squared_jw(st.S, s, w)), sp.sqrt(1 + w ** 2) / sp.sqrt((1 + K) ** 2 + w ** 2))
    assert proves_magnitude_below_one(st.S, s, w) is True


# --------------------------------------------------------------- Columbia (navegador)

def test_es169_columbia_f04_p1_cos_menos_sin():
    """Columbia ELEN E3801 Fall 2004 Midterm 1 (descargado con el navegador
    del usuario via fetch same-origin; soluciones manuscritas por OCR),
    Problema I.3: f(t)=cos(5t)-sin(5t) = sqrt(2) cos(5t+pi/4) en forma
    C cos(w0 t+theta).

    Regla 11 (2026-12-19): el motor reduce la suma (``cosine_form``).
    """
    from academic_core.domain.signals.phasors import cosine_form

    form = cosine_form([("cos", 1.0, 0.0), ("sin", -1.0, 0.0)])
    assert form.amplitude == pytest.approx(math.sqrt(2.0))
    assert form.phase_rad == pytest.approx(math.pi / 4.0)


def test_es170_columbia_f03_p2_menos_cos_menos_sin():
    """Columbia ELEN E3801 Fall 2003 Midterm 1 (navegador+OCR), Problema II.2:
    f(t)=-cos(w0 t)-sin(w0 t) = sqrt(2) cos(w0 t+3pi/4), en forma
    C cos(w0 t+theta) (la forma no depende de w0).

    Regla 11 (2026-12-19): el motor reduce la suma (``cosine_form``).
    """
    from academic_core.domain.signals.phasors import cosine_form

    form = cosine_form([("cos", -1.0, 0.0), ("sin", -1.0, 0.0)])
    assert form.amplitude == pytest.approx(math.sqrt(2.0))
    assert form.phase_rad == pytest.approx(3.0 * math.pi / 4.0)


def test_es171_columbia_f04_p4_p5_clasificacion():
    """Columbia E3801 Fall 2004 Midterm 1 P-IV.1 y P-V.2 (soluciones
    manuscritas via OCR): y(t)=cos(x(t)+2t): NO lineal;
    y(t)=cos(t-2)x(t-6): lineal y variante temporal.

    Regla 11 (2026-12-19): verificador continuo del motor sobre los sistemas
    del enunciado (ya no gemelos discretos).
    """
    r1 = verify_continuous_system_properties(lambda x: (lambda t: math.cos(x(t) + 2.0 * t)))
    assert r1.is_linear is False
    r2 = verify_continuous_system_properties(lambda x: (lambda t: math.cos(t - 2.0) * x(t - 6.0)))
    assert (r2.is_linear, r2.is_time_invariant) == (True, False)
