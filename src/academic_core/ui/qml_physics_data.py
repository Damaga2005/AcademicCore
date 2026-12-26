# SPDX-License-Identifier: MIT
"""El puente de «Datos medidos»: la tabla, sus errores, la ley que siguen y la magnitud que se buscaba. Las cuentas son de ``application.physics_data``."""

from __future__ import annotations

import math
from dataclasses import asdict, replace

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from academic_core.application import physics_data as X
from academic_core.application.physics_desk import shown
from academic_core.application.point_table import Table, parse, read_file
from academic_core.errors import ValidationError

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved
from .qml_math import _dec
from .qml_physics import scaled

_BARS = 80                                                  # con más medidas, las barras de error taparían los puntos
_TURNS = (("", "tal cual"), ("cuadrado", "al cuadrado"), ("raiz", "su raíz"), ("inversa", "su inversa"), ("inversa_cuadrado", "inversa del cuadrado"), ("ln", "su logaritmo"), ("seno", "su seno"))


class PhysicsDataBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "learn/physics/data"

    def __init__(self, nav, desk, parent=None) -> None:
        self._desk = desk
        self._ask = X.Ask("")
        self._truth = ""
        self._table: Table = parse("")
        self._found: X.Study | None = None
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        ask = X.Ask(**(d["ask"] | {"known": tuple((str(a), str(b)) for a, b in d["ask"]["known"])}))
        if ask.turn_x not in X.TURNS or ask.turn_y not in X.TURNS or ask.law and ask.law not in X.LAWS:
            return
        self._table, self._ask, self._truth = parse(ask.text), ask, str(d["truth"])

    def _save(self) -> None:
        self._keep({"ask": asdict(self._ask), "truth": self._truth})

    def _job(self) -> tuple:
        return (self._ask,), X.study, self._ask

    def _put(self, found: X.Study) -> None:
        self._found = found
        self._save()

    def _renew(self) -> None:
        if self.busy:
            self.cancel()
        if not self._ask.text.strip():
            self._found, self._message = None, ""
            self._save()
            self.changed.emit()
            self.figured.emit()
            return
        self._again()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            self._found = None
            if isinstance(exc, ValidationError):
                self._message = self._desk._said(exc)
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._renew()

    def _change(self, **what) -> None:
        self._ask = replace(self._ask, **what)
        self._renew()

    # -- la tabla
    @Slot(str)
    def write(self, text: str) -> None:
        if text == self._ask.text:
            return
        try:
            table = parse(text)
        except ValidationError as exc:
            self._message = self._desk._said(exc)
            self.changed.emit()
            return
        same = [c.title for c in table.columns] == [c.title for c in self._table.columns]
        self._table = table
        if same:
            self._change(text=text)
            return
        self._truth = ""
        self._ask = X.Ask(text)
        self._columns(0, min(1, max(0, len(table.columns) - 1)))

    @Slot()
    def fromPhoto(self) -> None:  # noqa: N802
        path, _f = QFileDialog.getOpenFileName(None, "Tabla de medidas desde foto", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;Todos (*)")
        if path:
            self.fromPhotoFile(path)

    @Slot(str)
    def fromPhotoFile(self, path: str) -> None:  # noqa: N802
        from pathlib import Path

        from academic_core.application import table_ocr as T

        try:
            res = T.leer_tabla_imagen(Path(path).read_bytes())
        except Exception as exc:  # noqa: BLE001
            self._message = str(exc)
            self.changed.emit()
            return
        self._truth = ""
        self.write(res.csv_texto)

    @Slot()
    def fromClipboard(self) -> None:  # noqa: N802
        from academic_core.application import table_ocr as T

        from .qml_clipboard import clipboard_image_png

        data = clipboard_image_png()
        if not data:
            self._message = "No hay ninguna imagen en el portapapeles (captura con Win+Shift+S)."
            self.changed.emit()
            return
        try:
            res = T.leer_tabla_imagen(data)
        except Exception as exc:  # noqa: BLE001
            self._message = str(exc)
            self.changed.emit()
            return
        self._truth = ""
        self.write(res.csv_texto)

    def _columns(self, x: int, y: int) -> None:
        """Otras columnas: si la tabla trae la de sus errores, se usa."""
        of = [X.error_column(self._table, i) if i < len(self._table.columns) else -1 for i in (x, y)]
        self._change(x=x, y=y, turn_x="", turn_y="", law="", target="", err_x=f"col:{of[0]}" if of[0] >= 0 else "", err_y=f"col:{of[1]}" if of[1] >= 0 else "")

    @Slot(int, int)
    def columns(self, x: int, y: int) -> None:
        n = len(self._table.columns)
        if 0 <= x < n and 0 <= y < n and x != y:
            self._columns(x, y)
        else:
            self.changed.emit()

    @Slot(str)
    def practice(self, pid: str) -> None:
        if pid in {p.id for p in X.PRACTICES}:
            self._ask, self._truth = X.practice(pid)
            self._table = parse(self._ask.text)
            self._renew()

    @Slot()
    def blank(self) -> None:
        """Quita los datos simulados y deja la cabecera, los ejes y la ley de la práctica, para poner los medidos."""
        head = self._ask.text.partition("\n")[0]
        if self._truth:
            n = head.count(",") + 1
            self._table = replace(parse(head + "\n" + ", ".join(["0"] * n)), rows=[])
            listed = {f"err_{k}": e if e.startswith("col:") else "" for k, e in (("x", self._ask.err_x), ("y", self._ask.err_y))}
            self._ask, self._truth = replace(self._ask, text=head + "\n", **listed), ""
            self._renew()

    @Slot()
    def browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una tabla", "", "Tablas (*.csv *.txt *.tsv *.dat);;Todos (*)")
        if path:
            self.open(path)

    @Slot(str)
    def open(self, path: str) -> None:
        try:
            self.write(read_file(QUrl(path).toLocalFile() if path.startswith("file:") else path))
        except ValidationError as exc:
            self._message = self._desk._said(exc)
            self.changed.emit()

    # -- lo que se elige
    @Slot(str, str)
    def turn(self, axis: str, how: str) -> None:
        if how in X.TURNS:
            self._change(**{f"turn_{axis}": how}, law="")

    @Slot(str, str)
    def error(self, axis: str, text: str) -> None:
        if getattr(self._ask, f"err_{axis}") != text:
            self._change(**{f"err_{axis}": text})

    @Slot(str)
    def choose(self, law: str) -> None:
        if law in X.LAWS and law != self._ask.law:
            self._change(law=law, target="")

    @Slot(str, str)
    def know(self, name: str, text: str) -> None:
        if name in X.KNOWN:
            self._change(known=tuple({**dict(self._ask.known), name: text}.items()))

    @Slot(str)
    def aim(self, text: str) -> None:
        if text != self._ask.target:
            self._change(target=text)

    @Slot()
    def motion(self) -> None:
        """Posición frente a tiempo, a la operación del motor que saca velocidades y aceleraciones entre medidas."""
        if self.view["motion"]:
            x, y = (self._table.columns[i] for i in (self._ask.x, self._ask.y))
            rows = sorted(self._found.points)
            self._desk.take("analisis_datos_discretos_1d", "", {"t": [a * X.kind(x.unit)[1] for a, _b in rows], "x": [b * X.kind(y.unit)[1] for _a, b in rows]})

    @Slot(result=bool)
    def copy(self) -> bool:
        text = X.report(self._found) if self._found else ""
        if text:
            QGuiApplication.clipboard().setText(text)
        return bool(text)

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        a, t, s = self._ask, self._table, self._found
        n = len(t.columns)
        cols = [c.title for c in t.columns]
        out = {"text": a.text, "columns": cols, "x": a.x, "y": a.y, "working": self.busy, "error": self._message, "truth": self._truth, "practices": [{"id": p.id, "text": p.name} for p in X.PRACTICES],
               "axes": [{"id": k, "title": "Eje x" if k == "x" else "Eje y", "column": i, "turn": turn, "error": err, "unit": t.columns[i].unit if i < n else ""} for k, i, turn, err in (("x", a.x, a.turn_x, a.err_x), ("y", a.y, a.turn_y, a.err_y))] if n > 1 else [],
               "turns": [{"id": i, "text": q} for i, q in _TURNS], "read": "", "fits": [], "ready": False, "motion": False, "few": False}
        rows = len(t.rows)
        if rows:
            out["read"] = ("1 medida" if rows == 1 else f"{rows} medidas") + (f". No se entiende {'la línea' if len(t.skipped) == 1 else 'las líneas'} {', '.join(map(str, t.skipped[:5]))}{' y otras' if len(t.skipped) > 5 else ''}" if t.skipped else "")
        if s is None:
            return out
        if s.dropped:
            out["read"] += f". {s.dropped} sin usar: no se puede hacer esa operación con ellas"
        out["few"] = 0 < rows and not s.fits
        if s.fit is None:
            return out
        fit = s.fit
        best = s.fits[0][0].bic
        m = s.meaning
        return out | {"ready": True, "law": fit.ley, "lawName": X.LAWS[fit.ley][0], "tex": s.formula, "title": m.title if m else "", "note": m.note if m else "",
                      "fits": [{"id": f.ley, "cells": [X.LAWS[f.ley][0], q.title if q else "", (shown(f.ji2 / f.grados, 3) if f.grados else "—") if f.con_errores else shown(f.r2, 5)], "far": f.bic - best} for f, q in self._shown(s)],
                      "score": "χ²/ν" if fit.con_errores else "R²", "params": [{"name": p.label, "value": X.said(p), "note": ""} for p in s.params], "lines": [{"name": p.label, "value": X.said(p)} for p in s.lines],
                      "wants": [{"id": i, "label": d.label, "unit": d.unit, "value": text} for i, d, text in s.wants], "target": a.target, "targetOf": s.lines[0].label if s.lines else "", "targetUnit": s.lines[0].unit if s.lines else "", "compared": s.compared,
                      "verdict": [{"level": i, "text": q} for i, q in s.verdict], "motion": bool(m) and not a.turn_x and not a.turn_y and X.kind(t.columns[a.x].unit)[0] == "s" and X.kind(t.columns[a.y].unit)[0] == "m" and len({p[0] for p in s.points}) == len(s.points) > 2}

    @staticmethod
    def _shown(s: X.Study) -> list:
        """Las cinco que mejor van, y las que tienen sentido con esas unidades y no van mucho peor."""
        keep = [f for i, f in enumerate(s.fits) if i < 5 or f[1] and f[1].x != "*" and f[0].bic - s.fits[0][0].bic < 30]
        return keep if s.fits[s.now] in keep else [*keep, s.fits[s.now]]

    def _axes(self, s: X.Study, ys: list[float], y_name: str, y_unit: str, xs: list[float]) -> Ejes:
        low, high = limites_redondos([_dec(min(ys)), _dec(max(ys) if max(ys) > min(ys) else min(ys) + 1)])
        (nx, ux), (ny, uy) = scaled(s.x_name, s.x_unit), scaled(y_name, y_unit)
        return Ejes(nx, ny, x_min=_dec(min(xs)), x_max=_dec(max(xs)), y_min=low, y_max=high, unidad_x=ux, unidad_izq=uy)

    @staticmethod
    def _bars(points: list, ux: list, uy: list) -> list[Curva]:
        if len(points) > _BARS:
            return []
        out = [Curva("", ((_dec(x), _dec(y - u)), (_dec(x), _dec(y + u))), color="series0") for (x, y), u in zip(points, uy, strict=True) if u]
        return out + [Curva("", ((_dec(x - u), _dec(y)), (_dec(x + u), _dec(y))), color="series0") for (x, y), u in zip(points, ux, strict=True) if u]

    @Property("QVariant", notify=figured)
    def plot(self):
        s = self._found
        if s is None or not s.points or len({p[0] for p in s.points}) < 2:
            return None
        ys = [y + k * u for (_x, y), u in zip(s.points, s.uy, strict=True) for k in (-1, 1)]
        line = X.curve(s) if s.fit else []
        wide = max(ys) - min(ys) or 1.0
        line = [(x, y) for x, y in line if math.isfinite(y) and min(ys) - 0.6 * wide <= y <= max(ys) + 0.6 * wide]
        xs = [p[0] + k * u for p, u in zip(s.points, s.ux, strict=True) for k in (-1, 1)] + [p[0] for p in line]
        curves = [Curva("Medidas", tuple((_dec(x), _dec(y)) for x, y in s.points), estilo="puntos", color="series0"), *self._bars(s.points, s.ux, s.uy)]
        if len(line) > 1:
            curves.append(Curva(X.LAWS[s.fit.ley][0], tuple((_dec(x), _dec(y)) for x, y in line), color="series1"))
        return self._axes(s, ys + [p[1] for p in line], s.y_name, s.y_unit, xs), tuple(curves), ()

    @Property("QVariant", notify=figured)
    def rest(self):
        """Los residuos: lo que se separa cada medida de la ley."""
        s = self._found
        if s is None or s.fit is None or not s.fit.grados or s.fit.desviacion <= 1e-12 * max(abs(p[1]) for p in s.points):
            return None
        pts = [(p[0], r) for p, r in zip(s.points, s.fit.residuos, strict=True)]
        top = max(abs(r) + u for (_x, r), u in zip(pts, s.uy, strict=True)) * 1.05
        xs = [p[0] for p in pts]
        zero = Curva("", ((_dec(min(xs)), _dec(0.0)), (_dec(max(xs)), _dec(0.0))), estilo="discontinua", color="series1")
        return self._axes(s, [-top, top], "Medida − ley", s.y_unit, xs), (Curva("Residuos", tuple((_dec(x), _dec(r)) for x, r in pts), estilo="puntos", color="series0"), *self._bars(pts, [0.0] * len(pts), s.uy), zero), ()


__all__ = ["PhysicsDataBridge"]
