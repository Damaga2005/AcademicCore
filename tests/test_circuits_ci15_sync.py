# SPDX-License-Identifier: MIT
"""CI-15 §18.5: los proyectos de Circuitos en la sincronización (F13-ext), con conflicto
explícito.

Qué se prueba, y con qué oráculo independiente:

- `sync_projects` (dominio puro): la tabla de verdad de ganadores y conflictos se **enumera
  entera** sobre un dominio finito (digests {a,b,c} × base {a,b,c,ninguna}) y se compara con
  una tabla escrita aparte en el test.
- Servicio con **dos bases reales**: lo que llega a B se compara byte a byte con
  `exportar_proyecto` de A, y el contenido de las filas se lee con SQL directo.
- Contraejemplos: remoto alterado, recurso que no casa con su nombre, bomba de
  descompresión, proyecto demasiado grande, sin servicio de circuitos, versión remota
  desconocida; en todos los casos **el proyecto local queda intacto**.

Límites: dos equipos simulados en un mismo proceso (sin red ni relojes reales: el tiempo se
inyecta); no se prueba el transporte de OneDrive; los borrados **no** se propagan (declarado).
"""

from __future__ import annotations

import base64
import json
import os
import random
import re
import sqlite3
import zlib

import pytest

from academic_core.application.sync import (
    SyncError, SyncService, _desempaqueta_proyecto, _empaqueta_proyecto, project_rid,
)
from academic_core.domain import sync as S
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

MS = 1_700_000_000_000


def _core(tmp_path, tag):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / tag)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def par(tmp_path):
    return _core(tmp_path, "a"), _core(tmp_path, "b")


def _div(r2="2 kohm", nombre="div") -> Circuit:
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q(r2), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _snap(core, ms):
    """Lo que `core` publicaría. Como en el flujo real (`CloudSyncService` guarda el estado de lo
    que empuja), se **persiste** el estado: así la versión de un recurso sin cambios es estable."""
    estado = core.sync.export_local(ms)
    for rec in estado.values():
        core.sync_store.put_state(rec)
    return S.export_snapshot(estado, core.sync.device_id, ms)


def _sincroniza(destino, origen, ms):
    """`destino` se sincroniza con el snapshot de `origen`."""
    return destino.sync.synchronize(_snap(origen, ms), now_ms=ms + 1)


def _proyecto(core, nombre="P", r2="2 kohm"):
    core.engineering.create_project(nombre)
    core.engineering.save_circuit(nombre, _div(r2))


def _sql(core, consulta, *args):
    cx = sqlite3.connect(core.engineering.repo.db.path)
    try:
        return cx.execute(consulta, args).fetchall()
    finally:
        cx.close()


def _ops(res, rid=None):
    return {e.resource_id: e.operation for e in res["events"]
            if rid is None or e.resource_id == rid}


# ---------------------------------------------------------------------------------------
# Dominio puro: la tabla de verdad, enumerada entera
# ---------------------------------------------------------------------------------------

DEV_A, DEV_B = "a" * 32, "b" * 32


def _rec(rid, tag, ms, dev):
    return S.make_record(rid, S.PROJECT_KIND, {"v": tag}, ms, dev, dev)


def _verdad(local, remoto, base):
    """La tabla escrita aparte (no se llama a `sync_projects` para derivarla)."""
    if local == remoto:
        return "unchanged"
    if base == local:
        return "remote-wins"
    if base == remoto:
        return "local-wins"
    return "conflict-kept-both"


@pytest.mark.parametrize("local", ["a", "b", "c"])
@pytest.mark.parametrize("remoto", ["a", "b", "c"])
@pytest.mark.parametrize("base", ["a", "b", "c", None])
def test_tabla_de_verdad_enumerada(local, remoto, base):
    rid = "circuitproj:" + "0" * 32
    a, b = _rec(rid, local, 100, DEV_A), _rec(rid, remoto, 100, DEV_A)
    bases = {rid: S.identidad(_rec(rid, base, 100, DEV_A))} if base else {}
    out, log = S.sync_projects({rid: a}, {rid: b}, bases, DEV_A, 200)
    esperado = _verdad(local, remoto, base)
    assert log[0].operation == esperado
    assert log[0].conflict == (esperado == "conflict-kept-both")
    if esperado == "conflict-kept-both":
        assert out[rid].digest == a.digest and log[0].winner == "none"   # nunca descarta
    elif esperado == "remote-wins":
        assert out[rid].digest == b.digest
    elif esperado == "local-wins":
        assert out[rid].digest == a.digest


