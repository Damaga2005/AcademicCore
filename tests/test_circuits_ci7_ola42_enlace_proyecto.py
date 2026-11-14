# SPDX-License-Identifier: MIT
"""CI-7 ola 42 (§8.9.3): enlace de las trazas de la simulación con el **editor
de esquemas del proyecto** y de la curva I-V con ese editor.

Oráculos (no son el código probado): la red de cada sonda la fija aquí el nodo
que se elige para la corrida (``vout`` mide ``out``); el pin que se pulsa se
busca en el circuito por su referencia (``R1.2`` está en ``out``, ``R1.1`` en
``in``) y se pulsa con un clic de ratón real (QTest). Los casos que **no** deben
enlazar (corrida de demostración, otro circuito, circuito editado, subhoja) se
construyen aquí y se exige que no marquen nada.
"""

from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _rc(nombre="rc", r="1 kohm"):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _paginas(qtbot, core, *circuitos):
    from academic_core.ui.circuits import EngineeringPanel
    from academic_core.ui.enlace_proyecto import EnlaceProyecto
    from academic_core.ui.simulation import SimulationPanel
    core.engineering.create_project("P")
    for c in circuitos or (_rc(),):
        core.engineering.repo.save_circuit("P", c)
    ing = EngineeringPanel(core)
    qtbot.addWidget(ing)
    ing.resize(1300, 800)
    ing.show()
    ing.refresh_projects()
    ing.projects.setCurrentRow(0)
    ing.circuits.setCurrentRow(0)
    sim = SimulationPanel(core)
    qtbot.addWidget(sim)
    sim.resize(1200, 900)
    enlace = EnlaceProyecto(sim, ing)
    return ing, sim, enlace


def _corre(sim, core, nombre="rc", nodo="out"):
    circuito = core.engineering.repo.load_circuit("P", nombre)
    sim._on_result(sim._execute("TRANSIENT", "t_stop=0.005 s",
                                (circuito, nodo, "V1", ("P", nombre)), (None, False)))


def _clic_pin(qtbot, lienzo, ref, pin):
    from academic_core.application import schematic as S
    comp = next(c for c in lienzo.circuit.components if c.ref == ref)
    gx, gy = S.pin_positions(comp, lienzo.layout[ref])[pin]
    qtbot.mouseClick(lienzo, Qt.MouseButton.LeftButton, pos=lienzo.to_px(gx, gy).toPoint())
    return comp.pins[pin]


def test_editor_a_trazas_y_trazas_a_editor(qtbot, core):
    ing, sim, _e = _paginas(qtbot, core)
    _corre(sim, core)
    assert sim._redes_ultima.get("vout") == "out"
    lienzo = ing.schematic.canvas
    n_comp = len(lienzo.circuit.components)
    # editor → simulación: clic real en R1.2 (red «out»)
    red = _clic_pin(qtbot, lienzo, "R1", "2")
    assert red == "out" and lienzo.red_resaltada == "out"
    nombres = [c.nombre for c in sim.scope.grafica.curvas]
    assert sim.scope.grafica.curva_resaltada == nombres.index("vout")
    assert sim.esquema_red.red_resaltada == "out"
    assert "sondas vout" in ing.schematic.enlace.text()
    # el clic no ha editado nada
    assert len(lienzo.circuit.components) == n_comp
    assert core.engineering.repo.load_circuit("P", "rc").to_netlist() == _rc().to_netlist()
    # R1.1 está en «in»: ninguna sonda de la corrida la mide
    assert _clic_pin(qtbot, lienzo, "R1", "1") == "in"
    assert lienzo.red_resaltada == "in" and sim.scope.grafica.curva_resaltada is None
    assert "ninguna traza" in ing.schematic.enlace.text()
    # simulación → editor: clic en la traza vout
    lienzo.resalta_red(None)
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada == "out"
    assert "marcada desde la simulación" in ing.schematic.enlace.text()
    # el esquema de la propia página de simulación también manda al editor
    sim._esquema_a_traza("in")
    assert lienzo.red_resaltada == "in"
    sim._esquema_a_traza(None)
    assert lienzo.red_resaltada is None


