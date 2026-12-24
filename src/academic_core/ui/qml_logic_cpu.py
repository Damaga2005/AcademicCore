# SPDX-License-Identifier: MIT
"""El puente del «Procesador» (``logiccpu``), dentro de «Estados»: el programa, su ejecución instrucción a instrucción y la práctica.

Las cuentas son de ``application.logic_cpu``."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_cpu as L
from academic_core.application import logic_cpu_drill as P
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/cpu"
BASES = (("dec", "Decimal"), ("bin", "Binario"), ("hex", "Hexadecimal"))
SHOWN = 200                                                 # filas de la lista de pasos


class LogicCpuBridge(QObject):
    changed = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._text, self._example, self._base, self._at = L.EXAMPLES[0][1], 0, "dec", 0
        self._kind, self._seed = "", 0
        self._task: P.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            if d["base"] in dict(BASES):
                self._text, self._example, self._base = str(d["text"]), int(d["example"]), d["base"]
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
        self._work()

    def _work(self) -> None:
        self._program = self._run = None
        self._wrong = ""
        try:
            self._program = L.read(self._text)
            self._run = L.run(self._program)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = failure(exc)
        self._at = max(0, min(self._at, len(self._run.steps) - 1)) if self._run else 0

    def _tell(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"text": self._text, "example": self._example, "base": self._base}, ensure_ascii=False))
        self.changed.emit()

    def _put(self, text: str, example: int = -1) -> None:
        self._text, self._example, self._at = text, example, 0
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

    @Slot(str)
    def base(self, base: str) -> None:
        if base in dict(BASES):
            self._base = base
            self._tell()

    @Slot(int)
    def look(self, i: int) -> None:
        if self._run is not None:
            self._at = max(0, min(i, len(self._run.steps) - 1))
            self.changed.emit()

    @Slot(int)
    def visit(self, pc: int) -> None:
        """La siguiente vez que se ejecuta esa instrucción, dando la vuelta."""
        if self._run is not None:
            hits = [k for k, s in enumerate(self._run.steps) if s.pc == pc]
            if hits:
                self.look(next((k for k in hits if k > self._at), hits[0]))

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
            except (AcademicCoreError, ValueError) as exc:
                self._verdict = (False, failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        """Lo que hay en el ejercicio, en el editor: el programa dado, o el tuyo con unos datos."""
        t = self._task
        if t is not None and t.goal is not None:
            cells = t.goal.fixed[-1]
            self._put("\n".join([*(f"M[{k}] = {v}" for k, v in cells.items()), self._mine or t.goal.solution]))
        elif t is not None and t.kind == "follow":
            self._put("\n".join(t.given))

    # -- lo que se ve
    def _say(self, v: int, bits: int = 16) -> str:
        return str(v) if self._base == "dec" else format(v, f"0{bits}b") if self._base == "bin" else format(v, f"0{bits // 4}X")

    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        return {"examples": [n for n, _t in L.EXAMPLES], "example": self._example, "text": self._text, "wrong": self._wrong, "bases": [{"id": i, "text": t} for i, t in BASES], "base": self._base,
                "isa": [[f"{n}{L._FORM[f].replace('R0, R1', 'Rd, Rs').replace('R0, 5', 'Rd, n').replace('R0', 'Rd').replace('etiqueta', 'n')}", does, flags or "—"] for n, (f, does, flags) in L.ISA.items()]}

    def past(self, most: int, first: int = 0) -> list[list[str]]:
        """Los pasos desde ``first``: el número, la instrucción, los registros y las banderas."""
        return [[str(k + 1), x.code, *(format(v, "04X") if self._base == "bin" else self._say(v) for v in x.after), str(x.flags[0]), str(x.flags[1])] for k, x in enumerate(self._run.steps[first:first + most], first)]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        p, r = self._program, self._run
        if r is None or not r.steps:
            return {"ready": False}
        s, say = r.steps[self._at], self._say
        mem = dict(p.cells)
        for x in r.steps[:self._at + 1]:
            if x.wrote:
                mem[x.wrote[0]] = x.wrote[1]
        touched = set(p.cells) | {x[0] for y in r.steps for x in (y.wrote, y.seen) if x}
        first = max(0, min(self._at - SHOWN // 2, len(r.steps) - SHOWN))
        names = {v: k for k, v in p.labels.items()}
        return {"ready": True, "at": self._at, "total": len(r.steps), "title": f"Paso {self._at + 1} de {len(r.steps)}", "code": p.said[s.pc], "said": L.told(s), "word": f"{L.split(s.word)}   0x{s.word:04X}",
                "regs": [{"name": f"R{k}", "value": say(v), "new": v != s.before[k]} for k, v in enumerate(s.after)],
                "state": [{"name": "PC", "value": say(s.to, 8), "new": False}, {"name": "SP", "value": say(s.sp, 8), "new": s.wrote is not None and s.code.startswith("CALL") or s.code == "RET"}, {"name": "Z", "value": str(s.flags[0]), "new": s.flags[0] != s.was[0]}, {"name": "C", "value": str(s.flags[1]), "new": s.flags[1] != s.was[1]}],
                "cells": [{"name": f"M[{k}]", "value": say(mem.get(k, 0)), "new": s.wrote is not None and s.wrote[0] == k, "seen": s.seen is not None and s.seen[0] == k} for k in sorted(touched)[:64]],
                "more": f"Hay {len(touched)} celdas usadas; se enseñan 64." if len(touched) > 64 else "",
                "program": [[str(k), names.get(k, ""), c, L.split(w)] for k, (c, w) in enumerate(zip((x.split(":")[-1].strip() for x in p.said), p.words, strict=True))], "pc": s.pc,
                "steps": self.past(SHOWN, first), "first": first,
                "end": {"halt": f"Se para en el paso {len(r.steps)}, con " + ", ".join(f"R{k} = {say(v)}" for k, v in enumerate(r.regs)) + ".", "out": "Se acaba el programa sin HALT. Un procesador de verdad seguiría con lo que hubiera detrás.", "cut": f"No se para en {L.MAX_STEPS} instrucciones: se ha cortado ahí."}[r.end], "good": r.end == "halt"}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in P.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown,
                "long": bool(t and t.goal), "opens": bool(t and (t.goal or t.kind == "follow"))}


__all__ = ["LogicCpuBridge"]
