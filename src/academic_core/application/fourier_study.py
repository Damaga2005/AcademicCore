# SPDX-License-Identifier: MIT
"""La pantalla «Señales y Fourier»: una señal escrita, o la base de una periódica, y su espectro con los pasos.

Los números salen de integrar a trozos exactos (``domain.signals.exact_fourier``). La fórmula que se enseña es otra cuenta,
la de la tabla o la de los saltos, y se compara con la primera; las dos se comparan además con una integración numérica de
la señal tal como se ha escrito."""

from __future__ import annotations

import ast
import cmath
import math
import operator
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.application.discrete_system import Line, _count, _sum, angle, num, sup
from academic_core.domain.signals import exact_fourier as F
from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals.continuous_text import Item, Wave, read_wave
from academic_core.domain.signals.errors import SignalsError

TAU = 2 * math.pi
INF = math.inf
#: (id, nombre, señal, periodo, unidad)
EXAMPLES = (
    ("pulses", "Tren de pulsos", "4Π((t + T/4)/(T/2))", "10", "ms"),
    ("rectified", "Media onda", "8cos(2πt/T)·Π(t/(T/2))", "0,2", "ms"),
    ("triangles", "Triángulos", "2Λ(t/(T/4))", "4", "ms"),
    ("saw", "Diente de sierra", "t/T·Π((t − T/2)/T)", "1", "s"),
    ("tones", "Suma de cosenos", "3 + 4cos(2π·2t) + 2sen(2π·6t)", "", "s"),
    ("pulse", "Un pulso", "2Π((t − 1)/2)", "", "s"),
    ("decay", "Exponencial", "e^(−2t)·u(t)", "", "ms"),
    ("burst", "Ráfaga", "Λ(t/2)·cos(2π·5t)", "", "ms"),
    ("sinc", "Banda limitada", "10·sinc(10t)", "", "ms"),
)
UNITS = {"s": "Hz", "ms": "kHz", "µs": "MHz", "ns": "GHz"}
FILTERS = (("none", "Sin filtro"), ("low", "Paso bajo ideal"), ("high", "Paso alto ideal"), ("band", "Paso banda ideal"), ("stop", "Banda eliminada ideal"), ("rclow", "RC paso bajo"), ("rchigh", "RC paso alto"))
VIEWS = (("size", "|X|"), ("db", "En dB"), ("phase", "Fase"), ("density", "Densidad"))
MOST_TERMS = 200


@dataclass
class Study:
    periodic: bool = False
    kpi: list[dict] = field(default_factory=list)
    pieces: list[list[str]] = field(default_factory=list)                   # tramo, expresión
    transform: list[dict] = field(default_factory=list)                     # {title, text}
    series: list[dict] = field(default_factory=list)
    table: list[list[str]] = field(default_factory=list)
    power: list[dict] = field(default_factory=list)
    correlation: list[dict] = field(default_factory=list)
    partial: list[dict] = field(default_factory=list)
    filtered: list[dict] = field(default_factory=list)
    filter_error: str = ""
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)              # x, size, db, phase, density, corr, y
    band: float = 1.0                                                       # hasta dónde se dibuja el espectro, a cada lado
    code: str = ""
    error: str = ""


# --------------------------------------------------------------------------- #
# Escritura
# --------------------------------------------------------------------------- #

def exact(v: float) -> str:
    """Un número que viene de una cuenta: fracción corta, múltiplo de π o cuatro cifras."""
    if isinstance(v, Fraction):
        return num(v)
    if not math.isfinite(v) or v == 0:
        return num(v)
    short = Fraction(v).limit_denominator(999)
    if abs(float(short) - v) <= 1e-12 * abs(v):
        return num(short)
    for scale, text in ((math.pi, "{}π"), (1 / math.pi, "{}/π"), (math.pi ** 2, "{}π²"), (1 / math.pi ** 2, "{}/π²")):
        q = Fraction(v / scale).limit_denominator(99)
        if q and abs(q.numerator) <= 400 and abs(float(q) * scale - v) <= 1e-12 * abs(v):
            top, low = abs(q.numerator), q.denominator
            sign = "−" if q < 0 else ""
            if "/" in text:
                return f"{sign}{top}/{'(' + str(low) if low > 1 else ''}{text[3:]}{')' if low > 1 else ''}"
            return f"{sign}{'' if top == 1 else top}{text[2:]}{'/' + str(low) if low > 1 else ''}"
    return num(v)


def _wrap(text: str) -> str:
    return f"({text})" if "/" in text else text


def _over(T) -> str:
    """Dividido por T."""
    text = exact(T)
    return "" if text == "1" else f"/{text if text.replace(',', '').isdigit() else f'({text})'}"


def _by(k, letter: str) -> str:
    """``k·letra``, y ``letra/3`` si k = 1/3."""
    if letter[0] == "π":
        for flip, rest in ((k * math.pi, letter[1:]), (k / math.pi, "π²" + letter[1:])):          # (1/π)·πt es t
            q = Fraction(flip).limit_denominator(99)
            if q and abs(float(q) - flip) <= 1e-12 * abs(flip):
                return _by(q, rest)
    q = Fraction(k).limit_denominator(999)
    if q and abs(float(q) - k) <= 1e-12 * abs(k):
        if q == 1:
            return letter
        if q.numerator == 1 and q.denominator <= 99:
            return f"{letter}/{q.denominator}"
        if q.denominator <= 99 and "/" in num(q):
            return f"{q.numerator}{letter}/{q.denominator}"
    size = exact(k)
    return f"{_wrap(size)}{'·' if 'π' in size or '/' in size or '10' in size and '⁻' in size else ''}{letter}"


def _polar(z: complex) -> str:
    if abs(z) < 1e-13:
        return "0"
    phase = cmath.phase(z)
    return exact(abs(z)) + ("" if abs(phase) < 1e-10 else f"·e^({'−' if phase < 0 else ''}j{angle(abs(phase)).replace(' rad', '')})")


def _cart(z: complex, size: float) -> str:
    re, im = (v if abs(v) > 1e-11 * size else 0.0 for v in (z.real, z.imag))
    if not im:
        return exact(re)
    tail = f"j{_wrap(exact(abs(im)))}" if abs(im) != 1 else "j"
    return ("−" if im < 0 else "") + tail if not re else f"{exact(re)} {'−' if im < 0 else '+'} {tail}"


def _turn(phase: float, k: int) -> str:
    """La fase de a_k y, con el signo de abajo, la de a_−k."""
    if abs(phase) < 1e-9:
        return "0"
    if abs(abs(phase) - math.pi) < 1e-9 or not k:
        return angle(abs(phase))
    return ("∓" if phase < 0 else "±") + angle(abs(phase))


def _factor(z: complex) -> tuple[float, str]:
    """|z| con su signo, y lo que falta: ``j``, ``e^(jφ)`` o nada."""
    size, phase = abs(z), cmath.phase(z)
    for turn, sign, text in ((0.0, 1, ""), (math.pi, -1, ""), (-math.pi, -1, ""), (math.pi / 2, 1, "j"), (-math.pi / 2, -1, "j")):
        if abs(phase - turn) < 1e-10:
            return sign * size, text
    return size, f"e^({'−' if phase < 0 else ''}j{angle(abs(phase)).replace(' rad', '')})"


# --------------------------------------------------------------------------- #
# La fórmula de X(f), o de a_k con f = k/T, junto con su valor
# --------------------------------------------------------------------------- #

@dataclass
class Formula:
    text: str
    at: Callable[[float], complex]
    how: str


def _turning(t0, q: float, letter: str) -> str:
    """``e^(−j2π·t₀·q·letra)``."""
    v = float(t0) * q
    if letter == "k":                                     # k es entero: las vueltas completas no cuentan
        v = -((0.5 - v) % 1 - 0.5)
        v = 0.0 if abs(v) < 1e-13 else v
    if not v:
        return ""
    sign = "" if v < 0 else "−"
    return f"e^({sign}j{_by(2 * abs(v), 'π' + letter)})"


