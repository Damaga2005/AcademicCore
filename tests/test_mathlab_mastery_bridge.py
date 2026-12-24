# SPDX-License-Identifier: MIT
"""Pruebas unitarias para el bridge entre MathLab y D6 Question Bank / F10 Mastery."""

from decimal import Decimal
import pytest

from academic_core.application.mathlab_bridge import (
    ejercicio_a_question,
    evalua_ejercicio_mathlab,
    construir_attempt_evidence,
)
from academic_core.application.mastery import MasteryService
from academic_core.domain.circuits.mathlab import ejercicios as EJ
from academic_core.domain.planning import StudyConcept
from academic_core.domain import entities as E
from academic_core.domain.question_bank import Question
from academic_core.infrastructure.academic_store import (
    MasteryRepository,
    PersonalRepository,
)
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.repositories import AcademicRepository


def test_ejercicio_a_question_limites():
    ej = EJ.genera(tema="limites", dificultad="media", semilla=42)
    q = ejercicio_a_question(ej, bank_slug="mathlab-calculo", numero=101)

    assert isinstance(q, Question)
    assert q.question_id == "question:mathlab-calculo:q:00101"
    assert q.statement == ej.enunciado
    assert q.difficulty == "medium"
    assert q.owner_slug == "mathlab-calculo"
    assert len(q.concepts) == 1
    assert q.concepts[0] == "concept:mathlab:c:00101"
    assert "tema-limites" in q.tags


def test_ejercicio_a_question_algebra_lineal():
    ej = EJ.genera(tema="algebra lineal", dificultad="facil", semilla=7)
    q = ejercicio_a_question(ej, bank_slug="mathlab-algebra", numero=5)

    assert isinstance(q, Question)
    assert q.question_id == "question:mathlab-algebra:q:00005"
    assert q.difficulty == "easy"
    assert q.owner_slug == "mathlab-algebra"
    assert q.concepts[0] == "concept:mathlab:c:00005"


def test_evalua_intento_correcto_e_incorrecto():
    ej = EJ.genera(tema="derivadas", dificultad="facil", semilla=12)

    # Respuesta exacta esperada
    veredicto_ok, item_ok = evalua_ejercicio_mathlab(
        ejercicio=ej,
        respuesta=ej.solucion,
        student_id="student-1",
        session_id="session-101",
        bank_slug="mathlab-calculo",
        numero=1,
    )

    assert veredicto_ok.correcto is True
    assert item_ok.is_correct is True
    assert item_ok.score == Decimal("1.0")
    assert item_ok.ratio == Decimal("1.0")
    assert item_ok.verified is True
    assert item_ok.question_id == "question:mathlab-calculo:q:00001"

    # Respuesta errónea
    veredicto_bad, item_bad = evalua_ejercicio_mathlab(
        ejercicio=ej,
        respuesta="x^99 + 999",
        student_id="student-1",
        session_id="session-101",
        bank_slug="mathlab-calculo",
        numero=1,
    )

    assert veredicto_bad.correcto is False
    assert item_bad.is_correct is False
    assert item_bad.score == Decimal("0.0")
    assert item_bad.ratio == Decimal("0.0")


def test_integracion_con_mastery_service(tmp_path):
    """Valida que un intento de MathLab actualiza el estado de maestría F10 de forma determinista."""
    db = Database(tmp_path / "mathlab_mastery.db")
    ac = AcademicRepository(db)
    ac.add_subject(E.Subject("subject:mathlab", "ML", "MathLab", "ML"))
    ac.add_topic(E.Topic("topic:mathlab:t01", "subject:mathlab", "01", "Integrales"))
    ac.add_topic(E.Topic("topic:mathlab:t02", "subject:mathlab", "02", "Integrales II"))

    pe = PersonalRepository(db)
    pe.add_concept(StudyConcept("concept:mathlab:c:00001", "subject:mathlab", "Integral 1"))
    pe.add_concept(StudyConcept("concept:mathlab:c:00002", "subject:mathlab", "Integral 2"))

    mrepo = MasteryRepository(db)
    service = MasteryService(repo=mrepo, academic=ac, personal=pe)

    ej1 = EJ.genera(tema="integrales", dificultad="media", semilla=3)
    ej2 = EJ.genera(tema="integrales", dificultad="media", semilla=4)

    # El alumno acierta ej1 y falla ej2
    _, item1 = evalua_ejercicio_mathlab(
        ej1, ej1.solucion, student_id="student-42", session_id="sess-1", numero=1
    )
    _, item2 = evalua_ejercicio_mathlab(
        ej2, "0", student_id="student-42", session_id="sess-1", numero=2
    )

    attempt = construir_attempt_evidence(
        session_id="sess-1",
        assessment_id="quiz-integrales",
        student_id="student-42",
        attempt_number=1,
        items=[item1, item2],
    )

    assert attempt.total_score == Decimal("1.0")
    assert attempt.max_possible == Decimal("2")
    assert attempt.percentage == Decimal("50")
    assert attempt.passed is True

    # Aplicar evidencia en el modelo de maestría F10
    res = service.apply_evidence(attempt)
    assert res["applied"] == 2

    # Verificar que el concepto tiene estado Bayesian posterior
    c_ref1 = item1.concepts[0]
    st1 = service.get_mastery("student-42", c_ref1)
    assert st1 is not None
    assert st1.alpha > Decimal(1)

    c_ref2 = item2.concepts[0]
    st2 = service.get_mastery("student-42", c_ref2)
    assert st2 is not None
    assert st2.beta > Decimal(1)


def test_una_solucion_fraccionaria_no_se_pierde():
    from dataclasses import replace

    ex = replace(EJ.genera("ecuaciones", "media", 3), tipo="numero")
    assert ejercicio_a_question(replace(ex, solucion="1/3")).answer_spec == {"expression": "1/3"}
    assert ejercicio_a_question(replace(ex, solucion="1.5")).answer_spec == {"value": "1.5"}
