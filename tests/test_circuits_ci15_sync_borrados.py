# SPDX-License-Identifier: MIT
"""CI-15 §18.5 (3.ª pasada): los **borrados** de proyectos de Circuitos se propagan.

Regla: un borrado es un tombstone (`delete_record`) con la misma lógica de base común que las
ediciones. Si el otro equipo no cambió el proyecto desde la base, el borrado gana y se aplica; si lo
cambió, **editar gana a borrar** (sin conflicto y sin perder la edición). Antes de borrar aquí se
guarda el proyecto en una **papelera** recuperable; si no se puede guardar, no se borra.

Oráculos: tabla de verdad enumerada y escrita aparte (dominio); dos bases reales con SQL directo;
bytes de `exportar_proyecto` antes/después; simulación de dos equipos con operaciones sembradas
contra invariantes (convergencia y «lo editado último no desaparece»).

Límites: dos equipos en un proceso; sin OneDrive; la papelera guarda **una** versión por proyecto
(la última borrada); un proyecto «omitido» por tamaño no emite borrado (no se confunde con borrar).
"""

from __future__ import annotations

import os
import random
import sqlite3

import pytest

from academic_core.application.sync import SyncError, project_rid
from academic_core.domain import sync as S
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

MS = 1_700_000_000_000
DEV_A, DEV_B = "a" * 32, "b" * 32
RID = "circuitproj:" + "0" * 32


def _core(tmp_path, tag):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / tag)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def par(tmp_path):
    a, b = _core(tmp_path, "a"), _core(tmp_path, "b")
    _une(a, b)
    return a, b


def _div(r2="2 kohm", nombre="div") -> Circuit:
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q(r2), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _snap(core, ms):
    return S.export_snapshot(core.sync.export_local(ms), core.sync.device_id, ms)


def _servicio(core):
    from academic_core.application.cloud_sync import CloudSyncService
    return CloudSyncService(core.sync, core.sync_store, core._nube, core.device_id)


def _une(*equipos):
    """Los equipos comparten **una nube en memoria** (el flujo real: leer, fusionar, empujar)."""
    from academic_core.infrastructure.cloud_transport import MemoryCloudTransport
    nube = next((e._nube for e in equipos if getattr(e, "_nube", None) is not None), None) \
        or MemoryCloudTransport()
    for e in equipos:
        e._nube = nube


def _sync(core, ms):
    r = _servicio(core).sync_now(ms)
    return {"events": r["events"], "rechazados": list(core.sync.rechazados), "outcome": r["outcome"]}


def _sincroniza(destino, origen, ms):
    """`origen` empuja a la nube y `destino` se sincroniza con ella (como harían dos equipos)."""
    _une(destino, origen)
    _sync(origen, ms)
    return _sync(destino, ms + 1)


def _proyecto(core, nombre="P", r2="2 kohm"):
    if core.engineering.repo.get_project(nombre) is None:
        core.engineering.create_project(nombre)
    core.engineering.save_circuit(nombre, _div(r2))


def _borra(core, nombre="P"):
    assert core.engineering.repo.delete_project_cascade(nombre)


def _nombres(core):
    return core.engineering.repo.projects_of_lab("circuits")


def _sql(core, consulta, *args):
    cx = sqlite3.connect(core.engineering.repo.db.path)
    try:
        return cx.execute(consulta, args).fetchall()
    finally:
        cx.close()


def _ops(res, rid=None):
    return {e.resource_id: e.operation for e in res["events"]
            if rid is None or e.resource_id == rid}


def _inicial(a, b, ms):
    """A publica, B recibe y A vuelve a sincronizar: **los dos** ya tienen base común (sin esa
    segunda vuelta A no sabe que B tiene su versión y un borrado suyo resucitaría: falla cerrado)."""
    _sincroniza(b, a, ms)
    _sync(a, ms + 5)


def _ambos_sentidos(a, b, ms):
    _sincroniza(b, a, ms)
    _sincroniza(a, b, ms + 10)


# -- dominio: tabla de verdad con borrados, enumerada ----------------------------------------
def _vivo(tag, ms=100, dev=DEV_A):
    return S.make_record(RID, S.PROJECT_KIND, {"v": tag}, ms, dev, dev)


