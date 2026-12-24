# SPDX-License-Identifier: MIT
"""Contadores de rizado: diseñarlos o leer uno escrito, y ver con retardos qué cuentan, por dónde pasan y a qué velocidad pueden ir (UI-11).

La simulación es de ``domain.digital.seq.asincrono`` y ``rizado``. Los tiempos van en nanosegundos."""

from __future__ import annotations

import random
import re
from bisect import bisect_right
from dataclasses import dataclass, field, replace
from decimal import Decimal

from academic_core.application.logic_async import said
from academic_core.application.logic_drawing import to_text
from academic_core.application.logic_netlist import read
from academic_core.application.logic_states import failure
from academic_core.application.logic_timing import number
from academic_core.application.logic_waves import say_rate, say_time
from academic_core.domain.digital.boolean.expr import BoolExpr, Const, Not, Var, and_, evaluate, or_, xor_
from academic_core.domain.digital.seq import asincrono as A
from academic_core.domain.digital.seq import rizado as R
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

MAX_FLIPS, MAX_ROWS, MAX_PATHS = 8, 64, 200
FLIPS, EDGES = ("T", "JK", "D"), (("desc", "De bajada"), ("asc", "De subida"))


# -- el circuito ------------------------------------------------------------------------------
@dataclass(frozen=True)
class Plan:
    """Lo que se pide a un contador: ``count`` es hasta cuánto cuenta (0: todos los códigos)."""

    bits: int = 3
    flip: str = "T"
    edge: str = "desc"
    up: bool = True
    count: int = 0


def wire(plan: Plan) -> str:
    """El circuito, escrito como en el logigrama."""
    n = plan.bits
    if not 1 <= n <= MAX_FLIPS:
        raise ValidationError(f"Entre 1 y {MAX_FLIPS} biestables.")
    if plan.count and not 2 <= plan.count <= 1 << n:
        raise ValidationError(f"Con {n} {'biestable' if n == 1 else 'biestables'} se cuentan entre 2 y {1 << n} valores.")
    d = R.disenar_rizado(n, "asc" if plan.up else "desc", plan.flip, plan.edge, plan.count if plan.count and plan.count != 1 << n else None)
    return written(d.biestables)


def fulfils(plan: Plan, s: Study) -> str:
    """Si no cuenta lo que se pidió, por qué."""
    n, size = plan.bits, plan.count or 1 << plan.bits
    want = {format(k, f"0{n}b") for k in range(size)}
    if set(s.cycle) == want and (s.way == ("up" if plan.up else "down") or size == 2):
        return ""
    return f"Con estos retardos no cuenta los {size} valores: se queda en {len(s.cycle)}. El código que dispara el borrado aparece también de paso, y borra antes de tiempo."


def written(parts) -> str:
    lines = []
    for b in reversed(parts):
        pins = ", ".join(said(b.pines[p]) for p in {"T": "T", "JK": "JK", "D": "D", "SR": "SR"}[b.tipo])
        extra = "".join(f", {w}={said(e)}" for w, e in (("pre", b.pre), ("clr", b.clr)) if e is not None)
        extra += ", ini=1" if b.inicial else ""
        lines.append(f"{b.nombre} = {b.tipo}({pins}, {'↓' if b.flanco == 'desc' else ''}{b.reloj}{extra})")
    return "\n".join(lines)


@dataclass(frozen=True)
class Circuit:
    parts: tuple[A.BiestableA, ...]                         # el de más peso, primero
    clock: str                                              # cómo se llama el reloj de fuera
    called: dict                                            # nombre por dentro → el que se ha escrito


_KINDS = {"DFF": ("D", ("D",)), "TFF": ("T", ("T",)), "JKFF": ("JK", ("J", "K")), "SRFF": ("SR", ("S", "R"))}


