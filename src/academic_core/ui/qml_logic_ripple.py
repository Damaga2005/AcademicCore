# SPDX-License-Identifier: MIT
"""El puente de los contadores de rizado (``ripple``), dentro de «Asíncronos»: pedir uno o escribirlo, verlo con sus retardos y practicar.

Las cuentas son de ``application.logic_ripple``."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_ripple as L
from academic_core.application.logic_drawing import from_text
from academic_core.errors import AcademicCoreError

from .digital_orden import ordenar
from .qml_devices import _Saved

FIELDS = (("delay", "Cada biestable tarda", "ns"), ("rise", "Y al pasar a 1, si es distinto", "ns"), ("clear", "El borrado tarda", "ns"), ("period", "Periodo del reloj", "ns"), ("need", "Tiempo para leerlo", "ns"), ("narrow", "Borrado más corto que admite", "ns"))
_USUAL = {"delay": "10", "clear": "10", "period": "100", "need": "0", "narrow": "", "rise": ""}


class LogicRippleBridge(_Saved):
    changed = Signal()
    figured = Signal()
    said = Signal(str)
    turned = Signal()                                       # aparte: al montar la pantalla, «changed» ya avisa
    KEY = "digital/ripple"

    def __init__(self, nav, place, draw, parent=None) -> None:
        self.place, self.draw = place, draw
        self._on = False
        self._plan: L.Plan | None = L.Plan()
        self._text = L.wire(self._plan)
        self._times = dict(_USUAL)
        self._found: L.Study | None = None
        self._step, self._decode, self._pulses, self._wrong = -1, "", "", ""
        self._kind, self._seed = "", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        super().__init__(nav, parent)

    # -- guardar
    def _load(self, d: dict) -> None:
        plan = L.Plan(int(d["plan"][0]), str(d["plan"][1]), str(d["plan"][2]), bool(d["plan"][3]), int(d["plan"][4])) if d["plan"] else None
        if plan is not None:
            L.wire(plan)
        times = {k: str(d["times"][k]) for k in _USUAL}
        self._plan, self._text, self._times, self._on = plan, str(d["text"]), times, bool(d["on"])

    def _save(self) -> None:
        p = self._plan
        self._keep({"plan": [p.bits, p.flip, p.edge, p.up, p.count] if p else None, "text": self._text, "times": self._times, "on": self._on})

    # -- calcular
    def _job(self) -> tuple:
        args = (self._text, *(self._times[k] for k in ("delay", "clear", "period", "need", "narrow", "rise")))
        return args, L.study, *args

    def _put(self, found: L.Study) -> None:
        self._found = found
        self._step = self._step if self._step < len(found.steps) else -1

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._message, self._found = L.failure(exc), None
            self.changed.emit()
            self.figured.emit()

    def _renew(self) -> None:
        self._wrong = ""
        self._save()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    @Slot(bool)
    def show(self, on: bool) -> None:
        """Contadores de rizado, o circuitos con lazos."""
        if on != self._on:
            self._on = on
            self._save()
            self.turned.emit()

    @Property(bool, notify=turned)
    def on(self) -> bool:
        return self._on

    # -- lo que se pide
    @Slot(str, "QVariant")
    def want(self, key: str, value) -> None:
        old = self._plan or L.Plan()
        try:
            now = {"bits": old.bits, "flip": old.flip, "edge": old.edge, "up": old.up, "count": old.count}
            if key == "count":
                value = 0 if not str(value).strip() else int(L.number(str(value), "Cuántos valores"))
            now[key] = type(now[key])(value)
            if key == "bits" and now["count"] > 1 << max(0, min(now["bits"], L.MAX_FLIPS)):
                now["count"] = 0
            plan = L.Plan(**now)
            text = L.wire(plan)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = L.failure(exc)
            self.changed.emit()
            return
        self._plan, self._text, self._step, self._decode = plan, text, -1, ""
        self._renew()

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._plan, self._text, self._step, self._decode = None, text, -1, ""
            self._renew()

    @Slot(str, str)
    def time(self, key: str, text: str) -> None:
        if key in self._times and text.strip() != self._times[key]:
            self._times[key] = text.strip()
            self._renew()

    @Slot()
    def fromDrawing(self) -> None:  # noqa: N802
        self.run(self.write, L.from_design, self.draw.board.design)
        self.changed.emit()

    @Slot()
    def toDraw(self) -> None:  # noqa: N802
        try:
            design = from_text(self._text)
            ordenar(design)
        except (AcademicCoreError, ValueError) as exc:
            self.said.emit(L.failure(exc))
            return
        self.draw.take(design)
        self.place.go("draw")

    # -- mirar
    @Slot(int)
    def look(self, step: int) -> None:
        self._step = -1 if step == self._step else step
        self.changed.emit()
        self.figured.emit()

    @Slot(str)
    def decode(self, text: str) -> None:
        self._decode = text.strip()
        self.changed.emit()

    @Slot(str)
    def pulses(self, text: str) -> None:
        self._pulses = text.strip()
        self.changed.emit()

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        return L.waves(self._found, self._step) if self._found is not None else {}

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
        self._mine = text
        if self._task is not None:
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
            self._plan, self._text, self._step = None, self._task.circuit, -1
            self._times |= {"delay": self._task.delay, "clear": self._task.delay, "rise": ""}
            self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        p = self._plan
        shown = p or L.Plan(count=0)
        return {"plan": p is not None, "bits": shown.bits, "most": L.MAX_FLIPS, "flips": list(L.FLIPS), "flip": shown.flip if p else "", "edges": [{"id": i, "text": t} for i, t in L.EDGES], "edge": shown.edge if p else "", "up": shown.up, "count": str(shown.count or 1 << shown.bits) if p else "",
                "text": self._text, "fields": [{"id": k, "label": n, "unit": u, "value": self._times[k], "hint": {"narrow": "no se sabe", "rise": "igual"}.get(k, "")} for k, n, u in FIELDS], "wrong": self._wrong or self._message}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        if s is None:
            return {"ready": False}
        size, least = len(s.cycle), s.least
        way = {"up": "hacia arriba", "down": "hacia abajo"}.get(s.way, "en otro orden")
        out = {"ready": True, "facts": [{"name": "Cuenta", "value": f"{size} valores", "note": way if size > 2 else ""}, {"name": "En quedarse quieto", "value": L.say_time(s.settle), "note": "lo que más tarda"},
                                        {"name": "Frecuencia máxima", "value": L.say_rate(least), "note": f"para leer cada cuenta, {L.say_time(least)}"}, {"name": "Reloj", "value": L.say_rate(s.period), "note": "se lee bien" if not s.misread else f"mal en {len(s.misread)} de {size}"}]}
        if s.pulses:
            out["facts"].append({"name": "Borrado más corto", "value": L.say_time(min(w for _n, _k, w in s.pulses)), "note": ""})
        out["broken"] = L.fulfils(self._plan, s) if self._plan is not None else ""
        if s.misread:
            was, right, seen = s.misread[0]
            out["late"] = f"Con este reloj no da tiempo: al pasar de {_short(was)} a {_short(right)}, cuando llega el siguiente flanco se lee {_short(seen)}."
        else:
            out["late"] = "Con este reloj, cada cuenta está quieta antes del siguiente flanco."
        out["slow"] = bool(s.misread)
        out["before"] = f"Antes de entrar en la cuenta pasa por {', '.join(s.before)}." if s.before else ""
        thin = min((w for _n, _k, w in s.pulses), default=None)
        if s.narrow is None or thin is None:
            out["risk"] = "" if thin is None else "El borrado se quita solo: en cuanto cae el primer biestable, deja de pedirse. Pon el ancho mínimo de la hoja de datos para ver si basta."
        elif thin >= s.narrow and not s.maybe:
            out["risk"] = "Todos los borrados duran lo que hace falta."
        elif s.maybe == ("?",) or not s.maybe:
            out["risk"] = "Hay borrados más cortos de lo que admite el biestable: no se puede asegurar qué cuenta."
        else:
            out["risk"] = f"Hay borrados demasiado cortos: puede que alguno no actúe. Después de {_short(s.maybe_from)} puede salir {', '.join(_short(c) for c in s.maybe)}." if s.maybe_from else "Hay borrados demasiado cortos: puede que alguno no actúe."
        out["risky"] = s.narrow is not None and thin is not None and (thin < s.narrow or bool(s.maybe))
        rows = [[_short(x.start), " → ".join(str(L.value(c)) for c, _a, _w in x.via) or "—", _short(x.end), L.say_time(x.settle)] for x in s.steps[:L.MAX_ROWS]]
        out |= {"steps": rows, "more": max(0, size - L.MAX_ROWS), "step": self._step, "splits": [[q, f"÷ {_plain(s.splits[q].periodo)}", rate(s, q), f"{_plain(100 * _dec(s.splits[q].ciclo_trabajo), 4)} %"] if not s.splits[q].constante else [q, "no cambia", "—", "—"] for q in reversed(s.names)]}
        out |= self._decoded(s) | self._counted(s)
        n = 1 << len(s.parts)
        spare = n - len(s.cycle)
        out["lost"] = bool(s.lost)
        out["start"] = "" if not spare else f"Arranca solo: desde cualquiera de los otros {spare} códigos acaba entrando en la cuenta." if not s.lost and spare > 1 else "Arranca solo: desde el código que falta acaba entrando en la cuenta." if not s.lost else f"No arranca solo: si empieza en {', '.join(_short(c) for c in s.lost[:6])}{' u otros ' + str(len(s.lost) - 6) if len(s.lost) > 6 else ''}, nunca entra en la cuenta."
        x = s.steps[self._step] if 0 <= self._step < len(s.steps) else None
        out["near"] = "" if x is None else f"De {_short(x.start)} a {_short(x.end)}" + (f": {', '.join(f'{_short(c)} durante {L.say_time(w)}' for c, _a, w in x.via)}." if x.via else ": directo, sin pasar por ningún otro.")
        return out

    def _counted(self, s: L.Study) -> dict:
        out = {"pulses": self._pulses, "after": "", "pulsesWrong": ""}
        if self._pulses:
            try:
                out["after"] = _short(L.after(s, self._pulses))
            except AcademicCoreError as exc:
                out["pulsesWrong"] = L.failure(exc)
        return out

    def _decoded(self, s: L.Study) -> dict:
        out = {"decode": self._decode, "decodeWrong": "", "glitches": [], "clean": ""}
        if not self._decode:
            return out
        try:
            code = L.aim(s, self._decode)
        except AcademicCoreError as exc:
            return out | {"decodeWrong": L.failure(exc)}
        found = L.glitches(s, code)
        out["glitches"] = [[f"{L.value(g['from'])} → {L.value(g['to'])}", L.say_time(g["at"]), L.say_time(g["width"])] for g in found[:L.MAX_ROWS]]
        out["clean"] = "" if found else f"El {L.value(code)} no aparece nunca de paso: una puerta que lo detecte no da picos."
        return out

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": t.circuit if t else "", "unit": t.unit if t else "", "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "solution": L.solution(t) if t and self._shown else "", "shown": self._shown}


def rate(s: L.Study, q: str) -> str:
    """La frecuencia de una salida con el reloj que hay puesto."""
    return L.say_rate(s.period * _dec(s.splits[q].periodo))


def _short(code: str) -> str:
    return f"{L.value(code)} ({code})"


def _dec(x) -> Decimal:
    x = Fraction(x)
    return Decimal(x.numerator) / Decimal(x.denominator)


def _plain(x, digits: int = 6) -> str:
    return format(Decimal(f"{_dec(x):.{digits}g}").normalize(), "f").replace(".", ",")


__all__ = ["LogicRippleBridge", "rate"]
