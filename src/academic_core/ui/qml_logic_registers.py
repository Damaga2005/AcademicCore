# SPDX-License-Identifier: MIT
"""El puente de «Registros» (``logicregisters``), dentro de «Estados»: qué hace el registro, los ciclos, las ecuaciones, cuándo se repite y la práctica.

Las cuentas son de ``application.logic_registers``."""

from __future__ import annotations

from dataclasses import asdict, replace

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_registers as L
from academic_core.errors import AcademicCoreError

from .qml_devices import _Saved

PARTS = ("states", "registers", "memory", "asmd", "group", "cpu", "pipe", "cache", "irq")
SECTIONS = (("waves", "Cronograma"), ("equations", "Ecuaciones"), ("loops", "Cuándo se repite"))
_OPS = dict(L.OPS)
_CELLS = ("right", "left", "word")


class LogicRegistersBridge(_Saved):
    changed = Signal()
    figured = Signal()
    turned = Signal()
    said = Signal(str)
    KEY = "digital/registers"

    def __init__(self, nav, place, draw, parent=None) -> None:
        self.place, self.draw = place, draw
        self._part, self._section = PARTS[0], "waves"
        self._example = 0
        self._plan = replace(L.EXAMPLES[0][1])
        self._found: L.Study | None = None
        self._row, self._serial = 0, ""
        self._wrong = ""
        self._kind, self._seed = "", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        super().__init__(nav, parent)

    # -- guardar
    def _load(self, d: dict) -> None:
        p = d["plan"]
        ops = tuple(str(x) for x in p["ops"])
        steps = tuple(L.Step(*(str(s[k]) for k in ("comb", *_CELLS)), bool(s["clear"])) for s in p["steps"])
        n = len(ops).bit_length() - 1
        if len(ops) not in (1, 2, 4, 8) or any(x and x not in _OPS for x in ops) or int(p["bits"]) not in L.BITS or p["flip"] not in L.FLIPS or d["part"] not in PARTS or d["section"] not in dict(SECTIONS) or len(steps) > L.MAX_STEPS or any(len(s.comb) != n or set(s.comb) - {"0", "1"} for s in steps):
            return
        self._plan = L.Plan(int(p["bits"]), ops, p["flip"], str(p["right"]), str(p["left"]), str(p["start"]), steps)
        self._part, self._section, self._example, self._serial = d["part"], d["section"], int(d["example"]), str(d["serial"])

    def _save(self) -> None:
        self._keep({"plan": asdict(self._plan), "part": self._part, "section": self._section, "example": self._example, "serial": self._serial})

    # -- calcular
    def _job(self) -> tuple:
        p = replace(self._plan)
        return (repr(p),), L.study, p

    def _put(self, found: L.Study) -> None:
        self._found, self._wrong = found, ""
        self._row = max(0, min(self._row, len(found.turns) - 1))

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._found, self._wrong, self._message = None, L.failure(exc), ""
            self.changed.emit()
            self.figured.emit()

    def _set(self, **kw) -> None:
        self._plan = replace(self._plan, **kw)
        self._example = -1
        self._save()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    @Slot(str)
    def show(self, part: str) -> None:
        """Las máquinas de estados, los registros o las memorias."""
        if part in PARTS and part != self._part:
            self._part = part
            self._save()
            self.turned.emit()

    @Property(str, notify=turned)
    def part(self) -> str:
        return self._part

    # -- el registro
    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._set(**{k: getattr(L.EXAMPLES[i][1], k) for k in ("bits", "ops", "flip", "right", "left", "start", "steps")})
            self._example, self._row = i, 0
            self._save()
            self.changed.emit()

    @Slot(int)
    def bits(self, n: int) -> None:
        if n not in L.BITS or n == self._plan.bits:
            return
        def fit(v: str) -> str:                             # se conservan los bits de menos peso
            return v[-n:].rjust(n, "0") if v and not set(v) - {"0", "1"} else v
        self._set(bits=n, start=fit(self._plan.start), steps=tuple(replace(s, word=fit(s.word)) for s in self._plan.steps))

    @Slot(int)
    def controls(self, n: int) -> None:
        """Cuántas entradas de control: se conservan las operaciones que quepan."""
        if n not in range(len(L.CONTROLS)) or 1 << n == len(self._plan.ops):
            return
        ops = (*self._plan.ops, *("conservar",) * 8)[: 1 << n]
        self._set(ops=tuple(ops), steps=tuple(replace(s, comb=s.comb[-n:].rjust(n, "0") if n else "") for s in self._plan.steps))

    @Slot(int, str)
    def operation(self, i: int, op: str) -> None:
        if 0 <= i < len(self._plan.ops) and (op in _OPS or op == ""):
            self._set(ops=tuple(op if k == i else x for k, x in enumerate(self._plan.ops)))

    @Slot(str)
    def flip(self, flip: str) -> None:
        if flip in L.FLIPS:
            self._set(flip=flip)

    @Slot(str, str)
    def source(self, side: str, text: str) -> None:
        """De dónde sale la entrada en serie: de fuera, o de una función de los biestables."""
        if side in ("right", "left"):
            self._set(**{side: text.strip()})

    @Slot(str)
    def begin(self, text: str) -> None:
        try:
            text = L.word(text, self._plan.bits, "Valor inicial")
        except AcademicCoreError:
            pass                                            # se guarda tal cual y se dice qué falla
        self._set(start=text)

    # -- los ciclos
    def _edit(self, i: int, **kw) -> None:
        self._set(steps=tuple(replace(s, **kw) if k == i else s for k, s in enumerate(self._plan.steps)))

    @Slot(int)
    def turn(self, i: int) -> None:
        """La siguiente combinación de control que está definida."""
        if 0 <= i < len(self._plan.steps):
            combs = [c for c in self._plan.combs() if self._plan.op(c)]
            now = self._plan.steps[i].comb
            comb = combs[(combs.index(now) + 1) % len(combs)] if now in combs else (combs or [now])[0]
            data = self._plan.steps[i].word or "0" * self._plan.bits
            self._row = i
            self._edit(i, comb=comb, word=data if combs and self._plan.op(comb) == "cargar" else self._plan.steps[i].word)

    @Slot(int, str, str)
    def cell(self, i: int, what: str, text: str) -> None:
        if not 0 <= i < len(self._plan.steps) or what not in _CELLS:
            return
        text = text.strip()
        if what == "word":
            try:
                text = L.word(text, self._plan.bits, "Dato")
            except AcademicCoreError:
                pass
        elif text not in ("0", "1"):
            self.changed.emit()
            return
        self._row = i
        self._edit(i, **{what: text})

    @Slot(int, bool)
    def clear(self, i: int, on: bool) -> None:
        if 0 <= i < len(self._plan.steps):
            self._row = i
            self._edit(i, clear=on)

    @Slot()
    def more(self) -> None:
        if len(self._plan.steps) < L.MAX_STEPS:
            last = self._plan.steps[-1] if self._plan.steps else L.Step(next((c for c in self._plan.combs() if self._plan.op(c)), ""), word="0" * self._plan.bits)
            self._row = len(self._plan.steps)
            self._set(steps=(*self._plan.steps, replace(last, clear=False)))

    @Slot(int)
    def less(self, i: int) -> None:
        if 0 <= i < len(self._plan.steps):
            self._set(steps=tuple(s for k, s in enumerate(self._plan.steps) if k != i))

    @Slot()
    def wipe(self) -> None:
        self._row = 0
        self._set(steps=())

    @Slot(str)
    def serial(self, text: str) -> None:
        self._serial = text.strip()
        self._save()
        self.changed.emit()

    @Slot(str)
    def send(self, side: str) -> None:
        """Los ciclos que meten el dato en serie, detrás de los que haya."""
        try:
            new = L.feed(self._plan, self._serial, side)
            if len(self._plan.steps) + len(new) > L.MAX_STEPS:
                new = ()
                self.said.emit(f"Caben {L.MAX_STEPS} ciclos: quita alguno.")
        except AcademicCoreError as exc:
            self.said.emit(L.failure(exc))
            return
        if new:
            self._row = len(self._plan.steps)
            self._set(steps=(*self._plan.steps, *new))

    # -- cómo se mira
    @Slot(int)
    def look(self, i: int) -> None:
        if self._found is not None and self._found.turns:
            self._row = i % len(self._found.turns)
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def section(self, section: str) -> None:
        if section in dict(SECTIONS):
            self._section = section
            self._save()
            self.changed.emit()

    @Slot()
    def toDraw(self) -> None:  # noqa: N802
        if self._found is None:
            return
        try:
            self.draw.take(L.drawn(self._found))
        except (AcademicCoreError, ValueError) as exc:
            self.said.emit(L.failure(exc))
            return
        self.place.go("draw")

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(L.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = L.task(self._kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is not None:
            self._mine = text
            try:
                self._verdict = L.judge(text, self._task)
            except (AcademicCoreError, ValueError) as exc:
                self._verdict = (False, L.failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        if self._task is not None:
            p = self._task.plan
            self._row = 0
            self._set(bits=p.bits, ops=p.ops, flip=p.flip, right=p.right, left=p.left, start=p.start, steps=p.steps)

    # -- lo que se ve
    def _turn(self) -> L.Turn | None:
        """El ciclo elegido. Mientras se recalcula puede no estar todavía."""
        turns = self._found.turns if self._found is not None else ()
        return turns[min(self._row, len(turns) - 1)] if turns else None

    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        p = self._plan
        serial = {"right": "derecha" in p.ops, "left": "izquierda" in p.ops}
        ctr = " ".join(p.controls)
        return {"examples": [e[0] for e in L.EXAMPLES], "example": self._example, "bits": p.bits, "sizes": list(L.BITS), "controls": len(p.controls), "heads": ctr,
                "ops": [{"comb": c, "op": p.op(c)} for c in p.combs()], "kinds": [{"id": i, "text": t} for i, t in (*L.OPS, ("", "No se da"))], "flip": p.flip, "flips": list(L.FLIPS),
                "serial": serial, "right": p.right, "left": p.left, "start": p.start, "wrong": self._wrong, "full": len(p.steps) >= L.MAX_STEPS, "data": self._serial,
                "steps": [{"comb": s.comb, "op": _OPS.get(p.op(s.comb), "—"), "right": s.right, "left": s.left, "word": s.word, "clear": s.clear, "asksRight": p.op(s.comb) == "derecha" and not p.right, "asksLeft": p.op(s.comb) == "izquierda" and not p.left, "asksWord": p.op(s.comb) == "cargar"} for s in p.steps],
                "sections": [{"id": i, "text": t} for i, t in SECTIONS], "section": self._section}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        if s is None:
            return {"ready": False, "after": []}
        p, out = s.plan, {"ready": True, "row": self._row, "after": [t.after for t in s.turns]}
        t = self._turn()
        if t is not None:
            plain, signed, hexa = L.values(t.after)
            out |= {"title": f"Ciclo {self._row + 1} de {len(s.turns)}: {'borrado' if t.clear else _OPS[t.op].lower()}", "meaning": L.meaning(t, p), "number": f"{t.after} = {plain}" + (f", {signed} con signo" if signed != plain else "") + f", 0x{hexa}", "gone": f"Se va un {t.out}." if t.out else ""}
        lit, ter = s.design.coste
        out["equations"] = [f"{f} = {e}" for f, e in L.equations(s)] + [f"{x} = {e}" for x, e in (("R", p.right), ("L", p.left)) if e and x in s.design.entradas_usadas()]
        out["cost"] = f"{ter} productos y {lit} literales en total. Las combinaciones de control que no se dan se aprovechan para simplificar." if "" in p.ops else f"{ter} productos y {lit} literales en total."
        out["rivals"] = [[f, str(b), str(a)] for f, a, b in s.rivals]
        out["rival"] = [r[0] for r in s.rivals].index(p.flip)
        out["loops"] = [{"title": (f"{' '.join(p.controls)} = {x.comb}, {_OPS[x.op].lower()}" if p.controls else _OPS[x.op]) + f": vuelve cada {len(x.cycle)} ciclos" if len(x.cycle) > 1 else (f"{x.comb}: " if p.controls else "") + f"se queda en {x.cycle[0]}",
                         "path": (f"Primero {' → '.join(x.lead)}. " if x.lead else "") + (" → ".join([*x.cycle[:33], *(["…"] if len(x.cycle) > 33 else [x.cycle[0]])]) if len(x.cycle) > 1 else ""), "others": _others(x, p.bits)} for x in s.loops]
        return out

    @Property("QVariant", notify=figured)
    def picture(self) -> dict:
        return L.moves(t) if (t := self._turn()) is not None else {}

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        return L.waves(self._found) if self._found is not None else {}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown,
                "hint": {"after": "1010", "order": "1 0 1 0", "equation": "S·R + S'·Q3", "cycle": "8", "number": "12"}.get(self._kind, "")}


def _others(x: L.Loop, bits: int) -> str:
    """Los demás ciclos: si el registro cae en uno, no sale."""
    rest = [c for c in x.all if set(c) != set(x.cycle)]
    if not rest:
        return "Pasa por todos los valores: empiece donde empiece, es el mismo ciclo." if len(x.cycle) == 1 << bits else "Empiece donde empiece, acaba en este ciclo."
    stuck = [c[0] for c in rest if len(c) == 1]
    loops = [c for c in rest if len(c) > 1]
    parts = []
    if stuck:
        parts.append(f"Si cae en {' o en '.join(stuck[:4])}{' (y más)' if len(stuck) > 4 else ''}, se queda parado.")
    if loops:
        parts.append(f"Hay {len(loops)} {'ciclo' if len(loops) == 1 else 'ciclos'} más, {'de ' + str(len(loops[0])) + ' valores' if len({len(c) for c in loops}) == 1 else 'de distinto largo'}: el que pasa por {loops[0][0]}" + (" y otros." if len(loops) > 1 else "."))
    if len(x.cycle) == (1 << bits) - 1:
        parts.insert(0, "Es lo más largo posible con esta realimentación.")
    return " ".join(parts)


__all__ = ["LogicRegistersBridge"]
