# SPDX-License-Identifier: MIT
"""Control y datos: un algoritmo escrito como carta con registros (ASMD), ciclo a ciclo, y el hardware que pide (UI-11).

Todo lo que se hace en un ciclo lee los valores de antes del flanco. Un valor se guarda recortado a los bits de su registro. Las
comparaciones se hacen con todos los bits; si un lado sale negativo se para, porque en el circuito no habría negativos."""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product

from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

MAX_REGS, MAX_BITS, MAX_INPUTS, MAX_STATES, MAX_CYCLES, PROVE_BITS = 12, 32, 8, 24, 256, 14
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_TOKEN = re.compile(r"\s*(0[xX][0-9a-fA-F]+|0[bB][01]+|\d+|[A-Za-z_][A-Za-z0-9_]*|<<|>>|[-+*&|^~(){}\[\]:,−⊕])")
_COMPARE = re.compile(r"(≠|!=|<>|≤|<=|≥|>=|(?<!<)<(?!<)|(?<!>)>(?!>)|==|=)")
_SAME = {"!=": "≠", "<>": "≠", "<=": "≤", ">=": "≥", "==": "="}
_NOT = {"=": "≠", "≠": "=", "<": "≥", "≥": "<", ">": "≤", "≤": ">"}
_ARROW, _GETS = re.compile(r"→|->|=>"), re.compile(r"←|:=")


# -- expresiones ------------------------------------------------------------------------------
@dataclass(frozen=True)
class E:
    """``op``: num, name, bits, join, ~, o una operación de dos lados."""

    op: str
    args: tuple = ()
    width: int | None = None                                # solo lo que tiene un ancho fijo: nombres, trozos y uniones

    def __str__(self) -> str:
        if self.op in ("num", "name"):
            return str(self.args[0])
        if self.op == "bits":
            n, hi, lo = self.args
            return f"{n}[{hi}]" if hi == lo else f"{n}[{hi}:{lo}]"
        if self.op == "join":
            return "{" + ", ".join(map(str, self.args)) + "}"
        if self.op == "~":
            return f"~{_inside(self.args[0])}"
        return f"{_inside(self.args[0])} {self.op} {_inside(self.args[1])}"

    def names(self) -> Iterator[str]:
        if self.op in ("name", "bits"):
            yield self.args[0]
        elif self.op != "num":
            for a in self.args:
                yield from a.names()

    def parts(self) -> Iterator[E]:
        yield self
        if self.op not in ("num", "name", "bits"):
            for a in self.args:
                yield from a.parts()


def _inside(e: E) -> str:
    return str(e) if e.op in ("num", "name", "bits", "join", "~") else f"({e})"


_LEVELS = (("|",), ("^",), ("&",), ("<<", ">>"), ("+", "-"), ("*",))


def expression(text: str, wide: dict[str, int], where: str) -> E:
    toks, k = [], 0
    while k < len(text.rstrip()):
        m = _TOKEN.match(text, k)
        if m is None:
            raise ValidationError(f"{where}: no entiendo «{text[k:].strip()[:16]}».")
        toks.append({"−": "-", "⊕": "^"}.get(m[1], m[1]))
        k = m.end()
    at = 0

    def peek() -> str:
        return toks[at] if at < len(toks) else ""

    def take(want: str = "") -> str:
        nonlocal at
        got = peek()
        if not got or want and got != want:
            raise ValidationError(f"{where}: {f'falta «{want}»' if want else 'la expresión está a medias'}.")
        at += 1
        return got

    def number() -> int:
        t = take()
        if not t[0].isdigit():
            raise ValidationError(f"{where}: entre corchetes va un número.")
        return int(t, 0) if t[:2].lower() in ("0x", "0b") else int(t)

    def atom() -> E:
        t = take()
        if t == "(":
            e = level(0)
            take(")")
            return e
        if t == "~":
            return E("~", (atom(),))
        if t == "{":
            items = [level(0)]
            while peek() == ",":
                take()
                items.append(level(0))
            take("}")
            if any(x.width is None for x in items):
                raise ValidationError(f"{where}: entre llaves van registros, trozos de registro o números con 0b.")
            return E("join", tuple(items), sum(x.width for x in items))
        if t[0].isdigit():
            if t[:2].lower() == "0b":
                return E("num", (t.lower(),), len(t) - 2)
            return E("num", (t,))
        if not _NAME.match(t):
            raise ValidationError(f"{where}: no esperaba «{t}» ahí.")
        if t not in wide:
            raise ValidationError(f"{where}: {t} no es un registro, una entrada ni un cable.")
        if peek() != "[":
            return E("name", (t,), wide[t])
        take()
        hi = lo = number()
        if peek() == ":":
            take()
            lo = number()
        take("]")
        if not 0 <= lo <= hi < wide[t]:
            raise ValidationError(f"{where}: {t} tiene {wide[t]} {'bit' if wide[t] == 1 else 'bits'}, de {t}[{wide[t] - 1}] a {t}[0].")
        return E("bits", (t, hi, lo), hi - lo + 1)

    def level(n: int) -> E:
        if n == len(_LEVELS):
            return atom()
        e = level(n + 1)
        while peek() in _LEVELS[n]:
            op = take()
            e = E(op, (e, level(n + 1)))
        return e
    e = level(0)
    if at < len(toks):
        raise ValidationError(f"{where}: no esperaba «{toks[at]}» ahí.")
    return e


