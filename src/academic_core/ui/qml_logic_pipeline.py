# SPDX-License-Identifier: MIT
"""El puente de «Segmentación» (``logicpipe``), dentro de «Estados»: el diagrama de etapas, el CPI medio y la práctica.

Las cuentas son de ``application.logic_pipeline``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_pipeline as P
from academic_core.application import logic_pipeline_drill as T
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError, ValidationError

from . import state_store

KEY = "digital/pipeline"
MAX_ROWS = 40                                               # las que se dibujan
_MIX = (("clock", "Ciclo (ns)"), ("data", "Esperas por instrucción"), ("branch", "% de saltos condicionales"), ("wrong", "% de ellos que cuestan"), ("cost", "Ciclos que cuesta cada uno"), ("jump", "% de saltos sin condición"), ("jumped", "Ciclos que cuesta cada uno"))


def _num(v, digits: int = 3) -> str:
    return format(Decimal(f"{v:.{digits}f}").normalize(), "f").replace(".", ",")


def _reg(r: str) -> str:
    return r.upper() if r[0] == "r" and r[1:].isdigit() else r if r[0] == "x" else "$" + r


def _cycles(n: int) -> str:
    return f"{n} ciclo" + "s" * (n != 1)


class LogicPipelineBridge(QObject):
    changed = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._text, self._machine, self._row = P.EXAMPLES[0][1], P.Machine(), 0
        self._mix = [{"clock": "1", "data": "0,2", "branch": "20", "wrong": "5", "cost": "2", "jump": "0", "jumped": "1"}, {"clock": "0,5", "data": "0,375", "branch": "20", "wrong": "5", "cost": "6", "jump": "0", "jumped": "1"}]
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
        m = P.Machine(**d["machine"])
        if m.where in dict(P.WHERE) and m.guess in dict(P.GUESS) and len(d["mix"]) == 2 and all(set(x) == set(self._mix[0]) for x in d["mix"]):
            self._text, self._machine, self._mix = str(d["text"]), m, [{k: str(v) for k, v in x.items()} for x in d["mix"]]

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"text": self._text, "machine": asdict(self._machine), "mix": self._mix}, ensure_ascii=False))

    # -- calcular
    def _work(self) -> None:
        self._wrong, self._run, self._others = "", None, []
        try:
            self._program = P.read(self._text)
            self._run = P.run(self._program, self._machine)
            self._others = P.others(self._program, self._machine)
        except (AcademicCoreError, ValueError) as exc:
            self._run, self._wrong = None, failure(exc)
        r = self._run
        # en orden de búsqueda: (es de las que acaban, cuál)
        self._film = sorted([(x.fetch, 0, i) for i, x in enumerate(r.rows)] + [(x.fetch, 1, i) for i, x in enumerate(r.lost)]) if r else []
        self._row = max(0, min(self._row, min(len(self._film), MAX_ROWS) - 1))

    def _renew(self) -> None:
        self._save()
        self._work()
        self.changed.emit()

    # -- lo que se toca
    @Slot(str)
    def write(self, text: str) -> None:
        self._text = text
        self._renew()

    @Slot(int)
    def example(self, i: int) -> None:
        self._text, self._row = P.EXAMPLES[i][1], 0
        self._renew()

    @Slot(str, str)
    def put(self, what: str, value: str) -> None:
        if what in ("forward", "same", "late"):
            self._machine = replace(self._machine, **{what: value == "1"})
        elif what == "where" and value in dict(P.WHERE) or what == "guess" and value in dict(P.GUESS):
            self._machine = replace(self._machine, **{what: value})
        else:
            return
        self._renew()

    @Slot(int)
    def look(self, i: int) -> None:
        if self._film:
            self._row = i % min(len(self._film), MAX_ROWS)
            self.changed.emit()

    @Slot(int, str, str)
    def mix(self, which: int, what: str, text: str) -> None:
        if which in (0, 1) and what in self._mix[0]:
            self._mix[which][what] = text.strip()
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
        self._mine, self._verdict, self._shown = self._task.code if self._kind == "order" else "", None, False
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
        """El programa del ejercicio, al diagrama."""
        if self._task is not None and self._task.code:
            self._text, self._row = self._mine if self._kind == "order" and self._mine else self._task.code, 0
            forward = self._kind == "order" or "con adelantamiento" in self._task.text
            self._machine = P.Machine(forward=forward)
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        m = self._machine
        pick = lambda pairs: [{"id": k, "text": t} for k, t in pairs]  # noqa: E731
        return {"text": self._text, "wrong": self._wrong, "examples": [n for n, _t in P.EXAMPLES], "example": next((i for i, (_n, t) in enumerate(P.EXAMPLES) if t == self._text), -1),
                "forward": m.forward, "same": m.same, "late": m.late, "where": m.where, "wheres": pick(P.WHERE), "guess": m.guess, "guesses": pick(P.GUESS)}

    def reasons(self) -> list[tuple[str, list[str]]]:
        """Lo que se dice de cada fila dibujada, para llevarlo todo junto."""
        p = self._program
        return [(p.code[(self._run.lost[i] if lost else self._run.rows[i]).at].text, self._said(k)) for k, (_f, lost, i) in enumerate(self._film[:MAX_ROWS])]

    def _said(self, row: int) -> list[str]:
        r, p = self._run, self._program
        _f, lost, i = self._film[row]
        if lost:
            x = r.lost[i]
            return [f"Se busca de más: {p.code[r.rows[x.after].at].text} manda a otro sitio. Se anula en el ciclo {x.last}."]
        x, out = r.rows[i], []
        def name(k: int) -> str:
            return f"{p.code[r.rows[k].at].text} ({'la anterior' if i - k == 1 else f'{i - k} antes'})"
        for w in x.waits:
            if w.reg:
                out.append(f"Espera {_cycles(w.cycles)} a {_reg(w.reg)}, que viene de {name(w.of)}.")
            else:
                out.append(f"Se busca {_cycles(w.cycles)} tarde, por {name(w.of)}.")
        for v in x.moves:
            out.append(f"{_reg(v.reg)} se adelanta desde {v.out} hasta {v.into}, sin esperar a que se escriba. Viene de {name(v.of)}.")
        return out or ["No espera a nada ni necesita que le adelanten nada."]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        r = self._run
        if r is None:
            return {"ready": False}
        p, rows = self._program, []
        for _f, lost, i in self._film[:MAX_ROWS]:
            x = r.lost[i] if lost else r.rows[i]
            rows.append({"text": p.code[x.at].text, "lost": bool(lost), "from": x.fetch, "cells": [x.stage(c) for c in range(x.fetch, x.last + 1)]})
        n, lap = len(r.rows), P.lap(p, r)
        needs = P.depends(p)
        regs = {k: v for k, v in sorted(r.regs.items()) if v or any(c.to == k for c in p.code)}
        out = {"ready": True, "row": self._row, "rows": rows, "cycles": max((x["from"] + len(x["cells"]) - 1 for x in rows), default=0), "few": f"Se dibujan las {MAX_ROWS} primeras de {len(self._film)}." if len(self._film) > MAX_ROWS else "",
               "title": rows[self._row]["text"], "said": self._said(self._row),
               "facts": [{"name": "Ciclos", "value": str(r.cycles), "note": f"{n} instrucciones"}, {"name": "CPI", "value": _num(r.cpi, 2), "note": "ciclos por instrucción"}, {"name": "Esperas por datos", "value": str(r.data), "note": "ciclos"}, {"name": "Perdidos por saltos", "value": str(r.control), "note": "ciclos"}],
               "lap": f"Cada vuelta del bucle cuesta {_cycles(lap[0])} para {lap[1]} instrucciones: CPI {_num(Decimal(lap[0]) / lap[1], 2)}." if lap else "",
               "others": [[name, str(x.cycles), _num(x.cpi, 2)] for name, _m, x in self._others], "other": next((i for i, (_n, m, _x) in enumerate(self._others) if m == self._machine), -1),
               "needs": [{"kind": {"RAW": "Leer lo escrito", "WAR": "Escribir lo leído", "WAW": "Escribir dos veces"}[d.kind] + f" ({d.kind})", "text": f"{_reg(d.reg)}: {p.code[d.first].text} → {p.code[d.then].text}", "real": d.kind == "RAW"} for d in needs[:24]],
               "regs": ", ".join(f"{_reg(k)} = {v}" for k, v in regs.items()), "cells": ", ".join(f"M[{k}] = {v}" for k, v in sorted(r.cells.items()))}
        return out

    @Property("QVariant", notify=changed)
    def means(self) -> dict:
        """Dos procesadores vistos de media."""
        got, wrong = [], ""
        for i, x in enumerate(self._mix):
            try:
                v = {}
                for k, name in _MIX:
                    try:
                        v[k] = Decimal(x[k].replace(",", "."))
                        if not v[k].is_finite() or v[k] > 10**6:
                            raise InvalidOperation
                    except InvalidOperation:
                        raise ValidationError(f"{name}: escribe un número.") from None
                got.append((P.mean(P.Mix(**v)), v["clock"]))
            except AcademicCoreError as exc:
                wrong = f"{'AB'[i]}. {failure(exc)}"
        said = []
        if len(got) == 2:
            times = [c * t for c, t in got]
            said = [f"{'AB'[i]}: CPI {_num(c)}, {_num(c * t)} ns por instrucción" for i, (c, t) in enumerate(got)]
            fast = 0 if times[0] <= times[1] else 1
            ratio = times[1 - fast] / times[fast]
            said.append("Tardan lo mismo." if times[0] == times[1] else f"El {'AB'[fast]} es {_num(ratio, 3)} veces más rápido.")
        return {"rows": [{"id": k, "name": n, "a": self._mix[0][k], "b": self._mix[1][k]} for k, n in _MIX], "wrong": wrong, "said": said}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "code": t.code if t else "", "hint": T.HINTS.get(self._kind, ""), "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicPipelineBridge", "MAX_ROWS"]
