# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 Quiz 2 primavera 2001 (``q2_spr01.pdf`` y ``q2_spr01_soln.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

Revisión 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): enunciado releído en texto y solución escaneada como
imagen (P1 pág. 2-4, P4-P5 pág. 11-14). La versión anterior daba al motor la relación Wp/Wn = 3,6 IMPRESA (la respuesta de 1a), buscaba
V_M por bisección en la prueba, calculaba Kp = μCox·W/L a mano y la ganancia por diferencias en la prueba: ahora lo hace el motor
(``calc_inversor_cmos_vm``, ``calc_inversor_cmos_tp``, ``calc_inversor_mos`` con λ y datos de proceso, ``componente_mos`` y
``calc_capacidad_difusion`` con el perfil de base corta).
Datos del enunciado: ni = 1e10 cm^-3, kT/q = 0,025 V, εox = 3,45e-13 F/cm; P1: VTn = 0,5 V, VTp = -1 V, tox = 10 nm, λ = 0,1 1/V,
μn = 400, μp = 200 cm²/Vs, VDD = 5 V, L = 1 um; 1b: tp = 1 ns con CL = 1 pF.
Encadenado: 1b y 1c usan la relación que da el MOTOR en 1a (no la impresa); 1c usa los anchos que da el motor en 1b.
Tolerancias: media unidad de la última cifra impresa donde la solución redondea datos intermedios (1b: usa Wp/Wn = 3,6 y
Cox = 3,5e-7 redondeados), si no 2 % (2 cifras) y 5 % (1 cifra).
Hallazgo del motor al revisar: el MOSFET de producción no intercambiaba drenador y fuente con VDS < 0; con λ > 0 la corriente se anulaba en
VDS = -1/λ y el PMOS de subida llevaba la salida a 15 V con VDD = 5 V. Corregido (tests/test_circuits_mos_simetria.py).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.circuits import inversor_mos as INV
from academic_core.domain.circuits.circuits.mos_componente import componente_mos
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "P1(a) Wp/Wn = 3,6": ("Wp/Wn = 3,6", "motor: calc_inversor_cmos_vm (3,56)"),
    "P1(b) Wn = 1,5 um, Wp = 5,4 um": ("Wn = 1,5 um, Wp = 5,4 um", "motor: calc_inversor_cmos_tp"),
    "P1(c) NML = NMH = 2,3 V": ("aproximacion lineal por la ganancia en VM", "motor: calc_inversor_mos (NML_lineal/NMH_lineal)"),
    "P1(c) |Av(VM)| = 11,7": ("11,7", "DISCREPANCIA: el motor da 14,6 (la formula impresa omite (1 + λVDS) en gm; xfail estricto)"),
    "P4(a) VOUT = 0": ("corte, VOUT = 0", "motor: solve_nonlinear_dc"),
    "P4(b) VOUT = 1,1 V": ("saturacion, VOUT = 1,1 V", "motor: solve_nonlinear_dc"),
    "P5(a)-(d)": ("p = 6,3e16 cm^-3, v = 1e5 cm/s, flujo 6,3e21 cm^-2 s^-1, Cd = 2e-12 F", "motor: calc_capacidad_difusion (base corta con area)"),
    "P1(d), P3": ("croquis y expresiones simbolicas", "NO SOPORTADO: respuestas graficas/simbolicas"),
    "P2": ("lectura de curvas I-V", "NO SOPORTADO: lectura de graficas"),
}

P1 = dict(vtn="0.5 V", vtp="-1 V", mu_n="400 cm2/Vs", mu_p="200 cm2/Vs")
PROC = dict(tox="10 nm", eps_ox="3.45e-13 F/cm")


def _1a():
    r = INV.calc_inversor_cmos_vm("5 V", "2.5 V", P1["vtn"], P1["vtp"], P1["mu_n"], P1["mu_p"],
                                  lam_n="0.1", lam_p="0.1", ln="1 um", lp="1 um")
    assert r.sello.veredicto == "verificado", r.sello
    return r.valor["Wp_Wn"]