def test_solo_en_un_lado_y_mismo_digest():
    rid = "circuitproj:" + "1" * 32
    a = _rec(rid, "x", 100, DEV_A)
    out, log = S.sync_projects({rid: a}, {}, {}, DEV_A, 5)
    assert log[0].operation == "local-keep" and out[rid] is a
    out, log = S.sync_projects({}, {rid: a}, {}, DEV_A, 5)
    assert log[0].operation == "remote-apply"
    b = _rec(rid, "x", 300, DEV_B)
    out, log = S.sync_projects({rid: a}, {rid: b}, {}, DEV_A, 5)
    assert log[0].operation == "same" and out[rid] is b and not log[0].conflict


def test_sync_projects_rechaza_lo_que_no_es_proyecto_y_entradas_malas():
    rid = "pref:f42.theme"
    p = S.make_record(rid, "preference", {"value": "x"}, 1, DEV_A, DEV_A)
    with pytest.raises(Exception):
        S.sync_projects({rid: p}, {}, {}, DEV_A, 5)
    with pytest.raises(Exception):
        S.sync_projects({}, {}, [], DEV_A, 5)
    with pytest.raises(Exception):
        S.sync_projects({}, {}, {}, "no-id", 5)
    with pytest.raises(Exception):
        S.sync_projects({}, {}, {}, DEV_A, -1)


def test_sync_projects_es_idempotente_y_determinista():
    rid = "circuitproj:" + "2" * 32
    a, b = _rec(rid, "a", 1, DEV_A), _rec(rid, "b", 2, DEV_B)
    o1, l1 = S.sync_projects({rid: a}, {rid: b}, {}, DEV_A, 9)
    o2, l2 = S.sync_projects(o1, {rid: b}, {}, DEV_A, 9)
    o3, l3 = S.sync_projects({rid: a}, {rid: b}, {}, DEV_A, 9)
    assert o1[rid].digest == o2[rid].digest == o3[rid].digest
    assert [e.event_id for e in l1] == [e.event_id for e in l3]


# ---------------------------------------------------------------------------------------
# Servicio: dos bases reales
# ---------------------------------------------------------------------------------------

def test_un_proyecto_nuevo_llega_al_otro_equipo_byte_a_byte(par):
    a, b = par
    _proyecto(a)
    res = _sincroniza(b, a, MS)
    assert _ops(res)[project_rid("P")] == "remote-apply"
    assert b.engineering.exportar_proyecto("P") == a.engineering.exportar_proyecto("P")
    assert _sql(b, "SELECT lab FROM engineering_projects WHERE name='P'") == [("circuits",)]
    assert res["rechazados"] == []


def test_el_remoto_gana_solo_si_el_local_no_cambio_desde_la_base(par):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)                       # B recibe P (base = P1)
    a.engineering.save_circuit("P", _div("3 kohm"))
    res = _sincroniza(b, a, MS + 10)
    assert _ops(res)[project_rid("P")] == "remote-wins" and not res["events"][0].conflict
    assert b.engineering.exportar_proyecto("P") == a.engineering.exportar_proyecto("P")
    assert b.engineering.repo.circuits_of("P") == ["div"]
    assert [p for p in b.engineering.repo.projects_of_lab("circuits")] == ["P"]   # sin copias


def test_reemplazar_un_proyecto_reemplaza_tambien_versiones_resultados_y_adjuntos(par):
    """Oráculo: SQL directo sobre las tablas hijas; el proyecto de B tiene que quedar igual al de A
    (no «lo viejo más lo nuevo»)."""
    a, b = par
    _proyecto(a)
    a.engineering.snapshot_circuit("P", "div", "v1")
    a.engineering.adjunta("P", "informe", "r", "t", "viejo")
    _sincroniza(b, a, MS)
    assert len(_sql(b, "SELECT 1 FROM circuit_versions WHERE project='P'")) == 1
    a.engineering.save_circuit("P", _div("3 kohm"))
    a.engineering.snapshot_circuit("P", "div", "v2")
    a.engineering.adjunta("P", "informe", "r", "t", "nuevo")
    a.engineering.adjunta("P", "informe", "s", "t", "otro")
    from academic_core.domain.circuits.circuits.simulacion import Analisis
    a.engineering.guarda_resultado("P", "div", Analisis("OP"))
    res = _sincroniza(b, a, MS + 10)
    assert _ops(res)[project_rid("P")] == "remote-wins"
    for tabla, cols in (("circuit_versions", "name, version, label, netlist"),
                        ("circuit_project_items", "kind, ref, contenido"),
                        ("circuit_results", "digest, circuit")):
        assert sorted(_sql(b, f"SELECT {cols} FROM {tabla} WHERE project='P'")) == \
            sorted(_sql(a, f"SELECT {cols} FROM {tabla} WHERE project='P'")), tabla
    assert len(_sql(b, "SELECT 1 FROM circuit_versions WHERE project='P'")) == 2


