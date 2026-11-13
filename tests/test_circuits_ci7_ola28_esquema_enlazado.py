# SPDX-License-Identifier: MIT
"""CI-7 ola 28 (§6.6.5 TR-PH-4 y el dibujo de TR-PH-5): el diagrama fasorial
enlazado al esquema.

* Elegir una rama en el esquema resalta sus fasores (V e I) en el diagrama, y
  elegirla en «Rama» la marca en el esquema; sin bucles de señales.
* Tras la corrección del factor de potencia, el esquema enseña el circuito
  corregido con la batería marcada como nueva.
* El esquema de solo lectura no edita: el clic solo elige (``seleccionable``).

Es una prueba de **comportamiento de la vista**; los números del diagrama y de
la corrección tienen sus oráculos en las olas 23, 25 y 27.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.fasorial import diagrama_fasorial
from academic_core.domain.circuits.units import parse_quantity as q
from academic_core.ui.plot import COLORES


def _carga():
    c = Circuit("carga")
    c.add(Component("V1", "V", q("325 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("10 ohm"), {"1": "a", "2": "b"}, {}))
    c.add(Component("L1", "L", q("50 mH"), {"1": "b", "2": "0"}, {}))
    return c


@pytest.fixture
def vista(qtbot):
    from academic_core.ui.fasorial import FasorialPlot
    v = FasorialPlot()
    qtbot.addWidget(v)
    v.resize(700, 600)
    c = _carga()
    v.fijar(diagrama_fasorial(c, "50 Hz"), c)
    return v


def _colores(v, ref):
    return {c.nombre: c.color for c in v.grafica.curvas if f"({ref})" in c.nombre}


def test_el_esquema_enseña_el_circuito_y_la_rama_lista_las_ramas(vista):
    assert vista.esquema.circuit is vista.circuito
    assert vista.esquema.read_only and vista.esquema.seleccionable
    assert [vista.rama.itemText(i) for i in range(vista.rama.count())] == \
        ["(ninguna)", "V1", "R1", "L1"]
    assert vista.resaltada is None
    assert set(_colores(vista, "R1").values()) == {COLORES[0], COLORES[1]}


def test_elegir_en_el_esquema_resalta_los_fasores(vista):
    vista.esquema.selected = "L1"
    assert vista.resaltada == "L1" and vista.rama.currentText() == "L1"
    assert _colores(vista, "L1") == {"V(L1)": COLORES[4],
                                     f"I(L1)×{vista.factor}": COLORES[5]}
    assert set(_colores(vista, "R1").values()) == {COLORES[0], COLORES[1]}
    vista.esquema.clear_selection()
    assert vista.resaltada is None and vista.rama.currentIndex() == 0


def test_elegir_en_rama_marca_el_esquema(vista):
    señales = []
    vista.esquema.selection_changed.connect(señales.append)
    vista.rama.setCurrentText("R1")
    assert vista.esquema.selected_refs == ("R1",) and vista.resaltada == "R1"
    assert len(señales) == 1                     # una sola emisión: sin bucle
    vista.rama.setCurrentIndex(0)
    assert vista.esquema.selected_refs == () and vista.resaltada is None


def test_el_clic_en_el_esquema_elige_sin_editar(vista, qtbot):
    vista.pestanas.setCurrentWidget(vista.esquema)
    vista.show()
    qtbot.waitExposed(vista)
    esquema = vista.esquema
    antes = dict(esquema.layout)
    # el centro de R1 en píxeles, según la propia vista
    x, y, _rot = esquema.layout["R1"]
    centro = esquema.to_px(x, y)
    QTest.mouseClick(esquema, Qt.MouseButton.LeftButton, pos=QPointF(centro).toPoint())
    assert vista.resaltada == "R1"
    QTest.mouseClick(esquema, Qt.MouseButton.LeftButton, pos=QPointF(centro).toPoint())
    assert esquema.layout == antes and esquema.circuit is vista.circuito
    esquema.read_only, esquema.seleccionable = True, False
    esquema.clear_selection()
    QTest.mouseClick(esquema, Qt.MouseButton.LeftButton, pos=QPointF(centro).toPoint())
    assert vista.resaltada is None                # sin «seleccionable», el clic no elige


def test_la_correccion_dibuja_la_bateria_en_el_esquema(vista):
    vista.cos_objetivo.setText("0.95")
    vista.corregir()
    r = vista.correccion
    assert r.verificado
    refs = {c.ref for c in vista.esquema.circuit.components}
    assert r.ref in refs and vista.esquema.highlights == {r.ref: "new"}
    vista.cos_objetivo.setText("abc")
    vista.corregir()
    assert vista.esquema.circuit is vista.circuito and vista.esquema.highlights == {}


def test_un_diagrama_nuevo_limpia_el_resaltado(vista):
    vista.esquema.selected = "R1"
    c = _carga()
    vista.fijar(diagrama_fasorial(c, "60 Hz"), c)
    assert vista.resaltada is None and vista.rama.currentIndex() == 0
    vista.fijar(diagrama_fasorial(c, "60 Hz"))           # sin circuito: esquema vacío
    assert vista.esquema.circuit is None
