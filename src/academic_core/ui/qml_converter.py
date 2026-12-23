# SPDX-License-Identifier: MIT
"""UI-12: el puente del convertidor DC-DC (``converter``). Los números son de ``application.converter_bench``."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import converter_bench as B

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved

ABOUT = {
    "current": "Dos ciclos en régimen permanente. La corriente de la bobina pasa por el interruptor cuando está cerrado y por el rectificador cuando se abre.",
    "voltage": "Lo que hay en la bobina y lo que aguanta el interruptor. Sin las oscilaciones de las capacidades e inductancias parásitas, que en la placa suben los picos.",
    "ripple": "La salida, ampliada. Los saltos verticales son de la ESR; lo demás, de la carga que entra y sale del condensador.",
    "gain": "Por debajo de cierta corriente la bobina se vacía en cada ciclo y V_o se despega de la fórmula ideal. Con pérdidas, subir D deja de servir a partir de un punto.",
    "eff": "Con la salida regulada, de la quincuagésima parte de la carga al doble, con corrientes triangulares. A poca carga mandan la puerta y la conmutación; a mucha, las resistencias.",
    "mag": "De D a V_o, en dB de voltio, hasta la mitad de la frecuencia de conmutación: más arriba el modelo promediado no vale.",
    "phase": "Fase de D a V_o. La ESR la recupera; el cero del semiplano derecho la hunde.",
}
_ROLES = {"inductor": ("series0", "continua"), "second": ("series4", "continua"), "switch": ("series1", "discontinua"), "diode": ("series2", "punteada"), "output": ("series0", "continua"), "ideal": ("border_control", "discontinua"),
          "load": ("series1", "punteada"), "here": ("series0", "continua"), "gain": ("series0", "continua"), "phase": ("series1", "continua")}
_AXES = {"current": ("t", "s", "Corriente", "A", False), "voltage": ("t", "s", "Tensión", "V", False), "ripple": ("t", "s", "v_o", "V", False), "gain": ("D", "", "V_o", "V", False), "eff": ("I_o", "A", "Rendimiento (%)", "", True),
         "mag": ("f", "Hz", "|G_vd| (dBV)", "", True), "phase": ("f", "Hz", "Fase (°)", "", True)}
_KEYS = set(B.USUAL)


class ConverterBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/converter"

    def __init__(self, nav, loop, parent=None) -> None:
        self.loop = loop
        self._texts: dict[str, str] = dict(B.EXAMPLES[0][2])
        self._plot = "current"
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
        text = text.strip()
        if name == "top" and text in B.SWITCHED and text != B.usable(self._texts)["top"]:
            self._texts |= B.SWITCHED[text]
        self._texts[name] = text
        self._save()

    @Slot(str)
    def example(self, name: str) -> None:
        """Cambia de caso. Lo que no dice el ejemplo vuelve a su valor de partida."""
        for key, _title, texts in B.EXAMPLES:
            if key == name:
                self._texts = dict(texts)
                self._save()

    @Slot(int)
    def use(self, index: int) -> None:
        """Pone en el circuito el valor comercial propuesto."""
        if 0 <= index < len(self._found.design) and self._found.design[index]["field"]:
            row = self._found.design[index]
            self.put(row["field"], row["write"])

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(B.PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def toControl(self) -> None:  # noqa: N802
        """La planta del convertidor, en «Control», para diseñar su compensador."""
        if self._found.transfer:
            self.loop.study_plant(self._found.transfer)
            self.nav.go("engineering/control")

    def _shown(self) -> str:
        return self._plot if self._plot in self._found.plots else "current"

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, texts = self._found, B.usable(self._texts)

        def rows(pairs) -> list[dict]:
            return [{"id": k, "text": t} for k, t in pairs]

        def field(name: str, symbol: str, unit: str, note: str, usual: str) -> dict:
            return {"name": name, "symbol": symbol, "unit": unit, "note": note, "value": texts[name], "needed": usual != "", "usual": usual, "kind": "text", "options": [], "wide": False}
        now = next((k for k, _t, given in B.EXAMPLES if texts == B.USUAL | given), "")
        return {"error": self._message or f.error, "ready": bool(f.plots), "kpi": f.kpi, "notes": f.notes, "why": f.why, "checked": f.checked, "stress": f.stress, "losses": f.losses, "design": f.design, "model": f.model,
                "plots": rows((k, t) for k, t in B.PLOTS if k in f.plots), "plot": self._shown(), "about": ABOUT[self._shown()], "kinds": rows(B.KINDS), "top": texts["top"], "aims": rows(B.AIMS), "aim": texts["aim"],
                "rectifiers": rows(B.RECTIFIERS), "rect": texts["rect"], "lossy": texts["top"] not in ("cuk", "sepic"), "example": now, "examples": rows((k, t) for k, t, _d in B.EXAMPLES),
                "main": [field(*x) for w in ("main", "second") for x in B.fields(texts, w)], "loss": [field(*x) for x in B.fields(texts, "loss")], "switching": [field(*x) for x in B.fields(texts, "switch")], "goal": [field(*x) for x in B.fields(texts, "design")]}

    @Property("QVariant", notify=figured)
    def figure(self):
        plot = self._shown()
        lines = self._found.plots.get(plot)
        if not lines:
            return None
        curves = tuple(Curva(c.name, tuple(zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)
        x, unit, y, left, log = _AXES[plot]
        ys = [v for c in lines for v in c.y]
        if plot in ("current", "gain"):
            ys.append(Decimal(0))
        lo, hi = limites_redondos([min(ys), max(ys)])
        if plot == "eff":
            hi = min(hi, Decimal(100))
        marks = tuple(Marcador(a, b, text) for a, b, text in self._found.marks.get(plot, ()))
        return Ejes(x, y, unidad_x=unit, unidad_izq=left, x_log=log, x_min=min(min(c.x) for c in lines), x_max=max(max(c.x) for c in lines), y_min=lo, y_max=hi), curves, (), marks


__all__ = ["ConverterBridge"]