def test_reemplazar_un_proyecto_que_no_existe_se_rehusa_sin_dejar_filas_huerfanas(par):
    from academic_core.domain.circuits.circuits import proyecto_bundle as PB
    from academic_core.infrastructure.repositories import IntegrityError
    a, _ = par
    _proyecto(a)
    doc = PB.lee(a.engineering.exportar_proyecto("P"))
    with pytest.raises(IntegrityError, match="unknown project"):
        a.engineering.repo.write_project_bundle(
            "nada", doc["project"], doc["circuits"], doc["block_library"],
            doc["component_library"], doc["calculations"], doc["results"], doc["items"],
            reemplazar=True)
    for tabla in ("engineering_projects", "circuits", "circuit_versions", "circuit_project_items"):
        assert _sql(a, f"SELECT 1 FROM {tabla} WHERE {'name' if tabla == 'engineering_projects' else 'project'}='nada'") == []
    with pytest.raises(IntegrityError, match="project exists"):          # y crear uno que existe
        a.engineering.repo.write_project_bundle(
            "P", doc["project"], doc["circuits"], doc["block_library"],
            doc["component_library"], doc["calculations"], doc["results"], doc["items"])


def test_tras_aplicar_el_remoto_la_base_avanza_y_otro_cambio_remoto_no_es_conflicto(par):
    """Si la base no avanzara tras `remote-wins`, el segundo cambio de A sería un falso conflicto."""
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    for i, v in enumerate(("3 kohm", "4 kohm", "5 kohm"), start=1):
        a.engineering.save_circuit("P", _div(v))
        res = _sincroniza(b, a, MS + 10 * i)
        assert _ops(res)[project_rid("P")] == "remote-wins"
        assert not any(e.conflict for e in res["events"])
        assert b.engineering.exportar_proyecto("P") == a.engineering.exportar_proyecto("P")
    assert b.sync.conflictos_de_proyectos() == []


def test_tras_conservar_el_local_la_base_avanza_y_el_remoto_que_alcanza_no_es_conflicto(par):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    b.engineering.save_circuit("P", _div("9 kohm"))
    assert _ops(_sincroniza(b, a, MS + 10))[project_rid("P")] == "local-wins"
    # A recibe la versión de B (mismo digest que el local de B) y luego B cambia otra vez
    _sincroniza(a, b, MS + 20)
    b.engineering.save_circuit("P", _div("8 kohm"))
    res = _sincroniza(b, a, MS + 30)
    assert _ops(res)[project_rid("P")] == "local-wins" and not res["events"][0].conflict


def test_el_local_gana_si_el_remoto_sigue_en_la_base_y_no_se_revierte(par):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    b.engineering.save_circuit("P", _div("9 kohm"))
    antes = b.engineering.exportar_proyecto("P")
    res = _sincroniza(b, a, MS + 10)            # A sigue en P1 (la base): snapshot viejo
    assert _ops(res)[project_rid("P")] == "local-wins"
    assert b.engineering.exportar_proyecto("P") == antes
    res = _sincroniza(b, a, MS + 20)            # y otra vez: idempotente
    assert _ops(res)[project_rid("P")] == "local-wins"
    assert b.engineering.exportar_proyecto("P") == antes


def test_los_dos_cambian_es_conflicto_se_conservan_las_dos_versiones(par):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    a.engineering.save_circuit("P", _div("3 kohm"))
    b.engineering.save_circuit("P", _div("9 kohm"))
    local_antes = b.engineering.exportar_proyecto("P")
    res = _sincroniza(b, a, MS + 10)
    rid = project_rid("P")
    assert _ops(res)[rid] == "conflict-kept-both"
    assert any(e.conflict and e.winner == "none" for e in res["events"])
    assert b.engineering.exportar_proyecto("P") == local_antes           # el local, intacto
    (c,) = b.sync.conflictos_de_proyectos()
    assert c["nombre"] == "P" and c["copia"].startswith("P (conflicto ")
    # la copia lleva la versión de A, byte a byte salvo el nombre del proyecto
    copia = json.loads(b.engineering.exportar_proyecto(c["copia"]))
    orig = json.loads(a.engineering.exportar_proyecto("P"))
    assert copia["circuits"] == orig["circuits"]
    assert b.sync.store.get_status(rid)["status"] == "conflict"     # marcado, no «synced»


