# SPDX-License-Identifier: MIT
"""UI-2: lo que Inicio cuenta, sobre una base de datos de verdad y con «hoy» fijo."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from test_error_notebook import WRONG, _bank, _practice

from academic_core.application import AcademicApp
from academic_core.application import home as H
from academic_core.config import Settings

TODAY = date(2026, 12, 4)  # viernes; el 6 y el 8 son festivos
NOON = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    svc = app.svc
    degree = svc.create_degree(svc.create_university("U").stable_id, "G")
    term = svc.create_term(svc.create_year(degree.stable_id, "2026-27").stable_id, "Q1", "cuatrimestre", 1)
    app.sid = svc.create_subject("Circuitos", term.stable_id, code="C1").stable_id
    app.term = term.stable_id
    return app


def _task(core, title, days, kind="entrega", subject=True):
    core.calendar.create_task(title, TODAY + timedelta(days=days), subject_id=core.sid if subject else "", kind=kind)


@pytest.mark.parametrize("hour,text", [(0, "Buenas noches"), (4, "Buenas noches"), (5, "Buenos días"), (12, "Buenos días"),
                                       (13, "Buenas tardes"), (20, "Buenas tardes"), (21, "Buenas noches"), (23, "Buenas noches")])
def test_greeting(hour, text):
    assert H.greeting(hour) == text and H.greeting(hour, "Ana") == f"{text}, Ana"


def test_name(core):
    assert H.name(core) == ""
    H.set_name(core, "  Ana   María ")
    assert H.name(core) == "Ana María"
    H.set_name(core, "x" * 100)
    assert len(H.name(core)) == 40
    H.set_name(core, " ")
    assert H.name(core) == ""


def test_summary(core):
    assert H.summary(H.pending(core, TODAY), TODAY) == "Viernes 4 de diciembre · nada en los próximos 7 días"
    for title, days, kind in (("hoy", 0, "entrega"), ("mañana", 1, "examen_parcial"), ("justo", 7, "entrega"),
                              ("lejos", 8, "entrega"), ("tarde", -3, "entrega"), ("examen pasado", -3, "examen_final")):
        _task(core, title, days, kind)
    todo = H.pending(core, TODAY)
    assert [a.title for a in todo] == ["tarde", "hoy", "mañana", "justo", "lejos"]  # el examen pasado no
    assert H.summary(todo, TODAY).endswith("3 actividades en los próximos 7 días, 1 para hoy, 1 para mañana, 1 vencida")


def test_done_is_not_pending(core):
    _task(core, "hecha", 1)
    task = core.planning.all_tasks()[0]
    core.calendar.complete(task.stable_id)
    assert H.pending(core, TODAY) == []


def test_upcoming_mixes_free_days(core):
    _task(core, "P3", 3)
    _task(core, "Suelta", 40, "tarea_general", subject=False)
    core.school_calendar.add_period("no_lectivo", "Puente", TODAY + timedelta(days=3), TODAY + timedelta(days=3))
    core.school_calendar.add_period("examenes", "Finales", TODAY + timedelta(days=12), TODAY + timedelta(days=30))
    rows = H.upcoming(core, H.pending(core, TODAY), TODAY)
    assert [(r.kind, r.title) for r in rows] == [
        ("festivo", "Constitución"), ("activity", "P3"), ("no_lectivo", "Puente"), ("festivo", "Inmaculada"),
        ("examenes", "Finales"), ("activity", "Suelta")]
    assert rows[1].note == "Circuitos · entrega" and rows[5].note == "Tarea"
    assert rows[4].last == TODAY + timedelta(days=30)  # el periodo entero, aunque pase del margen
    assert [H.day_label(r, TODAY) for r in rows] == [
        ("Dom 6", "bad"), ("Lun 7", "warn"), ("Lun 7", "ok"), ("Mar 8", "bad"), ("Mié 16", "bad"), ("13 ene", "mute")]


def test_upcoming_is_bounded(core):
    for n in range(1, 6):
        _task(core, f"tarde {n}", -n)
        _task(core, f"viene {n}", n + 20)
    for n in range(6, 12):
        _task(core, f"viene {n}", n + 20)
    rows = H.upcoming(core, H.pending(core, TODAY), TODAY)
    assert len(rows) == H.UPCOMING_SHOWN
    assert [r.title for r in rows[:2]] == ["tarde 2", "tarde 1"] and rows[0].note.endswith("vencida")


def test_latest_orders_everything(core):
    second = core.svc.create_subject("Física", core.term, code="F").stable_id
    lab = H.Work("engineering/signals", "lab", "Señales", "Laboratorios", "", NOON - timedelta(hours=2))
    project = core.projects.create("Amplificador", core.sid)
    H.project_opened(core, project.stable_id, NOON - timedelta(hours=1))
    core.search_history.record_recent("asignatura", core.sid, "Circuitos", "x", NOON.isoformat())
    core.search_history.record_recent("asignatura", second, "Física", "x", (NOON - timedelta(days=2)).isoformat())
    core.search_history.record_recent("asignatura", "subject:borrada", "Borrada", "x", NOON.isoformat())
    _task(core, "P3", 3)
    work = H.latest(core, [lab], TODAY)
    assert [w.title for w in work] == ["Circuitos", "Amplificador", "Señales", "Física"]
    assert work[0].key == core.sid and work[0].detail == "Entrega el lunes"
    assert work[1].key == project.stable_id and work[1].where == "Circuitos"
    assert H.resumable(work) == work[:2]


def test_files_keep_their_page(core, tmp_path):
    paper = tmp_path / "apuntes_tema1.txt"
    paper.write_text("hola")
    core.library.take(core.library.propose([paper], core.sid))
    f = core.library.files(core.sid)[0]
    assert H.latest(core, [], TODAY) == []  # guardado, pero sin abrir
    core.material.record_reading(f.resource_id, page=3, when=NOON.isoformat())
    (work,) = H.latest(core, [], TODAY)
    assert (work.key, work.where, work.detail) == (f"library:{core.sid}|{f.resource_id}", "Circuitos", "página 3")


def test_results_are_recent_but_not_resumable(core):
    _practice(core, _bank(core), WRONG)
    (work,) = H.latest(core, [], TODAY)
    assert work.kind == "result" and work.where.startswith("0 / ") and H.resumable([work]) == []
    assert H.errors_due(core, date.today()) == len(core.error_notebook.all()) > 0


def test_own_documents(core):
    rid = core.authoring.create_from_template(core.authoring.template_names()[0])
    core.authoring_store.touch(rid)
    (work,) = H.latest(core, [], TODAY)
    assert (work.kind, work.key) == ("document", f"do:learn/documents|{rid}") and work.title


def test_opened_projects_are_bounded_and_survive_damage(core):
    for n in range(H.KEPT + 3):
        H.project_opened(core, f"project:p{n}", NOON + timedelta(minutes=n))
    kept = H._opened(core)
    assert len(kept) == H.KEPT and "project:p0" not in kept and f"project:p{H.KEPT + 2}" in kept
    assert H.latest(core, [], TODAY) == []  # ninguno existe
    for broken in ("{", "[]", '{"a": 3}'):
        core.personal.set_setting(H.SETTING_PROJECTS, broken)
        assert H._opened(core) == {}
