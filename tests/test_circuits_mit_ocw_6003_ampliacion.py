# SPDX-License-Identifier: MIT
"""MIT OCW 6.003 Signals and Systems (otono 2011): ampliacion con HW1, HW3 y HW6 (soluciones oficiales).

Fuente: https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/ (CC BY-NC-SA 4.0); PDF no versionados, huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (``*_sol01.pdf``, ``*_sol03.pdf``, ``*_sol06.pdf``).

Alcance y limites (AGENTS.md): estos ficheros son de senales y sistemas, no de circuitos. Se prueban solo los problemas cuyo
enunciado y respuesta impresa son legibles en el texto del PDF, con SymPy/NumPy como oraculo independiente y, donde existe,
el motor (``control.tf``: lazo cerrado y polos; ``dsp.ztrans``: lazo cerrado discreto).
- HW1: P1 (EDO), P2 (ecuacion en diferencias), P3 (series geometricas), P4(c) (transformacion de tiempo), P6 (dos depositos
  = dos sistemas de primer orden en cascada, analogo RC). P4(a)(b) y P5 dependen de figuras/razonamiento: no probados.
- HW3: P1 (numeros complejos), P2 (funcional del sistema), P3(a)(b) (transformada Z).  P3(c)(d) y P4 (inversas con ROC
  lateral) no probados: las respuestas dependen de la region de convergencia y de tablas con figuras.
- HW5: P1 (convoluciones DT) y P2 (convolucion CT). HW8: P1 (series de Fourier de pulsos periodicos; integracion numerica como oraculo).
  HW11: P1 (desenfoque con un polo en 0,985 y su inverso: solo la identidad de filtros, las imagenes no se reconstruyen).
  HW12: P2 (inversa de Fourier DT). El resto de HW10, HW12-HW14 depende de figuras: no probado.
- HW6: P2 (fase), P3 (estabilidad CT con el motor), P4 (estabilidad DT con el motor), P5 (suspension: polos reales si B >= 2).
  P1 (maxima ganancia) y P6 (tonos DTMF, graficos) no probados.
- Revisados y NO probados en esta entrega: HW2, HW5, HW8-HW14 y los quizzes/finales (ver el manifiesto).
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D
from fractions import Fraction as F

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.control.tf import feedback, make_tf, tf_to_zpk
from academic_core.domain.circuits.dsp.ztrans import feedback_z, make_hz

INVENTARIO = {
    "HW1 P1,P2,P3,P4(c),P6": "probado", "HW1 P4(a)(b),P5": "no probado (figuras / razonamiento)",
    "HW3 P1,P2,P3(a)(b)": "probado", "HW3 P3(c)(d),P4": "no probado (ROC lateral con figuras)",
    "HW6 P2,P3,P4,P5": "probado", "HW6 P1,P6": "no probado", "HW5 P1,P2": "probado", "HW8 P1(a)-(d)": "probado",
    "HW11 P1": "parcial: identidad blur/deblur", "HW12 P2": "probado",
}

t, n, s, z = sp.symbols("t n s z")


# ------------------------------- HW1 ------------------------------------------------------------------------------
def test_hw1_p1_edo_con_condiciones_iniciales():
    """y + 3y' + 2y'' = 1, y(0) = 1, y'(0) = 2 -> y = -4 e^{-t} + 4 e^{-t/2} + 1 (impreso)."""
    y = sp.Function("y")
    sol = sp.dsolve(sp.Eq(y(t) + 3 * y(t).diff(t) + 2 * y(t).diff(t, 2), 1), y(t), ics={y(0): 1, y(t).diff(t).subs(t, 0): 2})
    assert sp.simplify(sol.rhs - (-4 * sp.exp(-t) + 4 * sp.exp(-t / 2) + 1)) == 0


def test_hw1_p2_ecuacion_en_diferencias():
    """8y[n] - 6y[n-1] + y[n-2] = 1, y[0] = 1, y[-1] = 2 -> y[n] = (1/6)(1/4)^n + (1/2)(1/2)^n + 1/3 (impreso), por recurrencia exacta."""
    y = {-1: F(2), 0: F(1)}
    # y[n-2] = 8 y[n] - 6 y[n-1] - 1 hacia atras da y[-2] y y[1]: y[1] = (1 + 6 y[0] - y[-1])/8
    for k in range(1, 12):
        y[k] = (1 + 6 * y[k - 1] - y[k - 2]) / 8
    for k in range(-1, 12):
        assert y[k] == F(1, 6) * F(1, 4) ** k + F(1, 2) * F(1, 2) ** k + F(1, 3), k


def test_hw1_p3_series_geometricas():
    """1/(1-a) = sum a^n, sum_{n<N} a^n = (1-a^N)/(1-a) (limite N en a = 1), 1/(1-a)^2 = sum (n+1) a^n."""
    a = sp.symbols("a")
    assert sp.series(1 / (1 - a), a, 0, 6).removeO() == sum(a ** k for k in range(6))
    assert sp.series(1 / (1 - a) ** 2, a, 0, 6).removeO() == sum((k + 1) * a ** k for k in range(6))
    for N in range(0, 7):
        assert sp.simplify(sum(a ** k for k in range(N)) - (1 - a ** N) / (1 - a)) == 0
        assert sp.limit((1 - a ** N) / (1 - a), a, 1) == N
    # contraejemplo del dominio: con |a| >= 1 la serie infinita NO converge (la suma finita si)
    assert abs(sum(1.5 ** k for k in range(200))) > 1e30


def test_hw1_p4c_valores_de_t_con_y3_igual_a_1():
    """x(t) = 1 para 0 <= t < 2; y3(t) = x(2t + 3) = 1 si 0 <= 2t + 3 < 2, es decir -3/2 <= t < -1/2 (impreso)."""
    xs = lambda u: 1 if 0 <= u < 2 else 0
    assert all(xs(2 * tt + 3) == 1 for tt in (-1.5, -1.2, -0.51))
    assert all(xs(2 * tt + 3) == 0 for tt in (-1.51, -0.5, 0))


def test_hw1_p6_dos_depositos_en_cascada_ecuacion_y_polos():
    """A1/k1 = 20 s, A2/k2 = 10 s: 200 y'' + 30 y' + y = x (impreso); polos reales -1/20 y -1/10 (constantes de tiempo 20 y 10 s)."""
    A1, A2, k1, k2 = F(4), F(2), F(1, 5), F(1, 5)
    a2, a1 = (A1 / k1) * (A2 / k2), A1 / k1 + A2 / k2
    assert (a2, a1) == (200, 30)
    h = make_tf([F(1)], [a2, a1, F(1)])
    poles = sorted(float(p.re) for p in tf_to_zpk(h).poles)
    assert poles == pytest.approx([-0.1, -0.05], rel=1e-9)
    assert float(h.evaluate(D(0)).re) == pytest.approx(1.0)               # en regimen permanente r2 = r0
    # oraculo: la respuesta al escalon de dos RC en cascada es 1 - 2 e^{-t/20} + e^{-t/10}
    y = sp.Function("y")
    sol = sp.dsolve(sp.Eq(200 * y(t).diff(t, 2) + 30 * y(t).diff(t) + y(t), 1), y(t), ics={y(0): 0, y(t).diff(t).subs(t, 0): 0})
    assert sp.simplify(sol.rhs - (1 - 2 * sp.exp(-t / 20) + sp.exp(-t / 10))) == 0


