# SPDX-License-Identifier: MIT
"""Schematic editor: a canvas and a palette over one circuit.

The canvas draws and asks; it never decides. Wires are not stored: two pins are joined when they
share a net name, so every connection the student draws is a rename in the netlist and the drawing
is always what the solver will get. Edits leave as signals (``place_requested``, ``changed`` ...);
the panel applies them through ``application.schematic`` (and ``circuits.editor`` for multi-part
edits) and saves.

Since CI-4 ola 2 it is a *client* of the shared canvas core (``academic_core.ui.canvas``): the
viewport, the spatial index, the selection set, the orthogonal router and the symbol styles come
from there, so DL-3 can reuse them. The core knows nothing of resistors; this module does.

Since CI-3 ola 2 the same canvas also draws *transformations*: the ``TransformPage`` walks the
step sequence the domain hands it (``circuits.dibujo.pasos``), and ``SchematicView`` gains
drawing layers, per-step highlights and vanished-part ghosts. The transform canvas is read-only:
it draws states, it never edits them.

Since TR-S-2 ola 5 the ``TransformPage`` can also show the *block / signal-flow graph* of the
transformed circuit (``ui/bloques.py``) behind an optional «Vista de bloques» toggle, without
touching the schematic layers or the existing drawing.
"""

from __future__ import annotations

import math
from itertools import pairwise

from PySide6.QtCore import QLineF, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform,
)
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QListWidget,
    QPushButton, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from academic_core.application import schematic as S
from academic_core.ui.bloques import BloquesView
from academic_core.ui.canvas import MiniMap, Selection, SpatialIndex, Viewport, get_style, orthogonal
from academic_core.ui.canvas.geometry import Bounds
from academic_core.ui.canvas.styles import SymbolStyle

GRID = 20
PIN_HIT = 8
WIRE_HIT = 6  # device pixels: how close a click must be to a wire to count as on it
MARGIN = 3  # grid units of breathing room around the drawing
MINIMAP_W = 168      # mini-map corner, in device pixels
MINIMAP_H = 120
MINIMAP_PAD = 10     # distance to the widget's corner


def _dist_segmento(p: QPointF, a: QPointF, b: QPointF) -> float:
    """Distancia (en píxeles) del punto ``p`` al segmento ``a``–``b``."""
    dx, dy = b.x() - a.x(), b.y() - a.y()
    if dx == 0 and dy == 0:
        return math.hypot(p.x() - a.x(), p.y() - a.y())
    t = ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(p.x() - (a.x() + t * dx), p.y() - (a.y() + t * dy))

# -- blocks (a sub-sheet seen as one symbol, §7.7) ----------------------------------------------------
BLOCK_COLUMN = 3.0     # where a pin meets a wire: its column in the piece's frame
BLOCK_STUB = 0.6       # length of the lead drawn from the body out to that column
BLOCK_BODY = BLOCK_COLUMN - BLOCK_STUB   # half-width of the body (2.4; the stub fills the gap)
BLOCK_MARGIN = 0.7     # clearance from the outermost pin row to the body edge
BLOCK_MIN_HALF = 1.0   # smallest half-height, so the body is never a bare line
BLOCK_SHEET_GAP = 0.8  # the sheet name sits this far off the body edge
BLOCK_LINE = 0.9       # ...and the reference this much further out (the two stack)


def block_box(iface) -> tuple[float, float, float, float]:
    """The drawn body of a block in grid units, from its pin interface.

    Pins sit on the ``BLOCK_COLUMN`` columns of the piece's own frame (see
    ``application.schematic._block_offsets``); the body stops at ``BLOCK_BODY``
    and the gap is a short stub, the way the other symbols lead from their body
    out to their pins. The height clears the outermost pin row with a margin,
    and never drops below one grid unit so the body is never a bare line.
    """
    izq = sum(1 for _n, lado in iface if lado == "l")
    der = sum(1 for _n, lado in iface if lado == "r")
    filas = max(izq, der, 1)
    medio = max(float(filas - 1) + BLOCK_MARGIN, BLOCK_MIN_HALF)
    return (-BLOCK_BODY, -medio, BLOCK_BODY, medio)


def _block_frame(comp, pos) -> tuple[float, float]:
    """Half-extents ``(hx, hy)`` of a block's body in the rotated frame."""
    x0, y0, x1, y1 = block_box(S.block_interface(comp))
    hx, hy = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    if (pos[2] // 90) % 4 in (1, 3):        # a quarter turn swaps the body sides
        hx, hy = hy, hx
    return hx, hy


def block_pins(comp, pos) -> list[tuple[str, str, tuple[float, float], tuple[float, float]]]:
    """``[(pin, side, pin_point, edge_point), ...]`` of a block, in grid units.

    ``side`` is where the body lies from the pin: ``"e"``/``"w"`` for a pin
    column (the stub is horizontal), ``"s"``/``"n"`` for a pin row once the
    block is turned a quarter (the stub is vertical). ``edge_point`` is where
    that stub meets the body. Laid out from the absolute pin positions, so
    rotation and mirror come out right; each pin lies on the one axis that
    leaves the body.
    """
    x, y, _rot = pos
    hx, hy = _block_frame(comp, pos)
    out = []
    for pin, (gx, gy) in sorted(S.pin_positions(comp, pos).items()):
        dx, dy = gx - x, gy - y
        if abs(dx) > hx:                    # a pin column: outside the body sideways
            lado = "e" if dx < 0 else "w"
            borde = (x - hx, gy) if dx < 0 else (x + hx, gy)
        else:                               # a pin row: the block is turned a quarter
            lado = "s" if dy < 0 else "n"
            borde = (gx, y - hy) if dy < 0 else (gx, y + hy)
        out.append((pin, lado, (float(gx), float(gy)), borde))
    return out


def block_labels(comp, pos) -> list[tuple[str, tuple[float, float], str, str]]:
    """The annotations of a block: ``[(text, (gx, gy), side, role), ...]``.

    ``side`` says where the text sits relative to its point — ``"e"`` (to the
    right), ``"w"`` (left) or ``"c"`` (centred) — so the painter only turns grid
    into pixels. The reference and the sheet name go **above the body in the
    piece's own frame**: upright they stack over it, and turned a quarter they
    read as two lines at its side — either way they clear the pins, which always
    live on the local columns. Each pin name sits on the body edge next to its
    pin, reading inwards. Roles are ``"ref"``, ``"sheet"`` and ``"pin"``.
    """
    x, y, rot = pos
    medio = block_box(S.block_interface(comp))[3]        # the body extent, before turning
    fuera = medio + BLOCK_SHEET_GAP                    # how far the near line clears the body
    dx, dy = S.rotate_offset((0, -1), rot)             # where the piece's "up" points
    if dx:                                             # turned a quarter: the label lies beside
        ax = float(x + dx * fuera)
        lado = "e" if dx > 0 else "w"
        ref = (ax, y - BLOCK_LINE / 2.0)
        abajo = (ax, y + BLOCK_LINE / 2.0)
    else:                                              # upright (or upside down): stacked over
        lado = "c"
        ref = (float(x), float(y + dy * (fuera + BLOCK_LINE)))
        abajo = (float(x), float(y + dy * fuera))
    out = [(comp.ref.upper(), ref, lado, "ref")]
    sheet = str((comp.parameters or {}).get("sheet", ""))
    if sheet:
        out.append((sheet, abajo, lado, "sheet"))
    out.extend((pin, borde, lado_pin, "pin") for pin, lado_pin, _punto, borde in block_pins(comp, pos))
    return out


def _caja_texto(fm, at: QPointF, texto: str) -> QRectF:
    """La caja del texto con base en ``at`` según las métricas de la fuente."""
    return QRectF(at.x(), at.y() - fm.ascent(), fm.horizontalAdvance(texto), fm.ascent() + fm.descent())


def _tupla(r: QRectF) -> tuple:
    return (r.left(), r.top(), r.right(), r.bottom())


def etiqueta_valor(comp) -> str:
    """The text under the symbol: the symbolic label if there is one (§6.6.5).

    The symbolic view of the transformed circuit carries ``parameters["simbolico"]``
    (``s*L1``, ``1/(s*C1)``…); when present it wins over the numeric value, and
    the fallbacks are unchanged (the value, or the polarity of a semiconductor).
    The string always comes from the domain — the canvas never recalculates.

    Since 2026-11-14 the value is written in engineering notation (§6.9:
    ``4,7 kΩ``, ``10 µF``): exact when it has at most 4 significant figures,
    else rounded to 4 and marked ``≈`` (a computed ``503,14282… Ω`` used to be
    drawn with ~30 digits). ``prefijos_si.valor_ingenieria`` does it.
    """
    from academic_core.domain.circuits.circuits.prefijos_si import valor_ingenieria
    params = comp.parameters or {}
    simbolico = str(params.get("simbolico") or "")
    if simbolico:
        return simbolico
    if comp.value is not None:
        return valor_ingenieria(comp.value)
    return str(params.get("polarity", ""))


# -- symbols -----------------------------------------------------------------------------------------
def draw_symbol(p: QPainter, ctype: str, u: float, polarity: str = "",
                style: SymbolStyle | None = None, iface=None) -> None:
    """Draw ``ctype`` centred on the origin; ``u`` is one grid unit in pixels. Pins sit at +-2u.

    ``style`` only changes the glyphs that differ between standards (the resistor).
    ``iface`` is a block's pin interface, which sizes its box; without one the
    box is the smallest (§7.7)."""
    t = ctype.upper()
    est = style or get_style(None)
    line = p.drawLine

    def seg(x1, y1, x2, y2):
        line(QPointF(x1 * u, y1 * u), QPointF(x2 * u, y2 * u))

    def poly(points):
        p.drawPolyline(QPolygonF([QPointF(x * u, y * u) for x, y in points]))

    def circle(r, cx=0.0, cy=0.0):
        p.drawEllipse(QPointF(cx * u, cy * u), r * u, r * u)

    def arrow(x, y, dx, dy, size=0.22):
        ang = math.atan2(dy, dx)
        tip = QPointF(x * u, y * u)
        pts = [tip] + [QPointF(tip.x() - size * u * math.cos(ang + s * 0.45),
                               tip.y() - size * u * math.sin(ang + s * 0.45)) for s in (-1, 1)]
        p.setBrush(p.pen().color())
        p.drawPolygon(QPolygonF(pts))
        p.setBrush(Qt.BrushStyle.NoBrush)

    p.setBrush(Qt.BrushStyle.NoBrush)
    if t == "R":
        if est.resistor == "zigzag":
            poly([(-2, 0), (-1, 0), (-0.75, -0.4), (-0.25, 0.4), (0.25, -0.4), (0.75, 0.4), (1, 0), (2, 0)])
        else:  # IEC 60617: a plain rectangle with leads
            seg(-2, 0, -1, 0); seg(1, 0, 2, 0)
            p.drawRect(QRectF(-1 * u, -0.4 * u, 2 * u, 0.8 * u))
    elif t == "C":
        seg(-2, 0, -0.25, 0); seg(0.25, 0, 2, 0); seg(-0.25, -0.6, -0.25, 0.6); seg(0.25, -0.6, 0.25, 0.6)
    elif t == "L":
        seg(-2, 0, -1, 0); seg(1, 0, 2, 0)
        for i in range(4):
            p.drawArc(QRectF((-1 + i * 0.5) * u, -0.25 * u, 0.5 * u, 0.5 * u), 0, 180 * 16)
    elif t in "VI":
        seg(0, -2, 0, -1); seg(0, 1, 0, 2); circle(1)
        if t == "V":
            seg(-0.15, -0.55, 0.15, -0.55); seg(0, -0.7, 0, -0.4); seg(-0.15, 0.55, 0.15, 0.55)
        else:
            seg(0, 0.55, 0, -0.45); arrow(0, -0.6, 0, -1)
    elif t == "D":
        seg(-2, 0, -0.5, 0); seg(0.5, 0, 2, 0); seg(0.5, -0.6, 0.5, 0.6)
        p.drawPolygon(QPolygonF([QPointF(-0.5 * u, -0.6 * u), QPointF(-0.5 * u, 0.6 * u), QPointF(0.5 * u, 0)]))
    elif t == "Q":
        seg(-2, 0, -0.4, 0); seg(-0.4, -0.9, -0.4, 0.9)
        poly([(-0.4, -0.45), (1, -1), (1, -2)]); poly([(-0.4, 0.45), (1, 1), (1, 2)])
        circle(1.45, 0.2, 0)
        if str(polarity).upper() == "PNP":
            arrow(0.0, 0.6, -1.4, -0.55)   # emitter arrow points at the base
        else:
            arrow(0.75, 0.9, 1.4, 0.55)    # NPN: away from the base
    elif t in "MJ":
        seg(-2, 0, -0.9, 0)
        seg(-0.9, -0.8, -0.9, 0.8)
        seg(-0.55, -0.85, -0.55, 0.85) if t == "M" else seg(-0.55, -0.85, -0.55, 0.85)
        poly([(-0.55, -0.6), (1, -0.6), (1, -2)]); poly([(-0.55, 0.6), (1, 0.6), (1, 2)])
        if t == "M":
            seg(-0.55, 0, 2, 0)
            arrow(-0.45, 0, 0.6, 0) if "N" in str(polarity).upper() else arrow(1, 0, -0.6, 0)
    elif t in "EGHF":
        seg(0, -2, 0, -1.2); seg(0, 1.2, 0, 2)
        p.drawPolygon(QPolygonF([QPointF(0, -1.2 * u), QPointF(1.2 * u, 0), QPointF(0, 1.2 * u), QPointF(-1.2 * u, 0)]))
        f = QFont(p.font()); f.setPointSizeF(max(u * 0.55, 6)); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(-u, -u * 0.6, 2 * u, 1.2 * u), int(Qt.AlignmentFlag.AlignCenter), t)
    elif t == "O":
        seg(-2, -1, -1.4, -1); seg(-2, 1, -1.4, 1); seg(1.4, 0, 2, 0)
        p.drawPolygon(QPolygonF([QPointF(-1.4 * u, -1.8 * u), QPointF(-1.4 * u, 1.8 * u), QPointF(1.4 * u, 0)]))
        f = QFont(p.font()); f.setPointSizeF(max(u * 0.6, 6)); p.setFont(f)
        p.drawText(QPointF(-1.25 * u, -0.85 * u), "+"); p.drawText(QPointF(-1.25 * u, 1.3 * u), "−")
    elif t == "T":
        seg(-2, -1, -1, -1); seg(-2, 1, -1, 1); seg(1, -1, 2, -1); seg(1, 1, 2, 1)
        for side in (-1, 1):
            path = QPainterPath()
            for i in range(4):
                path.arcMoveTo(QRectF(side * 1.0 * u - 0.25 * u, (-1 + i * 0.5) * u, 0.5 * u, 0.5 * u), 90)
                path.arcTo(QRectF(side * 1.0 * u - 0.25 * u, (-1 + i * 0.5) * u, 0.5 * u, 0.5 * u), 90, -180 * side)
            p.drawPath(path)
        seg(-0.1, -1, -0.1, 1); seg(0.1, -1, 0.1, 1)
    elif t == "Z":
        # línea de transmisión ideal (§8.13): un cilindro (conductor y retorno)
        seg(-2, -1, -1.2, -1); seg(-1.2, -1, -1.2, -0.5); seg(1.2, -1, 2, -1); seg(1.2, -1, 1.2, -0.5)
        seg(-2, 1, -1.2, 1); seg(-1.2, 1, -1.2, 0.5); seg(1.2, 1, 2, 1); seg(1.2, 1, 1.2, 0.5)
        seg(-1.2, -0.5, 1.2, -0.5); seg(-1.2, 0.5, 1.2, 0.5)
        p.drawEllipse(QRectF(-1.45 * u, -0.5 * u, 0.5 * u, 1.0 * u))
        p.drawEllipse(QRectF(0.95 * u, -0.5 * u, 0.5 * u, 1.0 * u))
    elif t == "X":
        # Bloque (§7.7): el cuerpo lo dimensiona la interfaz de la instancia y
        # el lienzo le da el relleno (trae el pincel puesto); los rabillos hasta
        # el pin, el nombre de la hoja, la referencia y las etiquetas los pinta
        # aparte, sin girar, para que se lean con la pieza rotada o reflejada.
        x0, y0, x1, y1 = block_box(iface or ())
        p.drawRect(QRectF(x0 * u, y0 * u, (x1 - x0) * u, (y1 - y0) * u))


def ground_symbol(p: QPainter, u: float) -> None:
    p.drawLine(QPointF(0, 0), QPointF(0, 0.6 * u))
    for i, half in enumerate((0.55, 0.36, 0.17)):
        y = (0.6 + i * 0.2) * u
        p.drawLine(QPointF(-half * u, y), QPointF(half * u, y))


def symbol_icon(ctype: str, colour: QColor, size: int = 34,
                style: SymbolStyle | None = None) -> QIcon:
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(colour, 2.4))
    p.translate(size, size)
    draw_symbol(p, ctype, size / 2.9, style=style)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


