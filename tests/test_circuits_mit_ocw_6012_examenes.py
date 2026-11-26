# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 Microelectronic Devices and Circuits: examenes 1 y 2 de primavera 2008, 1 y 2 de otono 2009 y 2 de S06.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/ (CC BY-NC-SA 4.0).
Copias locales (no versionadas): ``Downloads/Circuits_Lab_Ejercicios/6-012-*2009/MIT6_012F09_{exam1_s08,exam2_s08,exam1,exam2,exam2_s06}_sol.pdf``.

Alcance y limites (AGENTS.md):
- Los examenes usan ni = 1e10 cm^-3, la regla de los 60 mV por decada y kT/q = 25 mV en algun apartado. Se comprueban las cifras
  IMPRESAS con esas constantes (aritmetica con oraculo propio, sin motor), salvo donde se indica «motor».
- Con motor: ``calc_mos_ps`` (gm; convenio del motor ID = K Vov^2, es decir K_motor = K_MIT/2), ``resolver_dc`` (equivalente
  lineal), ``calc_pn`` (Vbi con ni por defecto 1,5e10: DIFIERE ~0,03 V de 0,84 V; con ``ni=`` seleccionable da 0,833 V).
- NO examinado: apartados cualitativos (mayor/menor), dibujos de perfiles, parciales con figura, exam2 S06 P2 (figuras) y P3
  (xp = 10 nm no cuadra con NA = 1e15 cm^-3 en la extraccion: dato inconsistente, no usado), exam2 F09 P2 (dielectrico alto-k).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

QE = 1.6e-19
INVENTARIO = {
    "exam1 S08": "P1 a,b,c; P2 a,c; P3 a: probados (aritmetica)", "exam2 S08": "P2 a-e: probado (+ motor gm)",
    "exam1 F09": "P1 a,b,c,d; P2 a,c,d: probado (aritmetica)", "exam2 F09": "P1 a, c(iii): probado (+ motor)",
    "exam2 S06": "P3 a: aritmetica; P3 c-f y P2: no usado", "cualitativos": "no probado",
}


def phi(n, ni=1e10):                                                    # potencial de Fermi por la regla de los 60 mV
    return 0.06 * math.log10(n / ni)


# ---------------- Examen 1, primavera 2008 ----------------


# ---------------- Examen 2, primavera 2008, problema 2 (MOSFET) ----------------
VT, K, ID_SAT, VDSSAT = 1.0, 8e-4, 10e-3, 5.0                              # K_MIT = 0,8 mA/V2


def test_s08_e2_p2_a_b_tension_de_puerta_k_y_pendiente_en_el_origen():
    assert VDSSAT + VT == 6.0                                                # VGS = VDS,sat + VT = 6 V (impreso)
    k = 2 * ID_SAT / VDSSAT ** 2
    assert abs(k - K) < 1e-15 and abs(k * VDSSAT - 4e-3) < 1e-15            # K = 0,8 mA/V2; K VDS,sat = 4e-3 S
    # motor: gm en saturacion = 2 ID/Vov = K Vov = 4 mS (convenio del motor: K_motor = K/2)
    r = D.calc_mos_ps("10 mA", "0.4m", "1 V")
    assert abs(float(r.valor["gm"]) - 4e-3) < 1e-12 and abs(float(r.valor["Vov"]) - 5) < 1e-12
    assert r.sello.veredicto == "verificado"


# ---------------- Examen 1, otoño 2009 ----------------


def test_f09_e1_p2_a_potencial_de_union_y_contraste_con_el_motor():
    assert abs(phi(1e17) - 0.42) < 1e-12 and abs(2 * phi(1e17) - 0.84) < 1e-12   # impreso 0,84 V
    r = D.calc_pn("1e23", "1e23", "0 V", "1e-6")                                 # 1e17 cm-3 = 1e23 m-3
    dif = float(r.valor["Vbi"]) - 0.84
    assert -0.05 < dif < -0.02, dif                                              # el motor (ni = 1,5e10) da ~0,81 V: otra constante


# ---------------- Examen 2, otoño 2009 y primavera 2006 ----------------


def test_f09_e2_p1_c_ganancia_del_amplificador_con_resistencia_de_carga():
    """ID = 1e-7 (10 VGS + 1) VDS; Q: VGS = 1 V, VDS = 1,5 V. Impresos: ID = 1,65 uA, RL ~ 900 kohm, gm = 1,5 uS, go = 1,1 uS, Av ~ -0,7."""
    sp = pytest.importorskip("sympy")
    vgs, vds = sp.symbols("vgs vds")
    idf = sp.Rational(1, 10 ** 7) * (10 * vgs + 1) * vds
    q0 = {vgs: 1, vds: sp.Rational(3, 2)}
    i0, gm, go = (float(e.subs(q0)) for e in (idf, sp.diff(idf, vgs), sp.diff(idf, vds)))
    assert abs(i0 - 1.65e-6) < 1e-12 and abs(gm - 1.5e-6) < 1e-12 and abs(go - 1.1e-6) < 1e-12
    rl = 1.5 / i0
    assert abs(rl - 909090.9) < 1 and abs(rl - 9e5) / 9e5 < 0.02
    av = -gm / (go + 1 / rl)
    assert abs(av - (-0.68)) < 0.01 and abs(av + 0.7) < 0.03
    # motor: equivalente lineal con VCCS (gm vgs) y go || RL; nodo de salida = -gm / (go + GL) por vin = 1 V
    c = Circuit("eq")
    c.add(Component("V1", "V", q("1 V"), {"+": "g", "-": "0"}))
    c.add(Component("G1", "G", q(f"{gm:.6e} S"), {"+": "0", "-": "d"}, ))
    c.components[-1].parameters.update(cp="g", cn="0")
    c.add(Component("R1", "R", q(f"{1 / go:.6f} ohm"), {"1": "d", "2": "0"}))
    c.add(Component("R2", "R", q(f"{rl:.6f} ohm"), {"1": "d", "2": "0"}))
    inf = resolver_dc(c)
    assert inf.sello.ok
    assert abs(float(inf.solucion.tensiones["d"]) - av) < 1e-6, "el signo/convenio de G del motor difiere del analitico"


def test_f09_e1_p2_a_con_ni_del_texto_el_motor_se_acerca_a_0_84_v():
    """Con ni = 1e10 cm^-3 (``ni='1e16'`` m^-3) el motor da 0,833 V; el resto (0,007 V) es kT/q = 25,85 mV frente a la regla de 60 mV."""
    r = D.calc_pn("1e23", "1e23", "0 V", "1e-6", ni="1e16")
    assert abs(float(r.valor["Vbi"]) - 2 * 0.06 * 7) < 0.01
    assert abs(float(r.valor["Vbi"]) - 2 * 0.02585 * math.log(1e7)) < 1e-4            # oraculo: 2 VT ln(N/ni)
    assert r.sello.veredicto == "verificado"
