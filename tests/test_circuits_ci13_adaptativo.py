# SPDX-License-Identifier: MIT
"""CI-13 ola 10: siguiente ejercicio según los fallos recientes (§15.3.5, migración 028)."""

from __future__ import annotations

import itertools

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import adaptativo as AD
from academic_core.domain.circuits.exercises import carga
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.errors import ValidationError
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.database import Database


class P:                                   # plantilla mínima
    def __init__(self, trampas=()):
        self.trampas = trampas


PL = {"a": P(("t1",)), "b": P(), "c": P()}


def _i(p, v, nivel=2, errores=()):
    return {"plantilla": p, "nivel": nivel, "veredicto": v, "errores": list(errores)}


def test_sin_historial_empieza_por_la_primera():
    r = AD.recomienda([], PL)
    assert r["plantilla"] == "a" and r["nivel"] == 1 and "sin historial" in r["motivo"]


def test_elige_la_de_mas_peso_de_fallo():
    h = [_i("b", "incorrecto"), _i("a", "parcial"), _i("a", "parcial"), _i("c", "correcto")]
    r = AD.recomienda(h, PL)
    assert r["plantilla"] == "b"       # a pesa 0,5+0,5 = 1, igual que b; b tiene el fallo más reciente


def test_empate_de_peso_lo_decide_el_fallo_mas_reciente_y_luego_el_id():
    h = [_i("b", "incorrecto"), _i("a", "incorrecto")]
    assert AD.recomienda(h, PL)["plantilla"] == "b"
    h = [_i("a", "incorrecto"), _i("b", "incorrecto")]
    assert AD.recomienda(h, PL)["plantilla"] == "a"
    h = [_i("c", "incorrecto", nivel=3), _i("c", "correcto")]
    assert AD.recomienda(h, PL)["plantilla"] == "c"


def test_peso_parcial_media():
    h = [_i("a", "parcial"), _i("a", "parcial"), _i("b", "incorrecto")]
    assert AD.recomienda(h, PL)["plantilla"] in ("a", "b")
    h = [_i("a", "parcial"), _i("a", "parcial"), _i("a", "parcial"), _i("b", "incorrecto")]
    assert AD.recomienda(h, PL)["plantilla"] == "a"          # 1,5 > 1


def test_sin_fallos_la_menos_practicada():
    h = [_i("a", "correcto"), _i("a", "correcto"), _i("b", "correcto")]
    r = AD.recomienda(h, PL)
    assert r["plantilla"] == "c" and "sin historial" in r["motivo"]       # c no se ha practicado
    h += [_i("c", "correcto"), _i("c", "correcto"), _i("c", "correcto")]
    r = AD.recomienda(h, PL)
    assert r["plantilla"] == "b" and "menos practicada" in r["motivo"]    # b: 1 intento; a: 2; c: 3


def test_nivel_sube_baja_o_se_queda():
    assert AD.recomienda([_i("a", "incorrecto", 3), _i("a", "incorrecto", 3)], PL)["nivel"] == 2
    h = [_i("a", "correcto", 2), _i("a", "correcto", 2), _i("b", "incorrecto"), _i("b", "incorrecto")]
    # a no tiene fallos; b sí: se elige b y baja
    r = AD.recomienda(h, PL)
    assert r["plantilla"] == "b" and r["nivel"] == 1
    # límites
    assert AD.recomienda([_i("b", "incorrecto", 1), _i("b", "incorrecto", 1)], PL)["nivel"] == 1
    sube = AD.recomienda([_i("a", "correcto", 5), _i("a", "correcto", 5), _i("a", "incorrecto", 5)], PL)
    assert sube["plantilla"] == "a" and sube["nivel"] == 5               # ya en el techo
    sube = AD.recomienda([_i("a", "correcto", 2), _i("a", "correcto", 2), _i("a", "incorrecto", 2)], PL)
    assert sube["nivel"] == 3
    mezcla = AD.recomienda([_i("a", "incorrecto", 3), _i("a", "correcto", 3)], PL)
    assert mezcla["nivel"] == 3


def test_trampa_solo_al_subir_a_nivel_3_o_mas():
    h = [_i("a", "correcto", 2), _i("a", "correcto", 2), _i("a", "incorrecto", 2)]
    r = AD.recomienda(h, PL)
    assert r["plantilla"] == "a" and r["nivel"] == 3 and r["trampas"] == ("t1",)
    h = [_i("a", "correcto", 1), _i("a", "correcto", 1), _i("a", "incorrecto", 1)]
    r = AD.recomienda(h, PL)
    assert r["nivel"] == 2 and r["trampas"] == ()
    h = [_i("b", "correcto", 3), _i("b", "correcto", 3), _i("b", "incorrecto", 3)]      # b sin trampas
    assert AD.recomienda(h, PL)["trampas"] == ()


