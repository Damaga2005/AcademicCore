# SPDX-License-Identifier: MIT
"""CI-4 §7.2 «Parámetros» en el panel: botón «Parámetros…», valor `{expr}` y parámetros de bloque.

La UI se prueba con `pytest-qt` sin pantalla (offscreen) y con los diálogos
sustituidos por respuestas fijas; no la ha usado una persona.
"""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q


def _div():
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("4700 ohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _panel(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", _div())
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def _stored(core):
    return core.engineering.repo.load_circuit("P", "div")


def _r(c, ref):
    return next(x for x in c.components if x.ref == ref)


def _responde(monkeypatch, respuesta):
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", lambda *a, **k: respuesta)


def test_boton_parametros_y_valor_por_expresion(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    assert panel.btn_params.isEnabled()
    _responde(monkeypatch, {"params": "Rg=1k G={3*Rg}"})
    panel._parametros()
    assert _stored(core).parametros == {"Rg": "1k", "G": "3*Rg"}
    _responde(monkeypatch, {"value": "{G+Rg}"})
    panel._sch_edit("R2")
    r2 = _r(_stored(core), "R2")
    assert r2.metadata["expr"] == "G+Rg" and r2.value.to_base() == Decimal("4000")
    # cambiar el parámetro recalcula la pieza guardada
    _responde(monkeypatch, {"params": "Rg=2k G={3*Rg}"})
    panel._parametros()
    assert _r(_stored(core), "R2").value.to_base() == Decimal("8000")
    # y deshacer vuelve al valor anterior
    panel._undo()
    assert _r(_stored(core), "R2").value.to_base() == Decimal("4000")


def test_parametros_que_rompen_una_expresion_no_se_aplican(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    _responde(monkeypatch, {"params": "Rg=1k"})
    panel._parametros()
    _responde(monkeypatch, {"value": "{2*Rg}"})
    panel._sch_edit("R2")
    errores = []
    monkeypatch.setattr("academic_core.ui.circuits.show_ui_error",
                        lambda _p, e, _t: errores.append(str(e)))
    _responde(monkeypatch, {"params": ""})             # quitar Rg, que R2 usa
    panel._parametros()
    assert errores and "R2" in errores[0]
    assert _stored(core).parametros == {"Rg": "1k"}  # nada cambió


def test_parametros_de_instancia_de_bloque(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    # la hoja: el divisor agrupado, con un parámetro declarado dentro
    _responde(monkeypatch, {"params": "Rb=2k"})
    panel._parametros()
    _responde(monkeypatch, {"value": "{Rb}"})
    panel._sch_edit("R2")
    from academic_core.ui.canvas import Selection
    panel.schematic.canvas.selection = Selection(frozenset({"R1", "R2"}))
    panel._sync_edit_actions()
    _responde(monkeypatch, {"name": "tramo"})
    panel._agrupa()
    x1 = next(c for c in _stored(core).components if c.type == "X")
    _responde(monkeypatch, {"p:Rb": "8k"})
    panel._sch_edit(x1.ref)
    x1 = next(c for c in _stored(core).components if c.type == "X")
    assert x1.parameters["params"] == {"Rb": "8k"}
    from academic_core.domain.circuits.circuits import bloques as B
    plano = B.aplanar(_stored(core), core.engineering.load_bloques("P", "div"))
    assert sorted(c.value.to_base() for c in plano.components if c.type == "R") == [
        Decimal("4700"), Decimal("8000")]


def test_colocar_bloque_de_serie(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    assert panel.btn_serie.isEnabled()
    _responde(monkeypatch, {"nombre": "sallen_key_pb"})
    panel._bloque_serie()
    x = [c for c in _stored(core).components if c.type == "X"]
    assert len(x) == 1 and x[0].parameters["sheet"] == "sallen_key_pb"
    lib = core.engineering.load_bloques("P", "div")
    assert "sallen_key_pb" in lib and "modelo docente" in lib["sallen_key_pb"].notas
    # deshacer quita la instancia; la hoja se queda en la biblioteca (como al agrupar)
    panel._undo()
    assert not [c for c in _stored(core).components if c.type == "X"]
