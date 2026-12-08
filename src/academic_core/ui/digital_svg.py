# SPDX-License-Identifier: MIT
"""DL-10: imagen del esquema del editor digital en SVG (sin Qt).

Se dibuja con la **misma geometría** que el lienzo (``digital_geometria``): cajas, pines y
cables enrutados (``enrutar``: no atraviesan cajas ni solapan redes; si una red no encuentra
camino, codo simple, como en el editor). Símbolos rectangulares IEC 60617 (``&``, ``≥1``,
``=1``, ``1``; negación con círculo en la salida); biestables, bloques y visores con su
nombre. Cada elemento lleva su id (``data-id``), cada pin ``data-el``/``data-pin`` y cada
salida ``data-ref``: con eso la red se puede **reconstruir solo desde el dibujo** (lo hace la
prueba, sin mirar los cables del diseño).

PNG y PDF: :mod:`academic_core.ui.digital_imagen` (con Qt) rasteriza este SVG.

Límites: el texto no se gira con el elemento; las notas se dibujan como texto suelto; no hay
estilo ANSI (solo IEC) en la exportación.
"""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from academic_core.domain.digital import esquema as E
from academic_core.ui import digital_geometria as G
from academic_core.ui import textos_digital as TX

ESCALA = 12.0          # píxeles por celda de rejilla
MARGEN = 2.0           # celdas alrededor del dibujo
MAX_ELEMENTOS = 5000

SIMBOLO = {"AND": "&", "NAND": "&", "OR": "≥1", "NOR": "≥1", "XOR": "=1", "XNOR": "=1",
           "NOT": "1"}
NEGADAS = ("NAND", "NOR", "XNOR", "NOT")


def _f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _texto_de(eid: str, e: dict) -> str:
    t = e["type"]
    if t in SIMBOLO:
        return SIMBOLO[t]
    if t in ("CONST0", "CONST1"):
        return t[-1]
    if t == E.LABEL:
        return str(e.get("net", ""))
    if t == E.NOTE:
        return str(e.get("text", ""))
    if t in ("INPUT", "OUTPUT"):
        return eid
    if t == E.MSI:
        return str(e.get("componente", "MSI"))
    return t


def esquema_svg(design, titulo: str | None = None) -> str:
    """SVG del esquema (texto UTF-8). Falla si la geometría del diseño no es válida."""
    doc = G.DocumentoDigital(design)
    errores = doc.validate()
    if errores:
        raise ValueError("; ".join(errores[:4]))
    els = design.elements
    if len(els) > MAX_ELEMENTOS:
        raise ValueError(TX.t("svg.mas_elementos", MAX_ELEMENTOS=MAX_ELEMENTOS))
    cajas = {eid: G.caja(e) for eid, e in els.items()}
    if len(design.wires) <= G.MAX_CABLES_ENRUTADOR:
        enr = G.enrutar(els, design.wires)
        rutas = [enr.rutas[w] for w in design.wires]
        uniones = list(enr.uniones)
    else:
        rutas = [G.ruta(els, *w) for w in design.wires]
        uniones = G.uniones(els, design.wires)
    xs = [b.x0 for b in cajas.values()] + [b.x1 for b in cajas.values()]
    ys = [b.y0 for b in cajas.values()] + [b.y1 for b in cajas.values()]
    for r in rutas:
        xs += [p[0] for p in r]
        ys += [p[1] for p in r]
    x0, y0 = (min(xs, default=0) - MARGEN, min(ys, default=0) - MARGEN)
    x1, y1 = (max(xs, default=0) + MARGEN, max(ys, default=0) + MARGEN)

    def X(v):
        return _f((v - x0) * ESCALA)

    def Y(v):
        return _f((v - y0) * ESCALA)

    ancho, alto = _f((x1 - x0) * ESCALA), _f((y1 - y0) * ESCALA)
    out = [(f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" '
            f'viewBox="0 0 {ancho} {alto}" font-family="sans-serif" '
            f'font-size="{_f(ESCALA * 0.9)}">'),
           f"<title>{escape(titulo or design.name)}</title>",
           f'<rect class="fondo" x="0" y="0" width="{ancho}" height="{alto}" fill="white"/>',
           '<g class="cables" fill="none" stroke="black" stroke-width="1.5">']
    for r in rutas:
        pts = " ".join(f"{X(p[0])},{Y(p[1])}" for p in r)
        out.append(f'<polyline class="cable" points="{pts}"/>')
    out.append("</g>")
    out.append('<g class="uniones" fill="black">')
    for p in uniones:
        out.append(f'<circle class="union" cx="{X(p[0])}" cy="{Y(p[1])}" '
                   f'r="{_f(ESCALA * 0.25)}"/>')
    out.append("</g>")
    out.append('<g class="elementos" stroke="black" stroke-width="1.5">')
    for eid, e in els.items():
        b = cajas[eid]
        t = e["type"]
        out.append(f'<g class="elemento" data-id={quoteattr(eid)} data-tipo={quoteattr(t)}>')
        if t != E.NOTE:
            out.append(f'<rect x="{X(b.x0)}" y="{Y(b.y0)}" width="{_f((b.x1 - b.x0) * ESCALA)}" '
                       f'height="{_f((b.y1 - b.y0) * ESCALA)}" fill="white"/>')
        texto = _texto_de(eid, e)
        out.append(f'<text x="{X((b.x0 + b.x1) / 2)}" y="{Y((b.y0 + b.y1) / 2)}" '
                   f'text-anchor="middle" dominant-baseline="central" stroke="none" '
                   f'fill="black">{escape(texto)}</text>')
        if t in NEGADAS:
            sx, sy = G.salida(e)
            out.append(f'<circle class="negacion" cx="{X(sx)}" cy="{Y(sy)}" '
                       f'r="{_f(ESCALA * 0.3)}" fill="white"/>')
        for k in range(len(G.pines_locales(e))):
            px, py = G.pin(e, k)
            out.append(f'<circle class="pin" data-el={quoteattr(eid)} data-pin="{k}" '
                       f'cx="{X(px)}" cy="{Y(py)}" r="{_f(ESCALA * 0.15)}" fill="black"/>')
        for suf, (px, py) in G.salidas(e):
            out.append(f'<circle class="salida" data-ref={quoteattr(eid + (suf or ""))} '
                       f'cx="{X(px)}" cy="{Y(py)}" r="{_f(ESCALA * 0.15)}" fill="black"/>')
        out.append("</g>")
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


__all__ = ["ESCALA", "esquema_svg"]
