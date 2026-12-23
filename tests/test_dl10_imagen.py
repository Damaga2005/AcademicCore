# SPDX-License-Identifier: MIT
"""DL-10: imagen del esquema (SVG, PNG, PDF).

Evidencia:

- **La red se reconstruye solo desde el SVG** (polilíneas, círculos de pin y de salida; sin
  mirar los cables del diseño) y tiene que ser la del diseño: mismo origen para cada pin. Dos
  cables se unen si el extremo de uno cae sobre el otro (una unión); un cruce no los une.
- Las cajas del SVG son las del lienzo y ningún cable atraviesa una caja (salvo para entrar
  en su pin o salir de su salida), comprobado sobre el propio SVG.
- PNG: tamaño = SVG × escala; los píxeles del centro de cada tramo de cable son oscuros y los
  del fondo lejos del dibujo, blancos (el raster dibuja lo que dice el SVG).
- PDF: cabecera, una página y el tamaño de página del dibujo.
- Controles negativos: quitar o mover un cable del SVG cambia la red reconstruida.

Límites: la reconstrucción usa las marcas ``data-*`` para saber qué pin es cada círculo (la
posición de los pines la calcula la misma geometría que el lienzo: se comprueba que el dibujo
la respeta, no que la geometría sea «bonita»). El PNG se comprueba en puntos, no píxel a
píxel contra otro rasterizador.
"""

from __future__ import annotations

import random
import re
import xml.etree.ElementTree as ET
from itertools import pairwise

import pytest

pytest.importorskip("PySide6.QtSvg")

from PySide6.QtGui import QImage

from academic_core.application.digital_design import DigitalDesign
from academic_core.ui import digital_geometria as G
from academic_core.ui.digital_imagen import svg_a_pdf, svg_a_png
from academic_core.ui.digital_svg import ESCALA, esquema_svg

NS = {"s": "http://www.w3.org/2000/svg"}


def _diseno(rng, n_in=3, n_g=6, n_out=2, ffs=False):
    d = DigitalDesign("img")
    fuentes = [d.add_input(0, 4 * k) for k in range(n_in)]
    col = 1
    for k in range(n_g):
        t = rng.choice(["NOT", "AND", "OR", "XOR", "NAND", "NOR"])
        g = d.add_gate(t, 10 * col, 6 * (k % 4))
        if k % 4 == 3:
            col += 1
        n = 1 if t == "NOT" else rng.randint(2, 3)
        if t != "NOT":
            d.set_arity(g, n)
        for p in range(n):
            d.connect(rng.choice(fuentes), g, p)
        fuentes.append(g)
    if ffs:
        f = d.add_gate("DFF", 10 * (col + 1), 0)
        d.connect(fuentes[-1], f, 0)
        d.connect(fuentes[0], f, 1)
        fuentes.append(f)
    for k in range(n_out):
        o = d.add_output(10 * (col + 2), 4 * k)
        d.connect(fuentes[-1 - k], o, 0)
    return d


def _pts(s):
    return [tuple(float(v) for v in p.split(",")) for p in s.split()]


def _sobre(q, a, b, tol=0.01):
    """¿Está q en el tramo ortogonal a-b?"""
    (x, y), (x1, y1), (x2, y2) = q, a, b
    if abs(x1 - x2) < tol:
        return abs(x - x1) < tol and min(y1, y2) - tol <= y <= max(y1, y2) + tol
    if abs(y1 - y2) < tol:
        return abs(y - y1) < tol and min(x1, x2) - tol <= x <= max(x1, x2) + tol
    return False


