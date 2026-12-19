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


def test_es111_tudelft_q3_dsf_exp_y_parseval():
    """TU Delft Q3: x(t)=e^t en (-pi,pi), periodo 2pi. Oficial:
    Px=(e^{2pi}-e^{-2pi})/(4pi); Xk=(-1)^k (e^pi-e^{-pi})/(2pi(1-jk)).
    Tolerancia 0.02 en coeficientes y 2 % en Px (integracion numerica del
    analizador; serie truncada en |k|<=60, cuya cola 1/k^2 explica el 2 %).

    Regla 11 (2026-12-19): Px la da el motor (``total_power_parseval``); la
    prueba ya no suma |c_k|^2. La identidad sum 1/(1+k^2) = pi coth(pi) (con la
    errata oficial 'pi tanh(pi)') es una consecuencia matematica que el motor no
    produce: subpregunta catalogada como no soportada.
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
    """MIT 6.003 Fall 2011 final Q1: x[n]=suma a^k delta[n-5k]. Oficial:
    X(z)=1/(1-a z^{-5}) (forma z^5/(z^5-a)). Instancia a=0.5: respuesta al
    impulso 1 en n=0, 0.5 en n=5, 0.25 en n=10; polos |z|=a^{1/5}=0.8706.
    """
    tf = TransferFunctionZ(b=[1.0], a=[1.0, 0.0, 0.0, 0.0, 0.0, -0.5])
    h = tf.impulse_response(12)
    assert h[0] == pytest.approx(1.0)
    assert h[5] == pytest.approx(0.5)
    assert h[10] == pytest.approx(0.25)
    assert abs(tf.poles()[0]) == pytest.approx(0.5 ** 0.2, rel=1e-6)


def test_es116_mit_f11_q2_rango_K_estable():
    """MIT 6.003 Fall 2011 Q2: sistema DT con realimentacion (dibujo del
    enunciado); solucion oficial: H(z)=K(z+1)/((1+K)z+K-10) en forma
    equivalente, polo z_p=(10-K)/(1+K); estable (causal) si y solo si K>4.5.
    (K=5: polo 5/6; K=4: polo 1.2 inestable; K=4.5: polo 1 marginal.)
    """
    for K, stable in ((5.0, True), (9.0, True), (4.0, False)):
        tf = TransferFunctionZ(b=[K, K], a=[1.0 + K, K - 10.0])
        p = tf.poles()[0]
        assert p == pytest.approx(complex((10.0 - K) / (1.0 + K), 0.0))
        assert (abs(p) < 1.0) is stable
    tfm = TransferFunctionZ(b=[4.5, 4.5], a=[5.5, -5.5])
    assert abs(tfm.poles()[0]) == pytest.approx(1.0)


def test_es117_mit_f11_q4a_sistema_G():
    """MIT 6.003 Fall 2011 Q4a: de los Bode de G(s) (solucion oficial):
    G(s)=s/(s+10)^2, g(t)=(1-10t)e^{-10t}u(t); cero en 0, polo doble en -10,
    |G(j10)|=0.05. (Q4b Bode de H con K=81: catalogo como grafico parcial.)
    """
    tf = TransferFunctionS(num=[1.0, 0.0], den=[1.0, 20.0, 100.0])
    assert tf.zeros()[0] == pytest.approx(0.0j, abs=1e-9)
    for p in tf.poles():
        assert p == pytest.approx(complex(-10.0, 0.0), abs=1e-6)
    assert abs(tf.evaluate_s(complex(0.0, 10.0))) == pytest.approx(0.05)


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
    Instancia alpha=0.5: escalera 1,1,1,0.5,0.5,0.5,0.25,...; |polos|=0.7937.
    """
    tf = TransferFunctionZ(b=[1.0, 1.0, 1.0], a=[1.0, 0.0, 0.0, -0.5])
    assert list(tf.impulse_response(10)) == pytest.approx(
        [1.0, 1.0, 1.0, 0.5, 0.5, 0.5, 0.25, 0.25, 0.25, 0.125])
    assert abs(tf.poles()[0]) == pytest.approx(0.5 ** (1.0 / 3.0), rel=1e-6)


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
    """MIT 6.003 Spring 2010 Q4: H(s)=2(s+1)/((s+3)(s+9)) (de la recta Bode).
    Oficial: una solucion G(s)=2(s+1)/(s+5)^2 con H=G/(1+G) (Black).
    Se verifica la identidad de Black evaluando ambas en puntos s.
    """
    tg = TransferFunctionS(num=[2.0, 2.0], den=[1.0, 10.0, 25.0])
    th = TransferFunctionS(num=[2.0, 2.0], den=[1.0, 12.0, 27.0])
    for s in (0j, 1j, 10j, complex(2.0, 3.0)):
        g = tg.evaluate_s(s)
        assert g / (1.0 + g) == pytest.approx(th.evaluate_s(s), rel=1e-9, abs=1e-12)


def test_es122_mit_s10_q5_fourier_inversa():
    """MIT 6.003 Spring 2010 Q5: |X(e^{jO})|=|sin(O/2)| con la fase de la
    figura. Oficial: X(e^{jO})=-j*sin(O/2)*e^{-jO/2}=(e^{-jO}-1)/2, luego
    x[n]=-0.5 delta[n]+0.5 delta[n-1]. Se aserta el modulo DFT en bins.
    """
    sp = compute_spectrum(_sig([-0.5, 0.5]), N=1024)
    for k in (0, 128, 256, 512, 768):
        Om = 2.0 * math.pi * k / 1024.0
        assert sp.magnitudes[k] == pytest.approx(abs(math.sin(Om / 2.0)), abs=1e-9)


