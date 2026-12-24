# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Leer una DFT» (``dft``). Las cuentas son de ``dft_study``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import dft_study as D

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

MODES = (("make", "Generarla"), ("read", "Leer una gráfica"), ("echo", "Un eco"))
_FIELDS = {
    "make": ("text", "window", "L", "N", "fm", "unit"),
    "read": ("N", "peaks", "zeros", "nth", "L", "window", "model", "tone", "fm", "unit"),
    "echo": ("N", "dk", "high", "low", "start", "kind", "fm", "unit"),
}
_WORK = {"make": D.make, "read": D.read, "echo": D.echo}
_CHOICES = {
    "unit": tuple((u, u) for u in D.UNITS),
    "window": tuple((i, n) for i, n, _w in D.WINDOWS),
    "model": tuple((i, n) for i, n, _k in D.MODELS),
    "start": (("max", "Máximo"), ("min", "Mínimo")),
    "kind": (("fir", "Un eco"), ("iir", "Realimentado")),
}
_ROLES = {"curve": ("series0", "continua"), "points": ("series4", "puntos"), "peaks": ("series0", "puntos"), "here": ("series3", "puntos"), "x": ("series0", "puntos")}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


def _first() -> dict[str, dict[str, str]]:
    return {"make": dict(zip(_FIELDS["make"], D.SIGNALS[0][2:], strict=True)), "read": dict(zip(_FIELDS["read"], D.READINGS[0][2:], strict=True)),
            "echo": dict(zip(_FIELDS["echo"], ("1000", "50", "1,5", "0,5", "max", "fir", "8", "kHz"), strict=True))}


class DftBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/dft"

    def __init__(self, nav, parent=None) -> None:
        self._mode, self._texts = "make", _first()
        self._found = D.Study()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {m: {k: str(d["texts"][m][k]) for k in keys} for m, keys in _FIELDS.items()}
        if d["mode"] in _FIELDS and all(v in dict(_CHOICES[k]) for t in texts.values() for k, v in t.items() if k in _CHOICES):
            self._mode, self._texts = d["mode"], texts

    def _job(self) -> tuple:
        t = self._texts[self._mode]
        return (self._mode, json.dumps(t)), _WORK[self._mode], *(t[k] for k in _FIELDS[self._mode])

    def _put(self, found) -> None:
        self._found = found

    def _go(self) -> None:
        self._keep({"mode": self._mode, "texts": self._texts})
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode in _FIELDS and mode != self._mode:
            self._mode, self._found = mode, D.Study()
            self.figured.emit()
            self._go()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        t = self._texts[self._mode]
        text = text.strip()
        if name in t and text != t[name] and (name not in _CHOICES or text in dict(_CHOICES[name])):
            t[name] = text
            self._go()

    def _examples(self) -> tuple:
        return {"make": D.SIGNALS, "read": D.READINGS}.get(self._mode, ())

    @Slot(str)
    def example(self, name: str) -> None:
        e = next((e for e in self._examples() if e[0] == name), None)
        if e is not None:
            self._texts[self._mode] = dict(zip(_FIELDS[self._mode], e[2:], strict=True))
            self._go()

    @Slot()
    def readIt(self) -> None:  # noqa: N802
        """Lleva los picos y el cero de la DFT calculada a la otra pestaña."""
        if self._mode == "make" and self._found.reading:
            self._texts["read"] = dict(zip(_FIELDS["read"], self._found.reading, strict=True))
            self.setMode("read")

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code)

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts[self._mode]
        return {"mode": self._mode, "modes": [{"id": i, "text": n} for i, n in MODES], "texts": t, "choices": {k: [{"id": i, "text": n} for i, n in rows] for k, rows in _CHOICES.items()},
                "error": self._message or f.error, "ready": bool(f.kpi) and not f.error, "kpi": f.kpi, "heads": f.heads, "table": f.table, "steps": f.steps, "values": f.values, "notes": f.notes,
                "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]), "code": f.code, "readable": bool(f.reading),
                "example": next((e[0] for e in self._examples() if tuple(t[k] for k in _FIELDS[self._mode]) == tuple(e[2:])), ""), "examples": [{"id": e[0], "text": e[1]} for e in self._examples()]}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        def of(name: str) -> dict:
            lines = self._found.plots.get(name, ())
            many = any(len(c.x) > 130 for c in lines if c.role != "curve")
            return {"marks": {i: "circle" if c.role == "here" or many else "stem" for i, c in enumerate(lines) if c.role != "curve"}}
        return {"dft": of("dft"), "signal": of("signal")}

    @Property("QVariant", notify=figured)
    def spectrum(self):
        return self._figure("dft", "k")

    @Property("QVariant", notify=figured)
    def signal(self):
        return self._figure("signal", "n")

    def _figure(self, name: str, axis: str):
        lines = [c for c in self._found.plots.get(name, ()) if c.x]
        if not lines:
            return None
        ys = [0.0, *(v for c in lines for v in c.y)]
        if min(ys) == max(ys):
            ys.append(1.0)
        room = 0.05 * (max(ys) - min(ys))
        lo, hi = limites_redondos([_dec(min(ys) - (room if min(ys) < 0 else 0)), _dec(max(ys) + (room if max(ys) > 0 else 0))])
        right = float(self._texts[self._mode]["N"] or self._texts[self._mode].get("L", "")) if name == "dft" else max(c.x[-1] for c in lines) + 1
        curves = tuple(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)
        return Ejes(axis, "", x_min=_dec(0), x_max=_dec(right), y_min=lo, y_max=hi), curves, ()


__all__ = ["MODES", "DftBridge"]
