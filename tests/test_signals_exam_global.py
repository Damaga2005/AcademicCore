# SPDX-License-Identifier: MIT
"""Validacion regla 11 - Corpus global de examenes oficiales (cuarta tanda).

Fuentes oficiales descargadas el 2026-12-14 (PDFs fuera del repo; aqui solo
transcripciones trazables):
- TU Delft (Paises Bajos): resit EE2S11 Signals and Systems 8-7-2024 + soluciones.
- MIT 6.003 (EE. UU.): finales Fall 2011, Spring 2010 y Fall 2009 + soluciones (OCW).
- Stanford EE261 (EE. UU.): midterms Fall 2006 y Fall 2007 (soluciones, SEE).
- ETH Zurich (Suiza): Signals & Systems final 31-1-2014 con soluciones.
- GATE EC 2026 (India, IIT Guwahati): papel + answer key oficial.
- Chungnam National Univ. (Corea): final 2025 - SOLO enunciado (casos derivados,
  contabilizados aparte, no regla 11 contra solucion).
Busquedas sin fuente oficial utilizable (registrado en el catalogo): Berkeley
EE120 (soluciones escaneadas sin texto), UIUC ECE210 (PDF tras login 401),
Imperial (servidor caido), Georgia Tech (solo enunciado), China/Japon sin
dominio universitario publico. Catalogo: docs/labs/SIGNALS_EXAMENES_GLOBAL.md.
"""

import math

import pytest
from academic_core.domain.signals.symbolic_systems import (
    bandlimited_sampled_energy_factor,
    is_harmonic_of,
    orthogonality_report,
)
from academic_core.domain.signals.symbolic_piecewise import (
    fourier_series_multiplier,
    moving_average_kernel,
)
import sympy as sp

from academic_core.domain.signals.symbolic_core import equivalent
from academic_core.domain.signals.symbolic_sequences import (
    roc_radius,
    z_transform,
)

from academic_core.domain.signals.block_diagrams import (
    open_loop_from_closed_loop,
    z_delay,
    z_feedback_loop,
    z_gain,
    z_parallel,
    z_series,
    z_stable_gain_intervals,
)
from academic_core.domain.signals.fourier_series_identities import (
    harmonics_from_shift_symmetry,
    parseval_series_sum,
)
from academic_core.domain.signals.inverse_dtft import inverse_dtft_polar
from academic_core.domain.signals.lti import verify_discrete_system_properties
from academic_core.domain.signals.library import Tone, sample_tones
from academic_core.domain.signals.matched import auto_correlation
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.periodicity import fundamental_period_samples
from academic_core.domain.signals.sampling import nyquist_max_period_s
from academic_core.domain.signals.spectrum import compute_spectrum, dfs_synthesis
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionS,
    TransferFunctionZ,
    ma1_spectral_factors,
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


# --------------------------------------------------------------- TU Delft 2024

