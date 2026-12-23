# SPDX-License-Identifier: MIT
"""Códigos de línea: la forma de onda de unos bits, su espectro y para qué canal vale cada código."""

from __future__ import annotations

import numpy as np

from academic_core.application.comms_report import Figure, Line, Study, bad, check, guarded, need, num, row, si, tile
from academic_core.domain.signals import line_codes as L

FIELDS = ("code", "bits", "rb", "a")
#: id, nombre y los campos, en el orden de ``FIELDS``.
EXAMPLES = (("ami", "AMI", "ami", "1011 0011 1", "2048000", "1"), ("hdb3", "HDB3 con ceros", "hdb3", "1 0000 11 0000 0000 1", "2048000", "1"), ("ether", "Manchester", "manchester", "1011 0010", "10000000", "0,85"), ("clock", "RZ y su reloj", "rz_unipolar", "1101 0110", "1000", "5"))
_WHY = {"nrz_unipolar": "Lo más simple, pero gasta la mitad de la potencia en continua y no pasa por un transformador.", "nrz_polar": "El que mejor aguanta el ruido por potencia, pero con mucha energía cerca de f = 0 y sin reloj en rachas iguales.",
        "nrzi": "Como el polar, y además da igual invertir los dos hilos: lo que cuenta es el cambio.", "rz_unipolar": "Deja una raya en Rb de la que se saca el reloj, a cambio del doble de banda.", "rz_polar": "Todos los bits tienen un cambio a mitad: el reloj sale rectificando.",
        "ami": "Sin continua y con la mitad de banda que Manchester. Detecta un error suelto, porque rompe la alternancia, pero pierde el reloj con muchos ceros.", "ami_rz": "Sin continua y con el primer nulo en Rb, y el reloj se saca rectificando. También se pierde con muchos ceros.",
        "hdb3": "AMI que nunca deja pasar más de tres ceros: por eso se usa en las líneas de 2 Mb/s.", "manchester": "Un cambio en cada bit y sin continua, a cambio del doble de banda.", "manchester_diff": "Como Manchester, y además da igual invertir los hilos."}
_NULL = {"nrz_unipolar": 1, "nrz_polar": 1, "nrzi": 1, "ami": 1, "ami_rz": 1, "hdb3": 1}


def _bits(text: str) -> list[int]:
    clean = "".join(text.split())
    if not clean:
        raise bad("Faltan los bits")
    if set(clean) - {"0", "1"}:
        raise bad("Los bits son ceros y unos")
    if len(clean) > 64:
        raise bad("Como mucho, 64 bits")
    return [int(c) for c in clean]


def _signs(levels: np.ndarray) -> str:
    return " ".join({0.0: "0", 1.0: "+", -1.0: "−"}[float(v)] for v in levels)


def square(v: float) -> str:
    """En V² y sin prefijo: «mV²» se puede leer de dos maneras."""
    return f"{num(v)} V²"


