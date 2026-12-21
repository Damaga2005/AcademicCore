# SPDX-License-Identifier: MIT
"""DL-12 §15.2 y §15.4: generador sembrado, servicio de ejercicios y evidencia de maestría.

El generador se comprueba contra oráculos escritos aquí:
- la función de la solución (circuito o expresión) se evalúa con un evaluador propio y tiene
  que coincidir con Σm/d del enunciado;
- en las plantillas de mínimo con 3 variables, el coste de la solución es el de la búsqueda
  exhaustiva de ``test_dl12_corrector`` (sin Quine-McCluskey).
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from test_dl12_corrector import _F, _literales_minimos

from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_ejercicios import DigitalExercisesService
from academic_core.application.mastery import MasteryService
from academic_core.domain import identity
from academic_core.domain.digital import conceptos as CO
from academic_core.domain.digital import ejercicios as E
from academic_core.domain.digital import generador as G
from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.errors import ValidationError
from academic_core.infrastructure.academic_store import (
    MasteryRepository,
    PersonalRepository,
)
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.repositories import AcademicRepository

SEMILLAS = range(12)


def _tabla_circuito(el, wires, nombres):
    src = {(d, p): s for s, d, p in wires}

    def val(x, env):
        t = el[x]["type"]
        if t == "INPUT":
            return env[x]
        if t == "OUTPUT":
            return val(src[(x, 0)], env)
        k = 1 if t == "NOT" else el[x]["n"]
        return _F[t]([val(src[(x, p)], env) for p in range(k)])
    (o,) = [k for k, e in el.items() if e["type"] == "OUTPUT"]
    n = len(nombres)
    return [val(o, {v: (f >> (n - 1 - i)) & 1 for i, v in enumerate(nombres)})
            for f in range(1 << n)]


@pytest.mark.parametrize("plantilla", list(G.PLANTILLAS))
@pytest.mark.parametrize("nivel", [1, 2, 3])
def test_generado_es_valido_y_su_solucion_es_la_funcion(plantilla, nivel):
    for s in SEMILLAS:
        c = G.generar(plantilla, s, nivel)
        ej = E.cargar(c)
        n, max_dc = G.NIVELES[nivel]
        assert ej.n == n and len(ej.salidas) == 1
        sal = ej.salidas[0]
        assert len(sal.indiferentes) <= max_dc and (max_dc == 0) == (not sal.indiferentes)
        sol = c["solucion"]
        if ej.entrega == "expresion":
            e = parse_expr(sol["expresion"])
            tabla = [evaluate(e, {v: (f >> (n - 1 - i)) & 1 for i, v in enumerate(ej.variables)})
                     for f in range(1 << n)]
        else:
            tabla = _tabla_circuito(sol["circuito"]["elements"],
                                    [tuple(w) for w in sol["circuito"]["wires"]], ej.variables)
            tipos = {e["type"] for e in sol["circuito"]["elements"].values()} - {"INPUT", "OUTPUT"}
            if ej.restricciones.tipos:
                assert tipos <= set(ej.restricciones.tipos)
            puertas = sum(1 for e in sol["circuito"]["elements"].values()
                          if e["type"] not in ("INPUT", "OUTPUT"))
            assert puertas <= ej.restricciones.max_puertas
        for f in range(1 << n):
            if f not in sal.indiferentes:
                assert tabla[f] == int(f in sal.unos), (plantilla, nivel, s, f)
        # no trivial: depende de todas las variables (en las filas que importan)
        for i in range(n):
            bit = 1 << (n - 1 - i)
            assert any(f not in sal.indiferentes and f ^ bit not in sal.indiferentes
                       and (f in sal.unos) != ((f ^ bit) in sal.unos) for f in range(1 << n))


def test_reproducible_y_sensible_a_la_semilla():
    a = json.dumps(G.generar("reducir_sop", 5, 2), sort_keys=True)
    assert a == json.dumps(G.generar("reducir_sop", 5, 2), sort_keys=True)
    assert a != json.dumps(G.generar("reducir_sop", 6, 2), sort_keys=True)
    assert a != json.dumps(G.generar("reducir_sop", "5", 3), sort_keys=True)
    distintos = {json.dumps(G.generar("solo_nand", s, 1)["salidas"]) for s in range(40)}
    assert len(distintos) >= 25


def test_semilla_fija_da_el_mismo_ejercicio_en_cualquier_maquina():
    """Valor congelado: ``random.Random`` con semilla de texto es estable entre versiones
    y plataformas. Si cambia, cambian los ejercicios ya entregados."""
    c = G.generar("reducir_sop", 2026, 1)
    assert c["salidas"] == [{"nombre": "F", "unos": [1, 4], "indiferentes": []}]


@pytest.mark.parametrize("plantilla", ["reducir_sop", "reducir_pos"])
def test_minimo_de_tres_variables_frente_a_busqueda_exhaustiva(plantilla):
    for s in range(40):
        c = G.generar(plantilla, s, 1)
        sal = c["salidas"][0]
        unos = sal["unos"] if plantilla == "reducir_sop" else \
            [f for f in range(8) if f not in sal["unos"] and f not in sal["indiferentes"]]
        lits, terms = _literales_minimos(unos, sal["indiferentes"])
        assert (c["solucion"]["literales"], c["solucion"]["terminos"]) == (lits, terms), s


@pytest.mark.parametrize("malo", [("nada", 1, 1), ("reducir_sop", 1, 4),
                                  ("reducir_sop", True, 1), ("reducir_sop", 1.5, 1)])
def test_generador_falla_cerrado(malo):
    with pytest.raises(ValidationError):
        G.generar(*malo)


# -- servicio y maestría ------------------------------------------------------------------------

def test_catalogo_de_conceptos_estable():
    ids = [CO.concepto_de(b) for b in CO.BLOQUES]
    assert ids[0] == "concept:digital:c:00001" and CO.tema_de("implementar") == "topic:digital:t05"
    assert all(identity.validate(i) == "concept" for i in ids)
    assert all(identity.validate(CO.tema_de(b)) == "topic" for b in CO.BLOQUES)
    from academic_core.application import digital_ejercicios_seq as SQ
    assert set(CO.BLOQUES) == set(G.PLANTILLAS) | set(SQ.PLANTILLAS) == set(CO.NOMBRES)
    assert CO.BLOQUES[:5] == ("reducir_sop", "reducir_pos", "solo_nand", "solo_nor",
                              "implementar")          # ids ya entregados: no cambian
    for malo in (None, "", "otra", 3):
        assert CO.concepto_de(malo) is None and CO.tema_de(malo) is None


def test_servicio_corrige_diseno_json_y_roto():
    svc = DigitalExercisesService()
    c = svc.genera("solo_nand", 3, 1)
    d = svc.solucion_como_diseno(c)
    assert isinstance(d, DigitalDesign)
    assert svc.corrige(c, d)["veredicto"] == "correcto"
    assert svc.corrige(c, d.to_json())["veredicto"] == "correcto"
    assert svc.corrige(c, "{no es json")["veredicto"] == "ilegible"
    roto = json.loads(d.to_json())
    for e in roto["elements"].values():
        e.pop("mode", None)
    assert svc.corrige(c, json.dumps(roto))["veredicto"] == "ilegible"
    with pytest.raises(ValidationError):
        svc.corrige(c, 42)
    r = svc.genera("reducir_sop", 3, 1)
    with pytest.raises(ValidationError):
        svc.corrige(r, d)
    assert svc.corrige(r, r["solucion"]["expresion"])["veredicto"] == "correcto"


@pytest.fixture
def mundo(tmp_path):
    db = Database(tmp_path / "d.db")
    ac, pe = AcademicRepository(db), PersonalRepository(db)
    return db, ac, pe, DigitalExercisesService()


def test_registra_conceptos_idempotente(mundo):
    _db, ac, pe, svc = mundo
    assert svc.registra_conceptos(ac, pe) == {"asignatura": 1, "temas": 7, "conceptos": 7}
    assert svc.registra_conceptos(ac, pe) == {"asignatura": 0, "temas": 0, "conceptos": 0}


def test_evidencia_llega_a_la_maestria(mundo):
    db, ac, pe, svc = mundo
    svc.registra_conceptos(ac, pe)
    mastery = MasteryService(repo=MasteryRepository(db), academic=ac, personal=pe)
    c = svc.genera("reducir_sop", 11, 1)
    concepto = CO.concepto_de("reducir_sop")
    ev = svc.evidencia(c, c["solucion"]["expresion"], student_id="al", session_id="s1",
                       assessment_id="q")
    it = ev.items[0]
    assert (it.is_correct, it.concepts, it.topic_ref) == (True, (concepto,),
                                                          CO.tema_de("reducir_sop"))
    assert mastery.apply_evidence(ev)["applied"] == 1
    assert mastery.get_mastery("al", concepto).alpha > Decimal(1)
    mal = svc.evidencia(c, "A", student_id="al", session_id="s2", assessment_id="q")
    assert mal.items[0].is_correct is False
    mastery.apply_evidence(mal)
    assert mastery.get_mastery("al", concepto).beta > Decimal(1)
    # repetir la misma evidencia no suma dos veces
    assert mastery.apply_evidence(ev)["applied"] == 0


@pytest.mark.parametrize("entrega,pista,esperado", [
    ("sol", 0, True), ("sol", 1, True), ("sol", 2, None), ("sol", 3, None),
    ("A", 0, False), ("A", 2, False), ("A", 3, None),
    ("A +", 0, None),                       # ilegible: sin veredicto
])
def test_veredicto_de_la_evidencia(entrega, pista, esperado):
    svc = DigitalExercisesService()
    c = svc.genera("reducir_sop", 11, 1)
    texto = c["solucion"]["expresion"] if entrega == "sol" else entrega
    ev = svc.evidencia(c, texto, student_id="a", session_id="s", assessment_id="q", pista=pista)
    assert ev.items[0].is_correct is esperado


def test_no_minima_es_fallo_y_sin_bloque_no_hay_concepto():
    svc = DigitalExercisesService()
    c = svc.genera("reducir_sop", 11, 1)
    canon = " + ".join("".join(v if (f >> (2 - k)) & 1 else v + "'"
                               for k, v in enumerate("ABC")) for f in c["salidas"][0]["unos"])
    ev = svc.evidencia(c, canon, student_id="a", session_id="s", assessment_id="q")
    assert ev.items[0].is_correct is False and ev.items[0].reason == "digital:incumple"
    sin = {k: v for k, v in c.items() if k != "bloque"}
    ev = svc.evidencia(sin, c["solucion"]["expresion"], student_id="a", session_id="s",
                       assessment_id="q")
    assert ev.items[0].concepts == () and ev.items[0].topic_ref == ""
    with pytest.raises(ValidationError):
        svc.evidencia(c, "A", student_id="a", session_id="s", assessment_id="q", pista=True)
