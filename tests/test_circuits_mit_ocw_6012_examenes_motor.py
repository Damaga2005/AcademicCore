# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012: diagnostico (F09), examen 1 S06, examenes S08/F09 y examen 2 S06, resueltos POR EL MOTOR y comparados con la
solucion oficial (AGENTS.md, regla 11).

Esperados: cifras impresas en las soluciones oficiales (``MIT6_012F09_diagnostic_soln.pdf``, ``..._exam1_s06_sol.pdf``,
``..._exam{1,2}_s08_sol.pdf``, ``..._exam{1,2}_sol.pdf``, ``..._exam2_s06_sol.pdf``), tal como las transcribieron los ficheros
antiguos. Ningun esperado sale del motor. CONTRASTADO el 2026-11-15 con los PDF descargados del manifiesto (82/82 huellas OK)
leyendo el texto de las 7 soluciones de otono 2009 (diagnostic_soln, exam1_s06_sol, exam1_s08_sol, exam2_s08_sol, exam1_sol,
exam2_sol, exam2_s06_sol): las cifras de este fichero coinciden con las impresas (diagnostico R = 40 ohm incluido: el enunciado da
20,4). CORRECCION de la lectura: en S08 e1 P1b el ENUNCIADO da phi_m = 0,3 V y phi_p = -0,36 V (N_Ap = 1e16): los dopados que se
pasan al motor reproducen esos potenciales, no son una deduccion ciega; en S08 e1 P3a el enunciado da N_D1 = 1e20 y N_A3 = 1e17
(ver test_circuits_mit_ocw_6012_pdf_motor.py).

Convenios (los de los enunciados): ni = 1e10 cm^-3, regla de 60 mV por decada (``phi_decada``), kT/q = 25 mV en las exponenciales.

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): este fichero es el UNICO registro de estos examenes
(se retiraron ``test_circuits_mit_ocw_6012.py`` y ``test_circuits_mit_ocw_6012_examenes.py``, que repetian apartados). Los apartados
que la prueba calculaba por su cuenta (pendientes de perfiles, biseccion de K o del dopado, movilidad deducida de K, R = rho L/(W t),
sumas de corrientes) son PARCIALES; diag P2 (EDO con A y B simbolicos, que la prueba sustituia por A = 3 y B = 6) es NO SOPORTADO.
Los apartados de formula impresa estan en ``..._formulas_motor.py`` (PARCIALES), F09 e1 P2 en ``..._mathlab_motor.py`` y S08 e1 P3a,
S08 e2 P3, F09 e2 P1a y P3 en ``..._pdf_motor.py``: aqui no se repiten.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.units import parse_quantity as q

NI = "1e16"          # 1e10 cm^-3 en m^-3
DEC = "0.06 V"       # regla de 60 mV por decada


def _cm3(x):          # cm^-3 -> m^-3 como cadena
    return f"{x * 1e6:.12g}"