def value(e: E, v: dict[str, int]) -> int:
    if e.op == "num":
        t = e.args[0]
        return int(t, 0) if t[:2].lower() in ("0x", "0b") else int(t)
    if e.op == "name":
        return v[e.args[0]]
    if e.op == "bits":
        n, hi, lo = e.args
        return v[n] >> lo & (1 << hi - lo + 1) - 1
    if e.op == "join":
        out = 0
        for x in e.args:
            out = out << x.width | value(x, v)
        return out
    if e.op == "~":
        return ~value(e.args[0], v)
    a, b = (value(x, v) for x in e.args)
    if e.op in ("<<", ">>") and not 0 <= b <= 64 or e.op == ">>" and a < 0:
        raise ValidationError(f"{e}: {'no se puede desplazar un negativo' if e.op == '>>' and a < 0 else f'desplazar {b} no tiene sentido'}.")
    return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "&": lambda: a & b, "|": lambda: a | b, "^": lambda: a ^ b, "<<": lambda: a << b, ">>": lambda: a >> b}[e.op]()


@dataclass(frozen=True)
class Test:
    left: E
    op: str
    right: E

    def __str__(self) -> str:
        return f"{self.left} {self.op} {self.right}"

    def holds(self, v: dict[str, int]) -> bool:
        a, b = value(self.left, v), value(self.right, v)
        if min(a, b) < 0:
            raise ValidationError(f"{self}: un lado sale negativo. Compara los registros directamente.")
        return {"=": a == b, "≠": a != b, "<": a < b, "≤": a <= b, ">": a > b, "≥": a >= b}[self.op]


@dataclass(frozen=True)
class Put:
    """Una operación de registro: ``R ← expresión``. A la izquierda, un registro o una unión de registros."""

    to: E
    expr: E

    def __str__(self) -> str:
        return f"{self.to} ← {self.expr}"

    @property
    def regs(self) -> tuple[tuple[str, int], ...]:
        return tuple((x.args[0], x.width) for x in (self.to.args if self.to.op == "join" else (self.to,)))

    def load(self, v: dict[str, int]) -> dict[str, int]:
        got = value(self.expr, v)
        out = {}
        for name, w in reversed(self.regs):
            out[name] = got & (1 << w) - 1
            got >>= w
        return out


# -- el algoritmo -----------------------------------------------------------------------------
@dataclass(frozen=True)
class Do:
    marks: tuple[str, ...] = ()                             # señales que valen 1
    puts: tuple[Put, ...] = ()

    def __add__(self, o: Do) -> Do:
        return Do(self.marks + o.marks, self.puts + o.puts)

    def __str__(self) -> str:
        return ", ".join([*self.marks, *map(str, self.puts)])


@dataclass(frozen=True)
class Path:
    when: tuple[Test, ...] | None                           # None: «si no»
    to: str
    do: Do


