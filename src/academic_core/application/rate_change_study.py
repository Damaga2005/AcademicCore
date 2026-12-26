# SPDX-License-Identifier: MIT
"""Pasar de una velocidad de muestreo a otra: L/M, el filtro que hace falta y qué le pasa a cada tono."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, tile
from academic_core.domain.signals import rate_change as R

FIELDS = ("old", "new", "keep", "atten", "tones")
EXAMPLES = (("cd", "De CD a vídeo", "44100", "48000", "20000", "80", "1000; 19000"), ("down", "De 48 a 8 kHz", "48000", "8000", "3400", "60", "1000; 5000; 9000"), ("up", "Interpolar por 4", "8000", "32000", "3400", "60", "1000; 3000"))


@guarded
def study(old: str, new: str, keep: str, atten: str, tones: str) -> Study:
    a, b = need(old, "La velocidad de ahora", 1e-3), need(new, "La velocidad nueva", 1e-3)
    if a == b:
        raise bad("Las dos velocidades son iguales: no hay nada que cambiar")
    L, M = R.ratio(a, b)
    if max(L, M) > 2000:
        raise bad(f"El cociente es {L}/{M}: demasiado largo para hacerlo en un paso. Elige velocidades con un cociente más simple")
    edge, stop_db = need(keep, "La banda que se conserva", 1e-6), need(atten, "La atenuación", 21, 140)
    c = R.design(a, L, M, edge, stop_db)
    size = len(c.h)
    out = Study(table_title="Qué le pasa a cada tono", heads=["Tono", "Sin filtro sale en", "Con el filtro", "En dB"])
    fs = [need(t, "Cada tono", 0, a / 2) for t in tones.split(";") if t.strip()]
    if len(fs) > 8:
        raise bad("Como mucho, 8 tonos")
    for f in fs:
        g = float(c.gain(np.array([f]))[0])
        where = R.folded(f, b)
        lost = 20 * math.log10(max(g, 1e-12))
        bare = si(where, "Hz") + ("" if abs(where - f) < 1e-9 * a else " (alias)") + (f" y {si(a - f, 'Hz')}…" if L > 1 and a - f < c.fast / 2 and 0 < f else "")
        out.table.append([si(f, "Hz"), bare if M > 1 or L > 1 else "igual", "pasa" if f <= edge else "se quita" if f >= c.stop else "a medias", db(lost)])
    per = size / L
    how = f"Subir por {L} y bajar por {M}" if L > 1 and M > 1 else f"Interpolar por {L}" if L > 1 else f"Diezmar por {M}"
    out.kpi = [tile("Cociente L/M", f"{L}/{M}", how), tile("Filtro", f"{size} coeficientes", f"Kaiser, β = {num(round(c.beta, 2))}"), tile("Productos por muestra", num(round(per, 1)), f"{num(per * b / 1e6)} millones por segundo"), tile("Retardo", si((size - 1) / 2 / c.fast, "s"), "constante")]
    low = min(a, b) / 2
    out.steps = [row("Cociente", f"{num(b)}/{num(a)} = {L}/{M}"), row("Los tres pasos", (f"1. Meter {L - 1} cero{'s' * (L > 2)} entre muestras: la velocidad sube a {si(c.fast, 'Hz')} y salen copias del espectro cada {si(a, 'Hz')}. " if L > 1 else "1. No hace falta meter ceros. ") + "2. Filtrar. " + (f"3. Quedarse con una de cada {M}." if M > 1 else "3. No hay que tirar ninguna.")),
                 row("Filtro", f"Uno solo sirve para las dos cosas: quitar copias y evitar alias. Pasa hasta {si(edge, 'Hz')} y atenúa {num(stop_db)} dB desde {si(low, 'Hz')}, la mitad de la velocidad menor. Su ganancia es L = {L}, para compensar los ceros"),
                 row("Tamaño", f"Con la fórmula de Kaiser y 1 dB de margen: transición de {si(c.stop - edge, 'Hz')} a {si(c.fast, 'Hz')} → {size} coeficientes"),
                 row("Cuentas", (f"Casi todas las muestras que entran en el filtro son ceros: saltándolos (polifase), cada muestra nueva cuesta {size}/{L} ≈ {num(round(per, 1))} productos, y no {size}" if L > 1 else f"Cada muestra nueva cuesta {size} productos. Las que se van a tirar no se calculan"))]
    if L > 1 and M > 1 and max(L, M) > 50:
        out.steps.append(row("Guardar el filtro", f"Hay {L} juegos de unos {math.ceil(per)} coeficientes. Con cocientes así se suele hacer en varias etapas, que piden menos memoria"))
    f1 = next((f for f in fs if 0 < f <= edge), edge / 3)
    count = min(6000, max(400, math.ceil(3 * size / L) + 200))
    t = np.arange(count) / a
    y = R.resample(np.cos(2 * np.pi * f1 * t), c)
    u = np.arange(len(y)) / b
    skip = math.ceil(size / 2 / M) + 2
    inside = slice(skip, len(y) - skip - math.ceil(L / M)) if len(y) > 2 * skip + 20 else slice(len(y) // 3, 2 * len(y) // 3)
    wrong = float(np.max(np.abs(y[inside] - np.cos(2 * np.pi * f1 * u[inside]))))
    start = u[inside][0]
    turns = min(3 / f1, 40 / max(a, b)) if max(a, b) / min(a, b) < 10 else 3 / f1
    pick_new, pick_old = (u >= start) & (u <= start + turns), (t >= start) & (t <= start + turns)
    figs = []
    if pick_new.sum() >= 3 and pick_old.sum() >= 3 and max(pick_new.sum(), pick_old.sum()) < 400:
        fine = np.linspace(start, start + turns, 400)
        figs.append(Figure("Muestras", [Line("El tono", "wave", (fine - start).tolist(), np.cos(2 * np.pi * f1 * fine).tolist()), Line("De ahora", "before", (t[pick_old] - start).tolist(), np.cos(2 * np.pi * f1 * t[pick_old]).tolist()), Line("Nuevas", "after", (u[pick_new] - start).tolist(), y[pick_new].tolist())], "t", unit="s", note=f"Un tono de {si(f1, 'Hz')}.", limits=(-1.25, 1.25)))
    f = np.linspace(0, min(c.fast / 2, 3 * max(a, b)), 1000)
    H = 20 * np.log10(np.maximum(c.gain(f), 10 ** (-(stop_db + 40) / 20)))
    rim = -float(stop_db)
    out.figures = [Figure("Filtro", [Line("|H|/L", "wave", f.tolist(), H.tolist()), Line("Lo que se pide", "limit", [c.stop, float(f[-1])], [rim, rim])], "f", "dB", unit="Hz", limits=(-20.0 * math.ceil((stop_db + 40) / 20), 10.0)), *figs]
    grid, G = c.spectrum()
    worst = -20 * math.log10(float(np.max(G[grid >= c.stop])))
    ripple = float(np.max(np.abs(20 * np.log10(G[grid <= edge]))))
    out.steps.append(row("Medido", f"Atenúa {db(worst)} o más, y en la banda se mueve ±{num(ripple)} dB"))
    limit = 3 * 10 ** (-stop_db / 20)
    out.checks = [check(worst >= stop_db, "El filtro atenúa lo que se pide", db(worst)), check(wrong <= limit, f"Un tono de {si(f1, 'Hz')} sale como si se hubiera muestreado a la velocidad nueva", f"Error máximo {num(wrong)}, y se admite {num(limit)}")]
    lost = [f for f in fs if edge < f < c.stop]
    if lost:
        out.notes.append(f"{', '.join(si(f, 'Hz') for f in lost)}: cae entre la banda que se conserva y la que se quita, así que sale recortado.")
    return out


__all__ = ["EXAMPLES", "FIELDS", "study"]
