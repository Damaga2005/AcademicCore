# SPDX-License-Identifier: MIT
"""UI-12: el puente del presupuesto de incertidumbre (``gum``). Los números son de ``application.uncertainty_budget``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import uncertainty_budget as U

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

_WIDE = {"obs", "spec", "eq", "corr"}
_FIRST = ("name", "unit", "obs", "res", "spec")                            # lo demás, plegado


class BudgetBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/measurement"

    def __init__(self, nav, parent=None) -> None:
        self._take(U.EXAMPLES[0])
        self._found = U.Budget()
        super().__init__(nav, parent)

    def _take(self, example: tuple) -> None:
        self._top, self._rows = dict(example[2]), [dict(r) for r in example[3]]

    def _load(self, d: dict) -> None:
        top = {k: str(v) for k, v in d["top"].items() if k in {t[0] for t in U.TOP}}
        rows = [{k: str(v) for k, v in r.items() if k in U.KEYS} for r in d["rows"]]
        if 0 < len(rows) <= U.MAX_ROWS:
            self._top, self._rows = top, rows

    def _job(self) -> tuple:
        top, rows = dict(self._top), [dict(r) for r in self._rows]
        return (json.dumps([top, rows], sort_keys=True),), U.study, top, rows

    def _put(self, found: U.Budget) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    def _save(self) -> None:
        self._keep({"top": self._top, "rows": self._rows})
        self._again()

    @Slot(str, str)
    def putTop(self, name: str, text: str) -> None:  # noqa: N802
        if name in {t[0] for t in U.TOP}:
            self._top[name] = {"True": "1", "False": ""}.get(text, text.strip()) if name == "together" else text.strip()
            self._save()

    @Slot(int, str, str)
    def put(self, row: int, name: str, text: str) -> None:
        if 0 <= row < len(self._rows) and name in U.KEYS:
            self._rows[row][name] = text.strip()
            self._save()

    @Slot()
    def add(self) -> None:
        """Una magnitud más, con un nombre libre. Hasta que no esté en el modelo, la pantalla lo pide."""
        if len(self._rows) < U.MAX_ROWS:
            taken = {r.get("name") for r in self._rows}
            self._rows.append({"name": next(f"X{i}" for i in range(1, 99) if f"X{i}" not in taken), "obs": "1"})
            self._save()

    @Slot(int)
    def remove(self, row: int) -> None:
        if 0 <= row < len(self._rows) and len(self._rows) > 1:
            del self._rows[row]
            self._save()

    @Slot(str)
    def example(self, name: str) -> None:
        for e in U.EXAMPLES:
            if e[0] == name:
                self._take(e)
                self._save()

    @Slot()
    def copy(self) -> None:
        if self._found.csv:
            QGuiApplication.clipboard().setText(self._found.csv)
            self.said.emit("Presupuesto copiado: se pega en una hoja de cálculo")

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, top = self._found, self._top

        def full(d: dict) -> dict:
            return {k: x for k, x in d.items() if x}
        now = next((e[0] for e in U.EXAMPLES if full(top) == full(e[2]) and list(map(full, self._rows)) == list(map(full, e[3]))), "")

        def field(key: str, symbol: str, note: str, value: str, unit: str = "") -> dict:
            kind = "switch" if key == "together" else "choice" if key == "shape" else "text"
            return {"name": key, "symbol": symbol, "unit": unit, "note": note, "value": ("True" if value == "1" else "False") if kind == "switch" else value or ("rect" if kind == "choice" else ""), "needed": key in ("name", "obs", "eq", "y"),
                    "usual": {"k": "según ν", "nu": "∞", "kc": "2"}.get(key, ""), "kind": kind, "options": [{"id": s[0], "text": s[1]} for s in U.SHAPES] if kind == "choice" else [], "wide": key in _WIDE}
        rows = [{"title": r.get("name", ""), "first": [field(k, s, w, r.get(k, ""), r.get("unit", "") if k in ("obs", "res") else "") for k, s, w in U.ROW if k in _FIRST],
                 "rest": [field(k, s, w, r.get(k, ""), r.get("unit", "") if k in ("fs", "cert", "u") else "") for k, s, w in U.ROW if k not in _FIRST], "extra": any(r.get(k) for k, *_ in U.ROW if k not in _FIRST)} for r in self._rows]
        return {"error": self._message or f.error, "ready": bool(f.kpi), "said": f.said, "kpi": f.kpi, "table": [[r["name"], r["what"], r["type"], r["u"], r["nu"], r["c"], r["share"], f"{r['percent']:.1f} %".replace(".", ",")] for r in f.rows], "bars": [{"text": f"{r['name']} · {r['what'].lower()}", "part": r["percent"] / 100} for r in f.rows],
                "steps": f.steps, "notes": f.notes, "simulated": f.simulated, "verdict": f.verdict or {"ok": True, "text": "", "note": ""}, "rows": rows, "full": len(self._rows) >= U.MAX_ROWS, "example": now,
                "examples": [{"id": e[0], "text": e[1]} for e in U.EXAMPLES],
                "model": [field(k, s, w, top.get(k, d)) for want in ("y", "unit", "eq") for k, s, w, d in U.TOP if k == want], "more": [field(k, s, w, top.get(k, d), "%" if k == "p" else "") for k, s, w, d in U.TOP if k not in ("y", "eq", "unit")]}

    @Property("QVariant", notify=figured)
    def figure(self):
        """El sorteo, la campana que supone el GUM y los dos intervalos."""
        f = self._found
        if not f.bins:
            return None
        steps = tuple(p for a, b, h in f.bins for p in ((a, h), (b, h)))
        top = max(h for *_ab, h in (*f.bins, *(((0, x, y)) for x, y in f.bell)))
        _lo, high = limites_redondos([Decimal(0), top])

        def walls(pair, color, name):
            return tuple(Curva(name if i == 0 else "", ((x, Decimal(0)), (x, high)), estilo="discontinua", color=color) for i, x in enumerate(pair))
        lines = (Curva("sorteo", steps, color="series0"), Curva("campana del GUM", f.bell, color="series1"), *walls(f.marks[0], "series0", "intervalo del sorteo"), *walls(f.marks[1], "series1", "y ± U"))
        return Ejes(self._top.get("y") or "R", "densidad", unidad_x=f.unit, x_min=f.bins[0][0], x_max=f.bins[-1][1], y_min=Decimal(0), y_max=high), lines, (), ()


__all__ = ["BudgetBridge"]
