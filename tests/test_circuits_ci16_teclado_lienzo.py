# SPDX-License-Identifier: MIT
"""CI-16 A2, A3 y A5 (§17.7): el lienzo del esquema con el teclado y con un lector de pantalla.

* **A5**: cada pieza tiene nombre y descripción legibles
  (`editor_ayudas.describe_componente`): «Resistencia R2, 4,7 kΩ, entre n2 y GND». Al elegirla,
  la descripción accesible del lienzo pasa a ser esa (`QAccessibleInterface.text(Description)`)
  y se emite `DescriptionChanged`.
* **A2**: Tab y Mayús+Tab recorren las piezas en orden topológico
  (`editor_ayudas.orden_topologico`: en anchura por las redes desde GND); pasada la última, el
  foco sale del lienzo (sin trampa de teclado).
* **A3**: la paleta de órdenes («/») cablea por nombre: «conectar R1.2 R2.1», «tierra R2.2».

Qué **no** demuestra: que un lector de pantalla real (NVDA, Orca) lea bien estos textos (fila A16);
que el orden topológico elegido sea el que espera un usuario ciego (es una interpretación de
«orden topológico» documentada en `orden_topologico`); el flujo completo solo con teclado (A1).
"""

from __future__ import annotations

import os
import random

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import COMPONENT_PINS, Circuit, Component
from academic_core.domain.circuits.circuits import editor_ayudas as EA
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

_VALOR = {"R": "4.7 kohm", "C": "10 nF", "L": "1 mH", "V": "12 V", "I": "1 mA", "E": "2",
          "G": "1 mS", "H": "1 kohm", "F": "3", "T": "2"}


def _escalera() -> Circuit:
    c = Circuit("escalera")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}, {}, {}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "in", "2": "n2"}, {}, {}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "n2", "2": "0"}, {}, {}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "n2", "2": "n3"}, {}, {}))
    c.add(Component("R10", "R", q("1 kohm"), {"1": "n3", "2": "0"}, {}, {}))
    return c


# ----------------------------------------------------------------------------------- A5
def test_descripcion_de_libro():
    c = _escalera()
    d = {x.ref: EA.describe_componente(x) for x in c.components}
    assert d["R2"] == "Resistencia R2, 4,7 kΩ, entre n2 y GND"
    assert d["V1"] == "Fuente de tensión V1, 12 V, positivo en in, negativo en GND"


@pytest.mark.parametrize("tipo", sorted(t for t in COMPONENT_PINS if t != "X"))
def test_cada_tipo_tiene_nombre_y_dice_todas_sus_redes(tipo):
    pines = COMPONENT_PINS[tipo]
    redes = {p: f"red{i}" for i, p in enumerate(pines)}
    valor = q(_VALOR[tipo]) if tipo in _VALOR else None
    params = {} if valor is not None else {"model": "MOD1"}
    if tipo == "Z":
        params = {"Z0": "50", "TD": "1n"}
    comp = Component(f"{tipo}1", tipo, valor, redes, params, {})
    texto = EA.describe_componente(comp)
    assert tipo in EA.NOMBRE_TIPO and texto.startswith(EA.NOMBRE_TIPO[tipo] + f" {tipo}1")
    for red in redes.values():
        assert red in texto, (tipo, texto)
    if tipo in EA.NOMBRE_PIN:
        assert set(EA.NOMBRE_PIN[tipo]) == set(pines)          # cada pin con su nombre leído


def test_la_tierra_se_lee_gnd():
    assert EA.nombre_red("0") == "GND" and EA.nombre_red("out") == "out"


# ----------------------------------------------------------------------------------- A2
def test_orden_en_anchura_desde_gnd():
    # GND toca R2, R10, V1 (por referencia natural: R2 < R10 < V1) y deja en cola n2, n3, in;
    # desde n2 quedan R1 y R3 (R1 < R3); n3 e in ya no aportan piezas nuevas
    assert EA.orden_topologico(_escalera()) == ["R2", "R10", "V1", "R1", "R3"]


def test_trozos_sueltos_y_sin_gnd():
    c = Circuit("x")
    c.add(Component("R5", "R", q("1 kohm"), {"1": "a", "2": "b"}, {}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "c", "2": "d"}, {}, {}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "e"}, {}, {}))
    # sin red 0: empieza en la primera red por nombre («a»), y el trozo c–d va después
    assert EA.orden_topologico(c) == ["R5", "R2", "R1"]


def test_cada_pieza_una_vez_en_circuitos_aleatorios():
    rnd = random.Random(16)
    for _ in range(40):
        c = Circuit("al")
        redes = ["0"] + [f"n{i}" for i in range(rnd.randint(1, 8))]
        for i in range(rnd.randint(1, 25)):
            a, b = rnd.sample(redes, 2) if len(redes) > 1 else ("0", "n0")
            c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": a, "2": b}, {}, {}))
        orden = EA.orden_topologico(c)
        assert sorted(orden) == sorted(x.ref for x in c.components)


