# SPDX-License-Identifier: MIT
"""El lienzo digital en QML: ``Board`` es el mismo editor que el de widgets, sin ventana, y ``DigitalCanvas`` lo pinta y le pasa el ratón y las teclas.

Cambia respecto al de widgets: se cablea arrastrando de una salida a un pin (o al revés), el nombre de cada puerta va debajo y la rueda solo acerca con Ctrl."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPalette, QPen
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

from academic_core.application.digital_design import FLIPFLOPS, GATES, INPUT, OUTPUT
from academic_core.errors import ValidationError

from . import digital_geometria as G
from . import qml_base
from .digital_lienzo import LienzoDigital
from .digital_pintura import SYMBOL
from .theme import build_palette


class Board(LienzoDigital, QObject):
    changed = Signal()
    hint = Signal(str)
    tool_changed = Signal(str)
    selection_changed = Signal()
    drc_actualizado = Signal()
    abrir_pedido = Signal(str)
    vivo_actualizado = Signal()
    dirty = Signal()
    toggled = Signal(dict, dict, dict)                      # las entradas de antes, las de ahora y el valor que tenía cada red
    edit = Signal(str)                                      # doble clic en un elemento

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._size, self._focused = (800.0, 460.0), False
        self._at: QPointF | None = None                     # hasta dónde llega el cable que se está tendiendo
        self._pin: tuple[str, int] | None = None            # el pin del que sale, si se tira al revés
        self.names = True
        self.photo: QImage | None = None                    # la foto que se calca, y lo ancha que es en cuadros
        self.photo_wide = 60.0
        self._empezar()
        self.style_id = "ansi"

    # -- lo que en los widgets pone la ventana
    def width(self) -> float:
        return self._size[0]

    def height(self) -> float:
        return self._size[1]

    def rect(self) -> QRectF:
        return QRectF(0, 0, *self._size)

    def resize(self, w: float, h: float) -> None:
        self._size = (w, h)

    def update(self) -> None:
        self.dirty.emit()

    def setFocus(self) -> None:  # noqa: N802 - el nombre de Qt
        pass

    def hasFocus(self) -> bool:  # noqa: N802
        return self._focused

    def tokens(self):
        return qml_base.tokens()

    def palette(self) -> QPalette:
        p = build_palette(self.tokens())
        p.setColor(QPalette.ColorRole.Window, QColor(self.tokens().card))
        return p

    def edit_properties(self, eid: str) -> None:
        self.edit.emit(eid)

    # -- probar
    def _update_live(self) -> None:
        """Un lazo de puertas no tiene una función que evaluar: se simula, como los biestables."""
        try:
            looped = self.live and not self.design.es_secuencial() and not self.design.tiene_tres_estados() and any(h.gravedad == "error" and h.regla == "DRC-04" for h in self._findings)
        except ValidationError:
            looped = False
        if not looped:
            super()._update_live()
            return
        try:
            self._live_values = self.design.evaluar_secuencial(self._live_historia or [dict(self.live_inputs)])
        except ValidationError:
            self._live_values = {}
            self.hint.emit("Con estas entradas el lazo no se queda quieto en ningún valor.")
        self.vivo_actualizado.emit()

    def toggle_input(self, eid: str) -> None:
        self.give({**self.live_inputs, eid: (self.live_inputs.get(eid, 0) + 1) % (1 << self.design.elements[eid].get("width", 1))} if self.design.elements.get(eid, {}).get("type") == INPUT else self.live_inputs)

    def give(self, values: dict[str, int]) -> None:
        """Pone esas entradas (las demás, como están) y dice qué ha cambiado."""
        before, state = dict(self.live_inputs), dict(self._live_values)
        self.live_inputs = {k: v for k, v in {**before, **values}.items() if k in self.design.elements}
        if self.live_inputs == before and self._live_values:
            return
        self._apuntar_historia()
        self._update_live()
        self.toggled.emit(before, dict(self.live_inputs), state)
        self.update()

    def replay(self, history: list[dict[str, int]], before: dict[str, int], state: dict) -> None:
        """Pone el circuito como queda tras esa historia de entradas; ``before`` y ``state``, cómo estaba un paso antes."""
        self.live_inputs, self._live_historia = dict(history[-1]), [dict(h) for h in history]
        self._update_live()
        self.toggled.emit(before, dict(self.live_inputs), state)
        self.update()

    # -- cablear arrastrando
    def _port(self, p: QPointF, eid: str | None) -> str | None:
        """La salida que hay justo ahí; el cuerpo del elemento no cuenta: sirve para moverlo."""
        gx, gy = self._g(p)
        for other in ([eid] if eid else []) + [k for k in self._index.query(G.Bounds(gx - 1, gy - 1, gx + 1, gy + 1)) if k != eid]:
            for suffix, (x, y) in G.salidas(self.design.elements[other]):
                if abs(x + 0.25 - gx) <= 0.65 and abs(y - gy) <= 0.5:
                    return other + (suffix or "")
        return None

    def _landing(self, p: QPointF) -> tuple[str, int] | None:
        """El pin bajo el puntero o, si se suelta encima de un elemento, el primero que tenga libre."""
        if (pin := self.pin_at(p)) is not None:
            return pin
        eid = self.element_at(p)
        if eid is None:
            return None
        return next(((eid, k) for k in range(len(G.pines_locales(self.design.elements[eid]))) if self.design.source_of(eid, k) is None), None)

    def _drop_wire(self) -> None:
        self._src = self._pin = self._at = None

    def mousePressEvent(self, e) -> None:  # noqa: N802
        p = e.position()
        if self.tool == "select" and e.button() == Qt.MouseButton.LeftButton and not self._space:
            eid = self.element_at(p)
            if self.live:
                if eid and self.design.elements[eid]["type"] == INPUT:
                    self.select([eid])
                    super().mousePressEvent(e)
                else:
                    self.select([eid] if eid else [])
                    self._drag = {"kind": "pan", "last": p}
                return
            if self._src and (pin := self._landing(p)) and pin[0] != self._src.split(".")[0]:
                self._join(self._src, pin)
                return
            pending = self._src or self._pin
            self._drop_wire()
            if (ref := self._port(p, eid)) and not self.solo_lectura:
                if pending != ref:
                    self._src, self._at = ref, p
                    self._drag = {"kind": "wire", "from": p}
                self.update()
                return
            pin = self.pin_at(p)
            inside = eid and G.caja(self.design.elements[eid]).padded(-0.15).contains(*self._g(p))
            if pin and not inside and self.design.source_of(*pin) is None and not self.solo_lectura:
                self._pin, self._at = pin, p
                self._drag = {"kind": "wire", "from": p}
                self.update()
                return
        super().mousePressEvent(e)

    def _join(self, ref: str, pin: tuple[str, int]) -> None:
        self._drop_wire()
        old = self.design.source_of(*pin)

        def make() -> None:
            if old is not None:
                self.design.disconnect(*pin)
            self.design.connect(ref, *pin)
        if old != ref:
            self._do("conectar", make)
        self.update()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._src or self._pin:
            self._at = e.position()
            self.update()
            if self._drag and self._drag["kind"] == "wire":
                return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if not self._drag or self._drag["kind"] != "wire":
            super().mouseReleaseEvent(e)
            return
        start, self._drag = self._drag["from"], None
        p = e.position()
        if (p - start).manhattanLength() < 6:               # un clic: el cable sigue hasta el siguiente
            if self._pin:
                self._drop_wire()
            else:
                self.hint.emit("Ahora pulsa el pin al que va, o Esc para dejarlo.")
        elif self._src and (pin := self._landing(p)):
            self._join(self._src, pin)
        elif self._pin and (ref := self._port(p, None) or self.source_at(p)):
            self._join(ref, self._pin)
        else:
            self._drop_wire()
        self.update()

    def keyPressEvent(self, e) -> None:  # noqa: N802
        k = e.key()
        if k in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):       # el tabulador es para salir del lienzo
            e.ignore()
            return
        if k == Qt.Key.Key_Escape and (self._src or self._pin):
            self._drop_wire()
        if self.live and k in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter) and len(self.selection) == 1:
            self.toggle_input(next(iter(self.selection)))
            return
        if k in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
            self._cycle(1 if k == Qt.Key.Key_PageDown else -1)
            return
        if self.live and k not in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus, Qt.Key.Key_F, Qt.Key.Key_Escape):
            e.ignore()                                      # al probar no se edita
            return
        super().keyPressEvent(e)

    def wheelEvent(self, e) -> None:  # noqa: N802
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            super().wheelEvent(e)
            e.accept()
        else:
            e.ignore()                                      # la página tiene que poder correr

    # -- la foto de fondo
    def lay(self, image: QImage | None) -> None:
        self.photo, self.photo_wide = image, 60.0
        self._night = None if image is None else image.copy()
        if self._night is not None:
            self._night.invertPixels()
        self.update()

    def stretch(self, times: float) -> None:
        self.photo_wide = max(12.0, min(400.0, self.photo_wide * times))
        self.update()

    def fit(self) -> None:
        super().fit()
        if self.photo is not None:
            boxes = [G.caja(e) for e in self.design.elements.values()]
            tall = self.photo_wide * self.photo.height() / self.photo.width()
            self.vp.fit([(0, 0), (self.photo_wide, tall), *((c.x0, c.y0) for c in boxes), *((c.x1, c.y1) for c in boxes)], max(1, self.width()), max(1, self.height()))
            self.update()

    # -- pintar
    def pintar(self, p: QPainter) -> None:
        super().pintar(p)
        if self.photo is not None:                          # encima y en tenue: el papel blanco no tapa la rejilla
            a, b = self._px(0, 0), self._px(self.photo_wide, self.photo_wide * self.photo.height() / self.photo.width())
            day = self.palette().base().color().lightness() > 127
            p.save()
            p.setOpacity(0.35)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply if day else QPainter.CompositionMode.CompositionMode_Screen)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(QRectF(a, b), self.photo if day else self._night)
            p.restore()
        ref = self._src or (self._pin and self._pin[0])
        if ref and self._at is not None:
            els = self.design.elements
            try:
                x, y = G.punto_de_origen(els, self._src) if self._src else G.pin(els[self._pin[0]], self._pin[1])
            except (KeyError, IndexError):
                return
            a = self._px(x, y)
            p.setPen(QPen(QColor(self.tokens().accent), 1.8, Qt.PenStyle.DashLine))
            middle = (a.x() + self._at.x()) / 2
            for q, r in ((a, QPointF(middle, a.y())), (QPointF(middle, a.y()), QPointF(middle, self._at.y())), (QPointF(middle, self._at.y()), self._at)):
                p.drawLine(q, r)

    def _rotular(self, p: QPainter, eid: str, el: dict, rect: QRectF, ink: QColor) -> None:
        t, u = el["type"], self.vp.unit()
        size = max(8, min(15, round(u * 0.62)))
        font = QFont(p.font())
        p.save()
        if t in GATES or t in FLIPFLOPS:
            if t in GATES and (self.style_id == "iec" or el.get("od")):
                font.setPixelSize(size)
                p.setFont(font)
                p.setPen(QPen(ink, 1))
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, (SYMBOL[t] if self.style_id == "iec" else "") + (" OD" if el.get("od") else ""))
            live = self._live_values.get(eid) if self.live and t in FLIPFLOPS else None
            if t in FLIPFLOPS:
                font.setPixelSize(size)
                p.setFont(font)
                p.setPen(QPen(ink, 1))
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, {"DFF": "D", "TFF": "T", "JKFF": "JK", "SRFF": "SR", "DLATCH": "Latch"}[t] + (f"\n{live}" if live is not None else ""))
            if self.names or eid in self.selection.ids or eid in self.resaltados:
                font.setPixelSize(max(8, min(11, round(u * 0.5))))
                p.setFont(font)
                p.setPen(QPen(QColor(self.tokens().secondary), 1))
                p.drawText(QRectF(rect.x() - 40, rect.bottom() + (-0.15 if t == "NOT" else 0.05) * u, rect.width() + 80, 16), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, eid)
        else:
            font.setPixelSize(max(8, min(13 if t in (INPUT, OUTPUT) else 12, round(u * 0.6))))
            p.setFont(font)
            p.setPen(QPen(ink, 1))
            text = self._label(eid, el)
            if t == INPUT and not self.live:
                text = text.split("\n")[0]                  # el estímulo se dibuja en el cronograma
            elif t in (INPUT, OUTPUT) and self.live:
                text = text.replace("\n= ", " = ")
            p.drawText(rect.adjusted(-30, 0, 30, 0), Qt.AlignmentFlag.AlignCenter, text)
        p.restore()


class DigitalCanvas(QQuickPaintedItem):
    boardChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._board: Board | None = None
        self.setAntialiasing(True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton | Qt.MouseButton.MiddleButton)
        self.setAcceptHoverEvents(True)
        self.setClip(True)
        for s in (self.widthChanged, self.heightChanged):
            s.connect(self._resized)
        self.activeFocusChanged.connect(self._focus)

    def _set(self, board) -> None:
        if board is self._board:
            return
        if self._board is not None:
            self._board.dirty.disconnect(self.update)
        self._board = board
        if board is not None:
            board.dirty.connect(self.update)
            self._resized()
        self.boardChanged.emit()
        self.update()

    board = Property(QObject, lambda s: s._board, lambda s, v: s._set(v), notify=boardChanged)

    def _resized(self) -> None:
        if self._board is not None and self.width() > 1 and self.height() > 1:
            self._board.resize(self.width(), self.height())
            self.update()

    def _focus(self) -> None:
        if self._board is not None:
            self._board._focused = self.hasActiveFocus()
            self.update()

    def paint(self, painter: QPainter) -> None:
        if self._board is not None:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._board.pintar(painter)

    def _pass(self, name: str, event) -> None:
        if self._board is None:
            event.ignore()
        else:
            getattr(self._board, name)(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.forceActiveFocus()
        self.setKeepMouseGrab(True)
        self._pass("mousePressEvent", event)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self._pass("mouseMoveEvent", event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self.setKeepMouseGrab(False)
        self._pass("mouseReleaseEvent", event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self._pass("mousePressEvent" if self._board is not None and self._board.live else "mouseDoubleClickEvent", event)

    def hoverMoveEvent(self, event) -> None:  # noqa: N802
        self._pass("mouseMoveEvent", event)

    def wheelEvent(self, event) -> None:  # noqa: N802
        self._pass("wheelEvent", event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        event.accept()
        self._pass("keyPressEvent", event)

    def keyReleaseEvent(self, event) -> None:  # noqa: N802
        event.accept()
        self._pass("keyReleaseEvent", event)


qmlRegisterType(DigitalCanvas, "AcademicCore", 1, 0, "DigitalCanvas")

__all__ = ["Board", "DigitalCanvas"]
