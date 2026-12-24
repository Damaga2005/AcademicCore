# SPDX-License-Identifier: MIT
"""El logigrama y lo que se dice de él: pasarlo a texto y al revés, su tabla, su coste y cómo se propaga un cambio (UI-11).

El dibujo es un ``DigitalDesign``; el texto, el de ``logic_netlist``. Las cuentas son del motor digital."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from decimal import Decimal

from academic_core.application.asked_function import Asked, split
from academic_core.application.asked_function import rows as asked_rows
from academic_core.application.digital_design import FLIPFLOPS, GATES, INPUT, OUTPUT, PULLUP, DigitalDesign, default_stim
from academic_core.application.logic_netlist import MAX_INPUTS, MAX_LINES, Flip, read
from academic_core.application.logic_waves import evaluate, letters
from academic_core.domain.digital.boolean.expr import KEYWORDS
from academic_core.domain.digital.calc import varias
from academic_core.domain.digital.circuit_expr import evaluar_plano
from academic_core.domain.digital.digital2 import carreras as R
from academic_core.domain.digital.digital2.motor import Estimulo
from academic_core.domain.digital.digital2.pasos import camino_causal, historia
from academic_core.domain.digital.digital2.puente import desde_plano
from academic_core.errors import ValidationError

COMPARE_INPUTS = 12
TABLE_INPUTS = 6                                            # más filas no se leen en pantalla
STEPS = 200
_SHORT = {"DFF": "D", "TFF": "T", "JKFF": "JK", "SRFF": "SR", "DLATCH": "LATCH"}
_PREFIX = {"DFF": "FD", "TFF": "FT", "JKFF": "FJK", "SRFF": "FSR", "DLATCH": "LD"}
_SIGN = {"AND": "·", "NAND": "·", "OR": " + ", "NOR": " + ", "XOR": " ⊕ ", "XNOR": " ⊕ "}
_BASE = {"NAND": "AND", "NOR": "OR", "XNOR": "XOR"}


# -- del texto al dibujo

def from_text(text: str, name: str = "logigrama") -> DigitalDesign:
    """Cada señal escrita que no usa otra, y cada biestable, tiene su salida. Las posiciones las pone quien dibuja."""
    net = read(text)
    used = {x for k, v in net.made.items() for x in _names(v) if x != k}
    shown = [k for k, v in net.made.items() if isinstance(v, Flip) or k not in used] if any(isinstance(v, Flip) or k not in used for k, v in net.made.items()) else list(net.made)
    taken, ids = {*net.made, *net.inputs}, {}

    def fresh(kind: str) -> str:
        k = 1
        while f"{kind}{k}" in taken:
            k += 1
        taken.add(f"{kind}{k}")
        return f"{kind}{k}"

    d = DigitalDesign(name)
    for k, (eid, e) in enumerate(net.elements.items()):
        kind = e["type"]
        ids[eid] = fresh(_PREFIX.get(kind) or kind.lower()) if kind != INPUT and (eid not in net.made or eid in shown) else eid
        d.elements[ids[eid]] = {"type": kind, "x": 0, "y": 4 * k, **default_stim(k), "initial": "LOW"} if kind == INPUT else {**e, "x": 0, "y": 4 * k}
    d.wires = [(ids[s], ids[t], p) for s, t, p in net.wires]
    for k in shown:
        d.elements[k] = {"type": OUTPUT, "x": 0, "y": 0}
        d.wires.append((ids[net.taps[k]], k, 0))
    return d


def _names(v) -> list[str]:
    if isinstance(v, Flip):
        return [x for n in (*v.data, v.clock, v.clear, v.preset) if n is not None for x in n.names()]
    return v.names()


# -- del dibujo al texto

def _plain(design: DigitalDesign) -> tuple[dict, dict[str, list[str]], dict[str, str]]:
    """Elementos de un bit, lo que entra en cada uno y su nombre en el dibujo. Falla si algo está sin conectar."""
    els, wires = design.datos_planos()
    origin = design.plano().origen
    into: dict[str, dict[int, str]] = {}
    for s, t, p in wires:
        into.setdefault(t, {})[p] = s
    out = {}
    for eid, e in els.items():
        if e["type"] in (INPUT, "CONST0", "CONST1"):
            continue
        many = 1 if e["type"] in (OUTPUT, PULLUP) else e.get("n") or (len(_pins(e)) if e["type"] in FLIPFLOPS else 1)
        got = into.get(eid, {})
        if any(p not in got for p in range(many)):
            raise ValidationError(f"A «{origin.get(eid, eid)}» le falta algo por conectar.")
        out[eid] = [got[p] for p in range(many)]
    return els, out, origin


def _pins(e: dict) -> tuple[str, ...]:
    from academic_core.domain.digital.drc import pines_biestable
    return pines_biestable(e)


def _simple(design: DigitalDesign) -> tuple[dict, dict[str, list[str]], dict[str, str]]:
    els, into, origin = _plain(design)
    if any(e["type"] not in (INPUT, OUTPUT, "CONST0", "CONST1", *GATES, *FLIPFLOPS) or e.get("od") for e in els.values()):
        raise ValidationError("Con tres estados o drenador abierto solo se puede probar en el propio logigrama.")
    return els, into, origin


def to_text(design: DigitalDesign) -> str:
    """El circuito en líneas, con las mismas puertas. Las que solo usa otra se escriben dentro de ella si al leerlo siguen siendo dos."""
    return written(design)[0]


def written(design: DigitalDesign) -> tuple[str, dict[str, str]]:
    """El texto, y cómo se llama en él cada elemento de un bit que tiene nombre."""
    els, into, _origin = _simple(design)
    outs = [k for k, e in els.items() if e["type"] == OUTPUT]
    uses = Counter(s for t, ss in into.items() if els[t]["type"] != OUTPUT for s in ss)
    given: dict[str, str] = {}
    for o in outs:
        given.setdefault(into[o][0], o)
    names: dict[str, str] = {}

    def name(eid: str) -> str:
        """Un nombre que el texto admite: letras y, al final, cifras. ``S_2``, el bit 2 de un bus, pasa a ``S2``."""
        if eid not in names:
            m = re.match(r"[A-Za-z_]+", eid)
            word = re.sub(r"_(\d+)\Z", r"\1", eid)
            if not re.fullmatch(r"[A-Za-z_]+\d*", word) or len(word) > 16 or word.upper() in KEYWORDS or re.fullmatch(r"[gk]_\d+", word):
                word = (m.group()[:11] if m else "s").rstrip("_") + "x"
            k, best = 1, word
            while best in names.values():
                best = f"{word.rstrip('0123456789')}{'_' if word[-1:].isdigit() else ''}{k}"
                k += 1
            names[eid] = best
        return names[eid]

    for eid, e in els.items():
        if e["type"] == INPUT:
            name(eid)
    for eid, o in given.items():
        if els[eid]["type"] not in (INPUT, "CONST0", "CONST1"):
            names[eid] = name(o)
    apart = {eid for eid, e in els.items() if e["type"] in FLIPFLOPS or e["type"] in GATES and (eid in given or uses[eid] != 1)}
    for t, ss in into.items():
        kind = els[t]["type"]
        for s in ss:
            inside = els[s]["type"]
            if inside in GATES and (kind == "NOT" or _BASE.get(kind, kind) == _BASE.get(inside, inside)):
                apart.add(s)                                # dentro, el lector las juntaría en una

    def loop(eid: str, above: tuple[str, ...]) -> None:
        if eid in above and not apart & set(above[above.index(eid):]):
            apart.add(eid)
        elif eid not in above and els[eid]["type"] in GATES and eid not in seen:
            for s in into[eid]:
                loop(s, (*above, eid))
            seen.add(eid)
    seen: set[str] = set()
    for eid in els:
        loop(eid, ())

    def leaf(eid: str, into_kind: str = "", bare: bool = False) -> str:
        kind = els[eid]["type"]
        if kind in ("CONST0", "CONST1"):
            return kind[-1]
        if kind not in GATES or eid in apart:
            return name(eid)
        return body(eid) if bare or kind == "NOT" or kind in _BASE or kind == "AND" and into_kind == "OR" else f"({body(eid)})"

    def forced(eid: str) -> str:
        """En el dibujo el borrado actúa a 0 y en el texto a 1: un inversor que ya esté se queda en ese paso."""
        if els[eid]["type"] == "NOT" and eid not in apart:
            return leaf(into[eid][0], bare=True)
        return f"{leaf(eid)}'"

    def body(eid: str) -> str:
        kind, args = els[eid]["type"], [leaf(s, _BASE.get(els[eid]["type"], els[eid]["type"])) for s in into[eid]]
        if kind == "NOT":
            return f"{args[0]}'"
        text = _SIGN[kind].join(args)
        return f"({text})'" if kind in _BASE else text

    lines, inputs = [], [k for k, e in els.items() if e["type"] == INPUT and uses[k] + (k in given)]
    for eid in els:
        e = els[eid]
        if e["type"] in FLIPFLOPS:
            by = dict(zip(_pins(e), into[eid]))
            data = [leaf(s, bare=True) for p, s in by.items() if p in ("D", "T", "J", "K", "S", "R")]
            clock, falling = leaf(by["CLK"], bare=e["type"] != "DLATCH"), e.get("flanco") == "desc"
            clock = (f"{clock}'" if e["type"] == "DLATCH" else f"↓{clock}") if falling else clock
            extra = [f"{w}={forced(s)}" for p, s in by.items() for w in ("pre", "clr") if p.upper().startswith(w.upper()) and els[s]["type"] != "CONST1"]
            start = [f"ini={e['inicial']}"] if str(e.get("inicial", 0)) != "0" else []
            lines.append(f"{name(eid)} = {_SHORT[e['type']]}({', '.join([*data, clock, *extra, *start])})")
        elif eid in apart:
            lines.append(f"{name(eid)} = {body(eid)}")
    lines += [f"{name(o)} = {leaf(into[o][0], bare=True)}" for o in outs if names.get(into[o][0]) != name(o)]
    if len(lines) > MAX_LINES or len(inputs) > MAX_INPUTS:
        raise ValidationError(f"Es demasiado grande para escribirlo: caben {MAX_LINES} señales y {MAX_INPUTS} entradas.")
    if not lines:
        raise ValidationError("Añade al menos una puerta o un biestable.")
    long = [name(k) for k in inputs if len(name(k).rstrip("0123456789")) > 1]
    return "\n".join([*([f"entradas: {', '.join(name(k) for k in inputs)}"] if long else []), *lines]), names


# -- qué es

@dataclass
class Facts:
    kind: str = "gates"                                     # gates, memory (biestables) o bus (tres estados)
    inputs: tuple[str, ...] = ()
    outs: tuple[str, ...] = ()
    rows: list[tuple[str, str]] = field(default_factory=list)   # (entradas, salidas) de cada fila
    count: dict[str, int] = field(default_factory=dict)     # tipo de puerta o biestable → cuántas
    wires: int = 0                                          # entradas de puerta
    transistors: int | None = None
    levels: int | None = None                               # puertas en cadena en el camino más largo
    path: tuple[str, ...] = ()
    table: str = ""                                         # para la pantalla de la tabla de verdad
    renamed: str = ""
    problem: str = ""


def look(design: DigitalDesign) -> Facts:
    try:
        els, into, origin = _plain(design)
    except ValidationError as exc:
        return Facts(problem=_said(exc))
    gates = {k: e for k, e in els.items() if e["type"] in GATES}
    flips = [k for k, e in els.items() if e["type"] in FLIPFLOPS]
    f = Facts(count=dict(Counter(e["type"] for k, e in els.items() if k in gates or k in flips)), wires=sum(e["n"] for e in gates.values()))
    f.inputs = tuple(k for k, e in els.items() if e["type"] == INPUT)
    f.outs = tuple(k for k, e in els.items() if e["type"] == OUTPUT)
    if not f.outs:
        f.problem = "Ponle una salida para poder leerlo."
        return f
    if flips:
        f.kind = "memory"
        return f
    if any(e["type"] not in (INPUT, OUTPUT, "CONST0", "CONST1", *GATES) or e.get("od") for e in els.values()):
        f.kind = "bus"
        return f
    flat = design.datos_planos()
    try:
        slow = varias.retardo(*flat).datos
    except ValidationError:
        f.kind, f.problem = "memory", "Tiene un lazo: guarda memoria y no hay una tabla que lo describa."
        return f
    f.transistors = varias.costes(*flat).datos["transistores"]
    f.levels = int(slow["total"])
    f.path = tuple(dict.fromkeys(origin.get(x, x) for x in slow["camino"]))
    if not f.inputs or len(f.inputs) > TABLE_INPUTS:
        return f
    found = design.funcion()
    order = sorted(f.inputs, key=_weight)
    f.outs = tuple(sorted(f.outs, key=_weight))
    names = [i for i, _v in found.variables]
    table = found.tabla()
    at = {o: table.ones[table.outputs.index(o)] for o in f.outs}
    n = len(order)
    place = {i: n - 1 - k for k, i in enumerate(names)}      # el peso de cada entrada en la tabla del motor
    rows = [sum((m >> (n - 1 - k) & 1) << place[i] for k, i in enumerate(order)) for m in range(1 << n)]
    f.inputs = tuple(order)
    f.rows = [(format(m, f"0{n}b"), "".join(str(at[o] >> r & 1) for o in f.outs)) for m, r in enumerate(rows)]
    short = letters(tuple(x.replace("_", "") if re.fullmatch(r"[A-Za-z]_\d+", x) else x for x in order))
    if [x.replace("_", "") for x in order] != short:
        f.renamed = ", ".join(f"{b} = {a}" for a, b in zip(order, short))
    f.table = "; ".join(f"{'F' if len(f.outs) == 1 else f'F{k}'}({','.join(short)}) = Σm({','.join(str(m) for m, r in enumerate(rows) if at[o] >> r & 1)})" for k, o in enumerate(f.outs))
    return f


def _weight(name: str) -> tuple:
    """Los bits de un bus, del de más peso al de menos; lo demás, como se nombra."""
    m = re.fullmatch(r"(.+)_(\d+)", name)
    parts = [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", m.group(1) if m else name)]
    return (tuple(str(x).rjust(6) if isinstance(x, int) else x for x in parts), -int(m.group(2)) if m else 0)


def _said(exc: Exception) -> str:
    text = str(getattr(exc, "message", exc))
    return re.sub(r"\A[A-Z_]+: ", "", text)


# -- cómo se propaga

@dataclass(frozen=True)
class Step:
    at: Decimal
    name: str
    before: str
    after: str
    why: str
    path: tuple[str, ...]                                   # los elementos por los que ha llegado
    net: str = ""


def _split(design: DigitalDesign, values: dict[str, int], els: dict, origin: dict[str, str]) -> dict[str, str]:
    """El valor de cada entrada de un bit; en el dibujo puede ser un bus con un número."""
    out = {}
    for eid, e in els.items():
        if e["type"] == INPUT:
            home = origin.get(eid, eid)
            v = int(values.get(home, 0))
            out[eid] = str((v if home == eid else v >> int(eid.rsplit("_", 1)[1])) & 1)
    return out


def spread(design: DigitalDesign, before: dict[str, int], after: dict[str, int], state: dict[str, object]) -> list[Step]:
    """Qué cambia, en orden, al pasar de unas entradas a otras si cada puerta y cada biestable tarda 1. ``state``: el valor de cada red antes."""
    _els, _into, origin = _simple(design)
    els, wires = design.datos_planos()
    a, b = (_split(design, v, els, origin) for v in (before, after))
    fixed = {k: {**e, "mode": "const", "initial": "HIGH" if a[k] == "1" else "LOW"} if k in a else {**e, "inicial": _bit(state.get(k), e)} if e["type"] in FLIPFLOPS else e for k, e in els.items()}
    circuit, alias = desde_plano(fixed, wires, retardo="1")
    for k in circuit.redes:
        if k in a:
            circuit.redes[k] = a[k]
        elif str(state.get(k)) in ("0", "1"):
            circuit.redes[k] = str(state[k])
    for k, v in b.items():
        circuit.estimulos.pop(f"s_{k}", None)
        circuit.estimulos[f"s_{k}"] = Estimulo(f"s_{k}", k, ((Decimal(0), a[k]), *(((Decimal(1), v),) if v != a[k] else ())))
    told = historia(circuit, hasta=str(STEPS // 2))
    label = {k: origin.get(k, k) for k in circuit.redes}
    for o, net in alias.items():
        if els[net]["type"] != INPUT and label[net] != origin.get(o, o):
            label[net] = f"{label[net]} ({origin.get(o, o)})" if "(" not in label[net] else label[net][:-1] + f", {origin.get(o, o)})"
    reads = {o: into[0] for o, into in _into.items() if els[o]["type"] == OUTPUT}
    out = []
    for p in told.pasos:
        if p.t < 1 or p.antes == p.despues or len(out) >= STEPS:
            continue
        way = camino_causal(told, p.i)
        ids = list(dict.fromkeys(origin.get(x, x) for x in way.redes))
        ids += [origin.get(o, o) for o, net in reads.items() if net == p.red]
        cause = told.pasos[p.causa] if p.causa is not None else None
        why = f"porque {label[cause.red]} ha pasado a {cause.despues}" if cause is not None else "la cambias tú"
        out.append(Step(p.t - 1, label[p.red], p.antes, p.despues, why, tuple(ids), p.red))
    return out


def compare(design: DigitalDesign, text: str) -> tuple[bool, str, dict[str, int]]:
    """¿Hace el circuito lo que dice esa función? Se miran todas las combinaciones; si no, unas entradas en las que se ve."""
    els, _into, origin = _simple(design)
    if any(e["type"] in FLIPFLOPS for e in els.values()):
        raise ValidationError("Con biestables no hay una función que comparar.")
    short = lambda x: re.sub(r"_(\d+)\Z", r"\1", x)         # noqa: E731 - el bit 2 de S se escribe S2
    outs = {short(k): k for k, e in els.items() if e["type"] == OUTPUT}
    ins = {short(k): k for k, e in els.items() if e["type"] == INPUT}
    asked = split(text)
    listed = asked.listed and "\n" not in text.strip()
    if listed or asked.names:
        if extra := [k for k in asked.names if k not in ins]:
            raise ValidationError(f"El circuito no tiene la entrada {extra[0]}.")
        text = f"{asked.name} = {asked.body}" if asked.name else asked.body
    if "=" not in text:
        if len(outs) != 1:
            raise ValidationError(f"Di de qué salida es, como en «{next(iter(outs), 'Y')} = {text.strip() or 'A·B'}».")
        text = f"{next(iter(outs))} = {text}"
    known, theirs = _listed(replace(asked, name=split(text).name), ins, outs) if listed else _written(text, ins, outs)
    if len(ins) > COMPARE_INPUTS:
        raise ValidationError(f"Se comparan circuitos de hasta {COMPARE_INPUTS} entradas.")
    flat = design.datos_planos()
    for m in range(1 << len(ins)):
        row = {k: m >> (len(ins) - 1 - n) & 1 for n, k in enumerate(ins)}
        ours = evaluar_plano(*flat, {ins[k]: v for k, v in row.items()})
        for k in known:
            right = theirs(k, row)
            if right is not None and int(ours[outs[k]]) != right:
                values: dict[str, int] = {}
                for x, v in row.items():
                    home = origin.get(ins[x], ins[x])
                    values[home] = values.get(home, 0) | v << (int(ins[x].rsplit("_", 1)[1]) if home != ins[x] else 0)
                return False, f"No es lo mismo. Con {', '.join(f'{x} = {v}' for x, v in row.items())}, {k} da {ours[outs[k]]} en el circuito y {right} en la función.", values
    return True, f"Hacen lo mismo en las {1 << len(ins)} combinaciones" + (f" ({', '.join(known)})." if len(outs) > 1 else "."), {}


def _known(made, outs: dict[str, str]) -> list[str]:
    if not (known := [k for k in made if k in outs]):
        raise ValidationError(f"El circuito no tiene ninguna salida que se llame {' ni '.join(made)}. Las suyas: {', '.join(outs)}.")
    return known


def _written(text: str, ins: dict[str, str], outs: dict[str, str]) -> tuple[list[str], Callable[[str, dict[str, int]], int | None]]:
    """Las señales de unas ecuaciones y lo que vale cada una con unas entradas."""
    long = [k for k in ins if len(k.rstrip("0123456789")) > 1]
    net = read((f"entradas: {', '.join(long)}\n" if long else "") + text)
    if net.looped:
        raise ValidationError("La función no puede depender de sí misma.")
    known = _known(net.made, outs)
    if extra := [k for k in net.inputs if k not in ins]:
        raise ValidationError(f"El circuito no tiene la entrada {extra[0]}.")
    return known, lambda name, row: int(_value(net, name, row))


def _listed(asked: Asked, ins: dict[str, str], outs: dict[str, str]) -> tuple[list[str], Callable[[str, dict[str, int]], int | None]]:
    """Lo mismo de una lista de números: sus variables son las entradas, en el orden de la tabla. Las filas que dan igual, sin valor."""
    known = _known([asked.name], outs)
    names, ones, free = asked_rows(asked, tuple(sorted(ins, key=lambda x: _weight(ins[x]))))

    def value(_name: str, row: dict[str, int]) -> int | None:
        m = int("".join(str(row[x]) for x in names), 2)
        return None if m in free else int(m in ones)
    return known, value


def _value(net, name: str, row: dict[str, int]) -> str:
    e = net.made[name]
    values = {x: str(row[x]) if x in row else _value(net, x, row) for x in e.names()}
    return evaluate(e, values)


@dataclass(frozen=True)
class States:
    flips: tuple[str, ...]                                  # del de más peso al de menos
    inputs: tuple[str, ...]
    outs: tuple[str, ...]                                   # las que no son un biestable tal cual
    first: str
    rows: list[tuple[str, str, str, str]]                   # (estado, entradas, siguiente, salidas)


def states(design: DigitalDesign) -> States:
    """La tabla de estados de un circuito con un solo reloj, desde el estado inicial. La saca el motor simulando cada caso."""
    from academic_core.application.digital_seq import MAX_BITS_ESQUEMA, fsm_de_esquema
    from academic_core.domain.digital.drc import secuenciales
    els, into, origin = _simple(design)
    flips = secuenciales(els)
    if any(els[k]["type"] == "DLATCH" for k in flips):
        raise ValidationError("Un latch no espera al flanco: no hay una tabla de estados por ciclo.")
    clocks = {into[k][_pins(els[k]).index("CLK")] for k in flips}
    if len(clocks) != 1 or els[next(iter(clocks))]["type"] != INPUT or len({els[k].get("flanco") for k in flips}) != 1:
        raise ValidationError("Los biestables no cambian todos en el mismo flanco del reloj: no hay una tabla de estados por ciclo.")
    if any(els[k].get("asincronas") and any(els[into[k][p]]["type"] != "CONST1" for p, w in enumerate(_pins(els[k])) if w[:3] in ("PRE", "CLR")) for k in flips):
        raise ValidationError("Con el borrado o la puesta a 1 conectados no se hace la tabla: no esperan al reloj.")
    if any(str(els[k].get("inicial", 0)) == "X" for k in flips):
        raise ValidationError("Di con qué valor empieza cada biestable para hacer la tabla de estados.")
    clock = clocks.pop()
    if len(flips) + sum(1 for e in els.values() if e["type"] == INPUT) - 1 > MAX_BITS_ESQUEMA:
        raise ValidationError(f"La tabla de estados se hace con {MAX_BITS_ESQUEMA} biestables y entradas como mucho.")
    try:
        m = fsm_de_esquema(design, clock)
    except ValidationError as exc:
        raise ValidationError(_said(exc)) from None
    drives = {into[k][0]: k for k, e in els.items() if e["type"] == OUTPUT}
    label = {k: drives.get(k, origin.get(k, k)) for k in flips}

    def weight(k: str) -> tuple:
        got = re.fullmatch(r"(.*?)_?(\d+)", label[k])
        return (got.group(1), -int(got.group(2))) if got else (label[k], 0)

    order = sorted(flips, key=weight)
    turn = lambda code: "".join(code[flips.index(k)] for k in order)  # noqa: E731
    seen = [n for n, o in enumerate(m.salidas) if into[o][0] not in flips]
    rows = sorted((turn(e), m.texto_comb(c) if m.entradas else "", turn(m.siguiente[(e, c)]), "".join(m.sal(e, c)[n] for n in seen)) for e in m.estados for c in range(m.n_comb))
    return States(tuple(label[k] for k in order), m.entradas, tuple(m.salidas[n] for n in seen), turn(m.inicial), rows)


def _bit(v: object, e: dict) -> object:
    return int(v) if str(v) in ("0", "1") else e.get("inicial", 0) if v is None else "X"


def risks(design: DigitalDesign, before: dict[str, int], after: dict[str, int]) -> list[tuple[str, bool, str]]:
    """Para cada salida, si puede parpadear en ese cambio sean los que sean los retardos: (salida, ¿bien?, frase)."""
    els, _into, origin = _simple(design)
    if any(e["type"] in FLIPFLOPS for e in els.values()):
        raise ValidationError("Con biestables no se mira: los pulsos falsos solo importan en el flanco del reloj.")
    circuit, alias = desde_plano(*design.datos_planos())
    circuit.estimulos.clear()
    a, b = (_split(design, v, els, origin) for v in (before, after))
    for k, e in els.items():
        if e["type"] in ("CONST0", "CONST1"):
            a[k] = b[k] = e["type"][-1]
    told = R.carreras(circuit, a, b, "puertas", list(dict.fromkeys(alias.values())))
    label = lambda x: origin.get(x.removeprefix("c_").partition(".")[0], x.removeprefix("c_"))  # noqa: E731
    out = []
    for o, net in alias.items():
        v = told.veredictos.get(net)
        name, ends = origin.get(o, o) if origin.get(o, o) == o else o, "/".join(v.finales) if v else ""
        if v is None or v.tipo == "ninguno":
            out.append((name, True, "No cambia." if v is None or v.inicial == ends else f"Pasa de {v.inicial} a {ends} de una vez."))
        elif v.tipo == "oscilación":
            out.append((name, False, "Puede quedarse oscilando."))
        elif v.tipo == "carrera":
            out.append((name, False, f"Según qué puerta llegue antes, acaba en {' o en '.join(v.finales)}."))
        else:
            order = " → ".join("+".join(label(x) for x in step) for step in v.testigo)
            still = v.inicial == ends
            out.append((name, False, (f"Tendría que quedarse en {ends}, pero puede parpadear" if still else f"Pasa de {v.inicial} a {ends}, pero puede hacerlo a saltos") + f" si las señales llegan así: {order}." + (" No lo quita ninguna puerta más: cambian varias entradas a la vez." if v.origen == "función" else "")))
    return out


__all__ = ["TABLE_INPUTS", "Facts", "States", "Step", "compare", "from_text", "look", "risks", "spread", "states", "to_text"]
