# SPDX-License-Identifier: MIT
"""Un circuito CMOS escrito, una señal por línea, y lo que se pregunta de él: qué hace, cuánto tarda y cuánto gasta (UI-11, transistores).

``Y = (A·B + C)'`` es una puerta: su red NMOS es lo que está negado y la PMOS, la dual. ``F = N(…) P(…)`` da las dos redes por
separado, con las señales que llegan a las puertas de sus transistores (· en serie, + en paralelo). ``PASO(entrada, CLK)`` es un NMOS de
paso, ``PASOP`` un PMOS y ``TG`` una puerta de transmisión. Detrás, entre corchetes, las medidas y la carga: ``[WN=2 WP=6 C=5p]``.

Los cálculos son de ``domain.digital.redes_cmos``."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from fractions import Fraction

from academic_core.application.circuit_rig import RigError
from academic_core.application.circuit_rig import number as _number
from academic_core.application.circuit_tools import quantity
from academic_core.application.logic_netlist import Node, _Reader, _top
from academic_core.domain.digital import redes_cmos as R
from academic_core.domain.digital.boolean.expr import KEYWORDS
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.errors import ValidationError

MAX_LINES, MAX_INPUTS, MAX_TRANSISTORS = 24, 6, 200
WORST_INPUTS = 5                                            # el peor caso mira todas las parejas: 1024 con 5 entradas

#: Lo que se pide de la tecnología: (clave, rótulo, unidad, valor al empezar)
DATA = (("vdd", "V_DD", "V", "5"), ("rsn", "R_cuadro NMOS", "Ω", "10k"), ("rsp", "R_cuadro PMOS", "Ω", "20k"), ("cox", "C_ox", "F/µm²", "2f"),
        ("wn", "W_N", "µm", "2"), ("ln", "L_N", "µm", "1"), ("wp", "W_P", "µm", "2"), ("lp", "L_P", "µm", "1"))

#: Los del tema de transistores de cualquier curso; (nombre, circuito, qué mirar)
EXAMPLES = (
    ("Inversor", "F = A' [C=50f]", "La puerta más pequeña: un NMOS que baja la salida y un PMOS que la sube."),
    ("NAND", "F = (A·B)' [C=50f]", "Dos NMOS en serie y dos PMOS en paralelo: baja despacio y sube deprisa."),
    ("NOR", "F = (A + B)' [C=50f]", "Al revés que la NAND. Los PMOS en serie la hacen lenta al subir."),
    ("AOI21", "F = (C + A·B)' [C=50f]", "Una sola puerta hace tres operaciones. El retardo depende de qué transistores conducen."),
    ("XOR", "X = (A + B)'\nF = (A·B + X)' [C=50f]", "Con una NOR delante salen 10 transistores en vez de 12."),
    ("Multiplexor", "nS = S'\nF = (nS·A' + S·B')' [C=50f]", "S elige qué entrada pasa: A con S = 0 y B con S = 1."),
    ("Tres estados", "nA = A'\nnE = E'\nF = N(nA·E) P(nA·nE) [C=50f]", "Con E = 0 no conduce ninguna red: la salida queda en alta impedancia (Z)."),
    ("Latch dinámico", "a = PASO(D, CLK)\nb = a'\nQ = b'", "Con CLK = 0 nadie mueve «a»: guarda su carga, y Q recuerda el dato."),
    ("Anillo", "V1 = (EN·V3)'\nV2 = V1'\nV3 = V2'", "Tres inversiones en lazo. Con EN = 1 un cambio da vueltas sin parar: oscila, y su periodo está en Retardos."),
)

_LINE = re.compile(r"([A-Za-z_]+\d*)\s*=\s*([^\[\]]*?)\s*(?:\[([^\[\]]*)\])?\Z", re.S)
_PASS = re.compile(r"(PASO|PASOP|TG)\s*\((.*)\)\Z", re.I | re.S)
_NETS = re.compile(r"N\s*\((.*)\)\s*,?\s*P\s*\((.*)\)\Z", re.S)
_SIZES = {"WN": "wn", "LN": "ln", "WP": "wp", "LP": "lp"}


def number(text: str, what: str, *, zero: bool = False) -> Fraction:
    try:
        v = Fraction(_number(re.sub(r"\s*(F/)?[µμu]m²?\s*\Z", "", str(text)), what))
    except RigError as exc:
        raise ValidationError(str(exc)) from None
    if v < 0 or v == 0 and not zero:
        raise ValidationError(f"{what} tiene que ser mayor que cero.")
    return v


@dataclass(frozen=True)
class Written:
    circuit: R.Circuito
    outs: tuple[str, ...]                                   # lo que nadie más usa; si no hay, la última señal
    lines: tuple[str, ...]                                  # las señales que se han escrito, en orden
    loads: dict = field(default_factory=dict)
    notes: tuple[str, ...] = ()


# --------------------------------------------------------------------------- leer

class _Maker:
    """De las expresiones a etapas; lo negado que no está escrito se hace con un inversor (o una puerta) aparte."""

    def __init__(self, made: dict[str, Node], taken: set[str]) -> None:
        self.stages: list[R.Etapa | R.Paso] = []
        self.taken = taken
        self.inverse = {e.args[0].name: k for k, e in made.items() if isinstance(e, Node) and e.kind == "NOT" and e.args[0].kind == "VAR"}
        self.same: dict[Node, str] = {}

    def gate(self, name: str, e: Node, sizes: tuple = ()) -> None:
        kind = e.kind
        if kind == "NOT":
            down = self.net(e.args[0])
        elif kind in ("NAND", "NOR"):
            down = self.net(Node("AND" if kind == "NAND" else "OR", e.args))
        elif kind == "XOR":
            down = self.net(_xor(e.args, even=True))
        elif kind == "XNOR":
            down = self.net(_xor(e.args, even=False))
        else:
            down = ("g", self.opposite(e, name))            # sin negar: la etapa que da lo contrario y un inversor
        self.stages.append(R.Etapa(name, down, R.dual(down), sizes))

    def net(self, e: Node) -> R.Red:
        if e.kind == "VAR":
            return ("g", e.name)
        if e.kind == "CONST":
            raise ValidationError("Una constante no necesita transistores: une la salida a la alimentación o a masa.")
        if e.kind in ("AND", "OR"):
            return R.plana(("s" if e.kind == "AND" else "p", tuple(self.net(a) for a in e.args)))
        if e.kind in ("XOR", "XNOR"):
            return self.net(_xor(e.args, even=e.kind == "XNOR"))
        return ("g", self.opposite(e.args[0] if e.kind == "NOT" else Node("AND" if e.kind == "NAND" else "OR", e.args)))

    def opposite(self, e: Node, near: str = "") -> str:
        """La señal que vale lo contrario de ``e``."""
        if e.kind == "VAR" and e.name in self.inverse and self.inverse[e.name] != near:
            return self.inverse[e.name]
        if e not in self.same:
            name = e.name + "'" if e.kind == "VAR" else near + "'" if near and near + "'" not in self.taken else next(f"x{k}" for k in range(1, 999) if f"x{k}" not in self.taken)
            self.taken.add(name)
            self.same[e] = name
            down = self.net(e)
            self.stages.append(R.Etapa(name, down, R.dual(down)))
        return self.same[e]


def _xor(args: tuple[Node, ...], *, even: bool) -> Node:
    """La paridad de ``args`` como suma de productos: ``even``, cuando hay un número par de unos."""
    a, rest = args[0], args[1:]
    if not rest:
        return Node("NOT", (a,)) if even else a
    odd, pair = (_xor(rest, even=x) for x in (False, True))
    return Node("OR", (Node("AND", (a, odd if even else pair)), Node("AND", (_not(a), pair if even else odd))))


def _not(e: Node) -> Node:
    return e.args[0] if e.kind == "NOT" else Node("NOT", (e,))


def _names(e) -> list[str]:
    return e.names() if isinstance(e, Node) else [x for part in e[1:] for x in (part.names() if isinstance(part, Node) else [part])]


def read(text: str) -> Written:
    rows, declared = [], []
    for n, raw in enumerate(re.split(r"[\n;]", text), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        said = re.fullmatch(r"entradas?\s*:(.*)", line, re.I)
        if said:
            for x in (x.strip() for x in said.group(1).split(",")):
                if not re.fullmatch(r"[A-Za-z_]+\d*", x) or x.upper() in KEYWORDS:
                    raise ValidationError(f"Línea {n}: «{x}» no sirve de nombre. Usa letras y, al final, cifras.")
                declared.append(x)
            continue
        m = _LINE.match(line)
        if m is None:
            raise ValidationError(f"Línea {n}: se escribe una señal por línea, como «Y = (A·B + C)'».")
        rows.append((n, m[1], m[2].strip(), m[3] or ""))
    if not rows:
        raise ValidationError("Escribe al menos una puerta, como «F = (A·B + C)'».")
    if len(rows) > MAX_LINES:
        raise ValidationError(f"Como mucho {MAX_LINES} líneas.")
    names: set[str] = set()
    for n, name, _b, _o in rows:
        if name.upper() in KEYWORDS:
            raise ValidationError(f"Línea {n}: «{name}» es una operación, no puede ser el nombre de una señal.")
        if name in names:
            raise ValidationError(f"Línea {n}: «{name}» ya está definida.")
        names.add(name)
    if both := names & set(declared):
        raise ValidationError(f"«{min(both)}» no es una entrada: está definida.")
    passed = {x.strip("' ") for _n, _k, body, _o in rows if (m := _PASS.match(body)) for x in _top(m[2])}
    reader = _Reader(names | set(declared) | {x for x in passed if re.fullmatch(r"[A-Za-z_]+\d*", x)})
    made: dict[str, object] = {}
    sizes: dict[str, tuple] = {}
    loads: dict[str, Fraction] = {}
    for n, name, body, options in rows:
        sizes[name], loads[name] = _options(options, n, name)
        made[name] = _body(reader, body, n)
    used = {x for e in made.values() for x in _names(e)}
    inputs = tuple(dict.fromkeys([x for x in declared if x in used] + [x for x in reader.seen if x not in made]))
    if len(inputs) > MAX_INPUTS:
        raise ValidationError(f"Como mucho {MAX_INPUTS} entradas; hay {len(inputs)}.")
    maker = _Maker(made, names | set(inputs))
    for name, e in made.items():
        if isinstance(e, Node):
            maker.gate(name, e, sizes[name])
        elif e[0] == "nets":
            maker.stages.append(R.Etapa(name, maker.net(e[1]), maker.net(e[2]), sizes[name]))
        else:
            source, gate = (maker.net(x)[1] for x in e[1:])
            maker.stages.append(R.Paso(name, source, gate, e[0], maker.opposite(Node("VAR", name=gate)) if e[0] == "t" else "", sizes[name]))
    circuit = R.Circuito(inputs, tuple(maker.stages))
    if circuit.transistores > MAX_TRANSISTORS:
        raise ValidationError(f"Son {circuit.transistores} transistores; como mucho {MAX_TRANSISTORS}.")
    outs = tuple(k for k in made if k not in used) or (rows[-1][1],)
    notes = [f"«{w}» se ha leído como {'·'.join(w)}. Si es una sola señal, escribe antes «entradas: {w}»." for w in dict.fromkeys(reader.split)]
    plain = [k for k, e in made.items() if isinstance(e, Node) and e.kind in ("AND", "OR", "VAR")]
    if plain:
        notes.append(f"Una puerta CMOS siempre niega: para {', '.join(plain)} se hace primero lo contrario y luego se invierte.")
    return Written(circuit, outs, tuple(made), {k: v for k, v in loads.items() if v}, tuple(notes))


def _options(text: str, line: int, name: str) -> tuple[tuple, Fraction]:
    sizes, load = {}, Fraction(0)
    for word in re.findall(r"[^\s,=]+\s*=\s*[^=]*?(?=[\s,]+[^\s,=]+\s*=|\s*\Z)", text) or ([text] if text.strip() else []):
        key, _eq, value = (x.strip() for x in word.partition("="))
        key = key.upper().replace("_", "")
        if key == "C":
            load = number(value, f"La carga de {name}", zero=True)
        elif key in _SIZES:
            sizes[_SIZES[key]] = number(value, f"{key[0]}_{key[1]} de {name}")
        else:
            raise ValidationError(f"Línea {line}: entre corchetes van WN, LN, WP, LP y la carga C, como «[WN=2 WP=6 C=5p]».")
    return tuple(sizes.items()), load


def _body(reader: _Reader, body: str, line: int):
    if m := _PASS.match(body):
        kind = {"PASO": "n", "PASOP": "p", "TG": "t"}[m[1].upper()]
        parts = _top(m[2])
        if len(parts) != 2:
            raise ValidationError(f"Línea {line}: se escribe {m[1].upper()}(entrada, señal que lo abre).")
        found = tuple(reader.expr(x, line) for x in parts)
        if any(e.kind != "VAR" and not (e.kind == "NOT" and e.args[0].kind == "VAR") for e in found):
            raise ValidationError(f"Línea {line}: un transistor de paso lleva una señal, no una expresión. Dale antes un nombre.")
        return (kind, *found)
    if m := _NETS.match(body):
        found = tuple(reader.expr(x, line) for x in m.groups())
        for e in found:
            _only_nets(e, line)
        return ("nets", *found)
    return reader.expr(body, line)


def _only_nets(e: Node, line: int) -> None:
    if e.kind in ("AND", "OR"):
        for a in e.args:
            _only_nets(a, line)
    elif e.kind != "VAR" and not (e.kind == "NOT" and e.args[0].kind == "VAR"):
        raise ValidationError(f"Línea {line}: dentro de N(…) y P(…) solo van señales, · (en serie) y + (en paralelo).")


def said(r: R.Red, inside: bool = False) -> str:
    """Una red como se escribe: · en serie y + en paralelo."""
    if r[0] == "g":
        return r[1]
    text = ("·" if r[0] == "s" else " + ").join(said(x, r[0] == "s") for x in r[1])
    return f"({text})" if inside and r[0] == "p" else text


def network(text: str, circuit: R.Circuito) -> R.Red:
    """Una red escrita a mano con las señales de un circuito que ya está."""
    known = {*circuit.entradas, *circuit.nodos}
    reader = _Reader(known)
    e = reader.expr(text, 1)
    _only_nets(e, 1)
    made: list[str] = []

    def net(x: Node) -> R.Red:
        if x.kind in ("AND", "OR"):
            return R.plana(("s" if x.kind == "AND" else "p", tuple(net(a) for a in x.args)))
        name = x.name if x.kind == "VAR" else next((s.salida for s in circuit.elementos if isinstance(s, R.Etapa) and s.nmos == ("g", x.args[0].name)), x.args[0].name + "'")
        if name not in known:
            made.append(name)
        return ("g", name)
    found = net(e)
    if made:
        raise ValidationError(f"«{made[0]}» no está en el circuito. Puedes usar {', '.join(sorted(known))}.")
    return found


# --------------------------------------------------------------------------- los datos

def values(texts: dict[str, str], loads: dict[str, Fraction]) -> R.Datos:
    return R.Datos(**{k: number(texts[k], label) for k, label, _u, _v in DATA}, cargas=loads)


def show(v: Fraction, unit: str) -> str:
    return quantity(v, unit)


def plain(v: Fraction) -> str:
    """Un número suelto: un cociente sencillo se deja como cociente."""
    return str(v) if v.denominator in (1, 2, 3, 4, 6) else quantity(v, "")


# --------------------------------------------------------------------------- lo que dice

def function(w: Written, node: str) -> str:
    """La función de un nodo en su forma mínima; ``Z`` y ``X`` aparte."""
    rows = [r.valores[node] for r in R.tabla(w.circuit)]
    return minimal(w.circuit.entradas, rows)


def minimal(names: tuple[str, ...], rows: list) -> str:
    ones, free = [m for m, v in enumerate(rows) if v == 1], [m for m, v in enumerate(rows) if v in ("X", "Z")]
    if not ones:
        return "0"
    if len(ones) + len(free) == len(rows):
        return "1"
    best = quine_mccluskey(len(names), ones, free).soluciones[0]
    return " + ".join("·".join(v + ("'" if neg else "") for v, neg in c.literales_de(names)) for c in best.implicantes)


def _r_name(circuit: R.Circuito, node: str, up: bool) -> str:
    e = next(e for e in circuit.elementos if e.salida == node)
    own = {"wp", "lp"} & set(dict(e.medidas)) if up else {"wn", "ln"} & set(dict(e.medidas))
    return f"R_{'P' if up else 'N'}" + (f",{node}" if own else "")


def formula(circuit: R.Circuito, t: R.Transicion, node: str) -> str:
    """El retardo hasta un nodo con letras: ``(3/2)·R_P·C_Y + R_N·C_A``."""
    s = t.salto(node)
    if s is None or s.por_que:
        return ""
    k = "" if s.cuadros == 1 else (str(s.cuadros) if s.cuadros.denominator == 1 else f"({s.cuadros})") + "·"
    term = f"{k}{_r_name(circuit, node, s.ahora == 1)}·C_{node}"
    before = formula(circuit, t, s.causa) if s.causa in circuit.nodos else ""
    return f"{before} + {term}" if before else term


# --------------------------------------------------------------------------- de una función a transistores

@dataclass(frozen=True)
class Way:
    title: str
    text: str
    transistors: int
    stages: int
    circuit: R.Circuito


def synthesize(text: str) -> tuple[str, tuple[str, ...], list[Way]]:
    """Las formas de montar una función, de menos a más transistores. Cada una se comprueba en todas las combinaciones."""
    body = text.strip()
    m = re.match(r"([A-Za-z_]+\d*)\s*=(.*)\Z", body, re.S)
    name, body = (m[1], m[2].strip()) if m else ("F", body)
    if name.upper() in KEYWORDS:
        raise ValidationError(f"«{name}» es una operación, no puede ser el nombre de una señal.")
    reader = _Reader(set())
    e = reader.expr(body, 1)
    names = tuple(sorted(dict.fromkeys(e.names())))
    if name in names:
        raise ValidationError(f"«{name}» no puede depender de sí misma.")
    if len(names) > MAX_INPUTS:
        raise ValidationError(f"Como mucho {MAX_INPUTS} entradas; hay {len(names)}.")
    from academic_core.application.logic_waves import evaluate
    n = len(names)
    rows = [evaluate(e, {x: str(m >> (n - 1 - i) & 1) for i, x in enumerate(names)}) for m in range(1 << n)]
    ones, zeros = [m for m, v in enumerate(rows) if v == "1"], [m for m, v in enumerate(rows) if v == "0"]
    if not ones or not zeros:
        raise ValidationError(f"{name} vale siempre {rows[0]}: no hacen falta transistores.")
    found: dict[tuple, Way] = {}

    def add(title: str, lines: list[str]) -> None:
        source = f"entradas: {', '.join(names)}\n" if any(len(x.rstrip("0123456789")) > 1 for x in names) else ""
        made = read(source + "\n".join(lines))
        circuit = R.Circuito(names, made.circuit.elementos)
        if any(r.valores[name] != int(v) for r, v in zip(R.tabla(circuit), rows)):
            return                                          # no debería pasar: la prueba lo vigila
        key = (circuit.transistores, frozenset(circuit.elementos))
        found.setdefault(key, Way(title, source + "\n".join(lines), circuit.transistores, len(circuit.elementos), circuit))

    def no(down: str) -> str:
        """Lo contrario de una red, escrito."""
        return neg(down) if re.fullmatch(r"\w+'?", down) else f"({down})'"

    neg = lambda x: x[:-1] if x.endswith("'") else x + "'"  # noqa: E731
    for these, direct in ((zeros, True), (ones, False)):    # la red NMOS conduce cuando la salida de su etapa es 0
        for s in quine_mccluskey(n, these).soluciones[:6]:
            products = [frozenset(v + ("'" if no else "") for v, no in c.literales_de(names)) for c in s.implicantes]
            down = said(R.factoriza(products))
            add("Una puerta" if direct else "Una puerta y un inversor", [f"{name} = {no(down) if direct else down}"])
            other = said(R.dual(R.factoriza([frozenset(map(neg, p)) for p in products])))      # el producto de sumas de lo contrario
            add("Una puerta y un inversor" if direct else "Una puerta", [f"{name} = {other if direct else no(other)}"])
            if len(products) > 1:                           # dos niveles
                lines, pins = [], []
                for p in sorted(products, key=sorted):
                    if len(p) == 1:
                        pins.append(neg(next(iter(p))))
                    else:
                        x = next(f"x{k}" for k in range(1, 99) if f"x{k}" not in names and not any(y.startswith(f"x{k} ") for y in lines))
                        lines.append(f"{x} = ({' + '.join(map(neg, sorted(p))) if direct else '·'.join(sorted(p))})'")
                        pins.append(x)
                add("NOR y NOR" if direct else "NAND y NAND", [*lines, f"{name} = ({(' + ' if direct else '·').join(pins)})'"])
    return name, names, sorted(found.values(), key=lambda w: (w.transistors, w.stages, len(w.text)))


# --------------------------------------------------------------------------- completar una red

def judge(circuit: R.Circuito, node: str, which: str, net: R.Red) -> tuple[bool, str, int]:
    """¿Vale esa red (``n`` o ``p``) en lugar de la que hay? La frase y la primera combinación en la que falla (−1 si ninguna)."""
    stage = next(e for e in circuit.elementos if e.salida == node)
    other = R.Circuito(circuit.entradas, tuple(replace(e, **{"nmos" if which == "n" else "pmos": net}) if e is stage else e for e in circuit.elementos))
    bad = 0
    first = (-1, "")
    for m, (a, b) in enumerate(zip(R.tabla(circuit), R.tabla(other))):
        want, got = a.valores[node], b.valores[node]
        if want != got:
            bad += 1
            if first[0] < 0:
                where = ", ".join(f"{k} = {v}" for k, v in circuit.vector(m).items())
                first = m, f"Con {where} " + {"corto": "conducen las dos redes a la vez: hay un cortocircuito.", "flotante": f"no conduce ninguna de las dos: {node} se queda en el aire."}.get(b.estados[node], f"{node} vale {got} y tendría que valer {want}.")
    if bad:
        return False, first[1] + (f" Falla en {bad} de {1 << len(circuit.entradas)} combinaciones." if bad > 1 else ""), first[0]
    mine, theirs = (sum(1 for _ in R.hojas(x)) for x in (net, stage.nmos if which == "n" else stage.pmos))
    return True, "Correcta en todas las combinaciones" + (f", aunque se puede hacer con {theirs} transistores en vez de {mine}." if mine > theirs else f", y con {theirs - mine} transistores menos que la del circuito." if mine < theirs else "."), -1


__all__ = ["DATA", "EXAMPLES", "MAX_INPUTS", "WORST_INPUTS", "Way", "Written", "formula", "function", "judge", "minimal", "network", "number", "plain", "read", "said", "show", "synthesize", "values"]