def circuit(text: str, delay: Decimal = Decimal(1), clear: Decimal = Decimal(1), rise: Decimal | None = None) -> Circuit:
    """Biestables que se mueven unos a otros: ``Q1 = T(1, ↓Q0, clr=Q2·Q0)``."""
    lost = "Falta el reloj de fuera: el primer biestable va con CLK."
    try:
        net = read(text)
    except ValidationError as exc:
        if "No hay ninguna entrada" in str(exc):
            raise ValidationError(lost) from exc
        raise
    flips = net.flips
    if not flips:
        raise ValidationError("Escribe un biestable por línea, como Q0 = T(1, ↓CLK).")
    if len(flips) > MAX_FLIPS:
        raise ValidationError(f"Aquí caben {MAX_FLIPS} biestables.")
    if any(f.kind == "DLATCH" for f in flips.values()):
        raise ValidationError("Aquí van biestables que cambian con el flanco, no latches.")

    plain = all(re.fullmatch(r"[A-Za-z]_?\d*", n) for n in flips)      # las expresiones del motor solo admiten una letra y un número
    inner = {n: n if plain else f"q{i}" for i, n in enumerate(flips)}

    def expr(e, above: tuple[str, ...] = ()) -> BoolExpr:
        if e.kind == "CONST":
            return Const(int(e.name))
        if e.kind == "VAR":
            if e.name in flips:
                return Var(inner[e.name])
            if e.name in net.made and e.name not in above:
                return expr(net.made[e.name], (*above, e.name))
            raise ValidationError(f"{e.name} viene de fuera. Aquí solo entra el reloj: lo demás tiene que salir de los biestables." if e.name not in net.made else f"{e.name} depende de sí misma sin pasar por un biestable.")
        got = [expr(a, above) for a in e.args]
        if e.kind == "NOT":
            return got[0].arg if isinstance(got[0], Not) else Not(got[0])
        whole = {"AND": and_, "NAND": and_, "OR": or_, "NOR": or_}.get(e.kind, xor_)(*got)
        return Not(whole) if e.kind in ("NAND", "NOR", "XNOR") else whole

    def source(e, above: tuple[str, ...] = ()) -> tuple[str, bool]:
        """De dónde viene un reloj, y si va negado."""
        if e.kind == "NOT":
            name, no = source(e.args[0], above)
            return name, not no
        if e.kind != "VAR":
            raise ValidationError("El reloj de un biestable tiene que ser el de fuera, o la salida de otro: sin puertas en medio.")
        if e.name in net.made and e.name not in flips and e.name not in above:
            return source(net.made[e.name], (*above, e.name))
        return e.name, False

    clocks = {k: source(f.clock) for k, f in flips.items()}
    outside = {n for n, _no in clocks.values() if n not in flips}
    if len(outside) != 1:
        raise ValidationError(lost if not outside else f"Hay {len(outside)} relojes de fuera ({', '.join(sorted(outside))}). Aquí solo entra uno.")
    clock = outside.pop()
    names = list(flips)
    tails = [re.fullmatch(r"([A-Za-z_]+)(\d+)", n) for n in names]
    if all(tails) and len({m.group(1) for m in tails}) == 1:
        names.sort(key=lambda n: -int(re.search(r"\d+", n).group()))
    else:
        names.reverse()                                     # se escriben del de menos peso al de más
    parts = []
    for k in names:
        f, (name, no) = flips[k], clocks[k]
        kind, pins = _KINDS[f.kind]
        edge = f.falling
        if name == clock and no:                            # con el reloj de fuera negado, el otro flanco
            edge, no = not edge, False
        parts.append(A.biestable(inner[k], kind, "CLK" if name == clock else inner[name] + ("'" if no else ""), dict(zip(pins, map(expr, f.data), strict=True)), "desc" if edge else "asc", expr(f.clear) if f.clear else None, expr(f.preset) if f.preset else None, delay, clear, int(f.start), rise))
    if len({b.flanco for b in parts if b.reloj == "CLK"}) > 1:
        raise ValidationError("Los biestables que van con el reloj de fuera tienen que usar todos el mismo flanco.")
    return Circuit(tuple(parts), clock, {v: k for k, v in inner.items()})


def from_design(design) -> str:
    return to_text(design)


# -- estudiarlo -------------------------------------------------------------------------------
@dataclass(frozen=True)
class Step:
    """Una cuenta: del flanco que la provoca a que todo se queda quieto."""

    start: str
    end: str
    via: tuple[tuple[str, Decimal, Decimal], ...]           # código, cuándo aparece y cuánto dura
    settle: Decimal