# -- the canvas -------------------------------------------------------------------------------------
def _ease(p: float, name: str = "ease-in-out") -> float:
    """Curva del morph entre pasos (§6.10). ``smoothstep`` por defecto."""
    p = min(1.0, max(0.0, p))
    if name == "linear":
        return p
    if name == "ease-in":
        return p * p
    if name == "ease-out":
        return 1.0 - (1.0 - p) ** 2
    return p * p * (3.0 - 2.0 * p)


#: §7.12 nivel de detalle: por debajo de este tamaño de rejilla (px) las etiquetas de 8 pt de
#: cada pieza se solapan y no se leen; se dejan de pintar (con los puntos de pin y el
#: antialias) y vuelven al acercarse. El circuito, los cables y las selecciones se pintan siempre.
LOD_U = 10.0


def _pixmap_de_sprite(lado: int, dpr: float) -> tuple[QPixmap, float]:
    """Un pixmap transparente de ``lado`` px lógicos a la resolución real de la pantalla.

    Con escala de pantalla > 100 % (``dpr`` > 1), un sprite de escala 1 se
    reescala en cada ``drawPixmap``, que era lo más caro del cuadro en Windows
    (§7.12, 2026-11-05). Pintado a ``dpr`` se copia sin reescalar. Con ``dpr`` = 1
    es el mismo pixmap de antes. Devuelve el pixmap y su medio lado lógico.
    """
    fisico = max(1, math.ceil(lado * dpr - 1e-9))
    pm = QPixmap(fisico, fisico)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    return pm, fisico / dpr / 2.0