@guarded
def study(code: str, bits: str, rb: str, a: str) -> Study:
    names = dict(L.CODES)
    if code not in names:
        raise bad("No conozco ese código de línea")
    b, rate, A = _bits(bits), need(rb, "Rb", 1e-3), need(a, "A", 1e-9, 1e9)
    levels = L.halves(b, code)
    out = Study(table_title="Todos los códigos, con bits al azar", heads=["Código", "Media", "Potencia", "Primer nulo", "Reloj", "Se puede invertir"])
    f = np.linspace(0, 3, 601)
    s = L.spectrum(code, f)
    rng = np.random.default_rng(11).integers(0, 2, 40000)
    for i, (key, name) in enumerate(L.CODES):
        wave = L.halves(rng, key)
        still = L.longest_still(L.halves([1] + [0] * 24 + [1], key)), L.longest_still(L.halves([1] * 24, key))
        ray = any(n == 1 for n, _w in L.spectrum(key, np.array([0.0, 1.0])).lines)
        clock = "raya en Rb" if ray else "falla con ceros o unos" if min(still) > 5 else "falla con ceros" if still[0] > 5 else "falla con unos" if still[1] > 5 else "siempre hay cambios"
        mean = A / 2 if key == "nrz_unipolar" else A / 4 if key == "rz_unipolar" else 0.0
        power = float(np.mean(wave ** 2))
        out.table.append([name, si(mean, "V"), f"{num(round(power, 2))} A²", si(_NULL.get(key, 2) * rate, "Hz"), clock, "sí" if key in ("nrzi", "manchester_diff", "ami", "ami_rz", "hdb3") else "no"])
        out.picks.append(key)
        if key == code:
            out.now, chosen = i, power
    null = _NULL.get(code, 2) * rate
    weight = sum(w for _f, w in s.lines)
    out.kpi = [tile("Tiempo de bit", si(1 / rate, "s"), "1/Rb"), tile("Primer nulo", si(null, "Hz"), "Rb" if null == rate else "2·Rb"), tile("Con estos bits, media", si(A * float(levels.mean()), "V")),
               tile("Potencia", square(A * A * float(np.mean(levels ** 2))), f"al azar, {square(A * A * chosen)}")]
    out.steps = [row(names[code], _WHY[code]), row("Niveles", _signs(levels[::2]) if np.array_equal(levels[::2], levels[1::2]) else "Cada bit, en dos mitades: " + " · ".join(_signs(levels[i:i + 2]) for i in range(0, len(levels), 2)))]
    if code == "hdb3":
        plain = L.hdb3(b)
        swaps = [i for i in range(3, len(b)) if plain[i] and not b[i]]
        text = "No hay cuatro ceros seguidos: queda igual que AMI." if not swaps else "Cada cuatro ceros se cambian por 000V si desde la última violación ha habido un número impar de pulsos, y por B00V si ha sido par."
        out.steps.append(row("Ceros cambiados", text + (" Violaciones en los bits " + ", ".join(str(i + 1) for i in swaps if i not in {s - 3 for s in swaps if plain[s - 3] and not b[s - 3]}) + "." if swaps else "")))
        out.steps.append(row("Convenio", "Se parte de que antes no ha habido ninguna violación y de que el primer pulso es positivo. El espectro de HDB3 es una estimación con 96 000 bits."))
    elif code in ("ami", "ami_rz"):
        out.steps.append(row("Convenio", "El primer pulso se toma positivo."))
    elif code in ("nrzi", "manchester_diff"):
        out.steps.append(row("Convenio", "Se parte de −A: con +A sale todo invertido, y se lee igual."))
    elif code == "manchester":
        out.steps.append(row("Convenio", "El 1 sube a mitad de bit y el 0 baja (IEEE 802.3). Hay libros con el convenio contrario."))
    formula = {"nrz_unipolar": "A²T/4·sinc²(fT) + A²/4·δ(f)", "nrz_polar": "A²T·sinc²(fT)", "nrzi": "A²T·sinc²(fT)", "rz_unipolar": "A²T/16·sinc²(fT/2) + A²/16·Σ sinc²(n/2)·δ(f − n/T)", "rz_polar": "A²T/4·sinc²(fT/2)", "ami": "A²T·sinc²(fT)·sen²(πfT)",
               "ami_rz": "A²T/4·sinc²(fT/2)·sen²(πfT)", "manchester": "A²T·sinc²(fT/2)·sen²(πfT/2)", "manchester_diff": "A²T·sinc²(fT/2)·sen²(πfT/2)"}.get(code)
    if formula:
        out.steps.append(row("Espectro con bits al azar", f"S(f) = {formula}, con T = 1/Rb"))
    if weight:
        out.steps.append(row("Rayas", f"Llevan {num(100 * weight / chosen)} % de la potencia hasta 3·Rb: " + ", ".join(f"{si(n * rate, 'Hz')} ({square(w * A * A)})" for n, w in s.lines if w > 1e-9)))
    t = np.arange(len(levels) + 1) / 2
    out.figures = [Figure("Forma de onda", [Line("v(t)", "wave", np.repeat(t, 2)[1:-1].tolist(), np.repeat(A * levels, 2).tolist())], "bits", "V", limits=(-1.25 * A, 1.25 * A) if levels.min() < 0 or code not in ("nrz_unipolar", "rz_unipolar") else (-0.25 * A, 1.25 * A), span=(0, -(-len(b) // 4) * 4)),
                   Figure("Densidad espectral con bits al azar", [Line("S(f)", "wave", (f * rate).tolist(), s.density.tolist())], "f", unit="Hz", note=f"A los dos lados de f = 0 y en unidades de A²/Rb = {num(A * A / rate)} V²/Hz." + (" Las rayas no se dibujan: están en los pasos." if weight else ""))]
    away = np.linspace(0.07, 2.93, 60)
    away = away[np.abs(away - np.round(away)) > 0.06]
    if s.exact:
        gap = float(np.max(np.abs(L.spectrum(code, away).density - L._estimated(code, away, seed=23))))
        out.checks.append(check(gap < 0.08 * max(1.0, float(s.density.max())), "La fórmula coincide con el espectro medido de 96 000 bits", f"Diferencia máxima {num(gap)} sobre {num(float(s.density.max()))}, en unidades de A²/Rb"))
    else:
        out.checks.append(check(L.undo_hdb3(L.hdb3(b)) == b, "Deshaciendo los cambios salen los mismos bits", f"{len(b)} bits"))
    return out


__all__ = ["EXAMPLES", "FIELDS", "study"]
