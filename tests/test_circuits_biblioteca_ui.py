# SPDX-License-Identifier: MIT
"""CI-4 §7.7 ola 10: el catálogo de hojas en el editor.

El dominio ya sabe renombrar y borrar hojas; esta ola lo lleva al panel con un
«Biblioteca…» que abre el catálogo. Las pruebas manejan el panel como lo haría
una persona (agrupar, abrir, elegir) y comprueban las dos caras: lo que queda
guardado (la biblioteca y el circuito) y lo que se avisa (borrar algo en uso se
niega, sin tocar nada).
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


def _dialog(monkeypatch, **acciones):
    """Sustituye el catálogo por uno que no abre ventana y anota lo que le llega."""
    capturado: dict = {}

    class Fake:
        def __init__(self, parent, filas):
            self.filas = filas
            capturado["filas"] = filas
            self.action = acciones.get("action", "")
            self.selected_name = acciones.get("selected_name")
            self.nuevo_nombre = acciones.get("nuevo_nombre", "")

        def exec(self):
            return 0

    monkeypatch.setattr("academic_core.ui.engineering.BibliotecaDialog", Fake)
    return capturado


def _con_bloque(panel, monkeypatch, nombre="tramo"):
    _name(monkeypatch, nombre)
    _select(panel, "R1", "R2")
    panel._agrupa()


def test_sin_hojas_el_catalogo_lo_dice(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    avisos = []
    monkeypatch.setattr("academic_core.ui.engineering.information",
                        lambda parent, title, message, *a, **k: avisos.append(message))
    panel._biblioteca()
    assert avisos and "no tiene hojas" in avisos[-1]


def test_el_catalogo_recibe_las_hojas_con_sus_usos(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _con_bloque(panel, monkeypatch)
    cap = _dialog(monkeypatch)
    panel._biblioteca()
    assert cap["filas"] == [{"nombre": "tramo", "pines": 2, "usos": 1, "donde": ["X1"]}]


def test_renombrar_desde_el_catalogo_cambia_la_hoja_y_sus_usos(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _con_bloque(panel, monkeypatch)
    _dialog(monkeypatch, action="rename", selected_name="tramo", nuevo_nombre="etapa")
    panel._biblioteca()
    lib = core.engineering.load_bloques("P", "div")
    assert set(lib) == {"etapa"}
    x1 = next(c for c in _stored(core).components if c.type == "X")
    assert x1.parameters["sheet"] == "etapa"
    assert panel._bloques.keys() == {"etapa"}          # el panel recargó la biblioteca


def test_borrar_una_hoja_en_uso_se_niega_y_no_toca_nada(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _con_bloque(panel, monkeypatch)
    errores = []
    monkeypatch.setattr("academic_core.ui.engineering.show_ui_error",
                        lambda parent, exc, title="", *a, **k: errores.append(str(exc)))
    _dialog(monkeypatch, action="delete", selected_name="tramo")
    panel._biblioteca()
    assert errores and "en uso" in errores[-1]
    assert set(core.engineering.load_bloques("P", "div")) == {"tramo"}
    assert any(c.type == "X" for c in _stored(core).components)


def test_borrar_una_hoja_suelta_la_quita(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    _con_bloque(panel, monkeypatch)
    # una hoja que no usa nadie, añadida a mano a la biblioteca guardada
    from academic_core.domain.engineering.circuit import Circuit
    from academic_core.domain.engineering.circuits.bloques import (
        SubSheet, biblioteca_a_json,
    )
    lib = core.engineering.load_bloques("P", "div")
    lib["suelta"] = SubSheet("suelta", (("p", "l"),), Circuit("suelta"))
    core.engineering.save_circuit("P", _stored(core), bloques=biblioteca_a_json(lib))

    _dialog(monkeypatch, action="delete", selected_name="suelta")
    panel._biblioteca()
    assert set(core.engineering.load_bloques("P", "div")) == {"tramo"}


def test_el_boton_del_catalogo_pide_circuito(qtbot, core):
    panel = _panel(qtbot, core, _div())
    assert panel.btn_library.isEnabled()
    panel.circuit_name = None
    panel._sync_actions()
    assert not panel.btn_library.isEnabled()
