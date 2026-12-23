# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Diseñar un filtro» (``spec``). Las cuentas son de ``application.filter_study``."""

from __future__ import annotations

import math
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import filter_study as F

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

_CHOICES = {"kind": F.KINDS, "method": F.METHODS, "bits": F.BITS}
#: Por ``role``: color, trazo y, si son puntos, la marca.
_ROLES = {"size": ("series0", "continua", ""), "rounded": ("series1", "discontinua", ""), "limit": ("series3", "discontinua", ""), "delay": ("series2", "continua", ""), "h": ("series0", "puntos", "stem"),
          "circle": ("border_control", "continua", ""), "zero": ("series0", "puntos", "circle"), "pole": ("series3", "puntos", "cross")}
_LEFT = {"db": "dB", "pass": "dB", "size": "|H|", "delay": "Muestras", "impulse": "h[n]"}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


class FilterDesignBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/filter"

    def __init__(self, nav, parent=None) -> None:
        self._texts = dict(zip(F.FIELDS, F.EXAMPLES[0][2:], strict=True))
        self._view, self._language = "db", "python"
        self._found = F.Study()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {k: str(d[k]) for k in F.FIELDS}
        if all(texts[k] in dict(rows) for k, rows in _CHOICES.items()):
            self._texts = texts

    def _job(self) -> tuple:
        t = dict(self._texts)
        return tuple(t.values()), F.study, *t.values()

    def _put(self, found: F.Study) -> None:
        self._found = found

    def _go(self) -> None:
        self._keep(self._texts)
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        text = text.strip()
        if name not in self._texts or text == self._texts[name] or name in _CHOICES and text not in dict(_CHOICES[name]):
            return
        self._texts[name] = text
        if name in ("method", "kind"):                                       # un orden escrito para otra técnica no dice nada
            self._texts["size"] = ""
        self._go()

    @Slot(str)
    def example(self, name: str) -> None:
        e = next((e for e in F.EXAMPLES if e[0] == name), None)
        if e is not None:
            self._texts = dict(zip(F.FIELDS, e[2:], strict=True))
            self._go()

    @Slot(str)
    def showView(self, name: str) -> None:  # noqa: N802
        if name in dict(F.VIEWS):
            self._view = name
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def showCode(self, name: str) -> None:  # noqa: N802
        if name in dict(F.CODES):
            self._language = name
            self.changed.emit()

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code[self._language])

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts
        double, iir = t["kind"] in ("bandpass", "bandstop"), t["method"] in F.FAMILIES
        return {"texts": t, "choices": {k: [{"id": i, "text": n} for i, n in rows] for k, rows in _CHOICES.items()}, "double": double, "iir": iir, "error": self._message or f.error, "ready": bool(f.plots), "kpi": f.kpi,
                "compare": f.compare, "steps": f.steps, "notes": f.notes, "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]), "heads": f.heads, "coefficients": f.coefficients, "bits": f.bits, "tones": f.tones,
                "code": f.code.get(self._language, ""), "language": self._language, "languages": [{"id": i, "text": n} for i, n in F.CODES], "view": self._view, "views": [{"id": i, "text": n} for i, n in F.VIEWS],
                "example": next((e[0] for e in F.EXAMPLES if tuple(t.values()) == tuple(e[2:])), ""), "examples": [{"id": e[0], "text": e[1]} for e in F.EXAMPLES]}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        out = {name: {"marks": {i: _ROLES[c.role][2] for i, c in enumerate(self._found.plots.get(key, ())) if _ROLES[c.role][2]}} for name, key in (("roots", "roots"), ("shown", self._view))}
        away = self._reach() / 12
        out["roots"] |= {"equal": True, "texts": [[x + away, y + away, str(n)] for x, y, n in self._found.times]}
        return out

    @Property("QVariant", notify=figured)
    def roots(self):
        lines = self._found.plots.get("roots")
        if not lines:
            return None
        r = _dec(self._reach())
        return Ejes("Re z", "Im z", x_min=-r, x_max=r, y_min=-r, y_max=r), self._curves(lines), ()

    @Property("QVariant", notify=figured)
    def shown(self):
        lines = self._found.plots.get(self._view)
        if not lines or not lines[0].x:
            return None
        ys = [v for c in lines for v in c.y]
        if self._view == "impulse":
            n = len(lines[0].x)
            grain = next(g for most, g in ((40, 4), (200, 20), (math.inf, 100)) if n < most)
            left, right = -1.0, math.ceil((n + 1) / grain) * grain - 1.0
            ys = [*ys, 0.0]
        else:
            left, right = self._found.zoom if self._view == "pass" else (0.0, self._found.band)
        if self._view in self._found.limits:
            lo, hi = map(_dec, self._found.limits[self._view])
        else:
            if self._view == "delay":                                        # un pico en un borde no puede aplastar lo demás
                ordered = sorted(ys)
                ys = [0.0, *ordered[len(ordered) // 200:-(len(ordered) // 200) or None]]
            if self._view == "size":
                ys = [0.0, *ys]
            lo, hi = limites_redondos([_dec(min(ys)), _dec(max(ys))])
        hertz = bool(self._texts["fm"])
        return Ejes("n" if self._view == "impulse" else "f" if hertz else "F (ciclos por muestra)", _LEFT[self._view], unidad_x="Hz" if hertz and self._view != "impulse" else "", x_min=_dec(left), x_max=_dec(right), y_min=lo, y_max=hi), self._curves(lines), ()

    def _curves(self, lines) -> tuple:
        return tuple(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)

    def _reach(self) -> float:
        most = max((abs(v) for c in self._found.plots.get("roots", ()) for v in (*c.x, *c.y)), default=1.0)
        return 1.2 if most <= 1.1 else float(limites_redondos([Decimal(0), _dec(1.05 * most)])[1])


__all__ = ["FilterDesignBridge"]
