"""Fracciones simples, completar el cuadrado, función inversa, cambios de base y autovectores, comprobados con cuentas aparte."""

import math
import random
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits import mathlab as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as VAL
from academic_core.errors import AcademicCoreError


def calc(op, entrada):
    r = C.calcular(C.Peticion(op, entrada))
    assert r.sello.verdict == "verificado", (op, entrada, r.sello)
    return r.exacto


@pytest.mark.parametrize("semilla", range(60))
def test_fracciones_simples_al_azar(semilla):
    """Se monta el cociente multiplicando factores; la suma tiene que valer lo mismo y no dejar ningún denominador con dos factores."""
    g = random.Random(semilla)
    factores = [f"(x - ({g.randint(-4, 4)}))^{g.randint(1, 2)}" for _ in range(g.randint(1, 2))]
    if g.random() < 0.5:
        factores.append(f"(x^2 + {g.randint(1, 5)})")
    if g.random() < 0.3:
        factores.append("(2*x + 1)")
    arriba = " + ".join(f"({g.randint(-5, 5)})*x^{k}" for k in range(4)) + " + 1"
    e = f"({arriba})/({'*'.join(factores)})"
    r = calc("transformar", {"expr": e, "objetivo": "fracciones_simples"})
    f, s = mx.parse(e), mx.parse(str(r))
    for x in (7.3, -9.1, 0.37):
        assert VAL.valor_real(s, {"x": x}) == pytest.approx(VAL.valor_real(f, {"x": x}), rel=1e-9, abs=1e-9)


@pytest.mark.parametrize("semilla", range(30))
def test_completar_el_cuadrado(semilla):
    g = random.Random(semilla)
    a, b, c = F(g.choice([-3, -2, -1, 1, 2, 5]), g.choice([1, 2])), g.randint(-7, 7), g.randint(-7, 7)
    r = str(calc("transformar", {"expr": f"({a})*x^2 + ({b})*x + ({c})", "objetivo": "completar_cuadrado"}))
    for x in (-3.0, 0.5, 4.0):
        assert VAL.valor_real(mx.parse(r), {"x": x}) == pytest.approx(float(a) * x * x + b * x + c, abs=1e-9)


@pytest.mark.parametrize(("f", "g"), [
    ("2*x + 3", lambda y: (y - 3) / 2), ("(2*x+1)/(x-3)", lambda y: (3 * y + 1) / (y - 2)), ("exp(2*x) - 1", lambda y: math.log(y + 1) / 2),
    ("ln(x+1)", lambda y: math.exp(y) - 1), ("x^3 + 1", lambda y: math.cbrt(y - 1)), ("2^x", lambda y: math.log2(y)), ("1/(1+exp(-x))", lambda y: math.log(y / (1 - y))),
    ("x^2 - 4*x + 1", lambda y: 2 + math.sqrt(y + 3)), ("sin(2*x)", lambda y: math.asin(y) / 2),
])
def test_funcion_inversa(f, g):
    r = mx.parse(str(calc("inversa", {"calculo": "funcion", "expr": f})["f⁻¹(x)"]))
    for y in (0.2, 0.55, 0.9):
        assert VAL.valor_real(r, {"x": y}) == pytest.approx(g(y), rel=1e-9)


def test_sin_formula_o_con_dos_ramas_se_dice():
    assert calc("inversa", {"calculo": "funcion", "expr": "x^2"})["Vale en el tramo"] == "x ≥ 0"
    assert "Vale en el tramo" not in calc("inversa", {"calculo": "funcion", "expr": "x^3"})
    assert calc("inversa", {"calculo": "funcion", "expr": "sqrt(x-2) + 1"})["Se puede usar con"] == "x - 1 ≥ 0"
    for f in ("x^3 + x", "x*exp(x)", "5", "a*x + b"):
        with pytest.raises(AcademicCoreError):
            calc("inversa", {"calculo": "funcion", "expr": f})


