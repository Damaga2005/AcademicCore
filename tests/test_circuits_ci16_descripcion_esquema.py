# SPDX-License-Identifier: MIT
"""CI-16 A6 (§17.7): la descripción textual del esquema y el netlist legible.

Qué comprueba:
- `editor_ayudas.describe_esquema` da, en frases, el resumen (componentes y nodos), cada
  componente (`describe_componente`, en el orden de Tab) y las conexiones por nodo, y dice qué
  conexión está suelta. El texto esperado del divisor está escrito **a mano**;
- en circuitos generados al azar con todos los tipos de pieza, cada pin sale **una vez** en las
  conexiones, bajo su nodo, y cada nodo y cada componente salen (propiedad, no ejemplo);
- con más de `MAX_DESCRIPCION_PIEZAS` piezas solo da el resumen y remite a «Netlist»;
- sin selección, el lienzo lee la descripción del esquema seguida de la ayuda
  (`QAccessible…text(Description)`), y se actualiza al editar el circuito;
- la vista «Netlist» se recorre con el **cursor de teclado** (antes, como todo `QTextEdit` de solo
  lectura, solo se seleccionaba con el ratón: con el código anterior falla
  `test_el_netlist_se_recorre_con_el_teclado`).

Qué **no** demuestra:
- que un lector de pantalla real lea bien esta descripción, ni que su longitud sea cómoda (A16);
- el texto de los bloques jerárquicos por dentro: un bloque `X` se describe como una pieza;
- el netlist en sí es SPICE: legible para quien lo conoce, no una explicación.
"""

from __future__ import annotations

import os
import random
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import (
    COMPONENT_PINS,
    Circuit,
    Component,
)
from academic_core.domain.circuits.circuits import editor_ayudas as EA
from academic_core.domain.circuits.units import parse_quantity as q


def _divisor() -> Circuit:
    c = Circuit("divisor")
    c.add(Component("V1", "V", q("10 V"), {"+": "in", "-": "0"}, {}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "out", "2": "0"}, {}, {}))
    return c


def test_el_divisor_se_describe_como_se_escribiria_a_mano():
    assert EA.describe_esquema(_divisor()) == (
        "Esquema con 3 componentes y 3 nodos: GND, in, out. "
        "Componentes: Resistencia R2, 1 kΩ, entre out y GND; "
        "Fuente de tensión V1, 10 V, positivo en in, negativo en GND; "
        "Resistencia R1, 1 kΩ, entre in y out. "
        "Conexiones: GND: R2.2, V1 negativo; in: V1 positivo, R1.1; out: R2.1, R1.2.")


def test_una_conexion_suelta_se_dice():
    c = _divisor()
    c.add(Component("R3", "R", q("2 kohm"), {"1": "out", "2": "x"}, {}, {}))
    texto = EA.describe_esquema(c)
    assert "x: solo R3.2 (conexión suelta)" in texto
    assert texto.startswith("Esquema con 4 componentes y 4 nodos: GND, in, out, x.")


def test_esquema_vacio_y_una_sola_pieza():
    assert EA.describe_esquema(Circuit("vacio")) == "Esquema vacío: no tiene componentes."
    c = Circuit("uno")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "a"}, {}, {}))
    assert EA.describe_esquema(c).startswith("Esquema con 1 componente y 1 nodo: a.")


def test_muchas_piezas_solo_resumen():
    c = Circuit("escalera")
    n = EA.MAX_DESCRIPCION_PIEZAS + 1
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}, {}, {}))
    texto = EA.describe_esquema(c)
    assert texto.startswith(f"Esquema con {n} componentes y {n + 1} nodos")
    assert "vista «Netlist»" in texto and "Componentes:" not in texto
    c2 = Circuit("justo")
    for comp in list(c.components)[:EA.MAX_DESCRIPCION_PIEZAS]:
        c2.add(comp)
    assert "Componentes:" in EA.describe_esquema(c2)


