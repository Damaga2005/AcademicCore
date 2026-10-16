# SPDX-License-Identifier: MIT
"""CI-4 §7.7 ola 5: the blocks in the editor.

The domain wave made a block from a selection; this wave brings it to the
panel: «Agrupar»/«Desagrupar», entering a sheet to edit it, and persisting the
library of sheets with the circuit. These tests drive the panel the way a
person would (select, press, look) and check both the drawing side (the stored
circuit) and the persistence side (the library survives a reopen).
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


def _stored(core, name="div"):
    return core.engineering.repo.load_circuit("P", name)


def _select(panel, *refs):
    from academic_core.ui.canvas import Selection
    panel.schematic.canvas.selection = Selection(frozenset(refs))
    panel._sync_edit_actions()


def _name(monkeypatch, nombre):
    monkeypatch.setattr("academic_core.ui.engineering.prompt_form",
                        lambda *a, **k: {"name": nombre})


def test_agrupar_crea_el_bloque_y_lo_guarda_en_la_biblioteca(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _name(monkeypatch, "tramo")
    _select(panel, "R1", "R2")
    panel._agrupa()
    tipos = [c.type for c in _stored(core).components]
    assert tipos == ["V", "X"]                      # el divisor quedó como un bloque
    lib = core.engineering.load_bloques("P", "div")
    assert set(lib) == {"tramo"}
    assert [c.ref for c in lib["tramo"].circuito.components] == ["R1", "R2"]
    assert sorted(p for p, _ in lib["tramo"].pins) == ["0", "in"]


def test_la_biblioteca_sobrevive_a_reabrir_el_proyecto(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _name(monkeypatch, "tramo")
    _select(panel, "R1", "R2")
    panel._agrupa()
    core2_app = core
    lib = core2_app.engineering.load_bloques("P", "div")
    assert set(lib) == {"tramo"}

    # reabrir el panel: la biblioteca vuelve cargada y el bloque sigue ahí
    from academic_core.ui.engineering import EngineeringPanel
    otro = EngineeringPanel(core)
    qtbot.addWidget(otro)
    otro.resize(1300, 800)
    otro.show()
    otro.refresh_projects()
    otro.projects.setCurrentRow(0)
    otro.circuits.setCurrentRow(0)
    assert set(otro._bloques) == {"tramo"}
    assert [c.type for c in _stored(core).components] == ["V", "X"]


def test_desagrupar_devuelve_las_piezas_a_su_sitio(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _name(monkeypatch, "tramo")
    _select(panel, "R1", "R2")
    panel._agrupa()
    _select(panel, "X1")
    panel._desagrupa()
    refs = {c.ref: (c.metadata["x"], c.metadata["y"]) for c in _stored(core).components}
    assert refs["R1"] == (10, 0)
    assert refs["R2"] == (20, 0)
    assert refs["V1"] == (0, 0)


def test_entrar_sale_de_la_hoja_y_edita_dentro(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _name(monkeypatch, "tramo")
    _select(panel, "R1", "R2")
    panel._agrupa()
    _select(panel, "X1")
    panel._enter_block()
    assert panel._ruta == ["tramo"]
    # dentro de la hoja se ve su circuito y se puede borrar una pieza
    assert [c.ref for c in panel._view_circuit().components] == ["R1", "R2"]
    panel._sch_delete("R2")
    assert [c.ref for c in panel._bloques["tramo"].circuito.components] == ["R1"]
    panel._exit_block()
    assert panel._ruta == []
    # y la biblioteca guardada tiene la edición
    assert [c.ref for c in core.engineering.load_bloques("P", "div")["tramo"].circuito.components] == ["R1"]


def test_los_botones_se_encienden_cuando_toca(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    assert not panel.btn_group.isEnabled()          # sin selección, nada
    _select(panel, "R1")
    assert panel.btn_group.isEnabled()              # hay algo que agrupar
    assert not panel.btn_ungroup.isEnabled()        # pero R1 no es un bloque
    assert not panel.btn_enter.isEnabled()
    _name(monkeypatch, "tramo")
    _select(panel, "R1", "R2")
    panel._agrupa()
    _select(panel, "X1")
    assert panel.btn_ungroup.isEnabled() and panel.btn_enter.isEnabled()
    panel._enter_block()
    assert panel.btn_exit.isEnabled()


def test_compartir_publica_y_traer_avisa(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    avisos = []
    monkeypatch.setattr("academic_core.ui.engineering.information",
                        lambda parent, title, message, *a, **k: avisos.append(message))
    _name(monkeypatch, "tramo")
    _select(panel, "R1", "R2")
    panel._agrupa()
    assert panel.btn_share.isEnabled() and panel.btn_pull.isEnabled()
    panel._compartir()
    assert set(core.engineering.load_biblioteca("P")) == {"tramo"}
    assert "tramo" in avisos[-1]
    panel._traer()                        # este circuito ya tiene la hoja
    assert "No hay hojas nuevas" in avisos[-1]


def test_compartir_y_traer_piden_circuito(qtbot, core):
    panel = _panel(qtbot, core, _div())
    assert panel.btn_share.isEnabled() and panel.btn_pull.isEnabled()
    panel.circuit_name = None
    panel._sync_actions()
    assert not panel.btn_share.isEnabled() and not panel.btn_pull.isEnabled()
