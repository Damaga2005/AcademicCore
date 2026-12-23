# SPDX-License-Identifier: MIT
"""El puente de «Varias a la vez» (``logicgroup``), dentro de «Estados»: máquinas que se hablan, lo que se comprueba de ellas y la práctica.

Las cuentas son de ``application.logic_concurrent``."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_asm as ASM
from academic_core.application import logic_concurrent as L
from academic_core.application import logic_concurrent_drill as P
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/concurrent"


class LogicGroupBridge(QObject):
    changed = Signal()
    figured = Signal()

    def __init__(self, nav, states, registers, parent=None) -> None:
        super().__init__(parent)
        self.nav, self.states, self.registers = nav, states, registers
        self._text, self._example, self._row = L.EXAMPLES[0][1], 0, 0
        self._over: dict[str, str] = {}
        self._kind, self._seed = "", 0
        self._task: P.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            self._text, self._example, self._over = str(d["text"]), int(d["example"]), {str(k): str(v) for k, v in d["over"].items()}
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
        self._work()

    def _work(self) -> None:
        self._system = self._run = self._report = self._one = None
        self._wrong = self._blind = self._apart = ""
        self._ways: list[L.Found] = []
        try:
            self._system = L.read(self._text)
            self._over = {k: v for k, v in self._over.items() if k in self._system.outside}
            self._run = L.run(self._system, self._over)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = failure(exc)
        if self._system is not None:
            try:
                self._report = L.explore(self._system)
            except (AcademicCoreError, ValueError) as exc:
                self._blind = failure(exc)
        if self._report is not None:
            try:
                self._one = L.single(self._system, self._report)
            except (AcademicCoreError, ValueError) as exc:
                self._apart = failure(exc)
        self._row = max(0, min(self._row, len(self._run.cycles) - 1)) if self._run else 0
        self._found = self._told()

    def _tell(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"text": self._text, "example": self._example, "over": self._over}, ensure_ascii=False))
        self.changed.emit()
        self.figured.emit()

    def _put(self, text: str, example: int = -1) -> None:
        self._text, self._example, self._over, self._row = text, example, {}, 0
        self._work()
        self._tell()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._put(L.EXAMPLES[i][1], i)

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._text, self._example = text, -1
            self._work()
            self._tell()

    @Slot(str, str)
    def feed(self, name: str, text: str) -> None:
        if self._system is not None and name in self._system.outside:
            self._over[name] = text.strip()
            self._work()
            self._tell()

    @Slot(int)
    def look(self, i: int) -> None:
        if self._run is not None:
            self._row = max(0, min(i, len(self._run.cycles) - 1))
            self.changed.emit()
            self.figured.emit()

    @Slot(int)
    def reach(self, i: int) -> None:
        """Pone los valores de fuera que llevan a lo que se ha encontrado, y va a ese ciclo."""
        if 0 <= i < len(self._ways):
            f = self._ways[i]
            self._over = L.feed_of(self._system, f)
            self._work()
            at = [k for k, c in enumerate(self._run.cycles) if c.at == f.at] if self._run else []
            self._row = at[0] if at else 0
            self._tell()

    @Slot()
    def toStates(self) -> None:  # noqa: N802
        if self._one is not None:
            self.states.chart(ASM.written(self._one))
            self.registers.show("states")

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(P.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = P.task(self._kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is not None:
            self._mine = text
            try:
                self._verdict = P.judge(text, self._task)
            except AcademicCoreError as exc:
                self._verdict = (False, failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        if self._task is not None:
            self._put("\n".join(self._task.given))

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        s = self._system
        return {"examples": [n for n, _t in L.EXAMPLES], "example": self._example, "text": self._text, "wrong": self._wrong, "inputs": [{"name": n, "value": self._over.get(n, v)} for n, v in s.outside.items()] if s else []}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s, r = self._system, self._run
        if r is None:
            return {"ready": False}
        c, names = r.cycles[self._row], [n for n, _m in s.machines]
        shown = [*s.outside, *s.signals]
        goes = "; ".join(f"{n} {'sigue en ' + a if a == b else f'pasa de {a} a {b}'}" for n, a, b in zip(names, c.at, c.to, strict=True))
        on = [x for x in shown if c.signals[x]]
        n = len(r.cycles)
        loop = n - r.back if r.back is not None else 0
        return {"ready": True, "row": self._row, "title": f"Ciclo {self._row + 1} de {n}", "said": f"{goes}.", "on": f"Valen 1: {', '.join(on)}." if on else "Ninguna señal vale 1.",
                "signals": len(shown), "heads": ["Ciclo", *names, *shown], "rows": [[str(k), *x.at, *(str(x.signals[y]) for y in shown)] for k, x in enumerate(r.cycles, 1)],
                "end": f"No se repite en {L.MAX_CYCLES} ciclos: se ha cortado ahí." if r.back is None else f"A partir del ciclo {r.back + 1} no cambia nada más." if loop == 1 else f"A partir del ciclo {r.back + 1} se repite cada {loop} ciclos."}

    @Property("QVariant", notify=changed)
    def report(self) -> dict:
        return self._found

    def _told(self) -> dict:
        """Lo que se comprueba con cualquier valor de fuera. Cada caso encontrado lleva el número de su camino."""
        s, e = self._system, self._report
        if e is None:
            return {"ready": False, "wrong": self._blind}
        self._ways, facts = [], []

        def fact(good: bool, text: str, found: L.Found | None = None) -> None:
            facts.append({"good": good, "text": text, "way": len(self._ways) if found else -1})
            if found:
                self._ways.append(found)
        names = [n for n, _m in s.machines]
        told = lambda at: ", ".join(f"{n} en {x}" for n, x in zip(names, at, strict=True))  # noqa: E731
        if e.dead:
            fact(False, f"Se pueden quedar todas paradas para siempre: {told(e.dead.at)}." if len(names) > 1 else f"Se puede quedar parada para siempre en {e.dead.at[0]}.", e.dead)
        for name, state, f in e.parked:
            fact(False, f"{name} puede quedarse en {state} para siempre. Es ya inevitable con {told(f.at)}.", f)
        if not e.parked:
            fact(True, "Ninguna máquina se puede quedar parada para siempre: desde cualquier situación hay valores de fuera con los que se mueve.")
        for some, f in e.broken:
            fact(f is None, f"{' y '.join(some)} no coinciden nunca." if f is None else f"{' y '.join(some)} coinciden, con {told(f.at)}.", f)
        return {"ready": True, "wrong": "", "count": f"Miradas las {e.count} situaciones a las que se puede llegar, de {e.whole} combinaciones de estados, con todos los valores de fuera.", "facts": facts, "apart": self._apart, "opens": self._one is not None}

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        if self._run is None:
            return {}
        w = L.waves(self._system, self._run)
        w["marks"] = [["", self._row + 0.5]]
        return w

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in P.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicGroupBridge"]