class SchematicView(QWidget):
    """Draws a circuit and turns mouse and keys into edit requests."""

    #: Atajos de pintado de §7.12 (2026-11-05). Con ``False`` el lienzo pinta por
    #: el camino general de antes, pieza a pieza y red a red: es el oráculo de las
    #: pruebas, que exigen la misma imagen píxel a píxel por los dos caminos.
    _ATAJOS_712 = True

    place_requested = Signal(str, int, int)        # type, grid x, grid y
    moved_many = Signal(object)                    # ((refs...), dx, dz): one edit for the whole drag
    connect_requested = Signal(object, object)     # (ref, pin), (ref, pin)
    reconnect_requested = Signal(object, object)   # (ref, pin), (ref, pin): mover el extremo
    ground_requested = Signal(str, str)
    detach_requested = Signal(str, str)
    rotate_requested = Signal(str)
    delete_requested = Signal(str)
    arrange_requested = Signal(str)                # "align:left", "distribute:h", "mirror:v" ...
    edit_requested = Signal(str)                   # double click: change value / model
    rename_net_requested = Signal(str)             # net name
    selection_changed = Signal(object)             # frozenset of refs
    red_elegida = Signal(object)                   # CI-7 ola 41: red bajo un clic (o None)
    navegar = Signal(int)                          # read-only view: step -1 / +1
    palette_requested = Signal()                   # «/»: paleta de órdenes (§7.11)
    tool_changed = Signal(str)
    hint = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.circuit = None
        self.tokens = None                         # colores; None: los guardados en Ajustes
        self.ultimas_etiquetas: dict = {}          # §6.9: ref -> (candidata, cajas, textos), último pintado
        self.saltos_en_cruces = False              # §6.9 opcional: salto donde se cruzan dos redes
        self.ultimos_saltos: list = []             # [(punto px, red horizontal, red vertical)]
        self._layout_rev = 0                       # bumped on in-place layout moves (pin cache)
        self.tool = "select"                       # select | wire | ground | place:<type>
        self.layout: dict[str, tuple[int, int, int]] = {}
        self.selection = Selection()               # multi-selection of refs (canvas core)
        self.style = get_style(None)               # IEC by default (D5)
        self.voltages: dict[str, str] = {}         # net -> "2.5 V", shown after a run
        self.read_only = False                     # the transform view draws but does not edit
        self.seleccionable = False                 # CI-7 ola 28: solo lectura, pero el clic elige
        self.elige_red = False                     # CI-7 ola 41: solo lectura, el clic elige una red
        self.highlights: dict[str, str] = {}       # ref -> changed|new|removed (transform view)
        self.ghosts: list = []                     # [(ctype, pos, ref, reason)] drawn faint (L6)
        self.anotaciones: list = []                # anotaciones del usuario (L12, §6.3)
        self.layers: dict[str, bool] = {           # toggleable drawing layers (§6.8.1)
            "esquema": True, "valores": True, "redes": True,
            "sustituciones": True, "fantasmas": False,
            "resultados": True, "region": True, "hipotesis": True,
            "puertos": True, "potencia": False, "fase": True,
            "ruido": False, "anotaciones": True,
        }
        self.capas: dict = {}                      # datos por capa del paso (L3/L4/L7/L8/L9/L11)
        self._anim: dict | None = None             # morph: fundido del elemento sustituido
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._anim_tick)
        self.viewport = Viewport(grid=GRID)
        self._index = SpatialIndex(cell=8.0)
        self._drag: tuple[QPointF, dict[str, tuple[int, int, int]]] | None = None
        self._marquee: QRectF | None = None
        self._marquee_origin: QPointF | None = None
        self._wire_from: tuple[str, str] | None = None
        self._cursor = QPointF()
        self._hover_pin: tuple[str, str] | None = None
        self.red_resaltada: str | None = None      # CI-7 ola 39: red marcada desde una traza
        self._panning: QPointF | None = None
        self._minimap_drag = False
        self._auto_fit = True
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(300, 280)
        self.setAccessibleName("Editor de esquemas")
        self._ayuda_accesible = ("Lienzo del esquema. Elige una herramienta en la paleta y haz clic; "
                                 "Supr borra, R gira, E refleja, Esc vuelve a seleccionar. Mayús+clic "
                                 "o arrastrar en vacío seleccionan varios. Tab y Mayús+Tab recorren "
                                 "las piezas; «/» abre la paleta, donde «conectar R1.2 R2.1» cablea.")
        self.setAccessibleDescription(self._ayuda_accesible)

    # -- data ------------------------------------------------------------------------------------
    def set_circuit(self, circuit, fit: bool = True) -> None:
        # CI-7 ola 42: una red marcada desde una gráfica es de *ese* circuito; si
        # cambia la netlist (una edición), la marca se quita en vez de quedar vieja
        if self.red_resaltada is not None and (
                circuit is None or self.circuit is None
                or circuit.to_netlist() != self.circuit.to_netlist()):
            self.red_resaltada = None
        self.circuit = circuit
        self.layout = S.layout(circuit) if circuit is not None else {}
        self._layout_rev += 1
        if circuit is not None:
            vivas = {c.ref.upper() for c in circuit.components}
            if self.selection.ids - vivas:
                self._set_selection(Selection(frozenset(self.selection.ids & vivas)), notify=False)
        self._wire_from = None
        self._rebuild_index()
        self._anuncia_seleccion()          # CI-16 A5: el valor o las redes pueden haber cambiado
        if fit:
            self._auto_fit = True
            self.fit()
        self.update()

    def set_voltages(self, voltages: dict[str, str]) -> None:
        self.voltages = dict(voltages)
        self.update()

    def set_highlight(self, highlights: dict | None = None,
                      ghosts: list | None = None) -> None:
        """Refs of the current step (``ref -> role``) and the ghosts it left (L5/L6)."""
        self.highlights = dict(highlights or {})
        self.ghosts = list(ghosts or [])
        self.update()

    def set_anotaciones(self, anotaciones: list | None = None) -> None:
        """Anotaciones del usuario que dibuja la capa L12 (§6.3).

        Cada una es ``{kind, anchor, data}`` con ``kind`` en ``text`` / ``arrow``
        / ``region`` / ``probe`` / ``note``. Solo **dibujo**: no toca el circuito.
        """
        self.anotaciones = list(anotaciones or [])
        self.update()

    def set_layers(self, **layers) -> None:
        """Toggle drawing layers by name; unknown names are ignored (§6.8.1)."""
        self.layers.update({k: bool(v) for k, v in layers.items()
                            if k in self.layers})
        self.update()

    def set_capas(self, capas: dict | None = None) -> None:
        """Per-step layer data (L3/L4/L7/L8/L9/L11), computed by the domain."""
        self.capas = dict(capas or {})
        self.update()

    def recolocar(self, ref: str, gx: int, gy: int) -> None:
        """Move an already-laid-out part (drops a new one in the old one's slot)."""
        ref = ref.upper()
        if ref in self.layout and self.circuit is not None:
            _, _, rot = self.layout[ref]
            self.layout[ref] = (int(gx), int(gy), rot)
            self._layout_rev += 1
            if ref in self._index:
                # el índice sigue a la pieza: sin esto el culling y el clic la
                # buscaban en su sitio anterior (§7.12, hallado el 2026-11-05)
                self._index.move(ref, self._body_bounds(ref))
            self.update()

    def start_morph(self, ghost, destinos, connector, label, duration) -> None:
        """Fade the substituted part out and the new one in, joined by a link.

        ``ghost`` = (ctype, (x, y, rot), ref, reason) or None; ``destinos`` is
        the new refs to fade in; ``connector`` = ((x1, y1), (x2, y2)) or None;
        ``duration`` in ms (0 = instant, e.g. reduced motion).
        """
        if duration <= 0 or self.circuit is None:
            self._anim = None
            self._anim_timer.stop()
            self.update()
            return
        self._anim = {"p": 0.0, "dur": int(duration), "ghost": ghost,
                      "fade_in": {r.upper() for r in (destinos or ())},
                      "conn": connector, "label": label or ""}
        self._anim_timer.start()
        self.update()

    def _anim_tick(self) -> None:
        if self._anim is None:
            self._anim_timer.stop()
            return
        self._anim["p"] += self._anim_timer.interval() / max(1, self._anim["dur"])
        if self._anim["p"] >= 1.0:
            self._anim = None
            self._anim_timer.stop()
        self.update()

    def _fade(self, ref: str) -> float:
        a = self._anim
        if a is not None and ref in a["fade_in"]:
            return _ease(a["p"])
        return 1.0

    def _candidatas_etiqueta(self, centro: QPointF, vertical: bool, cuerpo: QRectF,
                             ref: str, sub: str, fm: QFontMetricsF) -> list:
        """§6.9: posiciones posibles de «referencia + valor»; la primera es la de siempre.

        Cada candidata es ``[(punto_base, texto), …]``: una línea por texto, el
        valor siempre debajo de la referencia o en su sitio de siempre.
        """
        u = self.u
        lh = fm.height()
        ancho = max(fm.horizontalAdvance(ref), fm.horizontalAdvance(sub) if sub else 0.0)
        sep = 0.3 * u

        def bloque(x: float, y_ref: float) -> list:
            out = [(QPointF(x, y_ref), ref)]
            if sub:
                out.append((QPointF(x, y_ref + lh), sub))
            return out

        a, d = fm.ascent(), fm.descent()
        derecha = cuerpo.right() + sep
        izquierda = cuerpo.left() - sep - ancho
        arriba = cuerpo.top() - sep - d - (lh if sub else 0.0)       # base de la referencia
        abajo = cuerpo.bottom() + sep + a
        medio = centro.y() - (lh if sub else 0.0) / 2 + (a - d) / 2
        if vertical:
            ref_at = centro + QPointF(u * 1.5, -u * 0.2)
            siempre = [(ref_at, ref)] + ([(ref_at + QPointF(0, u * 0.8), sub)] if sub else [])
            otras = [bloque(izquierda, ref_at.y()), bloque(derecha, medio - lh),
                     bloque(derecha, medio + lh), bloque(centro.x() - ancho / 2, arriba),
                     bloque(centro.x() - ancho / 2, abajo)]
        else:
            ref_at = centro + QPointF(-u * 0.6, -u * 1.0)
            siempre = [(ref_at, ref)] + ([(ref_at + QPointF(0, u * 2.4), sub)] if sub else [])
            otras = [bloque(ref_at.x(), arriba), bloque(ref_at.x(), abajo),
                     bloque(derecha, medio), bloque(izquierda, medio)]
        return [siempre, *otras]

    def set_saltos(self, activo: bool) -> None:
        """§6.9 (opcional): dibujar un salto donde se cruzan cables de redes distintas."""
        self.saltos_en_cruces = bool(activo)
        self.update()

    def _pinta_saltos(self, p: QPainter, tramos: dict, plumas: dict, papel: QColor) -> None:
        """El horizontal salta por encima del vertical: hueco de papel y medio círculo."""
        from academic_core.ui.canvas.cruces import cruces
        r = max(3.0, 0.3 * self.u)
        self.ultimos_saltos = []
        for (x, y), red_h, red_v in cruces(tramos):
            c = self.to_px(x, y)
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(papel)
            p.drawRect(QRectF(c.x() - r, c.y() - r * 0.6, 2 * r, 1.2 * r))   # borra el cruce
            p.setPen(plumas[red_v])
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))  # el vertical sigue
            p.setPen(plumas[red_h])
            p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 0, 180 * 16)  # el salto
            p.restore()
            self.ultimos_saltos.append((c, red_h, red_v))

    def _pinta_etiquetas(self, p: QPainter, pendientes: list, fuente: QFont, dim: QColor,
                         papel: QColor, cajas_redes: list) -> None:
        """§6.9 (ola 53): coloca «referencia + valor» sin solapar y lo pinta con halo de papel.

        Obstáculos: el cuerpo de cada pieza (sus pines y su centro, con 0,4 de
        margen, como el índice de selección) y los nombres de red ya pintados.
        Lo demás (cables, tensiones de pin, capas L4–L10) no se evita: el halo
        deja la etiqueta legible encima de un cable.
        """
        from academic_core.ui.canvas.etiquetas import Peticion, coloca
        self.ultimas_etiquetas = {}
        if not pendientes:
            return
        fm = QFontMetricsF(fuente)
        u = self.u
        cuerpos: dict = {}
        for c in self.circuit.components:
            r = c.ref.upper()
            if r not in self.layout:
                continue
            x, y, _rot = self.layout[r]
            pts = [(x, y), *S.pin_positions(c, self.layout[r]).values()]
            b = Bounds.of(pts, pad=0.4)
            a0, a1 = self.to_px(b.x0, b.y0), self.to_px(b.x1, b.y1)
            cuerpos[r] = QRectF(a0, a1).normalized()
        obst = [(q.left(), q.top(), q.right(), q.bottom()) for q in cuerpos.values()]
        obst += [(q.left(), q.top(), q.right(), q.bottom()) for q in cajas_redes]
        peticiones, lineas = [], {}
        for ref, centro, vertical, sub, _col, _part in pendientes:
            cands = self._candidatas_etiqueta(centro, vertical, cuerpos[ref], ref, sub, fm)
            lineas[ref] = cands
            peticiones.append(Peticion(ref, tuple(
                tuple(_tupla(_caja_texto(fm, at, t)) for at, t in g) for g in cands)))
        marco = (0.0, 0.0, float(self.width()), float(self.height()))
        # el mismo dibujo (pasar el ratón, animaciones) no vuelve a colocar nada
        clave = (tuple(peticiones), tuple(obst), marco)
        cache = getattr(self, "_cache_etiquetas", None)
        if cache is not None and cache[0] == clave:
            elegida = cache[1]
        else:
            elegida = coloca(peticiones, obst, marco)
            self._cache_etiquetas = (clave, elegida)
        # el halo: el mismo texto en color papel, corrido en 8 direcciones. Con
        # ``QPainterPath.addText`` + ``strokePath`` el primer pintado de un glifo
        # salía distinto de los siguientes (cazado por test_resalta_red_del_esquema)
        r = max(1.0, 0.075 * u)
        corrimientos = [QPointF(r * dx, r * dy) for dx, dy in
                        ((1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (-0.7, 0.7),
                         (0.7, -0.7), (-0.7, -0.7))]
        for ref, _centro, _vertical, sub, col, part in pendientes:
            k = elegida[ref]
            grupo = lineas[ref][k]
            p.setOpacity(part)
            for n, (at, texto) in enumerate(grupo):
                p.setPen(papel)
                for d in corrimientos:
                    p.drawText(at + d, texto)                # el halo: papel alrededor
                p.setPen(col if n == 0 else dim)
                p.drawText(at, texto)                        # texto de verdad (SVG, PDF)
            self.ultimas_etiquetas[ref] = (k, [_caja_texto(fm, at, t) for at, t in grupo],
                                           [t for _at, t in grupo])
        p.setOpacity(1.0)

    def _halo(self, ref: str) -> float:
        a = self._anim
        if a is not None and ref in a["fade_in"]:
            return max(0.0, 1.0 - _ease(a["p"]))
        return 0.0

    def set_style(self, style: str | SymbolStyle) -> None:
        self.style = get_style(style if isinstance(style, str) else style.id)
        self.update()

    def style_id(self) -> str:
        return self.style.id

    def exporta_imagen(self, ruta: str) -> None:
        """Guarda el lienzo como SVG (vectorial) o PNG, según la extensión.

        Se genera **en memoria** y se escribe de forma atómica con `escribe_fichero` (no a
        través de un enlace simbólico, el fichero anterior intacto si algo falla). Un destino
        que no se puede escribir da `OSError`: antes el SVG a una carpeta inexistente «salía
        bien» sin crear nada y la interfaz decía «Guardado en …».
        """
        from pathlib import Path

        from PySide6.QtCore import QBuffer, QByteArray, QIODevice

        from academic_core.application.circuits_archivos import escribe_fichero
        destino = Path(ruta)
        ext = destino.suffix.lower()
        if ext not in (".svg", ".png"):
            raise ValueError(f"formato {ext or '(sin extensión)'} no admitido: usa .svg o .png")
        if not destino.parent.is_dir():
            raise FileNotFoundError("la carpeta de destino no existe")
        datos = QByteArray()                       # tiene que vivir más que el buffer
        buf = QBuffer(datos)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        if ext == ".svg":
            from PySide6.QtCore import QRect, QSize
            from PySide6.QtSvg import QSvgGenerator
            gen = QSvgGenerator()
            gen.setOutputDevice(buf)
            gen.setSize(QSize(self.width(), self.height()))
            gen.setViewBox(QRect(0, 0, self.width(), self.height()))
            gen.setTitle(self.circuit.name if self.circuit is not None else "esquema")
            self.render(gen)
        elif not self.grab().save(buf, "PNG"):
            raise OSError("no se pudo generar el PNG")
        buf.close()
        contenido = bytes(datos)
        if not contenido:
            raise OSError("no se pudo generar la imagen")
        escribe_fichero(destino, contenido, sobrescribir=True)

    def select_all(self) -> None:
        if self.circuit is not None:
            self._set_selection(Selection(frozenset(c.ref.upper() for c in self.circuit.components)))

    def clear_selection(self) -> None:
        self._set_selection(Selection())

    def _set_selection(self, selection: Selection, notify: bool = True) -> None:
        self.selection = selection
        if notify:
            self.selection_changed.emit(frozenset(selection.ids))
        self._anuncia_seleccion()
        self.update()

    # -- CI-16 A2 y A5: recorrer las piezas con Tab y decir cuál está elegida ------------------
    def descripcion_seleccion(self) -> str:
        """Lo que lee un lector de pantalla de la selección (A5); vacío si no hay."""
        from academic_core.domain.circuits.circuits.editor_ayudas import describe_componente
        if self.circuit is None or not self.selection.ids:
            return ""
        por_ref = {c.ref.upper(): c for c in self.circuit.components}
        elegidas = [por_ref[r.upper()] for r in sorted(self.selection.ids) if r.upper() in por_ref]
        if len(elegidas) == 1:
            return describe_componente(elegidas[0])
        if not elegidas:
            return ""
        return f"{len(elegidas)} piezas seleccionadas: " + ", ".join(c.ref for c in elegidas)

    def descripcion_esquema(self) -> str:
        """Lo que lee un lector de pantalla del lienzo sin selección (CI-16 A6): componentes y
        conexiones (`editor_ayudas.describe_esquema`) y, después, cómo se maneja."""
        ayuda = getattr(self, "_ayuda_accesible", "")
        if self.circuit is None:
            return ayuda
        from academic_core.domain.circuits.circuits.editor_ayudas import describe_esquema

        return f"{describe_esquema(self.circuit)} {ayuda}".strip()

    def _anuncia_seleccion(self) -> None:
        """La descripción accesible del lienzo pasa a ser la de la selección; sin selección, la
        descripción del esquema entero (CI-16 A6) seguida de la ayuda. Se avisa a la
        tecnología de apoyo del cambio."""
        texto = self.descripcion_seleccion() or self.descripcion_esquema()
        if texto == self.accessibleDescription():
            return
        self.setAccessibleDescription(texto)
        from PySide6.QtGui import QAccessible, QAccessibleEvent
        if QAccessible.isActive():
            QAccessible.updateAccessibility(
                QAccessibleEvent(self, QAccessible.Event.DescriptionChanged))

    def focusNextPrevChild(self, siguiente: bool) -> bool:  # noqa: N802 - Qt override
        """Tab / Mayús+Tab dentro del lienzo: la pieza siguiente en orden topológico
        (`editor_ayudas.orden_topologico`). Pasada la última (o antes de la primera) el
        foco sale del lienzo como siempre: el teclado no queda atrapado."""
        if self.read_only or self.circuit is None or not self.circuit.components \
                or not self.hasFocus():
            return super().focusNextPrevChild(siguiente)
        from academic_core.domain.circuits.circuits.editor_ayudas import orden_topologico
        orden = [r.upper() for r in orden_topologico(self.circuit)]
        actual = self.selected.upper() if self.selected else None
        if actual not in orden:
            i = 0 if siguiente else len(orden) - 1
        else:
            i = orden.index(actual) + (1 if siguiente else -1)
        if 0 <= i < len(orden):
            self.selected = orden[i]
            self.hint.emit(self.descripcion_seleccion())
            return True
        self.selected = None
        return super().focusNextPrevChild(siguiente)

    @property
    def selected(self) -> str | None:
        return next(iter(self.selection.ids)) if len(self.selection.ids) == 1 else None

    @selected.setter
    def selected(self, ref: str | None) -> None:
        self._set_selection(Selection(frozenset({ref})) if ref else Selection())

    @property
    def selected_refs(self) -> tuple[str, ...]:
        return tuple(sorted(self.selection.ids))

    def set_tool(self, tool: str) -> None:
        self.tool = tool
        self._wire_from = None
        self.setCursor(Qt.CursorShape.ArrowCursor if tool == "select" else Qt.CursorShape.CrossCursor)
        self.tool_changed.emit(tool)
        self.hint.emit({"select": "Clic: seleccionar. Mayús+clic: añadir a la selección; arrastra en vacío para "
                                  "un recuadro; arrastra desde un pin hasta otro para reconectar el cable.",
                        "wire": "Cable: clic en un pin y luego en otro para conectarlos.",
                        "ground": "Tierra: clic en un pin para conectarlo al nodo 0."}.get(
                            tool, "Clic en el lienzo para colocar. Esc termina."))
        self.update()

    # -- geometry --------------------------------------------------------------------------------
    @property
    def u(self) -> float:
        return self.viewport.unit()

    @property
    def _pan(self) -> QPointF:  # kept as a name the tests and callers already use
        return QPointF(self.viewport.pan_x, self.viewport.pan_y)

    @_pan.setter
    def _pan(self, value: QPointF) -> None:
        self.viewport.pan_x, self.viewport.pan_y = value.x(), value.y()

    @property
    def _zoom(self) -> float:
        return self.viewport.zoom

    @_zoom.setter
    def _zoom(self, value: float) -> None:
        self.viewport.zoom = value

    def to_px(self, gx: float, gy: float) -> QPointF:
        return QPointF(*self.viewport.to_px(gx, gy))

    def to_grid(self, pt: QPointF) -> tuple[int, int]:
        return self.viewport.to_grid(pt.x(), pt.y())

    def _to_grid_f(self, pt: QPointF) -> tuple[float, float]:
        u = self.u
        return (pt.x() - self.viewport.pan_x) / u, (pt.y() - self.viewport.pan_y) / u

    def _pins(self) -> dict[tuple[str, str], tuple[int, int]]:
        """Grid position of every pin, cached until the circuit or the layout changes (§7.12).

        The key is the circuit object, the layout dict and a revision bumped on
        every in-place move of the layout (``recolocar`` and the drag), so a
        cached map is never stale. Callers must not mutate the result.
        """
        if self.circuit is None:
            return {}
        clave = (id(self.circuit), len(self.circuit.components), id(self.layout),
                 self._layout_rev)
        cache = getattr(self, "_pins_cache", None)
        if cache is not None and cache[0] == clave and cache[2] is self.circuit:
            return cache[1]
        out = {}
        for c in self.circuit.components:
            ref = c.ref.upper()
            for pin, pos in S.pin_positions(c, self.layout[ref]).items():
                out[(ref, pin)] = pos
        self._pins_cache = (clave, out, self.circuit)
        return out

    def _geometria_redes(self) -> list:
        """``[(net, pins ordenados, Bounds)]`` cacheado con el mapa de pines (§7.12)."""
        pins = self._pins()
        cache = getattr(self, "_geo_cache", None)
        if cache is not None and cache[0] is pins:
            return cache[1]
        out = []
        for net, members in self._nets().items():
            pts = sorted({pins[m] for m in members})
            out.append((net, pts, Bounds.of(pts) if pts else None, S.base_de_bus(net)))
        self._geo_cache = (pins, out, S.buses_de(self.circuit))
        return out

    def _lineas_vista_general(self) -> tuple[dict, list, list]:
        """Los cables normales en px **sin el pan**, por escala (§7.12).

        Devuelve ``({net: [QLineF]}, todas, especiales)``: las líneas de cada red
        normal, todas ellas juntas en el orden de las redes, y las entradas de
        ``_geometria_redes`` que no son normales (tierra y buses). Es lo que la
        vista general pinta de una vez con ``drawLines``: cada punto es
        ``gx * u`` y el pan se suma con ``translate``, que da el mismo
        ``gx * u + pan`` que ``to_px``. Se renueva con la geometría de redes
        (circuito, colocación) y con la escala; desplazar no la toca.
        """
        geo = self._geometria_redes()
        u = self.u
        cache = getattr(self, "_lineas_cache", None)
        if cache is not None and cache[0] is geo and cache[1] == u:
            return cache[2]
        por_red: dict = {}
        todas: list = []
        especiales: list = []
        for entrada in geo:
            net, pts, _caja, base = entrada
            if not pts:
                continue
            if net == S.GROUND or base is not None:
                especiales.append(entrada)
                continue
            lineas = []
            for a, b in pairwise(pts):
                cam = [QPointF(gx * u, gy * u) for gx, gy in orthogonal(a, b)]
                lineas.extend(QLineF(u0, u1) for u0, u1 in zip(cam, cam[1:]))
            por_red[net] = lineas
            todas.extend(lineas)
        out = (por_red, todas, especiales)
        self._lineas_cache = (geo, u, out)
        return out

    def _piezas_vista(self) -> list:
        """``[(comp, REF, es_bloque, (TIPO, polaridad), espejo)]``, cacheado con los pines (§7.12).

        Lo que el bucle de piezas recalculaba en cada cuadro y solo depende del
        circuito; misma clave y mismas garantías que ``_pins``.
        """
        self._pins()
        clave = self._pins_cache[0]
        cache = getattr(self, "_piezas_cache", None)
        if cache is not None and cache[0] == clave and cache[1] is self.circuit:
            return cache[2]
        out = []
        for c in self.circuit.components:
            tipo = c.type.upper()
            out.append((c, c.ref.upper(), tipo == S.BLOCK,
                        (tipo, str((c.parameters or {}).get("polarity", ""))), S.mirror_of(c)))
        self._piezas_cache = (clave, self.circuit, out)
        return out

    def _buses(self) -> dict:
        """``S.buses_de`` cacheado con la geometría de redes (§7.12)."""
        self._geometria_redes()
        return self._geo_cache[2]

    def _nets(self) -> dict:
        """``S.nets_of`` of the shown circuit, cached per circuit object (§7.12)."""
        clave = (id(self.circuit), len(self.circuit.components))
        cache = getattr(self, "_nets_cache", None)
        if cache is not None and cache[0] == clave and cache[2] is self.circuit:
            return cache[1]
        nets = S.nets_of(self.circuit)
        self._nets_cache = (clave, nets, self.circuit)
        return nets

    def _por_ref(self) -> dict:
        """``{REF: component}`` of the shown circuit, cached like ``_nets``."""
        cache = getattr(self, "_ref_cache", None)
        if cache is not None and cache[0] is self.circuit and cache[1] == len(self.circuit.components):
            return cache[2]
        mapa = {c.ref.upper(): c for c in self.circuit.components}
        self._ref_cache = (self.circuit, len(self.circuit.components), mapa)
        return mapa

    def _net_hover(self) -> str | None:
        """La red del pin bajo el cursor; el resaltado de toda la red (§7.2, A4)."""
        if self.circuit is None:
            return None
        if self._hover_pin is None:
            return self.red_resaltada      # sin pin bajo el cursor: la red marcada desde una gráfica
        href, hpin = self._hover_pin
        comp = next((c for c in self.circuit.components
                     if c.ref.upper() == href), None)
        return comp.pins.get(hpin) if comp is not None else None

    def red_en(self, pt: QPointF) -> str | None:
        """CI-7 ola 41: la red de un punto del esquema: la del pin bajo el
        cursor y, si no hay pin, la del cable más cercano (``None`` si nada)."""
        if self.circuit is None:
            return None
        pin = self._pin_at(pt)
        if pin:
            ref, nombre = pin
            comp = next((c for c in self.circuit.components
                         if c.ref.upper() == str(ref).upper()), None)
            if comp is not None and nombre in comp.pins:
                return comp.pins[nombre]
        return self._net_at(pt)

    def resalta_red(self, red: str | None) -> bool:
        """CI-7 ola 39 (§8.9.3): marca toda una red (cables y pines) desde una
        gráfica. ``None`` la quita. Devuelve ``False`` (sin cambiar nada) si la
        red no existe en el circuito."""
        if red is not None:
            nets = {n for c in (self.circuit.components if self.circuit else ())
                    for n in c.pins.values()}
            if red not in nets:
                return False
        self.red_resaltada = red
        self.update()
        return True

    def _body_bounds(self, ref: str, comp=None) -> Bounds:
        if comp is None:
            comp = next(c for c in self.circuit.components if c.ref.upper() == ref)
        pos = self.layout[ref]
        x, y, _ = pos
        pts = [(x, y), *S.pin_positions(comp, pos).values()]
        return Bounds.of(pts, pad=0.4)

    def _rebuild_index(self) -> None:
        self._index = SpatialIndex(cell=8.0)
        if self.circuit is None:
            return
        for c in self.circuit.components:
            ref = c.ref.upper()
            if ref in self.layout:
                self._index.insert(ref, self._body_bounds(ref, c))

    def fit(self) -> None:
        pts = list(self._pins().values())
        if pts:
            self.viewport.fit(pts, self.width(), self.height(), margin=MARGIN)
        else:
            self.viewport.zoom = 1.0
            self.viewport.pan_x = self.width() / 2
            self.viewport.pan_y = self.height() / 2

    # -- culling and mini-map --------------------------------------------------------------------
    def _visible_refs(self, vis: Bounds) -> set[str] | None:
        """Refs whose body may touch ``vis``; ``None`` while dragging (draw all).

        The index is only rebuilt on release, so mid-drag it is stale; the
        part under the mouse must answer at once, and a circuit you drag by
        hand is a small one, so a drag simply skips culling.
        """
        if self._drag is not None:
            return None
        if not self._ATAJOS_712:
            return set(self._index.query(vis))
        e = self._index.extent()
        if e is not None and vis.x0 <= e.x0 and e.x1 <= vis.x1 and vis.y0 <= e.y0 and e.y1 <= vis.y1:
            return None                  # todo cabe en la vista: la consulta daría todas
        return self._index.query_set(vis)

    def _content_bounds(self) -> Bounds | None:
        """Whole drawing in grid units, slightly padded; ``None`` if empty.

        Cacheado con el mapa de pines (§7.12): el minimapa lo pide en cada cuadro.
        """
        pins = self._pins()
        cache = getattr(self, "_contenido_cache", None)
        if cache is not None and cache[0] is pins:
            return cache[1]
        pts = list(pins.values())
        caja = Bounds.of(pts, pad=2.0) if pts else None
        self._contenido_cache = (pins, caja)
        return caja

    def _minimap(self) -> MiniMap | None:
        """Overview of the drawing plus the current view, or ``None``.

        Shown only when the drawing does not already fit on screen, so a small
        circuit is not cluttered with a map of itself.
        """
        if self.circuit is None or not self.circuit.components:
            return None
        content = self._content_bounds()
        if content is None:
            return None
        if self.width() < MINIMAP_W + 3 * MINIMAP_PAD or self.height() < MINIMAP_H + 3 * MINIMAP_PAD:
            return None
        view = self.viewport.visible_grid_box(self.width(), self.height())
        if content.width <= view.width and content.height <= view.height:
            return None
        rect = (self.width() - MINIMAP_W - MINIMAP_PAD, MINIMAP_PAD,
                float(MINIMAP_W), float(MINIMAP_H))
        return MiniMap(content, view, rect)

    def _sprite(self, c, rot: int, mir: str, col: QColor, ancho: float) -> QPixmap:
        """El símbolo de ``c`` ya pintado (girado y reflejado), cacheado (§7.12).

        Solo se usa por debajo de ``LOD_U``, donde el símbolo mide pocos píxeles;
        es el mismo ``draw_symbol`` con la misma pluma, pintado una vez por
        combinación de tipo, polaridad, giro, espejo, color, grosor, estilo y escala.
        """
        u = self.u
        pol = str((c.parameters or {}).get("polarity", ""))
        dpr = self.devicePixelRatioF()
        clave = (c.type.upper(), pol, rot % 360, mir, col.rgba(), ancho, self.style.id, round(u, 3), dpr)
        cache = self.__dict__.setdefault("_sprites", {})
        pm = cache.get(clave)
        if pm is not None:
            return pm
        if len(cache) > 512:
            cache.clear()
        pm, medio = _pixmap_de_sprite(int(math.ceil(7.0 * u + 2 * ancho)) | 1, dpr)
        q = QPainter(pm)
        q.translate(medio, medio)
        q.rotate(rot)
        if mir == "h":
            q.scale(-1, 1)
        elif mir == "v":
            q.scale(1, -1)
        q.setPen(QPen(col, ancho))
        draw_symbol(q, c.type, u, pol, style=self.style)
        q.end()
        cache[clave] = pm
        return pm

    def _sprite_fisico(self, spr: QPixmap) -> QPixmap:
        """El mismo sprite con ``devicePixelRatio`` 1, para pintarlo en px físicos (§7.12).

        Con escala de pantalla > 100 %, el pintor del widget lleva la escala en su
        matriz y cada ``drawPixmap`` toma el camino transformado de Qt (medido:
        2 000 sprites, 22 ms al 150 % frente a 6,5 ms al 100 %). Con la escala
        deshecha (``_deshaz_escala``) la matriz total es la identidad y este gemelo
        se copia por el camino rápido (4 ms a cualquier escala).
        """
        cache = self.__dict__.setdefault("_sprites_fisicos", {})
        tw = cache.get(spr.cacheKey())
        if tw is None:
            if len(cache) > 512:
                cache.clear()
            tw = QPixmap(spr)
            tw.setDevicePixelRatio(1.0)
            cache[spr.cacheKey()] = tw
        return tw

    @staticmethod
    def _deshaz_escala(p: QPainter, dpr: float) -> None:
        """Guarda el pintor y deja su matriz total en px físicos (identidad)."""
        p.save()
        p.setWorldTransform(QTransform.fromScale(1.0 / dpr, 1.0 / dpr))

    def _sprite_tierra(self, pen: QPen) -> QPixmap:
        """El símbolo de tierra ya pintado a esta escala (§7.12, como `_sprite`)."""
        u = self.u
        dpr = self.devicePixelRatioF()
        clave = ("GND", pen.color().rgba(), pen.widthF(), round(u, 3), dpr)
        cache = self.__dict__.setdefault("_sprites", {})
        pm = cache.get(clave)
        if pm is None:
            pm, medio = _pixmap_de_sprite(int(math.ceil(7.0 * u + 2 * pen.widthF())) | 1, dpr)
            q = QPainter(pm)
            q.setPen(pen)
            q.translate(medio, medio)
            ground_symbol(q, u)
            q.end()
            cache[clave] = pm
        return pm

    def _minimap_piezas(self, mm: MiniMap, color: QColor) -> QPixmap:
        """Las piezas del minimapa en un pixmap, cacheado hasta que cambie el dibujo (§7.12).

        Lo que cambia al desplazar o acercar es solo el rectángulo de la vista,
        que se pinta encima; las piezas dependen del circuito y de su colocación.
        """
        mx, my, mw, mh = mm.rect
        self._pins()
        clave = (self._pins_cache[0], mm.content, int(mw), int(mh), color.rgba())
        cache = getattr(self, "_mm_cache", None)
        if cache is not None and cache[0] == clave:
            return cache[1]
        pm = QPixmap(int(mw), int(mh))
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(color)
        for c in self.circuit.components:
            ref = c.ref.upper()
            if ref not in self.layout:
                continue
            x, y, _ = self.layout[ref]
            dx, dy, dw, dh = mm.device_box(Bounds(x - 2, y - 2, x + 2, y + 2))
            q.drawRect(QRectF(dx - mx, dy - my, max(dw, 1.5), max(dh, 1.5)))
        q.end()
        self._mm_cache = (clave, pm)
        return pm

    def centre_on(self, gx: float, gy: float) -> None:
        """Put grid point ``(gx, gy)`` at the widget's centre (mini-map click)."""
        self._auto_fit = False
        u = self.u
        self.viewport.pan_x = self.width() / 2.0 - gx * u
        self.viewport.pan_y = self.height() / 2.0 - gy * u

    def _minimap_jump(self, pt: QPointF) -> bool:
        """Pan to the mini-map point under ``pt``; ``True`` if it was inside."""
        mm = self._minimap()
        if mm is None:
            return False
        x, y, w, h = mm.rect
        if not (x <= pt.x() <= x + w and y <= pt.y() <= y + h):
            return False
        gx, gy = mm.grid_at(pt.x(), pt.y())
        self.centre_on(gx, gy)
        self.update()
        return True

    def resizeEvent(self, _e) -> None:  # noqa: N802 - Qt override
        if self.circuit is not None and self._auto_fit:
            self.fit()

    def _pin_at(self, pt: QPointF):
        best, dist = None, PIN_HIT
        for key, (gx, gy) in self._pins().items():
            d = math.hypot(self.to_px(gx, gy).x() - pt.x(), self.to_px(gx, gy).y() - pt.y())
            if d <= dist:
                best, dist = key, d
        return best

    def _component_at(self, pt: QPointF) -> str | None:
        if self.circuit is None:
            return None
        fx, fy = self._to_grid_f(pt)
        hits = self._index.at(fx, fy)
        return hits[-1] if hits else None

    def _tramos(self, net: str, gp) -> list:
        """Los puntos (en px) del cable de una red, tramo a tramo, tal como se dibuja."""
        pts: list = []
        for a, b in zip(gp, gp[1:]):
            pts.extend(self.to_px(*q) for q in orthogonal(a, b))
        return pts

    def _net_at(self, pt: QPointF) -> str | None:
        """La red cuyo cable pasa bajo el cursor (§7.2): sirve para ponerle una etiqueta."""
        if self.circuit is None:
            return None
        pins = self._pins()
        best, dist = None, WIRE_HIT
        for net, members in self._nets().items():
            if net == S.GROUND:
                continue
            gp = sorted({pins[m] for m in members})
            seg = self._tramos(net, gp)
            for u, v in zip(seg, seg[1:]):
                d = _dist_segmento(pt, u, v)
                if d < dist:
                    best, dist = net, d
        return best

    def _draw_block(self, p: QPainter, comp, label_font: QFont, pen: QPen,
                    ink: QColor, dim: QColor) -> None:
        """Leads, sheet name, reference and pin names of a block, kept upright.

        The body comes from ``draw_symbol`` inside the piece's own frame, so it
        turns and mirrors with it; the leads and the text are placed from
        ``block_pins``/``block_labels`` in absolute grid, which keeps them
        readable whatever the orientation. The reference and the sheet name
        stack above the body (in the piece's frame, so they clear the pins) and
        each pin name reads inwards from its own edge.
        """
        pos = self.layout[comp.ref.upper()]
        hx, _hy = _block_frame(comp, pos)
        ancho = max(0.0, 2.0 * hx * self.u - 10.0)   # the sheet name never spills out of the body
        p.setPen(pen)
        for _pin, _lado, (gx, gy), (ex, ey) in block_pins(comp, pos):
            p.drawLine(self.to_px(gx, gy), self.to_px(ex, ey))
        ref_font = QFont(label_font)
        small = QFont(label_font)
        small.setPointSizeF(max(7.0, label_font.pointSizeF() * 0.85))
        ref_fm, fm = QFontMetricsF(ref_font), QFontMetricsF(small)
        for text, (gx, gy), side, role in block_labels(comp, pos):
            q = self.to_px(gx, gy)
            font, metrics = (ref_font, ref_fm) if role == "ref" else (small, fm)
            p.setFont(font)
            if role == "sheet" and metrics.horizontalAdvance(text) > ancho:
                text = metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, ancho)
            w = metrics.horizontalAdvance(text)
            asc, desc = metrics.ascent(), metrics.descent()
            if side == "c":
                at = QPointF(q.x() - w / 2.0, q.y() + (asc - desc) / 2.0)
            elif side == "e":
                at = QPointF(q.x() + 5.0, q.y() + (asc - desc) / 2.0)
            elif side == "w":
                at = QPointF(q.x() - 5.0 - w, q.y() + (asc - desc) / 2.0)
            elif side == "n":
                at = QPointF(q.x() - w / 2.0, q.y() - 5.0)
            else:  # "s": below its pin, inside the body
                at = QPointF(q.x() - w / 2.0, q.y() + asc + 5.0)
            p.setPen(ink if role == "ref" else dim)
            p.drawText(at, text)

    # -- painting --------------------------------------------------------------------------------
    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt override
        from academic_core.ui.theme import current_tokens
        tk = self.tokens or current_tokens()
        p = QPainter(self)
        detalle = self.u >= LOD_U
        dpr = self.devicePixelRatioF()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, detalle)
        p.fillRect(self.rect(), QColor(tk.card))
        ink, dim, accent = QColor(tk.ink), QColor(tk.secondary), QColor(tk.accent)
        # dot grid
        p.setPen(QPen(QColor(tk.hairline), 1.4))
        step = self.u
        if step >= 8:
            x0 = self.viewport.pan_x % step
            y0 = self.viewport.pan_y % step
            x = x0
            while x < self.width():
                y = y0
                while y < self.height():
                    p.drawPoint(QPointF(x, y))
                    y += step
                x += step
        if self.circuit is None:
            p.setPen(dim)
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "Elige un circuito para ver su esquema.")
            p.end()
            return
        if not self.circuit.components:
            p.setPen(dim)
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter),
                       "Circuito vacío. Elige un componente en la paleta y haz clic aquí para colocarlo.")
        pins = self._pins()
        nets = self._nets()
        por_ref = self._por_ref()
        # whole-net highlight: hovering a pin lights up every pin and wire of its net (§7.2, A4)
        hover_net = self._net_hover()
        label_font = QFont(p.font())
        label_font.setPointSizeF(max(8.0, 9.0 * self.viewport.zoom))
        cajas_redes: list = []           # §6.9: los nombres de red son obstáculos fijos
        # culling: only paint what the viewport can show (§7.12)
        vis = self.viewport.visible_grid_box(self.width(), self.height()).padded(2.0)
        visible = self._visible_refs(vis)
        # wires: one orthogonal chain per net; ground is drawn as symbols instead
        buses = self._buses()
        hover_base = S.base_de_bus(hover_net) if hover_net is not None else None
        bus_pts: dict[str, list] = {}
        if self.layers["esquema"]:
            base_pen = QPen(ink, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            bus_pen = QPen(ink, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            hot_pen = QPen(accent, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(base_pen)
            lote: list = []
            redes = self._geometria_redes()
            lineas: dict = {}
            atajos = self._ATAJOS_712
            if not detalle and atajos:
                lineas, todas, especiales = self._lineas_vista_general()
                if hover_net is None:
                    # §7.12: sin red caliente, todo cable normal va al lote; se pintan
                    # todos (lo que cae fuera lo recorta el pintor: el cable de una red
                    # no sale de la caja de sus pines) y solo se recorren tierra y buses
                    lote = todas
                    redes = especiales
            # §6.9 (ola 53, opcional): tramos de cada red, para los saltos en los cruces
            saltos = ({}, {}) if (self.saltos_en_cruces and detalle) else None
            self.ultimos_saltos = []
            for net, pts, caja, base in redes:
                if not pts or not caja.intersects(vis):
                    continue
                if net == S.GROUND:
                    if self.layers["redes"]:
                        spr = None if detalle else self._sprite_tierra(base_pen)
                        u_t, pan_tx, pan_ty = self.u, self.viewport.pan_x, self.viewport.pan_y
                        if spr is not None:
                            mw = spr.deviceIndependentSize().width() / 2.0
                            mh = spr.deviceIndependentSize().height() / 2.0
                        if not detalle and atajos and dpr != 1.0:
                            # §7.12: con escala de pantalla, los símbolos de tierra se
                            # pintan en px físicos con la escala del pintor deshecha
                            # (mismas operaciones y en el mismo orden que el pintor con su
                            # escala: el punto lógico por ``dpr``; muchos caen en ,5 justo)
                            tw = self._sprite_fisico(spr)
                            self._deshaz_escala(p, dpr)
                            for gx, gy in pts:
                                if vis.contains(gx, gy):
                                    p.drawPixmap(QPointF(((gx * u_t + pan_tx) - mw) * dpr,
                                                         ((gy * u_t + pan_ty) - mh) * dpr), tw)
                            p.restore()
                            continue
                        for gx, gy in pts:
                            if not vis.contains(gx, gy):
                                continue         # §7.12: la tierra recorre todo el circuito
                            if not detalle and atajos:
                                p.drawPixmap(QPointF((gx * u_t + pan_tx) - mw, (gy * u_t + pan_ty) - mh), spr)
                                continue
                            if not detalle:      # camino general: el oráculo de las pruebas
                                q0 = self.to_px(gx, gy)
                                p.drawPixmap(QPointF(q0.x() - spr.deviceIndependentSize().width() / 2.0,
                                                     q0.y() - spr.deviceIndependentSize().height() / 2.0), spr)
                                continue
                            p.save(); p.translate(self.to_px(gx, gy)); ground_symbol(p, self.u); p.restore()
                    continue
                es_bus = base is not None
                # hovering one line of a bus lights up the whole bus (§7.2, ola 11)
                caliente = (hover_net is not None and net == hover_net) or \
                           (hover_base is not None and base == hover_base)
                if es_bus:
                    bus_pts.setdefault(base, []).extend(pts)
                if caliente:
                    p.setPen(hot_pen)
                elif es_bus:
                    p.setPen(bus_pen)
                else:
                    p.setPen(base_pen)
                if not detalle and not caliente and not es_bus:
                    # §7.12: los cables normales se juntan y se pintan de una vez,
                    # con sus segmentos ya calculados a esta escala
                    if atajos:
                        lote.extend(lineas[net])
                    else:                        # camino general: el oráculo de las pruebas
                        for a, b in pairwise(pts):
                            cam = [self.to_px(*pt) for pt in orthogonal(a, b)]
                            lote.extend(QLineF(u0, u1) for u0, u1 in zip(cam, cam[1:]))
                    continue
                for a, b in zip(pts, pts[1:]):
                    cam = orthogonal(a, b)
                    p.drawPolyline(QPolygonF([self.to_px(*pt) for pt in cam]))
                    if saltos is not None:
                        saltos[0].setdefault(net, []).extend(zip(cam, cam[1:]))
                        saltos[1][net] = QPen(p.pen())
                if (len(pts) >= 3 and detalle) or caliente:
                    p.setBrush(accent if caliente else ink)
                    for pt in pts:
                        p.drawEllipse(self.to_px(*pt), 3, 3)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(base_pen)
            if saltos is not None and saltos[0]:
                self._pinta_saltos(p, saltos[0], saltos[1], QColor(tk.card))
            if lote:
                p.setPen(base_pen)
                if atajos:
                    p.save()
                    p.translate(self.viewport.pan_x, self.viewport.pan_y)
                    p.drawLines(lote)
                    p.restore()
                else:
                    p.drawLines(lote)
            # bus labels: one per group, to the top-left of its bundle, with a slash (§7.2)
            if self.layers["redes"] and bus_pts:
                bus_font = QFont(label_font)
                bus_font.setBold(True)
                p.setFont(bus_font)
                fm = QFontMetricsF(bus_font)
                for base, pts in bus_pts.items():
                    if not Bounds.of(pts).intersects(vis):
                        continue
                    xs = [self.to_px(*pt) for pt in pts]
                    left, top = min(q.x() for q in xs), min(q.y() for q in xs)
                    texto = buses[base].etiqueta
                    at = QPointF(left - 4.0 - fm.horizontalAdvance(texto), top - 4.0)
                    p.setPen(dim)
                    p.drawText(at, texto)
                    p.drawLine(QPointF(left - 2.0, top - 6.0), QPointF(left - 8.0, top + 2.0))
                p.setFont(label_font)
            # etiquetas de red: el nombre de cada red con nombre, sobre su cable (§7.2, ola 13)
            if self.layers["redes"] and detalle:
                p.setFont(label_font)
                fm_red = QFontMetricsF(label_font)
                for net, gp, caja, base in self._geometria_redes():
                    if net == S.GROUND or S.is_auto_net(net) or base:
                        continue
                    if len(gp) < 2 or not caja.intersects(vis):
                        continue
                    seg = self._tramos(net, gp)
                    if len(seg) < 2:
                        continue
                    u, v = seg[(len(seg) - 1) // 2], seg[(len(seg) - 1) // 2 + 1]
                    p.setPen(dim)
                    at_red = QPointF((u.x() + v.x()) / 2.0 + 4.0, (u.y() + v.y()) / 2.0 - 4.0)
                    p.drawText(at_red, net)
                    cajas_redes.append(_caja_texto(fm_red, at_red, net))
        # components
        if self.layers["esquema"]:
            # §7.12: a escala de vista general y sin animación, la pieza que no está
            # elegida ni resaltada ni es un bloque se pinta como el sprite de tinta
            # sin más cálculo (mismo sprite y mismo punto que el camino general)
            rapido = not detalle and self._anim is None and self._ATAJOS_712
            elegidas = self.selection.ids
            resaltes = self.highlights if self.layers["sustituciones"] else {}
            u, pan_x, pan_y = self.u, self.viewport.pan_x, self.viewport.pan_y
            normales: dict = {}
            # con escala de pantalla, cada racha de piezas normales seguidas se pinta
            # en px físicos con la escala deshecha; se restaura antes de una pieza
            # especial, así que el orden de pintado no cambia
            fisico = rapido and dpr != 1.0
            deshecha = False
            pendientes: list = []
            for c, ref, es_bloque, tipo_pol, mir in self._piezas_vista():
                if visible is not None and ref not in visible:
                    continue
                x, y, rot = self.layout[ref]
                if rapido and not es_bloque and ref not in elegidas and not resaltes.get(ref):
                    clave = (tipo_pol, rot, mir)
                    hecho = normales.get(clave)
                    if hecho is None:
                        spr = self._sprite(c, rot, mir, ink, 2)
                        medio = spr.deviceIndependentSize()
                        hecho = normales[clave] = (self._sprite_fisico(spr) if fisico else spr,
                                                   medio.width() / 2.0, medio.height() / 2.0)
                    spr, mw, mh = hecho
                    if fisico:
                        if not deshecha:
                            self._deshaz_escala(p, dpr)
                            deshecha = True
                        # el punto lógico por ``dpr``, como lo haría el pintor con su escala
                        p.drawPixmap(QPointF(((x * u + pan_x) - mw) * dpr, ((y * u + pan_y) - mh) * dpr), spr)
                    else:
                        p.drawPixmap(QPointF((x * u + pan_x) - mw, (y * u + pan_y) - mh), spr)
                    continue
                if deshecha:
                    p.restore()
                    deshecha = False
                chosen = self.selection.has(ref)
                role = self.highlights.get(ref) if self.layers["sustituciones"] else None
                part = self._fade(ref)
                if part <= 0.02:
                    continue
                halo = self._halo(ref)
                if halo > 0:
                    p.setOpacity(halo * 0.5)
                    p.setPen(QPen(QColor(tk.success_ink), 3))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(self.to_px(x, y), self.u * 1.6, self.u * 1.6)
                    p.setOpacity(1.0)
                if role == "new":
                    col = QColor(tk.success_ink)
                elif role in ("changed", "focus"):
                    col = accent
                elif role == "removed":
                    col = QColor(tk.idle_ink)
                else:
                    col = accent if chosen else ink
                es_bloque = c.type.upper() == S.BLOCK
                if not detalle and not es_bloque and part >= 0.999:
                    # §7.12: a escala de vista general, el símbolo es un sprite ya pintado
                    spr = self._sprite(c, rot, S.mirror_of(c), col, 2.4 if (chosen or role) else 2)
                    centro = self.to_px(x, y)
                    p.drawPixmap(QPointF(centro.x() - spr.deviceIndependentSize().width() / 2.0,
                                         centro.y() - spr.deviceIndependentSize().height() / 2.0), spr)
                    if not chosen and not role:
                        continue
                    p.setFont(label_font)
                    pp = S.pin_positions(c, self.layout[ref]).values()
                    vertical = (max(v[1] for v in pp) - min(v[1] for v in pp)) > (max(v[0] for v in pp) - min(v[0] for v in pp))
                    ref_at = centro + (QPointF(self.u * 1.5, -self.u * 0.2) if vertical else QPointF(-self.u * 0.6, -self.u * 1.0))
                    p.setPen(col)
                    p.drawText(ref_at, ref)
                    continue
                p.save()
                p.setOpacity(part)
                p.translate(self.to_px(x, y))
                p.rotate(rot)
                mir = S.mirror_of(c)
                if mir == "h":
                    p.scale(-1, 1)
                elif mir == "v":
                    p.scale(1, -1)
                pen = QPen(col, 2.4 if (chosen or role) else 2)
                p.setPen(pen)
                if es_bloque:
                    p.setBrush(QColor(tk.hairline))   # a faint sheet fill inside the body
                draw_symbol(p, c.type, self.u, str((c.parameters or {}).get("polarity", "")),
                            style=self.style,
                            iface=S.block_interface(c) if es_bloque else None)
                p.restore()
                if not detalle and not chosen and not role:
                    continue                     # §7.12: sin etiquetas a esta escala
                p.setOpacity(part)
                p.setFont(label_font)
                if es_bloque:
                    self._draw_block(p, c, label_font, pen, col, dim)
                    p.setOpacity(1.0)
                    continue
                pp = S.pin_positions(c, self.layout[ref]).values()
                vertical = (max(v[1] for v in pp) - min(v[1] for v in pp)) > (max(v[0] for v in pp) - min(v[0] for v in pp))
                sub = etiqueta_valor(c) if self.layers["valores"] else ""
                # §6.9 (ola 53): se pintan después, colocadas sin solapar y con halo
                pendientes.append((ref, self.to_px(x, y), vertical, sub, col, part))
                p.setOpacity(1.0)
            if deshecha:
                p.restore()
            self._pinta_etiquetas(p, pendientes, label_font, dim, QColor(tk.card), cajas_redes)
        # ghosts: the parts this step removed, faint and dashed (never colour alone)
        if self.layers["fantasmas"]:
            for gh in self.ghosts:
                ctype, pos = gh[0], gh[1]
                p.save()
                p.translate(self.to_px(pos[0], pos[1]))
                p.rotate(pos[2])
                p.setPen(QPen(QColor(tk.idle_ink), 1.6, Qt.PenStyle.DashLine))
                draw_symbol(p, ctype, self.u, "", style=self.style)
                p.restore()
        # morph: the substituted part fades out, joined to the new one by a link
        a = self._anim
        if a is not None:
            k = _ease(a["p"])
            if a["ghost"] is not None:
                ctype, pos, _ref, _why = a["ghost"]
                p.save()
                p.setOpacity(max(0.0, 1.0 - k))
                p.translate(self.to_px(pos[0], pos[1]))
                p.rotate(pos[2] if len(pos) > 2 else 0)
                p.setPen(QPen(QColor(tk.idle_ink), 1.6, Qt.PenStyle.DashLine))
                draw_symbol(p, ctype, self.u, "", style=self.style)
                p.restore()
            if a["conn"] is not None:
                (cx1, cy1), (cx2, cy2) = a["conn"]
                p.setPen(QPen(accent, 1.8, Qt.PenStyle.DotLine))
                p.drawLine(self.to_px(cx1, cy1), self.to_px(cx2, cy2))
                if a["label"]:
                    p.setFont(label_font)
                    p.setPen(accent)
                    mid = (self.to_px(cx1, cy1) + self.to_px(cx2, cy2)) / 2
                    p.drawText(mid + QPointF(4, -6), a["label"])
        # pins and net names
        named_done = set()
        pines = pins.items() if self.layers["esquema"] else ()
        if pines and not detalle and self._ATAJOS_712:
            # §7.12: a esta escala solo se pintan el pin bajo el cursor y el del cable
            # a medias; con uno solo de ellos no hace falta recorrer los demás
            vivos = {k for k in (self._hover_pin, self._wire_from) if k is not None and k in pins}
            if len(vivos) <= 1:
                pines = [(k, pins[k]) for k in vivos]
        for (ref, pin), (gx, gy) in pines:
            if not vis.contains(gx, gy):
                continue
            if not detalle and self._hover_pin != (ref, pin) and self._wire_from != (ref, pin):
                continue                         # §7.12: sin puntos de pin a esta escala
            net = por_ref[ref].pins[pin]
            where = self.to_px(gx, gy)
            wired = len(nets[net]) > 1 or net == S.GROUND
            hot = (self._hover_pin == (ref, pin) or self._wire_from == (ref, pin)
                   or (hover_net is not None and net == hover_net and net != S.GROUND))
            p.setPen(QPen(accent if hot else (ink if wired else QColor(tk.warning_ink)), 1.8))
            p.setBrush(accent if hot else (ink if wired else QColor(tk.card)))
            p.drawEllipse(where, 4 if hot else 3, 4 if hot else 3)
            p.setBrush(Qt.BrushStyle.NoBrush)
            if (self.layers["redes"] and net not in named_done and net != S.GROUND
                    and not S.is_auto_net(net)):
                named_done.add(net)
                p.setFont(label_font)
                p.setPen(accent)
                p.drawText(where + QPointF(-4, -9), net)
                val = None
                if self.layers["resultados"]:
                    val = (self.capas.get("resultados") or {}).get(net)
                if val is None:
                    val = self.voltages.get(net)
                if val is not None:
                    p.setPen(dim)
                    p.drawText(where + QPointF(5, 8 + label_font.pointSizeF()), val)
        # layer data for the current step: L4 región, L9 potencia, L8 puertos,
        # L7 hipótesis and L11 fase (only when the domain provided the data)
        cap = self.capas or {}
        if self.layers["region"] and cap.get("region"):
            p.setFont(label_font)
            for c in self.circuit.components:
                ref = c.ref.upper()
                if ref in cap["region"] and ref in self.layout:
                    x, y, _rot = self.layout[ref]
                    at = self.to_px(x, y) + QPointF(-self.u * 1.4, -self.u * 1.8)
                    p.setPen(QColor(tk.warning_ink))
                    p.drawText(at, cap["region"][ref])
        if self.layers["sustituciones"] and cap.get("sustitucion"):
            # CI-14 (§16.3): la sustitución que el paso del tutor hace en cada pieza
            p.setFont(label_font)
            for c in self.circuit.components:
                ref = c.ref.upper()
                txt = cap["sustitucion"].get(ref) or cap["sustitucion"].get(c.ref)
                if txt and ref in self.layout:
                    x, y, _rot = self.layout[ref]
                    at = self.to_px(x, y) + QPointF(self.u * 1.1, -self.u * 1.2)
                    p.setPen(QColor(tk.warning_ink))
                    p.drawText(at, f"{c.ref} {txt}")
        if self.layers["potencia"] and cap.get("potencia"):
            p.setFont(label_font)
            for c in self.circuit.components:
                ref = c.ref.upper()
                if ref in cap["potencia"] and ref in self.layout:
                    x, y, _rot = self.layout[ref]
                    at = self.to_px(x, y) + QPointF(self.u * 1.1, self.u * 1.9)
                    p.setPen(dim)
                    p.drawText(at, cap["potencia"][ref])
        if self.layers["ruido"] and cap.get("ruido"):
            # L10 (§6.8.1): contribución de ruido por fuente; solo M11 la llena.
            p.setFont(label_font)
            for c in self.circuit.components:
                ref = c.ref.upper()
                if ref in cap["ruido"] and ref in self.layout:
                    x, y, _rot = self.layout[ref]
                    at = self.to_px(x, y) + QPointF(-self.u * 1.4, self.u * 2.4)
                    p.setPen(QColor(tk.warning_ink))
                    p.drawText(at, cap["ruido"][ref])
        if self.layers["puertos"] and cap.get("puertos"):
            p.setFont(label_font)
            for net in cap["puertos"]:
                pts = sorted({pins[m] for m in nets.get(net, ())})
                if not pts:
                    continue
                at = self.to_px(*pts[0])
                p.setPen(QPen(QColor(tk.warning_ink), 2, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(at, self.u * 0.7, self.u * 0.7)
                p.setPen(QColor(tk.warning_ink))
                p.drawText(at + QPointF(-4, -12), "puerto")
        y_ov = 16
        if self.layers["hipotesis"] and cap.get("hipotesis"):
            p.setFont(label_font)
            for line in cap["hipotesis"]:
                p.setPen(QColor(tk.warning_ink) if "⚠" in line
                         else QColor(tk.success_ink))
                p.drawText(8, y_ov, line)
                y_ov += 16
        if self.layers["fase"] and cap.get("fase"):
            txt = " · ".join(f"{k}: {v}" for k, v in cap["fase"].items() if v)
            if txt:
                p.setFont(label_font)
                p.setPen(dim)
                fm = p.fontMetrics()
                p.drawText(self.width() - fm.horizontalAdvance(txt) - 8, 16, txt)
        if self.layers["anotaciones"] and self.anotaciones:
            self._pinta_anotaciones(p, label_font, accent,
                                    QColor(tk.warning_ink))
        # wire being drawn / component about to be placed
        if self._wire_from and self._wire_from in pins:
            p.setPen(QPen(accent, 1.6, Qt.PenStyle.DashLine))
            p.drawLine(self.to_px(*pins[self._wire_from]), self._cursor)
        if self._marquee is not None:
            p.setPen(QPen(accent, 1.2, Qt.PenStyle.DashLine))
            p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 30))
            p.drawRect(self._marquee.normalized())
            p.setBrush(Qt.BrushStyle.NoBrush)
        if self.tool.startswith("place:"):
            gx, gy = self.to_grid(self._cursor)
            p.save()
            p.translate(self.to_px(gx, gy))
            p.setOpacity(0.55)
            p.setPen(QPen(accent, 2))
            draw_symbol(p, self.tool.split(":", 1)[1], self.u, style=self.style)
            p.restore()
        mm = self._minimap()
        if mm is not None:
            mx, my, mw, mh = mm.rect
            p.save()
            p.setClipRect(QRectF(mx, my, mw, mh))
            p.setPen(QPen(QColor(tk.hairline), 1))
            p.setBrush(QColor(tk.card))
            p.drawRect(QRectF(mx, my, mw, mh))
            p.drawPixmap(int(mx), int(my), self._minimap_piezas(mm, dim))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 1.2))
            vx, vy, vw, vh = mm.view_rect()
            p.drawRect(QRectF(vx, vy, vw, vh))
            p.restore()
        p.end()

    def _pinta_anotaciones(self, p, font, accent, aviso) -> None:
        """Dibuja las anotaciones del usuario (L12, §6.3): texto, flechas, regiones.

        Nunca solo color: la flecha lleva punta y la región va punteada, así que
        se leen también en escala de grises (§17 accesibilidad).
        """
        def punto(v) -> bool:
            return (isinstance(v, (list, tuple)) and len(v) == 2
                    and all(isinstance(n, (int, float)) for n in v))

        p.setFont(font)
        for a in self.anotaciones:
            if not isinstance(a, dict):
                continue
            kind = str(a.get("kind", "")).lower()
            datos = a.get("data") or {}
            if kind == "region":
                pts = datos.get("puntos") or []
                if len(pts) >= 3 and all(punto(x) for x in pts):
                    p.setPen(QPen(aviso, 1.6, Qt.PenStyle.DashLine))
                    p.setBrush(QColor(aviso.red(), aviso.green(), aviso.blue(), 28))
                    p.drawPolygon(QPolygonF([self.to_px(*x) for x in pts]))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    txt = str(datos.get("texto", ""))
                    if txt:
                        p.setPen(aviso)
                        p.drawText(self.to_px(*pts[0]) + QPointF(4, -4), txt)
            elif kind == "arrow":
                a0, b0 = datos.get("a"), datos.get("b")
                if punto(a0) and punto(b0):
                    pa, pb = self.to_px(*a0), self.to_px(*b0)
                    p.setPen(QPen(accent, 2.0))
                    p.drawLine(pa, pb)
                    ang = math.atan2(pb.y() - pa.y(), pb.x() - pa.x())
                    largo = max(6.0, self.u * 0.9)
                    for s in (1.0, -1.0):
                        tip = QPointF(pb.x() - largo * math.cos(ang - s * 0.42),
                                      pb.y() - largo * math.sin(ang - s * 0.42))
                        p.drawLine(pb, tip)
                    txt = str(datos.get("texto", ""))
                    if txt:
                        p.drawText((pa + pb) / 2 + QPointF(4, -6), txt)
            else:  # text / note / probe
                ancla = a.get("anchor")
                if punto(ancla):
                    p.setPen(aviso if kind == "probe" else accent)
                    p.drawText(self.to_px(*ancla), str(datos.get("texto", "")))

    # -- mouse -----------------------------------------------------------------------------------
    def mousePressEvent(self, e) -> None:  # noqa: N802 - Qt override
        self.setFocus()
        pt = e.position()
        if e.button() == Qt.MouseButton.MiddleButton:
            self._panning = pt
            self._auto_fit = False
            return
        if e.button() == Qt.MouseButton.LeftButton and self._minimap_jump(pt):
            self._minimap_drag = True
            return
        if self.read_only:
            # CI-7 ola 28: una vista de solo lectura puede dejar elegir un
            # elemento (el diagrama fasorial enlazado, TR-PH-4); no edita nada
            if (self.seleccionable and self.circuit is not None
                    and e.button() == Qt.MouseButton.LeftButton):
                self.selected = self._component_at(pt)
            if (self.elige_red and self.circuit is not None
                    and e.button() == Qt.MouseButton.LeftButton):
                self.red_elegida.emit(self.red_en(pt))
            return
        if self.circuit is None:
            return
        if e.button() == Qt.MouseButton.RightButton:
            if self.tool != "select":
                self.set_tool("select")
                return
            pin = self._pin_at(pt)
            if pin:
                self.detach_requested.emit(*pin)
            return
        pin = self._pin_at(pt)
        if self.tool == "ground":
            if pin:
                self.ground_requested.emit(*pin)
            return
        if self.tool == "wire":
            if pin and not self._wire_from:
                self._wire_from = pin
            elif pin and self._wire_from and pin != self._wire_from:
                a, self._wire_from = self._wire_from, None
                self.connect_requested.emit(a, pin)
            else:
                self._wire_from = None
            self.update()
            return
        if self.tool.startswith("place:"):
            gx, gy = self.to_grid(pt)
            self.place_requested.emit(self.tool.split(":", 1)[1], gx, gy)
            return
        # select tool
        mods = e.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier)
        if (self.elige_red and not mods and e.button() == Qt.MouseButton.LeftButton
                and (pin or self._component_at(pt) is None)):
            # CI-7 ola 42: en el editor del proyecto, la red bajo un clic (pin o
            # cable; None en el vacío) se anuncia a las gráficas; no cambia la edición
            self.red_elegida.emit(self.red_en(pt))
        if pin and not mods:
            self._wire_from = pin
            self.update()
            return
        ref = pin[0] if (pin and mods) else self._component_at(pt)
        if ref is None:
            if not mods:
                self._set_selection(Selection())
            self._marquee_origin = pt
            self._marquee = QRectF(pt, pt)
            self.update()
            return
        if mods:
            self._set_selection(self.selection.toggle(ref))
            return
        if not self.selection.has(ref):
            self._set_selection(Selection(frozenset({ref})))
        self._drag = (pt, {r: self.layout[r] for r in self.selection.ids if r in self.layout})
        self.update()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802 - Qt override
        pt = e.position()
        self._cursor = pt
        if self._minimap_drag:
            self._minimap_jump(pt)
            return
        if self._panning is not None:
            self.viewport.pan_by(pt.x() - self._panning.x(), pt.y() - self._panning.y())
            self._panning = pt
        elif self._marquee is not None:
            self._marquee = QRectF(self._marquee.topLeft(), pt)
        elif self._drag:
            origin, starts = self._drag
            dx = round((pt.x() - origin.x()) / self.u)
            dy = round((pt.y() - origin.y()) / self.u)
            for ref, (sx, sy, rot) in starts.items():
                self.layout[ref] = (sx + dx, sy + dy, rot)
            self._layout_rev += 1
        else:
            self._hover_pin = self._pin_at(pt) if self.circuit is not None else None
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802 - Qt override
        if self._minimap_drag:
            self._minimap_drag = False
            return
        if e.button() == Qt.MouseButton.MiddleButton:
            self._panning = None
            return
        if self._marquee is not None:
            origin = self._marquee_origin or self._marquee.topLeft()
            self._marquee = None
            self._marquee_origin = None
            a = self._to_grid_f(origin)
            b = self._to_grid_f(e.position())
            box = Bounds(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
            mode = "inside" if (b[0] >= a[0] and b[1] >= a[1]) else "touch"
            picked = Selection().marquee(self._index, box, mode)
            if self.selection and (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                picked = self.selection.add(*picked.ids)
            self._set_selection(picked)
        elif self._drag:
            origin, starts = self._drag
            self._drag = None
            dx = round((e.position().x() - origin.x()) / self.u)
            dz = round((e.position().y() - origin.y()) / self.u)
            changed = [ref for ref in sorted(starts) if self.layout[ref] != starts[ref]]
            if changed:
                self._rebuild_index()
                self.moved_many.emit((tuple(changed), dx, dz))
        elif self._wire_from and self.tool == "select":
            target = self._pin_at(e.position())
            a, self._wire_from = self._wire_from, None
            if target and target != a:
                # arrastrar desde un pin **reconecta** ese extremo (lo mueve), no funde las redes (§7.2)
                self.reconnect_requested.emit(a, target)
        self.update()

    def mouseDoubleClickEvent(self, e) -> None:  # noqa: N802 - Qt override
        if self.read_only or self.circuit is None or self.tool != "select":
            return
        pin = self._pin_at(e.position())
        if pin:
            comp = next(c for c in self.circuit.components if c.ref.upper() == pin[0])
            self.rename_net_requested.emit(comp.pins[pin[1]])
            return
        ref = self._component_at(e.position())
        if ref:
            self.edit_requested.emit(ref)
            return
        net = self._net_at(e.position())     # doble clic sobre un cable: ponerle etiqueta (§7.2)
        if net:
            self.rename_net_requested.emit(net)

    def wheelEvent(self, e) -> None:  # noqa: N802 - Qt override
        delta = e.angleDelta()
        mods = e.modifiers()
        self._auto_fit = False
        if mods & Qt.KeyboardModifier.ControlModifier:
            self.viewport.zoom_at(1.12 if delta.y() > 0 else 1 / 1.12,
                                  e.position().x(), e.position().y())
        elif mods & Qt.KeyboardModifier.ShiftModifier:
            self.viewport.pan_by(delta.y() + delta.x(), 0)     # horizontal scroll
        else:
            self.viewport.pan_by(delta.x(), delta.y())         # vertical scroll
        self.update()

    def keyPressEvent(self, e) -> None:  # noqa: N802 - Qt override
        if self.read_only:
            step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Up: -1,
                    Qt.Key.Key_Right: +1, Qt.Key.Key_Down: +1}.get(e.key())
            if step:
                self.navegar.emit(step)
            return
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if e.key() == Qt.Key.Key_Escape:
            self._wire_from = None
            self.set_tool("select")
            self._set_selection(Selection())
        elif e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.selection:
            for ref in sorted(self.selection.ids):
                self.delete_requested.emit(ref)
        elif e.key() == Qt.Key.Key_R and self.selection:
            for ref in sorted(self.selection.ids):
                self.rotate_requested.emit(ref)
        elif e.key() in (Qt.Key.Key_F, Qt.Key.Key_E) and self.selection and not ctrl:
            # §17.6: F refleja (E se conserva como alias de antes)
            axis = "v" if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else "h"
            self.arrange_requested.emit(f"mirror:{axis}")
        elif e.key() == Qt.Key.Key_W:
            self.set_tool("wire")
        elif e.key() == Qt.Key.Key_G:
            self.set_tool("ground")
        elif e.key() == Qt.Key.Key_M and not ctrl:
            self.set_tool("select")
            self.hint.emit("Mover: flechas (Mayús = 5 casillas) o arrastra la selección")
        elif e.key() == Qt.Key.Key_V and not ctrl:
            self.layers["valores"] = not self.layers["valores"]
            self.hint.emit("Valores visibles" if self.layers["valores"] else "Valores ocultos")
            self.update()
        elif e.key() in _FLECHAS and self.selection:
            paso = 5 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            dx, dz = _FLECHAS[e.key()]
            self.moved_many.emit((tuple(sorted(self.selection.ids)), dx * paso, dz * paso))
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.selected:
            self.edit_requested.emit(self.selected)
        elif ctrl and e.key() == Qt.Key.Key_0:
            self._auto_fit = True
            self.fit()
            self.update()
        elif ctrl and e.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus):
            self._auto_fit = False
            f = 1 / 1.25 if e.key() == Qt.Key.Key_Minus else 1.25
            self.viewport.zoom_at(f, self.width() / 2.0, self.height() / 2.0)
            self.update()
        elif e.key() == Qt.Key.Key_Slash:
            self.palette_requested.emit()
        else:
            super().keyPressEvent(e)


#: flechas → (dx, dz) en casillas de la rejilla (mover con teclado, §7.2)
_FLECHAS = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
            Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}


