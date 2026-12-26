# SPDX-License-Identifier: MIT
"""Discusión de sistemas lineales con parámetros, caso a caso. Los rangos los cuenta SymPy por su lado, con números y con los valores críticos."""

from __future__ import annotations

import random
import re

import pytest
import sympy as sp

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import discusion_sistemas
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def discute(M, b):
    casos, _n = discusion_sistemas.discute(M, b, None, Trace())
    return casos


def pide(texto: str) -> dict[str, str]:
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.seal["id"] == "ok"
    return {f["label"]: f["text"] for f in r.rows}


def _sy(e) -> sp.Expr:
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion

    return sp.sympify(mvexpr_presentacion.text(e).replace("^", "**").replace("λ", "la").replace("μ", "mu"))


SISTEMAS = {
    "dos por dos": ([["1", "a"], ["a", "1"]], ["1", "1"]), "tres por tres": ([["1", "1", "a"], ["1", "a", "1"], ["a", "1", "1"]], ["1", "a", "a^2"]),
    "sobran ecuaciones": ([["1", "1"], ["1", "a"], ["2", "1"]], ["1", "3", "a"]), "sobran y a veces hay": ([["1", "1"], ["1", "-1"], ["2", "a"]], ["2", "0", "4"]),
    "faltan ecuaciones": ([["a", "1", "1"], ["1", "a", "0"]], ["a", "0"]), "raices": ([["1", "a"], ["a", "5"]], ["1", "1"]), "homogeneo": ([["m", "1", "1"], ["1", "m", "1"], ["1", "1", "m"]], ["0", "0", "0"]),
    "nunca real": ([["1", "a"], ["-a", "1"]], ["1", "1"]), "con un cero": ([["a"]], ["1"]),
}


@pytest.mark.parametrize("cual", SISTEMAS)
def test_cada_caso_frente_a_sympy(cual):
    M, b = SISTEMAS[cual]
    A, B = sp.Matrix([[sp.sympify(v.replace("^", "**")) for v in f] for f in M]), sp.Matrix([sp.sympify(v.replace("^", "**")) for v in b])
    (p,) = (A.row_join(B)).free_symbols or {sp.Symbol("a")}
    casos = discute(M, b)
    criticos = [_sy(c.iguales[0][1]) for c in casos if c.iguales]
    otros = [sp.Rational(k, 3) for k in range(-20, 21) if all(sp.simplify(sp.Rational(k, 3) - c) != 0 for c in criticos)]
    for c in casos:
        for v in [_sy(c.iguales[0][1])] if c.iguales else otros:
            An, Bn = A.subs(p, v).applyfunc(sp.simplify), B.subs(p, v).applyfunc(sp.simplify)
            assert (An.rank(simplify=True), An.row_join(Bn).rank(simplify=True)) == (c.rango, c.ampliada), (cual, v)
            if c.solucion:
                x = sp.Matrix([_sy(e).subs(p, v) for e in c.solucion])
                assert (An * x - Bn).applyfunc(sp.simplify) == sp.zeros(len(b), 1)


def test_al_azar_no_falta_ningun_valor_critico():
    rng, a = random.Random(5), sp.Symbol("a")
    for _ in range(25):
        n = rng.choice((2, 3))
        M = [[rng.choice(["a", "1", "0", "2", "-1", "a+1", "a-2"]) for _ in range(n)] for _ in range(n)]
        b = [rng.choice(["a", "1", "0", "3"]) for _ in range(n)]
        if not any("a" in v for f in (*M, b) for v in f):
            continue
        A = sp.Matrix([[sp.sympify(v) for v in f] for f in M])
        try:
            casos = discute(M, b)
        except AcademicCoreError as exc:                    # raíces de grado 3 que no son racionales: se dice
            assert "no sé cuándo es 0" in str(exc)
            continue
        criticos = {sp.nsimplify(_sy(c.iguales[0][1])) for c in casos if c.iguales}
        d = sp.factor(A.det())
        if d != 0:
            assert {sp.simplify(r) for r in sp.solve(d, a) if r.is_real} <= {sp.simplify(c) for c in criticos}, (M, b)


def test_dos_parametros():
    filas = pide("discute según a y b el sistema ax+y=b, x+ay=1")
    assert [re.split(r" \(", v)[0] for v in filas.values()] == ["compatible determinado", "incompatible", "compatible indeterminado", "incompatible", "compatible indeterminado"]
    assert list(filas)[1:3] == ["Si a = -1 y b ≠ -1", "Si a = -1 y b = -1"]


@pytest.mark.parametrize("texto", ["discute x+ay=1, ax+y=1", "discute el sistema x+ay=1, ax+y=1 según los valores del parámetro real a", "para qué valores de a el sistema x+ay=1, ax+y=1 es compatible",
                                   "estudia el sistema según a: x+ay=1, ax+y=1"])
def test_maneras_de_pedirlo(texto):
    assert list(pide(texto)) == ["Si a ≠ -1 y a ≠ 1", "Si a = -1", "Si a = 1"]


def test_la_letra_del_enunciado_no_es_la_de_la_solucion():
    caso = pide("discute el sistema x+λy=1, λx+y=1 en función del parámetro λ")["Si λ = 1"]
    assert "λ" not in caso and "μ" in caso


def test_un_sistema_sin_la_palabra_sistema():
    assert pide("resuelve x+y=1, x-y=3") != {} and "x = 2" in str(math_solver.solve(*(lambda g: (g.op, g.entry))(math_detect.detect("resuelve x+y=1, x-y=3")[0])).rows)


def test_demasiadas_letras_se_dice():
    with pytest.raises(AcademicCoreError, match="varias letras"):
        discute([["1", "1", "1"], ["a", "b", "c"], ["a^2", "b^2", "c^2"]], ["1", "1", "1"])
