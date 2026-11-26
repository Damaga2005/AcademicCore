# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011): HW1, HW3, HW5, HW6 y HW8 resueltos por el MOTOR (Math Lab ``mathlab.calcular`` y ``control.tf``) y comparados con lo impreso (regla 11).

Sustituye a las pruebas heredadas con sympy/numpy/aritmetica propia de ``test_circuits_mit_ocw_6003_ampliacion.py``. Esperados: expresiones/cifras impresas en las soluciones
oficiales (``sol01``, ``sol03``, ``sol05``, ``sol06``, ``sol08``; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). El motor da la expresion y se evalua en puntos;
tolerancia 1e-9 relativa (doubles sobre expresiones exactas) salvo donde se dice. Convolucion = producto de transformadas e inversa (teorema de convolucion) hecha por el motor.
"""
from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx
from fractions import Fraction as F

from academic_core.domain.circuits.control.tf import feedback, make_tf, tf_to_zpk

E = math.e


def _r(op, entrada):
    r = ML.calcular(ML.Peticion(op, entrada))
    assert r.sello.verdict == "verificado", r.exacto
    return r


def _rhs(texto, corta="("):
    """Parte derecha de 'f(t) = expresion (t >= 0)' / 'x[n] = (expresion)·u[n] (...)' como expresion del motor."""
    cuerpo = texto.split("=", 1)[1].replace("·", "*")
    return cuerpo


def _inversa_z(X):
    r = _r("transformada_z", {"calculo": "inversa", "X": X})
    cuerpo = r.exacto.split("=", 1)[1].split("(causal")[0].strip().replace("·u[n]", "").replace("·", "*")
    return mx.parse(cuerpo)


def _inversa_s(F):
    r = _r("laplace", {"calculo": "inversa", "F": F})
    cuerpo = r.exacto.split("=", 1)[1].split("(t")[0].strip().replace("·", "*")
    return mx.parse(cuerpo)


CATALOGO = {
    "HW1 P2": ("y[n] = (1/6)(1/4)^n + (1/2)(1/2)^n + 1/3", "motor: mathlab transformada_z diferencias (c.i.)"),
    "HW5 P1 (4 convoluciones DT)": ("n+1; 2-(1/2)^n; 3(1/2)^n-2(1/3)^n; (n+1)(1/2)^n", "motor: mathlab transformada_z inversa del producto"),
    "HW5 P2": ("e^-t - e^-2t", "motor: mathlab laplace inversa del producto"),
    "HW3 P1": ("j^j = e^{-pi/2}; (1-j sqrt3)^12 = 4096", "motor: mathlab complejo"),
    "HW6 P4 extremos": ("K=2 polos 0 y -1; K=3 |z|=1", "motor: control feedback + tf_to_zpk"),
    "HW6 P5": ("polos reales si B >= 2; B=100: -100 y -0,01", "motor: control make_tf + tf_to_zpk"),
    "q2 P1": ("H(s) = 2/(1-s^2) para h = e^-|t|", "motor: mathlab fourier transformada"),
    "HW8 P1(a)(b)(c)(d)": ("coeficientes de Fourier de pulsos T=10", "motor: mathlab fourier serie"),
}


def test_hw1_p2_ecuacion_en_diferencias_con_condiciones_iniciales():
    # 8y[n] - 6y[n-1] + y[n-2] = x[n], x = u[n]; y[-1] = 2 y y[0] = 1 impresos; y[-2] = 5 sale de y[0] = 1 en la propia ecuacion (8*1 = 1 + 6*2 - y[-2])
    r = _r("transformada_z", {"calculo": "diferencias", "ecuacion": "8*y[n]-6*y[n-1]+y[n-2]=x[n]", "x": "u[n]", "iniciales": {-1: 2, -2: 5}})
    cuerpo = r.exacto.split("y: y[n] =")[1].split("·u[n]")[0].strip().replace("·", "*")
    y = mx.parse(cuerpo)
    for n in range(0, 9):
        oficial = (1 / 6) * 0.25 ** n + 0.5 * 0.5 ** n + 1 / 3
        assert mx.valor_real(y, {"n": n}) == pytest.approx(oficial, rel=1e-9)


@pytest.mark.parametrize("X,oficial", [
    ("z/(z-1)*z/(z-1)", lambda n: n + 1),
    ("z/(z-1)*z/(z-1/2)", lambda n: 2 - 0.5 ** n),
    ("z/(z-1/2)*z/(z-1/3)", lambda n: 3 * 0.5 ** n - 2 * (1 / 3) ** n),
    ("z/(z-1/2)*z/(z-1/2)", lambda n: (n + 1) * 0.5 ** n),
])
def test_hw5_p1_convoluciones_discretas(X, oficial):
    x = _inversa_z(X)
    for n in range(0, 10):
        assert mx.valor_real(x, {"n": n}) == pytest.approx(oficial(n), rel=1e-9)


def test_hw5_p2_convolucion_continua_de_exponenciales():
    f = _inversa_s("1/((s+1)(s+2))")
    for t in (0.1, 0.5, 1.0, 2.5):
        assert mx.valor_real(f, {"t": t}) == pytest.approx(E ** -t - E ** (-2 * t), rel=1e-9)


def test_hw3_p1_numeros_complejos():
    r = _r("complejo", "j^j")
    assert "exp(-1/2·π)" in r.exacto                                            # impreso e^{-pi/2}
    assert _r("complejo", "(1-j*sqrt(3))^12").exacto.strip() == "4096"          # impreso 4096


@pytest.mark.parametrize("k,polos", [(2, {0.0, -1.0}), (3, None)])
def test_hw6_p4_extremos_del_rango_son_marginales(k, polos):
    lazo = make_tf([k], [1, 1, -2])        # lazo K/(z^2 + z - 2) con realimentacion unitaria; cerrado z^2 + z + K - 2
    cerrado = feedback(lazo)
    pol = tf_to_zpk(cerrado).poles
    if polos is not None:
        assert sorted(round(float(p.re), 9) for p in pol) == sorted(polos)      # impreso: K = 2 -> z = 0 y z = -1
    else:
        assert all(abs(complex(float(p.re), float(p.im))) == pytest.approx(1.0, abs=1e-9) for p in pol)   # impreso: K = 3 -> |z| = 1


@pytest.mark.parametrize("b,reales", [(1.0, False), (1.99, False), (2.0, True), (3.0, True), (100.0, True)])
def test_hw6_p5_suspension_polos_reales_si_b_ge_2(b, reales):
    pol = tf_to_zpk(make_tf([F(str(b)), F(1)], [F(1), F(str(b)), F(1)])).poles                                   # y'' + B y' + y = B x' + x
    assert all(abs(float(p.im)) < 1e-9 for p in pol) == reales
    if b == 100.0:
        assert sorted(float(p.re) for p in pol) == pytest.approx([-100.0, -0.01], rel=2e-4)   # impreso


def _ab(tramos):
    """(a_n, b_n) de la serie trigonometrica que da el motor, como expresiones; T = 10."""
    r = _r("fourier", {"calculo": "serie", "tramos": tramos})
    campos = {c.split("=", 1)[0].strip(): c.split("=", 1)[1].strip() for c in r.exacto.split(";") if "=" in c}
    return mx.parse(campos["aₙ"].replace("·", "*")), mx.parse(campos["bₙ"].replace("·", "*")), campos


def _c(tramos, k):
    a, b, _ = _ab(tramos)
    return complex(mx.valor_real(a, {"n": k}), -mx.valor_real(b, {"n": k})) / 2        # c_k = (a_k - j b_k)/2


PULSO1 = [["1", "0", "1"], ["0", "1", "10"]]
PULSO2 = [["1", "0", "2"], ["0", "2", "10"]]
X3 = [["1", "0", "1"], ["0", "1", "2"], ["-1", "2", "3"], ["0", "3", "10"]]           # x1(t) - x1(t-2)
X4 = [["t", "0", "1"], ["1", "1", "2"], ["3-t", "2", "3"], ["0", "3", "10"]]           # trapecio con x4' = x3


@pytest.mark.parametrize("k", [1, 2, 3, 4, 7])
def test_hw8_p1_series_de_fourier_de_pulsos(k):
    pi = math.pi
    assert abs(_c(PULSO1, k) - math.sin(pi * k / 10) / (pi * k) * complex(math.cos(pi * k / 10), -math.sin(pi * k / 10))) < 1e-9
    assert abs(_c(PULSO2, k) - math.sin(pi * k / 5) / (pi * k) * complex(math.cos(pi * k / 5), -math.sin(pi * k / 5))) < 1e-9
    c3 = 1j * 2 / (pi * k) * complex(math.cos(3 * pi * k / 10), -math.sin(3 * pi * k / 10)) * math.sin(pi * k / 5) * math.sin(pi * k / 10)
    assert abs(_c(X3, k) - c3) < 1e-9


def test_hw8_p1_valores_medios():
    for tr, oficial in ((PULSO1, 0.1), (PULSO2, 0.2), (X3, 0.0)):
        _, _, campos = _ab(tr)
        a0 = mx.valor_real(mx.parse(campos["a₀"]), {})
        assert a0 / 2 == pytest.approx(oficial, abs=1e-12)


@pytest.mark.parametrize("k", [1, 2, 3, 5])
def test_hw8_p1d_trapecio_cuya_derivada_es_x3(k):
    pi = math.pi
    d = 10 / (pi ** 2 * k ** 2) * complex(math.cos(3 * pi * k / 10), -math.sin(3 * pi * k / 10)) * math.sin(pi * k / 5) * math.sin(pi * k / 10)
    assert abs(_c(X4, k) - d) < 1e-9


@pytest.mark.parametrize("f", [0.0, 0.1, 0.5, 2.0])
def test_q2_p1_h_igual_e_menos_abs_t_da_H_de_s_2_entre_1_menos_s2(f):
    """Oficial: H(s) = 2/(1 - s^2) (y - y'' = 2x). El motor da la transformada de Fourier de h = e^{-|t|}; H(j w) = 2/(1 + w^2), w = 2 pi f."""
    r = _r("fourier", {"calculo": "transformada", "x": "e^(-abs(t))"})
    X = mx.parse(r.exacto.split("=", 1)[1].split(";")[0].strip().replace("·", "*"))
    w = 2 * math.pi * f
    assert mx.valor_real(X, {"f": f}) == pytest.approx((2 / (1 - (1j * w) ** 2)).real, rel=1e-9)


def test_catalogo_cuenta_honestamente():
    assert len(CATALOGO) == 8 and all(v[1].startswith("motor") for v in CATALOGO.values())
