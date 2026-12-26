# SPDX-License-Identifier: MIT
"""«Leer una DFT»: calcularla de una señal escrita, leer lo que marca la gráfica de un enunciado, o sacar un eco."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from fractions import Fraction
from functools import reduce

import numpy as np

from academic_core.application.discrete_system import Line, angle, num
from academic_core.application.fourier_study import _cart, exact
from academic_core.application.multiplex_study import UNITS, bad, number
from academic_core.application.sampling_study import _lasts
from academic_core.domain.signals import dft_model as D
from academic_core.domain.signals import piecewise_sequence as Q
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.windows import WindowKind, get_window_samples

WINDOWS = (("rect", "Rectangular", WindowKind.RECTANGULAR), ("tri", "Triangular", WindowKind.TRIANGULAR), ("hann", "Hann", WindowKind.HANN), ("hamming", "Hamming", WindowKind.HAMMING), ("blackman", "Blackman", WindowKind.BLACKMAN))
#: Qué hay delante de la DFT, y las entradas del multiplexor.
MODELS = (("", "Nada", ()), ("mhd", "x₁ + x₂·cos(2πF₁n) + x₃·cos(πn)", ("base", "dsb", "half")), ("dh", "x₁·cos(2πF₁n) + x₂·cos(πn)", ("dsb", "half")), ("bd", "x₁ + x₂·cos(2πF₁n)", ("base", "dsb")), ("bh", "x₁ + x₂·cos(πn)", ("base", "half")), ("d", "x·cos(2πF₁n)", ("dsb",)))
#: Cada una: texto, ventana, L, N, f_m, unidad.
SIGNALS = (
    ("two", "Dos tonos", "3cos(2π·0,15n) + 5cos(2π·0,25n)", "rect", "20", "40", "10", "kHz"),
    ("leak", "Entre dos muestras", "cos(2π·0,1n) + cos(2π·0,25n)", "rect", "66", "66", "", "kHz"),
    ("close", "Demasiado juntos", "cos(2π·0,2n) + cos(2π·0,22n)", "rect", "30", "512", "", "kHz"),
    ("weak", "Uno débil, con Hann", "cos(2π·0,12n) + 0,02cos(2π·0,3n)", "hann", "64", "512", "", "kHz"),
    ("pulse", "Un pulso", "p5[n] + δ[n−2]", "rect", "8", "8", "", "kHz"),
)
#: N, picos, ceros, número de cero, L, ventana, delante, tono, f_m, unidad.
READINGS = (
    ("tones", "Dos tonos", "1000", "200 100; 240 50", "", "1", "50", "rect", "", "", "500", "Hz"),
    ("three", "Tres señales", "10000", "500 300; 2000 100; 3000 100; 4500 100; 9500 300", "0", "5", "", "rect", "mhd", "4", "80", "kHz"),
    ("pair", "Dos moduladas", "1000", "104 54,02; 230 53,98; 437 54,03; 563 54,03; 771 53,96; 896 54,02", "789", "1", "", "rect", "dh", "", "", "kHz"),
    ("periodic", "Una periódica, triangular", "2000", "400 125; 600 75", "", "1", "99", "tri", "", "", "500", "Hz"),
)


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    heads: list[str] = field(default_factory=list)
    table: list[list[str]] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    values: list[list[str]] = field(default_factory=list)                   # k, X[k], módulo y fase
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)              # dft, signal
    reading: tuple[str, ...] = ()                                           # lo que hace falta para leerla en la otra pestaña
    code: str = ""
    error: str = ""


def _row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def _whole(text: str, what: str, top: int, empty: int | None = None, least: int = 1) -> int:
    v = number(text, what, zero=least == 0, empty=None if empty is None else Fraction(empty))
    if v is None:
        raise bad(f"Falta {what}")
    if v.denominator != 1 or not least <= v <= top:
        raise bad(f"{what} tiene que ser un entero entre {least} y {top}")
    return int(v)


def _window(kind: str) -> WindowKind:
    return next((w for i, _n, w in WINDOWS if i == kind), WindowKind.RECTANGULAR)


def _size(k: int, N: int) -> int:
    """|X| = A·Σw/esto: en 0 y en N/2 las dos mitades del coseno caen juntas."""
    return 1 if 2 * k % N == 0 else 2


# --------------------------------------------------------------------------- #
# Calcular la DFT de una señal
# --------------------------------------------------------------------------- #

def _tones_in(runs, L: int) -> list[tuple[Fraction | float, float]]:
    """[(F, A)] si de 0 a L − 1 la señal es una suma de cosenos; si no, nada."""
    found: dict[float, complex] = {}
    for r in runs:
        size, turn = abs(r.a), float(np.angle(complex(r.a))) / (2 * math.pi)
        if r.hi < 0 or r.lo >= L:
            continue
        if r.lo > 0 or r.hi < L - 1 or r.m or abs(size - 1) > 1e-12:
            return []
        F = round(abs(turn), 12)
        found[F] = found.get(F, 0j) + (r.c if turn >= 0 else complex(r.c).conjugate())
    out = []
    for F, z in sorted(found.items()):
        short = Fraction(F).limit_denominator(10 ** 5)
        if abs(z) > 1e-12:
            out.append((short if abs(float(short) - F) < 1e-11 else F, abs(z) if F else abs(complex(z).real)))
    return out


def make(text: str, window: str = "rect", L: str = "", N: str = "", fm: str = "", unit: str = "kHz") -> Study:
    try:
        long = _whole(L, "L", 4096)
        points = _whole(N, "N", 2 ** 14, long)
        if points < 2:
            raise bad("N tiene que ser al menos 2")
        return _make(text, window, long, points, number(fm, "f_m"), unit)
    except SignalsError as e:
        return Study(error=e.message)


def _make(text: str, window: str, L: int, N: int, fm, unit: str) -> Study:
    out = Study(heads=["Tono, F", "A", "f", "Se ve en k", "|X[k]|", "A leída"])
    if not text.strip():
        raise bad("Escribe la señal, por ejemplo 3cos(2π·0,15n)")
    runs = Q.read_run(text).runs
    x = [v.real if isinstance(v, complex) else v for v in (Q.value(runs, n) for n in range(L))]
    kind = _window(window)
    w = get_window_samples(kind, L)
    y = np.array([float(a) * b for a, b in zip(x, w, strict=True)])
    if not np.any(np.abs(y) > 0) or not np.all(np.isfinite(y)):
        raise bad(f"Entre n = 0 y {L - 1} la señal es 0" if np.all(np.isfinite(y)) else "La señal se sale de lo que se puede calcular")
    lo, _hi = Q.support(runs)
    if -math.inf < lo < 0:
        out.notes.append(f"Se usan las muestras de n = 0 a {L - 1}.")
    if N < L:
        out.notes.append(f"N es menor que L: la DFT de {N} puntos solo ve las {N} primeras muestras, no son valores de X_L(F).")
        y = y[:N]
    X = np.fft.fft(y, N)
    mag = np.abs(X)
    top = float(mag.max())
    total = math.fsum(w[:len(y)])

    half = N // 2
    peaks = [k for k in range(half + 1) if mag[k] > 1e-6 * top and mag[k] >= max(mag[k - 1], mag[(k + 1) % N]) - 1e-9 * top and mag[k] > min(mag[k - 1], mag[(k + 1) % N]) + 1e-9 * top]
    peaks = [k for i, k in enumerate(peaks) if not i or k - peaks[i - 1] > 1]
    tones = _tones_in(runs, L)
    c = D.FIRST_ZERO[kind]
    lobe = Fraction(c, L + (kind == WindowKind.TRIANGULAR))
    out.kpi = [{"name": "Máximo", "value": num(top), "note": f"en k = {int(np.argmax(mag > top * (1 - 1e-9)))}"},
               {"name": "Una k son", "value": f"{num(fm / N)} {unit}" if fm else f"F = 1/{N}", "note": "f_m/N" if fm else "separación entre muestras"},
               {"name": "Medio lóbulo", "value": f"{num(float(lobe * fm))} {unit}" if fm else f"F = {num(lobe)}", "note": f"{num(float(lobe * N))} en k: hasta el primer cero"},
               {"name": "Dura", "value": _lasts(L / fm, unit) if fm else f"{L} muestras", "note": f"L = {L}" if fm else f"Σw = {num(total)}"}]
    seen: list[int] = []
    if tones:
        reach = float(lobe * N)
        for F, A in tones[:12]:
            near = min((k for k in peaks if abs(k - F * N) <= max(reach / 2, 1)), key=lambda k: abs(k - F * N), default=None)
            alone = near is not None and near not in seen
            row = [num(F), num(A), f"{num(F * fm)} {unit}" if fm else "—"]
            out.table.append(row + ([str(near), num(float(mag[near])), num(float(mag[near]) * _size(near, N) / total)] if alone else ["no se ve", "", ""] if near is None else [f"{near}, junto a otro", "", ""]))
            seen += [near] if alone else []
        if len(tones) > 12:
            out.notes.append(f"Hay {len(tones)} tonos; la tabla enseña los 12 primeros.")
        lost = [F for F, _A in tones for k in [round(float(F) * N)] if not any(abs(q - F * N) <= max(reach / 2, 1) for q in seen)]
        if lost or len(seen) < min(len(tones), 12):
            out.notes.append("Algún tono no da un máximo propio: está demasiado cerca de otro o lo tapan sus lóbulos. Prueba con más L o con otra ventana.")
        if any(abs(float(mag[k]) * _size(k, N) / total - A) > 0.05 * A for k in seen for F, A in tones if abs(k - F * N) <= max(reach / 2, 1)):
            out.notes.append("Alguna amplitud leída se aparta más de un 5 % de la real: el tono cae entre dos k, o los lóbulos de otro se suman.")
    zeros = []
    if seen:
        best = max(seen, key=lambda k: mag[k])
        zeros = [k for k in range(best + 1, half) if mag[k] < 0.02 * top and mag[k] <= mag[k - 1] and mag[k] <= mag[k + 1]][:1] or [k for k in range(best - 1, 0, -1) if mag[k] < 0.02 * top and mag[k] <= mag[k - 1] and mag[k] <= mag[k + 1]][:1]
        if zeros and abs(zeros[0] - best) > 1.5 * reach:
            zeros = []
        out.reading = (str(N), "; ".join(f"{k} {num(round(float(mag[k]), 4))}" for k in sorted(seen)), "; ".join(map(str, zeros)), "1", "" if zeros else str(L), window, "", "", num(fm) if fm else "", unit)
    out.steps = [_row("Lo que se transforma", f"Las muestras de 0 a {len(y) - 1}" + (f", por la ventana de {next(n for i, n, _w in WINDOWS if i == window)}" if window != "rect" else "") + (f", con {N - len(y)} ceros detrás." if N > len(y) else ".")),
                 _row("Dónde salen los tonos", f"A·cos(2πF₀n) da un máximo en k ≈ F₀·{N} y otro en {N} − k, de altura A·Σw/2 = {num(total / 2)}·A."),
                 _row("Hasta dónde se distingue", f"Dos tonos se separan bien si distan más de F = {num(lobe)}" + (f" ({num(float(lobe * fm))} {unit})" if fm else "") + ". Subir N dibuja más puntos, pero no separa mejor: para eso hay que subir L.")]
    if N < 2 * L - 1:
        out.steps.append(_row("Para poder convolucionar", f"Con N ≥ 2L − 1 = {2 * L - 1}, |X[k]|² es la DFT de la autocorrelación sin que se pise."))
    if N <= 32:
        size = max(top, 1.0)
        out.values = [[str(k), _cart(complex(X[k]), size), exact(float(mag[k])) if mag[k] > 1e-11 * size else "0", "—" if mag[k] < 1e-11 * size else angle(float(np.angle(X[k]))) if abs(np.angle(X[k])) > 1e-10 else "0"] for k in range(N)]
    if N <= 1024:
        F = np.linspace(0, 1, min(1501, 8 * N + 1))
        curve = np.abs(np.exp(-2j * np.pi * np.outer(F, np.arange(len(y)))) @ y)
        out.plots["dft"] = [Line("|X_L(F)|", "curve", [float(f * N) for f in F], [float(v) for v in curve]), Line("|X[k]|", "points", [float(k) for k in range(N)], [float(v) for v in mag])]
    else:
        out.plots["dft"] = [Line("|X[k]|", "curve", [float(k) for k in range(N)], [float(v) for v in mag])]
    shown = min(len(y), 200)
    out.plots["signal"] = [Line("x[n]·w[n]", "x", [float(n) for n in range(shown)], [float(v) for v in y[:shown]])]
    energy = float(np.sum(y * y))
    out.checks.append({"text": "La energía de las muestras es Σ|X[k]|²/N", "ok": abs(energy - float(np.sum(mag ** 2)) / N) < 1e-9 * max(energy, 1e-300), "detail": f"Energía {num(energy)}."})
    probe = sorted({0, 1 % N, N // 3, half, *peaks[:3]})
    worst = max(abs(sum(float(v) * complex(math.cos(2 * math.pi * k * n / N), -math.sin(2 * math.pi * k * n / N)) for n, v in enumerate(y)) - X[k]) for k in probe)
    out.checks.append({"text": "La suma escrita a mano da los mismos X[k]", "ok": worst < 1e-8 * max(1.0, top), "detail": f"En k = {', '.join(map(str, probe))}."})
    if any(not c["ok"] for c in out.checks):
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
    out.code = f"import numpy as np\ny = np.array({[float(f'{v:.10g}') for v in y[:64]]})" + (f"  # las 64 primeras de {len(y)}" if len(y) > 64 else "") + f"\nX = np.fft.fft(y, {N})\nprint(np.round(np.abs(X[:{half + 1}]), 4))"
    return out


# --------------------------------------------------------------------------- #
# Leer la gráfica de un enunciado
# --------------------------------------------------------------------------- #

def _pairs(text: str, N: int) -> dict[int, float]:
    """«120 254,007; 620 255» → {k: |Y|}."""
    out: dict[int, float] = {}
    for part in filter(None, (p.strip() for p in re.split(r"[;\n]", text))):
        bits = [b for b in re.split(r"[\s:=]+", part) if b]
        if len(bits) != 2:
            raise bad(f"Cada pico son dos números, k y |Y|, y los picos van separados por punto y coma: «{part[:24]}»")
        k = _whole(bits[0], "k", N - 1, least=0)
        out[k] = float(number(bits[1], "|Y|"))                              # type: ignore[arg-type]
    if not out:
        raise bad("Escribe los picos que marca la gráfica: k y |Y|, separados por punto y coma")
    if len(out) > 24:
        raise bad("Como mucho 24 picos")
    return out


def read(N: str, peaks: str, zeros: str = "", nth: str = "1", L: str = "", window: str = "rect", model: str = "", tone: str = "", fm: str = "", unit: str = "kHz") -> Study:
    try:
        points = _whole(N, "N", 10 ** 7, least=2)
        found = _pairs(peaks, points)
        nulls = [_whole(z, "k del cero", points - 1, least=0) for z in re.split(r"[;\s]+", zeros.strip()) if z]
        rate, f = number(fm, "f_m"), number(tone, "El tono")
        F = None if f is None else float(f / rate) if rate else float(f)
        if F is not None and not 0 < F < 0.5:
            raise bad("El tono tiene que quedar entre 0 y f_m/2" if rate else "Sin f_m, el tono se escribe en F, entre 0 y 1/2")
        given = None if not L.strip() else _whole(L, "L", 10 ** 7)
        return _read(points, found, nulls, _whole(nth, "El número de cero", 1000, 1), given, window, next((m[2] for m in MODELS if m[0] == model), ()), F, rate, unit)
    except SignalsError as e:
        return Study(error=e.message)


def _read(N: int, peaks: dict[int, float], nulls: list[int], nth: int, L: int | None, window: str, kinds: tuple[str, ...], F, fm, unit: str) -> Study:
    out = Study()
    kind = _window(window)
    tall = D.halves(N, peaks)

    def hz(v) -> str:
        return f"{num(v)}" + (f" ({num(v * fm if isinstance(v, Fraction) else float(v) * float(fm))} {unit})" if fm else "")
    out.steps.append(_row("Frecuencias", "F = k/N: " + "; ".join(f"k = {k} → {hz(Fraction(k, N))}" for k in tall) + (". Los de k > N/2 son sus simétricos, N − k." if len(tall) < len(peaks) or any(k > N / 2 for k in peaks) else ".")))
    span = None
    if nulls:
        dk = min((min(abs(z - k), N - abs(z - k)) for z in nulls for k in {*peaks, *((N - k) % N for k in peaks)}), default=0)
        if dk < 1:
            raise bad("Un cero no puede estar en el mismo k que un pico")
        span = D.length(N, dk, kind, nth)
        c = D.zero_at(kind, nth)
        name = f"{nth}.º cero" if nth > 1 else "primer cero"
        less = " − 1" if kind == WindowKind.TRIANGULAR else ""
        rule = f"{'' if c == 1 else c}N/Δk{less}"
        out.steps.append(_row("Longitud de la ventana", f"Del pico al {name} hay Δk = {dk}: L = {rule} = {num(span.L if span.L.denominator == 1 else float(span.L))}." + (f" En la gráfica el cero solo se ve con ±1/2 de k, así que L está entre {span.lo} y {span.hi}." if span.lo < span.hi else "")))
        if L is not None and not span.lo <= L <= span.hi:
            out.notes.append(f"L = {L} no cuadra con ese cero, que pide entre {span.lo} y {span.hi}. ¿Será otro cero, u otra ventana?")
    used = L if L is not None else max(1, round(span.L)) if span else None
    if used is not None and used > N:
        out.notes.append(f"L = {used} es mayor que N: la DFT no ve todas las muestras.")
    total = D.gain(kind, used) if used and used <= 10 ** 5 else None
    if used is None:
        out.notes.append("Sin L ni un cero no se pueden sacar las amplitudes: L no se lee de los picos.")
    if used and total is None:
        raise bad("L es demasiado grande")
    if kinds:
        _model(out, N, tall, kinds, F, fm, unit, used, total, span, kind, hz)
    else:
        _plain(out, N, tall, fm, unit, used, total, span, kind)
    first = [{"name": "L", "value": str(used) if used else "—", "note": "la que has escrito" if L is not None else f"entre {span.lo} y {span.hi}" if span and span.lo < span.hi else "del cero" if span else "falta un cero"}]
    if fm and used:
        first.append({"name": "Dura", "value": _lasts(used / fm, unit), "note": "L/f_m"})
    out.kpi = first + out.kpi
    if out.table and not any(r[-1] for r in out.table):                      # sin intervalo de L no hay nada que decir
        out.heads, out.table = out.heads[:-1], [r[:-1] for r in out.table]
    out.plots["dft"] = [Line("|Y[k]|", "peaks", [float(k) for k in sorted({*peaks, *((N - k) % N for k in tall)})], [float(peaks.get(k, tall.get(D.fold(k, N), 0.0))) for k in sorted({*peaks, *((N - k) % N for k in tall)})])]
    if nulls:
        out.plots["dft"].append(Line("ceros", "here", [float(z) for z in nulls], [0.0] * len(nulls)))
    return out


def _spread(v: float, d: int, kind: WindowKind, span) -> str:
    """La amplitud con las L de los extremos."""
    if span is None or span.lo >= span.hi or span.hi > 10 ** 5:
        return ""
    return f"{num(float(f'{v * d / D.gain(kind, span.hi):.3g}'))} a {num(float(f'{v * d / D.gain(kind, span.lo):.3g}'))}"


def _plain(out: Study, N: int, tall: dict[int, float], fm, unit: str, L, total, span, kind) -> None:
    out.heads = ["k", "F", "f", "|Y[k]|", "A", "Según L"]
    power = 0.0
    for k, v in tall.items():
        d = _size(k, N)
        A = v * d / total if total else None
        if A is not None:
            power += A * A if d == 1 else A * A / 2
        out.table.append([str(k), num(Fraction(k, N)), f"{num(Fraction(k, N) * fm)} {unit}" if fm else "—", num(v), num(A) if A is not None else "—", _spread(v, d, kind, span) if total else ""])
    if total:
        gain = f"Σw = {num(total)}" if kind != WindowKind.RECTANGULAR else f"L = {L}"
        out.steps.append(_row("Amplitudes", f"|Y| = A·{'Σw' if kind != WindowKind.RECTANGULAR else 'L'}/2 con {gain}: " + "; ".join(f"A = {'' if _size(k, N) == 1 else '2·'}{num(v)}/{num(total)} = {num(v * _size(k, N) / total)}" for k, v in tall.items()) + "."))
        if any(2 * k == N for k in tall):
            out.notes.append("En k = N/2 los dos picos del coseno caen juntos: |Y| = A·L, sin el 2.")
        out.kpi.append({"name": "Potencia media", "value": num(power), "note": "ΣA²/2, y A² la continua"})
    whole = [k for k in tall if k]
    if len(whole) > 1:
        base = reduce(math.gcd, whole)
        turns = [k // base for k in whole]
        if max(turns) <= 24:
            f0 = Fraction(base, N)
            out.kpi.append({"name": "Fundamental", "value": f"{num(f0 * fm)} {unit}" if fm else f"F = {num(f0)}", "note": f"periodo {_lasts(1 / (f0 * fm), unit)}" if fm else f"periodo {num(1 / f0)} muestras"})
            out.steps.append(_row("Si es periódica", f"Los picos son los múltiplos {', '.join(map(str, turns))} de F₀ = {num(f0)}" + (f", {num(f0 * fm)} {unit}." if fm else ".")))
        else:
            out.notes.append("Las frecuencias leídas no son múltiplos pequeños de una común: o no es periódica, o los picos caen entre dos k.")


def _model(out: Study, N: int, tall, kinds, F, fm, unit: str, L, total, span, kind, hz) -> None:
    found = D.unmix(N, tall, kinds, F)
    if not found:
        raise bad("Esos picos no encajan con ese multiplexor" + (" y ese tono" if F is not None else "") + ": cada entrada tiene que dejar al menos uno, y los dos de una modulada miden lo mismo")
    best = found[0]
    sub = "₁₂₃"
    single = len(kinds) == 1
    names = ["x" if single else f"x{sub[i]}" for i in range(len(kinds))]
    said = {"base": "en F₀", "half": "en 1/2 − F₀", "dsb": "en F₁ ± F₀"}
    out.heads = ["Entrada", "Picos, k", "Altura", "|Y|", "A", "Según L"]
    out.steps.append(_row("Qué deja cada entrada", "Con el mismo tono A·cos(2πF₀n) en todas: " + "; ".join(f"{n} {said[k]}, con A·{'Σw' if kind != WindowKind.RECTANGULAR else 'L'}/{4 if k == 'dsb' else 2}" for n, k in zip(names, kinds, strict=True)) + "."))

    def text(m: D.Mix) -> str:
        return (f"F₀ = {hz(round(m.F, 6))}" + (f" y F₁ = {hz(round(m.F1, 6))}" if m.F1 is not None else "")) + (f"; faltaría ver un pico en k = {', '.join(map(str, m.unseen))}" if m.unseen else "")
    out.steps.append(_row("Encajar los picos", text(best) + "."))
    others = found[1:]
    if others:
        out.steps.append(_row("Otras lecturas que también encajan", ". ".join(text(m) for m in others[:4]) + ("" if len(others) <= 4 else f". Y {len(others) - 4} más") + "."))
        same = {round(best.F, 3)} == {round(m.F, 3) for m in found}
        out.notes.append("Hay más de una lectura posible. " + ("Decide el pico que falta por ver." if same else "Escribe el tono de entrada si lo da el enunciado." if F is None else "Con los datos escritos no se puede decidir."))
    rows = []
    for i, ks, d in best.rows:
        v = sum(tall[k] for k in ks) / len(ks)
        rows.append((names[i], v, d))
        out.table.append([names[i], ", ".join(map(str, ks)), f"A·{'L' if kind == WindowKind.RECTANGULAR else 'Σw'}/{d}", num(v), num(v * d / total) if total else "—", _spread(v, d, kind, span) if total else ""])
    if total:
        out.steps.append(_row("Amplitudes", "; ".join(f"{n}: A = {d}·{num(v)}/{num(total)} = {num(v * d / total)}" for n, v, d in rows) + "."))
    out.kpi.append({"name": "Tono", "value": f"{num(round(best.F * float(fm), 6))} {unit}" if fm else f"F₀ = {num(round(best.F, 6))}", "note": "el que has escrito" if F is not None else "leído de los picos"})
    if best.F1 is not None:
        out.kpi.append({"name": "Portadora", "value": f"F₁ = {num(round(best.F1, 6))}", "note": f"{num(round(best.F1 * float(fm), 6))} {unit}" if fm else f"±{num(0.5 / N)}"})


# --------------------------------------------------------------------------- #
# Un eco
# --------------------------------------------------------------------------- #

def echo(N: str, dk: str, high: str, low: str, start: str = "max", kind: str = "fir", fm: str = "", unit: str = "kHz") -> Study:
    """|H| de y[n] = x[n] + a·x[n−L] (o a·y[n−L]): máximos cada N/L, y máximo y mínimo 1 ± |a|."""
    try:
        points = _whole(N, "N", 10 ** 7, least=2)
        gap, top, bottom, rate = number(dk, "La distancia entre máximos"), number(high, "El máximo"), number(low, "El mínimo", zero=True), number(fm, "f_m")
        if gap is None or top is None or bottom is None:
            raise bad("Faltan la distancia entre máximos, el máximo o el mínimo")
        if bottom >= top:
            raise bad("El mínimo tiene que ser menor que el máximo")
        if gap < 1 or gap > points:
            raise bad("La distancia entre máximos va de 1 a N")
        if kind != "fir" and not bottom:
            raise bad("Un eco realimentado nunca llega a 0")
        return _echo(points, gap, top, bottom, start, kind, rate, unit)
    except SignalsError as e:
        return Study(error=e.message)


def _echo(N: int, dk: Fraction, top: Fraction, bottom: Fraction, start: str, kind: str, fm, unit: str) -> Study:
    out = Study()
    size = (top - bottom) / (top + bottom)
    a = size if start == "max" else -size
    L = N / dk
    lo, hi = math.ceil(N / (dk + Fraction(1, 2))), math.floor(N / (dk - Fraction(1, 2)))
    used = max(1, round(L))
    fir = kind == "fir"
    level = (top + bottom) / 2 if fir else 2 * top * bottom / (top + bottom)
    law = f"y[n] = x[n] {'+' if a > 0 else '−'} {num(abs(a))}·{'x' if fir else 'y'}[n − {used}]"
    out.kpi = [{"name": "a", "value": num(a), "note": "el eco llega con signo" if a < 0 else "del eco"},
               {"name": "Retardo", "value": f"{used} muestras", "note": f"entre {lo} y {hi}" if lo < hi else "L = N/Δk"},
               {"name": "Nivel de la entrada", "value": num(level), "note": "|X[k]| si es plano"}]
    if fm:
        out.kpi.insert(2, {"name": "Tarda", "value": _lasts(used / fm, unit), "note": "L/f_m"})
    span = "1 − |a| a 1 + |a|" if fir else "1/(1 + |a|) a 1/(1 − |a|)"
    out.steps = [_row("Retardo", f"H(F) = {'1 + a·e^(−j2πFL)' if fir else '1/(1 − a·e^(−j2πFL))'} se repite cada 1/L: L = N/Δk = {N}/{num(dk)} = {num(L if L.denominator == 1 else float(L))}." + (f" Con ±1/2 de k, entre {lo} y {hi}." if lo < hi else "")),
                 _row("Tamaño del eco", f"|H| va de {span}: |a| = (máx − mín)/(máx + mín) = {num(size)}."),
                 _row("Signo", f"En k = 0 hay un {'máximo, así que a > 0' if a > 0 else 'mínimo, así que a < 0'}."),
                 _row("El sistema", law + "."),
                 _row("Quitarlo", f"z[n] = y[n] {'−' if a > 0 else '+'} {num(abs(a))}·{'z' if fir else 'y'}[n − {used}]" + (", realimentado y estable porque |a| < 1." if fir and size < 1 else ", que es un FIR: siempre estable." if not fir else ": con |a| = 1 no es estable."))]
    if fir and not bottom:
        out.notes.append("Con mínimo 0, |a| = 1: el eco llega igual de fuerte y no se puede quitar del todo.")
    if fir:
        out.steps.append(_row("La otra solución", f"Con |a| = {num(1 / size)} saldría el mismo dibujo a otra escala; se toma el eco más débil que la señal."))
    ks = [N * i / 800 for i in range(801)]

    def H(k: float) -> float:
        z = 1 + (1 if fir else -1) * float(a) * complex(math.cos(2 * math.pi * k / N * used), -math.sin(2 * math.pi * k / N * used))
        return float(level) * (abs(z) if fir else 1 / abs(z))
    if used <= 100:
        out.plots["dft"] = [Line("|Y[k]| que saldría", "curve", ks, [H(k) for k in ks])]
    near = max(H(0), H(N / (2 * used))), min(H(0), H(N / (2 * used)))
    out.checks.append({"text": "Con ese sistema salen el máximo y el mínimo escritos", "ok": abs(near[0] - float(top)) < 1e-9 * float(top) and abs(near[1] - float(bottom)) < 1e-9 * float(top), "detail": f"{num(near[0])} y {num(near[1])}."})
    if not out.checks[0]["ok"]:
        out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
    return out


__all__ = ["MODELS", "READINGS", "SIGNALS", "UNITS", "WINDOWS", "Study", "echo", "make", "read"]
