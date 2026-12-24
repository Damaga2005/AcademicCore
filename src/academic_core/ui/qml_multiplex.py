# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Muestreo, modulación y FDM» (``mux``). Las cuentas son de ``multiplex_study`` y ``sampling_study``."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from academic_core.application import listen
from academic_core.application import multiplex_study as M
from academic_core.application import sampling_study as S

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved
from .sound import Player

MODES = (("many", "Varias señales"), ("tones", "Tonos"), ("band", "Una banda"), ("turns", "Por turnos (TDM)"))
#: Cada señal, un color y un trazo; el 3 es el de lo que se pisa.
_CHANNELS = (("series0", "continua"), ("series1", "continua"), ("series2", "continua"), ("series4", "continua"), ("series5", "continua"), ("series0", "discontinua"))
_ROLES = {"x": ("series0", "continua"), "y": ("series1", "continua"), "h": ("series1", "continua"), "clash": ("series3", "continua"), "dft": ("series0", "continua"), "here": ("series4", "puntos")}
_PLOTS = {"bands": "F", "dft": "k", "time": "t", "lines": "f", "band": "f", "frame": "t"}
_FIELDS = {
    "many": ("fm", "guard", "cut", "tones", "N", "L", "unit"),
    "tones": ("text", "fm", "unit", "dac"),
    "band": ("lo", "hi", "fm", "unit", "dac"),
    "turns": ("count", "B", "fm", "bits", "extra", "unit"),
}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


def _first() -> dict[str, dict[str, str]]:
    e, t, b = M.EXAMPLES[0], S.TONES[0], S.BANDS[0]
    return {"many": dict(zip(_FIELDS["many"], e[3:], strict=True)), "tones": {"text": t[2], "fm": t[3], "unit": t[4], "dac": "ideal"},
            "band": {"lo": b[2], "hi": b[3], "fm": b[4], "unit": b[5], "dac": "ideal"}, "turns": {"count": "30", "B": "4", "fm": "8", "bits": "8", "extra": "2", "unit": "kHz"}}


class MultiplexBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/multiplex"

    def __init__(self, nav, parent=None) -> None:
        self._mode, self._texts = "many", _first()
        self._rows = [list(r) for r in M.EXAMPLES[0][2]]
        self._pick = 1
        self._found = M.Study()
        self._heard = ""
        super().__init__(nav, parent)
        self._player = Player(self)

    def _load(self, d: dict) -> None:
        texts = {m: {k: str(d["texts"][m][k]) for k in keys} for m, keys in _FIELDS.items()}
        rows = [[str(v) for v in r] for r in d["rows"]]
        if d["mode"] in _FIELDS and 0 < len(rows) <= M.B.MOST and all(len(r) == 4 and r[1] in M.B.KINDS for r in rows) and all(t["unit"] in M.UNITS for t in texts.values()):
            self._mode, self._texts, self._rows = d["mode"], texts, rows
            self._pick = min(max(0, int(d["pick"])), len(rows) - 1)

    def _job(self) -> tuple:
        t = dict(self._texts[self._mode])
        key = (self._mode, json.dumps([t, self._rows, self._pick]))
        if self._mode == "many":
            return key, M.study, tuple(tuple(r) for r in self._rows), *(t[k] for k in _FIELDS["many"]), self._pick
        fn = {"tones": S.tones, "band": S.band, "turns": S.turns}[self._mode]
        return key, fn, *(t[k] for k in _FIELDS[self._mode])

    def _put(self, found) -> None:
        self._found = found

    def _go(self) -> None:
        self._heard = ""
        self._keep({"mode": self._mode, "texts": self._texts, "rows": self._rows, "pick": self._pick})
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot()
    def leave(self) -> None:
        self._player.stop()
        super().leave()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode in _FIELDS and mode != self._mode:
            self._player.stop()
            self._mode, self._found = mode, M.Study()
            self.figured.emit()
            self._go()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        t = self._texts[self._mode]
        text = text.strip()
        if name in t and text != t[name] and (name != "unit" or text in M.UNITS):
            t[name] = text
            self._go()

    @Slot(int, int, str)
    def cell(self, row: int, column: int, text: str) -> None:
        """Una celda de la tabla de señales: ancho, modulación, portadora o nivel."""
        text = text.strip()
        if 0 <= row < len(self._rows) and 0 <= column < 4 and text != self._rows[row][column] and (column != 1 or text in M.B.KINDS):
            self._rows[row][column] = text
            self._go()

    @Slot()
    def add(self) -> None:
        if len(self._rows) < M.B.MOST:
            self._rows.append([self._rows[-1][0], "dsb", "", "1"])
            self._go()

    @Slot(int)
    def drop(self, row: int) -> None:
        if len(self._rows) > 1 and 0 <= row < len(self._rows):
            del self._rows[row]
            self._pick = min(self._pick, len(self._rows) - 1)
            self._go()

    @Slot(int)
    def recover(self, row: int) -> None:
        if 0 <= row < len(self._rows) and row != self._pick:
            self._pick = row
            self._go()

    def _examples(self) -> tuple:
        return {"many": M.EXAMPLES, "tones": S.TONES, "band": S.BANDS}.get(self._mode, ())

    @Slot(str)
    def example(self, name: str) -> None:
        e = next((e for e in self._examples() if e[0] == name), None)
        if e is None:
            return
        if self._mode == "many":
            self._rows, self._texts["many"] = [list(r) for r in e[2]], dict(zip(_FIELDS["many"], e[3:], strict=True))
            self._pick = min(1, len(self._rows) - 1)
        else:
            t = self._texts[self._mode]
            t |= dict(zip(_FIELDS[self._mode], e[2:], strict=False))
        self._go()

    def _now(self) -> str:
        t = self._texts[self._mode]
        for e in self._examples():
            if self._mode == "many":
                same = [list(r) for r in e[2]] == self._rows and tuple(t.values()) == tuple(e[3:])
            else:
                same = tuple(t[k] for k in _FIELDS[self._mode][:len(e) - 2]) == tuple(e[2:])
            if same:
                return e[0]
        return ""

    def _wav(self, which: str) -> bytes:
        pair = getattr(self._found, "sound", ((), ()))
        tones = pair[0 if which == "before" else 1]
        full = max((sum(a for a, _f, _p in side) for side in pair), default=0.0)
        return listen.render(tones, full)

    @Slot(str)
    def play(self, which: str) -> None:
        wav = self._wav(which)
        self._heard = "Ese sonido queda fuera de lo que se oye (20 Hz a 20 kHz)." if not wav else "" if self._player.play(wav) else "Este equipo no tiene salida de sonido. Puedes guardarlo como WAV."
        self.changed.emit()

    @Slot(str)
    def save(self, which: str) -> None:
        wav = self._wav(which)
        if not wav:
            self.play(which)
            return
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar el sonido", f"{'original' if which == 'before' else 'muestreada'}.wav", "Sonido (*.wav)")
        if path:
            try:
                Path(path).write_bytes(wav)
                self._heard = ""
            except OSError as e:
                self._heard = f"No se ha podido guardar: {e.strerror}."
            self.changed.emit()

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code)

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, many = self._found, self._mode == "many"
        t = self._texts[self._mode]
        sound = getattr(f, "sound", ((), ()))
        return {"mode": self._mode, "modes": [{"id": i, "text": n} for i, n in MODES], "texts": t, "units": [{"id": u, "text": u} for u in M.UNITS], "dacs": [{"id": i, "text": n} for i, n, _o in S.DACS],
                "rows": [{"name": f"x{M._sub(i)}", "width": r[0], "kind": r[1], "carrier": r[2], "level": r[3], "moved": r[1] in M.B.MOVED} for i, r in enumerate(self._rows)], "kinds": [{"id": i, "text": n} for i, n in M.KINDS],
                "full": len(self._rows) >= M.B.MOST, "pick": self._pick, "error": self._message or f.error, "ready": bool(f.kpi) and not f.error, "good": f.good, "kpi": f.kpi,
                "heads": ["Señal", "Portadora", "F", "Ocupa", "Puede ir de"] if many else getattr(f, "heads", []), "table": f.table, "steps": f.steps, "back": f.recover if many and hasattr(f, "recover") else getattr(f, "back", []),
                "lines": getattr(f, "tones", []), "linesError": getattr(f, "tone_error", ""), "notes": f.notes, "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]), "code": f.code,
                "sounds": bool(sound[0]), "heard": self._heard, "sameSound": sound[0] == sound[1], "time": M._time(t["unit"]), "sampled": bool(t["fm"]),
                "example": self._now(), "examples": [{"id": e[0], "text": e[1]} for e in self._examples()]}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        lines = self._found.plots.get("lines", ())
        return {"lines": {"marks": {i: ("stem", "circle")[i % 2] for i in range(len(lines))}}, "bands": {"marks": {i: "stem" for i, c in enumerate(self._found.plots.get("bands", ())) if c.role.startswith("line")}}, "time": {"marks": {2: "circle"}}}

    @Property("QVariant", notify=figured)
    def bands(self):
        return self._figure("bands") or self._figure("band") or self._figure("frame")

    @Property("QVariant", notify=figured)
    def dft(self):
        return self._figure("dft")

    @Property("QVariant", notify=figured)
    def time(self):
        return self._figure("time")

    @Property("QVariant", notify=figured)
    def lines(self):
        return self._figure("lines")

    def _figure(self, name: str):
        lines = [c for c in self._found.plots.get(name, ()) if c.x]
        if not lines:
            return None
        t = self._texts[self._mode]
        xs, ys = [v for c in lines for v in c.x], [0.0, *(v for c in lines for v in c.y)]
        if min(ys) == max(ys):
            ys.append(1.0)
        room = 0.05 * (max(ys) - min(ys))
        lo, hi = limites_redondos([_dec(min(ys) - (room if min(ys) < 0 else 0)), _dec(max(ys) + (room if max(ys) > 0 else 0))])
        left, right = min(xs), max(xs)
        if name == "bands" and t["fm"]:
            left, right = -0.5, 0.5
        elif name == "band":
            right = float(S.number(t["fm"], "")) / 2
            left = -right
        elif name == "frame":
            left, right = 0.0, 3 * float(1 / (S.number(t["fm"], "") or 2 * S.number(t["B"], "")))
        elif name == "bands":
            right = max(abs(left), abs(right))
            left = -right
        elif name == "lines":
            left, right = 0.0, float(limites_redondos([_dec(0), _dec(1.02 * right)])[1])
        if left == right:
            left, right = left - 1, right + 1
        curves = []
        for c in lines:
            color, dash = _CHANNELS[int(c.role[4:])] if c.role.startswith("band") else (_CHANNELS[int(c.role[4:])][0], "puntos") if c.role.startswith("line") else _ROLES[c.role]
            if name == "lines":
                dash = "puntos"
            curves.append(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=dash, color=color))
        unit = t["unit"]
        axis = {"F": "F", "k": "k", "t": f"t ({M._time(unit)})", "f": f"f ({unit})"}[_PLOTS[name]]
        if name == "bands" and not t["fm"]:
            axis = f"f ({unit})"
        return Ejes(axis, "", x_min=_dec(left), x_max=_dec(right), y_min=lo, y_max=hi), tuple(curves), ()


__all__ = ["MODES", "MultiplexBridge"]
