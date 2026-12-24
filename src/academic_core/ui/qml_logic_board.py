# SPDX-License-Identifier: MIT
"""El puente de la placa DE2 (``logicboard``), en «Probar» del logigrama: el circuito dibujado, con sus interruptores, luces y cifras."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, Property, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from academic_core.application import logic_board as L
from academic_core.application.digital_design import OUTPUT
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/board"


class LogicBoardBridge(QObject):
    changed = Signal()

    def __init__(self, drawing, parent=None) -> None:
        super().__init__(parent)
        self.drawing = drawing
        self._on, self._mine, self._seen = False, {}, None
        self._ports: tuple[L.Port, ...] = ()
        self._places: dict[str, str] = {}
        self._plugged = L.plug((), {})
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            self._on, self._mine = bool(d["on"]), {str(k): str(v) for k, v in d["places"].items()}
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        drawing.changed.connect(self._look)
        drawing.board.toggled.connect(lambda *_a: self.changed.emit())
        self._look()

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"on": self._on, "places": self._mine}, ensure_ascii=False))

    def _look(self) -> None:
        """El dibujo ha cambiado, o sus valores."""
        b = self.drawing.board
        if not self._on or not b.live:
            self._seen = None
            self.changed.emit()
            return
        key = (b.design.to_json(), tuple(self._mine.items()))
        if key != self._seen:
            self._seen = key
            self._ports = L.ports(b.design)
            self._places = {k: self._mine.get(k, v) for k, v in L.suggest(self._ports).items()}
            self._plugged = L.plug(self._ports, self._places)
            idle: dict[str, int] = {}                       # los pulsadores, sueltos: dan 1
            for pin, (name, bit) in self._plugged.pins.items():
                if pin.startswith("KEY"):
                    idle[name] = idle.get(name, b.live_inputs.get(name, 0)) | 1 << bit
            if any(b.live_inputs.get(k, 0) != v for k, v in idle.items()):
                b.live_inputs.update(idle)
                b.reiniciar_vivo()                          # soltar no es un flanco: se empieza así
        self.changed.emit()

    # -- lo que se toca
    @Slot(bool)
    def show(self, on: bool) -> None:
        if on != self._on:
            self._on = on
            self._save()
            self._look()

    @Slot(str, str)
    def place(self, name: str, text: str) -> None:
        if name in self._places:
            self._mine[name] = text.strip()
            self._save()
            self._look()

    @Slot()
    def again(self) -> None:
        """El reparto de partida."""
        self._mine = {}
        self._save()
        self._look()

    def _bit(self, pin: str, level: int | None) -> None:
        """Pone ese pin a ``level``; con ``None``, lo cambia."""
        if pin not in self._plugged.pins or self._seen is None:
            return
        name, bit = self._plugged.pins[pin]
        b = self.drawing.board
        v = b.live_inputs.get(name, 0)
        new = v ^ 1 << bit if level is None else v & ~(1 << bit) | level << bit
        if new != v:
            b.give({name: new})

    @Slot(int)
    def slide(self, i: int) -> None:
        self._bit(f"SW[{i}]", None)

    @Slot(int, bool)
    def push(self, i: int, down: bool) -> None:
        self._bit(f"KEY[{i}]", 0 if down else 1)

    @Slot()
    def seven(self) -> None:
        self.drawing.take(L.seven())

    # -- a Quartus
    def _text(self) -> str:
        try:
            return L.assignments(self._plugged)
        except AcademicCoreError as exc:
            self.drawing.said.emit(failure(exc))
            return ""

    @Slot()
    def copy(self) -> None:
        text = self._text()
        if text:
            QGuiApplication.clipboard().setText(text)
            self.drawing.said.emit("Pines copiados")

    @Slot()
    def export(self) -> None:
        if self._text():
            path, _filter = QFileDialog.getSaveFileName(None, "Guardar los pines", "pines_de2.qsf", "Asignaciones de Quartus (*.qsf)")
            if path:
                self.saveTo(path)

    @Slot(str)
    def saveTo(self, path: str) -> None:  # noqa: N802
        text = self._text()
        if text:
            try:
                Path(path).write_text(text, encoding="utf-8")
            except OSError:
                self.drawing.said.emit("No se ha podido guardar ahí")
                return
            self.drawing.said.emit("Pines guardados")

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        b = self.drawing.board
        if self._seen is None:
            return {"on": self._on, "ready": False, "ports": [], "groups": {}, "digits": [], "wrong": 0}
        values: dict[str, int | None] = {}
        for p in self._ports:
            v = b.live_value(b.design.source_of(p.name, 0) or "") if p.out and b.design.elements.get(p.name, {}).get("type") == OUTPUT else b.live_inputs.get(p.name, 0)
            values[p.name] = v if isinstance(v, int) else int(v) if v in ("0", "1") else None
        x = self._plugged
        levels = L.lit(x, values)
        width = {p.name: p.width for p in x.ports}

        def cell(group: str, i: int) -> dict:
            who = x.pins.get(f"{group}[{i}]")
            return {"n": i, "used": who is not None, "level": -1 if levels[group][i] is None else levels[group][i], "who": "" if who is None else f"{who[0]}[{who[1]}]" if width[who[0]] > 1 else who[0]}
        groups = {g: [cell(g, i) for i in reversed(range(L.SIZES[g]))] for g in ("SW", "KEY", "LEDR", "LEDG")}
        digits = [{"n": k, "used": any(f"HEX{k}[{i}]" in x.pins for i in range(7)), "lit": [v == 0 for v in levels[f"HEX{k}"]], "reads": L.digit(levels[f"HEX{k}"])} for k in reversed(range(8))]
        clocked = [p.name for p in x.ports if any(n == p.name and pin.startswith("CLOCK") for pin, (n, _b) in x.pins.items())]
        return {"on": True, "ready": bool(x.ports), "ports": [{"name": p.name, "about": ("salida" if p.out else "reloj o borrado" if p.clock else "entrada") + (f", {p.width} bits" if p.width > 1 else ""), "place": self._places.get(p.name, ""), "wrong": x.wrong.get(p.name, "")} for p in x.ports], "groups": groups, "digits": digits, "wrong": len(x.wrong),
                "mine": bool(self._mine), "clocked": f"{', '.join(clocked)}: con el reloj de la placa cambia 50 millones de veces por segundo, y aquí no se mueve." if clocked else ""}


__all__ = ["LogicBoardBridge"]
