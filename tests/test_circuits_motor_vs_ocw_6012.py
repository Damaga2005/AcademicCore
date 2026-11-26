# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""El MOTOR (MNA no lineal + pequena senal AC) frente a problemas de MIT 6.012 con oraculos independientes.

Diferencia con ``test_circuits_mit_ocw_6012_*.py``: aquellos prueban aritmetica y fisica propias; ESTE fichero llama al motor
(``solve_nonlinear_dc``, ``solve_small_signal_ac``, ``calc_pn``, ``calc_inversor_mos``) con los datos de los examenes y lo compara con
(i) un oraculo propio (bisecciones del modelo de Shockley-Hichman Level 1, formulas cerradas) y (ii) la cifra impresa.

Inventario (AGENTS.md):
- E1 inversor CMOS del Quiz 2 (2001) P1: tension de conmutacion VM y ganancia en VM -> probado DC y AC.
- E2 amplificador CMOS complementario del Final (2001) P5: polarizacion, ganancia cargada, ancho de banda -> probado.
- E3 NMOS con carga resistiva mal conectado (Quiz 2 2001 P4) y MOSFET del Quiz 2 (2005) P1(d) -> probado en DC.
- E4 union pn (Quiz 1 2001 P4) con ``calc_pn`` y ``calc_semiconductor`` -> probado; el motor usa constantes distintas
  (eps_s = 11,7 eps0, kT/q a 300 K, ni configurable) y se mide cuanto se separa de las cifras impresas.
- E5 inversor con ``calc_inversor_mos`` (sin modulacion de canal) -> probado frente a la formula cerrada de VM.
- No probado: el motor no modela cargas de transitorio de MOS ni capacidades de union sin tarjeta .MODEL: las capacidades de los
  amplificadores se anaden como condensadores explicitos.
