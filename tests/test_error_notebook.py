# SPDX-License-Identifier: MIT
"""NX-5 / UI-16: cuaderno de errores. Cada fallo se provoca con el corrector de verdad de su laboratorio."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from academic_core.application import error_notebook as EN
from academic_core.application.facade import AcademicApp
from academic_core.domain import error_notebook as N
from academic_core.domain import question_bank as QB
from academic_core.domain.planning import StudyConcept

DAY = date(2026, 12, 1)
A, B = "alumno", "student:local"


# -- regla de repaso ------------------------------------------------------------------------------
def _try(day, ok, **kw):
    return N.Try(DAY + timedelta(days=day), ok, **kw)


def _state(*tries, rule=N.Rule()):
    r = N.review(tries, rule)
    return r and (r.state, r.hits, r.due and (r.due - DAY).days)


def test_review_rule():
    assert _state() is None and _state(_try(0, True)) is None
    assert _state(_try(0, True), _try(1, False)) == ("open", 0, 1)  # lo acertado antes no cuenta
    assert _state(_try(0, False)) == ("open", 0, 0)
    assert _state(_try(0, False), _try(0, True)) == ("review", 1, 2)
    assert _state(_try(0, False), _try(0, True), _try(0, True)) == ("review", 1, 2)  # mismo día: cuenta una vez
    assert _state(_try(0, False), _try(0, True), _try(1, True)) == ("done", 2, None)
    assert _state(_try(0, False), _try(0, True), _try(2, False, again=True)) == ("open", 0, 3)
    assert _state(_try(0, False), _try(0, True), _try(0, False), _try(0, True)) == ("review", 1, 2)
    assert _state(_try(0, False), _try(0, True), _try(1, True), _try(9, True)) == ("done", 2, None)
    assert _state(_try(0, False), _try(0, True), _try(1, True), _try(9, False)) == ("open", 0, 9)


def test_marking_as_known():
    r = N.review([_try(0, False), _try(0, True, known=True)])
    assert (r.state, r.by_hand, r.due) == ("done", True, None)
    assert N.review([_try(0, True, known=True)]) is None  # sin fallo no hay nada que marcar
    assert not N.review([_try(0, False), _try(1, True, known=True), _try(2, False)]).by_hand


def test_other_rules():
    three = N.Rule(3, (1, 4))
    assert _state(_try(0, False), _try(0, True), rule=three) == ("review", 1, 1)
    assert _state(_try(0, False), _try(0, True), _try(1, True), rule=three) == ("review", 2, 5)
    assert _state(_try(0, False), _try(0, True), rule=N.Rule(1)) == ("done", 1, None)
    for bad in ((0, (2,)), (2, ()), (2, (0,))):
        with pytest.raises(ValueError):
            N.Rule(*bad)


def test_due():
    r = N.Review(N.OPEN, 0, DAY)
    assert r.is_due(DAY) and r.is_due(DAY + timedelta(days=9)) and not r.is_due(DAY - timedelta(days=1))
    assert not N.Review(N.DONE, 2).is_due(DAY)


# -- tipo de error -----------------------------------------------------------------------------------
@pytest.mark.parametrize("given, expected, counts, kind", [
    ("-0.8", "0.8", False, N.SIGN), ("4545", "4.545", False, N.PREFIX), ("0.000004545", "4.545", False, N.PREFIX),
    ("64", "32", False, N.FACTOR_2), ("16", "32", False, N.FACTOR_2), ("28", "29", True, N.OFF_BY_ONE),
    ("30", "29", True, N.OFF_BY_ONE), ("28", "29", False, N.UNCLASSIFIED), ("7", "29", True, N.UNCLASSIFIED),
    ("2", "1", True, N.UNCLASSIFIED),  # el doble y uno de más: no se sabe cuál
    ("5", "0", True, N.UNCLASSIFIED), ("-1", "1", True, N.SIGN),
])
def test_relation(given, expected, counts, kind):
    expected = Decimal(expected)

    def accepts(x):
        return abs(x - expected) <= abs(expected) * Decimal("0.005")
    found, why = N.relation(Decimal(given), expected, accepts, counts)
    assert found == kind and bool(why) == (kind != N.UNCLASSIFIED)


def test_a_wide_absolute_tolerance_does_not_invent_a_cause():
    """±0,05 alrededor de 0,001: 5/1000 «entra», pero no es el correcto por mil."""
    accepts = lambda x: abs(x - Decimal("0.001")) <= Decimal("0.05")  # noqa: E731
    assert N.relation(Decimal(5), Decimal("0.001"), accepts)[0] == N.UNCLASSIFIED


# -- servicio ----------------------------------------------------------------------------------------
@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    from academic_core.config import Settings
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    a.clock = lambda: datetime.combine(DAY + timedelta(days=a.shift), datetime.min.time(), timezone.utc).replace(hour=12)
    a.shift = 0
    a.practice._clock = a.clock
    a.error_answers.clock = a.error_notebook.digital.answers.clock = a.clock
    return a


DIGITAL_Q = {"esquema": "digital-exercise/1", "id": "q", "enunciado": "F = A", "variables": ["A", "B"],
             "salidas": [{"nombre": "F", "unos": [2, 3]}], "entrega": "expresion"}
QUESTIONS = (
    ("numeric", {"value": "4.545", "unit": "V", "tolerance": "0.02"}, "Tensión de Thévenin"),
    ("numeric", {"value": "-0.8", "tolerance": "0.001"}, "¿Cuánto vale B?"),
    ("multiple_choice", {"options": ["causal", "no causal", "depende"], "correct": [0]}, "¿Es causal?"),
    ("multiple_choice", {"options": ["a", "b", "c"], "correct": [0, 2]}, "Marca dos"),
    ("true_false", {"answer": True}, "El reverberador es estable"),
    ("symbolic", {"expression": "1/(1+s)", "variables": ["s"]}, "H(s)"),
    ("short_text", {"expected": "ohm"}, "Unidad de resistencia"),
    ("digital_circuit", {"ejercicio": json.dumps(DIGITAL_Q)}, "F = A"),
)
WRONG = ({"value": "4.545", "unit": "mV"}, {"value": "0.8"}, {"selected": [1]}, {"selected": [0]}, {"answer": False},
         {"expression": "1/(1+2*s)"}, {"text": "volt"}, {"expression": "B"})
RIGHT = ({"value": "4,55 V"}, {"value": "-0,8"}, {"selected": [0]}, {"selected": [0, 2]}, {"selected": [0]},
         {"value": "1/(s+1)"}, {"value": "Ohm"}, {"value": "A"})


def _bank(app, questions=QUESTIONS):
    from academic_core.domain import entities as E
    if app.academic.get_subject("subject:sis") is None:
        app.academic.add_subject(E.Subject("subject:sis", "SIS", "Señales y sistemas", "SIS"))
        app.personal.add_concept(StudyConcept("concept:sis:c:00001", "subject:sis", "Sistemas LTI"))
    bank = QB.Bank(bank_id="bank:sis", title="Parcial SiS", content_version=1, questions=tuple(
        QB.Question(question_id=f"question:sis:q:{n:05d}", statement=text, qtype=kind, answer_spec=spec, owner_slug="sis",
                    concepts=["concept:sis:c:00001"]) for n, (kind, spec, text) in enumerate(questions, 1)))
    app.practice.import_bank(QB.dumps_bank(bank))
    return [q.question_id for q in bank.questions]


def _practice(app, ids, answers):
    attempt = app.practice.start_attempt(ids, "subject:sis")
    return app.practice.submit(attempt, {q: a for q, a in zip(ids, answers) if a is not None})


def _all(app):
    return {m.key: m for m in app.error_notebook.all()}


def test_practice_mistakes(app):
    ids = _bank(app)
    _practice(app, ids, WRONG)
    found = _all(app)
    assert set(found) == {f"practice|{q}" for q in ids}
    m = found[f"practice|{ids[0]}"]
    assert (m.place, m.subject, m.concept, m.ask) == ("Parcial SiS · pregunta 1", "Señales y sistemas", "Sistemas LTI", "Tensión de Thévenin")
    assert (m.given, m.correct, m.correct_from) == ("4,545 mV", "4,545 V (se acepta ±0,02)", EN.BANK)
    assert (m.reason, m.type, m.day) == ("value_mismatch", N.PREFIX, DAY) and "1 000 veces menor" in m.where
    assert found[f"practice|{ids[1]}"].type == N.SIGN
    texts = [(found[f"practice|{q}"].given, found[f"practice|{q}"].correct) for q in ids[2:]]
    assert texts == [("no causal", "causal"), ("a", "a; c"), ("Falso", "Verdadero"), ("1/(1+2*s)", "1/(1+s)"),
                     ("volt", "ohm"), ("B", "")]
    assert all(m.reason in EN.REASONS and m.review.state == "open" for m in found.values())


def test_right_or_unanswered_is_not_a_mistake(app):
    ids = _bank(app)
    _practice(app, ids[:3], ({"value": "4.545", "unit": "V"}, None, {"selected": [0]}))
    assert app.error_notebook.all() == []


@pytest.mark.parametrize("index", range(len(QUESTIONS)))
def test_redo_with_the_practice_corrector(app, index):
    ids = _bank(app)
    _practice(app, ids, WRONG)
    key, nb = f"practice|{ids[index]}", app.error_notebook
    wrong = WRONG[index]
    again = {"selected": [1]} if "answer" in wrong else wrong if "selected" in wrong else \
        {"value": " ".join(wrong.values())}
    r = nb.check(_all(app)[key], again)
    assert r.ok is False and r.text.startswith("Todavía no")
    assert _all(app)[key].review.due == DAY + timedelta(days=1)
    assert nb.check(_all(app)[key], RIGHT[index]).ok is True
    assert _all(app)[key].review == N.Review("review", 1, DAY + timedelta(days=2))
    app.shift = 2
    assert nb.check(_all(app)[key], RIGHT[index]).ok is True
    assert _all(app)[key].review.state == "done"


def test_what_cannot_be_read_does_not_count(app):
    ids = _bank(app)
    _practice(app, ids, WRONG)
    nb, found = app.error_notebook, _all(app)
    volts, plain, choice = (found[f"practice|{ids[i]}"] for i in (0, 1, 2))
    for m, answer, why in ((volts, {"value": ""}, "Escribe"), (volts, {"value": "4,545"}, "Falta la unidad: la respuesta va en V"),
                           (volts, {"value": "hola"}, "No se entiende"), (plain, {"value": "-0,8 V"}, "no lleva unidad"),
                           (choice, {"selected": []}, "Elige")):
        r = nb.check(m, answer)
        assert r.ok is None and why in r.text
    assert app.error_answers.tries() == {}
    r = nb.check(volts, {"value": "3 A"})  # otra magnitud sí es un fallo
    assert r.ok is False and "se pedía V" in r.text


def test_a_later_attempt_where_it_was_failed_counts_too(app):
    ids = _bank(app)
    _practice(app, ids[:1], WRONG)
    app.shift = 3
    _practice(app, ids[:1], ({"value": "4.545", "unit": "V"},))
    assert _all(app)[f"practice|{ids[0]}"].review == N.Review("review", 1, DAY + timedelta(days=5))
    app.shift = 6
    _practice(app, ids[:1], ({"value": "9", "unit": "V"},))
    m = _all(app)[f"practice|{ids[0]}"]
    assert (m.review.state, m.given, m.day) == ("open", "9 V", DAY + timedelta(days=6))


def test_known_and_back(app):
    ids = _bank(app)
    _practice(app, ids[:1], WRONG)
    nb = app.error_notebook
    nb.mark_known(nb.all()[0])
    assert nb.all()[0].review == N.Review("done", 0, None, True)
    nb.unmark_known(nb.all()[0])
    assert nb.all()[0].review.state == "open"


# Circuitos
def _circuit(app):
    return app.circuit_exercises.siguiente(A, "bjt-polarizacion")["ejercicio"]


def _values(app, raw):
    steps = app.circuit_exercises.corrige(raw, {})["por_paso"]
    return {s["id"]: s["esperado"].removesuffix(" 1") for s in steps}


def test_circuit_mistakes_go_by_step(app):
    raw = _circuit(app)
    right = _values(app, raw)
    answers = {"vth": "-" + right["vth"], "rth": "3 V", "ib": "no sé"}
    app.circuit_exercises.corrige_auto(A, raw, answers)
    found = {m.key.rpartition("|")[2]: m for m in app.error_notebook.all()}
    assert set(found) == {"vth", "rth"}  # ilegible y sin responder no tienen veredicto
    m = found["vth"]
    assert (m.type, m.reason, m.correct_from) == (N.SIGN, "incorrecto", EN.ENGINE)
    assert m.given == EN.comma(answers["vth"]) and m.correct == EN.comma(right["vth"])
    assert m.concept == "Polarización del BJT" and "Se pide: Vth" in m.ask and dict(m.data)["VCC"]
    assert "cambiado de signo" in m.where and "primer apartado" not in m.where
    assert found["rth"].type == N.UNITS and "se pedía una resistencia" in found["rth"].where
    assert "«vth»" in found["rth"].where
    method = app.error_notebook.method(m)
    assert any("VCC*R2/(R1+R2)" in t for t in method)


def test_circuit_redo_uses_its_corrector(app):
    raw = _circuit(app)
    right = _values(app, raw)
    app.circuit_exercises.corrige_auto(A, raw, {"ic": "1 V"})
    nb = app.error_notebook
    m = nb.all()[0]
    assert nb.check(m, {"ic": ""}).ok is None and nb.check(m, {"ic": "eh"}).ok is None
    r = nb.check(m, {"ic": "2 V"})
    assert r.ok is False and "se pedía una corriente" in r.text
    assert nb.check(m, {"ic": right["ic"].replace(".", ",")}).ok is True
    assert nb.all()[0].review.hits == 1
    assert len(app.circuit_exercises.repo.intentos(A)) == 1  # repasar no toca el progreso del generador


def test_a_carried_value_is_not_a_mistake(app):
    raw = _circuit(app)
    right = _values(app, raw)
    vth = Decimal(right["vth"].split()[0]) * 2
    data = {k: Decimal(v.split()[0]) for k, v in raw["datos"].items()}
    k = Decimal(1000)
    rth = data["R1"] * data["R2"] / (data["R1"] + data["R2"]) * k
    ib = (vth - data["VBE"]) / (rth + (1 + data["beta"]) * data["RE"] * k) * 10 ** 6
    r = app.circuit_exercises.corrige_auto(A, raw, {"vth": f"{vth} V", "ib": f"{ib:.4f} uA"})
    assert {s["id"]: s["estado"] for s in r["por_paso"]}["ib"] == "arrastrado"
    assert [m.key.rpartition("|")[2] for m in app.error_notebook.all()] == ["vth"]


def test_imported_circuit_exercises_count_too(app):
    raw = app.circuit_exercises.genera("divisor-cargado", 3)["ejercicio"]
    goal = raw["objetivos"][0]["id"]
    r = app.circuit_exercises.corrige_auto(A, raw, {goal: "123456 kV"})
    assert not r["registrado"] and app.circuit_exercises.repo.intentos(A) == []
    assert app.error_notebook.all()[0].correct_from == EN.GIVEN_KEY


@pytest.mark.parametrize("name", [p["id"] for p in __import__("academic_core.application.circuits_exercises", fromlist=["x"])
                                  .CircuitExercisesService().plantillas()])
def test_every_circuit_template_can_be_shown(app, name):
    raw = app.circuit_exercises.siguiente(A, name)["ejercicio"]
    app.circuit_exercises.corrige_auto(A, raw, {
        o["id"]: "quiebros = 7; pendientes = 0, 20" if o.get("tipo") == "grafica-asintotica" else "-123456.5 V"
        for o in raw["objetivos"]})
    found = app.error_notebook.all()
    assert found and all(m.correct and m.ask and m.concept != EN.NO_CONCEPT and m.reason in EN.REASONS for m in found)
    for m in found:
        assert app.error_notebook.method(m)


# Lógica digital
def test_digital_expression(app):
    svc, nb = app.error_notebook.digital, app.error_notebook
    ex = svc.siguiente(A, "reducir_sop")["ejercicio"]
    svc.corrige_entregado(A, ex, "A")
    m = nb.all()[0]
    assert (m.given, m.correct, m.correct_from) == ("A", ex["solucion"]["expresion"], EN.ENGINE)
    assert "debería valer" in m.where and m.concept != EN.NO_CONCEPT
    assert nb.check(m, {"answer": "A +"}).ok is None and nb.check(m, {"answer": "B"}).ok is False
    svc.corrige_entregado(A, ex, m.correct, pista=2)  # con pistas no es un acierto
    assert nb.all()[0].review.state == "open"
    app.shift = 1
    assert nb.check(m, {"answer": m.correct}).ok is True
    app.shift = 2
    svc.corrige_entregado(A, ex, m.correct)
    assert nb.all()[0].review.state == "done"


def test_digital_circuit(app):
    svc, nb = app.error_notebook.digital, app.error_notebook
    ex = svc.siguiente(A, "solo_nand")["ejercicio"]
    good = svc.solucion_como_diseno(ex)
    other = svc.siguiente(A, "solo_nand")["ejercicio"]
    svc.corrige_entregado(A, ex, svc.solucion_como_diseno(other))
    m = nb.all()[0]
    assert m.redo.kind == "none" and "Circuito con" in m.given
    app.shift = 1
    raw = json.loads(nb.exercise_json(m))  # se guarda, se abre en Lógica digital y se acierta allí
    svc.corrige_suelto(A, raw, good)
    assert nb.all()[0].review.state == "review"


# Aeroespacial
def test_aero(app):
    svc, nb = app.aero_exercises, app.error_notebook
    svc.check("hohmann-leo-meo", "-1", A)
    value = svc.engine_value("hohmann-leo-meo")[0]
    svc.check("hohmann-time", str(svc.engine_value("hohmann-time")[0]), A)
    svc.check("hohmann-leo-meo", str(value / 1000), A)
    assert [m.key for m in nb.all()] == ["aero|hohmann-leo-meo"]
    m = nb.all()[0]
    assert m.type == N.PREFIX and m.correct.endswith(" m/s") and "Hohmann" in m.ask
    assert nb.check(m, {"answer": "x"}).ok is None and nb.check(m, {"answer": str(-value)}).text.endswith("signo cambiado.")
    assert nb.check(m, {"answer": f"{value:.1f}".replace(".", ",")}).ok is True
    assert len(svc.attempts(A)) == 3  # el repaso no engorda los intentos de allí


def test_a_deleted_own_exercise_leaves_the_notebook(app):
    base = app.aero_exercises.get("escape-excess")
    app.aero_exercises.save_own(A, "mio", "Mi ejercicio", base.kind, dict(base.data), base.asked, base.unit)
    app.aero_exercises.check("mio", "1", A)
    assert len(app.error_notebook.all()) == 1
    app.aero_exercises.delete_own(A, "mio")
    assert app.error_notebook.all() == []


# varios
def test_old_attempts_are_counted_not_shown(app):
    app.circuit_exercises.repo.registra_intento(A, "d", "c", "bjt-polarizacion", 1, "incorrecto", "0", "1", ("signo",), ("vth",))
    app.circuit_exercises.repo.registra_intento(A, "d2", "c", "bjt-polarizacion", 1, "correcto", "1", "1")
    app.error_notebook.digital.repo.registra_intento(A, "x", "c", "reducir_sop", 1, "incumple", 0, "2026-01-01")
    assert app.error_notebook.all() == [] and app.error_notebook.without_answer() == 2
    app.circuit_exercises.corrige_auto(A, _circuit(app), {"vth": "1 A"})
    assert app.error_notebook.without_answer() == 2


def test_the_same_correction_twice_in_a_day_is_one_record(app):
    raw = _circuit(app)
    for day in (0, 0, 1):
        app.shift = day
        app.circuit_exercises.corrige_auto(A, raw, {"vth": "1 A"})
    assert len(app.error_answers.answers("circuits")) == 2


def test_project_with_the_corrected_exercise(app, tmp_path):
    from academic_core.domain import entities as E
    app.academic.add_subject(E.Subject("subject:sis", "SIS", "Señales y sistemas", "SIS"))
    raw = _circuit(app)
    app.circuit_exercises.corrige_auto(A, raw, {"vth": "1 A"})
    nb = app.error_notebook
    assert nb.project_of(nb.all()[0]) == ("", "")
    pid = app.projects.create("BJT", "subject:sis", "active").stable_id
    path = tmp_path / "e.json"
    path.write_text(json.dumps({"digest": nb.all()[0].exercise, "correccion_digest": "c", "plantilla": "x", "nivel": 1,
                                "veredicto": "mal", "puntos": "0", "total": "1", "errores": [], "pasos_fallados": ["vth"]}), "utf-8")
    app.projects.attach(pid, "ejercicio", path)
    assert nb.project_of(nb.all()[0]) == (pid, "BJT")


@pytest.mark.parametrize("value, text", [("3914.56789", "3914,57"), ("0.000123456789", "0,000123457"), ("200000", "200000"),
                                         ("12345678.9", "12345679"), ("0", "0"), ("-7.5", "-7,5")])
def test_figures(value, text):
    assert EN.figures(Decimal(value)) == text


NET = "V1 a 0 10\nR1 a b 1k\nR2 b 0 3k"


def test_what_is_checked_in_the_solver(app):
    nb = app.error_notebook
    nb.note_solver(NET, "I(R1)", "2,5 mA", 0.0025, "A", True, "Correcto.")
    assert nb.all() == []                                         # acertado a la primera: no es un fallo
    nb.note_solver(NET, "V(b)", "-7,5 V", 7.5, "V", False, "Signo al revés.")
    (m,) = nb.all()
    assert m.origin == EN.SOLVER and m.given == "-7,5 V" and m.correct == "7,5 V" and "R2 b 0 3k" in m.ask and m.where == "Signo al revés." and m.type == N.SIGN
    assert nb.method(m) and nb.check(m, {"answer": "abc"}).ok is None and nb.check(m, {"answer": "7,5 A"}).ok is None
    assert not nb.check(m, {"answer": "7500"}).ok and nb.check(m, {"answer": "7,5 V"}).ok
    assert nb.all()[0].review.state == "review"
    app.shift = 2
    nb.note_solver(NET, "V(b)", "7.5", 7.5, "V", True, "Correcto.")   # acertarlo en Resolver también cuenta
    assert nb.all()[0].review.state == "done"


def test_a_maths_exercise(app):
    from academic_core.application import math_drill as X
    nb, d = app.error_notebook, X.make("derivadas", "facil", 3)
    right = X.answer(d)[0]["text"]
    nb.note_math(d, right, True, "")
    assert nb.all() == []                                         # acertado a la primera: no es un fallo
    d = X.make("derivadas", "facil", 4)
    right = X.answer(d)[0]["text"]
    nb.note_math(d, "x^99", False, "No es equivalente a la solución.")
    (m,) = nb.all()
    assert (m.origin, m.subject, m.concept, m.given, m.where) == (EN.MATH, "Matemáticas", "Derivadas", "x⁹⁹", "No es equivalente a la solución.")
    assert m.ask and "*" not in m.ask + m.correct and nb.method(m)
    assert nb.check(m, {"answer": "x+"}).ok is None and nb.check(m, {"answer": ""}).ok is None
    assert not nb.check(m, {"answer": "x^98"}).ok and nb.check(m, {"answer": right}).ok
    assert nb.all()[0].review.state == "review"


def test_a_physics_exercise(app):
    from academic_core.application import physics_drill as X
    nb, d = app.error_notebook, X.make("cinematica", "facil", 1)
    good = X.said(d).split(" = ")[1]
    nb.note_physics(d, good, True, "")
    assert nb.all() == []
    nb.note_physics(d, f"-{good}", False, X.SIGN)
    (m,) = nb.all()
    assert (m.origin, m.subject, m.concept, m.type) == (EN.PHYSICS, "Física", "Cinemática", "Signo") and m.ask == d.ask and m.correct == X.said(d) and nb.method(m)
    assert nb.check(m, {"answer": "rápido"}).ok is None and nb.check(m, {"answer": "3 kg"}).ok is None
    assert not nb.check(m, {"answer": "1"}).ok and nb.check(m, {"answer": good}).ok


def test_a_kept_maths_exercise_is_the_same_one():
    """Se guarda entero: el que vuelve de la base se corrige y se resuelve igual."""
    from academic_core.application import math_drill as X
    for topic, _name in X.TOPICS:
        d = X.make(topic, "media", 2)
        back = X.unpack(json.loads(json.dumps(X.pack(d))))
        given = "; ".join(r["text"] for r in X.answer(d))
        assert X.answer(back) == X.answer(d) and X.digest(X.pack(back)) == X.digest(X.pack(d)) and X.check(back, given).right, topic
