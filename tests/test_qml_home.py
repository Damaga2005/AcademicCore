# SPDX-License-Identifier: MIT
"""UI-2: puente y pantalla de Inicio."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_error_notebook import WRONG, _bank, _practice  # noqa: E402
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    _box,
    SID, _click, _items, _named, _overflowing, _page, _top, core, screen,
)

from academic_core.application import home as H  # noqa: E402
from academic_core.ui import qml_home, qml_nav, state_store  # noqa: E402

INDEX = {"math": {"ops": 1, "topics": 12}, "physics": {"ops": 1, "topics": 21}}
LONG = "Una entrega con un título muy largo que no cabe en una línea y_una_palabra_sin_espacios_que_tampoco_cabe_de_ninguna_manera"


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(state_store, "recent_routes", lambda *a: [])
    monkeypatch.setattr(state_store, "push_recent_route", lambda *a, **k: None)
    monkeypatch.setattr(qml_home, "engine_index", lambda: (INDEX, {}))


def _ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat()


def _fill_home(core):
    day = date.today()
    for n in range(-2, 7):
        core.calendar.create_task(LONG if n == 2 else f"Entrega {n}", day + timedelta(days=n), subject_id=SID,
                                  kind="examen_final" if n == 3 else "entrega")
    core.school_calendar.add_period("no_lectivo", LONG, day, day + timedelta(days=30))
    core.school_calendar.set_day_type(day, "A")
    _practice(core, _bank(core), WRONG)
    project = core.projects.create(LONG[:90], SID)
    H.project_opened(core, project.stable_id, datetime.now(timezone.utc) - timedelta(hours=1))
    core.search_history.record_recent("asignatura", SID, "x", "x", _ago(minutes=5))
    H.set_name(core, "Un nombre bastante largo para un saludo")
    return project


def _every(widget, name):
    return [i for i in _items(_top(widget)) if i.objectName() == name]


def test_empty(qapp, tmp_path, monkeypatch, screen):
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "otra"))
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    home = qml_home.HomeBridge(qml_nav.Nav(core=app))
    home.refresh()
    assert home.empty and home.going == [] and home.recent == [] and home.pending == 0 and home.errors == 0
    assert home.course == {"ok": False, "text": "sin días A/B"} and home.legend == [] and home.errorMessage == ""


def test_without_core(qapp):
    home = qml_home.HomeBridge(qml_nav.Nav())
    home.refresh()
    assert home.upcoming == [] and home.tools == [] and home.course == {} and home.greeting


def test_bridge(qapp, core, monkeypatch):
    project = _fill_home(core)
    monkeypatch.setattr(state_store, "recent_routes", lambda *a: [
        {"route": "engineering/signals", "label": "x", "at": _ago(minutes=1)}, {"route": "calendar", "label": "x", "at": _ago()}])
    home = qml_home.HomeBridge(qml_nav.Nav(core=core))
    home.refresh()
    assert [w["key"] for w in home.going] == ["engineering/signals", SID]
    assert {w["key"] for w in home.recent} == {project.stable_id, "practice/sessions"}  # nada repetido
    assert home.going[1]["ago"] == "hace 5 min" and home.pending == 9 and home.errors > 0 and not home.empty
    assert len(home.upcoming) == H.UPCOMING_SHOWN and home.course["ok"]
    assert [x["name"] for x in home.legend] == ["Senyals i Sistemes"]
    monkeypatch.setattr(home, "now", lambda: datetime(2026, 1, 1, 22))
    home.setName(" Ana ")
    assert home.greeting == "Buenas noches, Ana" and H.name(core) == "Ana"


def test_tools_count_what_there_is(qapp, core):
    from PySide6.QtCore import QThreadPool
    home = qml_home.HomeBridge(qml_nav.Nav(core=core))
    home.refresh()
    QThreadPool.globalInstance().waitForDone(5000)
    QTest.qWait(50)
    note = {t["name"]: t["note"] for t in home.tools}
    assert note["Matemáticas"] == "12 temas" and note["Física"] == "21 dominios" and note["Circuitos"] == "0 proyectos"
    assert note["Ejercicios"] == f"{len(core.exercises.library_keys())} disponibles"
    assert note["Lógica digital"] == f"{len(core.digital.demos())} ejemplos"
    core.engineering.create_project("P")
    home.refresh()
    assert home.tools[0]["note"] == "1 proyecto"


def test_months(qapp, core):
    home = qml_home.HomeBridge(qml_nav.Nav(core=core))
    home.refresh()
    here = home.month.title
    home.moveMonth(1)
    assert home.month.title != here and not home.month.atToday
    home.moveMonth(0)
    assert home.month.title == here and home.month.atToday


def test_nav_remembers_projects_and_opens_subjects(qapp, core):
    nav = qml_nav.Nav(core=core)
    project = core.projects.create("P", SID)
    assert nav.openProject(project.stable_id) and list(H._opened(core)) == [project.stable_id]
    nav.go(SID)
    assert nav.current == "learn/subject/summary" and nav.subjectId == SID


def test_screen_leads_everywhere(screen, core):
    _fill_home(core)
    widget, nav = screen("home")
    _click(widget, _named(widget, "continue"))
    assert nav.current == "learn/subject/summary"
    for name, there in (("review", "errors"), ("tool", "engineering/circuits"), ("seeAll", "calendar"),
                        ("openCalendar", "calendar")):
        nav.go("home")
        QTest.qWait(50)
        item = _named(widget, name)
        item.forceActiveFocus()  # lo que queda abajo se desplaza hasta verse
        QTest.qWait(50)
        _click(widget, item)
        assert nav.current == there, name
    agenda = widget.rootContext().contextProperty("agenda")
    assert agenda.view == "month"
    nav.go("home")
    QTest.qWait(50)
    day = next(d for d in _every(widget, "monthDay") if d.property("modelData")["today"])
    _click(widget, day)
    assert nav.current == "calendar" and agenda.view == "day" and agenda.atToday


@pytest.mark.parametrize("width", [390, 480, 1440])
def test_the_course_label_stays_in_its_card(screen, width):
    widget, _nav = screen("home", width, 800)
    chip = _named(widget, "course")
    x, _y, wide, _h = _box(chip)
    left, _t, room, _b = _box(chip.parentItem())
    assert left <= x and x + wide <= left + room + 1 and "días A/B" in chip.property("text")


def test_course_opens_the_setup(screen, core):
    widget, nav = screen("home")
    _click(widget, _named(widget, "course"))
    QTest.qWait(300)
    assert nav.current == "calendar" and widget.rootObject().findChild(object, "calendarSetup").property("opened")
    nav.go("home")
    nav.go("calendar")
    QTest.qWait(100)
    assert not widget.rootObject().findChild(object, "calendarSetup").property("opened")  # solo una vez


def test_rename_with_the_keyboard(screen, core):
    widget, _nav = screen("home")
    link = _named(widget, "rename")
    link.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.qWait(300)
    for key in "Ana":
        QTest.keyClick(widget, key)
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.qWait(300)
    assert H.name(core) == "Ana" and _named(widget, "greeting").property("text").endswith(", Ana")


def test_other_months_cannot_be_pressed(screen, core):
    widget, _nav = screen("home")
    for d in _every(widget, "monthDay"):
        assert d.property("enabled") == d.property("modelData")["month"]


@pytest.mark.parametrize("mode,contrast", [("light", "normal"), ("dark", "normal"), ("light", "high")])
def test_nothing_overflows(screen, core, mode, contrast):
    _fill_home(core)
    widget, _nav = screen("home", mode=mode, contrast=contrast)
    for width in (1440, 1100, 800, 480):
        widget.resize(width, 900)
        QTest.qWait(150)
        assert _overflowing(_page(widget)) == [], width
    assert not widget.errors()
