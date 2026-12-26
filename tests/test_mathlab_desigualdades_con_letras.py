# SPDX-License-Identifier: MIT
"""Desigualdades con letras por casos, derivadas escritas como en clase, y «a(b + c)» como producto.

Las desigualdades y las derivadas se comprueban aquí con cuentas aparte, en números, sin las del motor.
"""

from __future__ import annotations

import math
import random
import re

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as EV
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import AcademicCoreError


def _pide(texto: str):
    g = math_detect.detect(texto)[0]
    return g, math_solver.solve(g.op, g.entry)


def _exacto(op: str, entrada: object):
    return C.calcular(C.Peticion(op, entrada))


@pytest.mark.parametrize(("texto", "dice"), [
    ("a*x+b>0", ["Si a > 0: x > -b/a", "Si a < 0: x < -b/a", "Si a = 0 y b > 0: vale cualquier x", "Si a = 0 y b ≤ 0: no hay ninguna solución"]),
    ("2*x-a<=0", ["x ≤ a/2"]),
    ("3-a*x>=0", ["Si a < 0: x ≥ 3/a", "Si a > 0: x ≤ 3/a", "Si a = 0: vale cualquier x"]),
    ("a^2*x>1", ["Si a ≠ 0: x > 1/a²", "Si a = 0: no hay ninguna solución"]),
    ("x^2<a", ["Si a > 0: -√a < x < √a", "Si a ≤ 0: no hay ninguna solución"]),
    ("x^2>=a^2", ["Si a ≠ 0: x ≤ -|a| o x ≥ |a|", "Si a = 0: vale cualquier x"]),
    ("x^2-2*a*x+a^2>0", ["x ≠ a"]),
    ("x^2+b*x+c<=0", ["Si b² - 4·c > 0: (-b - √(b² - 4·c))/2 ≤ x ≤ (-b + √(b² - 4·c))/2", "Si b² - 4·c = 0: x = -b/2", "Si b² - 4·c < 0: no hay ninguna solución"]),
    ("abs(x-a)<b", ["Si b > 0: a - b < x < a + b", "Si b ≤ 0: no hay ninguna solución"]),
    ("1<x+a<5", ["1 - a < x < 5 - a"]),
    ("a<=2*x<=b", ["Si a ≤ b: a/2 ≤ x ≤ b/2", "Si a > b: no hay ninguna solución"]),
])
def test_una_respuesta_por_caso(texto, dice):
    r = _exacto("resolver_inequidad", texto)
    assert (r.exacto if isinstance(r.exacto, list) else [r.exacto]) == dice and r.sello.verdict == V.VERIFIED


_CMP = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "≤": lambda a, b: a <= b, "≥": lambda a, b: a >= b, "=": lambda a, b: math.isclose(a, b, abs_tol=1e-9), "≠": lambda a, b: a != b}


def _cierto(frase: str, env: dict) -> bool:
    """Lee lo que se dice («a − b < x < a + b», «x < 1 o x > 2») y lo evalúa."""
    if frase.startswith(("vale cualquier", "no hay")):
        return frase.startswith("vale")
    if " o " in frase or " y " in frase:
        o = " o " in frase
        return (any if o else all)(_cierto(p, env) for p in frase.split(" o " if o else " y "))
    trozos = re.split(r"\s([<>≤≥=≠])\s", frase)
    vs = [EV.valor_real(mvexpr_parser.parse(t), env) for t in trozos[::2]]
    return all(_CMP[s](a, b) for s, a, b in zip(trozos[1::2], vs, vs[1:], strict=False))


@pytest.mark.parametrize("semilla", range(40))
def test_al_azar_contra_la_desigualdad_en_numeros(semilla):
    azar = random.Random(semilla)
    k, m, n = (azar.choice([-3, -2, -1, 1, 2, 3]) for _ in range(3))
    izq = azar.choice([f"{k}*x+a", f"a*x+{m}*b", f"(a-b)*x+{n}", f"{k}*x^2+a*x+{m}", f"{k}*x^2+{m}*a*x+b", f"abs(x-{m}*a)+b*0", f"abs({k}*x+a)"])
    der, signo = azar.choice(["0", "b", str(n)]), azar.choice(["<", ">", "<=", ">="])
    r = _exacto("resolver_inequidad", f"{izq}{signo}{der}")
    filas = r.exacto if isinstance(r.exacto, list) else [r.exacto]
    for _ in range(25):
        env = {"a": azar.randint(-4, 4) / 2, "b": azar.randint(-4, 4) / 2}
        casos = [f.split(": ", 1)[-1] for f in filas if not f.startswith("Si ") or _cierto(f[3:].split(": ")[0], env)]
        assert len(casos) == 1, (izq, signo, der, env, filas)
        for _ in range(25):
            env["x"] = azar.uniform(-8, 8)
            v = eval(f"{izq}{signo}{der}".replace("^", "**"), {"abs": abs}, dict(env))
            assert _cierto(casos[0], env) == v, (izq, signo, der, env, filas)


def test_lo_que_no_se_sabe_se_dice():
    for texto in ("a*x^2>1", "sin(a*x)>1/2"):
        with pytest.raises(AcademicCoreError, match="no sé separar los casos"):
            _exacto("resolver_inequidad", texto)
    with pytest.raises(AcademicCoreError, match="sin valor"):
        _exacto("resolver_inequidad", "a<b")
    assert _exacto("resolver_inequidad", "x^2<9").exacto == "(-3, 3)"


