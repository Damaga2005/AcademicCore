# SPDX-License-Identifier: MIT
"""DL-12 §15.3: el ejercicio digital como tipo de pregunta ``digital_circuit`` del banco D6.

Se comprueba: el banco valida el ejercicio entero (y lo rechaza si no es válido o lleva
más claves); el corrector F9 da acierto/fallo/fallo por restricción con los motivos
``digital_*`` y, para lo ilegible, ``needs_review`` (sin veredicto); la práctica expone
solo cómo se entrega (no la solución) y el formulario arma y restaura la entrega.
También secuencial (``digital-seq-exercise/1``): el banco lo valida en el dominio y el
corrector, que simula el circuito, lo registra la capa de aplicación; sin él,
``needs_review``. Sus veredictos se contrastan con el oráculo independiente de
``test_dl12_secuencial`` (simulación directa de la FSM y del circuito) sobre la solución
generada y sus mutantes.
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
    assert json.loads(_q(seq).answer_spec["ejercicio"]) == seq      # el secuencial entra
    for malo in ({**seq, "fsm": "tipo: moore"}, {**seq, "otra": 1},
                 {**seq, "restricciones": {"max_puertas": 0}}):
        with pytest.raises(DomainError):
            _q(malo)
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


# -- secuencial ------------------------------------------------------------------------------

def _entrega(dis):
    return {"circuit": {"elements": dis.elements, "wires": [list(w) for w in dis.wires]}}


_MOTIVO = {"correcto": "digital_correct", "incorrecto": "digital_incorrect",
           "incumple": "digital_constraint", "ilegible": "needs_review"}


def _cota(c, dis) -> int:
    """Longitud que recorre el oráculo. Sin entradas (contadores) hay una sola secuencia de
    cada longitud y la máquina producto tiene como mucho 2^biestables × estados de la FSM:
    con esa cota el oráculo es **exhaustivo**. Con entradas (detectores), 6 pasos (como en
    ``test_dl12_secuencial``): ahí solo es una muestra acotada."""
    from test_dl12_secuencial import _CARACT, _lee_fsm
    _t, ent, _s, _i, sig, _o = _lee_fsm(c["fsm"])
    if ent:
        return 6
    el, _ = dis.datos_planos()
    return 2 ** sum(e["type"] in _CARACT for e in el.values()) * len(sig)


@pytest.mark.parametrize("plantilla", ["contador", "detector"])
def test_secuencial_en_el_banco_frente_al_oraculo(plantilla):
    import random

    from test_dl12_secuencial import _mutantes, _oraculo

    import academic_core.application.correction  # noqa: F401  (registra el corrector)
    from academic_core.application.digital_design import DigitalDesign
    rng = random.Random(5)
    vistos: dict = {}
    for s in range(4):
        for nivel in (1, 2):
            c = DigitalExercisesService().genera(plantilla, s, nivel)
            q = _q(c, s * 10 + nivel)
            dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
            v = correct_answer(q, _entrega(dis))
            assert (v.is_correct, v.ratio, v.reason) == (True, 1, "digital_correct")
            assert _oraculo(c, dis) is None
            for m in _mutantes(dis, rng):
                v = correct_answer(q, _entrega(m))
                vistos[v.reason] = vistos.get(v.reason, 0) + 1
                if v.reason == "needs_review":
                    assert v.is_correct is None and v.ratio is None
                    continue
                o = _oraculo(c, m, L=_cota(c, m))
                if v.reason == "digital_incorrect":
                    assert v.is_correct is False and o is not None, (s, nivel)
                else:
                    assert v.reason in ("digital_correct", "digital_constraint")
                    assert o is None, (s, nivel)
    assert vistos.get("digital_incorrect", 0) >= 5


def test_secuencial_restricciones_ilegible_y_forma():
    import academic_core.application.correction  # noqa: F401
    from academic_core.application.digital_design import DigitalDesign
    c = DigitalExercisesService().genera("contador", 1, 1)
    dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
    estricto = {**c, "restricciones": {"biestables": ["JKFF"], "max_puertas": 1}}
    v = correct_answer(_q(estricto), _entrega(dis))
    assert (v.is_correct, v.ratio, v.reason) == (False, 0, "digital_constraint")
    q = _q(c)
    sin = DigitalDesign.from_json(dis.to_json())
    sin.rename("CLK", "RELOJ")                      # sin reloj: ilegible, nunca correcto
    bueno = _entrega(dis)["circuit"]
    for raro in (_entrega(sin)["circuit"], {"elements": {}, "wires": []}, "texto",
                 {**bueno, "otra": 1}, {**bueno, "wires": {}},
                 {**bueno, "elements": {"g": "x"}}, {**bueno, "wires": [[["A"], "x", 0]]}):
        v = correct_answer(q, {"circuit": raro})
        assert (v.is_correct, v.ratio, v.reason) == (None, None, "needs_review"), raro
    with pytest.raises(DomainError):                # se entrega con un circuito
        correct_answer(q, {"expression": "A"})
    h = correct_answer(q, _entrega(dis)).normalized
    assert h and h == correct_answer(q, _entrega(dis)).normalized
    assert h != correct_answer(q, {"circuit": _entrega(sin)["circuit"]}).normalized


def test_secuencial_sin_corrector_registrado_no_da_veredicto(monkeypatch):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain import correction as C
    monkeypatch.setattr(C, "_CORRECTOR_SECUENCIAL", None)
    c = DigitalExercisesService().genera("detector", 2, 1)
    dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
    v = correct_answer(_q(c), _entrega(dis))
    assert (v.is_correct, v.ratio, v.reason) == (None, None, "needs_review")


def test_secuencial_intento_de_practica_de_extremo_a_extremo(tmp_path):
    import os

    from academic_core.application import AcademicApp
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.config import Settings
    from academic_core.domain import entities as E
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.academic.add_subject(E.Subject("subject:dg", "DIG", "Digital", "DIG"))
    c = DigitalExercisesService().genera("detector", 3, 1)
    ejs = [_q(c, 1), _q(c, 2), _q(c, 3)]
    app.practice.import_bank(QB.dumps_bank(QB.Bank(bank_id="bank:demo", title="D",
                                                   content_version=1, questions=tuple(ejs))))
    vistas = {v.question_id: v for v in app.practice.questions()}
    assert vistas[ejs[0].question_id].fields == (("entrega", "circuito"),)
    assert "diseno" not in repr(vistas[ejs[0].question_id])          # sin la solución
    dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
    malo = DigitalDesign.from_json(dis.to_json())
    ff = next(k for k, e in malo.elements.items() if e["type"] in ("DFF", "TFF", "JKFF", "SRFF"))
    malo.elements[ff]["inicial"] = 1 - int(malo.elements[ff].get("inicial", 0))
    ids = [q.question_id for q in ejs]
    at = app.practice.start_attempt(ids, subject_id="subject:dg")
    r = app.practice.submit(at, {ids[0]: _entrega(dis), ids[1]: _entrega(malo),
                                 ids[2]: {"circuit": {"elements": {}, "wires": []}}})
    por = {i.question_id: (i.is_correct, i.reason) for i in r.items}
    assert por == {ids[0]: (True, "digital_correct"), ids[1]: (False, "digital_incorrect"),
                   ids[2]: (None, "needs_review")}
