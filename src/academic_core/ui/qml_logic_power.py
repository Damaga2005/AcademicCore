# SPDX-License-Identifier: MIT
"""El puente de «Consumo» (``logicpower``), dentro de «Tiempos»: los bloques, la tarea con plazo, el reloj parado y la práctica.

Las cuentas son de ``application.logic_power`` y ``application.logic_gated_clock``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from decimal import Decimal
from fractions import Fraction

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_gated_clock as G
from academic_core.application import logic_power as P
from academic_core.application import logic_power_drill as T
from academic_core.application.circuit_tools import quantity
from academic_core.application.logic_interrupts import said as _said
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store
from .plot import Curva, Ejes, Marcador
from .qml_devices import _span

KEY = "digital/power"
_BLOCK = ("name", "size", "act", "clock", "leak", "busy")
_CHIP = ("volts", "freq", "cell", "lam", "per", "cycles", "limit", "vt")


def _q(v, unit: str) -> str:
    return quantity(Decimal(repr(v)) if isinstance(v, float) else v, unit)


class LogicPowerBridge(QObject):
    changed = Signal()
    figured = Signal()
    turned = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._on, self._chip = False, P.EXAMPLES[0][1]
        self._gate, self._period, self._changes = "and", "20", "5; 47; 66; 93"
        self._kind, self._seed = "", 0
        self._task: T.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            c = d["chip"]
            blocks = tuple(P.Block(*(str(b[k]) for k in _BLOCK), str(b["idle"])) for b in c["blocks"])
            if 1 <= len(blocks) <= P.MAX_BLOCKS and all(b.idle in dict(P.IDLE) for b in blocks) and d["gate"] in dict(G.GATES):
                self._chip = P.Chip(blocks, *(str(c[k]) for k in _CHIP))
                self._on, self._gate, self._period, self._changes = bool(d["on"]), d["gate"], str(d["period"]), str(d["changes"])
        except (KeyError, TypeError, ValueError):
            pass
        self._work()

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"on": self._on, "chip": asdict(self._chip), "gate": self._gate, "period": self._period, "changes": self._changes}, ensure_ascii=False))

    @staticmethod
    def _try(make):
        try:
            return make(), ""
        except (AcademicCoreError, ValueError, OverflowError) as exc:
            return None, failure(exc)

    def _work(self) -> None:
        self._bill, self._wrong = self._try(lambda: P.bill(self._chip))
        self._job, self._job_wrong = self._try(lambda: P.job(self._chip)) if self._bill else (None, "")
        self._clock, self._clock_wrong = self._try(lambda: G.gated(self._gate, self._period, self._changes))

    def _renew(self) -> None:
        self._save()
        self._work()
        self.changed.emit()
        self.figured.emit()

    # -- lo que se toca
    @Slot(bool)
    def show(self, on: bool) -> None:
        if on != self._on:
            self._on = on
            self._save()
            self.turned.emit()

    @Property(bool, notify=turned)
    def on(self) -> bool:
        return self._on

    @Slot(int)
    def example(self, i: int) -> None:
        self._chip = P.EXAMPLES[i][1]
        self._renew()

    @Slot(int, str, str)
    def write(self, i: int, what: str, text: str) -> None:
        if 0 <= i < len(self._chip.blocks) and (what in _BLOCK or what == "idle" and text in dict(P.IDLE)):
            self._chip = replace(self._chip, blocks=tuple(replace(b, **{what: text.strip()}) if k == i else b for k, b in enumerate(self._chip.blocks)))
            self._renew()

    @Slot(str, str)
    def put(self, what: str, text: str) -> None:
        if what in _CHIP:
            self._chip = replace(self._chip, **{what: text.strip()})
            self._renew()

    @Slot()
    def more(self) -> None:
        blocks = self._chip.blocks
        if len(blocks) < P.MAX_BLOCKS:
            have = {b.name for b in blocks}
            self._chip = replace(self._chip, blocks=(*blocks, P.Block(next(f"bloque {k}" for k in range(1, 99) if f"bloque {k}" not in have))))
            self._renew()

    @Slot(int)
    def less(self, i: int) -> None:
        if len(self._chip.blocks) > 1 and 0 <= i < len(self._chip.blocks):
            self._chip = replace(self._chip, blocks=tuple(b for k, b in enumerate(self._chip.blocks) if k != i))
            self._renew()

    @Slot(str)
    def gate(self, kind: str) -> None:
        if kind in dict(G.GATES):
            self._gate = kind
            self._renew()

    @Slot(str, str)
    def enable(self, what: str, text: str) -> None:
        if what == "period":
            self._period = text.strip()
        else:
            self._changes = text.strip()
        self._renew()

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(T.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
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
        if self._task is not None and self._task.chip is not None:
            self._chip = self._task.chip
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        c = self._chip
        rows = [{**{k: getattr(b, k) for k in _BLOCK}, "idle": b.idle} for b in c.blocks]
        return {**{k: getattr(c, k) for k in _CHIP}, "rows": rows, "idles": [{"id": i, "text": t} for i, t in P.IDLE], "wrong": self._wrong, "full": len(rows) >= P.MAX_BLOCKS, "sized": any("λ" in b.size or "lambda" in b.size for b in c.blocks), "gated": any(b.idle != "run" for b in c.blocks),
                "examples": [n for n, _c in P.EXAMPLES], "example": next((i for i, (_n, x) in enumerate(P.EXAMPLES) if x == c), -1)}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        b = self._bill
        if b is None:
            return {"ready": False}
        top = float(max((r.total for r in b.blocks), default=0)) or 1.0
        rows = [[r.name, _q(r.logic, "W"), _q(r.clock, "W"), _q(r.leak, "W"), _q(r.total, "W")] for r in b.blocks]
        bars = [{"name": r.name, "parts": [float(r.logic) / top, float(r.clock) / top, float(r.leak) / top], "text": _q(r.total, "W")} for r in b.blocks]
        saved = (b.before - b.total) / b.before * 100 if b.before else Fraction(0)
        kpis = [{"name": "En total", "value": _q(b.total, "W"), "note": "por conmutar, reloj y fugas"}]
        if any(x.idle != "run" for x in self._chip.blocks):
            kpis.append({"name": "Si nada se parase", "value": _q(b.before, "W"), "note": f"se ahorra el {_said(saved, 1)} %" if saved >= 0 else f"parar gasta un {_said(-saved, 1)} % más"})
        return {"ready": True, "kpis": kpis, "rows": rows, "bars": bars, "steps": list(b.steps)}

    @Property("QVariant", notify=changed)
    def job(self) -> dict:
        t = self._job
        if t is None:
            return {"ready": False, "wrong": self._job_wrong}
        low = min(w.energy for w in t.ways)
        rows = [[w.name, _q(w.freq, "Hz"), _q(w.volts, "V"), _q(w.energy, "J")] for w in t.ways]
        return {"ready": True, "wrong": "", "rows": rows, "row": next(i for i, w in enumerate(t.ways) if w.energy <= low * (1 + 1e-9)), "least": f"Para llegar justo basta con {_q(t.least, 'Hz')}."}

    @Property("QVariant", notify=figured)
    def figure(self):
        t = self._job
        if t is None or not t.curve or not max(y for _x, y in t.curve):
            return None
        dec = lambda v: Decimal(repr(float(v)))  # noqa: E731
        ys = [y for _x, y in t.curve]
        room = (max(ys) - min(ys)) * 0.15 or max(ys) * 0.1
        return (Ejes("Frecuencia", "Energía de la tarea", unidad_x="Hz", unidad_izq="J", x_min=dec(t.curve[0][0]), x_max=dec(t.curve[-1][0]), **_span([max(0, min(ys) - room), max(ys) + room])),
                (Curva("", tuple((dec(x), dec(y)) for x, y in t.curve), color="series0"),), (), (Marcador(dec(t.best.freq), dec(t.best.energy), "la que menos gasta"),))

    @Property("QVariant", notify=changed)
    def clock(self) -> dict:
        g = self._clock
        out = {"gate": self._gate, "period": self._period, "changes": self._changes, "gates": [{"id": i, "text": t} for i, t in G.GATES], "wrong": self._clock_wrong, "said": "", "good": False, "plot": {}}
        if g is None:
            return out

        def runs(changes) -> list:
            ends = [t for t, _v in changes[1:]] + [g.end]
            return [[float(t), float(e), str(v)] for (t, v), e in zip(changes, ends, strict=True) if e > t]
        n = int(g.end / g.period)
        clock = tuple((k * g.period / 2, 1 - k % 2) for k in range(2 * n))
        rows = [("Reloj", "dim", clock), ("Permiso", "input", g.enable), *((("Latch", "line", g.held),) if self._gate == "latch" else ()), ("Reloj que sale", "output", g.out)]
        step = next(s for s in (g.period * k for k in (1, 2, 5, 10, 20)) if g.end / s <= 10)
        ticks = [[float(k * step), _said(k * step)] for k in range(int(g.end / step) + 1)]
        plot = {"rows": [{"name": a, "tone": b, "bus": False, "runs": runs(c)} for a, b, c in rows], "start": 0.0, "end": float(g.end), "total": float(g.end), "step": 0, "ticks": ticks, "marks": [], "lines": [t for t, _x in ticks], "lates": [float(t) for t in g.cut]}
        bad = len(g.cut)
        said = "Todos los pulsos salen enteros." if not bad else ("Hay un flanco" if bad == 1 else f"Hay {bad} flancos") + " fuera de sitio, en " + ", ".join(_said(t) for t in g.cut[:6]) + (("…" if bad > 6 else "") + ". Puede salir un pulso cortado, o uno de más.")
        return {**out, "said": said, "good": not bad, "plot": plot}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "hint": T.HINTS.get(self._kind, ""), "unit": t.unit if t else "", "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown, "opens": bool(t and t.chip)}


__all__ = ["LogicPowerBridge"]