# ------------------------------- HW3 ------------------------------------------------------------------------------
def test_hw3_p1_numeros_complejos():
    """j^j = e^{-pi/2} (real); (1 - j sqrt3)^12 = 4096; Re(e^{5 j th}) = cos^5 - 10 cos^3 sin^2 + 5 cos sin^4 (impresos)."""
    j = 1j
    assert abs(j ** j - math.exp(-math.pi / 2)) < 1e-15 and abs((j ** j).imag) < 1e-15
    assert abs((1 - j * math.sqrt(3)) ** 12 - 4096) < 1e-8
    th = sp.symbols("theta", real=True)
    expr = sp.cos(th) ** 5 - 10 * sp.cos(th) ** 3 * sp.sin(th) ** 2 + 5 * sp.cos(th) * sp.sin(th) ** 4
    assert sp.simplify(sp.expand_trig(sp.cos(5 * th)) - expr) == 0
    assert abs(float(expr.subs(th, 0.7)) - math.cos(3.5)) < 1e-12


def test_hw3_p2_funcional_del_sistema_yin_yang():
    """Y/X = (A + B)/(1 + B C) (impreso) con W/X = 1/(1 + B C) y Y = (A + B) W."""
    A, B, C, X, Y, W = sp.symbols("A B C X Y W")
    sol = sp.solve([sp.Eq(W, X - C * B * W), sp.Eq(Y, A * W + B * W)], [W, Y], dict=True)[0]
    assert sp.simplify(sol[Y] / X - (A + B) / (1 + B * C)) == 0


