# SPDX-License-Identifier: MIT
"""Segmentación en cinco etapas (UI-11): el programa se ejecuta y cada instrucción se coloca en su ciclo, con sus esperas y su porqué.

IF busca, ID lee los registros, EX opera, MEM va a la memoria y WB escribe el registro. El motor (``test_consumo_pipe.analizar_pipeline``)
solo reparte retardos entre etapas; el orden de las instrucciones es de aquí."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from decimal import Decimal

from academic_core.errors import ValidationError

MAX_LINES, MAX_RUN = 64, 2000
STAGES = ("IF", "ID", "EX", "MEM", "WB")
WHERE = (("ID", "ID"), ("EX", "EX"), ("MEM", "MEM"))
GUESS = (("wait", "Esperar a saberlo"), ("no", "Seguir como si no saltara"), ("yes", "Suponer que salta"), ("slot", "Hueco de retardo"))

_ALU3 = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b, "slt": lambda a, b: int(a < b), "mul": lambda a, b: a * b, "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: (a % 2**32) >> (b & 31)}
_ALIKE = {"addu": "add", "daddu": "add", "dadd": "add", "subu": "sub", "dsub": "sub", "dsubu": "sub", "addiu": "addi", "daddi": "addi", "daddiu": "addi", "ld": "lw", "sd": "sw", "jal": "", "jr": ""}
_TEST = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b, "beqz": lambda a, _b: a == 0, "bnez": lambda a, _b: a != 0, "blt": lambda a, b: a < b, "bge": lambda a, b: a >= b}


@dataclass(frozen=True)
class Code:
    """Una instrucción: lo que lee, dónde escribe y cómo se escribió."""

    name: str
    text: str
    line: int
    to: str = ""                                            # registro que escribe
    reads: tuple[str, ...] = ()                             # los que lee, en orden; en sw, primero el dato
    imm: int = 0
    jump: int = -1                                          # instrucción a la que salta

    @property
    def branch(self) -> bool:
        return self.name in _TEST


@dataclass(frozen=True)
class Program:
    code: tuple[Code, ...]
    regs: dict[str, int] = field(default_factory=dict)      # los que no empiezan en 0
    cells: dict[int, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Machine:
    forward: bool = True                                    # los resultados se adelantan
    same: bool = True                                       # un registro se escribe y se lee en el mismo ciclo
    where: str = "EX"                                       # etapa en que se sabe si un salto condicional salta
    guess: str = "no"
    late: bool = True                                       # el dato de un sw se puede adelantar hasta MEM


@dataclass(frozen=True)
class Wait:
    cycles: int
    reg: str                                                # "" si es por un salto
    of: int                                                 # quién lo produce, o el salto


@dataclass(frozen=True)
class Move:
    """Un dato que se adelanta."""

    reg: str
    of: int
    out: str                                                # registro entre etapas del que sale
    into: str                                               # etapa que lo usa


@dataclass(frozen=True)
class Row:
    at: int                                                 # instrucción del programa
    fetch: int
    read: int                                               # ciclo en ID; las demás etapas van seguidas
    taken: bool = False
    waits: tuple[Wait, ...] = ()
    moves: tuple[Move, ...] = ()

    @property
    def last(self) -> int:
        return self.read + 3

    def stage(self, cycle: int) -> str:
        if not self.fetch <= cycle <= self.last:
            return ""
        return "IF" if cycle == self.fetch else "·" if cycle < self.read else STAGES[cycle - self.read + 1]


@dataclass(frozen=True)
class Lost:
    """Una que se busca de más y se anula."""

    at: int
    after: int                                              # el salto que la anula
    fetch: int
    last: int                                               # ciclo en que se anula

    def stage(self, cycle: int) -> str:
        return "IF" if cycle == self.fetch else "×" if cycle == self.last else "…" if self.fetch < cycle < self.last else ""


@dataclass(frozen=True)
class Run:
    rows: tuple[Row, ...]                                   # las que acaban, en orden
    lost: tuple[Lost, ...]
    regs: dict[str, int]
    cells: dict[int, int]

    @property
    def cycles(self) -> int:
        return self.rows[-1].last

    @property
    def data(self) -> int:
        """Ciclos perdidos por esperar un dato."""
        return sum(w.cycles for r in self.rows for w in r.waits if w.reg)

    @property
    def control(self) -> int:
        """Y por los saltos."""
        return sum(w.cycles for r in self.rows for w in r.waits if not w.reg)

    @property
    def cpi(self) -> Decimal:
        return Decimal(self.cycles) / len(self.rows)


# -- leer el programa --------------------------------------------------------------------------
def _reg(text: str, where: str) -> str:
    t = text.strip().lower().lstrip("$")
    if t in ("0", "r0", "x0", "zero"):
        return "0"
    if not re.fullmatch(r"[a-z]{1,2}\d{1,2}|\d{1,2}|sp|ra|gp|fp|at", t):
        raise ValidationError(f"{where}: ahí va un registro, como $t0, R1 o x5, y pone «{text.strip()[:16]}».")
    return "r" + t if t.isdigit() else t


def _int(text: str, where: str) -> int:
    t = text.strip().lower().replace("−", "-").replace("–", "-")
    if not re.fullmatch(r"-?(0x[0-9a-f]{1,8}|\d{1,10})", t):
        raise ValidationError(f"{where}: «{text.strip()[:16]}» no es un número.")
    return int(t, 0) if "x" in t else int(t)


def read(text: str) -> Program:
    found: list[tuple[int, str]] = []
    labels: dict[str, int] = {}
    regs: dict[str, int] = {}
    cells: dict[int, int] = {}
    for k, raw in enumerate(text.splitlines(), 1):
        line, where = re.split(r";|#|//", raw)[0].strip(), f"Línea {k}"
        if m := re.fullmatch(r"M\s*\[([^\]]*)\]\s*=(.*)", line, re.I):
            at = _int(m[1], where)
            for i, x in enumerate(x for x in re.split(r"[\s,]+", m[2].strip()) if x):
                cells[at + 4 * i] = _int(x, where)
            continue
        if m := re.fullmatch(r"([^\s:=]+)\s*=\s*(\S+)", line):
            r = _reg(m[1], where)
            if r == "0":
                raise ValidationError(f"{where}: el registro 0 siempre vale 0.")
            regs[r] = _int(m[2], where)
            continue
        while ":" in line:
            name, _c, line = (x.strip() for x in line.partition(":"))
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                raise ValidationError(f"{where}: «{name[:16]}» no vale como etiqueta.")
            if name in labels:
                raise ValidationError(f"{where}: la etiqueta {name} ya está puesta.")
            labels[name] = len(found)
        if line:
            found.append((k, line))
    if not found:
        raise ValidationError("Escribe alguna instrucción. Por ejemplo: add $t0, $t1, $t2.")
    if len(found) > MAX_LINES:
        raise ValidationError(f"Caben {MAX_LINES} instrucciones.")
    return Program(tuple(_one(k, line, labels, len(found)) for k, line in found), regs, cells)


_SHOWN = {"lw": "lw $t0, 4($t1)", "sw": "sw $t0, 4($t1)", "addi": "addi $t0, $t1, 5", "j": "j etiqueta", "li": "li $t0, 5", "nop": "nop", "halt": "halt"}


def _one(k: int, line: str, labels: dict[str, int], size: int) -> Code:
    where = f"Línea {k}"
    said = re.sub(r"\s+", " ", line)
    word, _s, rest = said.partition(" ")
    name = word.lower().removesuffix(".d")
    name = _ALIKE.get(name, name)
    ops = [x.strip() for x in rest.split(",")] if rest.strip() else []
    shown = _SHOWN.get(name) or (f"{name} $t0, $t1, $t2" if name in _ALU3 else f"{name} $t0, etiqueta" if name.endswith("z") else f"{name} $t0, $t1, etiqueta")

    def need(n: int) -> None:
        if len(ops) != n or not all(ops):
            raise ValidationError(f"{where}: se escribe {shown}.")

    def label(x: str) -> int:
        if x not in labels:
            raise ValidationError(f"{where}: no está la etiqueta {x[:16]}.")
        return labels[x]
    if name in ("nop", "halt"):
        need(0)
        return Code("nop", said, k, jump=size if name == "halt" else -1) if name == "nop" else Code("j", said, k, jump=size)
    if name == "j":
        need(1)
        return Code(name, said, k, jump=label(ops[0]))
    if name in ("lw", "sw"):
        need(2)
        m = re.fullmatch(r"(-?\w*)\s*\(\s*([^)]+?)\s*\)", ops[1].replace("−", "-"))
        if m is None:
            raise ValidationError(f"{where}: se escribe {shown}.")
        base, off, r = _reg(m[2], where), _int(m[1], where) if m[1] else 0, _reg(ops[0], where)
        return Code(name, said, k, r, (base,), off) if name == "lw" else Code(name, said, k, "", (r, base), off)
    if name == "li":
        need(2)
        return Code("addi", said, k, _reg(ops[0], where), (), _int(ops[1], where))
    if name in _TEST:
        n = 2 if name.endswith("z") else 3
        need(n)
        return Code(name, said, k, "", tuple(_reg(x, where) for x in ops[:-1]), jump=label(ops[-1]))
    if name in _ALU3 or name.endswith("i") and name[:-1] in _ALU3:
        need(3)
        if name not in _ALU3 or re.fullmatch(r"-?(0x[0-9a-f]+|\d+)", ops[2].lower().replace("−", "-").replace("–", "-")):
            base = name if name in _ALU3 else name[:-1]
            return Code(base + "i", said, k, _reg(ops[0], where), (_reg(ops[1], where),), _int(ops[2], where))
        return Code(name, said, k, _reg(ops[0], where), (_reg(ops[1], where), _reg(ops[2], where)))
    raise ValidationError(f"{where}: no está la instrucción {word[:16]}. Hay {', '.join([*_ALU3, 'addi', 'li', 'lw', 'sw', *_TEST, 'j', 'nop', 'halt'])}.")


# -- ejecutar ------------------------------------------------------------------------------------
def _wrap(v: int) -> int:
    return (v + 2**31) % 2**32 - 2**31


def follow(p: Program, slot: bool = False) -> tuple[list[tuple[int, bool]], dict[str, int], dict[int, int]]:
    """El orden en que se ejecuta: (instrucción, si salta). Con ``slot``, la que va detrás de un salto se ejecuta siempre."""
    regs, cells = dict(p.regs), dict(p.cells)
    out: list[tuple[int, bool]] = []
    pc, later = 0, -1                                       # later: adónde ir después del hueco
    while pc < len(p.code):
        if len(out) >= MAX_RUN:
            raise ValidationError(f"Pasa de {MAX_RUN} instrucciones. ¿Acaba el bucle? Los registros empiezan en 0 si no se dice otra cosa, como R4 = 3.")
        c = p.code[pc]
        v = [regs.get(r, 0) for r in c.reads]
        taken = c.name == "j" or c.branch and _TEST[c.name](v[0], v[1] if len(v) > 1 else 0)
        if (c.branch or c.name == "j") and later >= 0:
            raise ValidationError(f"Línea {c.line}: en el hueco de otro salto no puede ir un salto.")
        got = None
        if c.name == "lw":
            got = cells.get(v[0] + c.imm, 0)
        elif c.name == "sw":
            cells[v[1] + c.imm] = v[0]
        elif c.to:
            got = _wrap(_ALU3[c.name](*v) if c.name in _ALU3 else _ALU3[c.name[:-1]](v[0] if v else 0, c.imm))
        if c.to and c.to != "0":
            regs[c.to] = got
        out.append((pc, taken))
        nxt = pc + 1
        if later >= 0:
            nxt, later = later, -1
        elif taken:
            nxt, later = (pc + 1, c.jump) if slot else (c.jump, -1)
            if slot and pc + 1 >= len(p.code):
                nxt, later = c.jump, -1
        pc = nxt
    return out, regs, cells


def run(p: Program, m: Machine) -> Run:
    """Coloca cada instrucción: en ID en cuanto puede, y las demás etapas seguidas."""
    order, regs, cells = follow(p, m.guess == "slot")
    writer: dict[str, int] = {}                             # quién escribió cada registro
    gate: dict[int, tuple[int, int]] = {}                   # no se busca antes de ese ciclo, por ese salto
    rows: list[Row] = []
    lost: list[Lost] = []
    for i, (pc, taken) in enumerate(order):
        c = p.code[pc]
        soon = rows[-1].read if rows else 1
        fetch, by = max((soon, -1), gate.get(i, (0, -1)))
        waits = [Wait(fetch - soon, "", by)] if fetch > soon else []
        d, cause, uses = fetch + 1, None, []
        for n, r in enumerate(c.reads):
            if r not in writer:
                continue
            of = writer[r]
            made = rows[of]
            use = 0 if c.branch and m.where == "ID" else 2 if c.name == "sw" and n == 0 and m.late else 1      # etapas después de ID
            if m.forward:
                least = made.read + (3 if p.code[made.at].name == "lw" else 2) - use
            else:
                least = made.last + (not m.same)
            if least > d:
                d, cause = least, (r, of)
            uses.append((r, of, use))
        if cause:
            waits.append(Wait(d - fetch - 1, *cause))
        moves = []
        for r, of, use in dict.fromkeys(uses):
            if m.forward and rows[of].last > d:             # al leer los registros aún no estaba
                when = min(d + use, rows[of].last)
                moves.append(Move(r, of, "MEM/WB" if when == rows[of].last else "EX/MEM", STAGES[1 + when - d]))
        rows.append(Row(pc, fetch, d, taken, tuple(waits), tuple(moves)))
        if c.to and c.to != "0":
            writer[c.to] = i
        if not (c.branch or c.name == "j"):
            continue
        known = d + (0 if c.name == "j" else {"ID": 0, "EX": 1, "MEM": 2}[m.where])
        spare = m.guess == "slot" and pc + 1 < len(p.code)  # la siguiente vale siempre
        if m.guess == "wait":
            gate[i + 1] = known + 1, i
        elif taken:
            sure = d if m.guess == "yes" else known         # adónde salta se sabe al acabar ID
            gate[i + 1 + spare] = sure + 1, i
            lost += [(pc + 1 + spare + k, i, k + spare, sure + 1) for k in range(sure + 1 - d - spare)]
        elif m.guess == "yes" and known > d:
            gate[i + 1] = known + 1, i
            lost += [(pc + 1, i, 0, known + 1)] + [(c.jump + k, i, k + 1, known + 1) for k in range(known - d)]
    # lo que se busca de más: a partir del ciclo en que el salto está en ID
    shed = tuple(Lost(at, of, rows[of].read + k, last) for at, of, k, last in lost if at < len(p.code) and rows[of].read + k < last)
    return Run(tuple(rows), shed, regs, cells)


# -- lo que se saca de ahí ----------------------------------------------------------------------
@dataclass(frozen=True)
class Need:
    kind: str                                               # RAW, WAR o WAW
    reg: str
    first: int
    then: int


def depends(p: Program) -> tuple[Need, ...]:
    """Las dependencias entre las instrucciones tal como están escritas, sin contar las de una vuelta con la siguiente."""
    out = []
    wrote: dict[str, int] = {}
    seen: dict[str, list[int]] = {}
    for i, c in enumerate(p.code):
        for r in dict.fromkeys(c.reads):
            if r in wrote:
                out.append(Need("RAW", r, wrote[r], i))
            seen.setdefault(r, []).append(i)
        if c.to and c.to != "0":
            out += [Need("WAR", c.to, k, i) for k in seen.get(c.to, []) if k != i]
            if c.to in wrote:
                out.append(Need("WAW", c.to, wrote[c.to], i))
            wrote[c.to], seen[c.to] = i, []
    return tuple(n for n in out if n.reg != "0")


def lap(p: Program, r: Run) -> tuple[int, int] | None:
    """(ciclos, instrucciones) de una vuelta del bucle que más se repite, cuando ya son todas iguales."""
    heads = [c.jump for c in p.code if 0 <= c.jump < len(p.code) and any(p.code[x.at] is c and x.taken for x in r.rows)]
    best = max(heads, key=lambda h: sum(x.at == h for x in r.rows), default=None)
    if best is None:
        return None
    at = [i for i, x in enumerate(r.rows) if x.at == best]
    if len(at) < 3:
        return None if len(at) < 2 else (r.rows[at[1]].fetch - r.rows[at[0]].fetch, at[1] - at[0])
    laps = {(r.rows[b].fetch - r.rows[a].fetch, b - a) for a, b in zip(at[1:], at[2:])}
    return laps.pop() if len(laps) == 1 else None


def others(p: Program, m: Machine) -> list[tuple[str, Machine, Run]]:
    """El mismo programa en otros procesadores. El hueco de retardo cambia lo que hace el programa, así que no se mezcla con los demás."""
    keep = m.guess if m.guess == "slot" else "no"
    rows = [("Sin adelantar", replace(m, forward=False, same=False, where="EX", guess=keep)), ("Sin adelantar, escribe y lee a la vez", replace(m, forward=False, same=True, where="EX", guess=keep)), ("Adelantando", replace(m, forward=True, where="EX", guess=keep)),
            ("Adelantando, saltos en ID", replace(m, forward=True, where="ID", guess=keep))]
    return [(n, x, run(p, x)) for n, x in rows]


@dataclass(frozen=True)
class Mix:
    """Un procesador visto de media: lo que pierde una instrucción cualquiera."""

    data: Decimal = Decimal(0)                              # ciclos de espera por instrucción
    branch: Decimal = Decimal(20)                           # % de saltos condicionales
    wrong: Decimal = Decimal(5)                             # % de ellos que cuestan
    cost: Decimal = Decimal(2)                              # ciclos
    jump: Decimal = Decimal(0)                              # % de saltos sin condición
    jumped: Decimal = Decimal(1)
    clock: Decimal = Decimal(1)                             # ns


def mean(x: Mix) -> Decimal:
    if any(v < 0 for v in (x.data, x.branch, x.wrong, x.cost, x.jump, x.jumped)) or x.clock <= 0:
        raise ValidationError("Los ciclos y los porcentajes no pueden ser negativos, y el reloj tiene que ser mayor que 0.")
    if x.branch + x.jump > 100 or x.wrong > 100:
        raise ValidationError("Los porcentajes no pueden pasar de 100.")
    return 1 + x.data + x.branch / 100 * x.wrong / 100 * x.cost + x.jump / 100 * x.jumped


EXAMPLES = (
    ("Usar lo que se acaba de cargar", "M[100] = 7\nli $t1, 100\nlw $t0, 0($t1)\nadd $t2, $t0, $t0\nsub $t3, $t2, $t0\nsw $t3, 4($t1)"),
    ("Un bucle", "R4 = 3\nM[0] = 10, 20, 30\nbucle: lw R1, 0(R2)\n addi R1, R1, 1\n sw R1, 0(R2)\n addi R2, R2, 4\n addi R4, R4, -1\n bne R4, R0, bucle"),
    ("Sin riesgos", "add $t0, $s0, $s1\nadd $t1, $s2, $s3\nadd $t2, $s4, $s5\nadd $t3, $s6, $s7"),
    ("Un salto", "li $t0, 1\nbeq $t0, $0, no\naddi $t1, $0, 5\nj fin\nno: addi $t1, $0, 9\nfin: add $t2, $t1, $t1"),
)

__all__ = ["Code", "EXAMPLES", "GUESS", "Lost", "MAX_RUN", "Machine", "Mix", "Move", "Need", "Program", "Row", "Run", "STAGES", "WHERE", "Wait", "depends", "follow", "lap", "mean", "others", "read", "run"]
