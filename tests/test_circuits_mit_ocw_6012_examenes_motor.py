# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012: diagnostico (F09), examen 1 S06, examenes S08/F09 y examen 2 S06, resueltos POR EL MOTOR y comparados con la
solucion oficial (AGENTS.md, regla 11). Sustituye como validacion a ``test_circuits_mit_ocw_6012.py`` y
``test_circuits_mit_ocw_6012_examenes.py``, que usan aritmetica propia y siguen en el repositorio solo como historial.

Esperados: cifras impresas en las soluciones oficiales (``MIT6_012F09_diagnostic_soln.pdf``, ``..._exam1_s06_sol.pdf``,
``..._exam{1,2}_s08_sol.pdf``, ``..._exam{1,2}_sol.pdf``, ``..._exam2_s06_sol.pdf``), tal como las transcribieron los ficheros
antiguos. Ningun esperado sale del motor. CONTRASTADO el 2026-11-15 con los PDF descargados del manifiesto (82/82 huellas OK)
leyendo el texto de las 7 soluciones de otono 2009 (diagnostic_soln, exam1_s06_sol, exam1_s08_sol, exam2_s08_sol, exam1_sol,
exam2_sol, exam2_s06_sol): las cifras de este fichero coinciden con las impresas (diagnostico R = 40 ohm incluido: el enunciado da
20,4). CORRECCION de la lectura: en S08 e1 P1b el ENUNCIADO da phi_m = 0,3 V y phi_p = -0,36 V (N_Ap = 1e16): los dopados que se
pasan al motor reproducen esos potenciales, no son una deduccion ciega; en S08 e1 P3a el enunciado da N_D1 = 1e20 y N_A3 = 1e17
(ver test_circuits_mit_ocw_6012_pdf_motor.py).

Convenios (los de las soluciones): ni = 1e10 cm^-3, regla de 60 mV por decada (``phi_decada``), kT/q = 25 mV en las exponenciales.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

NI = "1e16"          # 1e10 cm^-3 en m^-3
DEC = "0.06 V"       # regla de 60 mV por decada


def _cm3(x):          # cm^-3 -> m^-3 como cadena
    return f"{x * 1e6:.12g}"


# (clave, fuente, esperado oficial, estado) -- estado: OK / DISCREPANCIA / NO SOPORTADO
CATALOGO = {
    "diag P1": ("diagnostico F09 P1: vOUT = -10 vIN/22 (circuito reconstruido de la solucion)", "motor: resolver_dc"),
    "diag P2": ("diagnostico F09 P2: c(t) = (B/A)(1-e^-At) (EDO resuelta como RC equivalente)", "motor: resolver_laplace"),
    "diag P3": ("diagnostico F09 P3: R = 40 ohm impreso; enunciado da 20,4", "NO SOPORTADO: aritmetica de linealizacion de una funcion libre; ademas el impreso no cuadra con el enunciado"),
    "exam1 S06 P1ab": ("sigma = 0,96 S/cm, n0 = 1e4, phi_p = -0,36 V, R = 1,04e6 ohm, J = 19,2 A/cm2", "motor: calc_semiconductor/calc_pn_potenciales"),
    "S08 e1 P1a": ("n0 = 1e3 cm^-3 (tau_min = 1 us)", "motor: calc_semiconductor (n0); tau_min NO SOPORTADO (aritmetica trivial)"),
    "S08 e1 P1b": ("VFB0 = -0,66 V; con Qox, -0,83 V (datos deducidos)", "motor: calc_vfb"),
    "S08 e1 P1c": ("phi_bi = 0,78 V", "motor: calc_pn_potenciales"),
    "S08 e1 P1c-diseno": ("J_e = 0,64 mA/cm2, W_n = 6,7 um", "NO SOPORTADO: diodo de base corta con exp(V/phi)"),
    "S08 e1 P2a": ("J_e = -0,32; J_h = 9,6 A/cm2; I3 = 0,93 mA", "motor: calc_transporte"),
    "S08 e1 P2c": ("V12 ~ 0,7 V; beta_F ~ 7,5", "NO SOPORTADO: ley de la union y ganancia del BJT sin calculadora"),
    "S08 e1 P3a": ("potencial total 0,97 V", "NO SOPORTADO: dopados no recuperables sin el enunciado"),
    "S08 e2 P2ab": ("VGS = 6 V, K = 0,8 mA/V2, K VDSsat = 4e-3 S", "motor: calc_mos_ps"),
    "S08 e2 P2c": ("Qn(0) = 1,75e-6, Qn(L) = 8,75e-7 C/cm2", "motor: calc_mos_canal"),
    "S08 e2 P2d": ("v(0) = 8,57e5; v(L) = 1,71e6 cm/s (ID = 7,5 mA)", "motor: calc_mos_canal"),
    "S08 e2 P2e": ("carga en el drenador con vsat: 2e-7 C/cm2", "NO SOPORTADO: velocidad saturada"),
    "F09 e1 P1a": ("N_D = 3,9e13 cm^-3 (4e13), p0 = 2,56e6 cm^-3", "motor: calc_semiconductor invertido por biseccion"),
    "F09 e1 P1b": ("I_h = 6,4e-4 A", "motor: calc_transporte; recombinacion (8 nA) NO SOPORTADA"),
    "F09 e1 P1d": ("poblaciones de minoritarios a 0,6 V", "NO SOPORTADO: ley de la union"),
    "F09 e1 gamma": ("1/beta = 13,3; dopado del emisor 3,75e18", "NO SOPORTADO: eficiencia de emisor sin calculadora"),
    "F09 e1 P2a": ("phi_bi = 0,84 V", "motor: calc_pn_potenciales"),
    "F09 e1 P2bcd": ("E(x), salto de potencial con rho = 160 x", "NO SOPORTADO: Poisson con rho(x) arbitraria"),
    "F09 e2 P1a": ("Q = 1e-16 C", "NO SOPORTADO: Q = W L Cox DV trivial"),
    "F09 e2 P1c": ("gm = 1,5 uS, go = 1,1 uS, Av ~ -0,7", "NO SOPORTADO: linealizacion de ID(VGS,VDS) arbitraria"),
    "S06 e2 P3a": ("VFB = -0,84 V (puerta n+ 1e19, sustrato p 1e15)", "motor: calc_vfb"),
}


