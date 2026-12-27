# SPDX-License-Identifier: MIT
"""El puente de la placa DE2 (``logicboard``), en «Probar» del logigrama: el circuito dibujado, con sus interruptores, luces y cifras."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Property, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from academic_core.application import logic_board as L
from academic_core.application.digital_design import OUTPUT
from academic_core.application.logic_states import failure
from academic_core.domain.digital import placa_de2 as DE2
from academic_core.errors import AcademicCoreError, ValidationError

from .save_file import save
from . import state_store

KEY = "digital/board"


class LogicBoardBridge(QObject):
    changed = Signal()

    def __init__(self, drawing, parent=None) -> None:
        super().__init__(parent)
        self.drawing = drawing
        self._on, self._mine, self._seen = False, {}, None
        self._mode = "circuit"
        self._p0_a, self._p0_b, self._p0_sel = 5, 9, 0
        self._p1_xi, self._p1_yi, self._p1_xf, self._p1_yf, self._p1_fitxa = 2, 3, 5, 6, 0
        self._calc = DE2.CalculadoraDE2()
        self._game = DE2.JuegoDE2()
        self._game_state = DE2.EstadoPlacaDE2(ledg=0)
        self._game_error = ""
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

    # -- prácticas DE2 integradas (Prácticas 0, 1, 2 y 3)
    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode in ("circuit", "p0", "p1", "calc", "game") and mode != self._mode:
            self._mode = mode
            self._game_error = ""
            self.changed.emit()

    @Slot(int, int, int)
    def setPractice0(self, a: int, b: int, sel: int) -> None:  # noqa: N802
        self._p0_a = max(0, min(15, int(a)))
        self._p0_b = max(0, min(15, int(b)))
        self._p0_sel = 1 if sel else 0
        self.changed.emit()

    @Slot(int, int, int, int, int)
    def setPractice1(self, xi: int, yi: int, xf: int, yf: int, fitxa: int) -> None:  # noqa: N802
        self._p1_xi = max(0, min(7, int(xi)))
        self._p1_yi = max(0, min(7, int(yi)))
        self._p1_xf = max(0, min(7, int(xf)))
        self._p1_yf = max(0, min(7, int(yf)))
        self._p1_fitxa = 1 if fitxa else 0
        self.changed.emit()

    @Slot(str)
    def pressKey(self, key: str) -> None:  # noqa: N802
        try:
            self._calc.pulsar(key)
        except ValidationError as exc:
            self.drawing.said.emit(failure(exc))
            return
        self.changed.emit()

    @Slot(str)
    def tryGuess(self, text: str) -> None:  # noqa: N802
        raw = text.strip()
        try:
            n = int(raw)
            self._game_state = self._game.probar(n)
            self._game_error = ""
        except (ValueError, ValidationError):
            self._game_error = "Escribe un número entero entre 0 y 99."
        self.changed.emit()

    @Slot()
    def resetGame(self) -> None:  # noqa: N802
        self._game_state = self._game.reiniciar()
        self._game_error = ""
        self.changed.emit()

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
                save(path, text)
            except OSError:
                self.drawing.said.emit("No se ha podido guardar ahí")
                return
            self.drawing.said.emit("Pines guardados")

    def _practice_view(self, state: DE2.EstadoPlacaDE2) -> dict:
        def led_row(bits: int, size: int, used_count: int) -> list[dict]:
            return [{"n": i, "used": i < used_count, "level": (bits >> i) & 1, "who": ""} for i in reversed(range(size))]
        red_used = 18 if self._mode == "p0" else 4 if self._mode == "calc" else 0
        green_used = 4 if self._mode in ("p0", "calc") else 3 if self._mode == "p1" else 8
        groups = {
            "SW": [{"n": i, "used": self._mode == "p0", "level": (state.sw >> i) & 1, "who": ""} for i in reversed(range(L.SIZES["SW"]))],
            "KEY": [{"n": i, "used": False, "level": 1, "who": ""} for i in reversed(range(L.SIZES["KEY"]))],
            "LEDR": led_row(state.ledr, L.SIZES["LEDR"], red_used),
            "LEDG": led_row(state.ledg, L.SIZES["LEDG"], green_used),
        }
        used_hex = {0, 4, 6} if self._mode == "p0" else {0} if self._mode == "p1" else {0, 1}
        digits = []
        for k in reversed(range(8)):
            pat = state.hex_displays[k]
            bits = [(pat >> i) & 1 for i in range(7)]
            used = k in used_hex
            digits.append({"n": k, "used": used, "lit": [b == 0 for b in bits], "reads": L.digit(bits) if used else ""})
        dx = DE2.delta_abs(self._p1_xi, self._p1_xf)
        dy = DE2.delta_abs(self._p1_yi, self._p1_yf)
        a_ok, t_ok, mok = DE2.dcsr_ajedrez(dx, dy, self._p1_fitxa)
        return {
            "on": True, "ready": True, "mode": self._mode, "ports": [], "groups": groups, "digits": digits, "wrong": 0,
            "mine": False, "clocked": "",
            "p0": {"a": self._p0_a, "b": self._p0_b, "sel": self._p0_sel, "out": self._p0_b if self._p0_sel else self._p0_a},
            "p1": {"xi": self._p1_xi, "yi": self._p1_yi, "xf": self._p1_xf, "yf": self._p1_yf, "fitxa": self._p1_fitxa,
                   "dx": dx, "dy": dy, "a_ok": a_ok, "t_ok": t_ok, "mok": mok},
            "calc": {"state": self._calc.estado, "a": self._calc.reg_a, "b": self._calc.reg_b, "result": self._calc.resultado, "showing": self._calc.mostrando_resultado},
            "game": {"hint": self._game.indicacion, "guess": self._game.intento, "error": self._game_error},
        }

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if not self._on:
            return {"on": False, "ready": False, "mode": self._mode, "ports": [], "groups": {}, "digits": [], "wrong": 0}
        if self._mode == "p0":
            sw = (self._p0_a << 14) | (self._p0_b << 10) | self._p0_sel
            return self._practice_view(DE2.practica0_mux4_bcd(sw))
        if self._mode == "p1":
            dx = DE2.delta_abs(self._p1_xi, self._p1_xf)
            dy = DE2.delta_abs(self._p1_yi, self._p1_yf)
            a_ok, t_ok, mok = DE2.dcsr_ajedrez(dx, dy, self._p1_fitxa)
            hexs = [DE2.HEX_APAGADO] * 8
            hexs[0] = DE2.bcd_a_7seg_activo_bajo(mok)
            return self._practice_view(DE2.EstadoPlacaDE2(ledg=(a_ok << 2) | (t_ok << 1) | mok, hex_displays=tuple(hexs)))
        if self._mode == "calc":
            return self._practice_view(self._calc.estado_placa())
        if self._mode == "game":
            return self._practice_view(self._game_state)
        b = self.drawing.board
        if self._seen is None:
            return {"on": self._on, "ready": False, "mode": self._mode, "ports": [], "groups": {}, "digits": [], "wrong": 0}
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
        return {"on": True, "ready": bool(x.ports), "mode": "circuit", "ports": [{"name": p.name, "about": ("salida" if p.out else "reloj o borrado" if p.clock else "entrada") + (f", {p.width} bits" if p.width > 1 else ""), "place": self._places.get(p.name, ""), "wrong": x.wrong.get(p.name, "")} for p in x.ports], "groups": groups, "digits": digits, "wrong": len(x.wrong),
                "mine": bool(self._mine), "clocked": f"{', '.join(clocked)}: con el reloj de la placa cambia 50 millones de veces por segundo, y aquí no se mueve." if clocked else ""}


__all__ = ["LogicBoardBridge"]