@dataclass(frozen=True)
class Study:
    parts: tuple[A.BiestableA, ...]
    clock: str
    cycle: tuple[str, ...]
    before: tuple[str, ...]                                 # por donde pasa antes de entrar en el ciclo
    way: str                                                # up, down o ""
    steps: tuple[Step, ...]
    splits: dict                                            # biestable → división de la frecuencia
    settle: Decimal
    pulses: tuple[tuple[str, str, Decimal], ...]            # borrados y puestas a 1: biestable, cuál y cuánto dura el más corto
    period: Decimal
    need: Decimal
    misread: tuple[tuple[str, str, str], ...]               # (de, tendría que ser, se lee) con ese periodo
    narrow: Decimal | None
    maybe: tuple[str, ...]                                  # lo que se puede leer si un borrado corto no llega a actuar
    maybe_from: str
    states: tuple                                           # (instante, código), con ese periodo
    lost: tuple[str, ...]                                   # códigos desde los que no se vuelve a la cuenta

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(b.nombre for b in self.parts)

    @property
    def least(self) -> Decimal:
        return self.settle + self.need

    @property
    def edge(self) -> str:
        return next(b.flanco for b in self.parts if b.reloj == "CLK")


def _edges(edge: str, period: Decimal, n: int) -> list[Decimal]:
    first = period / 2 if edge == "asc" else period
    return [first + period * k for k in range(n)]


def study(text: str, delay: str = "10", clear: str = "10", period: str = "100", need: str = "0", narrow: str = "", rise: str = "") -> Study:
    tpd, tclr, t, extra = number(delay, "Retardo del biestable"), number(clear, "Retardo del borrado"), number(period, "Periodo del reloj"), number(need, "Tiempo para leer")
    up = number(rise, "Retardo al subir") if rise.strip() else None
    if min(tpd, tclr, tpd if up is None else up) <= 0:
        raise ValidationError("Los retardos tienen que ser mayores que 0.")
    if t <= 0 or extra < 0:
        raise ValidationError("El periodo tiene que ser mayor que 0 y el tiempo para leer, 0 o más.")
    width = number(narrow, "Borrado más corto que admite") if narrow.strip() else None
    if width is not None and width <= 0:
        raise ValidationError("El ancho mínimo tiene que ser mayor que 0.")
    c = circuit(text, tpd, tclr, up)
    a = R.analizar_rizado(c.parts)
    n, size = len(c.parts), len(a.ciclo)
    lead = next(i for i, code in enumerate(a.secuencia) if code == a.ciclo[0])
    edge = next(b.flanco for b in c.parts if b.reloj == "CLK")
    calm = 2 * (4 * n + 4) * max(tpd, tclr, up or tpd)                 # con este periodo todo se queda quieto
    turns = lead + size + 1
    slow = A.simular(c.parts, calm, turns)
    at = _edges(edge, calm, turns + 1)
    steps, whole = [], []
    for k in range(turns):
        inside = [(when, code) for when, code in slow.estados if at[k] <= when < at[k + 1]]
        start = _code(slow.estados, at[k])
        marks = [*(when for when, _c in inside), at[k + 1]]
        via = tuple((code, when - at[k], marks[i + 1] - when) for i, (when, code) in enumerate(inside[:-1]))
        s = Step(start, inside[-1][1] if inside else start, via, inside[-1][0] - at[k] if inside else Decimal(0))
        whole.append(s)
    steps = tuple(whole[lead:lead + size])
    settle = max((s.settle for s in whole), default=Decimal(0))
    fast = A.simular(c.parts, t, min(4096, max(turns, 16)))
    when = _edges(edge, t, turns + 1)
    misread = []
    for k in range(lead, lead + size):
        was, right, seen = whole[k].start, whole[k].end, _code(fast.estados, max(when[k], when[k + 1] - extra))
        if seen != right:
            misread.append((was, right, seen))
    maybe, since = _maybe(c.parts, calm, turns, width, slow)
    way = {"asc": "up", "desc": "down"}.get(a.sentido or "", "")
    called = c.called
    named = tuple(replace(b, nombre=called[b.nombre]) for b in c.parts)
    return Study(named, c.clock, a.ciclo, tuple(a.secuencia[:lead]), way, steps, {called[k]: v for k, v in a.divisiones.items()}, settle, tuple((called[n], k, w) for n, k, w in _pulses(c.parts, slow, calm)), t, extra, tuple(misread), width, maybe, since, tuple(fast.estados), _lost(c.parts, calm, a.ciclo))


def _code(states, when: Decimal) -> str:
    """El código que hay justo antes de ese instante."""
    k = bisect_right([t for t, _c in states], when) - 1
    while k > 0 and states[k][0] == when:
        k -= 1
    return states[k][1]