def _bisect(f, lo, hi, objetivo, n=200):
    """Raiz monotona de f(x) = objetivo en [lo, hi] con el motor dentro de f (escala log)."""
    llo, lhi = math.log(lo), math.log(hi)
    creciente = f(hi) > f(lo)
    for _ in range(n):
        m = math.exp((llo + lhi) / 2)
        if (f(m) < objetivo) == creciente:
            llo = math.log(m)
        else:
            lhi = math.log(m)
    return math.exp((llo + lhi) / 2)


# ----------------------------------------------------------- diagnostico y examen 1 S06
def _comp(c, ref, t, x, pins, **params):
    comp = Component(ref, t, q(x) if x is not None else None, pins)
    comp.parameters.update(params)
    c.add(comp)


def test_diag_p1_el_motor_reproduce_vout_igual_menos_10_vin_entre_22():
    c = Circuit("diag1")
    _comp(c, "V1", "V", "2 V", {"+": "a", "-": "0"})
    _comp(c, "R1", "R", "1 kohm", {"1": "a", "2": "b"})
    _comp(c, "R2", "R", "1 kohm", {"1": "b", "2": "c"})
    _comp(c, "R3", "R", "10 kohm", {"1": "c", "2": "0"})
    _comp(c, "G1", "G", "1 mS", {"+": "c", "-": "d"}, cp="b", cn="c")
    _comp(c, "R4", "R", "10 kohm", {"1": "d", "2": "0"})
    inf = resolver_dc(c)
    assert inf.sello.ok
    assert float(inf.solucion.tensiones["d"]) == pytest.approx(-10 / 22 * 2, abs=1e-9)       # oficial: vOUT = -10 vIN/22


def test_diag_p2_el_motor_reproduce_c_de_t_oficial():
    a, b = F(3), F(6)
    c = Circuit("rc")
    _comp(c, "V1", "V", f"{float(b / a)} V", {"+": "a", "-": "0"})
    _comp(c, "R1", "R", "1 ohm", {"1": "a", "2": "n"})
    _comp(c, "C1", "C", f"{float(1 / a)} F", {"1": "n", "2": "0"})
    inf = LC.resolver_laplace(c, "n", {"C1": F(0)})
    for t in (F(1, 10), F(1, 3), F(1)):
        assert float(inf.evalua(t)) == pytest.approx(float(b / a) * (1 - math.exp(-float(a) * float(t))), abs=1e-9)


