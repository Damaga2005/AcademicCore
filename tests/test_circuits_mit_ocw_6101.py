# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.101 Introductory Analog Electronics Laboratory (primavera 2007, R. Roscoe): problem sets 1-4 y soluciones oficiales.

Fuente: https://ocw.mit.edu/courses/6-101-introductory-analog-electronics-laboratory-spring-2007/ (CC BY-NC-SA 4.0).
Copias locales (no versionadas): ``Downloads/Circuits_Lab_Ejercicios/6-101-*`` (ficheros ``*_st07_ps{1..5}solution.pdf``).

Alcance y limites (AGENTS.md):
- Solo se codifican los problemas cuyo circuito esta en el enunciado o se deduce sin ambiguedad de la solucion impresa.
  Los que remiten a figuras de Neamen no estan aqui (ver ``INVENTARIO``).
- Cada prueba compara el motor con la cifra impresa (tolerancia = redondeo de la solucion) y con un oraculo propio
  (formula cerrada / fracciones exactas / mpmath), no con el mismo algoritmo.
- La solucion impresa usa VBE = 0,7 V (pset 3) o 0,6 V (pset 2 P3), VT = 26 mV; ``calc_bjt_q`` admite ``vbe`` y ``polaridad`` (antes fijaba 0,7 V y NPN).
- No es una prueba de «todo el curso».
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

# Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): las pruebas que comprueban la respuesta en vez de
# hallarla (PS1 P1: VD impresa dada al motor), calculan en la prueba (PS1 P2, P4, P5; PS2 P4 espejo; el divisor de PS3 P1 sacado del
# Thevenin; VG = 6 V del divisor de PS3 P4) o eligen valores en lugar de la respuesta simbolica (beta = 1e5 y divisor ficticio de PS2 P1)
# son PARCIALES. PS4 P4 ahora es simbolico. PS5: ver ``test_circuits_mit_ocw_6101_ps5.py``.
CATALOGO = {
    "PS1-P1": "PARCIAL", "PS1-P2": "PARCIAL", "PS1-P4": "PARCIAL", "PS1-P5": "PARCIAL", "PS2-P1": "PARCIAL",
    "PS2-P4": "motor: calc_bjt_q con polaridad PNP", "PS3-P1": "PARCIAL", "PS3-P4": "PARCIAL",
    "PS4-P1": "motor: resolver_dc", "PS4-P4": "motor: solucion_mna simbolico",
    "PS1-P3, PS2-P2, PS3-P2, PS3-P3, PS4-P2, PS4-P3, PS4-P5": "NO SOPORTADO: figuras de Neamen no incluidas",
    "PS1-P6, PS2-P5": "NO SOPORTADO: cualitativos",
}
PARCIALES = {k for k, v in CATALOGO.items() if v == "PARCIAL"}


def _c(nombre, *comps):
    c = Circuit(nombre)
    for ref, t, x, pins in comps:
        c.add(Component(ref, t, q(x) if x is not None else None, pins))
    return c


# ---------------- PS1 ----------------
@pytest.mark.parametrize("Is,I,VD_impreso", [("1e-11 A", 150e-6, 0.430), ("1e-13 A", 150e-6, 0.549)])
def test_ps1_p1_tension_de_diodo_para_150uA_parcial(Is, I, VD_impreso):
    """VD = VT ln(I/Is), VT = 26 mV. Oraculo: formula con mpmath; motor: corriente a la VD impresa."""
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 50
    vd = mp.mpf("0.026") * mp.log(mp.mpf(I) / mp.mpf(Is.split()[0]))
    assert abs(float(vd) - VD_impreso) < 6e-4
    r = D.calc_diodo(is_=Is, vt="26 mV", vd=f"{VD_impreso} V")
    # un redondeo de d en VD cambia la corriente en e^(d/VT): d <= 0,5 mV -> <= 2 %
    assert abs(float(r.valor["Id"]) - I) / I < 0.02


@pytest.mark.parametrize("razon,impreso", [(10, 0.0599), (100, 0.1197)])
def test_ps1_p2_decada_y_centena_de_corriente_parcial(razon, impreso):
    vt = 0.026
    assert abs(vt * math.log(razon) - impreso) < 2e-4
    a = float(D.calc_diodo(is_="1e-14 A", vt="26 mV", vd="0.6 V").valor["Id"])
    b = float(D.calc_diodo(is_="1e-14 A", vt="26 mV", vd=f"{0.6 + vt * math.log(razon):.10f} V").valor["Id"])
    assert abs(b / a - razon) < 1e-6 * razon


