# SPDX-License-Identifier: MIT
"""Que no falten soluciones. Sustituir prueba que lo que se da cumple la ecuación, no que esté todo: aquí se compara
la respuesta con los cambios de signo de una malla fina de NumPy, que no usa el motor. No son problemas oficiales."""

from __future__ import annotations

import math
import random
import re

import numpy as np
import pytest

from academic_core.application import math_solver as M

NP = {"sin": np.sin, "cos": np.cos, "tan": np.tan, "exp": np.exp, "ln": np.log, "sinh": np.sinh, "pi": math.pi, "sqrt": np.sqrt}
PY = {"asin": math.asin, "acos": math.acos, "atan": math.atan, "pi": math.pi, "sqrt": math.sqrt}


def _filas(ecuacion: str) -> tuple[list[str], object]:
    r = M.solve("resolver", ecuacion)
    return [f["text"] for f in r.rows], r


def _valores(filas: list[str]) -> np.ndarray:
    """Los valores de cada fila; de una familia, con k de −60 a 60."""
    salida = []
    for fila in filas:
        t = re.sub(r",\s*k ∈ ℤ|\((?:error|raíz)[^)]*\)|^x\s*", "", fila).lstrip("=≈ ")
        t = re.sub(r"(\d),(\d)", r"\1.\2", t).replace("π", "pi").replace("·", "*").replace("arcsen", "asin").replace("arccos", "acos").replace("arctg", "atan").replace("arctan", "atan")
        t = re.sub(r"√(\w+)", r"sqrt(\1)", t).replace("√", "sqrt")
        for k in range(-60, 61) if re.search(r"\bk\b", t) else (0,):
            salida.append(eval(t, {"__builtins__": {}, "k": k, **PY}))  # noqa: S307 - texto del propio motor
    return np.array(salida or [1e9])


def _cruces(ecuacion: str, a: float = -9.7, b: float = 9.7) -> list[float]:
    izq, der = ecuacion.replace("^", "**").split("=")
    x = np.linspace(a, b, 40001)
    with np.errstate(all="ignore"):
        y = eval(f"({izq})-({der})", {"__builtins__": {}, "x": x, **NP}) + 0 * x  # noqa: S307
        i = np.where((y[:-1] * y[1:] < 0) & (np.abs(y[:-1]) < 3) & (np.abs(y[1:]) < 3))[0]     # en una asíntota es grande
    return [float((x[k] * y[k + 1] - x[k + 1] * y[k]) / (y[k + 1] - y[k])) for k in i]


def _faltan(ecuacion: str, filas: list[str]) -> list[float]:
    tengo = _valores(filas)
    return [c for c in _cruces(ecuacion) if np.min(np.abs(tengo - c)) > 1e-3]


@pytest.mark.parametrize("ecuacion,filas", [
    ("x*sin(x)=0", ["x = 0 + 2·π·k,  k ∈ ℤ", "x = π + 2·π·k,  k ∈ ℤ"]),                       # se quedaba en 0 y π + 2πk
    ("x*tan(x)=0", ["x = 0 + π·k,  k ∈ ℤ"]),                                                    # solo daba el 0
    ("x+sin(-2*x-1)*x=x", ["x = 0", "x = -1/2 + π·k,  k ∈ ℤ", "x = -1/2·π - 1/2 + π·k,  k ∈ ℤ"]),
    ("sin(-2*x)=1", ["x = -1/4·π + π·k,  k ∈ ℤ"]),
    ("sin(-x/3+1)=0", ["x = 3 + 6·π·k,  k ∈ ℤ", "x = 3 - 3·π + 6·π·k,  k ∈ ℤ"]),
    ("sin(pi*x)=0", ["x = 0 + 2·k,  k ∈ ℤ", "x = 1 + 2·k,  k ∈ ℤ"]),
    ("cos(2*pi*x)=1/2", ["x = 1/6 + k,  k ∈ ℤ", "x = -1/6 + k,  k ∈ ℤ"]),                     # daba error
    ("x^2*cos(x)=cos(x)", ["x = 1/2·π + 2·π·k,  k ∈ ℤ", "x = -1/2·π + 2·π·k,  k ∈ ℤ", "x = -1", "x = 1"])])
def test_las_familias_enteras(ecuacion, filas):
    dadas, r = _filas(ecuacion)
    assert dadas == filas and r.seal["id"] == "ok" and not _faltan(ecuacion, dadas)


