# SPDX-License-Identifier: MIT
"""UI-3: puente y pantalla del calendario."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from test_qml_subjects import (SID, _box, _click, _fill, _items, _named, _overflowing, _page, _top,  # noqa: E402, F401
                               core, screen)

TODAY = date.today()
MON = TODAY - timedelta(days=TODAY.weekday())


def es(day):
    return day.strftime("%d/%m/%Y")


@pytest.fixture
def agenda(qapp, core):  # noqa: F811
    from academic_core.ui.qml_calendar import CalendarBridge
    for region in ("es", "ct"):  # que el día en que se pase la prueba no cambie el resultado
        core.school_calendar.set_region(region, False)
    bridge = CalendarBridge(core)
    bridge.refresh()
    return bridge


def lesson(**k):
    return {"id": "", "subject": SID, "kind": "teoria", "weekday": 3, "start": "10", "end": "12:00", "room": "A1",
            "weeks": 1, "dayType": 0, "first": es(MON), "last": es(MON + timedelta(days=40)), **k}


def todo(**k):
    return {"id": "", "kind": 0, "title": "Entrega 1", "day": es(MON + timedelta(days=2)), "start": "", "end": "",
            "room": "", "subject": SID, **k}


# -- puente --------------------------------------------------------------------------------

def test_classes(agenda):
    for wrong in ({"subject": ""}, {"start": ""}, {"end": "9:00"}, {"start": "25"}, {"last": es(MON - timedelta(days=1))}):
        assert not agenda.saveClass(lesson(**wrong)) and agenda.formError, wrong
    assert agenda.classes == [] and agenda.saveClass(lesson()) and agenda.formError == ""
    block = agenda.days[2]["timed"][0]
    assert (block["title"], block["note"], block["time"], block["from"]) == (
        "Senyals i Sistemes", "Teoría · A1", "10:00–12:00", 600)
    row = agenda.classes[0]
    assert agenda.saveClass(lesson(id=row["id"], weekday=4, dayType=1, weeks=2))
    assert len(agenda.classes) == 1 and "cada 2 semanas · solo días A" in agenda.classes[0]["note"]
    assert agenda.days[2]["timed"] == [] and agenda.days[3]["timed"][0]["tag"] == "A"
    agenda.removeClass(row["id"])
    assert agenda.classes == []


def test_activities(agenda, core):  # noqa: F811
    assert not agenda.saveActivity(todo(title="")) and agenda.formError
    assert agenda.saveActivity(todo(end="23:59")) and agenda.saveActivity(todo(title="Suelta", subject=""))
    first, loose = sorted(agenda.days[2]["allday"], key=lambda i: i["title"])
    assert (first["text"], first["subject"], loose["subject"]) == ("Entrega 1 · 23:59", SID, "")
    assert agenda.saveActivity(todo(id=first["id"], title="Entrega 2", start="10:00", end="11:00"))
    assert agenda.days[2]["timed"][0]["title"] == "Entrega 2"
    assert core.planning.all_tasks()[0].kind == "entrega"  # editar no cambia el tipo
    agenda.finish(first["id"], True)
    assert agenda.days[2]["timed"][0]["state"] == "hecha"
    agenda.removeActivity(first["id"])
    assert agenda.days[2]["timed"] == [] and len(core.planning.all_tasks()) == 1


def test_a_clash_is_counted_and_goes_away_with_a_day_off(agenda):
    assert agenda.saveClass(lesson()) and agenda.saveActivity(todo(start="11:00", end="13:00"))
    assert agenda.clashes == 1 and all(i["clash"] for i in agenda.days[2]["timed"])
    period = {"kind": "no_lectivo", "title": "", "first": es(MON + timedelta(days=2)), "last": "", "follows": 1}
    assert not agenda.addPeriod({**period, "first": "mañana quizá"}) and agenda.formError
    assert agenda.addPeriod(period) and agenda.clashes == 0
    assert agenda.days[2]["allday"][0]["text"] == "No lectivo · 1 clase anulada"
    agenda.removePeriod(agenda.periods[0]["id"])
    assert agenda.clashes == 1 and agenda.periods == []


def test_following_another_weekday(agenda):
    assert agenda.saveClass(lesson())
    monday = {"kind": "horario", "title": "", "first": es(MON), "last": "", "follows": 3}
    assert agenda.addPeriod(monday)
    assert len(agenda.days[0]["timed"]) == 1 and agenda.days[0]["follows"] == "horario del miércoles"


def test_painting_days(agenda, core):  # noqa: F811
    agenda.setBrush(1)
    assert agenda.view == "month"
    agenda.pressDay(MON.isoformat())
    agenda.setBrush(2)
    agenda.pressDay((MON + timedelta(days=1)).isoformat())
    assert core.school_calendar.day_types() == {MON: "A", MON + timedelta(days=1): "B"}
    agenda.setBrush(0)
    agenda.pressDay(MON.isoformat())
    assert list(core.school_calendar.day_types().values()) == ["B"]
    agenda.setBrush(-1)
    agenda.pressDay(MON.isoformat())
    assert agenda.view == "day" and agenda.days[0]["iso"] == MON.isoformat()
    agenda.setView("month")
    agenda.setBrush(1)
    agenda.setView("week")
    assert agenda.brush == -1  # fuera del mes no se queda pintando


def test_moving_around(agenda):
    assert agenda.atToday and len(agenda.days) == 7
    title = agenda.title
    agenda.move(1)
    assert not agenda.atToday and agenda.days[0]["iso"] == (MON + timedelta(days=7)).isoformat()
    agenda.move(0)
    assert agenda.title == title
    mini = agenda.miniTitle
    agenda.moveMini(1)
    assert agenda.miniTitle != mini and agenda.title == title
    agenda.setView("list")
    assert len(agenda.days) == 14
    agenda.setView("ninguna")
    assert agenda.view == "list"


def test_term_dates_and_proposed_dates(agenda):
    q1 = agenda.terms[0]
    assert q1["dates"] == "Sin fechas" and agenda.termOf(SID) == {"first": "", "last": ""}
    assert not agenda.setTermDates(q1["id"], es(TODAY), es(TODAY - timedelta(days=1))) and agenda.formError
    assert agenda.setTermDates(q1["id"], es(MON - timedelta(days=90)), es(MON - timedelta(days=8)))
    assert agenda.termOf(SID)["last"] == es(MON - timedelta(days=8)) and agenda.gap["title"] == "Sin clases"


def _ics(tmp_path, *events):
    path = tmp_path / "a.ics"
    path.write_text("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + "".join(
        f"BEGIN:VEVENT\r\nUID:{i}\r\nSUMMARY:{t}\r\nCATEGORIES:{c}\r\nDTSTART:{MON:%Y%m%d}T120000\r\nEND:VEVENT\r\n"
        for i, (t, c) in enumerate(events)) + "END:VCALENDAR\r\n", encoding="utf-8")
    return str(path)


def test_ics(agenda, core, tmp_path):  # noqa: F811
    path = _ics(tmp_path, ("Entrega P4", "Càlcul"), ("Reunión", "Otro curso"))
    assert agenda.loadIcs(path)
    assert [(r["state"], r["on"]) for r in agenda.ics] == [("Seguro", True), ("Revisar", False)]
    assert agenda.icsChosen == 1 and core.planning.all_tasks() == []  # mirar no guarda
    agenda.toggleIcs(1)
    agenda.toggleIcs(0)
    assert agenda.applyIcs() and [t.title for t in core.planning.all_tasks()] == ["Reunión"]
    assert "1 añadidas" in next(s["note"] for s in agenda.sources if s["name"].startswith("Atenea"))
    assert agenda.loadIcs(path) and agenda.ics[1]["state"] == "Ya está" and not agenda.ics[1]["on"]
    (tmp_path / "b.ics").write_text("hola", encoding="utf-8")
    assert not agenda.loadIcs(str(tmp_path / "b.ics")) and agenda.formError
    assert not agenda.loadIcs(str(tmp_path / "nada.ics")) and agenda.formError


def test_export(agenda, tmp_path, monkeypatch):
    from academic_core.ui import qml_calendar
    assert agenda.saveClass(lesson())
    out = tmp_path / "sale.ics"
    monkeypatch.setattr(qml_calendar.QFileDialog, "getSaveFileName", lambda *_a: (str(out), ""))
    agenda.exportIcs()
    assert out.read_bytes().startswith(b"BEGIN:VCALENDAR\r\n") and b"RRULE" in out.read_bytes()


def test_a_failing_store_shows_an_error(agenda, core, monkeypatch):  # noqa: F811
    def broken(*_a):
        raise RuntimeError("base dañada")
    monkeypatch.setattr(core.series, "all", broken)
    agenda.refresh()
    assert agenda.errorMessage


# -- pantalla ------------------------------------------------------------------------------

@pytest.fixture
def full(agenda):
    """Un poco de todo, con nombres largos."""
    assert agenda.setTermDates(agenda.terms[0]["id"], es(MON - timedelta(days=60)), es(MON + timedelta(days=60)))
    for n, kind in enumerate((1, 2, 1, 2)):
        agenda.setBrush(kind)
        agenda.pressDay((MON + timedelta(days=n + 1)).isoformat())
    agenda.setBrush(-1)
    assert agenda.saveClass(lesson()) and agenda.saveClass(lesson(weekday=1))
    assert agenda.saveClass(lesson(weekday=5, dayType=1)) and agenda.saveClass(lesson(weekday=5, dayType=2, kind="laboratorio"))
    assert agenda.addPeriod({"kind": "no_lectivo", "title": "Un puente con un nombre bastante largo", "first": es(MON), "last": "", "follows": 1})
    for n in range(4):
        assert agenda.saveActivity(todo(kind=n, title=f"Actividad con un nombre realmente largo {n}"))
    assert agenda.saveActivity(todo(start="11:00", end="12:30", kind=2))
    return agenda


def _bridge(widget):
    return widget.rootContext().contextProperty("agenda")


def test_geometry_matches_the_mockup(screen, full):  # noqa: F811
    """Medido en `proto.html#calendar` a 1440×900: tarjeta de x=104 a 1120 y columna de 270."""
    widget, _nav = screen("calendar")
    x, y, w, _h = _box(_named(widget, "calendarCard"))
    assert (x, w) == pytest.approx((104, 1016), abs=3) and y == pytest.approx(140, abs=4)
    blocks = [i for i in _items(_top(widget)) if i.objectName() == "calendarBlock"]
    long = max(b.height() for b in blocks)
    assert long == 76  # dos horas a 40 px, menos el aire


@pytest.mark.parametrize("theme", [{}, {"mode": "dark", "contrast": "high"}])
@pytest.mark.parametrize("width", [1440, 800, 480, 390])
def test_nothing_overflows(screen, full, width, theme):  # noqa: F811
    widget, _nav = screen("calendar", width=width, **theme)
    page = _page(widget)
    for view in ("week", "day", "month", "list"):
        _bridge(widget).setView(view)
        QTest.qWait(60)
        found = _overflowing(page)
        if view == "week" and width < 800:  # la semana se desplaza de lado dentro de su tarjeta
            grid = next(i for i in _items(page) if i.metaObject().className().startswith("CalendarGrid"))
            inside = {i.property("text") for i in _items(grid)}
            found = [f for f in found if f[1] not in inside]
        assert found == [], view


@pytest.mark.parametrize("width", [1440, 480, 390])
def test_the_setup_dialog_fits(screen, full, width):  # noqa: F811
    widget, _nav = screen("calendar", width=width)
    dialog = widget.rootObject().findChild(QObject, "calendarSetup")
    dialog.setProperty("visible", True)
    left = (width - dialog.property("width")) / 2
    for tab in range(4):
        _named(widget, "setupTabs").setProperty("currentIndex", tab)
        QTest.qWait(120)
        content = dialog.property("contentItem")
        tabs = set(_items(_named(widget, "setupTabs")))
        for i in _items(content):
            if i.isVisible() and i not in tabs and i.metaObject().className().startswith(("AcText", "AcField", "AcButton", "AcCombo", "AcDate")):
                x, _y, w, _h = _box(i)
                assert left - 1 <= x and x + w <= width - left + 1, (tab, i.property("text"), x, w)


def test_a_class_can_be_added_opened_and_deleted(screen, agenda, core):  # noqa: F811
    widget, _nav = screen("calendar")
    _click(widget, _named(widget, "manage"))
    _named(widget, "setupTabs").setProperty("currentIndex", 1)
    QTest.qWait(80)
    _click(widget, _named(widget, "addClass"))
    QTest.qWait(200)
    for name, text in (("classStart", "10:00"), ("classEnd", "12:00"), ("classFirst", es(MON)), ("classLast", es(MON + timedelta(days=9)))):
        _fill(widget, name, text)
    form = _top(widget).window().findChild(QObject, "classForm") or next(
        i for i in widget.rootObject().findChildren(QObject) if i.objectName() == "classForm")
    form.metaObject().invokeMethod(form, "submit")
    QTest.qWait(200)
    assert len(core.series.all()) == 1 and not form.property("visible")
    widget.rootObject().findChild(QObject, "calendarSetup").setProperty("visible", False)
    QTest.qWait(200)
    block = _named(widget, "calendarBlock")
    block.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(200)
    _click(widget, _named(widget, "detailRemove"))
    QTest.qWait(200)
    assert len(core.series.all()) == 1  # pregunta antes
    accept = next(i for i in _items(_top(widget)) if i.isVisible() and i.property("text") == "Eliminar"
                  and i.metaObject().className().startswith("AcButton"))
    _click(widget, accept)
    assert core.series.all() == []


def test_an_activity_is_added_and_the_month_is_painted(screen, agenda, core):  # noqa: F811
    widget, _nav = screen("calendar")
    _click(widget, _named(widget, "newActivity"))
    QTest.qWait(200)
    _fill(widget, "activityTitle", "Entrega nueva")
    _fill(widget, "activityDay", es(MON))
    form = widget.rootObject().findChild(QObject, "activityDialog")
    form.metaObject().invokeMethod(form, "submit")
    QTest.qWait(200)
    assert [t.title for t in core.planning.all_tasks()] == ["Entrega nueva"]
    _click(widget, _named(widget, "paint"))
    QTest.qWait(100)
    _click(widget, _named(widget, "monthDay"))
    assert list(core.school_calendar.day_types().values()) == ["A"]


def test_the_subject_page_shows_the_same_week(screen, full):  # noqa: F811
    widget, _nav = screen("learn/subject/planning")
    texts = {i.property("text") for i in _items(_page(widget)) if i.isVisible()}
    assert "A" in texts and any("Un puente" in str(t) for t in texts)