def _entry(i: Item, q, letter: str) -> str:
    """Un sumando de la tabla. Con ``letter`` = k, q = 1/T y todo va dividido por T."""
    name, *v = i.win                                                                     # type: ignore[misc]
    f0, k = i.s.imag / TAU, float(q)
    t0 = {"rect": 0, "tri": 0, "u": 0, "delta": 0, "abs": 1, "sinc": 1, "sinc2": 1}[name]
    t0 = v[t0]
    size, turn = _factor(i.c * cmath.exp(1j * TAU * f0 * float(t0)))
    scale = k if letter == "k" else 1.0
    shift = f0 / k
    var = letter if abs(shift) < 1e-12 else f"({letter} {'−' if shift > 0 else '+'} {exact(abs(shift))})"
    if name in ("rect", "tri"):
        body, front = f"sinc{'²' if name == 'tri' else ''}({_by(float(v[1]) * k, var) if float(v[1]) * k != 1 else _by(1, var).strip('()')})", float(v[1])
    elif name == "u":
        body, front = f"1/({exact(-i.s.real)} + j{_by(2 * k, 'π' + var)})", math.exp(i.s.real * float(t0))
    elif name == "delta":
        body, front = "", 1.0
    elif name == "abs":
        a = float(v[0])
        body, front = f"1/({exact(a * a)} + ({_by(2 * k, 'π' + var)})²)", 2 * a
    else:
        body, front = f"{'Π' if name == 'sinc' else 'Λ'}({_by(k / float(v[0]), var)})", 1 / float(v[0])
    size *= front * scale
    text = _wrap(exact(abs(size)))
    if body.startswith("1/("):
        body = text + body[1:]
        text = ""
    elif text == "1" and (turn or body or _turning(t0, k, letter)):
        text = ""
    return ("−" if size < 0 else "+") + "·".join(p for p in (text, turn, body, _turning(t0, k, letter)) if p)


def _chain(rows: list[str]) -> str:
    out = ""
    for i, r in enumerate(rows):
        if i == 8:
            return f"{out} + … ({len(rows)} términos)"
        out += (" − " if r[0] == "−" else " + ") + r[1:] if i else ("−" if r[0] == "−" else "") + r[1:]
    return out


def _spin_down(v: complex) -> str:
    return "" if not v else f"e^({_rate(-v)})"


def _rate(s: complex) -> str:
    """Un exponente constante."""
    parts = []
    if s.real:
        parts.append(("−" if s.real < 0 else "+", exact(abs(s.real))))
    if s.imag:
        parts.append(("−" if s.imag < 0 else "+", "j" + exact(abs(s.imag))))
    text = " ".join(f"{a} {b}" for a, b in parts)
    return text[2:] if text.startswith("+") else "−" + text[2:]


def _jumps(bits: P.Bits) -> list[tuple[int, object, float]]:
    """(orden de la derivada, instante, salto) de una señal a trozos polinómicos."""
    out = []
    top = max(b.m for b in bits)
    for e in P.edges(bits):
        t = float(e)
        for order in range(top + 1):
            jump = sum((b.c * math.perm(b.m, order) * t ** (b.m - order) * (1 if b.lo == e else -1) for b in bits if e in (b.lo, b.hi) and b.m >= order), 0j)
            if abs(jump) > 1e-12 * max(abs(b.c) for b in bits):
                out.append((order, e, jump.real))
    return out


def formula(w: Wave, bits: P.Bits, T=None) -> Formula | None:
    """La expresión de X(f), o la de a_k si se da T. ``bits`` son los trozos que se transforman."""
    letter, q = ("k", 1 / T) if T else ("f", 1.0)
    scale = float(q) if T else 1.0
    items = tuple(i for i in w.items or () if i.win)
    if F.tabled(w.items) and items and len(items) <= 40:
        rows = [_entry(i, q, letter) for i in items]
        shifted = any(i.s.imag for i in items)
        how = "De la tabla: " + ", ".join(dict.fromkeys({"rect": "Π(t/w) ↔ w·sinc(wf)", "tri": "Λ(t/w) ↔ w·sinc²(wf)", "u": "e^(−at)·u(t) ↔ 1/(a + j2πf)", "abs": "e^(−a|t|) ↔ 2a/(a² + (2πf)²)", "sinc": "sinc(Bt) ↔ (1/B)·Π(f/B)", "sinc2": "sinc²(Bt) ↔ (1/B)·Λ(f/B)", "delta": "δ(t) ↔ 1"}[i.win[0]] for i in items))   # type: ignore[index]
        if any(float(i.win[2] if i.win[0] in ("abs", "sinc", "sinc2") else i.win[1]) for i in items):                                                                                                                         # type: ignore[index]
            how += "; retrasar t₀ multiplica por e^(−j2πft₀)"
        if shifted:
            how += "; multiplicar por cos(2πf₀t) deja la mitad en f₀ y la mitad en −f₀"
        return Formula(_chain(rows), lambda f: F.by_table(items, f) * scale, how + ".")
    if w.band or w.deltas:
        return None
    if any(b.forever for b in bits):
        return None
    if all(not b.s for b in bits):
        jumps = _jumps(bits)
        if T:
            met: dict[tuple, float] = {}
            for order, t, size in jumps:
                key = (order, round(float(t % T) / float(T), 12) % 1)
                met[key] = met.get(key, 0.0) + size
            most = max(map(abs, met.values()))
            jumps = [(order, t * float(T), size) for (order, t), size in sorted(met.items()) if abs(size) > 1e-12 * most]
        rows = []
        for order, t, size in jumps:
            low = f"(j{_by(2 * float(q), 'π' + letter)})" + (sup(order + 1) if order else "")
            rows.append(("−" if size < 0 else "+") + "·".join(p for p in ("" if abs(size) * scale == 1 and _turning(t, float(q), letter) else _wrap(exact(abs(size) * scale)), _turning(t, float(q), letter)) if p) + "/" + low)
        zero = P.transform(bits, 0.0) * scale

        def at(f: float) -> complex:
            return zero if not f else scale * sum(size * cmath.exp(-1j * TAU * f * float(t)) / (1j * TAU * f) ** (order + 1) for order, t, size in jumps)
        return Formula(f"{_chain(rows)}; en {letter} = 0 vale {exact(zero.real)}", at, "Derivando hasta que solo quedan δ: un salto J de la derivada m en t₀ aporta J·e^(−j2πft₀)/(j2πf)" + "^(m+1).")
    if all(not b.m for b in bits):
        rows = []
        for b in bits:
            low = f"(j{_by(2 * float(q), 'π' + letter)} {'−' if b.s.real > 0 or not b.s.real and b.s.imag > 0 else '+'} {_rate(b.s if b.s.real > 0 or not b.s.real and b.s.imag > 0 else -b.s)})"
            ends = [(b.lo, 1), (b.hi, -1)]
            for e, sign in ends:
                if abs(e) == INF:
                    continue
                size, turn = _factor(b.c * sign * scale * cmath.exp(b.s * float(e)))
                rows.append(("−" if size < 0 else "+") + "·".join(p for p in (_wrap(exact(abs(size))), turn, _turning(e, float(q), letter)) if p) + "/" + low)

        def edges(f: float) -> complex:
            out = 0j
            for b in bits:
                p = 1j * TAU * f - b.s
                if abs(p) < 1e-9:
                    return P.transform(bits, f) * scale
                out += b.c * scale * sum(sign * cmath.exp(-p * float(e)) for e, sign in ((b.lo, 1), (b.hi, -1)) if abs(e) != INF) / p
            return out
        return Formula(_chain(rows), edges, "Integrando cada tramo: ∫ e^(st)·e^(−j2πft) dt = −e^(−(j2πf − s)t)/(j2πf − s), entre los extremos.")
    return None


def _plus_first(rows: list) -> list:
    """«1 − e^(−2t)» mejor que «−e^(−2t) + 1»."""
    i = next((i for i, r in enumerate(rows) if r[0] > 0), 0)
    return [rows[i], *rows[:i], *rows[i + 1:]] if rows else rows


