# SPDX-License-Identifier: MIT
"""CI-16 A9: nunca solo color en las gráficas de Circuitos.

`PlotWidget` ya tenía estilos de trazo (continua, discontinua, punteada, puntos), pero los pone
quien llama: dos curvas «continua» solo se distinguían por el color y la gráfica no tenía
leyenda. Ahora, con dos o más curvas, cada una lleva **su nombre junto a su último punto
visible** (etiqueta directa), en su color y sin pisarse con las demás.

Qué **no** cubre: los colores semánticos del lienzo del esquema (§6), la carta de Smith y el
diagrama fasorial (tienen sus propios rótulos) ni si el contraste de cada color basta (A-*).
"""

from __future__ import annotations

import os
from decimal import Decimal
from itertools import pairwise

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.ui.plot import Curva, Ejes, PlotWidget


def _curvas(n=3, puntos=20):
    return tuple(Curva(f"curva {k}", tuple((Decimal(i), Decimal(i * (k + 1))) for i in range(puntos)))
                 for k in range(n))


def _grafica(qtbot, curvas):
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(700, 400)
    g.fijar(Ejes(etiqueta_x="x", etiqueta_izq="y"), curvas)
    return g


def _area(g):
    return 56, 20, g.width() - 16, g.height() - 60


def test_dos_o_mas_curvas_llevan_su_nombre_sin_pisarse(qtbot):
    g = _grafica(qtbot, _curvas(3))
    etiquetas = g.etiquetas_directas(g.trazo(), *_area(g))
    assert sorted(t for t, _p, _c in etiquetas) == ["curva 0", "curva 1", "curva 2"]
    x0, y0, x1, y1 = _area(g)
    ys = sorted(p[1] for _t, p, _c in etiquetas)
    assert all(b - a >= 13 for a, b in pairwise(ys)), ys
    assert all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for _t, p, _c in etiquetas)


def test_las_que_acaban_en_el_mismo_sitio_tambien_se_separan(qtbot):
    iguales = tuple(Curva(f"c{k}", ((Decimal(0), Decimal(0)), (Decimal(1), Decimal(0))))
                    for k in range(4))
    g = _grafica(qtbot, iguales)
    ys = sorted(p[1] for _t, p, _c in g.etiquetas_directas(g.trazo(), *_area(g)))
    assert len(ys) == 4 and all(b - a >= 13 for a, b in pairwise(ys)), ys


def test_una_sola_curva_no_necesita_etiqueta(qtbot):
    g = _grafica(qtbot, _curvas(1))
    assert g.etiquetas_directas(g.trazo(), *_area(g)) == []


def test_las_etiquetas_se_pintan(qtbot, monkeypatch):
    g = _grafica(qtbot, _curvas(2))
    con = g.grab().toImage()
    monkeypatch.setattr(PlotWidget, "etiquetas_directas", lambda *a, **k: [])
    sin = g.grab().toImage()
    distintos = sum(1 for x in range(0, con.width(), 2) for y in range(0, con.height(), 2)
                    if con.pixel(x, y) != sin.pixel(x, y))
    assert distintos > 20, distintos


def test_una_vista_real_de_circuitos_rotula_sus_curvas(qtbot):
    from academic_core.domain.circuits.lab.model import BodeData, BodePointData
    from academic_core.ui.bode import BodePlot
    w = BodePlot()
    qtbot.addWidget(w)
    w.resize(800, 450)
    w.fijar(BodeData((BodePointData(Decimal(10), Decimal(0), Decimal(0), Decimal(0)),
                      BodePointData(Decimal(100), Decimal(-3), Decimal("0.05"), Decimal("0.05")),
                      BodePointData(Decimal(1000), Decimal(-23), Decimal("0.5"), Decimal("0.5"))),
                     Decimal(80), Decimal(2000), Decimal(-3), "prueba"))
    g = w.grafica
    nombres = {t for t, _p, _c in g.etiquetas_directas(g.trazo(), *_area(g))}
    assert {"magnitud", "fase"} <= nombres, nombres
