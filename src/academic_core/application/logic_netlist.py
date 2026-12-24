# SPDX-License-Identifier: MIT
"""Un circuito digital escrito, una señal por línea, para el motor con retardos (UI-11, cronogramas).

``Y = A·B + C'`` son puertas y ``Q = D(dato, CLK)`` un biestable: ``D``, ``T``, ``JK``, ``SR`` o ``LATCH`` (dato, habilitación). ``↓CLK`` es el
flanco de bajada; detrás pueden ir ``clr=…`` y ``pre=…`` (asíncronas, actúan cuando valen 1) e ``ini=1``. Lo que no se define es una entrada;
``entradas: DATO, B`` las nombra (hace falta si su nombre tiene varias letras seguidas) y les da orden.
Las señales pueden depender unas de otras en cualquier orden, también en lazo."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean import expr as B
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.errors import ValidationError

MAX_LINES, MAX_INPUTS, MAX_GATES = 32, 16, 400
_FFS = {"D": ("DFF", 1), "T": ("TFF", 1), "JK": ("JKFF", 2), "SR": ("SRFF", 2), "LATCH": ("DLATCH", 1)}
_FF = re.compile(r"(D|T|JK|SR|LATCH)\s*\((.*)\)\Z", re.I | re.S)
_WORD = re.compile(r"[A-Za-z_]+\d*")
_LINE = re.compile(r"\s*([A-Za-z_]\w{0,15})\s*=(?![=>])(.*)\Z", re.S)
#: Palabras que en un esquema son una señal, no letras que se multiplican.
_USUAL = {"CLK", "CK", "SCK", "EN", "CE", "OE", "CS", "RST", "RESET", "CLR", "PRE", "SET", "LD", "LOAD", "UP", "SEL", "WR", "RD", "RX", "TX", "MOSI", "MISO", "SDA", "SCL", "START", "STOP", "SI", "SO", "TC", "RCO", "BUSY", "REQ", "ACK"}
_KIND = {B.And: "AND", B.Or: "OR", B.Xor: "XOR", B.Nand: "NAND", B.Nor: "NOR", B.Xnor: "XNOR"}

_NEGATED = {"AND": "NAND", "OR": "NOR", "XOR": "XNOR", "NAND": "AND", "NOR": "OR", "XNOR": "XOR"}


@dataclass(frozen=True)
class Node:
    """Una operación, una señal (``VAR``, su nombre) o una constante (``CONST``). Los nombres del álgebra del motor son de una letra; aquí, no."""

    kind: str
    args: tuple = ()
    name: str = ""

    def names(self) -> list[str]:
        return [self.name] if self.kind == "VAR" else [x for a in self.args for x in a.names()]


@dataclass(frozen=True)
class Flip:
    """Un biestable: sus datos, su reloj (o habilitación) y lo que lo fuerza."""

    kind: str                                               # DFF, TFF, JKFF, SRFF o DLATCH
    data: tuple[Node, ...]
    clock: Node
    falling: bool = False
    clear: Node | None = None
    preset: Node | None = None
    start: str = "0"


@dataclass
class Net:
    inputs: tuple[str, ...]
    made: dict[str, Node | Flip]                      # en el orden en que se escribieron
    elements: dict = field(default_factory=dict)            # lo que lee `digital2.puente.desde_plano`
    wires: list = field(default_factory=list)
    taps: dict[str, str] = field(default_factory=dict)      # señal → elemento que la da
    pins: dict[str, tuple[tuple[str, ...], str]] = field(default_factory=dict)  # biestable → (elementos de sus datos, el de su reloj)
    texts: dict[str, str] = field(default_factory=dict)     # señal → lo que se escribió
    notes: tuple[str, ...] = ()

    @property
    def flips(self) -> dict[str, Flip]:
        return {k: v for k, v in self.made.items() if isinstance(v, Flip)}

    @property
    def clocks(self) -> tuple[str, ...]:
        """Las entradas que mueven algún biestable."""
        return tuple(dict.fromkeys(f.clock.name for f in self.flips.values() if f.kind != "DLATCH" and f.clock.kind == "VAR" and f.clock.name in self.inputs))

    @property
    def looped(self) -> bool:
        """Con memoria: hay biestables o una señal acaba dependiendo de sí misma."""
        if self.flips:
            return True
        after = {k: set(e.names()) & set(self.made) for k, e in self.made.items()}
        for k in after:
            seen, todo = set(), list(after[k])
            while todo:
                x = todo.pop()
                if x == k:
                    return True
                if x not in seen:
                    seen.add(x)
                    todo += after[x]
        return False


def _top(text: str) -> list[str]:
    """Los trozos separados por comas que no están dentro de un paréntesis."""
    out, depth, now = [], 0, ""
    for c in text:
        depth += (c in "([") - (c in ")]")
        if c == "," and depth == 0:
            out.append(now)
            now = ""
        else:
            now += c
    return [x.strip() for x in [*out, now]]


def _whole(body: str) -> bool:
    """¿El primer paréntesis se cierra al final? Si no, es una expresión que empieza por esa letra."""
    depth = 0
    for i, c in enumerate(body):
        depth += (c == "(") - (c == ")")
        if c == ")" and depth == 0:
            return i == len(body) - 1
    return False


class _Reader:
    def __init__(self, names: set[str]) -> None:
        self.names, self.split, self.seen = names, [], []

    def expr(self, text: str, line: int) -> Node:
        if not text.strip():
            raise ValidationError(f"Línea {line}: falta la expresión.")
        back: dict[str, str] = {}

        def swap(m: re.Match) -> str:
            word = m.group()
            letters = word.rstrip("0123456789")
            if letters.upper() in B.KEYWORDS and letters == word:
                return f" {word} "
            if not (len(letters) == 1 or word in self.names or word.upper() in _USUAL or letters.upper() in _USUAL or not letters.isupper()):
                self.split.append(word)
                cut = [*letters[:-1], letters[-1] + word[len(letters):]]
            else:
                cut = [word]
            self.seen += cut
            for w in cut:
                back.setdefault(w, f"z{len(back) + 1}")
            return f" {'·'.join(back[w] for w in cut)} "         # sin paréntesis: AB' es A·B', no (A·B)'

        try:
            found = parse_expr(_WORD.sub(swap, text))
        except ValidationError as exc:
            said = str(getattr(exc, "message", exc)).split(": ", 1)[-1]
            said = re.sub(r"\s*(\(posición \d+\)|en la posición \d+)", "", said)
            said = re.sub(r"z\d+", lambda m: next((w for w, z in back.items() if z == m.group()), m.group()), said)
            raise ValidationError(f"Línea {line}: {said}.") from None
        named = {z: w for w, z in back.items()}
        return _rename(found, named)

    def flip(self, kind: str, body: str, line: int) -> Flip:
        code, many = _FFS[kind.upper()]
        plain, extra = [], {}
        for part in _top(body):
            m = re.match(r"(clr|pre|ini)\s*=\s*(.*)\Z", part, re.I | re.S)
            if m:
                extra[m.group(1).lower()] = m.group(2)
            elif extra:
                raise ValidationError(f"Línea {line}: «clr», «pre» e «ini» van al final.")
            else:
                plain.append(part)
        if len(plain) != many + 1:
            how = {"D": "D(dato, CLK)", "T": "T(t, CLK)", "JK": "JK(j, k, CLK)", "SR": "SR(s, r, CLK)", "LATCH": "LATCH(dato, habilitación)"}[kind.upper()]
            raise ValidationError(f"Línea {line}: se escribe {how}.")
        clock = plain[-1]
        falling = clock.startswith("↓")
        if clock[:1] in "↑↓":
            clock = clock[1:]
        if code == "DLATCH" and falling:
            raise ValidationError(f"Línea {line}: un latch mira el nivel, no el flanco. Para que esté abierto a 0, niega la habilitación.")
        start = extra.get("ini", "0").strip().upper()
        if start not in ("0", "1", "X"):
            raise ValidationError(f"Línea {line}: «ini» es 0, 1 o X.")
        return Flip(code, tuple(self.expr(x, line) for x in plain[:-1]), self.expr(clock, line), falling, *(self.expr(extra[k], line) if k in extra else None for k in ("clr", "pre")), start)


def _rename(e: B.BoolExpr, names: dict[str, str]) -> Node:
    if isinstance(e, B.Var):
        return Node("VAR", name=names[e.name])
    if isinstance(e, B.Const):
        return Node("CONST", name=str(e.value))
    if isinstance(e, B.Not):
        inside = _rename(e.arg, names)
        if inside.kind in _NEGATED:                         # (A·B)' es una NAND, no una AND y un inversor
            return Node(_NEGATED[inside.kind], inside.args)
        return Node("NOT", (inside,))
    args = tuple(_rename(a, names) for a in e.args)
    if isinstance(e, B.Implies):
        return Node("OR", (Node("NOT", args[:1]), *args[1:]))
    return Node("XNOR" if isinstance(e, B.Iff) else _KIND[type(e)], args)


def _bare(text: str) -> list[str]:
    """Lo que entra solo en un pin de un biestable es una señal, aunque sean varias mayúsculas."""
    m = _FF.match(text.strip())
    if not m:
        return []
    return [p for p in (re.sub(r"\A(?:clr|pre)\s*=\s*", "", x, flags=re.I).strip("↑↓ '") for x in _top(m.group(2))) if re.fullmatch(r"[A-Za-z_]+\d*", p)]


def read(text: str) -> Net:
    rows: list[tuple[int, str, str]] = []
    declared: dict[str, int] = {}
    for n, raw in enumerate(re.split(r"[\n;]", text), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = _LINE.match(line)
        said = re.fullmatch(r"entradas?\s*:(.*)", line, re.I)
        if said:                                            # nombres de varias letras que no son productos
            for x in (x.strip() for x in said.group(1).split(",")):
                if not re.fullmatch(r"[A-Za-z_]+\d*", x) or len(x) > 16 or x.upper() in B.KEYWORDS:
                    raise ValidationError(f"Línea {n}: «{x}» no sirve de nombre. Usa letras y, al final, cifras.")
                declared[x] = n
            continue
        if m is None:
            raise ValidationError(f"Línea {n}: se escribe una señal por línea, como «Y = A·B» o «Q = D(A, CLK)».")
        rows.append((n, m.group(1), m.group(2).strip()))
    if not rows:
        raise ValidationError("Escribe al menos una señal, como «Y = A·B».")
    if len(rows) > MAX_LINES:
        raise ValidationError(f"Como mucho {MAX_LINES} señales.")
    names: set[str] = set()
    for n, name, _body in rows:
        if name.upper() in B.KEYWORDS:
            raise ValidationError(f"Línea {n}: «{name}» es una operación, no puede ser el nombre de una señal.")
        if re.fullmatch(r"[gk]_\d+", name):
            raise ValidationError(f"Línea {n}: «{name}» está reservado; usa otro nombre.")
        if name in names:
            raise ValidationError(f"Línea {n}: «{name}» ya está definida.")
        names.add(name)
    for x, n in declared.items():
        if x in names:
            raise ValidationError(f"Línea {n}: «{x}» no es una entrada: está definida.")
    reader = _Reader(names | set(declared) | {w for *_x, body in rows for w in _bare(body)})
    made: dict[str, Node | Flip] = {}
    for n, name, body in rows:
        m = _FF.match(body)
        if m and _whole(body[m.end(1):].strip()):
            if m.group(1).upper() in "DT" and len(_top(m.group(2))) == 1:
                raise ValidationError(f"Línea {n}: falta el reloj, como en «{m.group(1)}(A, CLK)». Si es un producto, escribe «{m.group(1)}·(…)».")
            made[name] = reader.flip(m.group(1), m.group(2), n)
        else:
            made[name] = reader.expr(body, n)
    inputs = sorted((x for x in dict.fromkeys(reader.seen) if x not in made), key=lambda x: list(declared).index(x) if x in declared else len(declared))
    if not inputs:
        raise ValidationError("No hay ninguna entrada que dibujar: todas las señales están definidas.")
    if len(inputs) > MAX_INPUTS:
        raise ValidationError(f"Como mucho {MAX_INPUTS} entradas; hay {len(inputs)}.")
    net = Net(tuple(inputs), made, texts={name: body for _n, name, body in rows}, notes=tuple(f"«{w}» se ha leído como {'·'.join(w)}. Si es una sola señal, escribe antes «entradas: {w}»." for w in dict.fromkeys(reader.split)))
    clocks = net.clocks
    net.inputs = (*clocks, *(x for x in inputs if x not in clocks))
    _Builder(net).build()
    return net


class _Builder:
    """De las expresiones a puertas de como mucho 8 entradas, sin repetir las que son iguales."""

    def __init__(self, net: Net) -> None:
        self.net, self.same, self.count = net, {}, 0

    def build(self) -> None:
        net = self.net
        for x in net.inputs:
            net.elements[x] = {"type": "INPUT", "mode": "const", "initial": "LOW"}
        for name, v in net.made.items():
            if isinstance(v, Flip):
                net.taps[name] = name
                net.elements[name] = {"type": v.kind, "flanco": "desc" if v.falling else "asc", "inicial": v.start if v.start == "X" else int(v.start)}
        for name in net.made:
            self._name(name, ())
        for name, f in net.flips.items():
            data, clock = tuple(self._net(x) for x in f.data), self._net(f.clock)
            pins = [*data, clock]
            if f.clear is not None or f.preset is not None:
                net.elements[name]["asincronas"] = True     # en el motor actúan a 0
                pins += [self._net(Node("NOT", (x,))) if x is not None else self._net(Node("CONST", name="1")) for x in (f.preset, f.clear)]
            net.wires += [(s, name, p) for p, s in enumerate(pins)]
            net.pins[name] = (data, clock)

    def _name(self, name: str, above: tuple[str, ...]) -> str:
        """El elemento que da esa señal; «Y = A» no es una puerta, es otro nombre."""
        net = self.net
        if name in net.inputs:
            return name
        if name in net.taps:
            return net.taps[name]
        e = net.made[name]
        if e.kind in ("VAR", "CONST"):
            if name in above:
                raise ValidationError(f"«{name}» se define solo con otras señales que dependen de ella: nadie le da un valor.")
            net.taps[name] = self._name(e.name, (*above, name)) if e.kind == "VAR" else self._net(e)
            return net.taps[name]
        net.taps[name] = name
        self._gate(e, name)
        return name

    def _net(self, e: Node) -> str:
        if e.kind == "VAR":
            return self._name(e.name, ())
        if e.kind == "CONST":
            self.net.elements[f"k_{e.name}"] = {"type": f"CONST{e.name}"}
            return f"k_{e.name}"
        if e.kind == "NOT" and e.args[0].kind == "NOT":
            return self._net(e.args[0].args[0])
        if e not in self.same:
            self.count += 1
            if self.count > MAX_GATES:
                raise ValidationError(f"Son más de {MAX_GATES} puertas.")
            self.same[e] = f"g_{self.count}"
            self._gate(e, self.same[e])
        return self.same[e]

    def _gate(self, e: Node, name: str) -> None:
        args = list(e.args)
        self.net.elements[name] = {"type": e.kind, "n": 0}  # antes de seguir: puede haber un lazo
        while len(args) > 8:
            args = [Node({"NAND": "AND", "NOR": "OR", "XNOR": "XOR"}.get(e.kind, e.kind), tuple(args[:8])), *args[8:]]
        self.net.elements[name]["n"] = len(args)
        self.net.wires += [(self._net(a), name, p) for p, a in enumerate(args)]


__all__ = ["MAX_INPUTS", "MAX_LINES", "Flip", "Net", "Node", "read"]
