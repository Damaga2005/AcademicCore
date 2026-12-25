# SPDX-License-Identifier: MIT
"""UI-12: el puente de «Control» (``loop``). Los números son de ``application.control_loop``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import control_loop as C

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved

PLOTS = (("gain", "Bode"), ("nyquist", "Nyquist"), ("nichols", "Nichols"), ("locus", "Lugar de las raíces"), ("step", "Escalón"), ("load", "Perturbación"), ("drive", "Mando"))
ABOUT = {
    "gain": "El margen de fase se lee donde |L| cruza 0 dB; el de ganancia, donde la fase cruza −180°.",
    "nyquist": "Se ve la zona de −1. La curva sigue fuera del recuadro si L es grande.",
    "nichols": "Lo mismo que el Bode en un solo dibujo: el punto crítico es −180° y 0 dB.",
    "locus": "Adónde van los polos del lazo cerrado al multiplicar L de 0,001 a 1000. Con la ganancia puesta están en los puntos de «lazo cerrado».",
    "step": "La salida cuando la referencia salta de 0 a 1.",
    "load": "La salida cuando entra un escalón de valor 1 a la entrada de la planta, con la referencia en 0.",
    "drive": "Lo que el controlador le pide a la planta cuando la referencia salta de 0 a 1. Si el actuador no llega a ese pico, saturará.",
}
_ROLES = {"loop": ("series0", "continua"), "phase": ("series1", "continua"), "mirror": ("series0", "punteada"), "branch": ("border_control", "continua"), "open": ("series3", "puntos"), "zeros": ("series2", "puntos"),
          "poles": ("series0", "puntos"), "closed": ("series0", "continua"), "load": ("series0", "continua"), "drive": ("series0", "continua"), "digital": ("series1", "puntos"), "final": ("tertiary", "discontinua")}
#: Por gráfico: eje x, su unidad, eje y, y si x es logarítmico.
_AXES = {"gain": ("ω", "rad/s", "|L| (dB)", True), "phase": ("ω", "rad/s", "∠L (°)", True), "nyquist": ("Re L", "", "Im L", False), "nichols": ("∠L (°)", "", "|L| (dB)", False),
         "locus": ("σ (rad/s)", "", "ω (rad/s)", False), "step": ("t", "s", "Salida", False), "load": ("t", "s", "Salida", False), "drive": ("t", "s", "Mando", False)}


class ControlBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/control"

    def __init__(self, nav, parent=None) -> None:
        self._mode, self._texts, self._plot = C.MODES[0][0], {}, "gain"
        self._found = C.Study()
        self._place = "loop"
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {k: str(v) for k, v in d["texts"].items() if C.known(k)}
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

    def study_plant(self, g: str, control: dict[str, str] | None = None) -> None:
        """Otra pantalla deja aquí su planta y, si no dice otra cosa, un PI ajustado por margen de fase para empezar."""
        self._mode, self._texts = "tf", {"g": g} | ({"kind": "PI", "tune": "margin", "pm": "60"} if control is None else control)
        self.go("loop")
        self._save()

    @Slot(str)
    def example(self, name: str) -> None:
        """Cambia de lazo. Lo que no dice el ejemplo vuelve a su valor de partida."""
        for key, _title, mode, texts in C.EXAMPLES:
            if key == name:
                self._mode, self._texts = mode, dict(texts)
                self._save()

    @Slot()
    def keep(self) -> None:
        """Pasa a mano los valores que ha hallado el ajuste, para retocarlos."""
        if self._found.keep:
            self._texts |= self._found.keep | {"tune": "hand"}
            self._save()

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def copyRecursion(self) -> None:  # noqa: N802
        if self._found.digital.get("recursion"):
            QGuiApplication.clipboard().setText(self._found.digital["recursion"])

    placeChanged = Signal()

    @Slot(str)
    def go(self, place: str) -> None:
        """«El lazo», «Variables de estado», «De una medida» o «Linealizar»."""
        if place != self._place and place in ("loop", "states", "measured", "around"):
            self._place = place
            self.placeChanged.emit()

    @Property(str, notify=placeChanged)
    def place(self) -> str:
        return self._place

    @Property("QVariant", constant=True)
    def modes(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in C.MODES]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, texts = self._found, self._texts
        now = next((k for k, _t, m, given in C.EXAMPLES if m == self._mode and {a: b for a, b in texts.items() if b != C.usual(a)} == {a: b for a, b in given.items() if b != C.usual(a)}), "")
        return {"mode": self._mode, "error": self._message or f.error, "ready": bool(f.plots), "verdict": f.verdict, "formulas": [{"name": n, "text": t} for n, t in f.formulas], "kpi": f.kpi, "notes": f.notes,
                "tuned": f.tuned, "steps": f.steps, "poles": f.poles, "routh": f.routh, "errors": f.errors, "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]),
                "digital": {"kpi": [], "recursion": "", "note": "", "error": ""} | f.digital, "plots": [{"id": k, "text": t} for k, t in PLOTS if k in f.plots], "plot": self._shown(), "about": ABOUT[self._shown()],
                "kinds": [{"id": k, "text": t} for k, t in C.KINDS], "choice": C.choice(texts), "example": now, "examples": [{"id": k, "text": t} for k, t, _m, _d in C.EXAMPLES],
                "fields": [{"name": n, "symbol": s, "unit": u, "note": w, "value": texts.get(n, v), "needed": bool(v), "usual": "", "kind": "text", "options": [], "wide": n in ("g", "h", "c", "p")} for n, s, u, w, v in C.fields(self._mode, texts)]}

    def _shown(self) -> str:
        return self._plot if self._plot in self._found.plots else "gain"

    @Property("QVariant", notify=figured)
    def figure(self):
        return self._figure(self._shown())

    @Property("QVariant", notify=figured)
    def second(self):
        """La fase, debajo del módulo."""
        return self._figure("phase") if self._shown() == "gain" else None

    def _figure(self, plot: str):
        lines = self._found.plots.get(plot)
        if not lines:
            return None
        x, unit, y, log = _AXES[plot]
        xs, ys = [v for c in lines for v in c.x], [v for c in lines for v in c.y]
        if plot in self._found.window:
            left, right, lo, hi = self._found.window[plot]
        else:
            left, right, lo, hi = min(xs), max(xs), min(ys), max(ys)
            if plot == "gain":
                lo, hi = max(lo, Decimal(-100)), min(hi, Decimal(120))
            elif plot != "phase":                                          # un muestreo que se dispara no puede aplastar lo demás
                own = [v for c in lines if c.role != "digital" for v in c.y]
                tall = max(own) - min(own) or Decimal(1)
                lo, hi = max(lo, min(own) - tall), min(hi, max(own) + tall)
        lo, hi = limites_redondos([lo, hi])
        if not log and unit != "s":
            left, right = limites_redondos([left, right])
        box = (left, right, lo, hi)                                        # lo que no cabe se corta; no se aplasta contra el borde
        dots = []
        for c in lines:
            seen = [(a, b) for a, b in zip(c.x, c.y, strict=True) if left <= a <= right and lo <= b <= hi]
            if _ROLES[c.role][1] == "puntos" and seen:
                dots.append(C.Line(c.name, c.role, [p[0] for p in seen], [p[1] for p in seen]))
        cut = [p for c in lines if _ROLES[c.role][1] != "puntos" for p in C.pieces(c.name, c.role, c.x, c.y, box)] + dots
        curves = tuple(Curva(c.name, tuple(zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in cut)
        marks = tuple(Marcador(a, b, text) for a, b, text in self._found.marks.get(plot, ()) if lo <= b <= hi and left <= a <= right)
        return Ejes(x, y, unidad_x=unit, x_log=log, x_min=left, x_max=right, y_min=lo, y_max=hi), curves, (), marks


__all__ = ["ControlBridge"]