def test_hw3_p3a_transformada_z_de_la_exponencial_retrasada():
    """x1[n] = (1/2)^n u[n-3] -> X1(z) = 1/(8 z^2 (z - 1/2)), |z| > 1/2 (impreso), por suma de la serie y por la forma cerrada."""
    zz = sp.Rational(3, 2)                                               # punto dentro de la ROC
    suma = sum(sp.Rational(1, 2) ** k * zz ** (-k) for k in range(3, 200))
    assert abs(float(suma) - float(1 / (8 * zz ** 2 * (zz - sp.Rational(1, 2))))) < 1e-12


def test_hw3_p3b_transformada_z_de_n_mas_1_por_potencia():
    """x2[n] = (1+n)(1/3)^n u[n] -> X2(z) = z^2/(z - 1/3)^2, |z| > 1/3 (impreso)."""
    zz = 2.0
    suma = sum((1 + k) * (1 / 3) ** k * zz ** (-k) for k in range(400))
    assert abs(suma - zz ** 2 / (zz - 1 / 3) ** 2) < 1e-12


# ------------------------------- HW6 ------------------------------------------------------------------------------
def test_hw6_p2_fase_menos_90_grados_en_omega_2():
    """H = C/((s+1)(s+4)): fase -90 grados donde Re{(jw+1)(jw+4)} = 4 - w^2 = 0 -> w = 2 (impreso)."""
    w = 2.0
    den = (1j * w + 1) * (1j * w + 4)
    assert abs(den.real) < 1e-12 and cmath.phase(1 / den) == pytest.approx(-math.pi / 2)


@pytest.mark.parametrize("k", [F(5, 2), F(2), F(9, 4), F(9, 4) + F(1, 100), F(3), F(10), F(3, 2), F(1), F(0), F(-1)])
def test_hw6_p3_estabilidad_ct_k_mayor_que_2_y_polos_reales_hasta_9_4(k):
    """Lazo K/(s^2 + s - 2) con realimentacion unitaria: cerrado K/(s^2 + s + K - 2). Estable <=> K > 2; polos reales <=> K <= 9/4 (impreso)."""
    cerrado = feedback(make_tf([k], [F(1), F(1), F(-2)]))
    assert [float(c) for c in cerrado.den.coeffs] == [1.0, 1.0, float(k - 2)] or list(map(float, reversed(cerrado.den.coeffs))) == [1.0, 1.0, float(k - 2)]
    raices = np.roots([1.0, 1.0, float(k - 2)])
    assert (k > 2) == bool(np.all(raices.real < -1e-12))
    assert (k <= F(9, 4)) == bool(np.all(np.abs(raices.imag) < 1e-12))
    if k > 2:                                                            # el motor coincide con numpy cuando el lazo es estable
        mot = sorted(complex(float(p.re), float(p.im)).real for p in tf_to_zpk(cerrado).poles)
        assert mot == pytest.approx(sorted(raices.real), abs=1e-8)


@pytest.mark.parametrize("k", [F(3, 2), F(2), F(21, 10), F(5, 2), F(29, 10), F(3), F(31, 10), F(4), F(1), F(0)])
def test_hw6_p4_estabilidad_dt_entre_2_y_3(k):
    """Lazo K/(z^2 + z - 2) con realimentacion unitaria: cerrado z^2 + z + K - 2: estable <=> 2 < K < 3 (impreso). Motor: feedback_z; oraculo: numpy."""
    if k in (0, 2):
        # limites del motor (falla cerrado): con K = 0 el numerador es nulo y con K = 2 el polo en z = 0 baja el orden
        from academic_core.domain.circuits.control.errors import ControlError
        with pytest.raises(ControlError):
            feedback_z(make_hz([0, 0, str(float(k))], [1, 1, -2]))
    else:
        cerrado = feedback_z(make_hz([0, 0, str(float(k))], [1, 1, -2]))  # en w = 1/z, ascendente: num = K w^2, den = 1 + w - 2 w^2
        z_poly = [float(c) for c in cerrado.den_w]                       # den en w ascendente = (1, 1, K-2) -> z^2 + z + (K-2)
        assert z_poly == pytest.approx([1.0, 1.0, float(k - 2)])
    raices = np.roots([1.0, 1.0, float(k - 2)])                          # raices en z
    assert (2 < k < 3) == bool(np.all(np.abs(raices) < 1 - 1e-12))


