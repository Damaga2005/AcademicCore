# SPDX-License-Identifier: MIT
"""El puente de «Interrupciones» (``logicirq``), dentro de «Estados»: el reparto de la CPU, el peor caso y la práctica.

Las cuentas son de ``application.logic_interrupts``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_interrupts as I
from academic_core.application import logic_interrupts_drill as T
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError

from . import state_store

KEY = "digital/interrupts"
MAX_EVENTS = 120
_said = I.said


class LogicInterruptsBridge(QObject):
    changed = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._set, self._row, self._who = I.EXAMPLES[0][1], 0, 0
        self._bad: tuple[int, str, str] | None = None       # una prioridad que no es un número: (fila, texto, aviso)
        self._kind, self._seed = "", 0
        self._task: T.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            self._load(json.loads(str(state_store.shell_settings().value(KEY, ""))))
        except (KeyError, TypeError, ValueError):
            pass
        self._work()

    # -- guardar
    def _load(self, d: dict) -> None:
        rows = tuple(I.Source(str(s["name"]), int(s["prio"]), str(s["lasts"]), str(s["comes"]), str(s["limit"]), bool(s["on"])) for s in d["sources"])
        if 1 <= len(rows) <= I.MAX_SOURCES:
            self._set = I.Set(rows, bool(d["nested"]), str(d["enter"]), str(d["leave"]), str(d["until"]))

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps(asdict(self._set), ensure_ascii=False))

    # -- calcular
    def _work(self) -> None:
        self._wrong, self._worst_wrong = self._bad[2] if self._bad else "", ""
        self._show, self._worst, self._other, self._busy = None, (), (), None
        if not self._wrong:
            try:
                self._show = I.play(self._set)
            except (AcademicCoreError, ValueError) as exc:
                self._wrong = failure(exc)
        if self._show:
            try:
                self._busy = I.load(self._set)
                self._worst = I.worst(self._set)
                self._other = I.worst(replace(self._set, nested=not self._set.nested))
            except (AcademicCoreError, ValueError) as exc:
                self._worst, self._worst_wrong = (), failure(exc)
        n = min(len(self._show.events), MAX_EVENTS) if self._show else 0
        self._row = max(0, min(self._row, n - 1))
        self._who = max(0, min(self._who, len(self._worst) - 1))

    def _renew(self) -> None:
        self._save()
        self._work()
        self.changed.emit()

    # -- lo que se toca
    @Slot(int)
    def example(self, i: int) -> None:
        self._set, self._row, self._who, self._bad = I.EXAMPLES[i][1], 0, 0, None
        self._renew()

    @Slot(int, str, str)
    def write(self, i: int, what: str, text: str) -> None:
        if not 0 <= i < len(self._set.sources) or what not in ("name", "prio", "lasts", "comes", "limit"):
            return
        value: object = text.strip()
        if what == "prio":
            if not value.isdigit() or len(value) > 3:
                self._bad = (i, text, f"Prioridad de {self._set.sources[i].name}: escribe un número entero, y la 0 es la que más manda.")
                self._work()
                self.changed.emit()
                return
            self._bad, value = None, int(value)
        self._set = replace(self._set, sources=tuple(replace(s, **{what: value}) if k == i else s for k, s in enumerate(self._set.sources)))
        self._renew()

    @Slot(int, bool)
    def allow(self, i: int, on: bool) -> None:
        if 0 <= i < len(self._set.sources):
            self._set = replace(self._set, sources=tuple(replace(s, on=on) if k == i else s for k, s in enumerate(self._set.sources)))
            self._renew()

    @Slot(str, str)
    def put(self, what: str, text: str) -> None:
        if what in ("enter", "leave", "until"):
            self._set = replace(self._set, **{what: text.strip()})
        elif what == "nested":
            self._set = replace(self._set, nested=text == "1")
        else:
            return
        self._renew()

    @Slot()
    def more(self) -> None:
        s = self._set.sources
        if len(s) < I.MAX_SOURCES:
            names = {x.name for x in s}
            name = next(f"nueva {k}" if k > 1 else "nueva" for k in range(1, 20) if (f"nueva {k}" if k > 1 else "nueva") not in names)
            self._set = replace(self._set, sources=(*s, I.Source(name, min(99, max(x.prio for x in s) + 1), "2", "cada 20")))
            self._renew()

    @Slot(int)
    def less(self, i: int) -> None:
        if len(self._set.sources) > 1 and 0 <= i < len(self._set.sources):
            self._bad = None
            self._set = replace(self._set, sources=tuple(s for k, s in enumerate(self._set.sources) if k != i))
            self._renew()

    @Slot()
    def byLimit(self) -> None:  # noqa: N802
        try:
            self._set = I.by_limit(self._set)
        except (AcademicCoreError, ValueError) as exc:
            self._worst_wrong = failure(exc)
            self.changed.emit()
            return
        self._bad = None
        self._renew()

    @Slot(int)
    def look(self, i: int) -> None:
        if self._show and self._show.events:
            self._row = i % min(len(self._show.events), MAX_EVENTS)
            self.changed.emit()

    @Slot(int)
    def pick(self, i: int) -> None:
        if 0 <= i < len(self._worst):
            self._who = i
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
        """Las interrupciones del ejercicio, al reparto."""
        if self._task is not None:
            self._set, self._row, self._who, self._bad = self._task.set, 0, 0, None
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        q = self._set
        rows = [{"name": s.name, "prio": self._bad[1] if self._bad and self._bad[0] == i else str(s.prio), "lasts": s.lasts, "comes": s.comes, "limit": s.limit, "on": s.on} for i, s in enumerate(q.sources)]
        return {"rows": rows, "wrong": self._wrong, "nested": q.nested, "enter": q.enter, "leave": q.leave, "until": q.until, "full": len(rows) >= I.MAX_SOURCES, "examples": [n for n, _q in I.EXAMPLES], "example": next((i for i, (_n, x) in enumerate(I.EXAMPLES) if x == q), -1)}

    def _tell(self, e: I.Event) -> str:
        name = lambda k: self._set.sources[k].name if k >= 0 else "el programa principal"  # noqa: E731
        if e.what == "ask":
            rival = self._set.sources[e.other].prio - self._set.sources[e.who].prio if e.other >= 0 else 1
            if e.other >= 0 and (rival <= 0 or not self._set.nested):
                return f"Pide {name(e.who)}. Espera: " + ("la que se atiende no se corta." if not self._set.nested and rival > 0 else f"{name(e.other)} " + ("tiene la misma prioridad." if not rival else "manda más."))
            return f"Pide {name(e.who)}."
        if e.what == "lost":
            return f"Pide {name(e.who)}, pero su petición anterior todavía espera: esta se pierde."
        if e.what == "cut":
            return f"Entra {name(e.who)}, que manda más, y corta a {name(e.other)}."
        if e.what == "start":
            return f"Entra {name(e.who)}."
        return f"Acaba {name(e.who)}." + (f" Sigue {name(e.other)}." if e.other >= 0 else "")

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        w, q = self._show, self._set
        if w is None:
            return {"ready": False}
        full = float(w.until)
        lanes = [{"name": s.name, "prio": s.prio, "on": s.on, "runs": [], "waits": [], "asks": [], "lost": []} for s in q.sources]
        lanes.append({"name": "programa", "prio": -1, "on": True, "runs": [], "waits": [], "asks": [], "lost": []})
        for p in w.pieces:
            lanes[p.who]["runs"].append([float(p.start) / full, float(p.end) / full])
        for c in w.calls:
            lanes[c.who]["lost" if c.lost else "asks"].append(float(c.asked) / full)
            if not c.lost:
                lanes[c.who]["waits"].append([float(c.asked) / full, float(c.end if c.end is not None else w.until) / full])
        step = next(s for s in (x * 10**k for k in range(-6, 10) for x in (I.Fraction(1), I.Fraction(2), I.Fraction(5))) if w.until / s <= 10)
        events = w.events[:MAX_EVENTS]
        rows, idle = [], sum((p.end - p.start for p in w.pieces if p.who < 0), I.Fraction(0))
        for i, s in enumerate(q.sources):
            mine = [c for c in w.calls if c.who == i]
            late = [c.start - c.asked for c in mine if c.start is not None]
            took = [c.end - c.asked for c in mine if c.end is not None]
            rows.append([s.name, str(len(mine)), _said(max(late)) if late else "–", _said(max(took)) if took else "–", str(sum(c.lost for c in mine))])
        e = events[self._row] if events else None
        return {"ready": True, "lanes": lanes, "marks": [{"at": float(k * step / w.until), "text": _said(k * step)} for k in range(int(w.until / step) + 1)], "row": self._row, "count": len(events), "few": f"Se cuentan los {MAX_EVENTS} primeros momentos de {len(w.events)}." if len(w.events) > MAX_EVENTS else "",
                "at": float(e.at) / full if e else -1, "said": f"En {_said(e.at)}. {self._tell(e)}" if e else "No llega ninguna.", "rows": rows,
                "facts": [{"name": "Para el programa principal", "value": f"{_said(idle * 100 / w.until, 1)} %", "note": "del tiempo que se mira"}, {"name": "Peticiones perdidas", "value": str(sum(c.lost for c in w.calls)), "note": f"de {len(w.calls)}"}]}

    @Property("QVariant", notify=changed)
    def worst(self) -> dict:
        if not self._show:
            return {"ready": False}
        rows, other = [], {x.who: x for x in self._other}
        show = lambda x: _said(x.time) if x.time is not None else f"> {_said(I.arrivals(self._set.sources[x.who])[0])}"  # noqa: E731
        for x in self._worst:
            rows.append([self._set.sources[x.who].name, show(x), _said(x.limit), "sí" if x.fits else "no", show(other[x.who]) if x.who in other else "–"])
        now = self._worst[self._who] if self._worst else None
        return {"ready": True, "wrong": self._worst_wrong, "rows": rows, "row": self._who, "other": "Sin cortar" if self._set.nested else "Cortando", "name": self._set.sources[now.who].name if now else "", "steps": list(now.steps) if now else [],
                "load": f"Entre todas piden el {_said(self._busy * 100, 2)} % del tiempo." + (" No cabe." if self._busy > 1 else "") if self._busy is not None else ""}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "hint": T.HINTS.get(self._kind, ""), "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicInterruptsBridge", "MAX_EVENTS"]
