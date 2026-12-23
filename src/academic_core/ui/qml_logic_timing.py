# SPDX-License-Identifier: MIT
"""El puente de «Tiempos» (``logictimes``): el circuito síncrono que se escribe, sus caminos, los arreglos, el sincronizador y la práctica.

Las cuentas son de ``application.logic_timing``."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_timing as L
from academic_core.errors import AcademicCoreError

from .qml_devices import _Saved

SECTIONS = (("paths", "Caminos"), ("speed", "Qué acelerar"), ("ports", "Entradas y salidas"))
_PARTS = {"regs": ("R", ["", "20", "50", "40", "20", "0"]), "logic": ("C", ["", "20", "60"]), "outs": ("S", [""])}


class LogicTimingBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/timing"

    def __init__(self, nav, place, draw, parent=None) -> None:
        self.place, self.draw = place, draw
        self._example, self._raw = 0, False
        self._alike = True
        self._section, self._what = "paths", "setup"
        self._gate = {"gate": "1", "setup": "0,5", "hold": "0,2"}
        self._sync = {k: d for k, _n, d in L.SYNC}
        self._picked: tuple[str, str] | None = None
        self._found: L.Study | None = None
        self._wrong = ""
        self._fix: L.Repair | None = None
        self._fix_said = ""
        self._task_kind, self._seed, self._task = "", 0, None
        self._mine, self._verdict, self._shown = "", None, False
        self._set_example(0)
        super().__init__(nav, parent)

    def _set_example(self, i: int) -> None:
        _name, self._unit, self._period, self._skew, text = L.EXAMPLES[i]
        self._net, self._example = L.read(text), i

    # -- guardar
    def _load(self, d: dict) -> None:
        sizes = {"regs": 7, "logic": 4, "outs": 2}
        net = L.Net(**{k: [[str(x) for x in r] for r in d["net"][k]] for k in sizes})
        if any(len(r) != n for k, n in sizes.items() for r in getattr(net, k)) or d["unit"] not in dict(L.UNITS) or d["section"] not in dict(SECTIONS) or d["what"] not in ("setup", "hold"):
            return
        self._net, self._unit, self._section, self._what = net, d["unit"], d["section"], d["what"]
        self._period, self._skew, self._example, self._alike = str(d["period"]), str(d["skew"]), int(d["example"]), bool(d["alike"])
        self._gate = {k: str(d["gate"][k]) for k in self._gate}
        self._sync = {k: str(d["sync"][k]) for k in self._sync}

    def _save(self) -> None:
        n = self._net
        self._keep({"net": {"regs": n.regs, "logic": n.logic, "outs": n.outs}, "unit": self._unit, "section": self._section, "what": self._what, "period": self._period, "skew": self._skew, "example": self._example, "alike": self._alike, "gate": self._gate, "sync": self._sync})

    # -- calcular
    def _job(self) -> tuple:
        net, skew = self._net.copy(), self._skew
        return (net.text(), skew), L.study, net, skew

    def _put(self, found: L.Study) -> None:
        self._found, self._wrong = found, ""
        if self._picked not in {(p.start, p.end) for p in found.paths}:
            self._picked = None

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._found, self._wrong, self._message = None, L.failure(exc), ""
            self.changed.emit()
            self.figured.emit()

    def _renew(self) -> None:
        self._fix, self._fix_said = None, ""
        self._save()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    # -- el circuito
    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._set_example(i)
            self._picked, self._raw = None, False
            self._renew()

    def _touch(self) -> None:
        self._example = -1
        self._renew()

    @Slot(str, int, int, str)
    def cell(self, part: str, row: int, col: int, text: str) -> None:
        rows = getattr(self._net, part) if part in _PARTS else []
        if not 0 <= row < len(rows) or not 0 <= col < len(rows[row]):
            return
        text = text.strip()
        if col == 0:
            old = rows[row][0]
            if not text or len(L.feeds(text)) != 1 or text in {r[0] for r in self._net.rows} | set(self._net.inputs()):
                self.changed.emit()
                return
            for r in self._net.rows:                        # el nombre nuevo, en todas partes
                r[1] = " ".join(text if x == old else x for x in L.feeds(r[1]))
        for r in rows if part == "regs" and self._alike and 2 <= col <= 5 else [rows[row]]:
            r[col] = text
        self._touch()

    @Slot(str)
    def more(self, part: str) -> None:
        if part in _PARTS and len(self._net.rows) < L.MAX_PARTS:
            letter, blank = _PARTS[part]
            have = {r[0] for r in self._net.rows} | set(self._net.inputs())
            rows = getattr(self._net, part)
            name = next(f"{letter}{k}" for k in range(1, 99) if f"{letter}{k}" not in have)
            rows.append([name, "", *(rows[-1][2:] if rows else blank[1:])])
            self._touch()

    @Slot(str, int)
    def less(self, part: str, row: int) -> None:
        rows = getattr(self._net, part) if part in _PARTS else []
        if 0 <= row < len(rows):
            gone = rows.pop(row)[0]
            for r in self._net.rows:
                r[1] = " ".join(x for x in L.feeds(r[1]) if x != gone)
            self._touch()

    @Slot(bool)
    def alike(self, on: bool) -> None:
        self._alike = on
        if on and self._net.regs:
            for r in self._net.regs:
                r[2:6] = self._net.regs[0][2:6]
            self._touch()
        self.changed.emit()

    @Slot(bool)
    def asText(self, on: bool) -> None:  # noqa: N802
        self._raw = on
        self.changed.emit()

    @Slot(str)
    def paste(self, text: str) -> None:
        try:
            net = L.read(text)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = L.failure(exc)
            self.changed.emit()
            return
        self._net, self._alike = net, len({tuple(r[2:6]) for r in net.regs}) == 1
        self._touch()

    @Slot(str, str)
    def given(self, key: str, text: str) -> None:
        """Los retardos con que se lee el logigrama."""
        if key in self._gate:
            self._gate[key] = text
            self._save()
            self.changed.emit()

    @Slot()
    def fromDrawing(self) -> None:  # noqa: N802
        self.run(self._drawn, L.from_design, self.draw.board.design, *(self._gate[k] for k in ("gate", "setup", "hold")))
        self.changed.emit()

    def _drawn(self, net: L.Net) -> None:
        self._net, self._unit, self._period, self._skew, self._picked = net, "ns", "", "", None
        self._alike = len({tuple(r[2:6]) for r in net.regs}) == 1
        self._touch()

    # -- cómo se mira
    @Slot(str)
    def unit(self, unit: str) -> None:
        if unit in dict(L.UNITS):
            self._unit = unit
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def period(self, text: str) -> None:
        self._period = text.strip()
        self._save()
        self.changed.emit()
        self.figured.emit()

    @Slot(str)
    def skew(self, text: str) -> None:
        self._skew = text.strip()
        self._renew()

    @Slot(str)
    def section(self, section: str) -> None:
        if section in dict(SECTIONS):
            self._section = section
            self._save()
            self.changed.emit()

    @Slot(str)
    def watch(self, what: str) -> None:
        if what in ("setup", "hold") and what != self._what:
            self._what, self._picked = what, None           # el peor de cada uno puede ser otro
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Slot(int)
    def pick(self, row: int) -> None:
        rows = self._listed()
        if 0 <= row < len(rows):
            self._picked = (rows[row].start, rows[row].end)
            self.changed.emit()
            self.figured.emit()

    def _listed(self) -> list[L.Path]:
        if self._found is None:
            return []
        return sorted(self._found.paths, key=(lambda p: p.spare) if self._what == "hold" else (lambda p: -p.need))

    def _path(self) -> L.Path | None:
        rows = self._listed()
        return next((p for p in rows if (p.start, p.end) == self._picked), rows[0] if rows else None)

    def _clock(self) -> tuple:
        """El periodo que se ha escrito, y por qué no vale si no vale."""
        if not self._period:
            return None, ""
        try:
            v = L.number(self._period, "Periodo")
        except AcademicCoreError as exc:
            return None, L.failure(exc)
        return (v, "") if v > 0 else (None, "El periodo tiene que ser mayor que 0.")

    # -- arreglar
    @Slot()
    def repair(self) -> None:
        self.run(self._repaired, L.repair, self._net.copy(), self._skew)
        self.changed.emit()

    def _repaired(self, got: L.Repair) -> None:
        self._example = -1
        self._net = got.net
        self._renew()
        self._fix = got
        self.changed.emit()

    # -- la entrada que no va con el reloj
    @Slot(str, str)
    def sync(self, key: str, text: str) -> None:
        if key in self._sync:
            self._sync[key] = text.strip()
            self._save()
            self.changed.emit()

    @Property("QVariant", notify=changed)
    def meta(self) -> dict:
        fields = [{"id": k, "text": n, "value": self._sync[k]} for k, n, _d in L.SYNC]
        try:
            s = L.synchroniser(self._sync)
        except (AcademicCoreError, ArithmeticError) as exc:
            return {"fields": fields, "rows": [], "now": -1, "said": "", "wrong": L.failure(exc) if isinstance(exc, AcademicCoreError) else "Con esos números no sale un resultado que se pueda escribir."}
        rows = [[str(n), f"{L.say(w * 10**9)} ns", L.long_time(m) if m is not None else "más de 10⁴⁰⁰⁰ años"] for n, w, m in s.rows]
        goal = self._sync["goal"]
        said = f"Con {s.needed} biestables seguidos falla de media menos de una vez cada {goal} años." if s.needed else f"Ni con 5 biestables se llega a {goal} años: baja el reloj o usa biestables que se decidan antes (τ menor)."
        return {"fields": fields, "rows": rows, "now": s.needed - 2 if s.needed else -1, "said": said, "wrong": ""}

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(L.TASKS):
            self._task_kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = L.task(self._task_kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is None:
            return
        self._mine = text
        try:
            self._verdict = L.judge(text, self._task)
        except AcademicCoreError as exc:
            self._verdict = (False, L.failure(exc))
        self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        """El ejercicio, arriba."""
        if self._task is not None:
            self._net, self._unit, self._period, self._skew, self._picked = self._task.net.copy(), "ps", self._task.period, "", None
            self._alike = True
            self._touch()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        n = self._net
        return {"examples": [e[0] for e in L.EXAMPLES], "example": self._example, "regs": n.regs, "logic": n.logic, "outs": n.outs, "inputs": ", ".join(n.inputs()), "alike": self._alike, "raw": self._raw, "text": n.text(), "wrong": self._wrong, "full": len(n.rows) >= L.MAX_PARTS, "unit": self._unit, "units": [u for u, _t in L.UNITS],
                "period": self._period, "periodWrong": self._clock()[1], "skew": self._skew, "gate": self._gate, "sections": [{"id": i, "text": t} for i, t in SECTIONS], "section": self._section, "what": self._what}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s, u = self._found, self._unit
        if s is None:
            return {"ready": False}
        P = self._clock()[0]
        bad = [p for p in s.paths if p.spare < 0]
        late = P is not None and s.period is not None and P < s.period
        facts = []
        if s.period is not None and s.period > 0:
            facts += [{"name": "Periodo mínimo", "value": f"{L.say(s.period)} {u}", "note": f"de {s.paths[0].start} a {s.paths[0].end}"}, {"name": "Frecuencia máxima", "value": L.rate(s.period, u), "note": "" if not bad else "cuando se arregle el hold"}]
        if s.paths:
            worst = min(s.paths, key=lambda p: p.spare)
            facts.append({"name": "Hold", "value": "Se cumple" if not bad else "No se cumple", "note": f"{'sobran' if worst.spare >= 0 else 'faltan'} {L.say(abs(worst.spare))} {u} de {worst.start} a {worst.end}"})
        room = L.tolerated(s, P)
        if room is not None and room >= 0:
            facts.append({"name": "Desfase que aguanta", "value": f"{L.say(room)} {u}", "note": "por el hold" if P is None else "con este periodo"})
        p = self._path()
        hold = self._what == "hold"
        listed = self._listed()
        rows = [[f"{q.start} → {q.end}", " · ".join(q.fast if hold else q.slow) or "directo", L.say(q.spare) if hold else L.say(q.need), *([] if hold or P is None else [L.say(P - q.need)])] for q in listed]
        report = s.report
        steps = L.total(p.hold_terms if hold else p.setup_terms, u) if p else ""
        return {"ready": True, "facts": facts, "rows": rows, "heads": ["Camino", "Pasa por", "Sobra" if hold else "Periodo que pide", *([] if hold or P is None else ["Sobra"])], "row": listed.index(p) if p else -1, "none": not s.paths,
                "steps": steps, "good": p is not None and (p.spare >= 0 if hold else P is None or P >= p.need), "late": f"Con {L.say(P)} {u} no da tiempo: hacen falta {L.say(s.period)} {u}." if late else "",
                "broken": "El dato nuevo llega antes de que el registro suelte el viejo. Cambiar la frecuencia no lo arregla: hay que retrasar los caminos rápidos." if bad else "",
                "fixed": self._fixed(), "blocks": [[b.name, "no está entre registros" if b.margin is None else "nada: es crítico" if b.margin == 0 else f"{L.say(b.margin)} {u}", "—" if b.margin is None else f"{L.say(b.least)} {u}"] for b in s.blocks],
                "ins": [[n, f"{L.say(report.setup_por_entrada[n])} {u}", f"{L.say(report.hold_por_entrada[n])} {u}"] for n in report.setup_por_entrada if n not in L.FIXED], "outs": [[n, f"{L.say(report.tcd_salida[n])} {u}", f"{L.say(report.tpd_salida[n])} {u}"] for n in report.tpd_salida],
                "through": [[f"{a} → {b}", f"{L.say(lo)} {u}", f"{L.say(hi)} {u}"] for (a, b), (lo, hi) in report.combinacional.items() if a not in L.FIXED], "moved": s.moved}

    def _fixed(self) -> str:
        r = self._fix
        if r is None:
            return ""
        what = "; ".join(f"{n}, de {L.say(d)} {self._unit}, entre {a} y {b}" for n, a, b, d in r.added)
        return f"Se ha puesto {what}. " + ("El periodo no sube." if r.after == r.before else f"El periodo pasa de {L.say(r.before)} a {L.say(r.after)} {self._unit}.")

    @Property("QVariant", notify=figured)
    def picture(self) -> dict:
        s, p = self._found, self._path()
        if s is None:
            return {}
        hot = () if p is None else (p.start, *(p.fast if self._what == "hold" else p.slow), p.end)
        try:
            return L.picture(_net_of(s), s.red, hot)
        except (AcademicCoreError, KeyError):
            return {}

    @Property("QVariant", notify=figured)
    def edges(self) -> dict:
        s, p = self._found, self._path()
        return {} if s is None or p is None else L.edges(s, p, self._what, self._clock()[0], self._unit)

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._task_kind, "text": t.text if t else "", "given": L.given(t.net) if t else [], "plot": L.picture(t.net, t.net.network()) if t else {}, "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


def _net_of(s: L.Study) -> L.Net:
    """El circuito que se calculó, aunque ya se esté escribiendo otro."""
    return L._net(s.red)


__all__ = ["LogicTimingBridge"]
