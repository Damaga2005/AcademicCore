# SPDX-License-Identifier: MIT
"""Recuentos, datos y figuras dichos en una frase corta, y las fracciones de polinomios que se simplifican.

Lo que se espera está contado a mano, o con la biblioteca estándar, sin llamar al motor.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction
from itertools import permutations
from statistics import NormalDist

import pytest

from academic_core.application import math_solver
from academic_core.application.math_detect import detect


def _rows(text: str) -> dict[str, str]:
    g = detect(text)[0]
    s = math_solver.solve(g.op, g.entry)
    assert s.seal["id"] == "ok"
    return {r["label"]: r["text"] for r in s.rows}


@pytest.mark.parametrize(("text", "count"), [
    ("¿Cuántos comités de 3 hombres y 2 mujeres se pueden formar con 7 hombres y 5 mujeres?", math.comb(7, 3) * math.comb(5, 2)),
    ("En una clase hay 10 chicos y 12 chicas. ¿Cuántos grupos de 2 chicos y 3 chicas se pueden formar?", math.comb(10, 2) * math.comb(12, 3)),
    ("¿De cuántas formas se puede elegir un equipo de 2 chicos y 3 chicas entre 6 chicos y 8 chicas?", math.comb(6, 2) * math.comb(8, 3)),
    ("¿Cuántas palabras distintas se pueden formar con las letras de CASA?", len(set(permutations("CASA")))),
])
def test_recuentos(text, count):
    assert _rows(text)[""] == str(count)


@pytest.mark.parametrize(("text", "p"), [
    ("Se saca una carta de una baraja española. Probabilidad de que sea de oros y no sea figura", Fraction(7, 40)),
    ("Probabilidad de que una carta de una baraja francesa no sea ni corazones ni figura", Fraction(30, 52)),
])
def test_una_carta_que_no_sea_algo(text, p):
    assert str(p) in _rows(text).values()


def test_valores_que_aparecen_unas_veces():
    data = [4] * 2 + [5] * 6 + [6] * 8 + [7] * 3 + [8]
    rows = _rows("Las notas 4, 5, 6, 7 y 8 aparecen 2, 6, 8, 3 y 1 veces. Calcula la media y la desviación típica")
    assert rows["n"] == "20" and rows["Media"] == str(Fraction(sum(data), 20)) and rows["Moda"] == "6"


def test_una_encuesta():
    low, high = (float(x.replace(",", ".")) for x in _rows("Una encuesta a 400 personas da una proporción de 0,45. Halla el intervalo de confianza al 95 %")["Intervalo"].split("; "))
    half = NormalDist().inv_cdf(0.975) * math.sqrt(0.45 * 0.55 / 400)
    assert (low, high) == (pytest.approx(0.45 - half, abs=1e-8), pytest.approx(0.45 + half, abs=1e-8))


def test_un_triangulo_con_sus_letras():
    g = detect("Un triángulo tiene lados a=5, b=7 y el ángulo C=60°. Calcula el lado c")[0]
    c = next(r["text"] for r in math_solver.solve(g.op, g.entry).rows if r["text"].startswith("c = "))
    assert float(c[4:].replace(",", ".")) == pytest.approx(math.sqrt(39), abs=1e-3)


@pytest.mark.parametrize("text", [
    "Calcula el volumen generado al girar y=x^2 entre 0 y 2 alrededor del eje X",
    "Calcula el volumen del cuerpo que se genera al girar y=x^2 alrededor del eje X entre x=0 y x=2",
])
def test_el_volumen_de_lo_que_se_gira(text):
    assert "32/5*pi" in _rows(text)["Volumen"].replace("·", "*").replace("π", "pi")


@pytest.mark.parametrize(("text", "place"), [
    ("En una progresión geométrica a1=2 y r=3. ¿Qué término vale 486?", "6"),
    ("En una progresión aritmética a1=5 y d=3. ¿Qué lugar ocupa el 65?", "21"),
    ("En una progresión aritmética a1=5 y d=3. ¿Qué lugar ocupa el 66?", "ninguno: no es un término de esta progresión"),
    ("En una progresión geométrica a1=80 y r=1/2. ¿Qué término vale 5?", "5"),
])
def test_que_lugar_ocupa_un_valor(text, place):
    assert next(v for k, v in _rows(text).items() if k.startswith("El lugar de")) == place


@pytest.mark.parametrize("text", [
    "¿Cuántos comités de al menos 3 hombres se pueden formar con 7 hombres y 5 mujeres?",
    "¿Cuántos comités de 8 hombres y 2 mujeres se pueden formar con 7 hombres y 5 mujeres?",
    "Las notas 4, 5 y 6 aparecen 2 y 6 veces. Calcula la media",
])
def test_lo_que_no_se_entiende_no_se_contesta(text):
    assert not detect(text)


# -- fracciones de polinomios
@pytest.mark.parametrize(("entry", "out"), [
    ("(x^2-4)/(x^2-4*x+4)", "(x + 2)/(x - 2)"),
    ("(2*x^2-8)/(x^2+4*x+4)", "2·(x - 2)/(x + 2)"),
    ("(x^3-1)/(x^2-1)", "(x² + x + 1)/(x + 1)"),
    ("(x/(x+1))/(x^2/(x^2-1))", "(x - 1)/x"),
    ("(x^2-y^2)/(x^2+2*x*y+y^2)", "(x - y)/(x + y)"),
    ("1/x+1/(x+1)", "(2·x + 1)/(x·(x + 1))"),
    ("(x^2-1)/(x^2+2*x+1)-1", "-2/(x + 1)"),
    ("(x+1)^10/(x+1)^8", "x² + 2·x + 1"),
])
def test_una_fraccion_se_queda_sin_factores_comunes(entry, out):
    s = math_solver.solve("simplificar", entry)
    assert [r["text"] for r in s.rows] == [out] and s.seal["id"] == "ok"


def test_lo_que_no_tiene_factores_comunes_no_se_toca():
    for entry in ("(x^2+1)/(x-1)", "x+1/x", "sin(x)/x+cos(x)/x^2"):
        s = math_solver.solve("simplificar", entry)
        assert s.rows[0]["text"].replace("sen", "sin").replace("·", "*").replace("²", "^2").replace(" ", "") == entry


def test_se_dice_donde_vale_si_se_ha_quitado_un_factor():
    s = math_solver.solve("simplificar", "(x^2+x)/(x^2-1)")
    assert any("(-1, 1)" in n for n in s.notes)              # en x = −1 la original no existe


def test_vale_lo_mismo_en_fracciones_al_azar():
    """Cocientes con un factor común puesto a propósito: el resultado vale lo mismo en varios puntos y ya no lo lleva."""
    rnd = random.Random(79)
    for _ in range(25):
        a, b, c = rnd.sample(range(-6, 7), 3)
        k = rnd.randint(1, 4)
        top, bottom = (k, -k * (a + b), k * a * b), (1, -(a + c), a * c)
        entry = "({}*x^2+({})*x+({}))/({}*x^2+({})*x+({}))".format(*top, *bottom)
        s = math_solver.solve("simplificar", entry)
        out = s.rows[0]["text"].replace("·", "*").replace("²", "**2")
        assert "**2" not in out, entry
        for x in (Fraction(13, 2), Fraction(-29, 3), Fraction(41, 5)):
            assert eval(out, {"x": x}) == k * (x - b) / (x - c), entry  # noqa: S307 - texto que ha escrito el motor
