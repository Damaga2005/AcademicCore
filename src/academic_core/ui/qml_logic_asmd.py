# SPDX-License-Identifier: MIT
"""El puente de «Control y datos» (``logicasmd``), dentro de «Estados»: el algoritmo escrito, sus ciclos, el hardware, el control y la práctica.

Las cuentas son de ``application.logic_asmd``."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_asm as ASM
from academic_core.application import logic_asmd as L
from academic_core.application import logic_asmd_drill as P
from academic_core.application import logic_micro as M
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/asmd"
BASES = (("dec", "Decimal"), ("bin", "Binario"), ("hex", "Hexadecimal"))
SECTIONS = (("waves", "Cronograma"), ("parts", "Circuito"), ("control", "Control"), ("micro", "Microprograma"))


class LogicAsmdBridge(QObject):
    changed = Signal()
    figured = Signal()

    def __init__(self, nav, states, registers, parent=None) -> None:
        super().__init__(parent)
        self.nav, self.states, self.registers = nav, states, registers
        self._text, self._example = L.EXAMPLES[0][1], 0
        self._over: dict[str, str] = {}
        self._base, self._section, self._row = "dec", "waves", 0
        self._kind, self._seed = "", 0
        self._task: P.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            if d["base"] in dict(BASES) and d["section"] in dict(SECTIONS):
                self._text, self._example, self._base, self._section = str(d["text"]), int(d["example"]), d["base"], d["section"]
                self._over = {str(k): str(v) for k, v in d["over"].items()}
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
        self._work()

    def _work(self) -> None:
        self._plan = self._run = self._machine = self._micro = self._match = None
        self._wrong = self._apart = self._unwritten = ""
        self._legend: list[tuple[str, str]] = []
        try:
            self._plan = L.read(self._text)
            self._over = {k: v for k, v in self._over.items() if k in self._plan.inputs}
            self._run = L.run(self._plan, self._over)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = failure(exc)
        if self._plan is not None:
            try:
                self._machine, self._legend = L.control(self._plan)
            except (AcademicCoreError, ValueError) as exc:
                self._apart = failure(exc)
            try:
                self._micro = M.build(self._plan)
                if self._run is not None:
                    self._match = M.compare(self._plan, self._micro, self._over)
            except (AcademicCoreError, ValueError) as exc:
                self._unwritten = failure(exc)
        self._row = max(0, min(self._row, len(self._run.cycles) - 1)) if self._run else 0

    def _tell(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"text": self._text, "example": self._example, "over": self._over, "base": self._base, "section": self._section}, ensure_ascii=False))
        self.changed.emit()
        self.figured.emit()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._put(L.EXAMPLES[i][1], i)

    def _put(self, text: str, example: int = -1) -> None:
        self._text, self._example, self._over, self._row = text, example, {}, 0
        self._work()
        self._tell()

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._text, self._example = text, -1
            self._work()
            self._tell()

    @Slot(str, str)
    def feed(self, name: str, text: str) -> None:
        if self._plan is not None and name in self._plan.inputs:
            self._over[name] = text.strip()
            self._work()
            self._tell()

    @Slot(str)
    def base(self, base: str) -> None:
        if base in dict(BASES):
            self._base = base
            self._tell()

    @Slot(str)
    def section(self, section: str) -> None:
        if section in dict(SECTIONS):
            self._section = section
            self._tell()

    @Slot(int)
    def look(self, i: int) -> None:
        if self._run is not None:
            self._row = max(0, min(i, len(self._run.cycles) - 1))
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def toStates(self) -> None:  # noqa: N802
        """El control, en «Máquinas de estados»."""
        if self._machine is not None:
            self.states.chart(ASM.written(self._machine))
            self.registers.show("states")

    @Slot()
    def toMicro(self) -> None:  # noqa: N802
        """El microprograma, en el editor, con los mismos valores."""
        if self._micro is not None:
            over = dict(self._over)
            self._put(self._micro.text)
            for k, v in over.items():
                self.feed(k, v)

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
        if self._task is not None and self._task.chart:
            self._put(self._task.chart)

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        p = self._plan
        return {"examples": [n for n, _t in L.EXAMPLES], "example": self._example, "text": self._text, "wrong": self._wrong, "bases": [{"id": i, "text": t} for i, t in BASES], "base": self._base, "sections": [{"id": i, "text": t} for i, t in SECTIONS], "section": self._section,
                "inputs": [{"name": n, "bits": b, "value": self._over.get(n, v)} for n, (b, v) in p.inputs.items()] if p else [],
                "unproven": f"Hay demasiados valores para comprobar que {' y '.join(p.unproven)} {'tenga' if len(p.unproven) == 1 else 'tengan'} siempre un camino. Si falta alguno en estos ciclos, se dirá." if p and p.unproven else ""}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        p, r = self._plan, self._run
        if r is None or not r.cycles:
            return {"ready": False}
        i, show = self._row, lambda n, v: L.shown(v, p.regs[n][0] if n in p.regs else p.inputs[n][0] if n in p.inputs else 1 + v.bit_length(), self._base)
        c, regs = r.cycles[i], list(p.regs)
        after = r.cycles[i + 1].values if i + 1 < len(r.cycles) else r.regs
        used = [n for s in p.states if s.name == c.state for x in s.paths for t in x.when or () for e in (t.left, t.right) for n in e.names()]
        saw = ", ".join(f"{n} = {show(n, c.values[n])}" for n in dict.fromkeys(used))
        said = f"En {c.state}{', con ' + saw if saw else ''}: {'se queda' if c.to == c.state else 'pasa a ' + c.to}."
        hw = L.hardware(p)
        return {"ready": True, "row": i, "heads": ["Ciclo", "Estado", *regs], "rows": [[str(k), x.state, *(show(n, x.values[n]) for n in regs)] for k, x in enumerate(r.cycles, 1)],
                "title": f"Ciclo {i + 1} de {len(r.cycles)}", "said": said, "marks": f"Valen 1: {', '.join(c.marks)}." if c.marks else "",
                "puts": [f"{put}:  " + ", ".join(f"{n} pasa de {show(n, c.values[n])} a {show(n, v)}" if v != c.values[n] else f"{n} sigue en {show(n, v)}" for n, v in got.items()) for put, got in c.puts],
                "after": [{"name": n, "value": show(n, after[n]), "new": after[n] != c.values[n]} for n in regs],
                "end": f"Al final, en {r.state}: {', '.join(f'{n} = {show(n, v)}' for n, v in r.regs.items())}." if r.rests else f"No se para en {L.MAX_CYCLES} ciclos: se ha cortado ahí.", "rests": r.rests,
                "parts": [{"name": n, "bits": b, "from": list(src), "text": "no se carga nunca" if not src else f"carga siempre {src[0]}" if len(src) == 1 else f"multiplexor de {len(src)}: {'; '.join(src)}"} for n, b, src in hw.regs],
                "units": [f"{what}: {', '.join(ops)}. " + ("Basta con uno." if most == 1 and len(ops) == 1 else "Nunca coinciden: basta con uno, eligiendo qué le entra." if most == 1 else f"Coinciden hasta {most} en un ciclo.") for what, ops, most in hw.units],
                "status": hw.status and "El control mira: " + ", ".join(hw.status) + "." or "El control no mira nada.",
                "apart": self._apart, "legend": [f"{n}: {t}" for n, t in self._legend], "opens": self._machine is not None}

    @Property("QVariant", notify=changed)
    def micro(self) -> dict:
        m = self._micro
        if m is None:
            return {"ready": False, "wrong": self._unwritten}
        heads, rows, legend = M.table(m)
        n = len(m.words)
        size = f"{n} {'palabra' if n == 1 else 'palabras'} de {m.width()} bits: {len(m.orders)} de órdenes, {m.select} para elegir qué se mira y {2 * m.address} de las dos direcciones. En una memoria de 2^{m.address} direcciones son {m.width() << m.address} bits."
        less = f"Numerando las combinaciones de órdenes que salen bastan {m.packed} bits en vez de {len(m.orders)}, pero hace falta un decodificador detrás." if m.packed < len(m.orders) else ""
        return {"ready": True, "wrong": "", "heads": heads, "rows": rows, "legend": legend, "size": size, "less": less, "said": self._match.said if self._match else "", "same": bool(self._match and self._match.same)}

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        if self._run is None or not self._run.cycles or self._section != "waves":
            return {}
        w = L.waves(self._plan, self._run, self._base)
        w["marks"] = [["", self._row + 0.5]]
        return w

    @Property("QVariant", notify=figured)
    def charts(self) -> list:
        return self.control() if self._section == "control" else []

    def control(self) -> list[dict]:
        """La carta ASM del control, se esté viendo o no."""
        return ASM.picture(self._machine) if self._machine is not None else []

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in P.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown, "opens": bool(t and t.chart)}


__all__ = ["LogicAsmdBridge"]
