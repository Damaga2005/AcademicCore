# SPDX-License-Identifier: MIT
"""Tiempos de un circuito síncrono de un reloj: periodo mínimo, setup, hold, desfase y sincronizadores (UI-11).

Los números son de ``domain.digital.seq.temporizacion`` y ``seq.metaestabilidad``. Aquí se escribe el circuito, se busca por qué
piezas pasa cada camino, se prueban arreglos (llamando al motor con cada uno) y se prepara lo que se dibuja."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from academic_core.application.digital_seq import red_de_texto, red_sta_de_esquema
from academic_core.application.logic_states import failure
from academic_core.domain.digital.seq import metaestabilidad as M
from academic_core.domain.digital.seq import temporizacion as T
from academic_core.errors import AcademicCoreError, ValidationError

MAX_PARTS = 40
FIXED = ("0", "1", "VDD", "GND")                            # de una constante no sale ningún cambio
UNITS = (("ps", "ps"), ("ns", "ns"))
REG = ("tcd", "tpd", "ts", "th", "reloj")
_SAID = {"tcd": "t_cq mínimo", "tpd": "t_cq máximo", "ts": "setup", "th": "hold", "reloj": "desfase"}
_NAME = re.compile(r"[^\s,;=>#:]+")
_YEAR = Decimal(365 * 24 * 3600)


def say(v) -> str:
    text = f"{Decimal(v):.6g}"
    text = format(Decimal(text).normalize() if Decimal(text) else Decimal(0), "f")
    return text.replace(".", ",").replace("-", "−")


def number(text: str, what: str) -> Decimal:
    try:
        v = Decimal(str(text).strip().replace(",", ".").replace("−", "-"))
    except InvalidOperation:
        v = None
    if v is None or not v.is_finite():
        raise ValidationError(f"{what}: «{text}» no es un número." if str(text).strip() else f"{what}: falta el número.")
    return v


# -- el circuito que se escribe ---------------------------------------------------------------
@dataclass
class Net:
    regs: list[list[str]] = field(default_factory=list)     # nombre, de dónde le llega, tcd, tpd, ts, th, desfase
    logic: list[list[str]] = field(default_factory=list)    # nombre, de dónde le llega, tcd, tpd
    outs: list[list[str]] = field(default_factory=list)     # nombre, de dónde sale

    def copy(self) -> Net:
        return Net(*([list(r) for r in rows] for rows in (self.regs, self.logic, self.outs)))

    @property
    def rows(self) -> list[list[str]]:
        return [*self.regs, *self.logic, *self.outs]

    def inputs(self) -> list[str]:
        """Lo que alimenta algo y no es una pieza."""
        have = {r[0] for r in self.rows}
        return list(dict.fromkeys(x for r in self.rows for x in feeds(r[1]) if x not in have))

    def text(self) -> str:
        lines = [f"entradas: {' '.join(self.inputs())}", f"salidas: {' '.join(r[0] for r in self.outs)}"]
        lines += [f"reg {r[0]} " + " ".join(f"{k}={v.replace(',', '.')}" for k, v in zip(REG, r[2:], strict=True) if k != "reloj" or v not in ("", "0")) for r in self.regs]
        lines += [f"comb {r[0]} tcd={r[2].replace(',', '.')} tpd={r[3].replace(',', '.')}" for r in self.logic]
        return "\n".join([*lines, *(f"{x} -> {r[0]}" for r in self.rows for x in feeds(r[1]))])

    def network(self) -> T.Red:
        if not self.regs:
            raise ValidationError("Añade un registro: los tiempos se miden de registro a registro.")
        if len(self.rows) > MAX_PARTS:
            raise ValidationError(f"Aquí caben {MAX_PARTS} piezas.")
        names = [r[0] for r in self.rows]
        for n in names:
            if names.count(n) > 1:
                raise ValidationError(f"Hay dos piezas que se llaman {n}.")
        for r in self.rows:
            if not feeds(r[1]):
                raise ValidationError(f"Falta de dónde le llega la señal a {r[0]}.")
        ends = {r[0] for r in self.outs}
        for r in self.rows:
            for x in feeds(r[1]):
                if x in ends:
                    raise ValidationError(f"{x} es una salida: no puede alimentar a {r[0]}.")
        parts = []
        for r in self.regs:
            v = {k: number(x or ("0" if k == "reloj" else ""), f"{r[0]}, {_SAID[k]}") for k, x in zip(REG, r[2:], strict=True)}
            _range(r[0], v["tcd"], v["tpd"], v["ts"])
            parts.append(T.registro(r[0], v["tcd"], v["tpd"], v["ts"], v["th"], v["reloj"]))
        for r in self.logic:
            lo, hi = number(r[2], f"{r[0]}, retardo mínimo"), number(r[3], f"{r[0]}, retardo máximo")
            _range(r[0], lo, hi)
            parts.append(T.combinacional(r[0], lo, hi))
        return T.crear_red(parts, self.inputs(), [r[0] for r in self.outs], [(x, r[0]) for r in self.rows for x in feeds(r[1])])


def feeds(text: str) -> list[str]:
    return list(dict.fromkeys(text.replace(",", " ").split()))


def _range(name: str, lo: Decimal, hi: Decimal, *more: Decimal) -> None:
    if min(lo, hi, *more) < 0:
        raise ValidationError(f"{name}: los retardos y el setup no pueden ser negativos.")
    if lo > hi:
        raise ValidationError(f"{name}: el retardo mínimo es mayor que el máximo.")


def read(text: str) -> Net:
    return _net(red_de_texto(text))


def _net(red: T.Red) -> Net:
    net = Net()
    for n, c in red.componentes.items():
        if c.tipo == "reg":
            net.regs.append([n, " ".join(red.preds[n]), *(_plain(x) for x in (c.tcd, c.tpd, c.ts, c.th, c.reloj))])
        else:
            net.logic.append([n, " ".join(red.preds[n]), _plain(c.tcd), _plain(c.tpd)])
    net.outs = [[n, " ".join(red.preds[n])] for n in red.salidas]
    return net


def _plain(v) -> str:
    return format(Decimal(v).normalize() if v else Decimal(0), "f").replace(".", ",")


def from_design(design, gate: str = "1", setup: str = "0.5", hold: str = "0.2") -> Net:
    """El logigrama con los retardos de sus puertas; las que no tienen el suyo, ``gate``."""
    red = red_sta_de_esquema(design, "1000", *(str(number(x, w)) for x, w in ((setup, "Setup"), (hold, "Hold"))), retardo=str(number(gate, "Retardo de puerta")))
    flips = [e for e in red.elementos.values() if e.tipo != "comb"]
    if any(e.tipo != "ff" for e in flips):
        raise ValidationError("El logigrama tiene latches. Aquí solo entran biestables que cambian con el flanco.")
    if len({(e.reloj, e.modo) for e in flips}) > 1:
        raise ValidationError("Los biestables del logigrama no van todos con el mismo flanco del mismo reloj.")
    els, wires = design.datos_planos()
    origin = design.plano().origen
    clean = {origin.get(k, k): "_".join(_NAME.findall(origin.get(k, k))) or "P" for k in els}
    clean |= {origin.get(k, k): e["type"][-1] for k, e in els.items() if e["type"] in ("CONST0", "CONST1")}
    net = Net()
    for n, e in red.elementos.items():
        start = " ".join(dict.fromkeys(clean[p] for p in red.preds[n]))
        row = [clean[n], start, *(_plain(Decimal(x.numerator) / x.denominator) for x in (e.tcd, e.tpd))]
        if e.tipo == "comb":
            net.logic.append(row)
        else:
            net.regs.append([*row, *(_plain(Decimal(x.numerator) / x.denominator) for x in (e.ts, e.th)), "0"])
    for s, d, _p in wires:
        if els[d]["type"] == "OUTPUT":
            net.outs.append([clean[origin.get(d, d)], clean[origin.get(s, s)]])
    return net


# -- estudiarlo -------------------------------------------------------------------------------
Term = tuple[str, Decimal]


@dataclass(frozen=True)
class Path:
    """De un registro a otro: el camino más lento manda en el setup y el más rápido en el hold."""

    start: str
    end: str
    slow: tuple[str, ...]
    fast: tuple[str, ...]
    need: Decimal                                           # periodo que pide
    spare: Decimal                                          # holgura de hold
    setup_terms: tuple[Term, ...]
    hold_terms: tuple[Term, ...]                            # suman la holgura


@dataclass(frozen=True)
class Block:
    name: str
    margin: Decimal | None                                  # cuánto puede tardar de más sin subir el periodo
    least: Decimal | None                                   # el periodo si no tardara nada


@dataclass(frozen=True)
class Study:
    red: T.Red
    skew: Decimal
    period: Decimal | None                                  # el mínimo, por el setup
    paths: tuple[Path, ...]
    blocks: tuple[Block, ...]
    report: T.Informe
    moved: bool                                             # algún registro tiene su propio desfase


def trail(red: T.Red, start: str, end: str, slow: bool) -> tuple[str, ...]:
    """Las piezas del camino más lento (o más rápido) de ``start`` a ``end``, sin contar los extremos."""
    memo: dict[str, tuple[Decimal, tuple[str, ...]] | None] = {}
    pick = max if slow else min

    def reach(node: str):
        if node not in memo:
            memo[node] = came(node)
            if memo[node] is not None:
                c = red.componentes[node]
                memo[node] = (memo[node][0] + (c.tpd if slow else c.tcd), (*memo[node][1], node))
        return memo[node]

    def came(node: str):
        found = []
        for p in red.preds[node]:
            if p == start:
                found.append((Decimal(0), ()))
            elif p in red.componentes and red.componentes[p].tipo == "comb" and (r := reach(p)) is not None:
                found.append(r)
        return pick(found, key=lambda x: x[0]) if found else None

    return (came(end) or (0, ()))[1]


def _limits(red: T.Red, skew: Decimal):
    """Lo que pide cada pareja y lo que le sobra de hold, según el motor."""
    moved = any(c.reloj for c in red.componentes.values() if c.tipo == "reg")
    if moved and skew:
        raise ValidationError("Pon el desfase en cada registro o uno para todos, pero no los dos a la vez.")
    rep = T.analizar(red)
    hold = rep.hold if moved else T.con_desfase(red, skew).hold
    period = max((r.valor for r in rep.setup), default=None) if moved else T.con_desfase(red, skew).periodo_minimo
    need = {(r.origen, r.destino): r.valor + (0 if moved or r.origen == r.destino else skew) for r in rep.setup}
    return rep, moved, period, need, {(r.origen, r.destino): r.valor for r in hold}


def study(net: Net, skew: str = "0") -> Study:
    k = number(skew or "0", "Desfase")
    if k < 0:
        raise ValidationError("El desfase entre registros no puede ser negativo.")
    red = net.network()
    rep, moved, period, need, spare = _limits(red, k)
    paths = []
    for (a, b), want in need.items():
        x, y = red.componentes[a], red.componentes[b]
        slow, fast = trail(red, a, b, True), trail(red, a, b, False)
        late = k if a != b else Decimal(0)
        extra = [(f"desfase de {a}", x.reloj), (f"desfase de {b}", -y.reloj)] if a != b else []
        st = [(f"t_cq de {a}", x.tpd), *((c, red.componentes[c].tpd) for c in slow), (f"setup de {b}", y.ts), *extra, ("desfase", late)]
        ht = [(f"t_cq de {a}", x.tcd), *((c, red.componentes[c].tcd) for c in fast), (f"hold de {b}", -y.th), *extra, ("desfase", -late)]
        paths.append(Path(a, b, slow, fast, want, spare[(a, b)], *(tuple(t for t in terms if t[1] or not t[0].startswith("desfase")) for terms in (st, ht))))
    paths.sort(key=lambda p: (-p.need, p.spare))
    return Study(red, k, period, tuple(paths), _blocks(red, k, period), rep, moved)


def tolerated(s: Study, period: Decimal | None = None) -> Decimal | None:
    """El desfase entre dos registros cualesquiera que aguanta, sin contar el que se haya puesto."""
    return None if s.moved else T.desfase_tolerable(s.red, period).tolerable


def _with(red: T.Red, name: str, tcd, tpd) -> T.Red:
    return T.Red({**red.componentes, name: T.combinacional(name, tcd, tpd)}, red.entradas, red.salidas, red.preds, red.orden)


def _blocks(red: T.Red, skew: Decimal, period: Decimal | None) -> tuple[Block, ...]:
    if period is None:
        return ()
    big = 1 + 2 * abs(period) + sum((c.tpd + abs(c.reloj) for c in red.componentes.values()), Decimal(0))
    out = []
    for n, c in red.componentes.items():
        if c.tipo == "comb":
            much = _limits(_with(red, n, c.tcd, c.tpd + big), skew)[2]
            out.append(Block(n, period - (much - big), _limits(_with(red, n, 0, 0), skew)[2]) if much > period else Block(n, None, None))
    return tuple(sorted(out, key=lambda b: (b.margin is None, b.margin or 0)))


def total(terms: tuple[Term, ...], unit: str) -> str:
    """«50 (t_cq de R1) + 40 (C) + 60 (setup de R2) = 150 ps»."""
    text = "".join(f"{(' − ' if v < 0 else ' + ') if i else '−' if v < 0 else ''}{say(abs(v))} ({n})" for i, (n, v) in enumerate(terms))
    return f"{text} = {say(sum(v for _n, v in terms))} {unit}"


def rate(period: Decimal, unit: str) -> str:
    """La frecuencia de un periodo en ``unit``."""
    hertz = Decimal(10 ** (12 if unit == "ps" else 9)) / period
    scale, name = next((s, n) for s, n in ((10**9, "GHz"), (10**6, "MHz"), (1000, "kHz"), (0, "Hz")) if hertz >= s)
    return f"{say(hertz / (scale or 1))} {name}"


# -- arreglar el hold -------------------------------------------------------------------------
@dataclass(frozen=True)
class Repair:
    net: Net
    added: tuple[tuple[str, str, str, Decimal], ...]        # nombre, de, a, retardo
    before: Decimal
    after: Decimal


def repair(net: Net, skew: str = "0") -> Repair:
    """Retardos en los caminos que incumplen el hold. Cada uno, en la conexión de ese camino donde menos sube el periodo."""
    k = number(skew or "0", "Desfase")
    before = _limits(net.network(), k)[2]
    net, added = net.copy(), []
    for _ in range(200):
        red = net.network()
        spare = _limits(red, k)[4]
        (a, b), worst = min(spare.items(), key=lambda x: x[1], default=((None, None), Decimal(0)))
        if worst >= 0:
            return Repair(net, tuple(added), before, _limits(red, k)[2])
        if len(net.rows) >= MAX_PARTS:
            break
        chain = [a, *trail(red, a, b, False), b]
        have = {r[0] for r in net.rows} | set(net.inputs())
        name = next(f"B{i}" for i in range(1, 999) if f"B{i}" not in have)
        tries = []
        for x, y in zip(chain, chain[1:], strict=False):
            new = net.copy()
            row = next(r for r in new.rows if r[0] == y)
            row[1] = " ".join(name if f == x else f for f in feeds(row[1]))
            new.logic.append([name, x, _plain(-worst), _plain(-worst)])
            tries.append((_limits(new.network(), k)[2], len(tries), new, (name, x, y, -worst)))
        _p, _i, net, one = min(tries, key=lambda t: t[:2])
        added.append(one)
    raise ValidationError("Hacen falta demasiados retardos para arreglar el hold. Reduce antes el desfase.")


# -- lo que se dibuja -------------------------------------------------------------------------
def picture(net: Net, red: T.Red, hot: tuple[str, ...] = ()) -> dict:
    """El circuito desplegado: a la izquierda lo que lanza, a la derecha lo que captura. ``hot``: el camino que se resalta."""
    depth: dict[str, int] = {}
    for n in red.orden:
        depth[n] = 1 + max((depth.get(p, 0) for p in red.preds[n]), default=0)
    last = 1 + max(depth.values(), default=0)
    regs = {r[0] for r in net.regs}
    used = {p for ps in red.preds.values() for p in ps}
    nodes = {}

    def add(key, name, kind, col, sub=""):
        nodes[key] = {"id": key, "name": name, "kind": kind, "col": col, "sub": sub}

    for n in net.inputs():
        add(f"<{n}", n, "in", 0)
    for r in net.regs:
        c = red.componentes[r[0]]
        if r[0] in used:
            add(f"<{r[0]}", r[0], "reg", 0, f"{say(c.tcd)}–{say(c.tpd)}")
        add(f">{r[0]}", r[0], "reg", last, f"s {say(c.ts)} · h {say(c.th)}")
    for n in red.orden:
        c = red.componentes[n]
        add(n, n, "comb", depth[n], f"{say(c.tcd)}–{say(c.tpd)}" if c.tcd != c.tpd else say(c.tpd))
    for r in net.outs:
        add(f">{r[0]}", r[0], "out", last)
    key = lambda x, end: x if x in depth else (">" if end else "<") + x  # noqa: E731
    glow = set(zip([key(x, False) for x in hot[:-1]], [key(x, True) for x in hot[1:]], strict=True)) if len(hot) > 1 else set()
    links, extra = [], 0
    for d, ps in red.preds.items():
        for p in ps:
            a, b = key(p, False), key(d, True)
            way = [a]
            for col in range(nodes[a]["col"] + 1, nodes[b]["col"]):       # por donde pasa sin tocar las piezas
                extra += 1
                add(f"·{extra}", "", "", col)
                way.append(f"·{extra}")
            links.append({"way": [*way, b], "hot": (a, b) in glow})
    cols: list[list[str]] = [[k for k, n in nodes.items() if n["col"] == c] for c in range(last + 1)]
    near: dict[str, list[str]] = {k: [] for k in nodes}
    for link in links:
        for a, b in zip(link["way"], link["way"][1:], strict=False):
            near[a].append(b)
            near[b].append(a)
    spot = {k: (i + 0.5) / len(c) for c in cols for i, k in enumerate(c)}
    for sweep in range(8):                                  # cada una, a la altura de sus vecinas
        for c in cols if sweep % 2 == 0 else cols[::-1]:
            side = -1 if sweep % 2 == 0 else 1
            mean = {k: sum(v) / len(v) if (v := [spot[m] for m in near[k] if nodes[m]["col"] == nodes[k]["col"] + side]) else spot[k] for k in c}
            c.sort(key=mean.get)
            spot |= {k: (i + 0.5) / len(c) for i, k in enumerate(c)}
    for k, n in nodes.items():
        n |= {"x": n["col"] / last, "y": spot[k]}
    ends = {key(hot[0], False), key(hot[-1], True), *hot[1:-1]} if hot else set()
    return {"nodes": [{**n, "hot": n["id"] in ends} for n in nodes.values() if n["kind"]], "links": [{"points": [[nodes[k]["x"], nodes[k]["y"]] for k in link["way"]], "hot": link["hot"]} for link in links],
            "columns": last + 1, "most": max(map(len, cols)), "regs": sorted(regs)}


def edges(s: Study, p: Path, what: str, period: Decimal | None, unit: str) -> dict:
    """El cronograma de un camino: cuándo cambia el dato y cuándo tiene que estar quieto."""
    a, b = s.red.componentes[p.start], s.red.componentes[p.end]
    P = period or s.period or p.need
    k = s.skew if p.start != p.end else Decimal(0)
    f = float
    q = [a.reloj + a.tcd, a.reloj + a.tpd]
    lo = q[0] + sum((s.red.componentes[c].tcd for c in p.fast), Decimal(0))
    hi = q[1] + sum((s.red.componentes[c].tpd for c in p.slow), Decimal(0))
    setup = what == "setup"
    at = P + b.reloj - k if setup else b.reloj + k
    window = [at - b.ts, at] if setup else [at, at + b.th]
    dims: list[list[dict]] = []

    def chain(start: Decimal, terms) -> Decimal:
        row = []
        for name, v in terms:
            if v:
                row.append({"a": f(start), "b": f(start + v), "text": f"{name} {say(v)}", "tone": "ink"})
            start += v
        dims.append(row)
        return start

    if setup:
        end = chain(a.reloj, [(n, v) for n, v in p.setup_terms if not n.startswith("desfase")])
        slack = at - end
        dims.append([{"a": f(min(end, at)), "b": f(max(end, at)), "text": f"{'faltan' if slack < 0 else 'sobran'} {say(abs(slack))}", "tone": "bad" if slack < 0 else "good"}])
        ends = [Decimal(0), a.reloj, b.reloj, P + b.reloj + k, P + a.reloj, end, hi]
    else:
        end = chain(a.reloj, [(n, v) for n, v in p.hold_terms if not n.startswith(("desfase", "hold"))])
        chain(b.reloj, [("desfase", k), (f"hold de {p.end}", b.th)])
        slack = end - (at + b.th)
        dims.append([{"a": f(min(end, at + b.th)), "b": f(max(end, at + b.th)), "text": f"{'faltan' if slack < 0 else 'sobran'} {say(abs(slack))}", "tone": "bad" if slack < 0 else "good"}])
        ends = [Decimal(0), a.reloj, b.reloj, at, at + b.th, min(hi, max(3 * lo, 3 * (at + b.th)))]
    span = max(ends) - min(ends) or Decimal(1)
    names = [f"Reloj de {p.start}", f"Q de {p.start}", f"D de {p.end}", f"Reloj de {p.end}"]
    return {"from": f(min(ends) - span * Decimal("0.06")), "to": f(max(ends) + span * Decimal("0.06")), "unit": unit,
            "rows": [{"name": names[0], "clock": [f(a.reloj), f(P)]}, {"name": names[1], "change": [f(x) for x in q]}, {"name": names[2], "change": [f(lo), f(hi)], "window": [f(x) for x in window], "bad": slack < 0, "ask": "setup" if setup else "hold"},
                     {"name": names[3], "clock": [f(b.reloj), f(P)], "blur": f(k)}], "mark": f(at), "dims": [d for d in dims if d],
            "text": f"El dato llega a {p.end} como tarde en {say(hi)} {unit} y tiene que estar quieto desde {say(window[0])} {unit}." if setup else f"El dato viejo aguanta en {p.end} hasta {say(lo)} {unit} y hace falta hasta {say(window[1])} {unit}."}


# -- una entrada que no va con el reloj -------------------------------------------------------
def long_time(s: Decimal) -> str:
    """Un tiempo de cualquier tamaño, en la unidad que se lee mejor."""
    if s >= _YEAR:
        y = s / _YEAR
        if y < 10_000:
            n = say(Decimal(f"{y:.3g}"))
            return f"{n} {'año' if n == '1' else 'años'}"
        m, e = f"{y:.1e}".lower().split("e")
        return f"{m.replace('.', ',')}·10{str(int(e)).translate(str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹'))} años"
    for size, name in ((86400, "días"), (3600, "h"), (60, "min"), (1, "s"), (Decimal("1e-3"), "ms"), (Decimal("1e-6"), "µs"), (Decimal("1e-9"), "ns")):
        if s >= size:
            return f"{say(Decimal(f'{s / size:.3g}'))} {name}"
    return "menos de 1 ns"


SYNC = (("clock", "Reloj, MHz", "200"), ("data", "Cambios de la entrada por segundo", "10000"), ("tpd", "t_cq máximo, ns", "0,5"), ("ts", "Setup, ns", "0,3"), ("tau", "τ, ns", "0,2"), ("window", "Ventana T₀, ns", "0,1"), ("goal", "Quiero al menos, años", "1000"))


@dataclass(frozen=True)
class Sync:
    rows: tuple[tuple[int, Decimal, Decimal | None], ...]   # etapas, espera en s, tiempo medio entre fallos en s
    needed: int | None
    waiting: Decimal


def synchroniser(given: dict[str, str]) -> Sync:
    v = {k: number(given[k], name.split(",")[0]) for k, name, _d in SYNC}
    for k, name, _d in SYNC:
        if v[k] < 0 or v[k] == 0 and k not in ("tpd", "ts"):
            raise ValidationError(f"{name.split(',')[0]}: tiene que ser mayor que 0.")
    nano = Decimal("1e-9")
    args = (v["clock"] * 10**6, v["data"], v["tpd"] * nano, v["ts"] * nano)
    if 1 / args[0] <= args[2] + args[3]:
        raise ValidationError("Con ese reloj no queda tiempo entre las dos etapas: el periodo tiene que ser mayor que t_cq más el setup.")
    rows = []
    for n in range(2, 6):
        wait = M.resolucion_sincronizador(n, *(args[i] for i in (0, 2, 3)))
        try:
            rows.append((n, wait, M.mtbf(wait, v["tau"] * nano, v["window"] * nano, args[0], args[1]).mtbf_s))
        except AcademicCoreError:
            rows.append((n, wait, None))                    # tan grande que el motor no lo escribe
    goal = v["goal"] * _YEAR
    needed = next((n for n, _w, m in rows if m is None or m >= goal), None)
    return Sync(tuple(rows), needed, rows[0][1])


# -- ejemplos ---------------------------------------------------------------------------------
EXAMPLES = (
    ("Dos registros y lógica", "ps", "", "", "entradas: E\nsalidas: S\nreg R1 tcd=30 tpd=50 ts=40 th=20\nreg R2 tcd=30 tpd=50 ts=40 th=20\ncomb C1 tcd=25 tpd=60\ncomb C2 tcd=30 tpd=90\nE -> R1\nR1 -> C1\nC1 -> C2\nC2 -> R2\nR2 -> S"),
    ("Contador de 3 bits", "ns", "", "", "entradas:\nsalidas: Q2\nreg R0 tcd=0.4 tpd=0.9 ts=0.5 th=0.2\nreg R1 tcd=0.4 tpd=0.9 ts=0.5 th=0.2\nreg R2 tcd=0.4 tpd=0.9 ts=0.5 th=0.2\ncomb INV tcd=0.1 tpd=0.3\ncomb XOR1 tcd=0.3 tpd=0.8\ncomb Y tcd=0.2 tpd=0.5\ncomb XOR2 tcd=0.3 tpd=0.8\nR0 -> INV, XOR1, Y\nINV -> R0\nR1 -> XOR1, Y\nXOR1 -> R1\nY -> XOR2\nR2 -> XOR2, Q2\nXOR2 -> R2"),
    ("Registro de desplazamiento con desfase", "ns", "3", "0,4", "entradas: D\nsalidas: Q\nreg R1 tcd=0.3 tpd=0.7 ts=0.4 th=0.2\nreg R2 tcd=0.3 tpd=0.7 ts=0.4 th=0.2\nreg R3 tcd=0.3 tpd=0.7 ts=0.4 th=0.2\nD -> R1\nR1 -> R2\nR2 -> R3\nR3 -> Q"),
    ("Acumulador", "ns", "5", "", "entradas: A CARGA\nsalidas: S\nreg ENT tcd=0.2 tpd=0.5 ts=0.3 th=0.1\nreg ACU tcd=0.2 tpd=0.5 ts=0.3 th=0.1\ncomb SUMA tcd=0.6 tpd=2.8\ncomb MUX tcd=0.2 tpd=0.4\nA -> ENT\nENT -> SUMA, MUX\nACU -> SUMA, S\nSUMA -> MUX\nCARGA -> MUX\nMUX -> ACU"),
    ("Un camino demasiado rápido", "ps", "400", "", "entradas: X\nsalidas: Y\nreg R1 tcd=20 tpd=60 ts=50 th=70\nreg R2 tcd=20 tpd=60 ts=50 th=70\ncomb LARGA tcd=80 tpd=210\ncomb OR tcd=15 tpd=40\nX -> R1\nR1 -> LARGA, OR\nLARGA -> OR\nOR -> R2\nR2 -> Y"),
)


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("period", "Periodo mínimo"), ("hold", "¿Se cumple el hold?"), ("skew", "Desfase que aguanta"), ("input", "Setup de una entrada"), ("least", "Retardo mínimo de un bloque"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    net: Net
    answer: Decimal
    steps: tuple[str, ...]
    traps: tuple[tuple[Decimal, str], ...]
    period: str = ""


_SHAPES = ("E -> R1\nR1 -> C1\nC1 -> C2\nR1 -> C2\nC2 -> R2\nR2 -> S", "E -> C1\nR2 -> C1\nC1 -> R1\nR1 -> C2\nC2 -> R2\nR2 -> S", "E -> R1\nR1 -> C1\nC1 -> R2\nR2 -> C2\nR1 -> C2\nC2 -> R3\nR3 -> S")


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"{kind}-{seed}")
    for _ in range(500):
        found = _deal(kind, r)
        if found is not None:
            return found
    raise ValidationError("No ha salido ningún ejercicio. Prueba con otro.")


def _deal(kind: str, r: random.Random) -> Task | None:
    shape = _SHAPES[1] if kind == "input" else r.choice(_SHAPES)
    five = lambda a, b: 5 * r.randint(a // 5, b // 5)  # noqa: E731
    lo, ts, th = five(15, 40), five(20, 60), five(10, 60 if kind in ("hold", "least") else 25)
    regs = [f"reg R{i} tcd={lo} tpd={lo + five(10, 40)} ts={ts} th={th}" for i in range(1, 4 if "R3" in shape else 3)]
    logic = []
    for i in (1, 2):
        c = five(5, 40)
        logic.append(f"comb C{i} tcd={c} tpd={c + five(20, 120)}")
    net = read("\n".join(["entradas: E", "salidas: S", *regs, *logic, shape]))
    s = study(net)
    slow, quick = s.paths[0], min(s.paths, key=lambda p: p.spare)
    parts = s.red.componentes
    if kind == "period":
        if len({p.need for p in s.paths}) < len(s.paths):
            return None
        short = slow.need - parts[slow.end].ts
        steps = [f"De {p.start} a {p.end}: {total(p.setup_terms, 'ps')}" for p in s.paths]
        return Task(kind, "¿Cuál es el periodo mínimo del reloj, en ps?", net, s.period, (*steps, f"Manda el mayor: {say(s.period)} ps, que son {rate(s.period, 'ps')}."),
                    ((short, "Falta sumar el setup del registro que captura."), (slow.need - parts[slow.start].tpd, "Falta sumar lo que tarda en salir el dato del primer registro (t_cq)."), *((p.need, f"Ese es el camino de {p.start} a {p.end}. Hay otro más lento.") for p in s.paths[1:]), (slow.need + parts[slow.end].th, "El hold no entra en el periodo.")))
    if kind == "hold":
        th_ = parts[quick.end].th
        steps = [f"De {p.start} a {p.end}: {total(p.hold_terms, 'ps')}" for p in s.paths]
        return Task(kind, "¿Cuánto sobra de hold en el peor camino, en ps? Si falta, ponlo en negativo.", net, quick.spare, (*steps, f"El peor es {say(quick.spare)} ps: {'se cumple' if quick.spare >= 0 else 'no se cumple, y bajar la frecuencia no lo arregla'}."),
                    ((quick.spare + th_, "Falta restar el hold."), (-quick.spare, "El valor es ese, pero con el otro signo."), *((p.spare, f"Ese es el camino de {p.start} a {p.end}. Hay otro más rápido.") for p in s.paths), (s.period, "Eso es el periodo mínimo. El hold se mira con los retardos mínimos.")))
    if kind == "skew":
        P = s.period + five(10, 80)
        got = T.desfase_tolerable(s.red, P)
        cross = [p for p in s.paths if p.start != p.end]
        if got.tolerable <= 0 or got.setup == got.hold or slow.start == slow.end or quick.start == quick.end or not cross:
            return None
        return Task(kind, f"Con un reloj de {P} ps, ¿qué desfase aguanta como mucho entre dos registros cualesquiera, en ps?", net, got.tolerable,
                    (f"Por el setup: {P} − {say(s.period)} = {say(got.setup)} ps.", f"Por el hold: {total(quick.hold_terms, 'ps')}", f"Vale el menor: {say(got.tolerable)} ps."),
                    ((max(got.setup, got.hold), "Hay que cumplir las dos cosas: vale el menor."), (got.setup + got.hold, "No se suman: vale el menor de los dos.")), _plain(P))
    if kind == "input":
        v = s.report.setup_por_entrada["E"]
        c = parts["C1"]
        return Task(kind, "¿Cuánto antes del flanco tiene que estar quieta la entrada E, en ps?", net, v, (f"E llega a R1 por C1: {total((('C1', c.tpd), ('setup de R1', parts['R1'].ts)), 'ps')}",),
                    ((parts["R1"].ts, "E no llega directa a R1: pasa antes por C1."), (c.tpd, "Falta sumar el setup de R1."), (v + parts["R2"].tpd, "E no sale de ningún registro: no hay t_cq."), (c.tcd + parts["R1"].ts, "Para el setup se usa el retardo máximo.")))
    name = r.choice(("C1", "C2"))
    v = T.tcd_minimo(s.red, name)
    if not v or v >= parts[name].tpd:
        return None
    blank = net.copy()
    next(x for x in blank.logic if x[0] == name)[2] = "0"
    p = min(study(blank).paths, key=lambda x: x.spare)
    if name not in p.fast:
        return None
    return Task(kind, f"No hagas caso del retardo mínimo de {name}. ¿Cuál es el menor que puede tener para que se cumpla el hold en todo el circuito, en ps?", net, v,
                (f"Con {name} a 0, de {p.start} a {p.end}: {total(p.hold_terms, 'ps')}", f"Falta eso, y lo tiene que poner {name}: {say(v)} ps."), ((parts[p.end].th, "Una parte ya la pone el t_cq del registro que lanza."), (v + parts[p.start].tcd, "Una parte ya la pone el t_cq del registro que lanza.")))


def judge(text: str, t: Task) -> tuple[bool, str]:
    said = number(re.sub(r"\s*ps\s*$", "", text.strip()), "Tu respuesta")
    if said == t.answer:
        return True, "Correcto."
    return False, next((hint for v, hint in t.traps if v == said and v != t.answer), "No es eso. Suma pieza a pieza todos los caminos entre registros.")


def given(net: Net) -> list[str]:
    """Los datos de un ejercicio, una línea por pieza."""
    return [*(f"{r[0]}: t_cq {r[2]}–{r[3]}, setup {r[4]}, hold {r[5]}" for r in net.regs), *(f"{r[0]}: {r[2]}–{r[3]}" for r in net.logic)]


__all__ = ["EXAMPLES", "MAX_PARTS", "SYNC", "TASKS", "UNITS", "Net", "Study", "edges", "failure", "from_design", "given", "judge", "long_time", "number", "picture", "rate", "read", "repair", "say", "study", "synchroniser", "task", "tolerated", "total", "trail"]
