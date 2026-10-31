# SPDX-License-Identifier: MIT
"""CI-4 §7.9 ola 7: salidas del circuito en el editor (BOM, netlist e informe).

El botón «Salidas…» abre un diálogo con las tres vistas de texto (lista de
materiales, netlist con jerarquía e informe de práctica), con «Copiar» y
«Exportar…». El diálogo se prueba aparte —sin ``exec()``— para que nada quede
colgado fuera de pantalla.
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
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _panel(qtbot, core, circuit):
    from academic_core.ui.circuits import EngineeringPanel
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


def test_el_dialogo_muestra_las_salidas(qtbot):
    from academic_core.ui.outputs import OutputsDialog, SALIDAS
    textos = {"bom": "Tipo,Valor\n", "netlist": "* c\n.end\n", "informe": "# c\n",
              "spice": "R1 a b 1k\n.end\n"}
    dlg = OutputsDialog(None, textos)
    qtbot.addWidget(dlg)
    assert [clave for clave, _ in SALIDAS] == ["bom", "netlist", "informe", "spice",
                                               "arbol", "circuitikz"]
    assert dlg.tabs.count() == 6
    assert dlg.clave() == "bom" and dlg.texto() == "Tipo,Valor\n"
    dlg.tabs.setCurrentIndex(2)
    assert dlg.clave() == "informe" and dlg.texto() == "# c\n"
    dlg.tabs.setCurrentIndex(3)
    assert dlg.clave() == "spice" and dlg.texto() == "R1 a b 1k\n.end\n"
    assert not dlg.btn_export.isEnabled()          # sin exportar inyectado


def test_copiar_la_pestana_activa(qtbot):
    from PySide6.QtWidgets import QApplication
    from academic_core.ui.outputs import OutputsDialog
    dlg = OutputsDialog(None, {"bom": "A", "netlist": "B", "informe": "C"})
    qtbot.addWidget(dlg)
    dlg.tabs.setCurrentIndex(1)
    dlg._copiar()
    assert QApplication.clipboard().text() == "B"


def test_exportar_entrega_la_clave_y_el_texto(qtbot):
    from academic_core.ui.outputs import OutputsDialog
    llamadas = []
    dlg = OutputsDialog(None, {"bom": "A", "netlist": "B", "informe": "C"},
                        exportar=lambda clave, texto: llamadas.append((clave, texto)))
    qtbot.addWidget(dlg)
    assert dlg.btn_export.isEnabled()
    dlg.tabs.setCurrentIndex(2)
    dlg._exportar()
    assert llamadas == [("informe", "C")]


def test_el_panel_reune_las_salidas_del_circuito(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    abierto = {}

    class _Falso:
        def __init__(self, parent, textos, *, exportar=None):
            abierto.update(textos)

        def exec(self):
            return 0

    monkeypatch.setattr("academic_core.ui.circuits.OutputsDialog", _Falso)
    panel._outputs()
    assert "Tipo,Valor" in abierto["bom"]
    assert "R,1,kΩ,1,R1" in abierto["bom"]
    assert abierto["netlist"].startswith("* div") and abierto["netlist"].rstrip().endswith(".end")
    assert abierto["informe"].startswith("# div") and "## Componentes" in abierto["informe"]


def test_el_boton_pide_circuito(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    assert panel.btn_outputs.isEnabled()
    panel.circuit_name = None
    panel._sync_actions()
    assert not panel.btn_outputs.isEnabled()