def _1b():
    r = INV.calc_inversor_cmos_tp("5 V", "1 pF", "1 ns", str(_1a()), P1["vtn"], P1["vtp"], P1["mu_n"], P1["mu_p"],
                                  ln="1 um", lp="1 um", **PROC)
    assert r.sello.veredicto == "verificado", r.sello
    return r.valor["Wn"], r.valor["Wp"]


def _1c():
    wn, wp = _1b()
    r = INV.calc_inversor_mos("cmos", "5 V", None, P1["vtn"], vtp=P1["vtp"], lam_n="0.1", lam_l="0.1",
                              mu_n=P1["mu_n"], mu_p=P1["mu_p"], wn=f"{wn} m", ln="1 um", wp=f"{wp} m", lp="1 um", **PROC)
    assert r.sello.veredicto == "verificado", r.sello
    return r


def test_p1a_relacion_de_anchos_para_vm():
    assert float(_1a()) == pytest.approx(3.6, rel=0.02)                          # oficial: Wp/Wn = 3,6


def test_p1b_anchos_para_el_retardo():
    wn, wp = _1b()
    assert float(wn) * 1e6 == pytest.approx(1.5, abs=0.05)                       # oficial: Wn = 1,5 um
    assert float(wp) * 1e6 == pytest.approx(5.4, abs=0.05)                       # oficial: Wp = 5,4 um


def test_p1c_margenes_de_ruido():
    r = _1c()
    assert float(r.valor["NML_lineal"]) == pytest.approx(2.3, rel=0.02)          # oficial: NML = 2,3 V
    assert float(r.valor["NMH_lineal"]) == pytest.approx(2.3, rel=0.02)          # oficial: NMH = 2,3 V


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la formula impresa toma gm sin (1 + λVDS): 11,7 impreso, 14,6 con el modelo del motor")
def test_p1c_ganancia_en_vm():
    assert float(_1c().valor["ganancia_vm"]) == pytest.approx(11.7, rel=0.02)   # oficial: |Av| = 11,7


def _p4(vin):
    c = Circuit("p4")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q(vin), {"+": "g", "-": "0"}))
    c.add(componente_mos("M1", "vdd", "g", "o", "0", vt="1 V", mu_cox="50 uA/V2", w_l="5"))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    r = solve_nonlinear_dc(c, limit_junctions=True)
    assert r.status.name == "CONVERGED", r.diagnostics
    return float(next(nv.voltage.value for nv in r.node_voltages if nv.node == "o"))


def test_p4a_entrada_baja_transistor_en_corte():
    assert _p4("0 V") == pytest.approx(0.0, abs=1e-6)                           # oficial: VOUT = 0


def test_p4b_entrada_alta():
    assert _p4("5 V") == pytest.approx(1.1, abs=0.05)                           # oficial: VOUT = 1,1 V


def test_p5_diodo_de_base_corta():
    r = X.calc_capacidad_difusion(None, "100 uA", ancho_neutro="1 um", d="10 cm2/s", vt="0.025 V", area="10 um2")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["p_borde"]) * 1e-6 == pytest.approx(6.3e16, rel=0.02)          # (5a) 6,3e16 cm^-3
    assert float(r.valor["v_borde"]) * 100 == pytest.approx(1e5, rel=0.05)              # (5b) 1e5 cm/s
    assert float(r.valor["flujo_contacto"]) * 1e-4 == pytest.approx(6.3e21, rel=0.02)   # (5c) 6,3e21 cm^-2 s^-1
    assert float(r.valor["Q"]) == pytest.approx(5e-14, rel=0.05)                        # (5d) Qp = 5e-14 C
    assert float(r.valor["Cd"]) == pytest.approx(2e-12, rel=0.05)                       # (5d) Cd = 2e-12 F


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    di = [k for k, x in CATALOGO.items() if x[1].startswith("DISCREPANCIA")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(di), len(ns)) == (6, 1, 2) and len(CATALOGO) == 9
