# SPDX-License-Identifier: MIT
"""«Corrige tu desarrollo» de Física (``physfix``): se escribe a mano el problema que hay arriba y se corrige línea a línea, con pistas si se piden."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import physics_correct as X

from .qml_devices import _Saved


class PhysicsCorrectBridge(_Saved):
    changed = Signal()
    figured = Signal()
    wrote = Signal()                                        # el texto lo cambia la app (plantilla, otro problema)
    KEY = "learn/physics/correct"

    def __init__(self, nav, desk, parent=None) -> None:
        self.desk = desk
        self._text, self._level = "", 0
        self._found: X.Checked | None = None
        self._of: tuple = ()                                # el problema al que responde lo escrito
        super().__init__(nav, parent)
        desk.solved.connect(self._moved)

    def _load(self, d: dict) -> None:
        self._text, self._of = str(d["text"])[:X.LONGEST], tuple(d["of"])

    def _save(self) -> None:
        self._keep({"text": self._text, "of": list(self._of)})

    def _moved(self) -> None:
        """Otros datos: lo corregido ya no vale. Otro problema: tampoco lo escrito."""
        s = self.desk.found
        if s is None:
            return
        if self._of != (s.op, s.case):
            self._of, self._text = (s.op, s.case), ""
            self._save()
        self._found, self._level, self._message = None, 0, ""
        self.wrote.emit()
        self.changed.emit()

    def _job(self) -> tuple:
        s = self.desk.found
        return (s.op, s.case, repr(s.entry), self._text, self._level), X.check, s, self._text, self._level

    def _put(self, found: X.Checked) -> None:
        self._found = found

    @Slot(bool)
    def open(self, on: bool) -> None:
        self._open = on

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._text, self._found, self._level = text[:X.LONGEST], None, 0
            if s := self.desk.found:
                self._of = (s.op, s.case)
            self._save()
            self.changed.emit()

    @Slot()
    def check(self) -> None:
        self._level = 0
        if self.desk.found and self._text.strip():
            self._again()

    @Slot()
    def hint(self) -> None:
        """La pista de lo que toca; cada vez que se pide, más clara. Al avanzar de paso, vuelve a empezar."""
        if self.desk.found is None:
            return
        self._level = min(self._level + 1, 3)
        self._again()

    @Slot()
    def fill(self) -> None:
        """Una línea por cada cosa que se pide. No pisa lo escrito."""
        s = self.desk.found
        if s and not self._text.strip():
            self._text, self._of = X.template(s), (s.op, s.case)
            self._save()
            self.wrote.emit()
            self.changed.emit()

    @Slot()
    def clear(self) -> None:
        self._text, self._found, self._level, self._message = "", None, 0, ""
        self._save()
        self.wrote.emit()
        self.changed.emit()

    @Property(str, notify=wrote)
    def text(self) -> str:
        return self._text

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        c = self._found or X.Checked()
        return {"written": bool(self._text.strip()), "ready": self._found is not None, "error": self._message, "lines": list(c.lines), "verdict": {"id": c.verdict[0], "text": c.verdict[1]}, "summary": c.summary,
                "steps": list(c.steps), "done": c.done, "hint": c.hint, "tex": c.tex, "level": c.level, "more": 0 < c.level < 3 and bool(c.hint) and any(x["next"] for x in c.steps)}


__all__ = ["PhysicsCorrectBridge"]
