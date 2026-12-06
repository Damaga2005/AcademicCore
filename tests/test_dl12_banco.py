# SPDX-License-Identifier: MIT
"""DL-12 §15.3: el ejercicio digital como tipo de pregunta ``digital_circuit`` del banco D6.

Se comprueba: el banco valida el ejercicio entero (y lo rechaza si no es válido o lleva
más claves); el corrector F9 da acierto/fallo/fallo por restricción con los motivos
``digital_*`` y, para lo ilegible, ``needs_review`` (sin veredicto); la práctica expone
solo cómo se entrega (no la solución) y el formulario arma y restaura la entrega.
Solo combinacional: un ``digital-seq-exercise/1`` no se admite en el banco (el dominio
no simula diseños; se corrige en el laboratorio).
"""

from __future__ import annotations

import json

import pytest
from test_dl12_validacion_oficial import dibujar

from academic_core.application.digital_ejercicios import DigitalExercisesService
from academic_core.application.practice import QuestionView
from academic_core.domain import question_bank as QB
from academic_core.domain.correction import REASONS, correct_answer
from academic_core.domain.entities import DomainError

EJ = {"esquema": "digital-exercise/1", "id": "banco-1", "enunciado": "Haz A·B + C",
      "variables": ["A", "B", "C"], "salidas": [{"nombre": "F", "expresion": "A*B + C"}],
      "restricciones": {"max_puertas": 2}}


def _q(ej, n=1):
    return QB.Question(question_id=f"question:demo:q:{n:05d}", statement="S", owner_slug="demo",
                       qtype="digital_circuit", answer_spec={"ejercicio": ej})


def _circ(expr, vs=("A", "B", "C")):
    d = dibujar(expr, list(vs))
    return {"circuit": {"elements": d.elements, "wires": [list(w) for w in d.wires]}}


def test_el_banco_valida_el_ejercicio():
    q = _q(EJ)
    # guardado como texto JSON canónico (el banco limita la profundidad a MAX_DEPTH)
    assert json.loads(q.answer_spec["ejercicio"]) == EJ
    assert _q(q.answer_spec["ejercicio"]).answer_spec == q.answer_spec
    assert _q(dict(reversed(list(EJ.items())))).answer_spec == q.answer_spec
    banco = QB.Bank(bank_id="bank:demo", title="D", content_version=1, questions=(q,))
    assert QB.parse_bank(QB.dumps_bank(banco)).questions[0].answer_spec == q.answer_spec
    for malo in ({"esquema": "otro"}, {**EJ, "variables": []}, {**EJ, "salidas": "F"}, [1], "{roto", "[1]",
                  "x" * (QB.MAX_DIGITAL_EXERCISE_LEN + 1),
                  " " * QB.MAX_DIGITAL_EXERCISE_LEN + json.dumps(EJ), '"texto"'):
        with pytest.raises(DomainError):
            _q(malo)
    with pytest.raises(DomainError):
        QB.Question(question_id="question:demo:q:00001", statement="S", owner_slug="demo",
                    qtype="digital_circuit", answer_spec={"ejercicio": EJ, "solucion": "x"})
    seq = DigitalExercisesService().genera("detector", 1, 2)
    with pytest.raises(DomainError):
        _q(seq)
    assert {"digital_correct", "digital_incorrect", "digital_constraint"} <= set(REASONS)


def test_veredictos_del_circuito():
    q = _q(EJ)
    v = correct_answer(q, _circ("A*B + C"))
    assert (v.is_correct, v.ratio, v.reason) == (True, 1, "digital_correct")
    v = correct_answer(q, _circ("A + C"))
    assert (v.is_correct, v.ratio, v.reason) == (False, 0, "digital_incorrect")
    v = correct_answer(q, _circ("(A*B)'' + C"))
    assert (v.is_correct, v.ratio, v.reason) == (False, 0, "digital_constraint")
    bueno = _circ("A*B + C")["circuit"]
    # ilegible → needs_review, sin veredicto (falla cerrado)
    for raro in ({"elements": [], "wires": []}, {"elements": {}, "wires": []},
                 {"elements": {"g": {"type": "NADA"}}, "wires": [["x", "g", 0]]}, "texto",
                 {**bueno, "otra": 1}, {**bueno, "wires": {}},
                 {**bueno, "elements": {"g": "x"}},                     # AttributeError
                 {**bueno, "wires": [[["A"], "and1", 0]]},              # TypeError
                 {**bueno, "elements": {**bueno["elements"], "z": {"type": "AND"}}},
                 {**bueno, "wires": {str(i): w for i, w in enumerate(bueno["wires"])}}):
        v = correct_answer(q, {"circuit": raro})
        assert (v.is_correct, v.ratio, v.reason) == (None, None, "needs_review"), raro
    # la misma entrega da la misma huella; otra entrega, otra
    h = correct_answer(q, _circ("A*B + C")).normalized
    assert h and h == correct_answer(q, _circ("A*B + C")).normalized
    assert h != correct_answer(q, _circ("A + C")).normalized


