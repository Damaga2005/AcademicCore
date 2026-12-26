# SPDX-License-Identifier: MIT
"""El circuito de cada ejercicio generado: que sea el del enunciado (lo resuelve Resolver y sale la clave), que se vea y que se abra."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_exercise_catalogue import bank, topics  # noqa: E402
from test_qml_practice import _all, _ctx, _nav  # noqa: E402
from test_qml_subjects import SID, _alive, _click, _named, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_desk as D  # noqa: E402
from academic_core.application import circuit_sketch as K  # noqa: E402
from academic_core.application.circuits_exercises import CircuitExercisesService  # noqa: E402
from academic_core.application.exercise_circuit import Figure, figure  # noqa: E402
from academic_core.ui import state_store  # noqa: E402
from academic_core.ui.qml_errors import ErrorsBridge  # noqa: E402
from academic_core.ui.qml_exercises import TOOL_OF, ExercisesBridge  # noqa: E402

S = CircuitExercisesService()
DRAWN = {"bjt-polarizacion", "diodo-estados", "divisor-cargado", "filtro-sk", "mos-polarizacion", "opamp-ganancia", "rc-conmutacion", "rlc-segundo-orden",
         "thevenin-n-nodos"}


def _made(kind: str):
    for level in (1, 3, 5):
        for seed in range(1, 5):
            raw = S.genera(kind, seed, level)["ejercicio"]
            yield raw, figure(raw), {g.id: float(g.referencia) for g in S.carga(raw).objetivos if getattr(g, "referencia", None) is not None}


def _v(f, ask: str) -> float:
    a = D.answer(f.text, ask)
    assert not a.error, (ask, a.error, f.text)
    return float(a.value)


def _ac(f):
    return Figure(f.text.replace("V1 in 0 1", "V1 in 0 AC 1"), "")


def test_every_generated_kind_has_a_drawing_or_its_own_tool():
    kinds = {p["id"] for p in S.plantillas()}
    drawn = {k for k in kinds if figure(S.genera(k, 1)["ejercicio"])}
    assert drawn == DRAWN and kinds - drawn - set(TOOL_OF) == {"ce-pequena-senal"}      # el modelo de pequeña señal es parte de lo que se pregunta


def test_dividers_ladders_and_amplifiers_give_the_key():
    for _raw, f, key in _made("divisor-cargado"):
        assert _v(f, "V(out)") == pytest.approx(key["vo"], rel=1e-9)
    for raw, f, key in _made("thevenin-n-nodos"):
        n = max(int(k[2:]) for k in raw["datos"] if k.startswith("Rp"))
        assert _v(f, f"V(n{n})") == pytest.approx(key[f"vt{n}"], rel=1e-9) and f.asks == f"Thevenin(n{n},0)"
    ways = set()
    for raw, f, key in _made("opamp-ganancia"):
        ways.add(key["g"] < 0)
        assert _v(f, "V(out)") == pytest.approx(key["g"] * float(raw["datos"]["Vin"].split()[0]) * (1e-3 if "mV" in raw["datos"]["Vin"] else 1), rel=1e-9)
        assert ("a masa y Rf" in f.words) and ("por R1 a la entrada −" in f.words) == (key["g"] < 0)
    assert ways == {True, False}


def test_filters_and_transients_give_the_key():
    for _raw, f, key in _made("filtro-sk"):
        assert _v(f, f"V(out)@{key['fc']:.6f}Hz") == pytest.approx(10 ** (key["hfc"] / 20), rel=1e-6), f.text
    for raw, f, key in _made("rc-conmutacion"):
        assert _v(f, f.asks.split(", ")[1]) == pytest.approx(key["vt"], rel=1e-6), raw["datos"]
    for _raw, f, key in _made("rlc-segundo-orden"):                                   # en f0, |H| = 1/(2ζ)
        assert _v(_ac(f), f"V(out)@{key['f0']:.6f}Hz") == pytest.approx(1 / (2 * key["zeta"]), rel=1e-6) and "x(C1)" in f.asks


def test_transistors_and_diodes():
    for _raw, f, key in _made("mos-polarizacion"):
        assert _v(f, "I(RD)") == pytest.approx(key["id"], rel=1e-5) and _v(f, "V(d,s)") == pytest.approx(key["vds"], rel=1e-5) and not f.note
    for _raw, f, key in _made("bjt-polarizacion"):      # V_BE fija contra V_BE de verdad: parecido, y se avisa
        assert _v(f, "I(RC)") == pytest.approx(key["ic"], rel=0.25) and "no coinciden" in f.note
    for _raw, f, key in _made("diodo-estados"):
        assert _v(f, "I(R1)") == pytest.approx(key["i"], rel=0.3, abs=1e-5) and f.words.startswith("D1: ánodo en ") and "no coinciden" in f.note


def test_every_one_can_be_drawn():
    for kind in DRAWN:
        for _raw, f, _key in _made(kind):
            refs = {line.split()[0] for line in f.text.splitlines() if line[0] != "."}
            assert {p.ref for p in f.sketch().parts} == refs, (kind, f.text)
            assert K.same_wiring(f.sketch().lines(), K.read(f.text)[0]), (kind, f.text)      # y une lo mismo que la netlist


def test_unknown_ones_have_no_circuit():
    raw = S.genera("divisor-cargado", 1)["ejercicio"]
    assert figure({**raw, "semilla": "otra@1:1"}) is None and figure({**raw, "datos": {"Vs": "5 V"}}) is None and figure({"objetivos": []}) is None


def _with(core, b, name: str):  # noqa: F811
    state_store.set_subject_tools(SID, ["solve"])
    b.refresh()
    assert b.generate(next(m["id"] for m in b.makers if name in m["name"].lower()), 1, topics(core)[0].id), b.formError


def test_the_answer_is_not_asked_until_it_is_solved(qapp, core):  # noqa: F811
    bank(core)
    b = ExercisesBridge(_nav(core))
    _with(core, b, "diodo")
    s = b.sheet
    assert "ánodo en" in s["text"] and b.figure["box"]["items"] and b.figure["note"] == ""
    assert s["toolName"] == "el circuito en Resolver" and s["toolRoute"].startswith("do:engineering/circuits|netlist||V1 ")
    b.showSolution()
    assert b.sheet["toolRoute"].startswith("do:engineering/circuits|netlist|Q, I(R1)|V1 ") and "no coinciden" in b.figure["note"]


def test_on_screen_and_opened_in_the_bench(screen, core):  # noqa: F811
    bank(core)
    widget, nav = screen("practice/exercises")
    b = _ctx(widget, "drill")
    b.setSubject(SID)
    _with(core, b, "operacional")
    QTest.qWait(150)
    box = _named(widget, "figure")
    assert box.isVisible() and box.height() > 80 and _overflowing(_page(widget)) == []
    b.showSolution()
    text = b._sheet.drawn.text
    _click(widget, _named(widget, "tool"))
    QTest.qWait(400)
    bench = _ctx(widget, "bench")
    assert nav.current == "engineering/circuits" and bench.text == text and bench.asks == ["V(out)"] and bench.circuit["drawn"]


def test_in_a_mock_and_in_the_error_notebook(screen, core):  # noqa: F811
    bank(core)
    widget, nav = screen("practice/exercises", width=480)
    b = _ctx(widget, "drill")
    b.setSubject(SID)
    _with(core, b, "divisor") if any("divisor" in m["name"].lower() for m in b.makers) else _with(core, b, "diodo")
    e = b._now()
    for f in b.form["fields"]:
        b.write(f["name"], "9 A")
    b.check()
    trials = _ctx(widget, "trials")
    nav.go("practice/sessions")
    trials.refresh()
    trials._items, trials._sheets, trials._answers = [(e, 10)], [core.catalogue.sheet(e)], [{}]
    trials._start, trials._limit, trials._title, trials._subject_of_run = trials.now(), 60, "Uno", SID
    trials.changed.emit()
    QTest.qWait(150)
    assert trials.run["items"][0]["box"]["items"] and [x for x in _all(widget, "figure") if x.height() > 80] and _overflowing(_page(widget)) == []
    book = ErrorsBridge(_nav(core))
    book.load()
    mine = next(m for m in book.service.all() if m.exercise == e.source["id"] or m.origin == "circuits")
    book.open(mine.key)
    d = book.detail
    assert d["box"]["items"] and d["opens"] == "Abrir el circuito en Resolver"
    asked = d["route"].split("|")[2]
    book.cover(True)
    assert asked and book.detail["route"].split("|")[2] == ""
