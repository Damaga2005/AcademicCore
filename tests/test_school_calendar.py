# SPDX-License-Identifier: MIT
"""UI-3, sin interfaz: festivos, días A/B, clases que se dan y lo que enseña el calendario."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from academic_core.application import calendar_view as cv
from academic_core.application import subject_overview as so
from academic_core.application.forms import FormError
from academic_core.domain import school_calendar as SC
from academic_core.domain.schedule import Series, expand_sessions

MON = date(2026, 12, 7)


@pytest.mark.parametrize("day", ["2000-04-23", "2008-03-23", "2011-04-24", "2016-03-27", "2024-03-31",
                                 "2025-04-20", "2026-04-05", "2027-03-28", "2038-04-25"])
def test_easter_against_known_dates(day):
    d = date.fromisoformat(day)
    assert SC.easter(d.year) == d


def test_holidays():
    got = SC.holidays(2026)
    assert got[date(2026, 4, 3)] == "Viernes Santo" and got[date(2026, 4, 6)] == "Lunes de Pascua"
    assert got[date(2026, 9, 11)] == "Diada" and len(got) == 14
    assert len(SC.holidays(2026, ("es",))) == 10 and SC.holidays(2026, ()) == {}


def _info(day, **k):
    return SC.DayInfo(day, **k)


def test_session_state():
    lab = Series("s", "laboratorio", 4, "15:00", "17:00", MON, MON + timedelta(days=60), day_type="A")
    thu = MON + timedelta(days=3)
    assert SC.session_state(lab, _info(thu, type="A")) == "si"
    assert SC.session_state(lab, _info(thu, type="B")) == "otro_tipo"
    assert SC.session_state(lab, _info(thu)) == "si"  # sin marcar no se esconde
    assert SC.session_state(lab, _info(thu, type="A", kind="festivo")) == "anulada"
    assert SC.session_state(lab, _info(thu + timedelta(days=1), type="A")) == ""
    # un miércoles que sigue el horario del jueves
    assert SC.session_state(lab, _info(thu - timedelta(days=1), type="A", follows=4)) == "si"
    assert SC.session_state(lab, _info(thu, type="A", follows=1)) == ""
    assert SC.session_state(lab, _info(MON - timedelta(days=4), type="A")) == ""


@pytest.mark.parametrize("interval", [1, 2])
@pytest.mark.parametrize("weekday", range(1, 8))
@pytest.mark.parametrize("shift", [0, 2, 6])
def test_plain_days_match_the_old_expansion(interval, weekday, shift):
    first = MON + timedelta(days=shift)
    s = Series("s", "teoria", weekday, "10:00", "12:00", first, first + timedelta(days=50), interval)
    days = [first + timedelta(days=i) for i in range(-10, 70)]
    assert [d for d in days if SC.session_state(s, _info(d)) == "si"] == expand_sessions(s)


def test_period_rules():
    for bad in (dict(kind="otro"), dict(last=MON - timedelta(days=1)), dict(kind="horario"), dict(follows=3)):
        with pytest.raises(ValueError):
            SC.Period(**{"kind": "no_lectivo", "title": "x", "first": MON, "last": MON, **bad})
    both = [SC.Period("examenes", "Finales", MON, MON), SC.Period("no_lectivo", "Puente", MON, MON)]
    assert SC.day_info(MON, both, {}, {}).title == "Puente"
    assert SC.day_info(MON, both, {}, {MON: "Fiesta"}).title == "Fiesta"


# -- con datos -----------------------------------------------------------------------------

@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    degree = app.svc.create_degree(app.svc.create_university("U").stable_id, "G")
    year = app.svc.create_year(degree.stable_id, "2026-27")
    app.terms = [app.svc.create_term(year.stable_id, f"Q{i}", "cuatrimestre", i) for i in (1, 2)]
    app.sid = app.svc.create_subject("Señales", app.terms[0].stable_id).stable_id
    return app


def _add(core, weekday, start, end, kind="teoria", **k):
    return core.calendar.add_series(core.sid, kind, weekday, start, end, date(2026, 9, 14), date(2026, 12, 23), **k)[0]


def test_the_mockup_week(core):
    """La semana de la maqueta: lunes no lectivo, martes Inmaculada, jueves A y viernes B."""
    _add(core, 1, "08:00", "10:00")
    _add(core, 2, "12:00", "14:00")
    lab = _add(core, 4, "15:00", "17:00", "laboratorio", day_type="A")
    other = _add(core, 4, "15:00", "17:00", "laboratorio", day_type="B")
    core.school_calendar.add_period("no_lectivo", "Puente", MON, MON)
    for n, kind in ((2, "A"), (3, "A"), (4, "B")):
        core.school_calendar.set_day_type(MON + timedelta(days=n), kind)
    got = {(s.day - MON).days: s.state for s in core.school_calendar.sessions(MON, MON + timedelta(days=2))}
    assert got == {0: "anulada", 1: "anulada"}
    thursday = MON + timedelta(days=3)
    assert {s.ref: s.state for s in core.school_calendar.sessions(thursday, thursday)} == {
        lab: "si", other: "otro_tipo"}
    found = cv.items(core, MON, MON + timedelta(days=6))
    assert cv.clashes(found) == 0  # A y B no chocan
    labs = [i for i in found if i.day == thursday]
    cv.lay_out(labs)
    assert labs[0].x == 0 and labs[0].width > labs[1].width and not labs[0].clash
    assert cv.cancelled_text(core.school_calendar.days(MON, MON)[0], found[:1]) == "No lectivo · 1 clase anulada"
    # la agenda y los avisos leen lo mismo
    assert [i.day for i in core.career.agenda(MON, MON + timedelta(days=6))] == [thursday]
    assert [c.ref for c in core.calendar.conflicts(thursday, "16:00", "18:00")] == [lab]
    assert core.calendar.conflicts(MON, "08:00", "09:00") == []
    assert [e["done"] for d in so.week(core, core.sid, MON) for e in d["events"]] == [True, True, False, True]


def test_turning_a_region_off_brings_the_class_back(core):
    _add(core, 5, "10:00", "12:00")
    diada = date(2026, 9, 11)
    assert core.school_calendar.days(diada, diada)[0].title == "Diada"
    core.school_calendar.set_region("ct", False)
    assert core.school_calendar.regions() == ("es",) and not core.school_calendar.days(diada, diada)[0].kind
    core.school_calendar.set_region("es", False)
    assert core.school_calendar.regions() == ()
    core.school_calendar.set_region("ct", True)
    assert core.school_calendar.regions() == ("ct",)


def test_periods_and_types_are_stored(core):
    school = core.school_calendar
    school.add_period("horario", "Sigue el jueves", date(2026, 12, 23), date(2026, 12, 23), 4)
    assert school.days(date(2026, 12, 23), date(2026, 12, 23))[0].weekday == 4
    with pytest.raises(FormError):
        school.add_period("festivo", "x", MON, MON - timedelta(days=1))
    with pytest.raises(ValueError):
        school.set_day_type(MON, "C")
    school.set_day_type(MON, "A")
    school.set_day_type(MON, "B")
    assert school.day_types() == {MON: "B"}
    school.set_day_type(MON, "")
    assert school.day_types() == {}
    school.delete_period(school.periods()[0].id)
    assert school.periods() == []


def test_classes_can_be_changed_and_deleted(core):
    from dataclasses import replace

    from academic_core.application.school_calendar import as_series
    # contador atascado, como en las bases antiguas: la clase nueva no puede fallar
    first = _add(core, 1, "08:00", "10:00")
    core.academic.save_counters({"series": 0})
    second = _add(core, 2, "08:00", "10:00")
    assert first != second and len(core.series.all()) == 2
    row = next(r for r in core.series.all() if r["stable_id"] == first)
    core.calendar.update_series(first, replace(as_series(row), room="A1", day_type="B", weekday=3))
    changed = next(as_series(r) for r in core.series.all() if r["stable_id"] == first)
    assert (changed.room, changed.day_type, changed.weekday) == ("A1", "B", 3)
    core.calendar.delete_series(second)
    assert [r["stable_id"] for r in core.series.all()] == [first]


def test_the_exported_file_skips_the_days_without_class(core):
    _add(core, 2, "12:00", "14:00")
    core.school_calendar.add_period("horario", "Sigue el martes", date(2026, 12, 23), date(2026, 12, 23), 2)
    text = core.calendar.export_ics("20261201T000000Z")
    assert "EXDATE:20261208T120000" in text and "RDATE:20261223T120000" in text
    assert text.count("EXDATE") == 1


# -- vistas --------------------------------------------------------------------------------

@pytest.mark.parametrize("view,day,first,last", [
    ("week", date(2026, 12, 13), MON, date(2026, 12, 13)),
    ("month", date(2026, 12, 20), date(2026, 11, 30), date(2027, 1, 3)),
    ("month", date(2027, 2, 10), date(2027, 2, 1), date(2027, 2, 28)),
    ("day", MON, MON, MON), ("list", MON, MON, date(2026, 12, 20))])
def test_window(view, day, first, last):
    assert cv.window(view, day) == (first, last)


def test_move_and_title():
    assert cv.move("month", date(2026, 12, 31), 1) == date(2027, 1, 1)
    assert cv.move("month", date(2027, 1, 31), -1) == date(2026, 12, 1)
    assert cv.move("week", MON, -1) == date(2026, 11, 30)
    assert cv.title("week", MON) == "7 – 13 diciembre 2026" and cv.title("month", MON) == "Diciembre 2026"
    assert cv.title("day", MON) == "Lunes, 7 de diciembre de 2026"


def _item(start, end, state="si"):
    return cv.Item(start, "class", "", "", "", "clase", MON, start, end, state=state)


def test_layout_never_overlaps():
    """Comprobado aparte, dos a dos: lo que coincide en hora no coincide en sitio."""
    import random
    rng = random.Random(7)
    for _ in range(200):
        got = [_item(f"{h:02d}:00", f"{h + rng.randint(1, 4):02d}:00", rng.choice(("si", "si", "otro_tipo")))
               for h in (rng.randint(8, 16) for _ in range(rng.randint(1, 7)))]
        cv.lay_out(got)
        for i, a in enumerate(got):
            assert 0 <= a.x and a.x + a.width <= 1 + 1e-9
            for b in got[i + 1:]:
                if a.start < b.end and b.start < a.end:
                    assert a.x + a.width <= b.x + 1e-9 or b.x + b.width <= a.x + 1e-9


def test_touching_classes_use_the_whole_width():
    got = [_item("08:00", "10:00"), _item("10:00", "12:00")]
    cv.lay_out(got)
    assert [(i.x, i.width, i.clash) for i in got] == [(0, 1, False)] * 2 and cv.clashes(got) == 0
    assert cv.hours(got) == (8, 20) and cv.hours([_item("07:30", "21:15")]) == (7, 22)


def test_tasks_of_no_subject_and_other_sources_appear(core):
    core.calendar.create_task("Renovar el carné", MON)
    core.calendar.create_task("Parcial", MON, subject_id=core.sid, kind="examen_parcial", start="09:00", end="11:00")
    core.svc.create_exam(core.planning, core.sid, "Final", day=MON)
    got = cv.items(core, MON, MON)
    assert sorted((i.title, i.source, i.start) for i in got) == [
        ("Final", "exam", ""), ("Parcial", "task", "09:00"), ("Renovar el carné", "task", "")]


def test_terms_and_gaps(core):
    from dataclasses import replace
    assert cv.gap(core, MON, MON) is None  # sin fechas no se afirma nada
    q1, q2 = core.terms
    core.academic.add_term(replace(q1, start=date(2026, 9, 14), end=date(2026, 12, 23)))
    core.academic.add_term(replace(q2, start=date(2027, 2, 12), end=date(2027, 5, 28)))
    _add(core, 1, "08:00", "10:00")
    core.school_calendar.set_day_type(date(2026, 9, 14), "A")
    core.school_calendar.set_day_type(date(2026, 12, 8), "A")  # festivo: no cuenta
    first, second = cv.term_cards(core, date(2027, 1, 11))
    assert (first["classes"], first["a"], first["over"]) == (1, 1, True)
    assert second["note"] == "Horario pendiente de añadir"
    assert cv.gap(core, MON, MON) is None
    got = cv.gap(core, date(2027, 1, 11), date(2027, 1, 17))
    assert got["title"] == "Sin clases hasta Q2" and "23/12/2026" in got["text"] and "12/02/2027" in got["text"]
    assert cv.gap(core, date(2027, 7, 1), date(2027, 7, 7))["title"] == "Sin clases"
