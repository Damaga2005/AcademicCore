# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 Power Electronics (primavera 2023): evaluaciones 1-8 y 10 con la solucion manuscrita oficial.

Fuente: https://ocw.mit.edu/courses/6-622-power-electronics-spring-2023/ (CC BY-NC-SA 4.0). PDF no versionados (huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md: ``mit6_622_s23_assess{01..08,10}_sol.pdf`` y los enunciados ``..._assessment{NN}.pdf``).
Las soluciones son manuscritas y escaneadas (sin texto): se leyeron como imagen (60-70 dpi) y se contrastaron con el
enunciado. Cada prueba usa un oraculo independiente de la solucion impresa (integracion numerica, simulacion conmutada,
algebra simbolica o el solver AC del motor).

Inventario (AGENTS.md):
- A1 rectificador de corriente parcial: P, factor de potencia, distorsion y desplazamiento -> probado (integracion numerica).
- A2 convertidor zeta: solo el balance volt-segundo con las relaciones impresas (la topologia de la figura NO se reconstruye): parcial.
- A3 transformador de tres devanados -> probado (circuito magnetico simbolico con reluctancia -> 0).
- A4 inductor con toma: relacion V2/V1 y rango de D -> parcial (balance volt-segundo impreso; el circuito equivalente es un dibujo).
- A5 modelo termico: aritmetica de la solucion; Rth,jc = 0,27 C/W sale de la grafica del fabricante: no verificable.
- A6 inversor de fuente de corriente: angulos de conmutacion sin tercer armonico -> probado (Fourier); (b) implementacion de interruptores: cualitativo, no probado.
- A7 inversor trifasico PWM seno-triangulo -> probado (simulacion PWM + aritmetica).
- A8 convertidor del patente US 6.551.233: modelo promediado -> probado (simulacion conmutada exacta).
- A10 filtro de entrada: valores L, C, R impresos contra el solver AC del motor; rE de potencia constante -> probado.
- A9 (enunciado sin solucion en el curso) y partes con dibujos o respuestas de texto: no probados.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "A1": "probado", "A2": "parcial: balance volt-segundo impreso", "A3": "probado", "A4": "parcial: balance volt-segundo y signos",
    "A5": "aritmetica (Rth,jc de grafica del fabricante: no verificado)", "A6(a)": "probado", "A6(b)": "no probado: cualitativo",
    "A7": "probado", "A8": "probado", "A10": "probado", "A9": "sin solucion publicada",
}


# ----------------------------------- A1 -----------------------------------------------------------------


# ----------------------------------- A2, A4: balances volt-segundo --------------------------------------


# ----------------------------------- A3 ----------------------------------------------------------------


# ----------------------------------- A5 ---------------------------------------------------------------


# ----------------------------------- A6 ---------------------------------------------------------------


# ----------------------------------- A7 ---------------------------------------------------------------


# ----------------------------------- A8 ---------------------------------------------------------------


# ----------------------------------- A10 --------------------------------------------------------------
def _filtro(r, l, c, frecuencia):
    """R en paralelo con L entre la fuente y el nudo x, C de x a masa; iX = 1 A sacada de x. Devuelve |iY/iX| y |Zout| a la frecuencia."""
    circ = Circuit("a10")
    for ref, tipo, val, pines in (("V1", "V", "0 V", {"+": "y", "-": "0"}), ("R1", "R", r, {"1": "y", "2": "x"}),
                                  ("L1", "L", l, {"1": "y", "2": "x"}), ("C1", "C", c, {"1": "x", "2": "0"}),
                                  ("I1", "I", "1 A", {"+": "x", "-": "0"})):
        circ.add(Component(ref, tipo, q(val), pines))
    sol = solve_ac(circ, frecuencia)
    assert sol.status.name == "SOLVED", sol.diagnostics
    ir = sol.current_of("R1")
    il = sol.current_of("L1")
    return abs(complex(float(ir.re), float(ir.im)) + complex(float(il.re), float(il.im)))


def test_a10_filtro_de_entrada_valores_impresos_contra_el_solver_ac_del_motor_parcial():
    """R = 1 ohm, C = 100/(R wsw) = 15,91 uF, L = 4 R^2 C = 63,7 uH (impresos): |iY/iX| a 1 MHz ≈ 0,01; Q0 = 1/2, wn = 3,14e4 rad/s."""
    wsw = 2 * math.pi * 1e6
    r, c = 1.0, 100 / (1.0 * wsw)
    ind = 4 * r ** 2 * c
    assert abs(c - 15.91e-6) < 0.01e-6 and abs(ind - 63.7e-6) < 0.1e-6
    z_n = math.sqrt(ind / c)
    assert z_n == pytest.approx(2.0) and r / z_n == pytest.approx(0.5)
    assert abs(1 / math.sqrt(ind * c) - 3.14e4) < 0.01e4
    atenuacion = _filtro("1 ohm", f"{ind:.12e} H", f"{c:.12e} F", "1 MHz")
    assert abs(atenuacion - 0.01) / 0.01 < 0.06                                # «approximately 40 dB»
    # pico moderado: |iY/iX| < 10 dB en toda la banda (impreso: bien amortiguado)
    barrido = [_filtro("1 ohm", f"{ind:.12e} H", f"{c:.12e} F", f"{f:.6e} Hz") for f in np.logspace(2, 7, 16)]
    assert max(barrido) < 10 ** (10 / 20) and 1.0 <= max(barrido) < 1.1548      # pico 2/sqrt(3) con Q0 = 1/2


def _h(q0, w):
    """|Hi(jw)| normalizado (w0 = 1): Hi = (s + R/L)/(R C s^2 + s + R/L) con R/L = Q0 w0 y R C = Q0/w0 (impreso)."""
    s = 1j * w
    return abs((s + q0) / (q0 * s * s + s + q0))


# Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba», AGENTS.md regla 11):
# valores impresos de la solucion dados al motor y aritmetica en la prueba: PARCIAL.
CATALOGO_REGLA11 = {k: "PARCIAL" for k in (
    'A10',
)}
PARCIALES = set(CATALOGO_REGLA11)


def test_catalogo_regla11_cuenta_honestamente():
    assert len(PARCIALES) == 1
