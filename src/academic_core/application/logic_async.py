# SPDX-License-Identifier: MIT
"""Circuitos asíncronos en modo fundamental: analizar uno (estables, carreras, oscilaciones) o diseñarlo desde su tabla de flujo (UI-11).

Las cuentas son de ``domain.digital.seq.fundamental``. Aquí se leen los datos, se ordena el diseño paso a paso, se recorre el circuito
cambio a cambio y se corrigen los ejercicios."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from itertools import combinations, product
from math import perm

from academic_core.application.logic_drawing import to_text
from academic_core.application.logic_netlist import read as net_of
from academic_core.application.logic_states import failure
from academic_core.domain.digital.boolean.expr import VAR_RE, And, BoolExpr, Const, Not, Or, Var, and_, evaluate, or_, variables, xor_
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import fundamental as F
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

MAX_INPUTS, MAX_VARS, MAX_STATES = 3, 4, F.MAX_ESTADOS
ALL, SOME = 40_000, 8_000                                   # repartos de códigos: si caben, todos; si no, los primeros. Son unos segundos


def gray(n: int) -> list[int]:
    return [k ^ (k >> 1) for k in range(1 << n)]


def bits(v: int, n: int) -> str:
    return format(v, f"0{n}b") if n else ""


def said(e: BoolExpr, tight: bool = False) -> str:
    """La expresión con sus puntos: «D·y1» y no «Dy1», que en el logigrama sería otro nombre."""
    if isinstance(e, Var):
        return e.name
    if isinstance(e, Const):
        return str(e.value)
    if isinstance(e, Not):
        inner = said(e.arg)
        return f"{inner}'" if isinstance(e.arg, (Var, Const)) or inner.endswith("'") and isinstance(e.arg, Not) else f"({inner})'"
    if isinstance(e, And):
        return "·".join(said(x, True) for x in e.args)
    text = (" + " if isinstance(e, Or) else " ⊕ ").join(said(x, not isinstance(e, Or)) for x in e.args)
    return f"({text})" if tight else text


def together(names) -> str:
    """«AB» si son letras sueltas; «x1 x2» si llevan cifras."""
    return ("" if all(len(x) == 1 for x in names) else " ").join(names)


# -- un circuito ------------------------------------------------------------------------------
@dataclass(frozen=True)
class Circuit:
    ex: F.Excitacion
    forbidden: tuple[F.Prohibida, ...]                      # S y R a la vez
    latches: str = ""                                       # NOR o NAND, si se dio con latches
    made: tuple[tuple[str, BoolExpr], ...] = ()             # lo que se escribió


def circuit(text: str, states: tuple[str, ...] = ()) -> Circuit:
    """``y1 = x·y1 + …``; o latches, ``S1 = …`` y ``R1 = …`` (el estado se llama y1). «latch: NAND» si se activan con 0.

    Es variable de estado la que se realimenta; las demás, salidas. «entradas: S, R» cambia el orden de las columnas. ``states`` lo son
    aunque no se realimenten."""
    made: dict[str, object] = {}
    kind, order = "NOR", []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.lower().startswith("entradas:"):
            order = line.split(":", 1)[1].replace(",", " ").split()
            continue
        if line.lower().startswith("latch:"):
            kind = line.split(":", 1)[1].strip().upper()
            if kind not in ("NOR", "NAND"):
                raise ValidationError(f"Línea {n}: los latches son NOR o NAND.")
            continue
        name, eq, right = (x.strip() for x in line.partition("="))
        if not eq or not right:
            raise ValidationError(f"Línea {n}: escribe una ecuación, como y1 = x + y1.")
        if not VAR_RE.fullmatch(name):
            raise ValidationError(f"Línea {n}: «{name}» no vale como nombre. Usa una letra y, si acaso, cifras: y1, Q, Z2.")
        if name in made:
            raise ValidationError(f"Línea {n}: {name} ya tiene su ecuación.")
        try:
            made[name] = parse_expr(right)
        except ValidationError as exc:
            raise ValidationError(f"Línea {n}: {failure(exc)}") from None
    pairs = [k[1:] for k in made if k[0] == "S" and k[1:].isdigit() and f"R{k[1:]}" in made]
    used = {x for e in made.values() for x in variables(e)}
    if pairs:
        names = [f"y{k}" for k in pairs]
        lone = [x for x in used if re.fullmatch(r"y\d+", x) and x not in names and x not in made]
        if lone:
            raise ValidationError(f"Se usa {sorted(lone)[0]} y falta su latch: S{sorted(lone)[0][1:]} y R{sorted(lone)[0][1:]}.")
        outs = {k: e for k, e in made.items() if k[1:] not in pairs or k[0] not in "SR"}
    else:
        names = [k for k in made if k in used or k in states]
        outs = {k: e for k, e in made.items() if k not in names}
        if not names:
            raise ValidationError("Ninguna señal se realimenta: no hay nada que recordar. Usa a la derecha alguna de las que calculas." if made else "Escribe las ecuaciones del circuito, una por línea.")
    names.sort(key=lambda x: (x[0], int(x[1:] or 0)))
    if len(names) > MAX_VARS:
        raise ValidationError(f"Aquí caben {MAX_VARS} variables que se realimentan.")
    inner = [x for x in outs if x in used]
    if inner:
        raise ValidationError(f"{inner[0]} es una salida: no puede ir a la derecha de otra ecuación.")
    ins = sorted(used - set(names), key=lambda x: (order.index(x) if x in order else len(order), x[0], int(x[1:] or 0)))
    if len(ins) > MAX_INPUTS:
        raise ValidationError(f"Aquí caben {MAX_INPUTS} entradas.")
    if not ins:
        raise ValidationError("Falta alguna entrada: sin ella no hay nada que cambiar.")
    if pairs:
        ex, bad = F.desde_latches(ins, {f"y{k}": (made[f"S{k}"], made[f"R{k}"]) for k in sorted(pairs, key=int)}, kind, outs)
        return Circuit(ex, bad, kind, tuple(made.items()))
    return Circuit(F.excitacion(ins, names, {y: made[y] for y in names}, outs), (), "", tuple(made.items()))


KINDS = {"directa": "Cambia una variable y se queda.", "ciclo": "Pasa por estados de paso, de uno en uno.", "no_critica": "Carrera sin peligro: cambian varias a la vez y siempre acaba igual.", "critica": "Carrera crítica: según cuál llegue antes, acaba en un sitio o en otro.", "oscila": "No se queda en ningún estado: oscila."}


def ends(d: F.Destinos, k: int) -> list[str]:
    """Dónde puede acabar, escrito."""
    return [*(bits(e, k) for e in d.estables), *("oscila: " + " → ".join(bits(v, k) for v in c) for c in d.ciclos)]


def trail(d: F.Destinos, end: int) -> tuple[int, ...]:
    """Un camino hasta ese estado estable."""
    return next((p for p in d.caminos if p[-1] == end), (d.origen, end))


def grid(ex: F.Excitacion, a: F.Analisis) -> dict:
    """La tabla de transición, con filas y columnas en orden de Gray."""
    k, n = len(ex.variables), len(ex.entradas)
    away = {(t.codigo, t.nueva): t.destinos.tipo for t in a.transiciones}
    cols = gray(n)
    rows = []
    for y in gray(k):
        cells = []
        for c in cols:
            to = a.tabla[(y, c)]
            tone = {"critica": "bad", "oscila": "bad", "no_critica": "race"}.get(away.get((y, c), ""), "")
            cells.append({"text": bits(to, k), "stable": to == y, "tone": tone, "at": [y, c]})
        rows.append({"name": bits(y, k), "cells": cells, "note": ex.salida(y, 0) if ex.salidas and all(set(variables(e)) <= set(ex.variables) for _n, e in ex.salidas) else ""})
    return {"corner": f"{together(ex.variables)} \\ {together(ex.entradas)}", "heads": [bits(c, n) for c in cols], "rows": rows, "last": " ".join(z for z, _e in ex.salidas) if rows[0]["note"] else ""}


def text_of(ex: F.Excitacion) -> str:
    return "\n".join([*(f"{y} = {said(e)}" for y, e in zip(ex.variables, ex.ecuaciones, strict=True)), *(f"{z} = {said(e)}" for z, e in ex.salidas)])


def first(a: F.Analisis) -> tuple[int, int] | None:
    """Por dónde se empieza: el primer estado estable con las entradas a 0, o el primero que haya."""
    return min(a.estables, key=lambda s: (s[1], s[0]), default=None)


def waves(ex: F.Excitacion, path: list[tuple[int, int]]) -> dict:
    """Un tramo por cada estado por el que pasa; las entradas cambian solo cuando está quieto."""
    k, n = len(ex.variables), len(ex.entradas)

    def runs(values: list[str]) -> list[list]:
        out: list[list] = []
        for i, v in enumerate(values):
            if out and out[-1][2] == v:
                out[-1][1] = i + 1
            else:
                out.append([i, i + 1, v])
        return out

    rows = [{"name": x, "tone": "input", "bus": False, "runs": runs([bits(c, n)[i] for _y, c in path])} for i, x in enumerate(ex.entradas)]
    rows += [{"name": v, "tone": "output", "bus": False, "runs": runs([bits(y, k)[i] for y, _c in path])} for i, v in enumerate(ex.variables)]
    rows += [{"name": z, "tone": "output", "bus": False, "runs": runs([ex.salida(y, c)[i] for y, c in path])} for i, (z, _e) in enumerate(ex.salidas) if z not in ex.variables]
    m = len(path)
    calm = [i for i, (y, c) in enumerate(path) if ex.siguiente(y, c) == y]
    return {"rows": rows, "start": 0, "end": m, "step": 1, "total": m, "lines": sorted({0, m, *(i + 1 for i in calm)}), "ticks": [], "marks": []}


# -- recorrerlo -------------------------------------------------------------------------------
@dataclass
class Walk:
    """El circuito, cambio a cambio: una entrada cada vez y solo cuando está quieto. Si hay carrera crítica, se elige quién gana."""

    ex: F.Excitacion
    names: dict[int, str] = field(default_factory=dict)     # código → estado de la tabla
    path: list[tuple[int, int]] = field(default_factory=list)
    calm: list[int] = field(default_factory=list)           # dónde acaba cada cambio en ``path``
    fork: F.Destinos | None = None
    spin: bool = False
    text: str = ""

    def begin(self, at: tuple[int, int] | None) -> Walk:
        self.path, self.calm, self.fork, self.spin = ([at], [1], None, False) if at else ([], [], None, False)
        self.text = f"Quieto en {self._name(at[0])} con {self._ins(at[1])}." if at else "Con ninguna entrada se queda quieto en ningún estado."
        return self

    def _name(self, y: int) -> str:
        code = bits(y, len(self.ex.variables))
        return f"{self.names[y]} ({code})" if y in self.names else f"{together(self.ex.variables)} = {code}"

    def _ins(self, c: int) -> str:
        return f"{together(self.ex.entradas)} = {bits(c, len(self.ex.entradas))}"

    @property
    def here(self) -> tuple[int, int] | None:
        return self.path[-1] if self.path else None

    @property
    def free(self) -> bool:
        """Se puede cambiar una entrada."""
        return bool(self.path) and self.fork is None and not self.spin

    def flip(self, i: int) -> None:
        if not self.free or not 0 <= i < len(self.ex.entradas):
            return
        y, c = self.path[-1]
        n = len(self.ex.entradas)
        new = c ^ 1 << n - 1 - i
        d = F.destinos(self.ex.siguiente, y, new)
        self.text = f"{self.ex.entradas[i]} pasa a {new >> n - 1 - i & 1}. "
        if d.critica:
            self.fork = d
            self.text += f"Carrera crítica desde {self._name(y)}: elige quién llega antes."
        else:
            self._follow(d, d.estables[0] if d.estables else None)

    def choices(self) -> list[str]:
        return ends(self.fork, len(self.ex.variables)) if self.fork else []

    def choose(self, i: int) -> None:
        d = self.fork
        if d is None or not 0 <= i < len(self.choices()):
            return
        self.fork, self.text = None, ""
        self._follow(d, d.estables[i] if i < len(d.estables) else None, i - len(d.estables))

    def _follow(self, d: F.Destinos, end: int | None, loop: int = 0) -> None:
        k = len(self.ex.variables)
        if end is None:
            ring = d.ciclos[loop]
            first = next((p for p in d.caminos if p[-1] in ring), (d.origen,))
            turn = ring.index(first[-1]) if first[-1] in ring else 0
            steps = [*first, *(ring[(turn + 1 + i) % len(ring)] for i in range(2 * len(ring)))]
            self.spin = True
            self.text += "Oscila sin parar: " + " → ".join(bits(v, k) for v in ring) + " → …"
        else:
            steps = list(trail(d, end))
            still = "No cambia nada: sigue en " if len(steps) == 1 else "Acaba en "
            by = f", pasando por {', '.join(bits(v, k) for v in steps[1:-1])}" if len(steps) > 2 else ""
            self.text += f"{still}{self._name(end)}{by}." + (" " + KINDS["no_critica"] if d.tipo == "no_critica" else "")
        self.path += [(v, d.comb) for v in steps]
        self.calm.append(len(self.path))

    def back(self) -> None:
        if self.fork is not None:
            self.fork = None
        elif len(self.calm) > 1:
            self.calm.pop()
            self.path, self.spin = self.path[:self.calm[-1]], False
        else:
            return
        y, c = self.path[-1]
        self.text = f"Quieto en {self._name(y)} con {self._ins(c)}."


def troubles(ex: F.Excitacion, a: F.Analisis) -> list[dict]:
    """Los cambios de entrada que no van directos, los peores primero."""
    k, n = len(ex.variables), len(ex.entradas)
    order = {"critica": 0, "oscila": 1, "no_critica": 2, "ciclo": 3}
    return [{"from": bits(t.codigo, k), "ins": f"{bits(t.comb, n)} → {bits(t.nueva, n)}", "to": " o ".join(ends(t.destinos, k)), "kind": t.destinos.tipo, "at": (t.codigo, t.comb), "input": ex.entradas.index(t.entrada)}
            for t in sorted((t for t in a.transiciones if t.destinos.tipo in order), key=lambda t: (order[t.destinos.tipo], t.codigo, t.comb))]


# -- desde el logigrama -----------------------------------------------------------------------
def from_design(design) -> str:
    """Las ecuaciones de un logigrama con lazos: se corta por las menos señales posibles, y esas son las variables de estado."""
    net = net_of(to_text(design))
    if net.flips:
        raise ValidationError("El logigrama tiene biestables o latches enteros. Aquí van circuitos de puertas que se realimentan; para los demás, «Estados».")
    made = net.made
    uses = {k: set(e.names()) & set(made) for k, e in made.items()}
    loops = [k for k in made if _reaches(uses, k, k)]
    if not loops:
        raise ValidationError("El logigrama no tiene ningún lazo: no recuerda nada.")
    shown = {e for e, x in design.elements.items() if x["type"] == "OUTPUT"}
    loops.sort(key=lambda k: k not in shown)                # mejor las que se ven fuera
    cut = next((c for size in range(1, MAX_VARS + 1) for c in combinations(loops, size) if not any(_reaches({k: v - set(c) for k, v in uses.items()}, k, k) for k in loops)), None)
    if cut is None:
        raise ValidationError(f"Tiene más de {MAX_VARS} lazos independientes: aquí no cabe.")
    names: dict[str, str] = {}
    for k in dict.fromkeys([*net.inputs, *cut, *made]):
        good = VAR_RE.fullmatch(k) and k not in names.values()
        letter = "x" if k in net.inputs else "y" if k in cut else "z"
        names[k] = k if good else next(x for i in range(1, 99) if (x := f"{letter}{i}") not in names.values() and x not in net.inputs and x not in made)

    def expr(e) -> BoolExpr:
        if e.kind == "CONST":
            return Const(int(e.name))
        if e.kind == "VAR":
            return expr(made[e.name]) if e.name in made and e.name not in cut else Var(names[e.name])
        got = [expr(a) for a in e.args]
        if e.kind == "NOT":
            return Not(got[0])
        whole = {"AND": and_, "NAND": and_, "OR": or_, "NOR": or_}.get(e.kind, xor_)(*got)
        return Not(whole) if e.kind in ("NAND", "NOR", "XNOR") else whole

    lines = [f"entradas: {', '.join(names[k] for k in net.inputs)}"]
    lines += [f"{names[k]} = {said(expr(made[k]))}" for k in cut]
    lines += [f"{names[k]} = {said(expr(made[k]))}" for k in made if k in shown and k not in cut]
    renamed = [f"{k} es {v}" for k, v in names.items() if k != v and (k in net.inputs or k in cut or k in shown)]
    return "\n".join([*lines, *(["# " + "; ".join(renamed)] if renamed else [])])


def _reaches(uses: dict[str, set[str]], start: str, end: str) -> bool:
    seen, todo = set(), [start]
    while todo:
        for x in uses[todo.pop()]:
            if x == end:
                return True
            if x not in seen:
                seen.add(x)
                todo.append(x)
    return False


# -- la tabla de flujo que se escribe ---------------------------------------------------------
@dataclass
class Sheet:
    """Puede tener huecos. Las casillas van en orden de Gray: «b», «b,0» o «-»."""

    inputs: list[str] = field(default_factory=lambda: ["x"])
    outputs: list[str] = field(default_factory=lambda: ["z"])
    moore: bool = True
    rows: list[list] = field(default_factory=list)          # [estado, [casillas], salida]

    def heads(self) -> list[str]:
        return [bits(c, len(self.inputs)) for c in gray(len(self.inputs))]

    def fit(self) -> None:
        n = 1 << len(self.inputs)
        for r in self.rows:
            r[1] = [*r[1], *["-"] * n][:n]
            r[2] = (r[2] + "0" * len(self.outputs))[:len(self.outputs)] if self.moore else ""

    def text(self) -> str:
        lines = [f"entradas: {' '.join(self.inputs)}", f"salidas: {' '.join(self.outputs) or '-'}"]
        return "\n".join([*lines, *(f"{e} | {' '.join(c.replace(' ', '') or '-' for c in cells)}" + (f" | {z}" if self.moore and self.outputs else "") for e, cells, z in self.rows)])

    def table(self) -> F.TablaFlujo:
        if not self.rows:
            raise ValidationError("Añade un estado para empezar.")
        for what, names in (("entrada", self.inputs), ("salida", self.outputs)):
            for x in names:
                if not VAR_RE.fullmatch(x):
                    raise ValidationError(f"«{x}» no vale como nombre de {what}. Usa una letra y, si acaso, cifras: x1, Q.")
        if not self.inputs:
            raise ValidationError("Falta alguna entrada.")
        names = [r[0] for r in self.rows]
        for e, cells, z in self.rows:
            for head, c in zip(self.heads(), cells, strict=True):
                to = c.split(",")[0].strip()
                if to not in ("-", "") and to not in names:
                    raise ValidationError(f"La fila {e} va a «{to}» con {together(self.inputs)} = {head}, y ese estado no está en la tabla.")
            if self.moore and self.outputs and (len(z) != len(self.outputs) or set(z) - set("01-")):
                raise ValidationError(f"La salida de {e} tiene que ser {'un 0 o un 1' if len(self.outputs) == 1 else f'{len(self.outputs)} ceros y unos seguidos'}.")
        return F.tabla_flujo(self.inputs, {e: cells for e, cells, _z in self.rows}, self.heads(), self.outputs, {e: z for e, _c, z in self.rows} if self.moore and self.outputs else None)


def read(text: str) -> Sheet:
    s = Sheet([], [], False, [])
    seen = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith("entradas:"):
            s.inputs = line.split(":", 1)[1].split()
        elif low.startswith("salidas:"):
            s.outputs = [x for x in line.split(":", 1)[1].split() if x != "-"]
        elif "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) > 3 or not parts[0]:
                raise ValidationError(f"Línea {n}: escribe estado | casillas | salida.")
            if len(s.inputs) > MAX_INPUTS or not s.inputs:
                raise ValidationError(f"Pon arriba «entradas:», con {MAX_INPUTS} como mucho.")
            cells = re.sub(r"\s*,\s*", ",", parts[1]).split()
            if len(cells) != 1 << len(s.inputs):
                raise ValidationError(f"Línea {n}: con {len(s.inputs)} {'entrada' if len(s.inputs) == 1 else 'entradas'} van {1 << len(s.inputs)} casillas ({', '.join(s.heads())}).")
            if seen and s.moore != (len(parts) == 3):
                raise ValidationError(f"Línea {n}: pon la salida al final de todas las filas, o en las casillas.")
            if len(parts) == 3 and s.outputs and len(parts[2]) != len(s.outputs):
                raise ValidationError(f"Línea {n}: la salida de {parts[0]} tiene que ser {'un 0 o un 1' if len(s.outputs) == 1 else f'{len(s.outputs)} ceros y unos seguidos'}.")
            seen, s.moore = True, len(parts) == 3
            if parts[0] in (r[0] for r in s.rows):
                raise ValidationError(f"Línea {n}: {parts[0]} ya tiene su fila.")
            s.rows.append([parts[0], cells, parts[2] if len(parts) == 3 else ""])
        else:
            raise ValidationError(f"Línea {n}: no se entiende «{line}».")
    s.moore = s.moore or not s.outputs
    s.fit()
    return s


def sheet(t: F.TablaFlujo) -> Sheet:
    cols = gray(len(t.entradas))
    outs = {e: {t.salida[(e, c)] for c in t.columnas} for e in t.estados}
    moore = all(len(z) == 1 for z in outs.values())
    cell = lambda e, c: (t.siguiente[(e, c)] or "-") + ("" if moore or not t.salidas else f",{t.salida[(e, c)]}")  # noqa: E731
    return Sheet(list(t.entradas), list(t.salidas), moore, [[e, [cell(e, c) for c in cols], next(iter(outs[e])) if moore else ""] for e in t.estados])


# -- diseñarlo --------------------------------------------------------------------------------
@dataclass(frozen=True)
class Design:
    table: F.TablaFlujo
    gone: tuple[tuple[str, int], ...]                       # casillas a las que no se llega
    small: F.Reduccion
    names: dict[str, tuple[str, ...]]                       # fila con la que se sigue → las que junta
    used: F.TablaFlujo
    given: F.Asignacion | None
    refused: str
    eqs: F.Ecuaciones | None
    latches: tuple[F.LatchSR, ...]
    ex: F.Excitacion | None                                 # el circuito que sale
    works: bool                                             # recorrido entero, comparado con la tabla
    hazards: tuple[F.RiesgoEsencial, ...]
    unsure: int
    late: tuple[F.FalloRetardos, ...] | None                # con cualquier retardo de puertas; None: no se ha podido mirar


def design(t: F.TablaFlujo, reduce: bool = True, trim: bool = False, codes: str = "", clean: bool = True, latch: bool = False) -> Design:
    gone = F.imposibles(t)
    base = F.sin_imposibles(t) if trim else t
    small = F.reducir(base)
    used, names = (_short(small)) if reduce else (base, {e: (e,) for e in base.estados})
    refused, given = "", None
    own = codes.replace(",", " ").split()
    loop = next(((e, c) for e in used.estados for c in used.columnas if used.siguiente[(e, c)] is not None and used.asentar(e, c) is None), None)
    if loop:
        refused = f"Desde {loop[0]} con {together(used.entradas)} = {bits(loop[1], len(used.entradas))} no se llega a ningún estado que se quede quieto."
    elif own:
        if len(own) != len(used.estados) or len({len(x) for x in own}) != 1 or any(set(x) - {"0", "1"} for x in own) or len(set(own)) != len(own) or len(own[0]) > F.MAX_BITS:
            refused = f"Escribe {len(used.estados)} códigos distintos, uno por estado y en su orden ({', '.join(used.estados)}), todos con las mismas cifras: como mucho {F.MAX_BITS}."
        else:
            given = F.asignacion_dada(used, dict(zip(used.estados, own, strict=True)))
            refused = "" if given else "Con esos códigos siempre hay alguna carrera: algún cambio mueve dos variables a la vez y no hay rodeo."
    else:
        every = perm((1 << F.MAX_BITS) - 1, len(used.estados) - 1) <= ALL
        given = F.asignar(used, tope=ALL if every else SOME)
        refused = "" if given else f"No hay códigos de hasta {F.MAX_BITS} variables que eviten todas las carreras cambiando una variable cada vez." if every else "No se han encontrado códigos sin carreras, y no ha dado tiempo a probarlos todos. Prueba con los tuyos."
    if given is None:
        return Design(t, gone, small, names, used, None, refused, None, (), None, False, F.riesgos_esenciales(used), len(F.unger_inconclusos(used)), None)
    eqs = F.ecuaciones(given, None, clean)
    var = eqs.nombres[len(used.entradas):]
    latches = F.excitacion_sr(given) if latch else ()
    if latch:
        ex, _bad = F.desde_latches(used.entradas, {x.variable: (x.s.expr, x.r.expr) for x in latches}, "NOR", {f.nombre: f.expr for f in eqs.salidas})
    else:
        ex = eqs.a_excitacion(used.entradas, var)
    late = None if latch else _late(given, eqs)
    return Design(t, gone, small, names, used, given, "", eqs, latches, ex, mismatch(ex, used, given.codigos) is None, F.riesgos_esenciales(used), len(F.unger_inconclusos(used)), late)


def _late(a: F.Asignacion, e: F.Ecuaciones) -> tuple[F.FalloRetardos, ...] | None:
    try:
        return F.verificar_con_retardos(a, e)
    except DomainError:                                     # demasiadas puertas cambiando a la vez: no se afirma nada
        return None


def _short(r: F.Reduccion) -> tuple[F.TablaFlujo, dict[str, tuple[str, ...]]]:
    """La tabla reducida, con cada fila llamada por el primero de los que junta."""
    names: dict[str, str] = {}
    for full, group in zip(r.tabla.estados, r.clases, strict=True):
        names[full] = next((e for e in group if e not in names.values()), full.replace(",", ""))
    t = r.tabla
    new = F.TablaFlujo(t.entradas, tuple(names[e] for e in t.estados), t.salidas, {(names[e], c): names.get(v) for (e, c), v in t.siguiente.items()}, {(names[e], c): v for (e, c), v in t.salida.items()})
    return new, {names[full]: group for full, group in zip(t.estados, r.clases, strict=True)}


@dataclass(frozen=True)
class Miss:
    state: str
    comb: int
    new: int
    want: str
    got: tuple[str, ...]
    output: bool = False


def mismatch(ex: F.Excitacion, t: F.TablaFlujo, codes: dict[str, int]) -> Miss | None:
    """Lo primero en que un circuito no hace lo que dice la tabla: desde cada estado quieto, cada cambio de una entrada, en cualquier orden."""
    n, k = len(t.entradas), len(ex.variables)
    for e in t.estados:
        for c in t.columnas:
            if not t.estable(e, c):
                continue
            if ex.siguiente(codes[e], c) != codes[e]:
                return Miss(e, c, c, e, (bits(ex.siguiente(codes[e], c), k),))
            z = ex.salida(codes[e], c)
            if any(w != "-" and w != g for w, g in zip(t.salida[(e, c)], z, strict=True)):
                return Miss(e, c, c, t.salida[(e, c)], (z,), True)
            for i in range(n):
                new = c ^ 1 << i
                end = t.asentar(e, new)
                if end is None:
                    continue
                d = F.destinos(ex.siguiente, codes[e], new)
                if d.estables != (codes[end],) or d.ciclos:
                    return Miss(e, c, new, end, tuple(ends(d, k)))
    return None


def tell(m: Miss, t: F.TablaFlujo, codes: dict[str, int], k: int) -> str:
    n, x = len(t.entradas), together(t.entradas)
    where = f"{m.state} ({bits(codes[m.state], k)})"
    if m.output:
        return f"En {where} con {x} = {bits(m.comb, n)} la salida tiene que ser {m.want} y sale {m.got[0]}."
    if m.new == m.comb:
        return f"{where} tiene que quedarse quieto con {x} = {bits(m.comb, n)}, y se va a {m.got[0]}."
    return f"Desde {where}, al pasar {x} de {bits(m.comb, n)} a {bits(m.new, n)}, tiene que acabar en {m.want} ({bits(codes[m.want], k)}) y puede acabar en {' o en '.join(m.got)}."


def stairs(t: F.TablaFlujo, r: F.Reduccion) -> dict:
    """La tabla de implicación en escalera: ✕, los que no se pueden juntar; los pares, lo que hace falta que también se junte."""
    names, good = list(t.estados), set(r.pares)
    rows = []
    for i, b in enumerate(names[1:], 1):
        cells = []
        for a in names[:i]:
            p = (a, b) if a <= b else (b, a)
            need = r.implicados.get(p) or implied(t, p)
            text = "✓" if p in good and not need else " ".join(f"{x}{y}" if len(x + y) == 2 else f"{x}-{y}" for x, y in need) if need else "✕"
            cells.append({"text": text, "stable": False, "tone": "good" if p in good else "bad", "at": []})
        rows.append({"name": b, "cells": cells, "note": ""})
    return {"corner": "", "heads": names[:-1], "rows": rows, "last": ""}


def implied(t: F.TablaFlujo, p: tuple[str, str]) -> tuple[tuple[str, str], ...]:
    """Lo que pide un par que no se puede juntar, si no es por la salida."""
    a, b = p
    if any(x != y and "-" not in (x, y) for c in t.columnas for x, y in zip(t.salida[(a, c)], t.salida[(b, c)], strict=True)):
        return ()
    out = {tuple(sorted((x, y))) for c in t.columnas if (x := t.siguiente[(a, c)]) and (y := t.siguiente[(b, c)]) and x != y}
    return tuple(sorted(q for q in out if q != p))


def flow_grid(t: F.TablaFlujo, codes: dict[str, int] | None = None, k: int = 0) -> dict:
    s = sheet(t)
    cols = gray(len(t.entradas))
    rows = [{"name": f"{e}  {bits(codes[e], k)}" if codes else e, "cells": [{"text": cell, "stable": t.estable(e, c), "tone": "", "at": []} for cell, c in zip(cells, cols, strict=True)], "note": z if t.salidas else ""} for e, cells, z in s.rows]
    return {"corner": together(t.entradas), "heads": s.heads(), "rows": rows, "last": " ".join(t.salidas) if s.moore else ""}


def code_grid(a: F.Asignacion) -> dict:
    """La tabla con códigos: los de paso, también."""
    t, k = a.tabla_flujo, a.bits
    name = {v: e for e, v in a.codigos.items()}
    cols = gray(len(t.entradas))
    rows = []
    for y in gray(k):
        cells = [{"text": "-" if (to := a.transicion[(y, c)]) is None else bits(to, k), "stable": to == y, "tone": "", "at": []} for c in cols]
        if y in name or any(c["text"] != "-" for c in cells):
            rows.append({"name": f"{bits(y, k)}  {name.get(y, 'de paso')}", "cells": cells, "note": ""})
    return {"corner": together(t.entradas), "heads": [bits(c, len(t.entradas)) for c in cols], "rows": rows, "last": ""}


def pair(i: str, kind: str = "NOR") -> list[str]:
    """Las dos puertas de un latch."""
    return [f"n{i} = (S{i} + y{i})'", f"y{i} = (R{i} + n{i})'"] if kind == "NOR" else [f"n{i} = (R{i}·y{i})'", f"y{i} = (S{i}·n{i})'"]


def drawn(text: str) -> str:
    """Un circuito que se ha escrito, como texto del logigrama: cada latch, con sus dos puertas."""
    c = circuit(text)
    lines = [f"entradas: {', '.join(c.ex.entradas)}", *(f"{k} = {said(e)}" for k, e in c.made)]
    return "\n".join([*lines, *(x for y in c.ex.variables if c.latches for x in pair(y[1:], c.latches))])


def drawing(d: Design) -> str:
    """El circuito como texto del logigrama. Los latches, con sus dos NOR."""
    outs = [f"{f.nombre} = {said(f.expr)}" for f in d.eqs.salidas]
    if not d.latches:
        return "\n".join([*(f"{y} = {said(e)}" for y, e in zip(d.ex.variables, d.ex.ecuaciones, strict=True)), *outs])
    lines = []
    for x in d.latches:
        i = x.variable[1:]
        lines += [f"S{i} = {said(x.s.expr)}", f"R{i} = {said(x.r.expr)}", *pair(i)]
    return "\n".join([*lines, *outs])


# -- ejemplos ---------------------------------------------------------------------------------
CIRCUITS = (
    ("Latch SR de dos NOR", "entradas: S, R\ny = (R + (S + y)')'\nQ = y"),
    ("Biestable D maestro-esclavo", "y1 = C·D + C'·y1\ny2 = C'·y1 + C·y2\nQ = y2"),
    ("Quién llegó primero", "y1 = A·y2'\ny2 = B·y1'"),
    ("Con carrera crítica", "y1 = x·(y1 + y2')\ny2 = x·(y2 + y1')"),
    ("Oscila", "y = x·y'"),
    ("Latches con S y R", "S1 = A·y2'\nR1 = A'\nS2 = B·y1\nR2 = B'\nZ = y2"),
)
TABLES = (
    ("Latch D", "entradas: D G\nsalidas: Q\na | c,- a,0 b,- -,-\nb | -,- a,- b,1 e,-\nc | c,0 a,- -,- d,-\nd | c,- -,- b,- d,0\ne | f,- -,- b,- e,1\nf | f,1 a,- -,- e,-"),
    ("Cambia con cada pulsación", "entradas: x\nsalidas: z\na | a b | 0\nb | c b | 1\nc | c d | 1\nd | a d | 0"),
    ("Primero A y luego B", "entradas: A B\nsalidas: Z\na | a b - c | 0\nb | a b d - | 0\nc | a - e c | 0\nd | - b d c | 0\ne | - b e c | 1"),
    ("Reparte un recurso entre dos", "entradas: r1 r2\nsalidas: g1 g2\nL | L B A A | 00\nA | L B A A | 10\nB | L B B A | 01"),
    ("Cambia en los dos flancos", "entradas: C D\nsalidas: Q\na | a b - e | 0\nb | a b f - | 0\nc | c d - g | 1\nd | c d h - | 1\ne | a - f e | 0\nf | - d f e | 0\ng | a - h g | 1\nh | - d h g | 1"),
)


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("stable", "Estados quietos"), ("race", "Dónde acaba"), ("merge", "Juntar filas"), ("build", "Escribir el circuito"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: str
    answer: str
    ex: F.Excitacion | None = None
    table: F.TablaFlujo | None = None
    codes: tuple[tuple[str, int], ...] = ()
    at: tuple[int, int, int] = (0, 0, 0)                    # estado, entrada de antes y de después


def _random(r: random.Random, k: int, n: int) -> F.Excitacion:
    names = ["y1", "y2"][:k] if k > 1 else ["y"]
    ins = ["x1", "x2"][:n] if n > 1 else ["x"]
    out = {}
    for y in names:
        terms = []
        for _ in range(r.randint(1, 3)):
            picked = r.sample([*names, *ins], r.randint(1, min(2, k + n)))
            terms.append("·".join(v + ("'" if r.random() < 0.45 else "") for v in picked))
        out[y] = " + ".join(dict.fromkeys(terms))
    ex = F.excitacion(ins, names, out)
    return F.Excitacion(ex.entradas, ex.variables, tuple(parse_expr(out[y]) for y in names))


def _tight(ex: F.Excitacion) -> bool:
    """Usa todas las señales, y en cada ecuación las que se escriben sirven de algo."""
    for e in ex.ecuaciones:
        for v in variables(e):
            rest = [x for x in variables(e) if x != v]
            rows = [dict(zip(rest, r, strict=True)) for r in product((0, 1), repeat=len(rest))]
            if all(evaluate(e, {**r, v: 0}) == evaluate(e, {**r, v: 1}) for r in rows):
                return False
    return {x for e in ex.ecuaciones for x in variables(e)} == {*ex.variables, *ex.entradas}


def _primitive(ex: F.Excitacion) -> F.TablaFlujo | None:
    """La tabla de flujo primitiva de un circuito sin carreras críticas: una fila por estado quieto."""
    a = F.analizar(ex)
    if a.criticas or a.oscilaciones or not a.estables:
        return None
    start = min(a.estables, key=lambda s: (s[1], s[0]))
    order, move = [start], {}
    for y, c in order:
        for t in a.transiciones:
            if (t.codigo, t.comb) == (y, c):
                end = (t.destinos.estables[0], t.nueva)
                move[(y, c), t.nueva] = end
                if end not in order:
                    order.append(end)
    if not 4 <= len(order) <= 7:
        return None
    name = {s: "abcdefg"[i] for i, s in enumerate(order)}
    n = len(ex.entradas)
    rows = {name[s]: [name[s] if c == s[1] else name[move[s, c]] if (s, c) in move else "-" for c in gray(n)] for s in order}
    return F.tabla_flujo(ex.entradas, rows, [bits(c, n) for c in gray(n)], ["z"], {name[s]: str(s[0] & 1) for s in order})


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"async-{kind}-{seed}")
    for _ in range(4000):
        found = _deal(kind, r)
        if found is not None:
            return found
    raise ValidationError("No ha salido ningún ejercicio. Prueba con otro.")


def _deal(kind: str, r: random.Random) -> Task | None:
    if kind in ("stable", "race"):
        ex = _random(r, 2, 1 if r.random() < 0.4 else 2)
        k, n = 2, len(ex.entradas)
        if not _tight(ex):
            return None
        a = F.analizar(ex)
        given = text_of(ex)
        if kind == "stable":
            if not 2 <= len(a.estables) <= 5:
                return None
            return Task(kind, f"¿En qué estados se queda quieto? Escribe cada uno como y1 y2 / {together(ex.entradas)}, por ejemplo {'0' * k}/{'0' * n}.", given, " ".join(f"{bits(y, k)}/{bits(c, n)}" for y, c in sorted(a.estables)), ex)
        want = r.choice(("critica", "no_critica", "ciclo", "critica", "oscila"))
        some = [t for t in a.transiciones if t.destinos.tipo == want and not (want == "critica" and t.destinos.ciclos)]
        if not some:
            return None
        t = r.choice(some)
        return Task(kind, f"Está quieto en y1 y2 = {bits(t.codigo, k)} con {together(ex.entradas)} = {bits(t.comb, n)} y {t.entrada} pasa a {bits(t.nueva, n)[ex.entradas.index(t.entrada)]}. ¿Dónde puede acabar? Pon todos los estados finales, o «oscila».", given, "oscila" if want == "oscila" else " ".join(bits(e, k) for e in t.destinos.estables), ex, None, (), (t.codigo, t.comb, t.nueva))
    ex = _random(r, 2 if kind == "build" else r.choice((1, 2, 2)), 2 if kind == "merge" else r.choice((1, 2)))
    if not _tight(ex):
        return None
    t = _primitive(ex)
    if t is None:
        return None
    red = F.reducir(t)
    if kind == "merge":
        if len(red.clases) > len(t.estados) - 2 or len(red.clases) < 2:
            return None
        return Task(kind, "Junta las filas que se puedan para que queden las menos posibles. Escribe los grupos, por ejemplo ab c de.", sheet(t).text(), " ".join("".join(c) for c in red.clases), None, t)
    if not 3 <= len(red.clases) <= 4:
        return None
    d = design(t)
    if d.given is None or d.given.bits != 2 or not d.works:
        return None
    codes = tuple(d.given.codigos.items())
    return Task(kind, f"Escribe las ecuaciones de y1 y y2, y la de la salida, con estos códigos (y1 y2): {', '.join(f'{e} = {bits(v, 2)}' for e, v in codes)}. Vale cualquier circuito que haga lo mismo.", sheet(d.used).text(), drawing(d), None, d.used, codes)


def judge(text: str, t: Task) -> tuple[bool, str]:
    if not text.strip():
        raise ValidationError("Escribe tu respuesta.")
    if t.kind == "build":
        return _judge_circuit(text, t)
    words = text.replace(",", " ").split()
    if t.kind == "stable":
        want, mine = set(t.answer.split()), set(words)
        k, n = len(t.ex.variables), len(t.ex.entradas)
        for w in mine:
            if not re.fullmatch(rf"[01]{{{k}}}/[01]{{{n}}}", w):
                raise ValidationError(f"«{w}» no se entiende. Escribe estado/entradas, como {'0' * k}/{'0' * n}.")
        wrong = sorted(mine - want)
        if wrong:
            y, c = (int(x, 2) for x in wrong[0].split("/"))
            return False, f"En {wrong[0]} las ecuaciones dan {bits(t.ex.siguiente(y, c), k)}: no se queda."
        return (True, "Correcto.") if mine == want else (False, f"Los que has puesto están bien, pero {'falta uno' if len(want - mine) == 1 else f'faltan {len(want - mine)}'}.")
    if t.kind == "race":
        want, mine = set(t.answer.split()), {w.lower() for w in words}
        k = len(t.ex.variables)
        for w in mine:
            if w != "oscila" and not re.fullmatch(rf"[01]{{{k}}}", w):
                raise ValidationError(f"«{w}» no se entiende. Escribe estados de {k} cifras, u «oscila».")
        if mine == want:
            return True, "Correcto. " + KINDS[F.destinos(t.ex.siguiente, t.at[0], t.at[2]).tipo]
        for w in sorted(mine - want):
            if w == "oscila":
                return False, "No oscila: llega a un estado en el que se queda."
            to = t.ex.siguiente(int(w, 2), t.at[2])
            return False, f"En {w} no se queda: las ecuaciones dan {bits(to, k)}." if to != int(w, 2) else f"En {w} se quedaría quieto, pero no puede llegar allí."
        return False, "Puede acabar ahí, y también en otro sitio: mira qué pasa si la otra variable cambia antes."
    names = "".join(t.table.estados)
    groups = [frozenset(w) for w in words]
    odd = next((c for w in words for c in w if c not in names), None)
    if odd:
        raise ValidationError(f"«{odd}» no es una fila de la tabla.")
    missing = [e for e in t.table.estados if not any(e in g for g in groups)]
    if missing:
        return False, f"Falta {missing[0]}: todas las filas tienen que estar en algún grupo."
    good = set(F.compatibles(t.table)[0])
    for g in groups:
        for a, b in combinations(sorted(g), 2):
            if (a, b) not in good:
                need = implied(t.table, (a, b))
                return False, f"{a} y {b} no se pueden juntar: " + ("sus salidas son distintas." if not need else f"obligan a juntar {need[0][0]} y {need[0][1]}, y eso acaba en salidas distintas.")
        for c in t.table.columnas:
            to = {s for e in g if (s := t.table.siguiente[(e, c)])}
            if len(to) > 1 and not any(to <= o for o in groups):
                return False, f"Si juntas {', '.join(sorted(g))}, también tienen que ir juntos {' y '.join(sorted(to))}."
    best = len(t.answer.split())
    return (True, "Correcto.") if len(set(groups)) == best else (False, f"Es válido, pero se puede con {best} grupos.")


def _judge_circuit(text: str, t: Task) -> tuple[bool, str]:
    c = circuit(text, ("y1", "y2"))
    if set(c.ex.variables) != {"y1", "y2"} or not set(c.ex.entradas) <= set(t.table.entradas):
        extra = [x for x in c.ex.entradas if x not in t.table.entradas]
        raise ValidationError(f"{extra[0]} no es una entrada de la tabla." if extra else "Faltan y1 o y2, o sobra alguna otra variable que se realimenta.")
    outs = dict(c.ex.salidas)
    lack = [z for z in t.table.salidas if z not in outs]
    if lack:
        raise ValidationError(f"Falta la ecuación de la salida {lack[0]}.")
    ex = F.Excitacion(t.table.entradas, c.ex.variables, c.ex.ecuaciones, tuple((z, outs[z]) for z in t.table.salidas))
    codes = dict(t.codes)
    m = mismatch(ex, t.table, codes)
    return (True, "Correcto: hace lo que dice la tabla y no tiene carreras críticas.") if m is None else (False, tell(m, t.table, codes, 2))


__all__ = ["CIRCUITS", "KINDS", "MAX_INPUTS", "MAX_STATES", "TABLES", "TASKS", "Design", "Sheet", "Walk", "circuit", "code_grid", "design", "drawing", "drawn", "ends", "failure", "first", "flow_grid", "from_design", "grid", "judge", "mismatch", "read", "said", "sheet", "stairs", "task", "tell", "text_of", "trail", "troubles", "waves"]