def _terms(bits: list[P.Bit]) -> str:
    """Los trozos de un tramo, como cuenta en t."""
    rows: list[tuple[float, str]] = []
    done = set()
    for i, b in enumerate(bits):
        if i in done:
            continue
        power = "" if not b.m else "t" if b.m == 1 else f"t{sup(b.m)}"
        grow = "e^t" if b.s.real == 1 else f"e^({'−' if b.s.real < 0 else ''}{_by(abs(b.s.real), 't')})" if b.s.real else ""
        if b.s.imag:
            mate = next((j for j in range(i + 1, len(bits)) if j not in done and bits[j].m == b.m and abs(bits[j].s - b.s.conjugate()) < 1e-9 * abs(b.s)), None)
            if mate is not None:
                done.add(mate)
            turn, w = (cmath.phase(b.c), b.s.imag) if b.s.imag > 0 else (-cmath.phase(b.c), -b.s.imag)
            size, name = 2 * abs(b.c), "cos"
            if abs(abs(turn) - math.pi / 2) < 1e-10:
                size, name, turn = (size if turn < 0 else -size), "sen", 0.0
            elif abs(abs(turn) - math.pi) < 1e-10:
                size, turn = -size, 0.0
            inside = _by(w / math.pi, "πt") + ("" if abs(turn) < 1e-10 else f" {'−' if turn < 0 else '+'} {angle(abs(turn))}")
            rows.append((size, "·".join(p for p in (power, grow, f"{name}({inside})") if p)))
        else:
            rows.append((b.c.real, "·".join(p for p in (power, grow) if p)))
    rows.sort(key=lambda r: (r[1] == "", r[1].count("t")), reverse=False)
    rows = _plus_first(rows)
    return "0" if not rows else _sum([(Fraction(c).limit_denominator(999) if abs(float(Fraction(c).limit_denominator(999)) - c) < 1e-12 * abs(c) else c, what) for c, what in rows])


def _pieces(bits: P.Bits) -> list[list[str]]:
    marks = [-INF, *P.edges(bits), INF]
    out = []
    for lo, hi in zip(marks, marks[1:], strict=False):
        inside = [b for b in bits if b.lo <= lo and b.hi >= hi]
        if not inside:
            continue
        where = "siempre" if lo == -INF and hi == INF else f"t < {exact(hi)}" if lo == -INF else f"t > {exact(lo)}" if hi == INF else f"{exact(lo)} < t < {exact(hi)}"
        out.append([where, _terms(inside)])
    return out


# --------------------------------------------------------------------------- #
# Integración numérica, para comprobar
# --------------------------------------------------------------------------- #

_NODES = ((0.1834346424956498, 0.3626837833783620), (0.5255324099163290, 0.3137066458778873), (0.7966664774136267, 0.2223810344533745), (0.9602898564975363, 0.1012285362903763))


def _numeric(f: Callable[[float], complex], marks: list[float], step: float) -> complex:
    """Gauss de 8 puntos entre marcas, con paneles de ``step`` como mucho."""
    total = 0j
    for a, b in zip(marks, marks[1:], strict=False):
        n = min(4000, max(2, math.ceil((b - a) / step)))
        h = (b - a) / n
        for i in range(n):
            mid = a + h * (i + 0.5)
            total += h / 2 * sum(w * (f(mid - x * h / 2) + f(mid + x * h / 2)) for x, w in _NODES)
    return total


def _span(w: Wave) -> tuple[float, float, float]:
    """(desde, hasta, duración característica) de lo que importa de una señal que no se repite."""
    marks = [float(e) for e in P.edges(w.bits)] + [float(t) for t, _c in w.deltas]
    lo, hi = min(marks, default=0.0), max(marks, default=0.0)
    tails = [6 / abs(b.s.real) for b in w.bits if b.s.real and INF in (b.hi, -b.lo)]
    if any(b.hi == INF and b.s.real for b in w.bits):
        hi += max(tails)
    if any(b.lo == -INF and b.s.real for b in w.bits):
        lo -= max(tails)
    for q in w.band:
        lo, hi = min(lo, float(q.centre) - 4 / float(min(q.widths))), max(hi, float(q.centre) + 4 / float(min(q.widths)))
    if any(not b.s.real and INF in (b.hi, -b.lo) for b in w.bits):                      # algo dura siempre
        slow = min((abs(b.s.imag) for b in w.bits if b.s.imag), default=0.0)
        more = max(3 * TAU / slow if slow else 0.0, hi - lo) or 1.0
        lo, hi = lo - more, hi + more
    return lo, hi, hi - lo or 1.0


def _shape_line(name: str, role: str, at: Callable[[float], float], marks: list[float], lo: float, hi: float, n: int = 500) -> Line:
    """Una curva con sus saltos: a cada lado de cada marca, un punto."""
    xs = {lo + (hi - lo) * i / n for i in range(n + 1)}
    gap = 1e-9 * (hi - lo)
    for m in marks:
        if lo <= m <= hi:
            xs |= {m - gap, m + gap}
    order = sorted(x for x in xs if lo <= x <= hi)
    return Line(name, role, order, [at(x) for x in order])


# --------------------------------------------------------------------------- #
# El estudio
# --------------------------------------------------------------------------- #

def _number(text: str, what: str) -> Fraction | float:
    """Un número suelto, o una cuenta como 2π."""
    try:
        v = read_wave(text).constant
    except SignalsError as e:
        raise SignalsError(e.status, f"{what}: {e.message[:1].lower()}{e.message[1:]}") from None
    if v is None or v <= 0:
        raise P.fail(f"{what} tiene que ser un número positivo")
    return v


def _check(out: Study, text: str, ok: bool, detail: str) -> None:
    out.checks.append({"text": text, "ok": bool(ok), "detail": detail})


