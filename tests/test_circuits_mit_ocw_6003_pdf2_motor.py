# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011): deberes ``sol02..sol14`` y examenes ``q1/q2/q3``, ``F09q1/2/3``, ``S10q1/2`` (``_sol.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

Los PDF se descargaron con ``tools/verify_ocw_manifest.py`` (SHA-256 comprobados) y se LEYERON en texto (``pdftotext``) el 2026-11-16.
Las figuras NO se interpretaron: todo apartado cuyo dato esta solo en una grafica o diagrama queda como NO SOPORTADO.
Esperados: cifras/expresiones impresas en las soluciones oficiales (nunca generadas con el motor).
Motor usado: ``signals.transfer_function.TransferFunctionZ`` (DT: polos, respuesta al impulso, filtrado), ``control.tf`` (CT: ``make_tf``, ``feedback``,
``tf_to_zpk``), ``control.response.impulse_response``, ``control.identification.arx_fit`` (identifica la ecuacion en diferencias desde las muestras
impresas), ``dsp.dft`` y ``signals.transfer_function.FourierSeriesAnalyzer``.
Limites: donde el sistema se da como diagrama de bloques, el motor parte de la funcion de sistema que la propia solucion imprime (se indica en cada prueba);
las ecuaciones con condiciones iniciales, las series, las transformadas directas simbolicas y las regiones de convergencia no tienen punto de entrada.
Tolerancias: los valores impresos redondeados se comparan a media unidad de la ultima cifra; los exactos con 1e-9 relativo.
"""
from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.control.identification import arx_fit
from academic_core.domain.circuits.control.response import impulse_response
from academic_core.domain.circuits.control.tf import feedback, make_tf, series, tf_to_zpk
from academic_core.domain.circuits.dsp.dft import dft, idft
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.signals.transfer_function import FourierSeriesAnalyzer, TransferFunctionZ

CATALOGO = {
    # --- deberes ---
    "HW1 (sol01) Q1-Q5": ("EDO/diferencias con cond. iniciales, series, transformaciones", "NO SOPORTADO: el motor no resuelve EDO/diferencias con condiciones iniciales ni series"),
    "HW2 Q1 h[2], h[119]": ("3/4, (3/4)^118; 1/4, 0; 7/16, 2(1/2)^119-(1/4)^119; 3, 120", "motor: TransferFunctionZ.impulse_response"),
    "HW2 Q2 alpha, beta": ("alpha = 1/2, beta = 2", "motor: TransferFunctionZ (polos + respuesta al impulso)"),
    "HW2 Q3 mystery feedback": ("(2+2R)/(3+2R)", "NO SOPORTADO: hay que despejar un bloque F del lazo; sin punto de entrada"),
    "HW2 Q4": ("H(R) = (1+2R+3R^2)/(1-R^3), polos 1, e^{+-j2pi/3}", "motor: TransferFunctionZ (polos e impulso de la H impresa)"),
    "HW2 Q5": ("2 polos: -1 y 3", "motor: arx_fit sobre las 30 muestras impresas"),
    "HW2 Q6": ("polos +-sqrt(2)/2, h[n] = (1/2)^(n/2)", "motor: TransferFunctionZ"),
    "HW2 Q7": ("polos dobles en z = 1", "motor: arx_fit sobre h[n] = n + 1"),
    "HW3 Q4(a)(b)(c)": ("inversas causales: u[n-1]; n-2; 1,-1,0 periodica", "motor: TransferFunctionZ.impulse_response"),
    "HW3 Q1-Q3, Q4(d)": ("numeros complejos, Z directas, bilaterales", "NO SOPORTADO: aritmetica simbolica/ROC bilateral"),
    "HW4 Q2(a)(c)": ("(1+t)e^-t; e^-t cos t (derechas)", "motor: control.response.impulse_response"),
    "HW4 Q1, Q2(b)(d)": ("Laplace directas y ROC no causal", "NO SOPORTADO: transformada directa y soluciones izquierdas/medias"),
    "HW5 Q1 (DT conv)": ("n+1; 2-(1/2)^n; 3(1/2)^n-2(1/3)^n; (n+1)(1/2)^n", "motor: TransferFunctionZ.filter"),
    "HW5 Q2 (CT conv)": ("t; 1-e^-t; e^-t-e^-2t; t e^-t", "motor: impulse_response de producto de TF"),
    "HW5 Q3": ("convoluciones con figuras", "NO SOPORTADO: datos en figuras"),
    "HW6 Q1": ("wm = 1/sqrt2; 1; sqrt2", "motor: make_tf.evaluate + busqueda del maximo"),
    "HW6 Q2": ("fase -90 en w = 2", "motor: make_tf.evaluate + biseccion"),
    "HW6 Q3": ("estable K > 2; polos reales K < 9/4", "motor: feedback + tf_to_zpk"),
    "HW6 Q4": ("estable 2 < K < 3; reales K < 9/4", "motor: feedback + tf_to_zpk (|p|<1)"),
    "HW6 Q5": ("B=2 polos dobles -1, h=(2-t)e^-t; B=100 polos ~ -100, -0,01", "motor: make_tf + tf_to_zpk + impulse_response"),
    "HW7 Q1(a)-(e)": ("sigma=B/2, wd=sqrt(C-B^2/4); r0=sqrt(E), W0=acos(-D/(2 sqrt E))", "motor: tf_to_zpk / TransferFunctionZ.poles"),
    "HW7 Q1(c)": ("polos -10 +- j100: tau 0,1; periodo 0,0628; 1,6 ciclos", "motor: tf_to_zpk"),
    "HW7 Q2": ("emparejar graficas", "NO SOPORTADO: figuras"),
    "HW8 Q1-Q3": ("series de Fourier de pulsos periodicos T=10", "motor: FourierSeriesAnalyzer"),
    "HW9 Q1(a)": ("a_k = (sin(3pi k/5)-sin(pi k/5))/(pi k), a_0 = 2/5", "motor: FourierSeriesAnalyzer"),
    "HW9 Q1(b)-(e), Q2": ("transformadas de Fourier continuas", "NO SOPORTADO: sin transformada de Fourier continua con soporte finito"),
    "HW10 Q1(x1,x4), Q2(a)": ("serie DT N=8 de sin(pi n/4); x[n] con a_k = cos(pi k/4)", "motor: dsp.dft / idft"),
    "HW10 Q1(x2,x3), Q2(b), Q3": ("figuras / sistema e^{s/4}-e^{-s/4}", "NO SOPORTADO: figuras o retardo continuo"),
    "HW11": ("polo 0,985 y cero 0,985 deshacen el difuminado", "motor: TransferFunctionZ.filter en cascada"),
    "HW12, HW13": ("Fourier DT, muestreo con figuras", "NO SOPORTADO: figuras y espectros dibujados"),
    "HW14 Q2": ("polos -1/2, -1; h = 2e^-t - e^{-t/2}", "motor: make_tf + tf_to_zpk + impulse_response (H impresa)"),
    "HW14 Q1, Q3": ("onda viajera, Bode con rectas", "NO SOPORTADO: figuras"),
    # --- examenes ---
    "q1 fall11 Q1-Q4": ("coeficientes, polos/ceros de grafica, Laplace directa", "NO SOPORTADO: dato en grafica o Laplace directa"),
    "q2 fall11 Q2": ("y'' + 7y' + 8y = x' + x", "motor: feedback"),
    "q2 fall11 Q1, Q3-Q5": ("EDO desde h=e^-|t|, convoluciones, Z", "NO SOPORTADO: bilateral o figuras"),
    "q3 fall11 Q1": ("(1-2t)e^-2t u(t) <-> s/(s+2)^2", "motor: impulse_response"),
    "q3 fall11 Q2-Q5": ("figuras de polo-cero y Bode", "NO SOPORTADO: figuras"),
    "F09q1 Q1(a)(b)": ("y[119] = 0; A = 3/2-j2, B = 3/2+j2", "motor: TransferFunctionZ.filter y residuez"),
    "F09q1 Q2": ("alpha = 1/2, beta = 2", "motor: TransferFunctionZ (como HW2 Q2)"),
    "F09q1 Q3-Q5": ("escalado en el tiempo, graficas", "NO SOPORTADO: afirmaciones generales o figuras"),
    "F09q2 Q4(f4*g4)": ("3/10, 3/5, 6/5, 2/5, 2/15", "motor: TransferFunctionZ.filter"),
    "F09q2 resto": ("figuras, existencia de Laplace, Z con partes par/impar", "NO SOPORTADO"),
    "F09q3 Q2": ("H = (2-s)/(2+s)", "motor: make_tf + tf_to_zpk"),
    "F09q3 Q1, Q3-Q5": ("retardo continuo, figuras", "NO SOPORTADO"),
    "F09 final P1(a)": ("y1 = e^-t - 2 t e^-t para (s+1)Y = (s-1)X, x = e^-t u(t)", "motor: make_tf + impulse_response"),
    "S10q1 Q1": ("y''' + 4y' = x; y = (1-cos 2t)/4", "motor: make_tf + impulse_response (H impresa)"),
    "S10q1 Q2": ("polos +-sqrt(2)/2", "motor: TransferFunctionZ"),
    "S10q1 Q3-Q4": ("Laplace directa, figuras", "NO SOPORTADO"),
    "S10q2 Q2(a)(b)": ("K(s+1)/(s^2+Ks+K); K ~ 1/4", "motor: feedback + tf_to_zpk"),
    "S10q2 Q3": ("K1 = 10/3, K2 = 30", "motor: feedback + series + evaluate"),
    "S10q2 Q1, Q4": ("figuras, serie de Fourier con impulsos", "NO SOPORTADO"),
    "sol11 (imagenes)": ("identificar edificios", "NO SOPORTADO: imagenes"),
}


def _h(b, a):
    return TransferFunctionZ([float(x) for x in b], [float(x) for x in a])


def _dc(x):
    return DecimalComplex(D(0), D(x)) if not isinstance(x, DecimalComplex) else x


def _jw(h, w):
    v = h.evaluate(DecimalComplex(D(0), D(repr(w))))
    return complex(float(v.re), float(v.im))


def _polos_ct(h):
    return sorted(((float(p.re), float(p.im)) for p in tf_to_zpk(h).poles))


# ------------------------------------------------------------------ HW2 ----
def test_hw2_q1_h2_y_h119():
    h1 = _h([0, 1], [1, -0.75]).impulse_response(120)
    assert h1[2] == pytest.approx(0.75, rel=1e-12) and h1[119] == pytest.approx(0.75 ** 118, rel=1e-9)   # oficial: 3/4, (3/4)^118
    h2 = _h([1, 0, 0, 0, -1 / 16], [1, -0.5]).impulse_response(120)
    assert h2[2] == pytest.approx(0.25, rel=1e-12) and abs(h2[119]) < 1e-12                           # oficial: 1/4, 0
    h3 = _h([1], [1, -0.75, 0.125]).impulse_response(120)
    assert h3[2] == pytest.approx(7 / 16, rel=1e-12)                                                   # oficial: 7/16
    assert h3[119] == pytest.approx(2 * 0.5 ** 119 - 0.25 ** 119, rel=1e-9)                            # oficial: 2(1/2)^119-(1/4)^119
    h4 = _h([1], [1, -2, 1]).impulse_response(120)
    assert h4[2] == pytest.approx(3.0) and h4[119] == pytest.approx(120.0)                             # oficial: 3, 120


SEC_Q2 = [0, 1, 3 / 2, 7 / 4, 15 / 8, 31 / 16]


def _lazo_hw2(alpha, beta):
    # funcion de sistema que imprime la solucion: alpha*beta*R / (1 - 3R/2 + alpha*R^2)
    return _h([0, alpha * beta], [1, -1.5, alpha])


def test_hw2_q2_alpha_beta():
    # alpha: polos de la secuencia 2*1^n - 2*(1/2)^n -> un polo en z = 1 (biseccion con las raices del motor)
    lo, hi = 0.01, 0.56
    for _ in range(100):
        m = (lo + hi) / 2
        pol = _lazo_hw2(m, 1).poles()
        # raiz mayor de z^2 - 1,5 z + alpha: decrece con alpha
        pmax = max(p.real for p in pol)
        lo, hi = (m, hi) if pmax > 1.0 else (lo, m)
    alpha = (lo + hi) / 2
    assert alpha == pytest.approx(0.5, abs=1e-6)                                                       # oficial: alpha = 1/2
    y1 = _lazo_hw2(0.5, 1).impulse_response(3)[1]
    beta = 1.0 / y1                                                                                    # y[1] = 1 = beta * y1_unitario
    assert beta == pytest.approx(2.0, abs=1e-9)                                                        # oficial: beta = 2
    y = _lazo_hw2(alpha, beta).impulse_response(6)
    assert y == pytest.approx(SEC_Q2, abs=1e-6)                                                        # oficial: 0, 1, 3/2, 7/4, 15/8, 31/16


def test_hw2_q4_polos_e_impulso():
    hq = _h([1, 2, 3], [1, 0, 0, -1])                                                                  # H(R) = (1+2R+3R^2)/(1-R^3) (impresa)
    assert hq.impulse_response(9) == pytest.approx([1, 2, 3] * 3, abs=1e-12)                           # oficial: 1,2,3,1,2,3,...
    pol = sorted(hq.poles(), key=lambda z: (round(z.real, 6), round(z.imag, 6)))
    esperados = sorted([complex(1, 0), complex(math.cos(2 * math.pi / 3), math.sin(2 * math.pi / 3)),
                        complex(math.cos(2 * math.pi / 3), -math.sin(2 * math.pi / 3))], key=lambda z: (round(z.real, 6), round(z.imag, 6)))
    assert pol == pytest.approx(esperados, abs=1e-6)                                                   # oficial: 1, e^{+-j2pi/3}


TABLA_Q5 = [1, 2, 7, 20, 61, 182, 547, 1640, 4921, 14762, 44287, 132860, 398581, 1195742, 3587227, 10761680, 32285041,
            96855122, 290565367, 871696100, 2615088301, 7845264902, 23535794707, 70607384120, 211822152361,
            635466457082, 1906399371247, 5719198113740, 17157594341221, 51472783023662]


def test_hw2_q5_polos_desde_la_tabla():
    # entrada nula salvo un 1 en n=1 solo para que el regresor u[k-1] sea identificable (b1 = 0 resulta de los datos)
    u = [0, 1] + [0] * (len(TABLA_Q5) - 2)
    fit = arx_fit(u, TABLA_Q5, na=2, nb=1)
    assert [float(v) for v in fit.a] == pytest.approx([2.0, 3.0], abs=1e-9)                            # y[n] = 2y[n-1] + 3y[n-2]
    pol = sorted(p.real for p in _h([1], [1, -float(fit.a[0]), -float(fit.a[1])]).poles())
    assert pol == pytest.approx([-1.0, 3.0], abs=1e-9)                                                 # oficial: -1 y 3


def test_hw2_q6_polos_y_respuesta():
    h = _h([1], [1, 0, -0.5])                                                                          # H = 1/(1 - R^2/2)
    pol = sorted(p.real for p in h.poles())
    assert pol == pytest.approx([-math.sqrt(2) / 2, math.sqrt(2) / 2], abs=1e-9)                       # oficial: +-sqrt(2)/2
    r = h.impulse_response(11)
    assert r[::2] == pytest.approx([0.5 ** k for k in range(6)], abs=1e-12)                            # oficial: (1/2)^(n/2) en n par
    assert all(abs(x) < 1e-12 for x in r[1::2])


def test_hw2_q7_polos_dobles():
    u = [0, 1] + [0] * 8
    fit = arx_fit(u, [n + 1 for n in range(10)], na=2, nb=1)                                           # h[n] = n + 1
    assert [float(v) for v in fit.a] == pytest.approx([2.0, -1.0], abs=1e-9)                           # oficial: y[n] = 2y[n-1] - y[n-2] + x[n]
    pol = _h([1], [1, -2, 1]).poles()
    assert pol == pytest.approx([1.0, 1.0], abs=1e-6)                                                  # oficial: dos polos en z = 1


# ------------------------------------------------------------------ HW3 ----
def test_hw3_q4_inversas_causales():
    assert _h([0, 1], [1, -1]).impulse_response(5) == pytest.approx([0, 1, 1, 1, 1], abs=1e-12)        # 4(a) derecha: u[n-1]
    assert _h([0, 0, 0, 1], [1, -2, 1]).impulse_response(8) == pytest.approx([0, 0, 0, 1, 2, 3, 4, 5], abs=1e-12)   # 4(b): n-2, n>1
    x = _h([0, 0, 1], [1, 1, 1]).impulse_response(9)                                                   # 4(c) derecha: 1,-1,0 desde n=2
    assert x == pytest.approx([0, 0, 1, -1, 0, 1, -1, 0, 1], abs=1e-9)


# ------------------------------------------------------------------ HW4 ----
@pytest.mark.parametrize("num,den,f", [
    ([F(1), F(2)], [F(1), F(2), F(1)], lambda t: (1 + t) * math.exp(-t)),                              # 2(a): (s+2)/(s+1)^2 -> (1+t)e^-t
    ([F(1), F(1)], [F(1), F(2), F(2)], lambda t: math.exp(-t) * math.cos(t)),                          # 2(c): (s+1)/(s^2+2s+2) -> e^-t cos t
])
def test_hw4_q2_inversas_derechas(num, den, f):
    ts = (D(0), D("0.5"), D(1), D(2), D(3))
    r = impulse_response(make_tf(num, den), ts)
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx(f(float(t)), abs=1e-9)


# ------------------------------------------------------------------ HW5 ----
def test_hw5_q1_convolucion_dt():
    n = 12

    def conv(f, g):
        # (f*g)[k] con la señal f como entrada de un FIR de taps g (ambas causales)
        return TransferFunctionZ(g, (1.0,)).filter(f)
    u = [1.0] * n
    a = lambda r: [r ** k for k in range(n)]
    assert conv(u, u) == pytest.approx([k + 1 for k in range(n)], abs=1e-9)                            # oficial: n+1
    assert conv(u, a(0.5)) == pytest.approx([2 - 0.5 ** k for k in range(n)], abs=1e-9)                # oficial: 2-(1/2)^n
    assert conv(a(0.5), a(1 / 3)) == pytest.approx([3 * 0.5 ** k - 2 * (1 / 3) ** k for k in range(n)], abs=1e-9)
    assert conv(a(0.5), a(0.5)) == pytest.approx([(k + 1) * 0.5 ** k for k in range(n)], abs=1e-9)


@pytest.mark.parametrize("den,f", [
    ([F(1), F(0), F(0)], lambda t: t),                                                                  # u*u: 1/s^2
    ([F(1), F(1), F(0)], lambda t: 1 - math.exp(-t)),                                                   # u * e^-t u: 1/(s(s+1))
    ([F(1), F(3), F(2)], lambda t: math.exp(-t) - math.exp(-2 * t)),                                    # e^-t * e^-2t: 1/((s+1)(s+2))
    ([F(1), F(2), F(1)], lambda t: t * math.exp(-t)),                                                   # e^-t * e^-t: 1/(s+1)^2
])
def test_hw5_q2_convolucion_ct(den, f):
    ts = (D("0.5"), D(1), D(2), D(3))
    r = impulse_response(make_tf([F(1)], den), ts)                                                      # producto de transformadas de las dos señales
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx(f(float(t)), abs=1e-9)


# ------------------------------------------------------------------ HW6 ----
def _maximo_ganancia(num, den):
    h = make_tf(num, den)
    lo, hi = 0.01, 10.0
    for _ in range(300):                                           # busqueda por seccion aurea de |H(jw)|
        m1, m2 = lo + (hi - lo) * 0.381966, hi - (hi - lo) * 0.381966
        if abs(_jw(h, m1)) < abs(_jw(h, m2)):
            lo = m1
        else:
            hi = m2
    return (lo + hi) / 2


@pytest.mark.parametrize("num,esperado", [
    ([F(1)], 1 / math.sqrt(2)),                                                                          # (a) 1/(1+s+s^2): 1/sqrt2
    ([F(1), F(0)], 1.0),                                                                                 # (b) s/(1+s+s^2): 1
    ([F(1), F(0), F(0)], math.sqrt(2)),                                                                  # (c) s^2/(1+s+s^2): sqrt2
])
def test_hw6_q1_frecuencia_de_maxima_ganancia(num, esperado):
    assert _maximo_ganancia(num, [F(1), F(1), F(1)]) == pytest.approx(esperado, abs=1e-5)


def test_hw6_q2_fase_menos_90():
    h = make_tf([F(1)], [F(1), F(5), F(4)])                                                              # polos -1 y -4
    lo, hi = 0.01, 100.0
    for _ in range(200):
        m = (lo + hi) / 2
        ph = math.degrees(math.atan2(_jw(h, m).imag, _jw(h, m).real))
        lo, hi = (m, hi) if ph > -90 else (lo, m)
    assert (lo + hi) / 2 == pytest.approx(2.0, abs=1e-6)                                                 # oficial: w = 2


def _estable_ct(k):
    p = tf_to_zpk(feedback(make_tf([F(k).limit_denominator(10 ** 6)], [F(1), F(1), F(-2)])))
    return max(float(x.re) for x in p.poles) < 0


def _reales(k, discreto=False):
    p = tf_to_zpk(feedback(make_tf([F(k).limit_denominator(10 ** 6)], [F(1), F(1), F(-2)])))
    return all(abs(float(x.im)) < 1e-9 for x in p.poles)


def _biseccion(f, lo, hi):
    flo = f(lo)
    for _ in range(100):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) == flo else (lo, m)
    return (lo + hi) / 2


def test_hw6_q3_estabilidad_ct():
    assert _biseccion(_estable_ct, 0.5, 10.0) == pytest.approx(2.0, abs=1e-6)                          # oficial: estable para K > 2
    assert _biseccion(_reales, 0.5, 10.0) == pytest.approx(9 / 4, abs=1e-6)                             # oficial: reales para K < 9/4


def _estable_dt(k):
    p = tf_to_zpk(feedback(make_tf([F(k).limit_denominator(10 ** 6)], [F(1), F(1), F(-2)])))           # mismo polinomio, ahora en z
    return max(math.hypot(float(x.re), float(x.im)) for x in p.poles) < 1 - 1e-9


def test_hw6_q4_estabilidad_dt():
    est = [k / 20 for k in range(1, 100) if _estable_dt(k / 20)]
    assert min(est) > 2.0 - 1e-9 and max(est) < 3.0 + 1e-9                                               # oficial: 2 < K < 3
    assert _biseccion(_estable_dt, 2.5, 4.0) == pytest.approx(3.0, abs=1e-6)                             # cota superior
    assert _biseccion(_estable_dt, 1.0, 2.5) == pytest.approx(2.0, abs=1e-6)                             # cota inferior
    assert _biseccion(_reales, 0.5, 10.0) == pytest.approx(9 / 4, abs=1e-6)                              # oficial: reales K < 9/4


def test_hw6_q5_suspension():
    def h(b):
        return make_tf([F(b), F(1)], [F(1), F(b), F(1)])
    lo, hi = 0.01, 5.0
    for _ in range(100):                                          # B minimo con polos reales
        m = (lo + hi) / 2
        reales = all(abs(float(x.im)) < 1e-9 for x in tf_to_zpk(h(F(m).limit_denominator(10 ** 9))).poles)
        lo, hi = (lo, m) if reales else (m, hi)
    assert (lo + hi) / 2 == pytest.approx(2.0, abs=1e-6)                                                 # oficial: B = 2
    ts = (D("0.5"), D(1), D(3))
    r = impulse_response(h(2), ts)
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx((2 - float(t)) * math.exp(-float(t)), abs=1e-9)                # oficial: (2-t) e^-t
    r0 = impulse_response(make_tf([F(1)], [F(1), F(0), F(1)]), (D(1), D(2)))                           # B = 0
    assert [float(v) for v in r0.values] == pytest.approx([math.sin(1), math.sin(2)], abs=1e-9)         # oficial: sin(t)
    pol = sorted(re for re, im in _polos_ct(h(100)))
    assert pol[0] == pytest.approx(-100, abs=0.02) and pol[1] == pytest.approx(-0.01, abs=1e-3)         # oficial: ~ -100 y -0,01


# ------------------------------------------------------------------ HW7 ----
def test_hw7_q1_segundo_orden_ct():
    for b, c in [(4, 13), (2, 5), (6, 25)]:
        pol = _polos_ct(make_tf([F(1)], [F(1), F(b), F(c)]))
        sigma, wd = b / 2, math.sqrt(c - b * b / 4)                                                     # oficial: sigma = B/2, wd = sqrt(C-B^2/4)
        assert pol[0][0] == pytest.approx(-sigma, abs=1e-9) and abs(pol[0][1]) == pytest.approx(wd, abs=1e-9)
    # (c) polos -10 +- j100: s^2 + 20 s + 10100
    (re, im), _ = _polos_ct(make_tf([F(1)], [F(1), F(20), F(10100)]))
    assert 1 / -re == pytest.approx(0.1, abs=1e-9)                                                      # oficial: 0,1 s
    assert 2 * math.pi / abs(im) == pytest.approx(0.0628, abs=5e-5)                                     # oficial: 0,0628 s
    assert (1 / -re) / (2 * math.pi / abs(im)) == pytest.approx(1.6, abs=0.03)                          # oficial: ~1,6 ciclos


def test_hw7_q1_segundo_orden_dt():
    for d, e in [(-1.0, 0.5), (-0.5, 0.25), (0.3, 0.6)]:
        pol = _h([1], [1, d, e]).poles()
        r0, w0 = math.sqrt(e), math.acos(-d / (2 * math.sqrt(e)))                                      # oficial: r0 = sqrt(E), W0 = acos(-D/(2 sqrt E))
        assert abs(pol[0]) == pytest.approx(r0, abs=1e-9) and abs(math.atan2(pol[-1].imag, pol[-1].real)) == pytest.approx(w0, abs=1e-6)


# ------------------------------------------------------------------ HW8-9 --
def _ck(fn, T, k_max, quad=40000):
    rep = FourierSeriesAnalyzer(T).analyze_function(fn, max_harmonic_K=k_max, quad_points=quad)
    return {k: c for k, c in rep.c_k}


def test_hw8_q1_q3_series_de_fourier():
    pulso = lambda a, b, h=1.0: (lambda t: h if a <= t % 10 < b else 0.0)
    c1 = _ck(pulso(0, 1), 10, 4)                                                                         # x1: 1 en (0,1), T = 10
    assert c1[0].real == pytest.approx(0.1, abs=1e-3)                                                    # oficial: a0 = 1/10
    for k in (1, 2, 3):
        assert abs(c1[k] - (1 / (math.pi * k)) * complex(math.cos(math.pi * k / 10), -math.sin(math.pi * k / 10)) * math.sin(math.pi * k / 10)) < 2e-3
    c2 = _ck(pulso(0, 2), 10, 4)                                                                         # x2: 1 en (0,2)
    assert c2[0].real == pytest.approx(0.2, abs=1e-3)                                                    # oficial: b0 = 1/5
    for k in (1, 2):
        assert abs(c2[k] - (1 / (math.pi * k)) * complex(math.cos(math.pi * k / 5), -math.sin(math.pi * k / 5)) * math.sin(math.pi * k / 5)) < 2e-3
    x3 = lambda t: 1.0 if 0 <= t % 10 < 1 else (-1.0 if 2 <= t % 10 < 3 else 0.0)                       # x3 = x1(t) - x1(t-2)
    c3 = _ck(x3, 10, 4)
    assert abs(c3[0]) < 1e-3                                                                             # oficial: c0 = 0
    for k in (1, 2, 3):
        esp = (2j / (math.pi * k)) * complex(math.cos(3 * math.pi * k / 10), -math.sin(3 * math.pi * k / 10)) * math.sin(math.pi * k / 5) * math.sin(math.pi * k / 10)
        assert abs(c3[k] - esp) < 2e-3


def test_hw9_q1a_serie_de_fourier():
    x = lambda t: 1.0 if (-3 <= ((t + 5) % 10) - 5 < -1) or (1 <= ((t + 5) % 10) - 5 < 3) else 0.0
    c = _ck(x, 10, 4)
    assert c[0].real == pytest.approx(0.4, abs=1e-3)                                                     # oficial: a0 = 2/5
    for k in (1, 2, 3):
        assert c[k].real == pytest.approx((math.sin(3 * math.pi * k / 5) - math.sin(math.pi * k / 5)) / (math.pi * k), abs=2e-3)


# ------------------------------------------------------------------ HW10 ---
def test_hw10_serie_dt():
    n = 8
    x1 = [D(repr(math.sin(math.pi * k / 4))) for k in range(n)]
    a = [complex(float(v.re), float(v.im)) / n for v in dft(x1)]                                         # a_k = (1/N) sum x[n] e^{-j 2pi kn/N}
    assert a[1] == pytest.approx(1 / 2j, abs=1e-9) and a[7] == pytest.approx(-1 / 2j, abs=1e-9)         # oficial: a1 = 1/(j2), a-1 = -1/(j2)
    assert all(abs(a[k]) < 1e-9 for k in (0, 2, 3, 4, 5, 6))                                              # oficial: 0 para |k| = 0,2,3,4
    x4 = [D(repr(math.sin(math.pi * (k - 1) / 4))) for k in range(n)]                                             # x4[n] = x1[n-1]
    d = [complex(float(v.re), float(v.im)) / n for v in dft(x4)]
    assert d[1] == pytest.approx(0.5j * -1 * complex(math.cos(math.pi / 4), -math.sin(math.pi / 4)), abs=1e-9)   # oficial: d1 = e^{-j pi/4} / (j2)
    ak = [D(repr(math.cos(math.pi * k / 4))) for k in range(n)]
    x = [float(v.re) * n for v in idft(ak)]                                                              # x[n] = sum a_k e^{j 2pi kn/N}, escala N
    assert x == pytest.approx([0, 4, 0, 0, 0, 0, 0, 4], abs=1e-9)                                        # oficial: 4 d[n-1] + 4 d[n+1]


# ------------------------------------------------------------------ HW11 ---
def test_hw11_difuminado_con_polo_0985():
    p = 0.985
    senal = [math.sin(0.3 * k) + (1.0 if k % 17 == 0 else 0.0) for k in range(200)]
    borroso = TransferFunctionZ([1 - p], [1, -p]).filter(senal)                                         # H_blur = (1-p)/(1-pR)
    recup = TransferFunctionZ([1 / (1 - p), -p / (1 - p)], [1.0]).filter(borroso)                       # H_deblur = (1-pR)/(1-p)
    assert recup == pytest.approx(senal, abs=1e-6)                                                       # oficial: el cero 0,985 deshace el polo


# ------------------------------------------------------------------ HW14 ---
def test_hw14_q2_sistema_con_integradores():
    h = make_tf([F(1), F(0)], [F(1), F(3, 2), F(1, 2)])                                                  # H = s/(s^2 + 3s/2 + 1/2)  (impresa, A = 1/s)
    assert sorted(re for re, im in _polos_ct(h)) == pytest.approx([-1.0, -0.5], abs=1e-9)                # oficial: -1/2 y -1
    ts = (D(0), D(1), D(2), D(4))
    r = impulse_response(h, ts)
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx(2 * math.exp(-float(t)) - math.exp(-float(t) / 2), abs=1e-9)   # oficial: 2e^-t - e^{-t/2}


# ------------------------------------------------------------ examenes -----
def test_q2_fall11_lazo_cerrado_con_ganancia_2():
    g = make_tf([F(2), F(2)], [F(1), F(5), F(6)])                                                        # 2*G con G = (s+1)/(s^2+5s+6); feedback(2G) = 2G/(1+2G)
    h = feedback(g)
    assert [float(c) for c in h.num.coeffs] == pytest.approx([2, 2]) and [float(c) for c in h.den.coeffs] == pytest.approx([1, 7, 8])   # oficial: (s+1)/(s^2+7s+8) tras dividir por 2


def test_q3_fall11_transformada_de_1_menos_2t():
    ts = (D(0), D("0.5"), D(1), D(2))
    r = impulse_response(make_tf([F(1), F(0)], [F(1), F(4), F(4)]), ts)                                  # oficial: X(s) = s/(s+2)^2
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx((1 - 2 * float(t)) * math.exp(-2 * float(t)), abs=1e-9)        # x(t) = (1-2t) e^{-2t}


def test_f09_final_p1a_respuesta_a_e_menos_t():
    ts = (D(0), D("0.5"), D(1), D(2))
    r = impulse_response(make_tf([F(1), F(-1)], [F(1), F(2), F(1)]), ts)                                 # (s-1)/(s+1) * 1/(s+1)
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx((1 - 2 * float(t)) * math.exp(-float(t)), abs=1e-9)           # oficial: y1 = e^-t - 2 t e^-t


def test_f09q1_q1_y119_y_residuos():
    for al, be in [(3.0, 4.0), (1.0, -2.0), (0.7, 5.5)]:
        y = TransferFunctionZ([al, be], [1, 0, 1]).filter([1.0] * 120)                                   # y[n] = al x[n] + be x[n-1] - y[n-2], x = u[n]
        assert abs(y[119]) < 1e-9                                                                        # oficial: y[119] = 0
    r = TransferFunctionZ([3.0, 4.0], [1, 0, 1]).residues()                                              # al = 3, be = 4
    por_polo = {round(p.imag): c for p, c in zip(r.poles, r.residues)}
    assert por_polo[1] == pytest.approx(complex(1.5, -2.0), abs=1e-9)                                    # oficial: A = 3/2 - j2 (polo j)
    assert por_polo[-1] == pytest.approx(complex(1.5, 2.0), abs=1e-9)                                    # oficial: B = 3/2 + j2 (polo -j)


def test_f09q1_q2_alpha_beta():
    y = _lazo_hw2(0.5, 2.0).impulse_response(6)
    assert y == pytest.approx(SEC_Q2, abs=1e-6)                                                          # oficial: alpha = 1/2, beta = 2 reproducen 0,1,3/2,7/4,...
    assert max(p.real for p in _lazo_hw2(0.5, 2.0).poles()) == pytest.approx(1.0, abs=1e-6)


def test_f09q2_q4_convolucion_f4_g4():
    n = 60                                                                                               # f4[n] = 2^n u[-n] truncada en n >= -60 (error < 2^-60)
    f = [2.0 ** (m - n) for m in range(n + 1)]                                                           # f'[m] = f[m-n]
    g = [(1 / 3) ** k for k in range(n + 6)]
    y = TransferFunctionZ(f, [1.0]).filter(g)                                                            # (f*g)[k] = y[k + n]
    esperados = {-2: 3 / 10, -1: 3 / 5, 0: 6 / 5, 1: 2 / 5, 2: 2 / 15}                                  # oficial
    for k, v in esperados.items():
        assert y[k + n] == pytest.approx(v, abs=1e-9)


def test_f09q3_q2_sistema_de_diseno():
    h = make_tf([F(-1), F(2)], [F(1), F(2)])                                                             # H = (2-s)/(2+s) (impresa): se comprueban las tres especificaciones
    z = tf_to_zpk(h)
    assert [float(p.re) for p in z.poles] == pytest.approx([-2.0]) and [float(c.re) for c in z.zeros] == pytest.approx([2.0])   # polo en -2 (De^{-2t}) y cero en 2 (fase de -pi a 0)
    assert float(z.gain) == pytest.approx(-1.0)                                                          # C = lim_{s->inf} H = -1 (oficial: C = -1)
    h0 = h.evaluate(DecimalComplex(D(0), D(0)))
    assert float(h0.re) == pytest.approx(1.0) and abs(float(h0.im)) < 1e-12                              # ganancia en continua 1 (x = 1 -> y = 1)
    assert abs(_jw(h, 7.3)) == pytest.approx(1.0, abs=1e-12)                                             # pasa-todo: |H(jw)| = 1


def test_s10q1_q1_bloques_con_integradores():
    h = make_tf([F(1)], [F(1), F(0), F(4), F(0)])                                                        # H = 1/(s(s^2+4)) (derivada impresa del diagrama)
    ts = (D(0), D(1), D(2), D(5))
    r = impulse_response(h, ts)
    for t, v in zip(ts, r.values):
        assert float(v) == pytest.approx((1 - math.cos(2 * float(t))) / 4, abs=1e-9)                    # oficial: y = (1 - cos 2t)/4
    assert [float(c) for c in h.den.coeffs] == [1, 0, 4, 0]                                              # y''' + 4y' = x


def test_s10q1_q2_polos_dt():
    pol = sorted(p.real for p in _h([1], [1, 0, -0.5]).poles())
    assert pol == pytest.approx([-math.sqrt(2) / 2, math.sqrt(2) / 2], abs=1e-9)                         # oficial: +-sqrt(2)/2


def test_s10q2_q2_lazo_con_integradores():
    k = F(1, 4)
    g = make_tf([k, k], [F(1), F(0), F(0)])                                                              # camino directo K(1/s + 1/s^2) = K(s+1)/s^2 (impreso)
    h = feedback(g)
    assert [float(c) for c in h.num.coeffs] == pytest.approx([0.25, 0.25]) and [float(c) for c in h.den.coeffs] == pytest.approx([1, 0.25, 0.25])   # oficial: K(s+1)/(s^2+Ks+K)
    (re, im), _ = _polos_ct(h)
    assert re == pytest.approx(-1 / 8, abs=1e-9) and abs(im) == pytest.approx(0.5, rel=0.05)             # oficial: ~ -1/8 +- j/2 (de la grafica, K ~ 1/4)


def test_s10q2_q3_k1_k2():
    def modulo(k1, k2, w):
        interno = feedback(make_tf([F(k2)], [F(1), F(-30)]))                                              # K2/(s-30) con realimentacion unitaria
        fwd = series(interno, make_tf([F(1)], [F(1), F(3)]))
        h = feedback(make_tf([F(k1) * F(str(c)) for c in fwd.num.coeffs], [F(str(c)) for c in fwd.den.coeffs]))   # K1 en el camino directo
        return abs(_jw(h, w))
    k1, k2 = F(10, 3), F(30)
    assert modulo(k1, k2, 1e-6) == pytest.approx(1.0, abs=1e-6)                                           # oficial: |H(j0)| = 1
    assert modulo(k1, k2, 100.0) == pytest.approx(1e-2, rel=0.02)                                         # oficial: |H(j100)| = 10^-2
    # y son los unicos: otros valores no cumplen a la vez las dos condiciones
    assert abs(modulo(F(3), F(30), 1e-6) - 1.0) > 1e-3 or abs(modulo(F(3), F(30), 100.0) - 1e-2) > 1e-4


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(ok) + len(ns) == len(CATALOGO)
    assert (len(ok), len(ns)) == (33, 19)