CATALOGO = {
    "diag P1": ("diagnostico F09 P1: vOUT = -10 vIN/22 (circuito de la figura de la solucion)", "motor: solucion_mna con vIN simbolica"),
    "diag P2": ("diagnostico F09 P2: c(t) = (B/A)(1-e^-At)", "NO SOPORTADO: el Math Lab no resuelve la EDO con A y B simbolicos"),
    "exam1 S06 P1a": ("sigma = 0,96 S/cm, n0 = 1e4, phi_p = -0,36 V", "motor: calc_semiconductor/calc_pn_potenciales (mu del enunciado)"),
    "exam1 S06 P1b": ("R = 1,04e6 ohm, J = 19,2 A/cm2", "PARCIAL: R = rho L/(W t) y J = sigma E los calcula la prueba"),
    "S08 e1 P1a n0": ("n0 = 1e3 cm^-3", "motor: calc_semiconductor"),
    "S08 e1 P1b": ("VFB0 = -0,66 V; con Qox, -0,83 V", "PARCIAL: el enunciado da phi_m y phi_p; la prueba los convierte en dopados para calc_vfb"),
    "S08 e1 P1c": ("phi_bi = 0,78 V", "motor: calc_pn_potenciales"),
    "S08 e1 P2a": ("J_e = -0,32; J_h = 9,6 A/cm2; I3 = 0,93 mA", "PARCIAL: la prueba deriva dp/dx de los perfiles y suma las corrientes"),
    "S08 e2 P2ab": ("VGS = 6 V, K = 0,8 mA/V2, K VDSsat = 4e-3 S", "PARCIAL: K por biseccion en la prueba y VGS = Vov + VT"),
    "S08 e2 P2cd": ("Qn(0) = 1,75e-6, Qn(L) = 8,75e-7 C/cm2; v(0) = 8,57e5, v(L) = 1,71e6 cm/s", "PARCIAL: la movilidad la deduce la prueba de K"),
    "F09 e1 P1a": ("N_D = 3,9e13 cm^-3 (4e13), p0 = 2,56e6 cm^-3", "PARCIAL: el dopado lo busca la prueba por biseccion"),
    "F09 e2 P1c": ("ID = 1,65 uA, gm = 1,5 uS, go = 1,1 uS, RL ~ 900 k, Av ~ -0,7", "PARCIAL: la prueba deriva ID(VGS, VDS) y fija RL; el motor solo resuelve la red lineal"),
    "S06 e2 P3a": ("VFB = -0,84 V (puerta n+ 1e19, sustrato p 1e15)", "motor: calc_vfb"),
}
PARCIALES = {k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")}


def _bisect(f, lo, hi, objetivo, n=200):
    """Raiz monotona de f(x) = objetivo en [lo, hi] (escala log). Solo en pruebas PARCIALES."""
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
def test_diag_p1_red_lineal_con_fuente_dependiente():
    """R1 = R2 = 1 k, R3 = R4 = 10 k, fuente de corriente controlada iB = -A vA (A = 1 mS, vA la tension en R2)."""
    c = Circuit("diag1")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "c"}))
    c.add(Component("R3", "R", q("10 kohm"), {"1": "c", "2": "0"}))
    c.add(Component("G1", "G", q("1 mS"), {"+": "c", "-": "d"}, {"cp": "b", "cn": "c"}))
    c.add(Component("R4", "R", q("10 kohm"), {"1": "d", "2": "0"}))
    s = MS.solucion_mna(c, {"V1": "vIN"})
    assert s is not None and s.estado == "SOLVED", s
    assert s.tensiones["d"].texto == "-5/11*vIN"                                              # oficial: vOUT = -10 vIN / 22


def test_exam1_s06_p1a_semiconductor():
    # B = 2e16, As = 1e16 cm^-3; mu_e = 1600, mu_h = 600 cm2/Vs (enunciado); ni = 1e10 cm^-3
    r = D.calc_semiconductor("300 K", "1e22", "2e22", ni=NI, mu_n="0.16", mu_p="0.06")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["sigma"]) * 1e-2 == pytest.approx(0.96, abs=0.005)                  # oficial: 0,96 S/cm
    assert float(r.valor["n"]) * 1e-6 == pytest.approx(1e4, rel=1e-3)                         # oficial: n0 = 1e4 cm^-3
    pn = P.calc_pn_potenciales("1e22", "1e22", ni=NI, phi_decada=DEC)
    assert float(pn.valor["phi_p"]) == pytest.approx(-0.36, abs=1e-9)                         # oficial: -0,36 V


def test_exam1_s06_p1b_resistencia_y_densidad_de_corriente_parcial():
    r = D.calc_semiconductor("300 K", "1e22", "2e22", ni=NI, mu_n="0.16", mu_p="0.06")
    rho_cm = float(r.valor["rho"]) * 100
    assert rho_cm * 0.1 / (1e-3 * 1e-4) == pytest.approx(1.04e6, rel=5e-3)                    # oficial: 1,04e6 ohm
    assert (1 / rho_cm) * 20 == pytest.approx(19.2, rel=2e-3)                                 # oficial: 19,2 A/cm2


