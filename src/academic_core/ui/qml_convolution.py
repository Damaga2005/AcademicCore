# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Convolución y correlación» (``conv``). Las cuentas son de ``application.convolution_study``."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from PySide6.QtCore import Property, QRectF, Signal, Slot
from PySide6.QtGui import QGuiApplication, QPainter

from academic_core.application import convolution_study as S

from .plot import Curva, Ejes, limites_redondos
from . import plot_picture, step_film, theme
from .qml_devices import _Saved

#: Por ``role``: color y, en n o si es un δ, la marca. En t las demás son curvas continuas.
_ROLES = {"x": ("series0", "stem"), "h": ("series1", "stem"), "product": ("series2", "stem"), "y": ("series4", "stem"), "here": ("series1", "circle"), "circular": ("series4", "stem"), "bad": ("series1", "circle"),
          "delta": ("series4", "stem"), "delta_x": ("series0", "stem"), "delta_h": ("series1", "stem")}
#: en n, tantos pasos como mucho en la animación
MOST = 96
_DOTS = {"here", "bad", "delta", "delta_x", "delta_h"}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


class ConvolutionBridge(_Saved):
    changed = Signal()
    figured = Signal()
    said = Signal(str)
    KEY = "signals/convolution"

    def __init__(self, nav, parent=None) -> None:
        _id, _name, mode, kind, first, second = S.EXAMPLES[0]
        self._texts = {"mode": mode, "kind": kind, "first": first, "second": second, "at": "", "points": ""}
        #: lo último escrito en cada tiempo, para volver a ello al cambiar de n a t
        self._other = {"n": (first, second), "t": S.EXAMPLES[6][4:]}
        self._found, self._wrong = S.Study(), ""
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        t = {k: str(d[k]) for k in self._texts}
        if t["mode"] in ("conv", "corr") and t["kind"] in ("n", "t"):
            self._texts = t
            self._other[t["kind"]] = (t["first"], t["second"])

    def _job(self) -> tuple:
        t = dict(self._texts)
        try:
            at = float(t["at"].replace(",", ".").replace("−", "-"))
        except ValueError:
            at = None
        return tuple(t.values()), S.study, t["mode"], t["kind"], t["first"], t["second"], at, t["points"]

    def _put(self, found: S.Study) -> None:
        self._found, self._wrong = found, ""

    def _set(self, **new: str) -> None:
        self._texts |= new
        self._other[self._texts["kind"]] = (self._texts["first"], self._texts["second"])
        self._keep(self._texts)
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        text = text.strip()
        if name in ("first", "second") and text != self._texts[name]:
            self._set(**{name: text, "at": ""})
        elif name in ("at", "points") and text != self._texts[name]:
            self._set(**{name: text})

    @Slot(float)
    def moveTo(self, at: float) -> None:  # noqa: N802
        text = str(round(at)) if self._texts["kind"] == "n" else f"{at:.4g}"
        if text != self._texts["at"]:
            self._set(at=text)

    @Slot(int)
    def step(self, way: int) -> None:
        f = self._found
        self.moveTo(min(f.high, max(f.low, f.at + way * (1 if self._texts["kind"] == "n" else (f.high - f.low) / 40))))

    @Slot(str)
    def example(self, name: str) -> None:
        for key, _title, mode, kind, first, second in S.EXAMPLES:
            if key == name:
                self._texts["kind"] = kind
                self._set(mode=mode, first=first, second=second, at="", points="")

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode in ("conv", "corr") and mode != self._texts["mode"]:
            self._set(mode=mode, at="")

    @Slot(str)
    def setKind(self, kind: str) -> None:  # noqa: N802
        if kind in ("n", "t") and kind != self._texts["kind"]:
            first, second = self._other[kind]
            self._set(kind=kind, first=first, second=second, at="", points="")

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code)

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts
        n, corr = t["kind"], t["mode"] == "corr"
        return {**t, "error": self._message or f.error, "wrong": self._wrong, "ready": bool(f.kpi) and not f.error, "corr": corr, "kpi": f.kpi, "pieces": f.pieces if any(r[1] for r in f.pieces) else [[r[0], r[2]] for r in f.pieces],
                "overlap": any(r[1] for r in f.pieces), "samples": f.samples, "steps": f.steps, "facts": f.facts, "copies": f.copies, "circular": f.circular, "circularError": f.circular_error,
                "finite": f.finite and n == "n", "now": f.at, "nowText": S.num(f.at), "low": f.low, "high": f.high, "notes": f.notes, "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]), "code": f.code,
                "names": [f"x{'[n]' if n == 'n' else '(t)'}", f"{'y' if corr else 'h'}{'[n]' if n == 'n' else '(t)'}"],
                "example": next((e[0] for e in S.EXAMPLES if e[2:] == (t["mode"], n, t["first"], t["second"])), ""), "examples": [{"id": e[0], "text": e[1]} for e in S.EXAMPLES]}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        """Qué marca lleva cada curva de puntos, por gráfica."""
        return {name: self._marks(self._found.plots.get(name, ())) for name in ("both", "product", "y", "circular")}

    def _marks(self, lines) -> dict:
        return {"marks": {i: _ROLES[c.role][1] for i, c in enumerate(lines) if self._dotted(c)}}

    def _dotted(self, line) -> bool:
        return self._texts["kind"] == "n" or line.role in _DOTS

    @Property("QVariant", notify=figured)
    def both(self):
        return self._figure("both", self._found.plots)

    @Property("QVariant", notify=figured)
    def product(self):
        return self._figure("product", self._found.plots)

    @Property("QVariant", notify=figured)
    def result(self):
        return self._figure("y", self._found.plots)

    @Property("QVariant", notify=figured)
    def circular(self):
        return self._figure("circular", self._found.plots)

    # -- llevárselo
    def film(self) -> step_film.Film:
        """Una señal pasando por encima de la otra, su producto y el resultado, que se va dibujando. Los ejes no se mueven."""
        t = dict(self._texts)
        low, high, whole = self._found.low, self._found.high, t["kind"] == "n"
        many = min(MOST, round(high - low) + 1) if whole else 41
        places = [low + (high - low) * k / max(1, many - 1) for k in range(many)]
        shots = [S.study(t["mode"], t["kind"], t["first"], t["second"], at, "") for at in (dict.fromkeys(map(round, places)) if whole else places)]
        plots = [{**s.plots, "y": [replace(c, x=c.x[:(k := sum(v <= s.at for v in c.x))], y=c.y[:k]) if c.role != "here" else c for c in s.plots["y"]]} for s in shots]
        spans = {name: [([v for s in shots for c in s.plots.get(name, ()) for v in getattr(c, axis)]) for axis in "xy"] for name in ("both", "product", "y")}
        wide, side, tall = 960, 20, {"both": 210, "product": 160, "y": 190}
        names = {"both": "Una encima de la otra", "product": "Su producto", "y": "El resultado, hasta aquí"}

        def draw(painter: QPainter, k: int) -> None:
            s, y = shots[k], 66
            step_film.words(painter, QRectF(side, 10, wide - 2 * side, 25), f"{t['kind']} = {S.num(s.at)}", 17, theme.LIGHT.ink)
            step_film.words(painter, QRectF(side, 36, wide - 2 * side, 21), s.steps[-1]["text"] if s.steps else "", 13, theme.LIGHT.secondary)
            for name, high_ in tall.items():
                step_film.words(painter, QRectF(side, y, wide - 2 * side, 18), names[name], 12, theme.LIGHT.secondary)
                painter.save()
                painter.translate(side, y + 20)
                plot_picture.paint(painter, self._figure(name, plots[k], spans[name]), self._marks(plots[k].get(name, ())), wide - 2 * side, high_)
                painter.restore()
                y += high_ + 26
        return step_film.Film(wide, 66 + sum(tall.values()) + 26 * len(tall), (500 if whole else 150,) * len(shots), draw, "Correlación" if t["mode"] == "corr" else "Convolución")

    @Slot(str)
    def export(self, kind: str) -> None:
        if path := step_film.ask("correlacion" if self._texts["mode"] == "corr" else "convolucion", kind):
            self.saveTo(path, kind)

    @Slot(str, str)
    def saveTo(self, path: str, kind: str) -> None:  # noqa: N802
        if self._stale or self.busy or self._found.error or not self._found.kpi:
            return
        said, self._wrong = step_film.save_as(self.film, path, kind)
        if said:
            self.said.emit(said)
        self.changed.emit()

    def _figure(self, name: str, plots: dict, span=None):
        """``span``: todas las x y las y que han de caber, si no son solo las suyas."""
        lines = [c for c in plots.get(name, ()) if c.x]
        if not lines:
            return None
        xs, ys = span or ([v for c in lines for v in c.x], [v for c in lines for v in c.y])
        ys = [0.0, *ys]
        if min(ys) == max(ys):
            ys.append(1.0)
        room = 0.04 * (max(ys) - min(ys))                              # que la marca de arriba no quede cortada
        lo, hi = limites_redondos([_dec(min(ys) - (room if min(ys) < 0 else 0)), _dec(max(ys) + (room if max(ys) > 0 else 0))])
        left, right = min(xs), max(xs)
        apart = 0.0
        if self._texts["kind"] == "n":                                 # divisiones enteras, y sitio para las muestras de los extremos
            left, right = left - 1, right + 1
            right += -int(right - left) % 4
            apart = 0.003 * (right - left) if name == "both" else 0.0
        elif left == right:
            left, right = left - 1, right + 1
        curves = tuple(Curva(c.name, tuple((_dec(a + {"x": -apart, "h": apart}.get(c.role, 0.0)), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo="puntos" if self._dotted(c) else "continua", color=_ROLES[c.role][0]) for c in lines)
        inner = {"n": "k", "t": "τ"}[self._texts["kind"]] if name in ("both", "product") else self._texts["kind"]
        return Ejes(inner, "", x_min=_dec(left), x_max=_dec(right), y_min=lo, y_max=hi), curves, ()


__all__ = ["ConvolutionBridge"]
