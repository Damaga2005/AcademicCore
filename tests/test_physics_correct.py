# SPDX-License-Identifier: MIT
"""«Corrige tu desarrollo» (``application/physics_correct``): lo escrito con los nombres que enseña la app."""

from __future__ import annotations

from collections import Counter

import pytest

from academic_core.application import physics_catalog as K
from academic_core.application import physics_correct as X
from academic_core.application import physics_desk as P

SLOPE, THROW = ("despeje_de_formulas", "subir_por_un_plano"), ("calculadora_cinematica_mru_mrua_parabolico", "tiro_parabolico")


@pytest.fixture(scope="module")
def solved():
    seen = {}

    def get(of):
        if of not in seen:
            seen[of] = P.solve(of[0], P.datos(*of), of[1])
        return seen[of]
    return get


def _one(s, text):
    line, = X.check(s, text).lines
    return line["kind"], line["why"]


@pytest.mark.parametrize("text", [
    "N = m g cos α = 84,87 N", "N = 10·9,8·cos(30) = 84,87 N", "N = 10·9,8·cos 30° = 84,87 N", "Fuerza normal = 84,87 N", "Fr = 0,2·84,87 = 16,97 N", "Fuerza de rozamiento = 16,97 N",
    "F = 98·sen(30)+16,97 = 65,97 N", "W = 65,97·4 = 0,2639 kJ", "h = 4·sen 30 = 2 m", "h = 200 cm", "L = 4 m", "μ = 0,2"])
def test_what_is_right_is_right(solved, text):
    assert _one(solved(SLOPE), text) == ("ok", "")


@pytest.mark.parametrize(("text", "why"), [
    ("N = 10·9,8·cos(30) = 80 N", "Error de cálculo: lo que has escrito da 84,87, no 80"), ("h = 4·cos(30) = 3,46 m", "Has cambiado el seno por el coseno"), ("m = 12 kg", "No coincide con el dato del enunciado: es 10"),
    ("W = 263,9 m", "la unidad no: va en J")])
def test_what_is_wrong_says_why(solved, text, why):
    kind, said = _one(solved(SLOPE), text)
    assert kind == "bad" and why in said


def test_a_good_number_from_a_bad_sum_is_told(solved):
    kind, said = _one(solved(SLOPE), "h = 4·cos(30) = 2 m")
    assert kind == "ok" and "da 3,4641" in said


def test_your_own_steps_count(solved):
    assert _one(solved(SLOPE), "p = 3·sen(30) = 1,5")[0] == "own"


def test_the_engine_never_shows_its_inner_names(solved):
    names = [x["name"] for x in X.check(solved(SLOPE), "").steps]
    assert names == ["N", "Fᵣ", "F", "h", "W"]                  # el orden del desarrollo que se enseña, y sin variables del programa


def test_hints_go_step_by_step(solved):
    s = solved(SLOPE)
    text = "N = 84,87 N"
    one, two, three = (X.check(s, text, n) for n in (1, 2, 3))
    assert (one.hint, one.tex) == ("Calcula Fᵣ.", "") and two.tex and "Da" not in two.hint and "16,9741 N" in three.hint
    assert X.check(s, "Fr = 20 N\nN = 84,87 N", 1).hint == "Calcula Fᵣ."      # lo que está mal va antes que lo que falta
    assert X.check(s, "N=84,87\nFr=16,97\nF=65,97\nh=2\nW=263,9", 1).hint.startswith("No queda")


def test_the_verdict(solved):
    s = solved(SLOPE)
    assert X.check(s, "N = 84,87 N").verdict[0] == "ok" and "No has calculado" in X.check(s, "N = 84,87 N").summary
    assert X.check(s, "N = 84,87 N\nh = 3 m").verdict[0] == "warn" and X.check(s, "h = 3 m").verdict[0] == "bad"
    assert X.check(s, "hola que tal").verdict[0] == "warn" and X.check(s, "").verdict == ("", "")


def test_the_template_uses_the_names_on_screen(solved):
    s = solved(THROW)
    lines = X.template(s).splitlines()
    assert "Altura máxima = " in lines and all(r["kind"] != "bad" for r in X.check(s, "\n".join(lines)).lines)


@pytest.mark.parametrize("text", ["=", "====", "a=b=c", "x" * 400, "🙂 = 3", "N = (((", "N = 1/0", "N = 9^9^9^9", "\n\n", "N = 10·9,8·cos(30", "= 3", "sen = sen"])
def test_nonsense_never_breaks(solved, text):
    X.check(solved(SLOPE), text, 2)


@pytest.mark.parametrize("by", ["symbol", "name"])
def test_it_understands_its_own_results(by):
    """Cada resultado de cada problema, escrito como lo enseña la pantalla. Medido antes del arreglo: se entendía uno de cada cuatro."""
    count, wrong = Counter(), []
    for op in K.TITLES:
        for case in dict(P.casos(op)) or [""]:
            s = P.solve(op, P.datos(op, case), case)
            rows = [r for r in s.rows if r.value is not None][:25]
            if rows:
                text = "\n".join(f"{r.symbol if by == 'symbol' and r.symbol[:1].isalpha() else r.name} = {P.with_unit(r.text, r.unit)}" for r in rows)
                for line in X.check(s, text).lines:
                    count[line["kind"]] += 1
                    if line["kind"] == "bad":
                        wrong.append((op, case, line["before"] + line["marked"] + line["after"]))
    # los que quedan: «r = a» tiene su propio «=», y «Velocidad» a secas cuando hay dos secciones, o dos temperaturas
    assert len(wrong) <= 5, wrong
    assert count["ok"] >= 0.99 * count.total(), count