def test_en_la_pantalla_cada_caso_lleva_su_condicion():
    g, r = _pide("inecuación ax+b>0")
    assert g.op == "resolver_inequidad" and [(f["label"], f["text"]) for f in r.rows][:2] == [("Si a > 0", "x > -b/a"), ("Si a < 0", "x < -b/a")]
    g, r = _pide("resuelve |x-a|=b")
    assert g.op == "resolver" and [(f["label"], f["text"]) for f in r.rows] == [("Si b ≥ 0", "x = a - b, x = a + b"), ("Si b < 0", "no hay ninguna solución")]


def test_letra_por_parentesis():
    for escrito, vale in (("a(b+c)", "a*(b+c)"), ("k(x-x0)", "k*(x-x0)"), ("x(a+b)", "x*(a+b)")):
        assert mvexpr_parser.parse(escrito) == mvexpr_parser.parse(vale)
    for escrito in ("p(x+1)", "x(t-1)", "c(t+1)", "f(a+b)", "a(b)", "a(b,c)"):
        with pytest.raises(AcademicCoreError, match="no es una función conocida"):
            mvexpr_parser.parse(escrito)


def test_las_letras_de_datos_no_son_variables():
    assert [f["label"] for f in _pide("gradiente de ax²+by²")[1].rows] == ["x", "y"]
    assert [f["label"] for f in _pide("derivadas parciales de f(x,y)=x²y³")[1].rows] == ["x", "y"]
    assert _pide("hessiana de ax²+bxy")[0].entry["vars"] == ["x", "y"]
    assert _pide("gradiente de ab+c")[0].entry["vars"] == ["a", "b", "c"]


@pytest.mark.parametrize(("f", "var", "dice"), [
    ("1/(2*x+3)", "x", "-2/(2·x + 3)²"), ("1/(x-a)^2", "x", "-2/(x - a)³"), ("ln(x+sqrt(x^2+1))", "x", "1/√(x² + 1)"),
    ("x*sqrt(1-x^2)+asin(x)", "x", "2·√(1 - x²)"), ("x^x", "x", "x^x·(ln(x) + 1)"), ("x*exp(x)", "x", "exp(x)·(x + 1)"), ("(x^2+1)^3", "x", "6·x·(x² + 1)²"),
])
def test_la_derivada_como_en_clase(f, var, dice):
    r = _exacto("derivar", {"expr": f, "var": var})
    assert r.exacto == dice and r.sello.verdict == V.VERIFIED


@pytest.mark.parametrize("semilla", range(60))
def test_derivadas_al_azar_contra_diferencias(semilla):
    """La derivada escrita da lo mismo que (f(x + h) − f(x − h))/2h, con tolerancia 1e-5 relativa: es lo que da de sí esa cuenta con h = 1e-5."""
    azar = random.Random(semilla)

    def f(d: int) -> str:
        if not d:
            return azar.choice(["x", f"(x+{azar.randint(1, 4)})", f"({azar.randint(2, 5)}*x+1)", "(x^2+1)", "a", str(azar.randint(2, 5))])
        u, v = f(d - 1), f(d - 1)
        return azar.choice([f"({u}+{v})", f"({u}-{v})", f"{u}*{v}", f"({u})/({v}+7)", f"sqrt(({u})^2+2)", f"exp(-({u})/9)", f"sin({u})", f"ln(({u})^2+3)", f"({u})^2", f"atan({u})"])
    texto = f(2)
    g = mvexpr_parser.parse(texto)
    d = mvexpr_parser.parse(str(_exacto("derivar", {"expr": texto, "var": "x"}).exacto))
    vistos, h = 0, 1e-5
    for x in (0.31, 0.77, 1.3, 1.9, 2.45):
        mas, menos, da = EV.valor_real(g, {"x": x + h, "a": 1.7}), EV.valor_real(g, {"x": x - h, "a": 1.7}), EV.valor_real(d, {"x": x, "a": 1.7})
        if mas is None or menos is None or not abs(mas) < 1e6:
            continue
        assert da == pytest.approx((mas - menos) / (2 * h), rel=1e-5, abs=1e-5 * (1 + abs(mas))), (texto, x)
        vistos += 1
    assert vistos


@pytest.mark.parametrize(("pide", "dice"), [
    ("suma 1/(k(k+1)) de 1 a n", "n/(n + 1)"), ("suma de 1/((2k-1)(2k+1)) desde k=1 hasta n", "n/(2·n + 1)"),
    ("suma de 1/(k(k+2)) desde k=1 hasta n", "n·(3·n + 5)/(4·(n + 1)·(n + 2))"), ("suma de 1/(k(k+1)(k+2)) desde k=1 hasta n", "n·(n + 3)/(4·(n + 1)·(n + 2))"),
])
def test_sumas_que_se_cancelan(pide, dice):
    from fractions import Fraction

    g, r = _pide(pide)
    assert g.op == "serie" and r.rows[0]["text"] == dice and r.seal["id"] == "ok"
    termino = eval("lambda k: Fraction(1) / (" + re.search(r"1/\((.*)\) de", pide)[1].replace("k(", "k*(").replace(")(", ")*(").replace("2k", "2*k") + ")", {"Fraction": Fraction})
    cerrada = eval("lambda n: " + dice.replace("·", "*").replace("n/", "Fraction(n)/").replace("n*(", "Fraction(n)*(", 1), {"Fraction": Fraction})
    assert all(sum(termino(k) for k in range(1, n + 1)) == cerrada(n) for n in range(1, 30))


def test_la_armonica_no_tiene_formula():
    with pytest.raises(AcademicCoreError):
        _pide("suma de 1/k desde k=1 hasta n")
