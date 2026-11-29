# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012: Quiz 2 (spr01, fall05) y finales (spr01, fall05) resueltos POR EL MOTOR y comparados con la solucion oficial
(AGENTS.md, regla 11).

Esperados = cifras impresas en las soluciones manuscritas oficiales (``q2_spr01_soln``, ``q2_soln``, ``final_spr01_soln``, ``final_soln``;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). Ningun esperado sale del motor. Los circuitos se construyen con los datos del
enunciado y los resuelve el MOTOR (``solve_nonlinear_dc``, ``solve_small_signal_ac`` o una calculadora). Se reutilizan los
constructores de circuito de ``test_circuits_motor_vs_ocw_6012.py``.

Estados por apartado (ver CATALOGO, que se cuenta al final):
  OK = el motor resuelve y coincide; DISCREPANCIA = el motor resuelve y NO coincide (``xfail`` estricto: pasa a fallo si algun dia coincide);
  NO SOPORTADO = el motor no tiene entrada para ese apartado (o es croquis/texto).
Las tolerancias son las de la precision con la que la solucion imprime cada cifra.
"""

from __future__ import annotations

import math

import pytest

import test_circuits_motor_vs_ocw_6012 as H            # constructores de circuito (tests/ esta en sys.path con rootdir prepend)
from academic_core.domain.circuits.ac import ACStatus, magnitude, solve_small_signal_ac
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F
from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc

OK, DISC, NS = "OK", "DISCREPANCIA", "NO SOPORTADO"
CATALOGO = {
    # ---- Quiz 2 primavera 2001
    ("q2_spr01", "P1(a)"): (OK, "Wp/Wn=3,6 -> VM=2,5 V (barrido DC del motor)"),
    ("q2_spr01", "P1(b)"): (NS, "retardo tp de un inversor: el motor no modela cargas de transitorio MOS"),
    ("q2_spr01", "P1(c) Av"): (DISC, "oficial |Av|=11,7; motor 14,6 (el impreso omite 1+lambda*Vds)"),
    ("q2_spr01", "P1(d)"): (NS, "croquis"),
    ("q2_spr01", "P2"): (NS, "lectura de graficas"),
    ("q2_spr01", "P3"): (NS, "modelo de dos terminales dibujado"),
    ("q2_spr01", "P4"): (OK, "NMOS con carga resistiva mal conectado"),
    ("q2_spr01", "P5 tau,Qp,Cdif"): (OK, "calc_capacidad_difusion (diodo corto)"),
    ("q2_spr01", "P5 p(xn), v, flujo"): (NS, "el motor no da concentracion de minoritarios ni flujo en el borde de la base"),
    # ---- Quiz 2 otono 2005
    ("q2_fall05", "P1(a)-(c)"): (OK, "calc_mos_canal en lineal: Qn(L), v=mu*VDS/L"),
    ("q2_fall05", "P1 sat (VT, Qn0, v0)"): (OK, "calc_mos_canal con ID=1 mA"),
    ("q2_fall05", "P1 VT figura"): (DISC, "oficial VT=0,11 V leido de la figura; el motor da ~0,075 V con los datos del enunciado"),
    ("q2_fall05", "P2"): (NS, "lectura de graficas / razonamiento"),
    ("q2_fall05", "P3 escalado de rd, Cd"): (NS, "sin modelo de diodo de base corta con escalado de area/dopado/espesor"),
    ("q2_fall05", "P4 energia de conmutacion"): (NS, "el motor no calcula energia/potencia de conmutacion de un inversor"),
    # ---- Final primavera 2001
    ("final_spr01", "P1(a)"): (NS, "croquis"),
    ("final_spr01", "P1(b) mu*Cox"): (NS, "sin inversion de gm en lineal para mu*Cox"),
    ("final_spr01", "P2 BiCMOS"): (NS, "potencia, cota de RD y excursion de un BiCMOS: sin entrada"),
    ("final_spr01", "P3 Ai dos etapas"): (NS, "no se reconstruyo el amplificador de corriente de dos etapas en el motor"),
    ("final_spr01", "P4"): (NS, "tabla cualitativa"),
    ("final_spr01", "P5(a) VGG"): (OK, "polarizacion del complementario"),
    ("final_spr01", "P5(b) Av"): (DISC, "oficial -1,2; motor -1,82 (el impreso toma gm sin 1+lambda*VDS)"),
    ("final_spr01", "P5(c) fH"): (DISC, "oficial 4,4 GHz (circuito abierto); motor 4,77 GHz (-3 dB exacto)"),
    ("final_spr01", "P5(d) excursion"): (NS, "excursion del nodo de salida con triodo: sin entrada"),
    # ---- Final otono 2005
    ("final_fall05", "P1 Av, Rin"): (OK, "amplificador de 50 ohm"),
    ("final_fall05", "P1 fH"): (OK, "79 MHz"),
    ("final_fall05", "P2(c) VFB"): (OK, "calc_mos_estructura con phi_g=0,55 V"),
    ("final_fall05", "P2(d) Ic"): (NS, "corriente de colector del BJT lateral desde la fisica: sin entrada"),
    ("final_fall05", "P2(e) tau"): (OK, "calc_capacidad_difusion"),
    ("final_fall05", "P2(f) xd, Ic'"): (DISC, "2026-11-28: xd = 0,037 um coincide (calc_mos_vaciamiento); Ic' = 0,13 uA impreso frente a 0,12 uA (la solucion divide por 2,3e-8 y no por su AE(2d) = 2,5e-8). 2026-11-29: el AE recortado lo calcula la prueba: PARCIAL en test_circuits_mit_ocw_6012_final_fall05_motor2.py"),
    ("final_fall05", "P2(g) VT cuerpo"): (OK, "2026-11-28: calc_vt_cuerpo con los datos impresos (VT0 = 0,6, gamma = 0,79, 2phi = 0,8) da 0,247 V; antes calc_umbral_mos rechazaba VSB<0"),
    ("final_fall05", "P3 gm6"): (OK, "calc_mos_ps"),
    ("final_fall05", "P3 resto"): (NS, "el circuito de la figura no esta reconstruido"),
    ("final_fall05", "P4 DRAM"): (NS, "escritura/lectura de celda DRAM: sin entrada"),
}

_v = H.v_nodo


# ============================== Quiz 2 primavera 2001 ==============================
def test_q2_spr01_p1a_vm_con_wp_wn_3_6():
    """Oficial: Wp/Wn = 3,6 da VM = 2,5 V. El motor, con ese cociente, cruza Vout = Vin cerca de 2,5 V."""
    wn, wp = 1.5, 1.5 * 3.6
    def inv(vin):
        c = H.Circuit("inv")
        c.add(H.vs("V1", "dd", "0", 5.0)); c.add(H.vs("V2", "g", "0", vin))
        c.add(H.mos("M1", "o", "g", "0", "0", "NMOS", H.MUN * H.COX * wn, 0.5, 0.1))
        c.add(H.mos("M2", "o", "g", "dd", "dd", "PMOS", H.MUP * H.COX * wp, 1.0, 0.1))
        c.add(H.res("R9", "o", "0", 1e12))
        return c
    lo, hi = 2.0, 3.0
    for _ in range(30):
        mid = (lo + hi) / 2
        sol = solve_nonlinear_dc(inv(mid))
        assert sol.status == NonlinearStatus.CONVERGED
        lo, hi = (mid, hi) if _v(sol, "o") > mid else (lo, mid)
    assert (lo + hi) / 2 == pytest.approx(2.5, abs=0.01)


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: oficial |Av|=11,7 (omite 1+lambda*Vds); el motor da 14,6")
def test_q2_spr01_p1c_ganancia_oficial_vs_motor():
    sol = solve_small_signal_ac(H._inversor(2.5, ac=True), "1 kHz")
    assert sol.status == ACStatus.SOLVED
    assert float(magnitude(sol.voltage_of("o"))) / 1e-3 == pytest.approx(11.7, rel=0.02)


def test_q2_spr01_p4_nmos_carga_resistiva_mal_conectado():
    c = H.Circuit("mis")
    c.add(H.vs("V1", "dd", "0", 5.0)); c.add(H.vs("V2", "g", "0", 5.0))
    c.add(H.mos("M1", "dd", "g", "o", "0", "NMOS", 250e-6, 1.0)); c.add(H.res("R1", "o", "0", 1000))
    sol = solve_nonlinear_dc(c)
    assert sol.status == NonlinearStatus.CONVERGED
    assert _v(sol, "o") == pytest.approx(1.1, abs=0.05)                         # impreso 1,1 V
    c2 = H.Circuit("cut")
    c2.add(H.vs("V1", "dd", "0", 5.0)); c2.add(H.vs("V2", "g", "0", 0.0))
    c2.add(H.mos("M1", "dd", "g", "o", "0", "NMOS", 250e-6, 1.0)); c2.add(H.res("R1", "o", "0", 1000))
    assert _v(solve_nonlinear_dc(c2), "o") == pytest.approx(0.0, abs=1e-9)    # impreso VOUT = 0 (corte)


def test_q2_spr01_p5_diodo_corto_tau_qp_cdif():
    # W' = 1e-4 cm = 1e-6 m; Dp = 10 cm^2/s = 1e-3 m^2/s; IF = 100 uA. Oficial: tau = 5e-10 s, Qp = 5e-14 C, Cdif = 2e-12 F
    r = X.calc_capacidad_difusion(None, "100 uA", ancho_neutro="1e-6 m", d="1e-3 m2/s", l_difusion="1 mm")
    assert float(r.valor["Q"]) == pytest.approx(5e-14, rel=1e-6)
    assert float(r.valor["Cd"]) == pytest.approx(2e-12, rel=0.05)              # el motor usa kT/q a 300 K (25,85 mV), la solucion 25 mV


# ============================== Quiz 2 otono 2005 ==============================
_COX, _W, _L, _MU = "6.9e-3", "2.5e-6", "2.5e-7", "0.025"                       # SI (Cox 6,9e-7 F/cm^2; W 2,5e-4 cm; L 0,25e-4 cm; mu 250 cm^2/Vs)


def test_q2_fall05_p1_abc_canal_lineal():
    r = F.calc_mos_canal(_COX, _W, _L, _MU, "1.11 V", "0.1 V", vt="0.11 V")
    assert r.valor["region"] == "lineal"
    assert float(r.valor["QnL"]) * 1e-4 == pytest.approx(6.2e-7, rel=0.01)       # impreso |Qn(L)| = 6,2e-7 C/cm^2
    assert float(r.valor["v_media"]) * 100 == pytest.approx(1e6, rel=1e-9)       # impreso v = mu*VDS/L = 1e6 cm/s


def test_q2_fall05_p1_saturacion_vt_qn0_v0():
    r = F.calc_mos_canal(_COX, _W, _L, _MU, "1.35 V", "1.8 V", id_="1e-3")
    assert r.valor["region"] == "saturación"
    assert float(r.valor["Vt"]) == pytest.approx(0.27, abs=0.005)               # impreso VT = 0,27 V
    assert float(r.valor["Qn0"]) * 1e-4 == pytest.approx(7.5e-7, rel=0.01)       # impreso |Qn(0)| = 7,5e-7 C/cm^2
    assert float(r.valor["v0"]) * 100 == pytest.approx(5.3e6, rel=0.02)          # impreso v(0) = 5,3e6 cm/s


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: oficial VT=0,11 V (leido de la figura C-V); el motor da ~0,075 V con los datos del enunciado")
def test_q2_fall05_p1_vt_oficial_vs_motor():
    r = F.calc_mos_estructura("1e23", "5e-9", phi_g="0.55 V", vt="0.025 V", ni="1e16", eps_s="1.05e-10", eps_ox="3.45e-11")
    # phi_g = 0,55 V da VFB ~ -0,95 V (la figura imprime -0,97 V): diferencia de ~20 mV declarada
    assert float(r.valor["Vt"]) == pytest.approx(0.11, abs=0.01)


# ============================== Final primavera 2001 ==============================
def test_final_spr01_p5a_vgg_cero_da_vout_cero():
    sol = solve_nonlinear_dc(H._complementario(ac=False))
    assert sol.status == NonlinearStatus.CONVERGED
    assert _v(sol, "o") == pytest.approx(0.0, abs=1e-6)                         # impreso VGG = 0 V -> VOUT = 0 V


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: oficial Av=-1,2 (gm sin 1+lambda*VDS); el motor da -1,82")
def test_final_spr01_p5b_ganancia_oficial_vs_motor():
    sol = solve_small_signal_ac(H._complementario(), "1 kHz")
    assert float(sol.voltage_of("o").re) / 1e-3 == pytest.approx(-1.2, rel=0.05)


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: oficial fH=4,4 GHz (constantes de tiempo de circuito abierto); el motor da 4,77 GHz")
def test_final_spr01_p5c_ancho_de_banda_oficial_vs_motor():
    c = H._complementario(con_c=True)
    def h(f):
        return float(magnitude(solve_small_signal_ac(c, f"{f:.6e} Hz").voltage_of("o"))) / 1e-3
    h0, lo, hi = h(1e3), 1e8, 1e12
    for _ in range(40):
        m = math.sqrt(lo * hi)
        lo, hi = (m, hi) if h(m) > h0 / math.sqrt(2) else (lo, m)
    assert math.sqrt(lo * hi) == pytest.approx(4.4e9, rel=0.05)


# ============================== Final otono 2005 ==============================
def _amp50_motor():
    c = H._amp50(con_c=True)
    dc = solve_nonlinear_dc(H._dc_sin_acoplos(c), limit_junctions=True)
    assert dc.status == NonlinearStatus.CONVERGED
    return c, dc


def test_final_fall05_p1_ganancia_rin_y_ancho_de_banda():
    c, dc = _amp50_motor()
    def h(f, nodo="y"):
        s = solve_small_signal_ac(c, f"{f:.6e} Hz", dc_result=dc)
        assert s.status == ACStatus.SOLVED
        return float(magnitude(s.voltage_of(nodo))) / 1e-3
    h0 = h(1e6)
    assert h0 == pytest.approx(25.0, rel=0.02)                                  # impreso ganancia R/200 = 25
    div = h(1e6, "e1")
    assert 50 * div / (1 - div) == pytest.approx(50.0, rel=0.03)               # impreso Rin = 50 ohm
    lo, hi = 1e6, 1e10
    for _ in range(40):
        m = math.sqrt(lo * hi)
        lo, hi = (m, hi) if h(m) > h0 / math.sqrt(2) else (lo, m)
    assert math.sqrt(lo * hi) == pytest.approx(79e6, rel=0.05)                  # impreso f = 79 MHz


def test_final_fall05_p2c_vfb_del_bjt_lateral():
    r = F.calc_mos_estructura("1e23", "15e-9", phi_g="0.55 V", vt="0.025 V", ni="1e16")
    assert float(r.valor["VFB"]) == pytest.approx(-0.95, abs=0.01)             # impreso VFB = -0,95 V


def test_final_fall05_p2e_tiempo_de_transito():
    r = X.calc_capacidad_difusion(None, "1 uA", ancho_neutro="0.15e-6 m", d="2e-3 m2/s", l_difusion="1 mm")
    assert float(r.valor["Q"]) / 1e-6 == pytest.approx(5.6e-12, rel=0.01)       # Q = tau*I -> tau impreso 5,6 ps


def test_final_fall05_p2g_umbral_con_el_cuerpo_en_directa():
    """Oficial VT' = 0,25 V con VBS = +0,6 V (directa). 2026-11-28: el motor ya lo admite (antes fallaba cerrado).
    Con los datos que imprime la solucion (VT0 = 0,6 V, gamma = 0,79, 2phi = 0,8 V) da 0,247 V. Con la fisica de
    calc_umbral_mos (Na = 1e17, tox = 15 nm, VFB = -0,95 V) da 0,266 V: 2phi_F fisico es 0,833 V, no 0,8."""
    r = X.calc_vt_cuerpo("0.6 V", "0.79", "0.8 V", "0.6 V")
    assert r.sello.veredicto == "verificado" and float(r.valor["Vt"]) == pytest.approx(0.25, abs=0.005)
    f = X.calc_umbral_mos("1e17 cm-3", "15 nm", "-0.6 V", vfb="-0.95 V", ni="1e10 cm-3")
    assert f.sello.veredicto == "verificado"
    assert float(f.valor["gamma"]) == pytest.approx(0.79, abs=0.005) and float(f.valor["Vt"]) == pytest.approx(0.266, abs=0.002)


def test_final_fall05_p2f_profundidad_de_vaciamiento():
    """Oficial xd = 0,037 um con Cox = 2,3e-7 F/cm2, gamma = 0,79, V_GB = -0,6 V y V_FB = -0,95 V (resta el motor)."""
    r = X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", "-0.6 V", eps_s="11.9", vfb="-0.95 V")
    assert r.sello.veredicto == "verificado" and float(r.valor["xd"]) * 1e6 == pytest.approx(0.037, rel=0.02)


def test_final_fall05_p3_gm6():
    # W/L = 50/1, mu_p Cox = 50 uA/V^2 -> K = (1/2) mu Cox W/L = 1,25 mA/V^2 (ID = K Vov^2), ID = 100 uA. Oficial gm6 = 707 uS
    from academic_core.domain.circuits.circuits import calc_dispositivos as D
    r = D.calc_mos_ps("100 uA", "1.25m", "1 V", lam="0.01")
    assert float(r.valor["gm"]) == pytest.approx(707e-6, rel=1e-3)


def test_catalogo_cuenta_honestamente():
    n = {k: sum(1 for v in CATALOGO.values() if v[0] == k) for k in (OK, DISC, NS)}
    assert len(CATALOGO) == sum(n.values()) == 34
    assert (n[OK], n[DISC], n[NS]) == (12, 5, 17)          # 2026-11-28: P2(f) y P2(g) de otono 2005
