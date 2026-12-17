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
- unión de w bits: 1 × (w + 1); bit k en (0, k + 1), bus de salida a media altura;
- bloque (MSI o subcircuito) con i pines de entrada y o de salida: 6 × (max(i, o) + 1);
  pin p en (0, p + 1), salida j (``id.j``) en (6, j + 1). Un bloque que no se puede
  construir se dibuja de 6 × 2, sin pines;
- salida con vista (§9.5): LED 2 × 2; barra de w bits 2 × (w + 1); 7 segmentos y hex 4 × 6;
  matriz de f filas y c columnas (c + 1) × (f + 1) (mínimo 3 × 2); pin a media altura.

El giro (0, 90, 180, 270, en sentido horario) y el volteo horizontal se aplican
sobre la caja local; el volteo va antes que el giro.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import pairwise

from academic_core.domain.digital import esquema as E
from academic_core.domain.digital import visores as V
from academic_core.ui import textos_digital as TX
from academic_core.ui.canvas import Bounds, SpatialIndex, orthogonal
from academic_core.ui.canvas.geometry import Point

GATES = ("NOT", "AND", "OR", "XOR", "XNOR", "NAND", "NOR", *E.TRISTATE)
FLIPFLOPS = tuple(E.FLIPFLOPS)


ANCHO_BLOQUE = 6.0


def pines_bloque(e: dict) -> tuple[tuple, tuple]:
    """(entradas, salidas) de un bloque como ``(nombre, anchura)``; vacío si no es válido."""
    inn = E.interior(e)
    if not isinstance(inn, E.Interior):
        return (), ()
    return (tuple((n, w) for n, w, _b in inn.entradas),
            tuple((n, w) for n, w, _b in inn.salidas))


