# SPDX-License-Identifier: MIT
"""Cronogramas: las entradas se dibujan por tramos y el motor con retardos (``digital2``) calcula las demás señales (UI-11).

Aquí se prepara la simulación y se lee su traza: buses, medidas, pulsos falsos, setup y hold, y la corrección de una salida dibujada a mano.
Los tiempos son ``Decimal`` en nanosegundos. Antes de lo dibujado se deja que el circuito se asiente con los valores del primer tramo."""

from __future__ import annotations

import csv
import io
import re
from bisect import bisect_right
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise

from academic_core.application import wave_vcd
from academic_core.application.logic_netlist import Net, Node, read
from academic_core.domain.circuits.circuits.entradas_logicas import EntradaInvalida, importa_logico_csv
from academic_core.domain.digital.digital2.analisis import cambios_efectivos
from academic_core.domain.digital.digital2.motor import Estimulo, Simulador, Traza
from academic_core.domain.digital.digital2.puente import desde_plano
from academic_core.errors import AcademicCoreError, ValidationError

SLOTS = (8, 12, 16, 24, 32, 48, 64)
MAX_CSV, MAX_TRACKS, MAX_EDGES = 400_000, 32, 40_000
RADIX = {"hex": "Hexadecimal", "dec": "Decimal", "c2": "Con signo", "bin": "Binario"}
#: dato → (rótulo, lo que vale al empezar), en ns
TIMES = {"step": ("Cada tramo", "10"), "gate": ("Retardo de una puerta", "1"), "tcq": ("Retardo de un biestable", "2"), "setup": ("Setup", "2"), "hold": ("Hold", "0,5")}
EXAMPLES = (
    ("Puertas", "Y = A·B + C'\nZ = A ⊕ B", {}),
    ("Un pulso falso", "Y = A·S + B·S'", {"A": "1", "B": "1", "S": "0011"}),
    ("Biestable D", "Q = D(D, CLK)", {"D": "0011110000110011"}),
    ("Un dato que llega tarde", "Q = D(D, CLK)", {"D": "0011100001100011"}),
    ("Latch y biestable", "Qlatch = LATCH(D, CLK)\nQflanco = D(D, CLK)", {"D": "0110011110011000", "CLK": "00110011"}),
    ("JK con borrado", "Q = JK(J, K, CLK, clr=RST)", {"J": "0011110000111100", "K": "0000111100111111", "RST": "1000000000000100"}),
    ("Contador síncrono", "Q0 = T(1, CLK)\nQ1 = T(Q0, CLK)\nQ2 = T(Q0·Q1, CLK)", {}),
    ("Contador de rizado", "Q0 = T(1, ↓CLK)\nQ1 = T(1, ↓Q0)\nQ2 = T(1, ↓Q1)", {}),
    ("Registro de desplazamiento", "Q3 = D(SI, CLK)\nQ2 = D(Q3, CLK)\nQ1 = D(Q2, CLK)\nQ0 = D(Q1, CLK)", {"SI": "0011000011110000"}),
    ("Detector de flanco", "Q1 = D(X, CLK)\nQ2 = D(Q1, CLK)\nP = Q1·Q2'", {"X": "0000111111110000"}),
    ("Latch SR de NAND", "Q = NAND(S', Qn)\nQn = NAND(R', Q)", {"S": "1100000011000000", "R": "0000110000000011"}),
)
_NAME = re.compile(r"(.*?)[\[_]?(\d+)\]?\Z")
Run = tuple[Decimal, Decimal, str]                          # desde, hasta, valor


@dataclass(frozen=True)
class Track:
    name: str
    kind: str                                               # input, made o seen (de un fichero)
    runs: tuple[Run, ...]

    def at(self, t: Decimal) -> str:
        """El valor en ``t``; en un cambio, el de después."""
        i = bisect_right(self.runs, t, key=lambda r: r[0]) - 1
        return self.runs[max(0, i)][2]

    def before(self, t: Decimal) -> str:
        i = bisect_right(self.runs, t, key=lambda r: r[0]) - 1
        if i > 0 and self.runs[i][0] == t:
            i -= 1
        return self.runs[max(0, i)][2]

    @property
    def edges(self) -> list[tuple[Decimal, str, str]]:
        return [(b[0], a[2], b[2]) for a, b in pairwise(self.runs)]