def _al_azar(n: int, semilla: int) -> list[str]:
    R = random.Random(semilla)
    dentro = ["x", "2*x", "-x", "-2*x", "x/2", "3*x", "x+1", "2*x-1", "1-x", "x+pi/3", "2*(x-1)", "pi*x", "pi*x/2-1", "-x/3+1", "2*x-pi/4", "(x+1)/2"]

    def una() -> str:
        return f"{R.choice(['sin', 'cos', 'tan'])}({R.choice(dentro)})"
    formas = [lambda: f"{R.choice(['', '2*', '-3*'])}{una()}={R.choice(['0', '1', '1/2', '-1/2', 'sqrt(3)/2', '1/3'])}", lambda: f"{una()}*{una()}=0",
              lambda: f"({R.choice(['x', 'x-1', 'x^2-4', 'x^2+1', 'x-pi'])})*{una()}=0", lambda: (lambda u: f"{u}^2-{u}/2={R.choice(['0', '1'])}")(una()),
              lambda: f"{una()}={una()}"]
    return [R.choice(formas)() for _ in range(n)]


@pytest.mark.parametrize("semilla", range(4))
def test_al_azar_no_falta_ninguna(semilla):
    for ecuacion in _al_azar(30, semilla):
        filas, _r = _filas(ecuacion)
        assert not _faltan(ecuacion, filas), (ecuacion, filas)


@pytest.mark.parametrize("ecuacion", ["(tan(3*x)+exp(x-3))^3=2", "ln(x+1)-x^3-sinh(3*x+1)=x", "3/ln(2*x+2)=x"])
def test_junto_a_una_asintota(ecuacion):
    """A centésimas de una asíntota o del borde del dominio, donde la malla del motor no llegaba."""
    filas, r = _filas(ecuacion)
    assert not _faltan(ecuacion, filas) and "podría escaparse alguna" in " ".join(r.notes) and r.seal["id"] != "ok"


def test_lo_que_se_rechazaba():
    filas, _r = _filas("sinh(x-3)*cos(x)+x=0")              # el último decimal de x ya mueve la función en millones
    assert not _faltan("sinh(x-3)*cos(x)+x=0", filas) and len(filas) == 31
    assert _filas("x^-2-x-x^-2=x")[0] == ["sin solución"]   # al simplificar sale 0, que no es del dominio
    filas, r = _filas("sin(x^2)=0")                         # miles: las cien más cercanas a 0, y se dice
    assert len(filas) == 100 and "más cercanas a 0" in r.notes[1]
    assert np.allclose(sorted(_valores(filas) ** 2 / math.pi), np.round(sorted(_valores(filas) ** 2 / math.pi)), atol=1e-6)


def test_unas_exactas_y_otras_no():
    filas, r = _filas("cos(x)/2+2*tan(2*x)=-1/2")           # solo se enseñaba la exacta
    assert filas[0].startswith("x = π + 2") and len(filas) == 4 and not _faltan("cos(x)/2+2*tan(2*x)=-1/2", filas) and r.seal["id"] != "ok"


def test_si_un_caso_se_deja_una_no_se_da_por_verificada(monkeypatch):
    """La red de seguridad: con una familia quitada a mano, la respuesta pasa a la lista numérica."""
    from academic_core.domain.circuits.mathlab import ecuaciones_casos
    entera = ecuaciones_casos.resolver

    def coja(texto, var="x"):
        import dataclasses
        r = entera(texto, var)
        return dataclasses.replace(r, familias=r.familias[:1])
    monkeypatch.setattr(ecuaciones_casos, "resolver", coja)
    filas, r = _filas("sin(x)=1/2")
    assert r.seal["id"] != "ok" and not _faltan("sin(x)=1/2", filas)


def test_una_inecuacion_que_oscila_no_llega_a_infinito():
    """``sen(πx) > 0`` acababa en «(≈49, +∞)»; y una que sí acaba lo dice, con hasta dónde se ha mirado."""
    r = M.solve("resolver_inequidad", "x*sin(x)>0")
    assert "∞" not in r.rows[0]["text"] and r.rows[0]["text"].startswith("… ∪ ") and "(-π, 0) ∪ (0, π)" in r.rows[0]["text"] and "no son todos" in r.notes[0]
    assert "∞" not in M.solve("resolver_inequidad", "sin(pi*x)>0").rows[0]["text"]
    r = M.solve("resolver_inequidad", "10*sin(x)>x")
    assert "…" not in r.rows[0]["text"] and "más allá no está comprobado" in r.notes[0]
    r = M.solve("resolver_inequidad", "exp(-x)>sin(2*x-1)")    # cierta para todo x negativo: ese tramo no se quita
    assert r.rows[0]["text"].startswith("(−∞, ") and r.rows[0]["text"].endswith(" ∪ …")


def test_lo_que_daba_error():
    assert len(_filas("x-x^-1*x^-2=2")[0]) == 2             # Newton se iba a infinito: «cannot convert NaN»
    r = M.solve("resolver_inequidad", "tan(3*x+1)>=x")      # el dominio tiene noventa y tantos trozos
    assert r.rows[0]["text"].startswith("… ∪ ") and r.rows[0]["text"].endswith(" ∪ …")