def test_clic_en_el_vacio_quita_la_marca_y_en_un_cuerpo_no_cambia(qtbot, core):
    ing, sim, _e = _paginas(qtbot, core)
    _corre(sim, core)
    lienzo = ing.schematic.canvas
    recibidas = []
    lienzo.red_elegida.connect(recibidas.append)
    _clic_pin(qtbot, lienzo, "R1", "2")
    assert recibidas == ["out"]
    # el cuerpo de C1: no es un pin ni un cable, no se anuncia nada
    x, y, _r = lienzo.layout["C1"]
    assert lienzo._component_at(lienzo.to_px(x, y)) == "C1" and lienzo._pin_at(lienzo.to_px(x, y)) is None
    qtbot.mouseClick(lienzo, Qt.MouseButton.LeftButton, pos=lienzo.to_px(x, y).toPoint())
    assert recibidas == ["out"] and lienzo.red_resaltada == "out"
    # un punto vacío (ni pin, ni cable, ni pieza), buscado en una rejilla
    from PySide6.QtCore import QPointF
    vacio = next(QPointF(x, y) for x in range(5, lienzo.width(), 15) for y in range(5, lienzo.height(), 15)
                 if lienzo.red_en(QPointF(x, y)) is None and lienzo._component_at(QPointF(x, y)) is None)
    qtbot.mouseClick(lienzo, Qt.MouseButton.LeftButton, pos=vacio.toPoint())
    assert recibidas[-1] is None and lienzo.red_resaltada is None
    assert sim.scope.grafica.curva_resaltada is None


def test_un_circuito_editado_no_se_enlaza(qtbot, core):
    ing, sim, _e = _paginas(qtbot, core)
    _corre(sim, core)
    lienzo = ing.schematic.canvas
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada == "out"
    # se edita el circuito (R1 pasa a 2 kΩ) y el editor lo vuelve a leer
    core.engineering.repo.save_circuit("P", _rc(r="2 kohm"))
    ing._refresh_detail(keep_view=True)
    assert lienzo.red_resaltada is None                  # la marca vieja se quita
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada is None
    assert "ha cambiado" in ing.schematic.enlace.text()
    _clic_pin(qtbot, lienzo, "R1", "2")
    assert lienzo.red_resaltada is None and "ha cambiado" in ing.schematic.enlace.text()
    assert sim.scope.grafica.curva_resaltada is None
    # volver a simular lo enlaza otra vez
    _corre(sim, core)
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada == "out"


