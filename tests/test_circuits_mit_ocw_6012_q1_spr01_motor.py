# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 Quiz 1 (primavera 2001): el MOTOR resuelve y se compara con la solucion oficial (AGENTS.md, regla 11).

Fuente de los valores esperados: solucion manuscrita oficial ``q1_spr01_soln.pdf`` (ver
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md); cifras tal como se leen impresas. Ningun esperado sale del motor.
Datos del enunciado: ni = 1e10 cm^-3 (= 1e16 m^-3).

CONTRASTADO el 2026-11-15 sobre las imagenes de q1_spr01_soln.pdf: R = 40 ohm, rho = 1e-3 ohm cm, D = 5, Jdif = 7,2e-12, phi(0) = -0,35 V,
n(0) = 8,3e3, p(0) = 1,2e16, xi = 0,088 um, Qp = -1,3e-7, Es = 4,2e5 V/cm, C = 2,9e-7 F/cm2, Qn = 3,1e-7 coinciden (P1 y los ID/v(0) de P6 no se miraron uno a uno).
Puntos de entrada del motor usados: calc_semiconductor, calc_barra, calc_transporte, calc_pn_potenciales,
calc_mos_estructura, calc_mos_punto, calc_mos_lineal (constantes del enunciado: ni, eps, kT/q = 0,025 V).
Tolerancias: las de la precision con la que la solucion imprime la cifra (2 cifras -> 1 %-5 %).

CATALOGO (abajo): resultado por apartado; lo que el motor no resuelve NO se omite.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D