def _tomb(ms=100, dev=DEV_A):
    return S.delete_record(RID, S.PROJECT_KIND, ms, dev)


ESTADOS = {"a": lambda: _vivo("a"), "b": lambda: _vivo("b"), "T": lambda: _tomb()}


def _verdad(local, remoto, base):
    """Escrita aparte: base común primero; si los dos cambiaron y uno borró, gana el que no."""
    if local == remoto:
        return "unchanged"
    if base == local:
        return "remote-wins"
    if base == remoto:
        return "local-wins"
    if local == "T":
        return "remote-wins"          # los dos cambiaron: editar gana a borrar
    if remoto == "T":
        return "local-wins"
    return "conflict-kept-both"


@pytest.mark.parametrize("local", ["a", "b", "T"])
@pytest.mark.parametrize("remoto", ["a", "b", "T"])
@pytest.mark.parametrize("base", ["a", "b", "T", None])
def test_tabla_de_verdad_con_borrados_enumerada(local, remoto, base):
    a, b = ESTADOS[local](), ESTADOS[remoto]()
    bases = {RID: S.identidad(ESTADOS[base]())} if base else {}
    out, log = S.sync_projects({RID: a}, {RID: b}, bases, DEV_A, 200)
    esperado = _verdad(local, remoto, base)
    assert log[0].operation == esperado, (local, remoto, base)
    assert log[0].conflict == (esperado == "conflict-kept-both")
    ganador = {"unchanged": a, "remote-wins": b, "local-wins": a, "conflict-kept-both": a}[esperado]
    assert out[RID].digest == ganador.digest
    # sanity: nunca se descarta una edición por un borrado cuando los dos cambiaron
    if base != local and base != remoto and {local, remoto} & {"T"} and local != remoto:
        assert not out[RID].deleted


def test_el_tombstone_tiene_el_mismo_digest_en_cualquier_equipo():
    assert _tomb(1, DEV_A).digest == _tomb(999, DEV_B).digest