def test_el_conflicto_es_idempotente_no_crea_mas_copias_y_la_copia_no_viaja(par):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    a.engineering.save_circuit("P", _div("3 kohm"))
    b.engineering.save_circuit("P", _div("9 kohm"))
    r1 = _sincroniza(b, a, MS + 10)
    r2 = _sincroniza(b, a, MS + 20)
    assert r1["rechazados"] == [] and r2["rechazados"] == []           # la copia no se repite
    assert len(b.engineering.repo.projects_of_lab("circuits")) == 2     # P y su copia
    assert len(b.sync.conflictos_de_proyectos()) == 1
    exportados = [r for r in b.sync.export_local(MS + 30) if r.startswith("circuitproj:")]
    assert exportados == [project_rid("P")]                            # la copia no viaja


def test_sin_base_conocida_dos_versiones_distintas_son_conflicto(par):
    a, b = par
    _proyecto(a, "P", "2 kohm")
    _proyecto(b, "P", "7 kohm")                 # mismo nombre, nunca sincronizados
    antes = b.engineering.exportar_proyecto("P")
    res = _sincroniza(b, a, MS)
    assert _ops(res)[project_rid("P")] == "conflict-kept-both"
    assert "R2 out 0 7kohm" in _sql(b, "SELECT netlist FROM circuits WHERE project='P'")[0][0]
    assert b.engineering.exportar_proyecto("P") == antes


@pytest.mark.parametrize("eleccion", ["local", "remoto"])
def test_resolver_el_conflicto_y_converger(par, eleccion):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    a.engineering.save_circuit("P", _div("3 kohm"))
    b.engineering.save_circuit("P", _div("9 kohm"))
    _sincroniza(b, a, MS + 10)
    (c,) = b.sync.conflictos_de_proyectos()
    texto_a = a.engineering.exportar_proyecto("P")
    texto_b = b.engineering.exportar_proyecto("P")
    b.sync.resuelve_conflicto_proyecto("P", eleccion, now_ms=MS + 20)
    assert b.sync.conflictos_de_proyectos() == []
    esperado = texto_b if eleccion == "local" else texto_a
    leido = b.engineering.exportar_proyecto("P")
    if eleccion == "local":
        assert leido == esperado
    else:
        assert json.loads(leido)["circuits"] == json.loads(esperado)["circuits"]
    assert b.engineering.repo.get_project(c["copia"]) is not None       # la copia no se borra
    # tras resolver, B sube su versión y A converge sin conflicto
    res_b = _sincroniza(b, a, MS + 30)
    assert not any(e.conflict for e in res_b["events"] if e.resource_id == project_rid("P"))
    res_a = _sincroniza(a, b, MS + 40)
    ev_a = [e for e in res_a["events"] if e.resource_id == project_rid("P")][0]
    if eleccion == "remoto":
        assert not ev_a.conflict            # B tomó la versión de A: mismo digest
    else:
        # A nunca había visto una versión común con B (no sincronizó entre medias): sin base
        # conocida A **no adivina** y también ve conflicto. Es conservador (un falso
        # conflicto), nunca una pérdida; A lo resuelve a favor del remoto y converge.
        assert ev_a.operation == "conflict-kept-both"
        a.sync.resuelve_conflicto_proyecto("P", "remoto", now_ms=MS + 50)
    assert json.loads(a.engineering.exportar_proyecto("P"))["circuits"] == \
        json.loads(b.engineering.exportar_proyecto("P"))["circuits"]


def test_una_eleccion_desconocida_no_resuelve_ni_toca_nada(par):
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    a.engineering.save_circuit("P", _div("3 kohm"))
    b.engineering.save_circuit("P", _div("9 kohm"))
    _sincroniza(b, a, MS + 10)
    antes = b.engineering.exportar_proyecto("P")
    base_antes = b.sync.store.get_meta("circuit_base:" + project_rid("P"))
    assert base_antes
    for mala in ("ambos", "", "LOCAL", None):
        with pytest.raises(SyncError, match="elección"):
            b.sync.resuelve_conflicto_proyecto("P", mala)
    assert len(b.sync.conflictos_de_proyectos()) == 1
    assert b.engineering.exportar_proyecto("P") == antes
    assert b.sync.store.get_meta("circuit_base:" + project_rid("P")) == base_antes   # no se movió


