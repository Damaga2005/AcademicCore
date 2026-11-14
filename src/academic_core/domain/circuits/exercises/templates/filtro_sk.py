# SPDX-License-Identifier: MIT
"""Plantilla ``filtro-sk``: paso bajo Sallen-Key de ganancia unidad (§15.3).

Con R1 = R2 = R: f_c = 1/(2π·R·√(C1·C2)) y Q = ½·√(C1/C2). Hacia atrás: se
elige Q entre {1/2, 1/√2 (Butterworth), 1, 2} → C1/C2 = 4Q² ∈ {1, 2, 4, 16}, C2
en E12, y R se lleva a E12 desde la f_c objetivo; todo lo pedido se calcula con
los valores ya normalizados. Se pide f_c, Q, |H(f_c)| en dB (= 20·log10 Q) y
si el filtro tiene pico de resonancia (Q > 1/√2). Segundo camino, en ``cmath``:
H(jω) = 1/(1 − ω²R²C1C2 + jω·2R·C2) se evalúa en ω = 2π·f_c de la clave: la fase
debe ser −90° y el módulo Q; el máximo de |H| en una rejilla fina confirma el pico.
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import (
    Plantilla, a_e12, e12, registra, texto,
)

QS = {1: [1], 2: [1, 2], 3: ["B", 1, 2], 4: ["B", 1, 2, Fraction(1, 2)], 5: ["B", 1, 2, Fraction(1, 2)]}
RATIO = {Fraction(1, 2): 1, "B": 2, 1: 4, 2: 16}


def _genera(rng, nivel, trampas):
    q = rng.choice(QS[nivel])
    ratio = RATIO[q]
    c2 = e12(rng, -9, -8)                         # 10 nF … 820 nF? m·1e-9 … m·1e-8
    c1 = c2 * ratio
    fc_obj = Fraction(rng.choice([100, 200, 500, 1000, 2000, 5000, 10000]))
    r = a_e12(1 / (2 * Fraction(math.pi).limit_denominator(10 ** 9) * fc_obj
                   * Fraction(math.sqrt(float(c1 * c2))).limit_denominator(10 ** 15)))
    datos = {"R": texto(r, "ohm"), "C1": texto(c1, "F"), "C2": texto(c2, "F")}
    pico = ratio > 2
    return {"enunciado": "Filtro paso bajo Sallen-Key de ganancia unidad con R1 = R2 = R. Calcula "
                         "la frecuencia de corte f_c = ω0/2π, el factor de calidad Q, el módulo en "
                         "f_c en dB y decide si hay pico de resonancia.",
            "datos": datos,
            "objetivos": [
                {"id": "fc", "magnitud": "fc", "unidad": "Hz", "puntos": 3,
                 "formula": "fc = 1/(2*pi*R*sqrt(C1*C2))", "pista": "ω0² = 1/(R²C1C2)."},
                {"id": "q", "magnitud": "Q", "unidad": "1", "puntos": 3,
                 "formula": "Q = 0.5*sqrt(C1/C2)", "pista": "Q = ½·√(C1/C2) con R1 = R2."},
                {"id": "hfc", "magnitud": "Hfc", "unidad": "dB", "puntos": 2, "arrastre": True,
                 "formula": "Hfc = 20*log10(Q)", "tipo_magnitud": "db",
                 "pista": "En ω0 el módulo es Q."},
                {"id": "pico", "tipo": "verdadero-falso-justificado", "puntos": 2,
                 "afirmacion": "La respuesta presenta un pico de resonancia.", "verdadera": pico,
                 "razones": {"a": "Q > 1/√2: el módulo supera 0 dB antes de caer",
                             "b": "Q ≤ 1/√2: la respuesta es monótona decreciente",
                             "c": "un filtro de segundo orden siempre tiene pico",
                             "d": "el pico depende solo de f_c"},
                 "validas": ["a"] if pico else ["b"]}],
            "arrastre": True, "dificultad": nivel, "bloque": "CI-AN-SK"}


def _h(w, r, c1, c2):
    return 1 / (1 - w * w * r * r * c1 * c2 + 1j * w * 2 * r * c2)


def _verifica(ej, crudo):
    r, c1, c2 = (float(ej.datos[k].to_base()) for k in ("R", "C1", "C2"))
    fc = float(ej.objetivo("fc").referencia)
    h = _h(2 * math.pi * fc, r, c1, c2)
    q = float(ej.objetivo("q").referencia)
    assert abs(abs(h) - q) <= 1e-9 * q, f"|H(fc)| = {abs(h)}, Q de la clave {q}"
    assert abs(math.degrees(cmath.phase(h)) + 90) <= 1e-7, f"fase en fc = {math.degrees(cmath.phase(h))}"
    db = float(ej.objetivo("hfc").referencia)
    assert abs(20 * math.log10(abs(h)) - db) <= 1e-9 * max(1, abs(db)), "Hfc en dB"
    maximo = max(abs(_h(2 * math.pi * fc * 10 ** (k / 400), r, c1, c2)) for k in range(-800, 401))
    pico = maximo > 1 + 1e-6
    assert ej.objetivo("pico").verdadera == pico, f"pico en la rejilla: máx |H| = {maximo}"


registra(Plantilla("filtro-sk", 1, (), _genera, _verifica,
                   "Q (1 en el nivel 1; ½, 1/√2, 1 y 2 en el 4) con f_c de 100 Hz a 10 kHz"))