@dataclass(frozen=True)
class State:
    name: str
    do: Do
    paths: tuple[Path, ...]


@dataclass(frozen=True)
class Plan:
    regs: dict[str, tuple[int, int]]                        # bits y valor inicial
    inputs: dict[str, tuple[int, str]]                      # bits y valores escritos
    wires: tuple[tuple[str, E], ...]
    always: tuple[tuple[tuple[Test, ...], Put], ...]
    states: tuple[State, ...]
    start: str
    marks: tuple[str, ...]
    unproven: tuple[str, ...]                               # estados en los que no se ha podido probar que siempre hay un camino

    def state(self, name: str) -> State:
        return next(s for s in self.states if s.name == name)


def _split(text: str) -> list[str]:
    """Por comas o punto y coma, menos dentro de llaves o paréntesis."""
    out, deep = [""], 0
    for ch in text:
        deep += (ch in "{([") - (ch in "})]")
        if ch in ",;" and not deep:
            out.append("")
        else:
            out[-1] += ch
    return [x.strip() for x in out if x.strip()]


def _sizes(text: str, where: str, top: int) -> dict[str, tuple[int, str]]:
    out: dict[str, tuple[int, str]] = {}
    for item in _split(text):
        if item == "-":
            continue
        m = re.fullmatch(r"([A-Za-z][A-Za-z0-9_]*)\s*(\d*)\s*(?:=\s*(.+))?", item)
        if m is None:
            raise ValidationError(f"{where}: «{item[:20]}» no se entiende. Escribe el nombre y sus bits: A 4.")
        n = int(m[2] or 1)
        if not 1 <= n <= MAX_BITS:
            raise ValidationError(f"{where}: {m[1]} puede tener de 1 a {MAX_BITS} bits.")
        if m[1] in out:
            raise ValidationError(f"{where}: {m[1]} está dos veces.")
        out[m[1]] = n, m[3] or "0"
    if len(out) > top:
        raise ValidationError(f"{where}: caben {top}.")
    return out


def _number(text: str, bits: int, where: str) -> int:
    t = text.strip().lower()
    try:
        v = int(t, 0) if t[:2] in ("0x", "0b") else int(t)
    except ValueError as exc:
        raise ValidationError(f"{where}: «{text[:16]}» no es un número. Vale 13, 0b1101 o 0xD.") from exc
    if not 0 <= v < 1 << bits:
        raise ValidationError(f"{where}: {text.strip()} no cabe en {bits} {'bit' if bits == 1 else 'bits'}.")
    return v