def test_es110_tudelft_q1_energia_soporte_laplace():
    """TU Delft EE2S11 resit 8-7-2024 Q1: x(t)=e^{-t}[u(t-5)-u(t-6)].
    Oficial: causal; Ex=(e^{-10}-e^{-12})/2; Px=0; soporte de x*x = [10,12];
    X(s)=e^{-5(s+1)}(1-e^{-(s+1)})/(s+1), ROC = C (sin singularidad en s=-1).
    Energia y soporte via convolucion/con energia del motor (muestreado dt=0.01).
    """
    dt = 0.001
    xs = _sig([math.exp(-(3.0 + i * dt)) if 5.0 <= 3.0 + i * dt < 6.0 else 0.0 for i in range(6000)],
              origin=3.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.energy() == pytest.approx((math.exp(-10.0) - math.exp(-12.0)) / 2.0, rel=0.02)
    dt2 = 0.01
    xc = _sig([math.exp(-t) if 5.0 <= t < 6.0 else 0.0 for t in (i * dt2 for i in range(1400))],
              step=dt2, kind=SignalKind.ANALOG_MODEL)
    z = xc.convolve(xc)
    lo, hi = z.support(tol=1e-9)
    assert lo == pytest.approx(10.0, abs=0.02)
    assert hi == pytest.approx(12.0, abs=0.03)
    # X(s) = e^{-5(s+1)} (1 - e^{-(s+1)}) / (s+1)
    for s in (0.0, 1.0, 2.0):
        oficial = math.exp(-5.0 * (s + 1.0)) * (1.0 - math.exp(-(s + 1.0))) / (s + 1.0)
        assert xs.laplace_transform_at(s).real == pytest.approx(oficial, rel=0.02)


def test_es111_tudelft_q3_dsf_exp_y_parseval():
    """TU Delft Q3: x(t)=e^t en (-pi,pi), periodo 2pi. Oficial:
    Px=(e^{2pi}-e^{-2pi})/(4pi); Xk=(-1)^k (e^pi-e^{-pi})/(2pi(1-jk)).
    Tolerancia 0.02 en coeficientes y 2 % en Px (integracion numerica del
    analizador; serie truncada en |k|<=60, cuya cola 1/k^2 explica el 2 %).

    Regla 11 (2026-12-19): Px la da el motor (``total_power_parseval``); la
    prueba ya no suma |c_k|^2. La suma sum_k 1/(1+k^2) la da el motor por
    Parseval (``parseval_series_sum``: Px integrada en el tiempo dividida por la
    constante |a_k|^2(1+k^2), comprobada en k=0..6). Oficial: pi coth(pi); la
    solucion escribe 'pi tanh(pi)' (errata oficial, 0,7 % menor): la prueba
    comprueba el valor correcto y que la errata queda fuera de tolerancia.
    """
    def ef(t):
        tt = (t + math.pi) % (2.0 * math.pi) - math.pi
        return math.exp(tt)
    c = _coeffs(2.0 * math.pi, ef, 4)
    for k in range(5):
        oficial_k = ((-1) ** k) * (math.exp(math.pi) - math.exp(-math.pi)) / (2.0 * math.pi * (1.0 - 1j * k))
        assert c[k] == pytest.approx(oficial_k, abs=0.02)
    oficial_px = (math.exp(2.0 * math.pi) - math.exp(-2.0 * math.pi)) / (4.0 * math.pi)
    rep = FourierSeriesAnalyzer(2.0 * math.pi).analyze_function(ef, max_harmonic_K=60)
    assert rep.total_power_parseval == pytest.approx(oficial_px, rel=0.02)
    suma = parseval_series_sum(ef, 2.0 * math.pi, lambda k: 1.0 / (1.0 + k * k), t_start=-math.pi)
    assert suma.value == pytest.approx(math.pi / math.tanh(math.pi), rel=1e-6)
    assert suma.value != pytest.approx(math.pi * math.tanh(math.pi), rel=1e-3)  # errata oficial


def test_es112_tudelft_q2_polos_laplace_inversas():
    """TU Delft Q2: inversas de Laplace (oficial):
    (a) F(s)=(s-2)/(s^2-2s-3), Re>3 -> f=(3e^{-t}+e^{3t})/4 u(t)
    (b) G(s)=(3s+2)/(s^2+25), Re>0 -> g=(3cos5t+0.4sin5t)u(t)
    (c) W(s)=5/(s+2)^3, Re>-2 -> w=2.5 t^2 e^{-2t}u(t)
    Las tres ROC son semiplanos derechos: inversas causales.

    Regla 11 (2026-12-19): el motor antitransforma (``inverse_laplace_at``,
    fracciones simples con polo triple incluido); la prueba compara con la
    expresion oficial en instantes de prueba (tolerancia 1e-9 relativa).
    """
    tfa = TransferFunctionS(num=[1.0, -2.0], den=[1.0, -2.0, -3.0])
    tfb = TransferFunctionS(num=[3.0, 2.0], den=[1.0, 0.0, 25.0])
    tfc = TransferFunctionS(num=[5.0], den=[1.0, 6.0, 12.0, 8.0])
    for t in (0.0, 0.25, 0.5, 1.0, 2.0):
        assert tfa.inverse_laplace_at(t) == pytest.approx((3.0 * math.exp(-t) + math.exp(3.0 * t)) / 4.0, rel=1e-9)
        assert tfb.inverse_laplace_at(t) == pytest.approx(3.0 * math.cos(5.0 * t) + 0.4 * math.sin(5.0 * t),
                                                          rel=1e-9, abs=1e-12)
        assert tfc.inverse_laplace_at(t) == pytest.approx(2.5 * t ** 2 * math.exp(-2.0 * t), rel=1e-6, abs=1e-12)
    assert tfa.inverse_laplace_at(-1.0) == 0.0


def test_es113_tudelft_q4_autocorrelacion_y_H():
    """TU Delft Q4a: x[n]=[1,2,3] (n=0,1,2): r=x*x[-n] = [3,8,14,8,3] en n=-2..2.
    Q4d: y[n]=0.5y[n-1]+x[n]+x[n-1] => H(e^{jw})=(1+e^{-jw})/(1-0.5e^{-jw}):
    H(0)=4, H(pi)=0. (Q4b/Q4c ROC bilaterales: catalogo como parciales.)
    """
    r = auto_correlation(_sig([1.0, 2.0, 3.0]))
    assert r.axis.origin == pytest.approx(-2.0)
    assert [float(v) for v in r.values] == pytest.approx([3.0, 8.0, 14.0, 8.0, 3.0])
    tf = TransferFunctionZ(b=[1.0, 1.0], a=[1.0, -0.5])
    assert tf.response_at_omega(0.0).value == pytest.approx(complex(4.0, 0.0))
    assert tf.response_at_omega(math.pi).value == pytest.approx(0.0j, abs=1e-12)


def test_es114_tudelft_q6_polos_realizacion():
    """TU Delft Q6: H(z)=(-6+3z^{-1}+z^{-2})/(1+3z^{-1}-6z^{-2}).
    Oficial: inestable (polos fuera del circulo unidad), no minima (4 retardos, orden 2).
    ERRATA oficial en los valores: imprime polos -1.5+-j*sqrt(15)/2, pero las raices
    de z^2+3z-6=0 son reales (-3+-sqrt(33))/2 (1.372, -4.372). La conclusion
    (inestable) se mantiene; se asertan los polos correctos del motor.
    """
    tf = TransferFunctionZ(b=[-6.0, 3.0, 1.0], a=[1.0, 3.0, -6.0])
    poles = sorted(p.real for p in tf.poles())
    exp = sorted([(-3.0 - math.sqrt(33.0)) / 2.0, (-3.0 + math.sqrt(33.0)) / 2.0])
    assert poles == pytest.approx(exp, abs=1e-9)
    assert all(abs(p) > 1.0 for p in tf.poles())  # inestable (oficial)
    assert tf.is_stable is False


# --------------------------------------------------------------- MIT 6.003

def test_es115_mit_f11_q1_z_transform():
    """MIT 6.003 Fall 2011 final Q1: x[n]=sum_{k>=0} a^k delta[n-5k]. Oficial:
    X(z)=1/(1-a z^{-5}) = z^5/(z^5-a).

    Regla 11 (2026-12-19, motor simbolico): a queda simbolico (antes la prueba
    elegia a=0.5). El motor intercambia sumas (``z_transform`` de un sumatorio
    de impulsos desplazados) y da la serie geometrica cerrada; igualdad exacta
    con las dos formas oficiales. El radio |z|>a^{1/5} es la condicion de
    convergencia que adjunta el motor (la oficial no da la ROC).
    """
    n = sp.Symbol("n", integer=True)
    k = sp.Symbol("k", integer=True)
    a = sp.Symbol("a", positive=True)
    z = sp.Symbol("z")
    X = z_transform(sp.Sum(a ** k * sp.KroneckerDelta(n, 5 * k), (k, 0, sp.oo)), n, z)
    assert equivalent(X.expr, 1 / (1 - a * z ** -5))
    assert equivalent(X.expr, z ** 5 / (z ** 5 - a))
    assert equivalent(roc_radius(X.roc, z), a ** sp.Rational(1, 5))


def test_es116_mit_f11_q2_rango_K_estable():
    """MIT 6.003 Fall 2011 Q2 (final, ocw.mit.edu): rango de K para que el
    sistema DT del dibujo sea estable (y causal). Oficial: K > 4.5
    (H = K(z+1)/((1+K)z + K - 10)).

    Regla 11 (2026-12-19): el test transcribe el diagrama tal como esta
    dibujado (X -> suma(-Y) -> K -> suma con 10*delay de su salida W2 ->
    suma W2 + delay(W2) -> Y, realimentacion unitaria negativa); el motor
    reduce el diagrama y calcula los intervalos estables exactos de K.
    """
    d = z_delay(1)
    w2_loop = z_feedback_loop(z_gain(1.0), z_series(z_gain(10.0), d), positive=True)
    open_loop = z_series(w2_loop, z_parallel(z_gain(1.0), d))  # Y/W1 sin K
    intervals = z_stable_gain_intervals(open_loop)
    assert len(intervals) == 1
    assert intervals[0][0] == pytest.approx(4.5, abs=1e-9)
    assert intervals[0][1] == math.inf


def test_es117_mit_f11_q4a_sistema_G():
    """MIT 6.003 Fall 2011 Q4 (final): Bode de G(s) dibujado; lazo K G con
    realimentacion unitaria negativa. Oficial: (a) g(t)=(1-10t)e^{-10t}u(t)
    (G=s/(s+10)^2); (b) con K=81, H=81s/((s+1)(s+100)).

    Regla 11 (2026-12-19): se transcriben puntos de la figura: asintota +1
    por (0.1, 0.001), asintota -1 por (1000, 0.001) y la curva real en
    w=10 a la altura de la linea discontinua 0.05. El motor sintetiza G,
    da g(t) por fracciones simples y cierra el lazo con K=81.
    """
    G = TransferFunctionS.bandpass_from_bode_reading(low_point=(0.1, 0.001), high_point=(1000.0, 0.001),
                                                    omega_ref=10.0, mag_at_ref=0.05)
    for t in (0.0, 0.05, 0.1, 0.3, 1.0):
        assert G.inverse_laplace_at(t) == pytest.approx((1.0 - 10.0 * t) * math.exp(-10.0 * t), abs=1e-9)
    H = G.feedback(81.0)
    assert list(H.num) == pytest.approx([81.0, 0.0])
    assert sorted(p.real for p in H.poles()) == pytest.approx([-100.0, -1.0])
    assert all(abs(p.imag) < 1e-9 for p in H.poles())


def test_es118_mit_f11_q6_filtro_delta_menos_delta3():
    """MIT 6.003 Fall 2011 Q6: h[n]=delta[n]-delta[n-3].
    Oficial: H(e^{jO})=1-e^{-3jO}, |H|=2|sin(3O/2)|: cero en O=0 y O=2pi/3,
    maximo 2 en O=pi/3 y O=pi.
    """
    tf = TransferFunctionZ(b=[1.0, 0.0, 0.0, -1.0], a=[1.0])
    for Om in (0.0, math.pi / 3.0, 2.0 * math.pi / 3.0, math.pi, 1.0):
        assert tf.response_at_omega(Om).magnitude == pytest.approx(2.0 * abs(math.sin(1.5 * Om)), abs=1e-9)


def test_es119_mit_s10_q1_z_escalonada():
    """MIT 6.003 Spring 2010 Q1: x[n]=alpha^{floor(n/3)}u[n]. Oficial:
    X(z)=(1+z^{-1}+z^{-2})/(1-alpha z^{-3}), ROC |z|>alpha^{1/3}.

    Regla 11 (2026-12-19, motor simbolico): alpha simbolico (antes 0.5 elegido).
    El motor separa en fases n=3m+r para quitar floor() y suma las series
    geometricas; igualdad exacta con la X(z) oficial y radio de la ROC.
    """
    n = sp.Symbol("n", integer=True)
    alpha = sp.Symbol("alpha", positive=True)
    z = sp.Symbol("z")
    X = z_transform(alpha ** sp.floor(n / 3), n, z)
    assert equivalent(X.expr, (1 + z ** -1 + z ** -2) / (1 - alpha * z ** -3))
    assert equivalent(roc_radius(X.roc, z), alpha ** sp.Rational(1, 3))


def test_es120_mit_s10_q2_diseno_ct():
    """MIT 6.003 Spring 2010 Q2: sistema causal estable con |H|~4w (w->0) y
    ~100/w (w->inf) y |H(j5)|=50. Oficial: si, H(s)=100s/(s^2+2s+25),
    polos -1+-j*sqrt(24).

    Regla 11 (2026-12-19): el test transcribe solo los tres datos del
    enunciado (4, 100, w=5, 50); el motor sintetiza H(s) (forma de menor orden
    compatible con las pendientes +1/-1, supuesto documentado en el motor).
    """
    tf = TransferFunctionS.bandpass_from_asymptotes(low_coeff=4.0, high_coeff=100.0,
                                                    omega_ref=5.0, mag_at_ref=50.0)
    assert list(tf.num) == pytest.approx([100.0, 0.0])
    assert list(tf.den) == pytest.approx([1.0, 2.0, 25.0])
    poles = sorted(tf.poles(), key=lambda p: p.imag)
    assert poles[0] == pytest.approx(complex(-1.0, -math.sqrt(24.0)), abs=1e-9)
    assert poles[1] == pytest.approx(complex(-1.0, math.sqrt(24.0)), abs=1e-9)
    assert abs(tf.evaluate_s(complex(0.0, 5.0))) == pytest.approx(50.0)


def test_es121_mit_s10_q4_feedback_G():
    """MIT 6.003 Spring 2010 Q4 (final): |H(jw)| en rectas (H = G/(1+G));
    nivel a baja frecuencia 2/27 (texto). Oficial: una solucion
    G(s)=2(s+1)/(s+5)^2 (otras con cero en el semiplano derecho o signo).

    Regla 11 (2026-12-19): se transcriben las esquinas de la figura
    (verticales discontinuas en w=1 subida, w=3 y w=9 bajadas) y el nivel 2/27;
    el motor construye H de fase minima y despeja G de la formula de Black.
    """
    H = TransferFunctionS.from_straight_line_magnitude(low_gain=2.0 / 27.0, zero_corners=[1.0],
                                                       pole_corners=[3.0, 9.0])
    G = open_loop_from_closed_loop(H)
    assert list(G.num) == pytest.approx([2.0, 2.0])
    assert list(G.den) == pytest.approx([1.0, 10.0, 25.0])


def test_es122_mit_s10_q5_fourier_inversa():
    """MIT 6.003 Spring 2010 Q5 (final): |X(e^{jW})| = |sin(W/2)| y el angulo
    dibujado (en 0<W<2pi recta desde -pi/2 con pendiente -1/2, envuelta).
    Oficial: x[0] = -1/2, x[1] = 1/2, 0 en otro caso.

    Regla 11 (2026-12-19): el test transcribe ambas graficas en un periodo
    [0, 2pi); el motor hace la DTFT inversa.
    """
    x = inverse_dtft_polar(lambda w: abs(math.sin(w / 2.0)), lambda w: -math.pi / 2.0 - w / 2.0,
                           n_values=range(-4, 6))
    for n, v in x.items():
        expected = {0: -0.5, 1: 0.5}.get(n, 0.0)
        assert v.real == pytest.approx(expected, abs=1e-9)
        assert abs(v.imag) < 1e-9


def test_es123_mit_f09_q1_estabilidad_feedback():
    """MIT 6.003 Final Fall 2009 (17-12-2009) Ej1 «CT System with Feedback»
    (OCW MIT6_003F11_F09final_sol.pdf): G causal con dy/dt + y = dx/dt - x.
    a) entrada x1 = e^{-t} (t>=0): oficial y1 = (1 - 2t) e^{-t} u(t).
    b) lazo w -> (+/-) -> K -> G -> y con realimentacion unitaria negativa, K=10:
       oficial 11 dy/dt - 9 y = 10 dw/dt - 10 w.
    c) estable si y solo si -1 < K < 1.

    Regla 11 (2026-12-19, revisada con el PDF oficial): la prueba transcribe la
    ecuacion diferencial, la entrada (exponencial causal de amplitud 1 y tau=1)
    y K=10 del enunciado (antes usaba K=0.5, que el enunciado no da). El motor
    da y1 (``response_to`` + ``inverse_laplace_at``; la forma cerrada oficial se
    evalua en t como transcripcion, tolerancia 1e-9), la ecuacion del lazo
    (``feedback`` + ``as_differential_equation``) y el rango estable.
    """
    g = TransferFunctionS.from_differential_equation(y_coeffs=[1.0, 1.0], x_coeffs=[1.0, -1.0])
    x1 = TransferFunctionS.from_exponential_impulse(A=1.0, tau=1.0)
    y1 = g.response_to(x1)
    for t in (0.0, 0.25, 0.5, 1.0, 2.0, 4.0):
        assert y1.inverse_laplace_at(t) == pytest.approx((1.0 - 2.0 * t) * math.exp(-t), abs=1e-9)
    assert y1.inverse_laplace_at(-0.5) == 0.0
    y_coef, w_coef = g.feedback(10.0).as_differential_equation()
    assert (y_coef, w_coef) == ([11, -9], [10, -10])
    (lo, hi), = g.stable_gain_intervals(-100.0, 100.0)
    assert lo == pytest.approx(-1.0, abs=1e-9)
    assert hi == pytest.approx(1.0, abs=1e-9)


# --------------------------------------------------------------- Stanford EE261

def test_es124_stanford2006_q1_operador_promedio():
    """Stanford EE261 Fall 2006 Q1: f periodica periodo 1, Ah f(x) =
    (1/2h)int_{x-h}^{x+h} f. Oficial: la serie de Ah f multiplica cada
    coeficiente cn por sinc(2nh) (sinc normalizado).

    Regla 11 (2026-12-19, motor simbolico): h y n simbolicos (antes la prueba
    elegia f=cos y h=0.25). El motor da el nucleo del operador
    (``moving_average_kernel``) y el factor sobre c_n
    (``fourier_series_multiplier``), igual a sin(2 pi n h)/(2 pi n h).
    """
    t = sp.Symbol("t", real=True)
    h = sp.Symbol("h", positive=True)
    n = sp.Symbol("n", integer=True, nonzero=True)
    m = fourier_series_multiplier(moving_average_kernel(h, t), n, period=1)
    assert equivalent(m, sp.sin(sp.pi * 2 * n * h) / (sp.pi * 2 * n * h))


def test_es125_stanford2006_q2_energia_muestreo():
    """Stanford EE261 Fall 2006 Q2: g con Fg(s)=0 para |s|>=1/2. Oficial:
    energia int|g|^2 = suma_n |g(n)|^2 (Parseval/Rayleigh).

    Regla 11 (2026-12-19, motor simbolico): sin instancia elegida (antes
    g=sinc). El motor aplica el teorema de muestreo y Parseval a toda g de
    banda |f|<1/2 muestreada con T=1 (``bandlimited_sampled_energy_factor``:
    factor T, con T<=1/(2B) probado); el factor oficial es 1.
    """
    assert bandlimited_sampled_energy_factor(band_limit=sp.Rational(1, 2), period=1) == 1


# --------------------------------------------------------------- ETH Zurich 2014

def test_es126_eth_p1_tono_por_recursivo():
    """ETH Signals & Systems final 31-1-2014 P1: y[n]=a y[n-1]+b x[n].
    Oficial: estable sii |a|<1; con a=-sqrt(3)/3, b=1, x=2cos(pi n/2+pi/3)
    => H(pi/2) con |H|=sqrt(3)/2, angulo pi/6, salida
    y=sqrt(3)cos(pi n/2+pi/2) para todo n.
    """
    a = -math.sqrt(3.0) / 3.0
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -a])
    hv = tf.response_at_omega(math.pi / 2.0)
    assert hv.magnitude == pytest.approx(math.sqrt(3.0) / 2.0)
    assert hv.phase_rad == pytest.approx(math.pi / 6.0)
    y = tf.filter([2.0 * math.cos(math.pi * n / 2.0 + math.pi / 3.0) for n in range(200)])
    for n in range(150, 160):
        assert y[n] == pytest.approx(math.sqrt(3.0) * math.cos(math.pi * n / 2.0 + math.pi / 2.0), abs=1e-9)


