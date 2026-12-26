# SPDX-License-Identifier: MIT
"""«Multiplexar en frecuencia»: varias señales de banda limitada, cómo se modula cada una y si se pueden separar después.

El reparto es de ``domain.signals.band_plan``. Aparte se cuenta, punto a punto del eje, cuántas bandas hay en cada frecuencia,
y se compara con los solapes que ha dado."""

from __future__ import annotations

import cmath
import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.application.discrete_system import Line, _sum, num
from academic_core.domain.signals import band_plan as B
from academic_core.domain.signals.errors import SignalsError, SignalsStatus

KINDS = (("base", "Sin modular"), ("dsb", "× cos, portadora libre"), ("half", "× cos(πn), F = 1/2"), ("am", "AM con portadora"), ("usb", "BLU, banda superior"), ("lsb", "BLU, banda inferior"))
UNITS = ("Hz", "kHz", "MHz")
#: (id, nombre, filas de (ancho, modulación, portadora, nivel), f_m, guarda, filtro, tonos, N, L, unidad)
EXAMPLES = (
    ("three", "Tres señales", (("15", "base", "", "1"), ("15", "dsb", "", "1"), ("15", "half", "", "1")), "120", "", "", "", "", "", "kHz"),
    ("cut", "f_m corta y filtro", (("15", "base", "", "6"), ("15", "dsb", "F = 1/4", "4"), ("15", "half", "", "2")), "80", "", "8", "4; 9", "10000", "100", "kHz"),
    ("voices", "Dos audios", (("4", "base", "", "1"), ("4", "half", "", "1")), "16", "", "", "1", "512", "128", "kHz"),
    ("phone", "Telefonía en BLU", (("4", "usb", "", "1"), ("4", "usb", "", "1"), ("4", "usb", "", "1"), ("4", "usb", "", "1")), "40", "", "", "", "", "", "kHz"),
    ("radio", "Emisoras de AM", (("4,5", "am", "621", "0,5"), ("4,5", "am", "630", "0,5"), ("4,5", "am", "639", "0,5")), "", "", "", "", "", "", "kHz"),
    ("clash", "Se pisan", (("20", "dsb", "20", "1"), ("20", "dsb", "60", "1")), "140", "", "", "", "", "", "kHz"),
)


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    table: list[list[str]] = field(default_factory=list)                    # señal, portadora, F, banda, margen
    steps: list[dict] = field(default_factory=list)
    recover: list[dict] = field(default_factory=list)
    tones: list[list[str]] = field(default_factory=list)                    # señal, F, k, |Y[k]|
    tone_error: str = ""
    good: bool = False
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)              # bands, dft
    code: str = ""
    error: str = ""