# -- the palette --------------------------------------------------------------------------------------
SHORT = {"R": "Resistencia", "C": "Condensador", "L": "Bobina", "V": "Fuente V", "I": "Fuente I",
         "E": "VCVS (E)", "G": "VCCS (G)", "H": "CCVS (H)", "F": "CCCS (F)", "D": "Diodo", "Q": "BJT",
         "M": "MOSFET", "J": "JFET", "O": "Op-amp", "T": "Transformador", "Z": "Línea ideal"}
GROUPS = (("Pasivos", "RCL"), ("Fuentes", "VIEGHF"), ("Semiconductores", "DQMJ"), ("Otros", "OTZ"))


class SchematicPalette(QScrollArea):
    """Tools on the left of the canvas: select, wire, ground, style, then every component type."""

    tool_chosen = Signal(str)
    style_chosen = Signal(str)
    arrange_chosen = Signal(str)                   # "align:left", "distribute:h", "mirror:v" ...

    def __init__(self, names: dict[str, str], parent=None):
        super().__init__(parent)
        from academic_core.ui.theme import current_tokens
        self._tokens = current_tokens()
        ink = QColor(self._tokens.ink)
        self.setWidgetResizable(True)
        self.setFixedWidth(152)
        self.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        self.style_group = QButtonGroup(self)
        self.style_group.setExclusive(True)
        self.style_buttons: dict[str, QPushButton] = {}

        def add(tool: str, text: str, icon: QIcon | None = None, tip: str = "") -> None:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setProperty("role", "section")
            b.setToolTip(tip or text)
            b.setAccessibleName(text)
            if icon:
                b.setIcon(icon)
                b.setIconSize(QSize(30, 30))
            b.setStyleSheet("text-align:left; padding:2px 6px;")
            b.clicked.connect(lambda _c=False, t=tool: self.tool_chosen.emit(t))
            self.group.addButton(b)
            self.buttons[tool] = b
            lay.addWidget(b)

        def heading(text: str) -> None:
            label = QLabel(text)
            label.setProperty("role", "key")
            lay.addSpacing(6)
            lay.addWidget(label)

        heading("Herramientas")
        add("select", "Seleccionar", tip="Seleccionar y mover (Esc). Mayús+clic o recuadro: varios")
        add("wire", "Cable", tip="Conectar dos pines (W)")
        add("ground", "Tierra", tip="Conectar un pin al nodo 0 (G)")
        heading("Estilo")
        for sid, nombre in (("iec", "IEC (por defecto)"), ("ansi", "ANSI/IEEE")):
            b = QPushButton(nombre)
            b.setCheckable(True)
            b.setProperty("role", "section")
            b.setAccessibleName(f"Estilo {nombre}")
            b.setStyleSheet("text-align:left; padding:2px 6px;")
            b.clicked.connect(lambda _c=False, s=sid: self.style_chosen.emit(s))
            self.style_group.addButton(b)
            self.style_buttons[sid] = b
            lay.addWidget(b)
        self.style_buttons["iec"].setChecked(True)
        heading("Alinear")
        self.arrange_buttons: dict[str, QPushButton] = {}
        for code, text, tip in (
                ("align:left", "Alinear ⇤", "Alinear a la izquierda (bordes)"),
                ("align:cx", "Centrar ↔", "Centrar en horizontal"),
                ("align:right", "Alinear ⇥", "Alinear a la derecha (bordes)"),
                ("align:top", "Arriba ⤒", "Alinear arriba"),
                ("align:cy", "Centrar ↕", "Centrar en vertical"),
                ("align:bottom", "Abajo ⤓", "Alinear abajo"),
                ("distribute:h", "Repartir ⇹", "Repartir en horizontal (3 o más)"),
                ("distribute:v", "Repartir ⇳", "Repartir en vertical (3 o más)"),
                ("mirror:h", "Espejo ↔", "Reflejar izquierda-derecha (E)"),
                ("mirror:v", "Espejo ↕", "Reflejar arriba-abajo (Mayús+E)"),
                ("space:h", "Hueco ↔", "Repartir con un hueco fijo en horizontal (pide la separación)"),
                ("space:v", "Hueco ↕", "Repartir con un hueco fijo en vertical (pide la separación)"),
                ("snap:g", "A rejilla", "Llevar los anclajes a la rejilla (pide el paso)")):
            b = QPushButton(text)
            b.setProperty("role", "section")
            b.setAccessibleName(tip)
            b.setToolTip(tip)
            b.setStyleSheet("text-align:left; padding:2px 6px;")
            b.clicked.connect(lambda _c=False, code=code: self.arrange_chosen.emit(code))
            self.arrange_buttons[code] = b
            lay.addWidget(b)
        for title, types in GROUPS:
            heading(title)
            for t in types:
                add(f"place:{t}", SHORT.get(t, t), symbol_icon(t, ink), f"{names.get(t, t)} ({t})")
        lay.addStretch(1)
        self.setWidget(host)
        self.buttons["select"].setChecked(True)

    def sync(self, tool: str) -> None:
        b = self.buttons.get(tool)
        if b:
            b.setChecked(True)

    def sync_style(self, style_id: str) -> None:
        b = self.style_buttons.get(style_id)
        if b:
            b.setChecked(True)


