# SPDX-License-Identifier: MIT
"""El lienzo de un circuito digital sin ventana: estado, edición, ratón y teclado.

Lo comparten el editor de widgets (``digital_editor.py``) y el logigrama en QML
(``qml_digital_canvas.py``). Quien lo use pone ``width()``, ``height()``, ``palette()``,
``update()``, ``setFocus()``, ``hasFocus()`` y las señales ``changed``, ``hint``,
``tool_changed``, ``selection_changed``, ``drc_actualizado`` y ``vivo_actualizado``.
"""

from __future__ import annotations

import json
from itertools import pairwise

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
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
from academic_core.domain.digital import json_seguro
from academic_core.errors import ValidationError
from academic_core.ui import digital_geometria as G
from academic_core.ui import textos_digital as TX
from academic_core.ui.canvas import (
    Selection,
    SnapshotStack,
    Viewport,
    get_style,
)
from academic_core.ui.canvas.geometry import Bounds
from academic_core.ui.regional import entrada

from academic_core.ui.digital_pintura import (  # noqa: F401
    GROSOR_UNO,
    INVERTED,
    LOD_PX,
    SYMBOL,
    PinturaDigital,
)

CELL = 20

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

KEYS = {Qt.Key.Key_V: "select", Qt.Key.Key_W: "wire", Qt.Key.Key_I: INPUT, Qt.Key.Key_Q: OUTPUT,
        Qt.Key.Key_A: "AND", Qt.Key.Key_O: "OR", Qt.Key.Key_N: "NOT", Qt.Key.Key_X: "XOR",
        Qt.Key.Key_L: LABEL, Qt.Key.Key_T: NOTE}


def _drc_fallido(exc) -> tuple:
    """Si el DRC no puede terminar, un hallazgo de error que lo dice (no una lista vacía)."""
    from academic_core.domain.digital.drc import Hallazgo
    msg = TX.error(exc, getattr(exc, "message", str(exc)).split(": ", 1)[-1])
    return (Hallazgo("error", "DRC-00", "*", TX.t("editor.no_pudo_comprobar_diseno", msg=msg),
                     TX.t("editor.revisa_circuito_mientras_tanto")),)


class LienzoDigital(PinturaDigital):
    def _empezar(self, design: DigitalDesign | None = None) -> None:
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
            return e.ignore()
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
            e.ignore()

    def keyReleaseEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Space:
            self._space = False
        e.ignore()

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

    def set_vista(self, eid: str, vista: str, filas: int | None = None,
                  base: str | None = None) -> bool:
        """Cambia cómo se ve una salida (§9.5); un paso de deshacer."""
        return bool(self._do(TX.t("editor.cambiar_vista"), self.design.set_vista, eid, vista, filas, base))

    # -- pintura -----------------------------------------------------------------------
    def _in_rect(self, p: QPointF, r) -> bool:
        return r[0] <= p.x() <= r[0] + r[2] and r[1] <= p.y() <= r[1] + r[3]
