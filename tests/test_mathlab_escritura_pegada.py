# SPDX-License-Identifier: MIT
"""Lo que se escribe pegado, como en la pizarra: ``xy^2``, ``2πr``, ``xe^x``, ``xcosx``, ``sen²x``, ``v0t``. Se comprueba dando números a las letras, con la lectura de Python al lado."""

from __future__ import annotations

import itertools
import math
import random

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import funciones_pegadas, logaritmos_juntos, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.errors import AcademicCoreError

LETRAS = {"x": 1.3, "y": 0.7, "a": 2.1, "b": 0.4, "r": 1.9, "t": 0.6, "f": 1.7, "z": 0.9, "v0": 3.1, "x1": 0.8, "y1": 1.4, "ω": 2.3, "n": 3.0}
PY = {**LETRAS, "pi": math.pi, "e": math.e, "sin": math.sin, "cos": math.cos, "tan": math.tan, "ln": math.log, "sqrt": math.sqrt}


def _vale(texto: str) -> float:
    e = mvexpr_parser.parse(texto)
    return mvexpr_evaluacion_especiales.valor_real(e, {v: LETRAS[v] for v in mvexpr_walk.variables(e)})


@pytest.mark.parametrize(("escrito", "python"), [
    ("xy^2", "x*y**2"), ("abx^2", "a*b*x**2"), ("2xy^2z", "2*x*y**2*z"), ("a/xy^2", "a/(x*y**2)"), ("xy²", "x*y**2"), ("-xy^2", "-x*y**2"), ("2^xy^2", "2**(x*y**2)"), ("xy^(1/2)", "x*sqrt(y)"),
    ("2πr", "2*pi*r"), ("πr^2", "pi*r**2"), ("2pir", "2*pi*r"), ("xπ", "x*pi"), ("cos(2πft)", "cos(2*pi*f*t)"), ("4/3πr^3", "4/3*pi*r**3"),
    ("xe^x", "x*e**x"), ("te^(-2t)", "t*e**(-2*t)"), ("abe^(xy)", "a*b*e**(x*y)"),
    ("senx", "sin(x)"), ("cosx", "cos(x)"), ("lnx", "ln(x)"), ("tgx", "tan(x)"), ("xlnx", "x*ln(x)"), ("xcosx", "x*cos(x)"), ("sen2x", "sin(2*x)"), ("ln2", "ln(2)"), ("senx/x", "sin(x)/x"),
    ("senxcosx", "sin(x)*cos(x)"), ("2senxcosy", "2*sin(x)*cos(y)"), ("xsin(x)", "x*sin(x)"), ("xyln(x)", "x*y*ln(x)"), ("sen^2x", "sin(x)**2"), ("sen²x", "sin(x)**2"), ("sen^2(2x)", "sin(2*x)**2"),
    ("cos^3 2x", "cos(2*x)**3"), ("xsen^2(x)", "x*sin(x)**2"), ("sen^2x+cos^2x", "1"), ("v0t", "v0*t"), ("v0t+1/2at^2", "v0*t+1/2*a*t**2"), ("x1y1", "x1*y1"), ("x1y1^2", "x1*y1**2"), ("x1^2", "x1**2"), ("asen(ωt)", "a*sin(ω*t)"),
])
def test_the_value_is_the_one_on_the_blackboard(escrito, python):
    assert _vale(escrito) == pytest.approx(eval(python, {"__builtins__": {}}, PY), rel=1e-12)  # noqa: S307 - expresiones de esta misma tabla


def test_every_short_product_puts_the_exponent_on_its_last_letter():
    """Daba (x·y)² por xy²: la derivada, la integral y el valor salían mal con el sello «Verificado»."""
    for w in itertools.chain(itertools.permutations("xyab", 2), itertools.permutations("xyabt", 3)):
        esperado = math.prod(LETRAS[c] for c in w[:-1]) * LETRAS[w[-1]] ** 3
        assert _vale("".join(w) + "^3") == pytest.approx(esperado, rel=1e-12)


@pytest.mark.parametrize("dudoso", ["senx^2", "cosxy", "log2x", "ln2x^2"])
def test_what_has_two_readings_asks_for_brackets(dudoso):
    with pytest.raises(AcademicCoreError, match="paréntesis|escribe"):
        mvexpr_parser.parse(dudoso)


def test_declared_names_stay_whole():
    for n in ("Vcc", "senx", "m1a", "Rlna"):
        assert mvexpr_walk.variables(mvexpr_parser.parse(f"2*{n}^2", nombres={n})) == {n}
    assert mvexpr_walk.variables(mvexpr_parser.parse("x_max+x1")) == {"x_max", "x1"}


def test_the_text_form_says_the_same():
    en = funciones_pegadas.en_texto
    assert en("y''+y=xsenx") == "y''+y=x*sen(x)" and en("2senxcosx") == "2senxcosx".replace("senxcosx", "sen(x)*cos(x)")
    for igual in ("sen(x)", "senx^2", "tanh(x)", "arcsen(x)", "log2x", "x+y", "dy/dx"):
        assert en(igual) == igual


