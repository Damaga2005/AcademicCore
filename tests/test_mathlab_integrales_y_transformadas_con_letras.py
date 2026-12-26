# SPDX-License-Identifier: MIT
"""Integrales, Fourier e inversa de Laplace con letras; inversa de una matriz con letras; y las frases que las piden.

Los valores se comparan con SciPy o NumPy, que no usan nada del motor.
"""

from __future__ import annotations

import cmath
import math

import numpy as np
import pytest
from scipy import integrate

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import fourier_con_letras as FL
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as EV
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def _pide(texto: str):
    g = math_detect.detect(texto)[0]
    return g, math_solver.solve(g.op, g.entry)


def _vale(texto: str, **env: float) -> float:
    return float(EV.valor_real(mvexpr_parser.parse(texto), env))


@pytest.mark.parametrize(("pide", "dice"), [
    ("integral de sen(ax)cos(bx)", "-cos(a·x + b·x)/(2·(a + b)) - cos(a·x - b·x)/(2·(a - b))"),
    ("integral de cos(ax)cos(2ax)", "sen(3·a·x)/(6·a) + sen(a·x)/(2·a)"),
    ("integral de sen(wt)sen(wt+p)", "t·cos(p)/2 - sen(2·t·w + p)/(4·w)"),
    ("integral de x²e^(-ax²)", "√π·erf(√a·x)/(4·a·√a) - x·e^(-a·x²)/(2·a)"),
    ("integral de 1/(x²+a²)^(3/2)", "x/(a²·√(x² + a²))"),
    ("integral de 0 a infinito de x²e^(-ax²)", "√π/(4·√a·a)"),
    ("integral de -infinito a infinito de 1/(x²+a²)^(3/2)", "2/a²"),
    ("inversa de [a b; c d]", "[d/(a·d - b·c), -b/(a·d - b·c); -c/(a·d - b·c), a/(a·d - b·c)]"),
])
def test_como_se_escribe(pide, dice):
    _g, r = _pide(pide)
    assert r.rows[0]["text"] == dice and r.seal["id"] == "ok"


@pytest.mark.parametrize(("f", "a", "b"), [
    ("sin(m*x)*cos(n*x)", "0", "pi"), ("sin(m*x)*sin(n*x)", "0", "2"), ("cos(m*x+n)*cos(n*x)", "0", "3"), ("sin(n*pi*x/L)*sin(m*pi*x/L)", "0", "L"),
    ("x^2*exp(-m*x^2)", "0", "2"), ("x^4*exp(-m*x^2)", "-1", "2"), ("1/(x^2+m^2)^(3/2)", "0", "L"), ("3*sin(m*x)*sin(m*x+n)", "0", "1"),
])
def test_integrales_definidas_contra_scipy(f, a, b):
    """Tolerancia 1e-8: la de quad, muy por debajo de cualquier error de signo o de coeficiente."""
    r = C.calcular(C.Peticion("integrar", {"integrando": f, "var": "x", "desde": a, "hasta": b}))
    for env in ({"m": 1.3, "n": 0.7, "L": 2.1}, {"m": 2.2, "n": 3.1, "L": 1.4}):
        debe = integrate.quad(lambda x: _vale(f, x=x, **env), _vale(a, **env), _vale(b, **env))[0]
        assert _vale(str(r.exacto), **env) == pytest.approx(debe, abs=1e-8)


@pytest.mark.parametrize("f", ["x^2*exp(-a*x^2)", "x^4*exp(-a*x^2)", "x^6*exp(-b*x^2)", "1/(x^2+a^2)^(3/2)", "x^2*exp(-x^2/(2*a^2))"])
def test_integrales_hasta_el_infinito_contra_scipy(f):
    r = C.calcular(C.Peticion("impropia", {"expr": f, "var": "x", "a": "0", "b": "oo"}))
    for v in (0.6, 1.7):
        assert _vale(str(r.exacto), a=v, b=v) == pytest.approx(integrate.quad(lambda x: _vale(f, x=x, a=v, b=v), 0, 40, limit=200)[0], rel=2e-3 if "3/2" in f else 1e-7)


def test_la_variable_es_la_del_limite():
    g = math_detect.detect("integral de 0 a R de r/(r²+z²)^(3/2)")[0]
    assert g.entry["var"] == "r" and math_detect.detect("integral de 0 a L de x·y")[0].entry["var"] == "x"
    assert math_detect.detect("integral de 0 a T de A·t")[0].entry["var"] == "t"


_ENV = {"a": 0.9, "w": 1.6, "b": 1.2, "T": 0.8, "s": 1.1, "A": 2.0}