_VALOR = {"R": "4.7 kohm", "C": "10 nF", "L": "1 mH", "V": "12 V", "I": "1 mA", "E": "2",
          "G": "1 mS", "H": "1 kohm", "F": "3", "T": "2"}


def _aleatorio(rng: random.Random) -> Circuit:
    c = Circuit("azar")
    redes = ["0"] + [f"n{i}" for i in range(rng.randint(1, 6))]
    tipos = sorted(t for t in COMPONENT_PINS if t not in ("X", "Z"))
    for i in range(rng.randint(1, 12)):
        t = rng.choice(tipos)
        pines = {p: rng.choice(redes) for p in COMPONENT_PINS[t]}
        valor = q(_VALOR[t]) if t in _VALOR else None
        params = {} if valor is not None else {"model": "MOD1"}
        c.add(Component(f"{t}{i + 1}", t, valor, pines, params, {}))
    return c


@pytest.mark.parametrize("semilla", range(40))
def test_cada_pin_sale_una_vez_bajo_su_nodo(semilla):
    c = _aleatorio(random.Random(semilla))
    texto = EA.describe_esquema(c)
    resumen, resto = texto.split(" Componentes: ", 1)
    componentes, conexiones = resto.split(" Conexiones: ", 1)
    assert conexiones.endswith(".")
    por_nodo = {}
    for trozo in conexiones[:-1].split("; "):
        nodo, pines = trozo.split(": ", 1)
        pines = re.sub(r"^solo (.*) \(conexión suelta\)$", r"\1", pines)
        por_nodo[nodo] = pines.split(", ")
    esperado = {}
    for comp in c.components:
        for pin, red in comp.pins.items():
            esperado.setdefault(EA.nombre_red(red), []).append(EA._nombre_pin_leido(comp, pin))
    assert set(por_nodo) == set(esperado)
    for nodo, pines in esperado.items():
        assert sorted(por_nodo[nodo]) == sorted(pines), nodo
    for comp in c.components:
        assert EA.describe_componente(comp) in componentes
    assert f"{len(c.components)} componente" in resumen


def _descripcion(w) -> str:
    from PySide6.QtGui import QAccessible
    return QAccessible.queryAccessibleInterface(w).text(QAccessible.Text.Description)


def test_el_lienzo_sin_seleccion_lee_el_esquema(qtbot, tmp_path):
    from test_circuits_ci16_teclado_lienzo import _panel
    _core, panel = _panel(qtbot, tmp_path)
    canvas = panel.schematic.canvas
    canvas.clear_selection()
    texto = _descripcion(canvas)
    assert texto.startswith(EA.describe_esquema(canvas.circuit))
    assert "Tab" in texto                                   # la ayuda sigue, detrás
    import copy
    nuevo = copy.deepcopy(canvas.circuit)
    nuevo.add(Component("R99", "R", q("2 kohm"), {"1": "zz", "2": "0"}, {}, {}))
    canvas.set_circuit(nuevo)
    assert "R99" in _descripcion(canvas) and "zz: solo R99.1 (conexión suelta)" in _descripcion(canvas)


def test_el_netlist_se_recorre_con_el_teclado(qtbot, tmp_path):
    from PySide6.QtCore import Qt
    from test_circuits_ci16_teclado_lienzo import _panel
    _core, panel = _panel(qtbot, tmp_path)
    panel.btn_view_netlist.click()
    vista = panel.detail
    assert vista.isVisible() and vista.accessibleName() == "Netlist"
    assert vista.toPlainText().count("\n") >= 2
    assert vista.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByKeyboard
    vista.setFocus()
    qtbot.waitUntil(vista.hasFocus)
    vista.moveCursor(vista.textCursor().MoveOperation.Start)
    qtbot.keyClick(vista, Qt.Key.Key_Down)
    assert vista.textCursor().blockNumber() == 1               # la flecha baja una línea
    qtbot.keyClick(vista, Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
    linea = vista.toPlainText().splitlines()[1]
    assert vista.textCursor().selectedText() == linea          # y se selecciona con Mayús
    assert vista.isReadOnly()
