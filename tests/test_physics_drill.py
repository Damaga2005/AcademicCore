# SPDX-License-Identifier: MIT
"""UI-9: ejercicios de Física. Los datos los pone una lista de enunciados; la solución la da siempre el motor.

Las fórmulas de ``KNOWN`` están escritas a mano, sin pasar por el motor. No son problemas oficiales.
"""

from __future__ import annotations

import math

import pytest

from fisica_soluciones_a_mano import KNOWN, si

from academic_core.application import physics_desk as P
from academic_core.application import physics_drill as X
from academic_core.application.physics_drill_forms import FORMS, LEVELS, TOPICS
from academic_core.errors import AcademicCoreError, ValidationError

EVERY = [(t, lv, i) for (t, lv), forms in FORMS.items() for i in range(1, len(forms) + 1)]


def _find(op, asked, case=""):
    """El primer enunciado de esa operación."""
    for (topic, level), forms in FORMS.items():
        for i, f in enumerate(forms, 1):
            if f.op == op and f.asked == asked and (not case or f.case == case):
                return X.make(topic, level, i)
    raise LookupError(op, asked)


def test_every_topic_has_the_three_levels():
    assert set(FORMS) == {(t, lv) for t, _n in TOPICS for lv, _n in LEVELS}
    assert all(FORMS.values()) and len(EVERY) == 136


@pytest.mark.parametrize("topic, level, seed", EVERY)
def test_each_statement_is_solved_and_marked(topic, level, seed):
    d = X.make(topic, level, seed)
    assert "{" not in d.ask and "?" in d.ask and d.hints and d.write.endswith("tres cifras")
    solved = P.solve(d.op, d.entry, d.case)
    row = next(r for r in solved.rows if r.key == d.asked)
    assert solved.seal["id"] == "ok" and not row.given and row.value
    good = P.with_unit(row.text, row.unit)
    assert X.check(d, good).right and X.check(d, f"x = {good}").right
    three = P.shown(row.value, 3)
    assert X.check(d, three).right                          # con tres cifras basta
    wrong = X.check(d, P.shown(row.value * 1.37))
    assert not wrong.right and wrong.text and row.text not in wrong.text                # se explica sin descubrir la solución
    assert X.steps(d) and all(s["lines"] for s in X.steps(d)) and X.said(d).startswith(row.name)
    assert X.unpack(X.pack(d)) == d and X.make(topic, level, seed) == d


@pytest.mark.parametrize("topic, level, seed", EVERY)
def test_nothing_is_missing_from_the_statement(topic, level, seed):
    """Si un dato que no se dice cambiara el resultado, el ejercicio no se podría hacer."""
    d = X.make(topic, level, seed)
    told = {g["path"] for g in d.given} | {i.split("=")[0] for i in FORMS[topic, level][seed - 1].fixed.split()}
    good = next(r.value for r in P.solve(d.op, d.entry, d.case).rows if r.key == d.asked)
    silent = []
    for f in P.fields(d.op, d.entry, d.case):
        if f["kind"] != "num" or f["path"] in told:
            continue
        old = P.at(d.entry, f["path"])
        for new in ((old * 1.1 if isinstance(old, float) else old + 1) if old else 0.1,):
            try:
                row = next((r for r in P.solve(d.op, P.with_value(d.entry, f["path"], new), d.case).rows if r.key == d.asked), None)
            except AcademicCoreError:
                continue
            if row is None or row.value is None or not math.isclose(row.value, good, rel_tol=1e-6):
                silent.append(f["path"])
    assert [p for p in silent if p not in CONSTANTS] == []


#: constantes físicas que el motor deja cambiar: se saben o vienen en las tablas
CONSTANTS = {"g", "g_m_s2", "G"}


@pytest.mark.parametrize("topic, level", list(FORMS))
def test_the_engine_agrees_with_the_solution_by_hand(topic, level):
    """La fórmula de cada enunciado, escrita aparte, con seis juegos de datos. Tolerancia: redondeos de las constantes."""
    forms = FORMS[topic, level]
    assert len(KNOWN[topic, level]) == len(forms)
    for i, (form, solve) in enumerate(zip(forms, KNOWN[topic, level], strict=True)):
        for k in range(6):
            d = X.make(topic, level, i + 1 + k * len(forms))
            told, values = iter(d.given), []
            for spec in form.data.values():
                paths, unit, _choices = X._parts(spec)
                values.append(si(P.quantity([next(told) for _ in paths][-1]["text"], "", "x"), unit))
            row = X._solution(d)[1]
            assert si(row.value, row.unit) == pytest.approx(solve(*values), rel=1e-6), d.ask


def test_other_units_are_fine():
    d = next(X.make(t, lv, i) for t, lv, i in EVERY if X._solution(X.make(t, lv, i))[1].unit == "m/s")
    v = X._solution(d)[1].value
    assert X.check(d, f"{P.shown(v * 3.6)} km/h").right and X.shown(d, "36 km/h") == "10 m/s"
    with pytest.raises(ValidationError):
        X.check(d, "3 kg")
    for bad in ("", "rápido", "1e999"):
        with pytest.raises(ValidationError):
            X.check(d, bad)


def test_it_says_what_may_have_gone_wrong():
    seen = set()
    for t, lv, i in EVERY:
        d = X.make(t, lv, i)
        v = X._solution(d)[1].value
        assert X.check(d, P.shown(-v)).text == X.SIGN
        for g in d.given:
            if g["unit"] and g["unit"] != g["own"] and (got := X._other(d, g, P.quantity(g["text"], "", "x"))) and not X._near(got, v) and not X._near(-got, v):
                assert X.check(d, P.shown(got)).text.startswith("Parece que no has pasado")
                seen.add("unidad")
            if g["own"] == "°" and (got := X._other(d, g, 90 - P.quantity(g["text"], "", "x"))) and not X._near(got, v) and X.check(d, P.shown(got)).text.startswith("Revisa el ángulo"):
                seen.add("ángulo")
        text = X.check(d, P.shown(v * 1000)).text
        seen |= {"mil"} if "factor 1000" in text else set()
    assert seen == {"unidad", "ángulo", "mil"}


def test_unknown_topics_are_refused():
    with pytest.raises(ValidationError):
        X.make("magia", "facil", 1)
