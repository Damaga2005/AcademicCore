# SPDX-License-Identifier: MIT
"""Editor visual de circuitos digitales (DL-3, §6): segundo cliente del núcleo de lienzo.

Vista sobre ``DigitalDesign`` (capa de aplicación): cada gesto es una operación del
diseño; los errores vuelven como ``ValidationError`` y se muestran en la línea de
ayuda. No hay motor aquí. Lo genérico lo pone ``ui/canvas`` (decisión D19):
``Viewport`` (zoom y desplazamiento), ``Selection`` (selección múltiple),
``SnapshotStack`` (deshacer/rehacer con etiqueta), ``SpatialIndex`` (dibujar solo lo
visible y buscar clics sin recorrer todo), ``orthogonal`` (cables), ``MiniMap`` y
los estilos IEC/ANSI. La geometría propia de las puertas está en
``ui/digital_geometria.py``, sin Qt.

Teclado (§6.5): ``V`` mover, ``W`` cable, ``I`` entrada, ``Q`` salida, ``A/O/N/X``
AND/OR/NOT/XOR, ``L`` etiqueta, ``T`` nota, ``Supr`` borrar, ``Ctrl+Z/Y``,
``Ctrl+C/X/V``, ``Ctrl+A``, ``F`` encajar, ``+/-`` zoom, flechas mover (con
``Mayús``, 5 celdas), ``R`` girar, ``M`` voltear, ``Esc`` cancelar. Solo con teclado:
sin selección, las flechas mueven el cursor de rejilla e ``Intro`` coloca la
herramienta allí; ``Tab`` recorre los elementos; con la herramienta Cable, ``Intro``
fija como origen el elemento seleccionado y una cifra ``1``–``9`` lo conecta al pin
correspondiente del elemento seleccionado después.
"""

from __future__ import annotations

import json
from itertools import pairwise

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QShortcut,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QCompleter,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from academic_core.application.digital_design import (
    CONST0,
    CONST1,
    FLIPFLOPS,
    GATES,
    INPUT,
    JOIN,
    LABEL,
    NOTE,
    OUTPUT,
    PULLUP,
    SPLIT,
    TRISTATE,
    VISORES,
    DigitalDesign,
)
from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
from academic_core.domain.digital import descripcion as DESC
from academic_core.domain.digital import json_seguro
from academic_core.domain.digital import msi as M
from academic_core.domain.digital import visores as V
from academic_core.domain.digital.esquema import BLOQUES, MSI, SUB
from academic_core.domain.digital.esquema import interior as interior_de
from academic_core.errors import ValidationError
from academic_core.ui import digital_geometria as G
from academic_core.ui import textos_digital as TX
from academic_core.ui.canvas import (
    MiniMap,
    Selection,
    SnapshotStack,
    Viewport,
    get_style,
)
from academic_core.ui.canvas.geometry import Bounds
from academic_core.ui.regional import entrada
from academic_core.ui.theme import current_tokens

CELL = 20
#: DL-13 (§16.1): cuánto más grueso es un cable a 1 que uno a 0 (en píxeles)
GROSOR_UNO = 1.4
TOOLS = (("select", "Mover"), ("wire", "Cable"), (INPUT, "Entrada"), (OUTPUT, "Salida"),
         *((g, g) for g in GATES), ("BUFIF1", "Tres estados"), ("BUFIF0", "Tres estados (EN̅)"),
         ("NAND_OD", "NAND drenador abierto"), ("NOT_OD", "NOT drenador abierto"),
         (PULLUP, "Pull-up"),
         ("DFF", "Biestable D"), ("TFF", "Biestable T"), ("JKFF", "Biestable JK"),
         ("SRFF", "Biestable SR"), ("DLATCH", "Latch D"),
         (CONST0, "0"), (CONST1, "1"), (LABEL, "Etiqueta"),
         (NOTE, "Nota"), (SPLIT, "Separar bus"), (JOIN, "Unir bus"),
         ("LED", "LED"), ("BARRA", "Barra LED"), ("SEG7D", "7 segmentos"), ("HEXD", "Hex"),
         ("MATRIZ", "Matriz LED"), ("delete", "Borrar"))
PLACEABLE = (INPUT, OUTPUT, *GATES, *TRISTATE, "NAND_OD", "NOT_OD", PULLUP, *FLIPFLOPS, CONST0,
             CONST1, LABEL, NOTE, SPLIT, JOIN, *VISORES)
HINTS = {
    "select": "Clic: elegir (Mayús+clic añade). Arrastra para mover o enmarcar. Arrastra el "
              "extremo de un cable para reconectarlo. Doble clic: propiedades.",
    INPUT: "Clic en el lienzo (o Intro en el cursor) para colocar una entrada.",
    "wire": "Clic en una salida (o en un bit de un separador) y luego en un pin.",
    "delete": "Clic en un elemento o sobre un cable para borrarlo.",
}
HINT_COLOCAR = "Clic en el lienzo (o Intro en el cursor) para colocar el elemento."
#: Autocompletado de herramientas (§6.2 «escribe nand y aparece»).
ALIAS = {"entrada": INPUT, "salida": OUTPUT, "sonda": OUTPUT, "led": "LED",
         "barra": "BARRA", "barra led": "BARRA", "7 segmentos": "SEG7D", "siete segmentos": "SEG7D",
         "display": "SEG7D", "visor": "SEG7D", "hex": "HEXD", "hexadecimal": "HEXD",
         "matriz": "MATRIZ", "matriz led": "MATRIZ",
         "constante 0": CONST0, "constante 1": CONST1, "cero": CONST0, "uno": CONST1,
         "etiqueta": LABEL, "nota": NOTE, "texto": NOTE, "separador": SPLIT, "unión": JOIN,
         "union": JOIN, "cable": "wire", "mover": "select", "borrar": "delete",
         "tres estados": "BUFIF1", "triestado": "BUFIF1", "bufif1": "BUFIF1", "bufif0": "BUFIF0",
         "pull-up": PULLUP, "pullup": PULLUP, "resistencia": PULLUP,
         "drenador abierto": "NAND_OD", "nand od": "NAND_OD", "not od": "NOT_OD",
         "biestable": "DFF", "flip-flop": "DFF", "biestable d": "DFF", "biestable t": "TFF",
         "biestable jk": "JKFF", "biestable sr": "SRFF", "registro": "DFF",
         "latch": "DLATCH", "latch d": "DLATCH", "cerrojo": "DLATCH",
         **{f.lower(): f for f in FLIPFLOPS},
         **{g.lower(): g for g in GATES}}
KEYS = {Qt.Key.Key_V: "select", Qt.Key.Key_W: "wire", Qt.Key.Key_I: INPUT, Qt.Key.Key_Q: OUTPUT,
        Qt.Key.Key_A: "AND", Qt.Key.Key_O: "OR", Qt.Key.Key_N: "NOT", Qt.Key.Key_X: "XOR",
        Qt.Key.Key_L: LABEL, Qt.Key.Key_T: NOTE}
INVERTED = {"NOT", "NAND", "NOR", "XNOR"}
SYMBOL = {"NOT": "1", "AND": "&", "NAND": "&", "OR": "≥1", "NOR": "≥1", "XOR": "=1", "XNOR": "=1"}
#: grupos del árbol de elementos (textos del catálogo, ``TX.tr`` donde se muestran)
NOMBRE = {INPUT: "Entradas", OUTPUT: "Salidas", CONST0: "Constantes", CONST1: "Constantes",
          LABEL: "Etiquetas", NOTE: "Notas", SPLIT: "Buses", JOIN: "Buses"}
GRUPO_PUERTAS = "Puertas"


# -- compatibilidad (zoom 1, sin desplazamiento) ---------------------------------------------
def size(el: dict) -> tuple[float, float]:
    w, h = G.tamano(el)
    return w * CELL, h * CELL


def out_pos(el: dict) -> QPointF:
    x, y = G.salida(el)
    return QPointF(x * CELL, y * CELL)


def pin_pos(el: dict, pin: int) -> QPointF:
    x, y = G.pin(el, pin)
    return QPointF(x * CELL, y * CELL)


def _drc_fallido(exc) -> tuple:
    """Si el DRC no puede terminar, un hallazgo de error que lo dice (no una lista vacía)."""
    from academic_core.domain.digital.drc import Hallazgo
    msg = TX.error(exc, getattr(exc, "message", str(exc)).split(": ", 1)[-1])
    return (Hallazgo("error", "DRC-00", "*", TX.t("editor.no_pudo_comprobar_diseno", msg=msg),
                     TX.t("editor.revisa_circuito_mientras_tanto")),)


#: Por debajo de estos píxeles por celda se dibuja en modo simplificado (cajas y cables sin
#: símbolos, pines ni texto): con miles de elementos a la vista el detalle no se distingue.
LOD_PX = 7


def _resumen_msi(tipo: str) -> str:
    """Qué hace el componente MSI ``tipo`` (su documentación, con plantilla ``dd.msi.doc``:
    en el idioma en uso), recortado a 160 caracteres para el diálogo de parámetros."""
    doc = TX.mensaje(M.ayuda_doc(tipo)) if tipo in M.CATALOGO else ""
    return doc if len(doc) <= 160 else doc[:159] + "…"