def test_veredictos_de_la_expresion_y_forma_de_la_respuesta():
    ej = {**EJ, "entrega": "expresion", "restricciones": {"forma": "sop"}}
    q = _q(ej)
    assert correct_answer(q, {"expression": "C + B*A"}).reason == "digital_correct"
    assert correct_answer(q, {"expression": "A"}).reason == "digital_incorrect"
    assert correct_answer(q, {"expression": "(A + C)*(B + C)"}).reason == "digital_constraint"
    v = correct_answer(q, {"expression": "A +"})
    assert (v.is_correct, v.reason) == (None, "needs_review")
    for mala in ({"expression": 1}, {"circuit": {}}, {"expression": "A", "circuit": {}},
                 {}, "A"):
        with pytest.raises(DomainError):
            correct_answer(q, mala)
    with pytest.raises(DomainError):              # el de circuito no admite expresión
        correct_answer(_q(EJ), {"expression": "A*B + C"})


def test_practica_no_expone_la_solucion_y_el_formulario(qtbot, tmp_path):
    from academic_core.ui.practice import AnswerForm
    vista = QuestionView(question_id="q", bank_id="b", statement="S", qtype="digital_circuit",
                         difficulty="easy", fields=(("entrega", "circuito"),))
    f = AnswerForm()
    qtbot.addWidget(f)
    f.set_question(vista)
    assert f.payload() is None
    c = _circ("A*B + C")
    f._widgets["design"].setPlainText(json.dumps(c["circuit"]))
    assert f.payload() == c
    f.set_question(vista, c)
    assert f.payload() == c
    f._widgets["design"].setPlainText("{roto")
    assert correct_answer(_q(EJ), f.payload()).reason == "needs_review"
    ve = QuestionView(question_id="q", bank_id="b", statement="S", qtype="digital_circuit",
                      difficulty="easy", fields=(("entrega", "expresion"),))
    f.set_question(ve, {"expression": "A*B"})
    assert f.payload() == {"expression": "A*B"}


def test_la_practica_solo_da_la_forma_de_entrega(tmp_path):
    import os

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    banco = QB.Bank(bank_id="bank:demo", title="D", content_version=1,
                    questions=(_q(EJ), _q({**EJ, "entrega": "expresion", "restricciones": {}}, 2)))
    app.practice.import_bank(QB.dumps_bank(banco))
    vistas = {v.question_id: v for v in app.practice.questions()}
    assert vistas["question:demo:q:00001"].fields == (("entrega", "circuito"),)
    assert vistas["question:demo:q:00002"].fields == (("entrega", "expresion"),)
    for v in vistas.values():
        assert "A*B" not in repr(v)


def test_intento_de_practica_de_extremo_a_extremo(tmp_path):
    import os

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain import entities as E
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.academic.add_subject(E.Subject("subject:dg", "DIG", "Digital", "DIG"))
    ejs = [_q(EJ, 1), _q(EJ, 2), _q({**EJ, "entrega": "expresion", "restricciones": {}}, 3),
           _q(EJ, 4)]
    app.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id="bank:demo", title="D",
                                                   content_version=1, questions=tuple(ejs))))
    ids = [q.question_id for q in ejs]
    at = app.practice.start_attempt(ids, subject_id="subject:dg")
    r = app.practice.submit(at, {ids[0]: _circ("A*B + C"), ids[1]: _circ("A + C"),
                                 ids[2]: {"expression": "C + A*B"},
                                 ids[3]: {"circuit": {"elements": {}, "wires": []}}})
    por = {i.question_id: (i.is_correct, i.reason) for i in r.items}
    assert por == {ids[0]: (True, "digital_correct"), ids[1]: (False, "digital_incorrect"),
                   ids[2]: (True, "digital_correct"), ids[3]: (None, "needs_review")}
