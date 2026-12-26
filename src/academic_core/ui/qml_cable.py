# SPDX-License-Identifier: MIT
"""El puente de «Elegir un cable» (``cable``). Los números son de ``application.cable_sizing``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import cable_sizing as C

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved

ABOUT = {"length": "La caída crece en proporción a la longitud. Con el siguiente grosor, la recta es más tumbada.",
         "section": "Doblar el cobre deja la caída en la mitad; en cables gruesos, menos, porque la reactancia no baja con la sección."}
_ROLES = {"chosen": ("series0", "continua"), "thinner": ("series1", "discontinua"), "thicker": ("series2", "punteada")}
_PICKS = (("system", "Línea", C.SYSTEMS), ("metal", "Conductor", C.MATERIALS), ("cover", "Aislante", C.COVERS), ("limit", "Para qué es", C.LIMITS), ("place", "Dónde va", C.PLACES), ("shape", "Cables", C.SHAPES))
_LONG = ("limit", "place", "shape")


class CableBridge(_Saved):
    changed = Signal()
    figured = Signal()
    placeChanged = Signal()
    KEY = "circuits/cable"

    def __init__(self, nav, parent=None) -> None:
        self._texts: dict[str, str] = dict(C.EXAMPLES[0][2])
        self._plot = "length"
        self._place = "converter"
        self._found = C.Bench()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        self._texts = {k: str(v) for k, v in d["texts"].items() if k in C.USUAL}

    def _job(self) -> tuple:
        texts = dict(self._texts)
        return (json.dumps(texts, sort_keys=True),), C.study, texts

    def _put(self, found: C.Bench) -> None:
        self._found = found

    @Slot(str)
    def go(self, place: str) -> None:
        """Qué parte de «Energía y tecnología» se ve: el convertidor o el cable."""
        if place != self._place and place in ("converter", "cable"):
            self._place = place
            self.placeChanged.emit()

    @Property(str, notify=placeChanged)
    def place(self) -> str:
        return self._place

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name in C.USUAL:
            self._texts[name] = text.strip()
            self._keep({"texts": self._texts})
            self._again()

    @Slot(str)
    def example(self, name: str) -> None:
        """Cambia de caso. Lo que no dice el ejemplo vuelve a su valor de partida."""
        for key, _title, texts in C.EXAMPLES:
            if key == name:
                self._texts = dict(texts)
                self._keep({"texts": self._texts})
                self._again()

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(C.PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, texts = self._found, C.usable(self._texts)
        blank = C.implied(texts)

        def pairs(rows) -> list[dict]:
            return [{"id": k, "text": t} for k, t in rows]

        def field(name: str, symbol: str, unit: str, note: str, usual: str) -> dict:
            return {"name": name, "symbol": symbol, "unit": unit, "note": note, "value": texts[name], "needed": usual != "", "usual": blank.get(name, usual), "kind": "text", "options": [], "wide": name in ("table", "gamma")}

        def pick(name: str, title: str, rows, wide: bool = False) -> dict:
            return {"name": name, "symbol": title, "unit": "", "note": "", "value": texts[name], "needed": True, "usual": "", "kind": "choice", "options": rows, "wide": wide}
        picks = [pick(k, title, pairs(rows), k in _LONG) for k, title, rows in _PICKS if k != "shape" or texts["place"] != "own"]
        fixes = [pick(k, title, [{"id": v, "text": f"{v.replace('.', ',')} {unit}".strip()} for v in values], True) for k, title, unit, values in C.corrections(texts)]
        now = next((k for k, _t, given in C.EXAMPLES if texts == C.USUAL | given), "")
        return {"error": self._message or f.error, "ready": bool(f.plots), "kpi": f.kpi, "section": f.section, "why": f.why, "rows": f.rows, "asked": f.asked, "steps": [{"title": t, "text": s} for t, s in f.steps], "notes": f.notes, "checked": f.checked,
                "plots": pairs(C.PLOTS), "plot": self._plot, "about": ABOUT[self._plot], "example": now, "examples": pairs((k, t) for k, t, _d in C.EXAMPLES), "picks": picks, "fixes": fixes,
                "main": [field(*x) for x in C.fields(texts, "main")], "own": [field(*x) for x in C.fields(texts, "own")], "line": [field(*x) for x in C.fields(texts, "line")], "fault": [field(*x) for x in C.fields(texts, "fault")]}

    @Property("QVariant", notify=figured)
    def figure(self):
        lines = self._found.plots.get(self._plot)
        if not lines:
            return None
        xs, top = [x for c in lines for x in c.x], self._found.limit
        ys = [y for c in lines for y in c.y]
        if self._plot == "length":                                  # el cable fino se saldría: basta con ver por dónde cruza
            ys = [min(y, 3 * top) for y in ys]
        lo, hi = limites_redondos([Decimal(0), max([*ys, top * Decimal("1.1")])])
        curves = [Curva(c.name, tuple(p for p in zip(c.x, c.y, strict=True) if p[1] <= hi), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines]
        curves.append(Curva("Lo que se admite", ((min(xs), top), (max(xs), top)), estilo="discontinua", color="border_control"))
        axes = Ejes("Longitud" if self._plot == "length" else "Sección", "Caída (%)", unidad_x="m" if self._plot == "length" else "mm²", x_min=min(xs), x_max=max(xs), y_min=lo, y_max=hi)
        return axes, tuple(curves), (), (Marcador(*self._found.marks[self._plot]),)


__all__ = ["CableBridge"]
