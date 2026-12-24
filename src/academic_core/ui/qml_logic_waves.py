# SPDX-License-Identifier: MIT
"""El puente de los cronogramas (``logicwaves``): lo que se dibuja, lo que se mira y la corrección. Las cuentas son de ``application.logic_waves``."""

from __future__ import annotations

import json
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from academic_core.application import logic_waves as W
from academic_core.application import wave_vcd
from academic_core.application.logic_netlist import Net, read

from .qml_devices import _Saved

_KEPT = 60_000                                              # un fichero mayor no se guarda para la próxima vez


def _work(text: str, drawn: dict, times: dict, file: str, unit: str) -> tuple:
    found = W.capture(file, unit) if file else W.simulate(text, drawn, times)
    return found, W.measures(found), W.blips(found)


class LogicWavesBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/waves"

    def __init__(self, nav, place, table, parent=None) -> None:
        self.place, self.table = place, table
        self._times = {k: v[1] for k, v in W.TIMES.items()}
        self._n, self._radix, self._mode, self._every = 16, "hex", "see", 1
        self._mine: dict[str, str] = {}
        self._marks: list[Decimal] = []
        self._file, self._file_name, self._unit = "", "", ""
        self._found: W.Found | None = None
        self._facts: tuple[list, list] = ([], [])
        self._refused, self._graded = "", {}
        self._view: tuple[Decimal, Decimal] | None = None   # el trozo que se ve; None, todo
        self._picked, self._cell = (-1, -1, -1, -1), (-1, -1)
        self._example = 0
        self._read: list[dict] = []                         # lo que se ha leído de un bus serie (qml_logic_serial.py)
        self._take(*W.EXAMPLES[0][1:])
        super().__init__(nav, parent)

    def _take(self, text: str, given: dict | None = None) -> None:
        net = read(text)
        old = getattr(self, "_drawn", {})
        self._net: Net = net
        self._text = text
        self._drawn = W.usual(net, self._n, given) if given is not None else W.fitted(old, net, self._n)
        self._mine = {k: v for k, v in self._mine.items() if k in net.made}
        self._loose()

    def _loose(self) -> None:
        self._picked, self._cell, self._graded, self._refused = (-1, -1, -1, -1), (-1, -1), {}, ""

    # -- guardar
    def _load(self, d: dict) -> None:
        n, times = int(d["n"]), {k: str(d["times"][k]) for k in W.TIMES}
        if n not in W.SLOTS or any(set(str(v)) - {"0", "1"} or len(str(v)) != n for v in d["drawn"].values()):
            return
        for k, v in times.items():
            W.moment(v, k)
        net = read(str(d["text"]))
        self._n, self._times, self._text, self._net = n, times, str(d["text"]), net
        self._drawn = W.fitted({str(k): str(v) for k, v in d["drawn"].items()}, net, n)
        self._mine = {k: str(v) for k, v in d["mine"].items() if k in net.made and len(str(v)) == n and not set(str(v)) - set("01?")}
        self._radix = d["radix"] if d["radix"] in W.RADIX else "hex"
        self._example = int(d["example"])
        self._mode = "draw" if d["mode"] == "draw" else "see"
        self._file, self._file_name, self._unit = str(d["file"]), str(d["file_name"]), d["unit"] if d["unit"] in W.UNITS else ""

    def _save(self) -> None:
        keep = len(self._file) <= _KEPT
        self._keep({"n": self._n, "times": self._times, "text": self._text, "drawn": self._drawn, "mine": self._mine, "radix": self._radix, "mode": self._mode, "example": self._example,
                    "file": self._file if keep else "", "file_name": self._file_name if keep else "", "unit": self._unit if keep else ""})

    # -- calcular
    def _job(self) -> tuple:
        args = (self._text, dict(self._drawn), dict(self._times), self._file, self._unit)
        return (json.dumps(args, sort_keys=True),), _work, *args

    def _put(self, found: tuple) -> None:
        self._found, *facts = found
        self._facts = tuple(facts)
        self._marks = [t for t in self._marks if t <= self._found.end]
        if self._view and self._view[1] > self._found.end:
            self._view = None
        self._save()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            self.clearError()
            self._message = W.failure(exc)
            self._found, self._facts = None, ([], [])
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    def _renew(self) -> None:
        self._graded, self._refused = {}, ""
        self._again()

    def _look(self) -> None:
        self._save()
        self.changed.emit()
        self.figured.emit()

    def _refuse(self, exc) -> None:
        self._refused = W.failure(exc)
        self.changed.emit()

    # -- lo que miran otras partes
    @property
    def found(self) -> W.Found | None:
        return self._found

    @property
    def text(self) -> str:
        return self._text

    @property
    def drawn(self) -> dict[str, str]:
        return dict(self._drawn)

    def refuse(self, exc) -> None:
        self._refuse(exc)

    # -- el circuito
    @Slot(str)
    def write(self, text: str) -> None:
        if text == self._text and not self._refused:
            return
        try:
            self._take(text)
        except Exception as exc:  # noqa: BLE001 - se dice y se queda lo que había
            self._refuse(exc)
            return
        self._renew()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(W.EXAMPLES):
            self._mine, self._marks, self._view, self._file = {}, [], None, ""
            self._example = i
            self._take(*W.EXAMPLES[i][1:])
            self._renew()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name not in W.TIMES or text == self._times[name]:
            return
        try:
            W.moment(text, name)
        except Exception as exc:  # noqa: BLE001
            self._refuse(exc)
            return
        self._times[name], self._view, self._marks = text, None, []
        self._renew()

    @Slot(int)
    def size(self, n: int) -> None:
        if n in W.SLOTS and n != self._n:
            self._n, self._view = n, None
            self._drawn = W.fitted(self._drawn, self._net, n)
            self._mine = {k: (v + "?" * n)[:n] for k, v in self._mine.items()}
            self._loose()
            self._renew()

    # -- dibujar
    def _rows(self) -> list[tuple[str, str]]:
        """Cada fila: qué es (``input``, ``made``, ``bus``, ``mine``, ``seen``) y su nombre."""
        f = self._found
        if f is None:
            return []
        if f.net is None:
            names, out = list(f.tracks), []
        else:
            names, out = [*f.net.inputs, *f.net.made], []
        first = {next(x for x in names if x in m): b for b, m in f.buses.items()}
        for x in names:
            hidden = self._mode == "draw" and f.net is not None and x in f.net.made
            if x in first and not hidden:
                out.append(("bus", first[x]))
            if not hidden:
                out.append((f.tracks[x].kind, x))
            else:
                out.append(("mine", x))
                if x in self._graded:
                    out.append(("made", x))
        return out

    @Slot(int, int)
    def tap(self, row: int, slot: int) -> None:
        """Un tramo de una entrada cambia; en una salida que se dibuja, 0, 1 o nada."""
        rows = self._rows()
        if not (self._editable(row) and 0 <= slot < self._n):
            return
        kind, name = rows[row]
        self._picked = (-1, -1, -1, -1)
        if kind == "input":
            self._drawn = W.painted(self._drawn, [name], slot, slot, "flip")
            self._renew()
        elif kind == "mine":
            old = self._mine.get(name, "?" * self._n)
            self._mine[name] = old[:slot] + {"?": "1", "1": "0", "0": "?"}[old[slot]] + old[slot + 1:]
            self._graded = {}
            self._look()

    def _editable(self, row: int) -> bool:
        """También que lo que se ve sea del circuito de ahora: mientras se calcula el nuevo, sigue el anterior."""
        rows, f = self._rows(), self._found
        return f is not None and f.net is not None and f.net.texts == self._net.texts and f.end == f.step * self._n and 0 <= row < len(rows) and rows[row][0] in ("input", "mine")

    @Slot(int, int, int, int)
    def select(self, r0: int, c0: int, r1: int, c1: int) -> None:
        r0, r1 = sorted((r0, r1))
        rows = [r for r in range(max(0, r0), r1 + 1) if self._editable(r)]
        if rows and self._found is not None and self._found.net is not None:
            self._picked = (rows[0], max(0, min(c0, c1)), rows[-1], min(self._n - 1, max(c0, c1)))
            self.changed.emit()

    @Slot()
    def unselect(self) -> None:
        self._picked = (-1, -1, -1, -1)
        self.changed.emit()

    @Slot(str)
    def fill(self, how: str) -> None:
        """Rellena lo elegido; sin nada elegido, la fila de la casilla o la primera entrada entera."""
        r0, c0, r1, c1 = self._picked
        rows = self._rows()
        if r0 < 0:
            r0 = r1 = self._cell[0] if self._editable(self._cell[0]) else next((i for i, r in enumerate(rows) if r[0] == "input" and self._editable(i)), -1)
            c0, c1 = 0, self._n - 1
        if r0 < 0 or not self._editable(r0) or how not in ("0", "1", "flip", "clock", "count"):
            return
        chosen = [rows[r] for r in range(r0, min(r1, len(rows) - 1) + 1)]
        inputs = [x for k, x in chosen if k == "input"]
        mine = [x for k, x in chosen if k == "mine"]
        if inputs:
            self._drawn = W.painted(self._drawn, inputs, c0, c1, how, self._every)
        if mine:
            blank = {x: self._mine.get(x, "?" * self._n).replace("?", "0" if how == "flip" else "?") for x in mine}
            self._mine |= W.painted(blank, mine, c0, c1, how, self._every)
        self._renew()

    @Slot(str)
    def every(self, text: str) -> None:
        if text.strip().isdigit() and 1 <= int(text) <= 64:
            self._every = int(text)
        self.changed.emit()

    @Slot()
    def redraw(self) -> None:
        """Las entradas, otra vez como al principio."""
        given = W.EXAMPLES[self._example][2] if self._which() >= 0 else {}
        self._drawn, self._mine = W.usual(self._net, self._n, given), {}
        self._loose()
        self._renew()

    # -- con el teclado
    @Slot(int, int)
    def step(self, down: int, right: int) -> None:
        rows = self._rows()
        free = [i for i in range(len(rows)) if self._editable(i)]
        if not free:
            return
        r, c = self._cell
        if r < 0:
            self._cell = (free[0], 0)
        else:
            at = free.index(r) if r in free else 0
            self._cell = (free[min(max(at + down, 0), len(free) - 1)], min(max(c + right, 0), self._n - 1))
        self.changed.emit()

    @Slot()
    def press(self) -> None:
        if self._cell[0] >= 0:
            self.tap(*self._cell)

    @Slot()
    def drop(self) -> None:
        self._cell = (-1, -1)
        self.changed.emit()

    # -- mirar
    @Slot(float)
    def mark(self, time: float) -> None:
        """Una marca; con dos puestas, se mueve la más cercana. Se pega al flanco más cercano."""
        f = self._found
        if f is None:
            return
        t = Decimal(str(time))
        a, b = self._window()
        near = min((e[0] for track in f.tracks.values() for e in track.edges), key=lambda e: abs(e - t), default=None)
        if near is not None and abs(near - t) <= (b - a) / 100:
            t = near
        elif f.step is not None:
            t = t.quantize(Decimal("0.01"))
        if len(self._marks) < 2:
            self._marks.append(t)
        else:
            self._marks[min((0, 1), key=lambda i: abs(self._marks[i] - t))] = t
        self._marks.sort()
        self.changed.emit()

    @Slot()
    def unmark(self) -> None:
        self._marks = []
        self.changed.emit()

    def _window(self) -> tuple[Decimal, Decimal]:
        return self._view or (Decimal(0), self._found.end if self._found else Decimal(1))

    @Slot(float)
    def zoom(self, times: float) -> None:
        """Acerca (>1) o aleja, sobre las marcas o el centro."""
        if self._found is None:
            return
        end = self._found.end
        a, b = self._window()
        here = [m for m in self._marks if a <= m <= b]
        middle = sum(here) / len(here) if here else (a + b) / 2
        wide = min(end, max(end / 2000, (b - a) / Decimal(str(times))))
        a = min(max(Decimal(0), middle - wide / 2), end - wide)
        self._view = None if wide >= end else (a, a + wide)
        self.changed.emit()

    @Slot(float)
    def pan(self, share: float) -> None:
        """Mueve la vista: ``share`` va de 0 (el principio) a 1 (el final)."""
        if self._view and self._found:
            wide = self._view[1] - self._view[0]
            a = (self._found.end - wide) * Decimal(str(min(1, max(0, share))))
            self._view = (a, a + wide)
            self.changed.emit()

    def overlay(self, rows: list[dict]) -> None:
        """Filas de debajo que no son señales: ``name`` y ``runs`` en ns."""
        if rows != self._read:
            self._read = rows
            self.changed.emit()

    def frame(self, a: Decimal, b: Decimal) -> None:
        """Enseña de ``a`` a ``b`` con algo de sitio a los lados, y pone las marcas."""
        if self._found is None or b <= a:
            return
        end, room = self._found.end, (b - a) / 2
        x, y = max(Decimal(0), a - room), min(end, b + room)
        self._view = None if y - x >= end else (x, y)
        self._marks = [a, min(b, end)]
        self._look()

    @Slot(str)
    def radix(self, radix: str) -> None:
        if radix in W.RADIX:
            self._radix = radix
            self._look()

    # -- a mano
    @Slot(str)
    def mode(self, mode: str) -> None:
        if mode in ("see", "draw") and mode != self._mode:
            self._mode = mode
            self._loose()
            self._look()

    @Slot()
    def grade(self) -> None:
        f = self._found
        if f is not None and f.net is not None and f.net.texts == self._net.texts:
            self._graded = {x: W.marked(f, x, self._mine[x]) for x in f.net.made if len(self._mine.get(x, "")) == int(f.end / f.step) and set(self._mine.get(x, "?")) & {"0", "1"}}
            self._refused = "" if self._graded else "Dibuja antes algún tramo de una salida."
            self.changed.emit()

    @Slot(str)
    def solve(self, name: str) -> None:
        f = self._found
        if f is not None and f.net is not None and name in f.net.made and name in self._net.made:
            self._mine[name] = W.expected(f, name).replace("X", "?")
            self.grade()
            self._look()

    # -- ficheros
    @Slot()
    def browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una captura", "", "Capturas (*.csv *.txt *.tsv *.vcd);;Todos (*)")
        if path:
            self.open(path)

    @Slot(str)
    def open(self, path: str) -> None:
        file = Path(QUrl(path).toLocalFile() if path.startswith("file:") else path)
        try:
            if file.stat().st_size > wave_vcd.MAX_VCD * 2:
                raise ValueError("El fichero es demasiado grande: hasta 2 MB.")
            text = file.read_text(encoding="utf-8-sig")
            W.capture(text)
        except OSError:
            self._refuse(ValueError("No se ha podido leer el fichero."))
            return
        except UnicodeDecodeError:
            self._refuse(ValueError("El fichero no es de texto."))
            return
        except Exception as exc:  # noqa: BLE001
            self._refuse(exc)
            return
        self.take(text, file.name)

    def take(self, text: str, name: str) -> None:
        """Un CSV con tiempo, o un VCD, ya comprobado."""
        self._file, self._file_name, self._unit = text, name, ""
        self._marks, self._view = [], None
        self._loose()
        self._renew()

    @Slot(str)
    def unit(self, unit: str) -> None:
        if self._file and unit in W.UNITS:
            self._unit, self._marks, self._view = unit, [], None
            self._renew()

    @Slot()
    def closeFile(self) -> None:  # noqa: N802
        self._file, self._file_name, self._marks, self._view = "", "", [], None
        self._renew()

    @Slot(str)
    def export(self, kind: str) -> None:
        if self._found is None or kind not in ("csv", "vcd"):
            return
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar el cronograma", f"cronograma.{kind}", "Tabla (*.csv)" if kind == "csv" else "Ondas (*.vcd)")
        if path:
            self.saveTo(path, kind)

    @Slot(str, str)
    def saveTo(self, path: str, kind: str) -> None:  # noqa: N802
        try:
            Path(path).write_text(W.as_csv(self._found) if kind == "csv" else W.as_vcd(self._found), encoding="utf-8")
            self.said.emit("Cronograma guardado")
        except OSError:
            self._refuse(ValueError("No se ha podido guardar ahí."))

    @Slot()
    def copy(self) -> None:
        if self._found is not None:
            QGuiApplication.clipboard().setText(W.as_csv(self._found))
            self.said.emit("Cronograma copiado, para una hoja de cálculo")

    # -- a la tabla de verdad
    def _table_inputs(self, out: str) -> tuple[str, ...]:
        f = self._found
        return f.net.inputs if f.net else tuple(x for x in f.tracks if x != out)

    @Slot(str)
    def toTable(self, out: str) -> None:  # noqa: N802
        f = self._found
        if f is None or out not in f.tracks or not 1 <= len(self._table_inputs(out)) <= 8:
            return
        try:
            text = W.as_function(f, self._table_inputs(out), out)
        except Exception as exc:  # noqa: BLE001
            self._refuse(exc)
            return
        self.table.go("study")
        self.table.write(text)
        self.place.go("table")

    @Slot(str)
    def bring(self, text: str) -> None:
        """Una expresión de otra parte, con las entradas recorriendo la tabla."""
        self._file, self._mine, self._marks, self._view, self._mode = "", {}, [], None, "see"
        try:
            net = read(text)
            self._n = max(8, min(64, 1 << len(net.inputs)))
            self._take(text, {})
        except Exception as exc:  # noqa: BLE001
            self._refuse(exc)
            return
        self._save()
        self._renew()

    def _which(self) -> int:
        """El ejemplo que se está mirando, o -1. Hay dos con el mismo circuito y distintas entradas."""
        return self._example if 0 <= self._example < len(W.EXAMPLES) and W.EXAMPLES[self._example][1] == self._text else next((i for i, e in enumerate(W.EXAMPLES) if e[1] == self._text), -1)

    # -- para la pantalla
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        net = self._net
        return {"text": self._text, "examples": [e[0] for e in W.EXAMPLES], "now": self._which(), "error": self._refused, "notes": list(net.notes),
                "times": [{"id": k, "label": v[0], "value": self._times[k]} for k, v in W.TIMES.items() if k in ("step", "gate") or net.flips], "sizes": [str(n) for n in W.SLOTS], "size": W.SLOTS.index(self._n) if self._n in W.SLOTS else -1,
                "mode": self._mode, "every": str(self._every), "file": self._file_name if self._file else "", "unit": self._unit or (W.unit_of(self._file) if self._file and not wave_vcd.is_vcd(self._file) else ""), "units": [{"id": u, "text": u} for u in W.UNITS],
                "radixes": [{"id": k, "text": t} for k, t in W.RADIX.items()], "radix": self._radix}

    @Property("QVariant", notify=changed)
    def plot(self) -> dict:
        f = self._found
        if f is None:
            return {"rows": []}
        a, b = self._window()
        clip = lambda runs: [[float(x), float(y), v] for x, y, v in runs if y > a and x < b]  # noqa: E731
        rows = []
        for kind, name in self._rows():
            if kind == "bus":
                rows.append({"name": name, "tone": "bus", "bus": True, "runs": clip(W.bus(f, f.buses[name], self._radix))})
            elif kind == "mine":
                bits = self._mine.get(name, "?" * self._n)
                rows.append({"name": name + " (tuya)" if name in self._graded else name, "tone": "mine", "ask": True, "bad": list(self._graded[name].wrong) if name in self._graded else [], "runs": clip([(f.step * k, f.step * (k + 1), v) for k, v in enumerate(bits)])})
            else:
                rows.append({"name": name, "tone": {"input": "input", "made": "made", "seen": "made"}[kind], "runs": clip(f.tracks[name].runs)})
        if f.step:
            count = max(1, round((b - a) / f.step / 12))
            lines = [f.step * k for k in range(self._n + 1) if a <= f.step * k <= b]
            ticks = [f.step * k for k in range(0, self._n + 1, count) if a <= f.step * k <= b]
        else:
            ticks = lines = [a + (b - a) * k / 8 for k in range(9)]
        rows += [{"name": r["name"], "tone": "read", "bus": True, "runs": clip(r["runs"])} for r in self._read]
        return {"rows": rows, "start": float(a), "end": float(b), "total": float(f.end), "step": float(f.step or 0), "lines": [float(t) for t in lines], "ticks": [[float(t), W.say_time(t)] for t in ticks],
                "marks": [["AB"[i], float(t)] for i, t in enumerate(self._marks)], "lates": sorted({float(x.time) for x in f.lates}) if self._mode == "see" else []}

    @Property("QVariant", notify=changed)
    def picked(self) -> dict:
        r0, c0, r1, c1 = self._picked
        return {"r0": r0, "r1": r1, "c0": c0, "c1": c1, "row": self._cell[0], "slot": self._cell[1]}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f = self._found
        out = {"ready": f is not None, "error": self._message, "picked": "", "cell": "", "zoomed": self._view is not None, "pan": 0.0, "share": 1.0}
        if f is None:
            return out
        rows = self._rows()
        r0, c0, r1, c1 = self._picked
        if r0 >= 0:
            names = [x for k, x in rows[r0:r1 + 1] if k in ("input", "mine")]
            out["picked"] = f"{', '.join(names)}: {c1 - c0 + 1} {'tramo' if c1 == c0 else 'tramos'}"
        r, c = self._cell
        if 0 <= r < len(rows):
            kind, name = rows[r]
            value = self._drawn[name][c] if kind == "input" else self._mine.get(name, "?" * self._n)[c]
            out["cell"] = f"{name}, tramo {c + 1}: {'sin dibujar' if value == '?' else value}"
        if self._view:
            wide = self._view[1] - self._view[0]
            out |= {"pan": float(self._view[0] / (f.end - wide)), "share": float(wide / f.end)}
        measures, blips = self._facts
        out |= {"measures": [[m["name"], f"{m['rises']} ↑  {m['falls']} ↓", m["period"], m["rate"], m["duty"], m["least"]] for m in measures], "marks": self._at_marks(), "said": self._said(blips),
                "tables": [x for x in (f.net.made if f.net else f.tracks) if 1 <= len(self._table_inputs(x)) <= 8] if not (f.net and f.net.looped) else [],
                "lates": [f"{x.name}, en {W.say_time(x.time)}: a {x.data} le faltan {W.say_time(-x.slack)} de {x.kind}." for x in f.lates[:6]] + ([f"Y {len(f.lates) - 6} más."] if len(f.lates) > 6 else []) if self._mode == "see" else [],
                "blips": [f"{x.name} tras {W.say_time(x.time)}: {'tendría que quedarse quieta y parpadea' if x.settled else 'cambia más veces de las que hacen falta'}; el pulso más corto dura {W.say_time(x.width)}." for x in blips[:6]] + ([f"Y {len(blips) - 6} más."] if len(blips) > 6 else []) if self._mode == "see" else [],
                "grades": [{"name": x, "good": m.right == m.total, "text": f"{m.right} de {m.total} tramos bien" + (f", {len(m.wrong)} mal" if m.wrong else "") + (f", {m.total - m.asked} sin dibujar" if m.asked < m.total else ""), "why": [f"Tramo {k + 1}: {w}" for k, w in zip(m.wrong, m.why)]} for x, m in self._graded.items()],
                "outs": list(f.net.made) if f.net else [], "notes": list(f.notes) if f.net is None else [], "summary": "; ".join(f"{x}: {len(t.edges)} cambios" for x, t in f.tracks.items())}
        return out

    def _at_marks(self) -> dict:
        f = self._found
        if not self._marks:
            return {"rows": [], "heads": [], "gap": ""}
        gap = self._marks[1] - self._marks[0] if len(self._marks) == 2 else None
        names = [("bus", b) for b in f.buses] + [("", x) for x in f.tracks]
        value = lambda k, x, t: next((v for a, b, v in reversed(W.bus(f, f.buses[x], self._radix)) if a <= t), "") if k else f.tracks[x].at(t)  # noqa: E731
        hidden = set(f.net.made) if self._mode == "draw" and f.net else set()
        return {"heads": ["", *(f"{'AB'[i]} · {W.say_time(t)}" for i, t in enumerate(self._marks))], "rows": [[x, *(value(k, x, t) for t in self._marks)] for k, x in names if x not in hidden and not (k and set(f.buses[x]) & hidden)],
                "gap": f"De A a B: {W.say_time(gap)}" + (f", que es una frecuencia de {W.say_rate(gap)}" if gap else "") if gap is not None else ""}

    def _said(self, blips: list) -> list[dict]:
        """Lo que dice el cronograma, en fichas."""
        f = self._found
        if f.net is None:
            changes = sum(len(t.edges) for t in f.tracks.values())
            return [{"name": "Señales", "value": str(len(f.tracks)), "note": ""}, {"name": "Duración", "value": W.say_time(f.end), "note": ""}, {"name": "Cambios", "value": str(changes), "note": ""}]
        out = []
        if not f.net.looped:
            seen = {tuple(f.tracks[x].at(f.step * k) for x in f.net.inputs) for k in range(self._n)}
            out.append({"name": "Combinaciones vistas", "value": f"{len(seen)} de {1 << len(f.net.inputs)}", "note": "de las entradas"})
        else:
            for name, bits in f.buses.items():
                if set(bits) <= set(f.net.flips):
                    states = [v for *_t, v in W.bus(f, bits, self._radix)]
                    settled = [v for a, b in pairwise([f.step * k for k in range(self._n + 1)]) for v in [next(v for x, y, v in reversed(W.bus(f, bits, self._radix)) if x < b)]]
                    order = [v for i, v in enumerate(settled) if i == 0 or settled[i - 1] != v]
                    if len(order) > 1 and self._mode == "see":
                        out.append({"name": f"Estados de {name}", "value": str(len(set(order))), "note": " → ".join(order[:9]) + (" …" if len(order) > 9 else "")})
                    if len(states) > len(order) and self._mode == "see":
                        out.append({"name": f"Valores de paso en {name}", "value": str(len(states) - len(order)), "note": "los bits no cambian a la vez"})
        if self._mode == "see":
            out.append({"name": "Pulsos falsos", "value": str(len(blips)), "note": "con estos retardos"})
            if f.net.flips:
                out.append({"name": "Setup y hold", "value": "Se cumplen" if not f.lates else f"{len(f.lates)} sin cumplir", "note": "en los flancos dibujados"})
        return out


__all__ = ["LogicWavesBridge"]
