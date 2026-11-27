# SPDX-License-Identifier: MIT
"""CI-13 ola 7: servicio de ejercicios de circuitos, entregados (migración 027) y
evidencia hacia la maestría F10 (§15.3.6, §15.4.5, §15.6).
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from academic_core.application.circuits_exercises import (
    CircuitExercisesService, correccion_a_dict,
)
from academic_core.application.mastery import MasteryService
from academic_core.domain import entities as E
from academic_core.domain.circuits.exercises import carga, corrige
from academic_core.domain.planning import StudyConcept
from academic_core.errors import ValidationError
from academic_core.infrastructure.academic_store import MasteryRepository, PersonalRepository
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.repositories import AcademicRepository


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "ci13.db")


@pytest.fixture
def svc(db):
    return CircuitExercisesService(CircuitExercisesRepository(db))


def _crudo():
    return {"format": "circuits-exercise/1", "id": "S1", "datos": {"R1": "1 kohm", "R2": "1 kohm",
                                                                      "Vs": "10 V"},
            "objetivos": [
                {"id": "v", "magnitud": "V", "unidad": "V", "puntos": 2, "formula": "V = Vs*R2/(R1+R2)"},
                {"id": "i", "magnitud": "I", "unidad": "mA", "puntos": 2, "formula": "I = Vs/(R1+R2)"},
                {"id": "m", "tipo": "seleccion-metodo", "puntos": 2,
                 "ofrecidos": ["nodos", "thevenin"], "validos": ["nodos"],
                 "razones": {"a": "x", "b": "y"}}]}


# ---------------------------------------------------------------------------
# corrección: salida de §15.4.5
# ---------------------------------------------------------------------------

def test_salida_de_la_correccion_es_json_y_tiene_los_campos_del_spec(svc):
    r = svc.corrige(_crudo(), {"v": "5 V", "i": "5 mA", "m": "nodos"})
    json.dumps(r)                                              # serializable sin adaptadores
    assert r["veredicto"] == "correcto" and r["puntos"] == "6" and r["total"] == "6"
    assert {"veredicto", "puntos", "por_paso", "errores_tipicos", "pistas", "arrastre",
            "digest"} <= set(r)
    assert {"id", "esperado", "dado", "ok", "notas"} <= set(r["por_paso"][0])
    r2 = svc.corrige(_crudo(), {"v": "5 V", "i": "9 mA"})
    assert r2["veredicto"] == "parcial" and r2["por_paso"][2]["estado"] == "sin_respuesta"
    assert r2["digest"] != r["digest"] and r2["digest"].startswith("sha256:")


def test_correccion_determinista_mismo_digest(svc):
    a = svc.corrige(_crudo(), {"v": "5 V"})
    b = svc.corrige(_crudo(), {"v": "5 V"})
    assert a == b


def test_errores_de_entrada_son_de_validacion(svc):
    with pytest.raises(ValidationError, match="ejercicio inválido"):
        svc.corrige({"format": "otro"}, {})
    with pytest.raises(ValidationError, match="no existen"):
        svc.corrige(_crudo(), {"zzz": "1"})
    with pytest.raises(ValidationError, match="modo"):
        svc.corrige(_crudo(), {}, modo="rapido")
    with pytest.raises(ValidationError, match="modo"):
        svc.evidencia(_crudo(), {}, student_id="s", session_id="x", assessment_id="a", modo="raro")


def test_examen_no_da_pistas(svc):
    c = _crudo()
    c["objetivos"][0]["pista"] = "usa un divisor"
    assert svc.corrige(c, {"v": "1 V"}, modo="estudio")["pistas"]
    assert svc.corrige(c, {"v": "1 V"}, modo="examen")["pistas"] == []


# ---------------------------------------------------------------------------
# generación y «no repetir»
# ---------------------------------------------------------------------------

def test_plantillas_y_genera(svc):
    ids = [p["id"] for p in svc.plantillas()]
    assert ids == sorted(ids) and "divisor-cargado" in ids and len(ids) == 16
    g = svc.genera("rc-conmutacion", 5, 2)
    assert g["digest"].startswith("sha256:") and g["ejercicio"]["format"] == "circuits-exercise/1"
    assert svc.genera("rc-conmutacion", 5, 2) == g
    with pytest.raises(ValidationError, match="desconocida"):
        svc.genera("nada", 1)


def test_siguiente_no_repite_y_registra(svc, db):
    vistos = []
    for _ in range(12):
        g = svc.siguiente("alu-1", "divisor-cargado", nivel=2)
        assert g["digest"] not in vistos
        vistos.append(g["digest"])
    repo = CircuitExercisesRepository(db)
    assert repo.digests("alu-1") == set(vistos)
    assert repo.digests("alu-1", "rc-conmutacion") == set()
    assert repo.digests("alu-2") == set()
    # otro alumno puede recibir el mismo (su semilla base es otra, pero la clave es por alumno)
    assert svc.siguiente("alu-2", "divisor-cargado", nivel=2, semilla_base="alu-1")["digest"] \
        == vistos[0]
    entregas = repo.entregas("alu-1")
    assert len(entregas) == 12 and {e["plantilla"] for e in entregas} == {"divisor-cargado"}
    assert all(e["nivel"] == 2 and e["version"] == 1 for e in entregas)


def test_registra_dos_veces_no_duplica(db):
    repo = CircuitExercisesRepository(db)
    assert repo.registra("a", "d1", "p", 1, "s", 1) is True
    assert repo.registra("a", "d1", "p", 1, "s", 1) is False
    assert len(repo.entregas("a")) == 1
    assert repo.registra("b", "d1", "p", 1, "s", 1, ("t",)) is True
    assert repo.entregas("b")[0]["trampas"] == "t"


def test_siguiente_necesita_repo_y_alumno(svc):
    with pytest.raises(ValidationError, match="repositorio"):
        CircuitExercisesService().siguiente("a", "divisor-cargado")
    with pytest.raises(ValidationError, match="student_id"):
        svc.siguiente(" ", "divisor-cargado")
    with pytest.raises(ValidationError, match="desconocida"):
        svc.siguiente("a", "nada")


def test_el_ejercicio_siguiente_se_corrige_con_su_clave(svc):
    g = svc.siguiente("alu-9", "bode-sintesis", nivel=3)
    ej = carga(g["ejercicio"])
    resp = {o.id: o.corrige("", {}).esperado for o in ej.objetivos}
    assert svc.corrige(g["ejercicio"], resp)["veredicto"] == "correcto"


def test_migracion_027_existe(db):
    cx = db.connect()
    try:
        cols = {r[1] for r in cx.execute("PRAGMA table_info(circuit_exercises_delivered)")}
    finally:
        cx.close()
    assert {"student_id", "digest", "plantilla", "version", "semilla", "nivel", "trampas",
            "entregado"} <= cols


# ---------------------------------------------------------------------------
# evidencia hacia F10
# ---------------------------------------------------------------------------

def test_evidencia_mapea_decidido_parcial_y_sin_respuesta(svc):
    ev = svc.evidencia(_crudo(), {"v": "5 V", "i": "9 mA"}, student_id="al", session_id="se",
                       assessment_id="as", conceptos={"v": ["concept:circuits:c:00001"],
                                                      "i": ["concept:circuits:c:00002"]},
                       topic_ref="topic:circuits:t01")
    por = {i.question_id.rsplit(":", 1)[1]: i for i in ev.items}
    assert por["v"].is_correct is True and por["v"].ratio == Decimal(1)
    assert por["i"].is_correct is False and por["i"].ratio == 0
    assert por["m"].is_correct is None and por["m"].reason == "omitted"
    assert ev.total_score == Decimal(2) and ev.max_possible == Decimal(6)
    assert ev.passed is False and all(i.verified for i in ev.items)
    assert por["v"].concepts == ("concept:circuits:c:00001",) and por["m"].concepts == ()


def test_paso_parcial_o_por_revisar_no_da_veredicto(svc):
    crudo = _crudo()
    crudo["objetivos"] = [{"id": "r", "tipo": "region-de-trabajo", "puntos": 4,
                           "dispositivos": {"D1": {"clase": "diodo", "estado": "on"},
                                            "D2": {"clase": "diodo", "estado": "off"}}}]
    ev = svc.evidencia(crudo, {"r": "D1: on; D2: on"}, student_id="al", session_id="se",
                       assessment_id="as")
    assert ev.items[0].ratio == Decimal("0.5") and ev.items[0].is_correct is None
    crudo["objetivos"] = [{"id": "e", "tipo": "expresion", "puntos": 2, "variables": ["x"],
                           "esperado": "1/x"}]
    ev = svc.evidencia(crudo, {"e": "log(x)"}, student_id="al", session_id="se", assessment_id="as")
    assert ev.items[0].is_correct is False


def test_el_digest_del_item_cambia_con_el_ejercicio(svc):
    a = svc.evidencia(_crudo(), {}, student_id="a", session_id="s", assessment_id="x")
    c2 = _crudo()
    c2["datos"]["Vs"] = "12 V"
    b = svc.evidencia(c2, {}, student_id="a", session_id="s", assessment_id="x")
    assert a.items[0].question_digest != b.items[0].question_digest


def test_integracion_con_mastery_service(tmp_path):
    db = Database(tmp_path / "mastery.db")
    ac = AcademicRepository(db)
    ac.add_subject(E.Subject("subject:circuits", "CI", "Circuitos", "CI"))
    ac.add_topic(E.Topic("topic:circuits:t01", "subject:circuits", "01", "Divisor"))
    pe = PersonalRepository(db)
    pe.add_concept(StudyConcept("concept:circuits:c:00001", "subject:circuits", "Divisor"))
    pe.add_concept(StudyConcept("concept:circuits:c:00002", "subject:circuits", "Corriente"))
    mastery = MasteryService(repo=MasteryRepository(db), academic=ac, personal=pe)
    svc = CircuitExercisesService(CircuitExercisesRepository(db))
    ev = svc.evidencia(_crudo(), {"v": "5 V", "i": "9 mA"}, student_id="alu", session_id="s1",
                       assessment_id="quiz", topic_ref="topic:circuits:t01",
                       conceptos={"v": ["concept:circuits:c:00001"],
                                  "i": ["concept:circuits:c:00002"]})
    res = mastery.apply_evidence(ev)
    assert res["applied"] == 2                         # «m» (sin respuesta, sin concepto) no cuenta
    ok = mastery.get_mastery("alu", "concept:circuits:c:00001")
    mal = mastery.get_mastery("alu", "concept:circuits:c:00002")
    assert ok.alpha > Decimal(1) and mal.beta > Decimal(1)
    assert mastery.apply_evidence(ev)["applied"] == 0  # idempotente


def test_sin_conceptos_no_se_inventan(tmp_path):
    db = Database(tmp_path / "m2.db")
    mastery = MasteryService(repo=MasteryRepository(db), academic=AcademicRepository(db),
                             personal=PersonalRepository(db))
    ev = CircuitExercisesService().evidencia(_crudo(), {"v": "5 V"}, student_id="a",
                                             session_id="s", assessment_id="q")
    assert mastery.apply_evidence(ev)["applied"] == 0


def test_correccion_a_dict_no_pierde_decimales():
    ej = carga(_crudo())
    d = correccion_a_dict(corrige(ej, {"v": "5 V"}))
    assert d["puntos"] == "2" and Decimal(d["por_paso"][0]["maximo"]) == 2


# ---------------------------------------------------------------------------
# circuito adjunto y abrir en el laboratorio (§15.5)
# ---------------------------------------------------------------------------

def _con_esquema(esquema):
    c = _crudo()
    c["esquema"] = esquema
    return c


@pytest.mark.parametrize("esquema, motivo", [
    ("", "esquema"),
    (5, "esquema"),
    ("x" * 200001, "esquema"),
    ("t\nZ1 a b c d e f g", "esquema"),
    ("{", "esquema"),
    ('{"format": "circuits/1", "schema": 1}', "sin componentes"),
], ids=["vacio", "no-texto", "demasiado-largo", "netlist-roto", "json-roto", "sin-componentes"])
def test_esquema_adjunto_invalido(svc, esquema, motivo):
    with pytest.raises(ValidationError, match=motivo):
        svc.carga(_con_esquema(esquema))


def test_abre_en_laboratorio_con_netlist_y_con_esquema(tmp_path):
    from academic_core.application.circuits import CircuitsService
    from academic_core.domain.circuits.circuits.schematic import SchematicDoc
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.infrastructure.circuits import EngineeringRepository
    db = Database(tmp_path / "lab.db")
    eng = CircuitsService(EngineeringRepository(db), None)
    eng.create_project("P")
    svc = CircuitExercisesService()
    n1 = svc.abre_en_laboratorio(eng, "P", _con_esquema("Divisor\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 1k\n"))
    assert n1 == "Divisor" and "Divisor" in eng.repo.circuits_of("P")
    n2 = svc.abre_en_laboratorio(eng, "P", _con_esquema("Divisor\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 1k\n"))
    assert n2 == "Divisor (2)"                                # no pisa el anterior
    c, _ = parse_spice("t\nR1 IN OUT 1k\nC1 OUT 0 1u\n")
    json_esq = SchematicDoc.from_circuit(c, "x").to_json()
    n3 = svc.abre_en_laboratorio(eng, "P", _con_esquema(json_esq))
    assert n3 in eng.repo.circuits_of("P")
    with pytest.raises(ValidationError, match="no trae circuito adjunto"):
        svc.abre_en_laboratorio(eng, "P", _crudo())
    with pytest.raises(ValidationError):
        svc.abre_en_laboratorio(eng, "Q", _con_esquema("T\nR1 A 0 1k\n"))      # proyecto inexistente


def test_abre_respuesta_solo_en_objetivos_circuito(tmp_path):
    from academic_core.application.circuits import CircuitsService
    from academic_core.infrastructure.circuits import EngineeringRepository
    eng = CircuitsService(EngineeringRepository(Database(tmp_path / "lab2.db")), None)
    eng.create_project("P")
    svc = CircuitExercisesService()
    c = _crudo()
    c["objetivos"].append({"id": "r", "tipo": "circuito", "puntos": 1,
                           "referencia": "R1 IN OUT 1k\nR2 OUT 0 1k"})
    r = svc.abre_respuesta(eng, "P", c, "r", "R1 IN OUT 2k\nR2 OUT 0 2k")
    assert r["nudo"] == "OUT" and r["entrada"] == "IN" and r["circuito"].endswith("(respuesta)")
    with pytest.raises(ValidationError, match="solo los objetivos de tipo circuito"):
        svc.abre_respuesta(eng, "P", c, "v", "x")
    with pytest.raises(ValidationError, match="desconocido"):
        svc.abre_respuesta(eng, "P", c, "zzz", "x")
    with pytest.raises(ValidationError, match="no se puede cargar"):
        svc.abre_respuesta(eng, "P", c, "r", "V1 IN 0 5\nR1 IN OUT 1k")        # trae fuente