def test_resolver_rechaza_lo_que_no_es_un_conflicto(par):
    a, b = par
    _proyecto(a)
    with pytest.raises(SyncError):
        a.sync.resuelve_conflicto_proyecto("P", "local")
    with pytest.raises(SyncError):
        a.sync.resuelve_conflicto_proyecto("P", "ambos")


# ---------------------------------------------------------------------------------------
# Contraejemplos: lo remoto es malo y el local queda intacto
# ---------------------------------------------------------------------------------------

def _snap_con_payload(a, rid, payload, ms=MS):
    s = _snap(a, ms)
    for r in s["records"]:
        if r["resource_id"] == rid:
            r["payload"] = payload
            r["digest"] = S.canonical_digest(S.PROJECT_KIND, rid, payload, False)
    return s


@pytest.mark.parametrize("como", ["truncado", "contenido cambiado con la huella vieja"])
def test_un_proyecto_remoto_alterado_se_rechaza_y_el_local_queda_intacto(par, como):
    a, b = par
    _proyecto(a)
    _proyecto(b, "P", "7 kohm")
    rid = project_rid("P")
    texto = a.engineering.exportar_proyecto("P")
    roto = texto[:-30] if como == "truncado" else texto.replace("R2 out 0 2kohm",
                                                                 "R2 out 0 9kohm")
    assert roto != texto
    snap = _snap_con_payload(a, rid, _empaqueta_proyecto("P", roto))
    local = b.engineering.exportar_proyecto("P")
    res = b.sync.synchronize(snap, now_ms=MS + 5)
    assert [r for r, _ in res["rechazados"]] == [rid]
    assert b.engineering.exportar_proyecto("P") == local
    assert b.engineering.repo.projects_of_lab("circuits") == ["P"]       # y sin copia


def test_recurso_que_no_casa_con_su_nombre_se_rechaza(par):
    a, b = par
    _proyecto(a)
    rid = project_rid("P")
    texto = a.engineering.exportar_proyecto("P")
    snap = _snap_con_payload(a, rid, _empaqueta_proyecto("Otro", texto))
    res = b.sync.synchronize(snap, now_ms=MS)
    assert res["rechazados"] and res["rechazados"][0][0] == rid
    assert b.engineering.repo.get_project("P") is None
    assert b.engineering.repo.get_project("Otro") is None


@pytest.mark.parametrize("payload", [
    {"name": "P"}, {"name": "P", "bundle_z": 5}, {"name": 3, "bundle_z": "x"},
    {"name": "P", "bundle_z": "no es base64!!"},
    {"name": "P", "bundle_z": base64.b64encode(b"no es zlib").decode()},
    {"name": "P", "bundle_z": base64.b64encode(zlib.compress(b"\xff\xfe")).decode()},
    {"name": "P", "bundle_z": base64.b64encode(zlib.compress(b"{}")).decode()},
    {"name": "P", "bundle_z": "", "extra": 1},
])
def test_payloads_de_proyecto_malos(par, payload):
    a, b = par
    rid = project_rid("P")
    s = {"device_id": a.sync.device_id, "exported_at_ms": MS, "protocol": S.PROTOCOL_VERSION,
         "records": [{"deleted": False, "digest": S.canonical_digest(S.PROJECT_KIND, rid,
                                                                      payload, False),
                      "kind": S.PROJECT_KIND, "origin_device": a.sync.device_id,
                      "payload": payload, "resource_id": rid, "updated_ms": MS,
                      "version_device": a.sync.device_id, "version_ms": MS}]}
    res = b.sync.synchronize(s, now_ms=MS + 1)
    assert [r for r, _ in res["rechazados"]] == [rid]
    assert b.engineering.repo.get_project("P") is None


def _valido_con_nombre(a, nombre_proyecto, rid, nombre_payload):
    """Snapshot con el recurso `rid` y un proyecto **válido** que se llama `nombre_proyecto`."""
    texto = a.engineering.exportar_proyecto(nombre_proyecto)
    snap = _snap(a, MS)
    (rec,) = [r for r in snap["records"] if r["resource_id"] == project_rid(nombre_proyecto)]
    payload = _empaqueta_proyecto(nombre_payload, texto)
    rec.update({"resource_id": rid, "payload": payload,
                "digest": S.canonical_digest(S.PROJECT_KIND, rid, payload, False)})
    snap["records"] = [rec]
    return snap


def test_un_recurso_con_el_nombre_cambiado_no_crea_copias_de_conflicto_con_otro_nombre(par):
    a, b = par
    _proyecto(a, "Otro")
    _proyecto(b, "P", "7 kohm")
    rid = project_rid("P")
    snap = _valido_con_nombre(a, "Otro", rid, "Otro")        # el recurso de P lleva el proyecto Otro
    res = b.sync.synchronize(snap, now_ms=MS)
    assert [r for r, _ in res["rechazados"]] == [rid]
    assert b.engineering.repo.projects_of_lab("circuits") == ["P"]


