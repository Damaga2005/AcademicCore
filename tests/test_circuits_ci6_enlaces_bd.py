# SPDX-License-Identifier: MIT
"""CI-6 §8.11: los informes enlazados con un ejercicio, guardados en la base
de datos (migración 026, `simulation_links`) y enseñados en la pantalla.

Oráculos: el enlace que se guarda es el que devuelve `enlaza` (sus campos y
su huella, recalculada al leer); una fila alterada en la base de datos a
mano (SQL directo, otro camino que el repositorio) se rehúsa al leerla y la
pantalla no la enseña; guardar dos veces no duplica (la clave es la huella);
la base de datos se crea con las 26 migraciones en orden.

Límites: la pantalla solo **lista** (no crea enlaces: eso lo hace quien
corre el ejercicio con `simulacion_maestria`); Qt sin pantalla.
"""

from __future__ import annotations

import json
import os

import pytest

from academic_core.application import simulacion_maestria as SM
from academic_core.domain.circuits.circuit import Circuit, Component, EngineeringProject
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

C1 = "concept:cce:c:00001"
ENLACE = SM.EnlaceEjercicio("CI-CCE-03", "topic:cce:t02", (C1,))


def divisor(r2="1 kohm") -> Circuit:
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q(r2), {"1": "n", "2": "0"}))
    return c


@pytest.fixture()
def repo(tmp_path):
    from academic_core.infrastructure.circuits import EngineeringRepository
    from academic_core.infrastructure.database import Database
    db = Database(tmp_path / "x.db")
    r = EngineeringRepository(db)
    r.save_project(EngineeringProject("lab", "", "", ""))
    r.save_circuit("lab", divisor())
    return r


def test_guarda_y_lee_el_mismo_enlace(repo):
    res = corre(divisor(), Analisis("OP"))
    e = SM.enlaza(res, ENLACE)
    ev = SM.evidencia(res, ENLACE, "n", "5")
    d = SM.guarda(repo, e, creado="2026-11-12T10:00:00", project="lab", circuit="div", item=ev)
    assert d == e.digest
    ((leido, fila),) = SM.enlaces(repo, "lab", "div")
    assert leido == e and fila["creado"] == "2026-11-12T10:00:00"
    assert json.loads(fila["evidencia"]) == {"dado": "5", "correcto": True,
                                             "motivo": ev.reason, "pregunta": ev.question_id}
    assert SM.enlaces(repo, "lab", "otro") == [] and len(SM.enlaces(repo)) == 1


def test_guardar_dos_veces_no_duplica(repo):
    e = SM.enlaza(corre(divisor(), Analisis("OP")), ENLACE)
    SM.guarda(repo, e, creado="t1", project="lab", circuit="div")
    SM.guarda(repo, e, creado="t2", project="lab", circuit="div")
    ((_e, fila),) = SM.enlaces(repo)
    assert fila["creado"] == "t1"                     # se conserva el primero
    otro = SM.enlaza(corre(divisor("2 kohm"), Analisis("OP")), ENLACE)
    SM.guarda(repo, otro, creado="t3", project="lab", circuit="div")
    assert [x.digest for x, _f in SM.enlaces(repo)] == [e.digest, otro.digest]


@pytest.mark.parametrize("columna,valor", [("ejercicio", "CI-CCE-04"),
                                           ("informe_digest", "0" * 16),
                                           ("conceptos", json.dumps(["concept:cce:c:00002"]))])
def test_una_fila_alterada_se_rehusa(repo, columna, valor):
    e = SM.enlaza(corre(divisor(), Analisis("OP")), ENLACE)
    SM.guarda(repo, e, creado="t", project="lab", circuit="div")
    cx = repo.db.connect()
    cx.execute(f"UPDATE simulation_links SET {columna}=?", (valor,))
    cx.commit(); cx.close()
    with pytest.raises(ValueError, match="no casa"):
        SM.enlaces(repo)


def test_la_tabla_esta_en_las_migraciones(repo):
    from academic_core.infrastructure.database import _MIGRATIONS
    assert _MIGRATIONS[25] == "026_simulation_links.sql"      # las siguientes (027, 028) son de CI-13 y la 029, de CI-14
    cx = repo.db.connect()
    cols = [r[1] for r in cx.execute("PRAGMA table_info(simulation_links)")]
    vers = [r[0] for r in cx.execute("SELECT version FROM schema_version ORDER BY version")]
    cx.close()
    assert cols[0] == "digest" and "evidencia" in cols
    assert vers == list(range(1, len(_MIGRATIONS) + 1))


def test_la_pantalla_los_lista_y_no_ensena_los_alterados(repo):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from academic_core.ui.simulacion_cola import COLUMNAS_ENLACES, PanelEnlaces
    p = PanelEnlaces(repo)
    assert p.muestra("lab", "div") == 0 and "Sin informes" in p.mensaje.text()
    res = corre(divisor(), Analisis("OP"))
    e = SM.enlaza(res, ENLACE)
    SM.guarda(repo, e, creado="t", project="lab", circuit="div",
              item=SM.evidencia(res, ENLACE, "n", "7"))
    assert p.muestra("lab", "div") == 1
    fila = [p.tabla.item(0, j).text() for j in range(len(COLUMNAS_ENLACES))]
    assert fila == ["CI-CCE-03", "topic:cce:t02", "OP", "lab · div", "7 (✗)", e.digest]
    cx = repo.db.connect()
    cx.execute("UPDATE simulation_links SET tema='topic:cce:t09'")
    cx.commit(); cx.close()
    assert p.muestra("lab", "div") == 0 and p.tabla.rowCount() == 0
    assert "no casa" in p.mensaje.text()


def test_el_panel_de_simulacion_lo_trae(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    repo = a.engineering.repo
    repo.save_project(EngineeringProject("lab", "", "", ""))
    repo.save_circuit("lab", divisor())
    res = corre(divisor(), Analisis("OP"))
    SM.guarda(repo, SM.enlaza(res, ENLACE), creado="t", project="lab", circuit="div")
    panel = SimulationPanel(a)
    try:
        i = panel.project_circuit.findText("lab · div")
        assert i > 0
        panel.project_circuit.setCurrentIndex(i)
        panel._sync_project()
        assert panel.enlaces.tabla.rowCount() == 1
        panel.project_circuit.setCurrentIndex(0)
        panel._sync_project()
        assert panel.enlaces.tabla.rowCount() == 1        # sin filtro: todos
    finally:
        panel.cola.cierra()
