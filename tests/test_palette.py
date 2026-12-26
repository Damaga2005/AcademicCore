# SPDX-License-Identifier: MIT
"""UI-18: qué encuentra la paleta y en qué orden. Las fuentes, con datos guardados de verdad."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from test_projects import TODAY, _file, app, pid  # noqa: F401 - fixtures

from academic_core.application import palette as P
from academic_core.application.app_settings import AppSettings


def _e(title, note="", group=P.PROJECT, go="x", **kw):
    return P.Entry(group, title, note, go, "", **kw)


def _all(app):  # noqa: F811
    return [e for source in P.SOURCES for e in source(app, P.subject_names(app), TODAY)]


@pytest.mark.parametrize("query,found", [
    ("FILTRO", ["Filtro activo", "Un filtro", "Infiltrometro", "Otro"]),  # empieza, empieza palabra, dentro, en la nota
    ("activo fil", ["Filtro activo"]), ("", []), ("   ", []), ("nada", []), ("fil nada", [])])
def test_order_and_every_word_counts(query, found):
    items = [_e("Otro", "con filtro"), _e("Infiltrómetro"), _e("Un filtro"), _e("Filtro activo")]
    assert [e.titled for e in P.find(items, query)] == [P.fold(x) for x in found]


def test_groups_keep_their_order_and_limit():
    items = [_e(f"a{i}", group=g, go=str(i)) for i in range(20) for g in (P.CALCULATOR, P.SUBJECT)]
    found = P.find(items, "a")
    assert [e.group for e in found] == [P.SUBJECT] * 6 + [P.CALCULATOR] * 8
    assert [e.title for e in found[:3]] == ["a0", "a1", "a2"]
    assert len(P.find([_e("igual")] * 3, "igual")) == 1


def test_things_of_a_project_match_by_themselves():
    task = _e("Medir el Bode", "Tarea de «Filtro»", own=True, words="osciloscopio")
    assert P.score(task, ["filtro"]) == 0 and P.score(task, ["bode", "filtro"]) and P.score(task, ["oscilo"])


@pytest.mark.parametrize("text,query,marked", [
    ("Càlcul i càlcul", "CALC", ["Càlc", "càlc"]), ("ﬁltro", "fil", ["ﬁl"]), ("a", "", []), ("Straße", "ss", ["ß"]),
    ("Señal n₀", "n0", ["n₀"]), ("aaa", "aa", ["aa"]), ("ab ba", "ab ba", ["ab", "ba"])])
def test_marks_fall_on_the_original_text(text, query, marked):
    parts = P.spans(text, query)
    assert "".join(t for t, _on in parts) == text and [t for t, on in parts if on] == marked


def test_start_shows_recents_that_still_exist():
    items = [_e("Acción", group=P.ACTION, go="do:x"), _e("Inicio", P.AREA, P.PLACE, "home"), _e("Dentro", "Otra", P.PLACE, "y"),
             _e("Proyecto", go="p")]
    assert [(g, e.title) for g, e in P.start(items, ["p", "borrado", "home"])] == [
        (P.RECENT, "Proyecto"), (P.RECENT, "Inicio"), (P.ACTION, "Acción"), (P.PLACE, "Inicio")]
    assert len([1 for g, _e2 in P.start([_e(str(i), go=str(i)) for i in range(9)], map(str, range(9))) if g == P.RECENT]) == 5


def test_projects_circuits_tasks_and_files(app, pid, tmp_path):  # noqa: F811
    title = app.projects.get(pid).title
    app.projects.add_task(pid, "Medir la fase", "media", "", "", TODAY)
    fid = app.projects.add_file(pid, _file(tmp_path, "Osciloscopi.csv", b"1"))
    app.projects.edit_file(pid, fid, caption="La rampa", tags=("càrrega",))
    found = _all(app)
    for query, go in ((title, pid), ("medir fase", f"{pid}|tasks"), ("carrega", f"{pid}|files|{fid}"), ("rampa", f"{pid}|files|{fid}")):
        assert go in [e.go for e in P.find(found, query)], query
    circuits = {(e.title, e.go) for e in found if e.group == P.CIRCUIT}
    assert circuits == {(c.name, f"{p.stable_id}|circuits") for p in app.projects.all() for c in app.projects.circuits(p.stable_id)}
    AppSettings(app.personal).set("search_projects", False)
    assert not {e.group for e in _all(app)} & {P.PROJECT, P.CIRCUIT}


def test_dates_people_and_links(app, pid):  # noqa: F811
    from academic_core.domain.entities import Task
    sid = app.projects.get(pid).subject_id
    app.planning.add_task(Task("task:x:task:00001", sid, "Entrega de la práctica", day=TODAY + timedelta(days=2)))
    app.planning.add_task(Task("task:x:task:00002", sid, "Leer el guion"))
    go = {e.title: (e.go, e.note) for e in P._dates(app, P.subject_names(app), TODAY)}
    assert go["Entrega de la práctica"][0] == f"day:{TODAY + timedelta(days=2)}"
    assert go["Leer el guion"][0] == f"{sid}|activities" and go["Leer el guion"][1].endswith("sin fecha")


def test_calculators_are_the_ones_of_the_engine():
    from academic_core.domain.circuits.circuits.resolutor import calculadoras
    found = P.calculators()
    assert [(e.title, e.go) for e in found] == [(t, f"calculator:{i}") for i, t, _x in calculadoras()]
    assert len({e.go for e in found}) == len(found) > 200
    assert all(e.note.startswith("Calculadora · ") for e in found)


def test_short_or_strange_text_does_not_break(app, pid):  # noqa: F811
    for query in ("", "x", '"', "a AND", "NEAR(", "%_*", "ñ" * 200, "\x00ab", "👩‍🔬 lab"):
        P.inside_documents(app, query)
        P.find(_all(app), query)
    assert P.inside_documents(app, "x") == []


def test_all_sources_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "vacia"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    empty = AcademicApp(Settings.load())
    empty.settings.ensure_dirs()
    assert [list(s(empty, {}, date.today())) for s in P.SOURCES] == [[]] * len(P.SOURCES)