def _pulses(parts, sim, calm: Decimal) -> tuple[tuple[str, str, Decimal], ...]:
    """El más corto de cada borrado o puesta a 1. Los que no se sueltan no son un pulso."""
    names, out = [b.nombre for b in parts], []
    for b in reversed(parts):
        for what, e in (("borrado", b.clr), ("puesta a 1", b.pre)):
            if e is None:
                continue
            since, best = None, None
            for t, code in sim.estados:
                on = evaluate(e, dict(zip(names, map(int, code), strict=True)))
                if on and since is None:
                    since = t
                elif not on and since is not None:
                    best = t - since if best is None else min(best, t - since)
                    since = None
            if best is not None and best < calm / 2:
                out.append((b.nombre, what, best))
    return tuple(out)


def _lost(parts, calm: Decimal, cycle: tuple[str, ...]) -> tuple[str, ...]:
    """Los códigos desde los que, si arranca ahí, nunca entra en la cuenta."""
    after = {}
    for k in range(1 << len(parts)):
        code = format(k, f"0{len(parts)}b")
        try:
            after[code] = A.simular([replace(b, inicial=int(x)) for b, x in zip(parts, code, strict=True)], calm, 1).estados[-1][1]
        except (ValidationError, DomainError):
            after[code] = code                              # borrado y puesta a 1 a la vez: de ahí no se sabe salir
    good = set(cycle)
    while True:
        more = {c for c, n in after.items() if n in good} - good
        if not more:
            return tuple(sorted(set(after) - good))
        good |= more


def after(s: Study, pulses: str) -> str:
    """El código que queda después de esos pulsos, desde el principio."""
    if not pulses.strip().isdigit():
        raise ValidationError("Escribe cuántos pulsos, con un número entero.")
    n, lead = int(pulses), len(s.before)
    return s.before[n] if n < lead else s.cycle[(n - lead) % len(s.cycle)]


def _maybe(parts, calm, turns, width, slow) -> tuple[tuple[str, ...], str]:
    if width is None:
        return (), ""
    try:
        got = A.lecturas_posibles(parts, calm, turns, width, MAX_PATHS)
    except (ValidationError, DomainError):
        return ("?",), ""                                   # demasiadas combinaciones: no se afirma nada
    for k in range(min(len(p) for p in got.caminos)):
        codes = sorted({p[k] for p in got.caminos})
        if len(codes) > 1:
            return tuple(codes), got.caminos[0][k - 1] if k else ""
    return (), ""


def value(code: str) -> int:
    return int(code, 2)


def glitches(s: Study, code: str) -> list[dict]:
    """Cuándo aparece un instante un código que no toca: lo que vería un decodificador puesto detrás."""
    return [{"from": x.start, "to": x.end, "at": at, "width": width} for x in s.steps for c, at, width in x.via if c == code]


def aim(s: Study, text: str) -> str:
    """El código que se decodifica, escrito en decimal o en binario."""
    n, word = len(s.parts), text.strip()
    if re.fullmatch(rf"[01]{{{n}}}", word) and n > 1:
        return word
    if not word.isdigit() or int(word) >= 1 << n:
        raise ValidationError(f"Escribe un número entre 0 y {(1 << n) - 1}, o {n} bits.")
    return format(int(word), f"0{n}b")


