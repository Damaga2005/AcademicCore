# SPDX-License-Identifier: MIT
"""Magnifier and data cursors for the legacy SignalsLab plot widgets
(SIG-GAP-01, §19.3).

The curve renderer (``xy_curve_plots``) and the spectrogram have a real axis
zoom (the axes are re-ticked for the view). The other 21 widgets each have
their own paint code; rather than rewrite 21 painters, every one of them gets
the same two tools through an event filter:

**Vector magnifier** (``+`` / ``−`` / ``0``, arrows to pan, wheel around the
pointer): the widget paints itself into a ``QPicture`` (vector commands) that
is replayed scaled ×2…×16 around the chosen point. Marks and labels keep their
relation (a label in view still reads its mark correctly), and
the vector export stays vector. It is a magnifier, **not** an axis re-scale:
ticks are not recomputed, labels grow with the marks and, deep inside the
plot, the axes leave the view — numeric reading is then the data cursors' job. Mouse events are
mapped back to the widget's own coordinates, so interactive widgets (the
z-plane drag) keep working while magnified.

**Data cursors A/B** (``A`` / ``B`` place the cursor on the middle row,
``,`` / ``.`` previous/next row, ``Inicio``/``Fin`` first/last row): they walk
the rows of the widget's own value table (``plot_data_tables``), i.e. the data
the widget was given, and show both rows and the difference of every numeric
column (``Δ``). The read-out is painted and appended to the accessible
description.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QMouseEvent, QPainter, QPen, QPicture, QTransform
from PySide6.QtWidgets import QWidget

MAX_ZOOM = 16.0
ZOOM_STEP = 2.0
PAN_STEP = 0.1  # of the visible span
_MARK = " ‖ "  # separates the widget's own description from the read-out


@dataclass
class MagnifierState:
    zoom: float = 1.0
    origin: Tuple[float, float] = (0.0, 0.0)  # top-left of the visible region (widget px)
    cursors: List[Optional[int]] = field(default_factory=lambda: [None, None])
    active: int = 0
    picture: Optional[QPicture] = None  # last recording of the widget's paint
    pending: bool = False  # a re-recording is scheduled

    @property
    def idle(self) -> bool:
        return self.zoom == 1.0 and self.cursors == [None, None]


def clamp_origin(o: Tuple[float, float], zoom: float, w: float, h: float) -> Tuple[float, float]:
    """Keep the visible region (w/zoom × h/zoom) inside the widget."""
    vw, vh = w / zoom, h / zoom
    return (min(max(o[0], 0.0), w - vw), min(max(o[1], 0.0), h - vh))


def zoom_about(state_zoom: float, origin: Tuple[float, float], q: Tuple[float, float],
               new_zoom: float, w: float, h: float) -> Tuple[float, Tuple[float, float]]:
    """New (zoom, origin) keeping the widget point shown at display point ``q`` fixed."""
    new_zoom = min(max(new_zoom, 1.0), MAX_ZOOM)
    u = (origin[0] + q[0] / state_zoom, origin[1] + q[1] / state_zoom)
    o = (u[0] - q[0] / new_zoom, u[1] - q[1] / new_zoom)
    return new_zoom, clamp_origin(o, new_zoom, w, h)


def display_to_widget(state: MagnifierState, q: Tuple[float, float]) -> Tuple[float, float]:
    return (state.origin[0] + q[0] / state.zoom, state.origin[1] + q[1] / state.zoom)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def cursor_text(table, rows: List[Optional[int]]) -> str:
    """«A: col=v, …; B: …; Δ col=…» for the cursor rows of ``table``."""
    from academic_core.ui.plot_data_tables import _display

    parts = []
    for name, r in zip(("A", "B"), rows):
        if r is None:
            continue
        cells = ", ".join(f"{c}={_display(v)}" for c, v in zip(table.columns, table.rows[r]))
        parts.append(f"{name} (fila {r + 1}): {cells}")
    a, b = rows
    if a is not None and b is not None:
        d = [f"Δ{c}={_display(vb - va)}" for c, va, vb in zip(table.columns, table.rows[a], table.rows[b])
             if _is_num(va) and _is_num(vb)]
        if d:
            parts.append(", ".join(d))
    return "; ".join(parts)


class PlotMagnifier(QObject):
    """Event filter giving the magnifier and data cursors to plot widgets."""

    def __init__(self) -> None:
        super().__init__()
        # Qt cannot render a widget from inside its own paint event, so each
        # widget's recording is refreshed just after it (MagnifierState.picture)
        self._painting: set = set()

    def state(self, w: QWidget) -> MagnifierState:
        # kept on the widget itself: an id() could be reused by a new widget
        st = w.__dict__.get("_magnifier_state")
        if st is None or st[0] is not self:
            st = (self, MagnifierState())
            w.__dict__["_magnifier_state"] = st
        return st[1]

    # -- actions (also the programmatic API) --------------------------------
    def zoom(self, w: QWidget, factor: float, at: Optional[Tuple[float, float]] = None) -> None:
        st = self.state(w)
        q = at if at is not None else (w.width() / 2.0, w.height() / 2.0)
        st.zoom, st.origin = zoom_about(st.zoom, st.origin, q, st.zoom * factor, w.width(), w.height())
        self._changed(w)

    def reset(self, w: QWidget) -> None:
        st = self.state(w)
        st.zoom, st.origin = 1.0, (0.0, 0.0)
        self._changed(w)

    def pan(self, w: QWidget, fx: float, fy: float) -> None:
        st = self.state(w)
        vw, vh = w.width() / st.zoom, w.height() / st.zoom
        st.origin = clamp_origin((st.origin[0] + fx * vw, st.origin[1] + fy * vh), st.zoom, w.width(), w.height())
        self._changed(w)

    def set_cursor(self, w: QWidget, which: int, row: Optional[int]) -> None:
        st = self.state(w)
        n = self._rows(w)
        st.cursors[which] = None if row is None or n == 0 else min(max(int(row), 0), n - 1)
        st.active = which
        self._changed(w)

    def readout(self, w: QWidget) -> str:
        from academic_core.ui.plot_data_tables import widget_data_table

        st = self.state(w)
        if st.cursors == [None, None]:
            return ""
        t = widget_data_table(w)
        rows = [r if r is not None and r < len(t.rows) else None for r in st.cursors]
        return cursor_text(t, rows)

    # -- helpers --------------------------------------------------------------
    def _rows(self, w: QWidget) -> int:
        from academic_core.ui.plot_data_tables import widget_data_table

        try:
            return len(widget_data_table(w).rows)
        except Exception:  # noqa: BLE001 - a widget without data has no rows
            return 0

    def _changed(self, w: QWidget) -> None:
        st = self.state(w)
        if not st.idle and id(w) not in self._painting:
            self.refresh(w)
        self._describe(w)
        w.update()

    def _describe(self, w: QWidget) -> None:
        st = self.state(w)
        base = w.accessibleDescription().split(_MARK, 1)[0]
        extra = []
        if st.zoom != 1.0:
            extra.append(f"Lupa ×{st.zoom:g}")
        ro = self.readout(w)
        if ro:
            extra.append("Cursores: " + ro)
        w.setAccessibleDescription(base + (_MARK + ". ".join(extra) + "." if extra else ""))

    def transform(self, w: QWidget) -> QTransform:
        st = self.state(w)
        return QTransform().scale(st.zoom, st.zoom).translate(-st.origin[0], -st.origin[1])

    # -- event filter ---------------------------------------------------------
    def eventFilter(self, obj, ev):  # noqa: N802 (Qt API)
        if not isinstance(obj, QWidget):
            return False
        t = ev.type()
        if t == QEvent.Type.Paint:
            return self._paint(obj)
        if t == QEvent.Type.KeyPress:
            return self._key(obj, ev)
        if t == QEvent.Type.Wheel:
            dy = ev.angleDelta().y()
            if dy:
                pos = ev.position()
                self.zoom(obj, ZOOM_STEP ** (dy / 240.0), (pos.x(), pos.y()))
                return True
            return False
        if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease,
                 QEvent.Type.MouseButtonDblClick) and id(obj) not in self._painting:
            st = self.state(obj)
            if st.zoom == 1.0 or getattr(ev, "_magnifier_mapped", False):
                return False
            ux, uy = display_to_widget(st, (ev.position().x(), ev.position().y()))
            local = QPointF(ux, uy)
            mapped = QMouseEvent(t, local, obj.mapToGlobal(local), ev.button(), ev.buttons(), ev.modifiers())
            self._painting.add(id(obj))  # re-entrancy guard for the mapped event
            try:
                obj.event(mapped)
            finally:
                self._painting.discard(id(obj))
            return True
        return False

    def refresh(self, w: QWidget) -> bool:
        """Record the widget's own paint now (outside a paint event).
        Returns True when the recording changed."""
        st = self.state(w)
        st.pending = False
        pic = QPicture()
        self._painting.add(id(w))
        try:
            w.render(pic)  # the widget's own paintEvent, recorded as vectors
        finally:
            self._painting.discard(id(w))
        old, st.picture = st.picture, pic
        return old is None or bytes(old.data()) != bytes(pic.data())

    def _refresh_later(self, w: QWidget) -> None:
        st = self.state(w)
        if st.pending:
            return
        st.pending = True

        def run():
            try:
                if not self.state(w).idle and self.refresh(w):
                    w.update()
            except RuntimeError:  # widget deleted meanwhile
                pass
        QTimer.singleShot(0, run)

    def _paint(self, w: QWidget) -> bool:
        st = self.state(w)
        if id(w) in self._painting or st.idle:
            return False
        if st.cursors != [None, None]:
            n = self._rows(w)  # new data may have fewer rows
            kept = [r if r is not None and r < n else None for r in st.cursors]
            if kept != st.cursors:
                st.cursors = kept
                self._describe(w)
        if st.idle:
            return False
        pic = st.picture
        # the data may have changed since the recording: re-record after this
        # paint and repaint only if it differs (no loop)
        self._refresh_later(w)
        if pic is None:
            return False
        from academic_core.ui.theme import current_tokens

        tk = current_tokens()
        p = QPainter(w)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(QRectF(0, 0, w.width(), w.height()), QColor(tk.card))
        p.setTransform(self.transform(w))
        p.drawPicture(0, 0, pic)
        p.resetTransform()
        p.setFont(QFont(p.font().family(), 7))
        fm = p.fontMetrics()
        if st.zoom != 1.0:
            badge = f"Lupa ×{st.zoom:g} · 0 restablece"
            r = QRectF(w.width() - fm.horizontalAdvance(badge) - 14, 4, fm.horizontalAdvance(badge) + 10, 16)
            self._box(p, tk, r, badge, fm)
        ro = self.readout(w)
        if ro:
            r = QRectF(6, w.height() - 22, min(w.width() - 12, fm.horizontalAdvance(ro) + 10), 16)
            self._box(p, tk, r, ro, fm)
        p.end()
        return True

    @staticmethod
    def _box(p: QPainter, tk, r: QRectF, text: str, fm) -> None:
        p.setPen(QPen(QColor(tk.hairline), 0.8))
        p.setBrush(QBrush(QColor(tk.card)))
        p.drawRect(r)
        p.setPen(QColor(tk.ink))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter),
                   fm.elidedText(text, Qt.TextElideMode.ElideRight, int(r.width()) - 6))

    def _key(self, w: QWidget, ev) -> bool:
        k = ev.key()
        st = self.state(w)
        if k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom(w, ZOOM_STEP)
        elif k == Qt.Key.Key_Minus:
            self.zoom(w, 1.0 / ZOOM_STEP)
        elif k == Qt.Key.Key_0:
            self.reset(w)
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down) and st.zoom > 1.0:
            dx = {Qt.Key.Key_Left: -PAN_STEP, Qt.Key.Key_Right: PAN_STEP}.get(k, 0.0)
            dy = {Qt.Key.Key_Up: -PAN_STEP, Qt.Key.Key_Down: PAN_STEP}.get(k, 0.0)
            self.pan(w, dx, dy)
        elif k in (Qt.Key.Key_A, Qt.Key.Key_B):
            n = self._rows(w)
            if n:
                self.set_cursor(w, 0 if k == Qt.Key.Key_A else 1, n // 2)
        elif k in (Qt.Key.Key_Comma, Qt.Key.Key_Period) and st.cursors[st.active] is not None:
            self.set_cursor(w, st.active, st.cursors[st.active] + (1 if k == Qt.Key.Key_Period else -1))
        elif k in (Qt.Key.Key_Home, Qt.Key.Key_End) and st.cursors[st.active] is not None:
            self.set_cursor(w, st.active, 0 if k == Qt.Key.Key_Home else self._rows(w) - 1)
        else:
            return False
        return True


_MAGNIFIER: Optional[PlotMagnifier] = None


def plot_magnifier() -> PlotMagnifier:
    """The shared filter instance (one per process)."""
    global _MAGNIFIER
    if _MAGNIFIER is None:
        _MAGNIFIER = PlotMagnifier()
    return _MAGNIFIER


def refresh_if_magnified(w: QWidget) -> None:
    """Bring the recording up to date before an export (no-op otherwise)."""
    if _MAGNIFIER is not None and w.property("_plot_magnifier") and not _MAGNIFIER.state(w).idle:
        _MAGNIFIER.refresh(w)


def install_magnifier(w: QWidget) -> None:
    """Idempotent."""
    if not w.property("_plot_magnifier"):
        w.installEventFilter(plot_magnifier())
        w.setProperty("_plot_magnifier", True)
