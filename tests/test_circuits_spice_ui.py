# SPDX-License-Identifier: MIT
"""CI-5 UI: SPICE en el editor — importar (pegar `netlist`) y exportar.

El dominio (`spice.parse_spice` / `genera_spice`) ya estaba hecho y verificado
contra el `.out` real de CCE; esta ola lo lleva a la interfaz: la pestaña
«Netlist SPICE» en Salidas (§7.9) y un diálogo para pegar un netlist que entra
como circuito **nuevo** del proyecto. El diálogo y el panel se prueban sin
``exec()`` de verdad, parcheando lo que haría un usuario.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_DIVISOR = "divisor\nV1 in 0 DC 12\nR1 in out 2k\nR2 out 0 4k\n.end\n"


def _div():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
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


# ---------------------------------------------------------------------------
# Servicio: exportar e importar
# ---------------------------------------------------------------------------

def test_exportar_spice_del_circuito(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _div())
    txt = core.engineering.spice_netlist("P", "div")
    assert txt.startswith("* div")
    assert "R1 in out 1k" in txt and txt.rstrip().endswith(".end")


def test_exportar_spice_no_revienta_con_un_circuito_sin_piezas(core):
    from academic_core.domain.circuits.circuit import Circuit
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", Circuit("vacío"))
    txt = core.engineering.spice_netlist("P", "vacío")
    assert txt.rstrip().endswith(".end")


def test_importar_spice_crea_un_circuito_del_proyecto(core):
    core.engineering.create_project("P")
    nombre, informe = core.engineering.importar_spice("P", _DIVISOR)
    assert nombre == "divisor"                       # el título del netlist manda
    assert nombre in core.engineering.repo.circuits_of("P")
    c = core.engineering.repo.load_circuit("P", "divisor")
    assert {x.ref for x in c.components} == {"V1", "R1", "R2"}
    assert not informe.ignoradas


def test_importar_spice_desambigua_el_nombre_si_ya_existe(core):
    core.engineering.create_project("P")
    core.engineering.importar_spice("P", _DIVISOR)
    nombre, _inf = core.engineering.importar_spice("P", _DIVISOR)
    assert nombre == "divisor (2)"
    assert {"divisor", "divisor (2)"} <= set(core.engineering.repo.circuits_of("P"))


def test_importar_spice_anota_lo_que_no_trae(core):
    core.engineering.create_project("P")
    _nombre, informe = core.engineering.importar_spice(
        "P", "* t\n.INCLUDE otro.cir\nR1 a b 1k\n.end\n")
    assert any("seguridad" in motivo for _linea, motivo in informe.ignoradas)


def test_ida_y_vuelta_por_el_servicio(core):
    core.engineering.create_project("P")
    nombre, _inf = core.engineering.importar_spice("P", _DIVISOR)
    txt = core.engineering.spice_netlist("P", nombre)
    nombre2, _inf2 = core.engineering.importar_spice("P", txt)   # el exportado vuelve a entrar
    c2 = core.engineering.repo.load_circuit("P", nombre2)
    assert {x.ref for x in c2.components} == {"V1", "R1", "R2"}


# ---------------------------------------------------------------------------
# Diálogo de importación (se prueba sin exec)
# ---------------------------------------------------------------------------

def test_el_dialogo_da_nombre_y_texto(qtbot):
    from academic_core.ui.spice import SpiceImportDialog
    dlg = SpiceImportDialog(None, nombre="propuesto")
    qtbot.addWidget(dlg)
    dlg.name.setText("mío")
    dlg.text.setPlainText(_DIVISOR)
    assert dlg.datos() == ("mío", _DIVISOR)


def test_el_dialogo_pega_del_portapapeles(qtbot):
    from PySide6.QtWidgets import QApplication
    from academic_core.ui.spice import SpiceImportDialog
    QApplication.clipboard().setText(_DIVISOR)
    dlg = SpiceImportDialog(None)
    qtbot.addWidget(dlg)
    dlg.btn_paste.click()
    assert dlg.datos()[1] == _DIVISOR


# ---------------------------------------------------------------------------
# El panel: el botón importa y deja elegido el circuito nuevo
# ---------------------------------------------------------------------------

def test_el_panel_importa_y_selecciona_el_circuito(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    avisos = []

    class _Falso:
        def __init__(self, *a, **k):
            pass

        def exec(self):
            return 1

        def datos(self):
            # sin título en el netlist: manda el nombre que se haya escrito
            return "traído", "* s\nR1 a b 1k\n.end\n"

    monkeypatch.setattr("academic_core.ui.circuits.SpiceImportDialog", _Falso)
    monkeypatch.setattr("academic_core.ui.circuits.information",
                        lambda *a, **k: avisos.append((a, k)))
    monkeypatch.setattr("academic_core.ui.circuits.show_ui_error",
                        lambda *a, **k: pytest.fail("no debía fallar"))
    panel._importar_spice()
    assert panel.circuit_name == "traído"
    assert "traído" in core.engineering.repo.circuits_of("P")
    assert avisos and "traído" in avisos[0][0][2]


def test_el_boton_importar_pide_proyecto(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    assert panel.btn_import_spice.isEnabled()
    panel.project = None
    panel._sync_actions()
    assert not panel.btn_import_spice.isEnabled()


def test_el_panel_pasa_el_spice_a_salidas(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    abierto = {}

    class _Falso:
        def __init__(self, parent, textos, *, exportar=None):
            abierto.update(textos)
            abierto["_exportar"] = exportar

        def exec(self):
            return 0

    monkeypatch.setattr("academic_core.ui.circuits.OutputsDialog", _Falso)
    panel._outputs()
    assert "R1 in out 1k" in abierto["spice"]
    assert abierto["spice"].rstrip().endswith(".end")


# ---------------------------------------------------------------------------
# CI-5 cierre: el porqué de lo no traído llega a la persona (B.6)
# ---------------------------------------------------------------------------

def test_el_panel_ensena_el_porque_de_lo_no_traido(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    avisos = []

    class _Falso:
        def __init__(self, *a, **k):
            pass

        def exec(self):
            return 1

        def datos(self):
            return "con huecos", ("con huecos\n.include x.lib\nV1 1 gnd DC 1\n"
                                  "R1 1 0 1M\n.end\n")

    monkeypatch.setattr("academic_core.ui.circuits.SpiceImportDialog", _Falso)
    monkeypatch.setattr("academic_core.ui.circuits.information",
                        lambda *a, **k: avisos.append(a))
    monkeypatch.setattr("academic_core.ui.circuits.show_ui_error",
                        lambda *a, **k: pytest.fail("no debía fallar"))
    panel._importar_spice()
    texto = avisos[0][2]
    assert "seguridad" in texto          # por qué no se trajo el .include
    assert "MILI" in texto and "tierra" in texto


def test_el_netlist_exportado_avisa_dentro_de_lo_que_no_reproduce(core):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("con op-amp")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "n"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "n", "2": "out"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", c)
    texto = core.engineering.spice_netlist("P", "con op-amp")
    lineas = texto.splitlines()
    assert lineas[0].startswith("* con op-amp")
    assert lineas[1].startswith("* AVISO: O1") and "no es el mismo circuito" in lineas[1]
    # el aviso es comentario: el netlist sigue siendo SPICE legible
    c2, inf = __import__("academic_core.domain.circuits.circuits.spice",
                         fromlist=["parse_spice"]).parse_spice(texto)
    assert not inf.ignoradas and len(c2.components) == 3
