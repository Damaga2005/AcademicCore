# SPDX-License-Identifier: MIT
"""UART, SPI e I²C dentro de «Cronogramas» (``logicserial``, UI-11). Las señales son las de ``logicwaves``; las cuentas, de ``application.serial_bus``."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import serial_bus as B
from academic_core.errors import AcademicCoreError

from .qml_devices import _Saved


class LogicSerialBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/serial"

    def __init__(self, nav, waves, parent=None) -> None:
        self.waves = waves
        self._on = False
        self._given = dict(B.USUAL)
        self._found: B.Reading | None = None
        self._row, self._of = -1, None
        self._task: B.Task | None = None
        self._kind, self._seed, self._mine, self._verdict, self._shown = "uart", 0, "", None, False
        super().__init__(nav, parent)
        waves.figured.connect(self._moved)

    def _load(self, d: dict) -> None:
        self._on = bool(d["on"])
        self._given |= {k: str(v) for k, v in d["given"].items() if k in B.USUAL and (k not in B.CHOICES or str(v) in B.CHOICES[k])}

    def _save(self) -> None:
        if self._task is None:                              # lo de un ejercicio no se queda puesto
            self._keep({"on": self._on, "given": self._given})

    def _job(self) -> tuple:
        found, given = self.waves.found, dict(self._given)
        return (id(found), tuple(given.items())), lambda: B.read(found, given) if found is not None else None

    def _put(self, found) -> None:
        self._found, self._row = found, -1
        self._draw()

    def _moved(self) -> None:
        """Las señales han cambiado, o solo cómo se miran."""
        if self._task is not None and self.waves._file != self._task.wave:
            self._leave_task()
        if self._open and self._on and self.waves.found is not self._of:
            self._of = self.waves.found
            self._again()

    def _hidden(self) -> bool:
        """En un ejercicio, la lectura no se enseña hasta que se acierta o se pide."""
        return self._task is not None and not self._shown and not (self._verdict and self._verdict[0])

    def _draw(self) -> None:
        r = self._found if self._on and not self._hidden() else None
        self.waves.overlay([{"name": n, "runs": runs} for n, runs in r.lanes] if r else [])

    def _renew(self) -> None:
        self._save()
        if self._on:
            self._of = self.waves.found
            self._again()
        else:
            self._draw()
            self.changed.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._on and self.waves.found is not None:
            self._renew()

    @Slot(bool)
    def turn(self, on: bool) -> None:
        if on != self._on:
            self._on = on
            if not on:
                self._leave_task()
            self._renew()

    @Slot(str, str)
    def put(self, what: str, value: str) -> None:
        value = value.strip()
        names = list(self.waves.found.tracks) if self.waves.found is not None else []
        if what not in B.USUAL or (value not in B.CHOICES[what] if what in B.CHOICES else what != "bauds" and value not in ("", B.NONE, *names)):
            return
        self._given[what] = value
        self._renew()

    @Slot(int)
    def example(self, i: int) -> None:
        rows = B.samples()
        if 0 <= i < len(rows):
            name, wave, given = rows[i]
            self._leave_task()
            self._on, self._given = True, B.USUAL | given
            self._save()
            self.waves.take(wave, name)

    @Slot(int)
    def look(self, i: int) -> None:
        """Lleva el cronograma a esa fila."""
        if self._found is not None and 0 <= i < len(self._found.rows):
            self._row = i
            a, b, *_rest = self._found.rows[i]
            self.waves.frame(a, b)
            self.changed.emit()

    @Slot()
    def copy(self) -> None:
        if self._found is not None and self._found.rows and not self._hidden():
            QGuiApplication.clipboard().setText("\n".join("\t".join(x) for x in (self._found.heads, *(r[2] for r in self._found.rows))))
            self.said.emit("Copiado")

    # -- practicar
    def _leave_task(self) -> None:
        self._task, self._mine, self._verdict, self._shown = None, "", None, False

    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(B.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._leave_task()
        self._task = B.task(self._kind, self._seed)
        self._on, self._given, self._found = True, B.USUAL | self._task.given, None
        self._draw()
        self.waves.take(self._task.wave, "Ejercicio")
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is not None:
            self._mine = text
            try:
                self._verdict = B.judge(text, self._task)
            except AcademicCoreError as exc:
                self._verdict = (False, str(exc))
            self._draw()
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self._draw()
        self.changed.emit()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        g, r = self._given, self._found
        names = list(self.waves.found.tracks) if self.waves.found is not None else []
        pick = lambda pairs: [{"id": k, "text": t} for k, t in pairs]  # noqa: E731
        label = {"line": "Línea", "clk": "Reloj", "mosi": "MOSI", "miso": "MISO", "cs": "CS", "scl": "SCL", "sda": "SDA"}
        wires = r.wires if r is not None else {}
        lines = [{"id": w, "label": label[w], "now": wires.get(w) or (B.NONE if w in ("mosi", "miso", "cs") else ""), "options": pick([*(((B.NONE, "no hay"),) if w in ("mosi", "miso", "cs") else ()), *((n, n) for n in names)])} for w in B.WIRES[g["proto"]]]
        return {"on": self._on, "protos": pick(B.PROTOCOLS), "proto": g["proto"], "examples": [e[0] for e in B.samples()] if not self._on else [], "wires": lines, "bauds": g["bauds"], "bits": g["bits"], "allBits": pick([(x, x) for x in "56789"]),
                "parity": g["parity"], "parities": pick(B.PARITY), "stops": g["stops"], "allStops": pick([("1", "1"), ("2", "2")]), "inverted": g["inverted"] == "1", "mode": g["mode"], "modes": pick(B.MODES), "word": g["word"],
                "words": pick([(x, x) for x in ("4", "8", "12", "16", "24", "32")]), "order": g["order"], "orders": pick([("1", "el de más peso"), ("0", "el de menos peso")])}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        r = self._found
        if r is None or not self._on or self._hidden():
            return {"ready": False, "wrong": "", "notes": [], "hidden": self._hidden()}
        return {"ready": not r.wrong, "hidden": False, "wrong": r.wrong, "notes": list(r.notes), "text": r.text, "heads": list(r.heads), "rows": [list(x[2]) for x in r.rows[:B.MAX_ROWS]], "bad": [i for i, x in enumerate(r.rows[:B.MAX_ROWS]) if not x[3]], "row": self._row,
                "facts": [{"name": n, "value": v, "note": t} for n, v, t in r.facts], "few": f"Se ven las {B.MAX_ROWS} primeras filas de {len(r.rows)}." if len(r.rows) > B.MAX_ROWS else ""}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in B.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "hint": t.hint if t else "", "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicSerialBridge"]
