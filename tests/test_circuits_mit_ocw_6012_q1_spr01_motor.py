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
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la version anterior pasaba kT/q = 0,026 V y la regla
de 60 mV/decada (convenios de la SOLUCION, no del enunciado, que da kT/q = 0,025 V) para que el motor reprodujera lo impreso, sumaba las dos
impurezas de P1(b), derivaba dp/dx en P3 y calculaba Cox de tox en P6. Ahora: datos literales del enunciado; lo que no cuadra es DISCREPANCIA;
P1(d) y P3 son PARCIALES.

CATALOGO (abajo): resultado por apartado; lo que el motor no resuelve NO se omite.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D

CATALOGO = {
    "P1(a)": ("p=1e17, n=1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(b)": ("n=1e17, p=1e3 cm^-3", "motor: calc_semiconductor (P y Sb como lista: suma el motor)"),
    "P1(c)": ("n=9e16, p=1,1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(d)": ("E=2,9e3 V/cm (v/mu)", "PARCIAL: mu_p = 350 cm^2/Vs lo lee la solucion de la grafica del curso; la prueba lo aporta"),
    "P2": ("R=40 ohm, rho=1e-3 ohm cm, mu=62,5", "motor: calc_barra"),
    "P3": ("D=5 cm^2/s, Jdif=7,2e-12 A/cm^2, E=-2,3e2 V/cm", "PARCIAL: dp/dx = -9e6 cm^-4 lo deriva la prueba de p(x) del enunciado"),
    "P4": ("phi(0)=-0,35, n(0)=8,3e3, p(0)=1,2e16, xi=0,088 um, Qp=-1,3e-7",
           "DISCREPANCIA: con kT/q = 0,025 V (enunciado) el motor da -0,335 V, 1,5e4, 6,6e15...; la solucion usa 60 mV/decada (xfail estricto)"),
    "P5(b)(c)(e)": ("VGB=2,0, Eox=5,8e5, C=2,9e-7", "motor: calc_mos_estructura/calc_mos_punto"),
    "P5(a)(d)": ("VT = 0,55 V, Es = 4,2e5 V/cm", "DISCREPANCIA: con kT/q = 0,025 V el motor da 0,514 V y 4,05e5 V/cm (la solucion usa 60 mV/decada; xfail estricto)"),
    "P6": ("Qn=3,1e-7, v(0)=1,8e5 cm/s", "DISCREPANCIA: encadenado con el VT del motor (0,514 V) da Qn = 3,4e-7 (xfail estricto)"),
}
PARCIALES = {k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")}

_KW = dict(vt="0.025 V", ni="1e16")                     # kT/q y ni del enunciado (ni = 1e10 cm^-3 = 1e16 m^-3)
_ES, _EOX = "1.05e-10", "3.45e-11"                      # F/m (1,05e-12 y 3,45e-13 F/cm del enunciado)
_P1 = {"a": ("0", "1e23", 1e3, 1e17), "b": (["5e22", "5e22"], "0", 1e17, 1e3), "c": ("1e23", "1e22", 9e16, 1.11e3)}   # (Nd, Na) m^-3; oficial (n, p) cm^-3


@pytest.mark.parametrize("ap", sorted(_P1))
def test_p1_concentraciones_las_calcula_el_motor(ap):
    nd, na, n_of, p_of = _P1[ap]
    r = D.calc_semiconductor("300 K", nd, na, ni="1e16")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["n"]) * 1e-6 == pytest.approx(n_of, rel=1e-2)
    assert float(r.valor["p"]) * 1e-6 == pytest.approx(p_of, rel=1e-2 if ap != "c" else 5e-3)


from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F  # noqa: E402


def _f(r, k):
    return float(r.valor[k])


def test_p1d_campo_de_deriva_parcial():
    """PARCIAL: mu_p = 350 cm^2/Vs (0,035 m^2/Vs) es de la grafica del curso, no del enunciado. v = 1e6 cm/s = 1e4 m/s."""
    r = F.calc_transporte("0.035", v="1e4", vt="0.025 V")
    assert _f(r, "E_v") * 1e-2 == pytest.approx(2.9e3, rel=0.02)            # oficial: 2,9e3 V/cm


def test_p2_barra_el_motor_da_R_rho_y_movilidad():
    # tabla 1 V/25 mA; W = 5 um, t = 1 um, L = 20 um; N = 1e20 cm^-3
    r = F.calc_barra("1 V", "0.025 A", "5 um", "1 um", "20 um", n="1e26")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-barra
    assert _f(r, "R") == pytest.approx(40.0)
    assert _f(r, "rho") * 100 == pytest.approx(1e-3, rel=1e-9)        # ohm m -> ohm cm
    assert _f(r, "mu") * 1e4 == pytest.approx(62.5, rel=0.01)         # m2/Vs -> cm2/Vs


def test_p3_difusion_y_campo_de_equilibrio_parcial():
    """PARCIAL: la prueba deriva dp/dx = -9e6 cm^-4 (-9e14 m^-4) de p(x) = 1e3(1 - 9e3 x)."""
    r = F.calc_transporte("0.02", p="1e9", dpdx="-9e14", vt="0.025 V")
    assert _f(r, "D") * 1e4 == pytest.approx(5.0)
    assert _f(r, "J_dif") * 1e-4 == pytest.approx(7.2e-12, rel=1e-3)
    assert _f(r, "E_eq") * 1e-2 == pytest.approx(-2.3e2, rel=0.03)


def _p4(v_inv="0 V"):
    return F.calc_pn_potenciales("1e23", "1e22", v_inv=v_inv, eps_s=_ES, **_KW)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA P4: con kT/q = 0,025 V el motor da phi(0) = -0,335 V, n(0) = 1,5e4, p(0) = 6,6e15; la solucion usa 60 mV/decada")
def test_p4_union_pn():
    r = _p4()
    assert _f(r, "phi_0") == pytest.approx(-0.35, abs=0.005)                  # oficial (4a)
    assert _f(r, "n_0") * 1e-6 == pytest.approx(8.3e3, rel=0.02)              # oficial (4b)
    assert _f(r, "p_0") * 1e-6 == pytest.approx(1.2e16, rel=0.05)
    assert _f(r, "x_i") * 1e6 == pytest.approx(0.088, abs=0.0005)             # oficial (4c)
    assert _f(_p4("5 V"), "Q_p") * 1e-4 == pytest.approx(-1.3e-7, rel=0.03)    # oficial (4d)


def test_p4_valor_del_motor_oraculo():
    """No es la comparacion oficial: con la regla de 60 mV/decada de la solucion (no del enunciado) el motor reproduce lo impreso; explica la discrepancia."""
    r = F.calc_pn_potenciales("1e23", "1e22", eps_s=_ES, phi_decada="0.06 V", **_KW)
    assert _f(r, "phi_0") == pytest.approx(-0.35, abs=0.02) and _f(r, "n_0") * 1e-6 == pytest.approx(8.3e3, rel=0.05)


def _p5():
    return F.calc_mos_estructura("6e23", "5 nm", phi_g="0.55 V", qn="1e-2", eps_s=_ES, eps_ox=_EOX, **_KW)   # Qn = 1e-6 C/cm^2


def test_p5_mos_los_calcula_el_motor():
    """phi_g = 0,55 V: potencial de la puerta n+ de polisilicio, convenio del curso (el enunciado no da su dopado)."""
    m = _p5()
    assert m.sello.veredicto == "verificado"
    assert _f(m, "Vgb") == pytest.approx(2.0, abs=0.05)                        # (5b) 2,0 V
    pt = F.calc_mos_punto("6e23", "5 nm", qs="2e-3", eps_s=_ES, eps_ox=_EOX, **_KW)   # |Q| = 2e-7 C/cm^2
    assert _f(pt, "Eox") * 1e-2 == pytest.approx(5.8e5, rel=0.005)             # (5c)
    assert _f(pt, "C") * 1e-4 == pytest.approx(2.9e-7, rel=0.02)               # (5e)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: con kT/q = 0,025 V (enunciado) el motor da VT = 0,514 V y Es = 4,05e5 V/cm; lo impreso usa 60 mV por decada")
def test_p5a_p5d_umbral_y_campo_con_el_kt_q_del_enunciado():
    m = _p5()
    assert _f(m, "Vt") == pytest.approx(0.55, abs=0.005)                       # (5a)
    assert _f(m, "Es_umbral") * 1e-2 == pytest.approx(4.2e5, rel=0.02)         # (5d)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA encadenada: con el VT del motor (0,514 V) Qn(0) = 3,4e-7 C/cm^2 frente a 3,1e-7")
def test_p6_mosfet_lineal():
    r = F.calc_mos_lineal(None, "10 um", "1 um", "0.02", "1 V", "0.1 V", f"{_f(_p5(), 'Vt')} V", tox="5 nm", eps_ox=_EOX)
    assert r.sello.veredicto == "verificado"
    assert _f(r, "Qn0") * 1e-4 == pytest.approx(3.1e-7, rel=0.02)              # (6a)
    assert _f(r, "v0") * 100 == pytest.approx(1.8e5, rel=0.03)                 # (6b)


def test_catalogo_cuenta_honestamente():
    resueltos = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    disc = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert (len(resueltos), len(disc), len(PARCIALES)) == (5, 3, 2)
    assert len(CATALOGO) == len(resueltos) + len(disc) + len(PARCIALES)