def test_corrida_de_demostracion_u_otro_circuito_no_se_enlazan(qtbot, core):
    ing, sim, _e = _paginas(qtbot, core, _rc("rc"), _rc("otro"))
    lienzo = ing.schematic.canvas
    abierto = ing.circuit_name
    cerrado = "otro" if abierto == "rc" else "rc"
    # demostración: el RC de ejemplo tiene también «out», pero no es este circuito
    sim._on_result(sim._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada is None and "demostración" in ing.schematic.enlace.text()
    # una corrida del otro circuito del proyecto (misma netlist salvo el nombre)
    _corre(sim, core, cerrado)
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada is None and "el editor muestra" in ing.schematic.enlace.text()
    _clic_pin(qtbot, lienzo, "R1", "2")
    assert sim.scope.grafica.curva_resaltada is None
    _corre(sim, core, abierto)
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada == "out"


def test_la_ventana_principal_une_las_dos_paginas(qtbot, core):
    from academic_core.ui.main_window import AcademicMainWindow
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    assert win.enlace_proyecto.sim is win.simulation_panel
    assert win.enlace_proyecto.ing is win.engineering_panel
    assert win.engineering_panel.schematic.canvas.elige_red


def test_motivo_sin_enlace():
    from academic_core.domain.circuits.circuits.enlace_esquema import motivo_sin_enlace
    corrida = ("P", "rc", "NET")
    assert motivo_sin_enlace(corrida, ("P", "rc", (), "NET")) is None
    assert "demostración" in motivo_sin_enlace(None, ("P", "rc", (), "NET"))
    assert "ningún circuito" in motivo_sin_enlace(corrida, (None, None, (), None))
    assert "ningún circuito" in motivo_sin_enlace(corrida, None)
    assert "el editor muestra «P · x»" in motivo_sin_enlace(corrida, ("P", "x", (), "NET"))
    assert "el editor muestra «Q · rc»" in motivo_sin_enlace(corrida, ("Q", "rc", (), "NET"))
    assert "subhoja" in motivo_sin_enlace(corrida, ("P", "rc", ("H1",), "NET"))
    assert "ha cambiado" in motivo_sin_enlace(corrida, ("P", "rc", (), "NET2"))
    assert "ha cambiado" in motivo_sin_enlace(("P", "rc", None), ("P", "rc", (), None))


# ── la curva I-V ─────────────────────────────────────────────────────────────


def _diodo():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("car")
    c.add(Component("I1", "I", q("1 mA"), {"+": "a", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("V2", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "in", "2": "a"}, {}, {"x": 20, "y": 0}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1.0"), "Vt": q("0.025852 V")},
                    {"x": 30, "y": 0}))
    return c


def test_curva_iv_marca_el_puerto_en_el_editor(qtbot, core, monkeypatch):
    import academic_core.ui.dialogs as dialogos
    from academic_core.ui.iv import IvDialog
    ing, _sim, _e = _paginas(qtbot, core, _diodo())
    lienzo = ing.schematic.canvas
    monkeypatch.setattr(dialogos, "prompt_form", lambda *a, **k: {
        "entrada": "I1", "salida": "a", "valores": "0;0.001;0.002;0.003", "vgamma": "0.7"})
    abiertos = []
    monkeypatch.setattr(IvDialog, "exec", lambda self: abiertos.append(self) or 0)
    ing._curva_i_v()
    dlg = abiertos[-1]
    qtbot.addWidget(dlg)
    nombres = [c.nombre for c in dlg.grafica.grafica.curvas]
    assert "característica" in nombres and "recta de carga" in nombres
    dlg.grafica.grafica.curva_elegida.emit(nombres.index("recta de carga"), "recta de carga")
    assert lienzo.red_resaltada == "a"
    assert "red «a» (puerto a–0) marcada" in dlg.etiqueta_enlace.text()
    lienzo.resalta_red(None)
    dlg.grafica.grafica.curva_elegida.emit(0, "especificación")
    assert lienzo.red_resaltada is None and "no es del puerto" in dlg.etiqueta_enlace.text()
    # dentro de una subhoja no se marca
    ing._ruta = ["H1"]
    dlg.grafica.grafica.curva_elegida.emit(0, "característica")
    assert lienzo.red_resaltada is None and "subhoja" in dlg.etiqueta_enlace.text()
    ing._ruta = []
    # si el circuito del editor cambia (R2 = 2 kΩ), tampoco
    from dataclasses import replace

    from academic_core.domain.circuits.units import parse_quantity as q
    i = next(k for k, c in enumerate(lienzo.circuit.components) if c.ref == "R2")
    lienzo.circuit.components[i] = replace(lienzo.circuit.components[i], value=q("2 kohm"))
    dlg.grafica.grafica.curva_elegida.emit(0, "característica")
    assert lienzo.red_resaltada is None and "ha cambiado" in dlg.etiqueta_enlace.text()


def test_dialogo_iv_sin_esquema(qtbot):
    from academic_core.ui.iv import IvDialog

    class Vista:
        solucion = None
        detalle = ""
        operacion = ""
    dlg = IvDialog(None, Vista())
    qtbot.addWidget(dlg)
    dlg._traza_a_red(0, "característica")
    assert "no viene de un esquema" in dlg.etiqueta_enlace.text()


def test_nueva_corrida_subhoja_y_demo_tras_el_proyecto(qtbot, core):
    """Una corrida nueva quita la marca del editor; dentro de una subhoja no se
    enlaza; una demostración después de una corrida del proyecto tampoco."""
    ing, sim, _e = _paginas(qtbot, core)
    lienzo = ing.schematic.canvas
    _corre(sim, core)
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada == "out"
    _corre(sim, core)                                   # la misma, otra vez
    assert lienzo.red_resaltada is None
    ing._ruta = ["H1"]
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada is None and "subhoja" in ing.schematic.enlace.text()
    ing._ruta = []
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada == "out"
    sim._on_result(sim._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    sim.scope.curva_elegida.emit("vout")
    assert lienzo.red_resaltada is None and "demostración" in ing.schematic.enlace.text()
