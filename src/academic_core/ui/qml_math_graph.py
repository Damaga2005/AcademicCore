# SPDX-License-Identifier: MIT
"""El puente de «Desde una gráfica»: los puntos (tabla, foto o dibujo), la función que los describe y lo que se calcula con ella."""

from __future__ import annotations

import math
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Property, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage, QImageReader, QPainter
from PySide6.QtWidgets import QFileDialog

from academic_core.application import math_graph as G
from academic_core.application import plot_reading as R
from academic_core.application import point_table as T
from academic_core.errors import ValidationError

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved
from .qml_math import _dec

EXAMPLE = "t (ms), V (V)\n0, 5.00\n0.5, 3.03\n1, 1.84\n1.5, 1.12\n2, 0.68\n3, 0.25"
SOURCES = (("table", "Puntos o tabla"), ("photo", "Foto o captura"), ("draw", "Dibujar"))
_CORNERS = ("x₁", "x₂", "y₁", "y₂")
_STEPS = ("el valor de x₁, sobre el eje horizontal", "el valor de x₂, más a la derecha", "el valor de y₁, sobre el eje vertical", "el valor de y₂, más arriba")
_MAX_FILE = 2_000_000
_SIDE = 1600
_UNDO = 30


class MathGraphBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "learn/math/graph"

    def __init__(self, nav, maths, parent=None) -> None:
        self._maths = maths
        self._source, self._text, self._x, self._y, self._family = "table", "", 0, 1, ""
        self._drawn: list[tuple[float, float]] = []
        self._axes = [-5.0, 5.0, -5.0, 5.0]
        self._ask = {"x": "", "y": ""}
        self._table = T.parse("")
        self._image: QImage | None = None
        self._folder: TemporaryDirectory | None = None
        self._shots = 0
        self._values = ["", "", "", ""]
        self._logs = [False, False]
        self._corners: list[tuple[float, float]] = []
        self._spots: list[tuple[float, float]] = []
        self._tracing = self._traced = False
        self._past: list[tuple] = []
        self._photo_error = ""
        self._found: G.Found | None = None
        super().__init__(nav, parent)

    # -- lo que se guarda: la tabla y el dibujo. La foto no
    def _load(self, d: dict) -> None:
        text, drawn, axes = str(d["text"]), [(float(x), float(y)) for x, y in d["drawn"]], [float(v) for v in d["axes"]]
        if not all(math.isfinite(v) for p in drawn for v in p) or len(axes) != 4:
            raise ValueError
        try:
            G.axes(axes)
            self._table = T.parse(text)
        except ValidationError as exc:
            raise ValueError from exc
        self._text, self._drawn, self._axes = text, drawn, axes
        self._source = d["source"] if d["source"] in ("table", "draw") else "table"
        self._family = str(d["family"])
        self._pick(int(d["x"]), int(d["y"]))

    def _save(self) -> None:
        self._keep({"source": self._source, "text": self._text[:200_000], "drawn": self._drawn, "axes": self._axes, "family": self._family, "x": self._x, "y": self._y})

    def _pick(self, x: int, y: int) -> None:
        n = len(self._table.columns)
        self._x = x if 0 <= x < n else 0
        self._y = y if 0 <= y < n and y != self._x else (1 if self._x == 0 else 0)

    # -- los puntos
    def _calibration(self) -> R.Axes | None:
        values = [T.number(v) for v in self._values]
        if len(self._corners) < 4 or None in values:
            return None
        c = self._corners
        return R.Axes((c[0], c[1]), (c[2], c[3]), (values[0], values[1]), (values[2], values[3]), *self._logs)

    def _reading(self) -> G.Reading:
        if self._source == "table":
            if len(self._table.columns) < 2:
                return G.Reading(())
            P = self._table.points(self._x, self._y)
            a, b = self._table.columns[self._x], self._table.columns[self._y]
            return G.Reading(tuple(P), G.table_floor(self._table.steps[self._y]) if P else 0.0, a.name, b.name, a.unit, b.unit)
        if self._source == "draw":
            return G.Reading(tuple(self._drawn), 0.01 * (self._axes[3] - self._axes[2]))
        try:
            axes = self._calibration()
        except ValidationError:
            axes = None
        if axes is None or not self._spots:
            return G.Reading(())
        P = sorted(axes.read(*s) for s in self._spots)
        slips = sorted(axes.tick(s, 1 / self._image.width(), 1 / self._image.height()) for s in self._spots)
        return G.Reading(tuple(P), slips[len(slips) // 2] * (1.0 if self._traced else 2.0))

    def _job(self) -> tuple:
        r = self._reading()
        return (r, self._family), G.describe, r, self._family

    def _put(self, found: G.Found) -> None:
        self._found = found

    def _renew(self, family: bool = True) -> None:
        if family:
            self._family = ""
        self._save()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str)
    def show(self, source: str) -> None:
        if source in dict(SOURCES) and source != self._source:
            self._source, self._tracing = source, False
            self._past.clear()
            self._renew()

    @Slot(str)
    def choose(self, family: str) -> None:
        self._family = family
        self._renew(False)

    # -- la tabla
    @Slot(str)
    def write(self, text: str) -> None:
        if text == self._text:
            return
        try:
            self._table = T.parse(text)
        except ValidationError as exc:
            self._message = str(exc).split(": ", 1)[-1]
            self.changed.emit()
            return
        self._text = text
        self._pick(self._x, self._y)
        self._renew()

    @Slot()
    def example(self) -> None:
        self.write(EXAMPLE)

    @Slot(int, int)
    def columns(self, x: int, y: int) -> None:
        self._pick(x, y)
        self._renew()

    @Slot()
    def browseTable(self) -> None:  # noqa: N802
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una tabla", "", "Tablas (*.csv *.txt *.tsv *.dat);;Todos (*)")
        if path:
            self.openTable(path)

    @Slot(str)
    def openTable(self, path: str) -> None:  # noqa: N802
        p = Path(QUrl(path).toLocalFile() if path.startswith("file:") else path)
        try:
            if p.stat().st_size > _MAX_FILE:
                raise ValidationError("El archivo es demasiado grande. El máximo son 2 MB.")
            raw = p.read_bytes()
            text = raw.decode("utf-8-sig") if b"\0" not in raw else raw.decode("utf-16")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        except (OSError, ValidationError) as exc:
            self._message = str(exc).split(": ", 1)[-1] if isinstance(exc, ValidationError) else "No se ha podido abrir ese archivo."
            self.changed.emit()
            return
        self.write(text)

    # -- la foto
    @Slot()
    def browsePhoto(self) -> None:  # noqa: N802
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una imagen", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.tif *.tiff);;Todos (*)")
        if path:
            self.openPhoto(path)

    @Slot(str)
    def openPhoto(self, path: str) -> None:  # noqa: N802
        reader = QImageReader(QUrl(path).toLocalFile() if path.startswith("file:") else path)
        reader.setAutoTransform(True)
        self._place(reader.read())

    @Slot()
    def paste(self) -> None:
        self._place(QGuiApplication.clipboard().image())

    def _place(self, image: QImage) -> None:
        if image.isNull() or min(image.width(), image.height()) < 20:
            self._photo_error = "Eso no es una imagen que se pueda leer."
            self.changed.emit()
            return
        if max(image.width(), image.height()) > _SIDE:
            image = image.scaled(_SIDE, _SIDE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        paper = QImage(image.size(), QImage.Format.Format_RGB888)
        paper.fill(Qt.GlobalColor.white)                    # lo transparente, sobre papel blanco
        with QPainter(paper) as brush:
            brush.drawImage(0, 0, image)
        if self._folder is None:
            self._folder = TemporaryDirectory(prefix="academiccore-")
        self._shots += 1
        for old in Path(self._folder.name).glob("*.png"):
            old.unlink(missing_ok=True)
        paper.save(self._file(), "PNG")
        self._image, self._corners, self._spots, self._values, self._logs = paper, [], [], ["", "", "", ""], [False, False]
        self._tracing = self._traced = False
        self._photo_error = ""
        self._past.clear()
        self._renew()

    def _file(self) -> str:
        return str(Path(self._folder.name) / f"{self._shots}.png")

    @Slot()
    def dropPhoto(self) -> None:  # noqa: N802
        self._image, self._corners, self._spots = None, [], []
        self._past.clear()
        self._renew()

    def _remember(self) -> None:
        self._past = [*self._past, (list(self._corners), list(self._spots), self._traced, list(self._drawn))][-_UNDO:]

    @Slot()
    def undo(self) -> None:
        if self._past:
            self._corners, self._spots, self._traced, self._drawn = self._past.pop()
            self._photo_error = ""
            self._renew()

    @Slot(int, str)
    def value(self, i: int, text: str) -> None:
        self._values[i] = text.strip()
        self._check_axes()

    @Slot(int, bool)
    def logarithmic(self, axis: int, on: bool) -> None:
        self._logs[axis] = on
        self._check_axes()

    def _check_axes(self) -> None:
        self._photo_error = ""
        try:
            self._calibration()
        except ValidationError as exc:
            self._photo_error = str(exc).split(": ", 1)[-1]
        self._renew()

    @Slot(bool)
    def trace(self, on: bool) -> None:
        self._tracing = on
        self.changed.emit()

    @Slot(float, float)
    def tap(self, u: float, v: float) -> None:
        """Un toque en la imagen: calibra, sigue la curva, quita un punto o lo pone."""
        if self._image is None or not (0 <= u <= 1 and 0 <= v <= 1):
            return
        self._photo_error = ""
        if len(self._corners) < 4:
            self._remember()
            self._corners.append((u, v))
            self._check_axes()
            return
        if self._tracing:
            im = self._image
            raw = bytes(im.constBits())
            row, wide = im.bytesPerLine(), 3 * im.width()
            rgb = raw if row == wide else b"".join(raw[k * row: k * row + wide] for k in range(im.height()))
            try:
                spots = R.follow(rgb, im.width(), im.height(), (u, v))
            except ValidationError as exc:
                self._photo_error = str(exc).split(": ", 1)[-1]
                self.changed.emit()
                return
            self._remember()
            self._spots, self._tracing, self._traced = spots, False, True
            self._renew()
            return
        ratio = self._image.width() / self._image.height()
        near = [s for s in self._spots if math.hypot(s[0] - u, (s[1] - v) / ratio) < 0.012]
        self._remember()
        self._spots = [s for s in self._spots if s != near[0]] if near else [*self._spots, (u, v)]
        self._traced = self._traced and bool(self._spots)
        self._renew()

    @Slot(bool)
    def clear(self, corners: bool) -> None:
        self._remember()
        if self._source == "draw":
            self._drawn = []
        else:
            self._spots = []
            if corners:
                self._corners = []
        self._photo_error = ""
        self._renew()

    # -- dibujar
    @Slot("QVariantList")
    def draw(self, points) -> None:
        """Un trazo (o un toque), en las unidades de los ejes."""
        x0, x1, y0, y1 = self._axes
        new = [(round(float(p[0]), 6), round(float(p[1]), 6)) for p in points if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]
        if new:
            self._remember()
            if len(new) == 1:
                near = [p for p in self._drawn if abs(p[0] - new[0][0]) < 0.014 * (x1 - x0) and abs(p[1] - new[0][1]) < 0.022 * (y1 - y0)]
                self._drawn = [p for p in self._drawn if p != near[0]] if near else G.stroke(self._drawn, new)
            else:
                self._drawn = G.stroke(self._drawn, new)
            self._renew()

    @Slot(int, str)
    def axis(self, i: int, text: str) -> None:
        v = T.number(text)
        axes = [*self._axes]
        self._photo_error = ""
        try:
            if v is None:
                raise ValidationError("Escribe un número en los ejes.")
            axes[i] = v
            G.axes(axes)
        except ValidationError as exc:
            self._photo_error = str(exc).split(": ", 1)[-1]
            self.changed.emit()
            return
        self._axes = axes
        self._renew()

    @Slot()
    def toTable(self) -> None:  # noqa: N802
        """Los puntos leídos o dibujados, a la tabla: allí se pueden retocar y copiar."""
        r = self._reading()
        if r.points:
            xs = [p[0] for p in r.points]
            text = G.as_table(list(r.points), (max(xs) - min(xs)) / 1000 or 0.01, r.floor)
            self._source = "table"
            self.write(text)
            self._renew()

    # -- la función
    @Slot(str, str)
    def ask(self, what: str, text: str) -> None:
        if what in self._ask:
            self._ask[what] = text.strip()
            self.changed.emit()

    def _told(self, what: str) -> str:
        text, f = self._ask[what], self._found
        if not text or f is None or f.fit is None:
            return ""
        v = T.number(text)
        return "Escribe un número." if v is None else G.at(f, v) if what == "x" else G.when(f, v)

    @Slot(int)
    def work(self, i: int) -> None:
        if self._found and 0 <= i < len(self._found.work):
            self._maths.take(*self._found.work[i][1:])

    @Slot(result=bool)
    def copy(self) -> bool:
        if self._found is None or self._found.fit is None:
            return False
        QGuiApplication.clipboard().setText(self._found.fit.expr)
        return True

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f = self._found
        a = f.fit if f else None
        names = [c.title for c in self._table.columns]
        n = len(f.reading.points) if f else 0
        skipped = self._table.skipped
        return {"source": self._source, "sources": [{"id": i, "text": t} for i, t in SOURCES], "text": self._text, "columns": names, "x": self._x, "y": self._y, "error": self._message, "working": self.busy, "count": n,
                "read": ("" if not n else "1 punto" if n == 1 else f"{n} puntos") + (f". No se ha entendido {'la línea' if len(skipped) == 1 else 'las líneas'} {', '.join(map(str, skipped[:5]))}{' y otras' if len(skipped) > 5 else ''}" if skipped and self._source == "table" else ""),
                "enough": n >= 3, "ready": a is not None, "chosen": f.chosen if f else -1,
                "fits": [{"family": q.familia, "tex": G.formula_tex(q.expr), "show": q.expr.replace("*", "·").replace(".", ","), "r2": self._score(q.r2), "error": G.fmt(q.rms, 3), "first": i == 0} for i, q in enumerate(f.fits)] if f else [],
                "features": [{"name": k, "text": v} for k, v in f.features] if f else [], "work": [w[0] for w in f.work] if f else [], "note": f.note if f else "", "warn": f.warn if f else "", "worst": "" if not a else "Pasa por todos los puntos" if a.peor <= 1e-9 * max(abs(p[1]) for p in f.reading.points) or a.peor == 0 else f"Se separa de los puntos {G.fmt(a.peor, 3)} como mucho",
                "askX": self._ask["x"], "askY": self._ask["y"], "atX": self._told("x"), "atY": self._told("y"), "xName": f.reading.x if f else "x", "yName": f.reading.y if f else "y"}

    @staticmethod
    def _score(v: float) -> str:
        """R² sin redondear a 1 lo que no llega."""
        if v == 1:
            return "1"
        digits = 4 if v < 0.9995 else min(8, 2 - math.floor(math.log10(1 - v)))
        return f"{math.floor(v * 10**digits) / 10**digits:.{digits}f}".replace(".", ",").replace("-", "−")

    @Property("QVariant", notify=changed)
    def photo(self) -> dict:
        done = len(self._corners)
        curve = []
        try:
            axes = self._calibration()
        except ValidationError:
            axes = None
        if axes and self._source == "photo" and self._found:
            for run in self._found.curve:
                spots = [axes.place(*p) for p in run]
                curve.append([list(s) for s in spots if s and -0.5 < s[0] < 1.5 and -0.5 < s[1] < 1.5])
        return {"image": QUrl.fromLocalFile(self._file()).toString() if self._image is not None else "", "ratio": self._image.height() / self._image.width() if self._image is not None else 0.6,
                "corners": [{"u": u, "v": v, "text": _CORNERS[i]} for i, (u, v) in enumerate(self._corners)], "spots": [list(s) for s in self._spots], "curve": [c for c in curve if len(c) > 1], "values": self._values, "logs": self._logs, "names": list(_CORNERS),
                "step": f"Pulsa donde se lee {_STEPS[done]}." if done < 4 else "Escribe los cuatro valores de los ejes." if axes is None and not self._photo_error else "Pulsa encima de la curva." if self._tracing else "Pulsa sobre la curva para poner puntos. Si pulsas en uno, se quita." if axes else "",
                "calibrated": axes is not None, "tracing": self._tracing, "error": self._photo_error, "undo": bool(self._past)}

    @Property("QVariant", notify=changed)
    def board(self) -> dict:
        x0, x1, y0, y1 = self._axes
        f = self._found
        on = self._source == "draw" and f is not None
        return {"axes": self._axes, "words": [G.fmt(v, 6) for v in self._axes], "xs": [list(t) for t in G.ticks(x0, x1)], "ys": [list(t) for t in G.ticks(y0, y1, 6)], "points": [list(p) for p in self._drawn], "curve": [[list(p) for p in run] for run in f.curve] if on else [], "undo": bool(self._past), "error": self._photo_error}

    @Property("QVariant", notify=figured)
    def plot(self):
        f = self._found
        if f is None or len(f.reading.points) < 2:
            return None
        P, r = f.reading.points, f.reading
        ys = [p[1] for p in P]
        room = 0.6 * (max(ys) - min(ys))
        left, right = limites_redondos([_dec(p[0]) for p in P], 8)
        inside = [[p for p in run if left <= p[0] <= right and min(ys) - room <= p[1] <= max(ys) + room] for run in f.curve]
        low, high = limites_redondos([_dec(v) for v in ys] + [_dec(p[1]) for run in inside for p in run])
        axes = Ejes(r.x + (f" ({r.x_unit})" if r.x_unit else ""), r.y + (f" ({r.y_unit})" if r.y_unit else ""), x_min=left, x_max=right, y_min=low, y_max=high)
        out = [Curva("Datos", tuple((_dec(x), _dec(y)) for x, y in P), estilo="puntos", color="series0")]
        name = f.fit.familia if f.fit else ""
        for run in inside:
            if len(run) > 1:
                out.append(Curva(name, tuple((_dec(x), _dec(y)) for x, y in run), color="series1"))
                name = ""
        return axes, tuple(out), ()


__all__ = ["MathGraphBridge"]
