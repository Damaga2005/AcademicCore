# SPDX-License-Identifier: MIT
"""Ruido de un receptor por etapas: la fórmula de Friis, lo que pone cada una y la señal más pequeña que se recibe bien."""

from __future__ import annotations

import itertools
import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, signed, tile
from academic_core.domain.signals.trs_noise_link import BOLTZMANN_K, T0_STANDARD, StageNoise, compute_friis_cascade

FIELDS = ("stages", "ta", "band", "snr", "signal")
EXAMPLES = (("tv", "LNA en la antena", "LNA 20 1; Cable −6; Mezclador −7 7; FI 40 4", "290", "8000000", "20", "−70"), ("late", "El cable delante", "Cable −6; LNA 20 1; Mezclador −7 7; FI 40 4", "290", "8000000", "20", "−70"), ("sat", "Satélite", "LNB 55 0,7; Cable −10; Receptor 30 8", "40", "27000000", "8", ""))


def parse(text: str) -> list[StageNoise]:
    out = []
    for i, part in enumerate(p for p in text.replace("\n", ";").split(";") if p.strip()):
        words = part.split()
        tail: list[float] = []
        while words and len(tail) < 2:
            try:
                v = signed(words[-1], "")
            except Exception:                                               # noqa: BLE001 - ya es el nombre
                break
            tail.insert(0, float(v or 0))
            words.pop()
        name = " ".join(words) or f"Etapa {i + 1}"
        if not tail:
            raise bad(f"«{part.strip()[:24]}»: falta la ganancia en dB")
        gain = tail[0]
        if len(tail) == 1 and gain > 0:
            raise bad(f"«{name}» amplifica: escribe también su figura de ruido")
        noise = tail[1] if len(tail) == 2 else -gain
        if noise < 0:
            raise bad(f"«{name}»: la figura de ruido no puede ser negativa")
        if abs(gain) > 150 or noise > 100:
            raise bad(f"«{name}»: demasiados dB")
        out.append(StageNoise(name, gain, noise))
    if not out:
        raise bad("Escribe alguna etapa: nombre, ganancia y figura de ruido en dB")
    if len(out) > 10:
        raise bad("Como mucho, 10 etapas")
    return out


def _simulated(stages: list[StageNoise], ta: float) -> tuple[float, float]:
    """Temperatura equivalente sumando el ruido etapa a etapa, sin la fórmula: a la salida, con y sin el de cada una."""
    noise, gain = ta, 1.0
    for s in stages:
        g = 10 ** (s.gain_db / 10)
        noise = (noise + T0_STANDARD * (10 ** (s.noise_figure_db / 10) - 1)) * g
        gain *= g
    return noise / gain - ta, gain