def test_un_proyecto_con_otro_nombre_dentro_no_se_aplica_con_el_nombre_del_recurso(par):
    a, b = par
    _proyecto(a, "Otro")
    rid = project_rid("P")
    snap = _valido_con_nombre(a, "Otro", rid, "P")     # payload dice P, el fichero es de Otro
    res = b.sync.synchronize(snap, now_ms=MS)
    assert [r for r, _ in res["rechazados"]] == [rid]
    assert b.engineering.repo.projects_of_lab("circuits") == []
    _proyecto(b, "P", "7 kohm")
    antes = b.engineering.exportar_proyecto("P")
    _snap(b, MS)                                        # persiste la versión de B (estable)
    b.sync.store.set_meta("circuit_base:" + rid, S.identidad(b.sync.export_local(MS + 4)[rid]))
    res = b.sync.synchronize(snap, now_ms=MS + 5)       # ahora sería un reemplazo
    assert [r for r, _ in res["rechazados"]] == [rid]
    assert b.engineering.exportar_proyecto("P") == antes


def test_el_payload_con_claves_de_mas_o_base64_no_canonico_se_rechaza(par):
    a, b = par
    _proyecto(a)
    rid = project_rid("P")
    bueno = _empaqueta_proyecto("P", a.engineering.exportar_proyecto("P"))
    for malo in ({**bueno, "extra": 1},
                 {**bueno, "bundle_z": bueno["bundle_z"][:10] + "\n" + bueno["bundle_z"][10:]},
                 {**bueno, "bundle_z": " " + bueno["bundle_z"]}):
        res = b.sync.synchronize(_snap_con_payload(a, rid, malo), now_ms=MS)
        assert [r for r, _ in res["rechazados"]] == [rid], list(malo)
        assert b.engineering.repo.get_project("P") is None
    res = b.sync.synchronize(_snap_con_payload(a, rid, bueno), now_ms=MS + 1)   # el bueno sí
    assert res["rechazados"] == [] and b.engineering.repo.get_project("P") is not None


def test_un_remoto_rechazado_no_se_guarda_como_estado_local(par):
    a, b = par
    _proyecto(a)
    rid = project_rid("P")
    roto = _empaqueta_proyecto("P", a.engineering.exportar_proyecto("P")[:-30])
    snap = _snap_con_payload(a, rid, roto)
    res = b.sync.synchronize(snap, now_ms=MS)
    assert [r for r, _ in res["rechazados"]] == [rid]
    assert b.sync.store.get_state(rid) is None           # nada de lo remoto malo queda como local
    assert b.sync.store.get_meta("circuit_base:" + rid) is None


def test_bomba_de_descompresion_se_rechaza_sin_agotar_memoria():
    bomba = zlib.compress(b"0" * (40 * 1024 * 1024), 9)
    assert len(bomba) < 100_000
    rid = project_rid("P")
    with pytest.raises(ValueError):
        _desempaqueta_proyecto({"name": "P", "bundle_z": base64.b64encode(bomba).decode()}, rid)


def test_un_proyecto_demasiado_grande_se_omite_con_motivo_y_no_en_silencio(par):
    a, b = par
    _proyecto(a)
    ruido = os.urandom(300_000).hex()                  # incompresible: > 256 KiB empaquetado
    a.engineering.adjunta("P", "informe", "grande", "informe grande", ruido)
    estado = a.sync.export_local(MS)
    assert project_rid("P") not in estado
    assert a.sync.omitidos and a.sync.omitidos[0][0] == "P"
    assert a.sync.store.get_status(project_rid("P"))["status"] == "error"
    res = _sincroniza(b, a, MS)
    assert b.engineering.repo.get_project("P") is None
    assert res["omitidos"] == []                   # los de B; los de A se vieron arriba


def test_un_proyecto_que_no_se_puede_exportar_se_omite_con_motivo_y_estado_error(par, monkeypatch):
    from academic_core.domain.circuits.circuits import formato as F
    a, _ = par
    _proyecto(a)
    _proyecto(a, "Q")
    monkeypatch.setattr(F, "MAX_CIRCUIT_FILE_BYTES", 500)
    listos, omitidos = a.engineering.sync_proyectos()
    assert listos == [] and sorted(n for n, _ in omitidos) == ["P", "Q"]
    assert all("supera" in motivo for _, motivo in omitidos)
    estado = a.sync.export_local(MS)
    assert not [r for r in estado if r.startswith("circuitproj:")]
    assert a.sync.store.get_status(project_rid("P")) == {
        **a.sync.store.get_status(project_rid("P")), "status": "error"}
    assert [n for n, _ in a.sync.omitidos] == ["P", "Q"]


