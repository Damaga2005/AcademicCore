# SPDX-License-Identifier: MIT
"""CI-16 A7: las gráficas de Circuitos llevan, además de la tabla de datos (CI-7 ola 16), un
**resumen verbal** en su descripción accesible: qué se representa, cuántas curvas y, por curva,
puntos, recorrido de x, valores mínimo y máximo y dónde está el máximo.

El oráculo de las cifras se calcula aquí aparte (`min`/`max` de Python sobre los mismos datos);
las curvas grandes, que el widget diezma, deben dar el mismo resumen por el atajo del diezmado
que por el camino general. Antes de este cambio la descripción estaba vacía.

Qué **no** cubre: cómo lo lee un lector de pantalla real (A16) ni si el resumen es «suficiente»
para entender la gráfica (es un resumen: la tabla de datos da todos los valores).
"""

from __future__ import annotations

import math
import os
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.ui.plot import Curva, Ejes, PlotWidget, resumen_verbal

EJES = Ejes(etiqueta_x="tiempo", etiqueta_izq="tensión", unidad_x="s", unidad_izq="V")


def _parabola(n=101):
    return tuple((Decimal(i) / Decimal(n - 1), Decimal(i * (n - 1 - i)) / Decimal((n - 1) ** 2 // 4))
                 for i in range(n))


def test_el_resumen_dice_las_cifras_de_la_curva():
    pts = _parabola()
    texto = resumen_verbal(EJES, (Curva("v(out)", pts),))
    ys = [float(y) for _x, y in pts]
    x_del_max = float(pts[ys.index(max(ys))][0])
    assert texto.startswith("Gráfica de tensión frente a tiempo: 1 curva.")
    assert "«v(out)»: 101 puntos" in texto
    assert "tiempo de 0 s a 1 s" in texto
    assert f"entre {min(ys):.4g} V y {max(ys):.4g} V" in texto
    assert f"máximo en tiempo = {x_del_max:.4g}".replace(".", ",") in texto


def test_vacias_no_finitas_y_muchas_curvas():
    raras = (Curva("vacía"),
             Curva("con huecos", ((Decimal(0), Decimal(1)), (Decimal(1), Decimal("NaN")),
                                  (Decimal(2), Decimal(3))),))
    texto = resumen_verbal(EJES, raras)
    assert "«vacía»: sin puntos que dibujar." in texto
    assert "«con huecos»: 2 puntos" in texto and "1 puntos sin valor" in texto
    muchas = tuple(Curva(f"c{i}", ((Decimal(0), Decimal(i)),)) for i in range(9))
    texto = resumen_verbal(EJES, muchas)
    assert "9 curvas" in texto and "Y 3 curvas más" in texto and "«c6»" not in texto
    assert resumen_verbal(EJES, ()) == "Gráfica de tensión frente a tiempo, sin curvas."


def test_el_widget_lo_pone_en_su_descripcion_y_lo_renueva(qtbot):
    g = PlotWidget()
    qtbot.addWidget(g)
    assert g.accessibleDescription() == ""
    g.fijar(EJES, (Curva("v(out)", _parabola()),))
    primera = g.accessibleDescription()
    assert "«v(out)»: 101 puntos" in primera
    g.fijar(EJES, (Curva("otra", _parabola(11)),))
    assert "«otra»: 11 puntos" in g.accessibleDescription() and "v(out)" not in \
        g.accessibleDescription()


def test_una_curva_diezmada_da_el_mismo_resumen_que_sin_diezmar(qtbot):
    n = 50_000
    pts = tuple((Decimal(i) / Decimal(n), Decimal(repr(math.sin(i * 0.001)))) for i in range(n))
    g = PlotWidget()
    qtbot.addWidget(g)
    g.fijar(EJES, (Curva("s", pts),))
    assert g._piramides                                   # se diezma: va por el atajo
    assert g.accessibleDescription() == resumen_verbal(EJES, (Curva("s", pts),))


@pytest.mark.parametrize("vista", ["bode"])
def test_una_vista_real_de_circuitos_lo_lleva(qtbot, vista):
    from academic_core.domain.circuits.lab.model import BodeData, BodePointData
    from academic_core.ui.bode import BodePlot
    w = BodePlot()
    qtbot.addWidget(w)
    w.fijar(BodeData((BodePointData(Decimal(10), Decimal(0), Decimal(0), Decimal(0)),
                      BodePointData(Decimal(100), Decimal(-3), Decimal("0.05"), Decimal("0.05")),
                      BodePointData(Decimal(1000), Decimal(-23), Decimal("0.5"), Decimal("0.5"))),
                     Decimal(80), Decimal(2000), Decimal(-3), "prueba"))
    texto = w.grafica.accessibleDescription()
    assert "3 curvas" in texto and "3 puntos" in texto and "−23" in texto, texto
