# SPDX-License-Identifier: MIT
"""Cantidades que cambian a la vez, con las cuentas hechas a mano en cada caso."""

from __future__ import annotations

import math

import pytest

from academic_core.application import math_solver
from academic_core.application.math_detect import detect

BALL = {"V": "4/3*pi*r^3", "S": "4*pi*r^2", "d": "2*r"}


def _solve(**e):
    s = math_solver.solve("derivar", {"calculo": "ritmos"} | e)
    assert s.seal["id"] == "ok"
    return {r["label"]: r["text"] for r in s.rows}


def _say(phrase: str):
    g = detect(phrase)
    assert g, phrase
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok"
    return [r["text"] for r in s.rows]


def _number(text: str) -> float:
    return float(text.split("≈")[-1].split()[0].replace(",", ".").replace("−", "-"))


# V′ = 4πr²·r′;  y·y′ = −x·x′;  V = π/12·h³ → V′ = π/4·h²·h′;  s = 1,8/4,2·x
@pytest.mark.parametrize(("phrase", "value", "unit"), [
    ("Una bola de nieve se derrite de forma que su volumen baja 2 cm³ por minuto. ¿A qué velocidad baja el radio cuando mide 5 cm?", -2 / (4 * math.pi * 25), "cm/min"),
    ("Un globo esférico se infla a 100 cm³/s. ¿A qué velocidad crece el radio cuando el diámetro es 50 cm?", 100 / (4 * math.pi * 625), "cm/s"),
    ("Un globo esférico se infla a razón de 2 litros por segundo. ¿A qué velocidad crece su superficie cuando el radio es 20 cm?", 2 * 2000 / 20, "cm²/s"),
    ("El radio de un círculo crece a 2 cm/s. ¿A qué ritmo crece el área cuando el radio es 5 cm?", 20 * math.pi, "cm²/s"),
    ("Una escalera de 5 m apoyada en una pared resbala. Su pie se aleja a 0,5 m/s. ¿A qué velocidad baja la parte de arriba cuando el pie está a 3 m?", -3 * 0.5 / 4, "m/s"),
    ("Una escalera de 5 m está apoyada en una pared. El pie se aleja de la pared a 50 cm/s. ¿Con qué rapidez baja el extremo superior cuando el pie está a 3 m de la pared?", -0.375, "m/s"),
    ("Un depósito cónico de 2 m de radio y 4 m de altura se llena a 2 m³/min. ¿A qué velocidad sube el nivel cuando el agua tiene 3 m de altura?", 2 / (math.pi / 4 * 9), "m/min"),
    ("Un depósito cilíndrico de radio 2 m se llena a 500 litros por minuto. ¿A qué velocidad sube el nivel del agua?", 0.5 / (4 * math.pi), "m/min"),
    ("Una persona de 1,8 m se aleja a 1,5 m/s de una farola de 6 m. ¿A qué velocidad crece su sombra?", 1.5 * 1.8 / 4.2, "m/s"),
    ("La arista de un cubo crece a 3 cm/s. ¿A qué velocidad crece el volumen cuando la arista mide 10 cm?", 3 * 100 * 3, "cm³/s"),
    ("El área de un cuadrado aumenta 6 cm² por segundo. ¿A qué velocidad aumenta el lado cuando mide 4 cm?", 6 / 8, "cm/s"),
])
def test_dicho_con_palabras(phrase, value, unit):
    first = _say(phrase)[0]
    assert _number(first) == pytest.approx(value, rel=1e-5)
    assert first.endswith(" " + unit)


def test_el_momento_se_puede_dar_con_otra_cantidad():
    # V = 36π → r = 3; d′ = 2·100/(4π·9) = 50/(9π)
    rows = _solve(var="r", magnitudes=BALL, sabe="V", ritmo="100", ahora={"V": "36*pi"}, pide="d")
    assert rows["d′"].startswith("50/(9·π)") and rows["En ese momento, r"] == "3"
    # V = 100 → r = ∛(75/π), sin forma corta: solo el número
    rows = _solve(var="r", magnitudes=BALL, sabe="V", ritmo="100", ahora={"V": "100"}, pide="d")
    r = (75 / math.pi) ** (1 / 3)
    assert _number(rows["d′"]) == pytest.approx(200 / (4 * math.pi * r * r), rel=1e-5) and "raiz" not in str(rows)


@pytest.mark.parametrize("entry", [
    {"var": "r", "magnitudes": BALL, "sabe": "V", "ritmo": "100", "pide": "r"},                                   # falta el momento
    {"var": "r", "magnitudes": BALL, "sabe": "V", "ritmo": "100", "ahora": {"r": "-5"}, "pide": "r"},
    {"var": "r", "magnitudes": BALL, "sabe": "V", "ritmo": "100", "ahora": {"r": "0"}, "pide": "r"},
    {"var": "r", "magnitudes": BALL, "sabe": "Q", "ritmo": "100", "ahora": {"r": "5"}, "pide": "r"},
    {"var": "x", "magnitudes": {"y": "sqrt(25-x^2)"}, "sabe": "x", "ritmo": "1", "ahora": {"x": "6"}, "pide": "y"},     # el pie, más lejos que la escalera
    {"var": "x", "magnitudes": {"y": "a*x^2"}, "sabe": "x", "ritmo": "1", "ahora": {"x": "6"}, "pide": "y"},
    {"var": "x", "magnitudes": {"y": "x^2+x"}, "sabe": "x", "ritmo": "1", "ahora": {"y": "6"}, "pide": "y"},            # no es k·xⁿ
    {"var": "r"},
])
def test_se_niega_sin_datos_o_con_datos_imposibles(entry):
    with pytest.raises(Exception, match=r"BAD_INPUT|DOMAIN|UNSUPPORTED"):
        s = math_solver.solve("derivar", {"calculo": "ritmos"} | entry)
        raise AssertionError(s.rows)


@pytest.mark.parametrize("phrase", [
    "Un globo esférico cambia a 100 cm³/s. ¿A qué velocidad cambia el radio cuando mide 5 cm?",            # ¿se infla o se desinfla?
    "Un globo se infla a 100 cm³/s. ¿A qué velocidad crece el radio?",                                       # ¿en qué momento?
    "Una escalera de 5 m resbala. Su pie se aleja a 0,5 m/s. ¿A qué velocidad baja la parte de arriba cuando el pie está a 6 m?",
    "Un depósito se llena a 2 m³/min. ¿A qué velocidad sube el nivel cuando el agua tiene 3 m de altura?",    # ¿qué forma tiene?
])
def test_no_se_inventa_lo_que_falta(phrase):
    assert detect(phrase) == []
