# SPDX-License-Identifier: MIT
"""«Muestrear»: qué queda de una suma de tonos o de una banda al tomar muestras cada 1/f_m, y qué sale al volver a t."""

from __future__ import annotations

import cmath
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.application.discrete_system import Line, angle, num
from academic_core.application.multiplex_study import UNITS, _time, bad, number
from academic_core.domain.signals import sampling_rules as R
from academic_core.domain.signals.continuous_text import read_wave
from academic_core.domain.signals.errors import SignalsError

_LOW = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
#: Convertidores de vuelta: id, nombre, exponente del sinc.
DACS = (("ideal", "Ideal", 0), ("hold", "Retenedor", 1), ("line", "Lineal", 2))
TONES = (
    ("two", "Dos tonos que caen juntos", "2cos(2π·2t) + cos(2π·6t)", "8", "kHz"),
    ("above", "F por encima de 1/2", "cos(2π·0,52t) + cos(2π·0,66t) + cos(2π·0,78t)", "1", "Hz"),
    ("wheel", "La rueda que va hacia atrás", "cos(2π·23t) + sen(2π·23t)", "24", "Hz"),
    ("edge", "Justo en f_m/2", "sen(2π·4t)", "8", "kHz"),
    ("product", "Modulada", "cos(2π·t)·cos(2π·10t)", "48", "kHz"),
)
BANDS = (
    ("base", "Banda base", "0", "4", "10", "kHz"),
    ("short", "f_m corta", "0", "4", "6", "kHz"),
    ("radio", "Paso banda", "20", "25", "13", "MHz"),
    ("voice", "Teléfono", "0,3", "3,4", "8", "kHz"),
)


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    heads: list[str] = field(default_factory=list)
    table: list[list[str]] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    back: list[dict] = field(default_factory=list)                          # la vuelta a t
    good: bool = False
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)
    code: str = ""
    sound: tuple[tuple[tuple[float, float, float], ...], tuple[tuple[float, float, float], ...]] = ((), ())     # (A, hercios, fase): original y recuperada
    error: str = ""


def _row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def _lasts(v, unit: str) -> str:
    """Una duración en la unidad que deja la cifra legible. ``v`` va en la inversa de ``unit``."""
    s = Fraction(v) / {"Hz": 1, "kHz": 1000, "MHz": 10 ** 6}[unit]
    for name, size in (("s", 1), ("ms", 1000), ("µs", 10 ** 6), ("ns", 10 ** 9)):
        if s * size >= 1:
            break
    return f"{num(float(s * size))} {name}" if s else f"0 {_time(unit)}"


def _near(v: float) -> Fraction | float:
    f = Fraction(v).limit_denominator(100000)
    return f if abs(f - v) <= 1e-12 * max(1.0, abs(v)) else v


def _cos(z: complex, F, letter: str = "n") -> str:
    """|z|·cos(2πF·n + fase); con F 0 o 1/2 en n, solo la parte que se ve."""
    if F == 0:
        return num(z.real)
    size, phase = abs(z), cmath.phase(z)
    if abs(phase + math.pi / 2) < 1e-9:
        body = f"sen(2π·{num(F)}·{letter})"
    elif abs(phase - math.pi / 2) < 1e-9:
        size, body = -size, f"sen(2π·{num(F)}·{letter})"
    elif abs(abs(phase) - math.pi) < 1e-9:
        size, body = -size, f"cos(2π·{num(F)}·{letter})"
    else:
        tail = "" if abs(phase) < 1e-9 else f" {'−' if phase < 0 else '+'} {angle(abs(phase)).replace(' rad', '')}"
        body = f"cos(2π·{num(F)}·{letter}{tail})"
    return body if abs(size - 1) < 1e-12 else "−" + body if abs(size + 1) < 1e-12 else f"{num(size)}·{body}"


def _chain(rows: list[str]) -> str:
    return " + ".join(rows).replace("+ −", "− ") or "0"


