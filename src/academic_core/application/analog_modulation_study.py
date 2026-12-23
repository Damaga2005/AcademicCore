# SPDX-License-Identifier: MIT
"""AM, doble y única banda lateral, FM y PM de un tono: rayas, potencias, banda y calidad con ruido."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, signed, tile
from academic_core.domain.signals.trs_analog import bessel_j

FIELDS = ("kind", "ac", "fc", "fm", "depth", "load", "gamma")
EXAMPLES = (("am", "AM de radio", "am", "100", "1000000", "5000", "0,6", "50", "30"), ("fm", "FM de radio", "fm", "10", "100000000", "15000", "75000", "50", "30"), ("narrow", "FM de banda estrecha", "fm", "10", "10000", "1000", "200", "1", ""), ("ssb", "Banda lateral única", "usb", "100", "7100000", "2500", "1", "50", "20"))
KINDS = (("am", "AM"), ("dsb", "DBL"), ("usb", "BLU superior"), ("lsb", "BLU inferior"), ("fm", "FM"), ("pm", "PM"))
#: Cómo se llama en cada una lo que se escribe en ``depth``.
DEPTH = {"am": "Índice m", "dsb": "Amplitud m", "usb": "Amplitud m", "lsb": "Amplitud m", "fm": "Desviación Δf", "pm": "Desviación Δφ"}


def lines_of(kind: str, ac: float, x: float) -> dict[int, float]:
    """Amplitud de la raya en fc + n·fm. ``x``: m en las de amplitud y β en las de ángulo."""
    if kind == "am":
        return {-1: ac * x / 2, 0: ac, 1: ac * x / 2}
    if kind == "dsb":
        return {-1: ac * x / 2, 1: ac * x / 2}
    if kind in ("usb", "lsb"):
        return {1 if kind == "usb" else -1: ac * x / 2}
    top = int(x + 6 * (x + 1) ** (1 / 3) + 6)
    half = [bessel_j(n, x) for n in range(top + 1)]
    return {n: ac * half[abs(n)] * (-1 if n < 0 and n % 2 else 1) for n in range(-top, top + 1)}


def envelope(kind: str, ac: float, x: float, t: np.ndarray) -> np.ndarray:
    """La envolvente compleja, con el tono en ``t`` radianes."""
    if kind == "am":
        return ac * (1 + x * np.cos(t)) + 0j
    if kind == "dsb":
        return ac * x * np.cos(t) + 0j
    if kind in ("usb", "lsb"):
        return ac * x / 2 * np.exp((1j if kind == "usb" else -1j) * t)
    return ac * np.exp(1j * x * np.sin(t))


@guarded
def study(kind: str, ac: str, fc: str, fm: str, depth: str, load: str, gamma: str) -> Study:
    names = dict(KINDS)
    if kind not in names:
        raise bad("No conozco esa modulación")
    A, Fc, Fm, d, R = need(ac, "Ac", 1e-9, 1e9), need(fc, "fc", 1e-3, 1e15), need(fm, "fm", 1e-6, 1e12), need(depth, DEPTH[kind], 0, 1e12), need(load, "R", 1e-9, 1e12)
    quality = signed(gamma, "La calidad en banda base", -40, 120)
    angle = kind in ("fm", "pm")
    x = d / Fm if kind == "fm" else d
    if x <= 0:
        raise bad(f"{DEPTH[kind]} tiene que ser mayor que cero: si no, no hay mensaje")
    if angle and x > 200:
        raise bad("Con β por encima de 200 hay demasiadas rayas")
    if not angle and x > 10:
        raise bad(f"{DEPTH[kind]} va de 0 a 10")
    rays = lines_of(kind, A, x)
    total = sum(v * v for v in rays.values()) / 2 / R
    width = 2 * (x + 1) * Fm if angle else (Fm if kind in ("usb", "lsb") else 2 * Fm)
    if Fc <= (width / 2 if kind not in ("usb", "lsb") else Fm):
        raise bad("La portadora no deja sitio a la banda: sube fc")
    shown = {n: v for n, v in rays.items() if abs(v) >= 0.01 * A * (1 if angle else 0) and abs(v) > 0}
    out = Study(table_title="Rayas del espectro", heads=["Raya", "Frecuencia", "Amplitud", "Potencia", "Parte"])
    for n in sorted(shown, key=lambda n: (abs(n), n))[:60]:
        v = shown[n]
        out.table.append(["Portadora" if n == 0 else f"fc {'+' if n > 0 else '−'} {'' if abs(n) == 1 else abs(n)}fm", _hz(Fc + n * Fm), f"{num(abs(v))} V", si(v * v / 2 / R, "W"), f"{num(round(100 * v * v / 2 / R / total, 2))} %"])
    if len(shown) > 60:
        out.notes.append(f"Hay {len(shown)} rayas de más del 1 %: la tabla enseña las 60 más cercanas a la portadora.")
    side = total - rays.get(0, 0.0) ** 2 / 2 / R
    out.kpi = [tile("Potencia total", si(total, "W"), f"en {num(R)} Ω")]
    if angle:
        out.kpi += [tile("Índice β", num(x), "banda estrecha" if x < 0.3 else "banda ancha"), tile("Banda de Carson", si(width, "Hz"), "2·(β + 1)·fm")]
        out.steps.append(row("Índice", f"β = Δf/fm = {num(d)}/{num(Fm)} = {num(x)}" if kind == "fm" else f"β = Δφ = {num(x)} rad: la frecuencia se desvía hasta β·fm = {si(x * Fm, 'Hz')}"))
        out.steps.append(row("Potencia", f"No depende del índice: Ac²/(2R) = {num(A)}²/(2·{num(R)}) = {si(A * A / 2 / R, 'W')}"))
        out.steps.append(row("Rayas", f"En fc ± n·fm, con amplitud Ac·|Jₙ(β)|. J₀({num(x)}) = {num(rays[0] / A)}: la portadora se queda con un {num(round(100 * (rays[0] / A) ** 2, 2))} % de la potencia"))
        inside = sum(v * v for n, v in rays.items() if abs(n) * Fm <= width / 2 * (1 + 1e-9)) / 2 / R / total
        reach = next(n for n in range(len(rays)) if sum(v * v for m, v in rays.items() if abs(m) <= n) / 2 / R >= 0.98 * total)
        far = max(abs(n) for n in shown)
        out.steps.append(row("Banda", f"Carson: 2·({num(x)} + 1)·{si(Fm, 'Hz')} = {si(width, 'Hz')}, con el {num(round(100 * inside, 2))} % de la potencia. " + (f"El 98 % está en ±{reach}·fm ({si(2 * reach * Fm, 'Hz')})" if reach else "La portadora sola ya lleva más del 98 %,") + f" y las rayas de más del 1 % llegan a ±{far}·fm ({si(2 * far * Fm, 'Hz')})"))
        if abs(rays[0]) < 0.02 * A:
            out.notes.append("La portadora casi desaparece: J₀ se anula en β = 2,405, 5,52, 8,654… Así se calibra un transmisor de FM.")
    else:
        out.kpi += [tile("Rendimiento", f"{num(round(100 * side / total, 2))} %", "potencia en el mensaje"), tile("Banda", si(width, "Hz"), "fm" if kind in ("usb", "lsb") else "2·fm")]
        if kind == "am":
            out.steps += [row("Señal", f"s(t) = {num(A)}·[1 + {num(x)}·cos(2π·fm·t)]·cos(2π·fc·t). La envolvente va de {num(A * (1 - x))} a {num(A * (1 + x))} V"), row("Potencia", f"Pc = Ac²/(2R) = {si(A * A / 2 / R, 'W')}, y en total Pc·(1 + m²/2) = {si(total, 'W')}"),
                          row("Rendimiento", f"m²/(2 + m²) = {num(round(100 * side / total, 2))} %. Con un tono no pasa del 33,33 %, que es con m = 1"), row("Pico de potencia", f"En la cresta, Pc·(1 + m)² = {si(A * A / 2 / R * (1 + x) ** 2, 'W')}: lo que tiene que aguantar el amplificador")]
            if x > 1:
                out.notes.append("Sobremodulada: la envolvente se dobla sobre sí misma y un detector de envolvente saca el mensaje deformado. Hace falta un detector síncrono.")
        else:
            out.steps += [row("Señal", "s(t) = Ac·m·cos(2π·fm·t)·cos(2π·fc·t)" if kind == "dsb" else f"Lo que queda de la DBL con una sola banda: s(t) = (Ac·m/2)·cos(2π·(fc {'+' if kind == 'usb' else '−'} fm)·t)"),
                          row("Potencia", f"Cada raya vale Ac·m/2 = {num(A * x / 2)} V y lleva {si((A * x / 2) ** 2 / 2 / R, 'W')}"), row("Recibirla", "No hay portadora: el receptor tiene que generarla con la misma frecuencia" + (" y fase. Con un error de fase φ el mensaje baja a cos φ." if kind == "dsb" else ". Un error de unos pocos hercios desplaza todo el sonido."))]
    if quality is not None:
        _quality(out, kind, x, quality, Fm)
    keep = sorted(shown)
    xs, ys = [], []
    for n in keep:
        xs.append(n * Fm)
        ys.append(abs(shown[n]))
    reach = max(abs(keep[0]), abs(keep[-1])) * Fm * 1.15
    figs = [Figure("Espectro", [Line("Amplitud", "stems", xs, ys)], "f − fc", "V", unit="Hz", note=f"Alrededor de fc = {_hz(Fc)}. Rayas de más del 1 % de Ac." if angle else f"Alrededor de fc = {_hz(Fc)}.", span=(-reach, reach), limits=_top(max(ys)))]
    t = np.linspace(0, 2, 4001)
    g = envelope(kind, A, x, 2 * np.pi * t)
    if Fc / Fm <= 60:
        figs.append(Figure("Señal modulada", [Line("s(t)", "wave", (t / Fm).tolist(), np.real(g * np.exp(2j * np.pi * Fc / Fm * t)).tolist())] + ([] if angle or kind in ("usb", "lsb") else [Line("Envolvente", "envelope", (t / Fm).tolist(), np.abs(g).tolist())]), "t", "V", unit="s"))
    elif angle:
        figs.append(Figure("Frecuencia instantánea", [Line("f − fc", "wave", (t / Fm).tolist(), (x * Fm * np.cos(2 * np.pi * t)).tolist())], "t", "Hz", unit="s", note="La portadora da demasiadas vueltas por periodo del mensaje para dibujarla."))
    else:
        figs.append(Figure("Envolvente", [Line("|s|", "wave", (t / Fm).tolist(), np.abs(g).tolist())], "t", "V", unit="s", note="La portadora da demasiadas vueltas por periodo del mensaje para dibujarla."))
    out.figures = figs
    size = 4096
    spectrum = np.fft.fft(envelope(kind, A, x, 2 * np.pi * np.arange(size) / size)) / size
    gap = max(abs(spectrum[n % size] - rays.get(n, 0.0)) for n in range(-size // 4, size // 4)) / A
    out.checks = [check(gap < 1e-9, "Las rayas salen también de la transformada de la señal", f"Diferencia máxima {num(gap)}·Ac"),
                  check(abs(float(np.mean(np.abs(envelope(kind, A, x, 2 * np.pi * np.arange(size) / size)) ** 2)) / 2 / R / total - 1) < 1e-9, "La suma de las rayas da la potencia de la señal en el tiempo", si(total, "W"))]
    return out


def _top(v: float) -> tuple[float, float]:
    """De cero al primer número redondo por encima."""
    scale = 10 ** math.floor(math.log10(v))
    return 0.0, next(k for k in (1, 1.2, 1.6, 2, 3, 4, 5, 6, 8, 10) if k * scale >= v * 0.999999) * scale


def _hz(f: float) -> str:
    """Con todas sus cifras: 1 005 000 Hz es 1,005 MHz, y 100,015 MHz no se puede quedar en 100 MHz."""
    for scale, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz"), (1.0, "Hz")):
        if abs(f) >= scale:
            break
    return f"{f / scale:.9g}".replace(".", ",").replace("-", "−") + f" {unit}"


def _quality(out: Study, kind: str, x: float, base: float, W: float) -> None:
    """La relación señal a ruido a la salida, para un tono. ``base``: potencia recibida entre N0·W, en dB."""
    gain = {"am": x * x / (2 + x * x), "fm": 1.5 * x * x, "pm": 0.5 * x * x}.get(kind, 1.0)
    after = base + 10 * math.log10(gain)
    how = {"am": "m²/(2 + m²)", "fm": "(3/2)·β²", "pm": "β²/2"}.get(kind, "1")
    out.kpi.append(tile("Señal a ruido a la salida", db(after), f"{'gana' if gain >= 1 else 'pierde'} {db(abs(10 * math.log10(gain)))}" if abs(gain - 1) > 1e-9 else "como en banda base"))
    out.steps.append(row("Con ruido", f"En banda base, S/(N0·fm) = {db(base)}. La modulación lo multiplica por {how} = {num(gain)} → {db(after)}" + (", con detector síncrono o de envolvente con poca distorsión" if kind == "am" else "")))
    if kind in ("fm", "pm"):
        carrier = base - 10 * math.log10(2 * (x + 1))
        out.steps.append(row("Umbral", f"C/N en la banda de Carson = {db(base)} − 10·log(2·(β + 1)) = {db(carrier)}. Un discriminador necesita unos 10 dB"))
        if carrier < 10:
            out.notes.append(f"Por debajo del umbral: C/N = {db(carrier)}, menos de 10 dB. Saltan chasquidos y la calidad es peor que la que dice la fórmula.")
    if kind == "fm" and W > 2000:
        r = 2 * math.pi * W * 50e-6
        out.steps.append(row("Con deénfasis de 50 µs", f"La del FM europeo quita otros {db(10 * math.log10(r ** 3 / (3 * (r - math.atan(r)))))} de ruido, sin contar lo que pone la preénfasis"))


__all__ = ["DEPTH", "EXAMPLES", "FIELDS", "KINDS", "envelope", "lines_of", "study"]
