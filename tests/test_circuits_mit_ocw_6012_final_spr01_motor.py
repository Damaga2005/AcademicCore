# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 final primavera 2001 (``final_spr01_soln.pdf``) P3: el MOTOR (``solve_ac``) resuelve y se compara con lo impreso (regla 11).

Leido en imagen el 2026-11-16 (pag. 7-11 del PDF escaneado): P3, amplificador de corriente de dos etapas (Q1 base comun con Rs = 2,5 k, Q2 emisor comun, RL = 2,5 k,
IC = 1 mA, betaF = 100, VA = 50 V). Parametros impresos: gm = 40 mS, rpi = 2,5 k, ro = 50 k; Rin1 = 1/gm = 25 ohm; Rin2 = rpi = 2,5 k; Ai = Gmo2 Rin2 = 100 (con las
aproximaciones Rs >> Rin1, Rout1 >> Rin2, Rout2 >> RL).
El motor resuelve la red completa de pequena senal (rpi, ro y fuente gm vbe de cada transistor) con ``solve_ac``; los tres parametros son datos impresos.
Polaridad de la fuente de corriente: se fijo comprobando que la resistencia de entrada de Q1 sale POSITIVA (24,74 ohm = 1/(gm + 1/rpi + 1/ro)); el signo de Ai depende de la
orientacion de la fuente de prueba, se compara el modulo.
Resultado: Rin1 coincide (1,1 %), pero |Ai| exacto = 93,3 frente al 100 impreso (6,7 % menos: la aproximacion impresa ignora el reparto de corriente en rpi de Q1 y en Rs):
DISCREPANCIA, estricta.
Limites: P1 (grafica), P2 (aritmetica sin motor), P4 (tabla cualitativa) y P5 (CMOS complementario) NO pasan por el motor en este fichero.
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "P3 Rin1 = 25 ohm": ("1/gm = 25 ohm", "motor: solve_ac"),
    "P3(c) Ai = 100": ("Ai = Gmo2 Rin2 = 100", "DISCREPANCIA: el motor da 93,3 (la aproximacion impresa sobreestima un 6,7 %)"),
    "P2, P5": ("BiCMOS: 60 mW, RD < 6 k, 2,0-3 V; CMOS complementario", "NO SOPORTADO: sin motor en este fichero"),
    "P1, P4": ("graficas y tabla cualitativa", "NO SOPORTADO"),
}


def _red(rs=True, etapa2=True, colector_a_masa=False, rs_ohm="2.5 kohm"):
    c = Circuit("p3")
    c.add(Component("I1", "I", q("1 A"), {"+": "0", "-": "e1"}))
    if rs:
        c.add(Component("R1", "R", q(rs_ohm), {"1": "e1", "2": "0"}))
    c.add(Component("R2", "R", q("2.5 kohm"), {"1": "e1", "2": "0"}))           # rpi de Q1 (base a masa)
    c.add(Component("R3", "R", q("50 kohm"), {"1": "c1", "2": "e1"}))            # ro de Q1
    c.add(Component("G1", "G", q("40 mS"), {"+": "e1", "-": "c1"}, {"cp": "0", "cn": "e1"}))   # gm vbe1, vbe1 = -v(e1)
    if colector_a_masa:
        c.add(Component("R9", "R", q("0.001 ohm"), {"1": "c1", "2": "0"}))
    if etapa2:
        c.add(Component("R4", "R", q("2.5 kohm"), {"1": "c1", "2": "0"}))        # rpi de Q2
        c.add(Component("R5", "R", q("50 kohm"), {"1": "c2", "2": "0"}))         # ro de Q2
        c.add(Component("R6", "R", q("2.5 kohm"), {"1": "c2", "2": "0"}))        # RL
        c.add(Component("G2", "G", q("40 mS"), {"+": "0", "-": "c2"}, {"cp": "c1", "cn": "0"}))  # gm vbe2 de colector a masa
    return c


def _v(sol, nodo):
    v = sol.voltage_of(nodo)
    return complex(float(v.re), float(v.im))


def test_p3_resistencia_de_entrada_de_la_primera_etapa():
    sol = solve_ac(_red(rs=False, etapa2=False, colector_a_masa=True), "1 kHz")
    assert sol.status.name == "SOLVED", sol.diagnostics
    assert abs(_v(sol, "e1")) == pytest.approx(25.0, rel=0.02)                  # oficial: Rin1 = 1/gm = 25 ohm


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: la red completa da |Ai| = 93,3; el impreso (100) usa Rs >> Rin1, Rout1 >> Rin2, Rout2 >> RL")
def test_p3_ganancia_de_corriente_cargada():
    sol = solve_ac(_red(), "1 kHz")
    assert sol.status.name == "SOLVED", sol.diagnostics
    assert abs(_v(sol, "c2")) / 2500.0 == pytest.approx(100.0, rel=0.02)      # oficial: Ai = 100


def test_p3_contraejemplo_con_rs_pequena_la_aproximacion_impresa_falla():
    """No es dato oficial (contraejemplo propio): con Rs = 25 ohm (no >> Rin1) el motor reparte la corriente y |Ai| cae por debajo de 70."""
    sol = solve_ac(_red(rs_ohm="25 ohm"), "1 kHz")
    assert sol.status.name == "SOLVED", sol.diagnostics
    assert abs(_v(sol, "c2")) / 2500.0 < 70.0


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    di = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(di), len(ns)) == (1, 1, 2) and len(CATALOGO) == 4
