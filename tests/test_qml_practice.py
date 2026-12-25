# SPDX-License-Identifier: MIT
"""UI-6: puentes y pantallas de Practicar, con ejercicios y simulacros de verdad."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_exercise_catalogue import CALC, CONCEPT, bank, get, topics  # noqa: E402
from test_library import exam, filled, folder  # noqa: E402, F401 - fixtures
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    SID, _alive, _click, _fill, _items, _named, _overflowing, _page, _top, core, screen,
)

from academic_core.application import topic_mastery as TM  # noqa: E402
from academic_core.domain import library as L  # noqa: E402
from academic_core.domain import practice as P  # noqa: E402
from academic_core.domain import question_bank as QB  # noqa: E402
from academic_core.ui import qml_nav, routes, state_store  # noqa: E402
from academic_core.ui.qml_exercises import PAGE, ExercisesBridge  # noqa: E402
from academic_core.ui.qml_mastery import DailyPlanBridge, MasteryBridge  # noqa: E402
from academic_core.ui.qml_mocks import MADE, MocksBridge  # noqa: E402

TODAY = date.today()
ROUTES = ("practice/exercises", "practice/sessions", "practice/plan", "learn/mastery")
LONG = "Un_enunciado_larguísimo_sin_un_solo_espacio_que_no_cabe_en_ninguna_columna_estrecha_ni_de_lejos y luego más palabras "


def _nav(core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    nav.practice_subject = SID
    return nav


@pytest.fixture
def drill(qapp, core):  # noqa: F811
    bank(core)
    b = ExercisesBridge(_nav(core))
    b.refresh()
    return b


def _open(b, title):
    b.open(next(r["key"] for r in b.rows if r["title"].startswith(title)))
    return b


def _ctx(widget, name):
    return widget.rootContext().contextProperty(name)


def _all(widget, name):
    return [i for i in _items(_top(widget)) if i.objectName() == name and i.isVisible()]


def _popup(widget, name):
    found = widget.rootObject().findChild(QObject, name)
    assert found is not None, name
    _alive.append(found)
    return found


def _titles(b):
    return [r["title"] for r in b.rows]


# -- navegación --------------------------------------------------------------------------------------
def test_routes(qapp, core):  # noqa: F811
    bank(core)
    nav = _nav(core)
    ExercisesBridge(nav).refresh()
    nav.go("practice/exercises")
    assert [s["label"] for s in nav.sections] == ["Ejercicios", "Exámenes", "Plan para hoy", "Cuaderno de errores", "Dominio"]
    assert nav.sections[0]["count"] == "4" and nav.sections[0]["active"]
    nav.go("practice/exercise")
    assert nav.sections[0]["active"] and [c["text"] for c in nav.crumbs][-1] == "Ejercicio"
    assert routes.rail_route("practice/exercise").label == "Ejercicio"


def test_subjects_are_shared(core, drill):  # noqa: F811
    mocks = MocksBridge(drill.nav)
    mocks.refresh()
    assert mocks.subject == SID and [s["name"] for s in mocks.subjects] == ["Càlcul", "Senyals i Sistemes"]
    mocks.setSubject(CALC)
    drill.refresh()
    assert drill.subject == CALC and drill.subjectName == "Càlcul" and drill.rows == [] and drill.nav.practice_subject == CALC
    subject = core.academic.get_subject(CALC)
    subject.state = "superada"
    core.svc.update_subject(subject)
    drill.refresh()
    assert drill.subject == SID  # ya no está en curso


# -- lista ---------------------------------------------------------------------------------------------
def test_tree_and_filters(drill):
    first = drill.tree[0]
    assert (first["count"], [c["name"] for c in first["concepts"]], [c["tone"] for c in first["concepts"]]) == (4, ["Convolución", "Energía"], ["new", "none"])
    assert drill.line == "4 · ~40 min" and drill.heading == "Todos los ejercicios"
    drill.pick(first["id"], "Energía")
    assert drill.heading == "Energía" and drill.rows == [] and not drill.canStart
    drill.pick(first["id"], "")
    assert drill.heading == "Tiempo" and len(drill.rows) == 4 and drill.tree[0]["open"]
    drill.fold(first["id"])
    assert not drill.tree[0]["open"]
    for key, value, titles in (("kind", "test", ["Simetría de n²", "La convolución conmuta"]), ("level", "3", ["La convolución conmuta"]),
                               ("state", P.OK, [])):
        drill.setFilter(key, value)
        assert _titles(drill) == titles
    drill.setFilter("state", P.NEW)
    assert _titles(drill) == ["La convolución conmuta"]
    assert drill.exam == {}  # sin fecha de examen no se ofrece


def test_only_what_comes_in_the_next_exam(qapp, core, filled):  # noqa: F811
    bank(core)
    first, second, _ = topics(core)
    core.library.set_questions(SID, exam(filled).resource_id, [L.Question("1", "Serie", Decimal(6), second.id, 1, "", "32 W")])
    b = ExercisesBridge(_nav(core))
    b.refresh()
    assert b.exam == {}
    b.core.catalogue.exam_topics = lambda _sid, _today: ("Examen final", {second.id})
    b.refresh()
    b.toggleExam()
    assert b.exam["on"] and b.exam["text"].endswith("Examen final") and _titles(b) == ["Serie"]


def test_long_lists_come_in_pages(qapp, core):  # noqa: F811
    core.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id="bank:x", title="x", content_version=1, questions=tuple(
        QB.Question(question_id=f"question:x:q:{n:05d}", statement=f"P{n}", qtype="numeric", answer_spec={"value": "1"}, owner_slug="x",
                    knowledge_refs=[{"kind": "topic", "ref": topics(core)[0].id}]) for n in range(1, PAGE + 6)))))
    b = ExercisesBridge(_nav(core))
    b.refresh()
    assert (len(b.rows), b.more, b.line.split()[0]) == (PAGE, 5, str(PAGE + 5))
    b.showMore()
    assert (len(b.rows), b.more) == (PAGE + 5, 0)


def test_start_skips_what_is_done(core, drill):  # noqa: F811
    core.catalogue.check(get(core, "Potencia"), {"value": "2 W"})
    drill.refresh()
    drill.start()
    assert drill.sheet["title"] == "Simetría de n²" and drill.nav.current == "practice/exercise"


# -- un ejercicio ------------------------------------------------------------------------------------------
def test_right_the_second_time(core, drill):  # noqa: F811
    _open(drill, "Potencia")
    assert drill.result == {} and drill.sheet["origin"] == "Colección" and drill.form["fields"][0]["hint"] == "número y unidad (W)"
    drill.check()
    assert not drill.result["ok"] and not drill.result["bad"] and drill._tries == 0
    drill.write("value", "7 W")
    drill.check()
    assert drill.result["bad"] and "comprobar" in drill.result["advice"] and drill.form["marks"] == [False]
    assert {"name": "Cuaderno de errores", "route": "errors"} in drill.material
    drill.write("value", "2 W")
    drill.check()
    assert drill.result["ok"] and drill.result["how"] == "En 2 intentos" and drill.form["marks"] == [True]
    drill.rate(0)
    assert drill.next["index"] == 0 and drill.next["text"].startswith("Volverá a salir mañana")
    assert get(core, "Potencia").standing.due == TODAY + timedelta(days=1)
    drill.toggleReview()
    assert drill.sheet["review"]
    assert [s["title"] for s in drill.siblings] == ["Simetría de n²", "La convolución conmuta", "Demuestra el teorema"]


def test_looking_first_does_not_count(core, drill):  # noqa: F811
    _open(drill, "Simetría")
    assert drill.solution == {} and drill.hasSolution
    drill.showSolution()
    assert drill.solution["lines"]
    drill.choose(0)
    drill.check()
    assert drill.result["ok"] and drill.result["seen"] and get(core, "Simetría").standing.result == P.NEW


def test_marking_it_yourself(core, drill):  # noqa: F811
    _open(drill, "Demuestra")
    assert drill.verdict == {"ask": True, "state": ""} and drill.form["kind"] == "none"
    drill.mark(True)
    assert drill.verdict["state"] == P.OK and get(core, "Demuestra").standing.result == P.OK


def test_filing_and_unknown(core, drill):  # noqa: F811
    _open(drill, "Simetría")
    second = topics(core)[1]
    assert drill.conceptsOf(second.id) == ["Series", "Transformada", "Modulación"]
    assert drill.fileUnder(second.id, " Series ") and (drill.sheet["topic"], drill.sheet["concept"]) == (2, "Series")
    heard = []
    drill.nav.message.connect(heard.append)
    drill.open("practice|no-existe")
    assert heard and drill.sheet["title"] == "Simetría de n²"


def test_opening_one_of_another_subject(core, drill):  # noqa: F811
    drill.setSubject(CALC)
    drill.nav.go(f"exercise:{get(core, 'Potencia').key}")
    assert drill.subject == SID and drill.sheet["title"].startswith("Potencia") and drill.nav.current == "practice/exercise"
    drill.nav.go(f"topic:{SID}|{topics(core)[0].id}|Convolución")
    assert drill.nav.current == "practice/exercises" and drill.heading == "Convolución" and len(drill.rows) == 4


def test_generate_and_remove(core, drill):  # noqa: F811
    state_store.set_subject_tools(SID, ["aerospace"])
    drill.refresh()
    assert drill.makers == []  # la asignatura no tiene esas herramientas
    state_store.set_subject_tools(SID, ["solve"])
    drill.refresh()
    assert drill.makers and drill.topicOptions[1]["name"] == "1 · Tiempo"
    assert not drill.generate(0, 9, "") and drill.formError
    assert drill.generate(0, 1, topics(core)[0].id)
    s = drill.sheet
    assert s["made"] and s["topic"] == 1 and s["toolRoute"].startswith("do:engineering/circuits|netlist||") and drill.form["fields"] and drill.hints == []
    drill.hint()
    assert len(drill.hints) == min(1, s["hints"])
    right = {x["id"]: x["esperado"].removesuffix(" 1") for x in core.circuit_exercises.corrige(drill._now().source, {})["por_paso"]}
    for k, v in right.items():
        drill.write(k, v)
    drill.check()
    assert drill.result["ok"] and (not drill.hints or "con 1 pista" in drill.result["how"])
    drill.remove()
    assert drill.sheet == {} and drill.nav.current == "practice/exercises" and drill.total == 4


def test_a_subject_that_is_not_current_can_be_opened_from_a_link(core, drill):  # noqa: F811
    subject = core.academic.get_subject(SID)
    subject.state = "superada"
    core.svc.update_subject(subject)
    drill.nav.practice_subject = CALC
    drill.refresh()
    assert [s["id"] for s in drill.subjects] == [CALC]
    drill.nav.go(f"exercise:{get(core, 'Potencia').key}")
    assert [s["id"] for s in drill.subjects] == [CALC, SID] and drill.sheet["title"].startswith("Potencia")
    drill.setSubject(CALC)
    assert [s["id"] for s in drill.subjects] == [CALC]
    plan = DailyPlanBridge(drill.nav)
    plan.refresh()
    assert [s["id"] for s in plan.switches] == [CALC]


# -- simulacros -----------------------------------------------------------------------------------------
@pytest.fixture
def trials(core, drill):  # noqa: F811
    b = MocksBridge(drill.nav)
    b.refresh()
    b.setMode(MADE)
    return b


def test_generated_mock_from_start_to_mark(core, trials):  # noqa: F811
    assert [t["on"] for t in trials.topics] == [True] and trials.canStart
    trials.toggleTopic(trials.topics[0]["id"])
    assert not trials.canStart
    trials.toggleTopic(trials.topics[0]["id"])
    trials.setCount(0)
    trials.setDuration(0)
    trials.start()
    run = trials.run
    assert run["title"] == "Generado · tema 1" and [i["points"] for i in run["items"]] == ["3,34 puntos", "3,33 puntos", "3,33 puntos"]
    assert not run["marking"] and trials.remaining.startswith("1:")
    trials.write(0, "value", "2 W")
    trials.choose(1, 1)
    trials.finish()
    trials.finish()  # dos veces no cambia nada
    assert [i["verdict"] for i in trials.run["items"]] == ["Bien", "Mal", "Sin contestar"] and trials.total == "3,34"
    assert trials.saveMark() and trials.run == {}
    row = trials.history[0]
    assert (row["mark"], row["tone"], row["topics"][0]["good"]) == ("3,34", "bad", False)
    trials.review(row["id"])
    assert [i["answer"] for i in trials.reviewed][1:] == ["impar", "Sin contestar"]
    assert trials.weak["title"] == "Tiempo"
    trials.removeMock(row["id"])
    assert trials.history == [] and trials.weak == {}


def test_a_half_done_mock_survives_closing(core, trials):  # noqa: F811
    trials.start()
    trials.write(0, "value", "2 W")
    trials.choose(1, 1)
    before, start = trials.run, trials._start

    def reopened():
        b = MocksBridge(_nav(core))
        b.refresh()
        return b
    again = reopened()
    assert again.run == before and again._start == start and again.remaining.count(":") == 2   # el reloj no se para
    again.finish()
    tries = len(core.error_notebook.all())
    last = reopened()
    assert last.run == again.run and last.run["marking"] and last.total == again.total          # sin volver a corregir
    assert len(core.error_notebook.all()) == tries
    assert last.saveMark() and reopened().run == {} and len(reopened().history) == 1


def test_a_mock_whose_exercises_are_gone_is_dropped(core, trials):  # noqa: F811
    trials.start()
    raw = str(state_store.shell_settings().value("practice/mock"))
    for broken in (raw.replace("|question:", "|otra:"), "{", raw.replace('"limit"', '"x"')):
        state_store.shell_settings().setValue("practice/mock", broken)
        b, said = MocksBridge(_nav(core)), []
        b.said.connect(said.append)
        b.refresh()
        assert b.run == {} and len(said) == 1 and not state_store.shell_settings().value("practice/mock")
    trials.abandon()


def test_points_by_hand(core, trials):  # noqa: F811
    trials.start()
    trials.write(0, "value", "muchos")  # el corrector no lo entiende: decide el alumno
    trials.finish()
    first = trials.run["items"][0]
    assert first["own"] and first["verdict"] == "Corrígelo tú" and first["score"] == "" and trials.total == "—"
    assert not trials.saveMark() and "ejercicio 1" in trials.formError
    for wrong in ("99", "-1", "NaN"):
        trials.score(0, wrong)
        assert not trials.saveMark() and trials.run != {}
    trials.score(0, "2,5")
    assert trials.total == "2,5" and trials.saveMark() and trials.history[0]["mark"] == "2,5"


def test_abandoning_and_running_out_of_time(trials):
    trials.start()
    trials.now = lambda: datetime.now(timezone.utc) + timedelta(hours=9)
    assert trials.remaining == "Tiempo"
    trials.abandon()
    assert trials.run == {} and trials.remaining == "" and trials.history == []


def test_real_exams(qapp, core, filled):  # noqa: F811
    f = exam(filled)
    first = topics(core)[0]
    core.library.set_questions(SID, f.resource_id, [L.Question("1", "a", Decimal(10), first.id)])
    nav = _nav(core)
    b = MocksBridge(nav)
    b.refresh()
    assert b.exams[0]["on"] and b.exams[0]["tag"] == "solución" and b.canStart and b.evolution == []
    asked = []
    nav.mockRequested.connect(asked.append)
    b.start()
    assert asked == [120] and nav.current.startswith("library/")
    for points in ("4", "9"):
        core.library.grade(SID, f.resource_id, {"1": Decimal(points)}, 118)
    b.refresh()
    assert [e["mark"] for e in b.evolution] == [4.0, 9.0] and b.byTopic[0]["text"] == "65 %" and b.history[0]["time"] == "1 h 58"
    b.review(b.history[0]["id"])
    assert nav.current.startswith("library/")


# -- plan y dominio ----------------------------------------------------------------------------------------
def test_plan(core, drill):  # noqa: F811
    core.catalogue.review(get(core, "Simetría"), True)
    b = DailyPlanBridge(drill.nav)
    b.refresh()
    assert b.summary["title"].startswith("1 tarea · ") and b.summary["done"] == "0 hechas · 0 min" and b.summary["share"] == 0.0
    row = b.rows[0]
    b.finish(row["key"], True)
    assert b.rows[0]["done"] and b.summary["share"] == 1.0 and b.summary["done"].startswith("1 hecha")
    b.setTime(0)
    assert b.timeIndex == 0 and core.daily_plan.minutes == 30
    b.switchSubject(SID, False)
    assert b.rows == [] and [s["on"] for s in b.switches] == [True, False]
    assert str(TODAY.day) in b.date


def test_mastery(core, drill):  # noqa: F811
    core.catalogue.check(get(core, "Simetría"), {"selected": [1]})
    b = MasteryBridge(drill.nav)
    b.refresh()
    assert [t["value"] for t in b.tiles] == ["0 de 3", "1", "0"] and b.step["title"] == "Practica «Tiempo»"
    row = b.rows[0]
    assert (row["percent"], row["known"], b.rows[1]["percent"], b.rows[1]["range"]) == ("33 %", True, "—", "sin datos todavía")
    b.rate(row["id"], 1)
    assert b.rows[0]["rating"] == 1 and core.catalogue.topics(SID)[0].rating == TM.RATINGS[1]
    b.fold(row["id"])
    assert b.rows[0]["open"] and b.rows[0]["concepts"][0]["note"] == "0 bien · 1 mal · 3 sin hacer"


# -- pantallas ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("route", (*ROUTES, "practice/exercise"))
def test_empty_app(qapp, tmp_path, monkeypatch, route, screen):  # noqa: F811
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "vacia"))
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    widget, nav = screen(route)
    nav.core = app
    for name in ("drill", "trials", "dayplan", "mastery"):
        b = _ctx(widget, name)
        b.core = app
        b.refresh()
        assert b.errorMessage == "" and b.subjects == []
    QTest.qWait(50)
    assert not _overflowing(_page(widget))


def test_solving_with_the_mouse_and_the_keyboard(screen, core):  # noqa: F811
    bank(core)
    widget, nav = screen("practice/exercises")
    _ctx(widget, "drill").setSubject(SID)
    QTest.qWait(60)
    row = _all(widget, "exercise")[0]
    row.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(150)
    assert nav.current == "practice/exercise"
    _fill(widget, "answer", "2 W")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(100)
    assert _named(widget, "verdict").property("text") == "✓ Correcto"
    rate = _named(widget, "rate")
    _click(widget, rate, rate.width() - 12)
    assert "14 días" in _named(widget, "comesBack").property("text")
    _click(widget, _named(widget, "backTo"))
    QTest.qWait(80)
    assert nav.current == "practice/exercises" and _ctx(widget, "drill").rows[0]["state"] == "Acertado"


def test_generate_dialog(screen, core):  # noqa: F811
    bank(core)
    widget, nav = screen("practice/exercises")
    b = _ctx(widget, "drill")
    b.setSubject(SID)
    state_store.set_subject_tools(SID, ["aerospace"])
    b.refresh()
    _click(widget, _named(widget, "make"))
    QTest.qWait(250)
    dialog = _popup(widget, "maker")
    assert dialog.property("opened") and _named(widget, "noMaker")
    QTest.keyClick(widget, Qt.Key_Escape)
    QTest.qWait(250)
    state_store.set_subject_tools(SID, ["solve"])
    b.refresh()
    _click(widget, _named(widget, "make"))
    QTest.qWait(250)
    level = _named(widget, "makerLevel")
    _click(widget, level, level.width() * 0.3)
    assert dialog.property("level") == 1
    _click(widget, _named(widget, "formSave"))
    QTest.qWait(300)
    assert nav.current == "practice/exercise" and b.sheet["made"]


def test_mock_on_screen(screen, core):  # noqa: F811
    bank(core)
    widget, _nav = screen("practice/sessions")
    b = _ctx(widget, "trials")
    b.setSubject(SID)
    mode = _named(widget, "mode")
    _click(widget, mode, mode.width() - 15)
    _click(widget, _named(widget, "startMock"))
    assert _named(widget, "mockRun") and len(_all(widget, "mockItem")) == 3
    before = b.remaining
    QTest.qWait(1300)
    assert b.remaining != before and _named(widget, "remaining").property("text") == b.remaining  # el reloj corre
    _fill(widget, "answer", "2 W")
    _click(widget, _named(widget, "finish"))
    QTest.qWait(250)
    QTest.keyClick(widget, Qt.Key_Escape)  # se pregunta antes
    QTest.qWait(200)
    assert not b.run["marking"]
    b.finish()
    QTest.qWait(50)
    _click(widget, _named(widget, "saveMark"))
    assert _all(widget, "trial") and _named(widget, "trialMark").property("text") == "3,34"
    _click(widget, _all(widget, "trial")[0])
    assert len(_all(widget, "reviewed")) == 3


def test_chart_points_follow_the_marks(screen, core, filled):  # noqa: F811
    f = exam(filled)
    core.library.set_questions(SID, f.resource_id, [L.Question("1", "a", Decimal(10), topics(core)[0].id)])
    for points in ("0", "5", "10"):
        core.library.grade(SID, f.resource_id, {"1": Decimal(points)}, 60)
    widget, _nav = screen("practice/sessions")
    _ctx(widget, "trials").setSubject(SID)
    QTest.qWait(60)
    chart, marks = _named(widget, "chart"), _all(widget, "mark")
    ys = [m.y() for m in marks]
    assert len(marks) == 3 and ys[0] > ys[1] > ys[2] and ys[0] - ys[1] == pytest.approx(ys[1] - ys[2])
    assert marks[0].x() < marks[1].x() < marks[2].x() < chart.width()


def test_ticking_and_leaving_out_on_screen(screen, core):  # noqa: F811
    bank(core).review(get(core, "Simetría"), True)
    widget, _nav = screen("practice/plan")
    b = _ctx(widget, "dayplan")
    _click(widget, _named(widget, "tick"))
    assert b.rows[0]["done"] and _named(widget, "tick").property("checked")
    _click(widget, _named(widget, "tick"))
    assert not b.rows[0]["done"] and not _named(widget, "tick").property("checked")
    _click(widget, _all(widget, "switch")[1])
    assert b.rows == [] and _named(widget, "noTasks")


def test_mastery_on_screen(screen, core):  # noqa: F811
    bank(core)
    widget, nav = screen("learn/mastery")
    b = _ctx(widget, "mastery")
    b.setSubject(SID)
    QTest.qWait(60)
    _click(widget, _all(widget, "topicRow")[0])
    assert len(_all(widget, "conceptRow")) == 2
    rating = _named(widget, "rating")
    _click(widget, rating, rating.width() - 15)
    assert b.rows[0]["rating"] == 2
    _click(widget, _all(widget, "practise")[0])
    assert nav.current == "practice/exercises" and _ctx(widget, "drill").heading == "Convolución"


def _long(core, filled):  # noqa: F811
    """Todo lleno y con textos muy largos."""
    bank(core)
    first = topics(core)[0]
    core.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id="bank:largo", title=LONG[:90], content_version=1, questions=(
        QB.Question(question_id="question:largo:q:00001", statement=LONG * 3, qtype="multiple_choice", owner_slug="largo", difficulty="hard",
                    concepts=[CONCEPT], knowledge_refs=[{"kind": "topic", "ref": first.id}],
                    answer_spec={"options": [LONG, LONG + "otra", "c"], "correct": [0]}),))))
    core.svc.create_topic(SID, "04", LONG[:110], LONG[:70])
    f = exam(filled)
    core.library.set_questions(SID, f.resource_id, [L.Question("1", LONG, Decimal(10), first.id, 1, "", LONG)])
    for points in ("2", "8"):
        core.library.grade(SID, f.resource_id, {"1": Decimal(points)}, 60)
    core.catalogue.review(get(core, LONG[:20]), True)
    core.catalogue.check(get(core, "Potencia"), {"value": "7 W"})


@pytest.mark.parametrize("theme", [{}, {"mode": "dark", "contrast": "high"}], ids=["light", "contrast"])
@pytest.mark.parametrize("width", [1440, 1100, 800, 480, 390])
def test_nothing_overflows(screen, core, filled, width, theme):  # noqa: F811
    _long(core, filled)
    widget, nav = screen("practice/exercises", width, **theme)
    drill, trials, mastery = (_ctx(widget, n) for n in ("drill", "trials", "mastery"))
    drill.setSubject(SID)

    def look(where):
        QTest.qWait(40)
        assert not _overflowing(_page(widget)), (where, _overflowing(_page(widget)))
    drill.pick(topics(core)[0].id, "")
    look("lista")
    for e in core.catalogue.all(SID):
        drill.open(e.key)
        drill.choose(1) if drill.form["options"] else drill.write("value", "7 W")
        drill.check()
        drill.showSolution()
        look(e.title)
    nav.go("practice/sessions")
    look("exámenes")
    trials.setMode(MADE)
    look("generado")
    trials.start()
    look("haciéndolo")
    trials.finish()
    look("corrigiendo")
    for n, item in enumerate(trials.run["items"]):
        if item["own"]:
            trials.score(n, "0")
    assert trials.saveMark(), trials.formError
    trials.review(trials.history[0]["id"])
    look("historial")
    nav.go("practice/plan")
    look("plan")
    nav.go("learn/mastery")
    for row in mastery.rows:
        mastery.fold(row["id"])
    look("dominio")


def test_positions_match_the_mockup(screen, core, filled):  # noqa: F811
    """Medido en ``proto.html`` a 1440×900: la columna del temario, la lista y las dos tarjetas de Exámenes."""
    _long(core, filled)
    widget, nav = screen("practice/exercises")
    _ctx(widget, "drill").setSubject(SID)
    QTest.qWait(80)
    assert _all(widget, "allTopics")[0].mapToScene(QPointF(0, 0)).x() == pytest.approx(328, abs=9)
    assert _all(widget, "allTopics")[0].width() == pytest.approx(330, abs=17)
    assert _all(widget, "exercise")[0].mapToScene(QPointF(0, 0)).x() == pytest.approx(676, abs=6)
    assert _all(widget, "exercise")[0].height() == pytest.approx(54, abs=3)
    nav.go("practice/sessions")
    QTest.qWait(80)
    assert _named(widget, "chart").mapToScene(QPointF(0, 0)).x() == pytest.approx(897, abs=6)
