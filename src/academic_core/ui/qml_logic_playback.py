# SPDX-License-Identifier: MIT
"""Las ondas del cronograma sobre el logigrama, para QML (UI-11)."""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QFileDialog

from academic_core.application import logic_playback as L
from academic_core.errors import AcademicCoreError, ValidationError

from . import step_film, theme
from .item_picture import colors
from .qml_wave_item import WaveItem

PACES = (("slow", "Despacio", 1500), ("normal", "Normal", 700), ("fast", "Deprisa", 250))


class LogicPlaybackBridge(QObject):
    changed = Signal()
    said = Signal(str)

    def __init__(self, place, draw, waves, parent=None) -> None:
        super().__init__(parent)
        self.place, self.draw, self.waves = place, draw, waves
        self._play: L.Play | None = None
        self._at, self._off, self._moving, self._title = 0, False, False, ""
        self._pace, self._wrong = "normal", ""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._next)
        draw.board.changed.connect(self.close)              # otro dibujo: estas ondas ya no son suyas
        draw.board.toggled.connect(self._touched)
        draw.changed.connect(self._watched)

    @Slot()
    def fromWaves(self) -> None:  # noqa: N802
        """Las entradas del cronograma, en el dibujo. Si el dibujo es de otro circuito, se dibuja el del cronograma; con una captura, se queda."""
        w, b = self.waves, self.draw.board
        found = w.found
        filed = bool(w.ask["file"])
        if filed and (found is None or found.net is not None):
            return                                          # la captura no se ha entendido, o aún se está leyendo
        try:
            if filed:
                play = L.captured(b.design, found)
            else:
                if not L.same_circuit(b.design, w.text):
                    self.draw.write(w.text)
                play = L.drawn(b.design, w.drawn)
        except AcademicCoreError as exc:
            w.refuse(exc)
            return
        self._begin(play, w.ask["file"] if filed else "Las ondas del cronograma")

    def show(self, text: str, bits: dict[str, str], title: str) -> None:
        """Un circuito y sus ondas, de otra parte."""
        if not L.same_circuit(self.draw.board.design, text):
            self.draw.write(text)
        self._begin(L.drawn(self.draw.board.design, bits), title)

    def _begin(self, play: L.Play, title: str) -> None:
        self._title, self._wrong = title, ""
        self.draw.live(True)
        self._play = play
        self.place.go("draw")
        self.go(0)

    @Slot(int)
    def go(self, k: int) -> None:
        p = self._play
        if p is None:
            return
        self._at = k = max(0, min(k, len(p.steps) - 1))
        self._off = False
        old = max(0, k - 1)
        self._moving = True
        try:
            self.draw.board.replay(list(p.steps[:k + 1]), p.steps[old], p.values[old])
        finally:
            self._moving = False
        if k == len(p.steps) - 1:
            self._timer.stop()
        self.changed.emit()

    @Slot(int)
    def step(self, by: int) -> None:
        self._timer.stop()
        self.go(self._at + by)

    def _next(self) -> None:
        self.go(self._at + 1)

    @Slot()
    def play(self) -> None:
        if self._play is None:
            return
        if self._timer.isActive():
            self._timer.stop()
        else:
            if self._at >= len(self._play.steps) - 1:
                self.go(0)
            self._timer.start(next(ms for k, _t, ms in PACES if k == self._pace))
        self.changed.emit()

    @Slot(int)
    def pace(self, i: int) -> None:
        self._pace = PACES[i][0]
        if self._timer.isActive():
            self._timer.start(PACES[i][2])
        self.changed.emit()

    @Slot()
    def close(self) -> None:
        self._timer.stop()
        if self._play is not None:
            self._play = None
            self.changed.emit()

    @Slot()
    def stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.changed.emit()

    # -- llevárselo
    def film(self) -> step_film.Film:
        """Cada paso, como se ve aquí: el dibujo con sus valores, las ondas con el tramo marcado y lo que ha cambiado."""
        p, wide, side = self._play, 960, 20
        board, plot = self.draw.paper(wide - 2 * side), self.view["plot"]
        small = min(1.0, 460 / board.height())
        board.live = True
        wave = WaveItem()
        wave.setWidth(wide - 2 * side)
        for name, value in {"family": "Inter", "colors": colors(), "names": 110.0, "plot": plot}.items():
            setattr(wave, name, value)
        wave.setHeight(wave.implicitHeight())
        top, middle = 66, round(board.height() * small)
        lines = {name: p.line(eid) for name, eid, _kind in p.rows}
        ink, soft = QColor(theme.LIGHT.ink), QColor(theme.LIGHT.secondary)

        def words(painter: QPainter, y: float, text: str, size: int, tone: QColor) -> None:
            font = QFont("Inter")
            font.setPixelSize(size)
            painter.setFont(font)
            painter.setPen(tone)
            room = QRectF(side, y, wide - 2 * side, size + 8)
            painter.drawText(room, Qt.AlignmentFlag.AlignVCenter, painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, round(room.width())))

        def draw(painter: QPainter, k: int) -> None:
            board.live_inputs, board._live_values = dict(p.steps[k]), dict(p.values[k])
            wave.picked = {"r0": 0, "r1": len(plot["rows"]) - 1, "c0": k, "c1": k, "row": -1, "slot": -1}
            new = [f"{name}: {line[k - 1]} → {line[k]}" for name, line in lines.items() if k and line[k] != line[k - 1]]
            words(painter, 10, (said := self._where(k))[:1].upper() + said[1:], 17, ink)
            words(painter, 36, "Así empieza." if not k else "Cambia " + ",  ".join(new) if new else "No cambia nada.", 13, soft)
            for x, y, scale, paint in ((side + (wide - 2 * side - board.width() * small) / 2, top, small, board.pintar), (side, top + middle + 12, 1.0, wave.paint)):
                painter.save()
                painter.translate(x, y)
                painter.scale(scale, scale)
                paint(painter)
                painter.restore()
        pace = next(ms for key, _t, ms in PACES if key == self._pace)
        return step_film.Film(wide, round(top + middle + 12 + wave.height() + 10), (pace,) * len(p.steps), draw, self._title)

    @Slot(str)
    def export(self, kind: str) -> None:
        if self._play is not None and kind in step_film.FORMATS:
            path, _filter = QFileDialog.getSaveFileName(None, "Guardar el paso a paso", f"ondas.{kind}", step_film.FORMATS[kind])
            if path:
                self.saveTo(path, kind)

    @Slot(str, str)
    def saveTo(self, path: str, kind: str) -> None:  # noqa: N802
        self.stop()
        if self._play is None:
            return
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            made = step_film.save(self.film(), path, kind)
        except ValidationError as exc:
            self._wrong = str(exc)
        else:
            self._wrong = ""
            self.said.emit(f"Guardado «{made[0].name}»" if len(made) == 1 else f"Guardadas {len(made)} imágenes, de «{made[0].name}» a «{made[-1].name}»")
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.changed.emit()

    def _where(self, k: int) -> str:
        p, n = self._play, len(self._play.steps)
        return f"tramo {k + 1} de {n}" if p.when[k].startswith("Tramo") else f"{p.when[k]}, paso {k + 1} de {n}"

    def _touched(self, *_state) -> None:
        if self._play is not None and not self._moving:     # el usuario ha tocado una entrada
            self._timer.stop()
            self._off = True
            self.changed.emit()

    def _watched(self) -> None:
        if self._play is not None and not self.draw.board.live:
            self.close()

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        p = self._play
        if p is None:
            return {"on": False}
        n, rows, bad, unsure = len(p.steps), [], [], set()
        for name, eid, kind in p.rows:
            runs = lambda line: [[k, k + 1, v] for k, v in enumerate(line)]  # noqa: E731
            rows.append({"name": name, "tone": kind, "runs": runs(p.line(eid))})
            if name in p.measured:
                wrong = p.wrong(name)
                rows.append({"name": f"{name} medida", "tone": "mine", "bad": wrong, "runs": runs(p.measured[name])})
                bad += [(k, name) for k in wrong]
                unsure |= set(p.unsure(name))
        out = {"on": True, "title": self._title, "at": self._at, "last": n - 1, "moving": self._timer.isActive(), "pace": next(i for i, x in enumerate(PACES) if x[0] == self._pace), "paces": [t for _k, t, _ms in PACES],
               "where": "Has cambiado una entrada a mano. Muévete por las ondas para volver a ellas." if self._off else self._where(self._at), "wrong": self._wrong,
               "plot": {"rows": rows, "start": 0, "end": n, "total": n, "step": 1, "lines": list(range(n + 1)), "ticks": [[k + 0.5, str(k + 1)] for k in range(0, n, max(1, n // 16))]},
               "picked": {"r0": 0, "r1": len(rows) - 1, "c0": -1 if self._off else self._at, "c1": self._at, "row": -1, "slot": -1}, "said": "", "good": True, "first": -1, "left": "", "unsure": ""}
        if p.measured:
            if bad:
                k, name = min(bad)
                many = len({x for x, _n in bad})
                out |= {"said": f"La captura no da lo que el dibujo en {many} {'paso' if many == 1 else 'pasos'} de {n}. El primero, {name} en {p.when[k]}.", "good": False, "first": k}
            elif len(unsure) == n:
                out |= {"said": "", "good": False}
            else:
                out["said"] = f"La captura da lo mismo que el dibujo{' en los demás pasos' if unsure else ''}: {', '.join(p.measured)}."
            if unsure:
                out["unsure"] = f"{len(unsure)} de {n} pasos no se pueden comparar: hay una señal sin definir. Pasa si un dato cambia justo en el flanco de su reloj."
        if p.left:
            out["left"] = f"No se miran: {', '.join(p.left)}. No son señales de este dibujo."
        return out


__all__ = ["LogicPlaybackBridge"]
