# SPDX-License-Identifier: MIT
"""UI-12: el puente de la carta de Smith (``smith``). Los números son de ``application.smith_bench``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import smith_bench as B

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved

ABOUT = {
    "smith": "El borde es |Γ| = 1. Los círculos son de r constante y los arcos, de x: lo inductivo, arriba. Dentro del círculo de guiones la ROE es la admitida o mejor.",
    "swr": "Cada red, con la carga y la línea cambiando con la frecuencia. Bajo la línea de guiones, la ROE es la admitida o mejor.",
    "loss": "Lo mismo en dB, como lo enseña el analizador de redes, pero hacia arriba es mejor.",
    "wave": "Módulo a lo largo de la línea, contando desde la carga, con 1 V de onda incidente en ella. Entre dos máximos hay media longitud de onda.",
}
_ROLES = {"grid": ("hairline", "continua"), "axis": ("border_control", "continua"), "limit": ("secondary", "discontinua"), "swr": ("series1", "punteada"), "line": ("series1", "continua"), "match": ("series0", "continua"),
          "other": ("border_control", "continua"), "bare": ("series3", "punteada"), "voltage": ("series0", "continua"), "current": ("series1", "discontinua")}
_AXES = {"swr": ("f", "Hz", "ROE"), "loss": ("f", "Hz", "Pérdidas de retorno (dB)"), "wave": ("Distancia a la carga", "m", "V"), "smith": ("", "", "")}
_KEYS = {f[0] for f in B.FIELDS} | {"way", "family", "series", "reactive", "pick"}


class SmithBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/smith"

    def __init__(self, nav, bench, parent=None) -> None:
        self.bench = bench
        self._texts: dict[str, str] = {}
        self._plot = "smith"
        self._found = B.Bench()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        self._texts = {k: str(v) for k, v in d["texts"].items() if k in _KEYS}

    def _job(self) -> tuple:
        texts = dict(self._texts)
        return (json.dumps(texts, sort_keys=True),), B.study, texts

    def _put(self, found: B.Bench) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    def _save(self) -> None:
        self._keep({"texts": self._texts})
        self._again()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name not in _KEYS:
            return
        self._texts[name] = {"True": "1", "False": "0"}.get(text, text.strip()) if name == "reactive" else text.strip()
        if name != "pick":                                                 # otra carga, otras redes: se vuelve a la de más banda
            self._texts.pop("pick", None)
        self._save()

    @Slot(str)
    def example(self, name: str) -> None:
        """Cambia de caso. Lo que no dice el ejemplo vuelve a su valor de partida."""
        for key, _title, texts in B.EXAMPLES:
            if key == name:
                self._texts = dict(texts)
                self._save()

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(B.PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def toBench(self) -> None:  # noqa: N802
        """El generador, la red elegida y la carga, en Resolver."""
        if self._found.netlist:
            self.bench.setText(self._found.netlist)
            self.nav.go("engineering/circuits")

    def _shown(self) -> str:
        return self._plot if self._plot in self._found.plots else "smith"

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, texts = self._found, B.USUAL | {k: v for k, v in self._texts.items() if v}

        def rows(pairs) -> list[dict]:
            return [{"id": k, "text": t} for k, t in pairs]

        def field(name: str, symbol: str, unit: str, note: str, usual: str) -> dict:
            return {"name": name, "symbol": symbol, "unit": unit, "note": note, "value": texts[name], "needed": True, "usual": usual, "kind": "text", "options": [], "wide": name == "load"}
        now = next((k for k, _t, given in B.EXAMPLES if {a: b for a, b in texts.items() if a != "pick"} == B.USUAL | given), "")
        return {"error": self._message or f.error, "ready": bool(f.plots), "kpi": f.kpi, "notes": f.notes, "why": f.why, "checked": f.checked, "steps": f.steps, "pieces": f.pieces, "solutions": f.solutions, "circuit": f.netlist != "",
                "plots": rows((k, t) for k, t in B.PLOTS if k in f.plots), "plot": self._shown(), "about": ABOUT[self._shown()], "ways": rows(B.WAYS), "way": texts["way"], "families": rows(B.FAMILIES), "family": texts["family"],
                "series": rows(B.SERIES), "serie": texts["series"], "reactive": texts["reactive"] == "1", "example": now, "examples": rows((k, t) for k, t, _d in B.EXAMPLES),
                "fields": [field(*x) for x in B.FIELDS]}

    @Property("QVariant", notify=figured)
    def options(self) -> dict:
        return {"equal": True, "axes": False, "texts": [list(map(str, p)) for p in B.chart_labels()]} if self._shown() == "smith" else {}

    @Property("QVariant", notify=figured)
    def figure(self):
        plot = self._shown()
        lines = self._found.plots.get(plot)
        if not lines:
            return None
        curves = tuple(Curva(c.name, tuple(zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)
        x, unit, y = _AXES[plot]
        marks = tuple(Marcador(a, b, text) for a, b, text in self._found.marks.get(plot, ()))
        if plot == "smith":
            return Ejes(x, y), curves, (), marks
        ys = [v for c in lines for v in c.y]
        lo, hi = limites_redondos([Decimal(1) if plot == "swr" else Decimal(0), max(ys)])
        return Ejes(x, y, unidad_x=unit, x_min=min(lines[0].x), x_max=max(lines[0].x), y_min=lo, y_max=hi), curves, (), marks


__all__ = ["SmithBridge"]
