# SPDX-License-Identifier: MIT
"""El puente de «Desde una foto» (``logicphoto``): la imagen y sus arreglos, la lectura en otro hilo, lo que se corrige y a dónde va."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Property, QBuffer, QByteArray, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage, QImageReader, QPainter
from PySide6.QtWidgets import QFileDialog

from academic_core.application import digital_lectura_imagen as LI
from academic_core.application import logic_photo as P
from academic_core.errors import ValidationError

from .qml_bridge import Bridge

_SIDE, _UNDO = 6000, 12


def _png(image: QImage) -> bytes:
    box = QBuffer()
    box.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(box, "PNG")
    return bytes(box.data())


class LogicPhotoBridge(Bridge):
    changed = Signal()
    advanced = Signal()

    def __init__(self, nav, place, table, draw, waves, states, parent=None) -> None:
        super().__init__(parent)
        self.nav, self.place, self.table, self.draw, self.waves, self.states = nav, place, table, draw, waves, states
        self._kind = P.KINDS[0][0]
        self._image: QImage | None = None
        self._data, self._raw = b"", b""                    # lo que se lee y el fichero tal como se abrió
        self._past: list[tuple[QImage, bytes, bytes]] = []
        self._folder: TemporaryDirectory | None = None
        self._shots = 0
        self._tool, self._marks = "", []                    # crop: dos esquinas; paper: cuatro
        self._read: P.Read | None = None
        self._text, self._grid = "", []
        self._means: P.Meaning | None = None
        self._wrong, self._said = "", ("", "")              # lo que no se entiende, y (tono, texto) de la imagen
        self._out = ""
        self._asked, self._verdict = "", None
        self._missing: list[str] | None = None
        self._stop: LI.Cancelacion | None = None
        self._probe = Bridge(self)                          # mira qué hay instalado sin ocupar este puente
        self._clock = QTimer(self)
        self._clock.setInterval(200)
        self._clock.timeout.connect(self.advanced)

    @Slot()
    def start(self) -> None:
        """Qué falta para leer imágenes: se mira una vez y sin parar la pantalla."""
        if self._missing is None:
            self._probe.run(self._found_missing, P.missing)

    def _found_missing(self, missing: list[str]) -> None:
        self._missing = missing
        self.changed.emit()

    # -- la imagen
    @Slot()
    def browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una foto", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.tif *.tiff *.svg);;Todos (*)")
        if path:
            self.open(path)

    @Slot()
    def pasteClipboard(self) -> None:  # noqa: N802
        """Pega una captura del portapapeles (Win+Shift+S) directamente en el lector de foto digital."""
        from .qml_clipboard import clipboard_image_png

        raw = clipboard_image_png()
        if not raw:
            self._tell("bad", "No hay ninguna imagen en el portapapeles (captura con Win+Shift+S).")
            return
        img = QImage.fromData(QByteArray(raw), "PNG")
        if img.isNull():
            self._tell("bad", "No se pudo leer la imagen del portapapeles.")
            return
        self._load_image(img, raw)

    def _load_image(self, img: QImage, raw: bytes) -> None:
        if self._folder is None:
            self._folder = TemporaryDirectory(prefix="academicore-photo-")
        self._shots += 1
        self._image, self._data, self._raw = img, raw, raw
        Path(self._file()).write_bytes(raw)
        self._past, self._tool, self._marks = [], "", []
        self._read, self._text, self._grid, self._means = None, "", [], None
        self._wrong, self._out, self._asked, self._verdict = "", "", "", None
        self._tell("info", "Captura pegada desde el portapapeles. Pulsa «Leer» para reconocerla.")
        self.changed.emit()

    @Slot(str)
    def open(self, path: str) -> None:
        file = QUrl(path).toLocalFile() if path.startswith("file:") else path
        try:
            if Path(file).stat().st_size > P.MAX_BYTES:
                self._tell("bad", "La imagen pasa de 50 MB.")
                return
            raw = Path(file).read_bytes()
        except OSError:
            self._tell("bad", "No se ha podido abrir el fichero.")
            return
        reader = QImageReader(file)
        reader.setAutoTransform(True)
        self._place(reader.read(), raw)

    @Slot()
    def paste(self) -> None:
        self._place(QGuiApplication.clipboard().image())

    def _place(self, image: QImage, raw: bytes = b"") -> None:
        if self.busy:
            return
        if image.isNull() or min(image.width(), image.height()) < 10:
            self._tell("bad", "Eso no es una imagen que se pueda leer.")
            return
        if max(image.width(), image.height()) > _SIDE:
            image = image.scaled(_SIDE, _SIDE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        paper = QImage(image.size(), QImage.Format.Format_RGB888)
        paper.fill(Qt.GlobalColor.white)                    # lo transparente, sobre papel blanco
        with QPainter(paper) as brush:
            brush.drawImage(0, 0, image)
        self._past = []
        self._show_image(paper, _png(paper), raw)

    def _show_image(self, image: QImage, data: bytes, raw: bytes = b"") -> None:
        if self._folder is None:
            self._folder = TemporaryDirectory(prefix="academiccore-")
        for old in Path(self._folder.name).glob("*.png"):
            old.unlink(missing_ok=True)
        self._shots += 1
        Path(self._file()).write_bytes(data)
        self._image, self._data, self._raw = image, data, raw
        self._tool, self._marks = "", []
        self._forget()
        self.changed.emit()

    def _file(self) -> str:
        return str(Path(self._folder.name) / f"{self._shots}.png")

    def _forget(self) -> None:
        self._read, self._text, self._grid, self._means, self._wrong, self._said, self._verdict = None, "", [], None, "", ("", ""), None

    def _tell(self, tone: str, text: str) -> None:
        self._said = (tone, text)
        self.changed.emit()

    @Slot()
    def drop(self) -> None:
        if not self.busy:
            self._image, self._data, self._raw, self._past = None, b"", b"", []
            self._forget()
            self.changed.emit()

    # -- arreglarla
    @Slot(str)
    def tool(self, tool: str) -> None:
        self._tool, self._marks = "" if tool == self._tool else tool, []
        self._tell("", "")

    @Slot(float, float)
    def tap(self, u: float, v: float) -> None:
        """Una esquina. Con todas, se aplica."""
        if not self._tool or self._image is None or self.busy:
            return
        self._marks = [*self._marks, (min(1.0, max(0.0, u)), min(1.0, max(0.0, v)))]
        if len(self._marks) == (2 if self._tool == "crop" else 4):
            points = [(round(u * self._image.width()), round(v * self._image.height())) for u, v in self._marks]
            if self._tool == "crop":
                (a, b), (c, d) = points
                if min(abs(a - c), abs(b - d)) < 10:
                    self._marks = []
                    self._tell("bad", "Ese recorte es demasiado pequeño.")
                    return
                self._change(LI.recortar, (min(a, c), min(b, d), max(a, c), max(b, d)))
            else:
                self._change(LI.corregir_perspectiva, points)
            return
        self.changed.emit()

    @Slot(float, float, float, float)
    def crop(self, u0: float, v0: float, u1: float, v1: float) -> None:
        self._tool, self._marks = "crop", [(u0, v0)]
        self.tap(u1, v1)

    @Slot()
    def level(self) -> None:
        """Las líneas, horizontales."""
        self._change(lambda data: LI.enderezar(data)[0])

    @Slot()
    def findPaper(self) -> None:  # noqa: N802
        def corners(data: bytes) -> bytes:
            found = LI.proponer_esquinas(data)
            if found is None:
                raise ValidationError("No se ve el borde de la hoja. Marca tú sus cuatro esquinas.")
            return LI.corregir_perspectiva(data, found)
        self._change(corners)

    @Slot()
    def turn(self) -> None:
        if self._image is not None and not self.busy:
            from PySide6.QtGui import QTransform
            image = self._image.transformed(QTransform().rotate(90))
            self._changed(_png(image))

    def _change(self, fn, *args) -> None:
        if self._data:
            self.run(self._changed, fn, self._data, *args)
            self.changed.emit()

    def _changed(self, data: bytes) -> None:
        if data == self._data:
            self._tell("info", "No hacía falta: se queda igual.")
            return
        image = QImage.fromData(QByteArray(data)).convertToFormat(QImage.Format.Format_RGB888)
        self._past = [*self._past, (self._image, self._data, self._raw)][-_UNDO:]
        self._show_image(image, data)

    @Slot()
    def undo(self) -> None:
        if self._past and not self.busy:
            self._show_image(*self._past.pop())

    # -- leerla
    @Slot(str)
    def kind(self, kind: str) -> None:
        if kind in dict(P.KINDS) and kind != self._kind and not self.busy:
            self._kind = kind
            self._forget()
            self.changed.emit()

    @Slot()
    def read(self) -> None:
        if self._data and not self.busy:
            self._forget()
            self._tool, self._marks = "", []
            self._stop = LI.Cancelacion()
            self.run(self._have, P.look, self._data, self._raw, self._kind, self._stop)
            self._clock.start()
            self.changed.emit()

    @Slot()
    def halt(self) -> None:
        if self._stop is not None:
            self._stop.cancelar()

    def _have(self, read: P.Read) -> None:
        self._read = read
        self._kind = read.kind
        self._text, self._grid = read.text, [list(r) for r in read.grid]
        self._again()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        self.clearError()
        self._tell("info" if isinstance(exc, LI.Cancelado) else "bad", "Lectura parada." if isinstance(exc, LI.Cancelado) else P.failure(exc))

    def _release(self) -> None:
        self._clock.stop()
        self._stop = None
        super()._release()
        self.changed.emit()

    @Property(int, notify=advanced)
    def progress(self) -> int:
        return self._stop.avance if self._stop is not None else 0

    # -- corregirla
    def _again(self) -> None:
        self._means, self._wrong, self._verdict = None, "", None
        r = self._read
        try:
            self._means = P.understand(self._kind, self._text, self._grid, r.design if r else None)
        except ValidationError as exc:
            self._wrong = P.failure(exc)
        outs = [n for n, _t in self._means.outs] if self._means else []
        if self._out not in outs:
            self._out = outs[0] if outs else ""
        self.changed.emit()

    @Slot(str)
    def write(self, text: str) -> None:
        if self._read is not None and text != self._text:
            self._text = text
            self._again()

    @Slot(int, int, str)
    def cell(self, row: int, col: int, text: str) -> None:
        if 0 <= row < len(self._grid) and 0 <= col < len(self._grid[row]) and self._grid[row][col] != text.strip():
            self._grid[row][col] = text.strip()
            self._again()

    @Slot(str)
    def out(self, name: str) -> None:
        self._out, self._verdict = name, None
        self.changed.emit()

    @Slot(str)
    def compare(self, text: str) -> None:
        self._asked = text
        if self._means is not None and text.strip():
            try:
                self._verdict = P.compare(self._means, self._out, text)
            except ValidationError as exc:
                self._verdict = (False, P.failure(exc))
        else:
            self._verdict = None
        self.changed.emit()

    # -- a dónde va
    @Slot()
    def toTable(self) -> None:  # noqa: N802
        if self._means is not None and self._means.table:
            self.table.go("study")
            self.table.write(self._means.table)
            self.place.go("table")

    @Slot()
    def toDraw(self) -> None:  # noqa: N802
        if self._means is None or self._means.draw is None:
            return
        try:
            design = self._means.draw()
        except (ValidationError, ValueError) as exc:
            self._wrong = P.failure(exc)
            self.changed.emit()
            return
        self.draw.take(design)
        self.place.go("draw")

    @Slot()
    def toWaves(self) -> None:  # noqa: N802
        if self._means is not None and self._means.waves:
            self.waves.take(self._means.waves, "Leído de una foto")
            self.place.go("waves")

    @Slot()
    def toStates(self) -> None:  # noqa: N802
        if self._kind == "diagrama_estados" and self._means is not None:
            try:
                self.states.take(self._text)
            except (ValidationError, ValueError) as exc:
                self._wrong = P.failure(exc)
                self.changed.emit()
                return
            self.place.go("states")

    @Slot()
    def trace(self) -> None:
        """La foto, de fondo en el logigrama para calcarla."""
        if self._image is not None:
            self.draw.trace(self._image)
            self.place.go("draw")

    @property
    def picture(self) -> bytes:
        """Para un documento: como se ha dejado, y no más ancha de lo que cabe bien en una hoja."""
        if self._image is None:
            return b""
        return self._data if self._image.width() <= 1600 else _png(self._image.scaledToWidth(1600, Qt.TransformationMode.SmoothTransformation))

    # -- lo que se ve
    @Property("QVariant", constant=True)
    def kinds(self) -> list:
        return [{"id": k, "text": t} for k, t in P.KINDS]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        i, r, m = self._image, self._read, self._means
        w, h = (i.width(), i.height()) if i is not None else (1, 1)
        out = {"image": QUrl.fromLocalFile(self._file()).toString() if i is not None else "", "ratio": h / w, "size": f"{w} × {h}" if i is not None else "", "kind": self._kind, "help": P.HELP[self._kind], "how": P.HOW[self._kind],
               "tool": self._tool, "marks": [list(p) for p in self._marks], "undo": bool(self._past), "missing": [s.replace("«", "").replace("»", "") for s in self._missing or []],
               "said": self._said[1], "tone": self._said[0], "read": r is not None, "exact": bool(r and r.design), "reading": self._stop is not None,
               "boxes": [{"u": b.x0 / w, "v": b.y0 / h, "w": (b.x1 - b.x0) / w, "h": (b.y1 - b.y0) / h, "text": str(b.texto), "doubt": bool(b.dudoso)} for b in r.boxes] if r else [],
               "notes": [{"tone": t, "text": s} for t, s in r.notes] if r else [], "text": self._text, "grid": self._grid, "wrong": self._wrong, "asked": self._asked,
               "verdict": self._verdict[1] if self._verdict else "", "good": bool(self._verdict and self._verdict[0]),
               "outs": [], "out": self._out, "facts": [], "heads": [], "rows": [], "states": "", "table": False, "draws": False, "waves": False, "compares": False}
        if m is not None:
            out |= {"outs": [{"id": n, "text": t} for n, t in m.outs], "facts": [{"name": n, "value": v, "note": ""} for n, v in m.facts if v], "heads": list(m.heads), "rows": [list(x) for x in m.rows], "states": m.states,
                    "table": bool(m.table), "draws": m.draw is not None, "waves": bool(m.waves), "compares": bool(m.sides)}
        return out


__all__ = ["LogicPhotoBridge"]