def test_sin_servicio_de_circuitos_el_proyecto_remoto_no_se_aplica(par, tmp_path):
    a, _ = par
    _proyecto(a)
    solo = _core(tmp_path, "c")
    svc = SyncService(solo.personal, solo.sync.history, solo.sync_store, solo.device_id)
    res = svc.synchronize(_snap(a, MS), now_ms=MS + 1)
    assert [r for r, _ in res["rechazados"]] == [project_rid("P")]
    assert solo.engineering.repo.get_project("P") is None


def test_un_proyecto_remoto_valido_que_falla_a_medias_no_deja_nada(par, monkeypatch):
    a, b = par
    _proyecto(a)
    _proyecto(b, "P", "7 kohm")
    _sincroniza(b, a, MS)                                              # sin base: conflicto
    texto_b = b.engineering.exportar_proyecto("P")
    a.engineering.save_circuit("P", _div("3 kohm"))
    # base falsa: B cree que su versión es la base -> el remoto gana y se aplica
    rid = project_rid("P")
    d_b = S.identidad(b.sync.export_local(MS + 2)[rid])
    b.sync.store.set_meta("circuit_base:" + rid, d_b)

    def revienta(*args, **kw):
        raise sqlite3.OperationalError("disco lleno")
    monkeypatch.setattr(b.engineering.repo, "write_project_bundle", revienta)
    res = _sincroniza(b, a, MS + 10)
    assert res["rechazados"] and res["rechazados"][0][0] == rid
    assert b.engineering.exportar_proyecto("P") == texto_b


def test_el_borrado_por_el_camino_normal_del_usuario_se_propaga(par):
    """(Antes de la 3.ª pasada era «los borrados no se propagan».) Los borrados con tombstone,
    papelera y «editar gana a borrar» se prueban a fondo en `…ci15_sync_borrados.py`."""
    a, b = par
    _proyecto(a)
    _sincroniza(b, a, MS)
    _snap(a, MS + 1)                                  # A ya tiene estado guardado de P
    a.engineering.delete_circuit("P", "div")
    a.engineering.repo.delete_project("P")
    assert a.engineering.repo.get_project("P") is None
    _sincroniza(b, a, MS + 10)
    assert b.engineering.repo.get_project("P") is None
    assert b.sync.papelera() == [{"nombre": "P"}]


def test_los_adjuntos_viajan_con_el_proyecto(par):
    a, b = par
    _proyecto(a)
    a.engineering.adjunta("P", "informe", "r1", "Informe 1", "# Informe\nR1 = 1 kΩ\n")
    _sincroniza(b, a, MS)
    assert b.engineering.adjuntos("P")[0]["contenido"] == "# Informe\nR1 = 1 kΩ\n"
    assert b.engineering.verifica_adjuntos("P") == {("informe", "r1"): "OK"}


def _r2(core):
    """El valor de R2 leído con SQL directo, no con el servicio."""
    fila = _sql(core, "SELECT netlist FROM circuits WHERE project='P'")[0][0]
    return re.search(r"^R2 out 0 (\S+)$", fila, re.M).group(1)


def _r2_de_copia(core, copia):
    fila = _sql(core, "SELECT netlist FROM circuits WHERE project=?", copia)[0][0]
    return re.search(r"^R2 out 0 (\S+)$", fila, re.M).group(1)


