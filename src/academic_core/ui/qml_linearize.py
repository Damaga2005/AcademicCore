# SPDX-License-Identifier: MIT
"""Control, «Linealizar» (``linearize``). Los números son de ``application.control_linearize``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import control_linearize as C

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

PLOTS = (("out", "Salida"), ("states", "Estados"))


class LinearizeBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/control/linearize"

    def __init__(self, nav, loop, states, parent=None) -> None:
        self._loop, self._states = loop, states
        self._texts, self._plot = self._start(C.EXAMPLES[0]), "out"
        self._found = C.Study()
        super().__init__(nav, parent)

    @staticmethod
    def _start(example: tuple) -> dict[str, str]:
        return C.FIELDS | {"text": example[2], "point": example[3], "jump": example[4]}

    def _load(self, d: dict) -> None:
        self._texts = C.FIELDS | {k: str(v)[:C.LONGEST + 1] for k, v in d["texts"].items() if k in C.FIELDS}

    def _job(self) -> tuple:
        texts = dict(self._texts)
        return (json.dumps(texts, sort_keys=True),), C.study, texts

    def _put(self, found: C.Study) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._renew()

    def _renew(self) -> None:
        if self._texts["text"].strip():
            self._again()
            return
        self._found, self._message = C.Study(), ""
        self.changed.emit()
        self.figured.emit()

    def _change(self, **what: str) -> None:
        if any(self._texts[k] != v for k, v in what.items()):
            self._texts |= what
            self._keep({"texts": self._texts})
            self._renew()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        """Otro sistema u otro punto: el equilibrio que se había elegido ya no vale."""
        if name in C.FIELDS:
            self._change(**{name: text.strip()}, **({"pick": ""} if name in ("text", "point") else {}))

    @Slot(str)
    def example(self, name: str) -> None:
        for e in C.EXAMPLES:
            if e[0] == name:
                self._change(**self._start(e))

    @Slot()
    def blank(self) -> None:
        self._change(**C.FIELDS)

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def toStates(self) -> None:  # noqa: N802
        if self._found.matrices:
            self._states.study(self._found.matrices)
            self._loop.go("states")

    @Slot()
    def toLoop(self) -> None:  # noqa: N802
        if self._found.loop:
            self._loop.study_plant(self._found.loop, {"kind": "none"})

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts
        now = next((e[0] for e in C.EXAMPLES if all(self._start(e)[k] == t[k] for k in ("text", "point"))), "")
        return {"text": t["text"], "point": t["point"], "jump": t["jump"], "usual": f.jump, "drive": f.drive, "known": f.known, "error": self._message or f.error, "ready": bool(f.plots), "system": f.system,
                "rests": f.rests, "pick": f.pick, "steps": f.steps, "model": f.model, "kpi": f.kpi, "notes": f.notes, "checks": f.checks, "toLoop": bool(f.loop), "example": now,
                "examples": [{"id": e[0], "text": e[1]} for e in C.EXAMPLES], "plots": [{"id": k, "text": n} for k, n in PLOTS], "plot": self._plot,
                "about": "" if not f.plots else "Los estados del sistema de verdad, sin linealizar." if self._plot == "states" else
                f"La entrada {f.drive} salta {f.jump} desde el equilibrio." if f.drive else f"Se suelta a {f.jump} del equilibrio."}

    @Property("QVariant", notify=figured)
    def figure(self):
        lines = self._found.plots.get(self._plot)
        if not lines:
            return None
        ys = [v for c in lines for v in c.y]
        lo, hi = limites_redondos([min(ys), max(ys)])
        look = {"real": ("continua", "series0"), "linear": ("discontinua", "series1"), "rest": ("discontinua", "tertiary")}
        curves = tuple(Curva(c.name, tuple(zip(c.x, c.y, strict=True)), **dict(zip(("estilo", "color"), look.get(c.role) or ("continua", f"series{c.role[1:]}"), strict=True))) for c in lines)
        return Ejes("t", "Salida" if self._plot == "out" else "Estados", unidad_x="s", x_min=Decimal(0), x_max=max(v for c in lines for v in c.x), y_min=lo, y_max=hi), curves, (), ()


__all__ = ["PLOTS", "LinearizeBridge"]
