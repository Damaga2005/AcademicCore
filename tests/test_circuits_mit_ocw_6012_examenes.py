# SPDX-License-Identifier: MIT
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
def test_s08_e1_p1_a_vida_media_y_concentraciones_con_excitacion_constante():
    gl, n_exc, p0 = 1e20, 1e14, 1e17
    assert abs(n_exc / gl - 1e-6) < 1e-18                                  # tau_min = n'/gL = 1 us
    n0 = 1e20 / p0
    assert n0 == pytest.approx(1e3)
    assert (p0 + n_exc) / p0 - 1 < 2e-3 and (n0 + n_exc) / n_exc - 1 < 1e-9    # p ~ 1e17, n ~ 1e14


def test_s08_e1_p1_b_tension_de_banda_plana_con_y_sin_carga_en_el_oxido():
    vfb0 = -0.36 - 0.30
    assert vfb0 == pytest.approx(-0.66)
    cox = 3.5e-13 / 3e-6
    vfb = vfb0 - 2e-8 / cox
    assert abs(vfb - (-0.83)) < 5e-3 and abs(2e-8 / cox - 0.17) < 5e-3     # impreso: -0,83 V (-0,66 - 0,17)


def test_s08_e1_p1_c_diseno_del_diodo_potenciales_y_anchura_de_la_region_n():
    ni, nap, ndn = 1e10, 1e17, 1e16
    assert abs(phi(nap) - 0.42) < 1e-12 and abs(phi(ndn) - 0.36) < 1e-12
    assert abs(phi(nap) + phi(ndn) - 0.78) < 1e-12                          # phi_bi = 0,78 V impreso
    je = QE * ni ** 2 * 40 / (nap * 1e-4) * 1e7                             # De = 40, wp = 1 um, exp(0,4/0,06) ~ 1e7 (impreso)
    assert abs(je - 0.64e-3) < 1e-6
    jh = 1e-3 - je
    wn = QE * ni ** 2 * 15 / (ndn * jh) * 1e7
    assert abs(wn - 6.7e-4) < 0.05e-4                                       # 6,7 um impreso
    # con el exponente exacto el resultado cambia: el texto dice que otras aproximaciones tambien se aceptaron
    exacto = math.exp(0.4 / 0.025)
    assert 0.2 < exacto / 1e7 < 5.0


def test_s08_e1_p2_a_corrientes_de_difusion_y_corriente_del_terminal_3():
    je = QE * 40 * (0 - 1e13) / (5e-4 - 3e-4)
    jh = -QE * 15 * (1e14 - 5e14) / (3e-4 - 2e-4)
    assert abs(je - (-0.32)) < 1e-3 and abs(jh - 9.6) < 1e-3                # A/cm2 impresos
    i3 = 1e-4 * (jh + je)
    assert abs(i3 - 9.28e-4) < 1e-6 and abs(i3 - 0.93e-3) < 5e-6


def test_s08_e1_p2_c_dopados_tension_de_union_y_ganancia_del_bjt_pnp():
    nd2 = 1e17
    assert 10 * nd2 == 1e18                                                  # NA3 = 10 ND2
    n_menos = 10 * 5e14                                                      # n'(2-) = 10 p'(2+) = 5e15
    assert n_menos == pytest.approx(5e15)
    p0 = 1e20 / 1e17
    aumento = 5e14 / p0
    assert abs(aumento - 5e11) < 1
    assert abs(0.06 * math.log10(aumento) - 0.70) < 0.01                    # V12 ~ 0,7 V
    gamma_e = 0.133
    assert abs(1 / gamma_e - 7.5) < 0.05                                    # beta_F ~ 1/gamma_E


def test_s08_e1_p3_a_potencial_total_de_la_union_13():
    assert abs(0.55 + 0.42 - 0.97) < 1e-12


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


def test_s08_e2_p2_c_carga_de_inversion_en_los_extremos_del_canal():
    cox = 3.5e-13 / 1e-6
    assert abs(cox * (6 - 1) - 1.75e-6) < 1e-12                              # fuente: 1,75e-6 C/cm2
    assert abs(cox * (6 - 2.5 - 1) - 8.75e-7) < 1e-12                        # drenador a VDS = 2,5 V: 8,75e-7 C/cm2


def test_s08_e2_p2_d_velocidad_de_arrastre_a_vds_igual_2_5_v():
    """Independiente: iD = K (VGS - VT - VDS/2) VDS en el triodo da 7,5 mA, y de ahi v = iD / (W |qN*|)."""
    vds = 2.5
    idv = K * (6 - 1 - vds / 2) * vds
    assert abs(idv - 7.5e-3) < 1e-12
    v0 = idv / (5e-3 * 1.75e-6)
    vl = idv / (5e-3 * 8.75e-7)
    assert abs(v0 - 8.57e5) / 8.57e5 < 2e-3 and abs(vl - 1.71e6) / 1.71e6 < 3e-3
    assert abs(vl / v0 - 2) < 1e-12                                          # la carga se reduce a la mitad: el doble de velocidad


def test_s08_e2_p2_e_carga_en_el_drenador_con_velocidad_saturada():
    assert abs(10e-3 / (5e-3 * 1e7) - 2e-7) < 1e-18                          # 2e-7 C/cm2 (vsat = 1e7 cm/s)