@dataclass(frozen=True)
class Late:
    """Un dato que se mueve demasiado cerca del flanco."""

    name: str
    time: Decimal
    kind: str                                               # setup o hold
    data: str
    slack: Decimal                                          # negativa: lo que falta


@dataclass
class Found:
    tracks: dict[str, Track]
    end: Decimal
    net: Net | None = None
    trace: Traza | None = None
    lead: Decimal = Decimal(0)
    lates: tuple[Late, ...] = ()
    notes: tuple[str, ...] = ()
    step: Decimal | None = None
    buses: dict[str, tuple[str, ...]] = field(default_factory=dict)  # bus → sus señales, la de más peso primero


# -- lo que se dibuja

def usual(net: Net, n: int, given: dict[str, str] | None = None) -> dict[str, str]:
    """Un dibujo para empezar: el reloj alterna y las demás recorren sus combinaciones, o lo que diga el ejemplo."""
    out, free = {}, [x for x in net.inputs if x not in net.clocks]
    for x in net.inputs:
        if given and x in given:
            out[x] = (given[x] * n)[:n]
        elif x in net.clocks:
            out[x] = ("01" * n)[:n]
        else:
            every = min(1 << (len(free) - 1 - free.index(x)), max(1, n // 2)) * (2 if net.clocks else 1)
            out[x] = "".join(str(k // every % 2) for k in range(n))
    return out


def fitted(drawn: dict[str, str], net: Net, n: int) -> dict[str, str]:
    """Lo dibujado, para estas entradas y este número de tramos: el reloj sigue y las demás se quedan como estaban."""
    base = usual(net, n)
    out = {}
    for x in net.inputs:
        old = drawn.get(x, "")
        out[x] = base[x] if not old else old[:n] if len(old) >= n else old + (base[x][len(old):] if x in net.clocks and old == base[x][:len(old)] else old[-1] * (n - len(old)))
    return out


def painted(drawn: dict[str, str], names: list[str], first: int, last: int, how: str, every: int = 1) -> dict[str, str]:
    """Rellenar los tramos de ``first`` a ``last``: ``0``, ``1``, ``flip``, ``clock`` o ``count`` (la primera señal es la de más peso)."""
    every, out = max(1, every), dict(drawn)
    for k, name in enumerate(names):
        row = list(out[name])
        for s in range(max(0, first), min(len(row), last + 1)):
            i = (s - first) // every
            row[s] = how if how in "01" else str(1 - int(row[s])) if how == "flip" else str(i % 2) if how == "clock" else str(i >> (len(names) - 1 - k) & 1)
        out[name] = "".join(row)
    return out


def moment(text: str, name: str) -> Decimal:
    label = TIMES[name][0]
    try:
        v = Decimal(text.strip().removesuffix("ns").strip().replace(",", "."))
    except ArithmeticError:
        raise ValidationError(f"{label}: escribe un tiempo en ns, como 2,5.") from None
    if not v.is_finite() or v < 0 or v > 10**6 or v.as_tuple().exponent < -4 or (name == "step" and v == 0):
        raise ValidationError(f"{label}: {'más de 0 y ' if name == 'step' else 'de 0 a '}hasta 1.000.000 ns, con 4 decimales como mucho.")
    return v


# -- simular

def _runs(start: str, edges, end: Decimal) -> tuple[Run, ...]:
    out, since, value = [], Decimal(0), start
    for t, v in edges:
        if t <= 0:
            value = v
        elif t < end and v != value:
            out.append((since, t, value))
            since, value = t, v
    return (*out, (since, end, value))


def simulate(text: str, drawn: dict[str, str], times: dict[str, str]) -> Found:
    net = read(text)
    step, gate, tcq, setup, hold = (moment(times[k], k) for k in TIMES)
    n = len(drawn[net.inputs[0]])
    end = step * n
    own = {k: tcq for k in net.flips}
    circuit, _alias = desde_plano(net.elements, net.wires, retardos=own, retardo=gate)
    lead = step + (gate + tcq) * (len(net.elements) + 2)
    for x in net.inputs:
        row = drawn[x]
        circuit.redes[x] = row[0]
        changes = [(Decimal(0), row[0]), *((lead + step * k, b) for k, (a, b) in enumerate(pairwise(row), 1) if a != b)]
        circuit.estimulos[f"s_{x}"] = Estimulo(f"s_{x}", x, tuple(changes))
    _rest(net, circuit.redes)
    trace = Simulador(circuit, max_eventos=MAX_EDGES * 5).ejecutar(hasta=lead + end)
    tracks: dict[str, Track] = {}
    for name in (*net.inputs, *net.made):
        tap = net.taps.get(name, name)
        value = trace.iniciales[tap]
        edges = [(t - lead, "X" if v in "UZ" else v) for t, v in cambios_efectivos(trace, tap)]
        tracks[name] = Track(name, "input" if name in net.inputs else "made", _runs("X" if value in "UZ" else value, edges, end))
    found = Found(tracks, end, net, trace, lead, step=step, notes=net.notes)
    found.lates = _late(net, trace, lead, end, setup, hold)
    found.buses = groups(tracks)
    return found


def _rest(net: Net, values: dict[str, str]) -> None:
    """Cada puerta empieza ya con su valor. Si empezara sin definir, un borrado que aún no se sabe dejaría el biestable sin definir para siempre."""
    into: dict[str, list[str]] = {}
    for s, d, _p in net.wires:
        into.setdefault(d, []).append(s)
    gates = [g for g, e in net.elements.items() if "n" in e]
    for _ in range(len(gates) + 1):
        still = True
        for g in gates:
            v = evaluate(Node(net.elements[g]["type"], tuple(Node("VAR", name=x) for x in into[g])), values)
            if v in "01" and values[g] != v:
                values[g], still = v, False
        if still:
            return


def _late(net: Net, trace: Traza, lead: Decimal, end: Decimal, setup: Decimal, hold: Decimal) -> tuple[Late, ...]:
    out = []
    seen: dict[str, list] = {}
    changes = lambda tap: seen.setdefault(tap, cambios_efectivos(trace, tap))  # noqa: E731
    for name, f in net.flips.items():
        data, clock = net.pins[name]
        # el latch guarda cuando se cierra: ese es el flanco que cuenta
        to = "0" if f.falling or f.kind == "DLATCH" else "1"
        for t in (t for t, v in changes(clock) if v == to and lead <= t < lead + end):
            for pin, tap in enumerate(data):
                near = [c for c, _v in changes(tap)]
                last = max((c for c in near if c <= t), default=None)
                after = min((c for c in near if c > t), default=None)
                label = {"DFF": "D", "TFF": "T", "DLATCH": "D", "JKFF": "JK"[pin % 2], "SRFF": "SR"[pin % 2]}[f.kind]
                if last is not None and t - last < setup:
                    out.append(Late(name, t - lead, "setup", label, t - last - setup))
                if after is not None and after - t < hold:
                    out.append(Late(name, t - lead, "hold", label, after - t - hold))
    return tuple(sorted(out, key=lambda x: (x.time, x.name)))


# -- un fichero

def unit_of(text: str) -> str:
    """La unidad del tiempo, si la cabecera la dice (``t_ns``, ``Time [us]``, ``tiempo (ms)``). Si no, segundos."""
    head = re.split(r"[,;\t]", next((x for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")), ""))[0].strip().lower()
    m = re.search(r"(?:^|[_ \[(/])(ns|us|µs|μs|ms|s)[\])]?\"?$", head)
    return {"us": "µs", "μs": "µs"}.get(m.group(1), m.group(1)) if m else "s"


def capture(text: str, unit: str = "") -> Found:
    """Un CSV «t, D0, D1, …» de un analizador lógico, o un VCD, que ya dice su unidad."""
    if wave_vcd.is_vcd(text):
        return _dump(text)
    unit = unit or unit_of(text)
    if len(text) > MAX_CSV:
        raise ValidationError("El fichero es demasiado grande: hasta 400 kB.")
    try:
        names, channels = importa_logico_csv(text)
    except EntradaInvalida as exc:
        said = str(exc)
        raise ValidationError(said[:1].upper() + said[1:] + ".") from None
    except csv.Error:
        raise ValidationError("No se entiende el fichero: tiene que ser un CSV.") from None
    if len(names) > MAX_TRACKS:
        raise ValidationError(f"Como mucho {MAX_TRACKS} señales; hay {len(names)}.")
    if any(not n for n in names):
        raise ValidationError("Hay una columna sin nombre en la cabecera.")
    scale = UNITS[unit]
    exact = lambda t: Decimal(t.numerator) / Decimal(t.denominator) if not isinstance(t, Decimal) else t  # noqa: E731
    zero = min(exact(c.tramos[0][0]) for c in channels if c.tramos) if any(c.tramos for c in channels) else Decimal(0)
    tracks = {}
    for name, c in zip(names, channels, strict=True):
        runs = tuple(((exact(a) - zero) * scale, (exact(b) - zero) * scale, v) for a, b, v in c.tramos)
        if not runs or runs[-1][1] <= 0:
            raise ValidationError("Todas las filas tienen el mismo tiempo.")
        tracks[name] = Track(name, "seen", runs)
    end = max(t.runs[-1][1] for t in tracks.values())
    notes = (f"El fichero empieza en {say_time(zero * scale)}: aquí es el 0.",) if zero else ()
    return Found(tracks, end, notes=notes, buses=groups(tracks))


def _dump(text: str) -> Found:
    d = wave_vcd.read(text, MAX_TRACKS)
    tracks = {n: Track(n, "seen", r) for n, r in d.runs.items()}
    notes = (*((f"El fichero empieza en {say_time(d.zero)}: aquí es el 0.",) if d.zero else ()),
             *((f"No se enseñan las que no son digitales: {', '.join(d.skipped[:6])}{'…' if len(d.skipped) > 6 else ''}.",) if d.skipped else ()),
             *((f"Se ven las {MAX_TRACKS} primeras señales; hay {len(d.extra)} más.",) if d.extra else ()),
             *(("Una señal sin definir (x) o suelta (z) sale como X.",) if any(v == "X" for r in d.runs.values() for _a, _b, v in r) else ()))
    return Found(tracks, max(r[-1][1] for r in d.runs.values()), notes=notes, buses=groups(tracks))


UNITS = {"s": Decimal(10**9), "ms": Decimal(10**6), "µs": Decimal(1000), "ns": Decimal(1)}


def as_csv(found: Found) -> str:
    """Una fila cada vez que algo cambia, en ns. Se vuelve a leer con ``capture``."""
    names = list(found.tracks)
    when = sorted({r[0] for t in found.tracks.values() for r in t.runs} | {found.end})
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["t_ns", *names])
    for t in when:
        w.writerow([format(t.normalize(), "f"), *(found.tracks[n].at(t) for n in names)])
    return out.getvalue()


def as_vcd(found: Found) -> str:
    from academic_core.domain.digital.digital2.vcd import a_vcd
    end = found.end
    starts = {n: t.runs[0][2] for n, t in found.tracks.items()}
    changes = {n: tuple((r[0], r[2]) for r in t.runs[1:]) for n, t in found.tracks.items()}
    return a_vcd(Traza(Decimal(0), end, starts, changes), [(n, n) for n in found.tracks], "ns")


# -- buses

def groups(tracks: dict[str, Track]) -> dict[str, tuple[str, ...]]:
    """Las señales que se llaman igual y van numeradas seguidas son un bus."""
    found: dict[tuple[str, bool], dict[int, str]] = {}
    for name, t in tracks.items():
        m = _NAME.match(name)
        if m and m.group(1):
            found.setdefault((m.group(1), t.kind == "input"), {})[int(m.group(2))] = name
    out = {}
    for (stem, _kind), bits in found.items():
        order = sorted(bits, reverse=True)
        if len(order) >= 2 and order[0] - order[-1] == len(order) - 1:
            out[f"{stem}[{order[0]}:{order[-1]}]"] = tuple(bits[k] for k in order)
    return out


def bus(found: Found, names: tuple[str, ...], radix: str = "hex") -> tuple[Run, ...]:
    when = sorted({r[0] for n in names for r in found.tracks[n].runs})
    out: list[Run] = []
    for a, b in pairwise([*when, found.end]):
        bits = "".join(found.tracks[n].at(a) for n in names)
        text = "X" if "X" in bits else number(int(bits, 2), len(bits), radix)
        if out and out[-1][2] == text:
            out[-1] = (out[-1][0], b, text)
        else:
            out.append((a, b, text))
    return tuple(out)


def number(v: int, bits: int, radix: str) -> str:
    if radix == "bin":
        return f"{v:0{bits}b}"
    if radix == "dec":
        return str(v)
    if radix == "c2":
        return str(v - (1 << bits) if v >> (bits - 1) else v).replace("-", "−")
    return f"{v:0{(bits + 3) // 4}X}"


# -- leer lo que se ve

def say_time(t: Decimal) -> str:
    size = abs(t)
    for scale, unit in ((10**9, "s"), (10**6, "ms"), (1000, "µs"), (1, "ns")):
        if size >= scale or scale == 1:
            break
    if 0 < size < 1:
        scale, unit = Decimal("0.001"), "ps"
    v = f"{t / scale:.6g}"
    v = format(Decimal(v).normalize(), "f")
    return f"{v} {unit}".replace(".", ",").replace("-", "−")


def say_rate(period: Decimal) -> str:
    hertz = Decimal(10**9) / period
    for scale, unit in ((10**9, "GHz"), (10**6, "MHz"), (1000, "kHz"), (1, "Hz")):
        if hertz >= scale or scale == 1:
            break
    return f"{format(Decimal(f'{hertz / scale:.6g}').normalize(), 'f')} {unit}".replace(".", ",")


def measures(found: Found) -> list[dict]:
    """De cada señal: flancos, periodo y ciclo de trabajo si se repite, y su pulso más corto."""
    out = []
    for name, t in found.tracks.items():
        edges = [e for e in t.edges if "X" not in e[1:]]
        rises, falls = [e[0] for e in edges if e[2] == "1"], [e[0] for e in edges if e[2] == "0"]
        gaps = {b - a for a, b in pairwise(rises)}
        inner = [r for r in t.runs[1:-1] if r[2] != "X"]
        highs = {r[1] - r[0] for r in inner if r[2] == "1"}
        even = len(gaps) == 1 and len(highs) == 1
        period = next(iter(gaps)) if even else None
        out.append({"name": name, "rises": len(rises), "falls": len(falls), "period": say_time(period) if period else "—", "rate": say_rate(period) if period else "—",
                    "duty": f"{Decimal(f'{next(iter(highs)) / period * 100:.4g}').normalize():f} %".replace(".", ",") if period else "—",
                    "least": say_time(min(r[1] - r[0] for r in inner)) if inner else "—"})
    return out


@dataclass(frozen=True)
class Blip:
    name: str
    time: Decimal                                           # el cambio de las entradas que lo provoca
    width: Decimal                                          # el pulso falso más corto
    settled: bool                                           # acaba como empezó


def blips(found: Found) -> list[Blip]:
    """Tras cada cambio de las entradas, una señal que cambia más de una vez."""
    if found.net is None:
        return []
    when = sorted({t for x in found.net.inputs for t, *_ in found.tracks[x].edges})
    out = []
    for name in found.net.made:
        edges = found.tracks[name].edges
        for a, b in pairwise([*when, found.end]):
            here = [e for e in edges if a <= e[0] < b]
            if len(here) > 1 and not any("X" in e[1:] for e in here):
                out.append(Blip(name, a, min(y[0] - x[0] for x, y in pairwise(here)), here[0][1] == here[-1][2]))
    return sorted(out, key=lambda b: (b.time, b.name))


def rows(found: Found, inputs: tuple[str, ...], out: str) -> tuple[dict[str, str], tuple[str, Decimal, Decimal] | None]:
    """La tabla que se ve: para cada combinación de las entradas, la salida cuando ya se ha asentado. Si una combinación da dos valores, cuál y cuándo."""
    when = sorted({r[0] for x in inputs for r in found.tracks[x].runs})
    table: dict[str, tuple[str, Decimal]] = {}
    clash = None
    for a, b in pairwise([*when, found.end]):
        key = "".join(found.tracks[x].at(a) for x in inputs)
        v = found.tracks[out].before(b)
        if "X" in key or v == "X":
            continue
        old = table.setdefault(key, (v, a))
        if old[0] != v and clash is None:
            clash = (key, old[1], a)
    return {k: v for k, (v, _t) in table.items()}, clash


def as_function(found: Found, inputs: tuple[str, ...], out: str) -> str:
    """Lo visto, como ``F(A,B) = Σm(…) + d(…)``: lo que no se ha visto queda libre."""
    seen, clash = rows(found, inputs, out)
    if clash:
        raise ValidationError(f"{out} no depende solo de {', '.join(inputs)}: con {clash[0]} vale una cosa en {say_time(clash[1])} y otra en {say_time(clash[2])}.")
    every = [format(m, f"0{len(inputs)}b") for m in range(1 << len(inputs))]
    ones, free = [m for m, k in enumerate(every) if seen.get(k) == "1"], [m for m, k in enumerate(every) if k not in seen]
    names = letters(inputs)
    if not ones:
        ones_text = "Σm()"
    else:
        ones_text = f"Σm({','.join(map(str, ones))})"
    return f"F({','.join(names)}) = {ones_text}" + (f" + d({','.join(map(str, free))})" if free else "")


def letters(names: tuple[str, ...]) -> list[str]:
    """La tabla de verdad usa nombres de una letra (con número); si alguno no lo es, van de la A en adelante."""
    return list(names) if all(re.fullmatch(r"[A-Za-z]\d{0,4}", x) for x in names) else list("ABCDEFGH"[:len(names)])


# -- a mano

def expected(found: Found, name: str) -> str:
    """El valor de cada tramo cuando ya se ha asentado: justo antes del siguiente."""
    n = int(found.end / found.step)
    return "".join(found.tracks[name].before(found.step * (k + 1)) for k in range(n))


def because(found: Found, name: str, slot: int) -> str:
    """Por qué esa señal vale lo que vale al final de un tramo."""
    net, a, b = found.net, found.step * slot, found.step * (slot + 1)
    v = expected(found, name)[slot]
    made = net.made[name]
    if made.kind in ("VAR", "CONST") or not hasattr(made, "clock"):
        used = list(dict.fromkeys(made.names()))
        return f"{', '.join(f'{x} = {found.tracks[x].before(b)}' for x in used)} → {name} = {v}" if used else f"{name} vale siempre {v}"
    circuit = _values(found)
    data, clock = net.pins[name]
    says = {"DFF": "D", "TFF": "T", "DLATCH": "D", "JKFF": "JK", "SRFF": "SR"}[made.kind]
    for node, to, word in ((made.clear, "0", "borrado"), (made.preset, "1", "puesta a 1")):
        if node is not None and evaluate(node, {x: found.tracks[x].before(b) for x in node.names()}) == "1":
            return f"El {word} está activo → {name} = {to}" if word == "borrado" else f"La {word} está activa → {name} = {to}"
    if made.kind == "DLATCH":
        return f"Abierto: {name} copia el dato, {v}" if circuit(clock, b, True) == "1" else f"Cerrado: {name} se queda en {v}"
    want = ("1", "0") if made.falling else ("0", "1")
    edge = next((t for t in reversed(_changes(found, clock)) if a <= t < b and (circuit(clock, t, True), circuit(clock, t, False)) == want), None)
    word = "bajada" if made.falling else "subida"
    if edge is None:
        return f"No hay flanco de {word}: {name} se queda en {v}"
    moving = [says[i] for i, tap in enumerate(data) if circuit(tap, edge, True) != circuit(tap, edge, False)]
    if moving and v == "X":
        return f"{' y '.join(moving)} cambia justo en el flanco de {word} de {say_time(edge)}: no se sabe qué guarda {name}"
    values = ", ".join(f"{says[i]} = {circuit(tap, edge, True)}" for i, tap in enumerate(data))
    return f"Flanco de {word} en {say_time(edge)} con {values} → {name} = {v}"


def _changes(found: Found, tap: str) -> list[Decimal]:
    return [t - found.lead for t, _v in cambios_efectivos(found.trace, tap)]


def _values(found: Found):
    """El valor de cualquier punto del circuito, también los que no se dibujan. ``just``: el de antes del cambio."""
    def at(tap: str, t: Decimal, just: bool) -> str:
        v = found.trace.iniciales[tap]
        for when, new in cambios_efectivos(found.trace, tap):
            when -= found.lead
            if when > t or (just and when == t):
                break
            v = new
        return "X" if v in "UZ" else v
    return at


def evaluate(e, values: dict[str, str]) -> str:
    """Una expresión con valores 0, 1 o X."""
    if e.kind == "VAR":
        return values[e.name] if values[e.name] in "01" else "X"
    if e.kind == "CONST":
        return e.name
    got = [evaluate(a, values) for a in e.args]
    if e.kind == "NOT":
        return {"0": "1", "1": "0"}.get(got[0], "X")
    if e.kind in ("AND", "NAND"):
        v = "0" if "0" in got else "X" if "X" in got else "1"
    elif e.kind in ("OR", "NOR"):
        v = "1" if "1" in got else "X" if "X" in got else "0"
    else:
        v = "X" if "X" in got else str(got.count("1") % 2)
    return {"0": "1", "1": "0"}.get(v, "X") if e.kind in ("NAND", "NOR", "XNOR") else v


@dataclass(frozen=True)
class Mark:
    name: str
    right: int
    asked: int                                              # tramos que se podían contestar y se han contestado
    total: int
    wrong: tuple[int, ...]
    why: tuple[str, ...]


def marked(found: Found, name: str, mine: str) -> Mark:
    real = expected(found, name)
    slots = [k for k, v in enumerate(real) if v != "X"]
    done = [k for k in slots if mine[k] in "01"]
    wrong = tuple(k for k in done if mine[k] != real[k])
    return Mark(name, len(done) - len(wrong), len(done), len(slots), wrong, tuple(because(found, name, k) for k in wrong[:4]))


def failure(exc: Exception) -> str:
    said = str(getattr(exc, "message", exc))
    if "retardo cero" in said:
        return "El circuito tiene un lazo que no para de cambiar y, sin retardos, no avanza el tiempo. Pon un retardo de puerta mayor que 0."
    said = said.split(": ", 1)[-1] if isinstance(exc, AcademicCoreError) and re.match(r"[A-Z_]{4,}: ", said) else said
    return said[:1].upper() + said[1:] + ("" if said.endswith((".", "»")) else ".")


__all__ = ["EXAMPLES", "RADIX", "SLOTS", "TIMES", "UNITS", "Blip", "Found", "Late", "Mark", "Track", "as_csv", "as_function", "as_vcd", "because", "blips", "bus", "capture", "expected", "failure", "fitted", "groups", "marked", "measures", "moment", "number", "painted",
           "rows", "say_rate", "say_time", "simulate", "unit_of", "usual"]
