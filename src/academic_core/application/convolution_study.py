# SPDX-License-Identifier: MIT
"""La pantalla «Convolución y correlación»: dos señales, en n o en t, y su convolución o su correlación paso a paso.

El resultado sale en forma cerrada por tramos (``domain.signals.closed_convolution``). Se compara con la suma o la integral hecha
muestra a muestra sobre las señales tal como se han escrito."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import lru_cache

from academic_core.application.discrete_system import Line, _count, _shift, _sum, angle, num, sup
from academic_core.application.fourier_study import _around, _numeric, _pieces, _plus_first, _shape_line, _span, exact
from academic_core.domain.signals import closed_convolution as C
from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals import piecewise_sequence as Q
from academic_core.domain.signals.continuous_text import Wave, read_wave
from academic_core.domain.signals.errors import SignalsError

INF = math.inf
#: (id, nombre, conv/corr, n/t, primera, segunda)
EXAMPLES = (
    ("echo", "Pulso ∗ eco", "conv", "n", "p5[n+2]", "δ[n] − 0.5δ[n−10]"),
    ("decay", "Pulso ∗ exponencial", "conv", "n", "p4[n]", "0.8^n·u[n]"),
    ("list", "Dos listas", "conv", "n", "{1, 2, ↑3, 1}", "{1, −1, 2}"),
    ("tone", "Tono por una media", "conv", "n", "cos(2πn/8)·u[n]", "p4[n]/4"),
    ("auto", "Autocorrelación", "corr", "n", "p5[n+2] − 0.5p5[n−8]", "p5[n+2] − 0.5p5[n−8]"),
    ("delay", "Buscar un retardo", "corr", "n", "2δ[n−6] − 2δ[n−7] + 2δ[n−8] + 2δ[n−9]", "{1, −1, 1, 1}"),
    ("rects", "Dos rectángulos", "conv", "t", "Π(t/4)", "2Π((t−1)/2)"),
    ("rc", "Pulso por un RC", "conv", "t", "Π((t−1)/2)", "2e^(−2t)·u(t)"),
    ("matched", "Filtro adaptado", "corr", "t", "Π(t−1/2) − Π(t−3/2)", "Π(t−1/2) − Π(t−3/2)"),
)
#: filas y columnas como mucho de la tabla de copias, muestras que se escriben y se dibujan
_COPIES, _COLUMNS, _LISTED, _DRAWN = 10, 16, 32, 400


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    pieces: list[list[str]] = field(default_factory=list)                   # tramo, solape, expresión
    samples: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)                         # en el instante elegido
    facts: list[dict] = field(default_factory=list)
    copies: list[list[str]] = field(default_factory=list)                   # la primera fila son las cabeceras
    circular: list[dict] = field(default_factory=list)
    circular_error: str = ""
    finite: bool = False
    at: float = 0.0
    low: float = 0.0
    high: float = 1.0
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)              # both, product, y, circular
    marks: dict[str, tuple[float, ...]] = field(default_factory=dict)
    code: str = ""
    error: str = ""


def _row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def _kpi(name: str, value: str, note: str = "") -> dict:
    return {"name": name, "value": value, "note": note}


def _top(letter: str, grows: bool, value: str, where: str) -> dict:
    return _kpi(f"Máximo de |{letter}|", "∞", "crece sin límite") if grows else _kpi(f"Máximo de |{letter}|", value, where)


def _real(v) -> Fraction | float:
    return v if isinstance(v, Fraction) else complex(v).real


def _say(v) -> str:
    v = _real(v)
    return num(v) if isinstance(v, Fraction) else exact(v)


def _names(corr: bool, same: bool) -> tuple[str, str, str]:
    """(resultado, segunda señal, letra del resultado)."""
    return ("r_x" if same else "r_xy", "y", "r") if corr else ("y", "h", "y")


# --------------------------------------------------------------------------- #
# En n
# --------------------------------------------------------------------------- #

def _terms(inside: dict) -> str:
    """``Σ c·n^m·a^n`` como cuenta en n."""
    rows = []
    left = sorted(inside.items(), key=lambda kv: (kv[0][1] == 1, -kv[0][0], abs(kv[0][1])))
    while left:
        (m, a), c = left.pop(0)
        power = "" if not m else "n" if m == 1 else f"n{sup(m)}"
        size = abs(a)
        base = num(a if isinstance(a, Fraction) else a.real if not a.imag else size)
        grow = "" if a == 1 or not isinstance(a, Fraction) and a.imag and abs(size - 1) < 1e-12 else (f"({base})" if "/" in base or "−" in base or "·" in base else base) + "ⁿ"
        if not isinstance(a, Fraction) and a.imag:
            left = [kv for kv in left if not (kv[0][0] == m and abs(kv[0][1] - a.conjugate()) < 1e-9 * size)]
            turn, phase = cmath.phase(a), cmath.phase(complex(c))
            if turn < 0:
                turn, phase = -turn, -phase
            size, name = 2 * abs(c), "cos"
            if abs(abs(phase) - math.pi / 2) < 1e-10:
                size, name, phase = -math.copysign(size, phase), "sen", 0.0
            elif abs(abs(phase) - math.pi) < 1e-10:
                size, phase = -size, 0.0
            head = angle(turn)
            head = f"{num(turn)}n" if "rad" in head else head.replace("π", "πn", 1)
            tail = "" if abs(phase) < 1e-10 else f" {'−' if phase < 0 else '+'} {angle(abs(phase)).replace(' rad', '')}"
            rows.append((size, "·".join(p for p in (power, grow, f"{name}({head}{tail})") if p)))
        else:
            rows.append((_real(c), "·".join(p for p in (power, grow) if p)))
    return _sum(_plus_first(rows))


def _merged(rows: list) -> list:
    """Una muestra suelta que cumple la expresión de al lado se escribe con ella."""
    rows = list(rows)
    i = 0
    while i < len(rows):
        lo, hi, inside = rows[i]
        if hi - lo == 1:
            for j in (i - 1, i + 1):
                if 0 <= j < len(rows) and rows[j][1] - rows[j][0] > 1 and lo in (rows[j][1], rows[j][0] - 1):
                    a, b, law = rows[j]
                    v, w = Q.value(tuple(Q.Run(lo, hi, c, m, q) for (m, q), c in law.items()), int(lo)), next(iter(inside.values()))
                    if abs(complex(v) - complex(w)) <= 1e-12 * abs(w):
                        rows[j] = (min(a, lo), max(b, hi), law)
                        del rows[i]
                        i -= 1
                        break
        i += 1
    return rows


def _between(lo: float, hi: float, letter: str = "n") -> str:
    """Los enteros de lo a hi, con hi fuera."""
    if hi - lo == 1:
        return f"{letter} = {num(lo)}"
    if lo == -INF:
        return f"todo {letter}" if hi == INF else f"{letter} ≤ {num(hi - 1)}"
    return f"{letter} ≥ {num(lo)}" if hi == INF else f"{num(lo)} ≤ {letter} ≤ {num(hi - 1)}"


def _limits(first: float, last: float, A: float, B: float, near: float, far: float, letter: str, discrete: bool) -> str:
    """De dónde a dónde se solapan: ``max(A, n−far)`` a ``min(B, n−near)`` en el tramo de first a last."""
    def one(fixed: float, move: float, low: bool) -> str:
        if abs(move) == INF:
            return "" if abs(fixed) == INF else num(fixed)
        moving = _shift(int(move), letter) if discrete else letter if not move else f"{letter} {'−' if move > 0 else '+'} {exact(abs(move))}"
        if abs(fixed) == INF:
            return moving
        stays = [(fixed >= v - move) if low else (fixed <= v - move) for v in (first, last)]
        if all(stays):
            return num(fixed) if discrete else exact(fixed)
        goes = [(fixed <= v - move) if low else (fixed >= v - move) for v in (first, last)]
        return moving if all(goes) else f"{'máx' if low else 'mín'}({num(fixed) if discrete else exact(fixed)}, {moving})"
    low, top = one(A, far, True), one(B, near, False)
    inner = "k" if discrete else "τ"
    if low and top:
        return f"{inner} = {low}" if low == top else f"de {low} a {top}"
    return f"{inner} ≥ {low}" if low else f"{inner} ≤ {top}" if top else f"todo {inner}"


def _reach(runs: Q.Runs, most: int = 60) -> tuple[int, int]:
    """De dónde a dónde se dibuja una señal: lo que dura, o hasta que se apaga."""
    ends = [e for r in runs for e in (r.lo, r.hi) if abs(e) != INF] or [0]
    lo, hi = min(ends), max(ends)

    def tail(r: Q.Run) -> int:
        fall = abs(math.log(abs(r.a)))
        return min(most, max(6, math.ceil((6 + 2 * r.m) / fall))) if fall > 1e-9 else most // 2
    return int(lo - max((tail(r) for r in runs if r.lo == -INF), default=0)), int(hi + max((tail(r) for r in runs if r.hi == INF), default=0))


def _total(runs: Q.Runs):
    """``Σ x[n]``, o None si no converge."""
    try:
        return Q.value(C.convolve_runs(runs, (Q.Run(-INF, INF, Fraction(1)),)), 0)
    except SignalsError:
        return None


def _energy(runs: Q.Runs):
    try:
        return _real(Q.value(C.correlate_runs(runs, runs), 0))
    except SignalsError:
        return None


def _dots(name: str, role: str, lo: int, hi: int, at) -> Line:
    return Line(name, role, [float(n) for n in range(lo, hi)], [float(_real(at(n))) for n in range(lo, hi)])


def _far(x: Q.Runs, h: Q.Runs) -> int:
    """Cuántas muestras hacen falta para que lo que queda de la suma no se note."""
    rates = [abs(math.log(abs(p.a / q.a))) for p in x for q in h if p.hi == INF and q.lo == -INF or p.lo == -INF and q.hi == INF]
    slow = min(rates, default=INF)
    return 0 if slow == INF else min(20000, math.ceil(45 / slow) + 60)


def _by_hand(x: Q.Sequence, h: Q.Sequence, flipped: Q.Runs, n: int, way: int) -> float:
    """La suma término a término, con las señales tal como se han escrito. ``way`` = −1 en la correlación."""
    (A, B), (c, d) = Q.support(x.runs), Q.support(flipped)
    lo, hi, far = max(A, n - d + 1), min(B, n - c + 1), _far(x.runs, flipped)
    lo, hi = (min(hi if hi != INF else 0, n) - far if lo == -INF else lo), (max(lo if lo != -INF else 0, n) + far if hi == INF else hi)
    if way > 0:
        return math.fsum(x.run(k) * h.run(n - k) for k in range(int(lo), int(hi)))
    return math.fsum(x.run(k) * h.run(k - n) for k in range(int(lo), int(hi)))


def _check(out: Study, text: str, ok: bool, detail: str) -> None:
    out.checks.append({"text": text, "ok": bool(ok), "detail": detail})


def _found(out: Study) -> None:
    if any(not c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")


@lru_cache(maxsize=6)
def _discrete(corr: bool, first: str, second: str) -> tuple:
    """Todo lo que no depende del instante elegido."""
    x, h = _read(Q.read_run, first, "Primera"), _read(Q.read_run, second, "Segunda")
    turned = Q.flipped(h.runs) if corr else h.runs                                  # g, con y = x ∗ g
    y = C.convolve_runs(x.runs, turned)
    same = corr and x.runs == h.runs
    name, other, letter = _names(corr, same)
    out = Study()
    (A, B), (c, d) = Q.support(x.runs), Q.support(turned)
    out.finite = INF not in (-A, B, -c, d)
    if not y:
        out.notes.append("La salida es 0 en todo n: el sistema borra esa entrada." if not corr else "La correlación es 0 en todo n.")
    lo, hi = _reach(y) if y else (int(max(A, -40)) - 2, int(min(B, 40)) + 2)
    hi = min(hi, lo + _DRAWN)
    out.low, out.high = lo - 2, hi + 1
    rows = _merged(Q.regions(y))
    singles = sum(b - a == 1 for a, b, _i in rows)
    if len(rows) <= 14 and singles < max(4, len(rows)):
        for a, b, inside in rows:
            ends = (a if a != -INF else min(b, 0) - 10 ** 6, b - 1 if b != INF else max(a, 0) + 10 ** 6)
            out.pieces.append([_between(a, b), _limits(*ends, A, B - 1, c, d - 1, "n", True), _terms(inside)])
    a, b = Q.support(y) if y else (0, 0)
    ys = [_real(Q.value(y, n)) for n in range(lo, hi)]
    if y and b - a <= _LISTED:
        listed = [_say(Q.value(y, n)) for n in range(int(a), int(b))]
        arrow = [("↑" if n == 0 else "") + v for n, v in zip(range(int(a), int(b)), listed, strict=True)]
        out.samples.append(_row("Muestra a muestra", f"{name}[n] = {{{'; '.join(arrow)}}}" + (", con la flecha en n = 0" if a <= 0 < b else f", desde n = {num(int(a))}")))
    top = max(range(len(ys)), key=lambda i: (abs(ys[i]) > (1 - 1e-12) * max(map(abs, ys)), -abs(lo + i))) if ys else 0
    peak, where = ys[top], lo + top
    sums = [_total(r) for r in (x.runs, h.runs, y)] if y else [_total(x.runs), _total(h.runs), Fraction(0)]
    ex, eh, ey = _energy(x.runs), _energy(h.runs), _energy(y) if y else Fraction(0)
    where_text = "de " + ("−∞" if a == -INF else num(int(a))) + " a " + ("∞" if b == INF else num(int(b) - 1)) if y else "—"
    grows = any(r.hi == INF and (abs(r.a) > 1 + 1e-12 or r.m and abs(r.a) > 1 - 1e-12) or r.lo == -INF and (abs(r.a) < 1 - 1e-12 or r.m and abs(r.a) < 1 + 1e-12) for r in y)
    out.kpi = [_kpi("Dura", _count(int(b - a)) if b - a != INF else "sin fin", where_text), _top(letter, grows, _say(abs(peak)), f"en n = {num(where)}")]
    if not y:
        out.kpi = [_kpi("Resultado", "0", "en todo n")]
    elif corr:
        _alike(out, name, same, _real(Q.value(y, 0)), peak, where, ex, eh, "n", "muestras", "Σ")
    else:
        out.kpi += [_kpi("Σ y[n]", _say(sums[2]) if sums[2] is not None else "no converge", "Σx · Σh"), _kpi("Energía", _say(ey) if ey is not None else "∞", "Σ y²[n]")]
        out.facts.append(_row("Dónde empieza y acaba", _ends_discrete(A, B, c, d)))
        if None not in sums:
            out.facts.append(_row("Suma", f"Σy = Σx·Σh = {_say(sums[0])}·{_say(sums[1])} = {_say(sums[2])}. Σh es la ganancia en continua, H(1)."))
        if y and all(len(r) == 1 and r[0].m == 0 and r[0].a == 1 for r in (x.runs, h.runs)) and out.finite:
            out.facts.append(_row("Dos pulsos", f"Longitudes {int(B - A)} y {int(d - c)}: sube {int(min(B - A, d - c)) - 1} pasos, sigue llana en {abs(int(B - A) - int(d - c)) + 1} muestras y baja igual."))
    if corr and out.finite and y:
        out.facts.append(_row("Con la DFT", f"IDFT{{X[k]·Y*[k]}} es circular: para que no se pisen los desplazamientos, N ≥ {int(B - A)} + {int(d - c)} − 1 = {int(B - A + d - c) - 1}."))
    spots = sorted({n for n in (lo, lo + 1, where - 1, where, where + 1, hi - 1, *(int(e) + s for r in y for e in (r.lo, r.hi) if abs(e) != INF for s in (-1, 0, 1)), *range(lo, hi, max(1, (hi - lo) // 24)))})[:80]
    if _far(x.runs, turned) >= 20000:
        spots = spots[:3]
    size = max(map(abs, map(float, ys)), default=0.0) or 1.0
    worst = max(abs(float(_real(Q.value(y, n))) - _by_hand(x, h, turned, n, -1 if corr else 1)) for n in spots)
    _check(out, f"Los tramos dan lo mismo que la suma hecha término a término en {_count(len(spots), 'instante')}", worst <= 1e-9 * size, f"Diferencia máxima {num(worst)}.")
    if None not in sums and y:
        want = complex(sums[0]) * complex(sums[1])
        _check(out, f"Σ{letter} = Σx · Σ{other}", abs(complex(sums[2]) - want) <= 1e-9 * (abs(want) + size), f"{_say(sums[2])} y {num(want.real)}.")
    if corr and y and ex is not None and eh is not None:
        most = max(map(abs, map(float, ys)), default=0.0)
        _check(out, "Ningún valor pasa de √(E_x·E_y)", most <= math.sqrt(ex * eh) * (1 + 1e-9), f"{num(most)} frente a {num(math.sqrt(ex * eh))}.")
        if same:
            _check(out, "r_x[0] es la energía", abs(float(_real(Q.value(y, 0))) - math.fsum(x.run(k) ** 2 for k in range(*_long(x.runs)))) <= 1e-9 * float(ex), f"E_x = {_say(ex)}.")
    _found(out)
    if out.finite and B - A <= 80 and d - c <= 80:
        _copies(out, x.runs, turned, y, corr, letter)
    out.plots["y"] = [_dots(f"{name}[n]", "y", lo - 2, hi + 2, lambda n: Q.value(y, n))]
    out.code = _script(x, h, corr, lo, hi)
    return out, x, h, turned, y


def _long(runs: Q.Runs) -> tuple[int, int]:
    lo, hi = Q.support(runs)
    slow = min((abs(math.log(abs(r.a))) for r in runs if INF in (r.hi, -r.lo)), default=1.0) or 1.0
    ends = [int(e) for r in runs for e in (r.lo, r.hi) if abs(e) != INF] or [0]
    far = min(20000, math.ceil(40 / slow))
    return (min(ends) - far if lo == -INF else int(lo)), (max(ends) + far if hi == INF else int(hi))


def _plus(a: str, b: str) -> str:
    return f"{a} − {b[1:]}" if b[0] == "−" else f"{a} + {b}"


def _ends_discrete(A: float, B: float, c: float, d: float) -> str:
    first = "empieza en −∞" if -INF in (A, c) else f"empieza en {_plus(num(int(A)), num(int(c)))} = {num(int(A + c))}"
    if INF in (B, d):
        return f"{first[0].upper()}{first[1:]} y no acaba."
    last = f"acaba en {_plus(num(int(B) - 1), num(int(d) - 1))} = {num(int(B + d) - 2)}"
    more = "" if -INF in (A, c) else f": {int(B - A)} + {int(d - c)} − 1 = {int(B - A + d - c) - 1} muestras"
    return f"{first[0].upper()}{first[1:]} y {last}{more}."


def _alike(out: Study, name: str, same: bool, zero, peak, where, ex, ey, letter: str, unit: str, sign: str) -> None:
    """Lo que se lee de una correlación."""
    spot = (lambda v: f"[{v}]") if letter == "n" else (lambda v: f"({v})")
    if same:
        out.kpi.append(_kpi(f"Energía = {name}{spot(0)}", _say(ex) if ex is not None else "∞", f"{sign} x²"))
        out.facts.append(_row("Simetría", f"{name}{spot('−' + letter)} = {name}{spot(letter)}, y el máximo está en 0."))
        return
    out.kpi.append(_kpi(f"{name}{spot(0)}", _say(zero), "ortogonales" if zero == 0 or ex and ey and abs(zero) < 1e-12 * math.sqrt(ex * ey) else "no son ortogonales"))
    if ex and ey:
        rho = float(peak) / math.sqrt(ex * ey)
        out.kpi.append(_kpi("Parecido máximo", num(rho), f"{name}/√(E_x·E_y) en {letter} = {num(where) if letter == 'n' else exact(where)}"))
        shift = "sin desplazar" if not where else f"{'retrasada' if where > 0 else 'adelantada'} {num(abs(where)) if letter == 'n' else exact(abs(where))}{' ' + unit if unit else ''}"
        out.facts.append(_row("Desplazamiento que más se parece", f"|{name}| es máxima en {letter} = {num(where) if letter == 'n' else exact(where)}: ahí x se parece a y {shift}" + (", cambiada de signo." if rho < 0 else ".")
                              + (f" Con parecido ±1 sería la misma señal: x = {_sum([(float(peak) / float(ey), 'y' + spot(letter + (' − ' if where > 0 else ' + ') + (num(abs(where)) if letter == 'n' else exact(abs(where))) if where else letter))])}." if abs(abs(rho) - 1) < 1e-9 else "")))
    out.facts.append(_row("Al revés", f"r_yx{spot(letter)} = r_xy{spot('−' + letter)}."))


def _copies(out: Study, x: Q.Runs, g: Q.Runs, y: Q.Runs, corr: bool, letter: str) -> None:
    """La cuenta de lápiz y papel: una copia desplazada por cada muestra de x."""
    if not y:
        return
    lo, hi = map(int, Q.support(y))
    ks = [k for k in range(*map(int, Q.support(x))) if Q.value(x, k)]
    if len(ks) > _COPIES or hi - lo > _COLUMNS:
        return
    other = "y[k−n]" if corr else "h[n−k]"
    out.copies.append([f"x[k]·{other}", *(num(n) for n in range(lo, hi))])
    for k in ks:
        v = Q.value(x, k)
        a, b = Q.support(g)
        out.copies.append([f"k = {num(k)}: {_say(v)}×", *(_say(v * Q.value(g, n - k)) if a <= n - k < b else "" for n in range(lo, hi))])
    out.copies.append([f"{letter}[n]", *(_say(Q.value(y, n)) for n in range(lo, hi))])


def _script(x: Q.Sequence, h: Q.Sequence, corr: bool, lo: int, hi: int) -> str:
    far = min(400, max(60, *(abs(e) + 5 for r in (*_long(x.runs), *_long(h.runs), lo, hi) for e in (r,))))
    head = ["import numpy as np", "u = lambda n: (n >= 0)*1.0", "d = lambda n: (n == 0)*1.0", "p = lambda L, n: ((n >= 0) & (n < L))*1.0"]
    head = [r for r in head if r[1:4] != " = " or f"{r[0]}(" in x.code + h.code]
    other = "y" if corr else "h"
    return "\n".join([*head, f"N = {far}", "n = np.arange(-N, N + 1.0)", f"x = {x.code} + 0*n", f"{other} = {h.code} + 0*n",
                      "r = np.correlate(x, y, 'full')" if corr else "y = np.convolve(x, h)", "m = np.arange(-2*N, 2*N + 1)", f"ver = (m >= {lo}) & (m < {min(hi, lo + 24)})", f"print(np.c_[m[ver], np.round({'r' if corr else 'y'}[ver], 4)])"])


def _moment(out: Study, x: Q.Sequence, h: Q.Sequence, g: Q.Runs, y: Q.Runs, n: int, corr: bool) -> None:
    """La suma en un n: las dos señales, su producto y la cuenta."""
    (xa, xb), (ha, hb) = _reach(x.runs, 30), _reach(g, 30)
    lo, hi = min(xa, n - hb + 1, int(out.low)) - 1, max(xb, n - ha + 1, int(out.high)) + 1
    hi = min(hi, lo + _DRAWN)
    name = _names(corr, x.runs == h.runs)[0]
    second = f"y[{_shift(n, 'k')}]" if corr else f"h[{num(n)}−k]" if n else "h[−k]"
    out.plots["both"] = [_dots("x[k]", "x", lo, hi, lambda k: Q.value(x.runs, k)), _dots(second, "h", lo, hi, lambda k: Q.value(g, n - k))]
    out.plots["product"] = [_dots("producto", "product", lo, hi, lambda k: Q.value(x.runs, k) * Q.value(g, n - k))]
    v = Q.value(y, n)
    out.plots["y"] = [*out.plots["y"], Line(f"n = {num(n)}", "here", [float(n)], [float(_real(v))])]
    (A, B), (c, d) = Q.support(x.runs), Q.support(g)
    first, last = max(A, n - d + 1), min(B, n - c + 1)
    if first >= last:
        out.steps = [_row("Solape", "Ninguno: no hay ningún k en el que las dos sean distintas de 0."), _row("Resultado", f"{name}[{num(n)}] = 0")]
        return
    out.steps.append(_row("Solape", "En " + _between(first, last, "k") + "."))
    endless = INF in (-first, last)
    ks = range(int(first), int(last)) if not endless else range(int(first), int(first) + 6) if last == INF and first != -INF else range(int(last) - 6, int(last)) if last != INF else range(-3, 4)
    parts = [(k, Q.value(x.runs, k), Q.value(g, n - k)) for k in ks]
    parts = [q for q in parts if _real(q[1] * q[2]) != 0] or parts[:1]
    shown = parts[:8]
    dots = " + …" if endless or len(parts) > 8 else ""
    wrap = (lambda t: f"({t})" if t[0] == "−" else t)
    out.steps.append(_row("Productos", " + ".join(f"{wrap(_say(a))}·{wrap(_say(b))}" for _k, a, b in shown) + dots))
    out.steps.append(_row("Resultado", f"{name}[{num(n)}] = {_sum([(_real(a * b), '') for _k, a, b in shown])}{dots} = {_say(v)}" if len(parts) > 1 else f"{name}[{num(n)}] = {_say(v)}"))


def _wrap_around(out: Study, x: Q.Runs, h: Q.Runs, g: Q.Runs, y: Q.Runs, text: str, corr: bool) -> None:
    """Convolución (o correlación) circular de N puntos."""
    (A, B), (c, d) = (tuple(map(int, Q.support(r))) for r in (x, g))
    whole = B - A + d - c - 1
    more = 2 ** math.ceil(math.log2(whole)) if whole > 1 else 1
    try:
        N = int(text) if text else more
        if not 1 <= N <= 4096:
            raise ValueError
    except ValueError:
        out.circular_error = "N tiene que ser un entero de 1 a 4096."
        return
    name = "r" if corr else "y"
    wrapped = [Fraction(0)] * N
    hits = [0] * N
    for n in range(A + c, B + d - 1):
        wrapped[n % N] += Q.value(y, n)
        hits[n % N] += 1
    xs, gs = [Fraction(0)] * N, [Fraction(0)] * N
    for v, runs, lo, hi in ((xs, x, A, B), (gs, g, c, d)):
        for n in range(lo, hi):
            v[n % N] += Q.value(runs, n)
    if N <= 512:
        full = [k for k in range(N) if xs[k]]
        worst = max(abs(complex(sum((xs[k] * gs[(n - k) % N] for k in full), Fraction(0))) - complex(wrapped[n])) for n in range(N))
        _check(out, f"La circular de {N} puntos sale igual con índices módulo N que plegando la lineal", worst <= 1e-9 * (1 + max(abs(complex(v)) for v in wrapped)), f"Diferencia máxima {num(worst)}.")
        _found(out)
    out.circular.append(_row("N que hace falta", f"N ≥ {B - A} + {d - c} − 1 = {whole}; la primera potencia de 2 es {more}."))
    if N <= _LISTED:
        out.circular.append(_row(f"Con N = {N}", f"{name}_N[n] = {{{'; '.join(_say(v) for v in wrapped)}}}, de n = 0 a {N - 1}"))
    bad = [n for n in range(N) if hits[n] > 1]
    if not bad:
        moved = A + c < 0 or B + d - 1 > N
        out.circular.append(_row("¿Es la lineal?", f"Sí: con N = {N} no se pisa ninguna muestra." + (f" Las de n < 0 aparecen al final, en n + {N}." if moved and A + c < 0 else " Las que pasan de N − 1 aparecen al principio." if moved else "")))
    else:
        runs, start = [], bad[0]
        for a, b in zip(bad, [*bad[1:], None], strict=True):
            if b != a + 1:
                runs.append(num(start) if start == a else f"{num(start)}…{num(a)}")
                start = b
        out.circular.append(_row("¿Es la lineal?", f"No: se pisan {_count(len(bad))} de {N}, en n = {', '.join(runs[:8])}{'…' if len(runs) > 8 else ''}."))
    if N <= _DRAWN:
        out.plots["circular"] = [Line(f"{name}_N[n], N = {N}", "circular", [float(n) for n in range(N)], [float(_real(v)) for v in wrapped])]
        if bad:
            out.plots["circular"].append(Line("se pisan", "bad", [float(n) for n in bad], [float(_real(wrapped[n])) for n in bad]))


# --------------------------------------------------------------------------- #
# En t
# --------------------------------------------------------------------------- #

def _area(bits: P.Bits, deltas) -> complex | None:
    try:
        return P.transform(bits, 0.0) + sum(c for _t, c in deltas)
    except SignalsError:
        return None


def _edges(bits: P.Bits, deltas) -> tuple[float, float]:
    return min([b.lo for b in bits] + [t for t, _c in deltas]), max([b.hi for b in bits] + [t for t, _c in deltas])


def _by_area(x: Wave, h: Wave, t: float, corr: bool, reach: float) -> float:
    """La integral hecha con cuadratura, más lo que aportan los δ."""
    def second(tau: float) -> float:
        return h.run(tau - t) if corr else h.run(t - tau)
    total = 0.0
    if x.bits and h.bits:
        inner = [float(e) for e in P.edges(x.bits)] + [t + float(e) if corr else t - float(e) for e in P.edges(h.bits)]
        lo, hi = min(inner, default=0.0), max(inner, default=0.0)
        fast = max((abs(b.s.imag) for b in (*x.bits, *h.bits)), default=0.0)
        total = _numeric(lambda v: x.run(v) * second(v), sorted({lo - reach, *inner, hi + reach}), min(2 / fast if fast else INF, max(reach, hi - lo) / 60 or 1.0)).real
    if h.bits:
        total += sum(c.real * second(float(a)) for a, c in x.deltas)
    if x.bits:
        total += sum(c.real * x.run(t + float(a) if corr else t - float(a)) for a, c in h.deltas)
    return total


def _reaches(x: P.Bits, g: P.Bits) -> float:
    """Cuánto hay que integrar más allá del último borde."""
    rates = [abs(p.s.real - q.s.real) for p in x for q in g if p.hi == INF and q.lo == -INF or p.lo == -INF and q.hi == INF]
    return 45 / min(rates) if rates else 0.0


@lru_cache(maxsize=6)
def _continuous(corr: bool, first: str, second: str) -> tuple:
    x, h = _read(read_wave, first, "Primera"), _read(read_wave, second, "Segunda")
    if x.band or h.band:
        raise P.fail("Con sinc no hay tramos: su convolución se hace en frecuencia, multiplicando los espectros. Mira X(f) en «Señales y Fourier»")
    g, gd = (C.flipped_bits(h.bits), tuple(sorted((-t, c) for t, c in h.deltas))) if corr else (h.bits, h.deltas)
    y = P.gather([*C.convolve_bits(x.bits, g), *C.convolve_spikes(x.deltas, g), *C.convolve_spikes(gd, x.bits)])
    spikes: dict = {}
    for a, u in x.deltas:
        for b, v in gd:
            spikes[a + b] = spikes.get(a + b, 0) + u * v
    yd = tuple(sorted((t, c) for t, c in spikes.items() if c))
    same = corr and x.bits == h.bits and x.deltas == h.deltas
    name, other, letter = _names(corr, same)
    out = Study()
    (A, B), (c, d) = _edges(x.bits, x.deltas), _edges(g, gd)
    out.finite = INF not in (-A, B, -c, d)
    result = Wave(y, yd)
    if not y and not yd:
        out.notes.append("La salida es 0 en todo t: el sistema borra esa entrada." if not corr else "La correlación es 0 en todo t.")
        result = Wave(deltas=((0.0, 1.0), (1.0, 1.0)))
    lo, hi, long = _span(result)
    start, stop = _edges(result.bits, result.deltas)
    if INF in (stop, -start):                                                # lo que no acaba se dibuja al menos hasta donde se ven las dos entradas
        ends = [_span(x)[:2], _span(Wave(g, gd))[:2]]
        lo, hi = (min(lo, sum(e[0] for e in ends)) if start == -INF else float(start)), (max(hi, sum(e[1] for e in ends)) if stop == INF else float(stop))
        long = hi - lo
    lo, hi = _around(lo - 0.02 * long, hi + 0.02 * long)
    out.low, out.high = lo, hi
    whole = _pieces(y)
    marks = [-INF, *P.edges(y), INF]
    spans = [(a, b) for a, b in zip(marks, marks[1:], strict=False) if any(q.lo <= a and q.hi >= b for q in y)]
    if len(whole) <= 14:
        for (where, text), (a, b) in zip(whole, spans, strict=True):
            ends = (float(a) if a != -INF else min(0.0, float(b)) - 1e6, float(b) if b != INF else max(0.0, float(a)) + 1e6)
            out.pieces.append([where, _limits(*ends, A, B, c, d, "t", False) if x.bits and h.bits and not x.deltas and not h.deltas else "", text])
    if yd:
        out.samples.append(_row("Impulsos", f"{name}(t) lleva " + _sum([(exact(abs(c.real)) and c.real, f"δ({'t' if not t else 't ' + ('−' if t > 0 else '+') + ' ' + exact(abs(t))})") for t, c in yd])))

    def at(t: float) -> float:
        return P.value(y, t).real
    grid = sorted({lo + (hi - lo) * i / 800 for i in range(801)} | {float(e) for e in P.edges(y)})
    ys = [at(t) for t in grid]
    most = max(map(abs, ys), default=0.0)
    where = min((t for t, v in zip(grid, ys, strict=True) if abs(v) > (1 - 1e-9) * most), key=abs) if most else 0.0
    if most:
        where = _polish(at, where, (hi - lo) / 800, [float(e) for e in P.edges(y)])
    peak = at(where)
    areas = _area(x.bits, x.deltas), _area(h.bits, h.deltas), _area(y, yd)
    grows = any(q.hi == INF and (q.s.real > 1e-12 or q.m and q.s.real > -1e-12) or q.lo == -INF and (q.s.real < -1e-12 or q.m and q.s.real < 1e-12) for q in y)
    out.kpi = [_kpi("Dura", exact(float(stop - start)) if INF not in (stop, -start) else "sin fin", f"de {exact(start)} a {exact(stop)}"), _top(letter, grows, exact(abs(peak)), f"en t = {exact(where)}")]

    def energy(bits: P.Bits, deltas) -> float | None:
        return P.inner(bits, bits).real if not deltas and P.fades(bits) else None
    ex, eh, ey = energy(x.bits, x.deltas), energy(h.bits, h.deltas), energy(y, yd)
    if not y and not yd:
        out.kpi = [_kpi("Resultado", "0", "en todo t")]
    elif corr:
        _alike(out, name, same, at(0.0), peak, where, ex, eh, "t", "", "∫")
    else:
        out.kpi += [_kpi("∫ y(t) dt", exact(areas[2].real) if areas[2] is not None else "no converge", "∫x · ∫h"), _kpi("Energía", exact(ey) if ey is not None else "∞", "∫ y²(t) dt")]
        out.facts.append(_row("Dónde empieza y acaba", (f"Empieza en {_plus(exact(A), exact(c))} = {exact(A + c)}" if -INF not in (A, c) else "Empieza en −∞") + (f" y acaba en {_plus(exact(B), exact(d))} = {exact(B + d)}." if INF not in (B, d) else " y no acaba.")))
        if None not in areas:
            out.facts.append(_row("Área", f"∫y = ∫x·∫h = {exact(areas[0].real)}·{exact(areas[1].real)} = {exact(areas[2].real)}. ∫h es la ganancia en continua, H(0)."))
        if all(len(w.bits) == 1 and not w.bits[0].m and not w.bits[0].s and not w.deltas for w in (x, h)) and out.finite:
            p, q = float(B - A), float(d - c)
            out.facts.append(_row("Dos rectángulos", f"Anchuras {exact(p)} y {exact(q)}: " + (f"un triángulo de base {exact(p + q)}" if p == q else f"un trapecio de base {exact(p + q)} y meseta {exact(abs(p - q))}") + f", de altura {exact(abs(peak))}."))
    reach = _reaches(x.bits, g)
    spots = [lo + (hi - lo) * (i + 0.5) / 12 for i in range(12)]
    worst = max(abs(at(t) - _by_area(x, h, t, corr, reach)) for t in spots)
    _check(out, "Los tramos dan lo mismo que la integral numérica en 12 instantes", worst <= 1e-6 * (most or 1.0), f"Diferencia máxima {num(worst)}.")
    if None not in areas and (y or yd):
        want = areas[0] * areas[1]
        _check(out, f"∫{letter} = ∫x · ∫{other}", abs(areas[2] - want) <= 1e-9 * (abs(want) + most * long), f"{num(areas[2].real)} y {num(want.real)}.")
    if corr and ex and eh:
        _check(out, "Ningún valor pasa de √(E_x·E_y)", most <= math.sqrt(ex * eh) * (1 + 1e-9), f"{num(most)} frente a {num(math.sqrt(ex * eh))}.")
    _found(out)
    out.plots["y"] = [_shape_line(f"{name}(t)", "y", at, [float(e) for e in P.edges(y)], lo, hi)] + ([Line("δ", "delta", [float(t) for t, _c in yd], [c.real for _t, c in yd])] if yd else [])
    out.code = "" if x.deltas or h.deltas else _script_t(x, h, corr, reach, lo, hi)
    return out, x, h, (g, gd), y


def _polish(at, t: float, step: float, edges: list[float]) -> float:
    """El máximo de |at| cerca de t, si no cae en un borde."""
    if any(abs(t - e) < 1e-12 * (1 + abs(e)) for e in edges):
        return t
    a, b = t - step, t + step
    for _ in range(80):
        p, q = a + (b - a) / 3, b - (b - a) / 3
        a, b = (p, b) if abs(at(p)) < abs(at(q)) else (a, q)
    better = (a + b) / 2
    return better if abs(at(better)) > abs(at(t)) * (1 + 1e-12) else t


def _script_t(x: Wave, h: Wave, corr: bool, reach: float, lo: float, hi: float) -> str:
    codes = x.code + h.code
    head = [r for r in ("rect = lambda x: np.where(np.abs(x) < 0.5, 1.0, np.where(np.abs(x) == 0.5, 0.5, 0.0))", "tri = lambda x: np.maximum(0, 1 - np.abs(x))", "u = lambda x: np.heaviside(x, 0.5)") if f"{r.split(' ')[0]}(" in codes]
    ends = [abs(float(e)) for e in (*P.edges(x.bits), *P.edges(h.bits), lo, hi)]
    side = max(ends) * 2 + reach
    other = "y" if corr else "h"
    return "\n".join(["import numpy as np", *head, f"x = lambda t: {x.code} + 0*t", f"{other} = lambda t: {h.code} + 0*t", f"tau = np.linspace({-side:.6g}, {side:.6g}, 200001)", "dt = tau[1] - tau[0]",
                      "r = lambda t: np.sum(x(tau)*y(tau - t))*dt" if corr else "y = lambda t: np.sum(x(tau)*h(t - tau))*dt", f"for t in np.linspace({lo:.6g}, {hi:.6g}, 13):", f"    print(round(t, 4), round({'r' if corr else 'y'}(t), 4))"])


def _moment_t(out: Study, x: Wave, h: Wave, turned, y: P.Bits, t: float, corr: bool) -> None:
    g, gd = turned
    name = _names(corr, x.bits == h.bits and x.deltas == h.deltas)[0]
    a0, a1, _w = _span(x)
    b0, b1, _w = _span(Wave(g, gd))
    lo, hi = _around(min(a0, t - b1, out.low), max(a1, t - b0, out.high))
    when = exact(t)
    second = f"y(τ {'−' if t >= 0 else '+'} {exact(abs(t))})" if corr else f"h({when} − τ)"

    def moving(v: float) -> float:
        return P.value(g, t - v).real
    marks_x, marks_h = [float(e) for e in P.edges(x.bits)], [t - float(e) for e in P.edges(g)]
    both = []
    if x.bits:
        both.append(_shape_line("x(τ)", "x", lambda v: P.value(x.bits, v).real, marks_x, lo, hi))
    if g:
        both.append(_shape_line(second, "h", moving, marks_h, lo, hi))
    if x.deltas:
        both.append(Line("δ de x", "delta_x", [float(a) for a, _c in x.deltas], [c.real for _a, c in x.deltas]))
    if gd:
        both.append(Line("δ de la otra", "delta_h", [t - float(a) for a, _c in gd], [c.real for _a, c in gd]))
    out.plots["both"] = both
    v = P.value(y, t).real
    if x.bits and g:
        out.plots["product"] = [_shape_line("producto", "product", lambda q: P.value(x.bits, q).real * moving(q), sorted(marks_x + marks_h), lo, hi)]
    out.plots["y"] = [*out.plots["y"], Line(f"t = {when}", "here", [t], [v])]
    if x.bits and g:
        A, B, c, d = min(b.lo for b in x.bits), max(b.hi for b in x.bits), min(b.lo for b in g), max(b.hi for b in g)
        first, last = max(A, t - d), min(B, t - c)
        if first >= last:
            out.steps.append(_row("Solape", "Ninguno: en ningún τ son las dos distintas de 0."))
        else:
            out.steps.append(_row("Solape", f"De τ = {exact(float(first))} a {exact(float(last))}."))
    if x.deltas or gd:
        parts = [f"{exact(u.real)}·{'y' if corr else 'h'}({exact(float(a) - t if corr else t - float(a))})" for a, u in x.deltas if g] + [f"{exact(u.real)}·x({exact(t - float(a))})" for a, u in gd if x.bits]
        if parts:
            out.steps.append(_row("Lo que recogen los δ", " + ".join(parts[:8])))
    formula = f"∫ x(τ)·{second} dτ" if x.bits and g else ""
    out.steps.append(_row("Resultado", f"{name}({when}) = {formula + ' = ' if formula and not (x.deltas or gd) else ''}{exact(v)}" + (", el área del producto" if formula and not (x.deltas or gd) else "")))


# --------------------------------------------------------------------------- #

def _read(reader, text: str, which: str):
    try:
        return reader(text)
    except SignalsError as e:
        raise SignalsError(e.status, f"{which} señal: {e.message[:1].lower() if e.message[1:2].islower() else e.message[:1]}{e.message[1:]}") from None


def study(mode: str, kind: str, first: str, second: str, at: float | None = None, N: str = "") -> Study:
    """``mode``: conv o corr. ``kind``: n o t. ``at``: el instante en el que se enseña la cuenta."""
    corr = mode == "corr"
    try:
        if kind == "n":
            whole, x, h, g, y = _discrete(corr, first, second)
        else:
            whole, x, h, g, y = _continuous(corr, first, second)
        out = replace(whole, steps=[], circular=[], notes=list(whole.notes), checks=list(whole.checks), plots=dict(whole.plots))
        if at is None or not math.isfinite(at):
            at = out.low + (out.high - out.low) * 0.425
        out.at = min(out.high, max(out.low, round(at) if kind == "n" else float(f"{at:.4g}") if abs(at) > 1e-9 * (out.high - out.low) else 0.0))
        if kind == "n":
            _moment(out, x, h, g, y, int(out.at), corr)
            if out.finite:
                _wrap_around(out, x.runs, h.runs, g, y, N.strip(), corr)
        else:
            _moment_t(out, x, h, g, y, out.at, corr)
        return out
    except SignalsError as e:
        return Study(error=e.message)
    except (OverflowError, ZeroDivisionError):
        return Study(error="Algún número se sale de lo que se puede calcular.")


__all__ = ["EXAMPLES", "Study", "study"]