def test_hw6_p4_extremos_del_rango_son_marginales():
    """K = 2 -> polo en z = 0 y z = -1 (borde); K = 3 -> |z| = 1 (complejos en el circulo unidad): estabilidad marginal, no asintotica."""
    assert sorted(np.roots([1.0, 1.0, 0.0]).real) == pytest.approx([-1.0, 0.0])
    assert np.abs(np.roots([1.0, 1.0, 1.0])) == pytest.approx([1.0, 1.0])


@pytest.mark.parametrize("b,reales", [(1.0, False), (1.99, False), (2.0, True), (3.0, True), (100.0, True)])
def test_hw6_p5_suspension_polos_reales_si_b_ge_2(b, reales):
    """y'' + B y' + y = B x' + x (M = K = 1): polos reales <=> B >= 2; con B = 100 los polos son ≈ -100 y -0,01 (impreso)."""
    raices = np.roots([1.0, b, 1.0])
    assert bool(np.all(np.abs(raices.imag) < 1e-9)) == reales
    if b == 100.0:
        assert sorted(raices.real) == pytest.approx([-100.0, -0.01], rel=2e-4)


# ------------------------------- HW5 ------------------------------------------------------------------------------
def _conv(f, g, n_max=12):
    return [sum(f(k) * g(m - k) for k in range(0, m + 1)) for m in range(n_max)]


def test_hw5_p1_convoluciones_discretas_con_escalones_y_exponenciales():
    """u*u = (n+1)u; u*(1/2)^n u = 2 - (1/2)^n; (1/2)^n*(1/3)^n = 3 (1/2)^n - 2 (1/3)^n; (1/2)^n*(1/2)^n = (n+1)(1/2)^n (impresos)."""
    u = lambda k: F(1)
    h2 = lambda k: F(1, 2) ** k
    h3 = lambda k: F(1, 3) ** k
    assert _conv(u, u) == [F(k + 1) for k in range(12)]
    assert _conv(u, h2) == [2 - F(1, 2) ** k for k in range(12)]
    assert _conv(h2, h3) == [3 * F(1, 2) ** k - 2 * F(1, 3) ** k for k in range(12)]
    assert _conv(h2, h2) == [(k + 1) * F(1, 2) ** k for k in range(12)]
    # contraejemplo: con polos distintos NO hay termino (n+1): el doble polo del ultimo caso es lo que lo produce
    assert _conv(h2, h3)[3] != 4 * F(1, 2) ** 3


def test_hw5_p2_convolucion_continua_de_exponenciales():
    """e^{-t}u(t) * e^{-2t}u(t) = (e^{-t} - e^{-2t}) u(t) (impreso)."""
    tau = sp.symbols("tau", positive=True)
    y = sp.integrate(sp.exp(-tau) * sp.exp(-2 * (t - tau)), (tau, 0, t))
    assert sp.simplify(y - (sp.exp(-t) - sp.exp(-2 * t))) == 0


# ------------------------------- HW8 ------------------------------------------------------------------------------
def _coef(x, periodo, k, pts=200000):
    tt = (np.arange(pts) + 0.5) * periodo / pts
    return np.sum(x(tt) * np.exp(-2j * np.pi * k * tt / periodo)) / pts


def _pulso(ancho, retraso=0.0):
    return lambda tt: ((tt - retraso) % 10 < ancho) & ((tt - retraso) % 10 >= 0)


