# SPDX-License-Identifier: MIT
"""DL-12: «no repetir» y siguiente ejercicio adaptado.

La regla de ``domain/digital/adaptativo`` se contrasta con un oráculo escrito aquí de otra
forma (recorriendo el historial hacia atrás), en **todos** los historiales de hasta 3
intentos con 2 plantillas, 3 niveles y 5 veredictos × pista 0/2 (exhaustivo en ese
alcance, no en general).
"""

from __future__ import annotations

import itertools

import pytest

from academic_core.application import digital_ejercicios as DE
from academic_core.application.digital_ejercicios import (
    DigitalExercisesService,
    contenido_de,
)
from academic_core.domain.digital.adaptativo import recomienda
from academic_core.errors import ValidationError
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.digital_store import DigitalExercisesRepository

PL = ["p", "q"]


def _oraculo(intentos, plantillas):
    dec = [i for i in intentos if i["veredicto"] in ("correcto", "incorrecto", "incumple")
           and i["plantilla"] in plantillas]

    def ok(i):
        return i["veredicto"] == "correcto" and i["pista"] < 2
    # plantillas cuyo último intento decidido es un fallo, y cuándo fue
    fallos = {}
    for p in plantillas:
        suyos = [k for k, i in enumerate(dec) if i["plantilla"] == p]
        if suyos and not ok(dec[suyos[-1]]):
            fallos[p] = suyos[-1]
    if fallos:
        p = min(fallos, key=lambda x: -fallos[x])
    else:
        cuenta = {x: sum(1 for i in dec if i["plantilla"] == x) for x in plantillas}
        p = min(plantillas, key=lambda x: (cuenta[x], plantillas.index(x)))
    suyos = [i for i in dec if i["plantilla"] == p]
    if not suyos:
        return p, 1
    n = suyos[-1]["nivel"]
    ult = [i for i in reversed(suyos) if i["nivel"] == n][:2]
    if len(ult) == 2 and ok(ult[0]) and ok(ult[1]):
        return p, min(3, n + 1)
    if len(ult) == 2 and not ok(ult[0]) and not ok(ult[1]):
        return p, max(1, n - 1)
    return p, n


_UNO = [{"plantilla": p, "nivel": n, "veredicto": v, "pista": pi}
        for p in PL for n in (1, 2, 3)
        for v in ("correcto", "incorrecto", "incumple", "ilegible", "sin_verificar")
        for pi in (0, 2)]


def test_regla_frente_al_oraculo_exhaustivo():
    n = 0
    for largo in range(4):
        for hist in itertools.product(_UNO, repeat=largo):
            r = recomienda(list(hist), PL)
            assert (r["plantilla"], r["nivel"]) == _oraculo(list(hist), PL), hist
            n += 1
    assert n == 1 + 60 + 60 ** 2 + 60 ** 3


def test_casos_de_la_regla():
    ok = {"plantilla": "p", "nivel": 1, "veredicto": "correcto", "pista": 0}
    assert recomienda([], PL) == {"plantilla": "p", "nivel": 1, "motivo": "para empezar"}
    r = recomienda([ok, ok], PL)
    assert (r["plantilla"], r["nivel"]) == ("q", 1)          # la menos practicada
    r = recomienda([ok, ok, {**ok, "plantilla": "q"}, {**ok, "plantilla": "q"},
                    {**ok, "plantilla": "p"}], PL)
    assert (r["plantilla"], r["nivel"]) == ("q", 2) and "subes" in r["motivo"]
    mal = {**ok, "nivel": 2, "veredicto": "incorrecto"}
    r = recomienda([mal, mal], PL)
    assert (r["plantilla"], r["nivel"]) == ("p", 1) and "bajas" in r["motivo"]
    # con la solución vista (pista 3) un acierto no sube de nivel
    r = recomienda([{**ok, "pista": 3}, {**ok, "pista": 3}], PL)
    assert r["plantilla"] == "p" and r["nivel"] == 1
    with pytest.raises(ValueError):
        recomienda([], [])


@pytest.fixture
def svc(tmp_path):
    return DigitalExercisesService(DigitalExercisesRepository(Database(tmp_path / "e.db")))