CATALOGO = {
    "P1(a)": ("p=1e17, n=1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(b)": ("n=1e17, p=1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(c)": ("n=9e16, p=1,1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(d)": ("E=2,9e3 V/cm (v/mu)", "motor: calc_transporte"),
    "P2": ("R=40 ohm, rho=1e-3 ohm cm, mu=62,5", "motor: calc_barra"),
    "P3": ("D=5 cm^2/s, Jdif=7,2e-12 A/cm^2, E=-2,3e2 V/cm", "motor: calc_transporte"),
    "P4": ("phi(0)=-0,35, n(0)=8,3e3, p(0)=1,2e16, xi=0,088 um, Qp=-1,3e-7", "motor: calc_pn_potenciales"),
    "P5": ("VT=0,55, VGB=2,0, Eox=5,8e5, Es=4,2e5, C=2,9e-7", "motor: calc_mos_estructura/calc_mos_punto"),
    "P6": ("Qn=3,1e-7, ID=55 uA, v(0)=1,8e5 cm/s", "motor: calc_mos_lineal"),
    "P5(a) con kT/q = 0,025 V (literal del enunciado)": ("VT = 0,55 V", "DISCREPANCIA: calc_mos_estructura da 0,513 V con vt = 0,025 V; el impreso usa la regla de 60 mV/decada (~0,026 V)"),
}

# resultado oficial (cm^-3) por apartado: (nd, na) en cm^-3, esperado (n, p)
_P1 = {"a": (0.0, 1e17, 1e3, 1e17), "b": (1e17, 0.0, 1e17, 1e3), "c": (1e17, 1e16, 9e16, 1.11e3)}


@pytest.mark.parametrize("ap", sorted(_P1))
def test_p1_concentraciones_las_calcula_el_motor(ap):
    nd, na, n_of, p_of = _P1[ap]
    # m^-3 = cm^-3 * 1e6; el enunciado da ni = 1e10 cm^-3
    r = D.calc_semiconductor("300 K", f"{nd * 1e6:.6g}", f"{na * 1e6:.6g}", ni="1e16")
    assert r.sello.veredicto == "verificado"
    n, p = float(r.valor["n"]) * 1e-6, float(r.valor["p"]) * 1e-6
    assert n == pytest.approx(n_of, rel=1e-2)
    assert p == pytest.approx(p_of, rel=1e-2 if ap != "c" else 5e-3)


from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F  # noqa: E402

_ES, _EOX = "1.05e-10", "3.45e-11"          # F/m (1,05e-12 y 3,45e-13 F/cm del enunciado)


def _f(r, k):
    return float(r.valor[k])


def test_p1d_campo_de_deriva_saturada_lo_calcula_el_motor():
    # v = 1e6 cm/s = 1e4 m/s, mu_p = 350 cm^2/Vs = 0,035 m^2/Vs -> E impreso 2,9e3 V/cm = 2,9e5 V/m
    r = F.calc_transporte("0.035", v="1e4", vt="0.025 V")
    assert _f(r, "E_v") == pytest.approx(2.9e5, rel=0.02)


def test_p2_barra_el_motor_da_R_rho_y_movilidad():
    # tabla 1 V/25 mA; W=5e-4 cm, t=1e-4 cm, L=20e-4 cm; N=1e20 cm^-3
    r = F.calc_barra("1 V", "0.025 A", "5e-6", "1e-6", "2e-5", n="1e26")
    assert _f(r, "R") == pytest.approx(40.0)
    assert _f(r, "rho") * 100 == pytest.approx(1e-3, rel=1e-9)        # ohm m -> ohm cm
    assert _f(r, "mu") * 1e4 == pytest.approx(62.5, rel=0.01)         # m2/Vs -> cm2/Vs


def test_p3_difusion_y_campo_de_equilibrio_los_calcula_el_motor():
    # po(0) = 1e3 cm^-3 = 1e9 m^-3, dp/dx = -9e6 cm^-4 = -9e14 m^-4, mu_p = 200 cm^2/Vs
    r = F.calc_transporte("0.02", p="1e9", dpdx="-9e14", vt="0.025 V")
    assert _f(r, "D") * 1e4 == pytest.approx(5.0)                              # impreso 5 cm^2/s
    assert _f(r, "J_dif") * 1e-4 == pytest.approx(7.2e-12, rel=1e-3)           # A/m^2 -> A/cm^2
    assert _f(r, "E_eq") * 1e-2 == pytest.approx(-2.3e2, rel=0.03)             # V/m -> V/cm (impreso -2,3e2/(1-9e3x) en x=0)


@pytest.mark.parametrize("decada,n0,p0", [("0.06 V", 8.3e3, 1.2e16)])
def test_p4_union_pn_la_calcula_el_motor(decada, n0, p0):
    r = F.calc_pn_potenciales("1e23", "1e22", vt="0.025 V", ni="1e16", eps_s=_ES, phi_decada=decada)
    assert r.sello.veredicto == "verificado"
    assert _f(r, "phi_0") == pytest.approx(-0.35, abs=0.02)
    assert _f(r, "n_0") * 1e-6 == pytest.approx(n0, rel=0.05)
    assert _f(r, "p_0") * 1e-6 == pytest.approx(p0, rel=0.05)
    assert _f(r, "x_i") * 1e6 == pytest.approx(0.088, abs=0.003)               # m -> um
    rq = F.calc_pn_potenciales("1e23", "1e22", v_inv="5 V", vt="0.025 V", ni="1e16", eps_s=_ES, phi_decada=decada)
    assert _f(rq, "Q_p") * 1e-4 == pytest.approx(-1.3e-7, rel=0.03)            # C/m^2 -> C/cm^2


def test_p5_mos_los_calcula_el_motor():
    kw = dict(vt="0.026 V", ni="1e16", eps_s=_ES, eps_ox=_EOX)               # la solucion usa 0,026 V (regla de 60 mV)
    m = F.calc_mos_estructura("6e23", "5e-9", phi_g="0.55 V", qn="1e-2", **kw)
    assert m.sello.veredicto == "verificado"
    assert _f(m, "Vt") == pytest.approx(0.55, abs=0.01)                        # 5a impreso 0,55 V
    assert _f(m, "Vgb") == pytest.approx(2.0, abs=0.01)                        # 5b: Qn = 1e-6 C/cm^2 = 1e-2 C/m^2
    assert _f(m, "Es_umbral") * 1e-2 == pytest.approx(4.2e5, rel=0.03)         # 5d (V/m -> V/cm)
    pt = F.calc_mos_punto("6e23", "5e-9", qs="2e-3", **kw)                      # |QG| = 2e-7 C/cm^2
    assert _f(pt, "Eox") * 1e-2 == pytest.approx(5.8e5, rel=0.005)             # 5c
    assert _f(pt, "C") * 1e-4 == pytest.approx(2.9e-7, rel=0.02)               # 5e (F/m^2 -> F/cm^2)


def test_p6_mosfet_lineal_lo_calcula_el_motor():
    r = F.calc_mos_lineal("6.9e-3", "1e-5", "1e-6", "0.02", "1 V", "0.1 V", "0.55 V")
    assert r.sello.veredicto == "verificado"
    assert _f(r, "Qn0") * 1e-4 == pytest.approx(3.1e-7, rel=0.01)
    assert _f(r, "ID") == pytest.approx(55e-6, rel=0.01)
    assert _f(r, "v0") * 100 == pytest.approx(1.8e5, rel=0.03)                 # m/s -> cm/s


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: con kT/q = 0,025 V (enunciado) el motor da VT = 0,513 V; el impreso 0,55 V usa 60 mV por decada")
def test_p5a_umbral_con_el_kt_q_literal_del_enunciado():
    m = F.calc_mos_estructura("6e23", "5e-9", phi_g="0.55 V", vt="0.025 V", ni="1e16", eps_s=_ES, eps_ox=_EOX)
    assert m.sello.veredicto == "verificado"
    assert _f(m, "Vt") == pytest.approx(0.55, abs=0.01)


def test_catalogo_cuenta_honestamente():
    resueltos = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    no_sop = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    disc = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert (len(resueltos), len(disc), len(no_sop)) == (9, 1, 0)
    assert len(CATALOGO) == len(resueltos) + len(no_sop) + len(disc)
