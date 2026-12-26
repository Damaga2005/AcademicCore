# SPDX-License-Identifier: MIT
"""El puente de «Averías» (``logicfaults``), dentro de «Tabla de verdad → circuito»: qué entradas las descubren, buscar una y la práctica.

Las cuentas son de ``application.logic_faults``."""

from __future__ import annotations

import random

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_bridges as B
from academic_core.application import logic_faults as L
from academic_core.application import logic_test_drill as T
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from .qml_devices import _Saved


def _word(outs: tuple[int, ...], m: int) -> str:
    return "".join(str(o >> m & 1) for o in outs)


_TASKS = L.TASKS + B.TASKS + T.TASKS


def _teacher(kind: str):
    return next(m for m in (L, B, T) if kind in dict(m.TASKS))


class LogicFaultsBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/faults"

    def __init__(self, nav, table, draw, parent=None) -> None:
        self.table, self.draw = table, draw
        self._text, self._example = L.EXAMPLES[0][1], 0
        self._found: L.Study | None = None
        self._wrong = ""
        self._pick = 0                                      # el grupo que se mira
        self._reads: dict[int, str] = {}                    # fila → lo medido; "" si aún no
        self._secret: L.Fault | None = None                 # la que ha escondido el programa
        self._open_secret = False
        self._kind, self._seed = "", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        self._text, self._example = str(d["text"]), int(d["example"])

    def _save(self) -> None:
        self._keep({"text": self._text, "example": self._example})

    def _job(self) -> tuple:
        text = self._text
        return (text,), lambda: L.study(L.read(text))

    def _put(self, found: L.Study) -> None:
        self._found, self._wrong, self._pick = found, "", 0
        self._secret, self._open_secret = None, False
        self._reads = dict.fromkeys(found.tests, "")

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._found, self._wrong, self._message = None, failure(exc), ""
            self.changed.emit()
            self.figured.emit()

    def _renew(self) -> None:
        self._save()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._text, self._example = L.EXAMPLES[i][1], i
            self._renew()

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._text, self._example = text, -1
            self._renew()

    @Slot()
    def fromDrawing(self) -> None:  # noqa: N802
        try:
            self.write(L.text_of(self.draw.board.design))
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = "El del logigrama no vale aquí. " + failure(exc)
            self.changed.emit()

    @Slot(int)
    def pick(self, i: int) -> None:
        if self._found and 0 <= i < len(self._found.groups):
            self._pick = i
            self.changed.emit()

    # -- buscar una
    @Slot(int, str)
    def read(self, m: int, text: str) -> None:
        """Lo que se mide en esa fila; vacío la deja sin medir."""
        s, bits = self._found, "".join(text.split())
        if s is None or m not in self._reads or self._secret is not None:
            return
        self._reads[m] = bits if len(bits) == len(s.good) and not set(bits) - {"0", "1"} else ""
        self.changed.emit()

    @Slot(int)
    def measure(self, m: int) -> None:
        """Con una avería escondida, el programa mide."""
        if self._found and self._secret is not None:
            self._reads[m] = _word(L.outputs(self._found.circuit, self._secret), m)
            self.changed.emit()

    @Slot(str)
    def add(self, bits: str) -> None:
        s, bits = self._found, "".join(bits.split())
        if s is not None and len(bits) == len(s.circuit.inputs) and not set(bits) - {"0", "1"}:
            m = int(bits, 2)
            self._reads.setdefault(m, "")
            if self._secret is not None:
                self.measure(m)
            self.changed.emit()

    @Slot()
    def hide(self) -> None:
        """Esconde una avería que se pueda descubrir."""
        if self._found and self._found.groups:
            self._secret = random.choice([f for g in self._found.groups for f in g.faults if f.into is None] or [g.faults[0] for g in self._found.groups])
            self._reads, self._open_secret = {}, False
            self.changed.emit()

    @Slot()
    def tell(self) -> None:
        self._open_secret = self._secret is not None
        self.changed.emit()

    @Slot()
    def clean(self) -> None:
        if self._found:
            self._secret, self._open_secret, self._reads = None, False, dict.fromkeys(self._found.tests, "")
            self.changed.emit()

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(_TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = _teacher(self._kind).task(self._kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is not None:
            self._mine = text
            try:
                self._verdict = _teacher(self._kind).judge(text, self._task)
            except AcademicCoreError as exc:
                self._verdict = (False, failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        if isinstance(self._task, (L.Task, B.Task)):
            self.write("\n".join(L.lines(self._task.study.circuit)))

    # -- lo que se ve
    @property
    def found(self) -> L.Study | None:
        return self._found

    @property
    def reads(self) -> dict[int, str]:
        return {m: r for m, r in self._reads.items() if r}

    @property
    def text(self) -> str:
        return self._text

    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        return {"examples": [n for n, _t in L.EXAMPLES], "example": self._example, "text": self._text, "wrong": self._wrong or self._message}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        if s is None:
            return {"ready": False}
        c, n = s.circuit, len(s.faults)
        seen = n - len(s.hidden)
        g = s.groups[self._pick] if s.groups else None
        tests = [[c.bits(m), _word(s.good, m), str(sum(len(x.faults) for x in s.groups if x.seen >> m & 1))] for m in s.tests]
        return {"ready": True, "lines": L.lines(c), "facts": [{"name": "Averías posibles", "value": str(n), "note": ""}, {"name": "Se descubren", "value": str(seen), "note": ""}, {"name": "Pruebas que bastan", "value": f"{len(s.tests)} de {c.rows}", "note": ""}],
                "heads": [" ".join(c.inputs), " ".join(o for o, _x in c.outs), "Descubre"], "tests": tests,
                "least": "Con menos no se descubren todas." if s.least else "Puede que baste con menos: no se han probado todos los repartos.",
                "order": " ".join(c.inputs), "flips": [q for q, _x in c.flips],
                "hidden": f"No se notan con ninguna entrada: {', '.join(map(str, s.hidden))}. Ahí el circuito tiene algo de más, y se puede simplificar." if s.hidden else "Todas se descubren con alguna entrada.",
                "groups": [[str(x.faults[0]), str(len(x.faults) - 1) if len(x.faults) > 1 else "—", ", ".join(c.bits(m) for m in L.rows_of(x.seen)[:4]) + (f" y {x.seen.bit_count() - 4} más" if x.seen.bit_count() > 4 else "")] for x in s.groups], "pick": self._pick,
                "alike": ("Da siempre lo mismo que " + ", ".join(map(str, g.faults[1:])) + ". Midiendo las salidas no se distinguen.") if g and len(g.faults) > 1 else "Ninguna otra da las mismas salidas.",
                "why": L.told(c, g.faults[0], L.rows_of(g.seen)[0]) if g else ""}

    @Property("QVariant", notify=changed)
    def hunt(self) -> dict:
        """Lo medido y lo que aún encaja."""
        s = self._found
        if s is None:
            return {"rows": [], "said": "", "left": [], "next": "", "secret": False, "answer": "", "size": 1}
        reads = {m: r for m, r in self._reads.items() if r}
        got = L.search(s, reads)
        c = s.circuit
        count = len(got.left)
        said = ("Escribe lo que mides en las salidas y se van descartando averías." if self._secret is None else "Hay una avería escondida. Elige entradas y mira qué sale.") if not reads else "No encaja ninguna avería de este tipo: puede haber dos a la vez, o ser otra cosa." if not count and not got.fine else "Todo está bien hasta ahora." + (f" Aún podría ser una de {count} averías distintas." if count else " Con esto no hay ninguna avería que se pueda notar.") if got.fine else "Queda una." if count == 1 else f"Quedan {count} averías distintas."
        return {"rows": [{"m": m, "bits": c.bits(m), "good": _word(s.good, m), "read": r, "off": bool(r) and r != _word(s.good, m)} for m, r in sorted(self._reads.items())], "said": said,
                "left": [", ".join(map(str, g.faults)) for g in got.left[:8]] if reads and not got.fine else [], "next": c.bits(got.ask) if got.ask is not None and (reads or self._secret) else "", "order": " ".join(c.inputs), "outs": " ".join(o for o, _x in c.outs), "size": len(s.good),
                "secret": self._secret is not None, "answer": f"Era {self._secret}." if self._open_secret else ""}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in _TASKS], "canStudy": isinstance(t, (L.Task, B.Task)), "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicFaultsBridge"]
