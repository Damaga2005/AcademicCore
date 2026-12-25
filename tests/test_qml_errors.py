# SPDX-License-Identifier: MIT
"""UI-16: puente y pantalla del cuaderno de errores, con fallos corregidos de verdad."""

from __future__ import annotations

import json
import tempfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_error_notebook import RIGHT, WRONG, _bank, _circuit, _practice  # noqa: E402
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    SID, _click, _fill, _items, _named, _overflowing, _page, _top, core, screen,
)

from academic_core.application import math_drill, physics_drill, signals_drill  # noqa: E402
from academic_core.domain import library as L  # noqa: E402
from academic_core.domain import question_bank as QB  # noqa: E402
from academic_core.ui import qml_nav, routes  # noqa: E402
from academic_core.ui.qml_errors import FILTERS, OPEN_AT, STATES, ErrorsBridge  # noqa: E402

LONG = "Un enunciado muy largo que ocupa varias líneas, con_una_palabra_sin_espacios_que_no_cabe_en_una_columna_estrecha_ni_de_lejos "


@pytest.fixture
def book(qapp, core):
    b = ErrorsBridge(qml_nav.Nav(core=core))
    b.load()
    return b


def _later(core, monkeypatch, days):
    """Mueve el reloj de lo que se corrige y el «hoy» de la pantalla."""
    now = datetime.now(timezone.utc) + timedelta(days=days)
    for repo in (core.error_answers, core.error_notebook.digital.answers):
        monkeypatch.setattr(repo, "clock", lambda: now, raising=False)
    monkeypatch.setattr(ErrorsBridge, "today", staticmethod(lambda: date.today() + timedelta(days=days)))


def _fill_book(core):
    """Un fallo de cada procedencia, con textos largos."""
    ids = _bank(core)
    _practice(core, ids, WRONG)
    core.circuit_exercises.corrige_auto("alumno", _circuit(core), {"vth": "1 A", "ic": "-3 mA"})
    svc = core.error_notebook.digital
    svc.corrige_entregado("alumno", svc.siguiente("alumno", "reducir_sop")["ejercicio"], "A")
    ex, other = (svc.siguiente("alumno", "solo_nand")["ejercicio"] for _ in range(2))
    svc.corrige_entregado("alumno", ex, svc.solucion_como_diseno(other))
    core.aero_exercises.check("hohmann-leo-meo", "-1", "alumno")
    core.error_notebook.note_solver("V1 a 0 10\nR1 a b 1k\nR2 b 0 3k", "V(b)", "-7,5 V", 7.5, "V", False, "Signo al revés.")
    core.error_notebook.note_math(math_drill.make("integrales", "dificil", 3), "x^99", False, "Al derivar lo que has escrito no sale la función.")
    core.error_notebook.note_physics(physics_drill.make("cinematica", "facil", 1), "3 km", False, "Ese no es el valor.")
    core.error_notebook.note_signals(signals_drill.make("muestreo", "facil", 1), "7 kHz", False, "Ese no es el valor.")
    bank = QB.Bank(bank_id="bank:largo", title=LONG[:90], content_version=1, questions=(QB.Question(
        question_id="question:largo:q:00001", statement=LONG * 3, qtype="multiple_choice", owner_slug="largo",
        answer_spec={"options": [LONG, LONG + "otra", "c"], "correct": [0, 1]}),))
    core.practice.import_bank(QB.dumps_bank(bank))
    _practice(core, ["question:largo:q:00001"], ({"selected": [2]},))
    paper = Path(tempfile.mkdtemp()) / "SiS_final_gen2025.txt"
    paper.write_text("Final")
    core.library.take(core.library.propose([paper], SID))
    f = core.library.files(SID)[0]
    core.library.set_questions(SID, f.resource_id, [L.Question("1", LONG, Decimal(5), official="32 W")])
    core.library.answer(SID, f.resource_id, "1", "16 W")


def _rows(book):
    return [r for g in book.groups for r in g["rows"]]


# -- puente ------------------------------------------------------------------------------------------
def test_empty(book):
    assert (book.total, book.due, book.groups, book.detail, book.redo, book.result) == (0, 0, [], {}, {}, {})
    book.check()  # sin nada elegido no hace nada
    book.markKnown()


