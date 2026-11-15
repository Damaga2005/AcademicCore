# SPDX-License-Identifier: MIT
"""CI-15 3.ª pasada: **concurrencia entre procesos** sobre la misma base (dos ventanas o una
sincronización mientras se edita).

Oráculo: SQL directo tras ejecutar procesos reales (`multiprocessing` con `spawn`, no hilos) que
escriben a la vez; `PRAGMA integrity_check`; recuento exacto de filas esperado (cada proceso
escribe claves distintas, así que no debe perderse ninguna ni salir «database is locked»).

Límites: SQLite en un disco local (no OneDrive ni red), 4 procesos × 25 operaciones; no se prueba
la caída de un proceso a mitad de una escritura (cada escritura es una transacción).
"""

from __future__ import annotations

import multiprocessing as mp
import os
import sqlite3

N_PROC, N_OPS = 4, 25


def _trabaja(data_dir: str, idx: int, resultado) -> None:
    os.environ["ACORE_DATA_DIR"] = data_dir
    try:
        from academic_core.application import AcademicApp
        from academic_core.config import Settings
        from academic_core.domain.circuits.circuit import Circuit, Component
        from academic_core.domain.circuits.units import parse_quantity as q
        app = AcademicApp(Settings.load())
        app.settings.ensure_dirs()
        eng = app.engineering
        for k in range(N_OPS):
            c = Circuit(f"c{idx}_{k}")
            c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
            c.add(Component("R1", "R", q(f"{k + 1} kohm"), {"1": "in", "2": "0"}, {}, {"x": 5, "y": 0}))
            eng.save_circuit("P", c)
            app.sync_store.set_meta(f"k{idx}_{k}", str(k))
            app.sync.export_local(1000 + k)                 # una sincronización a la vez que se edita
        resultado.put((idx, None))
    except BaseException as exc:  # noqa: BLE001 — se informa al proceso padre
        resultado.put((idx, f"{type(exc).__name__}: {exc}"))


def test_cuatro_procesos_escriben_a_la_vez_sin_perder_nada_ni_bloquearse(tmp_path):
    datos = str(tmp_path / "db")
    os.environ["ACORE_DATA_DIR"] = datos
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    base = AcademicApp(Settings.load())
    base.settings.ensure_dirs()
    base.engineering.create_project("P")
    ruta = base.engineering.repo.db.path
    ctx = mp.get_context("spawn")
    cola = ctx.Queue()
    procs = [ctx.Process(target=_trabaja, args=(datos, i, cola)) for i in range(N_PROC)]
    for p in procs:
        p.start()
    resultados = dict(cola.get(timeout=240) for _ in range(N_PROC))
    for p in procs:
        p.join(timeout=60)
        assert p.exitcode == 0, f"proceso {p.pid} terminó con {p.exitcode}"
    assert resultados == {i: None for i in range(N_PROC)}, resultados
    cx = sqlite3.connect(ruta)
    try:
        assert cx.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert cx.execute("SELECT COUNT(*) FROM circuits WHERE project='P'").fetchone() == (N_PROC * N_OPS,)
        meta = {r[0] for r in cx.execute("SELECT key FROM cloud_sync_meta WHERE key LIKE 'k%\\_%' ESCAPE '\\'")}
        assert meta == {f"k{i}_{k}" for i in range(N_PROC) for k in range(N_OPS)}
    finally:
        cx.close()


def _escritor(data_dir: str, textos: list, vueltas: int, resultado) -> None:
    os.environ["ACORE_DATA_DIR"] = data_dir
    try:
        from academic_core.application import AcademicApp
        from academic_core.config import Settings
        app = AcademicApp(Settings.load())
        for i in range(vueltas):
            app.engineering.sync_aplica("P", textos[i % 2])
        resultado.put(("w", None))
    except BaseException as exc:  # noqa: BLE001
        resultado.put(("w", f"{type(exc).__name__}: {exc}"))


def _lector(data_dir: str, vueltas: int, resultado) -> None:
    os.environ["ACORE_DATA_DIR"] = data_dir
    try:
        from academic_core.application import AcademicApp
        from academic_core.config import Settings
        app = AcademicApp(Settings.load())
        vistos = set()
        for _ in range(vueltas):
            vistos.add(app.engineering.exportar_proyecto("P"))
        resultado.put(("r", sorted(vistos)))
    except BaseException as exc:  # noqa: BLE001
        resultado.put(("r", f"{type(exc).__name__}: {exc}"))