def read(text: str) -> Plan:
    sizes: dict[str, dict[str, tuple[int, str]]] = {"registros": {}, "entradas": {}}
    wires: list[tuple[str, E]] = []
    always, states, start, section = [], [], "", ""
    raw: list[tuple[int, str, str, list]] = []
    wide: dict[str, int] = {}
    late: list[tuple[int, str]] = []
    for k, line in enumerate(text.splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        where = f"Línea {k}"
        head = re.match(r"(registros|entradas|inicial|cables|siempre)\s*:(.*)", line, re.I)
        if head:
            section = head[1].lower()
            if section in sizes:
                sizes[section] |= _sizes(head[2], where, MAX_REGS if section == "registros" else MAX_INPUTS)
                wide |= {n: b for n, (b, _v) in sizes[section].items()}
            elif section == "inicial":
                start = head[2].strip()
            elif head[2].strip():
                line = head[2].strip()
            if section not in ("cables", "siempre") or not head[2].strip():
                continue
        gets = _ARROW.split(line)
        if section == "cables" and len(gets) == 1 and "=" in line:
            name, _e, expr = line.partition("=")
            name = name.strip()
            if not _NAME.match(name) or name in wide:
                raise ValidationError(f"{where}: {name or 'el cable'} {'ya existe' if name in wide else 'no vale como nombre'}.")
            e = expression(expr, wide, where)
            wires.append((name, e))
            wide[name] = 1 if e.op in ("&", "|", "^") and all(p.width == 1 for p in e.parts() if p.width is not None) else e.width or MAX_BITS
            continue
        if section == "siempre" and _GETS.search(line):
            late.append((k, line))
            continue
        section = ""
        if len(gets) > 2:
            raise ValidationError(f"{where}: hay más de una flecha de camino. Pon uno en cada línea.")
        if len(gets) == 1:
            name, _s, do = line.partition("/")
            if not re.fullmatch(r"[A-Za-z]\w*", name.strip()):
                raise ValidationError(f"{where}: «{line[:24]}» no es un estado ni un camino. Un camino lleva flecha: X = 1 → S1.")
            if name.strip() in (r[1] for r in raw):
                raise ValidationError(f"{where}: el estado {name.strip()} ya está puesto.")
            raw.append((k, name.strip(), do, []))
        elif not raw:
            raise ValidationError(f"{where}: antes de los caminos va el nombre del estado.")
        else:
            raw[-1][3].append((k, *gets))
    if not raw:
        raise ValidationError("Escribe los registros, un estado y, debajo, a dónde va.")
    if len(raw) > MAX_STATES:
        raise ValidationError(f"Aquí caben {MAX_STATES} estados.")
    twice = set(sizes["registros"]) & set(sizes["entradas"])
    if twice:
        raise ValidationError(f"El nombre {sorted(twice)[0]} no puede ser entrada y registro a la vez.")
    regs = {n: (b, _number(v, b, f"Registro {n}")) for n, (b, v) in sizes["registros"].items()}
    marks: list[str] = []

    def do(text: str, k: int) -> Do:
        found, puts = [], []
        for item in _split(text):
            if _GETS.search(item):
                puts.append(_put(item, regs, wide, f"Línea {k}"))
            elif _NAME.match(item):
                if item in wide:
                    raise ValidationError(f"Línea {k}: {item} es {'un registro' if item in regs else 'una entrada o un cable'}. Para cambiarlo, {item} ← valor.")
                found.append(item)
                if item not in marks:
                    marks.append(item)
            else:
                raise ValidationError(f"Línea {k}: no entiendo «{item[:24]}». Va una señal, o A ← A + 1.")
        return Do(tuple(found), tuple(puts))

    names = [r[1] for r in raw]
    for k, name, what, paths in raw:
        own = []
        for kk, when, rest in paths:
            to, _s, more = rest.partition("/")
            if to.strip() not in names:
                raise ValidationError(f"Línea {kk}: «{to.strip()[:20]}» no es un estado." if to.strip() else f"Línea {kk}: falta a dónde va.")
            other = re.fullmatch(r"\s*(si no|sino|resto)\s*", when, re.I)
            own.append(Path(None if other else _tests(when, wide, f"Línea {kk}"), to.strip(), do(more, kk)))
        if not own:
            raise ValidationError(f"Falta a dónde va {name}. Si va siempre al mismo sitio: → {names[0]}.")
        if sum(p.when is None for p in own) > 1:
            raise ValidationError(f"El estado {name} tiene más de un «si no».")
        states.append(State(name, do(what, k), tuple(own)))
    if start and start not in names:
        raise ValidationError(f"El estado inicial «{start}» no está.")
    for k, line in late:                                    # aquí ya se saben las señales
        when, _a, put = line.rpartition(next((a for a in ("→", "->", "=>") if a in line), "→"))
        always.append((_tests(when, wide | dict.fromkeys(marks, 1), f"Línea {k}"), _put(put, regs, wide, f"Línea {k}")))
    plan = Plan(regs, sizes["entradas"], tuple(wires), tuple(always), tuple(states), start or names[0], tuple(marks), ())
    return Plan(*(getattr(plan, f) for f in ("regs", "inputs", "wires", "always", "states", "start", "marks")), _prove(plan))


def _put(text: str, regs: dict, wide: dict[str, int], where: str) -> Put:
    left, _g, right = (_GETS.sub("←", text)).partition("←")
    to = expression(left, wide, where)
    names = [x.args[0] for x in (to.args if to.op == "join" else (to,)) if x.op == "name"]
    if len(names) != (len(to.args) if to.op == "join" else 1) or any(n not in regs for n in names):
        raise ValidationError(f"{where}: a la izquierda de ← va un registro entero, o varios entre llaves.")
    if len(set(names)) != len(names):
        raise ValidationError(f"{where}: el mismo registro sale dos veces.")
    return Put(to, expression(right, wide, where))


def _tests(text: str, wide: dict[str, int], where: str) -> tuple[Test, ...]:
    out = []
    for item in _split(text):
        bits = _COMPARE.split(item)
        if len(bits) != 3:
            raise ValidationError(f"{where}: la condición «{item[:24]}» tiene que comparar dos cosas: Q[0] = 1.")
        out.append(Test(expression(bits[0], wide, where), _SAME.get(bits[1], bits[1]), expression(bits[2], wide, where)))
    return tuple(out)


def _open(p: Plan, tests) -> list[str]:
    """Registros y entradas de los que dependen unas condiciones, abriendo los cables."""
    wires, out = dict(p.wires), []
    queue = [n for t in tests for e in (t.left, t.right) for n in e.names()]
    while queue:
        n = queue.pop(0)
        if n in wires:
            queue += wires[n].names()
        elif n not in out:
            out.append(n)
    return out


def _bits(p: Plan, name: str) -> int:
    return p.regs[name][0] if name in p.regs else p.inputs[name][0]


def _prove(p: Plan) -> tuple[str, ...]:
    """Con todos los valores posibles, cada estado tiene un camino y solo uno. Si son demasiados, se dice que no se ha mirado."""
    left = []
    for s in p.states:
        tests = [t for x in s.paths for t in x.when or ()]
        names = _open(p, tests)
        # de los que solo se comparan enteros entre ellos importa el orden: con k, bastan k valores
        plain = [n for n in names if all(t.left.op == t.right.op == "name" and {t.left.args[0], t.right.args[0]} <= set(names) for t in tests if n in _open(p, (t,)))]
        spans = [range(min(1 << _bits(p, n), len(plain)) if n in plain else 1 << _bits(p, n)) for n in names]
        if math.prod(map(len, spans)) > 1 << PROVE_BITS:
            left.append(s.name)
            continue
        for vals in product(*spans):
            _way(p, s, _wired(p, dict(zip(names, vals, strict=True)), True))
    return tuple(left)


def _wired(p: Plan, v: dict[str, int], some: bool = False) -> dict[str, int]:
    v = dict(v)
    for name, e in p.wires:
        if not some or all(n in v for n in e.names()):
            v[name] = value(e, v)
            if v[name] < 0:
                raise ValidationError(f"El cable {name} = {e} sale negativo.")
    return v


def _way(p: Plan, s: State, v: dict[str, int]) -> Path:
    fits = [x for x in s.paths if x.when is not None and all(t.holds(v) for t in x.when)]
    if len(fits) == 1:
        return fits[0]
    other = next((x for x in s.paths if x.when is None), None)
    if not fits and other:
        return other
    used = list(dict.fromkeys(n for x in s.paths for t in x.when or () for e in (t.left, t.right) for n in e.names()))
    said = " con " + ", ".join(f"{n} = {v[n]}" for n in used) if used else ""
    raise ValidationError(f"Estado {s.name}: {'hay dos caminos' if fits else 'falta a dónde va'}{said}.")


# -- ciclo a ciclo ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Cycle:
    state: str
    values: dict[str, int]                                  # registros, entradas y cables, antes del flanco
    marks: tuple[str, ...]
    puts: tuple[tuple[Put, dict[str, int]], ...]            # cada operación y lo que deja
    to: str


@dataclass(frozen=True)
class Run:
    cycles: tuple[Cycle, ...]
    regs: dict[str, int]                                    # después del último flanco
    state: str
    rests: bool                                             # se queda quieto; si no, se cortó


def feeds(p: Plan, over: dict[str, str] | None = None) -> dict[str, list[int]]:
    out = {}
    for n, (bits, text) in p.inputs.items():
        words = re.split(r"[\s,]+", (over or {}).get(n, text).strip())
        out[n] = [_number(w, bits, f"Entrada {n}") for w in words if w]
        if not out[n]:
            raise ValidationError(f"Falta el valor de {n}.")
        if len(out[n]) > MAX_CYCLES:
            raise ValidationError(f"En {n} caben {MAX_CYCLES} ciclos.")
    return out


def run(p: Plan, over: dict[str, str] | None = None, least: int = 0) -> Run:
    """Hasta que se queda quieto, y al menos ``least`` ciclos. Cada entrada mantiene su último valor."""
    given = feeds(p, over)
    least = max([least, *(len(x) for x in given.values())])
    regs, at, out = {n: v for n, (_b, v) in p.regs.items()}, p.start, []
    while len(out) < MAX_CYCLES:
        k = len(out)
        v = _wired(p, regs | {n: x[min(k, len(x) - 1)] for n, x in given.items()})
        s = p.state(at)
        way = _way(p, s, v)
        do = s.do + way.do
        on = v | {m: int(m in do.marks) for m in p.marks}
        puts = [*do.puts, *(put for when, put in p.always if all(t.holds(on) for t in when))]
        after: dict[str, int] = {}
        done = []
        for put in puts:
            got = put.load(v)
            twice = set(got) & set(after)
            if twice:
                raise ValidationError(f"Ciclo {k + 1}, {at}: {sorted(twice)[0]} se carga dos veces a la vez.")
            after |= got
            done.append((put, got))
        new = regs | after
        still = way.to == at and new == regs and k + 1 >= least
        if still and out and k >= least:
            return Run(tuple(out), regs, at, True)
        out.append(Cycle(at, v, tuple(m for m in p.marks if m in do.marks), tuple(done), way.to))
        regs, at = new, way.to
        if still:
            return Run(tuple(out), regs, at, True)
    return Run(tuple(out), regs, at, False)


def shown(v: int, bits: int, base: str) -> str:
    return str(v) if base == "dec" or bits == 1 else format(v, f"0{bits}b") if base == "bin" else format(v, f"0{(bits + 3) // 4}X")


def waves(p: Plan, r: Run, base: str) -> dict:
    n = len(r.cycles)

    def row(name: str, tone: str, vals: list[str], bus: bool) -> dict:
        runs: list[list] = []
        for k, v in enumerate(vals):
            if runs and runs[-1][2] == v:
                runs[-1][1] = k + 1
            else:
                runs.append([k, k + 1, v])
        return {"name": name, "tone": tone, "bus": bus, "runs": runs}
    many = n > 64
    rows = [] if many else [{"name": "CLK", "tone": "dim", "bus": False, "runs": [x for k in range(n) for x in ([k, k + 0.5, "1"], [k + 0.5, k + 1, "0"])]}]
    wide = {**{x: b for x, (b, _v) in p.inputs.items()}, **{x: b for x, (b, _v) in p.regs.items()}}
    of = lambda x: [shown(c.values[x], wide[x], base) for c in r.cycles]  # noqa: E731
    rows += [row(x, "input", of(x), wide[x] > 1) for x in p.inputs]
    rows.append(row("Estado", "output", [c.state for c in r.cycles], True))
    rows += [row(x, "output", of(x), wide[x] > 1) for x in p.regs]
    rows += [row(x, "dim", [str(int(x in c.marks)) for c in r.cycles], False) for x in p.marks]
    every = max(1, -(-n // 16))
    return {"rows": rows, "start": 0, "end": n, "step": 1, "total": n, "lines": list(range(0, n + 1, 1 if n <= 64 else every)), "ticks": [[k + 0.5, str(k + 1)] for k in range(0, n, every)], "marks": []}


# -- el hardware que pide ---------------------------------------------------------------------
@dataclass(frozen=True)
class Hardware:
    regs: tuple[tuple[str, int, tuple[str, ...]], ...]      # registro, bits, de dónde carga
    units: tuple[tuple[str, tuple[str, ...], int], ...]     # clase, operaciones distintas, cuántas a la vez
    status: tuple[str, ...]


_UNITS = (("Sumar y restar", "+-"), ("Multiplicar", "*"), ("Desplazar", ("<<", ">>")))


def hardware(p: Plan) -> Hardware:
    ways = [(s, x) for s in p.states for x in s.paths]
    puts = [put for s, x in ways for put in (s.do + x.do).puts] + [put for _w, put in p.always]
    regs = []
    for n, (bits, _v) in p.regs.items():
        src = [str(put.expr) if put.to.op == "name" else f"{put.expr} (parte)" for put in puts if n in dict(put.regs)]
        regs.append((n, bits, tuple(dict.fromkeys(src))))
    units = []
    for what, ops in _UNITS:
        sees = lambda e, ops=ops: [str(x) for x in e.parts() if x.op in ops and not (x.op in ("<<", ">>") and x.args[1].op == "num")]  # noqa: E731
        fixed = tuple(dict.fromkeys(x for put in puts for x in sees(put.expr))) + tuple(x for _n, e in p.wires for x in sees(e))
        if fixed:
            most = max(len({x for put in (s.do + x_.do).puts for x in sees(put.expr)}) for s, x_ in ways)
            extra = len({x for _w, put in p.always for x in sees(put.expr)}) + sum(len(sees(e)) for _n, e in p.wires)
            units.append((what, tuple(dict.fromkeys(fixed)), min(len(set(fixed)), most + extra)))
    return Hardware(tuple(regs), tuple(units), tuple(_status(p)[1]))


def _status(p: Plan) -> tuple[dict[str, tuple[str, bool]], list[str]]:
    """Cada condición → el bit de estado que mira y si es ese bit o su contrario; y los bits, con lo que quieren decir."""
    of: dict[str, tuple[str, bool]] = {}
    names: list[str] = []
    for s in p.states:
        for x in s.paths:
            for t in x.when or ():
                one = t.left.width == 1 and t.right.op == "num" and value(t.right, {}) in (0, 1) and t.op in ("=", "≠")
                base = str(t.left) if one else str(t) if t.op in ("=", "<", ">") else str(Test(t.left, _NOT[t.op], t.right))
                of[str(t)] = base, (value(t.right, {}) == (t.op == "=")) if one else t.op in ("=", "<", ">")
                if base not in names:
                    names.append(base)
    return of, names


def control(p: Plan) -> tuple[F.FSM, list[tuple[str, str]]]:
    """La máquina de estados del control: entradas, los bits que mira; salidas, sus señales y una orden por operación."""
    if p.unproven:
        raise ValidationError(f"No se ha podido comprobar que {p.unproven[0]} tenga siempre un camino, así que no se separa el control.")
    of, bits = _status(p)
    ways = [[str(put) for put in (s.do + x.do).puts] for s in p.states for x in s.paths]
    together: dict[tuple, list[str]] = {}                   # las que van siempre a la vez son una sola orden
    for o in dict.fromkeys(o for w in ways for o in w):
        together.setdefault(tuple(o in w for w in ways), []).append(o)
    orders = list(together.values())
    if len(bits) > 4:
        raise ValidationError(f"El control mira {len(bits)} condiciones y en «Máquinas de estados» caben 4.")
    if len(orders) + len(p.marks) > 8:
        raise ValidationError(f"El control da {len(orders) + len(p.marks)} órdenes y en «Máquinas de estados» caben 8.")
    taken, legend, ins, outs = set(p.marks), [], {}, {}
    for k, b in enumerate(bits, 1):
        name = re.sub(r"[\[\]]", "", b)
        ins[b] = name if _NAME.match(name) and name not in taken else f"x{k}"
        taken.add(ins[b])
        if ins[b] != b:
            legend.append((ins[b], b))
    for k, o in enumerate(orders, 1):
        name = next(n for n in (f"c{k}", f"orden{k}") if n not in taken)
        outs |= dict.fromkeys(o, name)
        legend.append((name, ", ".join(o)))
    nexts: dict[str, list[str]] = {}
    gives: dict[str, list[str]] = {}
    for s in p.states:
        nexts[s.name], gives[s.name] = [], []
        for comb in product((0, 1), repeat=len(bits)):
            v = dict(zip(bits, comb, strict=True))
            # una combinación que no puede darse no tiene camino, o tiene dos: da igual lo que se ponga
            way = next((x for x in s.paths if x.when is not None and all(v[of[str(t)][0]] == of[str(t)][1] for t in x.when)), None) or next((x for x in s.paths if x.when is None), None)
            do = s.do + (way.do if way else Do())
            on = {*do.marks, *(outs[str(x)] for x in do.puts)}
            nexts[s.name].append(way.to if way else s.name)
            gives[s.name].append("".join(str(int(n in on)) for n in (*p.marks, *dict.fromkeys(outs.values()))))
    names = [s.name for s in p.states]
    order = [p.start, *(n for n in names if n != p.start)]
    moore = all(len(set(g)) == 1 for g in gives.values())
    return F.desde_tabla("moore" if moore or not bits else "mealy", list(ins.values()), [*p.marks, *dict.fromkeys(outs.values())], order, p.start, nexts, {n: g[0] for n, g in gives.items()} if moore or not bits else gives), legend


# -- ejemplos ---------------------------------------------------------------------------------
EXAMPLES = (
    ("Multiplicar", "registros: C 1, A 4, Q 4, M 4, N 3\nentradas: s = 1 0, a 4 = 13, b 4 = 11\nReposo / listo\n  s = 0 → Reposo\n  s = 1 → Suma / M ← a, Q ← b, A ← 0, C ← 0, N ← 4\nSuma\n  Q[0] = 1 → Mueve / {C, A} ← A + M\n  Q[0] = 0 → Mueve\nMueve / {C, A, Q} ← {C, A, Q} >> 1, N ← N - 1\n  N = 1 → Reposo\n  N ≠ 1 → Suma"),
    ("Dividir", "registros: R 5, Q 4, D 4, N 3\nentradas: s = 1 0, a 4 = 13, b 4 = 3\nReposo / listo\n  s = 0 → Reposo\n  s = 1 → Mueve / R ← 0, Q ← a, D ← b, N ← 4\nMueve / {R, Q} ← {R, Q} << 1, N ← N - 1\n  → Resta\nResta\n  R ≥ D, N = 0 → Reposo / R ← R - D, Q ← Q | 1\n  R ≥ D, N ≠ 0 → Mueve / R ← R - D, Q ← Q | 1\n  R < D, N = 0 → Reposo\n  R < D, N ≠ 0 → Mueve"),
    ("Máximo común divisor", "registros: X 8, Y 8\nentradas: s = 1 0, a 8 = 48, b 8 = 36\nReposo / listo\n  s = 0 → Reposo\n  s = 1 → Resta / X ← a, Y ← b\nResta\n  X > Y → Resta / X ← X - Y\n  X < Y → Resta / Y ← Y - X\n  X = Y → Reposo"),
    ("Contar unos", "registros: R 8, N 4\nentradas: s = 1 0, a 8 = 0b10110110\nReposo / listo\n  s = 0 → Reposo\n  s = 1 → Cuenta / R ← a, N ← 0\nCuenta\n  R = 0 → Reposo\n  R ≠ 0 → Cuenta / N ← N + R[0], R ← R >> 1"),
    ("Intercambiar", "registros: A 4 = 5, B 4 = 9\nentradas: s = 1 1 0\nCambia\n  s = 1 → Cambia / A ← B, B ← A\n  s = 0 → Cambia"),
    ("Control y circuito aparte", "registros: Q 4\nentradas: s = 1 1 0, dato 4 = 9\ncables:\n  lleno = Q[3] & Q[2] & Q[1] & Q[0]\nsiempre:\n  carga = 1 → Q ← dato\n  cuenta = 1 → Q ← Q + 1\nEspera\n  s = 0 → Espera\n  s = 1 → Sube / carga\nSube\n  lleno = 0 → Sube / cuenta\n  lleno = 1 → Fin\nFin / hecho\n  s = 1 → Fin\n  s = 0 → Espera"),
)

__all__ = ["Cycle", "Do", "E", "EXAMPLES", "Hardware", "MAX_CYCLES", "Path", "Plan", "Put", "Run", "State", "Test", "control", "expression", "feeds", "hardware", "read", "run", "shown", "value", "waves"]
