# SPDX-License-Identifier: MIT
"""Medir una distancia por el eco de un pulso: el filtro adaptado, qué forma de pulso conviene y cuántas veces acierta."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, signed, tile, whole
from academic_core.domain.signals import pulse_compression as P

FIELDS = ("pulse", "size", "fm", "distance", "speed", "snr")
EXAMPLES = (("radar", "Radar", "barker", "26", "10000000", "3000", "300000000", "0"), ("sonar", "Ultrasonidos", "chirp", "200", "200000", "0,85", "343", "0"), ("plain", "Pulso rectangular", "rect", "26", "10000000", "3000", "300000000", "−3"))


@guarded
def study(pulse: str, size: str, fm: str, distance: str, speed: str, snr: str) -> Study:
    names = dict(P.PULSES)
    if pulse not in names:
        raise bad("No conozco ese pulso")
    L, rate, d, v = whole(size, "La longitud del pulso", 2, 2000), need(fm, "fm", 1e-3), need(distance, "La distancia", 0), need(speed, "La velocidad", 1e-3)
    level = signed(snr, "La señal a ruido", -60, 100)
    if level is None:
        raise bad("Falta la señal a ruido de cada muestra")
    exact = 2 * d / v * rate
    delay = round(exact)
    s = P.pulse(pulse, L)
    room = delay + 3 * len(s) + 100
    if room > 60000:
        raise bad("El eco llega después de más de 60 000 muestras: baja la distancia o fm")
    sigma = 10 ** (-level / 20)
    y = np.random.default_rng(2).normal(0, sigma, room)
    y[delay:delay + len(s)] += s
    z = P.correlate(y, s)
    found = int(np.argmax(z))
    cell = v / 2 / rate
    out = Study(table_title="Con cada forma de pulso", heads=["Pulso", "Muestras", "Energía", "Resolución", "Lóbulo lateral", "Acierta", "Sin filtro"])
    runs = 400 if room <= 4000 else 100
    for i, (key, name) in enumerate(P.PULSES):
        q = P.pulse(key, L)
        m = P.measure(q)
        near = max(1, round(m.width / 4))
        good, bare = P.hits(q, min(delay, 2000), min(room, 2000 + 3 * len(q) + 100), sigma, near, runs)
        out.table.append([name, str(len(q)), num(round(m.energy, 2)), si(m.width * cell, "m"), db(-m.side) if math.isfinite(m.side) else "ninguno", f"{num(round(100 * good, 1))} %", f"{num(round(100 * bare, 1))} %"])
        out.picks.append(key)
        if key == pulse:
            out.now, shape, rate_good, tol = i, m, good, near
    gain = 10 * math.log10(shape.energy)
    out.kpi = [tile("Distancia medida", si(found * cell, "m"), f"de verdad, {si(d, 'm')}"), tile("Acierta", f"{num(round(100 * rate_good, 1))} %", f"de {runs} intentos"), tile("Resolución", si(shape.width * cell, "m"), "ancho del pico a mitad de altura"), tile("Señal a ruido en el pico", db(level + gain), f"gana {db(gain)}")]
    out.steps = [row("Retardo", f"El eco va y vuelve: 2·{num(d)}/{num(v)} = {si(2 * d / v, 's')}, que son {num(round(exact, 2))} muestras"), row("Filtro adaptado", "Es el pulso del revés, h[n] = s[L − 1 − n]: su salida es la correlación con el pulso y tiene el máximo donde empieza el eco"),
                 row("Lo que gana", f"La señal suma en fase, E = Σs² = {num(round(shape.energy, 2))}, y el ruido no: el pico queda E/σ² = {db(level)} + {db(gain)} = {db(level + gain)}. Depende de la energía, no de la forma"),
                 row("Lo que da la forma", f"La anchura del pico: {num(round(shape.width, 2))} muestras, que son {si(shape.width * cell, 'm')}. " + ("Un pulso rectangular más largo tiene más energía pero resuelve peor; los codificados no" if pulse == "rect" else "Uno rectangular de la misma duración resolvería " + si(len(s) * cell, "m"))),
                 row("Cuándo acierta", f"Se repite {runs} veces con otro ruido. Vale si el máximo cae a {tol} muestra{'s' * (tol > 1)} o menos del eco. «Sin filtro» es buscar la muestra más alta de lo recibido, y vale si cae dentro del eco"), row("Redondeo", f"Una muestra son {si(cell, 'm')}: el resultado no puede ser más fino sin interpolar el pico")]
    if delay * cell and abs(exact - delay) > 1e-6:
        out.steps.append(row("El eco, en la rejilla", f"En la simulación el eco se pone en la muestra {delay}, la más cercana"))
    if abs(found - delay) > tol:
        out.notes.append(f"En este intento el ruido ha movido el máximo {abs(found - delay)} muestras, {si(abs(found - delay) * cell, 'm')}. Hace falta un pulso con más energía, o repetirlo y sumar los ecos.")
    elif rate_good < 0.95:
        out.notes.append(f"Este intento sale bien, pero solo acierta {num(round(100 * rate_good, 1))} de cada 100.")
    if d < len(s) * cell:
        out.notes.append("El eco vuelve antes de terminar de emitir: con una sola antena no se podría oír.")
    lo, hi = max(0, delay - 4 * len(s)), min(len(z), delay + 4 * len(s) + 1)
    k = np.arange(lo, hi)
    raw = np.arange(lo, min(len(y), hi + len(s)))
    out.figures = [Figure("Salida del filtro adaptado", [Line("Correlación", "wave", (k * cell).tolist(), (z[lo:hi] / shape.energy).tolist())], "distancia", unit="m", note="Sobre la energía del pulso: sin ruido el pico vale 1."), Figure("Lo recibido", [Line("Con ruido", "wave", (raw * cell).tolist(), y[raw].tolist()), Line("El eco", "other0", ((delay + np.arange(len(s))) * cell).tolist(), s.tolist())], "distancia", unit="m"),
                   Figure("El pulso", [Line("s[n]", "steps", np.repeat(np.arange(len(s) + 1), 2)[1:-1].tolist(), np.repeat(s, 2).tolist())], "n", limits=(-1.25, 1.25))]
    slow = [float(np.dot(y[i:i + len(s)], s)) for i in range(max(0, found - 3), min(len(z), found + 4))]
    clean = P.correlate(np.concatenate([np.zeros(delay), s, np.zeros(50)]), s)
    out.checks = [check(max(abs(a - b) for a, b in zip(slow, z[max(0, found - 3):found + 4], strict=False)) < 1e-6 * max(1.0, shape.energy), "La correlación hecha muestra a muestra da lo mismo que con la FFT", "7 valores alrededor del pico"), check(int(np.argmax(clean)) == delay and abs(float(clean.max()) / shape.energy - 1) < 1e-9, "Sin ruido el máximo cae justo en el eco y vale E", num(round(shape.energy, 4)))]
    return out


__all__ = ["EXAMPLES", "FIELDS", "study"]
