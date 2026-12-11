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

Estilo ``"ansi"`` (DL-11 corte 6): puertas con la forma distintiva ANSI/IEEE 91 (AND en «D»,
OR con el fondo cóncavo, XOR con el arco de detrás, NOT en triángulo, burbuja en la punta),
los cables de entrada prolongados hasta el fondo curvo y las entradas y salidas como **texto
sin recuadro**, como en los libros. El resto de elementos se dibuja igual que en IEC.

Límites: el texto no se gira con el elemento; las notas se dibujan como texto suelto.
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
ESTILOS = ("iec", "ansi")
_K = 0.5523                     # cúbica que aproxima un cuarto de elipse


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


def _cuerpo_ansi(t: str, n: int) -> tuple[list[str], float]:
    """Trazos de la puerta en coordenadas locales (celdas) como lista de órdenes SVG con
    puntos ``(x, y)`` sin transformar, y el fondo del cuerpo (``x1``). Misma forma que el
    lienzo en ANSI (``DigitalEditorView._paint_gate``)."""
    h = float(n + 1)
    x1 = 4.0 - (0.6 if t in NEGADAS else 0.0)
    if t in ("AND", "NAND"):
        mx = 0.45 * x1
        rx, ry = x1 - mx, h / 2
        return [[("M", (0, 0)), ("L", (mx, 0)),
                 ("C", (mx + _K * rx, 0), (x1, ry - _K * ry), (x1, ry)),
                 ("C", (x1, ry + _K * ry), (mx + _K * rx, h), (mx, h)),
                 ("L", (0, h)), ("Z",)]], x1
    if t == "NOT":
        return [[("M", (0, 0.2)), ("L", (x1, h / 2)), ("L", (0, h - 0.2)), ("Z",)]], x1
    trazos = [[("M", (0, 0)), ("Q", (0.6 * x1, 0), (x1, h / 2)), ("Q", (0.6 * x1, h), (0, h)),
               ("Q", (0.3 * x1, h / 2), (0, 0)), ("Z",)]]
    if t in ("XOR", "XNOR"):
        trazos.append([("M", (-0.25, 0)), ("Q", (0.3 * x1 - 0.25, h / 2), (-0.25, h))])
    return trazos, x1


def _entrante(t: str, ly: float, n: int) -> float:
    """Cuánto se mete el fondo cóncavo de OR/NOR/XOR/XNOR a la altura ``ly``."""
    if t not in ("OR", "NOR", "XOR", "XNOR"):
        return 0.0
    x1 = 4.0 - (0.6 if t in NEGADAS else 0.0)
    f = ly / (n + 1)
    return 0.6 * x1 * f * (1 - f)


def esquema_svg(design, titulo: str | None = None, estilo: str = "iec") -> str:
    """SVG del esquema (texto UTF-8) con símbolos ``estilo`` (``"iec"`` o ``"ansi"``).
    Falla si la geometría del diseño no es válida."""
    if estilo not in ESTILOS:
        raise ValueError(TX.t("svg.estilo_desconocido", v=estilo))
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
    def P(e, lx, ly):
        gx, gy = G._transformar(e, lx, ly)
        return f"{X(gx)},{Y(gy)}"

    for eid, e in els.items():
        b = cajas[eid]
        t = e["type"]
        out.append(f'<g class="elemento" data-id={quoteattr(eid)} data-tipo={quoteattr(t)}>')
        if estilo == "ansi" and t in SIMBOLO:
            trazos, xb = _cuerpo_ansi(t, e["n"])
            for k, tr in enumerate(trazos):
                d = " ".join(o[0] + " ".join(P(e, *q) for q in o[1:]) for o in tr)
                relleno = "white" if k == 0 else "none"
                out.append(f'<path class="cuerpo" d="{d}" fill="{relleno}"/>')
            for k, (lx, ly) in enumerate(G.pines_locales(e)):
                x_in = _entrante(t, ly, e["n"])
                if x_in > 0:
                    out.append(f'<polyline class="pin-ansi" fill="none" '
                               f'points="{P(e, lx, ly)} {P(e, x_in, ly)}"/>')
            if t in NEGADAS:
                h = e["n"] + 1.0
                gx, gy = G._transformar(e, xb + 0.3, h / 2)
                out.append(f'<circle class="negacion" cx="{X(gx)}" cy="{Y(gy)}" '
                           f'r="{_f(ESCALA * 0.3)}" fill="white"/>')
        elif estilo == "ansi" and t in ("INPUT", "OUTPUT") and "vista" not in e:
            w, h = G.tamano_local(e)
            lx, ancla = (w - 0.3, "end") if t == "INPUT" else (0.3, "start")
            gx, gy = G._transformar(e, lx, h / 2)
            out.append(f'<text x="{X(gx)}" y="{Y(gy)}" text-anchor="{ancla}" '
                       f'dominant-baseline="central" stroke="none" fill="black">{escape(eid)}</text>')
        if estilo == "ansi" and (t in SIMBOLO or (t in ("INPUT", "OUTPUT") and "vista" not in e)):
            for k in range(len(G.pines_locales(e))):
                px, py = G.pin(e, k)
                out.append(f'<circle class="pin" data-el={quoteattr(eid)} data-pin="{k}" '
                           f'cx="{X(px)}" cy="{Y(py)}" r="0" fill="none"/>')
            for suf, (px, py) in G.salidas(e):
                out.append(f'<circle class="salida" data-ref={quoteattr(eid + (suf or ""))} '
                           f'cx="{X(px)}" cy="{Y(py)}" r="0" fill="none"/>')
            out.append("</g>")
            continue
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


__all__ = ["ESCALA", "ESTILOS", "esquema_svg"]