def _zeros(p: F.Periodic, size: float) -> str:
    """Qué armónicos faltan, dicho en palabras."""
    top = 60
    gone = {k for k in range(1, top + 1) if abs(p.coefficient(k)) < 1e-11 * size}
    if not gone:
        return ""
    there = sorted(set(range(1, top + 1)) - gone)
    if len(there) <= 4 and (not there or there[-1] <= top // 2):
        return "Solo hay " + (", ".join(f"k = ±{k}" for k in there) if there else "continua") + "."
    first = min(gone)
    if gone == set(range(first, top + 1, first)):
        return "Son 0 los pares." if first == 2 else f"Son 0 los múltiplos de {first}."
    for parity, name in ((1, "impares"), (0, "pares")):
        full = set(range(2 - parity, top + 1, 2))
        kept = sorted(full - gone)
        if gone <= full and len(kept) <= 2:
            return f"Son 0 los {name}, salvo k = ±{' y ±'.join(map(str, kept))}."
    return ""


def _periodic(out: Study, w: Wave, T, unit: str, K: int, wanted: tuple[str, str, str]) -> None:
    fu, Tf = UNITS[unit], float(T)
    p = F.periodic(w, T)
    always, rest = F.lasting(w.bits)
    f0 = 1 / T
    size = max((abs(p.coefficient(k)) for k in range(41)), default=0.0)
    deltas, whole = bool(p.deltas), bool(always) and not rest and not w.deltas and not w.band
    tones = [abs(b.s.imag) * Tf / TAU for b in w.bits]
    size = max(size, *(abs(p.coefficient(round(t))) for t in tones if t < 1e5), 0.0) if tones else size
    if size == 0:
        size = 1.0
    P0 = p.power()
    a0 = p.coefficient(0).real
    shorts = [float(b.hi - b.lo) for b in p.one if b.hi - b.lo > 0]
    enough = max(MOST_TERMS, 4 * round(max(tones, default=0)) + 40, min(3000, math.ceil(20 * Tf / min(shorts, default=Tf))))
    enough = min(enough, 4000)
    if p.band:
        enough = p.reach()[-1]
    marks = [float(e) for e in sorted({Fraction(0), T, *P.edges(p.one)} if isinstance(T, Fraction) else {0.0, Tf, *P.edges(p.one)})]
    inner = [m + turn * Tf for turn in range(-2, 3) for m in marks]
    if not w.band and w.bits:
        out.pieces = _pieces(w.bits)
    # la transformada de la base
    law = None if whole else formula(w, rest)
    if whole:
        out.transform.append({"title": "Suma de sinusoides", "text": f"Se repite sola cada T = {exact(T)} {unit}: cada coseno A·cos(2πf₁t + φ) da dos coeficientes, (A/2)·e^(±jφ), en k = ±f₁·T."})
    elif law:
        out.transform += [{"title": "Transformada de la base", "text": f"X_b(f) = {law.text}"}, {"title": "De dónde sale", "text": law.how}]
    else:
        out.transform.append({"title": "Transformada de la base", "text": "No está en la tabla: se integra por partes en cada tramo. Los coeficientes son los de esa integral, sin muestrear."})
    series = None if always else formula(w, rest, T)
    if not whole:
        out.series.append({"title": "a_k = X_b(k/T)/T", "text": f"a_k = {series.text}" if series else f"a_k = X_b({_by(1 / T, 'k')}){_over(T)}, más lo que dura siempre: A en k = 0, y A/2·e^(±jφ) en ±f₁T por cada coseno" if always else f"a_k = X_b({_by(1 / T, 'k')}){_over(T)}"})
    gone = _zeros(p, size)
    if gone:
        out.series.append({"title": "Los que faltan", "text": gone})
    cuts = sorted({0.0, Tf} | {(way * m + move) % Tf for m in marks for way, move in ((1, 0.0), (-1, 0.0), (1, Tf / 2))})
    spots = [(i + 0.31) * Tf / 97 for i in range(97)] + [a + (b - a) * v for a, b in zip(cuts, cuts[1:], strict=False) if b - a > 1e-9 * Tf for v in (0.23, 0.5, 0.81)]
    values = [(p.at(t), p.at(-t), p.at(t + Tf / 2)) for t in spots]
    even, odd, half = F.symmetry(values)
    said = [t for ok, t in ((even, "es par: los a_k son reales"), (odd, "es impar: los a_k son imaginarios puros y a₀ = 0"), (half, "x(t + T/2) = −x(t): solo hay armónicos impares")) if ok] if not deltas else []
    if said:
        out.series.append({"title": "Simetría", "text": "x(t) " + "; ".join(said) + "."})
    seen = [k for k in range(1, 400) if abs(p.coefficient(k)) > 1e-11 * size][:5]
    more = len(seen) == 5 and any(abs(p.coefficient(k)) > 1e-11 * size for k in range(seen[-1] + 1, min(enough, 400) + 1))
    rows = [(a0, "")] if abs(a0) > 1e-12 * size else []
    turns = []
    for k in seen:
        c = p.coefficient(k)
        way = cmath.phase(c)
        amp = 2 * abs(c)
        if abs(abs(way) - math.pi) < 1e-9:
            amp, way = -amp, 0.0
        turns.append((amp, f"cos({_by(2 * k * f0 if isinstance(f0, Fraction) else 2 * k / Tf, 'πt')}{'' if abs(way) < 1e-9 else (' − ' if way < 0 else ' + ') + angle(abs(way))})"))
    if rows or turns:
        body = "".join(((" − " if a < 0 else " + ") if i or rows else "−" if a < 0 else "") + ("" if exact(abs(a)) == "1" else _wrap(exact(abs(a))) + "·") + t for i, (a, t) in enumerate(turns))
        out.series.append({"title": "En cosenos", "text": f"x(t) = {exact(a0) if rows else ''}{body}{' + …' if more else ''}"})
    # continuidad y caída
    if not deltas and not p.band and not whole:
        near = 1e-9 * Tf
        jumps = [abs(p.at(m + near) - p.at(m - near)) for m in marks[:-1]]
        slopes = [abs((p.at(m + 2 * near * 1e3) - p.at(m + near * 1e3)) - (p.at(m - near * 1e3) - p.at(m - 2 * near * 1e3))) / (near * 1e3) * Tf for m in marks[:-1]]
        top = max(abs(v[0]) for v in values) or 1.0
        if max(jumps) > 1e-6 * top:
            out.series.append({"title": "Cómo caen", "text": f"Como 1/k: x(t) salta (hasta {exact(round(max(jumps), 7))}). La suma de armónicos se pasa cerca del salto un 9 % de su altura por muchos que se sumen (Gibbs)."})
        elif max(slopes) > 1e-3 * top:
            out.series.append({"title": "Cómo caen", "text": "Como 1/k²: x(t) es continua, con esquinas."})
    # tabla
    total = P0 if math.isfinite(P0) else None
    so_far = 0.0
    for k in range(13):
        c = p.coefficient(k)
        part = abs(c) ** 2 * (2 if k else 1)
        so_far += part
        out.table.append([str(k) if not k else f"±{k}", exact(k * f0), exact(abs(c)) if abs(c) > 1e-11 * size else "0", "—" if abs(c) < 1e-11 * size else _turn(cmath.phase(c), k),
                          _cart(c, size), "—" if total is None else f"{num(100 * so_far / total)} %" if total else "—"])
    # potencia
    if total is None:
        out.power.append({"title": "Potencia", "text": "Con impulsos δ la potencia no es finita: todos los a_k miden lo mismo o no se apagan."})
        out.kpi = [{"name": "f₀ = 1/T", "value": f"{exact(f0)} {fu}", "note": f"T = {exact(T)} {unit}"}, {"name": "Valor medio", "value": exact(a0), "note": "a₀"}]
        reached = None
    else:
        if not p.band:
            parts = []
            for lo, hi in zip(marks, marks[1:], strict=False):
                piece = P.cut(p.one, *(Fraction(v).limit_denominator(10 ** 9) if isinstance(T, Fraction) else v for v in (lo, hi)))
                if piece:
                    parts.append(P.inner(piece, piece).real)
            if 1 < len(parts) <= 6:
                out.power.append({"title": "En el tiempo", "text": f"P = (1/T)·∫_T x²(t) dt = ({' + '.join(exact(v) for v in parts)}){_over(T)} = {exact(P0)}"})
            else:
                out.power.append({"title": "En el tiempo", "text": f"P = (1/T)·∫_T x²(t) dt = {exact(P0)}"})
        reached = {}
        run = abs(p.coefficient(0)) ** 2
        for k in range(enough + 1):
            run += 2 * abs(p.coefficient(k)) ** 2 if k else 0
            for share in (0.9, 0.99, 0.999):
                if share not in reached and run >= share * P0 * (1 - 1e-12):
                    reached[share] = k
        out.power.append({"title": "Parseval", "text": f"P = Σ|a_k|²: hasta k = ±{min(K, enough)} suman {num(p.within(min(K, enough)))}, el {num(100 * p.within(min(K, enough)) / P0)} %."})
        said = [f"al {num(100 * s)} % " + (f"con k ≤ {k} ({num(float(k * f0))} {fu})" if k else "solo con la continua") for s, k in reached.items()]
        if said:
            out.power.append({"title": "Banda que hace falta", "text": "Llega " + ", ".join(said) + "."})
        ac, first = P0 - a0 ** 2, 2 * abs(p.coefficient(1)) ** 2
        out.kpi = [{"name": "Potencia media", "value": exact(P0), "note": f"valor eficaz {exact(math.sqrt(P0))}"}, {"name": "Valor medio", "value": exact(a0) if abs(a0) > 1e-12 * size else "0", "note": "a₀"},
                   {"name": "f₀ = 1/T", "value": f"{exact(f0)} {fu}", "note": f"T = {exact(T)} {unit}"}]
        if first > 1e-12 * P0:
            out.kpi.append({"name": "Distorsión (THD)", "value": f"{num(100 * math.sqrt(max(0.0, ac - first) / first))} %" if ac - first > 1e-12 * P0 else "0 %", "note": "armónicos frente al primero"})
        if 0.99 in reached:
            out.kpi.append({"name": "99 % de la potencia", "value": f"k ≤ {reached[0.99]}" if reached[0.99] else "la continua", "note": f"hasta {num(float(reached[0.99] * f0))} {fu}"})
        top, low = max(v[0] for v in values), min(v[0] for v in values)
        edge = [p.at(m + s * 1e-9 * Tf) for m in marks[:-1] for s in (1, -1)]
        top, low = max(top, *edge), min(low, *edge)
        swing = max(abs(top), abs(low))
        if P0 > 0:
            out.kpi.append({"name": "Factor de cresta", "value": num(swing / math.sqrt(P0)), "note": f"pico {exact(round(swing, 6))}"})
        # suma parcial
        got = p.within(min(K, enough))
        out.partial = [{"title": f"Con {_count(K, 'armónico')}", "text": f"El error eficaz es {num(math.sqrt(max(0.0, P0 - got)) if P0 - got > 1e-12 * P0 else 0.0)}, el {num(100 * math.sqrt(max(0.0, P0 - got) / P0) if P0 - got > 1e-12 * P0 else 0.0)} % del valor eficaz."}]
    # autocorrelación
    if total is not None:
        out.correlation = [{"title": "Definición", "text": "r_x(τ) = (1/T)·∫_T x(t)·x(t + τ) dt, con el mismo periodo que x(t)."}, {"title": "En τ = 0", "text": f"r_x(0) = {exact(P0)}, la potencia."}, {"title": "En frecuencia", "text": "Su transformada es la densidad espectral, S_x(f) = Σ|a_k|²·δ(f − k/T)."}]
        single = [i for i in w.items or () if i.win and i.win[0] == "rect"]
        if len(single) == 1 == len(w.items or ()) and not single[0].s and float(single[0].win[2]) <= Tf / 2:                                                                                                               # type: ignore[index]
            width = single[0].win[2]                                                                                                                                                                                             # type: ignore[index]
            out.correlation.insert(1, {"title": "De un pulso", "text": f"Cada pulso da un triángulo: r_x(τ) = {exact(abs(single[0].c) ** 2 * float(width) / Tf)}·Λ(τ/{_wrap(exact(width))}), repetido cada {exact(T)} {unit}."})
        out.plots["corr"] = [Line("r_x(τ)", "corr", xs := [-1.5 * Tf + i * 3 * Tf / 360 for i in range(361)], [p.correlation(t) for t in xs])]
    # gráficas
    lo, hi = -1.5 * Tf, 1.5 * Tf
    if w.bits or w.band:
        out.plots["x"] = [_shape_line("x(t)", "x", p.at, inner, lo, hi)]
        if total is not None:
            grid = [lo + (hi - lo) * i / 720 for i in range(721)]
            one = {i: p.partial(min(K, enough), grid[i]) for i in range(240)}
            out.plots["x"].append(Line(f"suma hasta k = {K}", "partial", grid, [one[i % 240] for i in range(721)]))
    if deltas:
        out.plots.setdefault("x", []).append(Line("δ", "delta", *map(list, zip(*sorted((float(t) + turn * Tf, c.real) for t, c in p.deltas for turn in (-2, -1, 0, 1, 2) if lo <= float(t) + turn * Tf <= hi), strict=True))))
    last = max(8, min(40, max([k for k in seen] + [reached[0.99] if reached and 0.99 in reached else 0]) + 3))
    if tones:
        last = max(last, min(60, round(max(tones)) + 5))
    out.band = last / Tf
    ks = list(range(-last, last + 1))
    cs = [p.coefficient(k) for k in ks]
    fs = [k / Tf for k in ks]
    out.plots["size"] = [Line("|a_k|", "stem", fs, [abs(c) for c in cs])]
    if not whole:
        spec = F.spectrum(Wave(rest, w.deltas, w.band))
        line = [(-last + i * last / 200) / Tf for i in range(401)]
        out.plots["size"].append(Line("|X_b(f)|/T", "envelope", line, [abs(spec.at(f)) / Tf for f in line]))
    there = [(f, c) for f, c in zip(fs, cs, strict=True) if abs(c) > 1e-6 * size]
    out.plots["db"] = [Line("|a_k| respecto al mayor (dB)", "dots", [f for f, _c in there], [20 * math.log10(abs(c) / size) for _f, c in there])]
    out.plots["phase"] = [Line("∠a_k (°)", "dots", [f for f, _c in there], [math.degrees(cmath.phase(c)) for _f, c in there])]
    out.plots["density"] = [Line("|a_k|²", "stem", fs, [abs(c) ** 2 for c in cs])]
    _filter(out, p, w, Tf, fu, size, enough, wanted, (lo, hi), inner)
    # comprobaciones
    if series:
        gap = max(abs(series.at(k / Tf) - p.coefficient(k)) for k in range(-12, 13))
        _check(out, "La fórmula de a_k da lo mismo que la integral por tramos", gap < 1e-9 * size, f"25 coeficientes, diferencia {num(gap)}")
        if gap >= 1e-9 * size:
            out.notes.append("La fórmula de a_k no coincide con la integral por tramos: no la uses.")
    if w.bits and not w.band and not deltas:
        lo_, hi_, _d = _span(Wave(rest))
        turns_ = range(math.floor(5 * min(lo_, 0.0) / Tf) - 1, math.ceil(5 * max(hi_, 0.0) / Tf) + 2)
        if len(turns_) <= 400:
            def once(t: float) -> float:
                return P.value(always, t).real if always else 0.0

            def per(t: float) -> float:
                return w.run(t) if whole else once(t) + sum(w.run(t + m * Tf) - once(t) for m in turns_)
            step = Tf / (12 + 4 * max(tones, default=0))
            got = [_numeric(lambda t, k=k: per(t) * cmath.exp(-1j * TAU * k * t / Tf), marks, step) / Tf for k in (0, 1, 2, 3, 5)]
            gap = max(abs(g - p.coefficient(k)) for g, k in zip(got, (0, 1, 2, 3, 5), strict=True))
            _check(out, "Integrando a_k numéricamente sobre la señal escrita sale lo mismo", gap < 1e-6 * size, f"k = 0, 1, 2, 3 y 5; diferencia {num(gap)}")
            there_ = _numeric(lambda t: per(t) ** 2, marks, step).real / Tf
            _check(out, "La potencia integrada numéricamente coincide", abs(there_ - P0) < 1e-6 * P0, f"{num(there_)} frente a {num(P0)}")
    if total is not None:
        left = 1 - p.within(enough) / P0
        if enough < 3000 or left < 0.02:
            _check(out, "Σ|a_k|² se acerca a la potencia sin pasarse", -1e-9 < left < 0.02, f"hasta k = {enough} falta el {num(100 * max(0.0, left) if left > 1e-12 else 0.0)} %")
        _check(out, "r_x(0) es la potencia", abs(p.correlation(0.0) - P0) < 1e-9 * P0, num(p.correlation(0.0)))


def _filter(out: Study, p: F.Periodic, w: Wave, Tf: float, fu: str, size: float, enough: int, wanted, span, inner) -> None:
    kind, low, high = wanted
    if kind == "none" or kind not in dict(FILTERS):
        return
    try:
        f1 = float(_number(low, "La frecuencia de corte"))
        f2 = float(_number(high, "La segunda frecuencia")) if kind in ("band", "stop") else 0.0
        if f2 and f2 <= f1:
            raise P.fail("La segunda frecuencia tiene que ser mayor que la primera")
    except SignalsError as e:
        out.filter_error = e.message
        return
    edge = [f for f in (f1, f2) if f and abs(f * Tf - round(f * Tf)) < 1e-9 and abs(p.coefficient(round(f * Tf))) > 1e-11 * size]
    if edge and not kind.startswith("rc"):
        out.filter_error = f"Hay un armónico justo en {exact(edge[0])} {fu}: un filtro ideal no dice si pasa. Mueve el corte."
        return

    def H(f: float) -> complex:
        a = abs(f)
        return {"low": lambda: complex(a < f1), "high": lambda: complex(a > f1), "band": lambda: complex(f1 < a < f2), "stop": lambda: complex(not f1 < a < f2),
                "rclow": lambda: 1 / (1 + 1j * f / f1), "rchigh": lambda: 1j * f / f1 / (1 + 1j * f / f1)}[kind]()
    limit = {"low": f1, "band": f2}.get(kind)
    top = min(enough, math.floor(limit * Tf)) if limit else enough
    kept = [k for k in range(top + 1) if abs(p.coefficient(k) * H(k / Tf)) > 1e-11 * size]
    P0 = p.power()
    b = {k: p.coefficient(k) * H(k / Tf) for k in kept}
    direct = sum(abs(c) ** 2 * (2 if k else 1) for k, c in b.items())
    endless = kind in ("high", "stop", "rchigh") and math.isfinite(P0)                    # lo que no pasa se resta: así no queda cola sin sumar
    if endless and not p.band:
        cut = P0 - p.within(enough)
        direct += max(0.0, cut) * (1.0 if kind != "rchigh" else abs(H(enough / Tf)) ** 2)
    what = {"low": f"|f| < {exact(f1)}", "high": f"|f| > {exact(f1)}", "band": f"{exact(f1)} < |f| < {exact(f2)}", "stop": f"|f| < {exact(f1)} o |f| > {exact(f2)}"}.get(kind)
    rows = [{"title": "El filtro", "text": f"H(f) = 1 si {what} {fu}, y 0 si no." if what else f"H(f) = {'1' if kind == 'rclow' else f'(jf/{exact(f1)})'}/(1 + jf/{exact(f1)}), con el corte a −3 dB en {exact(f1)} {fu}."}]
    rows.append({"title": "Cada armónico, por su cuenta", "text": "y(t) tiene el mismo periodo y coeficientes b_k = a_k·H(k/T)." + (" No pasa ninguno." if not kept else f" Pasan k = {', '.join(('±' if k else '') + str(k) for k in kept[:8])}{'…' if len(kept) > 8 else ''}." if what else "")})
    if kept and (len(kept) <= 6 or not what):
        parts = []
        for k in kept[:6]:
            c, way = b[k], cmath.phase(b[k])
            if not k:
                parts.append(("−" if c.real < 0 else "+") + exact(abs(c)))
                continue
            flip = abs(abs(way) - math.pi) < 1e-9
            shift = "" if flip or abs(way) < 1e-9 else (" − " if way < 0 else " + ") + angle(abs(way))
            amp = exact(2 * abs(c))
            parts.append(("−" if flip else "+") + ("" if amp == "1" else _wrap(amp) + "·") + f"cos({_by(2 * k / Tf, 'πt')}{shift})")
        rows.append({"title": "Salida", "text": f"y(t) = {_chain(parts)}{' + …' if len(kept) > 6 else ''}"})
    elif not kept:
        rows.append({"title": "Salida", "text": "y(t) = 0"})
    if math.isfinite(P0):
        rows.append({"title": "Potencia de salida", "text": f"P_y = Σ|b_k|² = {exact(direct)}, el {num(100 * direct / P0)} % de la de entrada."})
    out.filtered = rows
    if not math.isfinite(P0) and not limit:
        return
    if what and not limit:                                                                # paso alto: la entrada menos lo que se queda
        lost = {k: p.coefficient(k) * (1 - H(k / Tf)) for k in range(math.floor(max(f1, f2) * Tf) + 1)}
        lost = {k: c for k, c in lost.items() if abs(c) > 1e-13 * size}

        def y(t: float) -> float:
            return p.at(t) - sum((c * cmath.exp(1j * TAU * k * t / Tf)).real * (2 if k else 1) for k, c in lost.items())
        curve = _shape_line("y(t)", "y", y, inner, *span)
    else:
        some = {k: c for k, c in b.items() if k <= 400}

        def y(t: float) -> float:
            return sum((c * cmath.exp(1j * TAU * k * t / Tf)).real * (2 if k else 1) for k, c in some.items())
        grid = [span[0] + (span[1] - span[0]) * i / 720 for i in range(721)]
        one = [y(grid[i]) for i in range(240)]
        curve = Line("y(t)", "y", grid, [one[i % 240] for i in range(721)])
    out.plots["y"] = [*([out.plots["x"][0]] if math.isfinite(P0) else []), curve]


def _single(out: Study, w: Wave, unit: str) -> None:
    fu = UNITS[unit]
    s, kind = F.spectrum(w), F.kind(w)
    lo, hi, long = _span(w)
    if not w.band:
        out.pieces = _pieces(w.bits)
    moving = Wave(s.bits, w.deltas, w.band, None, None if w.items is None else tuple(i for i in w.items if i.win))
    law = formula(moving, s.bits) if s.continuous and not s.edge else None
    lines = [(f, c) for f, c in s.lines]
    said = [("−" if c.real < 0 and abs(c.imag) < 1e-12 else "+") + _polar(abs(c) if abs(c.imag) < 1e-12 else c) + f"·δ(f{'' if abs(f) < 1e-12 else (' − ' if f > 0 else ' + ') + exact(abs(f))})" for f, c in lines]
    said = [t.replace("+1·δ", "+δ").replace("−1·δ", "−δ") for t in said]
    if s.edge:
        for b, ahead in s.edge:
            at = b.s.imag / TAU
            size, turn = _factor((1 if ahead else -1) * b.c * cmath.exp(b.s * float(b.lo if ahead else b.hi)))
            said.append(("−" if size < 0 else "+") + "·".join(p for p in (_wrap(exact(abs(size))), turn, _turning(b.lo if ahead else b.hi, 1.0, "f")) if p) + f"/(j2π{'f' if abs(at) < 1e-12 else '(f ' + ('−' if at > 0 else '+') + ' ' + exact(abs(at)) + ')'})")
    if law:
        out.transform += [{"title": "Transformada", "text": f"X(f) = {_chain([*said, ('' if law.text.startswith('−') else '+') + law.text])}"}, {"title": "De dónde sale", "text": law.how}]
    elif said and (not s.continuous or s.edge and not s.bits and not s.shape and not s.deltas):
        out.transform.append({"title": "Transformada", "text": f"X(f) = {_chain(said)}"})
        out.transform.append({"title": "De dónde sale", "text": "Lo que dura siempre da rayas δ" + ("; lo que empieza y no se apaga, media raya más 1/(j2π(f − f₀))." if s.edge else ": A·cos(2πf₀t + φ) da (A/2)·e^(±jφ) en ±f₀.")})
    else:
        out.transform.append({"title": "Transformada", "text": "No está en la tabla: se integra por partes en cada tramo. La gráfica y los valores son de esa integral, sin muestrear."})
    area = s.at(0.0)
    # hasta dónde dibujar, y la energía por bandas
    tone = max([abs(f) for f, _c in lines] + [abs(b.s.imag) / TAU for b in w.bits] + [0.0])
    share: dict[float, float] = {}
    E = F.energy(w) if kind == "energy" else 0.0
    if s.shape:
        top = 1.3 * max(abs(float(v)) for b in s.shape for v in (b.lo, b.hi))
    else:
        parts = sorted(float(b.hi - b.lo) if INF not in (b.hi, -b.lo) else 1 / (abs(b.s.real) or abs(b.s.imag) or 1) for b in s.bits)
        top = tone + (4 / parts[0] if parts else 0.0) or 4 / long
        if s.deltas and not s.bits:
            top = max(top, 4 / (hi - lo) if hi > lo else 1.0)
    if kind == "energy":
        step = 1 / (24 * (min(long, 40 * (parts[-1] if not s.shape and parts else long)))) if not s.shape else top / 3000
        run, before, f = 0.0, abs(area) ** 2, 0.0
        for i in range(1, 6001):
            f = i * step
            now, mid = abs(s.at(f)) ** 2, abs(s.at(f - step / 2)) ** 2
            old = run
            run += 2 * step * (before + 4 * mid + now) / 6
            for want in (0.9, 0.99):
                if want not in share and run >= want * E:
                    share[want] = f - step * (run - want * E) / (run - old)
            before = now
            if 0.99 in share:
                break
        if 0.99 in share and not s.shape:
            top = max(1.4 * share[0.99], min(top, 3 * share[0.99]))
    band, top = top / 1.3, _round_up(top)
    out.band = top
    grid = [-top + i * top / 400 for i in range(801)]
    body = [s.at(f) for f in grid] if s.continuous else []
    peak = max([abs(v) for v in body] + [0.0])
    if kind == "energy":
        out.kpi = [{"name": "Energía", "value": exact(E), "note": "∫x²(t) dt; la potencia media es 0"}, {"name": "Área = X(0)", "value": _cart(area, max(peak, abs(area))), "note": "∫x(t) dt"}]
        ends = [e for b in w.bits for e in (b.lo, b.hi)]
        if not w.band:
            out.kpi.append({"name": "Duración", "value": "no se acaba" if any(abs(e) == INF for e in ends) else f"{exact(max(ends) - min(ends))} {unit}", "note": f"empieza en {exact(min(ends))} {unit}" if min(ends) != -INF else "viene de siempre"})
        else:
            out.kpi.append({"name": "Banda", "value": f"{exact(round(band, 12))} {fu}", "note": f"fuera es 0; Nyquist: muestrear a más de {exact(round(2 * band, 12))} {fu}"})
        third = _half_band(s, abs(area), top) if abs(area) > 0.999 * peak and not w.band else None
        if third:
            out.kpi.append({"name": "Banda a −3 dB", "value": f"{num(third)} {fu}", "note": "donde |X| cae a |X(0)|/√2"})
        if 0.99 in share:
            out.kpi.append({"name": "99 % de la energía", "value": f"{num(share[0.99])} {fu}", "note": f"el 90 %, en {num(share[0.9])} {fu}"})
        cells = [(lo_, hi_) for lo_, hi_ in zip([-INF, *P.edges(w.bits)], [*P.edges(w.bits), INF], strict=True)] if w.bits else []
        parts_ = [P.inner(c, c).real for a, b in cells if (c := P.cut(w.bits, a, b))]
        out.power.append({"title": "En el tiempo" if w.bits else "En frecuencia", "text": ("E = ∫x²(t) dt = " + (" + ".join(exact(v) for v in parts_) + " = " if 1 < len(parts_) <= 6 else "") if w.bits else "E = ∫|X(f)|² df = ") + exact(E)})
        out.power.append({"title": "Parseval", "text": "Es la misma que ∫|X(f)|² df" + (f": hasta {num(share[0.9])} {fu} va el 90 %" + (f" y hasta {num(share[0.99])} {fu}, el 99 %." if 0.99 in share else ".") if 0.9 in share else ".") + " Al ser finita, la potencia media es 0."})
        out.correlation = [{"title": "Definición", "text": "r_x(τ) = ∫x(t)·x(t + τ) dt; su transformada es |X(f)|²."}, {"title": "En τ = 0", "text": f"r_x(0) = {exact(E)}, la energía."}]
        if len(w.items or ()) == 1 and w.items[0].win and w.items[0].win[0] == "rect" and not w.items[0].s:                                                                                                                # type: ignore[index]
            i = w.items[0]                                                                                                                                                                                                     # type: ignore[index]
            out.correlation.insert(1, {"title": "De un pulso", "text": f"Un triángulo: r_x(τ) = {exact(abs(i.c) ** 2 * float(i.win[2]))}·Λ(τ/{_wrap(exact(i.win[2]))})."})
        reach = long if not w.band else long / 2
        taus = [-reach + i * reach / 150 for i in range(301)]
        out.plots["corr"] = [Line("r_x(τ)", "corr", taus, [F.autocorrelation(w, t) for t in taus])]
    elif kind == "power":
        mean = F.power(w)
        out.kpi = [{"name": "Potencia media", "value": exact(mean), "note": f"valor eficaz {exact(math.sqrt(mean))}"}, {"name": "Energía", "value": "∞", "note": "la señal no se apaga"}]
        out.power.append({"title": "Potencia", "text": f"P = lím (1/2L)·∫x²(t) dt entre −L y L = {exact(mean)}. Lo que se apaga no cuenta: su energía es finita."})
    else:
        out.kpi = [{"name": "Energía", "value": "no definida" if kind == "delta" else "sin forma cerrada", "note": "lleva impulsos δ" if kind == "delta" else "mezcla una sinc con un pulso"}]
        if kind == "mixed":
            out.notes.append("La energía de una sinc más un pulso no se calcula: la transformada sí.")
    marks = [float(e) for e in P.edges(w.bits)]
    if w.bits or w.band:
        out.plots["x"] = [_shape_line("x(t)", "x", w.run, marks, *_around(lo - 0.05 * long, hi + 0.05 * long), 700)]
    if w.deltas:
        out.plots.setdefault("x", []).append(Line("δ", "delta", [float(t) for t, _c in w.deltas], [c.real for _t, c in w.deltas]))
    big = max([peak] + [abs(c) for _f, c in lines]) or 1.0
    if body:
        out.plots["size"] = [Line("|X(f)|", "level", grid, [abs(v) for v in body])]
        out.plots["db"] = [Line("|X(f)| respecto al mayor (dB)", "level", grid, [20 * math.log10(max(abs(v) / (peak or 1.0), 1e-5)) for v in body])]
        out.plots["phase"] = [Line("∠X(f) (°)", "dots", *map(list, zip(*[(f, math.degrees(cmath.phase(v))) for f, v in zip(grid, body, strict=True) if abs(v) > 1e-4 * (peak or 1.0)], strict=True)))]
        out.plots["density"] = [Line("|X(f)|²", "level", grid, [abs(v) ** 2 for v in body])]
    if lines:
        fs = [f for f, _c in lines]
        for name, ys, title in (("size", [abs(c) for _f, c in lines], "área de cada δ"), ("db", [20 * math.log10(abs(c) / big) for _f, c in lines], "δ (dB)"), ("phase", [math.degrees(cmath.phase(c)) for _f, c in lines], "δ (°)"), ("density", [abs(c) ** 2 for _f, c in lines], "δ, potencia")):
            out.plots.setdefault(name, []).append(Line(title, "stem" if name in ("size", "density") else "dots", fs, ys))
    # comprobaciones
    if law:
        spots = [top * v for v in (-0.83, -0.31, 0.0, 0.07, 0.4, 0.96)]
        gap = max(abs(law.at(f) - s.at(f)) for f in spots)
        _check(out, "La fórmula de X(f) da lo mismo que la integral por tramos", gap < 1e-9 * big, f"6 frecuencias, diferencia {num(gap)}")
        if gap >= 1e-9 * big:
            out.notes.append("La fórmula de X(f) no coincide con la integral por tramos: no la uses.")
    if kind == "energy" and w.bits:
        tail = 3 * long if any(INF in (b.hi, -b.lo) for b in w.bits) else 0.0
        ends_ = sorted({lo - tail * any(b.lo == -INF for b in w.bits), *marks, hi + tail * any(b.hi == INF for b in w.bits)})
        spots = [0.0, top * 0.11, top * 0.37]
        step = min(long / 40, 1 / (3 * (top * 0.37 + tone) or 1.0))
        gap = max(abs(_numeric(lambda t, f=f: w.run(t) * cmath.exp(-1j * TAU * f * t), ends_, step) - s.at(f)) for f in spots)
        _check(out, "Integrando numéricamente la señal escrita sale el mismo X(f)", gap < 1e-6 * big, f"3 frecuencias, diferencia {num(gap)}")
        there = _numeric(lambda t: w.run(t) ** 2, ends_, step).real
        _check(out, "La energía integrada numéricamente coincide", abs(there - E) < 1e-6 * E, f"{num(there)} frente a {num(E)}")
    if kind == "energy":
        r0 = F.autocorrelation(w, 0.0)
        _check(out, "r_x(0) es la energía", abs(r0 - E) < 1e-9 * E, num(r0))
        if 0.99 in share:
            _check(out, "∫|X(f)|² df llega al 99 % de la energía sin pasarse", run <= E * (1 + 1e-6), f"hasta {num(share[0.99])} {fu}")


def _round_up(v: float) -> float:
    """El primer número redondo desde v."""
    size = 10.0 ** math.floor(math.log10(v))
    return next(m * size for m in (1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10) if m * size >= v * (1 - 1e-9))


def _around(lo: float, hi: float) -> tuple[float, float]:
    """Cuatro divisiones redondas que cubren de lo a hi."""
    step = _round_up((hi - lo) / 4)
    while math.floor(lo / step + 1e-9) * step + 4 * step < hi * (1 - 1e-9 if hi > 0 else 1):
        step = _round_up(step * 1.01)
    first = math.floor(lo / step + 1e-9) * step
    return first, first + 4 * step


def _half_band(s: F.Spectrum, peak: float, top: float) -> float | None:
    before, want = 0.0, peak / math.sqrt(2)
    for i in range(1, 2001):
        f = top * i / 2000
        if abs(s.at(f)) < want:
            lo, hi = before, f
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if abs(s.at(mid)) >= want else (lo, mid)
            return hi
        before = f
    return None


def _code(w: Wave, T, unit: str, whole: bool) -> str:
    head = ["import numpy as np", "rect = lambda x: np.where(np.abs(x) < 0.5, 1.0, np.where(np.abs(x) == 0.5, 0.5, 0.0))", "tri = lambda x: np.maximum(0, 1 - np.abs(x))", "u = lambda x: np.heaviside(x, 0.5)"]
    head = [h for h in head if not h[:4] in ("rect", "tri ", "u = ") or f"{h.split(' ')[0]}(" in w.code]
    if T:
        return "\n".join([*head, f"T = {float(T)!r}  # {unit}", f"x = lambda t: {w.code} + 0*t", "N = 2**14", "t = (np.arange(N) + 0.5)*T/N"] + (["y = x(t)"] if whole else ["y = sum(x(t - m*T) for m in range(-20, 21))"]) +
                         ["a = np.fft.fft(y)/N*np.exp(-1j*np.pi*np.arange(N)/N)", "print(np.round(a[:8], 4))  # a_0 a a_7", "print(np.mean(y**2))        # potencia"])
    lo, hi, long = _span(w)
    return "\n".join([*head, f"x = lambda t: {w.code} + 0*t", f"t = np.linspace({lo - long:.6g}, {hi + long:.6g}, 200001)  # {unit}", "dt = t[1] - t[0]", "X = lambda f: np.sum(x(t)*np.exp(-2j*np.pi*f*t))*dt", "print(X(0), np.sum(x(t)**2)*dt)  # área y energía"])


def study(text: str, period: str = "", unit: str = "s", K: int = 10, kind: str = "none", low: str = "", high: str = "") -> Study:
    out = Study()
    try:
        if unit not in UNITS:
            raise P.fail("No conozco esa unidad de tiempo")
        T = _number(period, "El periodo") if period.strip() else None
        if T is not None and not 1e-9 <= float(T) <= 1e9:
            raise P.fail("El periodo se sale de lo que se puede calcular: cambia de unidad")
        w = read_wave(text, T)
        K = max(0, min(200, int(K)))
        if T is None:
            T = F.own_period(w)
            if T is not None:
                out.notes.append(f"La señal ya es periódica: T = {exact(T)} {unit}.")
        elif F.lasting(w.bits)[0]:
            own = F.own_period(w)
            if own is None and F.lasting(w.bits)[1]:
                out.notes.append("Los números y cosenos que duran siempre se toman una vez; lo demás se repite cada T.")
            elif own is not None and abs(float(own) - float(T)) > 1e-9 * float(T):
                out.notes.append(f"La señal ya se repite cada {exact(own)} {unit}: con el T escrito salen los mismos armónicos, en otros k.")
        out.periodic = T is not None
        if T is not None:
            _periodic(out, w, T, unit, K, (kind, low, high))
        else:
            if kind != "none":
                out.filter_error = "El filtro se aplica a señales periódicas: escribe un periodo."
            _single(out, w, unit)
        if not w.deltas and (T is not None or F.kind(w) == "energy"):
            out.code = _code(w, T, unit, all(b.forever for b in w.bits) and bool(w.bits))
        if any(not c["ok"] for c in out.checks):
            out.notes.append("Alguna comprobación no cuadra: míralas abajo antes de fiarte del resultado.")
    except SignalsError as e:
        return Study(error=e.message)
    except (OverflowError, ZeroDivisionError):
        return Study(error="Algún número se sale de lo que se puede calcular: prueba con otra unidad")
    return out


def _parse_complex_coeff(raw: str) -> complex:
    s = raw.strip().replace(",", ".").replace("−", "-").replace(" ", "")
    if not s:
        raise P.fail("Falta el valor de un coeficiente.")
    if "∠" in s:
        mag_s, ang_s = s.split("∠", 1)
        deg = ang_s.endswith("°")
        ang_v = float(ang_s.rstrip("°"))
        rad = math.radians(ang_v) if deg else ang_v
        return cmath.rect(float(mag_s), rad)
    s = s.replace("i", "j")
    return complex(s)


def synthesize_series(coeffs_text: str, period: str, unit: str = "ms", samples: int = 400) -> dict:
    """Sintetiza x(t) = Σ c_k · e^{j 2π k t / T} desde pares ``k: valor`` (con simetría hermítica si solo se dan k ≥ 0)."""
    if unit not in UNITS:
        return {"ready": False, "error": "No conozco esa unidad de tiempo."}
    try:
        T = float(_number(period, "El periodo")) if period.strip() else 1.0
        if not (1e-9 <= T <= 1e9):
            return {"ready": False, "error": "El periodo se sale de rango."}
    except SignalsError as exc:
        return {"ready": False, "error": exc.message}
    coeffs: dict[int, complex] = {}
    for item in [p.strip() for p in coeffs_text.replace("\n", ";").split(";") if p.strip()]:
        if ":" not in item:
            return {"ready": False, "error": f"Escribe cada armónico como «k: valor» (por ejemplo, 0: 0,5; 1: 0,636∠-90°). Falló «{item}»."}
        k_s, v_s = item.split(":", 1)
        try:
            k = int(k_s.strip())
            if abs(k) > MOST_TERMS:
                return {"ready": False, "error": f"El armónico k = {k} supera el límite (±{MOST_TERMS})."}
            val = _parse_complex_coeff(v_s)
            if not (math.isfinite(val.real) and math.isfinite(val.imag)):
                return {"ready": False, "error": f"Coeficiente no finito en k = {k}."}
            coeffs[k] = val
        except (ValueError, SignalsError):
            return {"ready": False, "error": f"No entiendo el coeficiente «{item}»."}
    if not coeffs:
        return {"ready": False, "error": "Escribe al menos un coeficiente (por ejemplo, 0: 0,5; 1: 0,636∠-90°)."}
    # Si el usuario solo introdujo k >= 0, aplicamos simetría hermítica c_{-k} = c_k* para señal real
    if all(k >= 0 for k in coeffs):
        for k, v in list(coeffs.items()):
            if k > 0:
                coeffs[-k] = v.conjugate()
    n = max(64, min(1000, int(samples)))
    xs = [-T + 2.0 * T * i / (n - 1) for i in range(n)]
    ys = []
    max_imag = 0.0
    for t in xs:
        z = sum(v * cmath.exp(1j * TAU * k * t / T) for k, v in coeffs.items())
        ys.append(z.real)
        max_imag = max(max_imag, abs(z.imag))
    p_parseval = sum(abs(v) ** 2 for v in coeffs.values())
    # Integración numérica independiente sobre un periodo [0, T)
    m = 512
    p_time = sum(abs(sum(v * cmath.exp(1j * TAU * k * (i / m)) for k, v in coeffs.items())) ** 2 for i in range(m)) / m
    dc = coeffs.get(0, 0j).real
    rms = math.sqrt(max(0.0, p_parseval))
    pk = max(ys) - min(ys)
    parseval_ok = abs(p_parseval - p_time) <= max(1e-6, 1e-3 * max(p_parseval, 1.0))
    return {
        "ready": True, "error": "", "x": xs, "y": ys, "unit": unit, "count": len(coeffs),
        "kpi": [
            {"name": "Valor medio (c₀)", "value": num(round(dc, 4)), "note": "componente continua"},
            {"name": "Potencia (Parseval)", "value": num(round(p_parseval, 4)), "note": f"RMS = {num(round(rms, 4))}"},
            {"name": "Pico a pico", "value": num(round(pk, 4)), "note": f"{len(coeffs)} coeficientes"},
        ],
        "check": {"ok": parseval_ok, "text": "Parseval: Σ|c_k|² coincide con la potencia en el tiempo",
                  "note": f"Σ|c_k|² = {num(round(p_parseval, 5))} frente a (1/T)∫|x|²dt = {num(round(p_time, 5))}"},
        "note": "Parte imaginaria residual despreciable (señal real)." if max_imag < 1e-6 else f"Aviso: los coeficientes no son hermíticos (Im máx = {num(round(max_imag, 4))}); se dibuja Re{{x(t)}}.",
    }


_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}


