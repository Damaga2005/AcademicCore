# SPDX-License-Identifier: MIT
"""Ola 53 (§6.9, opcional): «un cruce sin punto no conecta (dibujo opcional con salto)».

Oráculos:

- **Red de puntos**: cada tramo se convierte en los puntos de media rejilla
  que ocupa por dentro (sin extremos); un cruce es un punto que está en el
  interior de un horizontal de una red y de un vertical de otra. Es otra
  forma de verlo, sin intervalos ni barrido.
- **Píxeles**: con el salto, el tramo horizontal tiene un hueco de papel junto
  al cruce; sin él, tinta.

Coordenadas enteras en el oráculo de puntos (las de la rejilla del esquema).
"""

from __future__ import annotations

import os
import random

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.ui.canvas.cruces import cruces  # noqa: E402


def _interior(tramo):
    (x0, y0), (x1, y1) = tramo
    if y0 == y1 and x0 != x1:
        a, b = sorted((x0, x1))
        return "h", {(a + k / 2, y0) for k in range(1, int(2 * (b - a)))}
    if x0 == x1 and y0 != y1:
        a, b = sorted((y0, y1))
        return "v", {(x0, a + k / 2) for k in range(1, int(2 * (b - a)))}
    return None, set()


def _oraculo(redes):
    h, v = {}, {}
    for red, tramos in redes.items():
        for t in tramos:
            tipo, pts = _interior(t)
            for p in pts:
                (h if tipo == "h" else v).setdefault(p, set()).add(red) if tipo else None
    out = set()
    for p, rh in h.items():
        for rv in v.get(p, ()):
            for a in rh:
                if a != rv and p == (round(p[0]), round(p[1])):
                    out.add((p, a, rv))
    return out


def _red_aleatoria(rnd, n_redes, n_tramos, lado=12):
    redes = {}
    for k in range(n_redes):
        tramos = []
        for _ in range(n_tramos):
            x, y = rnd.randint(0, lado), rnd.randint(0, lado)
            if rnd.random() < 0.5:
                tramos.append(((x, y), (rnd.randint(0, lado), y)))
            else:
                tramos.append(((x, y), (x, rnd.randint(0, lado))))
        redes[f"n{k}"] = tramos
    return redes


def test_contra_la_red_de_puntos():
    rnd = random.Random(53)
    for _ in range(600):
        redes = _red_aleatoria(rnd, rnd.randint(1, 5), rnd.randint(1, 6))
        got = {((float(x), float(y)), a, b) for (x, y), a, b in cruces(redes)}
        esperado = {((float(x), float(y)), a, b) for (x, y), a, b in _oraculo(redes)}
        assert got == esperado, redes


@pytest.mark.parametrize(("redes", "n"), [
    ({"a": [((0, 5), (10, 5))], "b": [((5, 0), (5, 10))]}, 1),          # cruce
    ({"a": [((0, 5), (10, 5))], "a2": [((5, 5), (5, 10))]}, 0),         # T: toca en extremo
    ({"a": [((0, 5), (10, 5))], "b": [((10, 0), (10, 10))]}, 0),        # extremo del horizontal
    ({"a": [((0, 5), (10, 5)), ((5, 0), (5, 10))]}, 0),                # misma red
    ({"a": [((0, 5), (10, 5))], "b": [((2, 5), (8, 5))]}, 0),          # paralelos encima
    ({"a": [((10, 5), (0, 5))], "b": [((5, 10), (5, 0))]}, 1),          # al revés
    ({"a": [((0, 0), (0, 0))], "b": [((0, 0), (0, 0))]}, 0),            # tramos nulos
])
def test_casos(redes, n):
    assert len(cruces(redes)) == n


def test_el_horizontal_va_primero():
    assert cruces({"v": [((5, 0), (5, 10))], "h": [((0, 5), (10, 5))]}) == [((5, 5), "h", "v")]


def test_tramo_no_ortogonal_se_rechaza():
    with pytest.raises(ValueError, match="no ortogonal"):
        cruces({"a": [((0, 0), (1, 1))]})


# --- en el lienzo ----------------------------------------------------------

def _vista(qtbot):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    from academic_core.ui.schematic import SchematicView
    c = Circuit("x")
    for ref, red, otra in (("R1", "a", "p"), ("R2", "a", "q"), ("R3", "b", "r"), ("R4", "b", "s")):
        c.add(Component(ref, "R", q("1 kohm"), {"1": red, "2": otra}))
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.set_circuit(c)
    v.layout = {"R1": (-8, 0, 0), "R2": (8, 0, 180), "R3": (0, -8, 90), "R4": (0, 8, 270)}
    v._layout_rev += 1
    v._rebuild_index()
    v.fit()
    return v


def _pinta(v):
    from PySide6.QtGui import QImage
    img = QImage(v.width(), v.height(), QImage.Format.Format_RGB32)
    v.render(img)
    return img


def test_apagado_por_defecto(qtbot):
    v = _vista(qtbot)
    _pinta(v)
    assert v.saltos_en_cruces is False and v.ultimos_saltos == []


def test_el_cruce_lleva_salto_y_hueco(qtbot):
    from academic_core.ui.theme import current_tokens
    from PySide6.QtGui import QColor
    v = _vista(qtbot)
    papel = QColor(current_tokens().card)
    sin = _pinta(v)
    v.set_saltos(True)
    con = _pinta(v)
    assert [(r_h, r_v) for _c, r_h, r_v in v.ultimos_saltos] == [("a", "b")]
    c = v.ultimos_saltos[0][0]
    x, y = int(c.x() + 0.6 * max(3.0, 0.3 * v.u)), int(c.y())
    assert sin.pixelColor(x, y) != papel                   # sin salto: el cable pasa
    assert con.pixelColor(x, y) == papel                   # con salto: hueco
    assert con.pixelColor(int(c.x()), int(c.y() + 0.8 * 0.3 * v.u)) != papel   # el vertical sigue
    v.set_saltos(False)
    _pinta(v)
    assert v.ultimos_saltos == []


def test_la_pagina_lo_aplica_a_sus_lienzos(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    assert not w.chk_saltos.isChecked()
    w.chk_saltos.setChecked(True)
    assert w.canvas.saltos_en_cruces and w.lado.izq.saltos_en_cruces and w.lado.der.saltos_en_cruces


def test_la_exportacion_respeta_la_casilla(qtbot):
    from academic_core.domain.circuits.circuits import dibujo as B
    from academic_core.ui import exporta_pasos as E
    from tests.test_circuits_ci7_ola51_exporta_pasos import rc
    pasos = B.pasos(rc(), "continua")
    for valor in (False, True):
        page = E._pagina(pasos, None, 320, 200, valor)
        qtbot.addWidget(page)
        assert page.canvas.saltos_en_cruces is valor