def test_ps1_p4_zener_regulador_rl_minima_y_potencias_parcial():
    """Vi = 6,3 V, Ri = 15 ohm, Vz = 4,8 V, 5 mA < Iz < 100 mA: RL >= 50,5 ohm; PZ = 480 mW, PL = 456 mW."""
    ii = (F(63, 10) - F(48, 10)) / 15
    assert ii == F(1, 10)
    rl_min = F(48, 10) / (ii - F(5, 1000))
    assert abs(float(rl_min) - 50.5) < 0.1
    justo = D.calc_zener("4.8 V", "6.3 V", "15 ohm", "50.5 ohm", "5 mA", "100 mA")
    assert abs(float(justo.valor["Iz"]) - 0.005) < 1e-4
    assert D.calc_zener("4.8 V", "6.3 V", "15 ohm", "51 ohm", "5 mA", "100 mA").valor["en_rango"] is True
    assert D.calc_zener("4.8 V", "6.3 V", "15 ohm", "40 ohm", "5 mA", "100 mA").valor["en_rango"] is False
    assert abs(0.1 * 4.8 - 0.480) < 1e-12 and abs(0.095 * 4.8 - 0.456) < 1e-12


def test_ps1_p5_resistencia_interna_de_la_bateria_parcial():
    r_int = (F(9) - F(87, 10)) * 510 / F(87, 10)
    assert abs(float(r_int) - 17.58) < 0.01
    c = _c("bat", ("V1", "V", "9 V", {"+": "a", "-": "0"}), ("R1", "R", f"{float(r_int):.12f} ohm", {"1": "a", "2": "b"}),
           ("R2", "R", "510 ohm", {"1": "b", "2": "0"}))
    assert abs(float(resolver_dc(c).solucion.tensiones["b"]) - 8.7) < 1e-9


# ---------------- PS2-PS3: BJT ----------------
@pytest.mark.parametrize("vb,ic_impreso,vc_impreso,region", [(0, 0.0, 6.0, "corte"), (1, 0.3e-3, 3.0, "activa"), (2, None, None, "saturación")])
def test_ps2_p1_bjt_en_corte_activa_y_saturacion_parcial(vb, ic_impreso, vc_impreso, region):
    """VCC = 6 V, RC = 10 kohm, RE = 1 kohm, VB fijada (divisor de resistencia despreciable), beta grande."""
    k = 1e-6
    r = D.calc_bjt_q("6 V", f"{(6 - vb) * k:.12g} ohm", f"{max(vb, 1e-12) * k:.12g} ohm", "10 kohm", "1 kohm", "100000")
    assert r.valor["region"] == region
    if ic_impreso is not None:
        assert abs(float(r.valor["IC"]) - ic_impreso) < 1e-5
        assert abs(float(r.valor["VC"]) - vc_impreso) < 0.05


def test_ps2_p4_pnp_con_divisor_por_simetria_con_el_npn_espejo_parcial():
    """PNP, VCC = 10 V, divisor 15/20 kohm, RE = 1 kohm, beta = 100: IEQ = 4,62 mA, VB = 4,68 V. NPN espejo (V -> 10 - V)."""
    r = D.calc_bjt_q("10 V", "15 kohm", "20 kohm", "1 ohm", "1 kohm", "100")
    assert abs(float(r.valor["IE"]) - 4.62e-3) < 0.02e-3
    assert abs(10 - float(r.valor["VB"]) - 4.68) < 0.02
    rth = F(20 * 15, 35) * 1000
    ieq = (10 - F(7, 10) - F(4290, 1000)) / (rth / 101 + 1000)
    assert abs(float(ieq) - 4.62e-3) < 0.02e-3


def test_ps3_p1_divisor_bjt_ic_y_vceq_parcial():
    """V+ = 5 V, Thevenin 1,0 V / 1,2 kohm, beta = 180, RC = 1 kohm, RE = 100 ohm: ICQ = 2,8 mA, VCEQ = 1,92 V."""
    r = D.calc_bjt_q("5 V", "6 kohm", "1.5 kohm", "1 kohm", "100 ohm", "180")
    assert abs(float(r.valor["IC"]) - 2.8e-3) < 0.02e-3
    assert abs(float(r.valor["VCE"]) - 1.92) < 0.01
    assert r.valor["region"] == "activa"
    ib = (F(1) - F(7, 10)) / (F(1200) + 181 * 100)
    assert abs(float(ib) * 1e6 - 15.5) < 0.1


# ---------------- PS4: op-amps ideales ----------------
def test_ps4_p1_inversor_con_thevenin_en_la_entrada():
    """11 V, 2k/4k de divisor, 6k a la entrada, Rf = 12k: Vo = -12 V (impreso)."""
    c = _c("p41", ("V1", "V", "11 V", {"+": "i", "-": "0"}), ("R1", "R", "2 kohm", {"1": "i", "2": "a"}),
           ("R2", "R", "4 kohm", {"1": "a", "2": "0"}), ("R3", "R", "6 kohm", {"1": "a", "2": "n"}),
           ("R4", "R", "12 kohm", {"1": "n", "2": "o"}), ("O1", "O", None, {"+": "0", "-": "n", "o": "o"}))
    inf = resolver_dc(c)
    assert inf.solucion.tensiones["o"] == F(-12) and inf.sello.ok                    # oficial: Vo = -12 V