class SchematicPage(QWidget):
    """Palette + canvas + a one-line hint, wired together."""

    style_chosen = Signal(str)
    arrange_chosen = Signal(str)                   # re-emitted from the palette (the panel applies it)

    def __init__(self, names: dict[str, str], parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QHBoxLayout
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        self.palette = SchematicPalette(names)
        self.canvas = SchematicView()
        right = QVBoxLayout()
        right.setSpacing(6)
        self.hint = QLabel("")
        self.hint.setObjectName("CardStatus")
        self.hint.setWordWrap(True)
        # CI-7 ola 42: el enlace de este esquema con las gráficas de la simulación
        self.enlace = QLabel("")
        self.enlace.setWordWrap(True)
        self.enlace.setAccessibleName("Enlace con la simulación")
        right.addWidget(self.canvas, 1)
        right.addWidget(self.hint)
        right.addWidget(self.enlace)
        root.addWidget(self.palette)
        root.addLayout(right, 1)
        self.palette.tool_chosen.connect(self.canvas.set_tool)
        self.canvas.tool_changed.connect(self.palette.sync)
        self.canvas.hint.connect(self.hint.setText)
        self.palette.style_chosen.connect(self._style)
        self.palette.arrange_chosen.connect(self.arrange_chosen)
        self.canvas.set_tool("select")

    def _style(self, style_id: str) -> None:
        self.canvas.set_style(style_id)
        self.palette.sync_style(style_id)
        self.style_chosen.emit(style_id)


# -- the transform page (§6.10: paso a paso) --------------------------------------------------
LAYER_LABELS = (
    ("esquema", "L0 Esquema", True),
    ("valores", "L1 Valores", True),
    ("redes", "L2 Redes", True),
    ("resultados", "L3 Resultados", True),
    ("region", "L4 Región", True),
    ("sustituciones", "L5 Sustituciones", True),
    ("fantasmas", "L6 Fantasmas", False),
    ("hipotesis", "L7 Hipótesis", True),
    ("puertos", "L8 Puertos", True),
    ("potencia", "L9 Potencia", False),
    ("ruido", "L10 Ruido", False),
    ("fase", "L11 Fase", True),
    ("anotaciones", "L12 Anotaciones", True),
)
SPEEDS = (("0,5×", 0.5), ("1×", 1.0), ("2×", 2.0))
REPRODUCCION = (("Manual", "manual"), ("Automática", "auto"),
                ("Tutor", "tutor"), ("Examen", "examen"))


class LienzoSincronizado(SchematicView):
    """Lienzo de solo lectura que avisa cuando cambian su zoom o su desplazamiento.

    Ola 50 (§6.8.2): la comparación lado a lado sincroniza el pan/zoom de los
    dos lienzos. El aviso sale de ``event``, después de que la clase base haya
    atendido la rueda, el arrastre, el teclado o el cambio de tamaño, así que
    no depende de que el lienzo llegue a pintarse.
    """

    vista_movida = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.read_only = True
        self._ultima_vista = self.estado_vista()

    def estado_vista(self) -> tuple[float, float, float]:
        v = self.viewport
        return (v.zoom, v.pan_x, v.pan_y)

    def event(self, e) -> bool:  # noqa: D401 - Qt override
        r = super().event(e)
        ultima = self.__dict__.get("_ultima_vista")
        if ultima is None:            # aún en el constructor: no hay vista que avisar
            return r
        est = self.estado_vista()
        if est != ultima:
            self._ultima_vista = est
            self.vista_movida.emit()
        return r

    def pon_vista(self, zoom: float, pan_x: float, pan_y: float) -> None:
        """Copia la vista de otro lienzo sin volver a avisar (no hay ping-pong)."""
        self._auto_fit = False
        self.viewport.zoom, self.viewport.pan_x, self.viewport.pan_y = zoom, pan_x, pan_y
        self._ultima_vista = self.estado_vista()
        self.update()


class _CapaFlechas(QWidget):
    """Capa transparente sobre la comparación: dibuja las flechas de correspondencia."""

    def __init__(self, dueno: "ComparacionLado"):
        super().__init__(dueno)
        self._dueno = dueno
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt override
        segs = self._dueno.segmentos()
        if not segs:
            return
        from academic_core.ui.theme import current_tokens
        tk = current_tokens()
        accent = QColor(tk.accent)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        f = QFont(self.font())
        f.setPointSizeF(max(7.0, f.pointSizeF() * 0.85))
        p.setFont(f)
        for a, b, fl in segs:
            estilo = Qt.PenStyle.DashLine if fl.colectiva else Qt.PenStyle.SolidLine
            p.setPen(QPen(accent, 1.6, estilo, Qt.PenCapStyle.RoundCap))
            p.drawLine(QLineF(a, b))
            ang = math.atan2(b.y() - a.y(), b.x() - a.x())
            for d in (+0.45, -0.45):
                p.drawLine(QLineF(b, QPointF(b.x() - 9 * math.cos(ang + d),
                                             b.y() - 9 * math.sin(ang + d))))
            if fl.regla and not fl.colectiva:
                m = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2 - 4)
                p.drawText(m, fl.regla)
        p.end()