def read_tones(text: str) -> tuple[list[tuple[Fraction | float, complex]], Callable[[float], float]]:
    """[(f, fasor)], de menor a mayor f, y la función."""
    if not text.strip():
        raise bad("Escribe la señal, por ejemplo 2cos(2π·2t) + cos(2π·6t)")
    w = read_wave(text)
    if w.deltas or w.items is None or any(i.win is not None or abs(i.s.real) > 1e-12 * abs(i.s) for i in w.items):
        raise bad("Aquí la señal es una suma de cosenos y senos. Para una banda entera usa «Una banda»")
    found: dict[Fraction | float, complex] = {}
    for i in w.items:
        f = _near(abs(i.s.imag) / (2 * math.pi))
        # un sumando con s = 0 es la continua; en los demás, el par conjugado se junta en un fasor
        found[f] = found.get(f, 0j) + (i.c if i.s.imag >= 0 else i.c.conjugate())
    out = [(f, z) for f, z in sorted(found.items()) if abs(z) > 1e-12]
    if not out:
        raise bad("La señal es 0")
    if len(out) > 12:
        raise bad("Como mucho doce tonos distintos")
    return out, w.run


def tones(text: str, fm: str, unit: str = "kHz", dac: str = "ideal") -> Study:
    try:
        found, run = read_tones(text)
        rate = number(fm, "f_m")
        if rate is None:
            raise bad("Falta la frecuencia de muestreo")
        order = next((o for i, _n, o in DACS if i == dac), 0)
        return _tones(found, run, rate, unit, order)
    except SignalsError as e:
        return Study(error=e.message)


