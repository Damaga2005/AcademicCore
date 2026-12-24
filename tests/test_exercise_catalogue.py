# SPDX-License-Identifier: MIT
"""UI-6: ejercicios, simulacros, dominio y plan del día con el motor y la base de datos de verdad."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from test_library import exam, filled, folder  # noqa: E402, F401 - fixtures
from test_qml_subjects import SID, core  # noqa: E402, F401 - fixture

from academic_core.application import daily_plan as D  # noqa: E402
from academic_core.application import exercise_catalogue as X  # noqa: E402
from academic_core.application import mock_exams as M  # noqa: E402
from academic_core.application import topic_mastery as TM  # noqa: E402
from academic_core.application.forms import FormError  # noqa: E402
from academic_core.domain import library as L  # noqa: E402
from academic_core.domain import practice as P  # noqa: E402
from academic_core.domain import question_bank as QB  # noqa: E402
from academic_core.domain.planning import StudyConcept  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_subjects import CourseBridge  # noqa: E402

TODAY = date.today()
CALC = "subject:calcul"
CONCEPT = "concept:senyals-i-sistemes:c:00900"
QUESTIONS = (  # tipo, respuesta, enunciado, dificultad, con tema
    ("numeric", {"value": "2", "tolerance": "0.1", "unit": "W"}, "Potencia media de 2cos(t)", "easy", True),
    ("multiple_choice", {"options": ["par", "impar", "ninguna"], "correct": [0]}, "Simetría de n²", "medium", True),
    ("true_false", {"answer": True}, "La convolución conmuta", "hard", False),
    ("structured", {"schema": {"pasos": "text"}}, "Demuestra el teorema", "hard", True),
)


def topics(core):  # noqa: F811
    if not core.catalogue.topics(SID):
        for n, (title, text) in enumerate((("Tiempo", "Convolución · Energía"), ("Fourier", "Series\nTransformada; Modulación"), ("Vacío", "")), 1):
            core.svc.create_topic(SID, f"{n:02d}", title, text)
    return core.catalogue.topics(SID)


def bank(core):  # noqa: F811
    """Con tema las que lo dicen; la otra, solo con concepto."""
    first = topics(core)[0]
    core.personal.add_concept(StudyConcept(CONCEPT, SID, "Convolución"))
    rows = tuple(QB.Question(
        question_id=f"question:sis:q:{n:05d}", statement=text, qtype=kind, answer_spec=spec, difficulty=level, owner_slug="sis",
        concepts=[CONCEPT], knowledge_refs=[{"kind": "topic", "ref": first.id}] if known else [], unit=spec.get("unit", ""))
        for n, (kind, spec, text, level, known) in enumerate(QUESTIONS, 1))
    core.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id="bank:sis", title="Colección", content_version=1, questions=rows)))
    return core.catalogue


def get(core, title, sid=SID):  # noqa: F811
    return next(e for e in core.catalogue.all(sid) if e.title.startswith(title))


# -- catálogo ---------------------------------------------------------------------------------------
def test_empty(core):  # noqa: F811
    c = core.catalogue
    assert c.all(SID) == [] and c.topics(SID) == [] and c.generators(set()) == [] and c.exam_topics(SID, TODAY) == ("", set())
    assert core.mock_exams.exams(SID) == [] == core.mock_exams.history(SID)
    assert TM.standings(c, core.mock_exams, SID) == [] and core.daily_plan.day(TODAY) == D.Day((), ())


def test_topics_split_their_concepts(core):  # noqa: F811
    assert [(t.number, t.title, t.concepts) for t in topics(core)] == [
        (1, "Tiempo", ("Convolución", "Energía")), (2, "Fourier", ("Series", "Transformada", "Modulación")), (3, "Vacío", ())]


def test_bank_exercises(core):  # noqa: F811
    found = bank(core).all(SID)
    first = topics(core)[0].id
    assert [(e.title, e.kind, e.level, e.topic, e.concept, e.origin) for e in found] == [
        ("Potencia media de 2cos(t)", X.NUMBER, 1, first, "Convolución", X.BANK), ("Simetría de n²", X.TEST, 2, first, "Convolución", X.BANK),
        ("La convolución conmuta", X.TEST, 3, first, "Convolución", X.BANK),  # el tema sale del concepto
        ("Demuestra el teorema", X.LONG, 3, first, "Convolución", X.BANK)]
    assert core.catalogue.all(CALC) == []  # cada una, en su asignatura
    assert core.catalogue.find(found[0].key, [CALC]) is None and core.catalogue.find(found[0].key, [CALC, SID]).key == found[0].key


def test_checking_a_bank_question(core):  # noqa: F811
    c = bank(core)
    e = get(core, "Potencia")
    assert not c.check(e, {}).answered and get(core, "Potencia").standing.tries == 0  # vacío no es un intento
    bad = c.check(e, {"value": "7 W"})
    assert (bad.ok, bad.share, get(core, "Potencia").standing.result) == (False, 0, P.FAILED)
    assert [m.key for m in core.error_notebook.all()] == [e.key]  # llega al cuaderno
    good = c.check(e, {"value": "2000 mW"})
    assert (good.ok, good.share, get(core, "Potencia").standing.result) == (True, 1, P.OK)
    weird = c.check(e, {"value": "muchos"})
    assert weird.ok is None and not weird.answered and weird.text and get(core, "Potencia").standing.tries == 2
    test = get(core, "Simetría")
    assert c.check(test, {"selected": [1]}).ok is False and c.check(test, {"selected": [0]}).ok is True
    sheet = c.sheet(e)
    assert sheet.solution and "2" in sheet.solution[0] and sheet.margin == "Se acepta ±0,1 W."


def test_long_answers_are_marked_by_the_student(core):  # noqa: F811
    c = bank(core)
    e = get(core, "Demuestra")
    assert c.sheet(e).redo.kind == "none"
    c.mark(e, False)
    assert get(core, "Demuestra").standing.result == P.FAILED
    c.mark(e, True)
    c.rate(e, P.HARD)
    now = get(core, "Demuestra").standing
    assert now.result == P.OK and now.due == TODAY + timedelta(days=1)
    c.review(e, True)
    assert get(core, "Demuestra").standing.state(TODAY) == P.REVIEW
    with pytest.raises(ValueError):
        c.rate(e, "regular")


def test_looking_at_the_solution_first(core):  # noqa: F811
    c = bank(core)
    e = get(core, "Simetría")
    c.saw_solution(e)
    assert c.check(e, {"selected": [0]}).ok is True and get(core, "Simetría").standing.result == P.NEW


def test_exam_questions(core, filled):  # noqa: F811
    first, second, _ = topics(core)
    f = exam(filled)
    core.library.set_questions(SID, f.resource_id, [L.Question("1", "Potencia de x", Decimal(6), first.id, 1, "", "32 W"),
                                                    L.Question("2", "Explica el muestreo", Decimal(4), "", 1, "", "Texto")])
    one, two = get(core, "Potencia"), get(core, "Explica")
    assert (one.origin, one.kind, one.points, one.topic) == (X.EXAM, X.NUMBER, 6, first.id) and one.label.endswith("Ej 1")
    assert (two.kind, two.topic, core.catalogue.sheet(two).redo.kind) == (X.LONG, "", "none")
    assert core.catalogue.check(one, {"value": "31 W"}).ok is False
    assert core.catalogue.check(one, {"value": "32 W"}).ok is True and get(core, "Potencia").standing.result == P.OK
    core.catalogue.file_under(two, second.id, "Series")  # el tema se guarda en el examen
    assert (get(core, "Explica").topic, get(core, "Explica").concept) == (second.id, "Series")
    assert next(q for q in core.library.file(SID, f.resource_id).questions if q.number == "2").topic == second.id


def test_generating(core):  # noqa: F811
    c, topic = core.catalogue, topics(core)[1]
    assert c.generators({"aero"}) == []
    makers = c.generators({"solve", "digital"})
    assert {g.lab for g in makers} == {"circuits", "digital"}
    maker = next(g for g in makers if g.lab == "circuits")
    one, two = (c.generate(SID, maker, 2, topic.id) for _ in range(2))
    assert one != two and [e.topic for e in c.all(SID)] == [topic.id] * 2 and c.all(CALC) == []
    for level in (0, maker.levels + 1):
        with pytest.raises(FormError):
            c.generate(SID, maker, level)
    e = c.find(one, [SID])
    right = {s["id"]: s["esperado"].removesuffix(" 1") for s in core.circuit_exercises.corrige(e.source, {})["por_paso"]}
    out = c.check(e, right)
    assert (out.ok, out.share) == (True, 1) and all(out.marks.values()) and c.find(one, [SID]).standing.result == P.OK
    part = c.check(e, dict(list(right.items())[:1]))
    if len(right) > 1:
        assert part.ok is None and part.text and 0 < part.share < 1
    c.remove(e)
    assert [x.key for x in c.all(SID)] == [two]
    bank(core)
    with pytest.raises(FormError):
        c.remove(get(core, "Potencia"))


# -- simulacros ------------------------------------------------------------------------------------
def test_building_a_mock(core):  # noqa: F811
    c, mocks, first = bank(core), core.mock_exams, topics(core)[0]
    c.check(get(core, "Potencia"), {"value": "2 W"})  # lo acertado, al final
    items = mocks.build(SID, [first.id], 3)
    assert [e.title for e, _p in items] == ["Simetría de n²", "La convolución conmuta", "Potencia media de 2cos(t)"]  # sin respuesta no entra
    assert sum(p for _e, p in items) == 10 and mocks.title(topics(core), [e for e, _p in items]) == "Generado · tema 1"
    with pytest.raises(FormError):
        mocks.build(SID, [topics(core)[2].id], 3)


def test_saving_and_removing_a_mock(core):  # noqa: F811
    bank(core)
    mocks, first = core.mock_exams, topics(core)[0]
    items = mocks.build(SID, [first.id], 3)

    def rows(*scores):
        return [(e, p, {}, X.Outcome(None, ""), Decimal(s)) for (e, p), s in zip(items, scores)]
    for wrong in (("4", "0", "0"), ("-1", "0", "0"), ("NaN", "0", "0")):
        with pytest.raises(FormError):
            mocks.save(SID, "x", 5, rows(*wrong))
    assert mocks.history(SID) == []
    assert mocks.save(SID, "Generado", 62, rows("3", "2", "0")) == 5
    trial = mocks.history(SID)[0]
    assert (trial.mark, trial.minutes, trial.made, trial.shares) == (5, 62, True, {first.id: (Decimal(5), Decimal(10))})
    assert M.by_topic([trial]) == {first.id: 0.5} and len(mocks.items(SID, trial.key)) == 3
    mocks.remove(trial.key)
    assert mocks.history(SID) == []


def test_history_of_real_exams(core, filled):  # noqa: F811
    first, second, _ = topics(core)
    f = exam(filled)
    core.library.set_questions(SID, f.resource_id, [L.Question("1", "a", Decimal(6), first.id), L.Question("2", "b", Decimal(2), second.id)])
    core.library.grade(SID, f.resource_id, {"1": Decimal(3), "2": Decimal(2)}, 70, True)
    trial = core.mock_exams.history(SID)[0]
    assert trial.mark == Decimal("6.25")  # 5 de 8, sobre 10
    assert (trial.minutes, trial.seen, trial.made) == (70, True, False)
    assert M.by_topic([trial]) == {first.id: 0.5, second.id: 1.0}


# -- dominio ----------------------------------------------------------------------------------------
def test_mastery(core):  # noqa: F811
    c = bank(core)
    c.check(get(core, "Potencia"), {"value": "2 W"})
    c.check(get(core, "Simetría"), {"selected": [1]})
    core.plans.rate_topic(SID, "Tiempo", TM.RATINGS[2], TODAY)
    first, second, third = TM.standings(c, core.mock_exams, SID)
    assert (first.evidence.exercises, first.rating, first.flag[0]) == (2, 2, "poca evidencia")
    conv = first.concepts[0]
    assert (conv.name, conv.good, conv.bad, conv.left, conv.total) == ("Convolución", 1, 1, 2, 4)
    assert (first.concepts[1].total, second.evidence.count, third.concepts) == (0, 0, ())
    assert TM.weakest([first, second, third]) is first and TM.weakest([second]) is None


# -- plan del día -------------------------------------------------------------------------------------
def plan(core):  # noqa: F811
    return core.daily_plan.day(TODAY)


def test_plan_gathers_what_is_pending(qapp, core):  # noqa: F811
    c = bank(core)
    c.check(get(core, "Simetría"), {"selected": [1]})
    c.review(get(core, "La convolución"), True)
    sheet = CourseBridge(qml_nav.Nav(core=core))
    sheet.nav.openSubject(SID)
    assert sheet.addActivity({"kind": 0, "title": "Práctica 1", "day": (TODAY + timedelta(days=1)).strftime("%d/%m/%Y"), "start": "", "end": "", "room": ""})
    day = plan(core)
    assert [r.task.title for r in day.rows] == ["Práctica 1", "Repetir: Simetría de n²", "Repaso: La convolución conmuta"]
    assert [r.task.reason.split()[0] for r in day.rows][1:] == ["fallado", "toca"] and not day.extra
    assert day.minutes == sum(r.task.minutes for r in day.rows) and day.done_minutes == 0
    c.check(get(core, "Simetría"), {"selected": [0]})
    row = next(r for r in plan(core).rows if "Simetría" in r.task.title)
    assert row.done and row.auto  # al acertarlo se marca solo
    core.daily_plan.set_minutes(30)
    small = plan(core)
    assert small.extra and small.minutes - small.done_minutes <= 30


def test_ticking_a_task(core):  # noqa: F811
    c = bank(core)
    c.review(get(core, "Simetría"), True)
    key = plan(core).rows[0].task.key
    core.daily_plan.finish(key, True, TODAY)
    assert plan(core).rows[0].done and not plan(core).rows[0].auto
    core.daily_plan.finish(key, False, TODAY)
    assert not plan(core).rows[0].done
    core.daily_plan.finish(key, True, TODAY)
    assert not core.daily_plan.day(TODAY + timedelta(days=1)).rows[0].done  # cada día empieza de cero


def test_leaving_a_subject_out(core):  # noqa: F811
    bank(core).review(get(core, "Simetría"), True)
    core.daily_plan.switch(SID, False)
    assert plan(core).rows == () and core.daily_plan.off == {SID}
    core.daily_plan.switch(SID, True)
    assert plan(core).rows


@pytest.mark.parametrize("saved", ["", "no es json", "[]", json.dumps({"day": TODAY.isoformat(), "shown": [{"x": 1}], "done": []})])
def test_damaged_settings_are_ignored(core, saved):  # noqa: F811
    for key in (D.SETTING_DAY, D.SETTING_OFF, D.SETTING_MINUTES):
        core.personal.set_setting(key, saved)
    assert plan(core).rows == () and core.daily_plan.minutes in dict(D.AVAILABLE) and core.daily_plan.off == set()


def test_maths_exercises(core):  # noqa: F811
    from academic_core.application import math_drill as D
    c, topic = core.catalogue, topics(core)[1]
    makers = c.generators({"math"})
    assert {g.lab for g in makers} == {"math"} and len(makers) == len(D.TOPICS)
    maker = next(g for g in makers if g.id == "derivadas")
    keys = [c.generate(SID, maker, 1, topic.id) for _ in range(3)]
    assert len(set(keys)) == 3 and {e.topic for e in c.all(SID)} == {topic.id}
    with pytest.raises(FormError):
        c.generate(SID, maker, 4)
    e = c.find(keys[0], [SID])
    s = c.sheet(e)
    assert e.concept == "Derivadas" and s.hints and len(s.solution) > 1 and s.redo.fields[0].hint
    assert not c.check(e, {"answer": "x+"}).answered and c.find(keys[0], [SID]).standing.result != P.FAILED
    out = c.check(e, {"answer": "x^99"})
    assert out.ok is False and out.text and c.find(keys[0], [SID]).standing.result == P.FAILED
    assert [m.concept for m in core.error_notebook.all()] == ["Derivadas"]
    right = D.answer(D.unpack(e.source))[0]["text"]
    assert c.check(e, {"answer": right}).ok and c.find(keys[0], [SID]).standing.result == P.OK


def test_physics_exercises(core):  # noqa: F811
    from academic_core.application import physics_drill as D
    c = core.catalogue
    makers = c.generators({"physics"})
    assert {g.lab for g in makers} == {"physics"} and len(makers) == len(D.TOPICS)
    maker = next(g for g in makers if g.id == "cinematica")
    keys = [c.generate(SID, maker, 2) for _ in range(5)]
    e = c.find(keys[0], [SID])
    s = c.sheet(e)
    assert len(set(keys)) == 5 and e.concept == "Cinemática" and s.hints and len(s.solution) > 1
    assert not c.check(e, {"answer": "deprisa"}).answered
    assert c.check(e, {"answer": "123456"}).ok is False and c.find(keys[0], [SID]).standing.result == P.FAILED
    assert [m.concept for m in core.error_notebook.all()] == ["Cinemática"]
    assert c.check(e, {"answer": D.said(D.unpack(e.source)).split(" = ")[1]}).ok and c.find(keys[0], [SID]).standing.result == P.OK
