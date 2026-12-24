# SPDX-License-Identifier: MIT
"""Densidad espectral de un tono con ruido, con el método de Welch: cuánto promediar y qué se pierde de resolución."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, tile, whole
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.welch import WelchPSDResult, estimate_psd_welch
from academic_core.domain.signals.windows import WindowKind, get_window_samples

FIELDS = ("window", "fm", "count", "segment", "overlap", "tone", "amp", "sigma")
KINDS = (("hann", "Hann", WindowKind.HANN), ("hamming", "Hamming", WindowKind.HAMMING), ("blackman", "Blackman", WindowKind.BLACKMAN), ("triangular", "Triangular", WindowKind.TRIANGULAR), ("rect", "Rectangular", WindowKind.RECTANGULAR))
WINDOWS = tuple(k[:2] for k in KINDS)
EXAMPLES = (("lost", "Un tono perdido en ruido", "hann", "8000", "16384", "512", "50", "1000", "0,1", "0,5"), ("noise", "Solo ruido", "hann", "48000", "16384", "256", "50", "", "", "1"), ("two", "Un solo tramo", "rect", "8000", "4096", "4096", "0", "1000", "0,1", "0,5"))


def _averages(w: np.ndarray, hop: int, count: int) -> float:
    """Los tramos independientes a los que equivalen ``count`` tramos que se pisan (con ruido blanco)."""
    e = float(np.sum(w * w))
    more = 0.0
    for j in range(1, count):
        if j * hop >= len(w):
            break
        more += (1 - j / count) * (float(np.sum(w[j * hop:] * w[:-j * hop])) / e) ** 2
    return count / (1 + 2 * more)


def _spread(averages: float) -> float:
    """Desviación típica relativa, en dB, para muchos tramos; con uno, 1 (el 100 %)."""
    return 10 * math.log10(1 + 1 / math.sqrt(averages))


@guarded
def study(window: str, fm: str, count: str, segment: str, overlap: str, tone: str, amp: str, sigma: str) -> Study:
    kind = next((k for k in KINDS if k[0] == window), None)
    if kind is None:
        raise bad("No conozco esa ventana")
    rate, N, S, over = need(fm, "fm", 1e-3), whole(count, "Las muestras", 64, 65536), whole(segment, "El tramo", 16, 65536), need(overlap, "El solape", 0, 90)
    f0 = need(tone, "La frecuencia del tono", 1e-6, rate / 2) if tone.strip() else None
    A = need(amp, "La amplitud del tono", 0, 1e9) if amp.strip() else 0.0
    sd = need(sigma, "σ", 0, 1e9)
    if S > N:
        raise bad("El tramo no puede ser más largo que la señal")
    if f0 is None:
        A = 0.0
    if A == 0 and sd == 0:
        raise bad("No hay ni tono ni ruido")
    x = sd * np.random.default_rng(21).standard_normal(N) + (A * np.cos(2 * np.pi * f0 / rate * np.arange(N) + 0.7) if f0 else 0.0)
    signal = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=N, unit="samples"), values=tuple(x.tolist()), fm=rate, name="x")

    def run(size: int) -> tuple[WelchPSDResult, np.ndarray, float]:
        r = estimate_psd_welch(signal, size, over / 100, kind[2])
        w = np.array(get_window_samples(kind[2], size))
        return r, w, _averages(w, max(1, int(round(size * (1 - over / 100)))), r.num_segments)

    def read(r: WelchPSDResult, w: np.ndarray) -> tuple[float, float, float]:
        """Suelo (mediana corregida por el sesgo de promediar), altura del pico y potencia bajo él."""
        f, p = np.array(r.freqs_hz), np.array(r.psd_v2_per_hz)
        far = np.ones(len(p), dtype=bool)
        far[[0, -1]] = False
        if not A:
            return float(np.mean(p[far])), 0.0, 0.0
        wide = max(6 * rate / len(w), 3 * rate / (len(p) - 1) / 2)
        near = np.abs(f - f0) <= wide
        rest = far & ~near
        floor = float(np.mean(p[rest])) if rest.any() else 0.0
        return floor, float(p[near].max()), float(np.sum(p[near] - floor)) * float(f[1])
    r, w, K = run(S)
    floor, peak, power = read(r, w)
    true = 2 * sd * sd / rate
    enbw = float(np.sum(w * w) / np.sum(w) ** 2) * rate
    out = Study(table_title="Con otros tramos", heads=["Tramo", "Tramos", "Resolución", "Suelo de ruido", "Baila ±", "El tono sobresale"])
    sizes = sorted({s for s in (S // 8, S // 4, S // 2, S, 2 * S, 4 * S, 8 * S) if 16 <= s <= N})
    for i, size in enumerate(sizes):
        q, v, k = (r, w, K) if size == S else run(size)
        lo, hi, _p = read(q, v)
        out.table.append([str(size), str(q.num_segments), si(float(np.sum(v * v) / np.sum(v) ** 2) * rate, "Hz"), f"{num(lo)} V²/Hz", db(_spread(k)), db(10 * math.log10(hi / lo)) if A and lo > 0 else "—"])
        out.picks.append(str(size))
        if size == S:
            out.now = i
    out.kpi = [tile("Suelo de ruido", f"{num(floor)} V²/Hz", f"de verdad, {num(true)}"), tile("Resolución", si(enbw, "Hz"), "ancho equivalente de ruido"), tile("Tramos", str(r.num_segments), f"valen por {num(round(K, 1))} independientes"), tile("Baila", f"±{db(_spread(K))}", "una desviación típica")]
    out.steps = [row("Tramos", f"De {N} muestras, tramos de {S} con un {num(over)} % de solape: {r.num_segments}"), row("Cada tramo", "Se multiplica por la ventana y se calcula |X|²/(fm·Σw²), doblado para dejar solo f > 0" + (f". Después se promedian los {r.num_segments}" if r.num_segments > 1 else "")),
                 row("Suelo de ruido", f"Ruido blanco de σ = {num(sd)}: 2·σ²/fm = {num(true)} V²/Hz. Medido, {num(floor)}"), row("Resolución", f"Σw²/(Σw)²·fm = {si(enbw, 'Hz')}. Tramos más largos separan más, pero quedan menos para promediar"),
                 row("Cuánto baila", f"Cada valor se desvía 1/√K = {num(round(100 / math.sqrt(K), 1))} %, con K = {num(round(K, 1))}" + (f": los tramos que se pisan no son independientes, y los {r.num_segments} valen por menos" if K < r.num_segments - 0.05 else ""))]
    if A:
        want = A * A / 2
        out.steps.append(row("El tono", f"Un tono no tiene densidad: su altura depende del tramo, {num(A)}²/2/{num(enbw)} = {num(want / enbw)} V²/Hz si cae en un bin. Lo que no cambia es el área bajo el pico: {num(power)} V², y vale A²/2 = {num(want)} V²"))
        rise = 10 * math.log10(peak / floor) if floor > 0 else math.inf
        out.kpi.append(tile("El tono sobresale", db(rise) if math.isfinite(rise) else "sin ruido", f"potencia {num(power)} V²"))
        if rise < 6:
            out.notes.append("El tono apenas sobresale: puede confundirse con un pico del ruido. Con tramos más largos, o con más muestras, sube.")
    if K < 4:
        out.notes.append("Hay muy pocos tramos: el espectro sale lleno de dientes que no son de la señal.")
    if window == "rect" and A:
        out.notes.append("Sin ventana, los lóbulos laterales del tono se extienden por todo el espectro y levantan el suelo.")
    f, p = np.array(r.freqs_hz), np.maximum(np.array(r.psd_v2_per_hz), 1e-300)
    y = 10 * np.log10(p[1:-1])
    base = 10 * math.log10(true) if true > 0 else float(y.min())
    lines = [Line("Medida", "wave", f[1:-1].tolist(), np.maximum(y, base - 40).tolist())]
    if true > 0:
        lines.append(Line("Ruido de verdad", "limit", [0.0, rate / 2], [base, base]))
    show = min(N, 400)
    out.figures = [Figure("Densidad espectral", lines, "f", "dB (V²/Hz)", unit="Hz", span=(0, rate / 2)), Figure("Señal", [Line("x[n]", "wave", (np.arange(show) / rate).tolist(), x[:show].tolist())], "t", "V", unit="s", note=f"Las primeras {show} muestras.")]
    total = float(np.mean(x * x))
    out.checks = [check(abs(r.integrated_power / total - 1) < 0.02 + 4 / math.sqrt(N), "El área de la densidad es la potencia de la señal", f"{num(r.integrated_power)} y {num(total)} V²")]
    if sd > 0 and not (window == "rect" and A):
        bins = max(1.0, len(p) / 1.5)
        room = 5 / math.sqrt(K * bins) + 0.01
        out.checks.append(check(abs(floor / true - 1) < room, "El suelo medido es el del ruido que se ha puesto", f"{num(round(100 * (floor / true - 1), 2))} % de diferencia"))
    return out


__all__ = ["EXAMPLES", "FIELDS", "KINDS", "WINDOWS", "study"]