def _tones(found, run, fm: Fraction, unit: str, order: int) -> Study:
    out = Study(heads=["f", "F = f/f_m", "F que se ve", "f que se ve", ""])
    top = found[-1][0]
    folds = [(f, z, R.fold(f, fm)) for f, z in found]
    out.good = 2 * top < fm
    edge = any(p.seen == Fraction(1, 2) for _f, _z, p in folds)
    # el mismo coseno en n: F plegada, con la fase cambiada de signo si cae del revés
    seen: dict[Fraction | float, complex] = {}
    who: dict[Fraction | float, list] = {}
    for f, z, p in folds:
        v = z.conjugate() if p.turned else z
        F = _near(float(p.seen))
        seen[F] = seen.get(F, 0j) + v
        who.setdefault(F, []).append(f)
    for F in list(seen):
        if F in (0, Fraction(1, 2)):
            seen[F] = complex(seen[F].real)                                 # del seno no queda nada: sen(πn) = 0
    kept = {F: z for F, z in sorted(seen.items()) if abs(z) > 1e-12}
    for f, _z, p in folds:
        same = [g for g in who[_near(float(p.seen))] if g != f]
        out.table.append([f"{num(f)} {unit}", num(p.F), num(p.seen), f"{num(p.seen * fm)} {unit}",
                          ("junto a " + ", ".join(num(g) for g in same)) if same else "del revés" if p.turned else "otra réplica" if p.folds else "intacto" if p.seen != Fraction(1, 2) else "en el borde"])
    out.kpi = [{"name": "f_m mínima", "value": f"> {num(2 * top)} {unit}", "note": "el doble del tono más alto"},
               {"name": "¿Se recupera?", "value": "Sí" if out.good else "No", "note": f"con f_m = {num(fm)} {unit}"},
               {"name": "Una muestra cada", "value": _lasts(1 / fm, unit), "note": f"{num(float(fm / top))} por periodo del más rápido" if top else "continua"},
               {"name": "Cambian de sitio", "value": str(sum(p.folds > 0 for _f, _z, p in folds)), "note": f"de {len(folds)} {'tono' if len(folds) == 1 else 'tonos'}"}]
    x_n = _chain([_cos(z, F) for F, z in kept.items()])
    out.steps = [_row("Las muestras", f"t = n/f_m: cada f pasa a F = f/f_m, y x[n] = {_chain([_cos(z, _near(float(p.F))) for _f, z, p in folds])}."),
                 _row("Entre 0 y 1/2", f"cos(2πFn) no cambia si a F se le suma un entero, ni si se le cambia el signo: x[n] = {x_n}.")]
    if any(len(v) > 1 for v in who.values()):
        out.steps.append(_row("Se juntan", "; ".join(f"{' y '.join(num(f) for f in v)} {unit} caen en F = {num(F)}" for F, v in who.items() if len(v) > 1) + ". Se suman con su fase y ya no se pueden separar."))
    names = [num(v) for k in range(4) for v in ((k * fm - next(iter(kept), Fraction(0)) * fm), (k * fm + next(iter(kept), Fraction(0)) * fm)) if v > 0]
    if kept and next(iter(kept)) not in (0, Fraction(1, 2)):
        out.steps.append(_row("Los que darían lo mismo", f"Con F = {num(next(iter(kept)))} salen las mismas muestras de {', '.join(names[:5])}… {unit}: k·f_m ± f."))
    if edge:
        out.notes.append("Un tono en f_m/2 solo deja su parte en coseno: según la fase, las muestras pueden ser todas 0.")
    if not out.good and not edge:
        out.notes.append(f"Con un paso bajo antes de muestrear, los tonos de {num(fm / 2)} {unit} para arriba se pierden, pero no estropean los demás.")
    _back(out, found, kept, fm, unit, order)
    _tone_plots(out, found, kept, run, fm, order, folds)
    worst = max(abs(run(float(n / fm)) - sum(abs(z) * math.cos(2 * math.pi * float(F) * n + cmath.phase(z)) for F, z in kept.items())) for n in range(-20, 21))
    size = sum(abs(z) for _f, z in found)
    out.checks.append({"text": "x(n/f_m) y x[n] dan lo mismo", "ok": worst < 1e-9 * max(1.0, size), "detail": f"En 41 muestras, la mayor diferencia es {num(worst)}."})
    if any(not c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
    hz = {"Hz": 1.0, "kHz": 1e3, "MHz": 1e6}[unit]
    out.sound = (tuple((abs(z), float(f) * hz, cmath.phase(z)) for f, z in found if f), tuple((abs(z), float(F * fm) * hz, cmath.phase(z)) for F, z in kept.items() if F))
    parts = " + ".join(f"{abs(z)!r}*np.cos(2*np.pi*{float(f)!r}*t + {cmath.phase(z)!r})" for f, z in found)
    out.code = f"import numpy as np\nfm = {float(fm)!r}\nx = lambda t: {parts}\nn = np.arange(16)\nprint(np.round(x(n/fm), 4))"
    return out


def _back(out: Study, found, kept, fm, unit: str, order: int) -> None:
    letter = "t"
    if order == 0:
        out.back = [_row("Con un convertidor ideal", f"x̂(t) = {_chain([_cos(z, F * fm, letter) for F, z in kept.items()])}" + (", la de partida." if out.good else ", que no es la de partida."))]
        return
    name = "sinc(f/f_m)" if order == 1 else "sinc²(f/f_m)"
    out.back = [_row("Retenedor" if order == 1 else "Unir con rectas", f"Cada muestra sale con un pulso {'cuadrado' if order == 1 else 'triangular'}: el espectro queda multiplicado por {name}" + (f" y todo llega medio periodo de muestreo tarde, {_lasts(1 / (2 * fm), unit)}." if order == 1 else "."))]
    rows = []
    for F in kept:
        if F:
            d = R.droop(F, 1, order)
            rows.append(f"{num(F * fm)} {unit}: × {num(d)} ({num(20 * math.log10(d))} dB)")
    out.back.append(_row("Lo que baja cada tono", "; ".join(rows) + "." if rows else "Solo hay continua: no baja nada."))
    images = []
    for F, z in kept.items():
        for v in (1 - F, 1 + F) if F else ():
            images.append((float(v * fm), abs(z) * R.droop(v, 1, order)))
    if images:
        images.sort()
        out.back.append(_row("Réplicas que quedan", "; ".join(f"{num(f)} {unit} con {num(a)}" for f, a in images[:4]) + ". Las quita el filtro de después."))


def _tone_plots(out: Study, found, kept, run, fm, order: int, folds) -> None:
    slow = min([float(f) for f, _z in found if f] + [float(F * fm) for F in kept if F] or [float(fm) / 8])
    top = max(float(found[-1][0]), float(fm) / 2)
    end = min(2 / slow, 24 / float(fm), 40 / top)
    end = max(end, 6 / float(fm))
    n = 700
    ts = [end * i / n for i in range(n + 1)]
    marks = [k / float(fm) for k in range(int(end * float(fm) + 1e-9) + 1)]
    back = [sum(abs(z) * math.cos(2 * math.pi * float(F * fm) * t + cmath.phase(z)) for F, z in kept.items()) for t in ts]
    if order:
        def at(k: int) -> float:
            return run(k / float(fm))
        def held(t: float) -> float:
            u = t * float(fm)
            k = math.floor(u + 1e-9)
            return at(k) if order == 1 else at(k) + (at(k + 1) - at(k)) * (u - k)
        back = [held(t) for t in ts]
    out.plots["time"] = [Line("x(t)", "x", ts, [run(t) for t in ts]), Line("x̂(t)", "y", ts, back), Line("muestras", "here", marks, [run(t) for t in marks])]
    out.plots["lines"] = [Line("antes", "x", [float(f) for f, _z in found], [abs(z) for _f, z in found]), Line("después", "h", [float(F * fm) for F in kept], [abs(z) for z in kept.values()])]


#: Filas de la tabla de f_m que valen.
SHOWN = 12


def _inward(v: Fraction, up: bool) -> str:
    """En decimal con cinco cifras, redondeado hacia dentro del intervalo para que lo escrito siga valiendo."""
    if not v:
        return "0"
    step = Fraction(10) ** (math.floor(math.log10(float(v))) - 4)
    k = v / step
    return num(v) if k.denominator == 1 else num(float((math.ceil(k) if up else math.floor(k)) * step))


def band(lo: str, hi: str, fm: str = "", unit: str = "kHz", dac: str = "ideal") -> Study:
    try:
        low, high = number(lo, "La frecuencia más baja", zero=True, empty=Fraction(0)), number(hi, "La frecuencia más alta")
        if high is None:
            raise bad("Falta la frecuencia más alta de la banda")
        if low >= high:                                                     # type: ignore[operator]
            raise bad("La frecuencia más baja tiene que ser menor que la más alta")
        return _band(low, high, number(fm, "f_m"), unit, next((o for i, _n, o in DACS if i == dac), 0))        # type: ignore[arg-type]
    except SignalsError as e:
        return Study(error=e.message)


def _band(lo: Fraction, hi: Fraction, fm: Fraction | None, unit: str, order: int) -> Study:
    B = hi - lo
    zones = R.valid_rates(lo, hi, SHOWN)
    many = math.floor(hi / B)
    out = Study(heads=["Veces que se pliega", "f_m desde", "hasta", "Cómo queda"])
    for n, a, b in zones:
        out.table.append([str(n - 1), f"{_inward(a, True)} {unit}", f"{_inward(b, False)} {unit}" if b is not None else "sin límite", "del derecho" if n % 2 else "del revés"])
    least = zones[0][1] if many <= SHOWN else None
    inside = next(((n, a, b) for n, a, b in zones if fm is not None and a <= fm and (b is None or fm <= b)), None)
    if fm is not None and many > SHOWN and inside is None:
        n = math.floor(2 * hi / fm)
        for m in (n, n + 1):
            if m >= 1 and 2 * hi / m <= fm and (m == 1 or fm <= 2 * lo / (m - 1)):
                inside = (m, 2 * hi / m, 2 * lo / (m - 1) if m > 1 else None)
    least = 2 * hi / many if least is None else least
    out.good = fm is None or inside is not None
    out.kpi = [{"name": "f_m mínima", "value": f"{num(least)} {unit}", "note": "2·f_H / parte entera de f_H/B" if lo else "2B"},
               {"name": "¿Se recupera?", "value": "Sí" if out.good and fm else "No" if fm else "—", "note": f"con f_m = {num(fm)} {unit}" if fm else "escribe f_m"},
               {"name": "Ancho de banda", "value": f"{num(B)} {unit}", "note": f"de {num(lo)} a {num(hi)} {unit}"},
               {"name": "Una muestra cada", "value": _lasts(1 / (fm or least), unit), "note": "" if fm else "como mucho"}]
    if lo:
        out.steps.append(_row("Plegar a propósito", f"Con f_m ≥ {num(2 * hi)} {unit} no se pliega nada. Como por debajo de {num(lo)} {unit} no hay señal, también valen f_m más bajas si cada réplica cae en un hueco: 2·f_H/n ≤ f_m ≤ 2·f_L/(n−1)."))
        out.steps.append(_row("Hasta dónde se puede bajar", f"n ≤ f_H/B = {num(hi / B)}, así que n = {many} y f_m ≥ 2·{num(hi)}/{many} = {num(least)} {unit}. Nunca por debajo de 2B = {num(2 * B)} {unit}."))
        if many > 1:
            out.notes.append("Cerca de los límites, un error pequeño en f_m o en la banda ya hace que se pisen: deja margen. El convertidor tiene que dejar pasar f_H aunque muestree despacio.")
    else:
        out.steps.append(_row("Teorema de muestreo", f"f_m ≥ 2B = {num(2 * hi)} {unit}, es decir T ≤ 1/(2B) = {_lasts(1 / (2 * hi), unit)}. Un tono puro justo en B necesita más, no igual."))
    if many > SHOWN:
        out.notes.append(f"Hay {many} intervalos de f_m que valen; la tabla enseña los de n ≤ {SHOWN}, los menos delicados.")
    if fm is not None:
        _with_rate(out, lo, hi, fm, unit, inside, order)
    return out


def _with_rate(out: Study, lo, hi, fm, unit: str, inside, order: int) -> None:
    pieces = [(lo, hi), (-hi, -lo)] if lo else [(-hi, hi)]
    if fm < (hi - lo) / 50:
        raise bad("Esa f_m es más de cincuenta veces menor que la banda")
    rows = []
    for a, b in pieces:
        first, last = math.floor((-fm / 2 - b) / fm), math.ceil((fm / 2 - a) / fm)
        rows += [(a + k * fm, b + k * fm, a == pieces[0][0]) for k in range(first, last + 1) if a + k * fm < fm / 2 and b + k * fm > -fm / 2]
    clash = []
    for i, (a, b, _u) in enumerate(rows):
        for c, d, _v in rows[i + 1:]:
            s, e = max(a, c, -fm / 2), min(b, d, fm / 2)
            if s < e:
                clash.append((s, e))
    out.good = not clash
    if inside is not None:
        n = inside[0]
        base = (lo - (n - 1) * fm / 2, hi - (n - 1) * fm / 2) if n % 2 else (n * fm / 2 - hi, n * fm / 2 - lo)
        out.steps.append(_row("Dónde queda", f"Entre {num(base[0])} y {num(base[1])} {unit}, F de {num(base[0] / fm)} a {num(base[1] / fm)}" + (", del derecho." if n % 2 else ", del revés: lo que estaba arriba queda abajo. Multiplicar por (−1)ⁿ le da la vuelta.")))
        if n == 1:
            out.back.append(_row("Filtro antes de muestrear", f"Paso hasta f_p = {num(hi)} {unit} (F = {num(hi / fm)}) y atenuada desde f_a = f_m − f_p = {num(fm - hi)} {unit} (F = {num(1 - hi / fm)})."))
            if fm == 2 * hi:
                out.notes.append("Con f_m = 2B justo no queda sitio entre f_p y f_a: haría falta un filtro ideal.")
        else:
            left, right = n * fm / 2 - hi, lo - (n - 1) * fm / 2
            out.back.append(_row("Filtro antes de muestrear", f"Paso banda de {num(lo)} a {num(hi)} {unit}. Lo que pase de {num(hi + 2 * left)} {unit} o por debajo de {num(lo - 2 * right)} {unit} cae encima."))
            out.back.append(_row("Margen de f_m", f"De {_inward(inside[1], True)} a {_inward(inside[2], False)} {unit}. La elegida queda a {num(float(min(fm - inside[1], inside[2] - fm)))} {unit} del borde."))
    else:
        spans = sorted({(max(s, Fraction(0)), e) for s, e in clash if e > 0})
        out.notes.insert(0, "Se pisa " + ", ".join(f"entre {num(s)} y {num(e)} {unit}" for s, e in _merge(spans)) + ".")
        if not lo:
            out.back.append(_row("Si no se puede subir f_m", f"Un paso bajo antes: con B' = {num(fm / 2)} {unit} se conserva lo que cabe; basta quitar desde {num(fm - hi)} {unit} para que lo de abajo quede limpio." if fm > hi else f"Un paso bajo antes, hasta {num(fm / 2)} {unit}."))
    if order and lo == 0 and inside is not None:
        d = R.droop(hi, fm, order)
        name = "sinc(f/f_m)" if order == 1 else "sinc²(f/f_m)"
        out.back.append(_row("Lo que deforma el convertidor", f"Multiplica por {name}: en {num(hi)} {unit} baja a {num(d)}, {num(20 * math.log10(d))} dB."))
        out.back.append(_row("Filtro de reconstrucción", f"H(f) = Π(f/{num(2 * hi)}) / {name}: sube hasta {num(-20 * math.log10(d))} dB en {num(hi)} {unit} y tiene que haber cortado en {num(fm - hi)} {unit}."))
    if not order and lo == 0 and inside is not None:
        out.back.append(_row("Filtro de reconstrucción", f"Paso bajo ideal: x̂(t) = Σ x[n]·sinc({num(fm)}t − n)."))
    shapes = {True: ([], []), False: ([], [])}
    if lo:
        for a, b, up in sorted(rows):
            xs, ys = shapes[up]
            xs += [float(v) for v in (a, a, b, b)]
            ys += [0.0, *((0.45, 1.0) if up else (1.0, 0.45)), 0.0]
    else:
        for a, b, _u in sorted(rows):
            up = a == -hi
            xs, ys = shapes[up]
            xs += [float(v) for v in (a, (a + b) / 2, b)]
            ys += [0.0, 1.0, 0.0]
    names = ("de f > 0", "de f < 0") if lo else ("X(f)", "réplicas")
    out.plots["band"] = [Line(names[0 if up else 1], "x" if up else "h", *_trim(*shapes[up], float(fm) / 2)) for up in (True, False) if shapes[up][0]]
    if clash:
        xs, ys = [], []
        for s, e in _merge(sorted(clash)):
            xs += [float(v) for v in (s, s, e, e)]
            ys += [0.0, 0.1, 0.1, 0.0]
        out.plots["band"].append(Line("se pisan", "clash", xs, ys))
    wrong = 0
    for i in range(2003):                                                  # sin intervalos: cuántas frecuencias de antes caen en cada una
        f = float(fm) * (-0.5 + (i + 0.5) / 2003)
        count = sum(float(lo) < abs(f + k * float(fm)) < float(hi) for k in range(-int(hi / fm) - 2, int(hi / fm) + 3))
        inside_clash = any(float(s) < f < float(e) for s, e in clash)
        near = any(abs(f - float(v)) < 1e-9 * float(fm) for p in clash for v in p)
        wrong += (count > 1) != inside_clash and not near
    out.checks.append({"text": "Buscando qué frecuencias caen en cada una de 2003 salen los mismos solapes", "ok": wrong == 0 and (not clash) == (inside is not None), "detail": f"No coinciden {wrong}." if wrong else "Coinciden todas."})
    if any(not c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")


def _merge(spans):
    out: list = []
    for a, b in spans:
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _trim(xs: list[float], ys: list[float], end: float) -> tuple[list[float], list[float]]:
    """Recorta una línea quebrada a [−end, end]."""
    ax, ay = [], []
    for a, b, u, v in zip(xs, xs[1:], ys, ys[1:], strict=False):
        if b < -end or a > end:
            continue
        s, e = max(a, -end), min(b, end)
        u2, v2 = (u + (v - u) * (s - a) / (b - a), u + (v - u) * (e - a) / (b - a)) if b > a else (u, v)
        if not ax or (ax[-1], ay[-1]) != (s, u2):
            ax.append(s)
            ay.append(u2)
        ax.append(e)
        ay.append(v2)
    return ax, ay


def turns(count: str, B: str, fm: str = "", bits: str = "", extra: str = "", unit: str = "kHz") -> Study:
    """Multiplexar por turnos (TDM): una muestra de cada señal en cada trama."""
    try:
        n, width, rate = number(count, "El número de señales"), number(B, "B"), number(fm, "f_m")
        b, more = number(bits, "Los bits"), number(extra, "Las ranuras de más", zero=True, empty=Fraction(0))
        if n is None or width is None:
            raise bad("Faltan el número de señales y su ancho de banda")
        if n.denominator != 1 or more.denominator != 1 or n > 10000 or more > 10000 or b is not None and (b.denominator != 1 or b > 64):       # type: ignore[union-attr,operator]
            raise bad("Señales, ranuras y bits tienen que ser enteros (hasta 64 bits)")
        return _turns(int(n), width, rate, None if b is None else int(b), int(more), unit)                  # type: ignore[arg-type]
    except SignalsError as e:
        return Study(error=e.message)


def _turns(n: int, B: Fraction, fm: Fraction | None, bits: int | None, more: int, unit: str) -> Study:
    each = fm or 2 * B
    slots = n + more
    pace = each * slots
    out = Study(heads=["Ranura", "Desde", "Hasta", "Lleva"], good=each >= 2 * B)
    slot = 1 / pace
    speed = {"Hz": "bit/s", "kHz": "kbit/s", "MHz": "Mbit/s"}[unit]
    out.kpi = [{"name": "Trama", "value": _lasts(1 / each, unit), "note": f"máximo 1/(2B) = {_lasts(1 / (2 * B), unit)}"},
               {"name": "Cada ranura", "value": _lasts(slot, unit), "note": f"D ≤ T/{slots}"},
               {"name": "Muestras en la línea", "value": f"{num(pace)} {unit}", "note": f"{slots} × {num(each)}"},
               {"name": "¿Se recuperan?", "value": "Sí" if out.good else "No", "note": f"2B = {num(2 * B)} {unit}"}]
    out.steps = [_row("Muestrear cada una", f"T ≤ 1/(2B) = {_lasts(1 / (2 * B), unit)}. " + (f"Con f_m = {num(each)} {unit}, T = {_lasts(1 / each, unit)}." if fm else "Sin otra f_m, se toma ese límite.")),
                 _row("Repartir la trama", f"En cada T caben {slots} ranuras: D ≤ T/{slots} = {_lasts(slot, unit)}" + (f", {num(more)} de ellas para sincronía o señalización." if more else ".")),
                 _row("En la línea", f"{slots}·f_m = {num(pace)} {unit}. Con pulsos ideales basta un ancho de banda de {num(pace / 2)} {unit}; en FDM con BLU serían {num(n * B)} {unit}.")]
    if bits:
        out.kpi.append({"name": "Velocidad", "value": f"{num(pace * bits)} {speed}", "note": f"{bits} bits por muestra"})
        out.steps.append(_row("En bits", f"{slots} × {num(each)} × {bits} = {num(pace * bits)} {speed}; cada bit dura {_lasts(slot / bits, unit)}. Con pulsos ideales, {num(pace * bits / 2)} {unit}."))
        out.steps.append(_row("Ruido de cuantificar", f"Con {bits} bits, un seno a fondo de escala queda {num(6.0206 * bits + 1.7609)} dB por encima del ruido (6,02·b + 1,76)."))
    out.back = [_row("Separarlas", "Tomar una muestra de cada T en el instante de su ranura, y un paso bajo hasta B." + ("" if out.good else " Con esa f_m ya venían con aliasing.")),
                _row("Si el reloj se desvía", f"Un error de más de media ranura, {_lasts(slot / 2, unit)}, lee la señal de al lado: por eso hace falta sincronía de trama.")]
    if not out.good:
        out.notes.append(f"f_m = {num(each)} {unit} no llega a 2B = {num(2 * B)} {unit}: cada señal se estropea al muestrearla.")
    for i in range(slots) if slots <= 12 else (*range(10), None, slots - 1):
        if i is None:
            out.table.append(["…", "", "", ""])
            continue
        out.table.append([str(i + 1), _lasts(i * slot, unit), _lasts((i + 1) * slot, unit), "x" + str(i + 1).translate(_LOW) if i < n else "de más"])
    seen = min(n, 4)
    curves = []
    T = float(1 / each)
    for i in range(seen):
        level = [0.55 + 0.4 * math.cos(2 * math.pi * k / 5 + 1.3 * i) for k in range(3)]
        xs, ys = [], []
        for k in range(3):
            s = k * T + i * float(slot)
            xs += [s, s, s + float(slot), s + float(slot)]
            ys += [0.0, level[k], level[k], 0.0]
        curves.append(Line("x" + str(i + 1).translate(_LOW), f"band{i}", xs, ys))
    out.plots["frame"] = curves
    return out


__all__ = ["BANDS", "DACS", "TONES", "UNITS", "Study", "band", "read_tones", "tones", "turns"]
