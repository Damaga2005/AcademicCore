# SPDX-License-Identifier: MIT
"""El puente de «Cuánto tarda» (``logicdelay``), en el logigrama: los tiempos de cada puerta y lo que tarda cada salida."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_delay as L
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/delay"


class LogicDelayBridge(QObject):
    changed = Signal()

    def __init__(self, drawing, parent=None) -> None:
        super().__init__(parent)
        self.drawing = drawing
        self._on, self._most, self._least = False, {}, {}
        self._seen: tuple | None = None
        self._kinds: tuple[str, ...] = ()
        self._got: L.Delay | None = None
        self._wrong = ""
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            most, least = ({str(k): str(v) for k, v in d[n].items()} for n in ("most", "least"))
            self._on, self._most, self._least = bool(d["on"]), most, least
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        drawing.changed.connect(self._look)

    def _look(self) -> None:
        if self._on:
            self.changed.emit()

    def _work(self) -> None:
        design = self.drawing.board.design
        key = (design.to_json(), tuple(self._most.items()), tuple(self._least.items()))
        if key == self._seen:
            return
        self._seen, self._got, self._wrong = key, None, ""
        try:
            self._kinds = L.kinds(design)
            self._got = L.study(design, self._most, self._least)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = failure(exc)

    def _renew(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"on": self._on, "most": self._most, "least": self._least}, ensure_ascii=False))
        self.changed.emit()

    @Slot(bool)
    def show(self, on: bool) -> None:
        if on != self._on:
            self._on = on
            self._renew()

    @Slot(str, bool, str)
    def put(self, kind: str, least: bool, text: str) -> None:
        if kind in L.NAMES:
            (self._least if least else self._most)[kind] = text.strip()
            self._renew()

    @Slot(int)
    def mark(self, i: int) -> None:
        """Marca en el dibujo el camino más largo de esa salida."""
        if self._got is not None and 0 <= i < len(self._got.outs):
            have = self.drawing.board.design.elements
            self.drawing.light([k for k in self._got.outs[i].path if k in have])

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if not self._on:
            return {"on": False, "kinds": [], "wrong": "", "rows": [], "notes": [], "steps": []}
        self._work()
        d = self._got
        out = {"on": True, "kinds": [{"id": k, "name": L.NAMES[k], "most": self._most.get(k, ""), "least": self._least.get(k, "")} for k in self._kinds], "wrong": self._wrong, "rows": [], "notes": [], "steps": []}
        if d is None:
            return out
        out["steps"] = list(d.steps)
        out["rows"] = [[o.name.replace("_", ""), L.say(o.slow), L.say(o.real) if o.real is not None else "—", L.say(o.fast) if o.fast is not None else "—"] for o in d.outs]
        names = " ".join(i.replace("_", "") for i in d.inputs)
        for o in d.outs:
            if o.real is not None and o.real < o.slow:
                out["notes"].append(f"{o.name.replace('_', '')}: el camino más largo no se recorre nunca con estos tiempos. " + (f"Lo peor es pasar de {names} = {o.change[0]} a {o.change[1]}: {L.say(o.real)} ns." if o.change else "Esa salida no cambia."))
        if any(o.real is None for o in d.outs):
            out["notes"].append("Hay demasiadas combinaciones para mirar si el camino más largo se recorre de verdad.")
        elif not out["notes"] and d.outs[0].change:
            o = d.outs[0]
            out["notes"].append(f"Se ve pasando de {names} = {o.change[0]} a {o.change[1]}: {o.name.replace('_', '')} acaba de cambiar a los {L.say(o.real)} ns.")
        return out


__all__ = ["LogicDelayBridge"]