def test_everything_the_bridge_says_comes_from_the_engine(book, core):
    _fill_book(core)
    book.refresh()
    found = core.error_notebook.all()
    assert book.total == book.due == len(found) == len(_rows(book)) and book.shownText == f"{len(found)} de {len(found)}"
    by_key = {m.key: m for m in found}
    for row in _rows(book):
        book.open(row["key"])
        d, m = book.detail, by_key[row["key"]]
        assert (d["given"], d["type"], d["reason"], d["concept"]) == (m.given, m.type, m.reason, m.concept)
        assert d["correct"] == (m.correct or "El banco no la trae escrita") and d["correctFrom"] == m.correct_from
        assert d["reasonText"] and (routes.rail_route(d["route"]) or d["route"].startswith((f"library:{SID}|", "exercise:practice|", "do:engineering/circuits|netlist|", "do:learn/math|[", "do:learn/physics|[")))
    assert sum(r["count"] for r in book.byType) == sum(r["count"] for r in book.byConcept) == len(found)
    assert {m.origin for m in found} == set(OPEN_AT)


def test_filters(book, core):
    _fill_book(core)
    book.refresh()
    total = book.total
    book.setFilter(FILTERS.index((next(f for f in FILTERS if f[0] == "done"))))
    assert _rows(book) == [] and book.detail == {}
    book.setFilter(1)
    book.setSubject("subject:digital")
    assert len(_rows(book)) == 2 and book.detail["subject"] == "Diseño digital"
    book.setType("Signo")
    assert _rows(book) == []
    book.reviewToday()
    assert len(_rows(book)) == total and book.filter == 0


def test_a_right_answer_stays_in_view_until_another_is_chosen(book, core, monkeypatch):
    _practice(core, _bank(core)[:2], WRONG)
    book.refresh()
    first, second = (r["key"] for r in _rows(book))
    book.write("value", "4,55 V")
    book.check()
    assert book.result["tone"] == "ok" and "Llevas 1 acierto de 2: vuelve" in book.result["text"]
    assert book.detail["key"] == first and book.detail["state"] == STATES["review"][0] and len(_rows(book)) == 2
    assert book.due == 1
    book.check()
    assert "no suma" in book.result["text"]
    book.open(second)
    assert [r["key"] for r in _rows(book)] == [second]
    _later(core, monkeypatch, 2)
    book.reviewToday()
    book.open(first)
    book.check()
    assert "Pasa a superado" in book.result["text"] and book.detail["done"]
    book.check()
    assert "Ya lo tenías superado" in book.result["text"]


def test_wrong_and_unreadable(book, core):
    _practice(core, _bank(core)[:1], WRONG)
    book.refresh()
    book.write("value", "4,55")
    book.check()
    assert book.result["tone"] == "warn" and book.detail["progress"].endswith("hoy")
    book.write("value", "9 V")
    book.check()
    assert book.result["tone"] == "bad" and book.detail["progress"].endswith("mañana")
    book.load()  # al volver a entrar, limpio
    assert book.result == {}


def test_choices(book, core):
    ids = _bank(core)
    _practice(core, ids, WRONG)
    book.refresh()
    book.open(f"practice|{ids[3]}")  # dos correctas
    assert book.redo["kind"] == "many" and not book.redo["inline"]
    for i in (0, 1, 2, 1):
        book.choose(i)
    assert book.redo["chosen"] == [0, 2]
    book.check()
    assert book.result["tone"] == "ok"
    book.open(f"practice|{ids[4]}")
    assert book.redo["inline"]
    book.choose(1)
    book.choose(0)
    assert book.redo["chosen"] == [0]


def test_mark_and_unmark(book, core):
    _practice(core, _bank(core)[:1], WRONG)
    book.refresh()
    book.setFilter(1)
    book.markKnown()
    assert book.detail["done"] and book.detail["byHand"] and book.due == 0
    book.unmarkKnown()
    assert not book.detail["done"] and book.due == 1


def test_old_attempts_notice(book, core):
    core.circuit_exercises.repo.registra_intento("alumno", "d", "c", "x", 1, "incorrecto", "0", "1")
    book.refresh()
    assert book.oldText.startswith("1 ejercicio de") and "tiene fallos" in book.oldText


def test_save_the_digital_exercise(book, core, tmp_path, monkeypatch):
    from academic_core.ui import qml_errors
    _fill_book(core)
    book.refresh()
    for row in _rows(book):
        book.open(row["key"])
        if book.detail["savable"]:
            break
    path = tmp_path / "e.json"
    monkeypatch.setattr(qml_errors.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    book.saveExercise()
    assert core.error_notebook.digital.carga(json.loads(path.read_text("utf-8")))
    said = []
    book.said.connect(said.append)
    monkeypatch.setattr(qml_errors.QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "no" / "e.json"), ""))
    book.saveExercise()
    assert said == ["No se pudo guardar ahí"]


def test_a_failing_store_shows_an_error(book, core, monkeypatch):
    def broken():
        raise RuntimeError("x")
    monkeypatch.setattr(core.error_notebook, "all", broken)
    book.refresh()
    assert book.errorMessage and book.total == 0