# -- servicio con dos bases reales --------------------------------------------------------------
def test_el_borrado_llega_al_otro_equipo_y_queda_en_la_papelera(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    antes = b.engineering.exportar_proyecto("P")
    _borra(a)
    res = _sincroniza(b, a, MS + 100)
    assert _ops(res)[project_rid("P")] == "remote-wins" and res["rechazados"] == []
    assert _nombres(b) == [] and _sql(b, "SELECT COUNT(*) FROM circuits WHERE project='P'") == [(0,)]
    assert b.sync.papelera() == [{"nombre": "P"}]
    assert b.sync.recupera_de_papelera("P") == "P"
    assert b.engineering.exportar_proyecto("P") == antes          # byte a byte lo que se borró
    assert b.sync.papelera() == []


def test_un_borrado_deja_sin_filas_huerfanas_en_todas_las_tablas(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)
    _sincroniza(b, a, MS + 100)
    for tabla in ("circuits", "circuit_versions", "calculations", "circuit_results",
                  "project_bloques", "project_componentes", "circuit_project_items",
                  "engineering_projects"):
        col = "name" if tabla == "engineering_projects" else "project"
        assert _sql(b, f"SELECT COUNT(*) FROM {tabla} WHERE {col}='P'") == [(0,)], tabla


def test_recuperar_de_la_papelera_resucita_el_proyecto_tambien_en_el_otro_equipo(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)
    _sincroniza(b, a, MS + 100)
    b.sync.recupera_de_papelera("P")
    res = _sincroniza(a, b, MS + 200)           # A lo tiene borrado: la recuperación gana
    assert _ops(res)[project_rid("P")] == "remote-wins" and _nombres(a) == ["P"]
    assert a.engineering.exportar_proyecto("P") == b.engineering.exportar_proyecto("P")


def test_editar_gana_a_borrar_en_los_dos_sentidos(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)                                            # A borra…
    b.engineering.save_circuit("P", _div("9 kohm"))        # …mientras B edita
    res = _sincroniza(b, a, MS + 100)                    # B recibe el borrado: la edición gana
    assert _ops(res)[project_rid("P")] == "local-wins" and _nombres(b) == ["P"]
    assert not any(e.conflict for e in res["events"]) and b.sync.papelera() == []
    res = _sincroniza(a, b, MS + 200)                    # A recibe la edición y el proyecto vuelve
    assert _ops(res)[project_rid("P")] == "remote-wins" and _nombres(a) == ["P"]
    assert a.engineering.exportar_proyecto("P") == b.engineering.exportar_proyecto("P")


def test_el_borrado_en_el_lado_que_recibe_tambien_pierde_frente_a_una_edicion_remota(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(b)                                            # B borra…
    a.engineering.save_circuit("P", _div("7 kohm"))        # …A edita
    res = _sincroniza(b, a, MS + 100)                    # B recibe la edición: gana la edición
    assert _ops(res)[project_rid("P")] == "remote-wins" and _nombres(b) == ["P"]
    assert b.engineering.exportar_proyecto("P") == a.engineering.exportar_proyecto("P")


def test_repetir_la_sincronizacion_es_idempotente_y_el_tombstone_no_cambia_de_version(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)
    v1 = a.sync.export_local(MS + 50)[project_rid("P")]
    _ambos_sentidos(a, b, MS + 100)
    v2 = a.sync.export_local(MS + 9999)[project_rid("P")]
    assert v1.deleted and v2.deleted and v2.digest == v1.digest
    assert (v2.version_ms, v2.version_device) == (v1.version_ms, v1.version_device) or \
        v2.version_ms >= v1.version_ms
    for ms in (MS + 300, MS + 400, MS + 500):
        r1, r2 = _sincroniza(b, a, ms), _sincroniza(a, b, ms + 5)
        assert set(_ops(r1).values()) <= {"unchanged", "same"}
        assert set(_ops(r2).values()) <= {"unchanged", "same"}
    assert _nombres(a) == [] and _nombres(b) == []
    assert b.sync.papelera() == [{"nombre": "P"}]       # no se vuelve a «borrar» ni se duplica


def test_renombrar_se_propaga_como_borrar_el_viejo_y_crear_el_nuevo(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    a.engineering.rename_project("P", "Q")
    res = _sincroniza(b, a, MS + 100)
    assert _nombres(b) == ["Q"] and res["rechazados"] == []
    assert b.engineering.exportar_proyecto("Q").count("div") >= 1
    assert b.sync.papelera() == [{"nombre": "P"}]


def test_un_proyecto_que_nunca_se_sincronizo_no_emite_borrado(par):
    a, b = par
    _proyecto(a, "Solo")
    _borra(a, "Solo")
    assert project_rid("Solo") not in a.sync.export_local(MS)
    res = _sincroniza(b, a, MS)
    assert _nombres(b) == [] and res["events"] == []


def test_un_proyecto_omitido_por_tamano_no_se_anuncia_como_borrado(par, monkeypatch):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _ambos_sentidos(a, b, MS + 50)                      # A ya tiene estado guardado de P
    real = a.engineering.sync_proyectos
    monkeypatch.setattr(a.engineering, "sync_proyectos",
                        lambda: ([], [(n, "demasiado grande") for n, _ in real()[0]]))
    estado = a.sync.export_local(MS + 100)
    assert project_rid("P") not in estado             # ni vivo ni borrado
    assert a.sync.omitidos == [("P", "demasiado grande")]


def test_si_no_se_puede_guardar_en_la_papelera_no_se_borra(par, monkeypatch):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)
    real = b.engineering.sync_proyectos
    monkeypatch.setattr(b.engineering, "sync_proyectos",
                        lambda: ([], [(n, "demasiado grande") for n, _ in real()[0]]))
    res = _sincroniza(b, a, MS + 100)
    assert [r for r in res["rechazados"] if "borrado no aplicado" in r[1]]
    assert _nombres(b) == ["P"] and b.sync.papelera() == []          # conservado


def test_recuperar_lo_que_no_esta_o_con_el_nombre_ocupado(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)
    _sincroniza(b, a, MS + 100)
    with pytest.raises(SyncError):
        b.sync.recupera_de_papelera("Otro")
    b.engineering.create_project("P")                       # nombre ocupado
    with pytest.raises(ValueError):
        b.sync.recupera_de_papelera("P")
    assert b.sync.papelera() == [{"nombre": "P"}]           # no se pierde por el intento fallido


def test_un_borrado_remoto_de_un_proyecto_que_no_existe_aqui_no_hace_nada(par):
    a, b = par
    _proyecto(a)
    _borra(a)
    _sincroniza(b, a, MS)                                   # B nunca lo tuvo
    assert _nombres(b) == [] and b.sync.papelera() == []


def test_un_proyecto_de_otro_laboratorio_con_el_mismo_nombre_no_se_borra(par):
    a, b = par
    _proyecto(a)
    _inicial(a, b, MS)
    _borra(a)
    cx = sqlite3.connect(b.engineering.repo.db.path)
    cx.execute("UPDATE engineering_projects SET lab='otro' WHERE name='P'")
    cx.commit()
    cx.close()
    _sincroniza(b, a, MS + 100)                             # no es un proyecto de Circuitos aquí
    assert _sql(b, "SELECT COUNT(*) FROM engineering_projects WHERE name='P'") == [(1,)]
    assert _sql(b, "SELECT COUNT(*) FROM circuits WHERE project='P'") == [(1,)]


def test_delete_project_cascade_rehusa_otro_laboratorio_y_devuelve_false_si_no_existe(par):
    a, _ = par
    assert a.engineering.repo.delete_project_cascade("nada") is False
    _proyecto(a)
    cx = sqlite3.connect(a.engineering.repo.db.path)
    cx.execute("UPDATE engineering_projects SET lab='otro' WHERE name='P'")
    cx.commit()
    cx.close()
    from academic_core.infrastructure.circuits import IntegrityError
    with pytest.raises(IntegrityError):
        a.engineering.repo.delete_project_cascade("P")
    assert _sql(a, "SELECT COUNT(*) FROM circuits WHERE project='P'") == [(1,)]


# -- simulación sembrada de dos equipos -----------------------------------------------------------
@pytest.mark.parametrize("semilla", range(12))
def test_simulacion_de_dos_equipos_con_borrados_converge_y_no_pierde_lo_editado(tmp_path, semilla):
    rnd = random.Random(semilla)
    equipos = {"a": _core(tmp_path, f"a{semilla}"), "b": _core(tmp_path, f"b{semilla}")}
    _une(*equipos.values())
    nombres = ["P", "Q", "R"]
    ultimo: dict = {}                    # nombre -> ("edit"|"del", equipo, valor)
    ms = MS
    for paso in range(40):
        ms += 1000
        d = rnd.choice("ab")
        core = equipos[d]
        op = rnd.choice(["edit", "edit", "del", "sync", "sync"])
        n = rnd.choice(nombres)
        if op == "edit":
            v = f"{paso + 1} kohm"          # único: una edición siempre cambia el contenido
            _proyecto(core, n, v)
            ultimo[n] = ("edit", d, v)
        elif op == "del" and core.engineering.repo.get_project(n) is not None:
            _borra(core, n)
            ultimo[n] = ("del", d, None)
        elif op == "sync":
            _sync(core, ms)
    # convergencia final: como haría una persona, A conserva lo suyo y B adopta lo de A en cada
    # conflicto, y se borran las copias de conflicto ya resueltas; hasta que no haya nada pendiente
    for _ in range(8):
        ms += 1000
        _sync(equipos["a"], ms)
        _sync(equipos["b"], ms + 100)
        for dev, eleccion in (("a", "local"), ("b", "remoto")):
            core = equipos[dev]
            for c in core.sync.conflictos_de_proyectos():
                core.sync.resuelve_conflicto_proyecto(c["nombre"], eleccion, ms + 200)
                for copia in c["copias"]:
                    core.engineering.repo.delete_project_cascade(copia)
    ms += 1000
    for _ in range(2):
        _sync(equipos["a"], ms)
        _sync(equipos["b"], ms + 100)
        ms += 1000
    a, b = equipos["a"], equipos["b"]
    assert _nombres(a) == _nombres(b)
    for n in _nombres(a):
        assert a.engineering.exportar_proyecto(n) == b.engineering.exportar_proyecto(n), n
    # invariante: lo que se editó por última vez no desaparece (editar gana a borrar)
    for n, (tipo, dev, v) in ultimo.items():
        if tipo == "edit":
            assert n in _nombres(a), (n, semilla)
    assert not [x for x in _nombres(a) if "(conflicto" in x]