# -- cronograma -------------------------------------------------------------------------------
def waves(s: Study, step: int = -1) -> dict:
    """Con el periodo dado, desde el principio; o de cerca, una cuenta."""
    names, period = s.names, s.period
    if 0 <= step < len(s.steps):
        x = s.steps[step]
        last = max(x.settle, max(max(b.tpd, b.tpd_sube or b.tpd) for b in s.parts))
        start, end = -last / 4, last * Decimal("1.35")
        track = [(start, x.start), *((at, c) for c, at, _w in x.via), *([(x.settle, x.end)] if x.settle or x.start != x.end else [])]
        up = s.edge == "asc"
        clock = [[float(start), 0.0, "0" if up else "1"], [0.0, float(end), "1" if up else "0"]]
        lines = [0.0, float(x.settle)]
    else:
        turns = min(16, len(s.before) + len(s.cycle) + 1)
        start, end = Decimal(0), (turns + Decimal("0.5")) * period
        track = [x for x in s.states if x[0] < end]
        clock = [[float(max(start, period * (k - 1) / 2)), float(period * k / 2), str((k + 1) % 2)] for k in range(1, 2 * turns + 2)]
        lines = [float(t) for t in _edges(s.edge, period, turns) if t < end]
    ends = [*(t for t, _c in track[1:]), end]

    def runs(values) -> list[list]:
        out: list[list] = []
        for (t, _c), e, v in zip(track, ends, values, strict=True):
            if out and out[-1][2] == v:
                out[-1][1] = float(e)
            else:
                out.append([float(t), float(e), v])
        return out

    rows = [{"name": s.clock, "tone": "dim", "bus": False, "runs": clock}]
    rows += [{"name": q, "tone": "output", "bus": False, "runs": runs([c[i] for _t, c in track])} for i, q in reversed(list(enumerate(names)))]
    rows.append({"name": "Cuenta", "tone": "input", "bus": True, "runs": runs([str(value(c)) for _t, c in track])})
    span = float(end - start)
    ticks = [[float(start) + span * k / 5, say_time(Decimal(f"{float(start) + span * k / 5:.3g}"))] for k in range(1, 5)] if step < 0 else [[t, say_time(Decimal(str(t)))] for t in dict.fromkeys([0.0, *(float(at) for _c, at, _w in s.steps[step].via), float(s.steps[step].settle)])]
    return {"rows": rows, "start": float(start), "end": float(end), "step": span / 40, "total": span, "lines": lines, "ticks": ticks, "marks": []}


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("way", "¿Sube o baja?"), ("path", "Por dónde pasa"), ("speed", "Hasta qué frecuencia"), ("clear", "Hasta cuánto cuenta"), ("split", "Frecuencia de una salida"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    circuit: str
    answer: str
    unit: str = ""
    traps: tuple[tuple[str, str], ...] = field(default=())   # respuesta equivocada y por qué
    delay: str = "10"


def _traps(right: str, *found: tuple[str, str]) -> tuple[tuple[str, str], ...]:
    """Las respuestas equivocadas que se reconocen: distintas de la buena y entre sí."""
    out: list[tuple[str, str]] = []
    for value, why in found:
        near = [number(v, "") for v in (right, *(v for v, _w in out))]
        if all(abs(number(value, "") - x) > abs(x) / 50 for x in near):
            out.append((value, why))
    return tuple(out)


def _plain(v: Decimal) -> str:
    return format(Decimal(f"{v:.4g}").normalize(), "f").replace(".", ",")


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"ripple-{kind}-{seed}")
    flip, edge, n = r.choice(FLIPS), r.choice(("asc", "desc")), r.randint(3, 4)
    if kind == "way":
        source = r.choice(("Q", "Q'"))
        text = written(R.contador_rizado(n, flip, edge, source))
        up = study(text).way == "up"
        why = f"Con flanco de {'bajada' if edge == 'desc' else 'subida'} y el reloj en {source}, cada biestable cambia cuando el anterior pasa de {'1 a 0' if (edge == 'desc') == (source == 'Q') else '0 a 1'}: eso es {'llevarse una, al sumar' if up else 'pedir una, al restar'}."
        return Task(kind, "¿Cuenta hacia arriba o hacia abajo? Escribe «arriba» o «abajo».", text, "arriba" if up else "abajo", "", (("abajo" if up else "arriba", why),))
    if kind == "path":
        up = r.random() < 0.6
        text = wire(Plan(n, flip, edge, up))
        s = study(text)
        x = r.choice([x for x in s.steps if len(x.via) > 0])
        q = "".join(reversed([f"Q{i}" for i in range(n)]))
        wrong = " ".join(reversed([c for c, _a, _w in x.via]))
        traps = ((x.end, "Ese es el código en que se queda. Los de paso son los que aparecen antes, mientras el cambio va de un biestable al siguiente."),) + (((wrong, "Son esos, pero en otro orden: cambia primero Q0, que es el que mueve el reloj."),) if wrong != " ".join(c for c, _a, _w in x.via) else ())
        return Task(kind, f"Todos los biestables tardan lo mismo. Al contar de {x.start} a {x.end} ({' '.join(re.findall('Q.', q))}), ¿por qué códigos pasa un instante? En orden.", text, " ".join(c for c, _a, _w in x.via), "", traps)
    if kind == "speed":
        n, delay, need = r.randint(3, 8), r.randint(4, 30), r.choice((0, 5, 10, 20))
        text = wire(Plan(n, flip, edge))
        s = study(text, str(delay), str(delay), "1000", str(need))
        top = Decimal(1000) / s.least
        traps = [(Decimal(1000) / (delay + need), f"Eso valdría si todos cambiaran a la vez. Aquí el último espera a los otros {n - 1}."), (Decimal(1000) / (s.least + need) if need else Decimal(0), "El tiempo para leer se suma una vez."), (Decimal(1000) / s.settle if need else Decimal(0), f"Falta dejar {need} ns para leer la cuenta.")]
        return Task(kind, f"Contador de rizado de {n} bits. Cada biestable tarda {delay} ns" + (f" y, ya quieto, hacen falta {need} ns para leerlo" if need else "") + ". ¿Cuál es la frecuencia máxima del reloj, en MHz?", text, _plain(top), "MHz", _traps(_plain(top), *((_plain(v), w) for v, w in traps if v)), str(delay))
    if kind == "clear":
        n = r.randint(3, 5)
        count = r.randint(3, (1 << n) - 1)
        text = wire(Plan(n, flip, edge, True, count))
        size = len(study(text).cycle)
        return Task(kind, "¿Cuántos valores distintos cuenta, sin contar los que solo aparecen un instante?", text, str(size), "", _traps(str(size), (str(size + 1), f"El {size} aparece, pero solo un instante: en cuanto sale, se borra."), (str(1 << n), "El borrado lo corta antes."), (str(size - 1), "El 0 también cuenta.")))
    n = r.randint(3, 6)
    count = r.choice((0, 0, r.randint((1 << n - 1) + 1, (1 << n) - 1)))
    text = wire(Plan(n, flip, edge, True, count))
    s = study(text)
    base = r.choice((1, 2, 4, 8, 12, 16, 48, 96)) * (count or 1 << n)
    k = n - 1 if count else r.randrange(n)
    f = Decimal(base) / s.splits[f"Q{k}"].periodo
    traps = ((_plain(Decimal(base) / (1 << k)), "Q0 ya divide entre 2: Qk divide entre 2 elevado a k + 1."), (_plain(Decimal(base) / (1 << k + 1)), "El contador no llega al final: se borra antes, y toda la cuenta se repite antes."))
    return Task(kind, f"El reloj va a {base} kHz. ¿A qué frecuencia va Q{k}, en kHz?", text, _plain(f), "kHz", _traps(_plain(f), *traps))


