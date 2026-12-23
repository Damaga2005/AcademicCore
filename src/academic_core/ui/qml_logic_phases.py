# SPDX-License-Identifier: MIT
"""El puente de «Latches y varios relojes» (``logicphases``), dentro de «Tiempos»: el circuito, quién toma prestado, los caminos y la práctica.

Las cuentas son de ``application.logic_phases``."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_phases as L
from academic_core.errors import AcademicCoreError

from .qml_devices import _Saved

SECTIONS = (("loans", "Quién toma prestado"), ("paths", "Caminos"), ("speed", "Qué acelerar"))
UNITS = ("ps", "ns")
_SIZES = {"clocks": 4, "parts": 4, "logic": 4, "ins": 5, "outs": 6}
_NEW = {"clocks": ("clk", ["1000", "0", "500"]), "parts": ("L", ["", "high", ""]), "logic": ("C", ["", "50", "200"]), "ins": ("E", ["", "up", "50", "100"]), "outs": ("S", ["", "", "up", "0", "100"])}
_CLOCK = {"parts": 3, "ins": 1, "outs": 2}                  # en qué casilla va el reloj
_TURN = {"parts": (2, tuple(k for k, _t in L.KINDS)), "ins": (2, ("up", "down")), "outs": (3, ("up", "down"))}


class LogicPhasesBridge(_Saved):
    changed = Signal()
    figured = Signal()
    turned = Signal()
    KEY = "digital/phases"

    def __init__(self, nav, place, draw, parent=None) -> None:
        self.place, self.draw = place, draw
        self._on, self._raw = False, False
        self._unit, self._period, self._section, self._what = "ps", "", "loans", "setup"
        self._gate = {"period": "10", "gate": "1", "setup": "0,5", "hold": "0,2"}
        self._example, self._net = 0, L.read(L.EXAMPLES[0][1])
        self._found: L.Study | None = None
        self._start, self._trip = "", ()
        self._picked: tuple[str, str] | None = None
        self._wrong = ""
        self._kind, self._seed = "", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        super().__init__(nav, parent)

    # -- guardar
    def _load(self, d: dict) -> None:
        n = d["net"]
        rows = {k: [[str(x) for x in r] for r in n[k]] for k in _SIZES}
        if any(len(r) != size for k, size in _SIZES.items() for r in rows[k]) or d["unit"] not in UNITS or d["section"] not in dict(SECTIONS) or d["what"] not in ("setup", "hold"):
            return
        if any(r[at] not in kinds for k, (at, kinds) in _TURN.items() for r in rows[k]):
            return
        times = {k: [str(x) for x in n["times"].get(k, L.Net().times[k])] for k in L.TIMES}
        own = {str(k): [str(x) for x in v] for k, v in n["own"].items()}
        fam = {r[0]: L.family(r[2]) for r in rows["parts"]}
        if any(len(times[k]) != len(L.TIMES[k]) for k in times) or any(k not in fam or len(v) != len(L.TIMES[fam[k]]) for k, v in own.items()):
            return
        self._net = L.Net(**rows, times=times, own=own, skew=str(n["skew"]))
        self._on, self._unit, self._period, self._section, self._what, self._example = bool(d["on"]), d["unit"], str(d["period"]), d["section"], d["what"], int(d["example"])
        self._gate = {k: str(d["gate"][k]) for k in self._gate}

    def _save(self) -> None:
        n = self._net
        self._keep({"net": {**{k: getattr(n, k) for k in _SIZES}, "times": n.times, "own": n.own, "skew": n.skew}, "on": self._on, "unit": self._unit, "period": self._period, "section": self._section, "what": self._what, "example": self._example, "gate": self._gate})

    # -- calcular
    def _job(self) -> tuple:
        net = self._net.copy()
        return (net.text(), self._period), L.study, net, self._period

    def _put(self, found: L.Study) -> None:
        self._found, self._wrong = found, ""
        have = L.starts(found.red)
        self._start = self._start if self._start in have else have[0]
        self._trip = L.follow(found, self._start)
        if self._picked not in {(p.start, p.end) for p in found.pairs}:
            self._picked = None

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._found, self._wrong, self._message = None, L.failure(exc), ""
            self.changed.emit()
            self.figured.emit()

    def _renew(self) -> None:
        self._save()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    @Slot(bool)
    def show(self, on: bool) -> None:
        """Latches y varios relojes, o un solo reloj."""
        if on != self._on:
            self._on = on
            self._save()
            self.turned.emit()

    @Property(bool, notify=turned)
    def on(self) -> bool:
        return self._on

    # -- el circuito
    def _touch(self) -> None:
        self._example = -1
        self._renew()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._net, self._example, self._unit, self._period, self._picked, self._raw = L.read(L.EXAMPLES[i][1]), i, "ps", "", None, False
            self._renew()

    @Slot(str, int, int, str)
    def cell(self, part: str, row: int, col: int, text: str) -> None:
        rows = getattr(self._net, part) if part in _SIZES else []
        if not 0 <= row < len(rows) or not 0 <= col < _SIZES[part]:
            return
        text = text.strip()
        if col == 0:
            old, n = rows[row][0], self._net
            if not text or len(L.feeds(text)) != 1 or text in n.names or text in n.free():
                self.changed.emit()
                return
            for r in n.fed:
                r[1] = " ".join(text if x == old else x for x in L.feeds(r[1]))
            for k, at in _CLOCK.items() if part == "clocks" else ():
                for r in getattr(n, k):
                    r[at] = text if r[at] == old else r[at]
            if old in n.own:
                n.own[text] = n.own.pop(old)
        rows[row][col] = text
        self._touch()

    @Slot(str, int)
    def turn(self, part: str, row: int) -> None:
        """El siguiente tipo de biestable o de flanco."""
        if part in _TURN and 0 <= row < len(getattr(self._net, part)):
            at, kinds = _TURN[part]
            r = getattr(self._net, part)[row]
            old = r[at]
            r[at] = kinds[(kinds.index(old) + 1) % len(kinds)]
            if part == "parts" and L.family(old) != L.family(r[at]):
                self._net.own.pop(r[0], None)
            self._touch()

    @Slot(str, int, str)
    def common(self, fam: str, col: int, text: str) -> None:
        """Los tiempos de todos los biestables, o de todos los latches."""
        if fam in L.TIMES and 0 <= col < len(L.TIMES[fam]):
            self._net.times[fam][col] = text.strip()
            self._touch()

    @Slot(str)
    def alike(self, name: str) -> None:
        """Quita los tiempos propios de una pieza."""
        if self._net.own.pop(name, None):
            self._touch()

    @Slot(str)
    def more(self, part: str) -> None:
        n = self._net
        if part not in _NEW or len(n.fed) + len(n.ins) >= L.MAX_PARTS:
            return
        letter, blank = _NEW[part]
        have = set(n.names) | set(n.free())
        name = next(x for x in (f"{letter}{k or ''}" for k in range(0 if part == "clocks" else 1, 99)) if x not in have)
        rows = getattr(n, part)
        new = [name, *(rows[-1][1:] if rows else blank)]
        if part in ("parts", "logic", "outs"):
            new[1] = ""
        if part in _CLOCK and not new[_CLOCK[part]]:
            new[_CLOCK[part]] = n.clocks[0][0] if n.clocks else ""
        rows.append(new)
        self._touch()

    @Slot(str, int)
    def less(self, part: str, row: int) -> None:
        rows = getattr(self._net, part) if part in _SIZES else []
        if 0 <= row < len(rows):
            gone = rows.pop(row)[0]
            self._net.own.pop(gone, None)
            for r in self._net.fed:
                r[1] = " ".join(x for x in L.feeds(r[1]) if x != gone)
            self._touch()

    @Slot(bool)
    def asText(self, on: bool) -> None:  # noqa: N802
        self._raw = on
        self.changed.emit()

    @Slot(str)
    def paste(self, text: str) -> None:
        try:
            self._net = L.read(text)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = L.failure(exc)
            self.changed.emit()
            return
        self._touch()

    @Slot(str, str)
    def given(self, key: str, text: str) -> None:
        if key in self._gate:
            self._gate[key] = text
            self._save()
            self.changed.emit()

    @Slot()
    def fromDrawing(self) -> None:  # noqa: N802
        self.run(self._drawn, L.from_design, self.draw.board.design, *self._gate.values())
        self.changed.emit()

    def _drawn(self, net: L.Net) -> None:
        self._net, self._unit, self._period, self._picked = net, "ns", "", None
        self._touch()

    # -- cómo se mira
    @Slot(str)
    def unit(self, unit: str) -> None:
        if unit in UNITS:
            self._unit = unit
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def period(self, text: str) -> None:
        self._period = text.strip()
        self._renew()

    @Slot(str)
    def skew(self, text: str) -> None:
        self._net.skew = text.strip() or "0"
        self._touch()

    @Slot(str)
    def section(self, section: str) -> None:
        if section in dict(SECTIONS):
            self._section = section
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def watch(self, what: str) -> None:
        if what in ("setup", "hold") and what != self._what:
            self._what, self._picked = what, None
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

    @Slot(str)
    def follow(self, name: str) -> None:
        """De dónde sale el dato que se sigue."""
        if self._found is not None and name in L.starts(self._found.red):
            self._start, self._trip = name, L.follow(self._found, name)
            self.changed.emit()
            self.figured.emit()

    def _listed(self) -> list[L.Pair]:
        return sorted(self._found.pairs, key=lambda p: getattr(p, self._what)) if self._found is not None else []

    def _pair(self) -> L.Pair | None:
        rows = self._listed()
        return next((p for p in rows if (p.start, p.end) == self._picked), rows[0] if rows else None)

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
            except AcademicCoreError as exc:
                self._verdict = (False, L.failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        if self._task is not None:
            self._net, self._unit, self._period, self._picked, self._raw = self._task.net.copy(), "ps", self._task.period, None, False
            self._touch()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        n = self._net
        names = dict(L.KINDS)
        arrows = {"up": "↑", "down": "↓"}
        used = {L.family(r[2]) for r in n.parts}
        return {"examples": [e[0] for e in L.EXAMPLES], "example": self._example, "raw": self._raw, "text": n.text(), "wrong": self._wrong, "full": len(n.fed) + len(n.ins) >= L.MAX_PARTS,
                "clocks": n.clocks, "parts": [[r[0], r[1], names[r[2]], r[3]] for r in n.parts], "logic": n.logic, "ins": [[r[0], r[1], arrows[r[2]], *r[3:]] for r in n.ins], "outs": [[*r[:3], arrows[r[3]], *r[4:]] for r in n.outs],
                "times": [{"id": f, "text": t, "heads": [x for _k, x in L.TIMES[f]], "row": n.times[f]} for f, t in (("ff", "Biestables"), ("latch", "Latches"), ("pulse", "Latches de pulso")) if f in used], "own": [{"name": k, "text": f"{k}: " + ", ".join(f"{t} {v}" for (_k, t), v in zip(L.TIMES[L.family(next(r[2] for r in n.parts if r[0] == k))], vals, strict=True))} for k, vals in n.own.items()],
                "free": ", ".join(n.free()), "skew": "" if n.skew == "0" else n.skew, "unit": self._unit, "units": list(UNITS), "period": self._period, "gate": self._gate,
                "sections": [{"id": i, "text": t} for i, t in SECTIONS], "section": self._section, "what": self._what}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s, u = self._found, self._unit
        if s is None:
            return {"ready": False}
        show = L.show
        out = {"ready": True, "good": s.good, "facts": [{"name": "Periodo mínimo", "value": f"{show(s.least)} {u}" if s.least else "no hay" if s.least is None else "el que sea", "note": L.rate(_dec(s.least), u) if s.least else ""}, {"name": "Periodo que se mira", "value": f"{show(s.period)} {u}", "note": L.rate(_dec(s.period), u)}]}
        if s.most is not None:
            out["facts"].append({"name": "Periodo máximo", "value": f"{show(s.most)} {u}", "note": "más lento, tampoco vale"})
        if s.pairs:
            for what, name in (("setup", "Lo más justo de setup"), ("hold", "Lo más justo de hold")):
                p = min(s.pairs, key=lambda p, w=what: getattr(p, w))
                v = getattr(p, what)
                out["facts"].append({"name": name, "value": f"{'faltan' if v < 0 else 'sobran'} {show(abs(v))} {u}", "note": f"{p.start} → {p.end}"})
        bad = [f"{p.start} → {p.end}" for p in s.pairs if p.setup < 0]
        early = [f"{p.start} → {p.end}" for p in s.pairs if p.hold < 0]
        if not s.settles:
            out["said"] = "Hay un lazo de latches que están abiertos a la vez: el dato puede dar la vuelta varias veces antes de que se cierren. Con otro periodo no se arregla; uno tiene que abrirse cuando el otro se cierra." if s.races else "Hay un lazo de latches que tarda más de lo que dura: en cada vuelta el dato llega más tarde, hasta que no llega."
        elif bad or early:
            out["said"] = " ".join(x for x in (f"No llega a tiempo: {', '.join(bad)}." if bad else "", f"Cambia demasiado pronto: {', '.join(early)}. Hace falta más retardo en el camino corto{': cambiar el periodo no lo arregla' if s.least is None else ''}." if early else "") if x)
        else:
            out["said"] = "Con este periodo todos los datos llegan a tiempo y aguantan lo que tienen que aguantar."
        out["loans"] = [[x.name, show(x.opens), show(x.arrives) if x.arrives is not None else "—", show(x.borrowed) if x.borrowed else "nada", show(x.most)] for x in s.loans]
        out["trip"] = [[str(k), x.name, show(x.opens), show(x.arrives), show(x.borrowed) if x.borrowed else "—", f"tarde por {show(x.late)}" if x.late else "llega"] for k, x in enumerate(self._trip, 1)]
        out["starts"], out["start"] = L.starts(s.red), self._start
        last = self._trip[-1] if self._trip else None
        out["end"] = "" if last is None else f"El dato no llega a {last.name}: tendría que estar {show(last.late)} {u} antes." if last.late else f"El dato acaba en {last.name}, a tiempo." if s.red.elementos[last.name].tipo != "latch" else f"Desde {last.name} se repite lo mismo en cada vuelta." if sum(x.name == last.name for x in self._trip) > 1 else f"El dato acaba en {last.name}, a tiempo." if len(self._trip) < 24 else "Se deja de seguir aquí."
        p = self._pair()
        rows = self._listed()
        out["rows"] = [[f"{q.start} → {q.end}", ", ".join(q.slow if self._what == "setup" else q.fast) or "directo", f"{'−' if getattr(q, self._what) < 0 else ''}{show(abs(getattr(q, self._what)))}"] for q in rows]
        out["row"] = rows.index(p) if p is not None else -1
        out["steps"] = L.total(p, self._what, u) if p is not None else ""
        out["fine"] = p is not None and getattr(p, self._what) >= 0
        out["needs"] = f"Entre {p.start} y {p.end} hace falta que la lógica tarde al menos {show(p.needs)} {u}." if p is not None and self._what == "hold" and p.needs else ""
        out["in_time"] = s.in_time
        wins = (p.setups if self._what == "setup" else p.holds) if p is not None else ()
        out["windows"] = [[show(w.launch), show(w.close), show(w.slack)] for w in sorted(wins, key=lambda w: w.launch)] if len(wins) > 1 else []
        out["margins"] = [[n, f"{show(m)} {u}" if m is not None else "no se mide"] for n, m in s.margins]
        out["risky"] = [f"{x.elemento} recibe {', '.join(x.entradas)} sin saber cuándo cambia" + (", y detrás tiene otro biestable: es un sincronizador." if x.sincronizador else ".") for x in s.risky]
        return out

    @Property("QVariant", notify=figured)
    def picture(self) -> dict:
        if self._found is None:
            return {}
        p = self._pair() if self._section == "paths" else None
        return L.drawing(self._found, (p.start, *(p.slow if self._what == "setup" else p.fast), p.end) if p is not None else ())

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        s = self._found
        if s is None:
            return {}
        if self._section == "loans":
            return L.trip_waves(s, self._start, self._trip)
        p = self._pair()
        return L.pair_waves(s, p, self._what) if p is not None and self._section == "paths" else {}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": _given(t.net) if t else [], "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


def _given(net: L.Net) -> list[str]:
    fams = {L.family(r[2]) for r in net.parts}
    out = [f"{dict(ff='Biestables', latch='Latches', pulse='Latches de pulso')[f]}: " + ", ".join(f"{t} {v}" for (_k, t), v in zip(L.TIMES[f], net.times[f], strict=True)) for f in L.TIMES if f in fams]
    return [*out, *(f"{r[1]} → {r[0]} ({r[2]}–{r[3]}) → {', '.join(x[0] for x in net.fed if r[0] in L.feeds(x[1]))}" for r in net.logic)]


def _dec(v) -> Decimal:
    return Decimal(v.numerator) / v.denominator


__all__ = ["LogicPhasesBridge"]