def test_es123_mit_f09_q1_estabilidad_feedback():
    """MIT 6.003 Fall 2009 Q1c: G(s)=(s-1)/(s+1) en lazo con ganancia K.
    Oficial: H(s)=K(s-1)/((K+1)s-(K-1)); estable si y solo si -1<K<1.

    Regla 11 (2026-12-19): el motor cierra el lazo (``feedback``) y calcula el
    rango estable (``stable_gain_intervals``: cruces del eje jw y anulacion del
    coeficiente principal); la prueba ya no muestrea K ni escribe H. Q1a
    (y1=(1-2t)e^{-t}u(t)) sigue sin transcribir: no soportada.
    """
    g = TransferFunctionS(num=[1.0, -1.0], den=[1.0, 1.0])
    h = g.feedback(0.5)
    oficial = TransferFunctionS(num=[0.5, -0.5], den=[1.5, 0.5])
    assert list(h.num) == pytest.approx(list(oficial.num))
    assert list(h.den) == pytest.approx(list(oficial.den))
    (lo, hi), = g.stable_gain_intervals(-100.0, 100.0)
    assert lo == pytest.approx(-1.0, abs=1e-9)
    assert hi == pytest.approx(1.0, abs=1e-9)


# --------------------------------------------------------------- Stanford EE261

def test_es124_stanford2006_q1_operador_promedio():
    """Stanford EE261 Fall 2006 Q1: f periodica periodo 1, Ah f(x) =
    (1/2h)int_{x-h}^{x+h} f. Oficial: la serie de Ah f multiplica cada
    coeficiente cn por sinc(2nh). Instancia f=cos(2pi t), h=0.25:
    Ah f = sinc(0.5)cos(2pi x) = (2/pi)cos(2pi x). Convolucion muestreada.
    """
    dt = 0.001
    h = 0.25
    f = _sig([math.cos(2.0 * math.pi * (-1.0 + i * dt)) for i in range(3000)],
             origin=-1.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    kern = _sig([1.0 / (2.0 * h)] * 500, origin=-h, step=dt, kind=SignalKind.ANALOG_MODEL)
    y = f.convolve(kern)
    for t in (0.1, 0.3, 0.77):
        assert _at(y, t) == pytest.approx((2.0 / math.pi) * math.cos(2.0 * math.pi * t), abs=0.01)


def test_es125_stanford2006_q2_energia_muestreo():
    """Stanford EE261 Fall 2006 Q2: g con Fg(s)=0 para |s|>=1/2. Oficial:
    energia int|g|^2 = suma_n |g(n)|^2 (Parseval/Rayleigh). Instancia
    g=sinc(t) (FT rectangular |s|<1/2): energia 1 y muestras delta en n.
    """
    dt = 0.001

    def sinc(t):
        return 1.0 if abs(t) < 1e-12 else math.sin(math.pi * t) / (math.pi * t)

    gs = _sig([sinc(-30.0 + i * dt) for i in range(60001)], origin=-30.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert gs.energy() == pytest.approx(1.0, abs=0.01)
    assert [sinc(float(n)) for n in range(-3, 4)] == pytest.approx([0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0], abs=1e-12)
    assert sum(sinc(float(n)) ** 2 for n in range(-300, 301)) == pytest.approx(1.0)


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
    (A)) es una propiedad simbolica para toda x: una instancia elegida no la
    valida; subpregunta catalogada como no soportada (se quito la onda cuadrada
    que elegia la prueba).
    """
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
    """GATE EC 2026 Q58: x1=cos(2pi n t), x2=2sin(4pi n t) (n=1 aqui).
    Answer key MSQ oficial: (A) ortogonales en [0,1/n]; (C) x2 es armonico
    de x1; (D) no ortogonales en [0,1/(2n)]. (B) oronormal es falsa:
    int_0^1 x1^2 = 0.5 != 1. Productos internos por energias del motor:
    <x1,x2> = (E[x1+x2]-E[x1]-E[x2])/2 = 0 en [0,1] y 4/(3pi) en [0,0.5].
    """
    dt = 1.0 / 8000.0

    def energies(tmax):
        cnt = round(tmax / dt)
        x1 = [math.cos(2.0 * math.pi * i * dt) for i in range(cnt)]
        x2 = [2.0 * math.sin(4.0 * math.pi * i * dt) for i in range(cnt)]
        e1 = _sig(x1, step=dt, kind=SignalKind.ANALOG_MODEL).energy()
        e2 = _sig(x2, step=dt, kind=SignalKind.ANALOG_MODEL).energy()
        es = _sig([a + b for a, b in zip(x1, x2)], step=dt, kind=SignalKind.ANALOG_MODEL).energy()
        return e1, e2, (es - e1 - e2) / 2.0

    e1, _e2, ip = energies(1.0)
    assert ip == pytest.approx(0.0, abs=1e-3)
    assert e1 == pytest.approx(0.5, abs=0.01)
    _, _, ip2 = energies(0.5)
    assert ip2 == pytest.approx(4.0 / (3.0 * math.pi), abs=0.01)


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