"""

from __future__ import annotations

import math
from decimal import Decimal

import numpy as np
import pytest

from academic_core.domain.circuits.ac import ACStatus, magnitude, solve_small_signal_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity as Qn

KP_DIM = (-2, -4, 6, 3, 0, 0, 0)
LAM_DIM = (-1, -2, 3, 1, 0, 0, 0)
DIMLESS = (0, 0, 0, 0, 0, 0, 0)
COX = 3.45e-13 / 10e-7                                               # F/cm^2 (tox = 10 nm)

INVENTARIO = {
    "E1 inversor CMOS": "probado (DC y AC)", "E2 amplificador complementario": "probado", "E3 NMOS carga R / MOSFET Quiz2-2005": "probado (DC)",
    "E4 calc_pn / calc_semiconductor": "probado con diferencias de constantes medidas", "E5 calc_inversor_mos": "probado vs formula cerrada",
}


def _kp(x: float) -> Quantity:
    return Quantity(Decimal(repr(x)), Unit("A/V2", "A", "", KP_DIM, Decimal(1)))


def _lam(x: float) -> Quantity:
    return Quantity(Decimal(repr(x)), Unit("1/V", "V", "", LAM_DIM, Decimal(1)))


def _num(x: float = 0.0) -> Quantity:
    return Quantity(Decimal(repr(x)), Unit("1", "1", "", DIMLESS, Decimal(1)))


def mos(ref, d, g, s, b, pol, kp, vto, lam=0.0, gam=0.0, phi=0.6):
    return Component(ref, "M", None, {"D": d, "G": g, "S": s, "B": b},
                     parameters={"polarity": pol, "Kp": _kp(kp), "Vto": Qn(f"{vto} V"), "Lambda": _lam(lam),
                                 "Phi": Qn(f"{phi} V"), "Gamma": _num(gam)})


def vs(ref, p, m, v, **par):
    return Component(ref, "V", Qn(f"{v:.9f} V"), {"+": p, "-": m}, parameters=dict(par))


def res(ref, a, b, r):
    return Component(ref, "R", Qn(f"{r} ohm"), {"1": a, "2": b})


def cap(ref, a, b, c):
    return Component(ref, "C", Qn(f"{c} F"), {"1": a, "2": b})


def v_nodo(sol, nodo) -> float:
    return float(next(nv.voltage.to_base() for nv in sol.node_voltages if nv.node == nodo))


# =========================================== E1: inversor CMOS del Quiz 2 (2001) ==========================================
MUN, MUP = 400.0, 200.0
WN, WP, LAMB = 1.5, 1.5 * 16 / 9 * MUN / MUP, 0.1                   # um; Wp/Wn = 3,556 (VM = 2,5 V); L = 1 um


def _inversor(vin, ac=False, ancla=True):
    kn, kp = MUN * COX * WN, MUP * COX * WP                       # Kp (A/V^2) = mu Cox W/L, L = 1 um
    c = Circuit("inv")
    c.add(vs("V1", "dd", "0", 5.0))
    c.add(vs("V2", "g", "0", vin, **({"ac_mag": Qn("1 mV")} if ac else {})))
    c.add(mos("M1", "o", "g", "0", "0", "NMOS", kn, 0.5, LAMB))
    c.add(mos("M2", "o", "g", "dd", "dd", "PMOS", kp, 1.0, LAMB))
    if ancla:
        # LIMITE DEL MOTOR (ver test_e1_limite...): con el arranque nulo de Newton ambos transistores estan al corte y el nudo de
        # salida flota -> Jacobiano singular. Un ancla de 1e12 ohm (error en Vout < 1e-6 V) lo evita.
        c.add(res("R9", "o", "0", 1e12))
    return c


def _ids(kp, vto, lam, vgs, vds):
    """Corriente de drenador Level 1 (NMOS en terminos de magnitudes): corte, triodo y saturacion, con (1 + lambda Vds) en ambos regimenes."""
    vov = vgs - vto
    if vov <= 0:
        return 0.0
    if vds < vov:
        return kp * (vov * vds - vds ** 2 / 2) * (1 + lam * vds)
    return 0.5 * kp * vov ** 2 * (1 + lam * vds)


def _vout_oraculo(vin):
    """Vout por biseccion de Idn(Vout) = Idp(Vout) con el modelo Level 1 completo (implementacion propia, independiente del motor)."""
    kn, kp = MUN * COX * WN, MUP * COX * WP
    f = lambda vo: _ids(kn, 0.5, LAMB, vin, vo) - _ids(kp, 1.0, LAMB, 5.0 - vin, 5.0 - vo)
    lo, hi = 0.0, 5.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


@pytest.mark.parametrize("vin", [0.6, 1.0, 2.0, 2.3, 2.45, 2.5, 2.55, 2.7, 3.0, 4.0, 4.9])
def test_e1_inversor_cmos_dc_del_motor_contra_el_oraculo_propio(vin):
    """Curva de transferencia completa (corte, triodo y saturacion): Vout del motor = Vout de la biseccion propia con el modelo Level 1."""
    sol = solve_nonlinear_dc(_inversor(vin))
    assert sol.status == NonlinearStatus.CONVERGED, sol.diagnostics
    assert v_nodo(sol, "o") == pytest.approx(_vout_oraculo(vin), abs=5e-5)


def test_e1_defecto_del_motor_solucion_no_fisica_con_entrada_baja():
    """DEFECTO DEL MOTOR (descubierto aqui): con lambda = 0,1 y Vin <= 0,45 V el motor devuelve CONVERGED con Vout = 15 V = VDD + 1/lambda,
    por encima de la alimentacion de 5 V, y ``conservation_checks.passed`` es True. Causa: en conduccion inversa del PMOS el factor
    (1 + lambda VDS) se anula en VDS = -1/lambda = -10 V y la corriente es 0: raiz espuria que el certificado de conservacion no detecta.
    Este test fija el SINTOMA actual; el test xfail de abajo recoge el comportamiento correcto y avisara cuando se arregle."""
    for vin in (0.0, 0.3, 0.45):
        sol = solve_nonlinear_dc(_inversor(vin))
        assert sol.status == NonlinearStatus.CONVERGED
        assert v_nodo(sol, "o") == pytest.approx(5.0 + 1 / LAMB, abs=1e-6)         # 15 V
        assert sol.conservation_checks.passed                                      # el certificado no lo detecta
        assert v_nodo(sol, "o") > 5.0                                              # fisicamente imposible sin otra fuente


@pytest.mark.xfail(strict=True, reason="defecto del motor: devuelve la raiz espuria Vout = VDD + 1/lambda (15 V) en vez de ≈ 5 V")
@pytest.mark.parametrize("vin", [0.0, 0.3, 0.45])
def test_e1_comportamiento_correcto_esperado_vout_igual_vdd_con_entrada_baja(vin):
    """Lo correcto (confirmado por el oraculo propio): NMOS al corte, PMOS en triodo profundo -> Vout = 5 V."""
    assert _vout_oraculo(vin) == pytest.approx(5.0, abs=1e-6)                      # el oraculo si da 5 V
    sol = solve_nonlinear_dc(_inversor(vin))
    assert v_nodo(sol, "o") == pytest.approx(5.0, abs=1e-3)


@pytest.mark.xfail(strict=True, reason="defecto/limite del motor: con lambda = 0 y Vin bajo el DC diverge (el PMOS en triodo profundo deberia dar Vout = 5 V)")
def test_e1_lambda_cero_tambien_deberia_converger_a_5_v(monkeypatch):
    """Segundo sintoma del mismo circuito: con lambda = 0 no aparece la raiz espuria, pero el DC por defecto DIVERGE para Vin = 0,3 V."""
    monkeypatch.setattr(__import__(__name__, fromlist=["LAMB"]), "LAMB", 0.0)
    sol = solve_nonlinear_dc(_inversor(0.3))
    assert sol.status == NonlinearStatus.CONVERGED
    assert v_nodo(sol, "o") == pytest.approx(5.0, abs=1e-3)


def test_e1_limite_del_motor_inversor_sin_ancla_falla_cerrado():
    """HALLAZGO sobre el MOTOR: el inversor CMOS, que es el circuito mas basico del curso, no converge con el arranque por defecto
    (SINGULAR_JACOBIAN en la iteracion 0, nudo de salida flotante). El motor falla cerrado (no devuelve un numero falso), pero el usuario
    necesita una carga de ancla o un x_init. Este test fija el comportamiento actual: si el motor se arregla, debe fallar para avisar."""
    sol = solve_nonlinear_dc(_inversor(2.5, ancla=False))
    assert sol.status == NonlinearStatus.SINGULAR_JACOBIAN
    assert sol.node_voltages == ()                                         # no hay resultado numerico que pueda confundirse con una solucion


def test_e1_tension_de_conmutacion_vm_del_motor():
    """Impreso: Wp/Wn = 3,6 -> VM = 2,5 V. El motor, con Wp/Wn = 3,556 exacto, cruza Vout = Vin en 2,5 V."""
    lo, hi = 2.0, 3.0
    for _ in range(25):
        mid = (lo + hi) / 2
        sol = solve_nonlinear_dc(_inversor(mid))
        if v_nodo(sol, "o") > mid:
            lo = mid
        else:
            hi = mid
    assert (lo + hi) / 2 == pytest.approx(2.5, abs=2e-3)


def test_e1_ganancia_en_vm_del_motor_vs_derivada_numerica_y_vs_impreso():
    """HALLAZGO del PDF: la ganancia impresa (11,7) omite el factor (1 + lambda Vds). El motor (modelo completo) debe dar ≈ 14,6, igual que la derivada numerica del oraculo."""
    vm = 2.5
    sol = solve_small_signal_ac(_inversor(vm, ac=True), "1 kHz")
    assert sol.status == ACStatus.SOLVED, sol.diagnostics
    av_motor = float(magnitude(sol.voltage_of("o"))) / 1e-3
    h = 1e-4
    av_num = abs(_vout_oraculo(vm + h) - _vout_oraculo(vm - h)) / (2 * h)
    assert av_motor == pytest.approx(av_num, rel=0.01)
    assert av_motor == pytest.approx(14.6, abs=0.15)
    assert abs(av_motor - 11.7) / 11.7 > 0.2                                # el impreso difiere > 20 %


# ================================ E2: amplificador CMOS complementario del Final (2001) =====================================
def _complementario(rs=1e3, rl=1e3, con_c=False, ac=True):
    kn, kp = 50e-6 * 4, 25e-6 * 8                                     # mu Cox W/L (L = 1 um)
    c = Circuit("cmos_amp")
    c.add(vs("V1", "dd", "0", 5.0))
    c.add(vs("V2", "ss", "0", -5.0))
    c.add(vs("V3", "src", "0", 0.0, **({"ac_mag": Qn("1 mV")} if ac else {})))
    c.add(res("R1", "src", "g", rs))
    c.add(mos("M1", "o", "g", "ss", "ss", "NMOS", kn, 1.0, 0.1))
    c.add(mos("M2", "o", "g", "dd", "dd", "PMOS", kp, 1.0, 0.1))
    c.add(res("R2", "o", "0", rl))
    if con_c:
        for ref, a, b, v in (("C1", "g", "ss", 6e-15), ("C2", "dd", "g", 12e-15), ("C3", "g", "o", 3e-15), ("C4", "o", "ss", 5e-15), ("C5", "dd", "o", 10e-15)):
            c.add(cap(ref, a, b, v))
    return c


def test_e2_polarizacion_vgg_cero_da_vout_cero():
    """Impreso: VGG = 0 V da VOUT = 0 V (circuito simetrico). El motor debe converger a ese punto con RL conectada."""
    sol = solve_nonlinear_dc(_complementario(ac=False))
    assert sol.status == NonlinearStatus.CONVERGED, sol.diagnostics
    assert v_nodo(sol, "o") == pytest.approx(0.0, abs=1e-6)
    # corriente de reposo en cada transistor: (Kp/2)(5-1)^2 (1 + 0,1*5) = 2,4 mA (con lambda), oraculo propio
    assert 0.5 * 200e-6 * 16 * (1 + 0.1 * 5) == pytest.approx(2.4e-3)


def test_e2_ganancia_cargada_del_motor_modelo_completo_frente_al_impreso():
    """HALLAZGO del PDF (el motor tiene razon): el examen da Gmo = 1,6 mS y Av = -1,2, que toman gm = Kp Vov = 0,8 mS por transistor. En el modelo
    completo gm = dI/dVgs = Kp Vov (1 + lambda VDS) = 1,2 mS (VDS = 5 V), asi que Gmo = 2,4 mS y Av = -2,4/(0,32 + 1) = -1,82. El motor debe dar -1,82."""
    sol = solve_small_signal_ac(_complementario(), "1 kHz")
    assert sol.status == ACStatus.SOLVED, sol.diagnostics
    av = float(sol.voltage_of("o").re) / 1e-3
    gm = 200e-6 * 4 * (1 + 0.1 * 5)                                        # Kp Vov (1 + lambda VDS), oraculo propio
    go = 0.1 * 0.5 * 200e-6 * 16                                           # dI/dVds = (Kp/2) Vov^2 lambda
    esperado = -(2 * gm) / (2 * go + 1 / 1e3)
    assert esperado == pytest.approx(-1.8182, abs=1e-3)
    assert av == pytest.approx(esperado, rel=0.005)                        # motor = oraculo del modelo completo
    assert abs(av - (-1.2)) / 1.2 > 0.4                                    # y difiere > 40 % de la cifra impresa (-1,2)
    # con lambda = 0 el factor (1 + lambda VDS) desaparece y las dos cifras coinciden en gm (sin Rout): -1,6 mS * 1 k = -1,6 (control)
    assert -(2 * 200e-6 * 4) / (1 / 1e3) == pytest.approx(-1.6)


def test_e2_ancho_de_banda_del_motor_con_capacidades_explicitas():
    """Impreso (circuito abierto de constantes de tiempo): fH = 4,4 GHz. Se anaden Cgs = 6+12 fF, Cgd = 1+2 fF, Cdb = 5+10 fF como
    condensadores; el motor da la frecuencia a -3 dB exacta, contrastada con un nodal propio (numpy) del mismo circuito."""
    def h_motor(f):
        sol = solve_small_signal_ac(_complementario(con_c=True), f"{f:.6e} Hz")
        assert sol.status == ACStatus.SOLVED, sol.diagnostics
        return float(magnitude(sol.voltage_of("o"))) / 1e-3

    def h_nodal(f):
        w = 2 * math.pi * f
        s = 1j * w
        rs, rl, rout, gmo = 1e3, 1e3, 1 / (2 * 0.1 * 0.5 * 200e-6 * 16), 2.4e-3        # gm del modelo completo
        y = np.array([[1 / rs + s * 21e-15, -s * 3e-15], [-s * 3e-15 + gmo, 1 / rout + 1 / rl + s * (3e-15 + 15e-15)]], dtype=complex)
        return abs(np.linalg.solve(y, np.array([1 / rs, 0], dtype=complex))[1])
    for f in (1e6, 1e9, 4.4e9, 2e10):                                      # el motor coincide con el nodal propio punto a punto
        assert h_motor(f) == pytest.approx(h_nodal(f), rel=0.01), f
    h0 = h_motor(1e3)
    lo, hi = 1e8, 1e12
    for _ in range(40):
        mid = math.sqrt(lo * hi)
        if h_motor(mid) > h0 / math.sqrt(2):
            lo = mid
        else:
            hi = mid
    f3 = math.sqrt(lo * hi)
    # el motor da la frecuencia a -3 dB exacta del modelo completo (gm = 2,4 mS): del mismo orden que los 4,4 GHz impresos
    assert 4.4e9 * 0.5 < f3 < 4.4e9 * 2.5


# ============================ E3: NMOS con carga resistiva mal conectado (Quiz 2 2001) y Quiz 2 (2005) ======================
def test_e3_nmos_mal_conectado_con_carga_resistiva():
    """VIN = 5 V: Id = (K/2)(VIN - VOUT - VT)^2 = VOUT/R con K = 250 uA/V^2, VT = 1 V, R = 1 k -> VOUT = 8 - sqrt(48) = 1,07 V (impreso 1,1 V)."""
    c = Circuit("miswired")
    c.add(vs("V1", "dd", "0", 5.0))
    c.add(vs("V2", "g", "0", 5.0))
    c.add(mos("M1", "dd", "g", "o", "0", "NMOS", 250e-6, 1.0))             # drenador a VDD, fuente al nudo de salida
    c.add(res("R1", "o", "0", 1000))
    sol = solve_nonlinear_dc(c)
    assert sol.status == NonlinearStatus.CONVERGED, sol.diagnostics
    assert v_nodo(sol, "o") == pytest.approx(8 - math.sqrt(48), abs=1e-5)
    # VIN = 0: corte, VOUT = 0
    c2 = Circuit("cut")
    c2.add(vs("V1", "dd", "0", 5.0))
    c2.add(vs("V2", "g", "0", 0.0))
    c2.add(mos("M1", "dd", "g", "o", "0", "NMOS", 250e-6, 1.0))
    c2.add(res("R1", "o", "0", 1000))
    assert v_nodo(solve_nonlinear_dc(c2), "o") == pytest.approx(0.0, abs=1e-9)


def test_e3_mosfet_del_quiz_2_2005_vt_para_1_ma():
    """Impreso: VT = 0,27 V; con W/L = 10, mu Cox = 1,725e-4, VGS = 1,35 V, VDS = 1,8 V el drenador consume 1 mA. El motor debe dar ≈ 1,0 mA."""
    kp = 250 * 6.9e-7 * 10
    c = Circuit("mos")
    c.add(vs("V1", "d", "0", 1.8))
    c.add(vs("V2", "g", "0", 1.35))
    c.add(mos("M1", "d", "g", "0", "0", "NMOS", kp, 0.27))
    sol = solve_nonlinear_dc(c)
    assert sol.status == NonlinearStatus.CONVERGED, sol.diagnostics
    i_d = abs(float(next(b.current.to_base() for b in sol.branch_currents if b.ref == "V1")))
    assert i_d == pytest.approx(0.5 * kp * (1.35 - 0.27) ** 2, rel=1e-9)
    assert i_d == pytest.approx(1e-3, rel=0.01)
    # contraejemplo: con la VT de la figura (0,11 V) la corriente seria 1,3 mA: la figura y el calculo no son compatibles con 1 mA
    assert 0.5 * kp * (1.35 - 0.11) ** 2 > 1.25e-3


# ============================== E4: calc_pn y calc_semiconductor frente al Quiz 1 (2001) P4 ================================
from academic_core.domain.circuits.circuits import calc_dispositivos as DISP          # noqa: E402
from academic_core.domain.circuits.circuits import inversor_mos as INV                # noqa: E402

PRINTED_NA, PRINTED_ND = 1e17, 1e16                                                     # cm^-3


def test_e4_calc_pn_contra_el_oraculo_con_sus_propias_constantes():
    """Prueba diferencial: ``calc_pn`` (Na = 1e23, Nd = 1e22 m^-3, ni = 1e16 m^-3 como en el examen) frente a la formula de Poisson en vaciamiento escrita
    aqui, con las constantes que usa el motor (eps_s = 11,7 eps0, VT a 300 K)."""
    vt = float(DISP.VT_300)
    eps = 11.7 * float(DISP.EPS0)
    q = float(DISP.Q_C)
    na, nd, ni = 1e23, 1e22, 1e16
    for v in (0.0, -1.0, -5.0):
        r = DISP.calc_pn(f"{na:g}", f"{nd:g}", f"{v} V", "1e-6", f"{ni:g}")
        assert r.ok and r.sello.veredicto == "verificado"
        vbi = vt * math.log(na * nd / ni ** 2)
        w = math.sqrt(2 * eps * (vbi - v) / q * (1 / na + 1 / nd))
        assert float(r.valor["Vbi"]) == pytest.approx(vbi, rel=1e-9)
        assert float(r.valor["W"]) == pytest.approx(w, rel=1e-9)
        assert float(r.valor["Cj"]) == pytest.approx(eps * 1e-6 / w, rel=1e-9)
        assert float(r.valor["Emax"]) == pytest.approx(2 * (vbi - v) / w, rel=1e-9)


def test_e4_calc_pn_frente_a_las_cifras_impresas_del_quiz_1_2001():
    """El examen imprime phi_B = 0,78 V (regla de 60 mV/decada), x_no = 3,05e-5 cm y Q_p(-5 V) = -1,3e-7 C/cm^2 con eps_s = 1,05e-12 y kT/q = 0,025 V.
    El motor usa eps_s = 1,036e-12 y kT/q = 0,02585 V: se mide la separacion, que debe ser pequena y de signo conocido."""
    r0 = DISP.calc_pn("1e23", "1e22", "0 V", "1e-6", "1e16")
    vbi = float(r0.valor["Vbi"])
    assert vbi == pytest.approx(0.7738, abs=0.001) and abs(vbi - 0.78) / 0.78 < 0.02            # motor 0,774 V vs impreso 0,78 V
    w0_cm = float(r0.valor["W"]) * 100
    xno_cm = w0_cm * 1e17 / (1e17 + 1e16)
    assert xno_cm == pytest.approx(3.05e-5, rel=0.05)
    r5 = DISP.calc_pn("1e23", "1e22", "-5 V", "1e-6", "1e16")
    xp_m = float(r5.valor["W"]) * 1e22 / (1e23 + 1e22)
    q_p = -1.6e-19 * 1e17 * xp_m * 100                                                           # C/cm^2
    assert q_p == pytest.approx(-1.3e-7, rel=0.03)


def test_e4_calc_semiconductor_usa_ni_distinto_del_examen_y_se_mide():
    """Quiz 1 (2001) P1(a): p = 1e17 cm^-3, n = ni^2/p = 1e3 cm^-3 con ni = 1e10. ``calc_semiconductor`` fija ni = 1,5e10 cm^-3 (1,5e16 m^-3): n sale
    2,25 veces mayor. El motor es coherente (n p = ni^2); la diferencia es la constante, no un error."""
    r = DISP.calc_semiconductor("300 K", "0", "1e23")
    n_cm3 = float(r.valor["n"]) * 1e-6
    p_cm3 = float(r.valor["p"]) * 1e-6
    assert p_cm3 == pytest.approx(1e17, rel=1e-6)
    assert n_cm3 * p_cm3 == pytest.approx(2.25e20, rel=1e-6)                                    # ni^2 del motor
    assert n_cm3 / 1e3 == pytest.approx(2.25, rel=1e-3)                                          # frente al impreso


# ====================================== E5: calc_inversor_mos frente a la formula cerrada ====================================
def _ids0(kp, vto, vgs, vds):
    vov = vgs - vto
    if vov <= 0:
        return 0.0
    return kp * (vov * vds - vds ** 2 / 2) if vds < vov else 0.5 * kp * vov ** 2


def _vo0(vin, kn, kp):
    f = lambda vo: _ids0(kn, 0.5, vin, vo) - _ids0(kp, 1.0, 5.0 - vin, 5.0 - vo)
    lo, hi = 0.0, 5.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def test_e5_calc_inversor_mos_cmos_vm_y_margenes_contra_formula_cerrada():
    """Con kp/kn = (16/9) (el examen: Wp/Wn = 3,556) el motor debe dar VM = 2,5 V (formula cerrada VM = (Vtn + r (VDD - Vtp))/(1 + r), r = sqrt(kp/kn)).
    VIL, VIH (pendiente -1) se contrastan con una busqueda independiente sobre un modelo sin modulacion de canal escrito aqui (lambda = 0, como el motor)."""
    kn = 100e-6
    kp = kn * 16 / 9
    r = INV.calc_inversor_mos("cmos", "5 V", f"{kn}", "0.5 V", kp=f"{kp}", vtp="1 V")
    assert r.ok and r.sello.veredicto == "verificado"
    ratio = math.sqrt(kp / kn)
    vm_cerrada = (0.5 + ratio * (5.0 - 1.0)) / (1 + ratio)
    assert vm_cerrada == pytest.approx(2.5, abs=1e-12)
    assert float(r.valor["VM"]) == pytest.approx(2.5, abs=1e-9)
    # VIL y VIH: puntos de pendiente -1 de la curva sin lambda (derivada numerica propia)
    h = 1e-6
    pendiente = lambda v: (_vo0(v + h, kn, kp) - _vo0(v - h, kn, kp)) / (2 * h)

    def buscar(a, b):
        for _ in range(100):
            mid = (a + b) / 2
            if (pendiente(a) + 1) * (pendiente(mid) + 1) <= 0:
                b = mid
            else:
                a = mid
        return (a + b) / 2
    vil = buscar(0.51, 2.49)
    vih = buscar(2.51, 3.99)
    assert float(r.valor["VIL"]) == pytest.approx(vil, abs=2e-4)
    assert float(r.valor["VIH"]) == pytest.approx(vih, abs=2e-4)
    assert float(r.valor["NML"]) == pytest.approx(vil - 0.0, abs=2e-4)
    assert float(r.valor["NMH"]) == pytest.approx(5.0 - vih, abs=2e-4)
    # contraste con el impreso: NML = NMH = 2,3 V (con las formulas del curso y lambda = 0,1); el motor (lambda = 0) da margenes distintos
    assert abs(float(r.valor["NML"]) - 2.3) / 2.3 < 0.10                                       # 2,14 V frente a 2,3 V (definicion por pendiente -1 vs formula del curso)
    assert abs(float(r.valor["NML"]) - 2.3) > 0.1


# ============================ E6: amplificador bipolar de 50 ohm de dos etapas (Final otono 2005 P1) ======================
def _bjt(ref, c, b, e):
    return Component(ref, "Q", None, {"C": c, "B": b, "E": e},
                     parameters={"polarity": "NPN", "Is": Qn("1e-14 A"), "Bf": Qn("200"), "Br": Qn("1"), "Nf": Qn("1"),
                                 "Nr": Qn("1"), "Vt": Qn("0.025 V")})


def _ci(ref, p, m, a):
    """Fuente de corriente que EXTRAE ``a`` amperios del nudo ``p`` hacia ``m``. Convenio del motor: la corriente sale de la fuente por el pin «+»
    (al reves que SPICE), asi que se conecta «+» a ``m`` y «-» a ``p``."""
    return Component(ref, "I", Qn(f"{a} A"), {"+": m, "-": p})


def _amp50(con_c=False):
    c = Circuit("amp50")
    c.add(vs("V1", "vcc", "0", 5.0))
    c.add(vs("V2", "vee", "0", -5.0))
    c.add(vs("V3", "src", "0", 0.0, ac_mag=Qn("1 mV")))
    c.add(res("R1", "src", "x1", 50))                                  # Rs
    c.add(cap("C1", "x1", "e1", 1.0))                                  # acoplo grande
    c.add(_ci("I1", "e1", "vee", 0.5e-3))
    c.add(_bjt("Q1", "c1", "0", "e1"))                                # base comun
    c.add(res("R2", "vcc", "c1", 5000))
    c.add(_bjt("Q2", "vcc", "c1", "e2"))                              # seguidor
    c.add(_ci("I2", "e2", "vee", 1e-3))
    c.add(cap("C2", "e2", "y", 1.0))
    c.add(res("R3", "y", "0", 50))                                     # RL
    if con_c:
        c.add(cap("C3", "e1", "0", 1e-12))                            # Cpi1
        c.add(cap("C4", "c1", "0", 0.2e-12))                          # Cmu1 + Cmu2
        c.add(cap("C5", "c1", "e2", 1e-12))                           # Cpi2
    return c


def _dc_sin_acoplos(c):
    """Mismo circuito sin los condensadores (circuito abierto en continua): el solver DC no admite C."""
    c2 = Circuit("amp50_dc")
    for x in c.components:
        if x.type.upper() != "C":
            c2.add(x)
    return c2


def test_e6_defecto_del_motor_dc_por_defecto_diverge_con_fuentes_de_corriente_ideales_en_el_emisor():
    """HALLAZGO sobre el MOTOR: la polarizacion mas habitual de los textos (BJT con fuente de corriente ideal en el emisor, ver el mini-circuito
    base a masa, emisor a -5 V con 0,5 mA, colector a +5 V con 5 k) NO converge con el arranque por defecto: DIVERGED en la iteracion 0
    (backtracking agotado). Con ``limit_junctions=True`` converge al punto correcto (Ve = -0,6158 V = Vt ln(Ic/Is) con Ic = alfa I). El motor falla cerrado,
    pero el usuario debe saber que necesita ``limit_junctions=True`` o ``x_init``."""
    c = Circuit("mini")
    c.add(vs("V1", "vcc", "0", 5.0))
    c.add(vs("V2", "vee", "0", -5.0))
    c.add(_ci("I1", "e1", "vee", 0.5e-3))
    c.add(_bjt("Q1", "c1", "0", "e1"))
    c.add(res("R2", "vcc", "c1", 5000))
    por_defecto = solve_nonlinear_dc(c)
    assert por_defecto.status == NonlinearStatus.DIVERGED and por_defecto.node_voltages == ()        # sin numero que confundir con una solucion
    con_limite = solve_nonlinear_dc(c, limit_junctions=True)
    assert con_limite.status == NonlinearStatus.CONVERGED, con_limite.diagnostics
    ic = 0.5e-3 * 200 / 201
    assert v_nodo(con_limite, "e1") == pytest.approx(-0.025 * math.log(ic / 1e-14), abs=1e-6)       # oraculo: Shockley
    assert v_nodo(con_limite, "c1") == pytest.approx(5 - 5000 * ic, abs=1e-6)


@pytest.mark.xfail(strict=True, reason="defecto/limite del motor: el DC por defecto diverge con fuentes de corriente ideales en el emisor; se espera que converja")
def test_e6_comportamiento_esperado_dc_por_defecto_converge():
    c = Circuit("mini2")
    c.add(vs("V1", "vcc", "0", 5.0))
    c.add(vs("V2", "vee", "0", -5.0))
    c.add(_ci("I1", "e1", "vee", 0.5e-3))
    c.add(_bjt("Q1", "c1", "0", "e1"))
    c.add(res("R2", "vcc", "c1", 5000))
    assert solve_nonlinear_dc(c).status == NonlinearStatus.CONVERGED


def _ganancia_motor():
    c = _amp50()
    dc = solve_nonlinear_dc(_dc_sin_acoplos(c), limit_junctions=True)
    assert dc.status == NonlinearStatus.CONVERGED, dc.diagnostics
    sol = solve_small_signal_ac(c, "1 MHz", dc_result=dc)
    assert sol.status == ACStatus.SOLVED, sol.diagnostics
    return c, dc, sol


def test_e6_amplificador_de_50_ohm_polarizacion_y_ganancia_del_motor():
    """Impreso: R = 5 k, I1 = 0,5 mA, I2 = 1 mA, betaF = 200, Vth = 25 mV -> Rin = Rout = 50 ohm y ganancia vout/vin = R/200 = 25 con Rs = RL = 50.
    El motor (Ebers-Moll + pequena senal AC con dc_result, acoplos de 1 F a 1 MHz) debe coincidir con el nodal exacto propio y con el impreso."""
    c, dc, sol = _ganancia_motor()
    assert v_nodo(dc, "e1") == pytest.approx(-0.6158, abs=2e-3) and 2.0 < v_nodo(dc, "c1") < 3.0       # Q1 en activa: base 0 V
    vout_por_vs = float(magnitude(sol.voltage_of("y"))) / 1e-3
    gm1, gm2 = 0.5e-3 * (200 / 201) / 0.025, 1e-3 * (200 / 201) / 0.025
    rpi1, rpi2 = 200 / gm1, 200 / gm2
    y = np.array([[1 / 50 + 1 / rpi1 + gm1, 0, 0],
                  [-gm1, 1 / 5000 + 1 / rpi2, -1 / rpi2],
                  [0, -1 / rpi2 - gm2, 1 / 50 + 1 / rpi2 + gm2]], dtype=complex)
    esperado = abs(np.linalg.solve(y, np.array([1 / 50, 0, 0], dtype=complex))[2])
    assert vout_por_vs == pytest.approx(esperado, rel=0.01)                                           # motor = nodal propio
    assert vout_por_vs == pytest.approx(25.0, rel=0.02)                                               # y ≈ 25 impreso


def test_e6_resistencia_de_entrada_del_motor():
    """Rin = 1/gm1 ≈ 50 ohm: se mide por el divisor Rs - Rin: v(e1)/vs = Rin/(Rs + Rin) ≈ 1/2."""
    _, _, sol = _ganancia_motor()
    div = float(magnitude(sol.voltage_of("e1"))) / 1e-3
    rin = 50 * div / (1 - div)
    assert rin == pytest.approx(50.0, abs=1.0)
    assert abs(rin - 50) / 50 < 0.03


def test_e6_ancho_de_banda_del_motor_con_capacidades_explicitas():
    """Impreso: f ≈ 79 MHz (suma de constantes de tiempo 2 ns). Con Cpi1 = 1 pF, Cmu = 0,2 pF, Cpi2 = 1 pF el motor da la frecuencia a -3 dB exacta."""
    c = _amp50(con_c=True)
    dc2 = solve_nonlinear_dc(_dc_sin_acoplos(c), limit_junctions=True)
    assert dc2.status == NonlinearStatus.CONVERGED, dc2.diagnostics

    def h(f):
        s = solve_small_signal_ac(c, f"{f:.6e} Hz", dc_result=dc2)
        assert s.status == ACStatus.SOLVED, s.diagnostics
        return float(magnitude(s.voltage_of("y"))) / 1e-3
    h0 = h(1e6)
    lo, hi = 1e6, 1e10
    for _ in range(40):
        mid = math.sqrt(lo * hi)
        if h(mid) > h0 / math.sqrt(2):
            lo = mid
        else:
            hi = mid
    f3 = math.sqrt(lo * hi)
    assert h0 == pytest.approx(25.0, rel=0.02)
    assert 79e6 * 0.5 < f3 < 79e6 * 3.0                                                              # la estimacion impresa es conservadora