# ----------------------------------------------------------------------------------- A3
def test_orden_de_cableado():
    c = _escalera()
    c.add(Component("Q1", "Q", None, {"C": "n3", "B": "n2", "E": "0"}, {"model": "QN"}, {}))
    assert EA.orden_conexion(c, "conectar R1.2 R10.1") == ("conectar", ("R1", "2"), ("R10", "1"))
    assert EA.orden_conexion(c, "cable r1.2 a r10.1") == ("conectar", ("R1", "2"), ("R10", "1"))
    assert EA.orden_conexion(c, "unir Q1.base con R3.2") == ("conectar", ("Q1", "B"), ("R3", "2"))
    assert EA.orden_conexion(c, "tierra Q1.colector") == ("tierra", ("Q1", "C"))
    assert EA.orden_conexion(c, "resistencia") is None        # no es de cableado: la paleta normal
    assert EA.orden_conexion(c, "tierra") is None               # «tierra» sola: la herramienta


@pytest.mark.parametrize("texto, motivo", [
    ("conectar R1.3 R2.1", "no tiene el pin «3»"),
    ("conectar R9.1 R2.1", "no hay ninguna pieza «R9»"),
    ("conectar R1 R2.1", "pieza.pin"),
    ("conectar R1.1 r1.1", "mismo pin"),
    ("conectar R1.1", "dos pines"),
    ("tierra R1.1 R2.1", "un pin"),
])
def test_cableado_invalido_dice_por_que(texto, motivo):
    with pytest.raises(EntradaInvalida, match=motivo):
        EA.orden_conexion(_escalera(), texto)


# ----------------------------------------------------------------------------------- UI
def _panel(qtbot, tmp_path):
    from test_ux_engineering import _eng, _with_circuit
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    panel.resize(1300, 850)
    panel.show()
    qtbot.waitExposed(panel)
    return core, panel


def _descripcion(w) -> str:
    from PySide6.QtGui import QAccessible
    return QAccessible.queryAccessibleInterface(w).text(QAccessible.Text.Description)


def test_tab_recorre_las_piezas_y_el_lector_las_describe(qtbot, tmp_path):
    from PySide6.QtCore import Qt
    core, panel = _panel(qtbot, tmp_path)
    canvas = panel.schematic.canvas
    orden = EA.orden_topologico(canvas.circuit)
    assert sorted(orden) == ["R1", "R2", "V1"]
    canvas.setFocus()
    qtbot.waitUntil(canvas.hasFocus)
    ayuda = _descripcion(canvas)
    assert "Tab" in ayuda                                       # sin selección: la ayuda
    vistos = []
    for _ in orden:
        qtbot.keyClick(canvas, Qt.Key.Key_Tab)
        vistos.append(canvas.selected)
        comp = next(c for c in canvas.circuit.components if c.ref.upper() == canvas.selected)
        assert _descripcion(canvas) == EA.describe_componente(comp)
    assert vistos == [r.upper() for r in orden]
    qtbot.keyClick(canvas, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
    assert canvas.selected == orden[-2].upper()                 # Mayús+Tab vuelve atrás
    qtbot.keyClick(canvas, Qt.Key.Key_Tab)
    qtbot.keyClick(canvas, Qt.Key.Key_Tab)                      # pasada la última: sale
    assert canvas.selected is None and not canvas.hasFocus()
    assert _descripcion(canvas) == ayuda


def test_la_descripcion_se_anuncia(qtbot, tmp_path, monkeypatch):
    from PySide6.QtGui import QAccessible
    core, panel = _panel(qtbot, tmp_path)
    canvas = panel.schematic.canvas
    eventos = []
    monkeypatch.setattr(QAccessible, "isActive", staticmethod(lambda: True))
    monkeypatch.setattr(QAccessible, "updateAccessibility",
                        staticmethod(lambda ev: eventos.append((ev.type(), ev.object()))))
    canvas.selected = "R2"
    assert (QAccessible.Event.DescriptionChanged, canvas) in eventos
    assert _descripcion(canvas) == "Resistencia R2, 2 kΩ, entre out y GND"
    canvas._set_selection(type(canvas.selection)(frozenset({"R1", "R2"})))
    assert _descripcion(canvas) == "2 piezas seleccionadas: R1, R2"


def test_la_paleta_cablea_por_nombre(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    core, panel = _panel(qtbot, tmp_path)
    avisos = []
    panel.schematic.canvas.hint.connect(avisos.append)
    eng = core.engineering

    def redes():
        c = eng.repo.load_circuit("Demo", "Divisor")
        return {x.ref: dict(x.pins) for x in c.components}

    antes = redes()
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("conectar R9.1 R2.1", True)))
    panel._paleta_ordenes()
    assert redes() == antes and "no hay ninguna pieza «R9»" in avisos[-1]
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("tierra R1.1", True)))
    panel._paleta_ordenes()
    assert redes()["R1"]["1"] == "0" and avisos[-1] == "R1.1 conectado a GND"