@pytest.mark.parametrize("semilla", [15, 16, 17, 18, 19])
def test_simulacion_con_modelo_independiente(par, semilla):
    """60 pasos sembrados: dos equipos editan y se sincronizan en orden aleatorio.

    Oráculo: un **modelo aparte** que trabaja con el valor de R2 (no con digests) y su propia
    base; después de cada sincronización el valor real (leído con SQL) y las copias de
    conflicto tienen que ser exactamente los del modelo. Invariante extra: una sincronización
    solo puede dejar de tener un valor si el local **era la base** (es decir, el remoto ya lo
    había superado).
    """
    a, b = par
    rng = random.Random(semilla)
    _proyecto(a, "P", "1 kohm")
    equipos = {"a": a, "b": b}
    val = {"a": "1kohm", "b": None}           # valores de R2
    base = {"a": None, "b": None}
    copias = {"a": set(), "b": set()}
    _sincroniza(b, a, MS)
    val["b"], base["b"] = "1kohm", "1kohm"
    ms, n = MS + 10, 1
    for _ in range(60):
        ms += 10
        k = rng.choice("ab")
        o = "b" if k == "a" else "a"
        if rng.random() < 0.5:
            n += 1
            nuevo = f"{n}kohm"
            equipos[k].engineering.save_circuit("P", _div(f"{n} kohm"))
            val[k] = nuevo
        else:
            antes = (val[k], set(copias[k]))
            L, R, base_antes = val[k], val[o], base[k]
            _sincroniza(equipos[k], equipos[o], ms)
            if L == R:
                base[k] = L
            elif base[k] == L:
                val[k], base[k] = R, R
            elif base[k] == R:
                base[k] = R
            else:
                copias[k].add(R)
            # una versión solo desaparece si era la base (el remoto ya la había superado)
            perdidos = ({antes[0]} | antes[1]) - ({val[k]} | copias[k])
            if perdidos:
                assert perdidos == {L} and L != R and val[k] == R
                assert antes[0] == L and base_antes == L
        for c in "ab":
            assert _r2(equipos[c]) == val[c], (c, val)
            reales = {_r2_de_copia(equipos[c], cp)
                      for x in equipos[c].sync.conflictos_de_proyectos() for cp in x["copias"]}
            assert reales == copias[c], (c, reales, copias[c])


# ---------------------------------------------------------------------------------------
# Por la nube (CloudSyncService + MemoryCloudTransport): estado por recurso
# ---------------------------------------------------------------------------------------
def _nube(core, cloud):
    from academic_core.application.cloud_sync import CloudSyncService
    return CloudSyncService(core.sync, core.sync_store, cloud, core.device_id)


def test_por_la_nube_un_proyecto_llega_y_un_conflicto_marca_solo_a_su_recurso(par):
    from academic_core.infrastructure.cloud_transport import MemoryCloudTransport
    a, b = par
    nube = MemoryCloudTransport()
    sa, sb = _nube(a, nube), _nube(b, nube)
    a.personal.set_setting("f42.theme", "oscuro")
    _proyecto(a)
    assert sa.sync_now(now_ms=1000)["outcome"] == "synced"          # A publica
    assert sb.sync_now(now_ms=2000)["outcome"] == "synced"          # B recibe P
    assert b.engineering.exportar_proyecto("P") == a.engineering.exportar_proyecto("P")
    assert sa.sync_now(now_ms=3000)["outcome"] == "synced"          # A ve P igual: ya hay base
    # los dos cambian el proyecto; las preferencias no
    a.engineering.save_circuit("P", _div("3 kohm"))
    b.engineering.save_circuit("P", _div("9 kohm"))
    antes_b = b.engineering.exportar_proyecto("P")
    assert sa.sync_now(now_ms=4000)["outcome"] == "synced"          # A publica su versión
    res = sb.sync_now(now_ms=5000)                                  # B ve el conflicto
    assert res["outcome"] == "conflict"
    rid = project_rid("P")
    assert b.sync_store.get_status(rid) == {**b.sync_store.get_status(rid), "status": "conflict",
                                             "detail": "kept-both"}
    assert b.sync_store.get_status("pref:f42.theme")["status"] == "synced"   # el resto, no
    assert b.engineering.exportar_proyecto("P") == antes_b                  # no se pisó
    # lo que B publicó no descarta la versión de A: A sigue viéndola como conflicto, no la pierde
    res_a = sa.sync_now(now_ms=6000)
    assert any(e.operation == "conflict-kept-both" for e in res_a["events"])
    assert "R2 out 0 3kohm" in _sql(a, "SELECT netlist FROM circuits WHERE project='P'")[0][0]


def test_por_la_nube_un_proyecto_demasiado_grande_queda_en_error_y_lo_demas_sincroniza(par):
    from academic_core.infrastructure.cloud_transport import MemoryCloudTransport
    a, b = par
    nube = MemoryCloudTransport()
    a.personal.set_setting("f42.theme", "oscuro")
    _proyecto(a)
    a.engineering.adjunta("P", "informe", "g", "grande", os.urandom(300_000).hex())
    assert _nube(a, nube).sync_now(now_ms=1000)["outcome"] == "synced"
    assert a.sync_store.get_status(project_rid("P"))["status"] == "error"
    assert _nube(b, nube).sync_now(now_ms=2000)["outcome"] == "synced"
    assert b.personal.setting("f42.theme") == "oscuro"
    assert b.engineering.repo.get_project("P") is None
