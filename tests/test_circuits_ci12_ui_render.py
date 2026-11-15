"""CI-12.2: la vista Control **se pinta** (lo que pytest no cubre solo con el dominio).

Las pruebas de la UI comprueban que lo que muestra el widget es lo que dice el
dominio.  Aquí se comprueba la otra mitad: que el **lienzo dibuja de verdad**
(no una imagen plana), que el dibujo es **determinista** (la misma imagen dos
veces) y que la **geometría** de la página no solapa los controles.

Es la evidencia que no da el dominio: un `pinta_*` que se ejecutara pero no
dibujara nada pasaría las pruebas de dominio y fallaría aquí.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from academic_core.ui.control import ControlPage


@pytest.fixture()
def pagina(qtbot):
    page = ControlPage()
    qtbot.addWidget(page)
    return page


def _render(widget, ancho=320, alto=240):
    """Renderiza un widget y devuelve su imagen.

    El primer render de un widget recién mostrado sale **incompleto** (el
    layout todavía no está asentado): por eso se hace un render de
    calentamiento y se mide el siguiente ✓.
    """
    widget.resize(ancho, alto)
    pixmap = QPixmap(ancho, alto)
    # `QPixmap(w, h)` **no se inicializa**: un widget oculto o que no pinta todo el rectángulo deja memoria
    # sin escribir, y «un lienzo vacío tiene ≤ 2 colores» dependía de lo que hubiera en el montón (pasaba
    # sola y fallaba tras otras pruebas de UI: 15 a 600 colores). Se rellena de blanco antes de pintar.
    pixmap.fill(QColor("white"))
    painter = QPainter(pixmap)
    widget.render(painter, QPoint(0, 0))
    painter.end()
    return pixmap.toImage()


def _colores_distintos(imagen: QImage) -> int:
    colores = set()
    for y in range(0, imagen.height(), 3):
        for x in range(0, imagen.width(), 3):
            colores.add(imagen.pixelColor(x, y).rgba())
    return len(colores)


def _lienzos(pagina):
    return {
        "plano s": pagina.lienzo_s,
        "escalón": pagina.lienzo_escalon,
        "Bode": pagina.lienzo_bode,
        "Nyquist": pagina.lienzo_nyquist,
    }


def test_los_lienzos_clasicos_dibujan(pagina):
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    pagina.set_gain("2")
    for nombre, lienzo in _lienzos(pagina).items():
        imagen = _render(lienzo)
        assert _colores_distintos(imagen) > 3, nombre


def test_el_dibujo_es_determinista(pagina):
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    pagina.set_gain("2")
    for nombre, lienzo in _lienzos(pagina).items():
        _render(lienzo)                       # calentamiento (el primero sale incompleto)
        primera = _render(lienzo)
        segunda = _render(lienzo)
        assert _colores_distintos(primera) == _colores_distintos(segunda), nombre
        # Mismo contenido: los colores muestreados coinciden.
        for y in range(0, primera.height(), 7):
            for x in range(0, primera.width(), 7):
                assert primera.pixelColor(x, y) == segunda.pixelColor(x, y), nombre


def test_el_plano_z_y_el_de_fases_dibujan(pagina):
    pagina.est_metodo.setCurrentIndex(4)               # Clasificación
    pagina.est_metodo.currentIndexChanged.emit(4)
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    imagen = _render(pagina.lienzo_z)
    assert _colores_distintos(imagen) > 3
    imagen = _render(pagina.lienzo_fases)
    assert _colores_distintos(imagen) > 3


def test_el_bode_del_compensador_dibuja(pagina):
    pagina.comp_phi.setText("45")
    pagina.comp_wm.setText("3")
    pagina.comp_wm.editingFinished.emit()
    imagen = _render(pagina.lienzo_comp)
    assert _colores_distintos(imagen) > 3


def test_un_lienzo_sin_datos_no_dibuja_nada(pagina):
    # El lienzo del plano de fases solo se pinta en el método «Clasificación»:
    # antes de eso queda plano.  Es la otra cara de la moneda.
    imagen = _render(pagina.lienzo_fases)
    assert _colores_distintos(imagen) <= 2


def test_los_controles_no_se_solapan(pagina):
    pagina.resize(1100, 800)
    pagina.tabs.setCurrentIndex(0)
    pagina.show()
    pagina.adjustSize()
    assert not _se_solapan(pagina, pagina.num_edit, pagina.den_edit)
    assert not _se_solapan(pagina, pagina.num_edit, pagina.presets)
    assert not _se_solapan(pagina, pagina.lienzo_s, pagina.lienzo_bode)


def _se_solapan(pagina, uno, otro) -> bool:
    """¿Se solapan dos controles hermanos dentro de la página?"""
    if uno.parent() is not otro.parent():
        return False
    uno_rect = QRect(uno.mapTo(pagina, uno.rect().topLeft()),
                     uno.size())
    otro_rect = QRect(otro.mapTo(pagina, otro.rect().topLeft()),
                      otro.size())
    return uno_rect.intersects(otro_rect)