@pytest.mark.parametrize("k", [1, 2, 3, 4, 7])
def test_hw8_p1_series_de_fourier_de_pulsos_periodicos(k):
    """T = 10: x1 = 1 en [0,1): a_k = (sin(pi k/10)/(pi k)) e^{-j pi k/10}; x2 = 1 en [0,2): b_k = (sin(pi k/5)/(pi k)) e^{-j pi k/5};
    x3 = x1(t) - x1(t-2): c_k = (j2/(pi k)) e^{-j3 pi k/10}... impresos (a_0 = 1/10, b_0 = 1/5, c_0 = 0)."""
    x1 = lambda tt: _pulso(1.0)(tt).astype(float)
    x2 = lambda tt: _pulso(2.0)(tt).astype(float)
    x3 = lambda tt: x1(tt) - x1(tt - 2)
    a = np.sin(np.pi * k / 10) / (np.pi * k) * np.exp(-1j * np.pi * k / 10)
    b = np.sin(np.pi * k / 5) / (np.pi * k) * np.exp(-1j * np.pi * k / 5)
    c = 1j * 2 / (np.pi * k) * np.exp(-1j * 3 * np.pi * k / 10) * np.sin(np.pi * k / 5) * np.sin(np.pi * k / 10)
    assert abs(_coef(x1, 10, k) - a) < 2e-5
    assert abs(_coef(x2, 10, k) - b) < 2e-5
    assert abs(_coef(x3, 10, k) - c) < 2e-5


def test_hw8_p1_valores_medios():
    assert abs(_coef(lambda tt: _pulso(1.0)(tt).astype(float), 10, 0) - 0.1) < 1e-5
    assert abs(_coef(lambda tt: _pulso(2.0)(tt).astype(float), 10, 0) - 0.2) < 1e-5
    x3 = lambda tt: _pulso(1.0)(tt).astype(float) - _pulso(1.0, 2.0)(tt).astype(float)
    assert abs(_coef(x3, 10, 0)) < 1e-5


@pytest.mark.parametrize("k", [1, 2, 3, 5])
def test_hw8_p1d_trapecio_cuya_derivada_es_x3(k):
    """x4' = x3 (x4 sube 0->1 en [0,1], vale 1 en [1,2], baja a 0 en [2,3]): d_k = (10/(pi^2 k^2)) e^{-j3 pi k/10} sin(pi k/5) sin(pi k/10)."""
    def x4(tt):
        m = tt % 10
        return np.where(m < 1, m, np.where(m < 2, 1.0, np.where(m < 3, 3 - m, 0.0)))
    d = 10 / (np.pi ** 2 * k ** 2) * np.exp(-1j * 3 * np.pi * k / 10) * np.sin(np.pi * k / 5) * np.sin(np.pi * k / 10)
    assert abs(_coef(x4, 10, k) - d) < 5e-5


# ------------------------------- HW11, HW12 ----------------------------------------------------------------------
def test_hw11_p1_desenfoque_con_un_polo_y_su_inverso():
    """Hblur = (1-p)/(1 - p z^-1), p = 0,985; Hdeblur = (1 - p z^-1)/(1-p): el producto es 1 (identidad) y la recurrencia recupera x[n]."""
    p = F(985, 1000)
    x = [F((7 * k * k + 3 * k) % 11) for k in range(30)]
    y, prev = [], F(0)
    for xn in x:
        prev = p * prev + (1 - p) * xn                              # y[n] = p y[n-1] + (1-p) x[n]
        y.append(prev)
    rec = [(y[k] - (p * y[k - 1] if k else 0)) / (1 - p) for k in range(30)]   # y[n] = (x[n] - p x[n-1])/(1-p) sobre la senal borrosa
    assert rec == x
    # el motor: la funcion de transferencia en cascada es la constante 1 (cancelacion exacta polo-cero)
    from academic_core.domain.circuits.dsp.ztrans import series_z
    blur = make_hz([str(1 - float(p))], [1, str(-float(p))])
    deb = make_hz([1, str(-float(p))], [str(1 - float(p))])
    ser = series_z(blur, deb)
    assert all(abs(float(a) - float(b)) < 1e-12 for a, b in zip(ser.num_w, ser.den_w))   # num = den: H(z) = 1


def test_hw12_p2_inversa_de_fourier_dt():
    """X = -j sin(W/2) e^{-jW/2} -> x[n] = (1/2) d[n-1] - (1/2) d[n] (impreso: valores -1/2 y 1/2); |X| = |sin(W/2)|."""
    for w in np.linspace(-3.0, 3.0, 13):
        x_dtft = 0.5 * np.exp(-1j * w) - 0.5
        assert abs(x_dtft - (-1j * np.sin(w / 2) * np.exp(-1j * w / 2))) < 1e-14
        assert abs(abs(x_dtft) - abs(np.sin(w / 2))) < 1e-14
