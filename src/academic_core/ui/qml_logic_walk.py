# SPDX-License-Identifier: MIT
"""El puente de «Recorrer la tabla» (``logicwalk``), dentro de «Caché y páginas»: la memoria, los accesos, el recorrido y la práctica.

Las cuentas son de ``application.logic_walk``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_walk as W
from academic_core.application import logic_walk_drill as T
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/walk"


class LogicWalkBridge(QObject):
    changed = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._machine, self._asked = W.EXAMPLES[0][1:]
        self._row, self._wrong = 0, ""
        self._walks: tuple[W.Walk, ...] = ()
        self._kind, self._seed = "", 0
        self._task: T.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            self._load(json.loads(str(state_store.shell_settings().value(KEY, ""))))
        except (KeyError, TypeError, ValueError, AcademicCoreError):
            pass
        self._work()

    def _load(self, d: dict) -> None:
        m = W.Machine(**d["machine"])
        W.format_of(m.fmt)
        if m.order in dict(W.ORDERS) and all(isinstance(x, str) for x in (m.root, m.memory)) and isinstance(m.system, bool):
            self._machine, self._asked = m, str(d["asked"])

    def _work(self) -> None:
        self._wrong = ""
        try:
            self._walks = W.study(self._machine, self._asked)
        except (AcademicCoreError, ValueError) as exc:
            self._walks, self._wrong = (), failure(exc)
        self._row = max(0, min(self._row, len(self._walks) - 1))

    def _renew(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"machine": asdict(self._machine), "asked": self._asked}))
        self._work()
        self.changed.emit()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(W.EXAMPLES):
            self._machine, self._asked = W.EXAMPLES[i][1:]
            self._row = 0
            self._renew()

    @Slot(str, str)
    def put(self, what: str, text: str) -> None:
        if what == "fmt" and text in {f.key for f in W.FORMATS} or what == "order" and text in dict(W.ORDERS) or what in ("root", "memory"):
            self._machine = replace(self._machine, **{what: text.strip() if what == "root" else text})
        elif what == "system":
            self._machine = replace(self._machine, system=text == "1")
        elif what == "asked":
            self._asked = text
        else:
            return
        self._renew()

    @Slot(int)
    def look(self, i: int) -> None:
        if self._walks:
            self._row = i % len(self._walks)
            self.changed.emit()

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(T.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        if self._task is not None:
            self._seed += 1
            self._deal()

    def _deal(self) -> None:
        self._task = T.task(self._kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is not None:
            self._mine = text
            try:
                self._verdict = T.judge(text, self._task)
            except AcademicCoreError as exc:
                self._verdict = (False, failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def open(self) -> None:
        """El ejercicio, arriba."""
        if self._task is not None:
            w = self._task.walk
            self._machine, self._asked, self._row = self._task.machine, f"{w.op} 0x{w.where:X}", 0
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        m = self._machine
        pick = lambda pairs: [{"id": k, "text": t} for k, t in pairs]  # noqa: E731
        return {"examples": [e[0] for e in W.EXAMPLES], "example": next((i for i, e in enumerate(W.EXAMPLES) if e[1:] == (m, self._asked)), -1), "formats": pick((f.key, f.name) for f in W.FORMATS), "fmt": m.fmt,
                "orders": pick(W.ORDERS), "order": m.order, "root": m.root, "memory": m.memory, "system": m.system, "asked": self._asked, "wrong": self._wrong, "rights": W.format_of(m.fmt).style != "plain", "bytes": W.format_of(m.fmt).entry > 1}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if not self._walks:
            return {"ready": False}
        f, w = W.format_of(self._machine.fmt), self._walks[self._row]
        full = W.most(f)
        shape = " + ".join(map(str, (*f.split, f.low)))
        fields = [{"name": f"Nivel {k}", "bits": b, "text": f"0x{i:X}"} for k, (b, i) in enumerate(zip(f.split, w.parts, strict=True), 1)] + [{"name": "Posición", "bits": f.low, "text": f"0x{w.where & (1 << f.low) - 1:X}"}]
        levels = [{"name": f"Nivel {k}", "where": f"0x{x.where:X}", "entry": f"0x{x.entry:0{2 * f.entry}X}" if x.entry is not None else "?", "bits": [{"name": n, "on": bool(v)} for n, v in x.flags]} for k, x in enumerate(w.levels, 1)]
        extra = []
        if w.marks:
            extra.append(f"Al usarla se {'pone' if len(w.marks) == 1 else 'ponen'} a 1 {' y '.join(w.marks)} en la última entrada" + ("; hay procesadores que fallan y dejan que lo haga el sistema." if f.style == "riscv" else "."))
        return {"ready": True, "row": self._row, "title": f"{W.OPS[w.op]} en 0x{w.where:X}", "result": W.result(w), "good": not w.error, "fields": fields, "levels": levels, "steps": list(W.told(f, w)), "extra": " ".join(extra),
                "rows": [[f"{x.op} 0x{x.where:X}", f"0x{x.real:X}" if x.real is not None and not x.error else "—", W.result(x)] for x in self._walks],
                "short": [[f"{x.op} 0x{x.where:X}", W.result(x).removeprefix("Error: ").removeprefix("Fallo de página: ").split(" (")[0].capitalize() if x.error or x.value is None else W.result(x)] for x in self._walks],
                "facts": [{"name": "La dirección", "value": f"{f.virtual} bits", "note": shape}, {"name": "Lecturas por acceso", "value": str(len(f.split)), "note": "de la tabla, si no está en la TLB"}, {"name": "Tabla llena", "value": f"{sum(b for _n, b in full):,} bytes".replace(",", " "), "note": f"{sum(n for n, _b in full)} trozos"}]}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]),
                "choices": [{"id": k, "text": n} for k, n in T.CHOICES] if t and t.kind == "can" else [], "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicWalkBridge"]
