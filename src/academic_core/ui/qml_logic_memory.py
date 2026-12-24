# SPDX-License-Identifier: MIT
"""El puente de «Memorias» (``logicmemory``), dentro de «Estados»: RAM, cola FIFO, memorias en un bus y la práctica.

Las cuentas son de ``application.logic_memory``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_memory as L
from academic_core.errors import AcademicCoreError
from . import state_store

PARTS = (("ram", "Leer y escribir"), ("queue", "Cola FIFO"), ("bus", "En un bus"), ("time", "Tiempos"))
_KINDS = dict(L.KINDS)
KEY = "digital/memory"


class LogicMemoryBridge(QObject):
    changed = Signal()
    figured = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._part = "ram"
        self._ram, self._queue, self._bus = L.RAMS[0][1], L.QUEUES[0][1], L.BUSES[0][1]
        self._try = {"ram": 0, "queue": 0, "bus": 0, "time": 0}
        self._rows = {"ram": 0, "queue": 0}
        self._burst = {"burst": "120", "put": "80", "take": "50"}
        self._where = ""
        self._kind, self._seed = "", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            self._load(json.loads(str(state_store.shell_settings().value(KEY, ""))))
        except (KeyError, TypeError, ValueError):
            pass
        self._work()

    # -- guardar
    def _load(self, d: dict) -> None:
        r, q, b = d["ram"], d["queue"], d["bus"]
        ram = L.Ram(int(r["lines"]), int(r["width"]), str(r["kind"]), tuple(L.Access(str(s["where"]), bool(s["write"]), str(s["data"])) for s in r["steps"]))
        queue = L.Queue(int(q["depth"]), int(q["width"]), tuple(L.Move(bool(s["push"]), bool(s["pop"]), str(s["data"])) for s in q["steps"]))
        bus = L.Bus(int(b["lines"]), tuple((str(n), str(at), str(size), str(skip)) for n, at, size, skip in b["blocks"]))
        if ram.kind not in _KINDS or d["part"] not in dict(PARTS) or max(len(ram.steps), len(queue.steps)) > L.MAX_STEPS or len(bus.blocks) > L.MAX_BLOCKS:
            return
        self._burst = {k: str(d["burst"][k]) for k in self._burst}
        self._try = {k: int(d["try"].get(k, 0)) for k in self._try}
        self._ram, self._queue, self._bus, self._part, self._where = ram, queue, bus, d["part"], str(d["where"])

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"ram": asdict(self._ram), "queue": asdict(self._queue), "bus": asdict(self._bus), "part": self._part, "burst": self._burst, "try": self._try, "where": self._where}, ensure_ascii=False))

    # -- calcular
    def _work(self) -> None:
        self._wrong = {"time": "", "ram": "", "queue": "", "bus": "", "depth": "", "where": ""}

        def ask(part: str, fn, *args, empty=()):
            try:
                return fn(*args)
            except (AcademicCoreError, ValueError) as exc:
                self._wrong[part] = L.failure(exc)
                return empty
        self._seen = ask("ram", L.access, self._ram)
        self._turns = ask("queue", L.queue, self._queue)
        self._chart = ask("bus", L.chart, self._bus, empty=None)
        self._depth = ask("depth", L.depth, *self._burst.values(), empty=None)
        self._told = ask("where", L.who, self._chart, self._where, empty="") if self._chart is not None and self._where else ""
        for part, turns in (("ram", self._seen), ("queue", self._turns)):
            self._rows[part] = max(0, min(self._rows[part], len(turns) - 1))

    def _renew(self) -> None:
        self._save()
        self._work()
        self.changed.emit()
        self.figured.emit()

    @Slot(str)
    def go(self, part: str) -> None:
        if part in dict(PARTS):
            self._part = part
            self._renew()

    @Slot(int)
    def example(self, i: int) -> None:
        rows = {"ram": L.RAMS, "queue": L.QUEUES, "bus": L.BUSES}.get(self._part, ())
        if 0 <= i < len(rows):
            setattr(self, f"_{self._part}", rows[i][1])
            self._try[self._part] = i
            self._rows |= {self._part: 0} if self._part in self._rows else {}
            self._renew()

    def _set(self, part: str, **kw) -> None:
        setattr(self, f"_{part}", replace(getattr(self, f"_{part}"), **kw))
        self._try[part] = -1
        self._renew()

    # -- la RAM y la cola
    @Slot(str, int)
    def size(self, what: str, n: int) -> None:
        """Líneas y bits de la RAM, o sitios y bits de la cola."""
        if self._part == "ram" and what in ("lines", "width") or self._part == "queue" and what in ("depth", "width"):
            self._set(self._part, **{what: n})

    @Slot(str)
    def kind(self, kind: str) -> None:
        if kind in _KINDS:
            self._set("ram", kind=kind)

    def _edit(self, i: int, **kw) -> None:
        part = self._part
        steps = getattr(self, f"_{part}").steps
        if part in self._rows and 0 <= i < len(steps):
            self._rows[part] = i
            self._set(part, steps=tuple(replace(s, **kw) if k == i else s for k, s in enumerate(steps)))

    @Slot(int, str, bool)
    def flag(self, i: int, what: str, on: bool) -> None:
        if what in {"ram": ("write",), "queue": ("push", "pop")}.get(self._part, ()):
            extra = {"data": "0"} if what == "write" and on and 0 <= i < len(self._ram.steps) and not self._ram.steps[i].data else {}
            self._edit(i, **{what: on}, **extra)

    @Slot(int, str, str)
    def cell(self, i: int, what: str, text: str) -> None:
        if what in {"ram": ("where", "data"), "queue": ("data",)}.get(self._part, ()):
            self._edit(i, **{what: text.strip().upper().replace("0B", "0b").replace("0D", "0d").replace("0X", "")})

    @Slot()
    def more(self) -> None:
        part = self._part
        if part in self._rows:
            steps = getattr(self, f"_{part}").steps
            if len(steps) < L.MAX_STEPS:
                self._rows[part] = len(steps)
                self._set(part, steps=(*steps, steps[-1] if steps else L.Access("0", True, "0") if part == "ram" else L.Move(True)))
        elif part == "bus" and len(self._bus.blocks) < L.MAX_BLOCKS:
            have = {b[0] for b in self._bus.blocks}
            size = self._bus.blocks[-1][2] if self._bus.blocks else "1K"
            free = next((s for s in (self._chart.segments if self._chart else ()) if not s.names and s.last - s.first + 1 >= L.size_of(size)), None)
            at = -(-free.first // L.size_of(size)) * L.size_of(size) if free else 0
            self._set("bus", blocks=(*self._bus.blocks, (next(f"M{k}" for k in range(1, 99) if f"M{k}" not in have), f"{at:04X}", size, "")))

    @Slot(int)
    def less(self, i: int) -> None:
        part = self._part
        if part == "time":
            return
        name = "blocks" if part == "bus" else "steps"
        rows = getattr(getattr(self, f"_{part}"), name)
        if 0 <= i < len(rows):
            self._set(part, **{name: tuple(x for k, x in enumerate(rows) if k != i)})

    @Slot(int)
    def look(self, i: int) -> None:
        turns = {"ram": self._seen, "queue": self._turns}.get(self._part)
        if turns:
            self._rows[self._part] = i % len(turns)
            self.changed.emit()
            self.figured.emit()

    @Slot(str, str)
    def burst(self, what: str, text: str) -> None:
        if what in self._burst:
            self._burst[what] = text.strip()
            self._renew()

    # -- el bus
    @Slot(int)
    def lines(self, n: int) -> None:
        self._set("bus", lines=n)

    @Slot(int, int, str)
    def block(self, i: int, col: int, text: str) -> None:
        if 0 <= i < len(self._bus.blocks) and 0 <= col < 4:
            self._set("bus", blocks=tuple(tuple(text.strip() if (k, c) == (i, col) else x for c, x in enumerate(b)) for k, b in enumerate(self._bus.blocks)))

    @Slot(str)
    def ask_who(self, text: str) -> None:
        self._where = text.strip()
        self._renew()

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
        m = self._task.model if self._task is not None else None
        if m is None:
            return
        if isinstance(m, tuple):
            self._burst = dict(zip(self._burst, m[1:], strict=True))
            self._part = "queue"
        else:
            part = {L.Ram: "ram", L.Queue: "queue", L.Bus: "bus"}[type(m)]
            setattr(self, f"_{part}", m)
            self._part, self._try[part] = part, -1
            self._rows |= {part: len(m.steps) - 1} if part in self._rows else {}
        self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        p, r, q, b = self._part, self._ram, self._queue, self._bus
        rows = {"ram": L.RAMS, "queue": L.QUEUES, "bus": L.BUSES}.get(p, ())
        return {"parts": [{"id": i, "text": t} for i, t in PARTS], "part": p, "examples": [e[0] for e in rows], "example": self._try[p], "wrong": self._wrong[p],
                "ram": {"lines": r.lines, "width": r.width, "kind": r.kind, "kinds": [{"id": i, "text": t} for i, t in L.KINDS], "steps": [asdict(s) for s in r.steps], "full": len(r.steps) >= L.MAX_STEPS},
                "queue": {"depth": q.depth, "width": q.width, "steps": [asdict(s) for s in q.steps], "full": len(q.steps) >= L.MAX_STEPS},
                "bus": {"lines": b.lines, "blocks": [list(x) for x in b.blocks], "where": self._where, "whereWrong": self._wrong["where"], "full": len(b.blocks) >= L.MAX_BLOCKS},
                "burst": self._burst, "burstWrong": self._wrong["depth"]}

    @Property("QVariant", notify=changed)
    def ram(self) -> dict:
        r, i = self._ram, self._rows["ram"]
        if not self._seen:
            return {"row": -1, "outs": [], "cells": [], "said": ""}
        s = self._seen[i]
        return {"row": i, "outs": [L.hexa(x.out, r.width) for x in self._seen], "cells": [{"at": L.hexa(a, r.lines), "value": L.hexa(v, r.width), "here": a == s.where, "wrote": a == s.where and s.write} for a, v in enumerate(s.cells)], "said": L.told(r, s),
                "facts": f"{1 << r.lines} palabras de {r.width} bits: {(1 << r.lines) * r.width} bits. {r.lines} líneas de dirección."}

    @Property("QVariant", notify=changed)
    def queue(self) -> dict:
        q, i, d = self._queue, self._rows["queue"], self._depth
        out = {"row": -1, "outs": [], "cells": [], "said": "", "lost": sum(t.lost is not None for t in self._turns), "depth": {"words": d.words, "round": d.round, "quick": d.quick, "steps": list(d.steps)} if d is not None else {"words": 0, "round": 0, "quick": 0, "steps": []}}
        if not self._turns:
            return out
        t = self._turns[i]
        what = [f"Sale {L.hexa(t.out, q.width)}." if t.out is not None else "", "Se pide un dato y no hay ninguno: no sale nada." if t.starved else "", f"{L.hexa(t.lost, q.width)} no cabe y se pierde." if t.lost is not None else f"Entra {L.hexa(L.value(q.steps[i].data, (1 << q.width) - 1, 'Dato'), q.width)}." if q.steps[i].push else ""]
        said = " ".join(x for x in what if x) or "No pasa nada."
        return out | {"row": i, "bad": t.lost is not None or t.starved, "said": f"{said} {'Está llena' if t.full else 'Está vacía' if t.empty else f'Quedan {t.count}' if t.count > 1 else 'Queda 1'}.",
                      "outs": [L.hexa(x.out, q.width) if x.out is not None else "—" for x in self._turns], "flags": ["se pierde" if x.lost is not None else "no había" if x.starved else "llena" if x.full else "vacía" if x.empty else "" for x in self._turns],
                      "cells": [{"at": str(k), "value": L.hexa(v, q.width) if v is not None else "", "read": k == t.read, "write": k == t.write} for k, v in enumerate(t.slots)]}

    @Property("QVariant", notify=changed)
    def bus(self) -> dict:
        c = self._chart
        if c is None:
            return {"rows": [], "map": [], "notes": [], "who": ""}
        n, seen = c.lines, set()
        shown = []
        for s in c.segments:
            again = len(s.names) == 1 and s.names[0] in seen
            seen |= set(s.names)
            size = s.last - s.first + 1
            shown.append({"first": L.hexa(s.first, n), "last": L.hexa(s.last, n), "name": " y ".join(s.names) + (" (repetida)" if again else "") if s.names else "libre", "size": L.size_text(size), "tall": max(0, size.bit_length() - n + 5), "kind": "clash" if len(s.names) > 1 else "again" if again else "used" if s.names else "free"})
        notes = [{"bad": True, "text": f"{a} y {b} contestan a la vez desde {L.hexa(at, n)}: chocan en el bus."} for a, b, at in c.clashes]
        notes += [{"bad": False, "text": f"{name} contesta en {times} sitios, porque no se miran todas las líneas. Con menos puertas funciona igual si nadie usa los otros."} for name, _a, _b, _e, times in c.rows if times > 1]
        notes.append({"bad": False, "text": f"Quedan libres {c.free} de {1 << n} posiciones." if c.free else "No queda nada libre."})
        return {"rows": [[name, f"{L.hexa(a, n)} – {L.hexa(b, n)}", eq] for name, a, b, eq, _t in c.rows], "map": shown[:40], "more": max(0, len(shown) - 40), "notes": notes, "who": self._told}

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        return L.ram_waves(self._ram, self._seen) if self._part == "ram" else L.queue_waves(self._queue, self._turns) if self._part == "queue" else {}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown, "opens": bool(t and t.model is not None),
                "hint": {"read": "5A", "queue": "5A", "lines": "12", "range": "3FFF", "select": "A7·A6'", "depth": "16"}.get(self._kind, "")}


__all__ = ["LogicMemoryBridge"]