def reconstruir(svg: str) -> set[tuple[str, str, int]]:
    """Cables (origen, destino, pin) leídos del dibujo."""
    raiz = ET.fromstring(svg)
    cables = [_pts(p.get("points")) for p in raiz.iter("{http://www.w3.org/2000/svg}polyline")]
    pines, salidas = {}, {}
    for c in raiz.iter("{http://www.w3.org/2000/svg}circle"):
        q = (round(float(c.get("cx")), 2), round(float(c.get("cy")), 2))
        if c.get("class") == "pin":
            pines[q] = (c.get("data-el"), int(c.get("data-pin")))
        elif c.get("class") == "salida":
            salidas[q] = c.get("data-ref")
    n = len(cables)
    padre = list(range(n))

    def raizde(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i
    for i, ci in enumerate(cables):
        for extremo in (ci[0], ci[-1]):
            for j, cj in enumerate(cables):
                if i != j and any(_sobre(extremo, a, b) for a, b in pairwise(cj)):
                    padre[raizde(i)] = raizde(j)
    grupos: dict[int, list] = {}
    for i in range(n):
        grupos.setdefault(raizde(i), []).append(i)
    out = set()
    for miembros in grupos.values():
        extremos = {(round(p[0], 2), round(p[1], 2)) for i in miembros
                    for p in (cables[i][0], cables[i][-1])}
        origenes = {salidas[q] for q in extremos if q in salidas}
        if len(origenes) != 1:
            raise AssertionError(f"red con {len(origenes)} orígenes: {origenes}")
        (o,) = origenes
        out |= {(o, *pines[q]) for q in extremos if q in pines}
    return out


@pytest.mark.parametrize("semilla", range(12))
def test_la_red_se_reconstruye_desde_el_svg(semilla):
    rng = random.Random(semilla)
    d = _diseno(rng, rng.randint(1, 4), rng.randint(2, 10), rng.randint(1, 2), ffs=semilla % 3 == 0)
    svg = esquema_svg(d)
    assert reconstruir(svg) == set(d.wires)


def test_cajas_y_cables_no_atraviesan_elementos():
    rng = random.Random(42)
    for _ in range(8):
        d = _diseno(rng, 3, 8, 2)
        raiz = ET.fromstring(esquema_svg(d))
        cajas = {}
        for g in raiz.iter("{http://www.w3.org/2000/svg}g"):
            if g.get("class") == "elemento":
                r = g.find("s:rect", NS)
                cajas[g.get("data-id")] = tuple(float(r.get(k)) for k in
                                                ("x", "y", "width", "height"))
        assert set(cajas) == set(d.elements)
        anchos = {k: (v[2] / ESCALA, v[3] / ESCALA) for k, v in cajas.items()}
        for eid, e in d.elements.items():
            b = G.caja(e)
            assert anchos[eid] == pytest.approx((b.x1 - b.x0, b.y1 - b.y0))
        for p in raiz.iter("{http://www.w3.org/2000/svg}polyline"):
            pts = _pts(p.get("points"))
            for a, b in pairwise(pts):
                # puntos interiores del tramo (cada media celda), sin los extremos
                n = round(max(abs(a[0] - b[0]), abs(a[1] - b[1])) / (ESCALA / 2))
                for k in range(1, n):
                    q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                    for x, y, w, h in cajas.values():
                        assert not (x < q[0] < x + w and y < q[1] < y + h), (q, p.get("points"))


def _reconstruida_o_none(svg):
    try:
        return reconstruir(svg)
    except AssertionError:                   # una red sin origen o con dos: se nota igual
        return None


def test_controles_negativos_de_la_reconstruccion():
    d = _diseno(random.Random(3), 3, 6, 2)
    lineas = esquema_svg(d).splitlines()
    cables = [i for i, x in enumerate(lineas) if 'class="cable"' in x]
    for k in cables:
        sin_uno = "\n".join(x for i, x in enumerate(lineas) if i != k)
        assert _reconstruida_o_none(sin_uno) != set(d.wires)
        movido = re.sub(r'points="([0-9.]+),', lambda m: f'points="{float(m.group(1)) + 500},',
                        lineas[k], count=1)
        otro = "\n".join(movido if i == k else x for i, x in enumerate(lineas))
        assert _reconstruida_o_none(otro) != set(d.wires)


def test_png_dibuja_los_cables_y_deja_el_fondo_blanco(qapp):
    d = _diseno(random.Random(9), 3, 6, 2)
    svg = esquema_svg(d)
    escala = 2.0
    png = svg_a_png(svg, escala)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    img = QImage.fromData(png, "PNG")
    raiz = ET.fromstring(svg)
    assert (img.width(), img.height()) == (round(float(raiz.get("width")) * escala),
                                           round(float(raiz.get("height")) * escala))
    oscuros = total = 0
    for p in raiz.iter("{http://www.w3.org/2000/svg}polyline"):
        pts = _pts(p.get("points"))
        for a, b in pairwise(pts):
            if abs(a[0] - b[0]) + abs(a[1] - b[1]) < 2:
                continue
            x, y = (a[0] + b[0]) / 2 * escala, (a[1] + b[1]) / 2 * escala
            total += 1
            oscuros += img.pixelColor(round(x), round(y)).lightness() < 128
    assert total > 0 and oscuros == total
    assert img.pixelColor(1, 1).lightness() == 255
    assert img.pixelColor(img.width() - 2, img.height() - 2).lightness() == 255


def test_pdf_una_pagina_del_tamano_del_dibujo(qapp):
    d = _diseno(random.Random(11), 2, 4, 1)
    svg = esquema_svg(d)
    pdf = svg_a_pdf(svg, "prueba")
    assert pdf.startswith(b"%PDF-")
    assert len(re.findall(rb"/Type\s*/Page[^s]", pdf)) == 1
    raiz = ET.fromstring(svg)
    caja = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)", pdf)
    assert caja is not None
    w, h = float(caja.group(1)), float(caja.group(2))
    assert w == pytest.approx(float(raiz.get("width")) * 0.75, abs=1)
    assert h == pytest.approx(float(raiz.get("height")) * 0.75, abs=1)


def test_svg_escapa_textos_y_falla_con_geometria_mala():
    d = DigitalDesign("x")
    d.add_note('<script>alert("x")</script> & más')
    svg = esquema_svg(d)
    ET.fromstring(svg)                                   # bien formado
    assert "<script>" not in svg
    d.elements["nota1"]["x"] = "a"
    with pytest.raises(ValueError):
        esquema_svg(d)


def test_regresion_union_sobre_un_cruce():
    """Semilla 11: una rama de ``in4`` salía del punto donde la cruzaba ``in1``; la unión
    quedaba sobre el cruce y el dibujo unía las dos redes. El enrutador ya no ramifica desde
    un punto que ocupa otra red."""
    rng = random.Random(11)
    d = _diseno(rng, rng.randint(1, 4), rng.randint(2, 10), rng.randint(1, 2))
    assert reconstruir(esquema_svg(d)) == set(d.wires)


def test_barrido_de_reconstruccion():
    """200 diseños más (semillas fijas): la red dibujada es la del diseño en todos."""
    malos = []
    for s in range(1000, 1200):
        rng = random.Random(s)
        d = _diseno(rng, rng.randint(1, 4), rng.randint(2, 12), rng.randint(1, 3),
                    ffs=s % 4 == 0)
        try:
            if reconstruir(esquema_svg(d)) != set(d.wires):
                malos.append(s)
        except AssertionError:
            malos.append(s)
    assert malos == []