# ----------------------------------------------------------- examen 1 S08
def test_s08_e1_p1a_n0_por_el_motor():
    r = D.calc_semiconductor("300 K", "0", _cm3(1e17), ni=NI)
    assert float(r.valor["n"]) * 1e-6 == pytest.approx(1e3, rel=1e-3)                         # oficial: n0 = 1e3 cm^-3


def test_s08_e1_p1b_vfb_con_y_sin_carga_en_el_oxido_parcial():
    base = P.calc_vfb(_cm3(1e15), "n", _cm3(1e16), "p", ni=NI, phi_decada=DEC)
    assert float(base.valor["VFB"]) == pytest.approx(-0.66, abs=5e-3)                         # oficial: -0,66 V
    con_q = P.calc_vfb(_cm3(1e15), "n", _cm3(1e16), "p", ni=NI, phi_decada=DEC,
                       qox="2e-4", tox="3e-8", eps_ox="3.5e-11")
    assert float(con_q.valor["VFB"]) == pytest.approx(-0.83, abs=5e-3)                        # oficial: -0,83 V


def test_s08_e1_p1c_phi_bi_del_diodo():
    r = P.calc_pn_potenciales(_cm3(1e17), _cm3(1e16), ni=NI, phi_decada=DEC)
    assert float(r.valor["phi_B"]) == pytest.approx(0.78, abs=1e-6)                           # oficial: 0,78 V
    assert float(r.valor["phi_n"]) == pytest.approx(0.36, abs=1e-6)
    assert float(r.valor["phi_p"]) == pytest.approx(-0.42, abs=1e-6)


def test_s08_e1_p2a_corrientes_de_difusion_parcial():
    je = P.calc_transporte("0.16", dpdx=f"{(0 - 1e13) / 2e-4 * 1e8:.12g}", vt="0.025 V", portador="n")
    assert je.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-transporte
    jh = P.calc_transporte("0.06", dpdx=f"{(1e14 - 5e14) / 1e-4 * 1e8:.12g}", vt="0.025 V")
    je_a_cm2 = float(je.valor["J_dif"]) * 1e-4
    jh_a_cm2 = float(jh.valor["J_dif"]) * 1e-4
    assert je_a_cm2 == pytest.approx(-0.32, rel=2e-3)                                         # oficial: -0,32 A/cm2
    assert jh_a_cm2 == pytest.approx(9.6, rel=2e-3)                                           # oficial: 9,6 A/cm2
    assert 1e-4 * (je_a_cm2 + jh_a_cm2) == pytest.approx(0.93e-3, abs=5e-6)                  # oficial: 0,93 mA


# ----------------------------------------------------------- examen 2 S08, P2 (MOSFET)
def test_s08_e2_p2_a_b_k_y_gm_parcial():
    k_motor = _bisect(lambda k: -float(D.calc_mos_ps("10 mA", f"{k:.12g}", "1 V").valor["Vov"]), 1e-5, 1e-1, -5.0)
    r = D.calc_mos_ps("10 mA", f"{k_motor:.12g}", "1 V")
    assert float(r.valor["Vov"]) + 1.0 == pytest.approx(6.0, abs=1e-9)                        # oficial: VGS = 6 V
    assert 2 * k_motor == pytest.approx(0.8e-3, rel=1e-9)                                     # oficial: K = 0,8 mA/V2
    assert 2 * k_motor * 5.0 == pytest.approx(4e-3, rel=1e-9)                                 # oficial: K VDSsat = 4e-3 S


def _canal(vds):
    k_mit = 0.8e-3
    cox, w, l = 3.5e-3, 5e-5, 1e-6
    mu = k_mit * l / (w * cox)
    return P.calc_mos_canal(f"{cox}", f"{w}", f"{l}", f"{mu:.12g}", "6 V", f"{vds} V", vt="1 V")