def test_es127_eth_p2_muestreo_periodo_dft():
    """ETH P2A: x(t)=0.5+cos(2pi t+pi/7)+3cos(8pi t/3). Oficial: sin aliasing
    si 0<Ts<3/8; con Ts=1/4, periodo fundamental N0=12.
    P2B: DFS c=[1,.5,-1,0,-1,.5] (N0=6); DFT de dos periodos en magnitud
    [12,0,6,0,12,0,0,0,12,0,6,0].

    Regla 11 (2026-12-19): Ts maximo por ``nyquist_max_period_s`` (frecuencias
    angulares tal como estan en los cosenos), N0 por ``fundamental_period_samples``
    sobre las muestras de ``sample_tones`` y x[n] de P2B por ``dfs_synthesis``.
    """
    assert nyquist_max_period_s([2.0 * math.pi, 8.0 * math.pi / 3.0], unit="rad/s") == pytest.approx(3.0 / 8.0)
    xn = sample_tones([Tone(0.5, 0.0), Tone(1.0, 1.0, phase=math.pi / 7.0), Tone(3.0, 4.0 / 3.0)],
                      fm_hz=4.0, count=96)
    assert fundamental_period_samples(xn.values, max_period=48) == 12
    x2 = dfs_synthesis([1.0, 0.5, -1.0, 0.0, -1.0, 0.5], periods=2)
    sp12 = compute_spectrum(x2, N=12)
    assert list(sp12.magnitudes) == pytest.approx(
        [12.0, 0.0, 6.0, 0.0, 12.0, 0.0, 0.0, 0.0, 12.0, 0.0, 6.0, 0.0], abs=1e-9)