# ---------------- Examen 1, otoño 2009 ----------------
def test_f09_e1_p1_a_dopado_por_resistividad_y_minoritarios():
    no = 1 / (1e2 * QE * 1.6e3)                          # rho = 100 ohm.cm, mu_e = 1600
    assert abs(no - 3.9e13) / 3.9e13 < 0.03                                  # impreso: 3,9e13 (4e13) cm-3
    assert abs(1e20 / no - 2.56e6) / 2.56e6 < 0.03


def test_f09_e1_p1_b_corriente_de_huecos_y_recombinacion_total():
    dh = 640 * 0.025
    assert dh == pytest.approx(16.0)
    ih = -1e-4 * QE * dh * (-5e14 / 2e-4)
    assert abs(ih - 6.4e-4) < 1e-6                                           # impreso: 6,4e-4 A
    exceso = 5e14 * 2e-4 / 2 * 1e-4
    assert exceso == pytest.approx(5e6)
    asa = exceso / 1e-4 * QE
    assert abs(asa - 8e-9) < 1e-12 and asa / ih < 1e-4                       # 8 nA: despreciable frente a 0,64 mA


def test_f09_e1_p1_d_poblaciones_de_minoritarios_con_polarizacion_0_6_v():
    assert abs(0.6 / 0.06 - 10) < 1e-12                                      # 10 decadas
    assert abs(2e2 * 1e10 - 2e12) < 1 and abs(1e3 * 1e10 - 1e13) < 10 and abs(2e3 * 1e10 - 2e13) < 100
    assert abs(math.exp(0.6 / 0.025) / 1e10 - 2.65) < 0.02                   # nota 1: e^24 = 2,65e10


def test_f09_e1_p1_gamma_y_aumento_del_dopado_del_emisor():
    inv_beta = (5e17 / 1e17) * (40 / 15) * (1 / 1)
    assert abs(inv_beta - 13.3) < 0.05                                       # 1/beta = gamma_E
    assert abs(100 / inv_beta - 7.5) < 0.05 and abs(5e17 * 7.5 - 3.75e18) < 1e15


def test_f09_e1_p2_a_potencial_de_union_y_contraste_con_el_motor():
    assert abs(phi(1e17) - 0.42) < 1e-12 and abs(2 * phi(1e17) - 0.84) < 1e-12   # impreso 0,84 V
    r = D.calc_pn("1e23", "1e23", "0 V", "1e-6")                                 # 1e17 cm-3 = 1e23 m-3
    dif = float(r.valor["Vbi"]) - 0.84
    assert -0.05 < dif < -0.02, dif                                              # el motor (ni = 1,5e10) da ~0,81 V: otra constante


def test_f09_e1_p2_b_c_d_campo_y_salto_de_potencial_de_la_densidad_de_carga_lineal():
    sp = pytest.importorskip("sympy")
    x = sp.symbols("x")
    eps = sp.Rational(1, 10 ** 12)
    rho = 160 * x                                                                # C/cm3, |x| < 0,5 um
    campo = sp.integrate(rho / eps, (x, sp.Rational(-5, 10 ** 5), x))
    assert sp.simplify(campo - sp.Rational(8 * 10 ** 13) * (x ** 2 - sp.Rational(25, 10 ** 10))) == 0   # E = 8e13 (x^2 - 2,5e-9)
    assert abs(float(campo.subs(x, 0)) + 2e5) / 2e5 < 1e-9                       # pico -2e5 V/cm
    assert abs(float(campo.subs(x, sp.Rational(5, 10 ** 5)))) < 1e-9             # nulo en el borde
    salto = -sp.integrate(campo, (x, sp.Rational(-5, 10 ** 5), sp.Rational(5, 10 ** 5)))
    assert abs(float(salto) - 13.333) < 0.01                                     # integral de E: 2/3 del pico por la anchura


# ---------------- Examen 2, otoño 2009 y primavera 2006 ----------------
def test_f09_e2_p1_a_carga_de_la_capa_de_inversion_y_acumulacion():
    w, l, cox, dv = 5e-4, 2e-5, 1e-8, 1.0
    assert abs(w * l * cox * dv - 1e-16) < 1e-28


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


def test_s06_e2_p3_a_tension_de_banda_plana_con_puerta_n_mas():
    assert abs(0.06 * math.log10(1e19 / 1e10) - 0.54) < 1e-12              # puerta n+ (ND = 1e19)
    assert abs(-0.06 * math.log10(1e15 / 1e10) - (-0.30)) < 1e-12          # sustrato p (NA = 1e15)
    assert abs(-(0.54 - (-0.30)) - (-0.84)) < 1e-12                        # VFB = -0,84 V impreso


def test_f09_e1_p2_a_con_ni_del_texto_el_motor_se_acerca_a_0_84_v():
    """Con ni = 1e10 cm^-3 (``ni='1e16'`` m^-3) el motor da 0,833 V; el resto (0,007 V) es kT/q = 25,85 mV frente a la regla de 60 mV."""
    r = D.calc_pn("1e23", "1e23", "0 V", "1e-6", ni="1e16")
    assert abs(float(r.valor["Vbi"]) - 2 * 0.06 * 7) < 0.01
    assert abs(float(r.valor["Vbi"]) - 2 * 0.02585 * math.log(1e7)) < 1e-4            # oraculo: 2 VT ln(N/ni)
    assert r.sello.veredicto == "verificado"
