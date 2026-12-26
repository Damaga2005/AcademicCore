# SPDX-License-Identifier: MIT
"""Dominios e inecuaciones con varios periodos a la vez, contra un evaluador ajeno al motor.

Antes de reescribirlo, de 120 dominios al azar (semilla 1) 71 estaban mal, y de 120 inecuaciones, 10.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction as F

import pytest

from academic_core.application import math_solver as M
from academic_core.domain.circuits.mathlab import dominio as DD
from academic_core.domain.circuits.mathlab import inequaciones_resolucion as IR
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import AcademicCoreError

_TRIG = ["sin({a}*x)", "cos({a}*x)", "tan({a}*x)", "sin({a}*x)+1", "cos({a}*x)-1", "2*sin({a}*x)-1", "cot({a}*x)", "sec({a}*x)", "csc({a}*x)"]
_FORMAS = ["({a})/({b})", "({a})*({c})/({b})", "{a}+1/({b})", "sqrt({a})+({b})", "ln({a})+({b})", "({a})/({b})+{c}", "sqrt({a})/({b})", "{a}*({b})"]


def _existe(e, x, mp) -> bool:
    """¿Existe la función en x? A 40 cifras, y un divisor por debajo de 1e-25 cuenta como cero."""
    def valor(k):
        n = type(k).__name__
        if n == "Num":
            return mp.mpf(k.value.numerator) / k.value.denominator
        if n == "Sym":
            return x
        if n == "Neg":
            return -valor(k.arg)
        if n in ("Add", "Sub", "Mul"):
            a, b = valor(k.left), valor(k.right)
            return a + b if n == "Add" else a - b if n == "Sub" else a * b
        if n == "Div":
            a, b = valor(k.left), valor(k.right)
            return a / _no_cero(b)
        if n == "Root":
            a = valor(k.radicand)
            if a < -1e-25:
                raise ZeroDivisionError
            return mp.sqrt(max(a, 0))
        a = valor(k.args[0])
        if k.name in ("tan", "sec"):
            c = _no_cero(mp.cos(a))
            return (mp.sin(a) if k.name == "tan" else 1) / c
        if k.name in ("cot", "csc"):
            s = _no_cero(mp.sin(a))
            return (mp.cos(a) if k.name == "cot" else 1) / s
        if k.name == "ln":
            if a < 1e-25:
                raise ZeroDivisionError
            return mp.log(a)
        return getattr(mp, k.name)(a)

    def _no_cero(b):
        if abs(b) < 1e-25:
            raise ZeroDivisionError
        return b
    try:
        valor(e)
        return True
    except ZeroDivisionError:
        return False


@pytest.mark.parametrize("semilla", [1, 2])
def test_dominios_al_azar_contra_el_evaluador(semilla):
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    rng = random.Random(semilla)
    malos, probados = [], 0
    for _ in range(40):
        a, b, c = (rng.choice(_TRIG).format(a=rng.choice([1, 1, 2, 2, 3, "1/2"])) for _ in range(3))
        f = rng.choice(_FORMAS).format(a=a, b=b, c=c)
        e = mx.parse(f)
        try:
            d = IR.dominio(e, "x")
        except AcademicCoreError:
            continue
        probados += 1
        for k in range(-60, 61):
            for q in (F(k, 12), F(k, 12) + F(1, 31)):
                if d.contiene(DD.punto_pi(q)) != _existe(e, mp.mpf(q.numerator) / q.denominator * mp.pi, mp):
                    malos.append((f, str(q)))
    assert not malos, malos[:5]
    assert probados >= 30                                                                      # que no pase por no contestar


def test_inecuaciones_al_azar_contra_el_evaluador():
    rng = random.Random(1)
    malos, probados = [], 0
    for _ in range(60):
        a, b = (rng.choice(["1/2", "1/3", "1", "2", "3", "2/3"]) for _ in range(2))
        f = rng.choice(["sin({a}*x)", "cos({a}*x)", "tan({a}*x)", "sin({a}*x)+cos({a}*x)", "sin({a}*x)*cos({b}*x)", "sin({a}*x)+sin({b}*x)", "cos({a}*x)^2",
                        "sin({a}*x)/cos({b}*x)"]).format(a=a, b=b)
        c, op = rng.choice(["0", "1", "-1", "1/2", "-1/2", "sqrt(3)/2", "1/3"]), rng.choice([">", ">=", "<", "<="])
        try:
            s = IR.resolver_inequidad(f"{f} {op} {c}", "x")
        except AcademicCoreError:
            continue                                                                           # el motor dice que no sabe; la operación pasa al camino numérico, avisando
        probados += 1
        tramos = [(-math.inf if j.izq is None else j.izq.valor() / math.pi, math.inf if j.der is None else j.der.valor() / math.pi) for j in s.conjunto.intervalos]
        e, periodo = mx.parse(f"{f}-({c})"), float(s.periodo)
        for k in range(200):
            x = k * 12 / 200 + 0.00713
            v = mx.valor_real(e, {"x": x * math.pi})
            if v is None or abs(v) < 1e-6 or abs(v) > 1e6:
                continue
            if any(i < x % periodo < d for i, d in tramos) != ((v > 0) if op[0] == ">" else v < 0):
                malos.append((f, op, c, round(x, 3)))
                break
    assert not malos, malos[:5]
    assert probados >= 30


def test_extremos_iguales_uno_abierto():
    """(0, 1) ∩ [0, 1] no contiene el 0."""
    d = IR.dominio(mx.parse("sqrt(sin(x))/sin(x)"), "x")
    assert not d.contiene(DD.punto_pi(F(0))) and d.contiene(DD.punto_pi(F(1, 2))) and not d.contiene(DD.punto_pi(F(1)))


def test_una_condicion_que_se_repite_y_otra_que_no():
    d = IR.dominio(mx.parse("sqrt(x)/sin(x)"), "x")
    assert "y además" in d.texto()
    assert d.contiene(DD.punto_pi(F(1, 2))) and d.contiene(DD.punto_pi(F(5, 2)))
    assert not d.contiene(DD.punto_pi(F(-1, 2))) and not d.contiene(DD.punto_pi(F(7)))


def test_lo_que_no_se_sabe_decir_se_rechaza():
    with pytest.raises(AcademicCoreError):
        IR.dominio(mx.parse("1/sin(pi*x)"), "x")


@pytest.mark.parametrize("f, periodo, ceros", [
    ("sin(pi*x)", "2   frecuencia: 0,5", "0, 1   (y se repiten cada 2)"),
    ("cos(pi*n/4)", "8   frecuencia: 0,125", "2, 6   (y se repiten cada 8)"),
    ("sin(2*t)", "pi   frecuencia: 0,31831", "0, 1/2·π   (y se repiten cada pi)"),
])
def test_caracteristicas_con_pi_por_dentro_o_con_otra_letra(f, periodo, ceros):
    s = M.solve("caracteristicas", {"f": f})
    filas = {r["label"]: r["text"] for r in s.rows}
    assert s.seal["id"] == "ok" and filas["Periodo"] == periodo and filas["Ceros"] == ceros
