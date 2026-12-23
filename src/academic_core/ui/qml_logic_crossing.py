# SPDX-License-Identifier: MIT
"""El puente de «Entre dos relojes» (``logiccross``), dentro de «Tiempos»: los avisos que cruzan, varios bits a la vez y la práctica.

Las cuentas son de ``application.logic_crossing``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_crossing as X
from academic_core.application import logic_crossing_drill as T
from academic_core.application.logic_interrupts import said as _said
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/crossing"
_FIELDS = ("ta", "tb", "off", "setup", "hold", "at")
WINDOW = 24                                                 # ciclos del reloj más rápido que se ven a la vez
MAX_BITS_VALUE = 255


class LogicCrossingBridge(QObject):
    changed = Signal()
    turned = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._on, self._link, self._new, self._from = False, X.Link(), False, 0
        self._pair = ("7", "8")
        self._kind, self._seed = "", 0
        self._task: T.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            link = X.Link(str(d["link"]["way"]), *(str(d["link"][k]) for k in ("ta", "tb", "off", "setup", "hold")), int(d["link"]["stages"]), str(d["link"]["at"]))
            if link.way in dict(X.WAYS) and 2 <= link.stages <= 4:
                self._link, self._on, self._pair = link, bool(d["on"]), (str(d["pair"][0]), str(d["pair"][1]))
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        self._work()

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"on": self._on, "link": asdict(self._link), "pair": self._pair}, ensure_ascii=False))

    def _work(self) -> None:
        self._wrong, self._got, self._ways = "", None, []
        try:
            self._got = X.run(self._link)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = failure(exc)
            return
        for way, _n in X.WAYS:
            try:
                self._ways.append((way, self._got if way == self._link.way else X.run(replace(self._link, way=way))))
            except AcademicCoreError:
                self._ways.append((way, None))              # demasiados finales que seguir

    def _renew(self) -> None:
        self._save()
        self._from = 0
        self._work()
        self.changed.emit()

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
        self._link = X.EXAMPLES[i][1]
        self._renew()

    @Slot(str, str)
    def put(self, what: str, text: str) -> None:
        if what in _FIELDS:
            self._link = replace(self._link, **{what: text.strip()})
            self._renew()

    @Slot(str)
    def way(self, way: str) -> None:
        if way in dict(X.WAYS):
            self._link = replace(self._link, way=way)
            self._renew()

    @Slot(int)
    def stages(self, n: int) -> None:
        if 2 <= n <= 4:
            self._link = replace(self._link, stages=n)
            self._renew()

    @Slot(bool)
    def doubt(self, new: bool) -> None:
        """Si, cuando no se sabe, se queda con lo nuevo."""
        self._new = new
        self.changed.emit()

    @Slot(int)
    def slide(self, way: int) -> None:
        """Media ventana hacia delante o hacia atrás."""
        if self._got:
            self._from = max(0, min(self._from + (1 if way > 0 else -1), self._pages()))
            self.changed.emit()

    @Slot(str, str)
    def number(self, which: str, text: str) -> None:
        self._pair = (text.strip(), self._pair[1]) if which == "from" else (self._pair[0], text.strip())
        self._save()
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
        if self._task is not None and self._task.link is not None:
            self._link = self._task.link
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        x = self._link
        return {**asdict(x), "wrong": self._wrong, "examples": [n for n, _x in X.EXAMPLES], "example": next((i for i, (_n, y) in enumerate(X.EXAMPLES) if y == x), -1), "ways": [{"id": i, "text": t} for i, t in X.WAYS], "new": self._new}

    def _span(self):
        d = self._got.data
        return min(WINDOW * min(d.ta, d.tb), self._got.traces[0].end)

    def _pages(self) -> int:
        span, end = self._span(), self._got.traces[0].end
        return max(0, -(-(end - span) * 2 // span))

    @Property("QVariant", notify=changed)
    def waves(self) -> dict:
        if not self._got:
            return {}
        d, trace, span = self._got.data, self._got.traces[0 if self._new else 1], self._span()
        start = min(self._from * span / 2, trace.end - span)
        stop = start + span

        def runs(changes) -> list:
            ends = [t for t, _v in changes[1:]] + [trace.end]
            return [[float(t), float(min(e, stop)), str(v)] for (t, v), e in zip(changes, ends, strict=True) if e > t and e > start and t < stop]

        def clock(period, first) -> list:
            out, k = [], int((start - first) // period) - 1
            while first + k * period < stop:
                t = first + k * period
                out += [[float(p), float(min(q, stop)), v] for p, q, v in ((t, t + period / 2, "1"), (t + period / 2, t + period, "0")) if p < stop]
                k += 1
            return out
        have = dict(trace.waves)
        flat = ((0, 0),)
        hand = d.way == "hand"
        rows = [("Reloj A", "dim", clock(d.ta, 0)), ("Petición" if hand else "Señal de A", "input", runs(have.get("line", flat))), ("Reloj B", "dim", clock(d.tb, d.off))]
        rows += [(f"B: biest. {i + 1}", "line", runs(have.get(f"b{i + 1}", flat))) for i in range(d.stages)]
        rows.append(("B: aviso", "output", runs(have.get("out", flat))))
        if hand:
            rows += [(f"A: biest. {i + 1}", "line", runs(have.get(f"a{i + 1}", flat))) for i in range(d.stages)]
        step = next(s for s in (x * 10**k for k in range(-4, 10) for x in (X.Fraction(1), X.Fraction(2), X.Fraction(5))) if span / s <= 10)
        ticks = [[float(k * step), _said(k * step)] for k in range(-int(-start // step), int(stop // step) + 1)]
        return {"rows": [{"name": n, "tone": t, "bus": False, "runs": r} for n, t, r in rows], "start": float(start), "end": float(stop), "total": float(trace.end), "step": 0, "ticks": ticks, "marks": [], "lines": [t for t, _x in ticks], "lates": [float(t) for t in trace.doubts]}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        g = self._got
        if g is None:
            return {"ready": False}
        d, n = g.data, X.hold_for(g.data)
        many = lambda k, one, some: f"{k} {one if k == 1 else some}"  # noqa: E731
        count = many(g.least, "llega", "llegan") if g.least == g.most else f"llegan de {g.least} a {g.most}"
        said = ("Se da 1 aviso" if len(d.at) == 1 else f"Se dan {len(d.at)} avisos") + f"; {count}." + (f" {many(g.busy, 'no sale', 'no salen')}, porque aún se espera la respuesta anterior." if g.busy else "")
        if d.way == "pulse":
            tip = f"Para que llegue siempre, el pulso tiene que durar {many(n, 'ciclo', 'ciclos')} de A" + (" y separarse otros tantos del siguiente." if n > 1 else ".")
            if n == 1:
                tip += " Dos avisos seguidos se ven como uno."
        elif d.way == "toggle":
            tip = f"Entre dos avisos tiene que haber al menos {many(n, 'ciclo', 'ciclos')} de A."
        else:
            tip = "No depende de los periodos: lo que sale, llega. A cambio, hay que esperar para volver a avisar."
        rows = []
        for way, r in self._ways:
            name = {"pulse": "Pulso", "toggle": "Cambio de nivel", "hand": "Con respuesta"}[way]
            rows.append([name, "?", "?", "?"] if r is None else [name, str(r.sent), str(r.least) if r.least == r.most else f"{r.least}–{r.most}", _said(r.slowest) if r.slowest is not None else "–"])
        trace = g.traces[0 if self._new else 1]
        return {"ready": True, "said": said, "good": g.least == g.most == len(d.at), "tip": tip, "rows": rows, "row": [w for w, _n in X.WAYS].index(d.way), "doubts": len(trace.doubts), "page": self._from, "pages": self._pages()}

    @Property("QVariant", notify=changed)
    def bits(self) -> dict:
        """Un número de varios bits que cruza, en binario y en código Gray."""
        a, b = self._pair
        out = {"from": a, "to": b, "wrong": "", "rows": [], "said": ""}
        if not all(t.isascii() and t.isdigit() and len(t) <= 3 and int(t) <= MAX_BITS_VALUE for t in (a, b)):
            return {**out, "wrong": f"Escribe dos números de 0 a {MAX_BITS_VALUE}."}
        m, n = int(a), int(b)
        w = max(m, n, 1).bit_length()
        back = {X.gray(v): v for v in range(1 << w)}
        lists = (X.misread(m, n), tuple(sorted(back[v] for v in X.misread(X.gray(m), X.gray(n)))))
        brief = lambda v: ", ".join(map(str, v)) if len(v) <= 6 else ", ".join(map(str, v[:4])) + f"… ({len(v)})"  # noqa: E731
        rows = [["Binario", f"{m:0{w}b}", f"{n:0{w}b}", str((m ^ n).bit_count()), brief(lists[0])], ["Gray", f"{X.gray(m):0{w}b}", f"{X.gray(n):0{w}b}", str((X.gray(m) ^ X.gray(n)).bit_count()), brief(lists[1])]]
        safe = len(lists[1]) <= 2
        said = "No cambia nada." if m == n else "En Gray cambia un bit: se lee el número de antes o el de después, nunca otro." if safe else "En Gray también cambian varios bits: solo sirve para contar de uno en uno. Para un dato cualquiera, déjalo quieto y pasa un aviso, o usa una cola."
        return {**out, "rows": rows, "said": said}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "hint": T.HINTS.get(self._kind, ""), "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown, "opens": bool(t and t.link)}


__all__ = ["LogicCrossingBridge"]
