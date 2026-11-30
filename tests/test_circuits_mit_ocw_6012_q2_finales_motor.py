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

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): los apartados con fichero propio ya no se repiten
aqui (q2 primavera 2001 -> ``..._q2_spr01_motor.py``; q2 otono 2005 P3-P4 -> ``..._q2_fall05_motor2.py``; final primavera 2001 P3 ->
``..._final_spr01_motor.py``; final otono 2005 P2(d)(f)(g), P3, P4 -> ``..._final_fall05_motor2.py``). Lo que la prueba antigua hacia por su
cuenta (Kp = muCox W/L, Cox de tox, biseccion de VM y de f-3dB, Rin por un divisor, VGG dado en vez de buscado) ahora lo hace el motor
(``componente_mos``, ``calc_mos_canal`` con tox, ``entrada_para_salida``, ``frecuencia_corte``, ``impedancia_entrada``) o queda PARCIAL.
"""

from __future__ import annotations

import pytest

import test_circuits_motor_vs_ocw_6012 as H            # constructores de circuito (tests/ esta en sys.path con rootdir prepend)
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F
from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc

OK, DISC, NS, PAR = "OK", "DISCREPANCIA", "NO SOPORTADO", "PARCIAL"
CATALOGO = {
    # ---- Quiz 2 otono 2005
    ("q2_fall05", "P1(a)-(c)"): (OK, "calc_mos_canal en lineal (Cox de tox lo calcula el motor; VT = 0,11 V leido de la figura del enunciado)"),
    ("q2_fall05", "P1(d)-(f)"): (OK, "calc_mos_canal con ID = 1 mA"),
    ("q2_fall05", "P1 VT figura"): (DISC, "oficial VT=0,11 V leido de la figura; el motor da ~0,075 V con los datos del enunciado"),
    ("q2_fall05", "P2"): (NS, "lectura de graficas / razonamiento"),
    # ---- Final primavera 2001
    ("final_spr01", "P1(b) mu*Cox"): (NS, "sin inversion de gm en lineal para mu*Cox"),
    ("final_spr01", "P5(a) VGG"): (OK, "entrada_para_salida sobre el amplificador complementario (componente_mos con muCox y W/L)"),
    ("final_spr01", "P5(b) Av"): (OK, "el modelo Gmo = 1,6 mS, Rout = 3,1 k que da el enunciado, con RS y RL, resuelto por resolver_dc"),
    ("final_spr01", "P5(b) Av con el modelo completo"): (DISC, "el circuito completo da -1,82 (gm con 1 + lambda VDS) frente a -1,2"),
    ("final_spr01", "P5(c) tau Cgs, Cdb"): (OK, "constantes_tiempo_circuito_abierto sobre el modelo Gmo/Rout del enunciado con las C de los dispositivos"),
    ("final_spr01", "P5(c) tau Cgd y fH"): (DISC, "la solucion usa tau_gd = Rs Cgd (1 + |Av|) (2,2 y 4,4 ps; fH 4,4 GHz); la R exacta del metodo es "
                                                 "Rs + R'out + Gm Rs R'out (2,97 y 5,93 ps; fH 4,16 GHz)"),
    ("final_spr01", "P5(d) quien limita y simetria"): (OK, "excursion_salida (gran senal): el nMOS limita la bajada y el pMOS la subida, simetricas"),
    ("final_spr01", "P5(d) excursion"): (DISC, "la solucion linealiza (dVin = VT/(1+|Av|), |Av| = 1,2): 1,1 V; el punto de trabajo completo da 1,29 V"),
    # ---- Final otono 2005
    ("final_fall05", "P1 Av, Rin, fH"): (PAR, "I1 = 0,5 mA, R = 5 k e I2 = 1 mA son las respuestas de 1d y 1g que la prueba da al motor; Cmu1 + Cmu2 los suma la prueba"),
    ("final_fall05", "P2(c) VFB"): (OK, "calc_mos_estructura con phi_g=0,55 V"),
    ("final_fall05", "P2(e) tau"): (OK, "calc_capacidad_difusion"),
}
PARCIALES = {k for k, v in CATALOGO.items() if v[0] == PAR}

_v = H.v_nodo


# ============================== Quiz 2 otono 2005 ==============================
_CANAL = dict(cox=None, w="2.5 um", l="0.25 um", mu="0.025", tox="5 nm", eps_ox="3.45e-11")   # mu = 250 cm^2/Vs; eps_ox = 3,45e-13 F/cm


def test_q2_fall05_p1_abc_canal_lineal():
    r = F.calc_mos_canal(vgs="1.11 V", vds="0.1 V", vt="0.11 V", **_CANAL)
    assert r.valor["region"] == "lineal"
    assert float(r.valor["QnL"]) * 1e-4 == pytest.approx(6.2e-7, rel=0.01)       # impreso |Qn(L)| = 6,2e-7 C/cm^2
    assert float(r.valor["v_media"]) * 100 == pytest.approx(1e6, rel=1e-9)       # impreso v = 1e6 cm/s


def test_q2_fall05_p1_saturacion_vt_qn0_v0():
    r = F.calc_mos_canal(vgs="1.35 V", vds="1.8 V", id_="1e-3", **_CANAL)
    assert r.valor["region"] == "saturación"
    assert float(r.valor["Vt"]) == pytest.approx(0.27, abs=0.005)               # impreso VT = 0,27 V
    assert float(r.valor["Qn0"]) * 1e-4 == pytest.approx(7.5e-7, rel=0.01)       # impreso |Qn(0)| = 7,5e-7 C/cm^2
    assert float(r.valor["v0"]) * 100 == pytest.approx(5.3e6, rel=0.02)          # impreso v(0) = 5,3e6 cm/s


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: oficial VT=0,11 V (leido de la figura C-V); el motor da ~0,075 V con los datos del enunciado")
def test_q2_fall05_p1_vt_oficial_vs_motor():
    r = F.calc_mos_estructura("1e23", "5 nm", phi_g="0.55 V", vt="0.025 V", ni="1e16", eps_s="1.05e-10", eps_ox="3.45e-11")
    assert float(r.valor["Vt"]) == pytest.approx(0.11, abs=0.01)


# ============================== Final primavera 2001 ==============================
def _complementario(vgg="0 V"):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.mos_componente import componente_mos
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("p5")
    c.add(Component("V1", "V", q("5 V"), {"+": "dd", "-": "0"}))
    c.add(Component("V2", "V", q("-5 V"), {"+": "ss", "-": "0"}))
    c.add(Component("V3", "V", q(vgg), {"+": "src", "-": "0"}))                 # VGG (y la señal)
    c.add(Component("R1", "R", q("1 kohm"), {"1": "src", "2": "g"}))           # RS
    c.add(componente_mos("M1", "o", "g", "ss", vt="1 V", mu_cox="50 uA/V2", w="4 um", l="1 um", lam="0.1"))
    c.add(componente_mos("M2", "o", "g", "dd", polaridad="PMOS", vt="-1 V", mu_cox="25 uA/V2", w="8 um", l="1 um", lam="0.1"))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))             # RL
    return c


def test_final_spr01_p5a_vgg_para_vout_cero():
    from academic_core.domain.circuits.circuits.barrido_dc import entrada_para_salida
    r = entrada_para_salida(_complementario(), "V3", "o", "0", desde="-2", hasta="2")
    assert float(r.valor) == pytest.approx(0.0, abs=0.005)                     # oficial: VGG = 0 V


def test_final_spr01_p5b_ganancia_con_el_modelo_del_enunciado():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits import mna_simbolico as MS
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("p5b")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}))                 # vs
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "i"}))             # RS (sin corriente de puerta: vin = vs)
    c.add(Component("G1", "G", q("1.6 mS"), {"+": "0", "-": "o"}, {"cp": "i", "cn": "0"}))   # Gmo·vin
    c.add(Component("R2", "R", q("3.1 kohm"), {"1": "o", "2": "0"}))           # Rout
    c.add(Component("R3", "R", q("1 kohm"), {"1": "o", "2": "0"}))             # RL
    s = MS.solucion_mna(c, {"V1": "Vs"})
    assert s.estado == "SOLVED"
    assert float(s.tensiones["o"].evalua({"Vs": 1})) == pytest.approx(-1.2, abs=0.05)   # oficial: Av = -1,2


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA: el circuito completo (gm con 1 + lambda VDS) da -1,82 frente a -1,2")
def test_final_spr01_p5b_ganancia_con_el_circuito_completo():
    from academic_core.domain.circuits.ac import magnitude, solve_small_signal_ac
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = _complementario()
    c.components = [x if x.ref != "V3" else Component("V3", "V", q("0 V"), {"+": "src", "-": "0"}, {"ac_mag": q("1 V")}) for x in c.components]
    sol = solve_small_signal_ac(c, "1 kHz")
    assert -float(magnitude(sol.voltage_of("o"))) == pytest.approx(-1.2, abs=0.05)


# P5(c): modelo de pequena senal del enunciado (Gmo = 1,6 mS, Rout = 3,1 k, sin corriente de puerta) con RS y RL y las
# capacidades de los dos transistores: Cgs entre puerta y fuente (las fuentes estan en VDD y VSS: masa de senal), Cgd entre
# puerta y salida (drenadores) y Cdb entre salida y masa.
def _p5c():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("p5c")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}))                 # vs
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "i"}))             # RS
    c.add(Component("C1", "C", q("6 fF"), {"1": "i", "2": "0"}))               # Cgsn
    c.add(Component("C2", "C", q("12 fF"), {"1": "i", "2": "0"}))              # Cgsp
    c.add(Component("C3", "C", q("1 fF"), {"1": "i", "2": "o"}))               # Cgdn
    c.add(Component("C4", "C", q("2 fF"), {"1": "i", "2": "o"}))               # Cgdp
    c.add(Component("G1", "G", q("1.6 mS"), {"+": "0", "-": "o"}, {"cp": "i", "cn": "0"}))   # Gmo·vin
    c.add(Component("R2", "R", q("3.1 kohm"), {"1": "o", "2": "0"}))           # Rout
    c.add(Component("C5", "C", q("5 fF"), {"1": "o", "2": "0"}))               # Cdbn
    c.add(Component("C6", "C", q("10 fF"), {"1": "o", "2": "0"}))              # Cdbp
    c.add(Component("R3", "R", q("1 kohm"), {"1": "o", "2": "0"}))             # RL
    return c


def test_final_spr01_p5c_constantes_cgs_y_cdb():
    from academic_core.domain.circuits.circuits.respuesta_frecuencia import constantes_tiempo_circuito_abierto
    r = constantes_tiempo_circuito_abierto(_p5c())
    assert r.sello.startswith("R por 1 A")
    t = {k: float(v) * 1e12 for k, v in r.tau.items()}
    assert t["C1"] == pytest.approx(6.0, abs=0.05)                              # oficial: tau_gsn = 6e-12 s
    assert t["C2"] == pytest.approx(12.0, abs=0.05)                             # oficial: tau_gsp = 12e-12 s
    assert t["C5"] == pytest.approx(3.8, abs=0.05)                              # oficial: tau_dbn = 3,8e-12 s
    assert t["C6"] == pytest.approx(7.6, abs=0.05)                              # oficial: tau_dbp = 7,6e-12 s


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la solucion aproxima tau_gd = Rs Cgd (1+|Av|); el metodo exacto da Rs + R'out + Gm Rs R'out")
def test_final_spr01_p5c_constantes_cgd_y_fh():
    from academic_core.domain.circuits.circuits.respuesta_frecuencia import constantes_tiempo_circuito_abierto
    r = constantes_tiempo_circuito_abierto(_p5c())
    assert float(r.tau["C3"]) * 1e12 == pytest.approx(2.2, abs=0.05)            # oficial: tau_gdn = 2,2e-12 s
    assert float(r.tau["C4"]) * 1e12 == pytest.approx(4.4, abs=0.05)            # oficial: tau_gdp = 4,4e-12 s
    assert float(r.f_h) / 1e9 == pytest.approx(4.4, abs=0.05)                   # oficial: fH = 4,4 GHz


def test_final_spr01_p5d_quien_limita_la_excursion():
    from academic_core.domain.circuits.circuits.barrido_dc import excursion_salida
    r = excursion_salida(_complementario(), "V3", "o", ["M1", "M2"], desde="-3", hasta="3")
    assert (r.limita_min, r.limita_max) == ("M1", "M2")                         # oficial: el nMOS limita la bajada, el pMOS la subida
    assert float(r.v_max) == pytest.approx(-float(r.v_min), abs=1e-9)          # oficial: «complete symmetry»


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la solucion linealiza con |Av| = 1,2 (1,1 V); en gran senal el motor da 1,29 V")
def test_final_spr01_p5d_excursion():
    from academic_core.domain.circuits.circuits.barrido_dc import excursion_salida
    r = excursion_salida(_complementario(), "V3", "o", ["M1", "M2"], desde="-3", hasta="3")
    assert float(r.excursion) == pytest.approx(1.1, abs=0.05)                   # oficial: Vswing = 2 x 0,55 = 1,1 V


# ============================== Final otono 2005 ==============================
def test_final_fall05_p1_ganancia_rin_y_ancho_de_banda_parcial():
    """PARCIAL (ver CATALOGO): el diseño (I1, R, I2) son las respuestas de 1d y 1g y se dan al motor."""
    from academic_core.domain.circuits.ac import magnitude, solve_small_signal_ac
    from academic_core.domain.circuits.circuits.respuesta_frecuencia import frecuencia_corte, impedancia_entrada
    c = H._amp50(con_c=True)
    dc = solve_nonlinear_dc(H._dc_sin_acoplos(c), limit_junctions=True)
    assert dc.status == NonlinearStatus.CONVERGED
    h0 = float(magnitude(solve_small_signal_ac(c, "1 MHz", dc_result=dc).voltage_of("y"))) / 1e-3
    assert h0 == pytest.approx(25.0, rel=0.02)                                  # impreso ganancia 25 (de vin a vout)
    assert abs(impedancia_entrada(c, "x1", "R1", "1 MHz")) == pytest.approx(50.0, rel=0.03)   # impreso Rin = 50 ohm
    fc = frecuencia_corte(c, "y", f_ref="1 MHz", f_lo="1 MHz", f_hi="10 GHz")
    assert float(fc.f) == pytest.approx(79e6, rel=0.05)                         # impreso f = 79 MHz


def test_final_fall05_p2c_vfb_del_bjt_lateral():
    r = F.calc_mos_estructura("1e23", "5 nm", phi_g="0.55 V", vt="0.025 V", ni="1e16")
    assert float(r.valor["VFB"]) == pytest.approx(-0.95, abs=0.01)             # impreso VFB = -0,95 V


def test_final_fall05_p2e_tiempo_de_transito():
    r = X.calc_capacidad_difusion(None, "1 uA", ancho_neutro="0.15 um", d="20 cm2/s", l_difusion="1 mm")
    assert float(r.valor["tauF"]) * 1e12 == pytest.approx(5.6, rel=0.01)        # impreso tau = 5,6 ps


def test_catalogo_cuenta_honestamente():
    n = {k: sum(1 for v in CATALOGO.values() if v[0] == k) for k in (OK, DISC, NS, PAR)}
    assert len(CATALOGO) == sum(n.values()) == 15
    assert (n[OK], n[DISC], n[NS], n[PAR]) == (8, 4, 2, 1)
