# SPDX-License-Identifier: MIT
"""Un seno, coseno o tangente multiplicado o dividido por otra cosa: qué k valen, y qué se quita."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import ecuacion_producto as EP
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace


@pytest.mark.parametrize("text,rows", [
    ("sin(x)/x", ["x = π·k,  k ∈ ℤ,  k ≠ 0"]),                                  # daba 30 valores, de −15π a 15π
    ("sin(x)/(x-pi)", ["x = π·k,  k ∈ ℤ,  k ≠ 1"]),
    ("sin(pi*x)/(x^2-4)", ["x = k,  k ∈ ℤ,  k ≠ −2, 2"]),
    ("sqrt(x)*sin(x)", ["x = π·k,  k ∈ ℤ,  k ≥ 0"]),                            # el 0, donde la raíz empieza, vale
    ("ln(x)*cos(x)", ["x = 1", "x = 1/2·π + π·k,  k ∈ ℤ,  k ≥ 0"]),
    ("sin(2*x)*sqrt(3-x)", ["x = 3", "x = 1/2·π·k,  k ∈ ℤ,  k ≤ 1"]),
    ("sin(x)*ln(x)", ["x = 1", "x = π·k,  k ∈ ℤ,  k ≥ 1"]),                     # el 0, no: ln 0 no existe
    ("sin(x)*ln(x^2-400)", ["x = -√401", "x = √401", "x = π·k,  k ∈ ℤ,  k ≤ −7 o k ≥ 7"]),
    ("cos(x)*sqrt(4-x^2)", ["x = -2", "x = -1/2·π", "x = 1/2·π", "x = 2"]),     # solo quedan unas pocas
    ("(x-1)*sin(x)/x", ["x = 1", "x = π·k,  k ∈ ℤ,  k ≠ 0"]),
    ("(e^x-1)*sin(x)", ["x = π·k,  k ∈ ℤ"]),                                    # e^x = 1 en 0, que ya está
    ("(sin(x)-3)/x", ["sin solución"]),
    ("sin(x)/sin(x/2)", ["x = π + 2·π·k,  k ∈ ℤ"]),                             # una sí y otra no
    ("tan(x)*(1+sin(x))*abs(x)", ["x = π·k,  k ∈ ℤ"]),                          # donde 1 + sen x = 0 no hay tangente, y se daban por buenas
    ("sin(2*x)*x/tan(x)", ["sin solución"]),
    ("(1+sin(x))/cos(x)", ["sin solución"]),
    ("tan(x)*sqrt(x-1)", ["x = 1", "x = π·k,  k ∈ ℤ,  k ≥ 1"]),
    ("(sin(x)-1/2)*cos(3*x)*x", ["x = 0", "x = 1/6·π + 1/3·π·k,  k ∈ ℤ"]),      # la primera está dentro de la segunda
    ("sin(3*x)*cos(x)/sin(x)", ["x = 1/3·π + π·k,  k ∈ ℤ", "x = 2/3·π + π·k,  k ∈ ℤ", "x = 1/2·π + π·k,  k ∈ ℤ"]),
])
def test_which_k_are_good(text, rows):
    r = EP.resolver(mx.parse(text), "x", Trace())
    assert r is not None and r.filas("x") == rows


@pytest.mark.parametrize("text", ["sin(sqrt(x))/x", "sin(pi*x)/sin(x)", "x^2-1", "sin(x)*x^x", "sin(x)*gamma(x)", "a*sin(x)/x", "sin(x)/x-1/2", "sin(x)*(x^5-x-1)", "sin(x)/(x-1000)"])
def test_what_is_not_sure_is_left_alone(text):
    assert EP.resolver(mx.parse(text), "x", Trace()) is None


#: (texto, dónde existe, dónde es cero) de cada factor, escrito aparte del motor
FACTORES = [("x", None, lambda x: x), ("(x-2)", None, lambda x: x - 2), ("(x^2-9)", None, lambda x: x * x - 9), ("(x+5)", None, lambda x: x + 5), ("e^x", None, math.exp),
            ("sqrt(x)", lambda x: x >= 0, lambda x: math.sqrt(x)), ("sqrt(7-x)", lambda x: x <= 7, lambda x: math.sqrt(7 - x)), ("ln(x+4)", lambda x: x > -4, lambda x: math.log(x + 4)), ("sqrt(x^2-16)", lambda x: x * x >= 16, lambda x: math.sqrt(x * x - 16))]
ONDAS = [("sin(x)", math.pi, 0.0), ("cos(x)", math.pi, math.pi / 2), ("sin(pi*x)", 1.0, 0.0), ("cos(2*x)", math.pi / 2, math.pi / 4), ("sin(x/2)", 2 * math.pi, 0.0)]


def test_against_factors_worked_out_by_hand():
    """Qué puntos de cada onda valen, decidido con funciones de Python y no con las del motor."""
    rng, seen = random.Random(31), 0
    for _ in range(70):
        onda, paso, base = rng.choice(ONDAS)
        up, down = rng.sample(FACTORES, 2)
        r = EP.resolver(mx.parse(f"{onda}*{up[0]}/{down[0]}"), "x", Trace())
        if r is None:
            continue
        seen += 1

        def existe(x, up=up, down=down):
            return all(d is None or d(x) for _t, d, _f in (up, down)) and abs(down[2](x)) > 1e-12
        want = {round(x, 6) for k in range(-40, 41) if abs(x := base + k * paso) <= 25 and existe(round(x, 12))}
        want |= {round(float(x), 6) for x in (0, 2, 3, -3, -5, 7, 4, -4) if (up[1] is None or up[1](x)) and up[2](x) == 0 and existe(x)}
        got = {round(mx.valor_real(c, {}), 6) for c in r.sueltas}
        for p in r.partes:
            b, s = mx.valor_real(p.familia.base, {}), mx.valor_real(p.familia.paso, {})
            got |= {round(b + k * s, 6) for k in range(-60, 61) if p.vale(k) and abs(b + k * s) <= 25}
        assert {x + 0.0 for x in got} == {x + 0.0 for x in want}, (onda, up[0], down[0])
    assert seen >= 60


def test_how_it_is_told():
    s = math_solver.solve("resolver", {"ecuacion": "sin(x)/x = 0"})
    assert s.seal["id"] == "ok" and s.rows[0]["tex"] == r"x = \pi k,\quad k \in \mathbb{Z},\ k \neq 0"
    assert [x["title"] for x in s.steps[:3]] == ["Un cociente es cero cuando lo es su numerador", "Se resuelve esa ecuación", "Se quitan los valores donde la ecuación no existe"]
    assert s.steps[2]["tex"].startswith(r"x \neq 0") and not s.notes
    far = math_solver.solve("resolver", {"ecuacion": "sin(x)*ln(x^2-400) = 0"})
    assert "−34 y 34" in far.steps[-1]["after"]             # hasta donde existe: entre −20 y 20 no había nada que mirar


def test_the_blind_search_does_not_see_what_does_not_exist():
    """e^x·ln(x) en −20 es un complejo con la parte imaginaria minúscula, y pasaba por real: salían ceros en −7π, −6π…"""
    from academic_core.domain.circuits.mathlab import precondiciones_barrow as K

    assert min(K.ceros_numericos(mx.parse("sin(x)*e^x/ln(x)"), "x", -23.0, 23.0)) > -1e-6
    assert mx.valor_real(mx.parse("sqrt(x)*sqrt(x)"), {"x": -4.0}) is None and mx.valor_real(mx.parse("sqrt(x^2)"), {"x": -4.0}) == 4
    s = math_solver.solve("resolver", {"ecuacion": "sin(x)*e^x/ln(x) = 0"})
    assert [r["text"] for r in s.rows] == ["x = π·k,  k ∈ ℤ,  k ≥ 1"]
