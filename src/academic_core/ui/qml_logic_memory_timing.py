# SPDX-License-Identifier: MIT
"""El puente de «Memorias → Tiempos» (``logicmemtime``): las dos hojas de datos, los márgenes, las esperas, el cronograma y la práctica.

Las cuentas son de ``application.logic_memory_timing``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict
from fractions import Fraction

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_memory_timing as M
from academic_core.application import logic_memory_timing_drill as T
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/memory-time"
_CPU = {"read": (("setup", "El dato, antes de leerse"), ("hold", "El dato, después de leerse"), ("rdWide", "Ancho de RD, si se da")), "write": (("wrWide", "Ancho de WR, si se da"), ("keep", "El dato aguanta tras WR"))}
_SIGNALS = {"read": ("addr", "rd", "rdEnd", "look"), "write": ("addr", "wr", "wrEnd", "data")}
_KEYS = {"signals": {k for k, _n in M.SIGNALS}, "cpu": {k for v in _CPU.values() for k, _n in v}, "memory": {k for k, _s, _t in M.READ + M.WRITE}, "glue": {k for k, _n in M.GLUE}, "": {"clock", "cycles"}}


class LogicMemoryTimeBridge(QObject):
    changed = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._link, self._write, self._fixed = M.EXAMPLES[0][1], False, -1
        self._kind, self._seed = "", 0
        self._task: T.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            x = d["link"]
            texts = {g: {str(k): str(v) for k, v in x[g].items() if k in _KEYS[g]} for g in ("cpu", "memory", "glue")}
            sig = {k: (str(v[0]), str(v[1])) for k, v in x["signals"].items() if k in _KEYS["signals"]}
            self._link, self._write = M.Link(str(x["clock"]), str(x["cycles"]), sig, **texts), bool(d["write"])
        except (AttributeError, KeyError, IndexError, TypeError, ValueError):
            pass
        self._work()

    def _work(self) -> None:
        self._got, self._wrong = None, ""
        try:
            self._got = M.study(self._link)
        except (AcademicCoreError, ValueError, OverflowError) as exc:
            self._wrong = failure(exc)

    def _renew(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"link": asdict(self._link), "write": self._write}, ensure_ascii=False))
        self._work()
        self.changed.emit()

    # -- lo que se toca
    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(M.EXAMPLES):
            self._link, self._fixed = M.EXAMPLES[i][1], -1
            self._renew()

    @Slot(str, str, str, int)
    def put(self, group: str, key: str, text: str, col: int) -> None:
        if key in _KEYS.get(group, ()) and col in (0, 1):
            self._link = M.put(self._link, group, key, text.strip(), col)
            self._renew()

    @Slot(bool)
    def writing(self, on: bool) -> None:
        self._write, self._fixed = on, -1
        self._renew()

    @Slot(int)
    def waits(self, n: int) -> None:
        """Cuántas esperas se miran; −1, las que hagan falta."""
        self._fixed = n if 0 <= n <= M.MAX_WAITS else -1
        self.changed.emit()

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
        if self._task is not None:
            self._link, self._write, self._fixed = self._task.link, False, -1
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        x, side = self._link, "write" if self._write else "read"
        names = dict(M.SIGNALS)
        cell = lambda g, k, name: {"group": g, "key": k, "name": name, "value": getattr(x, g).get(k, "")}  # noqa: E731
        return {"examples": [n for n, _l in M.EXAMPLES], "example": next((i for i, (_n, e) in enumerate(M.EXAMPLES) if e == x), -1), "clock": x.clock, "cycles": x.cycles, "write": self._write, "wrong": self._wrong,
                "signals": [{"key": k, "name": names[k], "cycle": x.signals.get(k, ("", ""))[0], "delay": x.signals.get(k, ("", ""))[1], "late": k != "look"} for k in _SIGNALS[side]],
                "cpu": [cell("cpu", k, n) for k, n in _CPU[side]], "memory": [cell("memory", k, f"{t} ({s})") for k, s, t in (M.WRITE if self._write else M.READ)], "glue": [cell("glue", k, n) for k, n in M.GLUE]}

    def _side(self) -> M.Side:
        return self._got.write if self._write else self._got.read

    def _now(self) -> int:
        return self._fixed if self._fixed >= 0 else self._side().waits

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if self._got is None:
            return {"ready": False}
        s, p, w = self._side(), self._got.marks.period, self._now()
        if not s.rows:
            return {"ready": True, "rows": [], "kpis": [], "said": "Escribe algún tiempo de la memoria.", "good": False, "plan": [], "picks": [], "pick": "-1"}
        rows = [{"name": r.name, "how": r.how + (f" + {w} · {M.say(p)}" if w and r.waits else ""), "has": M.say(M.room(r, w, p)), "need": M.say(r.need), "margin": M.say(r.margin(w, p)), "good": r.margin(w, p) >= 0} for r in s.rows]
        bad = [r for r in s.rows if r.margin(w, p) < 0]
        fast = M.fastest(s.rows, w, p)
        top = "—" if fast is None else "sin límite" if not fast else f"{M.say(M.floor_tenth(1000 / fast))} MHz"
        n = self._got.marks.cycles + w
        kpis = [{"name": "Esperas que hacen falta", "value": str(s.waits), "note": "" if not s.stuck else "y aun así no cumple"},
                {"name": "Dura el acceso", "value": f"{M.say(n * p)} ns", "note": f"{n} ciclos de {M.say(p)} ns"},
                {"name": "El reloj más rápido", "value": top, "note": "ningún reloj lo arregla" if fast is None else f"con {w} {'espera' if w == 1 else 'esperas'}" if w else "sin esperas"}]
        if not bad:
            tight = min(s.rows, key=lambda r: r.margin(w, p))
            said = f"Cumple. Lo más justo: «{tight.name}», con {M.say(tight.margin(w, p))} ns de margen."
        else:
            worst = min(bad, key=lambda r: r.margin(w, p))
            said = f"No cumple: en «{worst.name}» faltan {M.say(-worst.margin(w, p))} ns." + (" Esperar no lo arregla: ahí las esperas no dan más tiempo." if not worst.waits else "")
        main = [r for r in s.rows if r.waits and r.key in ("aa", "ce", "oe", "wp", "cw", "dw")]
        plan = [[str(k), *(M.say(M.room(r, k, p)) if M.room(r, k, p) > 0 else "no da" for r in main[:3]), "—" if (q := M.fastest(s.rows, k, p)) is None else "todos" if not q else f"{M.say(M.floor_tenth(1000 / q))} MHz"] for k in range(max(3, s.waits + 1) + 1)] if s.waits < 9 else []
        return {"ready": True, "rows": rows, "kpis": kpis, "said": said, "good": not bad, "plan": plan, "heads": ["Esperas", *(r.name for r in main[:3]), "Reloj máximo"], "now": w,
                "picks": [{"id": "-1", "text": f"Las justas ({s.waits})"}, *({"id": str(k), "text": str(k)} for k in range(min(M.MAX_WAITS, s.waits + 3) + 1))], "pick": str(self._fixed)}

    @Property("QVariant", notify=changed)
    def waves(self) -> dict:
        """El acceso en el peor caso: lo que tarda, lo más tarde; lo que se quita, lo antes."""
        if self._got is None or not self._side().rows:
            return {}
        m, w = self._got.marks, self._now()
        p, at, late = m.period, m.at, m.late
        end = (at["addr"][0] + m.cycles + w) * p
        stop = end + p / 2
        go = lambda k, i: (at[k][0] + (w if k in ("rdEnd", "look", "wrEnd") else 0)) * p + at[k][i]  # noqa: E731

        def low(a: Fraction, b: Fraction) -> list:
            return [r for r in ([0.0, float(a), "1"], [float(a), float(b), "0"], [float(b), float(stop), "1"]) if r[1] > r[0]]

        def bus(a: Fraction, b: Fraction, text: str) -> list:
            return [r for r in ([0.0, float(a), "?"], [float(a), float(b), text], [float(b), float(stop), "?"]) if r[1] > r[0]]
        total = m.cycles + w
        clock = [[float(k * p / 2), float((k + 1) * p / 2), "10"[k % 2]] for k in range(2 * total + 1)]
        start = go("addr", 2) + late["latch"]
        rows = [("Reloj", "dim", False, clock), ("Dirección", "input", True, bus(start, max(start, end), "dirección"))]
        sel = start + late["dec"]
        rows.append(("CS", "line", False, low(sel, max(sel, end))))
        looks: list[float] = []
        if self._write:
            if "wr" in at and "wrEnd" in at:
                rows.append(("WR", "line", False, low(go("wr", 2), max(go("wr", 2), go("wrEnd", 1)))))
                looks = [float(go("wrEnd", 1))]
            if "data" in at and "wrEnd" in at:
                a, keep = go("data", 2) + late["buf"], late["keep"]
                rows.append(("Dato", "output", True, bus(a, max(a, min(stop, go("wrEnd", 1) + (keep[0] * p + keep[1] if keep else 0))), "dato")))
        else:
            if "rd" in at and "rdEnd" in at:
                rows.append(("RD", "line", False, low(go("rd", 2), max(go("rd", 2), go("rdEnd", 1)))))
            from_ = [start + late["aa"]] if late["aa"] is not None else []
            from_ += [sel + late["ce"]] if late["ce"] is not None else []
            from_ += [go("rd", 2) + late["oe"]] if late["oe"] is not None and "rd" in at else []
            if from_:
                a = min(max(from_) + late["buf"], stop)
                rows.append(("Dato", "output", True, bus(a, max(a, min(stop, go("rdEnd", 1) + (late["oh"] or 0) if "rdEnd" in at else end)), "dato")))
            if "look" in at:
                looks = [float(go("look", 1) - late["setup"])]
        # las esperas van justo antes del último ciclo sin ellas: donde las mete el 8088, entre T3 y T4
        names = [f"T{k + 1}" for k in range(m.cycles - 1)] + ["Tw"] * w + [f"T{m.cycles}"]
        return {"rows": [{"name": n, "tone": t, "bus": b, "runs": r} for n, t, b, r in rows], "start": 0.0, "end": float(stop), "total": float(stop), "step": 0,
                "ticks": [[float(k * p), n] for k, n in enumerate(names)], "marks": [], "lines": [float(k * p) for k in range(total + 1)], "lates": looks}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "hint": T.HINTS.get(self._kind, ""), "unit": t.unit if t else "", "mine": self._mine,
                "said": v[1] if v else "", "good": bool(v and v[0]), "shown": self._shown, "steps": list(t.steps) if t and self._shown else []}


__all__ = ["LogicMemoryTimeBridge"]
