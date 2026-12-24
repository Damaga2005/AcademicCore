# SPDX-License-Identifier: MIT
"""UI-12: el puente del diseñador de filtros (``filters``). Los números son de ``application.filter_design``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import filter_design as F

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved

PLOTS = (("gain", "Módulo"), ("band", "Banda de paso"), ("phase", "Fase"), ("delay", "Retardo de grupo"), ("step", "Escalón"), ("poles", "Polos y ceros"))
_ROLES = {"ideal": ("series0", "continua"), "built": ("series1", "discontinua"), "mask": ("series3", "continua"), "spread": ("series2", "punteada"), "phase": ("series0", "continua"),
          "delay": ("series0", "continua"), "step": ("series0", "continua"), "poles": ("series1", "puntos"), "zeros": ("series0", "puntos")}
#: Por gráfico: eje x, su unidad, eje y, la suya, y si x es logarítmico.
_AXES = {"gain": ("f", "Hz", "|H| (dB)", "", True), "band": ("f", "Hz", "|H| (dB)", "", True), "phase": ("f", "Hz", "∠H (°)", "", True), "delay": ("f", "Hz", "Retardo", "s", True), "step": ("t", "s", "Salida para 1 V", "V", False),
         "poles": ("Re(s) (rad/s)", "", "Im(s) (rad/s)", "", False)}


class FiltersBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/filters"

    def __init__(self, nav, bench, parent=None) -> None:
        self.bench = bench
        self._mode, self._texts, self._plot = F.MODES[0][0], {}, "gain"
        self._want = ""                                                    # compare o batch: lo que se ha pedido aparte
        self._found, self._rows, self._batch = F.Design(), [], F.Batch()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {m: {k: str(v) for k, v in t.items() if k in F.usual(m)} for m, t in d["texts"].items() if m in F.FIELDS}
        if d["mode"] in F.FIELDS:
            self._mode, self._texts = d["mode"], texts

    def _job(self) -> tuple:
        texts = dict(self._texts.get(self._mode, {}))
        work = {"compare": F.compare, "batch": F.batch}.get(self._want, F.design)
        return (self._mode, json.dumps(texts, sort_keys=True), self._want), work, self._mode, texts

    def _put(self, found) -> None:
        self._want = ""
        if isinstance(found, F.Design):
            self._found = found
        elif isinstance(found, F.Batch):
            self._batch = found
            self._plot = "gain"
        else:
            self._rows = found

    def _failed(self, exc) -> None:
        self._want = ""
        super()._failed(exc)

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    def _save(self) -> None:
        """Otros datos: lo pedido aparte ya no vale."""
        self._want, self._rows, self._batch = "", [], F.Batch()
        self._keep({"mode": self._mode, "texts": self._texts})
        self._again()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode != self._mode and mode in F.FIELDS:
            self._mode, self._found = mode, F.Design(mode)
            self._save()
            self.figured.emit()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name in F.usual(self._mode):
            self._texts.setdefault(self._mode, {})[name] = text.strip()
            self._save()

    @Slot()
    def reset(self) -> None:
        self._texts.pop(self._mode, None)
        self._save()

    @Slot(str)
    def ask(self, what: str) -> None:
        """``compare``: las otras aproximaciones. ``batch``: una tirada con tolerancias."""
        if what in ("compare", "batch") and not self._found.error:
            self._want = what
            self._again()

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Property("QVariant", constant=True)
    def modes(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in F.MODES]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        texts, f, usual = self._texts.get(self._mode, {}), self._found, F.usual(self._mode)
        plots = [{"id": k, "text": t} for k, t in PLOTS if self._has(k)]
        good = [c for c in f.checks if c["ok"]]
        kind = texts.get("tipo", usual["tipo"])
        return {"mode": self._mode, "kind": kind, "kinds": [{"id": k, "text": t} for k, t in F.KINDS], "about": F.ABOUT.get(kind, ""), "kpi": f.kpi, "notes": f.notes, "tips": f.tips, "error": self._message or f.error, "ready": bool(f.plots), "stages": f.stages,
                "meets": [[m["name"], m["passband"], m["peak"], m["stopband"], "sí" if m["ok"] else "no"] for m in f.meets], "fits": bool(f.meets) and all(m["ok"] for m in f.meets),
                "checks": f.checks, "passed": len(good), "touched": any(v != usual[k] for k, v in texts.items()), "circuit": f.netlist != "", "working": self._want,
                "plots": plots, "plot": self._shown(), "compared": [[r["name"], r["order"], r["stages"], r["q"], r["gbw"], r["stopband"], r["overshoot"], r["settling"]] for r in self._rows],
                "misfits": [f"{r['name']}: {r['note']}" for r in self._rows if r["note"]], "batch": {"kpi": self._batch.kpi, "note": self._batch.note, "error": self._batch.error},
                "fields": [{"name": n, "symbol": s, "unit": u, "note": w, "value": texts.get(n, v), "needed": bool(v), "usual": "", "kind": "choice" if n in F.OPTIONS else "text",
                            "options": [{"id": k, "text": t} for k, t in F.OPTIONS.get(n, ())]} for n, s, u, w, v in F.FIELDS[self._mode]]}

    def _shown(self) -> str:
        return self._plot if self._has(self._plot) else "gain"

    def _has(self, plot: str) -> bool:
        return plot in self._found.plots or plot == "band" and any(c.role == "mask" for c in self._found.plots.get("gain", ()))

    @Property("QVariant", notify=figured)
    def figure(self):
        f, plot = self._found, self._shown()
        level = plot in ("gain", "band")
        lines = list(f.plots.get("gain" if level else plot, ()))
        if not lines:
            return None
        if level:
            lines += self._batch.band
        x, unit_x, y, unit_y, log = _AXES[plot]
        ys = [v for c in lines for v in c.y]
        xs = [v for c in lines for v in c.x]
        span = {"x_min": min(xs), "x_max": max(xs)}
        asked = [c for c in lines if c.role == "mask"]
        if plot == "band":                                                 # el rizado, que en la otra no se ve
            top = max(c.y[0] for c in asked)
            passed = [c for c in asked if c.y[0] == top]
            lo, hi = limites_redondos([top * 2, -top / 2])
            span = {"x_min": min(c.x[0] for c in passed), "x_max": max(c.x[1] for c in passed)}
        elif plot == "gain":
            lo, hi = limites_redondos([max(min(ys), (min(c.y[0] for c in asked) if asked else Decimal(-10)) - 30), max(ys)])
        else:
            lo, hi = limites_redondos(ys)
        if plot == "poles":                                                # el eje imaginario, siempre a la vista
            left, right = limites_redondos([*xs, -min(xs) / 10])
            span = {"x_min": left, "x_max": right}
        curves = tuple(Curva(c.name, tuple((a, max(lo, min(hi, b))) for a, b in zip(c.x, c.y, strict=True) if span["x_min"] <= a <= span["x_max"]), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)
        marks = tuple(Marcador(a, b, text) for a, b, text in f.marks if lo <= b <= hi and span["x_min"] <= a <= span["x_max"]) if level else ()
        return Ejes(x, y, unidad_x=unit_x, unidad_izq=unit_y, x_log=log, y_min=lo, y_max=hi, **span), curves, (), marks

    @Slot()
    def toBench(self) -> None:  # noqa: N802
        """El circuito en Resolver, con las piezas que se montarían."""
        if self._found.netlist:
            self.bench.setText(self._found.netlist)
            self.nav.go("engineering/circuits")


__all__ = ["FiltersBridge"]
