# SPDX-License-Identifier: MIT
"""Cuantificar: el ruido que deja un conversor de B bits, con escalón uniforme o con las leyes de telefonía."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, tile, two, whole
from academic_core.domain.signals import pcm

FIELDS = ("law", "source", "bits", "span", "level", "fm")
SOURCES = (("tone", "Tono"), ("uniform", "Valores repartidos por igual"), ("gauss", "Ruido gaussiano"))
#: Cómo se llama el nivel en cada señal.
LEVEL = {"tone": "Amplitud (V)", "uniform": "Valor máximo (V)", "gauss": "Desviación típica (V)"}
EXAMPLES = (("cd", "Audio de CD", "tread", "tone", "16", "1", "1", "44100"), ("adc", "Conversor de 4 bits", "rise", "tone", "4", "0; 5", "2,5", "1000"), ("phone", "Telefonía, voz baja", "a", "gauss", "8", "1", "0,02", "8000"), ("clip", "Saturado", "rise", "tone", "8", "1", "1,2", "8000"))
_N, _TURNS = 4096, 127


def _signal(source: str, level: float, centre: float, size: int = _N) -> np.ndarray:
    if source == "tone":
        return centre + level * np.sin(2 * np.pi * _TURNS * np.arange(size) / _N + 0.1)
    rng = np.random.default_rng(12)
    return centre + (rng.uniform(-level, level, 16 * size) if source == "uniform" else rng.normal(0, level, 16 * size))


def _sqnr(x: np.ndarray, centre: float, c: pcm.Coded) -> tuple[float, float]:
    """Medida y prevista, en dB. La señal se cuenta sin su continua."""
    power = float(np.mean((x - centre) ** 2))
    wrong = float(np.mean((c.values - x) ** 2))
    return 10 * math.log10(power / max(wrong, 1e-300)), 10 * math.log10(power / c.predicted)


@guarded
def study(law: str, source: str, bits: str, span: str, level: str, fm: str) -> Study:
    if law not in dict(pcm.LAWS) or source not in dict(SOURCES):
        raise bad("No conozco esa opción")
    B, (low, high), A, rate = whole(bits, "Los bits", 1, 24), two(span, "El margen"), need(level, LEVEL[source].rsplit(" ", 1)[0], 1e-9, 1e9), need(fm, "fm", 1e-3)
    centre, half = (low + high) / 2, (high - low) / 2
    x = _signal(source, A, centre)
    c = pcm.quantize(x, B, low, high, law)
    got, want = _sqnr(x, centre, c)
    uniform = law in ("rise", "tread")
    cut = c.clipped / len(x)
    out = Study(table_title="Con más y con menos bits", heads=["Bits", "Niveles", "Escalón Δ", "SQNR medida", "SQNR prevista", "Velocidad"])
    for i, b in enumerate(range(max(1, B - 3), min(24, B + 4) + 1)):
        k = pcm.quantize(x, b, low, high, law)
        m, p = _sqnr(x, centre, k)
        out.table.append([str(b), str(1 << b), si(k.step, "V"), db(m), db(p) if k.clipped == 0 else "satura", si(b * rate, "bit/s")])
        out.picks.append(str(b))
        if b == B:
            out.now = i
    out.kpi = [tile("Escalón Δ", si(c.step, "V"), f"{1 << B} niveles" if uniform else "el uniforme equivalente"), tile("SQNR medida", db(got), f"prevista, {db(want)}" if not c.clipped else "con saturación"), tile("Bits efectivos", num(round((got - 1.76) / 6.02, 2)), "los de un tono a fondo"),
               tile("Velocidad", si(B * rate, "bit/s"), f"{B} bits · {si(rate, 'Hz')}")]
    power = float(np.mean((x - centre) ** 2))
    out.steps = [row("Escalón", f"Δ = {num(high - low)}/2^{B} = {si(c.step, 'V')}"), row("Potencia de la señal", {"tone": f"A²/2 = {num(A * A / 2)} V²", "uniform": f"A²/3 = {num(A * A / 3)} V²", "gauss": f"σ² = {num(A * A)} V²"}[source] + ("" if centre == 0 else ", sin contar la continua"))]
    if uniform:
        out.steps += [row("Ruido", f"Si el error se reparte por igual entre −Δ/2 y Δ/2, su potencia es Δ²/12 = {num(c.step ** 2 / 12)} V²"), row("SQNR", f"10·log({num(power)}/{num(c.step ** 2 / 12)}) = {db(want)}" + (f". Con un tono a fondo sería 6,02·{B} + 1,76 = {db(6.0206 * B + 1.7609)}" + (f", y éste está {db(20 * math.log10(half / A))} por debajo" if A < 0.999 * half else "") if source == "tone" and A <= half else "") + (". No cuenta lo que se satura" if c.clipped else ""))]
    else:
        out.steps += [row("La ley", "y = ln(1 + 255·|x|)/ln 256, con x sobre el fondo de escala: se comprime, se cuantifica con escalón uniforme y se expande" if law == "mu" else "y = 87,6·|x|/(1 + ln 87,6) hasta |x| = 1/87,6, y (1 + ln(87,6·|x|))/(1 + ln 87,6) por encima: lineal con señales pequeñas y logarítmica con las demás"),
                      row("Ruido", f"El escalón crece con la señal: Δ/y′(x). Promediando su cuadrado entre 12 sale {num(c.predicted)} V²"), row("SQNR", f"10·log({num(power)}/{num(c.predicted)}) = {db(want)}")]
        flat = _sqnr(x, centre, pcm.quantize(x, B, low, high, "rise"))[0]
        out.steps.append(row("Frente al uniforme", f"Con los mismos {B} bits el escalón uniforme da {db(flat)}: la ley {'gana' if got > flat else 'pierde'} {db(abs(got - flat))} a este nivel"))
        out.steps.append(row("Curva", "La continua de la ley. Los equipos usan la de tramos rectos de G.711, que se le parece mucho pero no da los mismos códigos."))
    if c.clipped:
        out.notes.append(f"Satura: {num(round(100 * cut, 2))} % de las muestras se salen del margen. La fórmula no cuenta ese error, que aquí manda." if got < want - 1 else f"Satura en un {num(round(100 * cut, 2))} % de las muestras.")
    if uniform and source == "tone" and 2 * A < 4 * c.step:
        out.notes.append("La señal ocupa muy pocos escalones: el error deja de parecer ruido y la fórmula ya no vale. Un poco de ruido añadido antes de cuantificar (dither) lo arregla.")
    show = x[:140] if source == "tone" else x[:60]
    t = np.arange(len(show)) / rate
    stairs = pcm.quantize(show, B, low, high, law).values
    first = [Line("Señal", "wave", t.tolist(), show.tolist()), Line("Cuantificada", "steps", np.repeat(t, 2)[1:].tolist(), np.repeat(stairs, 2)[:-1].tolist())]
    out.figures = [Figure("Señal", first, "t", "V", unit="s"), Figure("Error", [Line("Error", "noise", t.tolist(), (stairs - show).tolist())], "t", "V", unit="s", note="Lo cuantificado menos la señal.")]
    levels = np.arange(-60, 7, 1.0)
    curves = []
    for key, name, role in (("rise", "Uniforme", "wave"), ("mu", "Ley µ", "other0"), ("a", "Ley A", "other1")):
        y = [_sqnr(z, 0.0, pcm.quantize(z, B, -1, 1, key))[0] for z in (_signal("tone", 10 ** (v / 20), 0.0) for v in levels)]
        curves.append(Line(name, role, levels.tolist(), y))
    out.figures.append(Figure("SQNR según el nivel", curves, "nivel del tono sobre el fondo de escala (dB)", "dB", note=f"Medida con {B} bits. Por encima de 0 dB, satura."))
    if source == "tone":
        z = pcm.quantize(x, B, low, high, law).values - centre
        X = np.maximum(np.abs(np.fft.rfft(z)) * 2 / _N / half, 1e-9)
        X[0] /= 2
        f = np.arange(len(X)) * rate / _N
        rim = (-40.0 * math.ceil((6 * B + 50) / 40), 0.0 if A <= half else 20.0)
        out.figures.append(Figure("Espectro", [Line("Cuantificada", "wave", f.tolist(), np.clip(20 * np.log10(X), *rim).tolist())], "f", "dB sobre el fondo", unit="Hz", limits=rim, note=f"Tono de {_TURNS} periodos en {_N} muestras."))
        away = X.copy()
        away[_TURNS] = away[0] = 0
        out.steps.append(row("Espectro", f"La raya espuria más alta está {db(20 * math.log10(X[_TURNS] / float(away.max())))} por debajo del tono"))
    if not c.clipped:
        worst = float(np.max(np.abs(c.values - x)))
        top = c.step if law == "tread" and float(x.max()) > high - c.step else c.step / 2
        if uniform:
            out.checks.append(check(worst <= top * (1 + 1e-9), "Ninguna muestra se equivoca más de medio escalón" if top < c.step else "Ninguna muestra se equivoca más de un escalón (el nivel de arriba es −Δ)", si(worst, "V")))
        if 2 * A >= 16 * c.step or not uniform and B >= 6:
            out.checks.append(check(abs(got - want) < 1.5, "Lo medido coincide con la fórmula, a 1,5 dB", f"{db(got)} y {db(want)}"))
    out.checks.append(check(np.array_equal(pcm.quantize(c.values, B, low, high, law).index, c.index), "Cuantificar dos veces da los mismos códigos", f"{len(x)} muestras"))
    return out


__all__ = ["EXAMPLES", "FIELDS", "LEVEL", "SOURCES", "study"]
