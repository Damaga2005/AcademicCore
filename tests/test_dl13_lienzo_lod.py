"""DL-13 (R4): dibujo simplificado del lienzo con caché de trayectos.

Con miles de elementos a la vista (menos de ``LOD_PX`` píxeles por celda) los cables y las
cajas se dibujan desde trayectos en celdas guardados en caché, con una transformación. Lo
que hay que comprobar es que la caché **nunca queda vieja**: tras cada clase de cambio
(mover con deshacer, arrastre parcial, valores en vivo, selección, resaltado, cable bajo el
ratón, otro diseño) la imagen con caché es idéntica, píxel a píxel, a la de la misma vista
con la caché borrada. Y que los colores siguen diciendo lo mismo que en el dibujo detallado
(selección, valores en vivo).

No prueba: que el dibujo simplificado sea igual al de antes del cambio (no lo es: antes
cada caja y cada cable se trazaban en píxeles; ahora en celdas con transformación), ni el
aspecto en pantallas reales.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor

from academic_core.application.digital_design import DigitalDesign
from academic_core.ui.digital_editor import LOD_PX, DigitalEditorView


def _cadena(n: int = 40) -> DigitalDesign:
    d = DigitalDesign("cadena")
    prev = a = d.add_input(0, 0)
    for k in range(n):
        g = d.add_gate("NOT", 6 * (k % 10) + 4, 6 * (k // 10))
        d.connect(prev, g, 0)
        prev = g
    o = d.add_output(66, 0)
    d.connect(prev, o, 0)
    d.primera = a
    return d


@pytest.fixture
def vista(qtbot):
    d = _cadena()
    v = DigitalEditorView(d)
    qtbot.addWidget(v)
    v.resize(500, 300)
    v.show_minimap = False
    v.vp.zoom = 0.2
    v.vp.pan_x, v.vp.pan_y = 10.0, 10.0
    v.show()
    assert v.vp.unit() < LOD_PX
    return v


def _img(v):
    return v.grab().toImage()


def _igual_sin_cache(v):
    con = _img(v)
    assert v.simplificado
    v._cache_lod = None
    sin = _img(v)
    assert con == sin, "la caché del dibujo simplificado quedó vieja"
    return con


def _tiene(img, color: QColor) -> bool:
    c = color.rgb()
    return any(img.pixel(x, y) == c for x in range(0, img.width(), 1)
               for y in range(0, img.height(), 2))


def test_desplazar_reutiliza_la_cache(vista):
    _img(vista)
    cache = vista._cache_lod
    vista.vp.pan_x += 7
    _igual_sin_cache(vista)
    vista._cache_lod = cache
    _img(vista)
    assert vista._cache_lod is cache and vista._cache_lod["grupos"] is cache["grupos"]


def test_mover_con_deshacer_rehace_la_cache(vista):
    antes = _img(vista)
    g = next(i for i, e in vista.design.elements.items() if e["type"] == "NOT")
    vista._do("Mover", vista.design.move, g, 30, 40)
    despues = _igual_sin_cache(vista)
    assert despues != antes


def test_arrastre_parcial_rehace_la_cache(vista):
    _img(vista)
    g = next(i for i, e in vista.design.elements.items() if e["type"] == "NOT")
    vista.design.move(g, 20, 44)
    vista._geom_parcial([g])
    _igual_sin_cache(vista)


def test_valores_en_vivo_cambian_los_colores(vista):
    accent = vista.palette().highlight().color()
    vista.set_live(True)
    antes = _igual_sin_cache(vista)
    vista.toggle_input(vista.design.primera)
    despues = _igual_sin_cache(vista)
    assert antes != despues
    assert _tiene(despues, accent)       # los cables a 1 en el color de acento


def test_seleccion_resaltado_y_raton(vista):
    accent = vista.palette().highlight().color()
    assert not _tiene(_img(vista), accent)
    g = next(i for i, e in vista.design.elements.items() if e["type"] == "NOT")
    vista.select([g])
    assert _tiene(_igual_sin_cache(vista), accent)
    vista.select([])
    vista.resaltados = frozenset(vista.design.elements)
    _igual_sin_cache(vista)
    vista.resaltados = frozenset()
    vista._hover_net = g
    _igual_sin_cache(vista)


def test_otro_diseno(vista):
    _img(vista)
    vista.set_design(_cadena(7))
    vista.vp.zoom = 0.2
    _igual_sin_cache(vista)
    assert vista.painted == 9
