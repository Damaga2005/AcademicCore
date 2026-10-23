# SPDX-License-Identifier: MIT
"""CI-7: el núcleo de gráficas compartido (§17.5) y el osciloscopio.

La geometría del gráfico es **pura** (sin Qt ✓), así que se puede comprobar
exactamente ✓; el widget pinta, hace zoom/pan y da la **tabla de datos** y las
exportaciones que pide el spec (§17.5 y §17.7 ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.ui.plot import (
    Curva,
    Cursor,
    Ejes,
    PlotWidget,
    layout_plot,
)


def _curva(nombre="V(out)", puntos=((0, 0), (1, 1), (2, 0)), eje="izq"):
    return Curva(nombre=nombre, puntos=tuple((Decimal(str(x)), Decimal(str(y)))
                                           for x, y in puntos), eje=eje)


# --------------------------------------------------------------------------- #
# La geometria pura
# --------------------------------------------------------------------------- #

def test_el_trafo_vacio_si_no_hay_curvas():
    trazo = layout_plot(Ejes(), (), ancho=640, alto=360)
    assert trazo.vacio
    assert trazo.trazos == ()


def test_el_area_de_dibujo_respeta_los_margenes():
    trazo = layout_plot(Ejes(), (_curva(),), ancho=640, alto=360,
                        margenes=(56, 16, 44, 56))
    assert not trazo.vacio
    x0, y0, x1, y1 = trazo.rect
    assert x0 == 56 and y0 == 44
    assert x1 == 640 - 16 and y1 == 360 - 56


def test_el_rango_del_eje_x_es_el_de_los_datos():
    trazo = layout_plot(Ejes(), (_curva(puntos=((0, 0), (2, 5), (4, 1))),))
    assert trazo.eje_x == (Decimal(0), Decimal(4))


def test_los_extremos_fijados_ganan_a_los_datos():
    trazo = layout_plot(Ejes(x_min=Decimal(-1), x_max=Decimal(10)),
                        (_curva(puntos=((0, 0), (4, 5))),))
    assert trazo.eje_x == (Decimal(-1), Decimal(10))


def test_la_curva_se_mapea_a_pixeles_dentro_del_area():
    ancho, alto = 640, 360
    trazo = layout_plot(Ejes(), (_curva(puntos=((0, 0), (10, 10))),),
                        ancho=ancho, alto=alto)
    x0, y0, x1, y1 = trazo.rect
    puntos = trazo.trazos[0]
    assert len(puntos) == 2
    for px, py in puntos:
        assert x0 - 0.001 <= px <= x1 + 0.001
        assert y0 - 0.001 <= py <= y1 + 0.001
    # el primer punto (x minimo, y minimo) cae en la esquina inferior izquierda ✓
    assert puntos[0][0] == pytest.approx(x0)
    assert puntos[0][1] == pytest.approx(y1)


def test_la_escala_logaritmica_no_acepta_valores_negativos():
    # Con escala log, un valor no positivo cae al inicio del eje (no revienta ✓).
    trazo = layout_plot(Ejes(y_log=True),
                        (_curva(puntos=((-1, -5), (1, 10))),))
    assert not trazo.vacio


def test_los_cursores_se_mapean_a_pixeles():
    trazo = layout_plot(Ejes(), (_curva(puntos=((0, 0), (10, 10))),),
                        cursores=(Cursor(Decimal(5), "t1"),))
    x0, _y0, x1, _y1 = trazo.rect
    pix, etiqueta = trazo.cursores[0]
    assert etiqueta == "t1"
    assert x0 < pix < x1


def test_las_marcas_de_los_ejes_son_ordenadas():
    trazo = layout_plot(Ejes(), (_curva(puntos=((0, 0), (10, 10))),))
    pixeles = [p for p, _t in trazo.marcas_x]
    assert pixeles == sorted(pixeles)
    assert len(trazo.marcas_izq) == 5


def test_el_segundo_eje_es_independiente():
    trazo = layout_plot(Ejes(),
                        (_curva(puntos=((0, 0), (1, 1)), eje="izq"),
                         _curva(puntos=((0, 0), (1, 100)), eje="der")),
                        )
    # el eje derecho llega a 100 y el izquierdo a 1 ✓ (no se mezclan ✓).
    assert trazo.eje_der[1] == Decimal(100)
    assert trazo.eje_izq[1] == Decimal(1)


def test_un_estilo_o_eje_desconocido_se_rechaza():
    with pytest.raises(ValueError):
        Curva(nombre="X", puntos=(), eje="centro")
    with pytest.raises(ValueError):
        Curva(nombre="X", puntos=(), estilo="guinda")


# --------------------------------------------------------------------------- #
# El widget
# --------------------------------------------------------------------------- #

@pytest.fixture()
def widget(qtbot):
    w = PlotWidget()
    qtbot.addWidget(w)
    return w


def test_el_widget_pinta_sin_quebrarse(widget):
    widget.fijar(Ejes(etiqueta_x="t"), (_curva(puntos=((0, 0), (1, 5), (2, 0))),))
    widget.resize(320, 200)
    widget.repaint()
    assert widget.trazo().vacio is False


def test_el_zoom_se_acota(widget):
    inicial = widget.zoom
    widget.rueda(1)
    assert widget.zoom > inicial
    for _ in range(80):
        widget.rueda(1)
    assert widget.zoom <= 20.0
    for _ in range(200):
        widget.rueda(-1)
    assert widget.zoom >= 0.05


def test_reiniciar_la_vista_devuelve_el_zoom_inicial(widget):
    widget.rueda(1)
    widget.desplazar(20.0)
    widget.reiniciar_vista()
    assert widget.zoom == 1.0
    assert widget.desplazamiento == 0.0


def test_la_tabla_de_datos_tiene_los_valores(widget):
    widget.fijar(Ejes(), (_curva(puntos=((0, 1), (2, 3))),))
    tabla = widget.tabla_datos()
    assert tabla.rowCount() == 2
    assert tabla.columnCount() == 3
    assert tabla.item(0, 0).text() == "0"
    assert tabla.item(0, 2).text() == "1"
    assert tabla.item(1, 1).text() == "V(out)"


def test_la_exportacion_a_csv_tiene_los_datos(widget):
    widget.fijar(Ejes(), (_curva(puntos=((0, 1), (2, 3))),))
    csv = widget.a_csv()
    lineas = csv.splitlines()
    assert lineas[0] == "x,curva,y"
    assert lineas[1] == "0,V(out),1"
    assert len(lineas) == 3


def test_la_exportacion_a_png_y_svg_devuelven_bytes(widget):
    widget.fijar(Ejes(), (_curva(),))
    widget.resize(240, 160)
    assert widget.a_png()[:4] == b"\x89PNG"
    svg = widget.a_svg()
    assert b"<svg" in svg[:400]


# --------------------------------------------------------------------------- #
# El osciloscopio
# --------------------------------------------------------------------------- #

def test_el_osciloscopio_pinta_los_canales_y_las_medidas(qtbot):
    from academic_core.domain.engineering.lab.model import (
        ScopeChannelData,
        ScopeData,
    )
    from academic_core.ui.scope import ScopePlot

    canal = ScopeChannelData(
        probe_key="out",
        times=(Decimal(0), Decimal("0.001"), Decimal("0.002")),
        raw=(Decimal(0), Decimal(1), Decimal(0)),
        coupled=(Decimal(0), Decimal(1), Decimal(0)),
        y_div=(Decimal(0), Decimal(1), Decimal(0)),
        clipped=(False, False, False),
        unit_label="V")
    datos = ScopeData(channels=(canal,), window=(Decimal(0), Decimal("0.002")),
                      trigger_time=Decimal("0.001"))
    osciloscopio = ScopePlot()
    qtbot.addWidget(osciloscopio)
    osciloscopio.fijar(datos, {"max": Decimal(1), "min": Decimal(0), "puntos": 3})
    assert not osciloscopio.grafica.trazo().vacio
    assert "máximo" in osciloscopio.etiqueta_medidas.text()
    assert "puntos" in osciloscopio.etiqueta_medidas.text()
    # el cursor de disparo ✓
    assert len(osciloscopio.grafica.cursores) == 1
    assert osciloscopio.grafica.cursores[0].etiqueta == "disparo"


def test_el_osciloscopio_sin_canales_no_dibuja(qtbot):
    from academic_core.domain.engineering.lab.model import ScopeData
    from academic_core.ui.scope import ScopePlot

    osciloscopio = ScopePlot()
    qtbot.addWidget(osciloscopio)
    osciloscopio.fijar(ScopeData(channels=(), window=(Decimal(0), Decimal(1))))
    assert osciloscopio.grafica.trazo().vacio


# --------------------------------------------------------------------------- #
# Los colores salen del tema (auditoría 2026-10-23: el gráfico pintaba un
# fondo oscuro fijo también en modo claro)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("modo", ["light", "dark"])
def test_el_grafico_toma_los_colores_del_tema_activo(qtbot, monkeypatch, modo):
    from PySide6.QtGui import QColor, QImage

    from academic_core.ui import theme
    from academic_core.ui.plot import COLORES, color_de

    tokens = theme.LIGHT if modo == "light" else theme.DARK
    monkeypatch.setattr(theme, "current_tokens", lambda: tokens)
    assert color_de(COLORES[0]) == QColor(tokens.series[0])
    assert color_de("card") == QColor(tokens.card)
    assert color_de("#123456") == QColor("#123456")   # un color literal se respeta

    w = PlotWidget()
    qtbot.addWidget(w)
    w.resize(320, 200)
    w.fijar(Ejes(), (_curva(),))
    img = QImage(320, 200, QImage.Format.Format_ARGB32)
    w.render(img)
    assert img.pixelColor(2, 2) == QColor(tokens.card)