def bad(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


def number(text: str, what: str, *, zero: bool = False, empty: Fraction | None = None) -> Fraction | None:
    """Un número positivo escrito a mano: 15, 0,25 o 1/4."""
    clean = text.strip().replace(",", ".").replace(" ", "").replace("−", "-")
    if not clean:
        return empty
    try:
        if not re.fullmatch(r"\d*\.?\d+\.?(/\d*\.?\d+)?|\d+\.?\d*(e[+-]?\d{1,2})?", clean):
            raise ValueError
        top, _bar, low = clean.partition("/")
        v = Fraction(top.rstrip(".") or "0") / Fraction(low or "1")
    except (ValueError, ZeroDivisionError):
        raise bad(f"{what} tiene que ser un número positivo, no «{text.strip()[:20]}»") from None
    if v < 0 or not v and not zero or v > 10 ** 12 or len(clean) > 24:
        raise bad(f"{what} tiene que ser un número positivo")
    return v


def _channel(i: int, row: tuple[str, str, str, str], cut: Fraction | None) -> B.Channel:
    width, kind, carrier, _level = row
    v = number(width, f"El ancho de x{_sub(i)}")
    if v is None:
        raise bad(f"Falta el ancho de banda de x{_sub(i)}")
    v = min(v, cut) if cut else v
    if kind not in B.MOVED or not carrier.strip():
        return B.Channel(v, kind)
    text = carrier.strip().replace(" ", "")
    m = re.fullmatch(r"F[₀-₉\d]*=(.+)|(.+?)[·*]?f_?m", text)
    at = number(m[1] or m[2] if m else text, f"La portadora de x{_sub(i)}", zero=True)
    if not at and kind != "usb":
        raise bad(f"La portadora de x{_sub(i)} no puede ser 0: déjala sin modular")
    if m and at > Fraction(1, 2):                                           # type: ignore[operator]
        raise bad(f"F de x{_sub(i)} pasa de 1/2: en discreto {num(at)} equivale a {num(abs(at - round(at)))}")      # type: ignore[arg-type,operator]
    return B.Channel(v, kind, at, bool(m))


def _sub(i: int) -> str:
    return "₁₂₃₄₅₆₇₈₉"[i]


def _row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def _formula(channels, carriers, fm) -> str:
    out = []
    for i, (c, at) in enumerate(zip(channels, carriers, strict=True)):
        x, F = f"X{_sub(i)}", num(at / fm) if fm else num(at)
        v = "F" if fm else "f"
        if c.kind == "base":
            out.append(f"{x}({v})")
        elif c.kind == "half":
            out.append(f"{x}({v} − 1/2)")
        elif c.kind in ("dsb", "am"):
            out.append(f"½[{x}({v} − {F}) + {x}({v} + {F})]" + (f" + ½[δ({v} − {F}) + δ({v} + {F})]" if c.kind == "am" else ""))
        else:
            out.append(f"½[{x}⁺({v} − {F}) + {x}⁻({v} + {F})]" if c.kind == "usb" else f"½[{x}⁻({v} − {F}) + {x}⁺({v} + {F})]")
    tail = "; X⁺ y X⁻ son las mitades de frecuencia positiva y negativa" if any(c.kind in ("usb", "lsb") for c in channels) else ""
    return ("Y(F) = " if fm else "Y(f) = ") + " + ".join(out) + (", repetido cada 1" if fm else "") + tail + "."


def _span(lo, hi, unit: str) -> str:
    return f"{num(lo)} a {num(hi)} {unit}"


def study(rows: tuple[tuple[str, str, str, str], ...], fm: str = "", guard: str = "", cut: str = "", tones: str = "", N: str = "", L: str = "", unit: str = "kHz", pick: int = 0) -> Study:
    out = Study()
    try:
        if not rows:
            raise bad("Añade al menos una señal")
        limit = number(cut, "El filtro previo")
        whole = tuple(_channel(i, r, None) for i, r in enumerate(rows))
        channels = tuple(_channel(i, r, limit) for i, r in enumerate(rows))
        levels = [number(r[3], f"El nivel de x{_sub(i)}", empty=Fraction(1)) for i, r in enumerate(rows)]
        rate, gap = number(fm, "f_m"), number(guard, "La guarda", zero=True, empty=Fraction(0))
        _fill(out, whole, channels, levels, rate, gap, limit, unit, max(0, min(pick, len(rows) - 1)))
        if tones.strip():
            try:
                _tones(out, channels, levels, rate, limit, tones, N, L, unit)
            except SignalsError as e:
                out.tone_error = e.message
        return out
    except SignalsError as e:
        return Study(error=e.message)


def _fill(out: Study, whole, channels, levels, fm, gap, limit, unit: str, pick: int) -> None:
    total = sum(c.width for c in channels)
    least, steady = B.rates(channels, gap)
    if fm is None:
        if any(c.kind == "half" for c in channels):
            raise bad("× cos(πn) solo existe con muestras: escribe f_m o cambia esa modulación")
        if any(c.relative for c in channels):
            raise bad("Una portadora en F necesita f_m")
        base = [c.B for c in channels if c.kind == "base"]
        reach = max([c.carrier + c.above for c in channels if c.carrier is not None] + base + [Fraction(0)])
        carriers = B.plan(channels, 4 * (reach + total + len(channels) * gap), gap).carriers
        overlaps, room, placed = B.clashes(channels, carriers, None), [None] * len(channels), True
    else:
        p = B.plan(channels, fm, gap)
        carriers, overlaps, room, placed = p.carriers, p.overlaps, p.room, p.placed
    sides = [B._side(c, a, fm) for c, a in zip(channels, carriers, strict=True)]
    total = sum(hi - lo for lo, hi in sides)
    good = out.good = placed and not overlaps and (fm is None or B.works(channels, fm, gap))
    top = max(hi for _lo, hi in sides)
    out.kpi = [{"name": "f_m mínima", "value": f"{num(least)} {unit}" if least is not None else "no hay", "note": "sin que se pise nada" if least is not None and least == steady else (f"justos; si no, desde {num(steady)}" if steady else "justos") if least is not None else "se pisan con cualquiera"},
               {"name": "¿Se pueden separar?", "value": "Sí" if good else "No", "note": (f"con f_m = {num(fm)} {unit}" if fm else "sin muestrear") if good or overlaps else "falta guarda" if placed else "no caben todas"},
               {"name": "Ocupan", "value": f"{num(total)} {unit}", "note": f"{num(float(100 * total / (fm / 2)))} % de f_m/2" if fm else "solo f > 0"},
               {"name": "Llega hasta", "value": f"{num(top)} {unit}", "note": f"F = {num(top / fm)}" if fm else "ancho de banda de y(t)"}]
    for i, (c, at) in enumerate(zip(channels, carriers, strict=True)):
        lo, hi = B._side(c, at, fm)
        r = room[i]
        out.table.append([f"x{_sub(i)}", "—" if c.kind == "base" else f"{num(at)} {unit}", (num(at / fm) if fm else "") if c.kind != "base" else "0" if fm else "", _span(lo, hi, unit),
                          "" if c.kind in ("base", "half") else "sin sitio" if fm and r is None else "" if r is None else f"{num(r[0])} a {num(r[1])}" if r[0] != r[1] else "sin holgura"])
    _steps(out, channels, carriers, fm, gap, least, steady, unit, whole, limit)
    for o in overlaps[:6]:
        who = f"x{_sub(o.first)} y x{_sub(o.second)} se pisan" if o.first != o.second else f"x{_sub(o.first)} se pisa con su propia réplica"
        if o.hi > 0:
            out.notes.append(f"{who} entre {num(max(o.lo, Fraction(0)))} y {num(o.hi)} {unit}.")
    if not placed:
        out.notes.insert(0, "Las señales con portadora libre no caben con esa f_m; se han dibujado igualmente al final del hueco.")
    _recover(out, channels, carriers, fm, pick, unit, bool(overlaps))
    _draw(out, channels, carriers, levels, fm, overlaps)
    _count(out, channels, carriers, fm, overlaps, unit)
    if fm is not None and least is not None:
        ok = B.works(channels, least, gap) and not B.works(channels, least * Fraction(999, 1000), gap)
        out.checks.append({"text": f"Con {num(least)} {unit} caben y con un 0,1 % menos ya no", "ok": ok, "detail": "Repitiendo el reparto en las dos."})
    if any(not c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")


def _steps(out: Study, channels, carriers, fm, gap, least, steady, unit: str, whole, limit) -> None:
    out.steps.append(_row("Espectro de la suma", _formula(channels, carriers, fm)))
    if limit and any(a.B != b.B for a, b in zip(whole, channels, strict=True)):
        out.steps.append(_row("Filtro previo", f"Cada señal pasa por un paso bajo ideal de {num(limit)} {unit}: h(t) = {_sum([(2 * limit, f'sinc({num(2 * limit)}t)')])}."))
    widths = [hi - lo for lo, hi in (B._side(c, a, fm) for c, a in zip(channels, carriers, strict=True))]
    parts = " + ".join(num(w) for w in widths)
    out.steps.append(_row("Lo que ocupan", f"{'Entre 0 y f_m/2' if fm else 'En f > 0'}: {parts} = {num(sum(widths))} {unit}. Una señal × cos ocupa 2B; en banda base, con cos(πn) o en BLU, B."))
    free = all(c.carrier is None for c in channels)
    if least is None:
        many = [n for k, n in (("base", "en banda base"), ("half", "con cos(πn)")) if sum(c.kind == k for c in channels) > 1]
        out.steps.append(_row("f_m mínima", f"No hay: dos señales {many[0]} caen siempre en el mismo sitio." if many else "No hay: con esas portadoras se pisan sea cual sea f_m."))
    elif free:
        extra = f" + {len(channels) - 1} guardas de {num(gap)}" if gap else ""
        out.steps.append(_row("f_m mínima", f"f_m/2 ≥ {num(sum(c.width for c in channels))}{extra}, así que f_m ≥ {num(least)} {unit}. Tocarse está permitido con filtros ideales."))
    else:
        out.steps.append(_row("f_m mínima", f"Con las portadoras dadas, f_m ≥ {num(least)} {unit}." if least == steady else f"Con las portadoras dadas, f_m = {num(least)} {unit} justos, porque una cae en f_m/2 y sus dos copias coinciden" + (f". Entre {num(least)} y {num(steady)} se pisan; desde {num(steady)} {unit} valen todas." if steady else ". Un poco por encima ya se pisan.")))
    spare = [i for i, c in enumerate(channels) if c.kind == "dsb" and c.carrier is None]
    if least is not None and spare and not any(c.kind == "half" for c in channels):
        i = max(spare, key=lambda k: channels[k].B)
        tight = B.least_rate(tuple(B.Channel(c.B, "half") if k == i else c for k, c in enumerate(channels)), gap)
        if tight is not None and tight < least:
            out.steps.append(_row("Se puede apretar", f"Con x{_sub(i)} por cos(πn) en lugar de otra portadora, basta f_m = {num(tight)} {unit}."))
    if fm is not None and free and least is not None and fm >= least and any(c.kind in B.MOVED for c in channels):
        at = sum((c.B + gap for c in channels if c.kind == "base"), Fraction(0))
        end = fm / 2 - sum((c.B + gap for c in channels if c.kind == "half"), Fraction(0))
        moving = [(i, c) for i, c in enumerate(channels) if c.kind in B.MOVED]
        rows = []
        for n, (i, c) in enumerate(moving):
            before, after = sum(d.width + gap for _j, d in moving[:n]), sum(d.width + gap for _j, d in moving[n + 1:])
            lo, hi = at + before + c.below, end - after - c.above
            rows.append(f"F{_sub(i)} de {num(lo / fm)} a {num(hi / fm)}" if lo != hi else f"F{_sub(i)} = {num(lo / fm)}, sin holgura")
        out.steps.append(_row("Márgenes de las portadoras" + (", en este orden" if len(moving) > 1 else ""), "; ".join(rows) + (" (moviendo las otras si hace falta)." if len(moving) > 1 else ".")))
    if fm is not None and not out.good:
        w = B.widest(channels, fm, gap)
        out.steps.append(_row("Si hay que quedarse con esa f_m", f"Limita cada señal a B' = {num(w)} {unit} antes de modular: H(f) = Π(f/2B'), h(t) = {_sum([(2 * w, f'sinc({num(2 * w)}t)')])}." if w else "Ni recortando las señales se arregla: hay que mover las portadoras."))


def _recover(out: Study, channels, carriers, fm, i: int, unit: str, clash: bool) -> None:
    c, at = channels[i], carriers[i]
    r = B.recovery(channels, carriers, i, fm)
    x = f"x{_sub(i)}"

    def both(v) -> str:
        return f"{num(v)} {unit}" + (f" (F = {num(v / fm)})" if fm else "")
    if clash and any(o.first == i or o.second == i for o in B.clashes(channels, carriers, fm)):
        out.recover.append(_row(f"{x} no se recupera entera", "Su banda está pisada: lo que se solapa ya no se puede separar."))
        return
    lo, hi = B._side(c, at, fm)
    needs = r.stop_from is not None and r.stop_from < r.pass_to and c.kind in B.MOVED
    if needs:
        out.recover.append(_row("Antes de nada", f"Un paso banda de {_span(lo, hi, unit)} que deje solo {x}: si no, al desplazar cae otra señal encima."))
    stop = r.alone if needs else r.stop_from
    edge = c.kind == "half" or bool(fm) and 2 * at == fm
    if edge:
        out.recover.append(_row("Devolverla a banda base", "Multiplicar por cos(πn) = (−1)ⁿ."))
    elif c.kind != "base" and at:
        out.recover.append(_row("Devolverla a banda base", f"Multiplicar por cos(2π·{num(at / fm)}·n)." if fm else f"Multiplicar por cos(2π·{num(at)}·t), con t en {_time(unit)}."))
    out.recover.append(_row("Paso bajo", f"Banda de paso hasta {both(r.pass_to)}" + (f" y atenuada desde {both(stop)}." if stop is not None else "; no hay nada más que quitar.") + (" Se tocan: solo valdría un filtro ideal." if stop is not None and stop <= r.pass_to else "")))
    why = {1: "", 2: ": la modulación deja ½ a cada lado y al demodular se recoge ½ en total" if c.kind in ("dsb", "am") else ": en BLU se recoge ½ cuando la portadora es 0 o f_m/2", 4: ": en BLU se recoge ¼"}[r.gain]
    if r.gain > 1:
        out.recover.append(_row("Ganancia", f"{r.gain}{why}." + (" La portadora queda en continua: hay que quitarla." if c.kind == "am" else "")))
    if c.kind != "base" and at:
        out.recover.append(_row("Si la portadora local se desvía", "Con un error de fase φ la señal sale multiplicada por cos φ, y con 90° desaparece." if c.kind in ("dsb", "am") and not edge else "Con cos(πn) no hay fase que ajustar: basta acertar qué muestras cambian de signo." if edge else "En BLU un error de fase φ no baja el nivel: gira la fase de cada tono."))
    if fm:
        out.recover.append(_row("A la salida", f"D/A a f_m = {num(fm)} {unit}, y se recupera {x}(t)."))


def _time(unit: str) -> str:
    return {"Hz": "s", "kHz": "ms", "MHz": "µs"}[unit]


def _draw(out: Study, channels, carriers, levels, fm, overlaps) -> None:
    """Cada X(f) como un triángulo: lo que importa es dónde está y si está del derecho o del revés."""
    scale = float(fm) if fm else 1.0
    lines = []
    for i, (c, at, level) in enumerate(zip(channels, carriers, levels, strict=True)):
        size = float(level) * (1.0 if c.kind in ("base", "half") or c.kind in ("dsb", "am") and fm and 2 * at == fm else 0.5)
        shapes = []
        for lo, hi in B.pieces(c, at, fm):
            if c.kind in ("usb", "lsb"):
                near = abs(lo) if c.kind == "usb" and lo >= 0 or c.kind == "lsb" and lo < 0 else abs(hi)
                peak = lo if abs(lo) == near else hi
                shapes.append(((lo, 0.0), (lo, size), (hi, 0.0)) if peak == lo else ((lo, 0.0), (hi, size), (hi, 0.0)))
            else:
                shapes.append(((lo, 0.0), ((lo + hi) / 2, size), (hi, 0.0)))
        if fm:
            shapes = [tuple((x + k * fm, y) for x, y in s) for s in shapes for k in (-2, -1, 0, 1, 2)]
        end = fm / 2 if fm else None
        xs, ys = [], []
        for s in sorted(shapes, key=lambda s: s[0][0]):
            if fm and (s[-1][0] <= -end or s[0][0] >= end):
                continue
            s = _clipped(s, -end, end) if fm else s
            xs += [float(x) / scale for x, _y in s]
            ys += [y for _x, y in s]
        if xs:
            lines.append(Line(f"x{_sub(i)}", f"band{i}", xs, ys))
        if c.kind == "am":
            lines.append(Line(f"portadora {i + 1}", f"line{i}", [-float(at) / scale, float(at) / scale], [0.5, 0.5]))
    if overlaps:
        xs, ys = [], []
        high = 0.12 * max(float(v) for v in levels)
        for lo, hi in B._joined([(o.lo, o.hi) for o in overlaps]):
            xs += [float(v) / scale for v in (lo, lo, hi, hi)]
            ys += [0.0, high, high, 0.0]
        lines.append(Line("se pisan", "clash", xs, ys))
    out.plots["bands"] = lines


def _clipped(points, lo, hi):
    """Un triángulo recortado a [lo, hi]."""
    out = []
    for (a, u), (b, v) in zip(points, points[1:], strict=False):
        if b < lo or a > hi:
            continue
        def at(x, a=a, b=b, u=u, v=v):
            return u + (v - u) * float((x - a) / (b - a)) if b > a else v
        s, e = max(a, lo), min(b, hi)
        first = (s, at(s) if s != a else u)
        if not out or out[-1] != first:
            out.append(first)
        out.append((e, at(e) if e != b else v))
    return tuple(out)


def _count(out: Study, channels, carriers, fm, overlaps, unit: str) -> None:
    """Cuenta bandas punto a punto, sin usar intervalos."""
    end = float(fm) / 2 if fm else max(float(B._side(c, a)[1]) for c, a in zip(channels, carriers, strict=True)) * 1.05
    points = 2003
    wrong = busy = 0
    marks = [float(v) for o in overlaps for v in (o.lo, o.hi)]
    for n in range(points):
        f = -end + 2 * end * (n + 0.5) / points
        inside = 0
        for c, a in zip(channels, map(float, carriers), strict=True):
            w = float(c.B)
            for k in range(-3, 4) if fm else (0,):
                v = f - k * float(fm) if fm else f
                if c.kind == "base":
                    inside += abs(v) < w
                elif c.kind == "half" or fm and c.kind in ("dsb", "am") and abs(2 * a - float(fm)) < 1e-12 * float(fm):
                    inside += abs(v - a) < w
                elif c.kind in ("dsb", "am"):
                    inside += (abs(v - a) < w) + (abs(v + a) < w)
                else:
                    up = 1 if c.kind == "usb" else -1
                    inside += (0 < up * (v - a) < w) + (0 < -up * (v + a) < w)
        said = any(float(o.lo) < f < float(o.hi) for o in overlaps)
        near = any(abs(f - m) < 1e-9 * end for m in marks)
        busy += inside > 0
        wrong += (inside > 1) != said and not near
    out.checks.append({"text": f"Contando bandas en {points} frecuencias salen los mismos solapes", "ok": wrong == 0, "detail": f"Hay señal en el {num(100 * busy / points)} % del eje" + (f"; no coinciden {wrong}." if wrong else ".")})


def _tones(out: Study, channels, levels, fm, limit, text: str, N: str, L: str, unit: str) -> None:
    """El mismo tono, o tonos, en todas las entradas: dónde salen y qué altura tienen en la DFT."""
    if fm is None:
        raise bad("Para ver los tonos en la DFT hace falta f_m")
    fs = [number(t, "Cada tono", zero=True) for t in re.split(r"[;\s]+", text.strip()) if t]
    if len(fs) > 4:
        raise bad("Como mucho cuatro tonos")
    points, length = number(N, "N", empty=Fraction(1024)), number(L, "L", empty=None)
    length = points if length is None else length
    if points.denominator != 1 or length.denominator != 1 or points > 2 ** 14 or length > points:             # type: ignore[union-attr,operator]
        raise bad("N y L tienen que ser enteros, con L ≤ N ≤ 16384")
    n, long = int(points), int(length)                                                                       # type: ignore[arg-type]
    carriers = B.plan(channels, fm).carriers
    lines: list[tuple[str, Fraction, float]] = []
    gone = []
    for i, (c, at, level) in enumerate(zip(channels, carriers, levels, strict=True)):
        for f in fs:
            if f >= c.B:                                                                                     # type: ignore[operator]
                gone.append(f"{num(f)} {unit} en x{_sub(i)}")
                continue
            half = float(level) / 2
            if c.kind == "base":
                got = [(f, half), (-f, half)]
            elif c.kind == "half":
                got = [(at + f, half), (at - f, half)]
            elif c.kind in ("dsb", "am"):
                got = [(s * at + t * f, half / 2) for s in (1, -1) for t in (1, -1)]
            else:
                up = 1 if c.kind == "usb" else -1
                got = [(at + up * f, half / 2), (-at - up * f, half / 2)]
            lines += [(f"x{_sub(i)}", v / fm % 1, a) for v, a in got]
        if c.kind == "am":
            lines += [(f"portadora {i + 1}", s * at / fm % 1, 0.5) for s in (1, -1)]
    if gone:
        out.notes.append("Fuera de la banda, no pasan: " + ", ".join(gone) + ".")
    if not lines:
        return
    met: dict[Fraction, list] = {}
    for who, F, a in lines:
        row = met.setdefault(F, [[], 0.0])
        row[0] += [who] if who not in row[0] else []
        row[1] += a

    def dft(k: int) -> float:
        total = 0j
        for F, (_who, a) in met.items():
            w = 2 * math.pi * (float(F) - k / n)
            total += a * (long if abs(math.sin(w / 2)) < 1e-12 else (1 - cmath.exp(1j * w * long)) / (1 - cmath.exp(1j * w)))
        return abs(total)
    for F, (who, a) in sorted(met.items()):
        k = round(F * n) % n
        out.tones.append([" + ".join(who), num(F), f"{k}" if F * n % 1 == 0 else f"≈ {k}", num(a * long), num(dft(k))])
    shown = range(n) if n <= 2048 else sorted({*range(0, n, max(1, n // 1500)), *(round(F * n) % n for F in met)})
    out.plots["dft"] = [Line(f"|Y[k]|, N = {n}, L = {long}", "dft", [float(k) for k in shown], [dft(k) for k in shown])]
    terms = []
    for i, (c, at, level) in enumerate(zip(channels, carriers, levels, strict=True)):
        x = " + ".join(f"np.cos(2*np.pi*{float(f / fm)!r}*n)" for f in fs if f < c.B)                        # type: ignore[operator]
        if not x or c.kind in ("usb", "lsb"):
            if x:
                up = 1 if c.kind == "usb" else -1
                terms.append(f"{float(level) / 2!r}*({' + '.join(f'np.cos(2*np.pi*{float((at + up * f) / fm)!r}*n)' for f in fs if f < c.B)})")      # type: ignore[operator]
            continue
        carry = "" if c.kind == "base" else f"*np.cos(2*np.pi*{float(at / fm)!r}*n)"
        terms.append(f"({'1 + ' if c.kind == 'am' else ''}{float(level)!r}*({x})){carry}")
    out.code = "\n".join(["import numpy as np", f"n = np.arange({long})", "y = (" + "\n     + ".join(terms) + ")", f"Y = np.abs(np.fft.fft(y, {n}))", f"for k in {[round(F * n) % n for F in sorted(met)]}:", "    print(k, round(Y[k], 3))"])


__all__ = ["EXAMPLES", "KINDS", "UNITS", "Study", "bad", "number", "study"]