def written_number(expr: str) -> float | None:
    """El valor de una celda escrita («−2/(3π)», «45°»): números, π y las cuatro operaciones; ``None`` si no es eso.

    Recorre el árbol sintáctico en vez de evaluar el texto, y no admite exponentes grandes.
    """
    s = expr.strip().replace("−", "-").replace(",", ".").replace("·", "*").replace("°", "")
    if s in ("", "—", "-"):
        return None
    s = re.sub(r"(\d)\s*π", r"\1*pi", s).replace("π", "pi")

    def value(node: ast.expr) -> float:
        match node:
            case ast.Constant(value=int() | float() as v):
                return float(v)
            case ast.Name(id="pi"):
                return math.pi
            case ast.UnaryOp(op=ast.UAdd(), operand=a):
                return value(a)
            case ast.UnaryOp(op=ast.USub(), operand=a):
                return -value(a)
            case ast.BinOp(left=a, op=op, right=b) if type(op) in _OPERATORS:
                x, y = value(a), value(b)
                if isinstance(op, ast.Pow) and abs(y) > 16:
                    raise ValueError("exponente demasiado grande")
                return float(_OPERATORS[type(op)](x, y))
            case _:
                raise ValueError("no es un número escrito")

    try:
        return value(ast.parse(s, mode="eval").body)
    except (SyntaxError, ValueError, TypeError, ArithmeticError, RecursionError):
        return None


__all__ = ["EXAMPLES", "FILTERS", "Formula", "Study", "UNITS", "VIEWS", "exact", "formula", "study", "synthesize_series", "written_number"]