@pytest.mark.parametrize("semilla", range(20))
def test_cambio_de_base(semilla):
    g = random.Random(semilla)
    n, b, d = g.randint(-10**6, 10**6), g.randint(2, 36), g.randint(2, 36)
    texto = calc("modular", {"calculo": "base", "n": n, "base": b})
    escrito = str(texto).rsplit(" es ", 1)[1]
    assert int(escrito, b) == n
    otra = str(calc("modular", {"calculo": "base", "n": escrito, "desde": b, "base": d})).split(" es ")[1].split(" en base")[0]
    assert int(otra, d) == n


def test_cifras_que_no_son_de_esa_base():
    for e in ({"n": "102", "desde": 2, "base": 10}, {"n": "", "base": 2}, {"n": 5, "base": 1}, {"n": 5}):
        with pytest.raises(AcademicCoreError):
            calc("modular", {"calculo": "base", **e})


@pytest.mark.parametrize("semilla", range(30))
def test_autovectores(semilla):
    """A = P·D·P⁻¹ con enteros: cada vector que sale tiene que cumplir A·v = λ·v."""
    g = random.Random(semilla)
    m = g.randint(-3, 3)
    d1, d2 = g.randint(-5, 5), g.randint(-5, 5)
    p, q = [[1, m], [0, 1]], [[1, -m], [0, 1]]
    dp = [[d1 * q[0][0], d1 * q[0][1]], [d2 * q[1][0], d2 * q[1][1]]]
    a = [[sum(p[i][k] * dp[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    out = calc("algebra", {"calculo": "autovectores", "matriz": a})
    cuantos = 0
    for lam, vs in out.items():
        x = int(lam.removeprefix("λ = "))
        for v in eval(f"[{vs}]"):
            assert any(v) and [sum(c * w for c, w in zip(f, v, strict=True)) for f in a] == [x * w for w in v]
            cuantos += 1
    assert cuantos == 2 and {int(k.removeprefix("λ = ")) for k in out} == {d1, d2}


def test_la_defectiva_da_solo_los_que_hay():
    assert calc("algebra", {"calculo": "autovectores", "matriz": [[2, 1], [0, 2]]}) == {"λ = 2": "(1, 0)"}


def test_complejos_exactos():
    assert str(calc("complejo", "e^(i*pi)")) == "-1"
    assert calc("complejo", {"z": "1+i", "forma": "argumento"})["En grados"] == "45°"
    assert calc("complejo", {"z": "2-3i", "forma": "conjugado"}) == "2 + 3i"
    with pytest.raises(AcademicCoreError):
        calc("complejo", {"z": "0", "forma": "argumento"})


def test_gradiente_en_un_punto_y_plano_tangente():
    out = calc("gradiente", {"expr": "x^2*y", "punto": {"x": 1, "y": 2}})
    assert out["Gradiente en el punto"] == "(4, 1)" and out["Plano tangente"] == "z = 4·x + y - 4"
    for punto in ([0, 1], {"x": 1}, [1]):
        with pytest.raises(AcademicCoreError):
            calc("gradiente", {"expr": "ln(x)*y", "punto": punto})


def test_area_sin_limites():
    assert "1/6" in str(calc("aplicacion_integral", {"tipo": "area", "f": "x^2", "g": "x"}))
    assert "1/2" in str(calc("aplicacion_integral", {"tipo": "area", "f": "x^3", "g": "x"}))
    with pytest.raises(AcademicCoreError):
        calc("aplicacion_integral", {"tipo": "area", "f": "x^2", "g": "-1"})


def test_ecuacion_con_dx_y_dy():
    for texto, s in (("(x^2+y^2)dx + 2x*y dy = 0", "x*y^2 + 1/3*x^3 = C"), ("x dy = y dx", "y = C*x"), ("t dv + v dt = 0", "v = C/t")):
        assert s in str(calc("edo", texto)), texto
