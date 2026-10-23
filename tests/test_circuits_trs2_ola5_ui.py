# SPDX-License-Identifier: MIT
"""TR-S-2 ola 5: render del diagrama de bloques / grafo de flujo de señal e
integración con la vista del transformado (``ui/bloques.py`` +
``ui/schematic.py``).

El dominio ya deriva el grafo de flujo de señal (ola 1) y su función de
transferencia (ola 2); esta ola es el dibujo: ``dispone_nodos`` decide las
posiciones (determinista, por niveles) y ``pinta_diagrama_bloques`` /
``BloquesView`` lo pintan. La ``TransformPage`` gana un botón opcional
«Vista de bloques» que no rompe nada si el transformado no es soportado.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import diagrama_bloques as db
from academic_core.domain.engineering.units import parse_quantity as q
from academic_core.ui.bloques import (
    BloquesView, dispone_nodos, niveles_de, pinta_diagrama_bloques,
)


# ---------------------------------------------------------------------------
# Circuito y diagrama de partida
# ---------------------------------------------------------------------------

def rc():
    """V1 + R1 + C1: el caso mínimo que el transformado soporta."""
    c = Circuit("rc")
    c.add(Component("V1", "V", q("12 V"), {"+": "i", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


def diagrama():
    return db.construye_bloques(rc(), {}, entrada="i", salida="o")


def nudos(d):
    return {n.id for n in d.nodos}


# ---------------------------------------------------------------------------
# disposición (puro)
# ---------------------------------------------------------------------------

def test_dispone_nodos_devuelve_posicion_para_cada_nudo():
    d = diagrama()
    pos = dispone_nodos(d, QRectF(0, 0, 400, 300))
    assert set(pos) == nudos(d)
    assert all(isinstance(x, float) and isinstance(y, float)
               for x, y in pos.values())


def test_dispone_nodos_acepta_una_tupla_de_rect():
    d = diagrama()
    pos_rect = dispone_nodos(d, QRectF(0, 0, 400, 300))
    pos_tupla = dispone_nodos(d, (0, 0, 400, 300))
    assert pos_rect == pos_tupla


def test_la_entrada_y_la_salida_estan_en_niveles_distintos():
    d = diagrama()
    nivel = niveles_de(d)
    assert set(nivel) == nudos(d)
    assert nivel[d.entrada] != nivel[d.salida]


def test_los_niveles_siguen_las_ramas_de_la_entrada():
    d = diagrama()
    nivel = niveles_de(d)
    # toda rama sale de un nivel <= al de su destino (nunca retrocede en el
    # recorrido directo desde la entrada)
    for r in d.ramas:
        assert nivel[r.destino] <= nivel[r.origen] + 1
    # la entrada va a la izquierda y la salida a su derecha
    pos = dispone_nodos(d, QRectF(0, 0, 400, 300))
    assert pos[d.entrada][0] < pos[d.salida][0]


def test_dispone_nodos_con_un_diagrama_vacio_no_rompe():
    d = db.DiagramaBloques(nodos=(), ramas=(), entrada="", salida="")
    assert dispone_nodos(d, QRectF(0, 0, 100, 100)) == {}
    assert niveles_de(d) == {}


# ---------------------------------------------------------------------------
# pintura
# ---------------------------------------------------------------------------

def _imagen():
    img = QImage(400, 300, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.white)
    return img


def test_pinta_el_diagrama_sobre_una_imagen(qtbot):
    d = diagrama()
    img = _imagen()
    p = QPainter(img)
    pinta_diagrama_bloques(p, d, QRectF(0, 0, 400, 300),
                           resaltados=("o", "i->o"))
    p.end()
    assert not img.isNull()


def test_pinta_con_escala_y_paleta_propias(qtbot):
    d = diagrama()
    img = _imagen()
    p = QPainter(img)
    pinta_diagrama_bloques(
        p, d, QRectF(0, 0, 400, 300), escala=1.6,
        colores={"fondo": "#101010", "nodo": "#22d3ee", "texto": "#ffffff"})
    p.end()
    assert not img.isNull()


def test_pinta_un_diagrama_vacio_o_nulo_no_rompe(qtbot):
    img = _imagen()
    p = QPainter(img)
    pinta_diagrama_bloques(p, None, QRectF(0, 0, 400, 300))
    vacio = db.DiagramaBloques(nodos=(), ramas=(), entrada="", salida="")
    pinta_diagrama_bloques(p, vacio, QRectF(0, 0, 400, 300))
    p.end()
    assert not img.isNull()


def test_bloques_view_pinta_el_diagrama(qtbot):
    v = BloquesView()
    qtbot.addWidget(v)
    v.resize(400, 300)
    v.set_diagrama(diagrama())
    pm = QPixmap(400, 300)
    v.render(pm)
    assert not pm.isNull()
    assert v.diagrama is not None


def test_bloques_view_sin_diagrama_no_rompe(qtbot):
    v = BloquesView()
    qtbot.addWidget(v)
    v.resize(400, 300)
    pm = QPixmap(400, 300)
    v.render(pm)
    assert not pm.isNull()
    assert v.diagrama is None


# ---------------------------------------------------------------------------
# integración con TransformPage
# ---------------------------------------------------------------------------

def _page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    return w


def test_la_pagina_expone_el_boton_de_bloques(qtbot):
    w = _page(qtbot)
    assert hasattr(w, "btn_bloques")
    assert w.btn_bloques.isCheckable()
    assert isinstance(w.bloques, BloquesView)
    # sin circuito no hay nada que derivar: arranca deshabilitado
    assert not w.btn_bloques.isEnabled()


def test_sin_transformado_soportado_el_boton_no_rompe(qtbot):
    w = _page(qtbot)
    w.set_pasos(())                       # sin pasos: no hay transformado
    assert not w.btn_bloques.isEnabled()
    assert w.construye_diagrama_bloques() is None
    w.btn_bloques.setChecked(True)        # programáticamente: debe revertirse
    assert not w.btn_bloques.isChecked()
    assert w.pila.currentWidget() is w.canvas


def test_un_transformado_no_soportado_se_declara(qtbot):
    w = _page(qtbot)
    # un circuito con diodo: el transformado simbólico no lo admite
    from academic_core.domain.engineering.circuits import dibujo as B
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"}))
    w.set_pasos(B.pasos(c, "laplace_simbolico"))
    assert w.construye_diagrama_bloques() is None
    assert not w.btn_bloques.isEnabled()
    w.btn_bloques.setChecked(True)
    assert not w.btn_bloques.isChecked()
    assert w.pila.currentWidget() is w.canvas


def test_con_transformado_el_boton_muestra_la_vista_de_bloques(qtbot):
    from academic_core.domain.engineering.circuits import dibujo as B
    w = _page(qtbot)
    w.set_pasos(B.pasos(rc(), "laplace_simbolico", condiciones={"C1": "3 V"}))
    assert w.btn_bloques.isEnabled()
    assert w.pila.currentWidget() is w.canvas
    w.btn_bloques.setChecked(True)
    assert w.pila.currentWidget() is w.bloques
    assert w.bloques.diagrama is not None
    w.btn_bloques.setChecked(False)
    assert w.pila.currentWidget() is w.canvas