def test_es128_eth_p5_fir_psd():
    """ETH P5: H(O)=b0+b1 e^{-jO} con H(pi)=1 y Syy=5+4cos(O) para ruido
    blanco unidad. Oficial: b0=2, b1=1 (b0>0).

    Regla 11 (2026-12-19): el motor factoriza el espectro con la condicion
    H(pi)=1 (``ma1_spectral_factors``); la prueba ya no parte de la respuesta.
    """
    assert ma1_spectral_factors(5.0, 4.0, response_at_pi=1.0) == [(2.0, 1.0)]


def test_es129_eth_p6_clasificacion_sistemas():
    """ETH P6.1 (tabla oficial T/F): S1 y[n]=n x[n]-x[n-1] lineal SI,
    invariante NO; S2 y[n]=cos(x[n]) lineal NO, invariante SI; S3 y[n]=x[n]+1
    lineal NO (afín), invariante SI. Verificacion por contraejemplos del motor.
    """
    def s1(x):
        return [n * x[n] - (x[n - 1] if n >= 1 else 0.0) for n in range(len(x))]

    def s2(x):
        return [math.cos(v) for v in x]

    def s3(x):
        return [v + 1.0 for v in x]

    r1 = verify_discrete_system_properties(s1, test_len=40)
    assert (r1.is_linear, r1.is_time_invariant) == (True, False)
    r2 = verify_discrete_system_properties(s2, test_len=40)
    assert (r2.is_linear, r2.is_time_invariant) == (False, True)
    r3 = verify_discrete_system_properties(s3, test_len=40)
    assert (r3.is_linear, r3.is_time_invariant) == (False, True)


