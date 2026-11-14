# SPDX-License-Identifier: MIT
"""Plantilla ``thevenin-n-nodos``: V_th, R_th y P_max de una escalera (§15.3).

Escalera de ``n`` secciones (R serie + R paralelo a tierra) alimentada por una
fuente; el puerto es el último nudo. El nivel da ``n`` (1 a 5 secciones,
es decir, de 1 a 5 nudos). La clave encadena el equivalente sección a sección
(con arrastre). Segundo camino: el MNA exacto del laboratorio, con V_th como
tensión en abierto y R_th con la fuente apagada y 1 A inyectada en el puerto.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.exercises.templates import (
    Plantilla, cerca, dec, e12, registra, texto,
)


def _genera(rng, nivel, trampas):
    n = nivel
    datos = {"Vs": texto(Fraction(rng.choice([5, 9, 12, 24])), "V")}
    objetivos = []
    for j in range(1, n + 1):
        datos[f"Rs{j}"] = texto(e12(rng, 2, 3), "ohm")
        datos[f"Rp{j}"] = texto(e12(rng, 2, 3), "ohm")
        prev_v, prev_r = ("Vs", "0 * Rs1") if j == 1 else (f"Vt{j - 1}", f"Rt{j - 1}")
        if j == 1:
            fv = f"Vt1 = Vs*Rp1/(Rs1+Rp1)"
            fr = f"Rt1 = Rs1*Rp1/(Rs1+Rp1)"
        else:
            fv = f"Vt{j} = Vt{j - 1}*Rp{j}/(Rt{j - 1}+Rs{j}+Rp{j})"
            fr = f"Rt{j} = (Rt{j - 1}+Rs{j})*Rp{j}/(Rt{j - 1}+Rs{j}+Rp{j})"
        ultimo = j == n
        objetivos.append({"id": f"vt{j}", "magnitud": f"Vt{j}", "unidad": "V",
                          "puntos": 3 if ultimo else 1, "formula": fv, "arrastre": True,
                          "pista": "Divisor con la resistencia equivalente vista desde el nudo."})
        objetivos.append({"id": f"rt{j}", "magnitud": f"Rt{j}", "unidad": "ohm",
                          "puntos": 3 if ultimo else 1, "formula": fr, "arrastre": True,
                          "pista": "Apaga la fuente y reduce serie/paralelo desde el puerto."})
    objetivos.append({"id": "pmax", "magnitud": "Pmax", "unidad": "mW", "puntos": 3, "arrastre": True,
                      "formula": f"Pmax = Vt{n}*Vt{n}/(4*Rt{n})",
                      "pista": "Máxima transferencia: R_L = R_th, P = V_th²/(4R_th)."})
    return {"enunciado": f"Escalera de {n} sección(es) R serie–R paralelo alimentada por Vs. Halla "
                         "el equivalente Thevenin en el último nudo y la potencia máxima transferible.",
            "datos": datos, "objetivos": objetivos, "arrastre": True, "dificultad": nivel,
            "bloque": "CI-FE-THEV"}


def _verifica(ej, crudo):
    d = {k: Fraction(q.to_base()) for k, q in ej.datos.items()}
    n = sum(1 for k in d if k.startswith("Rs"))

    def red(vs, extra=""):
        t = f"t\nV1 N0 0 {dec(vs)}\n"
        prev = "N0"
        for j in range(1, n + 1):
            t += f"R{2 * j - 1} {prev} N{j} {dec(d[f'Rs{j}'])}\nR{2 * j} N{j} 0 {dec(d[f'Rp{j}'])}\n"
            prev = f"N{j}"
        return t + extra
    abierto = resolver_dc(parse_spice(red(d["Vs"]))[0]).solucion.tensiones[f"N{n}"]
    inyectado = resolver_dc(parse_spice(red(Fraction(0), f"I1 0 N{n} 1\n"))[0]).solucion.tensiones[f"N{n}"]
    assert cerca(ej.objetivo(f"vt{n}").referencia, abierto), f"Vth: clave y MNA {float(abierto)}"
    assert cerca(ej.objetivo(f"rt{n}").referencia, inyectado), f"Rth: clave y MNA {float(inyectado)}"
    pmax = abierto * abierto / (4 * inyectado)
    assert cerca(ej.objetivo("pmax").referencia, pmax), "Pmax"


registra(Plantilla("thevenin-n-nodos", 1, (), _genera, _verifica,
                   "número de secciones de la escalera (1 a 5, un nudo por sección)"))