def test_exam1_s06_p1ab_motor_con_ni_y_mu_del_texto():
    r = D.calc_semiconductor("300 K", "1e22", "2e22", ni=NI, mu_p="0.06")                     # Na - Nd = 1e16 cm^-3
    rho_cm = float(r.valor["rho"]) * 100                                                      # ohm*cm
    assert 1 / rho_cm == pytest.approx(0.96, rel=2e-3)                                        # oficial: 0,96 S/cm (redondeo)
    assert float(r.valor["n"]) * 1e-6 == pytest.approx(1e4, rel=1e-3)                         # oficial: n0 = 1e4 cm^-3
    pn = P.calc_pn_potenciales("1e22", "1e22", ni=NI, phi_decada=DEC)
    assert float(pn.valor["phi_p"]) == pytest.approx(-0.36, abs=1e-9)                         # oficial: -0,36 V
    resistencia = rho_cm * 0.1 / (1e-3 * 1e-4)                                                # geometria 1 mm x 1 um... del texto
    assert resistencia == pytest.approx(1.04e6, rel=5e-3)                                     # oficial: 1,04e6 ohm
    assert (1 / rho_cm) * 20 == pytest.approx(19.2, rel=2e-3)                                 # E = 20 V/cm -> J = 19,2 A/cm2


# ----------------------------------------------------------- examen 1 S08
def test_s08_e1_p1a_n0_por_el_motor():
    r = D.calc_semiconductor("300 K", "0", _cm3(1e17), ni=NI)
    assert float(r.valor["n"]) * 1e-6 == pytest.approx(1e3, rel=1e-3)                         # oficial: n0 = 1e3 cm^-3


def test_s08_e1_p1b_vfb_con_y_sin_carga_en_el_oxido():
    base = P.calc_vfb(_cm3(1e15), "n", _cm3(1e16), "p", ni=NI, phi_decada=DEC)               # datos deducidos de -0,36 y +0,30
    assert float(base.valor["VFB"]) == pytest.approx(-0.66, abs=5e-3)                         # oficial: -0,66 V
    con_q = P.calc_vfb(_cm3(1e15), "n", _cm3(1e16), "p", ni=NI, phi_decada=DEC,
                       qox="2e-4", tox="3e-8", eps_ox="3.5e-11")                              # 2e-8 C/cm2, 30 nm
    assert float(con_q.valor["VFB"]) == pytest.approx(-0.83, abs=5e-3)                        # oficial: -0,83 V


def test_s08_e1_p1c_phi_bi_del_diodo():
    r = P.calc_pn_potenciales(_cm3(1e17), _cm3(1e16), ni=NI, phi_decada=DEC)
    assert float(r.valor["phi_B"]) == pytest.approx(0.78, abs=1e-6)                           # oficial: 0,78 V
    assert float(r.valor["phi_n"]) == pytest.approx(0.36, abs=1e-6)
    assert float(r.valor["phi_p"]) == pytest.approx(-0.42, abs=1e-6)


def test_s08_e1_p2a_corrientes_de_difusion():
    # D = vt*mu con vt = 25 mV: D_e = 40 cm2/s -> mu = 1600 cm2/Vs = 0,16 m2/Vs; D_h = 15 -> 0,06
    je = P.calc_transporte("0.16", dpdx=f"{(0 - 1e13) / 2e-4 * 1e8:.12g}", vt="0.025 V", portador="n")
    jh = P.calc_transporte("0.06", dpdx=f"{(1e14 - 5e14) / 1e-4 * 1e8:.12g}", vt="0.025 V")
    je_a_cm2 = float(je.valor["J_dif"]) * 1e-4
    jh_a_cm2 = float(jh.valor["J_dif"]) * 1e-4
    # tolerancia 2e-3 relativa: el motor usa q = 1,602e-19 C y la solucion q = 1,6e-19 C (0,14 %)
    assert je_a_cm2 == pytest.approx(-0.32, rel=2e-3)                                         # oficial: -0,32 A/cm2
    assert jh_a_cm2 == pytest.approx(9.6, rel=2e-3)                                           # oficial: 9,6 A/cm2
    assert 1e-4 * (je_a_cm2 + jh_a_cm2) == pytest.approx(0.93e-3, abs=5e-6)                  # oficial: 0,93 mA (suma en el test)


