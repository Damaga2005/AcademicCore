# SPDX-License-Identifier: MIT
"""Plantilla ``divisor-cargado``: V_out sin y con carga y el error de carga (§15.3).

Hacia atrás: se elige la relación R2/(R1+R2) y se buscan R1 y R2 en E12. El
nivel sube el rango de décadas, la relación y lo fuerte que es la carga
(R_L/R2 de 10 a 0,2). Segundo camino: el MNA exacto del laboratorio (`Fraction`).
Trampa ``unidad-mA``: se pide además la corriente de la fuente en mA.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.exercises.templates import (
    Plantilla, a_e12, cerca, dec, e12, registra, texto,
)

RELACIONES = {1: [Fraction(1, 2)], 2: [Fraction(1, 2), Fraction(1, 3)],
              3: [Fraction(1, 3), Fraction(2, 3), Fraction(1, 4)],
              4: [Fraction(1, 4), Fraction(3, 4), Fraction(2, 5)],
              5: [Fraction(1, 5), Fraction(4, 5), Fraction(3, 8)]}
CARGAS = {1: [Fraction(10), Fraction(5)], 2: [Fraction(3), Fraction(2)],
          3: [Fraction(1), Fraction(2)], 4: [Fraction(1), Fraction(1, 2)],
          5: [Fraction(1, 2), Fraction(1, 5)]}
TENSIONES = {1: [5, 12], 2: [5, 9, 12], 3: [5, 9, 12, 24], 4: [3, 9, 15, 24], 5: [3, 5, 9, 15, 24, 48]}


def _genera(rng, nivel, trampas):
    r = rng.choice(RELACIONES[nivel])
    r2 = e12(rng, 1, 1 + (nivel + 1) // 2)
    r1 = a_e12(r2 * (1 - r) / r)
    rl = a_e12(r2 * rng.choice(CARGAS[nivel]))
    vs = Fraction(rng.choice(TENSIONES[nivel]))
    objetivos = [
        {"id": "vo0", "magnitud": "Vo0", "unidad": "V", "puntos": 2,
         "formula": "Vo0 = Vs*R2/(R1+R2)", "pista": "Divisor de tensión sin carga."},
        {"id": "rp", "magnitud": "Rp", "unidad": "ohm", "puntos": 2,
         "formula": "Rp = R2*RL/(R2+RL)", "pista": "R2 y R_L están en paralelo."},
        {"id": "vo", "magnitud": "Vo", "unidad": "V", "puntos": 3, "arrastre": True,
         "formula": "Vo = Vs*Rp/(R1+Rp)", "pista": "Divisor con Rp en lugar de R2."},
        {"id": "eps", "magnitud": "eps", "unidad": "1", "puntos": 3, "arrastre": True,
         "formula": "eps = (Vo0-Vo)/Vo0", "pista": "Error relativo de carga respecto a Vo0."},
    ]
    errores = [
        {"id": "ignora-carga", "objetivo": "vo", "formula": "x = Vs*R2/(R1+R2)",
         "mensaje": "has ignorado la carga: Vo con carga no es el del divisor en vacío"},
        {"id": "carga-en-serie", "objetivo": "vo", "formula": "x = Vs*(R2+RL)/(R1+R2+RL)",
         "mensaje": "has puesto R_L en serie con R2; está en paralelo"},
    ]
    if "unidad-mA" in trampas:
        objetivos.append({"id": "is", "magnitud": "Is", "unidad": "mA", "puntos": 2,
                          "formula": "Is = Vs/(R1+Rp)",
                          "pista": "Atención a la unidad: se pide en mA."})
    return {"enunciado": "Un divisor de tensión R1–R2 alimentado con Vs se carga con R_L en paralelo "
                         "con R2. Calcula Vo sin carga, la resistencia paralelo, Vo con carga y el "
                         "error relativo de carga.",
            "datos": {"Vs": texto(vs, "V"), "R1": texto(r1, "ohm"), "R2": texto(r2, "ohm"),
                      "RL": texto(rl, "ohm")},
            "objetivos": objetivos, "errores_tipicos": errores, "arrastre": True,
            "dificultad": nivel, "bloque": "CI-FE-DIV"}


def _verifica(ej, crudo):
    d = {k: Fraction(q.to_base()) for k, q in ej.datos.items()}
    con = (f"t\nV1 IN 0 {dec(d['Vs'])}\nR1 IN OUT {dec(d['R1'])}\n"
           f"R2 OUT 0 {dec(d['R2'])}\n")
    sin = parse_spice(con)[0]
    cargado = parse_spice(con + f"R3 OUT 0 {dec(d['RL'])}\n")[0]
    s0, s = resolver_dc(sin).solucion, resolver_dc(cargado).solucion
    vo, vo0 = s.tensiones["OUT"], s0.tensiones["OUT"]
    esperado = {"vo": vo, "vo0": vo0, "eps": (vo0 - vo) / vo0, "is": -s.corrientes["V1"]}
    for o in ej.objetivos:
        if o.id in esperado:
            assert cerca(o.referencia, esperado[o.id]), \
                f"{o.id}: clave {o.referencia}, MNA {float(esperado[o.id])}"
    rp = d["R2"] * d["RL"] / (d["R2"] + d["RL"])
    assert cerca(ej.objetivo("rp").referencia, rp), "Rp"


registra(Plantilla("divisor-cargado", 1, ("unidad-mA",), _genera, _verifica,
                   "décadas de R (1+(n+1)//2), relación R2/(R1+R2) y carga R_L/R2 de 10 a 0,2"))
