# SPDX-License-Identifier: MIT
"""CI-4 §7.12 ola 6: versiones ligeras del circuito en el editor.

Guardar una foto del circuito («Guardar versión»), verla en una lista, compararla
con lo que hay ahora y volver a ella («Versiones…»). El diálogo se prueba aparte
—sin ``exec()``— para que nada quede colgado fuera de pantalla.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _div():
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import parse_quantity as q
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _panel(qtbot, core, circuit):
    from academic_core.ui.engineering import EngineeringPanel
    if core.engineering.repo.get_project("P") is None:
        core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", circuit)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def _silencia(monkeypatch):
    """Los avisos son modales: en test se registran en vez de abrirse."""
    avisos = []
    monkeypatch.setattr("academic_core.ui.engineering.information",
                        lambda parent, title, message: avisos.append((title, message)))
    return avisos


def test_guardar_version_desde_el_panel(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    avisos = _silencia(monkeypatch)
    monkeypatch.setattr("academic_core.ui.engineering.prompt_form",
                        lambda *a, **k: {"label": "primera"})
    panel._snapshot()
    filas = core.engineering.list_versions("P", "div")
    assert len(filas) == 1 and filas[0]["label"] == "primera"
    assert filas[0]["componentes"] == 3 and filas[0]["hojas"] == 0
    assert avisos and "v1" in avisos[0][1]


def test_los_botones_piden_circuito(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    assert panel.btn_snapshot.isEnabled() and panel.btn_versions.isEnabled()
    panel.circuit_name = None
    panel._sync_actions()
    assert not panel.btn_snapshot.isEnabled() and not panel.btn_versions.isEnabled()


def test_el_dialogo_lista_compara_y_restaura(qtbot, core):
    from academic_core.ui.versions import VersionsDialog, resumen
    filas = [{"version": 2, "label": "nueva", "timestamp": "", "componentes": 2, "hojas": 1},
             {"version": 1, "label": "", "timestamp": "", "componentes": 3, "hojas": 0}]
    assert resumen(filas[0]) == "v2 — nueva · 2 componentes · 1 hoja"
    assert resumen(filas[1]) == "v1 · 3 componentes"
    dlg = VersionsDialog(None, filas, comparar=lambda v: (f"diferencia de v{v}",))
    qtbot.addWidget(dlg)
    assert dlg._version() == 2                       # arranca en la más nueva
    dlg._compara()
    assert dlg.output.toPlainText() == "diferencia de v2" and dlg.action == "compare"
    dlg.list.setCurrentRow(1)
    dlg._compara()
    assert dlg.output.toPlainText() == "diferencia de v1"   # sigue a la selección
    dlg._restaura()
    assert dlg.action == "restore" and dlg.selected_version == 1


def test_un_circuito_sin_cambios_no_tiene_diferencias():
    from academic_core.ui.versions import VersionsDialog
    filas = [{"version": 1, "label": "", "timestamp": "", "componentes": 1, "hojas": 0}]
    dlg = VersionsDialog(None, filas, comparar=lambda v: ())
    dlg._compara()
    assert "Sin diferencias" in dlg.output.toPlainText()


def test_restaurar_desde_el_panel_vuelve_a_la_version(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    core.engineering.snapshot_circuit("P", "div", "completo")
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import parse_quantity as q
    corto = Circuit("div")                       # la edición deja el circuito a medias
    corto.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    core.engineering.repo.save_circuit("P", corto)
    avisos = _silencia(monkeypatch)

    class _Falso:
        action = "restore"
        selected_version = 1

        def __init__(self, *a, **k):
            pass

        def exec(self):
            return 1

    monkeypatch.setattr("academic_core.ui.engineering.VersionsDialog", _Falso)
    panel._versions()
    almacenado = core.engineering.repo.load_circuit("P", "div")
    assert {c.ref for c in almacenado.components} == {"V1", "R1", "R2"}
    assert panel._ruta == [] and avisos


def test_sin_versiones_lo_dice(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    avisos = _silencia(monkeypatch)
    abierto = []
    monkeypatch.setattr("academic_core.ui.engineering.VersionsDialog",
                        lambda *a, **k: abierto.append(1))
    panel._versions()
    assert avisos and not abierto


def test_el_dialogo_compara_dos_versiones_entre_si(qtbot):
    from academic_core.ui.versions import VersionsDialog
    filas = [{"version": 2, "label": "", "timestamp": "", "componentes": 2, "hojas": 0},
             {"version": 1, "label": "", "timestamp": "", "componentes": 3, "hojas": 0}]
    dlg = VersionsDialog(None, filas,
                         comparar=lambda v: (f"con la actual: v{v}",),
                         comparar_dos=lambda a, b: (f"de v{a} a v{b}",))
    qtbot.addWidget(dlg)
    assert dlg.con.currentData() is None                 # arranca comparando con la actual
    dlg._compara()
    assert dlg.output.toPlainText() == "con la actual: v2"
    dlg.con.setCurrentIndex(dlg.con.findData(1))         # ahora contra la v1
    dlg._compara()
    assert dlg.output.toPlainText() == "de v2 a v1" and dlg.action == "compare"


def test_sin_diferencias_entre_dos_versiones_lo_dice(qtbot):
    from academic_core.ui.versions import VersionsDialog
    filas = [{"version": 2, "label": "", "timestamp": "", "componentes": 1, "hojas": 0},
             {"version": 1, "label": "", "timestamp": "", "componentes": 1, "hojas": 0}]
    dlg = VersionsDialog(None, filas, comparar=lambda v: (),
                         comparar_dos=lambda a, b: ())
    qtbot.addWidget(dlg)
    dlg.con.setCurrentIndex(dlg.con.findData(1))
    dlg._compara()
    assert "Sin diferencias entre v2 y v1" in dlg.output.toPlainText()


def test_compare_versions_por_el_servicio(qtbot, core):
    panel = _panel(qtbot, core, _div())
    core.engineering.snapshot_circuit("P", "div", "completo")   # v1
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import parse_quantity as q
    corto = Circuit("div")
    corto.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    core.engineering.repo.save_circuit("P", corto)
    core.engineering.snapshot_circuit("P", "div", "corto")      # v2
    dif = core.engineering.compare_versions("P", "div", 1, 2)
    assert dif and any("quitado" in d or "renombra" in d for d in dif)
    # de v2 a v1 es el viaje contrario
    vuelta = core.engineering.compare_versions("P", "div", 2, 1)
    assert vuelta and vuelta != dif