# ----------------------------------------------------------- examen 2 S08, P2 (MOSFET)
def test_s08_e2_p2_a_b_k_y_gm_los_da_el_motor():
    # K del motor (ID = K Vov^2): la que da VDS,sat = Vov = 5 V con ID = 10 mA; se busca con el motor, no se copia
    k_motor = _bisect(lambda k: -float(D.calc_mos_ps("10 mA", f"{k:.12g}", "1 V").valor["Vov"]), 1e-5, 1e-1, -5.0)
    r = D.calc_mos_ps("10 mA", f"{k_motor:.12g}", "1 V")
    assert float(r.valor["Vov"]) + 1.0 == pytest.approx(6.0, abs=1e-9)                        # oficial: VGS = 6 V
    assert 2 * k_motor == pytest.approx(0.8e-3, rel=1e-9)                                     # oficial: K = 0,8 mA/V2 (K_MIT = 2 K_motor)
    assert 2 * k_motor * 5.0 == pytest.approx(4e-3, rel=1e-9)                                 # oficial: K VDSsat = 4e-3 S
    assert float(r.valor["gm"]) == pytest.approx(4e-3, rel=1e-9)


def _canal(vds):
    k_mit = 0.8e-3
    cox, w, l = 3.5e-3, 5e-5, 1e-6                                                            # F/m2, 50 um, L arbitraria
    mu = k_mit * l / (w * cox)                                                                # K = (W/L) mu Cox: L no afecta
    return P.calc_mos_canal(f"{cox}", f"{w}", f"{l}", f"{mu:.12g}", "6 V", f"{vds} V", vt="1 V")


def test_s08_e2_p2_c_cargas_en_los_extremos():
    r = _canal(2.5)
    assert r.valor["region"] == "lineal"
    assert float(r.valor["Qn0"]) * 1e-4 == pytest.approx(1.75e-6, rel=1e-9)                   # oficial: 1,75e-6 C/cm2
    assert float(r.valor["QnL"]) * 1e-4 == pytest.approx(8.75e-7, rel=1e-9)                   # oficial: 8,75e-7 C/cm2


def test_s08_e2_p2_d_velocidades_con_vds_2_5_v():
    r = _canal(2.5)
    assert float(r.valor["ID"]) == pytest.approx(7.5e-3, rel=1e-9)                            # oficial: 7,5 mA
    assert float(r.valor["v0"]) * 100 == pytest.approx(8.57e5, rel=2e-3)                      # oficial: 8,57e5 cm/s
    assert float(r.valor["vL"]) * 100 == pytest.approx(1.71e6, rel=3e-3)                      # oficial: 1,71e6 cm/s


# ----------------------------------------------------------- examen 1 F09
def test_f09_e1_p1a_dopado_desde_la_resistividad_con_el_motor():
    def rho_cm(nd_cm3):
        return float(D.calc_semiconductor("300 K", _cm3(nd_cm3), "0", ni=NI, mu_n="0.16").valor["rho"]) * 100
    nd = _bisect(rho_cm, 1e11, 1e17, 100.0)                                                   # rho = 100 ohm*cm del enunciado
    assert nd == pytest.approx(3.9e13, rel=0.03)                                              # oficial: 3,9e13 (4e13) cm^-3
    p0 = float(D.calc_semiconductor("300 K", _cm3(nd), "0", ni=NI, mu_n="0.16").valor["p"]) * 1e-6
    assert p0 == pytest.approx(2.56e6, rel=0.03)                                              # oficial: 2,56e6 cm^-3


def test_f09_e1_p1b_corriente_de_huecos():
    r = P.calc_transporte("0.064", dpdx=f"{-5e14 / 2e-4 * 1e8:.12g}", vt="0.025 V")           # D = 640*0,025 = 16 cm2/s
    assert float(r.valor["J_dif"]) * 1e-4 * 1e-4 == pytest.approx(6.4e-4, abs=1e-6)           # oficial: 6,4e-4 A (area 1e-4 cm2)


def test_f09_e1_p2a_potencial_de_union():
    r = P.calc_pn_potenciales(_cm3(1e17), _cm3(1e17), ni=NI, phi_decada=DEC)
    assert float(r.valor["phi_B"]) == pytest.approx(0.84, abs=1e-6)                           # oficial: 0,84 V


# ----------------------------------------------------------- examen 2 S06
def test_s06_e2_p3a_vfb_puerta_n_mas():
    r = P.calc_vfb(_cm3(1e19), "n", _cm3(1e15), "p", ni=NI, phi_decada=DEC)
    assert float(r.valor["VFB"]) == pytest.approx(-0.84, abs=1e-9)                            # oficial: -0,84 V


# ----------------------------------------------------------- catalogo
def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    dis = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert len(CATALOGO) == len(ok) + len(ns) + len(dis)
    assert (len(ok), len(dis), len(ns)) == (14, 0, 10)
