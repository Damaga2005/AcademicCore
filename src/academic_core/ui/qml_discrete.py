# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Sistemas discretos» (``dsys``). Los números son de ``application.discrete_system``."""

from __future__ import annotations

import math
from decimal import Decimal

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import discrete_system as D

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved
from .qml_second_reading import SignalsReader

TIMES = (("h", "Impulso h[n]"), ("step", "Escalón s[n]"))
#: Por ``role``: color, trazo y, si son puntos, la marca.
_ROLES = {"h": ("series0", "puntos", "stem"), "step": ("series0", "puntos", "stem"), "x": ("tertiary", "puntos", "circle"), "y": ("series0", "puntos", "stem"), "steady": ("series0", "puntos", "stem"),
          "size": ("series0", "continua", ""), "phase": ("series1", "continua", ""), "delay": ("series2", "continua", ""), "circle": ("border_control", "continua", ""), "zero": ("series0", "puntos", "circle"), "pole": ("series3", "puntos", "cross")}
_LEFT = {"roots": "Im z", "h": "h[n]", "step": "s[n]", "out": "", "size": "|H(F)|", "db": "|H(F)| (dB)", "phase": "Fase (°)", "delay": "Muestras"}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


class DiscreteBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/system"

    def __init__(self, nav, parent=None) -> None:
        _id, _name, system, entry = D.EXAMPLES[0]
        self._texts = {"system": system, "entry": entry, "rate": ""}
        self._time, self._view = "h", "size"
        self._found = D.Study()
        super().__init__(nav, parent)
        self._second = SignalsReader(nav.core, self)
        self._second.opened.connect(nav.go)

    @Property(QObject, constant=True)
    def second(self) -> SignalsReader:
        return self._second

    @Slot(str)
    def askAi(self, text: str) -> None:  # noqa: N802
        self._second.ask(text)

    def _load(self, d: dict) -> None:
        self._texts = {k: str(d[k]) for k in self._texts}

    def _job(self) -> tuple:
        t = dict(self._texts)
        return tuple(t.values()), D.study, t["system"], t["entry"], t["rate"]

    def _put(self, found: D.Study) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name in self._texts and text.strip() != self._texts[name]:
            self._texts[name] = text.strip()
            self._keep(self._texts)
            self._again()

    @Slot(str)
    def example(self, name: str) -> None:
        for key, _title, system, entry in D.EXAMPLES:
            if key == name:
                self._texts |= {"system": system, "entry": entry}
                self._keep(self._texts)
                self._again()

    @Slot(str)
    def showTime(self, name: str) -> None:  # noqa: N802
        if name in dict(TIMES):
            self._time = name
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def showView(self, name: str) -> None:  # noqa: N802
        if name in dict(D.VIEWS):
            self._view = name
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code)

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts
        return {**t, "error": self._message or f.error, "ready": bool(f.plots), "kpi": f.kpi, "form": f.form, "formulas": [{"name": a, "text": b} for a, b in f.formulas], "properties": f.properties, "roots": f.roots,
                "region": f.region, "impulse": f.impulse, "frequency": f.frequency, "output": f.output, "outputError": f.output_error, "inverse": f.inverse, "notes": f.notes, "code": f.code,
                "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]), "time": self._time, "times": [{"id": k, "text": n} for k, n in TIMES], "view": self._view, "views": [{"id": k, "text": n} for k, n in D.VIEWS],
                "example": next((k for k, _n, s, e in D.EXAMPLES if (s, e) == (t["system"], t["entry"])), ""), "examples": [{"id": k, "text": n} for k, n, _s, _e in D.EXAMPLES]}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        """Qué marca lleva cada curva de puntos, por gráfica."""
        out = {name: {"marks": {i: _ROLES[c.role][2] for i, c in enumerate(self._found.plots.get(name, ())) if _ROLES[c.role][2]}} for name in ("roots", "h", "step", "out")}
        far = self._reach()
        out["roots"] |= {"equal": True, "texts": [[a + far / 10, b + far / 10, text] for a, b, text in self._found.marks.get("roots", ())]}   # cuántas veces
        return out | {"time": out[self._time]}

    @Property("QVariant", notify=figured)
    def roots(self):
        return self._figure("roots")

    @Property("QVariant", notify=figured)
    def times(self):
        return self._figure(self._time)

    @Property("QVariant", notify=figured)
    def response(self):
        return self._figure(self._view)

    @Property("QVariant", notify=figured)
    def output(self):
        return self._figure("out")

    def _reach(self) -> float:
        most = max((abs(v) for c in self._found.plots.get("roots", ()) for v in (*c.x, *c.y)), default=1.0)
        return 1.2 if most <= 1.1 else float(limites_redondos([Decimal(0), _dec(1.05 * most)])[1])

    def _figure(self, name: str):
        lines = self._found.plots.get(name)
        if not lines or not any(c.x for c in lines):
            return None
        xs, ys = [v for c in lines for v in c.x], [v for c in lines for v in c.y]
        left, right = min(xs), max(xs)
        hertz = bool(self._texts["rate"]) and name in dict(D.VIEWS)
        if name == "roots":
            reach = self._reach()
            box = {"x_min": _dec(-reach), "x_max": _dec(reach), "y_min": _dec(-reach), "y_max": _dec(reach)}
        else:
            if name in ("h", "step", "out"):
                left, ys = left - 1, [*ys, 0.0]
                grain = next(g for most, g in ((40, 4), (200, 20), (1000, 100), (10000, 1000), (math.inf, 10000)) if right - left < most)      # las cuatro marcas, en enteros
                right = left + math.ceil((right + 1 - left) / grain) * grain
            elif name in ("size", "delay"):                       # un polo casi encima no puede aplastar lo demás
                order = sorted(ys)
                ys = [0.0, *(v for v in ys if v <= 20 * max(order[len(order) // 2], 1e-12) or name == "delay")]
                if name == "delay":
                    ys = order[len(order) // 200:-(len(order) // 200) or None]
            if name in dict(D.VIEWS):
                left, right = 0.0, self._found.band
            lo, hi = limites_redondos([_dec(min(ys)), _dec(max(ys))])
            box = {"x_min": _dec(left), "x_max": _dec(right), "y_min": lo, "y_max": hi}
        curves = tuple(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)
        dots = tuple(Marcador(_dec(a), _dec(b), text) for a, b, text in (() if name == "roots" else self._found.marks.get(name, ())) if box["y_min"] <= _dec(b) <= box["y_max"])
        return Ejes("Re z" if name == "roots" else "n" if name in ("h", "step", "out") else "f" if hertz else "F (ciclos por muestra)", _LEFT[name], unidad_x="Hz" if hertz else "", **box), curves, (), dots


__all__ = ["DiscreteBridge"]