def tamano_local(e: dict) -> tuple[float, float]:
    t = e["type"]
    if t in E.BLOQUES:
        i, o = pines_bloque(e)
        return ANCHO_BLOQUE, float(max(len(i), len(o), 1) + 1)
    if t in GATES:
        return 4.0, float(e["n"] + 1)
    if t in FLIPFLOPS:
        return 4.0, float(E.num_pines(e) + 1)
    if t in ("CONST0", "CONST1"):
        return 2.0, 2.0
    if t == E.LABEL:
        return 4.0, 2.0
    if t == E.NOTE:
        return float(max(4, min(30, (len(e.get("text", "")) + 1) // 2 + 1))), 2.0
    if t in (E.SPLIT, E.JOIN):
        return 1.0, float(E.anchura(e) + 1)
    if t == "OUTPUT" and "vista" in e:
        return tamano_visor(e)
    return 3.0, 2.0                                   # INPUT, OUTPUT


def tamano_visor(e: dict) -> tuple[float, float]:
    """Caja de una salida con vista (§9.5); si la vista no es válida, la de una sonda."""
    v, w = V.vista_de(e), V.anchura(e)
    if V.comprobar(v, w, e.get("filas"), e.get("base")):
        return 3.0, 2.0
    if v == "led":
        return 2.0, 2.0
    if v == "barra":
        return 2.0, float(w + 1)
    if v in ("7seg", "hex"):
        return 4.0, 6.0
    if v == "matriz":
        f = e["filas"]
        return float(max(3, w // f + 1)), float(max(2, f + 1))
    return 3.0, 2.0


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
    if t in GATES or t in FLIPFLOPS or t == E.JOIN or t in E.BLOQUES:
        return [(0.0, p + 1.0) for p in range(E.num_pines(e))]
    if t in ("OUTPUT", E.LABEL, E.SPLIT, E.PULLUP):
        return [(0.0, h / 2)]
    return []


def pin(e: dict, p: int) -> Point:
    lx, ly = pines_locales(e)[p]
    return _transformar(e, lx, ly)


def salida(e: dict, bit: int | None = None) -> Point:
    """Punto de salida; ``bit`` para el bit k de un separador."""
    w, h = tamano_local(e)
    if e["type"] in (E.SPLIT, *E.BLOQUES) and bit is not None:
        return _transformar(e, w, bit + 1.0)
    return _transformar(e, w, h / 2)


def salidas(e: dict) -> list[tuple[str | None, Point]]:
    """Todas las salidas de un elemento: ``(sufijo, punto)``; sufijo ``.k`` en separadores."""
    t = e["type"]
    if t == E.SPLIT:
        return [(f".{k}", salida(e, k)) for k in range(E.anchura(e))]
    if t in E.BLOQUES:
        return [(f".{k}", salida(e, k)) for k in range(len(pines_bloque(e)[1]))]
    if t in ("OUTPUT", E.NOTE, E.PULLUP):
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


# -- enrutado que esquiva elementos y no solapa redes distintas ---------------------------------
#: Por encima de estos cables el editor usa el codo simple del núcleo (búsqueda demasiado cara).
MAX_CABLES_ENRUTADOR = 250
_MARGEN = 12          # medias celdas alrededor de origen y destino donde se busca
_GIRO = 3             # coste de un codo (en medias celdas)
_CRUCE = 2            # coste de cruzar en perpendicular otra red
#: Peso de la heurística (A* ponderado): > 1 busca mucho menos a cambio de rutas que pueden
#: ser algo más largas que las óptimas; las reglas de no solapar y no atravesar no cambian.
_PESO = 1.5


@dataclass
class Enrutado:
    rutas: dict = field(default_factory=dict)        # cable → polilínea (celdas)
    uniones: list = field(default_factory=list)      # puntos donde una red se ramifica
    de_respaldo: list = field(default_factory=list)  # cables con el codo simple (sin camino)


def _h(p: Point) -> tuple[int, int]:
    return round(p[0] * 2), round(p[1] * 2)


def enrutar(elements: dict, wires: Iterable) -> Enrutado:
    """Cables ortogonales en una rejilla de media celda, por A* con coste por codo:

    - no atraviesan ninguna caja (ni su borde), salvo para entrar en su pin o salir de su
      salida; el punto justo delante de cada pin y de cada salida queda reservado a su
      propia red, para que siempre se pueda llegar;
    - dos redes distintas nunca comparten un tramo (no hay solapes); solo se cruzan en
      perpendicular y nunca en el codo o el extremo de otra;
    - los cables de una misma red pueden compartir tramo: la red se dibuja como un árbol
      y cada ramificación es un punto de unión.

    Determinista. Si una red no encuentra camino, se reintenta poniéndola la primera (hasta
    3 pasadas); lo que aun así no tenga camino usa el codo simple del núcleo y queda en
    ``de_respaldo`` (fallar visible, no inventar)."""
    wires = list(wires)
    bloqueado: set[tuple[int, int]] = set()
    libres: set[tuple[int, int]] = set()             # pines y salidas: solo como extremo
    reservado: dict[tuple[int, int], str | None] = {}
    fuente = {(d, p): s for s, d, p in wires}
    for eid, e in elements.items():
        b = caja(e)
        hx0, hy0, hx1, hy1 = round(b.x0 * 2), round(b.y0 * 2), round(b.x1 * 2), round(b.y1 * 2)
        for x in range(hx0, hx1 + 1):
            for y in range(hy0, hy1 + 1):
                bloqueado.add((x, y))

        def delante(q, hx0=hx0, hx1=hx1, hy0=hy0):
            dx = -1 if q[0] == hx0 else 1 if q[0] == hx1 else 0
            dy = 0 if dx else (-1 if q[1] == hy0 else 1)
            return (q[0] + dx, q[1] + dy)
        for k in range(len(pines_locales(e))):
            q = _h(pin(e, k))
            libres.add(q)
            reservado.setdefault(delante(q), fuente.get((eid, k)))
        for suf, pt in salidas(e):
            q = _h(pt)
            libres.add(q)
            reservado.setdefault(delante(q), eid + (suf or ""))
    bloqueado -= libres
    por_red: dict[str, list] = {}
    for w in wires:
        por_red.setdefault(w[0], []).append(w)
    orden = sorted(por_red)
    out = Enrutado()
    for _pasada in range(3):
        out = _enrutar_en_orden(elements, por_red, orden, bloqueado, libres, reservado)
        malas = []
        for w in out.de_respaldo:
            if w[0] not in malas:
                malas.append(w[0])
        if not malas:
            break
        orden = malas + [r for r in orden if r not in malas]
    return out


def _enrutar_en_orden(elements, por_red, orden, bloqueado, libres, reservado) -> Enrutado:
    out = Enrutado()
    aristas: dict[tuple, str] = {}                   # tramo unitario → red que lo usa
    puntos: dict[tuple[int, int], dict] = {}         # punto → {red: "h" | "v" | "x"}

    def ocupar(red, camino):
        for a, b in pairwise(camino):
            aristas[(min(a, b), max(a, b))] = red
        for i, q in enumerate(camino):
            ant = camino[i - 1] if i else None
            sig = camino[i + 1] if i + 1 < len(camino) else None
            dirs = {("h" if r[1] == q[1] else "v") for r in (ant, sig) if r is not None}
            marca = dirs.pop() if len(dirs) == 1 and ant is not None and sig is not None else "x"
            previo = puntos.setdefault(q, {}).get(red)
            puntos[q][red] = marca if previo in (None, marca) else "x"

    for red in orden:
        try:
            origen = _h(punto_de_origen(elements, red))
        except (KeyError, IndexError, ValueError):
            continue
        arbol = {origen}
        destinos = sorted(por_red[red], key=lambda w: _dist(origen, _h(pin(elements[w[1]], w[2]))))
        for w in destinos:
            meta = _h(pin(elements[w[1]], w[2]))
            camino = _astar(arbol, meta, red, bloqueado, libres, aristas, puntos, reservado)
            if camino is None:
                out.rutas[w] = ruta(elements, *w)
                out.de_respaldo.append(w)
                continue
            if camino[0] != origen:
                out.uniones.append((camino[0][0] / 2, camino[0][1] / 2))
            ocupar(red, camino)
            arbol.update(camino)
            out.rutas[w] = _polilinea(camino)
    return out


def _dist(a, b) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _cota(q, d, meta) -> int:
    """Distancia Manhattan más un codo si hace falta girar al menos una vez."""
    dx, dy = meta[0] - q[0], meta[1] - q[1]
    giro = 0
    if dx and dy or d != (0, 0) and ((dx and d[1]) or (dy and d[0])):
        giro = _GIRO
    return abs(dx) + abs(dy) + giro


def _astar(arbol, meta, red, bloqueado, libres, aristas, puntos, reservado):
    xs = [p[0] for p in arbol] + [meta[0]]
    ys = [p[1] for p in arbol] + [meta[1]]
    x0, x1 = min(xs) - _MARGEN, max(xs) + _MARGEN
    y0, y1 = min(ys) - _MARGEN, max(ys) + _MARGEN
    # se puede ramificar desde cualquier punto del árbol de la red salvo desde un pin
    # (el extremo de otro cable de la red): la unión quedaría dentro de una caja
    # ni desde un punto donde la cruza otra red: el punto de unión quedaría sobre el cruce y
    # el dibujo uniría las dos redes (DL-10: lo encontró la reconstrucción desde el SVG)
    inicio = [p for p in arbol if x0 <= p[0] <= x1 and y0 <= p[1] <= y1
              and (p not in libres or len(arbol) == 1)
              and not any(r != red for r in puntos.get(p, {}))]
    heap, mejor, padre = [], {}, {}
    for p in sorted(inicio):
        mejor[(p, (0, 0))] = 0
        heapq.heappush(heap, (_PESO * _cota(p, (0, 0), meta), 0, p, (0, 0)))
    pasos = ((1, 0), (-1, 0), (0, 1), (0, -1))
    while heap:
        _f, g, p, d = heapq.heappop(heap)
        if p == meta:
            camino = [p]
            estado = (p, d)
            while estado in padre:
                estado = padre[estado]
                camino.append(estado[0])
            return camino[::-1]
        if g > mejor.get((p, d), 1 << 30):
            continue
        for dx, dy in pasos:
            q = (p[0] + dx, p[1] + dy)
            if not (x0 <= q[0] <= x1 and y0 <= q[1] <= y1):
                continue
            if q in bloqueado or (q in libres and q != meta):
                continue
            if q in reservado and reservado[q] != red:
                continue                              # delante del pin de otra red
            arista = (min(p, q), max(p, q))
            dueno = aristas.get(arista)
            if dueno is not None and dueno != red:
                continue                              # nunca un tramo de otra red (la regla
                #                                       de puntos de abajo ya lo impide; se
                #                                       deja como segunda barrera)
            eje = "h" if dy == 0 else "v"
            coste = 0 if dueno == red else 1
            enq = puntos.get(q)
            otros = {r: m for r, m in enq.items() if r != red} if enq else None
            if otros:
                perp = "v" if eje == "h" else "h"
                if q == meta or any(m != perp for m in otros.values()):
                    continue                          # solo cruzar recto una red recta
                coste += _CRUCE
            if p in puntos and d != (0, 0) and (dx, dy) != d \
                    and any(r != red for r in puntos[p]):
                continue                              # no girar sobre otra red
            if d != (0, 0) and (dx, dy) != d:
                coste += _GIRO
            ng = g + coste
            estado = (q, (dx, dy))
            if ng < mejor.get(estado, 1 << 30):
                mejor[estado] = ng
                padre[estado] = (p, d)
                heapq.heappush(heap, (ng + _PESO * _cota(q, (dx, dy), meta), ng, q, (dx, dy)))
    return None


def _polilinea(camino) -> tuple[Point, ...]:
    pts = [camino[0]]
    for i in range(1, len(camino) - 1):
        a, b, c = camino[i - 1], camino[i], camino[i + 1]
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            pts.append(b)
    if len(camino) > 1:
        pts.append(camino[-1])
    return tuple((x / 2, y / 2) for x, y in pts)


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
        if len(self.design.wires) <= MAX_CABLES_ENRUTADOR:
            r = enrutar(els, self.design.wires)
            return [r.rutas[w] for w in self.design.wires]
        return [ruta(els, s, d, p) for s, d, p in self.design.wires]

    def validate(self) -> list[str]:
        """Lo que impide dibujar: solo campos de geometría no válidos."""
        out = []
        for eid, e in self.design.elements.items():
            if not isinstance(e.get("x"), int) or not isinstance(e.get("y"), int):
                out.append(TX.t("geometria.posicion_no_valida", eid=eid))
            if e.get("rot", 0) not in E.ROTS:
                out.append(TX.t("geometria.giro_no_valido", eid=eid))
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
