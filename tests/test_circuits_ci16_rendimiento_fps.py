# SPDX-License-Identifier: MIT
"""CI-16 F9 y F10 (§19.3): ≥ 30 fps en el lienzo con 5 000 elementos y en una gráfica de
1 000 000 de puntos, al **desplazar** (y al hacer zoom en la gráfica).

`perf`, **sin pantalla** (`QT_QPA_PLATFORM=offscreen`, pintado ráster por CPU con `grab()` o
`render()`): mide esta máquina en software, **no** la pantalla real. El criterio de F9 que el
usuario decidió el 2026-11-06 (§7.12) es la mediana de 30 cuadros con panorámica en la pantalla
real, en cinco ejecuciones seguidas; aquí se aplica el mismo criterio sin pantalla y, además,
el peor cuadro. La medida en la pantalla real es `test_circuits_ci4_rendimiento.py::
test_pintado_en_pantalla_real` (`external`), que en este entorno se salta.
"""

from __future__ import annotations

import math
import os
import statistics
import time
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.perf

TOPE = 1 / 30


def _rejilla(n, paso=6):
    c = Circuit("big")
    val = q("1 kohm")
    cols = int(n ** 0.5) + 1
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", val,
                        {"1": f"a{i}", "2": f"a{i + 1}" if i % 3 else "0"}, {},
                        {"x": (i % cols) * paso, "y": (i // cols) * paso, "rot": 0}))
    return c


def _panoramica(v, cuadros=30):
    v.grab()
    ts = []
    for k in range(cuadros):
        v.viewport.pan_by(3 if k % 2 else -3, 2 if k % 4 < 2 else -2)
        t0 = time.perf_counter()
        v.grab()
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts), max(ts)


@pytest.mark.parametrize("acerca", [1.0, 4.0], ids=["vista_general", "de_cerca"])
def test_f9_lienzo_de_5000_al_desplazar(qtbot, acerca):
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(1400, 900)
    c = _rejilla(5000)
    assert len(c.components) == 5000
    v.set_circuit(c, fit=True)
    if acerca != 1.0:
        antes = v.viewport.zoom
        v.viewport.zoom_at(acerca, 700, 450)
        assert v.viewport.zoom > antes * 1.5           # el encuadre de cerca se aplica
    medidas = [_panoramica(v) for _ in range(5)]        # cinco ejecuciones seguidas
    for med, peor in medidas:
        print(f"\nF9 5 000 piezas ({'×' + str(acerca)}): mediana {med * 1000:.1f} ms, "
              f"peor {peor * 1000:.1f} ms (tope {TOPE * 1000:.1f} ms)")
    assert all(med < TOPE for med, _p in medidas)
    assert all(peor < TOPE for _m, peor in medidas)


def test_f10_grafica_de_un_millon_de_puntos_zoom_y_desplazamiento(qtbot):
    from PySide6.QtGui import QImage

    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(800, 400)
    n = 10 ** 6
    pts = tuple((D(i) / D(n), D(repr(math.sin(i * 0.001)))) for i in range(n))
    g.fijar(Ejes(), (Curva("s", pts),))
    imagen = QImage(800, 400, QImage.Format.Format_ARGB32)
    g.render(imagen)                                      # arranque en frío: fuera
    ts = []
    for k in range(90):
        if k < 30:
            g.rueda(1)
        elif k < 60:
            g.desplazar(40 if k % 2 else -40)
        else:
            g.rueda(-1)
        t0 = time.perf_counter()
        g.render(imagen)
        ts.append(time.perf_counter() - t0)
    print(f"\nF10 10⁶ puntos: mediana {statistics.median(ts) * 1000:.1f} ms, "
          f"peor {max(ts) * 1000:.1f} ms (tope {TOPE * 1000:.1f} ms)")
    assert max(ts) < TOPE
