# SPDX-License-Identifier: MIT
"""Los tiempos entre un procesador y su memoria (UI-11): cada camino, su margen, las esperas que hacen falta y el reloj más rápido.

Todo en ns y en el peor caso: lo que empieza una cuenta llega lo más tarde posible y lo que la acaba, lo antes posible (o al
revés, si hay que aguantar). Las esperas son ciclos enteros que se meten después de bajar RD o WR y antes de que suban."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from fractions import Fraction
from math import ceil, floor

from academic_core.errors import ValidationError

MAX_WAITS = 31
# las señales del procesador: en qué ciclo cambian y cuánto tardan
SIGNALS = (("addr", "Sale la dirección"), ("rd", "Baja RD"), ("rdEnd", "Sube RD"), ("look", "Se lee el dato"), ("wr", "Baja WR"), ("wrEnd", "Sube WR"), ("data", "Sale el dato a escribir"))
READ = (("aa", "tAA", "De la dirección al dato"), ("ce", "tCE", "Del CS al dato"), ("oe", "tOE", "De RD al dato"), ("ar", "tAR", "Dirección antes de RD"), ("cr", "tCSR", "CS antes de RD"), ("rp", "tRP", "Ancho de RD"), ("ra", "tRA", "Dirección después de RD"), ("oh", "tOHZ mín.", "Aguanta el dato tras RD"), ("rc", "tRC", "Ciclo de lectura"))
WRITE = (("wp", "tWP", "Ancho de WR"), ("aw", "tAW", "Dirección hasta el final de WR"), ("cw", "tCW", "CS hasta el final de WR"), ("dw", "tDW", "Dato antes de que suba WR"), ("dh", "tDH", "Dato después de WR"), ("as_", "tAS", "Dirección antes de WR"), ("cs", "tCSW", "CS antes de WR"), ("wa", "tWR", "Dirección después de WR"), ("wc", "tWC", "Ciclo de escritura"))
GLUE = (("dec", "Decodificador"), ("latch", "Registro de direcciones"), ("buf", "Buffer de datos"))
_NAMES = dict(SIGNALS) | {k: s for k, s, _t in READ + WRITE} | dict(GLUE) | {"setup": "Antes de leer (setup)", "hold": "Después de leer (hold)", "rdWide": "Ancho de RD", "wrWide": "Ancho de WR", "keep": "Aguanta el dato tras WR", "clock": "Reloj", "cycles": "Ciclos"}


@dataclass(frozen=True)
class Link:
    """Lo que dicen las dos hojas de datos, como se ha escrito. Lo que está en blanco no se mira."""
    clock: str = "5 MHz"
    cycles: str = "4"
    signals: dict = field(default_factory=dict)             # señal → (ciclo en el que cambia, retardo «mín-máx»)
    cpu: dict = field(default_factory=dict)                 # setup, hold, rdWide, wrWide, keep
    memory: dict = field(default_factory=dict)
    glue: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Row:
    key: str
    name: str
    how: str                                                # la cuenta de lo que hay
    need: Fraction
    has: Fraction                                           # sin esperas
    waits: bool                                             # cada espera le da un ciclo más
    per: Fraction                                           # cuántos periodos lleva dentro

    def margin(self, waits: int, period: Fraction) -> Fraction:
        return self.has - self.need + (waits * period if self.waits else 0)


@dataclass(frozen=True)
class Side:
    rows: tuple[Row, ...]
    waits: int                                              # las que hacen falta para lo que se arregla esperando
    stuck: tuple[Row, ...]                                  # lo que no se arregla esperando


@dataclass(frozen=True)
class Marks:
    """Los instantes, sin esperas, para el dibujo."""
    period: Fraction
    cycles: int
    at: dict                                                # señal → (antes, después)
    late: dict                                              # lo que añade cada pieza


@dataclass(frozen=True)
class Report:
    read: Side
    write: Side
    marks: Marks


def number(text: str, what: str) -> Fraction:
    t = text.strip().lower().removesuffix("ns").strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,7}(\.\d{1,6})?", t):
        raise ValidationError(f"{what}: escribe un número, en ns.")
    return Fraction(t)


def span(text: str, what: str) -> tuple[Fraction, Fraction]:
    """«10-165»: entre 10 y 165. Un solo número es el máximo, y el mínimo es 0."""
    parts = re.split(r"\s*(?:-|–|\.\.|…|\ba\b)\s*", text.strip()) if text.strip() else ["0"]
    if len(parts) > 2 or not all(parts):
        raise ValidationError(f"{what}: escribe el mínimo y el máximo, como 10-165.")
    lo, hi = (Fraction(0), number(parts[0], what)) if len(parts) == 1 else (number(p, what) for p in parts)
    if lo > hi:
        raise ValidationError(f"{what}: el mínimo no puede pasar del máximo.")
    return lo, hi


def width(text: str, what: str) -> tuple[Fraction, Fraction]:
    """«2T-75» → (2, −75)."""
    t = text.replace(" ", "").replace(",", ".").replace("−", "-").upper().removesuffix("NS")
    if not re.fullmatch(r"[+-]?(\d{1,7}(\.\d{1,6})?T?|T)([+-](\d{1,7}(\.\d{1,6})?T?|T))*", t):
        raise ValidationError(f"{what}: escribe los ns, o con el periodo, como 2T-75.")
    k = c = Fraction(0)
    for sign, body in re.findall(r"([+-]?)([\d.]*T|[\d.]+)", t):
        v = Fraction(body.rstrip("T") or 1) * (-1 if sign == "-" else 1)
        k, c = (k + v, c) if body.endswith("T") else (k, c + v)
    return k, c


def period(text: str) -> Fraction:
    """El reloj, en MHz o en ns."""
    m = re.fullmatch(r"(\d{1,7}(?:[.,]\d{1,6})?)\s*(ghz|mhz|khz|hz|ns|)", text.strip().lower())
    v = Fraction(m[1].replace(",", ".")) if m else Fraction(0)
    if not v:
        raise ValidationError("Reloj: escribe la frecuencia, como 5 MHz, o el periodo, como 200 ns.")
    return v if m[2] == "ns" else 1000 / (v * {"ghz": 1000, "mhz": 1, "": 1, "khz": Fraction(1, 1000), "hz": Fraction(1, 10**6)}[m[2]])


def _cycle(text: str, what: str, top: int) -> Fraction:
    """«T3» o «3,5»: periodos desde el principio del primer ciclo."""
    t = text.strip().upper().removeprefix("T").replace(",", ".")
    if not re.fullmatch(r"\d{1,2}(\.(0|5|25|50|75))?", t) or not 1 <= Fraction(t) <= top + 1:
        raise ValidationError(f"{what}: el ciclo va de 1 a {top + 1}, y vale medio ciclo, como 2,5.")
    return Fraction(t) - 1


def say(v: Fraction) -> str:
    t = f"{float(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return "0" if t in ("-0", "") else t.replace("-", "−")


def study(x: Link) -> Report:
    p = period(x.clock)
    if not re.fullmatch(r"\d{1,2}", x.cycles.strip()) or not 1 <= int(x.cycles) <= 16:
        raise ValidationError("Ciclos: escribe cuántos dura un acceso sin esperas, de 1 a 16.")
    n = int(x.cycles)
    at: dict[str, tuple[Fraction, Fraction, Fraction]] = {}  # señal → (periodos, mín, máx)
    for k, name in SIGNALS:
        cycle, delay = x.signals.get(k, ("", ""))
        if cycle.strip():
            at[k] = (_cycle(cycle, name, n), *(span(delay, name) if k != "look" else (Fraction(0), Fraction(0))))
        elif k == "addr":
            raise ValidationError("Di en qué ciclo sale la dirección.")
    for a, b in (("rd", "rdEnd"), ("rd", "look"), ("wr", "wrEnd")):
        if a in at and b in at and at[a][0] >= at[b][0]:
            raise ValidationError(f"«{_NAMES[a]}» tiene que ir antes que «{_NAMES[b]}».")
    get = lambda d, k: number(d[k], _NAMES[k]) if d.get(k, "").strip() else None  # noqa: E731
    glue = {k: get(x.glue, k) or Fraction(0) for k, _n in GLUE}
    lines = {k: width(x.cpu[k], _NAMES[k]) for k in ("rdWide", "wrWide", "keep") if x.cpu.get(k, "").strip()}
    setup, hold = get(x.cpu, "setup") or Fraction(0), get(x.cpu, "hold")

    def row(key: str, name: str, plus: tuple, minus: tuple, need: Fraction | None, waits: bool, extra=()) -> Row | None:
        """De ``minus`` (periodos, retardo) a ``plus``, quitando lo que tardan las piezas de ``extra``."""
        if need is None:
            return None
        k, c = plus[0] - minus[0], plus[1] - minus[1] - sum(extra)
        terms = [f"{say(k)} · {say(p)}" if k != 1 else say(p)] if k else []
        terms += [f"+ {say(plus[1])}"] if plus[1] > 0 else [f"− {say(-plus[1])}"] if plus[1] < 0 else []
        terms += [f"− {say(e)}" for e in (minus[1], *extra) if e]
        return Row(key, name, " ".join(terms).removeprefix("+ ") or "0", need, k * p + c, waits, k)

    def when(k: str, late: bool) -> tuple[Fraction, Fraction]:
        return at[k][0], at[k][2] if late else at[k][1]
    start, nxt = when("addr", True), (at["addr"][0] + n, at["addr"][1])
    way, sel = (glue["latch"],), (glue["latch"], glue["dec"])
    title = {k: t for k, _s, t in READ + WRITE}
    m = {k: get(x.memory, k) for k in title}
    read: list[Row | None] = []
    if "look" in at:
        back = [e for e in (glue["buf"], setup)]
        read += [row("aa", title["aa"], when("look", False), start, m["aa"], True, (*way, *back)), row("ce", title["ce"], when("look", False), start, m["ce"], True, (*sel, *back))]
        read.append(row("oe", title["oe"], when("look", False), when("rd", True), m["oe"], True, back) if "rd" in at else None)
    if "rd" in at:
        read += [row("ar", title["ar"], when("rd", False), start, m["ar"], False, way), row("cr", title["cr"], when("rd", False), start, m["cr"], False, sel)]
    if "rd" in at and "rdEnd" in at:
        read.append(row("rp", title["rp"], lines["rdWide"], (0, 0), m["rp"], True) if "rdWide" in lines else row("rp", title["rp"], when("rdEnd", False), when("rd", True), m["rp"], True))
    if "rdEnd" in at:
        read.append(row("ra", title["ra"], nxt, when("rdEnd", True), m["ra"], False))
        if hold is not None and "look" in at:
            read.append(row("oh", "El dato aguanta tras leerlo", (at["rdEnd"][0], at["rdEnd"][1] + (m["oh"] or 0)), when("look", False), hold, False))
    read.append(row("rc", title["rc"], (Fraction(n), Fraction(0)), (0, 0), m["rc"], True))
    write: list[Row | None] = []
    if "wrEnd" in at:
        up = when("wrEnd", False)
        if "wr" in at:
            write.append(row("wp", title["wp"], lines["wrWide"], (0, 0), m["wp"], True) if "wrWide" in lines else row("wp", title["wp"], up, when("wr", True), m["wp"], True))
        write += [row("aw", title["aw"], up, start, m["aw"], True, way), row("cw", title["cw"], up, start, m["cw"], True, sel)]
        if "data" in at:
            write.append(row("dw", title["dw"], up, when("data", True), m["dw"], True, (glue["buf"],)))
        write.append(row("dh", title["dh"], lines.get("keep", (0, 0)), (0, 0), m["dh"], False) if "keep" in lines else None)
    if "wr" in at:
        write += [row("as_", title["as_"], when("wr", False), start, m["as_"], False, way), row("cs", title["cs"], when("wr", False), start, m["cs"], False, sel)]
    if "wrEnd" in at:
        write.append(row("wa", title["wa"], nxt, when("wrEnd", True), m["wa"], False))
    write.append(row("wc", title["wc"], (Fraction(n), Fraction(0)), (0, 0), m["wc"], True))

    def side(rows: list[Row | None]) -> Side:
        have = tuple(r for r in rows if r is not None)
        return Side(have, max((ceil(-r.margin(0, p) / p) for r in have if r.waits and r.margin(0, p) < 0), default=0), tuple(r for r in have if not r.waits and r.margin(0, p) < 0))
    out = Report(side(read), side(write), Marks(p, n, at, glue | {"setup": setup, "aa": m["aa"], "ce": m["ce"], "oe": m["oe"], "oh": m["oh"], "keep": lines.get("keep")}))
    if max(out.read.waits, out.write.waits) > MAX_WAITS:
        raise ValidationError(f"Harían falta más de {MAX_WAITS} esperas: revisa los tiempos.")
    return out


def fastest(rows: tuple[Row, ...], waits: int, p: Fraction) -> Fraction | None:
    """El periodo más corto con el que todo cumple; 0 si vale cualquiera, ``None`` si ninguno (con el reloj no se arregla)."""
    low = Fraction(0)
    for r in rows:
        k, c = r.per + (waits if r.waits else 0), r.has - r.per * p
        if k <= 0:
            if c + k * p < r.need:
                return None
        else:
            low = max(low, (r.need - c) / k)
    return low


def room(r: Row, waits: int, p: Fraction) -> Fraction:
    """Lo que se le puede dejar tardar a la memoria por ese camino."""
    return r.margin(waits, p) + r.need


def floor_tenth(v: Fraction) -> Fraction:
    """Una frecuencia o un tiempo máximo, hacia abajo."""
    return Fraction(floor(v * 100), 100)


def put(x: Link, group: str, key: str, text: str, col: int = 0) -> Link:
    """El mismo caso con un dato cambiado."""
    if group == "signals":
        now = list(x.signals.get(key, ("", "")))
        now[col] = text
        return replace(x, signals={**x.signals, key: tuple(now)})
    if group in ("cpu", "memory", "glue"):
        return replace(x, **{group: {**getattr(x, group), key: text}})
    return replace(x, **{key: text})


# la dirección pasa por un registro que se abre al empezar el ciclo siguiente: de ahí su mínimo de 0
_8088 = {"addr": ("1", "0-110"), "rd": ("2", "10-165"), "rdEnd": ("4", "10-150"), "look": ("4", ""), "wr": ("2", "10-110"), "wrEnd": ("4", "10-110"), "data": ("2", "10-110")}
_8088_CPU = {"setup": "30", "hold": "10", "rdWide": "2T-75", "wrWide": "2T-60", "keep": "133-30"}
EXAMPLES = (
    ("8088 y una EPROM", Link("5 MHz", "4", _8088, _8088_CPU, {"aa": "450", "ce": "450"}, {"dec": "12"})),
    ("8088 y un puerto serie", Link("5 MHz", "4", _8088, _8088_CPU, {"oe": "60", "ar": "30", "cr": "30", "rp": "125", "ra": "20", "oh": "0", "rc": "280", "wp": "100", "as_": "30", "cs": "30", "wa": "20", "dw": "30", "dh": "30", "wc": "280"}, {"dec": "15"})),
    ("SH7239 y una SRAM", Link("40 MHz", "3", {"addr": ("1", "1-18"), "rd": ("2,5", "1-18"), "rdEnd": ("3,5", "1-18"), "look": ("4", ""), "wr": ("2,5", "1-18"), "wrEnd": ("3,5", "1-18"), "data": ("2", "18")}, {"setup": "30,5"}, {"aa": "70", "ce": "70", "oe": "35", "rc": "70", "cw": "65", "dw": "30", "wc": "70"}, {})),
)

__all__ = ["EXAMPLES", "GLUE", "Link", "MAX_WAITS", "Marks", "READ", "Report", "Row", "SIGNALS", "Side", "WRITE", "fastest", "floor_tenth", "number", "period", "put", "room", "say", "span", "study", "width"]
