# SPDX-License-Identifier: MIT
"""Los puentes de «Lógica digital»: en qué parte se está (``logic``) y sus calculadoras (``logickit``).

``logickit`` se maneja igual que ``kit``, para que las dos usen las mismas piezas de pantalla."""

from __future__ import annotations

import json
from decimal import Decimal
from fractions import Fraction

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import logic_calcs as L

from . import state_store
from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

ROUTE = "engineering/digital-logic"
_KEY = "digital/place"
_LOOK = {"main": ("series0", "continua"), "ref": ("series1", "discontinua")}


_SHORT = {"table": "Tabla", "cmos": "CMOS", "photo": "Foto", "calcs": "Cálculos", "more": "Más"}  # con poco ancho


class LogicPlaceBridge(QObject):
    changed = Signal()

    PLACES = (("table", "Tabla de verdad → circuito"), ("draw", "Logigrama"), ("waves", "Cronogramas"), ("states", "Estados"), ("times", "Tiempos"), ("async", "Asíncronos"), ("cmos", "Transistores"), ("photo", "Desde una foto"), ("calcs", "Calculadoras"), ("more", "Más cálculos"))

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        saved = str(state_store.shell_settings().value(_KEY, ""))
        self._place = saved if saved in dict(self.PLACES) else self.PLACES[0][0]

    @Slot(str)
    def go(self, place: str) -> None:
        if place in dict(self.PLACES) and place != self._place:
            self._place = place
            state_store.shell_settings().setValue(_KEY, place)
            self.changed.emit()

    @Property("QVariant", constant=True)
    def places(self) -> list[dict]:
        return [{"id": i, "text": t, "short": _SHORT.get(i, t)} for i, t in self.PLACES]

    @Property(str, notify=changed)
    def place(self) -> str:
        return self._place


class LogicCalcsBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/calcs"

    def __init__(self, nav, place: LogicPlaceBridge, table, parent=None) -> None:
        self.place, self.table = place, table
        self._tool = L.GROUPS[0][1][0]
        self._texts: dict[str, dict[str, str]] = {}
        self._query, self._groups = "", L.groups()
        self._result, self._follow, self._for = L.Result(), [], ""
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {t: {str(k): str(v) for k, v in x.items()} for t, x in d["texts"].items() if t in L.CALCS}
        if d["tool"] in L.CALCS:
            self._tool, self._texts = d["tool"], texts

    def _written(self) -> dict[str, str]:
        return self._texts.get(self._tool, {})

    @staticmethod
    def _figure_out(tool: str, texts: dict) -> tuple[L.Result, list[dict]]:
        result = L.run(tool, texts)
        return result, [] if result.error else L.follow(tool, texts)

    def _job(self) -> tuple:
        texts = dict(self._written())
        return (self._tool, json.dumps(texts, sort_keys=True)), self._figure_out, self._tool, texts

    def _put(self, found) -> None:
        self._result, self._follow = found
        self._for = self._tool

    def _choose(self) -> None:
        self._keep({"tool": self._tool, "texts": self._texts})
        self._again()

    @Slot(str)
    def start(self, _area: str = "") -> None:
        self._open, self._query, self._groups = True, "", L.groups()
        self._again()

    @Slot(str)
    def search(self, text: str) -> None:
        self._query, self._groups = text, L.groups(text)
        self.changed.emit()

    @Slot(str)
    def pick(self, tool: str) -> None:
        if tool in L.CALCS and tool != self._tool:
            self._tool = tool
            self._choose()

    @Slot(str, str)
    def fill(self, tool: str, texts: str) -> None:
        """Una calculadora ya rellena, desde un enunciado: ``texts`` va en JSON."""
        if tool in L.CALCS:
            self._tool, self._texts[tool] = tool, {str(k): str(v) for k, v in json.loads(texts).items()}
            self._choose()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        self._texts.setdefault(self._tool, {})[name] = text.strip()
        self._choose()

    @Slot()
    def example(self) -> None:
        self._texts.pop(self._tool, None)
        self._choose()

    @Slot()
    def copy(self) -> None:
        if not self._result.error and self._for == self._tool:
            QGuiApplication.clipboard().setText(L.as_text(self._tool, self._written(), self._result))
            self.said.emit("Datos y resultado copiados")

    @Slot(int)
    def act(self, i: int) -> None:
        """Seguir con este resultado: en otra calculadora o en la tabla de verdad."""
        if self._for != self._tool or not 0 <= i < len(self.view["actions"]):
            return
        if i < len(self._follow):
            step = self._follow[i]
            self._tool = step["tool"]
            self._texts[self._tool] = dict(step["values"])
            self._choose()
            return
        self.table.go("study")
        self.table.write(self._result.expression)
        self.place.go("table")

    @Property("QVariant", notify=changed)
    def catalog(self) -> dict:
        return {"groups": self._groups, "query": self._query, "count": len(L.CALCS), "title": "Calculadoras digitales", "shelves": [], "shelf": ""}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        texts, usual, ready = self._written(), L.usual(self._tool), self._for == self._tool
        card = L.CALCS[self._tool]
        actions = [f["text"] for f in self._follow] + (["Llevar a la tabla de verdad"] if self._result.expression else []) if ready and not self._result.error else []
        return {"tool": self._tool, "title": str(card.titulo), "about": L.say(card.ayuda), "group": L.group_of(self._tool), "screen": "", "touched": any(v != usual.get(k, "") for k, v in texts.items()),
                "fields": L.form(self._tool, texts), "ready": ready, "actions": actions}

    @Property("QVariant", notify=changed)
    def result(self) -> dict:
        r = self._result
        return {"headline": r.headline, "values": r.values, "tables": r.tables, "sheets": r.sheets, "warnings": r.warnings, "missing": "", "unused": "", "formula": "", "steps": [{"title": s, "before": "", "after": "", "why": ""} for s in r.steps],
                "assumptions": [], "validity": "", "convention": "", "checked": r.checked, "verdict": r.verdict, "error": self._message or r.error}

    @Property("QVariant", notify=figured)
    def figure(self):
        r = self._result
        if not r.waves:
            return None
        dec = lambda v: Decimal(Fraction(v).numerator) / Decimal(Fraction(v).denominator)  # noqa: E731
        curves = [Curva(w["name"] if len(r.waves) > 1 else "", tuple((dec(x), dec(y)) for x, y in w["points"]), estilo=_LOOK[w["role"]][1], color=_LOOK[w["role"]][0]) for w in r.waves]
        xs, ys = ([p[k] for c in curves for p in c.puntos] for k in (0, 1))
        low, high = limites_redondos([Decimal(0), max(ys)])
        if not r.axes[3]:                               # niveles: que la señal no se pegue al marco
            low, high = min(ys) - Decimal("0.25"), max(ys) + Decimal("0.25")
        x, unit_x, y, unit_y = r.axes
        return Ejes(x, y, unidad_x=unit_x, unidad_izq=unit_y, x_min=min(xs), x_max=max(xs), y_min=low, y_max=high), tuple(curves)


__all__ = ["ROUTE", "LogicCalcsBridge", "LogicPlaceBridge"]
