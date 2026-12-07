# SPDX-License-Identifier: MIT
"""CI-15 §18.3/§18.4/§18.5: migraciones aditivas sobre bases reales o previas, copia de
seguridad y restauración, etiquetas antiguas.

Oráculos independientes
-----------------------
* **Base real previa**: `fixtures/ci_r_previo/academic.sql` es un volcado de la base que
  escribió el código antiguo (no el actual). Se abre con el código actual y se comprueba, por
  SQL directo, que **cada fila previa sigue igual** y que las funciones nuevas trabajan sobre
  ella.
* **Bases cortadas en cada migración** (1…29): se crean con las migraciones hasta ese punto,
  se les inserta un proyecto con SQL directo y se abren con las 30; el contenido previo no
  cambia, `schema_version` queda completo y reabrir no cambia nada (idempotencia).
* **Copia de seguridad**: se lee la copia con `sqlite3` aparte y se compara tabla a tabla con
  el original; el zip se verifica y se restaura a una carpeta nueva.

Límites: no hay una base real de otro equipo con datos de la versión 029 (solo el volcado
antiguo y bases sintéticas); la sincronización **no** cubre proyectos de Circuitos (ver
`GATE-CIRCUITS-LAB-CI15.md`): lo que se prueba aquí es la copia de seguridad completa.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.infrastructure import database as DB

VOLCADO = Path(__file__).parent / "fixtures" / "ci_r_previo" / "academic.sql"
TABLAS_CIRCUITOS = ("engineering_projects", "circuits", "calculations", "circuit_versions",
                    "project_bloques", "project_componentes", "simulation_links",
                    "circuit_results")
LEGADO = "* viejo [engcircuit/6.0]\nR1 IN OUT 10kohm\nR2 OUT 0 10kohm\nV1 IN 0 5V\n.end\n"


def _filas(ruta, tablas=TABLAS_CIRCUITOS, columnas: dict | None = None) -> dict:
    """Las filas de cada tabla (con las columnas dadas, o todas) como texto ordenado."""
    cx = sqlite3.connect(ruta)
    try:
        existentes = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        out = {}
        for t in tablas:
            if t not in existentes:
                continue
            cols = (columnas or {}).get(t) or [r[1] for r in cx.execute(f"PRAGMA table_info({t})")]
            out[t] = sorted(repr(tuple(r)) for r in cx.execute(
                f"SELECT {', '.join(cols)} FROM {t}"))
        return out
    finally:
        cx.close()


def _columnas(ruta) -> dict:
    cx = sqlite3.connect(ruta)
    try:
        return {t: [r[1] for r in cx.execute(f"PRAGMA table_info({t})")]
                for t in TABLAS_CIRCUITOS
                if cx.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone()}
    finally:
        cx.close()


def _app(datos: Path) -> AcademicApp:
    os.environ["ACORE_DATA_DIR"] = str(datos)
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


# --------------------------------------------------------------------------------------
# Base real previa
# --------------------------------------------------------------------------------------
def test_la_base_real_previa_conserva_cada_fila_y_gana_la_tabla_nueva(tmp_path):
    datos = tmp_path / "data"; datos.mkdir()
    cx = sqlite3.connect(datos / "academic.db")
    cx.executescript(VOLCADO.read_text(encoding="utf-8")); cx.close()
    antes = _filas(datos / "academic.db")
    cols = _columnas(datos / "academic.db")
    versiones_antes = _sql_versiones(datos / "academic.db")
    core = _app(datos)
    despues = _filas(datos / "academic.db", columnas=cols)
    for tabla, filas in antes.items():                         # ninguna fila previa cambia
        assert despues[tabla] == filas, tabla
    assert despues["circuit_results"] == []                    # la tabla nueva está y vacía
    # 031: todos los proyectos previos quedan con la etiqueta `circuits` y sin adjuntos
    cx = sqlite3.connect(datos / "academic.db")
    n_proyectos = cx.execute("SELECT COUNT(*) FROM engineering_projects").fetchone()[0]
    assert n_proyectos >= 1
    assert cx.execute("SELECT COUNT(*) FROM engineering_projects WHERE lab='circuits'"
                      ).fetchone()[0] == n_proyectos
    assert cx.execute("SELECT COUNT(*) FROM circuit_project_items").fetchone()[0] == 0
    cx.close()
    assert core.engineering.repo.projects_of_lab("circuits") == \
        sorted(p.name for p in core.engineering.repo.list_projects())
    assert _sql_versiones(datos / "academic.db") == list(range(1, len(DB._MIGRATIONS) + 1))
    assert set(_sql_versiones(datos / "academic.db")) > set(versiones_antes)
    cx = sqlite3.connect(datos / "academic.db")
    assert cx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert cx.execute("PRAGMA foreign_key_check").fetchall() == []
    cx.close()
    # las funciones nuevas funcionan sobre datos antiguos
    e = core.engineering
    assert e.autoguarda("ci_r_previo", "divisor") is not None
    g = e.guarda_resultado("ci_r_previo", "divisor", Analisis("OP"))
    assert e.verifica_resultado(g.digest).coincide
    texto = e.exportar_proyecto("ci_r_previo")
    assert e.importar_proyecto(texto, "copia-del-previo")["circuitos"] == 1
    assert e.exportar_circuits1("ci_r_previo", "divisor").startswith("{")


def _sql_versiones(ruta):
    cx = sqlite3.connect(ruta)
    try:
        return [r[0] for r in cx.execute("SELECT version FROM schema_version ORDER BY version")]
    finally:
        cx.close()


# --------------------------------------------------------------------------------------
# Bases cortadas en cada migración
# --------------------------------------------------------------------------------------
def _base_en(ruta: Path, corte: int) -> None:
    """Una base con las migraciones 1…corte (como la dejó una versión anterior)."""
    completas = DB._MIGRATIONS
    DB._MIGRATIONS = completas[:corte]
    try:
        DB.Database(ruta).connect().close()
    finally:
        DB._MIGRATIONS = completas
    cx = sqlite3.connect(ruta)
    cx.execute("INSERT INTO engineering_projects VALUES ('viejo','','','nota ñ')")
    cx.execute("INSERT INTO circuits(project, name, netlist, notes) VALUES"
               " ('viejo','c',?,'nota')", (LEGADO,))
    cx.execute("INSERT INTO calculations VALUES ('d1','viejo','c','I','I=V/R','{}','1','A','x','t')")
    tablas = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "circuit_versions" in tablas:
        cx.execute("INSERT INTO circuit_versions(project,name,version,netlist,notes,bloques,label,"
                   "timestamp) VALUES ('viejo','c',1,?,'','[]','v1','2026-01-01T00:00:00')", (LEGADO,))
    if "project_bloques" in tablas:
        cx.execute("INSERT INTO project_bloques VALUES ('viejo','[]')")
    if "project_componentes" in tablas:
        cx.execute("INSERT INTO project_componentes VALUES ('viejo','')")
    cx.commit(); cx.close()


@pytest.mark.parametrize("corte", [10, 22, 23, 26, 29])
def test_abrir_una_base_cortada_aplica_solo_lo_que_falta_sin_tocar_lo_previo(tmp_path, corte):
    datos = tmp_path / f"d{corte}"; datos.mkdir()
    ruta = datos / "academic.db"
    _base_en(ruta, corte)
    antes = _filas(ruta)
    cols = _columnas(ruta)
    assert "circuit_results" not in antes
    core = _app(datos)
    despues = _filas(ruta, columnas=cols)               # las columnas que ya existían
    for tabla, filas in antes.items():
        assert despues[tabla] == filas, (corte, tabla)
    assert despues["circuit_results"] == []
    assert _sql_versiones(ruta) == list(range(1, len(DB._MIGRATIONS) + 1))
    # idempotencia: reabrir no cambia nada
    snapshot = _filas(ruta)
    _app(datos)
    assert _filas(ruta) == snapshot
    assert _filas(ruta, columnas=cols) == despues
    # el circuito con etiqueta antigua se lee, se resuelve y se exporta
    e = core.engineering
    assert e.netlist("viejo", "c") == LEGADO
    from fractions import Fraction
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    assert resolver_dc(e.repo.load_circuit("viejo", "c")).solucion.tensiones["OUT"] == Fraction(5, 2)
    g = e.guarda_resultado("viejo", "c", Analisis("OP"))
    assert e.verifica_resultado(g.digest).coincide
    assert e.exportar_proyecto("viejo")


def test_una_migracion_que_falla_no_deja_la_base_a_medias(tmp_path, monkeypatch):
    datos = tmp_path / "d"; datos.mkdir()
    ruta = datos / "academic.db"
    _base_en(ruta, 29)
    antes = _filas(ruta)
    original = DB.resources.files

    class Roto:
        def __init__(self, base): self.base = base
        def joinpath(self, nombre):
            r = self.base.joinpath(nombre)
            if nombre == "030_circuit_results.sql":
                class Mala:
                    @staticmethod
                    def read_text(encoding="utf-8"):
                        return "CREATE TABLE circuit_results (x INTEGER);\nSELECT * FROM no_existe;\n"
                return Mala()
            return r
    monkeypatch.setattr(DB.resources, "files", lambda pkg: Roto(original(pkg)))
    with pytest.raises(Exception):
        DB.Database(ruta).connect().close()
    cx = sqlite3.connect(ruta)
    tablas = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    versiones = [r[0] for r in cx.execute("SELECT version FROM schema_version ORDER BY version")]
    cx.close()
    assert "circuit_results" not in tablas                      # la migración se deshizo entera
    assert versiones == list(range(1, 30))
    assert _filas(ruta) == antes


def test_ninguna_migracion_de_circuitos_borra_datos():
    """§18.4: «ninguna migración elimina datos»: las de 010 y 022–032 no traen DROP/DELETE."""
    carpeta = Path(DB.__file__).parent / "migrations"
    for nombre in ("010_engineering.sql", "022_engineering_bloques.sql", "023_circuit_versions.sql",
                   "024_project_bloques.sql", "025_project_componentes.sql",
                   "026_simulation_links.sql", "027_circuit_exercises_delivered.sql",
                   "028_circuit_exercise_attempts.sql", "029_circuit_tutor.sql",
                   "030_circuit_results.sql", "031_circuit_project_lab.sql",
                   "032_circuit_exercises_own.sql", "033_aero_exercises.sql"):
        sql = "\n".join(l for l in (carpeta / nombre).read_text(encoding="utf-8").splitlines()
                        if not l.strip().startswith("--")).upper()
        for peligro in ("DROP ", "DELETE ", "TRUNCATE", "RENAME", "UPDATE "):
            assert peligro not in sql, (nombre, peligro)
        for alter in [t for t in sql.split("ALTER TABLE")[1:]]:
            assert "ADD COLUMN" in alter.split(";")[0], (nombre, alter[:60])   # solo aditivas


# --------------------------------------------------------------------------------------
# Copia de seguridad y restauración
# --------------------------------------------------------------------------------------
def _proyecto(core):
    e = core.engineering
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    e.create_project("P")
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}))
    e.save_circuit("P", c, notes="n")
    e.snapshot_circuit("P", "div", "v1")
    e.repo.save_project_bloques("P", "[]")
    e.repo.save_project_componentes("P", '{"x":1}')
    return e.guarda_resultado("P", "div", Analisis("OP"))


def test_la_copia_de_seguridad_incluye_todo_el_proyecto_de_circuitos(tmp_path):
    from academic_core.application.backup import BackupService
    core = _app(tmp_path / "data")
    _proyecto(core)
    rep = BackupService(core.db.path).backup(tmp_path / "copias")
    assert _filas(rep.path) == _filas(core.db.path)                    # tabla a tabla, otra conexión
    assert _filas(rep.path)["circuit_results"] != []
    assert _filas(rep.path)["circuit_versions"] != []


def test_zip_exportado_se_verifica_y_se_restaura_con_resultados_que_se_reproducen(tmp_path):
    from academic_core.application.backup import BackupService
    core = _app(tmp_path / "data")
    g = _proyecto(core)
    zip_ = tmp_path / "todo.zip"
    BackupService(core.db.path).export_zip(zip_)
    assert BackupService.verify_zip(zip_)["members"] >= 2
    r = BackupService.restore_zip(zip_, tmp_path / "restaurado")
    assert _filas(r["db"]) == _filas(core.db.path)
    nuevo = _app(tmp_path / "restaurado")
    assert nuevo.engineering.circuit_digest("P", "div") == core.engineering.circuit_digest("P", "div")
    assert nuevo.engineering.verifica_resultado(g.digest).coincide     # reproducible tras restaurar
    assert nuevo.engineering.exportar_proyecto("P") == core.engineering.exportar_proyecto("P")


def test_un_zip_con_la_base_alterada_se_rechaza(tmp_path):
    import zipfile
    from academic_core.application.backup import ArchiveRejected, BackupService
    core = _app(tmp_path / "data")
    _proyecto(core)
    zip_ = tmp_path / "todo.zip"
    BackupService(core.db.path).export_zip(zip_)
    malo = tmp_path / "malo.zip"
    with zipfile.ZipFile(zip_) as zin, zipfile.ZipFile(malo, "w") as zout:
        for n in zin.namelist():
            datos = zin.read(n)
            if n == "academic.db":
                datos = datos[:-1] + bytes([datos[-1] ^ 1])            # un bit cambiado
            zout.writestr(n, datos)
    with pytest.raises(ArchiveRejected):
        BackupService.restore_zip(malo, tmp_path / "x")


# --------------------------------------------------------------------------------------
# Etiquetas antiguas y números
# --------------------------------------------------------------------------------------
def test_las_etiquetas_antiguas_se_leen_y_el_formato_no_cambia_el_digest(tmp_path):
    from academic_core.domain.circuits.circuit import Circuit
    # la etiqueta `engcircuit/6.0` sigue siendo la que escribe el código (no hay alias que quitar)
    c = Circuit.from_storage(LEGADO, "viejo")
    assert c.to_netlist() == "* viejo [engcircuit/6.0]\nR1 IN OUT 10kohm\nR2 OUT 0 10kohm\nV1 IN 0 5V\n.end\n"
    assert Circuit.from_storage(c.to_storage(), "viejo").to_storage() == c.to_storage()
    # un valor se guarda con su texto exacto, sin coma decimal ni notación regional
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c.add(Component("R3", "R", q("4.7 kohm"), {"1": "IN", "2": "0"}))
    assert "4.7kohm" in c.to_storage() and "4,7" not in c.to_storage()