# -- pantalla ------------------------------------------------------------------------------------------
def test_route_and_palette(screen):
    widget, nav = screen("errors")
    assert [s["label"] for s in nav.sections][3] == "Cuaderno de errores" and nav.title == "Cuaderno de errores"
    assert _named(widget, "empty")


@pytest.mark.parametrize("theme", [{}, {"mode": "dark"}, {"mode": "dark", "contrast": "high"}])
@pytest.mark.parametrize("width", [1440, 1100, 800, 480, 390])
def test_nothing_overflows(screen, core, width, theme):
    _fill_book(core)
    widget, _nav = screen("errors", width, **theme)
    rows = len([i for i in _items(_page(widget)) if i.objectName() == "errorRow"])
    assert rows == 19
    for n in range(rows):
        row = [i for i in _items(_page(widget)) if i.objectName() == "errorRow"][n]
        row.clicked.emit()
        QTest.qWait(5)
        assert not _overflowing(_page(widget)), (n, _overflowing(_page(widget)))


def test_redo_with_the_keyboard(screen, core):
    _practice(core, _bank(core)[:1], WRONG)
    widget, _nav = screen("errors")
    assert _named(widget, "given").property("value") == "4,545 mV"
    _fill(widget, "answer", "9 V")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(60)
    assert "Todavía no" in _named(widget, "verdictText").property("text")
    QTest.keyClick(widget, Qt.Key_A, Qt.ControlModifier)  # el foco sigue en la casilla
    QTest.keyClicks(widget, "4,545 V")
    _click(widget, _named(widget, "check"))
    assert "Correcto" in _named(widget, "verdictText").property("text")
    assert core.error_notebook.all()[0].review.hits == 1


def test_choice_and_cover(screen, core):
    ids = _bank(core)
    _practice(core, ids[4:5], WRONG[4:5])
    widget, _nav = screen("errors")
    _click(widget, _named(widget, "choice"), dx=30)
    _click(widget, _named(widget, "check"))
    assert "Correcto" in _named(widget, "verdictText").property("text")
    _click(widget, _named(widget, "cover"))
    assert _named(widget, "correct").property("value") == "tapada"
    assert not [i for i in _items(_page(widget)) if i.objectName() == "where" and i.isVisible()]


def test_options_with_the_mouse(screen, core):
    ids = _bank(core)
    _practice(core, ids[3:4], WRONG[3:4])
    widget, _nav = screen("errors")
    for n in (0, 2):
        _click(widget, [i for i in _items(_page(widget)) if i.objectName() == "option"][n], dx=9)
    assert [i.property("checked") for i in _items(_page(widget)) if i.objectName() == "option"] == [True, False, True]
    _click(widget, _named(widget, "check"))
    assert "Correcto" in _named(widget, "verdictText").property("text")


def test_picking_on_a_narrow_window_goes_down_to_it(screen, core):
    _fill_book(core)
    widget, _nav = screen("errors", 480)
    page = _page(widget)
    assert page.property("contentY") == 0
    _named(widget, "errorRow").clicked.emit()
    QTest.qWait(30)
    assert page.property("contentY") > 500


def test_links(screen, core):
    _practice(core, _bank(core)[:1], WRONG)
    widget, nav = screen("errors")
    for name, route in (("concept", "learn/mastery"), ("openSource", "practice/exercise"), ("toMastery", "learn/mastery")):
        _click(widget, _named(widget, name))
        assert nav.current == route
        nav.go("errors")
        QTest.qWait(80)


def test_from_the_project_and_back(screen, core, tmp_path):
    pid = core.projects.create("BJT", SID, "active").stable_id
    core.circuit_exercises.corrige_auto("alumno", _circuit(core), {"vth": "1 A"})
    digest = core.error_notebook.all()[0].exercise
    path = tmp_path / "e.json"
    path.write_text(json.dumps({"digest": digest, "correccion_digest": "c", "plantilla": "x", "nivel": 1, "veredicto": "mal",
                                "puntos": "0", "total": "1", "errores": ["signo"], "pasos_fallados": ["vth"]}), "utf-8")
    core.projects.attach(pid, "ejercicio", path)
    widget, nav = screen("home")
    nav.openProject(pid)
    nav.go("projects/items")
    QTest.qWait(100)
    _click(widget, _named(widget, "toNotebook"))
    QTest.qWait(80)
    assert nav.current == "errors" and "vth" not in _named(widget, "given").property("value")
    _page(widget).setProperty("contentY", 250)      # el dibujo del circuito empuja el enlace hacia abajo
    QTest.qWait(80)
    _click(widget, _named(widget, "project"))
    assert nav.current == "projects/summary" and nav.projectId == pid