@pytest.mark.parametrize(("x", "dice", "f", "cortes"), [
    ("e^(-a·t)·u(t)", "1/(a + i·ω)", lambda t: math.exp(-0.9 * t) * (t > 0), [0]),
    ("e^(-t/T)·u(t)", "T/(1 + i·ω·T)", lambda t: math.exp(-t / 0.8) * (t > 0), [0]),
    ("t·e^(-a·t)·u(t)", "1/(a + i·ω)²", lambda t: t * math.exp(-0.9 * t) * (t > 0), [0]),
    ("e^(-a·t)·sen(w·t)·u(t)", "w/((a + i·ω)² + w²)", lambda t: math.exp(-0.9 * t) * math.sin(1.6 * t) * (t > 0), [0]),
    ("e^(-a|t|)", "2·a/(a² + ω²)", lambda t: math.exp(-0.9 * abs(t)), [0]),
    ("e^(-a|t|)·cos(w·t)", "a/(a² + (ω - w)²) + a/(a² + (ω + w)²)", lambda t: math.exp(-0.9 * abs(t)) * math.cos(1.6 * t), [0]),
    ("e^(-a·t²)", "√(π/a)·exp(-ω²/(4·a))", lambda t: math.exp(-0.9 * t * t), [0]),
    ("A(u(t)-u(t-T))", "2·A·sen(T·ω/2)/ω·exp(-T·i·ω/2)", lambda t: 2.0 * (0 < t < 0.8), [0, 0.8]),
    ("u(t+b)-u(t-b)", "2·sen(b·ω)/ω", lambda t: 1.0 * (-1.2 < t < 1.2), [-1.2, 1.2]),
])
def test_fourier_con_letras_contra_scipy(x, dice, f, cortes):
    _g, r = _pide(f"transformada de fourier de {x}")
    assert r.rows[-1]["text"] == f"X(ω) = {dice}" and r.seal["id"] == "ok"
    X = FL.espectro(x, "t", Trace()).expr
    for w in (0.5, 2.3):
        bordes = [-30, *cortes, 30]
        medida = sum(complex(integrate.quad(lambda t: f(t) * math.cos(w * t), p, q, limit=400)[0], -integrate.quad(lambda t: f(t) * math.sin(w * t), p, q, limit=400)[0]) for p, q in zip(bordes, bordes[1:], strict=False))
        assert cmath.isclose(FL.valor(X, {**_ENV, "ω": w}), medida, abs_tol=1e-6)


def test_fourier_impulsos_y_lo_que_no_sabe():
    assert _pide("transformada de fourier de cos(wt)")[1].rows[0]["text"] == "X(ω) = π·(δ(ω - w) + δ(ω + w))"
    assert _pide("transformada de fourier de sen(3t)")[1].rows[0]["text"] == "X(ω) = -π·i·(δ(ω - 3) - δ(ω + 3))"
    for x, dice in (("e^(at)·u(t)", "crece"), ("u(t)", "escalón suelto"), ("t²", "no está en la tabla")):
        with pytest.raises(AcademicCoreError, match=dice):
            _pide(f"transformada de fourier de {x}")


def test_fourier_con_numeros_sin_dos_menos():
    filas = _pide("transformada de fourier de t·e^(-2t)·u(t)")[1].rows
    assert all("--" not in f["text"] for f in filas) and filas[-1]["text"] == "X(ω) = 1/(2 + i·ω)²"


@pytest.mark.parametrize(("F", "dice"), [
    ("1/(s²+a²)²", "1/(2·a³)·sen(a·t) - 1/(2·a²)·t·cos(a·t)"), ("s/(s²+a²)²", "1/(2·a)·t·sen(a·t)"),
    ("(s²-w²)/(s²+w²)²", "t·cos(w·t)"), ("1/(s·(s²+w²)²)", "1/w⁴ - 1/w⁴·cos(w·t) - 1/(2·w³)·t·sen(w·t)"),
    ("(s³+a·s+1)/((s+a)²+w²)²", None),
])
def test_laplace_inversa_con_un_cuadrado_repetido(F, dice):
    """La transformada de lo que sale, medida con quad en s = 3 y 5, vuelve a dar F(s)."""
    _g, r = _pide(f"transformada inversa de laplace de {F}")
    texto = r.rows[0]["text"]
    assert r.seal["id"] == "ok" and (dice is None or texto == dice)
    for s in (3.0, 5.0):
        env = {"a": 0.9, "w": 1.6}
        assert integrate.quad(lambda t: _vale(texto, t=t, **env) * math.exp(-s * t), 0, 25, limit=300)[0] == pytest.approx(_vale(F, s=s, **env), abs=1e-8)


def test_inversa_de_un_giro_y_contra_numpy():
    _g, r = _pide("inversa de [cos(t) -sen(t); sen(t) cos(t)]")
    assert r.rows[0]["text"] == "[cos(t), sen(t); -sen(t), cos(t)]" and r.seal["id"] == "ok" and not r.notes
    texto = _pide("inversa de [a 1 0; 1 b 1; 0 1 a]")[1].rows[0]["text"]
    env = {"a": 1.7, "b": -0.6}
    sale = [[_vale(x, **env) for x in f.split(",")] for f in texto.strip("[]").split(";")]
    assert np.allclose(sale, np.linalg.inv([[1.7, 1, 0], [1, -0.6, 1], [0, 1, 1.7]]))


@pytest.mark.parametrize(("pide", "op"), [
    ("probabilidad de P(X>10) con X~N(8,2)", "variable_aleatoria"), ("probabilidad de que X<=3 con X~B(10,0.3)", "variable_aleatoria"),
    ("número complejo (1+i)^10", "complejo"), ("integral doble de xy en x de 0 a 1, y de 0 a x", "multiple"), ("integral triple de z con x de 0 a 1, y de 0 a x, z de 0 a x+y", "multiple"),
])
def test_frases(pide, op):
    assert math_detect.detect(pide)[0].op == op


def test_integral_triple():
    assert _pide("integral triple de z con x de 0 a 1, y de 0 a x, z de 0 a x+y")[1].rows[0]["text"] == "7/24"      # ∫7x³/6 dx


def test_las_barras_pegadas():
    p = mvexpr_parser.parse
    assert p("a|t|") == p("a*abs(t)") and p("ln|x|") == p("ln(abs(x))") and p("2|x|") == p("2*abs(x)")
