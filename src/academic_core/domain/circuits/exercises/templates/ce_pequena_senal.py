# SPDX-License-Identifier: MIT
"""Plantilla ``ce-pequena-senal``: A_v, R_in y R_out de un emisor común (§15.3).

Modelo híbrido-π (g_m = I_C/V_T con V_T = 25 mV, r_π = β/g_m), sin r_o; R_E sin
desacoplo. Clave: A_v = −β·(R_C‖R_L)/(r_π + (1+β)·R_E), R_in = R_B‖(r_π+(1+β)R_E),
R_out = R_C. Segundo camino: el MNA exacto del laboratorio sobre la red
lineal equivalente (fuente controlada ``G`` con g_m, r_π, R_E, R_C, R_L), con
la ganancia en circuito abierto de prueba, R_in por tensión/corriente y R_out
con la fuente apagada e inyección de 1 A. Trampa ``rl-despreciada``: R_L = ∞ del
enunciado se escribe 1 MΩ (la ganancia debe usar el paralelo igualmente).
El nivel sube β, I_C y la importancia de R_E y R_L.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.exercises.templates import (
    Plantilla, cerca, dec, e12, registra, texto,
)

VT = Fraction(25, 1000)
ICS = {1: [1], 2: [1, 2], 3: [0.5, 1, 2], 4: [0.2, 1, 5], 5: [0.1, 0.5, 2, 10]}   # mA
BETAS = {1: [100], 2: [100, 150], 3: [100, 200], 4: [100, 200, 300], 5: [50, 150, 400]}


def _genera(rng, nivel, trampas):
    ic = Fraction(str(rng.choice(ICS[nivel]))) / 1000
    beta = Fraction(rng.choice(BETAS[nivel]))
    rc = e12(rng, 2, 3)
    re = e12(rng, 1, 2) if nivel >= 2 else Fraction(100)
    rb = e12(rng, 4, 4)
    rl = Fraction(10 ** 6) if "rl-despreciada" in trampas else e12(rng, 2, 3)
    datos = {"IC": texto(ic, "A"), "beta": str(int(beta)), "VT": "25 mV", "RC": texto(rc, "ohm"),
             "RE": texto(re, "ohm"), "RB": texto(rb, "ohm"), "RL": texto(rl, "ohm")}
    return {"enunciado": "Emisor común con R_E sin desacoplo, polarizado con corriente de colector IC. "
                         "Con el modelo híbrido-π (VT = 25 mV, sin r_o) halla g_m, r_π, la ganancia "
                         "de tensión, la resistencia de entrada (incluye R_B en paralelo) y la de salida.",
            "datos": datos,
            "objetivos": [
                {"id": "gm", "magnitud": "gm", "unidad": "mS", "puntos": 1, "formula": "gm = IC/VT"},
                {"id": "rpi", "magnitud": "rpi", "unidad": "kohm", "puntos": 1, "arrastre": True,
                 "formula": "rpi = beta/gm"},
                {"id": "av", "magnitud": "Av", "unidad": "1", "puntos": 4, "arrastre": True,
                 "formula": "Av = -beta*(RC*RL/(RC+RL))/(rpi+(1+beta)*RE)", "tipo_magnitud": "modelo",
                 "pista": "Av = −β·(RC‖RL)/(rπ + (1+β)·RE)."},
                {"id": "rin", "magnitud": "Rin", "unidad": "kohm", "puntos": 2, "arrastre": True,
                 "formula": "Rin = RB*(rpi+(1+beta)*RE)/(RB+rpi+(1+beta)*RE)", "tipo_magnitud": "modelo"},
                {"id": "rout", "magnitud": "Rout", "unidad": "ohm", "puntos": 2, "formula": "Rout = RC",
                 "tipo_magnitud": "modelo"}],
            "errores_tipicos": [
                {"id": "sin-rl", "objetivo": "av", "formula": "x = -beta*RC/(rpi+(1+beta)*RE)",
                 "mensaje": "has olvidado R_L en paralelo con R_C"},
                {"id": "sin-re", "objetivo": "av", "formula": "x = -gm*(RC*RL/(RC+RL))",
                 "mensaje": "has ignorado R_E (valdría con R_E desacoplada)"}],
            "arrastre": True, "dificultad": nivel, "bloque": "CI-AN-CE"}


def _verifica(ej, crudo):
    d = {k: Fraction(q.to_base()) for k, q in ej.datos.items() if k != "beta"}
    beta = Fraction(str(ej.datos["beta"].to_base()))
    gm = d["IC"] / d["VT"]
    rpi = beta / gm
    gmtxt = dec(gm)
    # R_in sin R_B y ganancia desde la base: fuente de 1 V en B, rπ de B a E, g_m·vπ de C a E,
    # R_E de E a tierra, R_C y R_L de C a tierra (v(C) = −g_m·vπ·(R_C‖R_L) con vπ = v(B) − v(E)).
    prueba = (f"t\nV1 B 0 1\nR2 B E {dec(rpi)}\nG1 C E B E {gmtxt}\nR3 E 0 {dec(d['RE'])}\n"
              f"R4 C 0 {dec(d['RC'])}\nR5 C 0 {dec(d['RL'])}\n")
    s2 = resolver_dc(parse_spice(prueba)[0]).solucion
    rin_sin_rb = 1 / (-s2.corrientes["V1"])
    assert cerca(ej.objetivo("av").referencia, s2.tensiones["C"] / s2.tensiones["B"]), \
        f"Av: clave {ej.objetivo('av').referencia}, MNA {float(s2.tensiones['C'])}"
    rin = rin_sin_rb * d["RB"] / (rin_sin_rb + d["RB"])
    assert cerca(ej.objetivo("rin").referencia, rin), f"Rin: clave {ej.objetivo('rin').referencia}, MNA {float(rin)}"
    # R_out con la fuente de entrada apagada e inyección de 1 A en C (G apagada: vπ = 0)
    out = (f"t\nV1 S 0 0\nR1 S B {dec(d['RB'])}\nR2 B E {dec(rpi)}\nG1 C E B E {gmtxt}\n"
           f"R3 E 0 {dec(d['RE'])}\nR4 C 0 {dec(d['RC'])}\nI1 0 C 1\n")
    s3 = resolver_dc(parse_spice(out)[0]).solucion
    assert cerca(ej.objetivo("rout").referencia, s3.tensiones["C"]), "Rout"


registra(Plantilla("ce-pequena-senal", 1, ("rl-despreciada",), _genera, _verifica,
                   "β (100 en el nivel 1; de 50 a 400 en el 5), I_C de 0,1 a 10 mA y R_E, R_L variables"))