# --------------------------------------------------------------- GATE EC 2026 (India)

def test_es130_gate_q13_convolucion_laplace():
    """GATE EC 2026 Q13: Laplace de u(t-2)*(t u(t)). Answer key oficial: (D)
    e^{-2s}/s^3.

    Regla 11 (2026-12-19): el motor convoluciona y transforma (``convolve``,
    ``laplace_transform_at``); la prueba compara con la clave oficial en s.
    Tolerancia 2 % relativa: convolucion muestreada con dt=0.01 (el salto de
    u(t-2) da un error de orden dt) y registro truncado en 12 s (cola < 1e-6).
    """
    dt = 0.01
    x1 = _sig([1.0 if i * dt >= 2.0 else 0.0 for i in range(1200)], step=dt, kind=SignalKind.ANALOG_MODEL)
    x2 = _sig([i * dt for i in range(1200)], step=dt, kind=SignalKind.ANALOG_MODEL)
    cv = x1.convolve(x2)
    for s in (1.0, 1.5, 2.0, 3.0):
        assert cv.laplace_transform_at(s).real == pytest.approx(math.exp(-2.0 * s) / s ** 3, rel=0.02)


def test_es131_gate_q15_muestreo_aliasing_identico():
    """GATE EC 2026 Q15: Fs=40 Hz, x1=cos(20pit) (10 Hz), x2=cos(100pit)
    (50 Hz, aliasing). Answer key oficial: (D) las muestras 4a a 7a de x1 y
    x2 son iguales. De hecho las 10 primeras muestras coinciden todas
    (cos(pi n/2) en ambos casos).
    """
    x1 = sample_tones([Tone(1.0, 10.0)], fm_hz=40.0, count=10).values
    x2 = sample_tones([Tone(1.0, 50.0)], fm_hz=40.0, count=10).values
    assert x1[3:7] == pytest.approx(x2[3:7], abs=1e-12)  # opcion D (oficial)
    assert x1 == pytest.approx(x2, abs=1e-12)


