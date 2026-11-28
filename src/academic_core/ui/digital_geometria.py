# SPDX-License-Identifier: MIT
"""Geometría del editor digital (DL-3), sin Qt: cajas, pines, giros y cables.

El editor es el segundo cliente del núcleo de lienzo (``ui/canvas``, decisión D19):
este módulo traduce un ``DigitalDesign`` a lo único que el núcleo sabe dibujar y
buscar —cajas, anclajes y polilíneas en unidades de rejilla— mediante
:class:`DocumentoDigital`, que cumple el protocolo ``CanvasDoc``. Todo es aritmética
pura, así que las mismas cuentas responden al ratón y a una prueba.

Coordenadas locales de cada elemento (sin girar), en celdas de rejilla:

- puertas: caja de 4 × (n + 1); pin p en (0, p + 1); salida en (4, (n + 1)/2);
- entrada, salida, etiqueta: 3 × 2 (la etiqueta, 4 × 2); pin y salida a media altura;
- constante: 2 × 2; nota: ancho según el texto;
- separador de w bits: 1 × (w + 1); bus de entrada a media altura, bit k en (1, k + 1);
- unión de w bits: 1 × (w + 1); bit k en (0, k + 1), bus de salida a media altura.

El giro (0, 90, 180, 270, en sentido horario) y el volteo horizontal se aplican
sobre la caja local; el volteo va antes que el giro.
"""

from __future__ import annotations

from collections.abc import Iterable

from academic_core.domain.digital import esquema as E
from academic_core.ui.canvas import Bounds, SpatialIndex, orthogonal
from academic_core.ui.canvas.geometry import Point

GATES = ("NOT", "AND", "OR", "XOR", "XNOR", "NAND", "NOR")


def tamano_local(e: dict) -> tuple[float, float]:
    t = e["type"]
    if t in GATES:
        return 4.0, float(e["n"] + 1)
    if t in ("CONST0", "CONST1"):
        return 2.0, 2.0
    if t == E.LABEL:
        return 4.0, 2.0
    if t == E.NOTE:
        return float(max(4, min(30, (len(e.get("text", "")) + 1) // 2 + 1))), 2.0
    if t in (E.SPLIT, E.JOIN):
        return 1.0, float(E.anchura(e) + 1)
    return 3.0, 2.0                                   # INPUT, OUTPUT


def tamano(e: dict) -> tuple[float, float]:
    w, h = tamano_local(e)
    return (h, w) if e.get("rot", 0) in (90, 270) else (w, h)


def _transformar(e: dict, lx: float, ly: float) -> Point:
    w, h = tamano_local(e)
    if e.get("flip"):
        lx = w - lx
    rot = e.get("rot", 0)
    if rot == 90:
        lx, ly = h - ly, lx
    elif rot == 180:
        lx, ly = w - lx, h - ly
    elif rot == 270:
        lx, ly = ly, w - lx
    return e["x"] + lx, e["y"] + ly


def caja(e: dict) -> Bounds:
    w, h = tamano(e)
    return Bounds(e["x"], e["y"], e["x"] + w, e["y"] + h)


def pines_locales(e: dict) -> list[Point]:
    t = e["type"]
    _w, h = tamano_local(e)
    if t in GATES or t == E.JOIN:
        return [(0.0, p + 1.0) for p in range(E.num_pines(e))]
    if t in ("OUTPUT", E.LABEL, E.SPLIT):
        return [(0.0, h / 2)]
    return []


def pin(e: dict, p: int) -> Point:
    lx, ly = pines_locales(e)[p]
    return _transformar(e, lx, ly)


def salida(e: dict, bit: int | None = None) -> Point:
    """Punto de salida; ``bit`` para el bit k de un separador."""
    w, h = tamano_local(e)
    if e["type"] == E.SPLIT and bit is not None:
        return _transformar(e, w, bit + 1.0)
    return _transformar(e, w, h / 2)


def salidas(e: dict) -> list[tuple[str | None, Point]]:
    """Todas las salidas de un elemento: ``(sufijo, punto)``; sufijo ``.k`` en separadores."""
    t = e["type"]
    if t == E.SPLIT:
        return [(f".{k}", salida(e, k)) for k in range(E.anchura(e))]
    if t in ("OUTPUT", E.NOTE):
        return []
    return [(None, salida(e))]


def punto_de_origen(elements: dict, ref: str) -> Point:
    base, _, k = ref.partition(".")
    return salida(elements[base], int(k) if k else None)


def ruta(elements: dict, s: str, d: str, p: int) -> tuple[Point, ...]:
    """Cable ortogonal del núcleo entre el origen y el pin de destino."""
    return orthogonal(punto_de_origen(elements, s), pin(elements[d], p))


def uniones(elements: dict, wires: Iterable) -> list[Point]:
    """Puntos de unión visibles: donde una red con varios destinos se ramifica (el codo
    compartido del primer tramo), como se dibuja a mano."""
    por_origen: dict[str, list] = {}
    for s, d, p in wires:
        por_origen.setdefault(s, []).append((d, p))
    out = []
    for s, dests in por_origen.items():
        if len(dests) < 2:
            continue
        x0, y0 = punto_de_origen(elements, s)
        xs = sorted({ruta(elements, s, d, p)[1][0] for d, p in dests
                     if len(ruta(elements, s, d, p)) > 2})
        if xs:
            out.append((xs[0], y0))
        elif dests:
            out.append((x0, y0))
    return out


class DocumentoDigital:
    """El diseño visto por el núcleo de lienzo (protocolo ``CanvasDoc``)."""

    def __init__(self, design):
        self.design = design

    def elements(self):
        return [(eid, caja(e)) for eid, e in self.design.elements.items()]

    def pins(self):
        out = []
        for eid, e in self.design.elements.items():
            for p in range(len(pines_locales(e))):
                out.append((eid, f"in{p}", pin(e, p)))
            for suf, pt in salidas(e):
                out.append((eid, "out" + (suf or ""), pt))
        return out

    def wires(self):
        els = self.design.elements
        return [ruta(els, s, d, p) for s, d, p in self.design.wires]

    def validate(self) -> list[str]:
        """Lo que impide dibujar: solo campos de geometría no válidos."""
        out = []
        for eid, e in self.design.elements.items():
            if not isinstance(e.get("x"), int) or not isinstance(e.get("y"), int):
                out.append(f"{eid}: posición no válida")
            if e.get("rot", 0) not in E.ROTS:
                out.append(f"{eid}: giro no válido")
        return out

    def indice(self, cell: float = 8.0) -> SpatialIndex:
        idx = SpatialIndex(cell)
        for eid, b in self.elements():
            idx.insert(eid, b)
        return idx


__all__ = [
    "DocumentoDigital",
    "caja",
    "pin",
    "pines_locales",
    "punto_de_origen",
    "ruta",
    "salida",
    "salidas",
    "tamano",
    "tamano_local",
    "uniones",
]