class DigitalEditorView(QWidget):
    changed = Signal()
    hint = Signal(str)
    tool_changed = Signal(str)
    selection_changed = Signal()
    drc_actualizado = Signal()
    abrir_pedido = Signal(str)       # DL-9: abrir el interior de un bloque
    vivo_actualizado = Signal()      # DL-13: cambiaron los valores en vivo

    def __init__(self, design: DigitalDesign | None = None, parent=None):
        super().__init__(parent)
        self.design = design or DigitalDesign()
        self.tool = "select"
        self.vp = Viewport(grid=CELL, zoom=1.0, pan_x=0.0, pan_y=0.0, min_zoom=0.1, max_zoom=4.0)
        self.selection = Selection()
        self.resaltados: frozenset[str] = frozenset()   # DL-7: camino causal (color propio)
        self.history = SnapshotStack(self.design.snapshot(), limit=200)
        self.style_id = "iec"
        self.show_grid = True
        self.show_minimap = True
        self.live = False
        #: DL-9: vista del interior de un componente de la biblioteca (no se edita)
        self.solo_lectura = False
        self.live_inputs: dict[str, int] = {}
        self._pulsando: set[str] = set()         # DL-7: pulsadores aún pulsados
        self._live_values: dict = {}             # red plana → 0/1 (o "0"/"1"/"X"/"Z"/"U")
        #: DL-8: valores de las entradas tras cada clic del modo en vivo (circuitos con
        #: biestables: su estado sale de simular esta historia entera)
        self._live_historia: list[dict] = []
        self._src: str | None = None             # cable en curso (referencia de origen)
        self._drag: dict | None = None           # mover / enmarcar / desplazar / reconectar
        self._hover_net: str | None = None
        self._cursor = (2, 2)                    # cursor de rejilla para el teclado
        self._kbd_src: str | None = None
        self._findings: tuple = ()
        self._bits: dict = {}
        self._index = None
        self._drc_pendiente = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.DRC_DIFERIDO_MS)
        self._timer.timeout.connect(self.flush_drc)
        self._gen = 0
        self.painted = 0                         # elementos pintados en el último repintado
        self.simplificado = False                # último repintado en modo simplificado
        self.setMinimumSize(420, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(TX.t("editor.editor_circuito_digital"))
        self.setToolTip(TX.t("editor.lienzo_circuito_digital"))
        self._refresh()

    # -- estado ------------------------------------------------------------------------
    def set_design(self, design: DigitalDesign) -> None:
        self.design, self._src, self._drag = design, None, None
        self.selection = Selection()
        self.history.reset(design.snapshot())
        self.live_inputs = {}
        self._live_historia = []
        self._refresh()
        self.changed.emit()
        self.selection_changed.emit()

    def set_tool(self, tool: str) -> None:
        self.tool, self._src, self._kbd_src = tool, None, None
        self.hint.emit(TX.tr(HINTS.get(tool, HINT_COLOCAR)))
        self.tool_changed.emit(tool)
        self.update()

    def set_style(self, style_id: str) -> None:
        self.style_id = get_style(style_id).id
        self.update()

    #: DL-13 (§16.1): la leyenda de los valores, en palabras
    @property
    def LEYENDA_VALORES(self) -> str:
        return TX.t("editor.leyenda_valores")

    def set_live(self, on: bool) -> None:
        self.live = bool(on)
        self._live_historia = [dict(self.live_inputs)] if self.live else []
        self._update_live()
        if self.live:
            self.hint.emit(self.LEYENDA_VALORES)
        self.update()

    def _geom(self) -> None:
        """Índice espacial y rutas de los cables (se recalculan al cambiar, no al pintar)."""
        self._rev_geom = getattr(self, "_rev_geom", 0) + 1
        self._index = G.DocumentoDigital(self.design).indice()
        els = self.design.elements
        if len(self.design.wires) <= G.MAX_CABLES_ENRUTADOR:
            r = G.enrutar(els, self.design.wires)
            self._rutas, self._uniones_enrutadas = r.rutas, r.uniones
        else:                                           # diseños grandes: codo simple
            self._rutas = {w: G.ruta(els, *w) for w in self.design.wires}
            self._uniones_enrutadas = None
        self._toca: dict[str, list] = {}               # elemento → cables que lo tocan
        for w in self.design.wires:
            self._toca.setdefault(w[0].split(".", 1)[0], []).append(w)
            self._toca.setdefault(w[1], []).append(w)
        self._uniones = (self._uniones_enrutadas if self._uniones_enrutadas is not None
                         else G.uniones(els, self.design.wires))

    def _geom_parcial(self, ids) -> None:
        """Al arrastrar: solo las cajas y los cables de lo que se mueve (no todo el diseño),
        con el codo simple; al soltar, ``_refresh`` vuelve a enrutar todo."""
        els = self.design.elements
        self._rev_geom = getattr(self, "_rev_geom", 0) + 1
        for eid in ids:
            self._index.move(eid, G.caja(els[eid]))
            for w in self._toca.get(eid, ()):
                self._rutas[w] = G.ruta(els, *w)
        self._uniones = G.uniones(els, self.design.wires)

    def _refresh(self) -> None:
        """Tras cada cambio: geometría y, enseguida o diferido, DRC y valores en vivo."""
        self._geom()
        self.selection = Selection(frozenset(i for i in self.selection.ids
                                             if i in self.design.elements))
        self._gen += 1
        if len(self.design.elements) <= self.drc_inmediato_hasta:
            self.flush_drc()
        else:
            self._drc_pendiente = True
            self._timer.start()
        self.update()

    #: Hasta este tamaño el DRC en vivo corre en cada edición; por encima se aplaza hasta
    #: que el usuario deja de editar (``DRC_DIFERIDO_MS``) para que la edición no espere.
    #: No se usa un hilo: el DRC es Python puro y, por el GIL, en un hilo frenaba el pintado
    #: (medido: pintar 54 ms → 145–515 ms mientras corría) sin terminar antes.
    drc_inmediato_hasta = 500
    DRC_DIFERIDO_MS = 250

    def flush_drc(self) -> None:
        """Aplanado (una sola vez), DRC y valores en vivo del estado actual."""
        self._timer.stop()
        self._drc_pendiente = False
        plano = self.design.plano()
        self._bits = plano.bits
        try:
            self._findings = self.design.drc(aplanado=plano)
        except ValidationError as exc:
            self._findings = _drc_fallido(exc)          # falla cerrado: nunca «sin hallazgos»
            self.hint.emit(TX.error(exc, str(exc)))
        self._update_live()
        self.drc_actualizado.emit()
        self.update()

    @property
    def ultimos_hallazgos(self) -> tuple:
        """Los últimos hallazgos calculados, sin forzar un DRC aplazado (para pintar)."""
        return self._findings

    @property
    def drc_pendiente(self) -> bool:
        return self._drc_pendiente

    def _update_live(self) -> None:
        self._live_values = {}
        if not self.live:
            return
        try:
            if self.design.es_secuencial():              # DL-8: biestables (motor ampliado)
                h = self._live_historia or [dict(self.live_inputs)]
                if h[-1] != self.live_inputs:
                    h = h + [dict(self.live_inputs)]
                self._live_values = self.design.evaluar_secuencial(h)
            elif self.design.tiene_tres_estados():       # cinco valores (motor ampliado)
                self._live_values = self.design.evaluar5(self.live_inputs)
            else:
                self._live_values = self.design.evaluar(self.live_inputs)
        except ValidationError as exc:
            self.hint.emit(TX.t("editor.modo_vivo_pausa") + TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
        self.vivo_actualizado.emit()

    @property
    def findings(self) -> tuple:
        """Hallazgos del estado actual (si había un DRC aplazado, se calcula ya)."""
        if self._drc_pendiente:
            self.flush_drc()
        return self._findings

    def _do(self, label: str, fn, *args, **kw):
        """Una operación del diseño = un paso de deshacer. Si falla, el diseño vuelve
        exactamente al último estado registrado (nada a medias)."""
        if self.solo_lectura:
            self.hint.emit(TX.t("editor.interior_componente_biblioteca_solo"))
            return None
        try:
            result = fn(*args, **kw)
        except ValidationError as exc:
            self.design.restore(self.history.state)
            self.hint.emit(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            self._refresh()
            return None
        self.history.push(label, self.design.snapshot())
        self._refresh()
        self.changed.emit()
        return result if result is not None else True

    def undo(self) -> bool:
        label = self.history.undo_label
        if not self.history.undo():
            return False
        self.design.restore(self.history.state)
        self.hint.emit(TX.t("editor.deshecho", label=label))
        self._refresh()
        self.changed.emit()
        return True

    def redo(self) -> bool:
        label = self.history.redo_label
        if not self.history.redo():
            return False
        self.design.restore(self.history.state)
        self.hint.emit(TX.t("editor.rehecho", label=label))
        self._refresh()
        self.changed.emit()
        return True

    # -- gestos (también desde las pruebas) -------------------------------------------------
    def place(self, kind: str, gx: int, gy: int):
        gx, gy = max(0, gx), max(0, gy)
        eid = self._do(TX.t("editor.colocar", kind=kind), self.design.add, kind, gx, gy)
        if eid:
            self.select([eid])
        return eid

    def place_msi(self, componente: str, params: dict | None = None, gx: int = 2, gy: int = 2):
        """DL-9: coloca un componente de la biblioteca (``msi.CATALOGO``)."""
        eid = self._do(TX.t("editor.colocar_2", componente=componente), self.design.add_msi, componente, params,
                       max(0, gx), max(0, gy))
        if eid:
            self.select([eid])
        return eid

    def place_sub(self, diseno, nombre: str = "sub", gx: int = 2, gy: int = 2):
        """DL-9: coloca un subcircuito (copia de otro diseño)."""
        eid = self._do(TX.t("editor.colocar_subcircuito", nombre=nombre), self.design.add_sub, diseno, nombre,
                       max(0, gx), max(0, gy))
        if eid:
            self.select([eid])
        return eid

    def set_msi_params(self, eid: str, texto: str) -> bool:
        """Cambia los parámetros de un componente a partir de su texto JSON."""
        try:
            params = json_seguro.cargar(texto)
        except ValueError as exc:
            self.hint.emit(TX.t("editor.parametros_json_no_valido", msg=exc.msg))
            return False
        if not isinstance(params, dict):
            self.hint.emit(TX.t("editor.parametros_hace_falta_objeto"))
            return False
        return bool(self._do(TX.t("editor.cambiar_parametros"), self.design.set_msi, eid, params))

    def set_sub_design(self, eid: str, diseno) -> bool:
        """Escribe el interior editado de un subcircuito (un paso de deshacer)."""
        return bool(self._do(TX.t("editor.editar_subcircuito"), self.design.set_sub, eid, diseno))

    def wire(self, src: str, dst: str, pin: int):
        return self._do(TX.t("editor.op.conectar"), self.design.connect, src, dst, pin)

    def resaltar(self, ids) -> None:
        """DL-7: marca elementos (y los cables que salen de ellos) con el color de aviso del
        tema, aparte de la selección; ``[]`` lo quita."""
        self.resaltados = frozenset(i for i in ids if i in self.design.elements)
        self.update()

    def select(self, ids) -> None:
        self.selection = Selection(frozenset(i for i in ids if i in self.design.elements))
        self.selection_changed.emit()
        self.update()

    def delete_selection(self):
        if not self.selection:
            return None
        return self._do(TX.t("editor.borrar", v=len(self.selection)), self.design.delete_many, list(self.selection))

    def move_selection(self, dx: int, dy: int):
        if not self.selection:
            return None
        return self._do(TX.t("editor.mover"), self.design.move_many, list(self.selection), dx, dy)

    def rotate_selection(self, steps: int = 1):
        ids = list(self.selection)
        return self._do(TX.t("editor.girar"), lambda: [self.design.rotate(i, steps) for i in ids]) if ids else None

    def flip_selection(self):
        ids = list(self.selection)
        return self._do(TX.t("editor.voltear"), lambda: [self.design.flip(i) for i in ids]) if ids else None

    def align_selection(self, how: str):
        return self._do(TX.t("editor.op.alinear"), self.design.align, list(self.selection), how)

    def distribute_selection(self, axis: str):
        return self._do(TX.t("editor.op.distribuir"), self.design.distribute, list(self.selection), axis)

    def copy_selection(self) -> str | None:
        if not self.selection:
            return None
        text = json.dumps(self.design.fragment(list(self.selection)))
        QApplication.clipboard().setText(text)
        self.hint.emit(TX.t("editor.copiados_elementos", v=len(self.selection)))
        return text

    def cut_selection(self):
        if self.copy_selection() is not None:
            return self._do(TX.t("editor.cortar"), self.design.delete_many, list(self.selection))
        return None

    def paste(self, text: str | None = None):
        text = QApplication.clipboard().text() if text is None else text
        try:
            frag = json_seguro.cargar(text)
        except (ValueError, TypeError):
            self.hint.emit(TX.t("editor.portapapeles_no_contiene_fragmento"))
            return None
        ids = self._do(TX.t("editor.pegar"), self.design.paste, frag)
        if ids:
            self.select(ids)
        return ids

    def select_all(self) -> None:
        self.select(self.design.elements)

    def fit(self) -> None:
        pts = []
        for _eid, b in G.DocumentoDigital(self.design).elements():
            pts += [(b.x0, b.y0), (b.x1, b.y1)]
        self.vp.fit(pts, max(1, self.width()), max(1, self.height()))
        self.update()

    def zoom(self, factor: float) -> None:
        self.vp.zoom_at(factor, self.width() / 2, self.height() / 2)
        self.update()

    def center_on(self, eid: str) -> None:
        if eid not in self.design.elements:
            return
        cx, cy = G.caja(self.design.elements[eid]).center
        u = self.vp.unit()
        self.vp.pan_x = self.width() / 2 - cx * u
        self.vp.pan_y = self.height() / 2 - cy * u
        self.update()

    def toggle_input(self, eid: str) -> None:
        """Modo en vivo: un clic en una entrada cambia su valor (un bus cuenta +1)."""
        e = self.design.elements.get(eid)
        if not e or e["type"] != INPUT:
            return
        w = e.get("width", 1)
        self.live_inputs[eid] = (self.live_inputs.get(eid, 0) + 1) % (1 << w)
        self._apuntar_historia()
        self._update_live()
        self.update()

    def _apuntar_historia(self) -> None:
        if not self._live_historia:
            self._live_historia = [{}]
        self._live_historia.append(dict(self.live_inputs))

    def reiniciar_vivo(self) -> None:
        """DL-8: vuelve a arrancar el modo en vivo (biestables a su valor inicial)."""
        self._live_historia = [dict(self.live_inputs)]
        self._update_live()
        self.update()

    #: DL-7: duración del pulsador del modo en vivo (Mayús + clic en una entrada)
    PULSO_MS = 400

    def pulsar(self, eid: str, ms: int | None = None) -> None:
        """Modo en vivo: pulsador temporizado. La entrada cambia como con un clic y vuelve sola
        a su valor anterior al cabo de ``ms`` (``PULSO_MS``); un segundo pulso mientras dura
        no se acumula."""
        from PySide6.QtCore import QTimer
        e = self.design.elements.get(eid)
        if not e or e["type"] != INPUT or eid in self._pulsando:
            return
        antes = self.live_inputs.get(eid, 0)
        self._pulsando.add(eid)
        self.toggle_input(eid)

        def soltar():
            self._pulsando.discard(eid)
            if eid in self.design.elements:
                self.live_inputs[eid] = antes
                self._apuntar_historia()
                self._update_live()
                self.update()
        QTimer.singleShot(self.PULSO_MS if ms is None else int(ms), soltar)

    def live_value(self, ref: str) -> int | str | None:
        """Valor en vivo de un cable: entero (0/1 o el valor del bus), o ``"X"``, ``"Z"`` o
        ``"U"`` si algún bit no es 0/1 (circuitos con tres estados)."""
        if not self.live or not self._live_values:
            return None
        bits = self._bits.get(ref)
        if not bits or any(b not in self._live_values for b in bits):
            return None
        vs = [self._live_values[b] for b in bits]
        if all(isinstance(v, int) or v in ("0", "1") for v in vs):
            return sum(int(v) << k for k, v in enumerate(vs))
        raros = [v for v in vs if not (isinstance(v, int) or v in ("0", "1"))]
        return raros[0] if len(vs) == 1 else "?"

    def fix(self, finding) -> str | None:
        msg = self._do(TX.t("editor.arreglar_2", regla=finding.regla), self.design.arreglar, finding)
        if msg:
            msg = TX.mensaje(msg) if isinstance(msg, str) else msg   # DL-13: con plantilla
            self.hint.emit(msg)
        return msg

    # -- coordenadas y búsqueda -----------------------------------------------------------
    def _g(self, p: QPointF) -> tuple[float, float]:
        u = self.vp.unit()
        return (p.x() - self.vp.pan_x) / u, (p.y() - self.vp.pan_y) / u

    def _px(self, gx: float, gy: float) -> QPointF:
        x, y = self.vp.to_px(gx, gy)
        return QPointF(x, y)

    def element_at(self, p: QPointF) -> str | None:
        gx, gy = self._g(p)
        hits = self._index.at(gx, gy)
        return hits[-1] if hits else None

    def _cerca(self) -> float:
        return max(0.4, 0.75 * CELL / self.vp.unit()) if self.vp.unit() < CELL else 0.75

    def pin_at(self, p: QPointF) -> tuple[str, int] | None:
        gx, gy = self._g(p)
        r = self._cerca()
        for eid in self._index.query(Bounds(gx - 2, gy - 2, gx + 2, gy + 2)):
            e = self.design.elements[eid]
            for k in range(len(G.pines_locales(e))):
                qx, qy = G.pin(e, k)
                if abs(qx - gx) <= r and abs(qy - gy) <= 0.5:
                    return eid, k
        return None

    def source_at(self, p: QPointF) -> str | None:
        """Referencia de origen bajo el ratón: una salida cercana (``split.k`` en un
        separador) o, si no, el elemento si tiene una sola salida."""
        gx, gy = self._g(p)
        best, dist = None, 0.8
        for eid in self._index.query(Bounds(gx - 2, gy - 2, gx + 2, gy + 2)):
            for suf, (qx, qy) in G.salidas(self.design.elements[eid]):
                d = abs(qx - gx) + abs(qy - gy)
                if d < dist:
                    best, dist = eid + (suf or ""), d
        if best:
            return best
        eid = self.element_at(p)
        if eid:
            outs = G.salidas(self.design.elements[eid])
            if len(outs) == 1:
                return eid
        return None

    def wire_at(self, p: QPointF) -> tuple[str, int] | None:
        gx, gy = self._g(p)
        tol = 5 / self.vp.unit()
        for (s, d, pin), pts in self._rutas.items():
            for (x1, y1), (x2, y2) in pairwise(pts):
                if min(x1, x2) - tol <= gx <= max(x1, x2) + tol and \
                        min(y1, y2) - tol <= gy <= max(y1, y2) + tol:
                    return d, pin
        return None

    # -- ratón -------------------------------------------------------------------------
    def mousePressEvent(self, e) -> None:
        self.setFocus()
        p = e.position()
        gx, gy = self._g(p)
        if e.button() == Qt.MouseButton.MiddleButton or (
                e.button() == Qt.MouseButton.LeftButton and self._space):
            self._drag = {"kind": "pan", "last": p}
            return
        if self.show_minimap and (mm := self._minimap()) and self._in_rect(p, mm.rect):
            cx, cy = mm.grid_at(p.x(), p.y())
            u = self.vp.unit()
            self.vp.pan_x, self.vp.pan_y = self.width() / 2 - cx * u, self.height() / 2 - cy * u
            self.update()
            return
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if self.tool in PLACEABLE:
            w, h = G.tamano_local({"type": self.tool, "n": 2, "width": 4, "text": "nota"})
            self.place(self.tool, round(gx - w / 2), round(gy - h / 2))
        elif self.tool == "select":
            eid = self.element_at(p)
            if self.live and eid and self.design.elements[eid]["type"] == INPUT:
                if shift:
                    self.pulsar(eid)          # DL-7: pulsador que vuelve solo
                else:
                    self.toggle_input(eid)
                return
            pin = self.pin_at(p)
            dentro = eid and G.caja(self.design.elements[eid]).padded(-0.15).contains(gx, gy)
            if pin and self.design.source_of(*pin) is not None and not dentro:
                self._drag = {"kind": "rewire", "from": pin, "at": p}
                self.hint.emit(TX.t("editor.suelta_sobre_otro_pin"))
                return
            if eid:
                if shift:
                    self.select(self.selection.toggle(eid).ids)
                elif eid not in self.selection.ids:
                    self.select([eid])
                self._drag = {"kind": "move", "start": (round(gx), round(gy)), "moved": (0, 0)}
            else:
                if not shift:
                    self.select([])
                self._drag = {"kind": "marquee", "a": p, "b": p, "keep": self.selection if shift else Selection()}
        elif self.tool == "wire":
            pin = self.pin_at(p)
            if self._src and pin:
                self.wire(self._src, *pin)
                self._src = None
                self.hint.emit(TX.tr(HINTS["wire"]))
            elif not pin and (ref := self.source_at(p)):
                self._src = ref
                self.hint.emit(TX.t("editor.origen_ahora_clic_pin", ref=ref))
            self.update()
        elif self.tool == "delete":
            if (eid := self.element_at(p)):
                self._do(TX.t("editor.borrar_2", eid=eid), self.design.delete, eid)
            elif (w := self.wire_at(p)):
                self._do(TX.t("editor.borrar_cable"), self.design.disconnect, *w)

    _space = False

    def mouseMoveEvent(self, e) -> None:
        p = e.position()
        d = self._drag
        if d is None:
            ref = None
            if (w := self.wire_at(p)):
                ref = self.design.source_of(*w)
            elif (eid := self.element_at(p)) and len(G.salidas(self.design.elements[eid])) == 1:
                ref = eid
            if ref != self._hover_net:
                self._hover_net = ref
                self.update()
            return
        if d["kind"] == "pan":
            self.vp.pan_by(p.x() - d["last"].x(), p.y() - d["last"].y())
            d["last"] = p
        elif d["kind"] == "move":
            gx, gy = self._g(p)
            dx, dy = round(gx) - d["start"][0], round(gy) - d["start"][1]
            mx, my = d["moved"]
            if (dx, dy) != (mx, my):
                try:
                    self.design.move_many(list(self.selection), dx - mx, dy - my)
                    d["moved"] = (dx, dy)
                    self._geom_parcial(list(self.selection))
                except ValidationError:
                    pass
        elif d["kind"] == "marquee":
            d["b"] = p
        self.update()

    def mouseReleaseEvent(self, e) -> None:
        d, self._drag = self._drag, None
        if not d:
            return
        if d["kind"] == "move" and d["moved"] != (0, 0):
            self.history.push(TX.t("editor.mover"), self.design.snapshot())
            self._refresh()
            self.changed.emit()
        elif d["kind"] == "marquee":
            (x0, y0), (x1, y1) = self._g(d["a"]), self._g(d["b"])
            box = Bounds(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            if box.width > 0.2 or box.height > 0.2:
                picked = self.selection.marquee(self._index, box, mode="inside")
                self.select(d["keep"].ids | picked.ids)
        elif d["kind"] == "rewire":
            target = self.pin_at(e.position())
            old = d["from"]
            if target and target != old:
                src = self.design.source_of(*old)

                def mover():
                    self.design.disconnect(*old)
                    self.design.connect(src, *target)
                self._do(TX.t("editor.op.reconectar"), mover)
        self.update()

    def mouseDoubleClickEvent(self, e) -> None:
        if self.tool != "select" or not (eid := self.element_at(e.position())):
            return
        self.edit_properties(eid)

    def wheelEvent(self, e) -> None:
        steps = e.angleDelta().y() / 120
        if steps:
            p = e.position()
            self.vp.zoom_at(1.15 ** steps, p.x(), p.y())
            self.update()

    # -- teclado -----------------------------------------------------------------------
    def keyPressEvent(self, e) -> None:
        k, mods = e.key(), e.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        if ctrl:
            acts = {Qt.Key.Key_Z: self.undo, Qt.Key.Key_Y: self.redo, Qt.Key.Key_C: self.copy_selection,
                    Qt.Key.Key_X: self.cut_selection, Qt.Key.Key_V: self.paste,
                    Qt.Key.Key_A: self.select_all}
            if k in acts:
                if k == Qt.Key.Key_Z and shift:
                    self.redo()
                else:
                    acts[k]()
                return
            return super().keyPressEvent(e)
        arrows = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1),
                  Qt.Key.Key_Down: (0, 1)}
        if k in arrows:
            dx, dy = arrows[k]
            step = 5 if shift else 1
            if self.selection:
                self.move_selection(dx * step, dy * step)
            else:
                self._cursor = (max(0, self._cursor[0] + dx * step), max(0, self._cursor[1] + dy * step))
                self.update()
            return
        if k == Qt.Key.Key_Space:
            self._space = True
            return
        if k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selection()
        elif k == Qt.Key.Key_Escape:
            if self._src or self._kbd_src:
                self._src = self._kbd_src = None
                self.hint.emit(TX.t("editor.cable_cancelado"))
            elif self.selection:
                self.select([])
            else:
                self.set_tool("select")
            self.update()
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom(1.2)
        elif k == Qt.Key.Key_Minus:
            self.zoom(1 / 1.2)
        elif k == Qt.Key.Key_F:
            self.fit()
        elif k == Qt.Key.Key_R:
            self.rotate_selection(-1 if shift else 1)
        elif k == Qt.Key.Key_M:
            self.flip_selection()
        elif k == Qt.Key.Key_Tab:
            self._cycle(-1 if shift else 1)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._enter()
        elif Qt.Key.Key_1 <= k <= Qt.Key.Key_9 and self.tool == "wire":
            self._kbd_connect(k - Qt.Key.Key_1)
        elif k in KEYS:
            self.set_tool(KEYS[k])
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Space:
            self._space = False
        super().keyReleaseEvent(e)

    def focusNextPrevChild(self, nxt: bool) -> bool:
        return False

    def _cycle(self, step: int) -> None:
        ids = list(self.design.elements)
        if not ids:
            return
        cur = next(iter(self.selection), None)
        i = (ids.index(cur) + step) % len(ids) if cur in ids else 0
        self.select([ids[i]])
        self.center_on(ids[i])
        self.hint.emit(TX.t("editor.elegido", v=ids[i]))

    def _enter(self) -> None:
        if self.tool in PLACEABLE:
            self.place(self.tool, *self._cursor)
        elif self.tool == "wire" and len(self.selection) == 1:
            eid = next(iter(self.selection))
            outs = G.salidas(self.design.elements[eid])
            if outs:
                self._kbd_src = eid + (outs[0][0] or "")
                self.hint.emit(TX.t("editor.origen_tab_hasta_destino", _kbd_src=self._kbd_src))
        elif self.tool == "select" and len(self.selection) == 1:
            self.edit_properties(next(iter(self.selection)))

    def edit_delay(self, eid: str) -> None:  # pragma: no cover - diálogo
        el = self.design.elements[eid]
        actual = "/".join(el.get("retardo", []))
        txt, ok = QInputDialog.getText(self, TX.t("editor.retardo_puerta"),
                                       TX.t("editor.retardo_de", eid=eid), text=actual)
        if ok:
            self.set_delay(eid, txt)

    def set_od(self, eid: str, on: bool) -> bool:
        return self._do(TX.t("editor.drenador_abierto"), self.design.set_od, eid, on) is not None

    def set_delay(self, eid: str, texto: str) -> bool:
        partes = [entrada(x.strip()) for x in texto.split("/") if x.strip()]
        if len(partes) > 2:
            self.hint.emit(TX.t("editor.escribe_retardo_tplh_tphl"))
            return False
        return self._do(TX.t("editor.cambiar_retardo"), self.design.set_delay, eid, *partes) is not None

    def _kbd_connect(self, pin: int) -> None:
        if not self._kbd_src or len(self.selection) != 1:
            self.hint.emit(TX.t("editor.primero_intro_sobre_origen"))
            return
        dst = next(iter(self.selection))
        if self.wire(self._kbd_src, dst, pin):
            self.hint.emit(TX.t("editor.conectado_pin", _kbd_src=self._kbd_src, dst=dst, v=pin + 1))
            self._kbd_src = None

    # -- propiedades ---------------------------------------------------------------------
    def edit_properties(self, eid: str) -> None:
        el = self.design.elements[eid]
        t = el["type"]
        if t == INPUT:
            self.edit_input(eid)
        elif t == MSI:
            texto, ok = QInputDialog.getMultiLineText(
                self, TX.t("editor.parametros", v=el['componente']),
                _resumen_msi(el["componente"]) + "\n(JSON)",
                json.dumps(el.get("params", {}), ensure_ascii=False))
            if ok:
                self.set_msi_params(eid, texto)
        elif t == SUB:
            self.abrir_pedido.emit(eid)
        elif t in FLIPFLOPS:
            self.edit_flipflop(eid)
        elif t in TRISTATE:
            self.edit_delay(eid)
        elif t in GATES and t != "NOT":
            n, ok = QInputDialog.getInt(self, TX.t("editor.pines_entrada"), TX.t("editor.entradas_de", eid=eid), el["n"], 2, 8)
            if ok:
                self._do(TX.t("editor.cambiar_entradas"), self.design.set_arity, eid, n)
        elif t == LABEL:
            net, ok = QInputDialog.getText(self, TX.t("editor.etiqueta_red"), TX.t("editor.nombre_red"), text=el["net"])
            if ok:
                self._do(TX.t("editor.renombrar_red"), self.design.set_net, eid, net)
        elif t == NOTE:
            txt, ok = QInputDialog.getMultiLineText(self, TX.t("editor.nota"), TX.t("editor.dlg.texto"), el.get("text", ""))
            if ok:
                self._do(TX.t("editor.editar_nota"), self.design.set_text, eid, txt)
        elif t == OUTPUT:
            self.edit_output(eid)
        elif t in (SPLIT, JOIN):
            lo = 2 if t in (SPLIT, JOIN) else 1
            w, ok = QInputDialog.getInt(self, TX.t("editor.anchura_bus"), TX.t("editor.bits_de", eid=eid),
                                        el.get("width", 1), lo, 32)
            if ok:
                self._do(TX.t("editor.cambiar_anchura"), self.design.set_width, eid, w)

    def set_vista(self, eid: str, vista: str, filas: int | None = None,
                  base: str | None = None) -> bool:
        """Cambia cómo se ve una salida (§9.5); un paso de deshacer."""
        return bool(self._do(TX.t("editor.cambiar_vista"), self.design.set_vista, eid, vista, filas, base))

    def edit_output(self, eid: str) -> None:
        el = self.design.elements[eid]
        w, ok = QInputDialog.getInt(self, TX.t("editor.anchura_bus"), TX.t("editor.bits_de", eid=eid),
                                    el.get("width", 1), 1, 32)
        if not ok:
            return
        if w != el.get("width", 1):
            self._do(TX.t("editor.cambiar_anchura"), self.design.set_width, eid, w)
        nombres = {"sonda": TX.t("editor.sonda_valor"), "led": "LED", "barra": TX.t("editor.barra_led_2"),
                   "7seg": TX.t("editor.segmentos_g_punto"), "hex": TX.t("editor.visor_hexadecimal"),
                   "matriz": TX.t("editor.matriz_led_2")}
        actual = list(nombres).index(el.get("vista", "sonda"))
        txt, ok = QInputDialog.getItem(self, TX.t("editor.dlg.vista"), TX.t("editor.como_ve", eid=eid),
                                       list(nombres.values()), actual, False)
        if not ok:
            return
        vista = next(k for k, v in nombres.items() if v == txt)
        filas = base = None
        if vista == "matriz":
            filas, ok = QInputDialog.getInt(self, TX.t("editor.matriz"), TX.t("editor.filas_divide_anchura"),
                                            el.get("filas", 1), 1, 32)
            if not ok:
                return
        if vista == "sonda":
            base, ok = QInputDialog.getItem(self, TX.t("editor.dlg.sonda"), TX.t("editor.dlg.base"), list(V.BASES),
                                            list(V.BASES).index(el.get("base", "hex")), False)
            if not ok:
                return
        self.set_vista(eid, vista, filas, base)

    def rename_selected(self) -> None:
        if len(self.selection) != 1:
            return
        eid = next(iter(self.selection))
        new, ok = QInputDialog.getText(self, "Renombrar", TX.t("editor.nuevo_nombre", eid=eid), text=eid)
        if ok and self._do(TX.t("editor.op.renombrar"), self.design.rename, eid, new):
            self.select([new])

    def edit_flipflop(self, eid: str) -> None:
        """DL-8: flanco (o nivel, en un latch), valor inicial, asíncronas PRE'/CLR' y retardo
        de un biestable."""
        from academic_core.ui.dialogs import prompt_form
        el = self.design.elements[eid]
        latch = el["type"] == "DLATCH"
        got = prompt_form(self, (TX.t("editor.dlg.latch", eid=eid) if latch else TX.t("editor.dlg.biestable", eid=eid)), [
            ("flanco", TX.t("editor.transparente") if latch else TX.t("editor.flanco_activo"),
             [("EN = 1", "asc"), ("EN = 0", "desc")] if latch else
             [(TX.t("editor.ascendente"), "asc"), (TX.t("editor.descendente"), "desc")], "combo"),
            ("inicial", TX.t("editor.valor_inicial_q"), [("0", "0"), ("1", "1"),
                                                (TX.t("editor.x_desconocido_sin_reset"), "X")], "combo"),
            ("asincronas", TX.t("editor.entradas_asincronas_pre_clr"),
             [("No", "no"), ("Sí", "si")], "combo"),
            ("retardo", TX.t("editor.retardo_d_q_vacio") if latch else
             TX.t("editor.retardo_reloj_q_vacio"),
             (el.get("retardo") or [""])[0], "text"),
        ], context=TX.t("editor.motor_ampliado_simula_biestable"),
            primary=TX.t("desde_imagen.aplicar"))
        if got:
            def aplicar():
                self.design.set_flipflop(eid, got["flanco"],
                                         "X" if got["inicial"] == "X" else int(got["inicial"]),
                                         got["asincronas"] == "si")
                r = "/".join(entrada(x.strip()) for x in str(got.get("retardo", "")).split("/")).strip("/")
                self.design.set_delay(eid, r) if r else self.design.set_delay(eid)
            self._do(TX.t("editor.editar_biestable"), aplicar)

    def edit_input(self, eid: str) -> None:
        from academic_core.ui.dialogs import prompt_form
        el = self.design.elements[eid]
        modes = [(TX.t("editor.constante"), "const"), (TX.t("editor.alternante_toggle"), "toggle"),
                 (TX.t("editor.patron"), "pattern")]
        states = [(TX.t("editor.bajo"), "LOW"), (TX.t("editor.alto"), "HIGH")]
        got = prompt_form(self, TX.t("editor.entrada_de", eid=eid), [
            ("mode", TX.t("editor.tipo_senal"), modes, "combo"),
            ("initial", TX.t("editor.valor_si_constante"), states, "combo"),
            ("first", TX.t("editor.primer_flanco_alternante"), states, "combo"),
            ("start", TX.t("editor.inicio_s"), el["start"], "text"),
            ("period", TX.t("editor.periodo_s_alternante"), el["period"], "text"),
            ("count", TX.t("editor.no_flancos_alternante"), el["count"], "int"),
            ("step", TX.t("editor.paso_s_patron"), el["step"], "text"),
            ("states", TX.t("editor.patron_h_l"), el["states"], "text"),
            ("width", TX.t("editor.anchura_bits_bus"), el.get("width", 1), "int"),
        ], context=TX.t("editor.como_cambia_esta_entrada"), primary=TX.t("desde_imagen.aplicar"))
        if got:
            width = int(got.pop("width", 1))
            for k in ("start", "period", "step"):
                if isinstance(got.get(k), str):
                    got[k] = entrada(got[k])

            def aplicar():
                self.design.set_stimulus(eid, **got)
                self.design.set_width(eid, width)
            self._do(TX.t("editor.editar_entrada"), aplicar)

    # -- pintura -----------------------------------------------------------------------
    def _in_rect(self, p: QPointF, r) -> bool:
        return r[0] <= p.x() <= r[0] + r[2] and r[1] <= p.y() <= r[1] + r[3]

    def _minimap(self) -> MiniMap | None:
        content = self._index.extent() if len(self._index) else None
        if content is None:
            return None
        view = self.vp.visible_grid_box(self.width(), self.height())
        if view.x0 <= content.x0 and view.y0 <= content.y0 and \
                content.x1 <= view.x1 and content.y1 <= view.y1:
            return None                              # todo a la vista: sin minimapa
        w, h = 160.0, 100.0
        return MiniMap(content.padded(2).union(view), view,
                       (self.width() - w - 8, self.height() - h - 8, w, h))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        tk = current_tokens()
        p.fillRect(self.rect(), pal.base())
        ink, accent, muted = pal.text().color(), pal.highlight().color(), pal.mid().color()
        u = self.vp.unit()
        view = self.vp.visible_grid_box(self.width(), self.height()).padded(2)
        if self.show_grid and u >= 6:
            p.setPen(QPen(muted, 1))
            step = 2 if u >= 10 else 6
            gx0, gy0 = int(view.x0) // step * step, int(view.y0) // step * step
            for gx in range(gx0, int(view.x1) + 1, step):
                for gy in range(gy0, int(view.y1) + 1, step):
                    p.drawPoint(self._px(gx, gy))
        els = self.design.elements
        sev = {}
        for f in self._findings:
            if f.elemento in els and f.elemento not in sev:
                sev[f.elemento] = f.gravedad
        color_sev = {"error": QColor(tk.error_ink), "aviso": QColor(tk.warning_ink),
                     "info": QColor(tk.info_ink)}

        # cables (con culling por caja)
        if u < LOD_PX:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        lod = u < LOD_PX
        if lod:
            self._pintar_simplificado(p, ink, accent, muted, tk)
        for (s, d, pin), pts in ([] if lod else self._rutas.items()):
            if not Bounds.of(pts).intersects(view):
                continue
            col, width, estilo, _raro, val = self._estilo_cable(s, d, ink, accent, muted, tk)
            p.setPen(QPen(col, width, estilo))
            path = QPainterPath(self._px(*pts[0]))
            for q in pts[1:]:
                path.lineTo(self._px(*q))
            p.drawPath(path)
            texto = self.etiqueta_valor(s, val)
            if texto:
                p.drawText(self._px(pts[0][0] + 0.3, pts[0][1] - 0.2), texto)
        p.setBrush(ink)
        p.setPen(Qt.PenStyle.NoPen)
        for (x, y) in self._uniones:
            if view.contains(x, y):
                p.drawEllipse(self._px(x, y), 3, 3)

        # elementos visibles (índice espacial)
        visibles = self._index.query(view)
        self.painted = len(visibles)
        self.simplificado = u < LOD_PX
        if self.simplificado:
            # DL-13 (R4): todas las cajas de una vez (trayecto en celdas, en caché) y,
            # encima, solo las que llevan color (selección, error o aviso)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            p.save()
            p.setTransform(QTransform(u, 0, 0, u, self.vp.pan_x, self.vp.pan_y))
            pluma = QPen(ink, 1)
            pluma.setCosmetic(True)
            p.setPen(pluma)
            p.setBrush(pal.window())
            p.drawPath(self._cache_lod["cajas"])
            p.restore()
            p.setBrush(pal.window())
            for eid in set(self.selection.ids) | {e for e, g in sev.items()
                                                   if g in ("error", "aviso")}:
                if eid not in els:
                    continue
                b = G.caja(els[eid])
                col = color_sev.get(sev.get(eid))
                p.setPen(QPen(accent if eid in self.selection.ids else col, 1))
                p.drawRect(QRectF(self._px(b.x0, b.y0), self._px(b.x1, b.y1)))
            visibles = []
        if self.resaltados:
            halo = QColor(tk.warning_ink)
            fondo = QColor(tk.warning_ink)      # translúcido: token de texto ya clasificado
            fondo.setAlpha(48)
            for eid in visibles:
                if eid in self.resaltados:
                    b = G.caja(els[eid])
                    p.setPen(QPen(halo, 3))
                    p.setBrush(fondo)
                    p.drawRoundedRect(QRectF(self._px(b.x0 - 0.3, b.y0 - 0.3),
                                             self._px(b.x1 + 0.3, b.y1 + 0.3)), 4, 4)
        for eid in visibles:
            el = els[eid]
            selected = eid in self.selection.ids or eid == (self._src or "").split(".")[0]
            col = color_sev.get(sev.get(eid)) if sev.get(eid) in ("error", "aviso") else None
            p.setPen(QPen(accent if selected else (col or ink), 2.4 if selected or col else 1.4))
            p.setBrush(pal.window())
            self._paint_element(p, eid, el, ink)
            if sev.get(eid) == "info":
                p.setBrush(color_sev["info"])
                p.setPen(Qt.PenStyle.NoPen)
                b = G.caja(el)
                p.drawEllipse(self._px(b.x1, b.y0), 3, 3)

        # cable en curso, marco de selección, cursor de teclado
        d = self._drag
        if d and d["kind"] == "marquee":
            p.setPen(QPen(accent, 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(d["a"], d["b"]).normalized())
        if self.hasFocus() and not self.selection and self.tool != "select":
            p.setPen(QPen(accent, 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(self._px(*self._cursor), self._px(self._cursor[0] + 1, self._cursor[1] + 1)))
        if self.show_minimap and (mm := self._minimap()):
            self._paint_minimap(p, mm, ink, accent, pal)
        p.end()

    def _estilo_cable(self, s: str, d: str, ink, accent, muted, tk):
        """``(color, grosor, trazo, raro, valor)`` de un cable: el mismo en el dibujo
        detallado y en el simplificado.

        DL-13 (§16.1): los valores no se distinguen solo por el color. 1 es un trazo
        continuo **grueso**, 0 continuo fino, X (y U, «?») **raya y punto**, Z
        **discontinuo**; en el dibujo detallado cada cable lleva además su valor escrito
        (``etiqueta_valor``)."""
        hot = s == self._hover_net
        val = self.live_value(s)
        uno = self._width_of(s) == 1
        width = 1.6 if uno else 3.2
        raro = isinstance(val, str)                  # X, Z, U o «?» (tres estados)
        col = accent if hot or (not raro and val and uno) else ink
        if val is not None and not raro and not val and uno:
            col = muted
        if val is not None and not raro and val and uno:
            width += GROSOR_UNO                      # 1: más grueso que 0
        estilo = Qt.PenStyle.SolidLine
        if raro and val == "Z":
            col, estilo = muted, Qt.PenStyle.DashLine  # flotante: discontinuo
        elif raro:
            col, estilo = QColor(tk.error_ink), Qt.PenStyle.DashDotLine   # desconocido
        if s.split(".")[0] in self.resaltados and d in self.resaltados:
            col, width = QColor(tk.warning_ink), width + 1.4   # camino causal (DL-7)
        return col, width + (1.0 if hot else 0.0), estilo, raro, val

    def etiqueta_valor(self, s: str, val) -> str | None:
        """El valor escrito junto al cable en el dibujo detallado: ``0``, ``1``, ``X``,
        ``Z``… o ``Ah`` en un bus (DL-13: no solo por color)."""
        if val is None:
            return None
        if isinstance(val, str):
            return val
        if self._width_of(s) > 1:
            return f"{val:X}h"
        return str(int(val))

    def _pintar_simplificado(self, p: QPainter, ink, accent, muted, tk) -> None:
        """DL-13 (R4): cables con miles de elementos a la vista. Los trayectos se guardan
        en celdas (no en píxeles), agrupados por estilo, y se dibujan con una
        transformación y plumas cosméticas: al desplazar no se recalcula nada. La caché
        se rehace si cambia la geometría (``_rev_geom``) o el estilo de algún cable
        (valores en vivo, resaltado, cable bajo el ratón)."""
        estilos = []
        for (s, d, _pin) in self._rutas:
            col, width, estilo, raro, val = self._estilo_cable(s, d, ink, accent, muted, tk)
            estilos.append((col.rgba(), width, estilo, val if raro or
                            (val is not None and self._width_of(s) > 1) else None))
        clave_geom = (getattr(self, "_rev_geom", 0), id(self.design))
        c = getattr(self, "_cache_lod", None)
        if c is None or c["geom"] != clave_geom:
            cajas = QPainterPath()
            for e in self.design.elements.values():
                b = G.caja(e)
                cajas.addRect(QRectF(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0))
            c = self._cache_lod = {"geom": clave_geom, "cajas": cajas, "estilos": None}
        if c["estilos"] != estilos:
            grupos: dict = {}
            for pts, (rgba, width, estilo, _t) in zip(self._rutas.values(), estilos, strict=True):
                path = grupos.setdefault((rgba, width, estilo), QPainterPath())
                path.moveTo(*pts[0])
                for q in pts[1:]:
                    path.lineTo(*q)
            c["estilos"], c["grupos"] = estilos, grupos
        u = self.vp.unit()
        p.save()
        p.setTransform(QTransform(u, 0, 0, u, self.vp.pan_x, self.vp.pan_y))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for (rgba, width, estilo), path in c["grupos"].items():
            pluma = QPen(QColor.fromRgba(rgba), width, estilo)
            pluma.setCosmetic(True)
            p.setPen(pluma)
            p.drawPath(path)
        p.restore()
        for pts, (rgba, _w, _e, texto) in zip(self._rutas.values(), estilos, strict=True):
            if texto is not None:                    # X/Z o valor de bus: como en detalle
                p.setPen(QPen(QColor.fromRgba(rgba), 1))
                p.drawText(self._px(pts[0][0] + 0.3, pts[0][1] - 0.2),
                           texto if isinstance(texto, str) else f"{texto:X}h")

    def _width_of(self, ref: str) -> int:
        bits = self._bits.get(ref)
        if bits:
            return len(bits)
        base, _, k = ref.partition(".")
        e = self.design.elements.get(base, {})
        if k and e.get("type") in BLOQUES:
            outs = G.pines_bloque(e)[1]
            return outs[int(k)][1] if int(k) < len(outs) else 1
        if k or e.get("type") not in (INPUT, JOIN):
            return 1
        return e.get("width", 1) if e.get("type") == INPUT else e.get("width", 2)

    def _paint_element(self, p: QPainter, eid: str, el: dict, ink: QColor) -> None:
        u = self.vp.unit()
        t = el["type"]
        w, h = G.tamano_local(el)
        b = G.caja(el)
        rect = QRectF(self._px(b.x0, b.y0), self._px(b.x1, b.y1))
        p.save()
        o = self._px(el["x"], el["y"])
        p.translate(o)
        rot = el.get("rot", 0)
        if rot == 90:
            p.translate(h * u, 0)
        elif rot == 180:
            p.translate(w * u, h * u)
        elif rot == 270:
            p.translate(0, w * u)
        p.rotate(rot)
        if el.get("flip"):
            p.translate(w * u, 0)
            p.scale(-1, 1)
        local = QRectF(0, 0, w * u, h * u)
        if t in TRISTATE:
            self._paint_tres_estados(p, t, local, u)
        elif t == PULLUP:
            self._paint_pullup(p, local, u)
        elif t in FLIPFLOPS:
            self._paint_biestable(p, el, local, u)
        elif t in GATES:
            self._paint_gate(p, t, el["n"], local, u)
        elif t == INPUT:
            p.drawRoundedRect(local, 4, 4)
            p.drawLine(QPointF(local.right(), local.center().y()),
                       QPointF(local.right() + 0.3 * u, local.center().y()))
        elif t == OUTPUT and self._es_visor(el):
            self._paint_visor(p, eid, el, local, u, ink)
        elif t == OUTPUT:
            path = QPainterPath(QPointF(0, local.center().y()))
            path.lineTo(0.6 * u, 0)
            path.lineTo(local.right(), 0)
            path.lineTo(local.right(), local.bottom())
            path.lineTo(0.6 * u, local.bottom())
            path.closeSubpath()
            p.drawPath(path)
        elif t in (CONST0, CONST1):
            p.drawRect(local.adjusted(0.3 * u, 0.3 * u, -0.3 * u, -0.3 * u))
        elif t == LABEL:
            path = QPainterPath(QPointF(0, local.center().y()))
            path.lineTo(0.8 * u, 0.3 * u)
            path.lineTo(local.right(), 0.3 * u)
            path.lineTo(local.right(), local.bottom() - 0.3 * u)
            path.lineTo(0.8 * u, local.bottom() - 0.3 * u)
            path.closeSubpath()
            p.drawPath(path)
        elif t in (SPLIT, JOIN):
            p.drawRect(QRectF(0.35 * u, 0.2 * u, 0.3 * u, local.height() - 0.4 * u))
        elif t == NOTE:
            p.setPen(QPen(ink, 1, Qt.PenStyle.DotLine))
            p.drawRect(local)
        elif t in BLOQUES:
            self._paint_bloque(p, el, local, u)
        for k, (lx, ly) in enumerate(G.pines_locales(el)):
            q = QPointF(lx * u, ly * u)
            p.drawLine(QPointF(q.x() - 0.3 * u, q.y()), QPointF(q.x() + self._entrante(t, ly, h) * u, q.y()))
            if (t in GATES or t in FLIPFLOPS or t in BLOQUES) \
                    and self.design.source_of(eid, k) is None:
                p.save()
                p.setPen(QPen(QColor(current_tokens().error_ink), 1.6))
                p.drawEllipse(QPointF(q.x() - 0.4 * u, q.y()), 3, 3)
                p.restore()
        p.restore()
        # texto sin girar, centrado en la caja
        if u >= 8:
            label = self._label(eid, el)
            p.save()
            p.setPen(QPen(ink, 1))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
            p.restore()

    @staticmethod
    def _es_visor(el: dict) -> bool:
        v = el.get("vista", "sonda")
        return v != "sonda" and not V.comprobar(v, V.anchura(el), el.get("filas"), el.get("base"))

    def visor(self, eid: str) -> dict:
        """Lo que muestra ahora la salida ``eid`` (``visores.mostrar``; desconocido si no
        está en vivo o la red no tiene valor 0/1)."""
        el = self.design.elements[eid]
        src = self.design.source_of(eid, 0)
        val = self.live_value(src) if (src and self.live) else None
        return V.mostrar(el, val)

    @property
    def LUZ(self) -> QColor:
        """Color de un visor encendido: token ``error_ink`` del tema (rojo en todos)."""
        return QColor(current_tokens().error_ink)

    def _paint_visor(self, p: QPainter, eid: str, el: dict, r: QRectF, u: float,
                     ink: QColor) -> None:
        """LED, barra, 7 segmentos, hexadecimal o matriz (§9.5): encendido en rojo, apagado
        en gris; un valor desconocido se dibuja en discontinuo con «?»."""
        m = self.visor(eid)
        off = QColor(ink)
        off.setAlpha(40)
        desconocido = m.get("desconocido", False)
        p.save()
        p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine if desconocido else Qt.PenStyle.SolidLine))
        p.drawRoundedRect(r, 3, 3)

        def luz(on: bool):
            p.setBrush(self.LUZ if on and not desconocido else off)

        v = m["vista"]
        if v == "led":
            luz(m.get("luces", (False,))[0])
            p.drawEllipse(r.center(), 0.6 * u, 0.6 * u)
        elif v == "barra":
            luces = m.get("luces") or (False,) * V.anchura(el)
            for k, on in enumerate(luces):                 # bit 0 abajo
                y = r.bottom() - (k + 1) * u
                luz(on)
                p.drawRect(QRectF(0.5 * u, y + 0.15 * u, r.width() - 1.0 * u, 0.7 * u))
        elif v in ("7seg", "hex"):
            segs = m.get("segmentos", frozenset())
            x0, x1 = 0.9 * u, r.width() - 0.9 * u
            ya, yg, yd = 0.8 * u, r.height() / 2, r.height() - 0.8 * u
            lineas = {"a": ((x0, ya), (x1, ya)), "b": ((x1, ya), (x1, yg)),
                      "c": ((x1, yg), (x1, yd)), "d": ((x0, yd), (x1, yd)),
                      "e": ((x0, yg), (x0, yd)), "f": ((x0, ya), (x0, yg)),
                      "g": ((x0, yg), (x1, yg))}
            for s_, (a, b) in lineas.items():
                col = self.LUZ if s_ in segs and not desconocido else off
                p.setPen(QPen(col, max(2.0, 0.3 * u), Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(*a), QPointF(*b))
            if V.anchura(el) == 8:
                luz("dp" in segs)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(x1 + 0.45 * u, yd), 0.18 * u, 0.18 * u)
        elif v == "matriz":
            f = el["filas"]
            c = V.anchura(el) // f
            filas = m.get("matriz") or ((False,) * c,) * f
            for i, fila in enumerate(filas):
                for j, on in enumerate(fila):
                    luz(on)
                    p.drawEllipse(QPointF((j + 1) * u, (i + 1) * u), 0.35 * u, 0.35 * u)
        p.restore()
        if u >= 8:
            f_ = p.font()
            f_.setPointSizeF(max(5.0, min(8.0, u * 0.3)))
            p.setFont(f_)
            p.setPen(QPen(ink, 1))
            txt = "?" if desconocido else ""
            p.drawText(QRectF(0, -0.9 * u, r.width() + 2 * u, 0.9 * u),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
                       f"{eid} {txt}".strip())

    def _paint_bloque(self, p: QPainter, el: dict, r: QRectF, u: float) -> None:
        """Caja con el nombre (y la anchura) de cada pin: entradas a la izquierda y salidas
        ``.j`` a la derecha, con una línea corta hacia fuera en cada salida."""
        p.drawRect(r)
        if el["type"] == SUB:                                # doble borde: es tuyo y se abre
            p.drawRect(r.adjusted(0.15 * u, 0.15 * u, -0.15 * u, -0.15 * u))
        ent, sal = G.pines_bloque(el)
        if u < 10:
            return
        f = p.font()
        f.setPointSizeF(max(5.0, min(8.0, u * 0.3)))
        p.setFont(f)
        for k, (n, w) in enumerate(ent):
            txt = f"{n}[{w - 1}:0]" if w > 1 else n
            p.drawText(QRectF(0.25 * u, (k + 0.5) * u, r.width() / 2, u),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, txt)
        for k, (n, w) in enumerate(sal):
            txt = f"{n}[{w - 1}:0]" if w > 1 else n
            y = (k + 1) * u
            p.drawText(QRectF(r.width() / 2, y - 0.5 * u, r.width() / 2 - 0.25 * u, u),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, txt)
            p.drawLine(QPointF(r.right(), y), QPointF(r.right() + 0.3 * u, y))

    def _label(self, eid: str, el: dict) -> str:
        t = el["type"]
        val = self._live_values.get(eid) if self.live else None
        if t in BLOQUES:
            inn = interior_de(el)
            if isinstance(inn, str):
                return TX.t("editor.no_valido", eid=eid)
            nombre = el.get("componente") if t == MSI else (el.get("nombre") or "SUB")
            return f"{nombre}\n{eid}"
        if t in FLIPFLOPS:
            nombre = {"DFF": "D", "TFF": "T", "JKFF": "JK", "SRFF": "SR", "DLATCH": TX.t("editor.latch_d")}[t]
            return f"{nombre}\n{eid}" + (f"\nQ = {val}" if val is not None else "")
        if t in TRISTATE:
            return f"EN{'' if t == 'BUFIF1' else '̅'}\n{eid}"
        if t == PULLUP:
            return f"VCC\n{eid}"
        if t in GATES:
            sym = SYMBOL[t] if self.style_id == "iec" else ""
            od = " OD" if el.get("od") else ""                  # drenador abierto
            return f"{sym}{od}\n{eid}" if sym or od else eid
        if t == INPUT:
            w = el.get("width", 1)
            if self.live:
                v = self.live_inputs.get(eid, 0)
                return f"{eid}\n= {v:X}h" if w > 1 else f"{eid}\n= {v}"
            mode = {"const": TX.t("editor.cte") + ("1" if el["initial"] == "HIGH" else "0"),
                    "toggle": "∿", "pattern": el["states"][:6]}[el["mode"]]
            return f"{eid}[{w - 1}:0]\n{mode}" if w > 1 else f"{eid}\n{mode}"
        if t == OUTPUT:
            if self._es_visor(el):
                return ""                                # el visor lleva su nombre dentro
            w = el.get("width", 1)
            src = self.design.source_of(eid, 0)
            v = self.live_value(src) if src else None
            name = f"{eid}[{w - 1}:0]" if w > 1 else eid
            if isinstance(v, str):
                return f"{name}\n= {v}"
            if v is not None and "base" in el and not V.comprobar("sonda", w, None, el["base"]):
                return f"{name}\n= {V.texto(v, w, el['base'])}"
            if v is not None:
                return f"{name}\n= {v:X}h" if w > 1 else f"{name}\n= {v}"
            return name
        if t in (CONST0, CONST1):
            return t[-1]
        if t == LABEL:
            return el["net"]
        if t == NOTE:
            return el.get("text", "")
        if t == SPLIT:
            return ""
        if t == JOIN:
            return ""
        return eid if val is None else f"{eid}={val}"

    def _entrante(self, t: str, ly: float, h: float) -> float:
        """Cuánto se mete la curva cóncava del fondo de OR/NOR/XOR/XNOR en ANSI a la altura
        ``ly`` (en celdas): el pin se prolonga hasta tocarla. La curva es la cuadrática de
        ``_paint_gate`` con control en (0,3·w, h/2): x(t) = 0,6·w·t·(1 − t), y lineal en t."""
        if self.style_id != "ansi" or t not in ("OR", "NOR", "XOR", "XNOR"):
            return 0.0
        w = 4.0 - (0.4 if t in INVERTED else 0.0)
        f = ly / h
        return 0.6 * w * f * (1 - f)

    def _paint_biestable(self, p: QPainter, el: dict, r: QRectF, u: float) -> None:
        """Caja con el nombre de cada pin, el triángulo de reloj (con círculo de negación si
        es de flanco descendente; en un latch, «EN» o «EN̅») y Q a la derecha."""
        from academic_core.domain.digital.drc import pines_biestable
        p.drawRect(r.adjusted(0, 0.2 * u, -0.3 * u, -0.2 * u))
        f = p.font()
        f.setPointSizeF(max(5.0, 0.42 * u))
        p.save()
        p.setFont(f)
        for k, nombre in enumerate(pines_biestable(el)):
            y = (k + 1.0) * u
            if nombre == "CLK" and el.get("type") == "DLATCH":
                # latch por nivel: habilitación EN (EN̅ si es transparente con EN = 0)
                p.drawText(QRectF(0.1 * u, y - 0.4 * u, 1.6 * u, 0.8 * u),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           "EN̅" if el.get("flanco") == "desc" else "EN")
            elif nombre == "CLK":
                tri = QPainterPath(QPointF(0, y - 0.3 * u))
                tri.lineTo(0.35 * u, y)
                tri.lineTo(0, y + 0.3 * u)
                p.drawPath(tri)
                if el.get("flanco") == "desc":
                    p.drawEllipse(QPointF(-0.15 * u, y), 0.15 * u, 0.15 * u)
            else:
                p.drawText(QRectF(0.1 * u, y - 0.4 * u, 1.6 * u, 0.8 * u),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, nombre)
        p.drawText(QRectF(r.right() - 1.3 * u, r.center().y() - 0.4 * u, 0.9 * u, 0.8 * u),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "Q")
        p.restore()

    def _paint_pullup(self, p: QPainter, r: QRectF, u: float) -> None:
        """Resistencia en zigzag del pin (izquierda) a la línea de alimentación (arriba)."""
        cy = r.center().y()
        x0, x1 = r.left() + 0.3 * u, r.right() - 0.5 * u
        path = QPainterPath(QPointF(r.left(), cy))
        path.lineTo(x0, cy)
        n = 6
        for k in range(1, n + 1):
            path.lineTo(x0 + (x1 - x0) * k / n, cy + (0.3 * u if k % 2 else -0.3 * u))
        path.lineTo(x1, cy)
        p.drawPath(path)
        p.drawLine(QPointF(x1, cy), QPointF(x1, r.top() + 0.2 * u))
        p.drawLine(QPointF(x1 - 0.3 * u, r.top() + 0.2 * u), QPointF(x1 + 0.3 * u, r.top() + 0.2 * u))

    def _paint_tres_estados(self, p: QPainter, t: str, r: QRectF, u: float) -> None:
        """Triángulo de buffer con la salida en el centro; el pin 0 (dato) y el pin 1
        (habilitación, rotulado «EN» y con círculo de negación en BUFIF0) entran por la
        izquierda."""
        x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
        cy = r.center().y()
        path = QPainterPath(QPointF(x0, y0 + 0.3 * u))
        path.lineTo(x1 - 0.4 * u, cy)
        path.lineTo(x0, y1 - 0.3 * u)
        path.closeSubpath()
        p.drawPath(path)
        ey = y0 + 2.0 * u
        if t == "BUFIF0":
            p.drawEllipse(QPointF(x0 + 0.2 * u, ey), 0.2 * u, 0.2 * u)
        p.drawLine(QPointF(x1 - 0.4 * u, cy), QPointF(x1 + 0.3 * u, cy))

    def _paint_gate(self, p: QPainter, t: str, n: int, r: QRectF, u: float) -> None:
        inv = t in INVERTED
        if self.style_id == "iec":
            p.drawRect(r)
        else:                                          # ANSI/IEEE: forma distintiva
            x0, y0, x1, y1 = r.left(), r.top(), r.right() - (0.4 * u if inv else 0), r.bottom()
            path = QPainterPath()
            if t in ("AND", "NAND"):
                mx = x0 + (x1 - x0) * 0.45
                path.moveTo(x0, y0)
                path.lineTo(mx, y0)
                path.arcTo(QRectF(mx - (x1 - mx), y0, 2 * (x1 - mx), y1 - y0), 90, -180)
                path.lineTo(x0, y1)
                path.closeSubpath()
            elif t == "NOT":
                path.moveTo(x0, y0 + 0.2 * u)
                path.lineTo(x1, (y0 + y1) / 2)
                path.lineTo(x0, y1 - 0.2 * u)
                path.closeSubpath()
            else:                                      # OR, NOR, XOR, XNOR
                path.moveTo(x0, y0)
                path.quadTo(x0 + (x1 - x0) * 0.6, y0, x1, (y0 + y1) / 2)
                path.quadTo(x0 + (x1 - x0) * 0.6, y1, x0, y1)
                path.quadTo(x0 + (x1 - x0) * 0.3, (y0 + y1) / 2, x0, y0)
                if t in ("XOR", "XNOR"):
                    back = QPainterPath()
                    back.moveTo(x0 - 0.25 * u, y0)
                    back.quadTo(x0 + (x1 - x0) * 0.3 - 0.25 * u, (y0 + y1) / 2, x0 - 0.25 * u, y1)
                    p.drawPath(back)
            p.drawPath(path)
        cy = r.center().y()
        if inv:
            p.drawEllipse(QPointF(r.right() + (0.2 * u if self.style_id == "iec" else -0.2 * u), cy),
                          0.2 * u, 0.2 * u)
        p.drawLine(QPointF(r.right() + (0.4 * u if inv and self.style_id == "iec" else 0), cy),
                   QPointF(r.right() + 0.3 * u + (0.4 * u if inv and self.style_id == "iec" else 0), cy))

    def _paint_minimap(self, p: QPainter, mm: MiniMap, ink, accent, pal) -> None:
        x, y, w, h = mm.rect
        p.setPen(QPen(ink, 1))
        p.setBrush(pal.window())
        p.drawRect(QRectF(x, y, w, h))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        for eid in list(self.design.elements)[:2000]:
            bx, by, bw, bh = mm.device_box(G.caja(self.design.elements[eid]))
            p.drawRect(QRectF(bx, by, max(1.0, bw), max(1.0, bh)))
        p.setPen(QPen(accent, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        vx, vy, vw, vh = mm.view_rect()
        p.drawRect(QRectF(vx, vy, vw, vh))


class VentanaBloque(QDialog):
    """El interior de un bloque (DL-9) en su propio lienzo."""

    def __init__(self, padre: DigitalEditorView, eid: str, diseno: DigitalDesign, parent=None):
        super().__init__(parent)
        self.padre, self.eid = padre, eid
        el = padre.design.elements[eid]
        self.es_sub = el["type"] == SUB
        nombre = el.get("nombre") if self.es_sub else el.get("componente")
        self.setWindowTitle(f"{eid}: {nombre}" + ("" if self.es_sub else TX.t("editor.solo_lectura")))
        self.setModal(False)
        lay = QVBoxLayout(self)
        self.canvas = DigitalEditorView(diseno)
        self.canvas.solo_lectura = not self.es_sub
        lay.addWidget(self.canvas, 1)
        self.estado = QLabel("" if self.es_sub else
                             TX.t("editor.elementos_puertas_estan_colocadas", v=len(diseno.elements)))
        self.estado.setWordWrap(True)
        lay.addWidget(self.estado)
        fila = QHBoxLayout()
        self.btn_vivo = QPushButton(TX.t("editor.vivo"))
        self.btn_vivo.setCheckable(True)
        self.btn_vivo.toggled.connect(self.canvas.set_live)
        fila.addWidget(self.btn_vivo)
        fila.addStretch(1)
        self.btn_aplicar = QPushButton(TX.t("editor.aplicar_subcircuito"))
        self.btn_aplicar.setVisible(self.es_sub)
        self.btn_aplicar.clicked.connect(self.aplicar)
        fila.addWidget(self.btn_aplicar)
        lay.addLayout(fila)
        self.canvas.hint.connect(self.estado.setText)
        self.resize(900, 600)
        self.canvas.fit()

    def aplicar(self) -> bool:
        if not self.es_sub:
            return False
        ok = self.padre.set_sub_design(self.eid, self.canvas.design)
        if not ok:
            self.estado.setText(TX.t("editor.no_aplico_subcircuito_tiene"))
        else:
            self.estado.setText(TX.t("editor.aplicado_subcircuito"))
        return ok


class DigitalEditorPage(QWidget):
    """Paleta y acciones + lienzo + panel lateral (DRC en vivo, árbol del circuito) + ayuda."""

    applied = Signal(str)  # diseño registrado en el servicio; carga = clave de la fuente

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)
        self.canvas = DigitalEditorView()
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.buttons: dict[str, QPushButton] = {}
        for tool, label in TOOLS:
            b = QPushButton(TX.tr(label))
            b.setCheckable(True)
            b.setAccessibleName(TX.t("editor.herramienta", label=TX.tr(label)))
            b.clicked.connect(lambda _=False, t=tool: self.canvas.set_tool(t))
            bar.addWidget(b)
            self.buttons[tool] = b
        bar.addStretch(1)

        acts = QHBoxLayout()
        acts.setSpacing(4)

        def boton(texto, nombre, fn, tip=""):
            b = QPushButton(texto)
            b.setAccessibleName(nombre)
            b.setToolTip(tip or nombre)
            b.clicked.connect(lambda _=False: fn())
            acts.addWidget(b)
            return b
        self.btn_undo = boton("↶", TX.t("editor.deshacer"), self.canvas.undo, TX.t("editor.deshacer_ctrl_z_2"))
        self.btn_redo = boton("↷", TX.t("editor.rehacer"), self.canvas.redo, TX.t("editor.rehacer_ctrl_2"))
        boton(TX.t("editor.copiar"), TX.t("editor.copiar"), self.canvas.copy_selection, "Ctrl+C")
        boton(TX.t("editor.cortar"), TX.t("editor.cortar"), self.canvas.cut_selection, "Ctrl+X")
        boton(TX.t("editor.pegar"), TX.t("editor.pegar"), self.canvas.paste, "Ctrl+V")
        boton("⟳", TX.t("editor.girar"), self.canvas.rotate_selection, TX.t("editor.girar_r"))
        boton("⇋", TX.t("editor.voltear"), self.canvas.flip_selection, TX.t("editor.voltear_m"))
        self.align = QComboBox()
        self.align.setAccessibleName(TX.t("editor.alinear_distribuir_seleccion"))
        for label, data in ((TX.t("editor.alinear"), ""), (TX.t("editor.izquierda"), "left"), (TX.t("editor.derecha"), "right"),
                            (TX.t("editor.arriba"), "top"), (TX.t("editor.abajo"), "bottom"), (TX.t("editor.centro_horizontal"), "hcenter"),
                            (TX.t("editor.centro_vertical"), "vcenter"), (TX.t("editor.distribuir_horizontal"), "dx"),
                            (TX.t("editor.distribuir_vertical"), "dy")):
            self.align.addItem(label, data)
        self.align.activated.connect(self._align)
        acts.addWidget(self.align)
        boton("−", TX.t("editor.alejar"), lambda: self.canvas.zoom(1 / 1.2), TX.t("editor.alejar_2"))
        boton("+", TX.t("editor.acercar"), lambda: self.canvas.zoom(1.2), TX.t("editor.acercar_2"))
        boton(TX.t("editor.encajar"), TX.t("editor.encajar_ventana"), self.canvas.fit, TX.t("editor.encajar_f"))
        self.btn_grid = QPushButton(TX.t("editor.rejilla"))
        self.btn_grid.setCheckable(True)
        self.btn_grid.setChecked(True)
        self.btn_grid.toggled.connect(self._grid)
        acts.addWidget(self.btn_grid)
        self.style = QComboBox()
        self.style.setAccessibleName(TX.t("editor.estilo_simbolos"))
        self.style.addItem(TX.t("editor.iec"), "iec")
        self.style.addItem(TX.t("editor.ansi_ieee"), "ansi")
        self.style.currentIndexChanged.connect(lambda _i: self.canvas.set_style(self.style.currentData()))
        acts.addWidget(self.style)
        self.btn_live = QPushButton(TX.t("editor.vivo"))
        self.btn_live.setCheckable(True)
        self.btn_live.setAccessibleName(TX.t("editor.modo_vivo_clic_entrada"))
        self.btn_live.setToolTip(TX.t("editor.ayuda_vivo", leyenda=self.canvas.LEYENDA_VALORES))
        self.btn_live.toggled.connect(self.canvas.set_live)
        acts.addWidget(self.btn_live)
        self.btn_reiniciar = QPushButton(TX.t("editor.reiniciar"))
        self.btn_reiniciar.setAccessibleName(TX.t("editor.reiniciar_modo_vivo"))
        self.btn_reiniciar.setToolTip(TX.t("editor.vuelve_arrancar_modo_vivo"))
        self.btn_reiniciar.clicked.connect(self.canvas.reiniciar_vivo)
        acts.addWidget(self.btn_reiniciar)
        self.galeria = QComboBox()
        self.galeria.setAccessibleName(TX.t("editor.galeria_ejemplos"))
        self.galeria.addItem(TX.t("editor.galeria"), "")
        for ej in EJEMPLOS:
            self.galeria.addItem(TX.tr(ej.titulo), ej.id)
        self.galeria.activated.connect(self._galeria)
        acts.addWidget(self.galeria)
        self.buscar_tool = QLineEdit()
        self.buscar_tool.setPlaceholderText(TX.t("editor.escribe_puerta_nand_salida"))
        self.buscar_tool.setAccessibleName(TX.t("editor.elegir_herramienta_escribiendo"))
        self.buscar_tool.setMinimumWidth(200)
        comp = QCompleter(sorted(ALIAS))
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.buscar_tool.setCompleter(comp)
        self.buscar_tool.returnPressed.connect(self._tool_por_texto)
        acts.addWidget(self.buscar_tool, 1)
        self.bloque = QComboBox()
        self.bloque.setAccessibleName(TX.t("editor.colocar_componente_biblioteca"))
        self.bloque.addItem(TX.t("editor.componente"), "")
        for tipo in M.CATALOGO:
            self.bloque.addItem(tipo, tipo)
            self.bloque.setItemData(self.bloque.count() - 1, TX.mensaje(M.ayuda(tipo)),
                                    Qt.ItemDataRole.ToolTipRole)
        self.bloque.setToolTip(TX.t("editor.coloca_componente_msi_dl"))
        self.bloque.activated.connect(self._bloque)
        acts.addWidget(self.bloque)
        boton(TX.t("editor.subcircuito"), TX.t("editor.insertar_diseno_guardado_como"),
              self._insertar_sub, TX.t("editor.inserta_diseno_json_como"))
        self.btn_abrir_bloque = boton(TX.t("editor.abrir_bloque"), TX.t("editor.abrir_interior_bloque_elegido"),
                                      self._abrir_seleccion, TX.t("editor.abre_componente_subcircuito_elegido"))
        self.ventanas: list = []
        self.btn_use = QPushButton(TX.t("editor.usar_analizador"))
        self.btn_use.setProperty("class", "primary")
        self.btn_use.setToolTip(TX.t("editor.valida_circuito_anade_lista"))
        self.btn_save = QPushButton(TX.t("editor.guardar"))
        self.btn_load = QPushButton(TX.t("editor.abrir"))
        for b in (self.btn_save, self.btn_load, self.btn_use):
            acts.addWidget(b)

        # panel lateral
        self.side = QTabWidget()
        self.drc_list = QListWidget()
        self.drc_list.setAccessibleName(TX.t("editor.comprobacion_reglas_vivo"))
        self.btn_fix = QPushButton(TX.t("editor.arreglar"))
        self.btn_fix.setAccessibleName(TX.t("editor.aplicar_arreglo_sugerido"))
        w = QWidget()
        lw = QVBoxLayout(w)
        lw.setContentsMargins(0, 0, 0, 0)
        lw.addWidget(self.drc_list, 1)
        lw.addWidget(self.btn_fix)
        self.side.addTab(w, TX.t("editor.reglas"))
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText(TX.t("editor.buscar_nombre"))
        self.filtro.setAccessibleName(TX.t("editor.buscar_elemento_nombre"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName(TX.t("editor.elementos_circuito"))
        w = QWidget()
        lw = QVBoxLayout(w)
        lw.setContentsMargins(0, 0, 0, 0)
        lw.addWidget(self.filtro)
        lw.addWidget(self.tree, 1)
        self.side.addTab(w, TX.t("editor.circuito"))
        # DL-13 (§16.1): el circuito como texto para lectores de pantalla
        self.descripcion = QPlainTextEdit()
        self.descripcion.setReadOnly(True)
        self.descripcion.setAccessibleName(TX.t("editor.descripcion.nombre"))
        self.descripcion.setToolTip(TX.t("editor.descripcion.ayuda"))
        self.side.addTab(self.descripcion, TX.t("editor.descripcion.pestana"))
        split = QSplitter()
        split.addWidget(self.canvas)
        split.addWidget(self.side)
        split.setStretchFactor(0, 4)
        split.setStretchFactor(1, 1)

        self.hint = QLabel("")
        self.hint.setObjectName("CardStatus")
        self.hint.setWordWrap(True)
        root.addLayout(bar)
        root.addLayout(acts)
        root.addWidget(split, 1)
        root.addWidget(self.hint)
        self.canvas.hint.connect(self.hint.setText)
        self.canvas.tool_changed.connect(self._sync)
        self.canvas.changed.connect(self._on_changed)
        self.canvas.drc_actualizado.connect(self._refresh_drc)
        self.side.currentChanged.connect(lambda _i: self._refresh_tree_si_visible())
        self.side.currentChanged.connect(lambda _i: self._refresh_descripcion_si_visible())
        self.canvas.vivo_actualizado.connect(self._descripcion_sucia)
        self.canvas.selection_changed.connect(self._sync_buttons)
        self.canvas.abrir_pedido.connect(self.abrir_bloque)
        self.btn_use.clicked.connect(self.apply)
        self.btn_save.clicked.connect(self._save)
        self.btn_load.clicked.connect(self._load)
        self.btn_fix.clicked.connect(self.fix_selected)
        self.drc_list.itemActivated.connect(self._goto_finding)
        self.drc_list.currentRowChanged.connect(lambda _r: self._sync_buttons())
        self.tree.itemClicked.connect(self._goto_item)
        self.filtro.textChanged.connect(lambda _t: self._refresh_tree())
        QShortcut(QKeySequence("F2"), self, activated=self.canvas.rename_selected)
        QShortcut(QKeySequence("/"), self, activated=self.buscar_tool.setFocus)
        QShortcut(QKeySequence("Ctrl+Shift+D"), self, activated=self.mostrar_descripcion)
        self.canvas.set_tool("select")
        self._refresh_side()

    # -- acciones ----------------------------------------------------------------------
    def _sync(self, tool: str) -> None:
        for t, b in self.buttons.items():
            b.setChecked(t == tool)

    def _sync_buttons(self) -> None:
        self.btn_undo.setEnabled(self.canvas.history.can_undo)
        self.btn_redo.setEnabled(self.canvas.history.can_redo)
        self.btn_undo.setToolTip(TX.t("editor.deshacer_ctrl_z", undo_label=self.canvas.history.undo_label))
        self.btn_redo.setToolTip(TX.t("editor.rehacer_ctrl", redo_label=self.canvas.history.redo_label))
        f = self._selected_finding()
        self.btn_fix.setEnabled(bool(f) and self.canvas.design.arreglable(f))

    def _grid(self, on: bool) -> None:
        self.canvas.show_grid = on
        self.canvas.update()

    def _align(self, _i: int) -> None:
        how = self.align.currentData()
        self.align.setCurrentIndex(0)
        if how in ("dx", "dy"):
            self.canvas.distribute_selection(how[1])
        elif how:
            self.canvas.align_selection(how)

    def _galeria(self, _i: int) -> None:
        eid = self.galeria.currentData()
        self.galeria.setCurrentIndex(0)
        if eid:
            self.load_example(eid)

    def load_example(self, eid: str) -> None:
        self.canvas.set_design(ejemplo(eid))
        self.canvas.fit()
        self.hint.setText(TX.t("editor.ejemplo_cargado_modificalo_compruebalo"))

    def _tool_por_texto(self) -> None:
        self.select_tool_by_text(self.buscar_tool.text())

    def select_tool_by_text(self, text: str) -> bool:
        t = ALIAS.get(text.strip().lower())
        if t is None:
            cands = [k for k in ALIAS if k.startswith(text.strip().lower())] if text.strip() else []
            t = ALIAS[cands[0]] if len(cands) == 1 else None
        if t is None:
            self.hint.setText(TX.t("editor.no_conozco_prueba_nand", text=text))
            return False
        self.canvas.set_tool(t)
        self.buscar_tool.clear()
        self.canvas.setFocus()
        return True

    def _refresh_side(self) -> None:
        self._refresh_drc()
        self._tree_sucio = True
        self._refresh_tree_si_visible()
        self._descripcion_sucia()

    # -- DL-13 (§16.1): descripción textual -------------------------------------------
    _desc_sucia = True

    def _descripcion_sucia(self) -> None:
        d = self.canvas.design
        self.canvas.setAccessibleDescription(DESC.resumen(d.elements, d.wires, TX.textos_descripcion()))
        self._desc_sucia = True
        self._refresh_descripcion_si_visible()

    def _refresh_descripcion_si_visible(self) -> None:
        """Como el árbol: solo se rehace si se está viendo (con miles de elementos cuesta)."""
        if self._desc_sucia and self.side.currentWidget() is self.descripcion:
            self.refresh_descripcion()

    def texto_descripcion(self) -> str:
        c = self.canvas
        d = c.design
        valor = c.live_value if c.live else None
        textos = TX.textos_descripcion()
        lineas = [DESC.resumen(d.elements, d.wires, textos)]
        if c.live:
            lineas.append(TX.t("editor.descripcion.en_vivo"))
        return "\n".join([*lineas, "", *DESC.describir(d.elements, d.wires, valor, textos)])

    def refresh_descripcion(self) -> None:
        self._desc_sucia = False
        barra = self.descripcion.verticalScrollBar().value()
        self.descripcion.setPlainText(self.texto_descripcion())
        self.descripcion.verticalScrollBar().setValue(barra)

    def mostrar_descripcion(self) -> None:
        """Ctrl+Mayús+D: abre la descripción y pone el foco en ella (lector de pantalla)."""
        self.side.setCurrentWidget(self.descripcion)
        self._refresh_descripcion_si_visible()
        self.descripcion.setFocus()

    def _on_changed(self) -> None:
        self._tree_sucio = True
        self._refresh_tree_si_visible()
        self._descripcion_sucia()
        if self.canvas.drc_pendiente:
            self.drc_list.clear()
            self.drc_list.addItem(TX.t("editor.comprobando_reglas"))
        self._sync_buttons()

    def _refresh_drc(self) -> None:
        self.drc_list.clear()
        hallazgos = self.canvas.ultimos_hallazgos
        for f in hallazgos[:500]:
            item = QListWidgetItem(f"{ {'error': '✘', 'aviso': '!', 'info': '·'}[f.gravedad]} "
                                   f"{f.regla} {f.elemento}: {TX.mensaje(f.mensaje)} — {TX.mensaje(f.arreglo)}")
            item.setData(Qt.ItemDataRole.UserRole, f)
            self.drc_list.addItem(item)
        if len(hallazgos) > 500:
            self.drc_list.addItem(TX.t("editor.hallazgos_mas", v=len(hallazgos) - 500))
        if not hallazgos:
            self.drc_list.addItem(TX.t("editor.sin_hallazgos"))
        self._sync_buttons()

    _tree_sucio = True

    def _refresh_tree_si_visible(self) -> None:
        """El árbol solo se rehace si se está viendo (con miles de elementos cuesta)."""
        if self._tree_sucio and self.side.currentIndex() == 1:
            self._refresh_tree()

    def _refresh_tree(self) -> None:
        self._tree_sucio = False
        self.tree.clear()
        filtro = self.filtro.text().strip().lower()
        grupos: dict[str, QTreeWidgetItem] = {}
        for eid, e in self.canvas.design.elements.items():
            extra = e.get("net") or e.get("text") or ""
            if filtro and filtro not in eid.lower() and filtro not in str(extra).lower():
                continue
            g = NOMBRE.get(e["type"], GRUPO_PUERTAS)
            if g not in grupos:
                grupos[g] = QTreeWidgetItem([TX.tr(g)])
                self.tree.addTopLevelItem(grupos[g])
            it = QTreeWidgetItem([f"{eid} ({e['type']}{' ' + str(extra)[:20] if extra else ''})"])
            it.setData(0, Qt.ItemDataRole.UserRole, eid)
            grupos[g].addChild(it)
        self.tree.expandAll()

    def _goto_item(self, item, _col=0) -> None:
        eid = item.data(0, Qt.ItemDataRole.UserRole)
        if eid:
            self.canvas.select([eid])
            self.canvas.center_on(eid)

    def _selected_finding(self):
        it = self.drc_list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _goto_finding(self, item) -> None:
        f = item.data(Qt.ItemDataRole.UserRole)
        if f and f.elemento in self.canvas.design.elements:
            self.canvas.select([f.elemento])
            self.canvas.center_on(f.elemento)

    def fix_selected(self) -> str | None:
        f = self._selected_finding()
        return self.canvas.fix(f) if f else None

    def apply(self) -> str | None:
        try:
            key = self.service.register_design(self.canvas.design)
        except ValidationError as exc:
            self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            return None
        self.hint.setText(TX.t("editor.circuito_listo_eligelo_circuito"))
        self.applied.emit(key)
        return key

    # -- DL-9: bloques ------------------------------------------------------------------
    def _bloque(self, _i: int) -> None:
        tipo = self.bloque.currentData()
        self.bloque.setCurrentIndex(0)
        if tipo:
            self.insertar_bloque(tipo)

    def insertar_bloque(self, tipo: str, params: dict | None = None) -> str | None:
        """Coloca un componente junto al cursor de rejilla (parámetros de ejemplo si no se
        dan)."""
        gx, gy = self.canvas._cursor
        p = M.PLANTILLAS.get(tipo, {}) if params is None else params
        return self.canvas.place_msi(tipo, json.loads(json.dumps(p)), int(gx), int(gy))

    def insertar_sub_de_archivo(self, path: str) -> str | None:
        try:
            with open(path, "rb") as fh:
                d = DigitalDesign.from_json(fh.read(4_000_000))
        except (ValidationError, OSError) as exc:
            self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            return None
        gx, gy = self.canvas._cursor
        return self.canvas.place_sub(d, d.name or "sub", int(gx), int(gy))

    def _insertar_sub(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, TX.t("editor.insertar_subcircuito"), "", TX.t("editor.json_json"))
        if path:
            self.insertar_sub_de_archivo(path)

    def _abrir_seleccion(self) -> None:
        sel = list(self.canvas.selection)
        if len(sel) == 1:
            self.abrir_bloque(sel[0])
        else:
            self.hint.setText(TX.t("editor.elige_componente_subcircuito_abrirlo"))

    def abrir_bloque(self, eid: str):
        """Ventana con el interior del bloque: el de un componente, de solo lectura; el de
        un subcircuito, editable, y «Aplicar» lo escribe de vuelta (un paso de deshacer)."""
        try:
            d = self.canvas.design.abrir(eid)
        except ValidationError as exc:
            self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            return None
        v = VentanaBloque(self.canvas, eid, d, self)
        self.ventanas = [x for x in self.ventanas if x.isVisible()] + [v]
        v.show()
        return v

    def _save(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, TX.t("editor.guardar_diseno"), f"{self.canvas.design.name}.json", TX.t("editor.json_json"))
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.canvas.design.to_json())

    def _load(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, TX.t("editor.abrir_diseno"), "", TX.t("editor.json_json"))
        if path:
            try:
                with open(path, "rb") as fh:
                    self.canvas.set_design(DigitalDesign.from_json(fh.read(4_000_000)))
            except (ValidationError, OSError) as exc:
                self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