@guarded
def study(stages: str, ta: str, band: str, snr: str, signal: str) -> Study:
    chain, Ta, B = parse(stages), need(ta, "La temperatura de antena", 0, 1e5), need(band, "La banda", 1e-3, 1e12)
    want, level = signed(snr, "La relación señal a ruido"), signed(signal, "La señal")
    r = compute_friis_cascade(chain)
    Te = r.cascade_equivalent_temp_k
    Ts = Ta + Te
    if Ts <= 0:
        raise bad("Sin ruido en la antena ni en el receptor no hay nada que calcular")
    floor = 10 * math.log10(BOLTZMANN_K * Ts * B) + 30
    out = Study(table_title="Lo que pone cada etapa, referido a la entrada", heads=["Etapa", "Ganancia", "Figura de ruido", "Delante lleva", "Temperatura", "Parte del ruido"])
    before, parts = 1.0, []
    for s in chain:
        t = s.equivalent_temp_k / before
        parts.append(t)
        out.table.append([s.name, db(s.gain_db), db(s.noise_figure_db), db(10 * math.log10(before)), f"{num(round(t, 2))} K", f"{num(round(100 * t / Te, 1)) if Te else 0} %"])
        before *= s.gain_linear
    out.kpi = [tile("Figura de ruido", db(r.cascade_noise_figure_db), f"F = {num(r.cascade_noise_factor)}"), tile("Temperatura equivalente", f"{num(round(Te, 1))} K", "a la entrada"), tile("Ganancia total", db(r.total_gain_db)), tile("Ruido a la entrada", db(floor, "dBm"), f"en {si(B, 'Hz')}, con la antena")]
    shares = [f"{num(round(s.noise_factor, 4))}" if i == 0 else f"({num(round(s.noise_factor, 4))} − 1)/{num(10 ** (sum(x.gain_db for x in chain[:i]) / 10))}" for i, s in enumerate(chain)]
    out.steps = [row("De dB a veces", ", ".join(f"{s.name}: G = {num(s.gain_linear)}, F = {num(s.noise_factor)}" for s in chain) + ". Un tramo que atenúa L tiene F = L, si está a 290 K."),
                 row("Fórmula de Friis", "F = F₁ + (F₂ − 1)/G₁ + (F₃ − 1)/(G₁G₂) + … = " + " + ".join(shares) + f" = {num(r.cascade_noise_factor)} → {db(r.cascade_noise_figure_db)}"),
                 row("Temperatura equivalente", f"T_e = 290·(F − 1) = {num(round(Te, 2))} K. Con la antena, T = {num(Ta)} + {num(round(Te, 2))} = {num(round(Ts, 2))} K"),
                 row("Ruido a la entrada", f"N = k·T·B = 1,381·10⁻²³ · {num(round(Ts, 2))} · {num(B)} = {si(BOLTZMANN_K * Ts * B, 'W')} = {db(floor, 'dBm')}")]
    if want is not None:
        out.kpi.append(tile("Sensibilidad", db(floor + want, "dBm"), f"para {db(want)}"))
        out.steps.append(row("Sensibilidad", f"La señal más pequeña con {db(want)}: {db(floor, 'dBm')} + {db(want)} = {db(floor + want, 'dBm')}"))
    if level is not None:
        got = level - floor
        out.steps.append(row("Con tu señal", f"{db(level, 'dBm')} − ({db(floor, 'dBm')}) = {db(got)}" + ("" if want is None else f": sobran {db(got - want)}" if got >= want else f": faltan {db(want - got)}")))
        if want is not None and got < want:
            out.notes.append(f"La señal no llega: faltan {db(want - got)}.")
    if 1 < len(chain) <= 6:
        best = min(itertools.permutations(chain), key=lambda p: compute_friis_cascade(p).cascade_noise_factor)
        low = compute_friis_cascade(best).cascade_noise_figure_db
        if low < r.cascade_noise_figure_db - 0.05:
            out.notes.append(f"El orden importa: con {' → '.join(s.name for s in best)} la figura de ruido baja a {db(low)}. Mira si se puede: un mezclador, por ejemplo, no siempre se puede mover.")
    out.figures = [Figure("Señal y ruido a lo largo de la cadena" if level is not None else "Ruido a lo largo de la cadena", _levels(chain, Ta, B, level), "etapas", "dBm", note="0 es la entrada; cada número, la salida de esa etapa.", span=(0, len(chain)))]
    Te2, g2 = _simulated(chain, Ta)
    out.checks = [check(abs(Te2 - Te) < 1e-6 * max(1, Te), "Sumando el ruido etapa a etapa sale la misma temperatura", f"{num(round(Te2, 4))} K"), check(abs(g2 / r.total_gain_linear - 1) < 1e-9, "La ganancia total es el producto", num(g2))]
    return out


def _levels(chain: list[StageNoise], ta: float, band: float, level: float | None) -> list[Line]:
    noise = [ta]
    for s in chain:
        noise.append((noise[-1] + s.equivalent_temp_k) * s.gain_linear)
    x = np.arange(len(noise), dtype=float)
    y = [10 * math.log10(max(BOLTZMANN_K * n * band, 1e-40)) + 30 for n in noise]
    lines = [Line("Ruido", "noise", x.tolist(), y)]
    if level is not None:
        lines.insert(0, Line("Señal", "wave", x.tolist(), [level, *(level + g for g in itertools.accumulate(s.gain_db for s in chain))]))
    return lines


__all__ = ["EXAMPLES", "FIELDS", "parse", "study"]