class ComparacionLado(QWidget):
    """Comparación lado a lado ``M0 | Mx`` (§6.8.2), con pan/zoom sincronizados.

    A la izquierda el original (primer paso), a la derecha el paso ``hasta``
    (ola 53: el paso actual de la página; el último si se está en el original).
    No calcula nada: la correspondencia sale de
    ``circuits.correspondencia`` sobre los pasos certificados. Lo que cambió se
    resalta a la derecha y lo que desaparece sin sustituto, a la izquierda. La
    **flecha de correspondencia** es opcional (``set_flechas``) y solo une lo
    que cambió: lo intacto está en el mismo sitio de los dos lados. Si la
    correspondencia no consta (``EntradaInvalida``), no se dibuja ninguna
    flecha y ``aviso`` dice por qué.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.corr = None
        self.hasta = None                # ola 53: el paso que se ve a la derecha
        self._pasos, self._modo = (), ""
        self.aviso = ""
        self.flechas_visibles = False
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        self.izq = LienzoSincronizado()
        self.der = LienzoSincronizado()
        self.izq.setAccessibleName("Original (M0)")
        self.der.setAccessibleName("Transformado (Mx)")
        self.titulo_izq = QLabel("M0 original")
        self.titulo_der = QLabel("Mx transformado")
        for lienzo, titulo in ((self.izq, self.titulo_izq), (self.der, self.titulo_der)):
            col = QVBoxLayout()
            col.setSpacing(4)
            titulo.setObjectName("CardStatus")
            col.addWidget(titulo)
            col.addWidget(lienzo, 1)
            root.addLayout(col, 1)
        self.capa = _CapaFlechas(self)
        self.capa.raise_()
        self.izq.vista_movida.connect(lambda: self._sigue(self.izq, self.der))
        self.der.vista_movida.connect(lambda: self._sigue(self.der, self.izq))

    # -- datos -------------------------------------------------------------------------------
    def set_pasos(self, pasos, modo: str = "", hasta: int | None = None) -> None:
        pasos = tuple(pasos or ())
        self._pasos, self._modo = pasos, modo
        self.corr, self.aviso = None, ""
        self.hasta = None
        if not pasos:
            self.izq.set_circuit(None)
            self.der.set_circuit(None)
            self.capa.update()
            return
        self.izq.set_circuit(pasos[0].circuito)
        self.muestra(hasta)

    def muestra(self, hasta: int | None = None) -> None:
        """La derecha pasa al paso ``hasta`` (``None`` o 0: el último); la izquierda no se mueve."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.correspondencia import correspondencia
        pasos = getattr(self, "_pasos", ())
        if not pasos:
            return
        k = len(pasos) - 1 if not hasta else max(0, min(int(hasta), len(pasos) - 1))
        self.hasta = k
        self.corr, self.aviso = None, ""
        partes = [self._modo] if self._modo else []
        if k != len(pasos) - 1:
            partes.append(f"paso {pasos[k].indice} de {pasos[-1].indice}")
        self.titulo_der.setText("Mx transformado" + (f" ({', '.join(partes)})" if partes else ""))
        self.der.set_circuit(pasos[k].circuito)
        try:
            self.corr = correspondencia(pasos[:k + 1])
        except EntradaInvalida as exc:
            self.aviso = f"Sin flechas: {exc}"
        if self.corr is not None:
            self._coloca_nuevas()
            originales = set(self.izq.layout)
            self.der.set_highlight({f.destino: ("changed" if f.destino in originales
                                                and not f.colectiva else "new")
                                    for f in self.corr.cambios()}, [])
            self.izq.set_highlight({r: "removed" for r in self.corr.sin_destino}, [])
        else:
            self.izq.set_highlight({}, [])
            self.der.set_highlight({}, [])
        self.der.pon_vista(*self.izq.estado_vista())
        self.capa.update()

    def _coloca_nuevas(self) -> None:
        """Lo que crea una sustitución (no colectiva) va al sitio de su origen (§6.9)."""
        vistos: dict = {}
        for f in self.corr.cambios():
            if f.colectiva or f.destino in self.izq.layout or f.origen not in self.izq.layout:
                continue
            if f.destino not in self.der.layout:
                continue
            k = vistos.setdefault(f.origen, 0)
            vistos[f.origen] = k + 1
            o = self.izq.layout[f.origen]
            self.der.recolocar(f.destino, o[0] + 2 * k, o[1] + 2 * k)

    def set_flechas(self, visibles: bool) -> None:
        self.flechas_visibles = bool(visibles)
        self.capa.update()

    # -- geometría ---------------------------------------------------------------------------
    def _centro(self, lienzo: SchematicView, ref: str) -> QPointF | None:
        if lienzo.circuit is None or ref not in lienzo.layout:
            return None
        b = lienzo._body_bounds(ref)
        pt = lienzo.to_px((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2)
        if not lienzo.rect().contains(pt.toPoint()):
            return None          # fuera de la vista: no se apunta a la nada
        return QPointF(lienzo.mapTo(self, pt.toPoint()))

    def segmentos(self) -> list:
        """``[(a, b, Flecha)]`` en coordenadas de este widget (vacío si no se ven)."""
        if not self.flechas_visibles or self.corr is None:
            return []
        out = []
        for f in self.corr.cambios():
            a = self._centro(self.izq, f.origen)
            b = self._centro(self.der, f.destino)
            if a is not None and b is not None:
                out.append((a, b, f))
        return out

    def _sigue(self, guia: LienzoSincronizado, otro: LienzoSincronizado) -> None:
        otro.pon_vista(*guia.estado_vista())
        self.capa.update()

    def resizeEvent(self, e) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(e)
        self.capa.setGeometry(self.rect())
        self.capa.raise_()


class TransformPage(QWidget):
    """El dibujo de un modo, recorrido paso a paso (§6.10).

    No analiza nada: dibuja los estados que el panel le entrega
    (``set_pasos``) y deja avanzar/retroceder. Cada paso es un estado
    completo, así que volver atrás es dibujar el anterior, sin re-calcular.
    """

    modo_chosen = Signal(str)
    step_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        import os

        from academic_core.domain.circuits.circuits import dibujo as D
        self._dibujo = D
        self.pasos: tuple = ()
        self.index = 0
        # CI-16 A13: el ajuste del sistema («animaciones desactivadas» en Windows o
        # ACORE_REDUCE_MOTION=1, `ui.motion`) y, por compatibilidad, ACORE_REDUCED_MOTION
        from academic_core.ui.motion import reduced_motion
        self.reduced_motion = reduced_motion() or bool(os.environ.get("ACORE_REDUCED_MOTION"))

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.canvas = SchematicView()
        self.canvas.read_only = True
        self.canvas.setAccessibleName("Transformación paso a paso")

        # TR-S-2 ola 5: vista de bloques (grafo de flujo de señal) del
        # transformado. Es una capa opcional sobre el mismo lienzo: la pila
        # muestra el esquema (por defecto) o el grafo de bloques.
        self.bloques = BloquesView()
        self.pila = QStackedWidget()
        self.pila.addWidget(self.canvas)
        self.pila.addWidget(self.bloques)
        # ola 50 (§6.8.2): comparación lado a lado M0 | Mx, tercera página de la pila
        self.lado = ComparacionLado()
        self.pila.addWidget(self.lado)

        right = QVBoxLayout()
        right.setSpacing(6)
        picker = QHBoxLayout()
        picker.addWidget(QLabel("Modo"))
        self.modo = QComboBox()
        self.modo.setAccessibleName("Modo de análisis")
        for m in D.MODOS:
            self.modo.addItem(f"{m} — {D.LEYENDAS[m]}", m)
        picker.addWidget(self.modo, 1)
        right.addLayout(picker)
        rep = QHBoxLayout()
        rep.addWidget(QLabel("Reproducción"))
        self.rep = QComboBox()
        self.rep.setAccessibleName("Modo de reproducción")
        for label, key in REPRODUCCION:
            self.rep.addItem(label, key)
        rep.addWidget(self.rep, 1)
        right.addLayout(rep)
        self._construye_cronometro(right)
        self._tutor_answered: set = set()
        self._tutor_target = None
        self.pregunta_box = QFrame()
        self.pregunta_box.setObjectName("TutorBox")
        self.pregunta_box.setVisible(False)
        pbox = QVBoxLayout(self.pregunta_box)
        self.pregunta_txt = QLabel("")
        self.pregunta_txt.setWordWrap(True)
        pbox.addWidget(self.pregunta_txt)
        self.pregunta_opts = QVBoxLayout()
        pbox.addLayout(self.pregunta_opts)
        self._opt_buttons: list = []
        right.addWidget(self.pregunta_box)
        self.legend = QLabel(D.LEYENDAS[D.MODOS[0]])
        self.legend.setObjectName("CardStatus")
        self.legend.setWordWrap(True)
        right.addWidget(self.legend)

        self.steps = QListWidget()
        self.steps.setObjectName("StepsList")
        self.steps.setAccessibleName("Qué cambió")
        self.steps.setMinimumWidth(300)
        right.addWidget(self.steps, 1)

        ctrl = QHBoxLayout()
        self.btn_prev = QPushButton("◀ Anterior")
        self.btn_next = QPushButton("Siguiente ▶")
        self.btn_play = QPushButton("Reproducir")
        self.btn_calc = QPushButton("Transformar…")
        self.btn_calc.setProperty("class", "primary")
        for b in (self.btn_prev, self.btn_next, self.btn_play, self.btn_calc):
            b.setProperty("role", "section")
        ctrl.addWidget(self.btn_prev)
        ctrl.addWidget(self.btn_next)
        ctrl.addWidget(self.btn_play)
        ctrl.addWidget(self.btn_calc)
        self.btn_bloques = QPushButton("Vista de bloques")
        self.btn_bloques.setCheckable(True)
        self.btn_bloques.setProperty("role", "section")
        self.btn_bloques.setAccessibleName("Vista de bloques")
        self.btn_bloques.setEnabled(False)
        ctrl.addWidget(self.btn_bloques)
        self.btn_lado = QPushButton("M0 | Mx")
        self.btn_lado.setCheckable(True)
        self.btn_lado.setProperty("role", "section")
        self.btn_lado.setAccessibleName("Comparación lado a lado")
        self.btn_lado.setToolTip("Original y transformado lado a lado, con pan y zoom sincronizados")
        self.btn_lado.setEnabled(False)
        ctrl.addWidget(self.btn_lado)
        self.chk_flecha = QCheckBox("Flechas")
        self.chk_flecha.setAccessibleName("Flecha de correspondencia")
        self.chk_flecha.setToolTip("Une cada pieza transformada con la del original de la que sale")
        self.chk_flecha.setEnabled(False)
        ctrl.addWidget(self.chk_flecha)
        self.chk_saltos = QCheckBox("Saltos en cruces")
        self.chk_saltos.setAccessibleName("Dibujar un salto donde se cruzan dos cables sin conectar")
        self.chk_saltos.setToolTip("§6.9: un cruce sin punto no conecta; con esto se dibuja con un salto")
        ctrl.addWidget(self.chk_saltos)
        # ola 51 (§6.12): la serie de pasos a SVG/PDF/GIF
        self.btn_exportar = QPushButton("Exportar pasos…")
        self.btn_exportar.setProperty("role", "section")
        self.btn_exportar.setAccessibleName("Exportar la serie de pasos")
        self.btn_exportar.setToolTip("Un SVG por paso, un PDF con una página por paso o un GIF animado")
        self.btn_exportar.setEnabled(False)
        self.ultima_exportacion: list = []
        ctrl.addWidget(self.btn_exportar)
        self.speed = QComboBox()
        self.speed.setAccessibleName("Velocidad")
        for label, ms in SPEEDS:
            self.speed.addItem(label, ms)
        self.speed.setCurrentIndex(1)
        ctrl.addWidget(self.speed)
        right.addLayout(ctrl)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName("Paso")
        self.slider.setMinimum(0)
        self.slider.setMaximum(0)
        right.addWidget(self.slider)

        self.descripcion = QLabel("")
        self.descripcion.setWordWrap(True)
        self.descripcion.setObjectName("CardStatus")
        right.addWidget(self.descripcion)
        self.datos = QLabel("")
        self.datos.setWordWrap(True)
        self.datos.setProperty("role", "key")
        right.addWidget(self.datos)

        lay = QHBoxLayout()
        self.layers: dict[str, QCheckBox] = {}
        for key, label, default in LAYER_LABELS:
            cb = QCheckBox(label)
            cb.setChecked(default)
            cb.toggled.connect(self._layers_changed)
            self.layers[key] = cb
            lay.addWidget(cb)
        lay.addStretch(1)
        right.addLayout(lay)

        root.addWidget(self.pila, 1)
        root.addLayout(right)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.modo.currentIndexChanged.connect(self._modo_changed)
        self.btn_calc.clicked.connect(
            lambda: self.modo_chosen.emit(self.modo_actual()))
        self.btn_prev.clicked.connect(lambda: self.go(self.index - 1))
        self.btn_next.clicked.connect(lambda: self._avanzar())
        self.btn_play.clicked.connect(self._toggle_play)
        self.slider.valueChanged.connect(self.go)
        self.steps.currentRowChanged.connect(self._row_picked)
        self.speed.currentIndexChanged.connect(self._speed_changed)
        self.rep.currentIndexChanged.connect(self._rep_changed)
        self.canvas.navegar.connect(self._navegar)
        self.btn_bloques.toggled.connect(self._bloques_toggled)
        self.btn_lado.toggled.connect(self._lado_toggled)
        self.chk_flecha.toggled.connect(self.lado.set_flechas)
        self.chk_saltos.toggled.connect(lambda _a: self._apply_layers())
        self.btn_exportar.clicked.connect(lambda: self.exportar_pasos())
        self._apply_layers()
        if self.reduced_motion:
            self.btn_play.setToolTip("Movimiento reducido: avanza con Anterior y Siguiente")
        self._update_controls()

    # -- what the panel hands in ---------------------------------------------------------------
    def modo_actual(self) -> str:
        return self.modo.currentData()

    def set_pasos(self, pasos) -> None:
        """Take the step sequence for the current mode and show its first state."""
        self._stop()
        self._tutor_answered = set()
        self._tutor_target = None
        self.pregunta_box.setVisible(False)
        self.canvas.start_morph(None, (), None, "", 0)
        self.pasos = tuple(pasos or ())
        self.steps.blockSignals(True)
        self.steps.clear()
        for p in self.pasos:
            self.steps.addItem(f"{p.indice}. {p.titulo}")
        self.steps.blockSignals(False)
        self.legend.setText(self._dibujo.LEYENDAS.get(self.modo_actual(), ""))
        self.slider.blockSignals(True)
        self.slider.setMaximum(max(0, len(self.pasos) - 1))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.btn_lado.setEnabled(len(self.pasos) > 1)
        self.btn_exportar.setEnabled(bool(self.pasos))
        if len(self.pasos) <= 1 and self.btn_lado.isChecked():
            self.btn_lado.setChecked(False)
        elif self.btn_lado.isChecked():
            self.lado.set_pasos(self.pasos, self.modo_actual(), self.index)
        if not self.pasos:
            self.canvas.set_circuit(None)
            self.descripcion.setText("Sin pasos: elige un modo.")
            self.datos.clear()
            self._update_controls()
            self._refresca_bloques()
            return
        if self._rep_mode() == "examen":
            self.steps.setVisible(False)
            self.go(len(self.pasos) - 1)
        else:
            self.steps.setVisible(True)
            self.go(0)
        self._refresca_bloques()

    def go(self, i: int) -> None:
        """Show step ``i`` (clamped). Going back is just showing an earlier state."""
        if not self.pasos:
            return
        i = max(0, min(int(i), len(self.pasos) - 1))
        prev_index = self.index
        self.index = i
        paso = self.pasos[i]
        self.canvas.set_circuit(paso.circuito, fit=(i == 0))
        self._recolocar(paso, i)
        highs, ghosts = self._highlight(i)
        self.canvas.set_highlight(highs, ghosts)
        self.canvas.set_capas(paso.capas)
        self._animar(paso, i, prev_index, ghosts)
        self.descripcion.setText(
            f"{paso.titulo}\n{paso.descripcion}" if paso.sustitucion
            else paso.titulo)
        self.datos.setText(self._datos_texto(paso))
        self.steps.blockSignals(True)
        self.steps.setCurrentRow(i)
        self.steps.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        if self._timer.isActive() and i >= len(self.pasos) - 1:
            self._stop()
        self._update_controls()
        self._refresca_bloques()
        if self.btn_lado.isChecked():
            self.lado.muestra(i)           # ola 53: la comparación sigue al paso actual
        self.step_changed.emit(i)

    # -- vista de bloques (TR-S-2 ola 5) -------------------------------------------------------
    def construye_diagrama_bloques(self):
        """Deriva el grafo de flujo de señal del circuito del paso actual.

        Llama a ``diagrama_bloques.construye_bloques`` sobre el circuito que
        el lienzo está mostrando. Devuelve el ``DiagramaBloques`` o ``None`` si
        no se puede derivar (transformado no soportado: se declara, no se
        fuerza).
        """
        circuito = getattr(self.canvas, "circuit", None)
        if circuito is None:
            return None
        try:
            from academic_core.domain.circuits.circuits.diagrama_bloques import (
                construye_bloques,
            )
            return construye_bloques(circuito, {})
        except Exception:
            return None

    def set_diagrama_bloques(self, diagrama, resaltados=()) -> None:
        """Coloca un diagrama de bloques ya construido en la vista (o ``None``)."""
        self.bloques.set_diagrama(diagrama, resaltados)
        self.btn_bloques.setEnabled(diagrama is not None)
        if diagrama is None and self.btn_bloques.isChecked():
            self.btn_bloques.setChecked(False)

    def _refresca_bloques(self) -> None:
        """Mantiene la vista de bloques en sintonía con el paso mostrado."""
        diagrama = self.construye_diagrama_bloques()
        soportado = diagrama is not None
        self.btn_bloques.setEnabled(soportado)
        self.btn_bloques.setToolTip(
            "" if soportado
            else "El transformado de este circuito no admite vista de bloques")
        if not soportado:
            if self.btn_bloques.isChecked():
                self.btn_bloques.setChecked(False)
            if not self.btn_lado.isChecked():
                self.pila.setCurrentWidget(self.canvas)
            return
        self.bloques.set_diagrama(diagrama)
        if self.btn_bloques.isChecked():
            self.pila.setCurrentWidget(self.bloques)

    def exportar_pasos(self, ruta: str | None = None) -> list:
        """Olas 51 y 53: exporta los pasos a SVG (uno por paso), PDF, GIF o MP4, según la extensión.

        Usa las capas marcadas y la velocidad elegida (para la duración de cada
        fotograma del GIF). Sin ``ruta`` pregunta dónde guardar.
        """
        if not self.pasos:
            return []
        confirmado = False
        if ruta is None:
            from PySide6.QtWidgets import QFileDialog
            ruta, _ = QFileDialog.getSaveFileName(
                self, "Exportar la serie de pasos", "pasos.pdf",
                "PDF, una página por paso (*.pdf);;SVG, un fichero por paso (*.svg);;"
                "GIF animado (*.gif);;Vídeo MP4, necesita ffmpeg (*.mp4)")
            if not ruta:
                return []
            # el diálogo del sistema confirma el fichero elegido; la serie SVG escribe
            # otros (x_00.svg…) y se pregunta aparte
            from pathlib import Path
            confirmado = Path(ruta).suffix.lower() != ".svg"
        from academic_core.ui.exporta_pasos import exporta_pasos

        def corre(sobrescribir: bool):
            return exporta_pasos(
                self.pasos, ruta,
                capas={k: cb.isChecked() for k, cb in self.layers.items()},
                velocidad=float(self.speed.currentData() or 1.0),
                saltos=self.chk_saltos.isChecked(), sobrescribir=sobrescribir)
        try:
            try:
                self.ultima_exportacion = corre(confirmado)
            except FileExistsError as exc:
                if not self.confirma_sobrescribir(str(exc)):
                    self.ultima_exportacion = []
                    return []
                self.ultima_exportacion = corre(True)
        except (OSError, ValueError, RuntimeError) as exc:
            from academic_core.ui.errors import show_ui_error
            show_ui_error(self, exc, "Exportar pasos")
            self.ultima_exportacion = []
        return self.ultima_exportacion

    def confirma_sobrescribir(self, mensaje: str) -> bool:
        """Pregunta antes de pisar ficheros de la exportación (§19.1: nunca sin confirmar)."""
        # el diálogo de la aplicación (test_ux_dialogs: nada de cuadros genéricos de Qt); destructivo:
        # empieza en «Cancelar», como antes empezaba en «No»
        from academic_core.ui import dialogs as ui_dialogs
        return ui_dialogs.confirm(self, f"{mensaje}.\n\n¿Sobrescribirlos?", title="Exportar pasos",
                                  confirm_text="Sobrescribir", destructive=True)

    def _lado_toggled(self, activo: bool) -> None:
        """Ola 50: muestra u oculta la comparación lado a lado M0 | Mx."""
        self.chk_flecha.setEnabled(activo)
        if not activo:
            self.pila.setCurrentWidget(self.canvas)
            return
        if self.btn_bloques.isChecked():
            self.btn_bloques.setChecked(False)
        self.lado.set_pasos(self.pasos, self.modo_actual(), self.index)
        self.lado.set_flechas(self.chk_flecha.isChecked())
        self.pila.setCurrentWidget(self.lado)

    def _bloques_toggled(self, activo: bool) -> None:
        if not activo:
            if not self.btn_lado.isChecked():
                self.pila.setCurrentWidget(self.canvas)
            return
        if self.btn_lado.isChecked():
            self.btn_lado.setChecked(False)
        diagrama = self.construye_diagrama_bloques()
        if diagrama is None:
            self.btn_bloques.setToolTip(
                "El transformado de este circuito no admite vista de bloques")
            self.btn_bloques.setChecked(False)
            self.pila.setCurrentWidget(self.canvas)
            return
        self.bloques.set_diagrama(diagrama)
        self.pila.setCurrentWidget(self.bloques)

    def _recolocar(self, paso, i: int) -> None:
        """Drop the new parts in the slot the substituted one left (§6.9)."""
        if not paso.origen or not paso.destinos or i == 0:
            return
        o = S.layout(self.pasos[i - 1].circuito).get(paso.origen)
        if o is None:
            return
        for k, d in enumerate(paso.destinos):
            du = d.upper()
            if du in self.canvas.layout:
                self.canvas.recolocar(du, o[0] + 2 * k, o[1] + 2 * k)

    def _animar(self, paso, i: int, prev_index: int, ghosts) -> None:
        """Morph between steps: the old part fades out, the new one in (§6.10)."""
        if self.reduced_motion or i <= 0 or i < prev_index:
            return
        destinos = list(paso.destinos or ())
        ghost = ghosts[0] if ghosts else None
        if ghost is None and not destinos:
            return
        conn = None
        if ghost is not None and destinos:
            cur = self.canvas.layout.get(destinos[0].upper())
            if cur is not None:
                conn = ((ghost[1][0], ghost[1][1]), (cur[0], cur[1]))
        self.canvas.start_morph(ghost, destinos, conn, paso.regla,
                                paso.duracion_ms)

    # -- reproduction modes (§6.10) -------------------------------------------------------------
    def _rep_mode(self) -> str:
        return self.rep.currentData() if getattr(self, "rep", None) else "manual"

    def _avanzar(self, target=None) -> None:
        """Advance one step; in tutor mode it first asks the student to predict."""
        if not self.pasos:
            return
        t = self.index + 1 if target is None else int(target)
        t = max(0, min(t, len(self.pasos) - 1))
        if self._rep_mode() == "tutor" and t > self.index:
            p = self._dibujo.pregunta(self.pasos[t])
            if p is not None and t not in self._tutor_answered:
                self._ask_tutor(t, p)
                return
        self.go(t)

    def _navegar(self, d: int) -> None:
        if d > 0:
            self._avanzar()
        else:
            self.go(self.index - 1)

    def _ask_tutor(self, target: int, p) -> None:
        """Show a step's prediction question before revealing it."""
        self._stop()
        self._tutor_target = target
        self.pregunta_txt.setText(p.enunciado)
        for b in self._opt_buttons:
            b.setParent(None)
        self._opt_buttons = []
        for k, opt in enumerate(p.opciones):
            b = QPushButton(opt)
            b.setProperty("role", "section")
            b.clicked.connect(
                lambda _=False, kk=k, ok=(k == p.correcta):
                self._answer_tutor(kk, ok))
            self.pregunta_opts.addWidget(b)
            self._opt_buttons.append(b)
        self.pregunta_box.setVisible(True)

    def _answer_tutor(self, chosen: int, ok: bool) -> None:
        self.pregunta_box.setVisible(False)
        t = self._tutor_target
        self._tutor_target = None
        if t is not None:
            self._tutor_answered.add(t)
        self.go(t if t is not None else self.index)
        veredicto = "✓ correcto" if ok else "✗ repasa el motivo del paso"
        self.descripcion.setText(f"{self.descripcion.text()}\n{veredicto}")

    # -- ola 45 (§17.7): cronómetro opcional y ampliable del modo examen -----------------------
    def _construye_cronometro(self, layout) -> None:
        import time

        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QCheckBox, QSpinBox
        self._reloj = time.monotonic          # inyectable en las pruebas
        self.cronometro = None
        self.crono_box = QFrame()
        self.crono_box.setVisible(False)
        fila = QHBoxLayout(self.crono_box)
        fila.setContentsMargins(0, 0, 0, 0)
        self.crono_on = QCheckBox("Cronómetro")
        self.crono_on.setAccessibleName("Usar cronómetro en el modo examen (opcional)")
        self.crono_min = QSpinBox()
        self.crono_min.setRange(1, 600)
        self.crono_min.setValue(60)
        self.crono_min.setSuffix(" min")
        self.crono_min.setAccessibleName("Duración del examen en minutos")
        self.crono_mas = QPushButton("+5 min")
        self.crono_mas.setAccessibleName("Ampliar el tiempo 5 minutos")
        self.crono_pct = QPushButton("+25 %")
        self.crono_pct.setAccessibleName("Ampliar el tiempo un 25 % del inicial")
        self.crono_pausa = QPushButton("Pausa")
        self.crono_pausa.setAccessibleName("Pausar o reanudar el cronómetro")
        self.crono_txt = QLabel("sin cronómetro")
        self.crono_txt.setAccessibleName("Tiempo restante del examen")
        for w in (self.crono_on, self.crono_min, self.crono_mas, self.crono_pct, self.crono_pausa):
            fila.addWidget(w)
        fila.addWidget(self.crono_txt, 1)
        layout.addWidget(self.crono_box)
        self._crono_timer = QTimer(self)
        self._crono_timer.setInterval(1000)
        self._crono_timer.timeout.connect(self._crono_refresca)
        self.crono_on.toggled.connect(self._crono_conmuta)
        self.crono_mas.clicked.connect(lambda: self._crono_amplia(segundos=300))
        self.crono_pct.clicked.connect(lambda: self._crono_amplia(porcentaje=25))
        self.crono_pausa.clicked.connect(self._crono_pausa)
        self._crono_controles()

    def _crono_controles(self) -> None:
        hay = self.cronometro is not None
        self.crono_min.setEnabled(not hay)
        for w in (self.crono_mas, self.crono_pct, self.crono_pausa):
            w.setEnabled(hay)
        self.crono_pausa.setText("Reanudar" if hay and not self.cronometro.en_marcha else "Pausa")

    def _crono_conmuta(self, encendido: bool) -> None:
        from academic_core.domain.circuits.circuits.cronometro import Cronometro
        if encendido:
            self.cronometro = Cronometro(self.crono_min.value() * 60, self._reloj)
            self.cronometro.arranca()
            self._crono_timer.start()
        else:
            self.cronometro = None
            self._crono_timer.stop()
        self._crono_controles()
        self._crono_refresca()

    def _crono_amplia(self, **como) -> None:
        if self.cronometro is not None:
            self.cronometro.amplia(**como)
            self._crono_refresca()

    def _crono_pausa(self) -> None:
        c = self.cronometro
        if c is None:
            return
        c.pausa() if c.en_marcha else c.arranca()
        self._crono_controles()
        self._crono_refresca()

    def _crono_refresca(self) -> None:
        from academic_core.domain.circuits.circuits.cronometro import formatea
        c = self.cronometro
        if c is None:
            self.crono_txt.setText("sin cronómetro")
            return
        amp = sum(c.ampliaciones)
        extra = f" (ampliado {formatea(amp)})" if amp else ""
        pausa = " · en pausa" if not c.en_marcha else ""
        if c.agotado:
            # avisa, no bloquea (§17.7): se puede seguir y ampliar
            self.crono_txt.setText(f"⏰ tiempo agotado hace {formatea(c.exceso())}{extra}{pausa} · "
                                   "puedes seguir; amplía si lo necesitas")
        else:
            self.crono_txt.setText(f"quedan {formatea(c.restante())}{extra}{pausa}")

    def _rep_changed(self) -> None:
        """Examen shows only the result (list folded); tutor asks before advancing."""
        modo = self._rep_mode()
        # ola 45: el cronómetro solo existe en el modo examen; fuera de él, en pausa
        self.crono_box.setVisible(modo == "examen")
        if modo != "examen" and self.cronometro is not None and self.cronometro.en_marcha:
            self.cronometro.pausa()
            self._crono_controles()
            self._crono_refresca()
        self.steps.setVisible(modo != "examen")
        self.pregunta_box.setVisible(False)
        if modo == "examen" and self.pasos:
            self.go(len(self.pasos) - 1)
        self._update_controls()

    # -- helpers -------------------------------------------------------------------------------
    def _highlight(self, i: int):
        """Live refs of the step and the parts it made vanish (drawn as ghosts)."""
        paso = self.pasos[i]
        lay_cur = S.layout(paso.circuito)
        prev = self.pasos[i - 1].circuito if i > 0 else None
        lay_prev = S.layout(prev) if prev is not None else {}
        highs, ghosts = {}, []
        for ref, role in paso.resaltado:
            if ref in lay_cur:
                highs[ref] = role
            elif prev is not None:
                comp = next((c for c in prev.components
                             if c.ref.upper() == ref), None)
                if comp is not None and ref in lay_prev:
                    ghosts.append((comp.type, lay_prev[ref], ref, paso.motivo))
        return highs, ghosts

    @staticmethod
    def _datos_texto(paso) -> str:
        if not paso.datos:
            return ""
        return " · ".join(f"{k}: {v}" for k, v in paso.datos.items())

    def _row_picked(self, row: int) -> None:
        if row >= 0 and row != self.index:
            self.go(row)

    def _modo_changed(self) -> None:
        """A new mode was picked: relabel and clear until «Transformar…» is pressed."""
        self.legend.setText(self._dibujo.LEYENDAS.get(self.modo_actual(), ""))
        self.set_pasos(())
        self.descripcion.setText(
            "Pulsa «Transformar…» para verlo paso a paso.")

    def _intervalo(self) -> int:
        """Auto-play pace: each step's own duration, divided by the speed."""
        if not self.pasos:
            return 800
        paso = self.pasos[min(self.index, len(self.pasos) - 1)]
        factor = float(self.speed.currentData() or 1.0)
        return max(60, int(paso.duracion_ms / factor))

    def _tick(self) -> None:
        self._avanzar()
        if self._timer.isActive():
            self._timer.start(self._intervalo())

    def _speed_changed(self) -> None:
        if self._timer.isActive():
            self._timer.start(self._intervalo())

    def _layers_changed(self) -> None:
        self._apply_layers()

    def _apply_layers(self) -> None:
        capas = {k: cb.isChecked() for k, cb in self.layers.items()}
        self.canvas.set_layers(**capas)
        self.lado.izq.set_layers(**capas)
        self.lado.der.set_layers(**capas)
        saltos = self.chk_saltos.isChecked()
        for lienzo in (self.canvas, self.lado.izq, self.lado.der):
            lienzo.set_saltos(saltos)

    def _toggle_play(self) -> None:
        if self._timer.isActive():
            self._stop()
            return
        if len(self.pasos) < 2 or self.reduced_motion:
            return
        if self.index >= len(self.pasos) - 1:
            self.go(0)
        self._timer.start(self._intervalo())
        self._update_controls()

    def _stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
        self._update_controls()

    def _update_controls(self) -> None:
        n = len(self.pasos)
        examen = self._rep_mode() == "examen"
        self.btn_prev.setEnabled(not examen and n > 1 and self.index > 0)
        self.btn_next.setEnabled(not examen and n > 1 and self.index < n - 1)
        self.slider.setEnabled(not examen and n > 1)
        self.btn_play.setEnabled(not examen and n > 1 and not self.reduced_motion)
        self.btn_play.setText("Pausa" if self._timer.isActive() else "Reproducir")