def test_ventana_de_cinco():
    viejos = [_i("a", "correcto")] * 5
    h = viejos + [_i("a", "incorrecto")] * 3                  # los fallos quedan fuera de la ventana
    assert AD.recomienda(h, {"a": P(), "b": P()})["plantilla"] == "b"


def test_errores_tipicos_en_el_motivo_y_plantillas_desconocidas_ignoradas():
    r = AD.recomienda([_i("b", "incorrecto", errores=["x", "y"]), _i("zzz", "incorrecto")], PL)
    assert r["plantilla"] == "b" and "x, y" in r["motivo"]
    with pytest.raises(ValueError):
        AD.recomienda([], {})


def test_determinista_para_todas_las_permutaciones_de_empate():
    base = [_i("a", "incorrecto"), _i("b", "incorrecto"), _i("c", "incorrecto")]
    for perm in itertools.permutations(base):
        r = AD.recomienda(list(perm), PL)
        assert r["plantilla"] == perm[0]["plantilla"]


# ---------------------------------------------------------------------------
# servicio + base de datos
# ---------------------------------------------------------------------------

@pytest.fixture
def svc(tmp_path):
    return CircuitExercisesService(CircuitExercisesRepository(Database(tmp_path / "a.db")))


def _resp_ok(g):
    ej = carga(g["ejercicio"])
    return {o.id: o.corrige("", {}).esperado if not hasattr(o, "magnitud") else o.muestra(o.referencia)
            for o in ej.objetivos}


def test_flujo_completo_corrige_registra_y_recomienda(svc):
    g = svc.siguiente("al", "divisor-cargado", 2)
    r = svc.corrige_entregado("al", g["ejercicio"], {})              # sin respuestas: incorrecto
    assert r["veredicto"] == "incorrecto"
    intentos = svc.repo.intentos("al")
    assert len(intentos) == 1 and intentos[0]["plantilla"] == "divisor-cargado"
    assert intentos[0]["veredicto"] == "incorrecto" and intentos[0]["nivel"] == 2
    assert set(intentos[0]["pasos_fallados"]) == {"vo0", "rp", "vo", "eps"}
    rec = svc.recomienda("al")
    assert rec["plantilla"] == "divisor-cargado" and rec["nivel"] == 2
    sig = svc.siguiente_adaptado("al")
    assert sig["plantilla"] == "divisor-cargado" and sig["digest"] != g["digest"]
    assert "motivo" in sig


def test_acertar_dos_veces_sube_de_nivel(svc):
    for _ in range(2):
        g = svc.siguiente("al", "rc-conmutacion", 2)
        assert svc.corrige_entregado("al", g["ejercicio"], _resp_ok(g))["veredicto"] == "correcto"
    # solo hay una plantilla con intentos y todas sin fallos: se elige una menos practicada
    assert svc.recomienda("al")["plantilla"] != "rc-conmutacion"
    mismo = AD.recomienda(svc.repo.intentos("al"), {"rc-conmutacion": TP.PLANTILLAS["rc-conmutacion"]})
    assert mismo["nivel"] == 3 and mismo["trampas"] == ("condensador-cargado",)


def test_no_se_corrige_lo_no_entregado_y_el_intento_no_se_duplica(svc):
    g = TP.genera("divisor-cargado", "ajeno", 1)
    with pytest.raises(ValidationError, match="no consta como entregado"):
        svc.corrige_entregado("al", g.crudo, {})
    mio = svc.siguiente("al", "divisor-cargado", 1)
    svc.corrige_entregado("al", mio["ejercicio"], {})
    svc.corrige_entregado("al", mio["ejercicio"], {})                # misma corrección: no duplica
    assert len(svc.repo.intentos("al")) == 1
    svc.corrige_entregado("al", mio["ejercicio"], {"vo0": "1 V"})     # otra respuesta: otro intento
    assert len(svc.repo.intentos("al")) == 2
    with pytest.raises(ValidationError, match="repositorio"):
        CircuitExercisesService().recomienda("al")
    with pytest.raises(ValidationError, match="repositorio"):
        CircuitExercisesService().corrige_entregado("al", {}, {})


def test_intentos_de_otro_alumno_no_cuentan(svc):
    g = svc.siguiente("ana", "linea-zin", 1)
    svc.corrige_entregado("ana", g["ejercicio"], {})
    assert svc.repo.intentos("luis") == []
    assert svc.recomienda("luis")["plantilla"] == sorted(TP.PLANTILLAS)[0]


def test_migracion_028_existe(tmp_path):
    cx = Database(tmp_path / "m.db").connect()
    try:
        cols = {r[1] for r in cx.execute("PRAGMA table_info(circuit_exercise_attempts)")}
    finally:
        cx.close()
    assert {"student_id", "digest", "correccion_digest", "plantilla", "nivel", "veredicto",
            "puntos", "total", "errores", "pasos_fallados", "creado"} <= cols