def test_no_repite_contenido_y_se_agota_sin_repetir(svc, monkeypatch):
    monkeypatch.setattr(DE, "MAX_SEMILLAS", 25)
    vistos = []
    while True:
        try:
            r = svc.siguiente("ana", "reducir_sop", 1)
        except ValidationError as e:
            assert "no quedan" in str(e)
            break
        vistos.append(contenido_de(r["ejercicio"]))
        assert len(vistos) <= 25
    assert len(vistos) == len(set(vistos)) >= 5
    # todo lo que hay en las 25 semillas se entregó (y nada más)
    posibles = {contenido_de(svc.genera("reducir_sop", f"ana:{k}", 1)) for k in range(25)}
    assert set(vistos) == posibles
    # otro alumno empieza de cero (con la misma base de semillas recibe el primero)
    r = svc.siguiente("bea", "reducir_sop", 1, semilla_base="ana")
    assert contenido_de(r["ejercicio"]) == vistos[0]


def test_misma_funcion_con_otra_semilla_es_el_mismo_ejercicio():
    a = DigitalExercisesService().genera("reducir_sop", 1, 1)
    b = {**a, "id": "otro", "solucion": {}}
    assert contenido_de(a) == contenido_de(b)
    assert contenido_de(a) != contenido_de({**a, "restricciones": {"forma": "sop"}})


def test_intentos_y_siguiente_adaptado(svc):
    r = svc.siguiente_adaptado("ana")
    assert r["plantilla"] == "reducir_sop" and r["nivel"] == 1 and r["motivo"]
    c = r["ejercicio"]
    assert svc.corrige_entregado("ana", c, "A")["veredicto"] == "incorrecto"
    assert svc.recomienda("ana")["plantilla"] == "reducir_sop"           # repasa el fallo
    sol = c["solucion"]["expresion"]
    svc.corrige_entregado("ana", c, sol)
    assert svc.recomienda("ana")["plantilla"] == "reducir_pos"           # menos practicada
    # dos aciertos en nivel 1 → nivel 2
    c2 = svc.siguiente("ana", "reducir_sop", 1)["ejercicio"]
    svc.corrige_entregado("ana", c2, c2["solucion"]["expresion"])
    for p in [k for k, _ in svc.plantillas()][1:]:
        x = svc.siguiente("ana", p, 1)["ejercicio"]
        d = x["solucion"].get("expresion") if x.get("entrega") == "expresion" else \
            svc.solucion_como_diseno(x)
        svc.corrige_entregado("ana", x, d)
    # reducir_sop lleva 3 intentos y las demás 1: toca la menos practicada, en nivel 1
    r = svc.recomienda("ana")
    assert (r["plantilla"], r["nivel"]) == ("reducir_pos", 1)
    # completar dos aciertos en todas las demás: vuelve reducir_sop, en nivel 2
    # (el detector de nivel 1 solo tiene 2 ejercicios distintos, «01» y «10», y el
    # contador 3: con los secuenciales se pide el nivel 2)
    for p in [k for k, _ in svc.plantillas()][1:]:
        for _ in range(2):
            x = svc.siguiente("ana", p, 2 if p in ("contador", "detector") else 1)["ejercicio"]
            d = x["solucion"].get("expresion") if x.get("entrega") == "expresion" else \
                svc.solucion_como_diseno(x)
            svc.corrige_entregado("ana", x, d)
    r = svc.recomienda("ana")
    assert (r["plantilla"], r["nivel"]) == ("reducir_sop", 2)
    assert svc.siguiente_adaptado("ana")["nivel"] == 2
    # el detector de nivel 1 se agota sin repetir
    with pytest.raises(ValidationError, match="no quedan"):
        for _ in range(3):
            svc.siguiente("ana", "detector", 1)
    # ilegible: se guarda pero no cuenta
    n = len(svc.repo.intentos("ana"))
    svc.corrige_entregado("ana", c, "A +")
    assert len(svc.repo.intentos("ana")) == n + 1


def test_falla_cerrado(svc):
    with pytest.raises(ValidationError):
        DigitalExercisesService().siguiente("ana", "reducir_sop")
    with pytest.raises(ValidationError):
        svc.siguiente("", "reducir_sop")
    c = DigitalExercisesService().genera("reducir_sop", 1, 1)
    with pytest.raises(ValidationError, match="no consta"):
        svc.corrige_entregado("ana", c, "A")
    r = svc.siguiente("ana", "reducir_sop", 1)
    with pytest.raises(ValidationError):
        svc.corrige_entregado("ana", r["ejercicio"], "A", pista=True)
    # el mismo intento dos veces no duplica
    svc.corrige_entregado("ana", r["ejercicio"], "A")
    svc.corrige_entregado("ana", r["ejercicio"], "A")
    assert len(svc.repo.intentos("ana")) == 1
