# SPDX-License-Identifier: MIT
"""UI-7: portada de laboratorios (catálogo, puente y pantalla)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, QPointF, Qt, qInstallMessageHandler  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from academic_core.application import labs_catalog as catalog  # noqa: E402
from academic_core.ui import qml_labs, qml_nav, routes, state_store  # noqa: E402

NOW = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def index():
    return qml_labs.engine_index()


# -- catálogo ------------------------------------------------------------------------------

def test_every_tool_and_link_has_route_and_icon():
    assert set(qml_labs.ROUTE_OF) == set(catalog.BY_ID) and len(catalog.TOOLS) == 15
    rail = routes.rail_entry("labs")[2]
    assert set(qml_labs.ROUTE_OF.values()) <= set(rail)
    links = [link for links in catalog.PLAN_LINKS.values() for link in links]
    assert {t.icon for t in catalog.TOOLS} | {icon for _n, icon, _t in links} <= set(qml_labs.ICONS)
    assert {tool for _n, _i, tool in links} <= set(catalog.BY_ID)


@pytest.mark.parametrize("query,expected", [
    # los cuatro ejemplos que da el propio cuadro de búsqueda
    ("integral", "math"), ("Bode", "simulate"), ("convolución", "signals"), ("Thévenin", "solve"),
    ("THEVENIN", "transform"), ("matematicas", "math"), ("filtros op-amp", "analog"),
])
def test_search_finds(index, query, expected):
    assert expected in [t.id for t, _hits in catalog.search(query, index[1])]


def test_search_limits(index):
    assert [t for t, _ in catalog.search("", index[1])] == list(catalog.TOOLS)
    assert catalog.search("zzz", index[1]) == []
    assert catalog.search("Bode zzz", index[1]) == []  # hacen falta todas las palabras
    assert dict((t.id, h) for t, h in catalog.search("integral", index[1]))["math"]


def test_links_prefer_the_students_choice():
    assert [link[0] for link in catalog.links_for("230903")] == ["Cálculo", "Funciones"]
    assert catalog.links_for("OTRO") == () == catalog.links_for("")
    assert [link[2] for link in catalog.links_for("230903", ["rf", "ya-no-existe"])] == ["rf"]
    assert catalog.links_for("230903", ["ya-no-existe"]) == catalog.links_for("230903")


def test_figures_match_what_the_engine_registers(index):
    """Contado por otro camino: los registros del motor, no las tablas por bloques."""
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    from academic_core.domain.circuits.physics.calculadoras import OPERACIONES
    from academic_core.ui import math_lab
    counts, _names = index
    internal = {"ejercicio", "convencion", "pulido"}  # registradas, pero no son de ningún tema
    assert counts["math"]["ops"] == len(set(math_lab.operaciones()) - internal)
    assert counts["physics"]["ops"] == len(OPERACIONES)
    assert counts["calculators"]["ops"] == len(CALC)
    text = catalog.describe(catalog.BY_ID["physics"], counts)
    assert text.startswith(f"{len(OPERACIONES)} operaciones en ")
    assert "{" not in catalog.describe(catalog.BY_ID["calculators"], counts)
    assert catalog.describe(catalog.BY_ID["physics"]) == catalog.BY_ID["physics"].desc


# -- datos del alumno ----------------------------------------------------------------------

@pytest.mark.parametrize("ago,text", [
    (timedelta(seconds=5), "ahora mismo"), (timedelta(hours=3), "hace 3 h"),
    (timedelta(days=1, hours=1), "ayer"), (timedelta(days=2), "hace 2 días"),
    (timedelta(days=6, hours=23), "hace 6 días"),
])
def test_when(ago, text):
    assert qml_labs.when((NOW - ago).isoformat(), NOW) == text


def test_when_edges():
    assert qml_labs.when("no es una fecha", NOW) == ""
    assert "hace" not in qml_labs.when((NOW - timedelta(days=7)).isoformat(), NOW)
    assert qml_labs.when("2026-12-05T11:00:00", NOW) == "hace 2 días"  # sin zona: UTC


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.ensure_demo()
    term = app.queries.tree()[0]["degrees"][0]["years"][0]["terms"][0]["term"].stable_id
    for code, name, state in (("230913", "Senyals i Sistemes", "cursando"),
                              ("230903", "Càlcul", "cursando"),
                              ("X1", "Empresa", "cursando"),
                              ("230904", "Àlgebra Lineal", "superada")):
        subject = app.svc.create_subject(name, term, code=code, acronym=f"A{code}")
        subject.state = state
        app.svc.update_subject(subject)
    return app


def _recent(*route_ids):
    for days, route in reversed(list(enumerate(route_ids, 1))):
        at = datetime.now(timezone.utc) - timedelta(days=days, minutes=5)
        state_store.push_recent_route(route, "x", at.isoformat())


def test_subjects_are_the_ones_being_taken(qapp, core):
    labs = qml_labs.LabsBridge(core)
    labs._read()
    assert [s["name"] for s in labs.subjects] == ["Càlcul", "Empresa", "Senyals i Sistemes"]
    calculus, other, signals = labs.subjects
    assert [link["route"] for link in calculus["links"]] == ["learn/math"] * 2
    assert len(signals["links"]) == 4 and signals["more"] == 2
    assert other["links"] == [] and other["more"] == 0


def test_recent_only_labs_newest_first(qapp, core):
    _recent("practice/plan", "engineering/circuits", "engineering/lab", "learn/math",
            "learn/physics")
    labs = qml_labs.LabsBridge(core)
    labs._read()
    assert [(r["name"], r["when"]) for r in labs.recent] == [
        ("Resolver circuitos", "hace 2 días"), ("Laboratorio virtual", "hace 3 días"),
        ("Matemáticas", "hace 4 días")]


def test_assigning_tools_is_remembered_and_can_be_undone(qapp, core):
    labs = qml_labs.LabsBridge(core)
    labs._read()
    sid = labs.subjects[1]["id"]
    labs.assign(sid, ["control", "no-existe", "math"])
    assert state_store.subject_tools() == {sid: ["control", "math"]}
    again = qml_labs.LabsBridge(core)
    again._read()
    assert [link["name"] for link in again.subjects[1]["links"]] == ["Control", "Matemáticas"]
    again.assign(sid, [])
    assert again.subjects[1]["links"] == [] and state_store.subject_tools() == {}


@pytest.mark.parametrize("raw", ["no es json", "[1]", '{"a": 3}'])
def test_corrupt_choice_is_ignored(tmp_path, monkeypatch, raw):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    state_store.shell_settings().setValue(state_store.SUBJECT_TOOLS_KEY, raw)
    assert state_store.subject_tools() == {}


def test_a_failing_store_shows_an_error_and_keeps_the_labs(qapp, core, monkeypatch):
    labs = qml_labs.LabsBridge(core)

    def broken():
        raise RuntimeError("base dañada")
    monkeypatch.setattr(core.academic, "all_subjects", broken)
    labs._read()
    assert labs.errorMessage and len(labs.tools) == 15


def test_visiting_a_lab_is_recorded_only_with_an_app(qapp, core):
    qml_nav.Nav().go("learn/math")
    assert state_store.recent_routes() == []
    nav = qml_nav.Nav(core=core)
    for route in ("labs", "practice/plan", "engineering/rf"):
        nav.go(route)
    assert [r["route"] for r in state_store.recent_routes()] == ["engineering/rf"]


# -- pantalla ------------------------------------------------------------------------------

@pytest.fixture
def screen(qapp, core, qtbot):
    _recent("engineering/circuits", "engineering/signals", "learn/math")
    messages: list[str] = []
    previous = qInstallMessageHandler(lambda _t, _c, m: messages.append(m))
    opened = []

    def build(width=1440, height=900, **theme):
        nav = qml_nav.Nav(core=core)
        widget = qml_nav.create_shell(nav, **theme)
        widget.resize(width, height)
        widget.show()
        nav.go("labs")
        labs = widget.rootContext().contextProperty("labs")
        qtbot.waitUntil(lambda: not labs.busy and bool(labs._names), timeout=30000)
        QTest.qWait(80)
        opened.append(widget)
        return widget, nav, labs
    yield build
    _alive.clear()
    for widget in opened:
        widget.close()
        widget.deleteLater()
    qInstallMessageHandler(previous)
    problems = [m for m in messages if ".qml" in m or "svg" in m.lower()]
    assert not problems, problems[:5]


def _items(item):
    for child in item.childItems():
        yield child
        yield from _items(child)


_alive = []  # si se recoge el envoltorio de la página, PySide invalida los de sus hijos


def _page(widget):
    _alive.append(widget.rootObject().findChild(QObject, "screen").property("item"))
    return _alive[-1]


def _find(widget, text):
    """El control (no su rótulo) visible de la pantalla con ese texto."""
    return next(i for i in _items(_page(widget)) if i.property("text") == text and i.isVisible()
                and i.metaObject().indexOfSignal("clicked()") >= 0)


def _box(item):
    at = item.mapToScene(QPointF(0, 0))
    return at.x(), at.y(), item.width(), item.height()


def test_geometry_matches_the_mockup(screen):
    """Medido en `proto.html#eng` a 1440×900 con getBoundingClientRect (x, y, ancho, alto)."""
    widget, _nav, _labs = screen()
    search = _page(widget).findChild(QObject, "labSearch")
    for item, expected in ((search, (328, 119, 1080, 45)),
                           (_find(widget, "Señales y sistemas"), (692, 213, 352, 66))):
        assert _box(item) == pytest.approx(expected, abs=3)
    cards = [i for i in _items(_page(widget)) if i.property("route") and i.isVisible()]
    sizes = {i.property("text"): (i.width(), i.height()) for i in cards}
    assert sizes["Física"] == pytest.approx((352, 119), abs=3)
    assert sizes["Transformar"] == pytest.approx((352, 104), abs=3)
    assert sizes["Control"] == pytest.approx((352, 89), abs=3)


@pytest.mark.parametrize("width", [1440, 800, 480, 390])
@pytest.mark.parametrize("theme", [{}, {"mode": "dark"}, {"contrast": "high"},
                                   {"vision": "daltonismo"}])
def test_nothing_overflows(screen, width, theme):
    widget, _nav, _labs = screen(width, **theme)
    page = _page(widget)
    left, _y, w, _h = _box(page)
    cards = [i for i in _items(page) if i.property("route") and i.isVisible()]
    assert len(cards) == 18  # 3 recientes + 15 herramientas
    for card in cards:
        x, _cy, cw, _ch = _box(card)
        assert left - 1 <= x and x + cw <= left + w + 1


def test_cards_and_subject_tools_open_their_lab(screen):
    widget, nav, _labs = screen()
    _find(widget, "Aeroespacial").clicked.emit()
    assert nav.current == "engineering/aerospace"
    nav.back()
    QTest.qWait(80)
    _find(widget, "Convolución y correlación").clicked.emit()
    assert nav.current == "engineering/signals"


def test_search_with_the_keyboard(screen):
    widget, nav, labs = screen()
    widget.activateWindow()
    widget.setFocus()
    box = _page(widget).findChild(QObject, "labSearch")
    box.forceActiveFocus()
    QTest.keyClicks(widget, "routh")
    assert labs.query == ""  # como en la maqueta, busca al pulsar Enter
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(50)
    page = _page(widget)
    assert labs.tools[0]["name"] == "Control"
    assert not page.findChild(QObject, "recentBlock").property("visible")
    assert not page.findChild(QObject, "subjectsBlock").property("visible")
    nav.go("home")
    nav.back()  # la búsqueda sigue puesta al volver
    QTest.qWait(80)
    box = _page(widget).findChild(QObject, "labSearch")
    assert box.property("text") == "routh"
    box.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Escape)
    assert labs.query == "" and len(labs.tools) == 15
    labs.search("zzz")
    QTest.qWait(50)
    assert _page(widget).findChild(QObject, "noResults").property("visible")


def test_tab_focus_scrolls_into_view(screen):
    widget, nav, _labs = screen(height=600)
    widget.activateWindow()
    widget.setFocus()
    page = _page(widget)
    card = _find(widget, "Aeroespacial")
    assert page.property("contentY") == 0
    card.forceActiveFocus(Qt.TabFocusReason)
    QTest.qWait(50)
    _x, y, _w, h = _box(card)
    assert page.property("contentY") > 0 and y + h <= 600
    QTest.keyClick(widget, Qt.Key_Return)
    assert nav.current == "engineering/aerospace"


def test_assign_dialog(screen):
    widget, _nav, labs = screen()
    _find(widget, "asignar").clicked.emit()
    QTest.qWait(300)
    dialog = _page(widget).findChild(QObject, "assignDialog")
    assert dialog.property("visible")
    box = next(i for i in _items(dialog.property("contentItem"))
               if i.property("text") == "Control" and i.metaObject().indexOfSignal("toggled()") >= 0)
    at = box.mapToScene(QPointF(9, box.height() / 2)).toPoint()
    QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, at)
    next(i for i in _items(dialog.property("footer")) if i.objectName() == "formSave").clicked.emit()
    QTest.qWait(300)
    assert [link["name"] for link in labs.subjects[1]["links"]] == ["Control"]
    assert _find(widget, "cambiar")


def test_without_data_only_the_labs_are_shown(qapp, qtbot):
    widget = qml_nav.create_shell(nav := qml_nav.Nav())
    qtbot.addWidget(widget)
    widget.resize(1440, 900)
    widget.show()
    nav.go("labs")
    labs = widget.rootContext().contextProperty("labs")
    qtbot.waitUntil(lambda: not labs.busy, timeout=30000)
    page = _page(widget)
    assert not page.findChild(QObject, "recentBlock").property("visible")
    assert not page.findChild(QObject, "subjectsBlock").property("visible")
    assert len(labs.tools) == 15
