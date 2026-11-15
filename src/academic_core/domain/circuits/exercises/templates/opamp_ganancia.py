# SPDX-License-Identifier: MIT
"""Plantilla ``opamp-ganancia``: ganancia y rango de salida de un amplificador con A.O. (§15.3).

Topologías: inversora (G = −Rf/Rin) y no inversora (G = 1 + Rf/Rg). Desde el
nivel 3 la entrada es tal que el A.O. **satura** y la respuesta es ±V_sat, con
la pregunta «¿satura?». Segundo camino: el MNA exacto con una fuente
controlada de ganancia 1e9 como A.O. casi ideal (error relativo ~1e-8, se
compara a 1e-6).
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.exercises.templates import (
    Plantilla, dec, e12, registra, texto,
)

VSAT = Fraction(12)


def _genera(rng, nivel, trampas):
    inv = rng.random() < 0.5
    r1 = e12(rng, 2, 3)
    rf = e12(rng, 3, 4)
    g = -rf / r1 if inv else 1 + rf / r1
    sat = nivel >= 3 and rng.random() < 0.6
    for _ in range(100):
        vin = Fraction(rng.randint(-40, 40), 100) * (4 if sat else 1)
        if vin != 0 and (abs(g * vin) > VSAT) == sat and (abs(abs(g * vin) - VSAT) > 1 or not sat):
            break
    else:                                                       # pragma: no cover
        vin, sat = Fraction(1, 10), False
        if abs(g * vin) > VSAT:
            vin = VSAT / abs(g) / 4
    datos = {"R1": texto(r1, "ohm"), "Rf": texto(rf, "ohm"), "Vin": texto(vin, "V"),
             "Vsat": texto(VSAT, "V")}
    formula_g = "G = -Rf/R1" if inv else "G = 1+Rf/R1"
    objetivos = [{"id": "g", "magnitud": "G", "unidad": "1", "puntos": 4, "formula": formula_g,
                  "tipo_magnitud": "dc", "signo_libre": False,
                  "pista": "Inversora: −Rf/R1. No inversora: 1 + Rf/R1."}]
    verdad = bool(sat)
    objetivos.append({"id": "sat", "tipo": "verdadero-falso-justificado", "puntos": 3,
                      "afirmacion": "El amplificador satura con esta entrada.", "verdadera": verdad,
                      "razones": {"a": "|G·Vin| supera la tensión de saturación",
                                  "b": "|G·Vin| no supera la tensión de saturación",
                                  "c": "un A.O. real nunca satura",
                                  "d": "la saturación solo depende de Rf"},
                      "validas": ["a"] if verdad else ["b"]})
    if sat:
        vo = VSAT if g * vin > 0 else -VSAT
        objetivos.append({"id": "vo", "magnitud": "Vo", "unidad": "V", "puntos": 3,
                          "esperado": texto(vo, "V"), "tipo_magnitud": "dc",
                          "pista": "A la salida solo llega ±Vsat, con el signo de G·Vin."})
    else:
        objetivos.append({"id": "vo", "magnitud": "Vo", "unidad": "V", "puntos": 3,
                          "formula": "Vo = G*Vin", "arrastre": True})
    return {"enunciado": "Amplificador con A.O. ideal alimentado a ±Vsat. Halla la ganancia, di si "
                         "satura y calcula la tensión de salida.",
            "datos": datos, "objetivos": objetivos, "arrastre": True,
            "solucion": {"inv": inv, "sat": sat}, "dificultad": nivel, "bloque": "CI-AN-OA"}


def _verifica(ej, crudo):
    inv = crudo["solucion"]["inv"]
    d = {k: Fraction(q.to_base()) for k, q in ej.datos.items()}
    if inv:
        t = (f"t\nV1 IN 0 {dec(d['Vin'])}\nR1 IN M {dec(d['R1'])}\nR2 M OUT {dec(d['Rf'])}\n"
             "E1 OUT 0 0 M 1000000000\n")
    else:
        t = (f"t\nV1 IN 0 {dec(d['Vin'])}\nR1 M 0 {dec(d['R1'])}\nR2 M OUT {dec(d['Rf'])}\n"
             "E1 OUT 0 IN M 1000000000\n")
    vo_motor = resolver_dc(parse_spice(t)[0]).solucion.tensiones["OUT"]
    g_ref = Fraction(ej.objetivo("g").referencia)
    assert abs(g_ref * d["Vin"] - vo_motor) <= Fraction(1, 10 ** 6) * abs(vo_motor) + Fraction(1, 10 ** 9), \
        f"G·Vin = {float(g_ref * d['Vin'])}, MNA {float(vo_motor)}"
    sat = abs(vo_motor) > d["Vsat"]
    assert ej.objetivo("sat").verdadera == sat, "¿satura?"
    vo = Fraction(ej.objetivo("vo").referencia)
    esperado = (d["Vsat"] if vo_motor > 0 else -d["Vsat"]) if sat else vo_motor
    assert abs(vo - esperado) <= Fraction(1, 10 ** 6) * abs(esperado) + Fraction(1, 10 ** 9), "Vo"


registra(Plantilla("opamp-ganancia", 1, (), _genera, _verifica,
                   "inversora/no inversora y, desde el nivel 3, entrada que satura"))
