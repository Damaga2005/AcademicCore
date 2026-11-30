# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011): HW1, HW3, HW5, HW6 y HW8 resueltos por el MOTOR (Math Lab ``mathlab.calcular`` y ``control.tf``) y comparados con lo impreso (regla 11).

Sustituye a las pruebas heredadas con sympy/numpy/aritmetica propia de ``test_circuits_mit_ocw_6003_ampliacion.py``. Esperados: expresiones/cifras impresas en las soluciones
oficiales (``sol01``, ``sol03``, ``sol05``, ``sol06``, ``sol08``; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). El motor da la expresion y se evalua en puntos;
tolerancia 1e-9 relativa (doubles sobre expresiones exactas) salvo donde se dice.
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): HW1 P2 (y[-2] deducido), HW5 P1 (la prueba
transforma y multiplica), HW6 P4 y el barrido de B de HW6 P5 son PARCIALES y estan en ``..._pdf2_motor.py`` (HW5 P1, motor, tambien); HW5 P2 lo convoluciona
ahora el motor (``senales``).
"""
from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx
from fractions import Fraction as F

from academic_core.domain.circuits.control.tf import feedback, make_tf, tf_to_zpk

E = math.e

def oficial(x):
    """Marca la expresion que imprime la solucion oficial (comparacion, no solucion; regla 11)."""
    return x


def enunciado(x):
    """Marca un dato literal del enunciado (regla 11)."""
    return x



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
    "HW1 P2": ("y[n] = (1/6)(1/4)^n + (1/2)(1/2)^n + 1/3", "PARCIAL: y[-2] = 5 lo deduce la prueba de y[0] = 1"),
    "HW5 P2": ("e^-t - e^-2t", "motor: mathlab senales convolucion"),
    "HW3 P1": ("j^j = e^{-pi/2}; (1-j sqrt3)^12 = 4096", "motor: mathlab complejo"),
    "HW6 P5 B = 100": ("polos -100 y -0,01", "motor: control make_tf + tf_to_zpk (coeficientes de la EDO del enunciado)"),
    "q2 P1": ("H(s) = 2/(1-s^2) para h = e^-|t|", "motor: mathlab fourier transformada"),
    "HW8 P1(a)(b)(c)(d)": ("coeficientes de Fourier de pulsos T=10", "motor: mathlab fourier serie"),
}


def test_hw1_p2_ecuacion_en_diferencias_con_condiciones_iniciales_parcial():
    # 8y[n] - 6y[n-1] + y[n-2] = x[n], x = u[n]; y[-1] = 2 y y[0] = 1 impresos; y[-2] = 5 sale de y[0] = 1 en la propia ecuacion (8*1 = 1 + 6*2 - y[-2])
    r = _r("transformada_z", {"calculo": "diferencias", "ecuacion": "8*y[n]-6*y[n-1]+y[n-2]=x[n]", "x": "u[n]", "iniciales": {-1: 2, -2: 5}})
    cuerpo = r.exacto.split("y: y[n] =")[1].split("·u[n]")[0].strip().replace("·", "*")
    y = mx.parse(cuerpo)
    for n in range(0, 9):
        oficial = (1 / 6) * 0.25 ** n + 0.5 * 0.5 ** n + 1 / 3
        assert mx.valor_real(y, {"n": n}) == pytest.approx(oficial, rel=1e-9)


def test_hw5_p2_convolucion_continua_de_exponenciales():
    # f = e^-t u(t), g = e^-2t u(t): exponenciales causales de constante de tiempo 1 y 1/2
    r = _r("senales", {"calculo": "convolucion", "x": {"exps": [{"t0": 0, "T": 1, "A": 1}]}, "h": {"exps": [{"t0": 0, "T": "1/2", "A": 1}]}})
    f = mx.parse(r.exacto.split(":", 1)[1].split(";")[0].strip().replace("·", "*"))
    for t in (0.1, 0.5, 1.0, 2.5):
        assert mx.valor_real(f, {"t": t}) == pytest.approx(E ** -t - E ** (-2 * t), rel=1e-9)   # oficial: e^-t - e^-2t


def test_hw3_p1_numeros_complejos():
    r = _r("complejo", "j^j")
    assert "exp(-1/2·π)" in r.exacto                                            # impreso e^{-pi/2}
    assert _r("complejo", "(1-j*sqrt(3))^12").exacto.strip() == "4096"          # impreso 4096


def test_hw6_p5_polos_con_b_100():
    pol = tf_to_zpk(make_tf([F(100), F(1)], [F(1), F(100), F(1)])).poles                                        # y'' + 100 y' + y = 100 x' + x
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
    assert _c(PULSO1, k) == pytest.approx(oficial(math.sin(pi * k / 10) / (pi * k) * complex(math.cos(pi * k / 10), -math.sin(pi * k / 10))), abs=1e-9)
    assert _c(PULSO2, k) == pytest.approx(oficial(math.sin(pi * k / 5) / (pi * k) * complex(math.cos(pi * k / 5), -math.sin(pi * k / 5))), abs=1e-9)
    c3 = oficial(1j * 2 / (pi * k) * complex(math.cos(3 * pi * k / 10), -math.sin(3 * pi * k / 10)) * math.sin(pi * k / 5) * math.sin(pi * k / 10))
    assert _c(X3, k) == pytest.approx(c3, abs=1e-9)


def test_hw8_p1_valores_medios():
    for tr, oficial in ((PULSO1, 0.1), (PULSO2, 0.2), (X3, 0.0)):
        _, _, campos = _ab(tr)
        a0 = mx.valor_real(mx.parse(campos["a₀"]), {})
        assert a0 / 2 == pytest.approx(oficial, abs=1e-12)


@pytest.mark.parametrize("k", [1, 2, 3, 5])
def test_hw8_p1d_trapecio_cuya_derivada_es_x3(k):
    pi = math.pi
    d = oficial(10 / (pi ** 2 * k ** 2) * complex(math.cos(3 * pi * k / 10), -math.sin(3 * pi * k / 10)) * math.sin(pi * k / 5) * math.sin(pi * k / 10))
    assert _c(X4, k) == pytest.approx(d, abs=1e-9)


@pytest.mark.parametrize("f", [0.0, 0.1, 0.5, 2.0])
def test_q2_p1_h_igual_e_menos_abs_t_da_H_de_s_2_entre_1_menos_s2(f):
    """Oficial: H(s) = 2/(1 - s^2) (y - y'' = 2x). El motor da la transformada de Fourier de h = e^{-|t|}; H(j w) = 2/(1 + w^2), w = 2 pi f."""
    r = _r("fourier", {"calculo": "transformada", "x": "e^(-abs(t))"})
    X = mx.parse(r.exacto.split("=", 1)[1].split(";")[0].strip().replace("·", "*"))
    assert mx.valor_real(X, {"f": f}) == pytest.approx(oficial((2 / (1 - (1j * 2 * math.pi * f) ** 2)).real), rel=1e-9)   # H(s) en s = j 2 pi f


def test_catalogo_cuenta_honestamente():
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    assert (len(ok), len(par)) == (5, 1) and len(CATALOGO) == 6
