# SPDX-License-Identifier: MIT
"""Control, «De una medida» (``identify``). Los números son de ``application.control_identify``."""

from __future__ import annotations

import json

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from academic_core.application import control_identify as C
from academic_core.application.point_table import read_file
from academic_core.errors import ValidationError

from .plot import Curva, Ejes
from .qml_devices import _Saved
from .qml_math import _dec

PLOTS = (("fit", "Medida y modelo"), ("rest", "Lo que sobra"))
ABOUT = {"fit": "Los puntos son lo medido; la línea, el modelo.", "rest": "Lo medido menos el modelo. Si la forma es la buena, solo queda ruido, repartido por encima y por debajo de cero."}


class IdentifyBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/control/measured"

    def __init__(self, nav, loop, parent=None) -> None:
        self._loop = loop
        self._texts, self._plot = {}, "fit"
        self._found = C.Found()
        super().__init__(nav, parent)
        if not self._texts:
            self._texts = self._start(C.EXAMPLES[0])

    @staticmethod
    def _start(example: tuple) -> dict[str, str]:
        return C.FIELDS | {"text": example[2]} | example[3]

    def _load(self, d: dict) -> None:
        self._texts = C.FIELDS | {k: str(v) for k, v in d["texts"].items() if k in (*C.FIELDS, "text")}
        self._texts.setdefault("text", "")

    def _job(self) -> tuple:
        texts = dict(self._texts)
        return (json.dumps(texts, sort_keys=True),), C.study, texts

    def _put(self, found: C.Found) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._renew()

    def _renew(self) -> None:
        if self._texts["text"].strip():
            self._again()
            return
        self._found, self._message = C.Found(), ""
        self.changed.emit()
        self.figured.emit()

    def _change(self, **what: str) -> None:
        if any(self._texts[k] != v for k, v in what.items()):
            self._texts |= what
            self._keep({"texts": self._texts})
            self._renew()

    @Slot(str)
    def write(self, text: str) -> None:
        """Otra tabla. El escalón escrito a mano se queda si son las mismas columnas: es el mismo ensayo, retocado."""
        same = text.partition("\n")[0].strip() == self._texts["text"].partition("\n")[0].strip()
        self._change(text=text, **({} if same else {"amp": "", "at": ""}))

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name in ("amp", "at") or name == "shape" and text in dict(C.SHAPES):
            self._change(**{name: text.strip()})

    @Slot(str)
    def example(self, name: str) -> None:
        for e in C.EXAMPLES:
            if e[0] == name:
                self._change(**self._start(e))

    @Slot()
    def blank(self) -> None:
        self._change(**C.FIELDS, text="")

    @Slot()
    def browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una medida", "", "Tablas (*.csv *.txt *.tsv *.dat);;Todos (*)")
        if path:
            self.open(path)

    @Slot(str)
    def open(self, path: str) -> None:
        try:
            self.write(read_file(QUrl(path).toLocalFile() if path.startswith("file:") else path).replace("\r\n", "\n"))
        except ValidationError as exc:
            self._message = str(exc).split(": ", 1)[-1]
            self.changed.emit()

    @Slot(str)
    def show(self, plot: str) -> None:
        if plot in dict(PLOTS):
            self._plot = plot
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def toLoop(self) -> None:  # noqa: N802
        """El modelo, a «El lazo»: con el PI de la tabla si lo hay, y si no, sin controlador."""
        f = self._found
        if f.loop:
            self._loop.study_plant(f.loop, {"kind": "PI", "tune": "hand", **f.pi} if f.pi else {"kind": "none"})

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts
        now = next((e for e in C.EXAMPLES if e[2] == t["text"]), None)
        return {"text": t["text"], "error": self._message or f.error, "ready": bool(f.dots), "kpi": f.kpi, "formula": f.formula, "shape": f.shape, "asked": t["shape"], "fits": f.fits, "classic": f.classic, "tuning": f.tuning,
                "notes": f.notes, "read": f.read, "truth": now[4] if now else "", "example": now[0] if now else "", "examples": [{"id": e[0], "text": e[1]} for e in C.EXAMPLES], "padded": f.padded,
                "amp": t["amp"] or f.given.get("amp", ""), "at": t["at"] or f.given.get("at", ""), "shapes": [{"id": k, "text": n} for k, n in C.SHAPES],
                "plots": [{"id": k, "text": n} for k, n in PLOTS], "plot": self._plot, "about": ABOUT[self._plot]}

    @Property("QVariant", notify=figured)
    def figure(self):
        f = self._found
        if not f.dots:
            return None
        rest = self._plot == "rest"
        dots = [(_dec(a), _dec(b)) for a, b in (f.rest if rest else f.dots)]
        line = [(dots[0][0], _dec(0)), (dots[-1][0], _dec(0))] if rest else [(_dec(a), _dec(b)) for a, b in f.curve]
        seen = [v for _x, v in (*dots, *line)]
        lo, hi = min(seen), max(seen)
        air = (hi - lo) * _dec(0.06) or _dec(1)
        lo, hi = lo - air, hi + air
        name = "Lo que sobra" if rest else f.name
        name += f" ({f.unit})" if f.unit else ""
        return (Ejes("t", name, unidad_x="s", x_min=dots[0][0], x_max=dots[-1][0], y_min=lo, y_max=hi),
                (Curva("cero" if rest else "Modelo", tuple(line), estilo="discontinua" if rest else "continua", color="tertiary" if rest else "series1"), Curva("Medido", tuple(dots), estilo="puntos", color="series0")), (), ())


__all__ = ["ABOUT", "PLOTS", "IdentifyBridge"]
