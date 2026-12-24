"""Lo que cae lejos de la ventana de búsqueda, y las inecuaciones cuyos bordes llevan π."""

from __future__ import annotations

import math
import random
import re

import pytest

from academic_core.application import math_solver
from academic_core.domain.circuits.mathlab import inequaciones_resolucion, mvexpr_parser, raices, raices_lejanas


def _inequality(text: str):
    s = math_solver.solve("resolver_inequidad", {"inequacion": text})
    return [r["text"] for r in s.rows], s.seal["id"]


@pytest.mark.parametrize("text, expected", [
    ("abs(x-100)<pi", "(-π + 100, π + 100)"),                                # salía ∅, «verificado»
    ("(x-pi)/(x-100*pi)<0", "(π, 100·π)"),                                   # salía (π, +∞), «verificado»
    ("abs(x-100)<sqrt(2)", "(-√2 + 100, √2 + 100)"),
    ("1/(x-100*pi)>0", "(100·π, +∞)"),
    ("(x-pi)^2>0", "(−∞, π) ∪ (π, +∞)"),
])
def test_the_ends_have_pi(text, expected):
    assert _inequality(text) == ([expected], "ok")


def test_far_ends_found_but_not_proved():
    (text,), seal = _inequality("ln(x+1)>5+x/1000")
    assert re.fullmatch(r"\(≈175,96\d+, ≈3010,04\d+\)", text) and seal == "warn"


def test_with_the_lambert_function():
    (text,), seal = _inequality("ln(x)>5+x/1000")
    assert "W(" in text and "≈ 177,183" in text and "≈ 3009,544" in text and seal == "ok"


@pytest.mark.parametrize("text, expected", [
    ("1/(x-7*pi)", "(-∞, 7·π) ∪ (7·π, ∞)"), ("1/(x+pi)", "(-∞, -π) ∪ (-π, ∞)"), ("1/(x-2*pi)", "(-∞, 2·π) ∪ (2·π, ∞)"),
])
def test_one_hole_is_not_folded(text, expected):
    """El hueco de 1/(x + π) está en −π; se contestaba π."""
    assert inequaciones_resolucion.dominio(mvexpr_parser.parse(text)).texto() == expected


@pytest.mark.parametrize("text, roots", [
    ("x*ln(x)-1000", [190.490600549]), ("exp(x)-x-10^30", [69.0775527898]), ("sqrt(x)+x-100*pi", [296.927675883]),
    ("ln(x)-5-x/1000", [177.182979161, 3009.54377723]), ("atan(x)-x/1000", [-1570.15944889, 0, 1570.15944889]),
])
def test_beyond_the_window(text, roots):
    found = [r.x for r in raices.ceros(mvexpr_parser.parse(text), "x").raices]
    assert found == pytest.approx(roots, rel=1e-9, abs=1e-9)


@pytest.mark.parametrize("text", ["sqrt(x^2+1)-x", "exp(-x)", "ln(x+1)-ln(x)", "1/(x-300)", "x+sin(x)-300", "atan(x)-pi/2"])
def test_nothing_made_up(text):
    """El redondeo, los saltos y lo que tiende a 0 no son soluciones; con un seno no se busca lejos."""
    assert raices_lejanas.cambios(mvexpr_parser.parse(text), "x", 50.0) == []


def test_at_random():
    """Se plantan los bordes, cerca y lejos, y se mira el signo en puntos de los dos lados."""
    rng = random.Random(41)
    consts = [("pi", math.pi), ("e", math.e), ("sqrt(2)", math.sqrt(2)), ("ln(3)", math.log(3))]
    for _ in range(12):
        (na, a), (nb, b) = rng.sample(consts, 2)
        ka, kb = rng.choice((1, -2, 30, 100)), rng.choice((-1, 3, -70, 45))
        kind = rng.choice(("*", "/"))
        (text,), seal = _inequality(f"(x-({ka})*{na}){kind}(x-({kb})*{nb})<0")
        lo, hi = sorted((ka * a, kb * b))
        assert seal == "ok", text
        ends = [_number(t) for t in text[1:-1].split(", ")]
        assert ends == pytest.approx([lo, hi]), text


def _number(text: str) -> float:
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales

    plain = text.replace("·", "*").replace("π", "pi").replace("√2", "sqrt(2)").replace("−", "-")
    return float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(plain), {}))
