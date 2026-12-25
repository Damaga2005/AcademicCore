# SPDX-License-Identifier: MIT
"""Control, «Variables de estado» (``statelab``: en QML «states» es de todo Item). Los números son de ``application.control_states``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import control_states as C

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

PLOTS = (("out", "Salida"), ("states", "Estados"), ("drive", "Entrada"), ("plane", "Plano de fases"), ("error", "Error del observador"))
ABOUT = {
    "out": "La salida cuando la referencia (o la entrada, si no hay realimentación) salta de 0 a 1.",
    "states": "Cada variable de estado ante ese mismo escalón.",
    "drive": "Lo que se le pide a la planta. Con polos más rápidos, este pico crece.",
    "plane": "x₂ frente a x₁, sin referencia, saliendo de seis puntos distintos.",
    "error": "Lo que se equivoca el observador si empieza fallando en 1 en cada estado. No depende de la entrada.",
}
_AXES = {"out": ("t", "s", "Salida"), "states": ("t", "s", "Estados"), "drive": ("t", "s", "Entrada"), "error": ("t", "s", "Error"), "plane": ("x₁", "", "x₂")}


class StatesBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/control/states"

    def __init__(self, nav, parent=None) -> None:
        _id, _title, self._mode, texts = C.EXAMPLES[0]
        self._texts, self._plot = dict(texts), "out"
        self._found = C.Study()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {k: str(v)[:C.LONGEST + 1] for k, v in d["texts"].items() if C.known(k)}
        if d["mode"] in dict(C.MODES):
            self._mode, self._texts = d["mode"], texts

    def _job(self) -> tuple:
        texts = dict(self._texts)
        return (self._mode, json.dumps(texts, sort_keys=True)), C.study, self._mode, texts

    def _put(self, found: C.Study) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    def _save(self) -> None:
        self._keep({"mode": self._mode, "texts": self._texts})
        self._again()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode != self._mode and mode in dict(C.MODES):
            self._mode = mode
            self._save()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if C.known(name):
            self._texts[name] = text.strip()
            self._save()

    def study(self, matrices: dict[str, str]) -> None:
        """Otra pantalla deja aquí A, B, C y D."""
        self._mode, self._texts = "abcd", dict(matrices) | {"way": "none"}
        self._save()

    @Slot(str)
    def example(self, name: str) -> None:
        for key, _title, mode, texts in C.EXAMPLES:
            if key == name:
                self._mode, self._texts = mode, dict(texts)
                self._save()

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Property("QVariant", constant=True)
    def modes(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in C.MODES]

    @Property("QVariant", constant=True)
    def ways(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in C.WAYS]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, texts = self._found, self._texts
        now = next((k for k, _t, m, given in C.EXAMPLES if m == self._mode and {a: b for a, b in texts.items() if b != C.usual(a)} == {a: b for a, b in given.items() if b != C.usual(a)}), "")
        way = C.way_of(texts)
        parts = [("El sistema", f.facts), ("La realimentación", f.design), ("El observador", f.observer)]
        return {"mode": self._mode, "way": way, "about": C.ABOUT[way], "error": self._message or f.error, "ready": bool(f.plots), "model": f.model, "kpi": f.kpi, "notes": f.notes, "checks": f.checks,
                "parts": [{"title": t, "rows": rows} for t, rows in parts if rows], "forms": f.forms, "sampled": bool(f.forms and texts.get("ts")), "example": now, "examples": [{"id": k, "text": t} for k, t, _m, _d in C.EXAMPLES],
                "plots": [{"id": k, "text": t} for k, t in PLOTS if k in f.plots], "plot": self._shown(), "plotAbout": ABOUT[self._shown()],
                "fields": [{"name": n, "symbol": s, "unit": u, "note": w, "value": texts.get(n, v), "needed": bool(v), "usual": "", "kind": "text", "options": [], "wide": n in ("g", "a", "poles", "see", "ts")} for n, s, u, w, v in C.fields(self._mode, texts)]}

    def _shown(self) -> str:
        return self._plot if self._plot in self._found.plots else "out"

    @Property("QVariant", notify=figured)
    def figure(self):
        plot = self._shown()
        lines = self._found.plots.get(plot)
        if not lines:
            return None
        x, unit, y = _AXES[plot]
        xs, ys = [v for c in lines for v in c.x], [v for c in lines for v in c.y]
        left, right = min(xs), max(xs)
        if plot == "plane":
            left, right = limites_redondos([left, right])
        lo, hi = limites_redondos([min([*ys, Decimal(0)]), max(ys)] if plot == "out" else [min(ys), max(ys)])
        curves = []
        for i, c in enumerate(lines):
            if c.role == "final":
                color, style = "tertiary", "discontinua"
            else:
                color, style = f"series{int(c.role[1:]) if c.role[0] == 'x' else 0}", "continua"
            curves.append(Curva("" if c.role == "path" else c.name, tuple(zip(c.x, c.y, strict=True)), estilo=style, color=color))
        return Ejes(x, y, unidad_x=unit, x_min=left, x_max=right, y_min=lo, y_max=hi), tuple(curves), (), ()


__all__ = ["PLOTS", "StatesBridge"]