@pytest.mark.parametrize(("frase", "sale"), [
    ("derivada de xy^2 respecto a y", "2·x·y"), ("xy^2 con x=2, y=3", "18"), ("derivada de 2πr", "2·π"), ("integral de πr^2 dr", "1/3·π·r³"), ("derivada de xe^x", "exp(x) + exp(x)·x"), ("e^(iπ)", "-1"),
    ("integral doble de xy^2 en [0,1]x[0,1]", "1/6"), ("divergencia de (xy^2, yz^2, zx^2)", "∇·F = x² + y² + z²"), ("derivada de v0t+1/2at^2 respecto a t", "a·t + v0"), ("límite de senx/x en 0", "1"),
    ("y''+y=xsenx", "y = C1·cos(x) + C2·sin(x) - 1/4*cos(x)*x^2 + 1/4*sin(x)*x"), ("transformada de laplace de sen(ωt)", "ω/(s² + ω²)"), ("derivada de θ^2 respecto a θ", "2·θ"), ("2ab+3ab", "5·a·b"),
    ("derivada de x1y1 respecto a x1", "y1"), ("log_3(81)", "4"), ("derivada de (2x+1)^5", "10·(2·x + 1)⁴"), ("derivada de (x²+1)^3", "6·(x² + 1)²·x"), ("derivada de x√x", "3/2·√x"), ("√6·√10", "2·√15"), ("3√2·2√3", "6·√6"),
    ("2^(x+1)=8", "x = 2"), ("3^(x-1)=9", "x = 3"), ("2^(x+1)=10", "x = ln(5)/ln(2)"), ("4^x-3*2^x+2=0", "x = 0"),
    ("polos de 1/(z^2+1)", "z = i"), ("FF hexadecimal a decimal", "FF en base 16 es 255 en base 10"), ("x^2-4 factoriza", "(x - 2)·(x + 2)"), ("cos(60 grados)", "1/2"), ("producto de n de 1 a 5", "120"), ("3 1/2 + 1", "9/2"),
    ("serie de taylor de ln(1+x) hasta x^3", "x - 1/2·x² + 1/3·x³"), ("1.234,5 + 1", "2471/2"), ("1.000.000 / 4", "250000"), ("demuestra que sen2x=2senxcosx", "Sí"),
])
def test_asked_in_words(frase, sale):
    g = detect(frase)[0]
    r = solve(g.op, g.entry)
    assert r.rows[0]["text"] == sale and r.seal["id"] == "ok"


def test_a_point_that_may_be_of_thousands_offers_both():
    a, b = detect("1.000 + 1")[:2]
    assert solve(a.op, a.entry).rows[0]["text"] == "2" and solve(b.op, b.entry).rows[0]["text"] == "1001" and "miles" in b.why


@pytest.mark.parametrize(("frase", "familias"), [
    ("discontinuidades de tan(x)", ["1/2·π + π·k"]), ("discontinuidades de 1/sin(x)", ["2·π·k", "π + 2·π·k"]), ("discontinuidades de 1/x", ["0 "]),
])
def test_repeated_discontinuities_are_said_once(frase, familias):
    g = detect(frase)[0]
    filas = [f["text"] for f in solve(g.op, g.entry).rows if "asíntota" in f["text"]]
    assert len(filas) == len(familias) and all(x in f for x, f in zip(familias, filas, strict=True))


def test_logarithms_together_keep_their_value():
    rnd = random.Random(6)
    juntos = 0
    for _ in range(400):
        a, b, c, d = (rnd.randint(2, 40) for _ in range(4))
        p, q = rnd.randint(-4, 4), rnd.randint(1, 4)
        texto = rnd.choice([f"({p}*ln({a})+{q}*ln({b}))/ln({c})", f"ln({a})-{q}*ln({b})", f"({p}*ln({a})-ln({b}))/({q}*ln({c})+ln({d}))", f"ln({a}/{b})/ln({c})"])
        e = mvexpr_parser.parse(texto)
        j = logaritmos_juntos.junta(e)
        juntos += j != e
        antes, despues = (mvexpr_evaluacion_especiales.valor_real(x, {}) for x in (e, j))
        assert despues == pytest.approx(antes, rel=1e-9, abs=1e-9), (texto, mvexpr_presentacion.text(j))
    assert juntos > 100


def test_factors_together_keep_their_value():
    from academic_core.domain.circuits.mathlab import factores_juntos

    rnd = random.Random(8)
    piezas = ["2", "3/2", "x", "sqrt(6)", "sqrt(10)", "sqrt(x)", "(x+1)^2", "y", "-5", "cos(x)", "sqrt(3)"]
    distintos = 0
    for _ in range(300):
        texto = "*".join(f"({p})" for p in rnd.choices(piezas, k=rnd.randint(2, 6))) + rnd.choice(["", "/sqrt(x)", "/sqrt(3)", "+y*2*3"])
        e = mvexpr_parser.parse(texto)
        j = factores_juntos.junta(e)
        distintos += j != e
        a, b = (mvexpr_evaluacion_especiales.valor_real(k, {"x": 1.3, "y": 0.7}) for k in (e, j))
        assert b == pytest.approx(a, rel=1e-11), texto
    assert distintos > 150
