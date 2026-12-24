# SPDX-License-Identifier: MIT
"""UI-4, sin interfaz: formularios, cuentas de las notas y lectura de la portada y la ficha."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.application import forms
from academic_core.application import subject_overview as so
from academic_core.domain import evaluation as EV

TODAY = date(2026, 12, 7)  # lunes


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    degree = app.svc.create_degree(app.svc.create_university("U").stable_id, "G")
    year = app.svc.create_year(degree.stable_id, "2026-27")
    app.terms = [app.svc.create_term(year.stable_id, f"Q{i}", "cuatrimestre", i).stable_id for i in (1, 2)]
    return app


def _subject(app, name, course=1, term=0, state="pendiente", grade=None, **data):
    s = app.svc.create_subject(name, app.terms[term], course=course, **{"credits": 6.0, **data})
    s.state, s.final_grade = state, grade
    app.svc.update_subject(s)
    return s.stable_id


# -- formularios ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("18/12/2026", date(2026, 12, 18)), ("18/12", date(2026, 12, 18)), ("5-1", date(2027, 1, 5)),
    ("1/10", date(2026, 10, 1)), ("2026-12-18", date(2026, 12, 18)), ("29.2.28", date(2028, 2, 29))])
def test_day(raw, expected):
    assert forms.day(raw, TODAY) == expected


@pytest.mark.parametrize("fn", [
    lambda: forms.day("31/2/2026", TODAY), lambda: forms.day("", TODAY), lambda: forms.day("mañana", TODAY),
    lambda: forms.hour("25:00", "Hora"), lambda: forms.hour("9:5", "Hora"),
    lambda: forms.number("diez", "nota", 0, 10), lambda: forms.number("10,1", "nota", 0, 10),
    lambda: forms.number("NaN", "nota", 0, 10), lambda: forms.number("", "nota", 0, 10),
    lambda: forms.text("  ", "el título"), lambda: forms.link("javascript:alert(1)"),
    lambda: forms.link("file:///etc/passwd"), lambda: forms.link("atenea.upc.edu"), lambda: forms.link("")])
def test_wrong_input_is_explained(fn):
    with pytest.raises(forms.FormError) as got:
        fn()
    assert str(got.value)


def test_right_input():
    assert forms.hour("9", "Hora") == "09:00" and forms.hour("15.30", "Hora") == "15:30"
    assert forms.number("6,4", "nota", 0, 10) == Decimal("6.4")
    assert forms.number(" ", "nota", 0, 10, optional=True) is None
    assert forms.link(" https://atenea.upc.edu/ ") == "https://atenea.upc.edu/"


# -- notas ---------------------------------------------------------------------------------

def _scheme(*parts):
    """(peso, [notas]) por parte; una nota sola es una prueba suelta."""
    scheme = EV.AssessmentScheme("scheme:x:sch:00001", "subject:x", "E")
    n = 0
    for order, (weight, scores) in enumerate(parts):
        tests = []
        for score in scores:
            n += 1
            tests.append(EV.AssessmentComponent(f"component:x:cmp:{n:05d}", f"c{n}", Decimal(1), "otro",
                                                None if score is None else Decimal(score), None, n))
        if len(tests) == 1:
            tests[0].weight, tests[0].order = Decimal(weight), order
            scheme.components.append(tests[0])
        else:
            scheme.blocks.append(EV.AssessmentBlock(f"block:x:blk:{order + 1:05d}", f"b{order}", Decimal(weight), tests, order))
    return scheme


def test_mockup_figures():
    """Los números que da la maqueta: 2,32 de 3,50; perdido 1,18; hace falta un 4,2."""
    at = EV.standing(_scheme(("30", ["6.4"]), ("10", ["8.5", "7.5", None, None]), ("60", [None])))
    assert (at.obtained, at.evaluated) == (Fraction("2.32"), Fraction("3.5"))
    assert so.num(at.mean) == "6,63" and so.num(at.lost) == "1,18"
    assert so.needed_text(at)[0] == "4,2"


@pytest.mark.parametrize("parts", [
    [("30", ["6.4"]), ("10", ["8.5", "7.5", None, None]), ("60", [None])],
    [("1", ["2"]), ("2", [None]), ("4", ["9", None, None])],
    [("50", [None]), ("50", [None])], [("40", ["0"]), ("70", [None])]])
def test_required_reaches_the_target(parts):
    """Otro camino: con esa nota en todo lo pendiente, el motor de siempre da justo el objetivo."""
    needed = EV.standing(_scheme(*parts)).required
    full = _scheme(*[(w, [str(round(float(needed), 6)) if s is None else s for s in scores]) for w, scores in parts])
    assert float(EV.evaluate_subject([full]).grade) == pytest.approx(5, abs=0.011)  # redondea a 2 decimales


def test_standing_edges():
    done = EV.standing(_scheme(("100", ["4"])))
    assert done.pending == 0 and done.required is None
    assert so.needed_text(done) == ("—", "no queda nada por evaluar")
    assert EV.standing(_scheme(("80", ["1"]), ("20", [None]))).required > 10
    assert EV.standing(_scheme(("80", ["9"]), ("20", [None]))).required < 0
    empty = EV.standing(EV.AssessmentScheme("scheme:x:sch:00001", "subject:x", "E"))
    assert (empty.evaluated, empty.pending, empty.mean) == (0, 10, None)


def test_parts_keep_marks_and_refuse_to_drop_them(core):
    sid = _subject(core, "Señales", state="cursando")
    save = lambda parts, scheme="": core.evaluation.save_parts(sid, parts, scheme_id=scheme)  # noqa: E731
    scheme = save([{"name": "Control", "weight": "30"}, {"name": "Laboratorio", "weight": "10", "count": "4"},
                   {"name": "Final", "weight": "60"}])
    lab = scheme.blocks[0]
    core.evaluation.set_score(scheme.components[0].stable_id, "6.4")
    core.evaluation.set_score(lab.members()[1].stable_id, "7.5")
    rows = [{"id": p["id"], "name": p["name"], "weight": str(p["weight"]), "count": str(len(p["members"]))}
            for p in so.grades(core, sid)["parts"]]
    rows[1]["count"], rows[1]["weight"] = "2", "20"
    save(rows, scheme.stable_id)
    after = so.grades(core, sid)
    assert len(core.evaluations.schemes_of(sid)) == 1
    assert [p["weight"] for p in after["parts"]] == [30, 20, 60]
    assert [m.score for m in after["parts"][1]["members"]] == [None, Decimal("7.5")]
    for wrong in (rows[1:], [rows[0], {**rows[1], "count": "2", "min_grade": "4"}], [], [{"name": "", "weight": "1"}],
                  [{"name": "a", "weight": "0"}], [*rows, {"name": "a", "weight": "x"}]):
        with pytest.raises(forms.FormError):
            save(wrong, scheme.stable_id)
    assert so.grades(core, sid) == after  # nada a medias


def test_evaluating_all_matches_one_by_one(core):
    a, b = _subject(core, "Con notas"), _subject(core, "A mano", grade="7.2")
    _subject(core, "Sin nada")
    scheme = core.evaluation.save_parts(a, [{"name": "Todo", "weight": "100"}])
    core.evaluation.set_score(scheme.components[0].stable_id, "4.5")
    subjects = core.academic.all_subjects()
    got = core.evaluation.evaluate_all(subjects)
    assert got == {s.stable_id: core.evaluation.evaluate(s.stable_id) for s in subjects}
    assert (got[a].grade, got[b].grade) == (Decimal("4.5"), Decimal("7.2"))


# -- portada -------------------------------------------------------------------------------

@pytest.fixture
def plan(core):
    _subject(core, "Càlcul", 1, 0, "cursando", code="1")
    _subject(core, "Àlgebra", 1, 0, "superada", "7.2", code="2")
    _subject(core, "Circuits", 1, 1, "superada", "6.8", code="3")
    _subject(core, "Medida", 3, 0, "cursando", code="4")
    _subject(core, "PSpice", 3, 0, "pendiente", kind="optativa", credits=2.0, code="5")
    _subject(core, "Audio", 3, 0, "superada", "9", kind="optativa", credits=3.0, code="6")
    _subject(core, "Suelta", 0, 0, "no_superada", "3", code="7")
    return core


def _names(rows):
    return [r.name for r in rows]


def test_filters_and_order(plan):
    rows = so.rows(plan)
    assert {r.name: r.quarter for r in rows} == {"Càlcul": 1, "Àlgebra": 1, "Circuits": 2, "Medida": 5,
                                                 "PSpice": 5, "Audio": 5, "Suelta": 0}
    assert _names(so.select(rows, {}, "algebra")) == ["Àlgebra"] and _names(so.select(rows, {}, "4")) == ["Medida"]
    assert set(_names(so.select(rows, {"state": {"superada"}, "kind": {"optativa"}}))) == {"Audio"}
    assert _names(so.select(rows, {}, sort="nombre"))[:2] == ["Àlgebra", "Audio"]
    assert _names(so.select(rows, {}, sort="nota"))[0] == "Audio"
    assert so.select(rows, {}, "zzz") == []


@pytest.mark.parametrize("group", list(so.GROUPS))
@pytest.mark.parametrize("chosen", [{}, {"state": {"superada"}}])
def test_board_shows_every_subject_once(plan, group, chosen):
    rows = so.rows(plan)
    shown = so.select(rows, chosen)
    board = so.board(rows, shown, group, False)
    seen = [r.id for s in board for c in s["columns"] for r in (*c["rows"], *c["options"])]
    assert sorted(seen) == sorted(r.id for r in shown)


def test_summary(plan):
    plan.plans.set_degree_plan("240")
    s = so.summary(plan, so.rows(plan))
    assert (s["done"], s["current"], s["optional_done"], s["total"]) == (15, 12, 3, 240)
    # a mano: el suspenso, con nota y créditos, también cuenta
    assert float(s["mean"]) == pytest.approx((7.2 * 6 + 6.8 * 6 + 9 * 3 + 3 * 6) / 21, abs=.006)


def test_nothing_yet(core):
    assert so.rows(core) == [] and so.board([], [], "curso", False) == []
    assert so.summary(core, [])["done"] == 0
    sid = _subject(core, "Vacía")
    assert so.grades(core, sid) is None and so.topics(core, sid) == [] and so.activities(core, sid) == []


# -- ficha ---------------------------------------------------------------------------------

def test_activities_and_week(core):
    sid = _subject(core, "Señales")
    add = lambda title, days, kind, **k: core.calendar.create_task(  # noqa: E731
        title, TODAY + timedelta(days=days), subject_id=sid, kind=kind, **k)
    add("Final", 31, "examen_final")
    add("Lab", 4, "entrega", start="15:00", end="17:00", room="C5")
    add("Vieja", -3, "tarea_general")
    add("Parcial hecho", -20, "examen_parcial")
    items = so.activities(core, sid)
    assert {a.title: a.state(TODAY)[0] for a in items} == {
        "Final": "Pendiente", "Lab": "Pendiente", "Vieja": "Vencida", "Parcial hecho": "Ya pasó"}
    assert so.next_text(items, TODAY)
    core.calendar.add_series(sid, "teoria", 4, "10:00", "12:00", TODAY, TODAY + timedelta(days=30), room="A1")
    week = so.week(core, sid, TODAY)
    assert [len(d["events"]) for d in week] == [0, 0, 0, 1, 1, 0, 0]
    assert week[3]["events"][0] == {"family": "clase", "title": "Teoría", "time": "10:00–12:00",
                                    "room": "A1", "done": False}
    assert week[4]["events"][0]["family"] == "entrega"
    assert so.week_label(TODAY) == "7 – 13 diciembre"
    assert (so.week_distance(TODAY, TODAY), so.week_distance(TODAY + timedelta(7), TODAY)) == (
        "esta semana", "semana que viene")


def test_topics_keep_their_rating_and_review_date(core):
    sid = _subject(core, "Señales")
    core.svc.create_topic(sid, "01", "Convolución", "")
    assert so.topics(core, sid)[0]["state"] == ""
    core.plans.rate_topic(sid, "Convolución", "flojo", TODAY)
    before = core.personal.concepts(sid)[0].next_review
    core.plans.rate_topic(sid, "Convolución", "dominado", TODAY)
    assert so.topics(core, sid)[0]["state"] == "dominado"
    assert len(core.personal.concepts(sid)) == 1 and core.personal.concepts(sid)[0].next_review == before


def test_deleting_an_exam_task_takes_its_empty_space(core):
    sid = _subject(core, "Señales")
    task = core.calendar.create_task("Final", TODAY, subject_id=sid, kind="examen_final").task.stable_id
    space = core.calendar.spaces.of_task(task)
    assert space
    core.calendar.delete_task(task)
    assert so.activities(core, sid) == [] and not core.calendar.spaces.of_task(task)
    task = core.calendar.create_task("Final", TODAY, subject_id=sid, kind="examen_final").task.stable_id
    space = core.calendar.spaces.of_task(task)
    core.calendar.spaces.goals, keep = (lambda _s: ["objetivo"]), core.calendar.spaces.goals
    with pytest.raises(forms.FormError):
        core.calendar.delete_task(task)
    core.calendar.spaces.goals = keep
    assert core.calendar.spaces.of_task(task) == space and len(so.activities(core, sid)) == 1
