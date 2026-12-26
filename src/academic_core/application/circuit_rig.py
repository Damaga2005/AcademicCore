# SPDX-License-Identifier: MIT
"""El circuito de Resolver puesto en el banco: qué se puede medir, qué se puede variar y con qué señal se alimenta.

Prepara la netlist para ``corre`` (el motor de simulación) y nada más: no calcula respuestas. Una corriente se
mide como en el laboratorio, con un amperímetro en serie (una fuente de 0 V), y se lee como la tensión de una
fuente controlada por ella; así todas las sondas son tensiones de nodo y pasan la misma comprobación.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation

from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_desk import mega_notes, prepare, pretty
from academic_core.application.circuit_values import source

MAX_PROBES = 5
UNITS = {"R": "Ω", "C": "F", "L": "H", "V": "V", "I": "A"}
SHAPES = (("", "La del circuito"), ("dc", "Continua"), ("sine", "Senoidal"), ("square", "Cuadrada"), ("triangle", "Triangular"))
_PREFIX = {"f": -15, "p": -12, "n": -9, "u": -6, "µ": -6, "μ": -6, "m": -3, "": 0, "k": 3, "K": 3, "M": 6, "meg": 6, "G": 9}
_NUMBER = re.compile(r"([−+-]?\d*[.,]?\d+(?:[eE][−+-]?\d+)?|[−+-]?\d+[.,]?)\s*(meg|[fpnuµμmkKMG]?)\s*(\d*)\s*(V|A|F|H|Hz|s|Ω|ohm|ohmios|%|°C|°|C|dB)?", re.I)


class RigError(ValueError):
    """Algo que quien usa la pantalla puede corregir."""


def number(text: str, what: str = "el valor") -> Decimal:
    """``4k7``, ``10 mV``, ``0,5``, ``1.5meg``. Aquí M es mega: no es una netlist."""
    raw = str(text).strip()
    m = re.fullmatch(_NUMBER.pattern, raw) or re.fullmatch(_NUMBER.pattern.replace("meg|", "[mM][eE][gG]|"), raw)
    if m is None:
        raise RigError(f"{what}: «{raw}» no es un número. Escribe, por ejemplo, 4k7, 100n o 2.5")
    digits, prefix, tail = m[1].replace(",", ".").replace("−", "-"), m[2], m[3]
    if tail:
        if not prefix or "." in digits or "e" in digits.lower():
            raise RigError(f"{what}: «{raw}» no es un número")
        digits += "." + tail
    try:
        value = Decimal(digits).scaleb(_PREFIX["meg" if prefix.lower() == "meg" else prefix])
    except InvalidOperation as exc:
        raise RigError(f"{what}: «{raw}» no es un número") from exc
    return value


def positive(text: str, what: str) -> Decimal:
    value = number(text, what)
    if value <= 0:
        raise RigError(f"{what} tiene que ser mayor que cero")
    return value


def written(value, digits: int = 4) -> str:
    """Un número como se escribe en un campo: ``4.7k``, ``100n``, ``1.5M``."""
    v = float(value)
    if v == 0 or not math.isfinite(v):
        return "0"
    e = max(-15, min(9, 3 * math.floor(math.log10(abs(v) * (1 + 1e-9)) / 3)))
    letter = {-15: "f", -12: "p", -9: "n", -6: "u", -3: "m", 0: "", 3: "k", 6: "M", 9: "G"}[e]
    return f"{v / 10 ** e:.{digits}g}" + letter


def round_nice(v: float) -> float:
    """El 1, 2 o 5 más cercano (por década)."""
    k = math.floor(math.log10(v))
    return min((m * 10.0 ** e for e in (k, k + 1) for m in (1, 2, 5)), key=lambda c: abs(math.log(c / v)))


@dataclass
class Rig:
    text: str
    lines: list[K.Line]                                      # después de t = 0, sin interruptores
    extra: list[str]
    before: str | None
    names: dict[str, str]                                    # VS1 (motor) → S1 (dibujo)
    nodes: list[str] = field(default_factory=list)
    entry: str = ""
    exit: str = ""
    after: str = ""                                          # la netlist que lee el motor

    @property
    def nonlinear(self) -> bool:
        return any(x.kind in "DQMJ" for x in self.lines)

    @property
    def storage(self) -> bool:
        return any(x.kind in "CL" for x in self.lines)

    @property
    def sources(self) -> list[K.Line]:
        return [x for x in self.lines if x.kind in "VI" and x.ref not in self.names]

    @property
    def parts(self) -> list[K.Line]:
        """Lo que se puede variar: valores de verdad (un nombre de modelo o una fórmula no)."""
        return [x for x in self.lines if x.kind in "RCLVI" and x.ref not in self.names and self.value(x) is not None]

    @property
    def meters(self) -> list[str]:
        """Por dónde se puede medir la corriente."""
        return [self.names.get(x.ref, x.ref) for x in self.lines if x.kind in "RCLVIDQMJ"]

    def line(self, ref: str) -> K.Line:
        real = {v: k for k, v in self.names.items()}.get(ref, ref)
        found = next((x for x in self.lines if x.ref.upper() == real.upper()), None)
        if found is None:
            raise RigError(f"{ref} no está en el circuito")
        return found

    def value(self, x: K.Line) -> Decimal | None:
        from academic_core.domain.circuits.circuits.spice import _valor_spice
        words = x.tail.split()
        raw = source(x.tail)[0] if x.kind in "VI" and "(" not in x.tail else words[0] if words else ""
        if x.kind in "VI" and not raw and "(" not in x.tail:
            return Decimal(0)
        try:
            return _valor_spice(raw, {"Ω": "ohm"}.get(UNITS[x.kind], UNITS[x.kind])).to_base()
        except Exception:  # noqa: BLE001 — un parámetro o una forma de onda: no hay un número que variar
            return None

    def is_probe(self, p: str) -> bool:
        return p[2:-1] in (self.nodes if p.startswith("V(") else self.meters if p.startswith("I(") else ())


#: nombres de nudo que dicen lo que son
SUPPLY = re.compile(r"(v?cc|v?dd|vee|vss|vbb|vpp|v\+|v-|alim)\w*", re.I)
OUTPUT = re.compile(r"v?(o|out|y|z|f|q|s|sal|salida)", re.I)


def rig(text: str) -> Rig:
    after, before, names, _lines, extra = prepare(text)
    lines = K.read(after)[0]
    r = Rig(text, lines, extra, before, names, after=after)
    r.nodes = list(dict.fromkeys(n for x in lines for n in x.nodes if not K.is_ground(n)))
    if not r.nodes:
        raise RigError("el circuito no tiene ningún nodo aparte de masa")
    from academic_core.domain.circuits.circuits.resolutor import analisis_posibles
    try:
        found = analisis_posibles(after)
    except Exception as exc:
        raise RigError(pretty(str(exc))) from exc
    r.entry = found["entrada"] if found["entrada"] in r.nodes else r.nodes[0]
    r.exit = found["salida"] if found["salida"] in r.nodes else r.nodes[-1]
    if any(x.kind in "DQMJ" for x in lines):                    # con transistores, la primera fuente suele ser la alimentación
        if SUPPLY.fullmatch(r.entry):
            fed = [n for x in r.sources for n in x.nodes if not K.is_ground(n) and any(map(K.is_ground, x.nodes))]
            r.entry = next((n for n in fed if not SUPPLY.fullmatch(n)), r.entry)
        if not OUTPUT.fullmatch(r.exit):
            r.exit = next((n for n in r.nodes if OUTPUT.fullmatch(n) and n != r.entry), r.exit)
    return r


def default_probes(r: Rig) -> list[str]:
    return list(dict.fromkeys([f"V({r.entry})", f"V({r.exit})"]))


# --------------------------------------------------------------------------- señales

def shape_of(x: K.Line, signal: dict | None) -> str:
    """``written`` (SIN(…) en la netlist), ``dc``, ``sine``, ``square`` o ``triangle``."""
    asked = (signal or {}).get("shape", "")
    if asked:
        return asked
    if "(" in x.tail:
        return "written"
    return "sine" if source(x.tail)[1] not in ("", "0") else "dc"


@dataclass
class Wave:
    ref: str
    shape: str
    unit: str
    low_high: tuple[Decimal, Decimal] = (Decimal(0), Decimal(0))
    amplitude: Decimal = Decimal(0)
    offset: Decimal = Decimal(0)
    freq: Decimal = Decimal(0)
    duty: Decimal = Decimal("0.5")

    def text(self) -> str:
        """Como la escribiría una netlist. Los flancos de la cuadrada duran una milésima del periodo."""
        if self.shape == "dc":
            return str(self.offset)
        if self.shape == "sine":
            return f"SIN({self.offset} {self.amplitude} {self.freq})"
        period = 1 / self.freq
        low, high = self.offset - self.amplitude, self.offset + self.amplitude
        if self.shape == "square":
            edge = period / 1000
            return f"PULSE({low} {high} 0 {edge} {edge} {period * self.duty - edge} {period})"
        return f"PULSE({low} {high} 0 {period / 2} {period / 2} {period / 10 ** 9} {period})"


def wave_of(r: Rig, x: K.Line, signal: dict | None, tau: float) -> Wave | None:
    """La señal de esa fuente con lo pedido y, en lo que no se pida, un punto de partida razonable; ``None``: escrita."""
    s, shape = signal or {}, shape_of(x, signal)
    if shape == "written":
        return None
    dc_text, ac_text, _phase = ("", "", "") if "(" in x.tail else source(x.tail)
    dc = r.value(x) or Decimal(0)
    ac = number(ac_text, x.ref) if ac_text else Decimal(0)
    w = Wave(x.ref, shape, UNITS[x.kind])
    if shape == "dc":
        w.offset = number(s["offset"], f"{x.ref}, valor") if s.get("offset") else dc
        return w
    size = abs(dc) if dc and not ac else abs(ac) if ac and not r.nonlinear else Decimal("0.01") if ac else Decimal(1)
    # una fuente de continua pasa a alternar entre 0 y su valor (cuadrada) o alrededor de 0 (las demás)
    half = shape == "square" and dc and not ac
    w.amplitude = positive(s["amplitude"], f"{x.ref}, amplitud") if s.get("amplitude") else size / 2 if half else size
    w.offset = number(s["offset"], f"{x.ref}, nivel medio") if s.get("offset") else (dc / 2 if half else dc if ac else Decimal(0))
    nice = round_nice((1 / (10 * tau)) if shape == "square" else 1 / (2 * math.pi * tau)) if tau and not r.nonlinear else 1000.0
    w.freq = positive(s["freq"], f"{x.ref}, frecuencia") if s.get("freq") else Decimal(f"{nice:g}")
    w.duty = number(s["duty"], f"{x.ref}, ciclo de trabajo") / 100 if s.get("duty") else Decimal("0.5")
    if not Decimal("0.01") <= w.duty <= Decimal("0.99"):
        raise RigError(f"{x.ref}: el ciclo de trabajo va de 1 a 99 %")
    return w


# --------------------------------------------------------------------------- al motor

@dataclass
class Loaded:
    """El circuito canónico con los amperímetros puestos."""

    circuit: object
    renamed: dict[str, str]                                  # nombre escrito → nombre del motor
    signs: dict[str, int]                                    # el motor guarda la fuente I con el signo contrario
    where: dict[str, str]                                    # sonda → nodo del motor que la da
    period: Decimal | None = None                            # el de las señales, si las hay

    def ref(self, name: str) -> str:
        return self.renamed.get(name.upper(), name)


def load(r: Rig, probes: list[str], tails: dict[str, str] | None = None, text: str | None = None, waves: bool = False) -> Loaded:
    """``tails``: lo que va detrás de los nodos de algunas fuentes (su señal). ``text``: otra netlist (la de antes de t = 0).
    ``waves``: se dejan las formas de onda; sin ellas cada fuente vale su continua."""
    from academic_core.domain.circuits.circuits.ondas_spice import sin_ondas
    from academic_core.domain.circuits.circuits.resolutor import _circuito
    lines = K.read(text)[0] if text else r.lines
    lines = [replace(x, tail=tails[x.ref]) if tails and x.ref in tails else x for x in lines]
    used = {n.lower() for x in lines for n in x.nodes} | {x.ref.lower() for x in lines}

    def fresh(base: str) -> str:
        while base.lower() in used:
            base += "_"
        used.add(base.lower())
        return base
    where, more = {}, []
    for p in probes:
        if p.startswith("V("):
            where[p] = p[2:-1]
            continue
        ref = r.line(p[2:-1]).ref
        k = next((k for k, x in enumerate(lines) if x.ref == ref), None)
        if k is None:
            continue
        x, mid, out, meter = lines[k], fresh(f"m_{ref}"), fresh(f"i_{ref}"), fresh(f"Vamp_{ref}")
        lines[k] = replace(x, nodes=[mid, *x.nodes[1:]])
        more += [K.Line(meter, "V", [x.nodes[0], mid], "0"), K.Line(fresh(f"Hamp_{ref}"), "H", [out, "0"], f"{meter} 1")]
        where[p] = out
    try:
        circuit, _notes, renamed = _circuito(K.write([*lines, *more], r.extra))
    except Exception as exc:
        raise RigError(pretty(str(exc))) from exc
    found = Loaded(circuit if waves else sin_ondas(circuit), {k.upper(): v for k, v in renamed.items()}, {}, where)
    found.signs = {x.ref: -1 if x.kind == "I" else 1 for x in lines}
    return found


def coarse(exc: Exception) -> bool:
    """¿Es de los errores que se arreglan con un paso más corto?"""
    return "difieren" in str(exc) or "oscilación" in str(exc)


def execute(circuit, kind: str, params: dict, finer_first: bool = False):
    """``corre`` con el motor rápido y, si no puede con el circuito, con el exacto. ``finer_first``: si lo que falla es el paso, se dice
    en vez de pasar al exacto, que con ese mismo paso tarda cien veces más y suele fallar igual."""
    from academic_core.domain.circuits.circuits.sim_control import SimulacionCancelada, SimulacionTiempoAgotado
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    from academic_core.domain.circuits.mna.rapido import NoSoportado, SingularRapido
    try:
        return corre(circuit, Analisis(kind, {**params, "motor": "rapido"}))
    except (SimulacionCancelada, SimulacionTiempoAgotado):
        raise
    except (NoSoportado, SingularRapido, ValueError, ArithmeticError) as exc:
        if finer_first and coarse(exc):
            raise
        return corre(circuit, Analisis(kind, {**params, "motor": "exacto"}))


__all__ = ["MAX_PROBES", "SHAPES", "UNITS", "Loaded", "Rig", "RigError", "Wave", "coarse", "default_probes", "execute", "load", "mega_notes", "number",
           "positive", "rig", "round_nice", "shape_of", "wave_of", "written"]