def judge(text: str, t: Task) -> tuple[bool, str]:
    words = text.replace("→", " ").lower().split() if t.kind in ("way", "path") else [text.strip()]
    if t.kind == "path":
        words = text.replace("→", " ").replace(",", " ").split()
    if not words or not words[0]:
        raise ValidationError("Escribe tu respuesta.")
    if t.kind == "way":
        if words[0] not in ("arriba", "abajo"):
            raise ValidationError("Escribe «arriba» o «abajo».")
        return (True, "Correcto. " + t.traps[0][1]) if words[0] == t.answer else (False, t.traps[0][1])
    if t.kind == "path":
        n = len(t.answer.split()[0])
        bad = next((w for w in words if not re.fullmatch(rf"[01]{{{n}}}", w)), None)
        if bad:
            raise ValidationError(f"«{bad}» no es un código de {n} bits.")
        mine = " ".join(words)
        if mine == t.answer:
            return True, "Correcto."
        want = t.answer.split()
        return False, next((w for v, w in t.traps if v == mine), "") or (f"Hasta ahí va bien, pero sigue: pasa por {len(want)} códigos." if want[:len(words)] == words else f"El primero que falla es el {next((i for i, (x, y) in enumerate(zip(words, want), 1) if x != y), len(want) + 1)}.º. Cambia un biestable cada vez, empezando por Q0.")
    mine, right = number(text, "Tu respuesta"), number(t.answer, "Solución")
    if abs(mine - right) <= abs(right) / 100:
        return True, "Correcto."
    return False, next((w for v, w in t.traps if abs(mine - number(v, "")) <= abs(number(v, "")) / 100), "No es esa.")


def solution(t: Task) -> str:
    return " → ".join(t.answer.split()) if t.kind == "path" else f"{t.answer} {t.unit}".strip()


__all__ = ["EDGES", "FLIPS", "MAX_FLIPS", "MAX_ROWS", "TASKS", "Plan", "Study", "Task", "after", "aim", "circuit", "failure", "from_design", "fulfils", "glitches", "judge", "say_rate", "say_time", "solution", "study", "task", "value", "waves", "wire", "written"]
