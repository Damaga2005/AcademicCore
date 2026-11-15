# SPDX-License-Identifier: MIT
"""CI-13 cierre: ejercicio → concepto de maestría automático (§15.6)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.application.mastery import MasteryService
from academic_core.domain import identity
from academic_core.domain.circuits.exercises import conceptos as CO
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.domain.circuits.exercises.libro import EJEMPLOS
from academic_core.domain.planning import StudyConcept
from academic_core.infrastructure.academic_store import MasteryRepository, PersonalRepository
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.repositories import AcademicRepository


def test_catalogo_es_valido_unico_y_estable():
    assert len(set(CO.BLOQUES)) == len(CO.BLOQUES) == 17
    ids = [CO.concepto_de(b) for b in CO.BLOQUES]
    temas = [CO.tema_de(b) for b in CO.BLOQUES]
    assert len(set(ids)) == len(ids) and len(set(temas)) == len(temas)
    assert all(identity.validate(i) == "concept" for i in ids)
    assert all(identity.validate(t) == "topic" for t in temas)
    assert ids[0] == "concept:circuits:c:00001" and ids[-1] == "concept:circuits:c:00017"
    # congelado: reordenar cambiaría los ids ya guardados
    assert CO.concepto_de("CI-AF-LINEA") == "concept:circuits:c:00001"
    assert CO.concepto_de("CI-SM-GUM") == "concept:circuits:c:00017"
    assert CO.tema_de("CI-AF-LINEA") == "topic:circuits:t01" and CO.tema_de("CI-SM-GUM") == "topic:circuits:t17"
    assert set(CO.NOMBRES) == set(CO.BLOQUES)


def test_un_bloque_desconocido_no_tiene_concepto():
    for malo in (None, "", "CI-XX-NADA", 3, "ci-fe-div"):
        assert CO.concepto_de(malo) is None and CO.tema_de(malo) is None


def test_todo_bloque_de_plantilla_y_de_libro_tiene_concepto():
    """Falla si alguien añade una plantilla o un ejemplo sin dar de alta su bloque."""
    for pid in TP.PLANTILLAS:
        g = TP.genera(pid, 1, 1, ())
        assert CO.concepto_de(g.crudo["bloque"]), (pid, g.crudo["bloque"])
    for e in EJEMPLOS:
        assert CO.concepto_de(e["bloque"]), e["id"]


@pytest.fixture
def mundo(tmp_path):
    db = Database(tmp_path / "c.db")
    ac, pe = AcademicRepository(db), PersonalRepository(db)
    svc = CircuitExercisesService(CircuitExercisesRepository(db))
    return db, ac, pe, svc


def test_registra_conceptos_es_idempotente_y_no_pisa_el_estado(mundo):
    _db, ac, pe, svc = mundo
    r1 = svc.registra_conceptos(ac, pe)
    assert r1 == {"asignatura": 1, "temas": 17, "conceptos": 17}
    pe.add_concept(StudyConcept("concept:circuits:c:00011", "subject:circuits", "Divisores",
                                state="dominado"))
    assert svc.registra_conceptos(ac, pe) == {"asignatura": 0, "temas": 0, "conceptos": 0}
    estado = {c.stable_id: c.state for c in pe.concepts("subject:circuits")}
    assert estado["concept:circuits:c:00011"] == "dominado" and len(estado) == 17


def test_evidencia_automatica_llega_a_la_maestria(mundo):
    db, ac, pe, svc = mundo
    svc.registra_conceptos(ac, pe)
    mastery = MasteryService(repo=MasteryRepository(db), academic=ac, personal=pe)
    ej = next(e for e in EJEMPLOS if e["id"] == "libro/divisor-sin-carga")
    ev = svc.evidencia(ej, {"vo": "4.95 V"}, student_id="al", session_id="s1", assessment_id="q")
    assert ev.items[0].concepts == (CO.concepto_de("CI-FE-DIV"),)
    assert ev.items[0].topic_ref == CO.tema_de("CI-FE-DIV")
    assert mastery.apply_evidence(ev)["applied"] == 1
    assert mastery.get_mastery("al", CO.concepto_de("CI-FE-DIV")).alpha > Decimal(1)
    mal = svc.evidencia(ej, {"vo": "1 V"}, student_id="al", session_id="s2", assessment_id="q")
    mastery.apply_evidence(mal)
    assert mastery.get_mastery("al", CO.concepto_de("CI-FE-DIV")).beta > Decimal(1)


def test_conceptos_explicitos_mandan_y_sin_bloque_no_se_inventa(mundo):
    _db, _ac, _pe, svc = mundo
    ej = next(e for e in EJEMPLOS if e["id"] == "libro/divisor-sin-carga")
    ev = svc.evidencia(ej, {"vo": "4.95 V"}, student_id="a", session_id="s", assessment_id="q",
                       conceptos={"vo": ["concept:circuits:c:00005"]}, topic_ref="topic:circuits:t05")
    assert ev.items[0].concepts == ("concept:circuits:c:00005",)
    assert ev.items[0].topic_ref == "topic:circuits:t05"
    sin = dict(ej)
    sin.pop("bloque")
    ev = svc.evidencia(sin, {"vo": "4.95 V"}, student_id="a", session_id="s", assessment_id="q")
    assert ev.items[0].concepts == () and ev.items[0].topic_ref == ""
    raro = dict(ej, bloque="CI-XX-NADA")
    ev = svc.evidencia(raro, {"vo": "4.95 V"}, student_id="a", session_id="s", assessment_id="q")
    assert ev.items[0].concepts == ()
