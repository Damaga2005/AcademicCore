# SPDX-License-Identifier: MIT
"""UI-4: puentes y pantallas de asignaturas."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("PySide6")

import shiboken6  # noqa: E402
from PySide6.QtCore import QCoreApplication, QObject, QPointF, Qt, qInstallMessageHandler  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from academic_core.ui import qml_nav  # noqa: E402

SID = "subject:senyals-i-sistemes"
TABS = ("summary", "activities", "grades", "planning", "guide")


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    svc = app.svc
    degree = svc.create_degree(svc.create_university("ETSETB").stable_id, "GREELEC")
    year = svc.create_year(degree.stable_id, "2026-27")
    terms = [svc.create_term(year.stable_id, f"Q{i}", "cuatrimestre", i).stable_id for i in (1, 2)]
    for code, name, course, term, state, grade in (
            ("230913", "Senyals i Sistemes", 2, 0, "cursando", None),
            ("230903", "Càlcul", 1, 0, "cursando", None),
            ("230904", "Àlgebra Lineal", 1, 0, "superada", "7.2"),
            ("230905", "Anàlisi de Circuits", 1, 1, "superada", "6.8"),
            ("230920", "Un nom d'assignatura realment molt llarg que no cap en una sola línia", 2, 1,
             "pendiente", None)):
        s = svc.create_subject(name, terms[term], code=code, credits=6.0, course=course)
        s.state, s.final_grade = state, grade
        svc.update_subject(s)
    return app


@pytest.fixture
def nav(qapp, core):
    return qml_nav.Nav(core=core)


@pytest.fixture
def sheet(nav):
    from academic_core.ui.qml_subjects import CourseBridge
    nav.openSubject(SID)
    return CourseBridge(nav)


def _parts(*rows):
    return [{"id": "", "name": n, "weight": w, "count": c, "min_grade": ""} for n, w, c in rows]


# -- puentes -------------------------------------------------------------------------------

def test_plan_bridge(qapp, core):
    from academic_core.ui.qml_subjects import PlanBridge
    plan = PlanBridge(core)
    plan.refresh()
    assert plan.count == 5 and [c["name"] for c in plan.current] == ["Càlcul", "Senyals i Sistemes"]
    assert plan.summary["done"] == "12" and plan.summary["mean"] == "7" and plan.summary["total"] == ""
    assert not plan.setTotal("mil") and plan.formError
    assert plan.setTotal("240") and plan.formError == "" and plan.summary["percent"] == "5"
    plan.search("calcul")
    assert plan.shownCount == 1 and plan.filtered
    plan.clearFilters()
    state = next(f for f in plan.filters if f["key"] == "state")
    plan.toggle("state", next(o["value"] for o in state["options"] if o["label"] == "Superada"))
    assert plan.shownCount == 2 and plan.sections
    plan.setView("table")
    assert len(plan.table) == 2 and plan.sections == []


def test_create_subject(qapp, core):
    from academic_core.ui.qml_subjects import PlanBridge
    plan = PlanBridge(core)
    plan.refresh()
    good = {"name": "Àudio", "code": "X", "ects": "4,5", "kind": "optativa", "course": 3,
            "term": plan.terms[0]["id"], "state": "pendiente"}
    for wrong in ({"name": " "}, {"ects": "muchos"}, {"term": ""}, {"name": "CÀLCUL"}):
        assert plan.create({**good, **wrong}) == "" and plan.formError, wrong
    assert core.academic.get_subject("subject:calcul").code == "230903"  # la de antes, intacta
    sid = plan.create(good)
    made = core.academic.get_subject(sid)
    assert (made.name, made.credits, made.kind, made.course) == ("Àudio", 4.5, "optativa", 3)
    assert plan.count == 6


def test_activities(sheet, core):
    day = date.today() + timedelta(days=5)
    new = {"kind": 2, "title": "Parcial", "day": day.strftime("%d/%m/%Y"), "start": "15", "end": "17:00", "room": "C5"}
    for wrong in ({"title": ""}, {"day": "pronto"}, {"start": "25"}, {"end": "14:00"}):
        assert not sheet.addActivity({**new, **wrong}) and sheet.formError, wrong
    assert sheet.activities == []
    assert sheet.addActivity(new) and sheet.formError == ""
    row = sheet.activities[0]
    assert (row["title"], row["state"], row["pending"]) == ("Parcial", "Pendiente", True)
    assert sheet.upcoming[0]["note"].endswith("C5")
    sheet.finish(row["id"], True)
    assert not sheet.activities[0]["pending"] and sheet.upcoming == []
    assert sheet.activityCounts == ["Todas · 1", "Pendientes · 0", "Hechas · 1"]
    assert sheet.removeActivity(row["source"], row["id"]) and sheet.activities == []


def test_topics(sheet, core):
    assert sheet.saveTopic("", "Convolución", "a · b") and sheet.saveTopic("", "Fourier", "")
    assert not sheet.saveTopic("", "convolucion", "") and "Ya hay" in sheet.formError
    seen = []
    sheet.changed.connect(lambda: seen.append(1))
    sheet.rate("Convolución", 2)
    assert not seen and [t["rating"] for t in sheet.topics] == [2, -1]
    first = sheet.topics[0]
    assert sheet.saveTopic(first["id"], "Convolución lineal", "a")
    assert [(t["title"], t["rating"]) for t in sheet.topics] == [("Convolución lineal", 2), ("Fourier", -1)]
    assert sheet.removeTopic(first["id"]) and [t["title"] for t in sheet.topics] == ["Fourier"]
    assert core.personal.concepts(SID) == []


def test_grades(sheet):
    assert sheet.grades == {}
    assert not sheet.saveParts("", "E", _parts(("", "30", "1"))) and sheet.formError
    assert sheet.saveParts("", "E", _parts(("Control", "30", "1"), ("Laboratorio", "10", "4"), ("Final", "60", "1")))
    control, lab, _final = sheet.grades["parts"]
    assert not sheet.setScore(control["tests"][0]["id"], "11") and sheet.formError
    assert sheet.setScore(control["tests"][0]["id"], "6,4")
    for test, mark in zip(lab["tests"], ("8,5", "7.5")):
        assert sheet.setScore(test["id"], mark)
    g = sheet.grades  # las cifras de la maqueta
    assert (g["obtained"], g["evaluated"], g["lost"], g["pending"], g["mean"], g["needed"], g["percent"]) == (
        "2,32", "3,5", "1,18", "6,5", "6,63", "4,2", "35")
    assert sheet.setScore(control["tests"][0]["id"], "") and sheet.grades["evaluated"] == "0,5"
    assert sheet.removeScheme(g["id"]) and sheet.grades == {}


def test_other_goals_and_supposed_marks(sheet, core):
    assert sheet.saveParts("", "E", [{"id": "", "name": "Control", "weight": "40", "count": "1", "min_grade": ""},
                                     {"id": "", "name": "Final", "weight": "60", "count": "1", "min_grade": "4"}])
    control, final = (p["tests"][0]["id"] for p in sheet.grades["parts"])
    assert sheet.setScore(control, "8")                                             # 3,2 puntos seguros
    goals = {g["name"]: (g["needed"], g["note"]) for g in sheet.grades["goals"]}     # (5 − 3,2)/0,6 = 3; (7 − 3,2)/0,6 = 6,33 → 6,4; (9 − 3,2)/0,6 = 9,67 → 9,7
    assert [goals[n][0] for n in ("Aprobado", "Notable", "Sobresaliente", "Diez")] == ["3", "6,4", "9,7", "—"]
    assert "ni con un 10" in goals["Diez"][1]
    assert [r["name"] for r in sheet.grades["guess"]["rows"]] == ["Final"] and sheet.grades["guess"]["text"] == ""
    sheet.suppose(final, "7")
    assert sheet.grades["guess"]["text"] == "Te quedaría un 7,4: aprobarías." and sheet.grades["guess"]["good"]
    sheet.suppose(final, "3,5")                                                     # 5,3, pero por debajo del mínimo
    g = sheet.grades["guess"]
    assert "5,3" in g["text"] and "nota mínima" in g["text"] and not g["good"] and g["low"] == ["Final pide al menos un 4."]
    sheet.suppose(final, "2")
    assert "suspenderías" in sheet.grades["guess"]["text"]
    sheet.suppose(final, "once")
    assert sheet.grades["guess"]["error"] and sheet.grades["guess"]["rows"][0]["mark"] == "2"
    assert next(c for c in core.evaluation.schemes(sheet._open)[0].components if c.name == "Final").score is None   # no se guarda
    sheet.suppose(final, "")
    assert sheet.grades["guess"]["text"] == "" and sheet.grades["guess"]["error"] == ""
    assert sheet.setScore(final, "6") and sheet.grades["goals"] == [] and sheet.grades["guess"]["rows"] == []


def test_supposing_only_part_of_what_is_left(sheet):
    assert sheet.saveParts("", "E", _parts(("Control", "40", "1"), ("Final", "60", "1")))
    sheet.suppose(sheet.grades["parts"][0]["tests"][0]["id"], "5")
    assert sheet.grades["guess"]["text"] == "Llevarías 2 de 4 evaluados; para el 5, un 5 de media en lo demás."


def test_staff_and_links(sheet, core):
    person = {"id": "", "name": "Ada Lovelace", "role": "", "groups": "G1", "email": "", "office": "", "virtual": ""}
    assert not sheet.saveStaff({**person, "virtual": "mi sala"}) and sheet.staff == []
    assert sheet.saveStaff(person) and not sheet.saveStaff(person)
    ada = sheet.staff[0]
    assert (ada["initials"], ada["note"]) == ("AL", "Docente · G1")
    # el mismo profesor en otra asignatura no pierde nada al quitarlo de aquí
    from academic_core.domain.entities import SubjectStaff
    core.academic.attach_staff(SubjectStaff("subject:calcul", ada["id"], "responsable"))
    assert sheet.saveStaff({**person, "id": ada["id"], "groups": "G2", "role": "laboratorio"})
    assert sheet.staff[0]["note"] == "Laboratorio · G2"
    assert sheet.removeStaff(ada["id"]) and sheet.staff == []
    assert len(core.academic.staff_of("subject:calcul")) == 1
    assert not sheet.addLink("Malo", "javascript:alert(1)")
    assert sheet.addLink("Atenea", "https://atenea.upc.edu/") and sheet.links[0]["name"] == "Atenea"
    assert sheet.removeLink(sheet.links[0]["id"]) and sheet.links == []


def test_only_web_links_are_opened(sheet, monkeypatch):
    from academic_core.ui import qml_subjects
    opened = []
    monkeypatch.setattr(qml_subjects.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    sheet.openLink("file:///etc/passwd")
    sheet.openLink("https://atenea.upc.edu/")
    assert opened == ["https://atenea.upc.edu/"]


def test_edit_state_and_delete_subject(sheet, nav, core):
    info = sheet.info
    values = {k: info[k] for k in ("name", "code", "ects", "kind", "course", "term", "state", "description",
                                   "virtual", "final")}
    assert not sheet.saveSubject({**values, "virtual": "atenea"}) and sheet.info == info
    assert sheet.saveSubject({**values, "name": "Senyals", "final": "8,1"}) and nav.subjectName == "Senyals"
    assert core.academic.get_subject(SID).final_grade == "8.1" and sheet.info["final"] == "8,1"
    sheet.setState("superada")
    assert sheet.info["stateLabel"] == "Superada"
    sheet.saveTopic("", "Tema", "")
    said = []
    sheet.said.connect(said.append)
    assert not sheet.removeSubject() and "Tiene temas" in said[-1]
    sheet.removeTopic(sheet.topics[0]["id"])
    assert sheet.removeSubject() and core.academic.get_subject(SID) is None
    assert nav.current == "learn/subjects" and nav.subjectId == "" and not sheet.ready


def test_a_failing_store_shows_an_error(qapp, core, monkeypatch):
    from academic_core.ui.qml_subjects import PlanBridge

    def broken(*_a):
        raise RuntimeError("base dañada")
    monkeypatch.setattr(core.academic, "all_subjects", broken)
    plan = PlanBridge(core)
    plan.refresh()
    assert plan.errorMessage and plan.count == 0


# -- pantallas -----------------------------------------------------------------------------

_alive = []  # si se recoge el envoltorio de la página, PySide invalida los de sus hijos


def _class(item):
    """El nombre de su tipo. El envoltorio de `metaObject()` se suelta en el acto: si queda vivo y Qt reutiliza su
    dirección, PySide devuelve un `QMetaObject` donde había un elemento."""
    meta = item.metaObject()
    name = meta.className()
    shiboken6.invalidate(meta)
    return name


def _items(item):
    if item is None or not isinstance(item, QQuickItem) or not shiboken6.isValid(item):
        return
    _alive.append(item)
    for child in item.childItems():
        if not isinstance(child, QQuickItem) or not shiboken6.isValid(child):
            continue
        _alive.append(child)
        yield child
        yield from _items(child)


@pytest.fixture
def screen(qapp, core, monkeypatch):
    messages: list[str] = []
    previous = qInstallMessageHandler(lambda _t, _c, m: messages.append(m))
    opened = []

    def build(route="learn/subjects", width=1440, height=900, **theme):
        nav = qml_nav.Nav(core=core)
        widget = qml_nav.create_shell(nav, **theme)
        widget.resize(width, height)
        widget.show()
        if route.startswith("learn/subject/"):
            nav.openSubject(SID)
        nav.go(route)
        QTest.qWait(100)
        widget.activateWindow()
        widget.setFocus()
        opened.append(widget)
        return widget, nav
    yield build
    _alive.clear()
    for widget in opened:
        widget.close()
        widget.deleteLater()
    QCoreApplication.processEvents()
    qInstallMessageHandler(previous)
    problems = [m for m in messages if ".qml" in m or "svg" in m.lower()]
    assert not problems, problems[:5]


def _page(widget):
    _alive.append(widget.rootObject().findChild(QObject, "screen").property("item"))
    return _alive[-1]


def _top(widget):
    """La ventana entera: los diálogos no cuelgan de la página."""
    _alive.append(widget.quickWindow())
    return _alive[-1].contentItem()


def _all_named(widget, name):
    root = widget.rootObject()
    if root is not None and shiboken6.isValid(root):
        found = [i for i in root.findChildren(QObject, name) if isinstance(i, QQuickItem) and shiboken6.isValid(i) and i.isVisible()]
        if found:
            _alive.extend(found)
            return found
    top = _top(widget)
    return [i for i in _items(top) if i.objectName() == name and i.isVisible()]


def _named(widget, name):
    found = _all_named(widget, name)
    assert found, name
    return found[0]


def _click(widget, item, dx=None):
    at = item.mapToScene(QPointF(item.width() / 2 if dx is None else dx, item.height() / 2)).toPoint()
    QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, at)
    QTest.qWait(60)


def _fill(widget, name, text, index=0):
    field = _all_named(widget, name)[index]
    inner = next(i for i in _items(field) if _has_prop(i, "cursorPosition"))
    inner.forceActiveFocus()
    inner.setProperty("text", "")
    QTest.keyClicks(widget, text)
    assert inner.property("text") == text


def _has_prop(item, prop: str) -> bool:
    meta = item.metaObject()
    ok = meta.indexOfProperty(prop) >= 0
    shiboken6.invalidate(meta)
    return ok


def _box(item):
    at = item.mapToScene(QPointF(0, 0))
    return at.x(), at.y(), item.width(), item.height()


def _full(core):
    """Todo lleno, para que cada bloque se pinte."""
    from academic_core.ui.qml_subjects import CourseBridge
    nav = qml_nav.Nav(core=core)
    nav.openSubject(SID)
    s = CourseBridge(nav)
    for i, kind in enumerate((1, 0, 3)):
        assert s.addActivity({"kind": kind, "title": f"Actividad con un nombre bastante largo {i}", "start": "15:00",
                              "end": "17:00", "room": "C5-L2",
                              "day": (date.today() + timedelta(days=i)).strftime("%d/%m/%Y")})
    for i in range(3):
        assert s.saveTopic("", f"Transformada discreta de Fourier, correlació i espectre {i}", "Convolució · " * 12)
    assert s.saveParts("", "E", _parts(("Control a mig curs", "30", "1"), ("Laboratorio", "10", "4"), ("Final", "50", "1")))
    s.setScore(s.grades["parts"][0]["tests"][0]["id"], "6,4")
    assert s.saveStaff({"id": "", "name": "Francisco Vallverdú Bayés", "role": "responsable", "groups": "G11–13",
                        "email": "un.correo.muy.largo@ejemplo.invalid", "office": "D5-101", "virtual": "https://a.b/"})
    assert s.addLink("Un enlace con un nombre muy largo", "https://atenea.upc.edu/")
    core.plans.set_degree_plan("240")


def _overflowing(page):
    """Lo visible que se sale por los lados de la página (los diálogos van aparte)."""
    left, _y, width, _h = _box(page)
    out = []
    tabs = page.findChild(QObject, "subjectTabs") or page.findChild(QObject, "projectTabs")  # estas se desplazan de lado; se miran aparte
    scrolled = set(_items(tabs)) | {tabs} if tabs else set()
    for strip in _items(page):  # se desliza y recorta lo que no cabe: el que tiene que caber es su marco
        if _class(strip).startswith(("PickStrip", "SlideBar")):
            assert strip.property("clip")
            scrolled |= set(_items(strip)) - {strip}
    for i in _items(page):
        if i not in scrolled and i.isVisible() and i.width() and _class(i).startswith(("AcText", "AcCard", "AcButton", "AcSeg", "AcPill", "CardBack", "PickStrip", "SlideBar")):
            x, _iy, w, _ih = _box(i)
            if x < left - 1 or x + w > left + width + 1:
                out.append((_class(i), i.property("text"), x, w))
    return out


def test_front_page_geometry_matches_the_mockup(screen, core):
    """Medido en `proto.html#subjects` a 1440×900 (x y ancho; el alto depende de los datos)."""
    core.plans.set_degree_plan("240")
    widget, _nav = screen()
    x, y, w, h = _box(_named(widget, "progressCard"))
    assert (x, w) == pytest.approx((104, 1304), abs=3) and y == pytest.approx(140, abs=4)
    assert h == pytest.approx(75, abs=4)
    x, y, w, h = _box(_named(widget, "currentCard"))
    assert (x, w, h) == pytest.approx((104, 317, 165), abs=6) and y == pytest.approx(261, abs=6)


@pytest.mark.parametrize("theme", [{}, {"mode": "dark", "contrast": "high"}])
@pytest.mark.parametrize("width", [1440, 800, 480, 390])
def test_nothing_overflows(screen, core, width, theme):
    _full(core)
    widget, nav = screen(width=width, **theme)
    assert _overflowing(_page(widget)) == []
    plan = widget.rootContext().contextProperty("plan")
    plan.setView("table")
    QTest.qWait(60)
    assert _overflowing(_page(widget)) == [] and _named(widget, "tableRow")
    nav.openSubject(SID)
    for tab in TABS:
        nav.go(f"learn/subject/{tab}")
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == [], tab
        bar = _named(widget, "subjectTabs")
        name = next(i for i in _items(bar) if i.property("text") == bar.property("model").toVariant()[TABS.index(tab)])
        assert _box(name)[0] >= 0 and _box(name)[0] + name.width() <= width, tab


def test_search_filter_and_open(screen):
    widget, nav = screen()
    search = _named(widget, "planSearch")
    search.forceActiveFocus()
    QTest.keyClicks(widget, "algebra")
    QTest.qWait(60)
    plan = widget.rootContext().contextProperty("plan")
    assert plan.shownCount == 1 and search.property("activeFocus")
    QTest.keyClick(widget, Qt.Key_Escape)
    assert plan.shownCount == 5
    _click(widget, _named(widget, "filter_state"))
    QTest.qWait(200)
    popup = _page(widget).findChild(QObject, "filterPopup")
    assert popup.property("visible")
    box = next(i for i in _items(popup.property("contentItem")) if i.property("text") == "Superada")
    _click(widget, box, 10)
    assert plan.shownCount == 2 and popup.property("visible")  # se pueden marcar varias
    QTest.keyClick(widget, Qt.Key_Escape)
    QTest.qWait(250)
    _click(widget, _named(widget, "clearFilters"))
    assert plan.shownCount == 5
    card = _named(widget, "currentCard")
    card.forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(widget, Qt.Key_Return)
    assert nav.current == "learn/subject/summary" and nav.subjectName == "Càlcul"


def test_create_subject_from_the_form(screen, core):
    widget, nav = screen()
    _click(widget, _named(widget, "newSubject"))
    QTest.qWait(250)
    _click(widget, _named(widget, "formSave"))
    assert _named(widget, "formError").property("text") == "Falta el nombre"
    _fill(widget, "subjectName", "Robotica")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(250)
    assert nav.subjectId == "subject:robotica" and nav.current == "learn/subject/summary"


def test_tabs_and_empty_sheet(screen):
    widget, nav = screen("learn/subject/summary")
    tabs = _named(widget, "subjectTabs")
    grades = next(i for i in _items(tabs) if i.property("text") == "Notas" and i.metaObject().indexOfSignal("clicked()") >= 0)
    _click(widget, grades)
    assert nav.current == "learn/subject/grades" and _named(widget, "noScheme")
    nav.back()
    QTest.qWait(60)
    assert nav.current == "learn/subject/summary" and tabs.property("currentIndex") == 0
    nav.setSubject("")
    QTest.qWait(60)
    assert _named(widget, "noSubject")


def test_new_activity_dialog(screen):
    widget, _nav = screen("learn/subject/summary")
    _click(widget, _named(widget, "addActivity"))
    QTest.qWait(250)
    _fill(widget, "activityTitle", "Lab 4")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(60)
    assert "Fecha" in _named(widget, "formError").property("text")
    _fill(widget, "activityDay", (date.today() + timedelta(days=3)).strftime("%d/%m/%Y"))
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(250)
    sheet = widget.rootContext().contextProperty("sheet")
    assert [(a["title"], a["label"]) for a in sheet.activities] == [("Lab 4", "Entrega")]
    assert _named(widget, "upcomingCard")


def test_rating_a_topic_keeps_the_focus(screen, core):
    _full(core)
    widget, _nav = screen("learn/subject/summary", height=1400)
    rating = _named(widget, "rating")
    option = next(i for i in _items(rating) if i.property("text") == "Regular" and i.metaObject().indexOfSignal("clicked()") >= 0)
    _click(widget, option)
    assert rating.property("currentIndex") == 1
    assert widget.rootContext().contextProperty("sheet").topics[0]["rating"] == 1
    assert core.plans and core.personal.concepts(SID)[0].state == "flojo"


def test_marks_with_the_keyboard(screen, core):
    from PySide6.QtQuick import QQuickItem  # noqa: F401 — registra el tipo para activeFocusItem
    _full(core)
    widget, _nav = screen("learn/subject/summary")
    _click(widget, _named(widget, "recordGrade"))
    QTest.qWait(150)
    sheet = widget.rootContext().contextProperty("sheet")
    for mark in ("8", "7,5"):  # va a la primera sin nota y Enter pasa a la siguiente
        QTest.keyClicks(widget, mark)
        QTest.keyClick(widget, Qt.Key_Return)
        QTest.qWait(80)
    assert [t["score"] for t in sheet.grades["parts"][1]["tests"]] == ["8", "7,5", "", ""]
    QTest.keyClicks(widget, "12")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(80)
    assert sheet.formError and sheet.grades["parts"][1]["tests"][2]["score"] == ""


def test_a_mark_is_saved_when_leaving_the_field(screen, core):
    _full(core)
    widget, _nav = screen("learn/subject/summary")
    _click(widget, _named(widget, "recordGrade"))
    QTest.qWait(150)
    sheet = widget.rootContext().contextProperty("sheet")
    QTest.keyClicks(widget, "8")
    QTest.keyClick(widget, Qt.Key_Tab)
    QTest.qWait(80)
    QTest.keyClicks(widget, "6")  # el siguiente campo conserva el foco
    _click(widget, _named(widget, "subjectTitle"))
    tabs = _named(widget, "subjectTabs")
    _click(widget, next(i for i in _items(tabs) if i.property("text") == "Resumen"))
    assert [t["score"] for t in sheet.grades["parts"][1]["tests"]] == ["8", "6", "", ""]


@pytest.mark.parametrize("width", [390, 480, 1440])
def test_supposed_marks_on_the_screen(screen, width):
    widget, _nav = screen("learn/subject/grades", width, 1900)
    sheet = widget.rootContext().contextProperty("sheet")
    assert sheet.saveParts("", "E", _parts(("Primer control con un nombre bastante largo", "30", "1"), ("Laboratorio", "10", "4"), ("Final", "60", "1")))
    QTest.qWait(50)
    field = _named(widget, "guess:Final")
    _click(widget, field)
    field.setProperty("text", "5")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.qWait(80)
    assert _named(widget, "guessed").property("text").startswith("Llevarías 3 de 6") and _overflowing(_page(widget)) == []


def test_define_the_evaluation(screen):
    widget, _nav = screen("learn/subject/grades")
    _click(widget, _named(widget, "defineScheme"))
    QTest.qWait(250)
    _fill(widget, "partName", "Control")
    _fill(widget, "partWeight", "40")
    _fill(widget, "partWeight", "60", 1)
    assert _named(widget, "weightSum").property("text") == "Suma: 100 %"
    _click(widget, _named(widget, "formSave"))
    QTest.qWait(250)
    sheet = widget.rootContext().contextProperty("sheet")
    assert [(p["name"], p["weight"]) for p in sheet.grades["parts"]] == [("Control", "40"), ("Examen final", "60")]
    assert "<b>5</b>" in _named(widget, "neededSentence").property("text")


def test_week_navigation(screen):
    widget, _nav = screen("learn/subject/planning")
    sheet = widget.rootContext().contextProperty("sheet")
    assert sheet.weekNote == "esta semana" and _named(widget, "weekGrid")
    _click(widget, _named(widget, "nextWeek"))
    assert sheet.weekNote == "semana que viene"
    option = next(i for i in _items(_named(widget, "weekView")) if i.property("text") == "Lista"
                  and i.metaObject().indexOfSignal("clicked()") >= 0)
    _click(widget, option)
    assert _named(widget, "weekList") and _named(widget, "emptyWeek")


def test_without_an_app_the_screens_load(qapp, qtbot):
    widget = qml_nav.create_shell(nav := qml_nav.Nav())
    qtbot.addWidget(widget)
    widget.show()
    nav.go("learn/subjects")
    QTest.qWait(50)
    assert _named(widget, "emptyPlan")
    nav.go("learn/subject/summary")
    QTest.qWait(50)
    assert _named(widget, "noSubject")
