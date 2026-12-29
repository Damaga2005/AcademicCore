# SPDX-License-Identifier: MIT
"""El puente de «Tabla de verdad → circuito»: la tabla o la expresión, lo que sale de ella y la corrección de lo hecho a mano.

Las cuentas son de ``application.logic_table``, ``logic_rails`` y ``logic_hand``."""

from __future__ import annotations

from dataclasses import asdict

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import logic_blocks as K
from academic_core.application import logic_hand as H
from academic_core.application import logic_rails as R
from academic_core.application import logic_table as T
from academic_core.errors import AcademicCoreError, ValidationError

from .qml_devices import _Saved
from .qml_second_reading import DigitalReader

_PLACES = ("study", "hand", "faults")


class LogicTableBridge(_Saved):
    changed = Signal()
    figured = Signal()
    typed = Signal()                                        # la tabla o la expresión, sin esperar a las cuentas
    KEY = "digital/table"

    def __init__(self, nav, parent=None) -> None:
        self._text, self._own = "A'·B + A·C", False         # `own`: la tabla se ha tocado a mano y ya no es la de la expresión
        self._table = T.read(self._text)
        self._out, self._row, self._answer = 0, -1, 0
        self._form, self._style, self._iec, self._safe = "sop", "and_or", False, False
        self._place, self._refused = "study", ""
        self._found: T.Study | None = None
        self._level, self._seed, self._task = "3", 0, ""
        self._sheet: T.Table | None = None
        self._clean()
        super().__init__(nav, parent)
        self._second = DigitalReader(nav.core, self)
        self._second.opened.connect(nav.go)
        self.changed.connect(self.typed)

    @Property(QObject, constant=True)
    def second(self) -> DigitalReader:
        return self._second

    @Slot(str)
    def askAi(self, text: str) -> None:  # noqa: N802
        self._second.ask(text)

    def _clean(self) -> None:
        n = len(self._sheet.outs[0][1]) if self._sheet else 0
        self._mine, self._sum, self._expr = [""] * n, "", ""
        self._groups: list[list[int]] = []
        self._picked: list[int] = []
        self._marks: list[dict] = []
        self._shown = False

    # -- guardar
    def _load(self, d: dict) -> None:
        table = T.read(str(d["table"]))
        texts = tuple(str(x) for x in d["texts"])
        if len(texts) != len(table.outs):
            return
        self._table, self._text, self._own = T.Table(table.names, table.outs, texts), str(d["text"]), bool(d["own"])
        self._out = min(max(int(d["out"]), 0), len(table.outs) - 1)
        if d["form"] in T.FORMS and d["style"] in R.STYLE:
            self._form, self._style = d["form"], d["style"]
        self._iec, self._safe = bool(d["iec"]), bool(d["safe"])
        if d["place"] in _PLACES:
            self._place = d["place"]
        if d["level"] in dict(H.LEVELS):
            self._level, self._seed = d["level"], int(d["seed"])

    def _save(self) -> None:
        self._keep({"table": T.written(self._table), "texts": list(self._table.texts or ("",) * len(self._table.outs)), "text": self._text, "own": self._own, "out": self._out, "form": self._form, "style": self._style,
                    "iec": self._iec, "safe": self._safe, "place": self._place, "level": self._level, "seed": self._seed})

    # -- calcular
    def _job(self) -> tuple:
        return (self._table, self._out), T.study, self._table, self._out

    def _put(self, found: T.Study) -> None:
        self._found = found
        self._answer = 0
        self._save()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            self._found = None
            self.figured.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._place == "hand" and self._sheet is None:
            self._deal()
        if self._found is None:
            self._again()

    def _renew(self, table: T.Table, out: int = 0) -> None:
        self._table, self._out, self._row, self._refused = table, out, -1, ""
        self._again()
        self.typed.emit()

    # -- la tabla
    @Slot(str)
    def write(self, text: str) -> None:
        if not text.strip():
            return
        try:
            table = T.read(text)
        except (AcademicCoreError, ValueError) as exc:
            said = str(getattr(exc, "message", exc)).split(": ", 1)[-1] if not isinstance(exc, ValidationError) or "INVALID_" in exc.message else exc.message
            self._refused = said[:1].upper() + said[1:] + ("" if said.endswith(".") else ".")
            self.typed.emit()
            return
        self._text, self._own = text.strip(), False
        self._renew(table)

    @Slot(int)
    def size(self, n: int) -> None:
        if 1 <= n <= T.MAX_VARS:
            self._text, self._own = "", True
            self._renew(T.blank(n))

    @Slot(int, int)
    def flip(self, row: int, out: int) -> None:
        if 0 <= out < len(self._table.outs) and 0 <= row < len(self._table.outs[0][1]):
            self._own = True
            self._renew(T.flip(self._table, row, out), out)

    @Slot(str)
    def fill(self, value: str) -> None:
        if value in ("0", "1"):
            self._own = True
            self._renew(T.fill(self._table, value, self._out), self._out)

    @Slot(int)
    def choose(self, out: int) -> None:
        if 0 <= out < len(self._table.outs) and out != self._out:
            self._renew(self._table, out)

    @Slot(int)
    def look(self, row: int) -> None:
        """Una fila: sus valores se ven en el circuito. La misma otra vez la suelta."""
        self._row = -1 if row == self._row else row
        self.typed.emit()
        self.figured.emit()

    # -- lo que se mira
    def _set(self, **what) -> None:
        for k, v in what.items():
            setattr(self, f"_{k}", v)
        self._save()
        self.changed.emit()
        self.figured.emit()

    @Slot(str)
    def go(self, place: str) -> None:
        if place in _PLACES:
            if place == "hand" and self._sheet is None:
                self._deal()
            self._set(place=place)

    @Slot(str)
    def group(self, form: str) -> None:
        if form in T.FORMS and form != self._form:
            self._set(form=form, answer=0, style=next(s[0] for s in R.STYLES if s[2] == form))

    @Slot(str)
    def style(self, style: str) -> None:
        if style in R.STYLE:
            form = R.STYLE[style][2]
            self._set(style=style, form=form, answer=self._answer if form == self._form else 0)

    @Slot(int)
    def answer(self, i: int) -> None:
        if self._found and 0 <= i < len(self._found.forms[self._form].answers):
            self._set(answer=i)

    @Slot(bool)
    def symbols(self, iec: bool) -> None:
        self._set(iec=iec)

    @Slot(bool)
    def steady(self, on: bool) -> None:
        self._set(safe=on)

    @Slot(result=bool)
    def copy(self) -> bool:
        s = self._found
        if s is None:
            return False
        lines = [f"{s.name}({', '.join(s.table.names)}) = {s.sigma}", f"{s.name} = {s.pi}", *(f"{s.name} = {s.forms[k].answers[0].text}" for k in T.FORMS)]
        QGuiApplication.clipboard().setText("\n".join(dict.fromkeys(lines)))
        return True

    # -- a mano
    def _deal(self) -> None:
        self._task = H.exercise(self._level, self._seed)
        self._sheet = T.read(self._task)
        self._clean()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()
        self._set()

    @Slot(str)
    def level(self, level: str) -> None:
        if level in dict(H.LEVELS) and level != self._level:
            self._level = level
            self._deal()
            self._set()

    @Slot()
    def mineToo(self) -> None:
        """La función que se está mirando, para hacerla a mano."""
        name = self._table.outs[self._out]
        body = self._table.texts[self._out] if self._table.texts else ""
        self._sheet = T.Table(self._table.names, (name,), (body,))
        self._task = f"{name[0]} = {body or T.canonical(self._sheet)[0]}"
        self._clean()
        self._set(place="hand")

    @Slot(int)
    def put(self, row: int) -> None:
        if 0 <= row < len(self._mine):
            self._mine[row] = {"": "0", "0": "1", "1": ""}[self._mine[row]]
            self._marks = []
            self.changed.emit()

    @Slot(int)
    def pick(self, cell: int) -> None:
        if cell in self._picked:
            self._picked.remove(cell)
        elif 0 <= cell < len(self._mine):
            self._picked.append(cell)
        self.changed.emit()

    @Slot()
    def close(self) -> None:
        """El grupo que se estaba marcando ya está."""
        if self._picked:
            self._groups.append(sorted(self._picked))
            self._picked, self._marks = [], []
            self.changed.emit()

    @Slot(int)
    def drop(self, i: int) -> None:
        if 0 <= i < len(self._groups):
            self._groups.pop(i)
            self._marks = []
            self.changed.emit()

    @Slot(str, str)
    def mark(self, sums: str, expr: str) -> None:
        """Corrige lo que se haya contestado; lo que está en blanco no se cuenta mal."""
        self.close()
        self._sum, self._expr = sums, expr
        marks = []
        if any(self._mine):
            marks.append(H.table_mark(self._sheet, self._mine))
        if sums.strip():
            marks.append(H.sum_mark(self._sheet, sums))
        if self._groups:
            marks += H.group_marks(self._sheet, self._groups)
        if expr.strip():
            marks.append(H.expression_mark(self._sheet, expr))
        self._marks = [asdict(m) for m in marks] or [{"level": "warn", "text": "Rellena algo primero: la tabla, los mintérminos, los grupos o la expresión."}]
        self.changed.emit()

    @Slot(bool)
    def reveal(self, on: bool) -> None:
        self._shown = on
        self.changed.emit()

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t = self._sheet
        if t is None:
            return {"task": "", "names": [], "rows": [], "chart": {}, "groups": [], "marks": [], "levels": [], "picked": [], "level": "", "sum": "", "expr": "", "shown": False, "solution": [], "name": ""}
        n, checked = len(t.names), bool(self._marks)
        good = H.rows(t, self._mine) if checked else [""] * len(self._mine)
        full = all(self._mine) and "bad" not in H.rows(t, self._mine)
        # el mapa se rellena con lo que ha puesto el alumno; los indiferentes los da el enunciado
        cells = ["X" if v == "X" else m for v, m in zip(t.outs[0][1], self._mine, strict=True)]
        groups = [T.Group(tuple(g), "", (), False, "") for g in [*self._groups, *([sorted(self._picked)] if self._picked else [])]]
        chart = T.chart(t.names, t.outs[0][1])
        return {"task": self._task, "name": t.outs[0][0], "names": list(t.names), "level": self._level, "levels": [{"id": i, "text": q} for i, q in H.LEVELS], "marks": self._marks, "sum": self._sum, "expr": self._expr, "full": full, "shown": self._shown,
                "rows": [{"m": m, "bits": f"{m:0{n}b}", "mine": self._mine[m], "free": v == "X", "mark": good[m], "right": v} for m, v in enumerate(t.outs[0][1])],
                "chart": chart | {"values": cells} if chart else {}, "picked": self._picked, "groups": [", ".join(map(str, g)) for g in self._groups], "outlines": T.outline(t.names, groups[:len(self._groups)]) if chart else [],
                "solution": self._solution(t) if self._shown else []}

    @staticmethod
    def _solution(t: T.Table) -> list[str]:
        f = {k: T.quine_mccluskey(len(t.names), t.ones(), t.ones(0, "X"), nombres=t.names, forma=k) for k in T.FORMS}
        name = t.outs[0][0]
        return [f"{name} = {T.canonical(t)[0]}", *(f"{name} = {f[k].soluciones[0].texto()}" + (f"   (hay {len(f[k].soluciones)} igual de cortas)" if len(f[k].soluciones) > 1 else "") for k in T.FORMS)]

    # -- lo que se ve
    @Property("QVariant", notify=typed)
    def table(self) -> dict:
        t, n = self._table, len(self._table.names)
        return {"text": self._text, "own": self._own, "names": list(t.names), "outs": [o[0] for o in t.outs], "out": self._out, "row": self._row, "error": self._refused, "size": n, "place": self._place,
                "rows": [{"m": m, "bits": f"{m:0{n}b}", "values": [o[1][m] for o in t.outs]} for m in range(1 << n)], "examples": [{"text": a, "name": b or a} for a, b in T.EXAMPLES]}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        out = {"ready": s is not None, "working": self.busy, "error": self._message, "form": self._form, "answer": self._answer, "forms": [{"id": k, "text": "Agrupar los unos" if k == "sop" else "Agrupar los ceros"} for k in T.FORMS],
               "styles": [{"id": i, "text": q} for i, q, *_ in R.STYLES], "style": self._style, "iec": self._iec, "safe": self._safe}
        if s is None:
            return out
        f = s.forms[self._form]
        i = min(self._answer, len(f.answers) - 1)
        a, cures = f.answers[i], f.cures[i]
        values = s.table.outs[s.out][1]
        short = []
        for k, label in T.FORMS.items():
            b = s.forms[k].answers[i if k == self._form else 0]
            terms = f"{len(b.groups)} {'término' if len(b.groups) == 1 else 'términos'} y " if not s.constant else ""
            short.append({"id": k, "name": "Mínima " + label.lower() if k == "sop" else "Mínimo " + label.lower(), "text": f"{s.name} = {b.text}", "count": f"{terms}{b.literals} {'letra' if b.literals == 1 else 'letras'}", "sure": s.forms[k].sure})
        return out | {"name": s.name, "known": s.known, "idle": ("No hace falta " + s.idle[0] if len(s.idle) == 1 else "No hacen falta " + ", ".join(s.idle[:-1]) + " ni " + s.idle[-1]) + ": la salida se puede hacer sin mirarla" + ("s." if len(s.idle) > 1 else ".") if s.idle else "",
                      "constant": s.constant, "sigma": f"{s.name} = {s.sigma}", "pi": f"{s.name} = {s.pi}", "short": short, "seal": f.seal, "sure": f.sure, "answers": len(f.answers), "more": f.many, "steps": f.steps,
                      "groups": [{"term": g.term, "cells": ", ".join(map(str, g.cells)), "why": g.why, "essential": g.essential} for g in a.groups], "chart": s.maps | {"values": list(values)} if s.maps else {}, "outlines": T.outline(s.table.names, a.groups) if not s.constant else [],
                      "glitches": [asdict(g) | {"rows": list(g.rows)} for g in f.glitches[i][:4]], "manyGlitches": len(f.glitches[i]), "cures": [g.term for g in cures], "blocks": [{"id": k, "text": n, "body": b, "opens": not s.constant and K.opens(k, len(s.table.names))} for k, n, b in s.blocks],
                      "algebra": [{"law": x, "what": y, "after": f"{s.name} = {z}"} for x, y, z in s.algebra], "algebraNote": s.algebra_note, "algebraFrom": f"{s.name} = {s.table.texts[s.out]}" if s.algebra else "", "shared": s.shared, "about": R.STYLE[self._style][5]}

    def _net(self) -> R.Net | None:
        s = self._found
        if s is None or s.constant:
            return None
        f = s.forms[self._form]
        i = min(self._answer, len(f.answers) - 1)
        groups = [*f.answers[i].groups, *(f.cures[i] if self._safe else ())]
        net = R.wire(s.table.names, [g.literals for g in groups], self._style)
        R.check(net, s.table.outs[s.out][1])
        return net

    @Property("QVariant", notify=figured)
    def circuit(self) -> dict:
        try:
            net = self._net()
        except ValidationError as exc:
            return {"items": [], "error": exc.message, "facts": [], "values": {}}
        if net is None:
            return {"items": [], "error": "", "facts": [], "values": {}}
        d = R.draw(net, self._found.name)
        inputs = sum(len(g.pins) for g in net.gates)
        complex_ = self._style in ("aoi", "oai") and len(net.gates) > 1
        whole = 2 * inputs_of(net) if complex_ else net.transistors
        facts = [{"name": "Puertas", "value": str(len(net.gates)), "note": ""}, {"name": "Entradas de puerta", "value": str(inputs), "note": ""}, {"name": "Puertas en serie", "value": str(net.depth), "note": ""},
                 {"name": "Transistores CMOS", "value": str(whole), "note": "en una puerta compleja" if complex_ else ""}] if net.gates else []
        values = net.values(self._row) if 0 <= self._row < 1 << len(net.names) else {}
        return {"items": list(d.items), "width": d.width, "height": d.height, "error": "", "facts": facts, "values": values}

    def block(self, kind: str):
        """El circuito de un bloque, para el logigrama."""
        s = self._found
        if s is None or s.constant:
            raise ValidationError("Todavía no hay un circuito que abrir.")
        return K.design(kind, s.name, s.table.names, s.table.outs[s.out][1])

    @Property("QVariant", notify=figured)
    def blocks(self) -> dict:
        """El dibujo de cada bloque que lo tiene, por su nombre."""
        s, out = self._found, {}
        if s is None or s.constant or len(s.table.names) > K.MAX_INPUTS:
            return out
        for kind in (k for k, _n, _b in s.blocks if k in K.KINDS):
            try:
                p = K.picture(kind, s.name, s.table.names, s.table.outs[s.out][1])
            except ValidationError:                         # el texto sigue estando
                continue
            out[kind] = {"items": list(p.items), "width": p.width, "height": p.height, "about": p.about, "values": p.values(self._row) if 0 <= self._row < 1 << len(s.table.names) else {}}
        return out


def inputs_of(net: R.Net) -> int:
    """Pares de transistores si todo el Y-O-NO (u O-Y-NO) va en una puerta: uno por literal, más los inversores de las entradas."""
    ids = {g.id for g in net.gates if g.kind != "NOT"}
    return sum(1 for g in net.gates for p in g.pins if p not in ids)


__all__ = ["LogicTableBridge"]