def test_es132_gate_q16_polos_estable_causal():
    """GATE EC 2026 Q16: y[n]=(5/6)y[n-1]-(1/6)y[n-2]+x[n],
    x[n]=delta[n]-(1/3)delta[n-1]. Answer key oficial: (A) estable y causal.
    Polos 1/2 y 1/3 (dentro del circulo unidad); impulso 1, 1/2, 1/4, 1/8...
    """
    tf = TransferFunctionZ(b=[1.0, -1.0 / 3.0], a=[1.0, -5.0 / 6.0, 1.0 / 6.0])
    poles = sorted(p.real for p in tf.poles())
    assert poles == pytest.approx([1.0 / 3.0, 0.5], abs=1e-9)
    assert tf.is_stable is True
    assert list(tf.impulse_response(5)) == pytest.approx([1.0, 0.5, 0.25, 0.125, 0.0625])


def test_es133_gate_q37_q43_antisimetria_energia():
    """GATE EC 2026 Q43: x=2 en [0,1), E[x]/E[3x(-3t+5)] = 1/3. Answer key: (C).

    Regla 11 (2026-12-19): el motor transforma la senal (``affine_time``) y da
    el cociente de energias (``energy_ratio``); tolerancia 0.01 por el muestreo
    dt=0.001 de los bordes del pulso. Q37 (x(t-T/2)=-x(t) => a_{2m}=0, clave
    (A)): el motor aplica el teorema del desplazamiento de forma exacta
    (``harmonics_from_shift_symmetry``, aritmetica racional sobre k mod q), lo
    que vale para toda x con esa simetria, sin instancia elegida.
    """
    q37 = harmonics_from_shift_symmetry(0.5, -1)
    assert q37.modulus == 2 and q37.zero_residues == (0,)  # a_{2m} = 0
    assert q37.nonzero_residues == (1,)  # los impares no quedan forzados
    dt = 0.001
    xs = _sig([2.0 if 0.0 <= i * dt < 1.0 else 0.0 for i in range(2000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    ys = xs.affine_time(-3.0, 5.0, gain=3.0)
    assert xs.energy_ratio(ys) == pytest.approx(1.0 / 3.0, abs=0.01)


def test_es134_gate_q46_ancho_99pct_energia():
    """GATE EC 2026 Q46: x(t)=e^{-2t}, t>=0; B tal que el 99% de la energia
    esta en |f|<B. Answer key oficial: (B) 63/pi < B < 64/pi Hz (B=20.27 Hz).
    Fraccion de energia espectral (DFT del motor, dt=0.001, N=8192) en f=63/pi
    y f=64/pi: cruza 0.99 entre ambas.
    """
    dt = 0.001
    N = 8192
    sig = _sig([math.exp(-2.0 * i * dt) for i in range(N)], step=dt, kind=SignalKind.ANALOG_MODEL)
    from academic_core.domain.signals.spectrum import energy_bandwidth_hz

    B = energy_bandwidth_hz(sig, 0.99)  # resolucion 1/(8N dt) ~ 0.015 Hz
    assert 63.0 / math.pi < B < 64.0 / math.pi  # opcion (B) oficial


def test_es135_gate_q58_ortogonalidad():
    """GATE EC 2026 Q58 (paper EC.pdf p. 55 y EC_Keys.pdf, gate2026.iitg.ac.in):
    x1=cos(2 pi n t), x2=2 sin(4 pi n t), n entero positivo.
    (A) ortogonales en 0<=t<1/n; (B) ortonormales en 0<=t<1/n; (C) x2 es
    armonico de x1; (D) no ortogonales en 0<=t<1/(2n). Clave MSQ oficial: A;C;D.

    Regla 11 (2026-12-19, motor simbolico): n simbolico (antes n=1 elegido y
    producto interno por polarizacion en la prueba). El motor integra
    exactamente (``orthogonality_report``) y decide el armonico
    (``is_harmonic_of``); la prueba compara con la clave A;C;D.
    """
    t = sp.Symbol("t", real=True)
    n = sp.Symbol("n", positive=True, integer=True)
    x1 = sp.cos(2 * sp.pi * n * t)
    x2 = 2 * sp.sin(4 * sp.pi * n * t)
    full = orthogonality_report(x1, x2, t, 0, 1 / n)
    half = orthogonality_report(x1, x2, t, 0, 1 / (2 * n))
    respuestas = {
        "A": full.orthogonal,
        "B": full.orthonormal,
        "C": is_harmonic_of(x1, x2, t),
        "D": half.not_orthogonal,
    }
    assert {k for k, v in respuestas.items() if v} == {"A", "C", "D"}


# --------------------------------------------------------------- Corea CNU (derivado)

def test_es136_cnu2025_corea_dft_y_alias_derivados():
    """Chungnam National Univ. (Corea) Signals & Systems final 16-12-2025,
    SOLO enunciado (sin soluciones en el PDF): casos DERIVADOS de la
    definicion, no respuesta oficial (ver catalogo global).
    Q4: DFT N=4 de {1,0,-1,0} = [0,2,0,2] (real).
    Q6: cos(2pi*60t) muestreado a Fs=80 Hz => secuencia cos(pi n/2)
    (alias -20 Hz, Omega=-pi/2; cos es par).
    """
    sp = compute_spectrum(_sig([1.0, 0.0, -1.0, 0.0]), N=4)
    assert list(sp.magnitudes) == pytest.approx([0.0, 2.0, 0.0, 2.0], abs=1e-12)
    xa = [math.cos(2.0 * math.pi * 60.0 * n / 80.0) for n in range(16)]
    xb = [math.cos(math.pi * n / 2.0) for n in range(16)]
    assert xa == pytest.approx(xb, abs=1e-12)