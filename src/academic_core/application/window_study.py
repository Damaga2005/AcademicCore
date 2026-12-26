# SPDX-License-Identifier: MIT
"""Qué ventana conviene para ver dos tonos: resolución, lóbulos laterales, error de amplitud y ruido, medidos en cada una."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, signed, tile, whole
from academic_core.domain.signals import window_measure as W

FIELDS = ("window", "size", "fm", "f1", "f2", "below", "beta")
EXAMPLES = (("weak", "Un tono débil al lado", "blackman", "256", "8000", "1000", "1250", "60", ""), ("near", "Dos tonos muy juntos", "rect", "256", "8000", "1000", "1045", "0", ""), ("amp", "Medir la amplitud", "flattop", "512", "48000", "1000", "3000", "20", ""))


def _floored(size: np.ndarray) -> np.ndarray:
    return np.clip(20 * np.log10(np.maximum(size, 1e-12)), -120, 0)


@guarded
def study(window: str, size: str, fm: str, f1: str, f2: str, below: str, beta: str) -> Study:
    names = dict(W.WINDOWS)
    if window not in names:
        raise bad("No conozco esa ventana")
    L, rate = whole(size, "La longitud L", 8, 4096), need(fm, "fm", 1e-3)
    fa, fb = need(f1, "f1", 1e-6, rate / 2), need(f2, "f2", 1e-6, rate / 2)
    down = signed(below, "Lo que baja el segundo", 0, 120)
    down = 0.0 if down is None else down
    b = need(beta, "β", 0, 30) if beta.strip() else 6.0
    if fa == fb:
        raise bad("Las dos frecuencias son iguales")
    bin_ = rate / L
    apart = abs(fb - fa) / bin_
    amp = 10 ** (-down / 20)
    out = Study(table_title="Con cada ventana", heads=["Ventana", "¿Se ven los dos?", "Primer nulo", "Ancho a −3 dB", "Lóbulo lateral", "Error máximo", "Ruido"])
    shapes, pairs = {}, {}
    for i, (key, name) in enumerate(W.WINDOWS):
        w = W.window(key, L, b)
        s, (pair, _F, _X) = W.measure(w), W.two_tones(w, fa / rate, fb / rate, 1.0, amp)
        shapes[key], pairs[key] = s, pair
        out.table.append([name + (f", β = {num(b)}" if key == "kaiser" else ""), "sí" if pair.seen else "no", si(s.null * bin_, "Hz"), si(s.half * bin_, "Hz"), db(-s.side), db(-s.scallop), f"{num(round(s.noise, 2))} bin{'s' * (s.noise > 1.001)}"])
        out.picks.append(key)
        if key == window:
            out.now = i
    s, pair = shapes[window], pairs[window]
    w = W.window(window, L, b)
    _p, F, X = W.two_tones(w, fa / rate, fb / rate, 1.0, amp)
    good = [names[k] for k, p in pairs.items() if p.seen]
    out.kpi = [tile("¿Se ven los dos?", "Sí" if pair.seen else "No", f"están a {num(round(apart, 2))} bins"), tile("Un bin", si(bin_, "Hz"), "fm/L"), tile("Primer nulo", si(s.null * bin_, "Hz"), f"a {num(round(s.null, 2))} bins del pico"), tile("Lóbulo lateral", db(-s.side), "el más alto")]
    out.steps = [row("Separación", f"|f2 − f1|·L/fm = {num(abs(fb - fa))}·{L}/{num(rate)} = {num(round(apart, 2))} bins"),
                 row("Dos límites", f"Si los tonos se parecen, manda la anchura: hacen falta unos {num(round(s.half, 2))} bins, el ancho a −3 dB, y para verlos limpios {num(round(2 * s.null, 2))}. Si uno es mucho menor, mandan los lóbulos laterales: con {names[window]} todo lo que baje de {db(-s.side)} puede quedar tapado"),
                 row("Amplitud", f"Entre dos bins de la DFT, un tono se lee hasta {db(s.scallop)} más bajo. Rellenar con ceros lo arregla, pero no mejora la resolución"),
                 row("Ruido", f"Cada bin recoge el ruido de {num(round(s.noise, 2))} bin{'s' * (s.noise > 1.001)}, {db(10 * math.log10(s.noise))} más que el de la rectangular"), row("Ganancia", f"Σw/L = {num(round(s.gain, 4))}: por eso se divide entre Σw y no entre L")]
    if pair.seen:
        out.steps.append(row("Lo que se lee", f"El primero sale {db(pair.error[0])} de lo que vale, y el segundo {db(pair.error[1])}, porque los lóbulos de uno se suman al otro"))
    elif good:
        out.notes.append(f"Con esta ventana no se distinguen. Sí con: {', '.join(good)}.")
    else:
        for more in (2 * L, 4 * L, 8 * L, 16 * L, 32 * L):
            if more > 2 ** 15:
                break
            seen = [n for k, n in W.WINDOWS if W.two_tones(W.window(k, more, b), fa / rate, fb / rate, 1.0, amp, 8)[0].seen]
            if seen:
                out.notes.append(f"Con {L} muestras no los separa ninguna ventana. Con {more}, sí: {', '.join(seen)}.")
                break
        else:
            out.notes.append("No los separa ninguna ventana, ni con 32 veces más muestras.")
    mid, reach = (fa + fb) / 2, max(abs(fb - fa) * 1.5, 12 * bin_)
    lo, hi = max(0.0, mid - reach), min(rate / 2, mid + reach)
    keep = (F * rate >= lo) & (F * rate <= hi)
    floor = -20.0 * math.ceil((max(down, 40) + 40) / 20)
    y = np.maximum(20 * np.log10(np.maximum(X, 1e-12)), floor)
    marks = [Line("Los tonos", "stems", [fa, fb], [0.0, -down])]
    bins = np.linspace(0, min(12, L / 2), 1201)
    n = np.arange(L)
    out.figures = [Figure("Los dos tonos", [Line(names[window], "wave", (F[keep] * rate).tolist(), y[keep].tolist()), Line("Los tonos", "points", marks[0].x, marks[0].y)], "f", "dB", unit="Hz", limits=(floor, 10.0), span=(lo, hi)),
                   Figure("La ventana", [Line("w[n]", "wave", n.tolist(), (w if w.min() < -0.01 else np.maximum(w, 0)).tolist())], "n", limits=(-0.2, 1.2) if w.min() < -0.01 else (0.0, 1.2)),
                   Figure("Su espectro", [Line(names[window], "wave", bins.tolist(), _floored(W.response(w, bins)).tolist())] + ([] if window == "rect" else [Line("Rectangular", "other0", bins.tolist(), _floored(W.response(np.ones(L), bins)).tolist())]), "bins desde el pico", "dB", limits=(-120.0, 0.0))]
    k = np.arange(L)
    energy = float(np.sum(np.abs(np.fft.fft(w)) ** 2)) / L
    near = float(np.max(W.response(w, np.linspace(s.null, min(s.null + 12, L / 2), 4000)))) if s.null < L / 2 else 0.0
    out.checks = [check(abs(energy / float(np.sum(w ** 2)) - 1) < 1e-9, "La energía de la ventana es la de su transformada", num(energy)), check(np.allclose(w[k], w[::-1]), "La ventana es simétrica", f"{L} muestras"), check(-20 * math.log10(max(near, 1e-15)) >= s.side - 0.1, "Ningún lóbulo cercano pasa del más alto que se ha medido", db(-s.side))]
    return out


__all__ = ["EXAMPLES", "FIELDS", "study"]
