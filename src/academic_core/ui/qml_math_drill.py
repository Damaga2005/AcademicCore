# SPDX-License-Identifier: MIT
"""El puente de los ejercicios de Matemáticas: el que toca, las pistas, la corrección, la solución y cómo va cada tema."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import math_drill as X
from academic_core.application.math_entry import tex
from academic_core.application.math_text import pretty
from academic_core.errors import ValidationError

from .qml_devices import _Saved

_KEPT = 40                                                  # ejercicios fallados que se recuerdan


def _cap(text: str) -> str:
    """Con mayúscula si empieza por una palabra, no por una letra suelta."""
    return text[:1].upper() + text[1:] if len(text) > 1 and text[:3].isalpha() else text


class MathDrillBridge(_Saved):
    changed = Signal()
    figured = Signal()                                      # la usa ``_Saved``
    wrote = Signal()                                        # la vista previa de lo que se escribe
    moved = Signal()                                        # otro ejercicio: vaciar el campo
    KEY = "learn/math/drill"

    def __init__(self, nav, maths, parent=None) -> None:
        self._maths = maths
        self._topic, self._level = X.TOPICS[0][0], "media"
        self._seeds: dict[str, int] = {}
        self._tally: dict[str, list[int]] = {}              # tema: [resueltos, intentados]
        self._missed: list[list] = []                       # [tema, dificultad, semilla]
        self._found: X.Drill | None = None
        self._again_at: int | None = None                   # semilla de uno que se repite
        self._clear()
        super().__init__(nav, parent)

    def _clear(self) -> None:
        self._typed, self._hints, self._mark = "", 0, None
        self._counted = self._shown = self._solved = False
        self._answer: list[dict] = []
        self._steps: list[dict] = []

    # -- lo que se guarda
    def _load(self, d: dict) -> None:
        topics, levels = dict(X.TOPICS), dict(X.LEVELS)
        seeds = {str(k): int(v) for k, v in d["seeds"].items() if int(v) > 0}
        tally = {t: [int(a), int(b)] for t, (a, b) in d["tally"].items() if t in topics and 0 <= int(a) <= int(b)}
        missed = [[t, n, int(s)] for t, n, s in d["missed"] if t in topics and n in levels and int(s) > 0][-_KEPT:]
        if d["topic"] in topics and d["level"] in levels:
            self._topic, self._level, self._seeds, self._tally, self._missed = d["topic"], d["level"], seeds, tally, missed

    def _save(self) -> None:
        self._keep({"topic": self._topic, "level": self._level, "seeds": self._seeds, "tally": self._tally, "missed": self._missed})

    # -- el ejercicio
    def _seed(self) -> int:
        return self._again_at or self._seeds.get(f"{self._topic}|{self._level}", 1)

    def _job(self) -> tuple:
        args = (self._topic, self._level, self._seed())
        return args, X.make, *args

    def _put(self, found: X.Drill) -> None:
        self._found = found

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            if isinstance(exc, ValidationError):
                text = str(exc).split(": ", 1)[-1]
                self._message = text[:1].upper() + text[1:] + "."
            self.changed.emit()

    def _open_one(self) -> None:
        self._clear()
        self._found, self._message = None, ""
        self._save()
        self.moved.emit()
        self.wrote.emit()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    @Slot(str)
    def pickTopic(self, topic: str) -> None:  # noqa: N802
        if topic in dict(X.TOPICS) and topic != self._topic:
            self._topic, self._again_at = topic, None
            self._open_one()

    @Slot(str)
    def pickLevel(self, level: str) -> None:  # noqa: N802
        if level in dict(X.LEVELS) and level != self._level:
            self._level, self._again_at = level, None
            self._open_one()

    @Slot()
    def next(self) -> None:
        if self._again_at is None:
            self._seeds[f"{self._topic}|{self._level}"] = self._seed() + 1
        self._again_at = None
        self._open_one()

    @Slot()
    def retry(self) -> None:
        """El que hace más que se falló, sin contar el que está puesto."""
        now = [self._topic, self._level, self._seed()]
        rest = [m for m in self._missed if m != now]
        if rest:
            self._topic, self._level, self._again_at = rest[0]
            self._missed = [m for m in self._missed if m != rest[0]] + [rest[0]]
            self._open_one()

    # -- contestar
    @Slot(str)
    def typed(self, text: str) -> None:
        self._typed = text
        self.wrote.emit()
        if self._mark is not None or self._message:
            self._mark, self._message = None, ""
            self.changed.emit()

    @Property("QVariant", notify=wrote)
    def preview(self) -> dict:
        """Lo escrito como se entiende, para ver si es lo que se quería poner."""
        text = self._typed.strip()
        if not text or self._found is None or self._found.made.tipo not in ("expresion", "numero") or self._found.made.propiedad == "complejo":
            return {"tex": "", "text": self._typed}
        try:
            return {"tex": tex(X.read(self._found.made, text).removesuffix("+ C").removesuffix("+C").strip()), "text": self._typed}
        except ValidationError:
            return {"tex": "", "text": self._typed}

    @Slot()
    def check(self) -> None:
        if self._found is None or self.busy:
            return
        self._message = ""
        self.run(self._marked, X.check, self._found, self._typed)
        self.changed.emit()

    def _count(self, right: bool) -> None:
        """Cada ejercicio cuenta una vez como intentado, y como resuelto si sale sin ver la solución."""
        row = self._tally.setdefault(self._topic, [0, 0])
        me = [self._topic, self._level, self._seed()]
        if not self._counted:
            row[1] += 1
            self._counted = True
        if right and not self._shown:
            row[0] += 1
        self._missed = [m for m in self._missed if m != me] + ([] if right and not self._shown else [me])
        self._missed = self._missed[-_KEPT:]
        self._save()

    def _noted(self, mark: X.Mark) -> bool:
        """Acertar con pistas o después de ver la solución no cuenta como sabido, igual que en los demás ejercicios."""
        return self.core is not None and not (mark.right and (self._hints or self._shown))

    def _marked(self, mark: X.Mark) -> None:
        self._mark = mark
        if self._noted(mark):
            self.core.error_notebook.note_math(self._found, self._typed, mark.right, "" if mark.right else mark.text)
        if not self._solved:
            self._count(mark.right)
            self._solved = mark.right
        self.changed.emit()

    @Slot()
    def hint(self) -> None:
        if self._found and self._hints < len(self._found.hints):
            self._hints += 1
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        if self._found is None or self.busy or self._shown:
            return
        self.run(self._revealed, lambda d: (X.answer(d), X.steps(d)), self._found)
        self.changed.emit()

    def _revealed(self, found: tuple) -> None:
        self._answer, self._steps = found
        self._shown = True
        if not self._solved:
            self._count(False)
        self.changed.emit()

    @Slot()
    def open(self) -> None:
        """El mismo problema en la calculadora, con su gráfica y todos sus niveles."""
        if self._found and self._found.op:
            self._maths.take(self._found.op, self._found.entry)

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        d = self._found
        done, tried = self._tally.get(self._topic, (0, 0))
        out = {"topic": self._topic, "level": self._level, "levels": [{"id": i, "text": n} for i, n in X.LEVELS], "topics": [{"id": t, "text": n, "note": "{} de {}".format(*self._tally[t]) if t in self._tally else ""} for t, n in X.TOPICS],
               "ready": d is not None, "working": self.busy, "error": self._message, "again": self._again_at is not None, "missed": len([m for m in self._missed if m != [self._topic, self._level, self._seed()]]), "score": f"{done} de {tried} resueltos en este tema" if tried else ""}
        if d is not None:
            out |= {"ask": pretty(d.ask), "tex": d.tex, "write": d.write, "subject": d.subject, "seed": d.seed, "hints": [_cap(pretty(h)) for h in d.hints[: self._hints]], "left": len(d.hints) - self._hints, "right": bool(self._mark and self._mark.right),
                    "mark": {"title": self._mark.title, "text": pretty(self._mark.text) + (" Queda apuntado en el cuaderno de errores." if self.core is not None and not self._mark.right else "")} if self._mark else None, "shown": self._shown, "answer": [r | {"show": pretty(r["text"])} for r in self._answer], "canOpen": bool(d.op),
                    "steps": [{"title": pretty(s["title"]), "tex": s["tex"], "show": pretty(s["after"]), "why": pretty(s["why"])} for s in self._steps]}
        return out


__all__ = ["MathDrillBridge"]