def test_s08_e2_p2_c_d_cargas_y_velocidades_parcial():
    r = _canal(2.5)
    assert r.valor["region"] == "lineal"
    assert float(r.valor["Qn0"]) * 1e-4 == pytest.approx(1.75e-6, rel=1e-9)                   # oficial: 1,75e-6 C/cm2
    assert float(r.valor["QnL"]) * 1e-4 == pytest.approx(8.75e-7, rel=1e-9)                   # oficial: 8,75e-7 C/cm2
    assert float(r.valor["ID"]) == pytest.approx(7.5e-3, rel=1e-9)                            # oficial: 7,5 mA
    assert float(r.valor["v0"]) * 100 == pytest.approx(8.57e5, rel=2e-3)                      # oficial: 8,57e5 cm/s
    assert float(r.valor["vL"]) * 100 == pytest.approx(1.71e6, rel=3e-3)                      # oficial: 1,71e6 cm/s


# ----------------------------------------------------------- examen 1 F09
def test_f09_e1_p1a_dopado_desde_la_resistividad_parcial():
    def rho_cm(nd_cm3):
        return float(D.calc_semiconductor("300 K", _cm3(nd_cm3), "0", ni=NI, mu_n="0.16").valor["rho"]) * 100
    nd = _bisect(rho_cm, 1e11, 1e17, 100.0)
    assert nd == pytest.approx(3.9e13, rel=0.03)                                              # oficial: 3,9e13 (4e13) cm^-3
    p0 = float(D.calc_semiconductor("300 K", _cm3(nd), "0", ni=NI, mu_n="0.16").valor["p"]) * 1e-6
    assert p0 == pytest.approx(2.56e6, rel=0.03)                                              # oficial: 2,56e6 cm^-3


# ----------------------------------------------------------- examen 2 F09
def test_f09_e2_p1_c_ganancia_del_amplificador_parcial():
    """ID = 1e-7 (10 VGS + 1) VDS; Q: VGS = 1 V, VDS = 1,5 V. La prueba deriva gm y go y fija RL = VDS/ID."""
    from _ml_eval import derivada
    gm, go = (derivada("1e-7*(10*g+1)*v", var, {"g": 1.0, "v": 1.5}) for var in ("g", "v"))
    i0 = 1e-7 * 11 * 1.5
    assert gm == pytest.approx(1.5e-6, rel=1e-9) and go == pytest.approx(1.1e-6, rel=1e-9)   # oficial: gm = 1,5 uS, go = 1,1 uS
    c = Circuit("eq")
    c.add(Component("V1", "V", q("1 V"), {"+": "g", "-": "0"}))
    c.add(Component("G1", "G", q(f"{gm:.6e} S"), {"+": "0", "-": "d"}, {"cp": "g", "cn": "0"}))
    c.add(Component("R1", "R", q(f"{1 / go:.6f} ohm"), {"1": "d", "2": "0"}))
    c.add(Component("R2", "R", q(f"{1.5 / i0:.6f} ohm"), {"1": "d", "2": "0"}))
    s = MS.solucion_mna(c, {})
    assert float(s.tensiones["d"].evalua({})) == pytest.approx(-0.7, abs=0.03)                # oficial: Av ~ -0,7


# ----------------------------------------------------------- examen 2 S06
def test_s06_e2_p3a_vfb_puerta_n_mas():
    r = P.calc_vfb(_cm3(1e19), "n", _cm3(1e15), "p", ni=NI, phi_decada=DEC)
    assert float(r.valor["VFB"]) == pytest.approx(-0.84, abs=1e-9)                            # oficial: -0,84 V


# ----------------------------------------------------------- catalogo
def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(CATALOGO) == len(ok) + len(ns) + len(PARCIALES)
    assert (len(ok), len(PARCIALES), len(ns)) == (5, 7, 1)