def test_reemplazar_un_proyecto_es_atomico_para_quien_lo_lee_desde_otro_proceso(tmp_path):
    """Dos escritores alternan dos versiones completas de P mientras dos lectores exportan: cada
    lectura es **exactamente** una de las dos (nunca una mezcla ni un proyecto a medias)."""
    datos = str(tmp_path / "db")
    os.environ["ACORE_DATA_DIR"] = datos
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    textos = []
    for variante in ("1 kohm", "9 kohm"):
        c = Circuit("div")
        c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
        c.add(Component("R1", "R", q(variante), {"1": "in", "2": "0"}, {}, {"x": 5, "y": 0}))
        for extra in range(6):                      # varias filas por proyecto: más ocasión de mezclar
            d = Circuit(f"d{extra}")
            d.add(Component("V1", "V", q(f"{extra + 1} V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
            app.engineering.save_circuit("P", d)
        app.engineering.save_circuit("P", c)
        textos.append(app.engineering.exportar_proyecto("P"))
        for n in app.engineering.repo.circuits_of("P"):
            app.engineering.delete_circuit("P", n)
    app.engineering.sync_aplica("P", textos[0])
    ctx = mp.get_context("spawn")
    cola = ctx.Queue()
    procs = [ctx.Process(target=_escritor, args=(datos, textos, 40, cola)) for _ in range(2)]
    procs += [ctx.Process(target=_lector, args=(datos, 60, cola)) for _ in range(2)]
    for p in procs:
        p.start()
    # se lee la cola **antes** de `join`: un hijo no termina hasta que vacían su cola
    salidas = [cola.get(timeout=240) for _ in procs]
    for p in procs:
        p.join(timeout=60)
        assert p.exitcode == 0
    errores = [s for s in salidas if s[0] == "w" and s[1]]
    assert errores == [], errores
    for tipo, vistos in salidas:
        if tipo == "r":
            assert isinstance(vistos, list), vistos
            assert set(vistos) <= set(textos), "una lectura vio un proyecto que no es ninguna versión completa"
    cx = sqlite3.connect(app.engineering.repo.db.path)
    try:
        assert cx.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    finally:
        cx.close()


def _snapshots(data_dir: str, idx: int, resultado) -> None:
    os.environ["ACORE_DATA_DIR"] = data_dir
    try:
        from academic_core.application import AcademicApp
        from academic_core.config import Settings
        app = AcademicApp(Settings.load())
        nums = [app.engineering.snapshot_circuit("P", "div", f"p{idx}-{k}", keep=0)
                for k in range(N_OPS)]
        resultado.put((idx, nums))
    except BaseException as exc:  # noqa: BLE001
        resultado.put((idx, f"{type(exc).__name__}: {exc}"))


def test_cuatro_procesos_guardan_versiones_a_la_vez_y_los_numeros_no_se_repiten(tmp_path):
    """Defecto hallado: `save_version` leía MAX+1 y escribía en dos pasos sin bloqueo; con varios
    procesos dos calculaban el mismo número y uno fallaba por clave duplicada."""
    datos = str(tmp_path / "db")
    os.environ["ACORE_DATA_DIR"] = datos
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    app.engineering.save_circuit("P", c)
    ctx = mp.get_context("spawn")
    cola = ctx.Queue()
    procs = [ctx.Process(target=_snapshots, args=(datos, i, cola)) for i in range(N_PROC)]
    for p in procs:
        p.start()
    res = dict(cola.get(timeout=240) for _ in procs)
    for p in procs:
        p.join(timeout=60)
        assert p.exitcode == 0
    assert all(isinstance(v, list) for v in res.values()), res
    todos = sorted(n for v in res.values() for n in v)
    assert todos == list(range(1, N_PROC * N_OPS + 1))            # sin repetidos ni huecos
    cx = sqlite3.connect(app.engineering.repo.db.path)
    try:
        assert cx.execute("SELECT COUNT(*), MIN(version), MAX(version) FROM circuit_versions"
                          " WHERE project='P' AND name='div'").fetchone() == (N_PROC * N_OPS, 1, N_PROC * N_OPS)
    finally:
        cx.close()