def test_ps4_p4_red_en_T_con_todas_las_r_iguales_da_ganancia_5():
    """V+ = vi; R de n a masa, de n a x, de x a masa y de x a o (todas R): vo = 5 vi (solucion impresa, simbolica)."""
    from academic_core.domain.circuits.circuits import mna_simbolico as MS
    c = _c("t", ("V1", "V", "1 V", {"+": "i", "-": "0"}), ("R1", "R", "1 kohm", {"1": "n", "2": "0"}),
           ("R2", "R", "1 kohm", {"1": "n", "2": "x"}), ("R3", "R", "1 kohm", {"1": "x", "2": "0"}), ("R4", "R", "1 kohm", {"1": "x", "2": "o"}),
           ("O1", "O", None, {"+": "i", "-": "n", "o": "o"}))
    s = MS.solucion_mna(c, {"V1": "v_i", "R1": "R", "R2": "R", "R3": "R", "R4": "R"})
    assert s.estado == "SOLVED" and s.tensiones["o"].texto == "5*v_i"                # oficial: vo = 5 vi


def test_ps3_p4_jfet_con_puerta_polarizada_a_6_v_parcial():
    """PS3-P4: JFET con puerta a 6 V (divisor 140k/60k), Idss = 8 mA, Vp = 4 V, RS = 2 kohm: ID = 3,65 mA, VGS = -1,30 V (impresos).
    Antes era un hueco (calc_jfet solo con puerta a masa); ahora ``vg`` lo cubre. Oraculo: cuadratica en VGS resuelta aparte."""
    r = D.calc_jfet("8 mA", "4 V", "2 kohm", "2.7 kohm", "20 V", vg="6 V")
    assert abs(float(r.valor["ID"]) - 3.65e-3) < 0.02e-3 and abs(float(r.valor["VGS"]) + 1.30) < 0.01
    assert r.valor["region"] == "saturación" and r.sello.veredicto == "verificado"
    vgs = (-9 + math.sqrt(81 - 40)) / 2                                              # 8e-3 (1 + vgs/4)^2 = (6 - vgs)/2000
    assert abs(float(r.valor["VGS"]) - vgs) < 1e-6
    assert abs(8e-3 * (1 + vgs / 4) ** 2 - float(r.valor["ID"])) < 1e-9
    # sin vg (puerta a masa) el resultado es otro: el valor por defecto no cambia
    assert abs(float(D.calc_jfet("8 mA", "4 V", "2 kohm", "2.7 kohm", "20 V").valor["ID"]) - 1.2192e-3) < 1e-6


def test_ps2_p4_pnp_directo_con_polaridad_pnp():
    """Mismo caso que el espejo, pero con ``polaridad='PNP'``: rail -> 20k -> base -> 15k -> masa. VB = 4,68 V, IE = 4,62 mA."""
    r = D.calc_bjt_q("10 V", "20 kohm", "15 kohm", "1 ohm", "1 kohm", "100", polaridad="PNP")
    assert float(r.valor["IE"]) == pytest.approx(4.62e-3, abs=0.02e-3)               # oficial: IEQ = 4,62 mA
    assert float(r.valor["VB"]) == pytest.approx(4.68, abs=0.02)                     # oficial: VB = 4,68 V
    assert r.valor["polaridad"] == "PNP" and r.sello.veredicto == "verificado"


def test_ps3_p1_con_vbe_0_6_v_contra_oraculo_de_fracciones_oraculo():
    """``vbe`` seleccionable (el enunciado de PS2-P3 usa 0,6 V). Oraculo exacto: IC = beta/(beta+1) * (Vth - VBE)/(Rth/(beta+1) + RE)."""
    for vbe in (F(3, 5), F(7, 10), F(4, 5)):
        r = D.calc_bjt_q("5 V", "6 kohm", "1.5 kohm", "1 kohm", "100 ohm", "180", vbe=f"{float(vbe)} V")
        vth, rth, b = F(5) * F(3, 2) / F(15, 2), F(6000) * F(1500) / F(7500), F(180)
        ie = (vth - vbe) / (rth / (b + 1) + 100)
        assert abs(float(r.valor["IC"]) - float(ie * b / (b + 1))) < 1e-9
        assert r.sello.veredicto == "verificado"


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v.startswith("motor")]
    assert (len(ok), len(PARCIALES)) == (3, 7) and len(CATALOGO) == 12
