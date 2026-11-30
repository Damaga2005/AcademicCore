# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 (otono 2009 y examenes S06/S08/F09): apartados anadidos tras LEER los PDF oficiales (regla 11).

Fuente: ``MIT6_012F09_exam1_s08_sol.pdf``, ``..._exam2_s08_sol.pdf``, ``..._exam2_sol.pdf`` (soluciones) y los enunciados
``..._exam1_s08.pdf`` (descargados el 2026-11-15 del zip oficial; huellas SHA-256 en el manifiesto, 82/82 OK). Los esperados salen
del texto de esas soluciones; ninguno sale del motor. Convenios de las soluciones: ni = 1e10 cm^-3, regla de 60 mV/decada.
Hallazgo de la lectura: S08 e1 P3(a) NO era «no recuperable»: el enunciado da N_D1 = 1e20 y N_A3 = 1e17 cm^-3 (el fichero anterior
lo marcaba «no soportado» sin haber leido el enunciado).
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): S08 e2 P3 (K y biseccion de ID en la prueba) y F09 e2
P1a (carga por area multiplicada en la prueba) son PARCIALES; F09 e1 P2 lo resuelve el motor en ``..._mathlab_motor.py``; S08 e1 P3a lee
phi_B del motor en vez de sumar los dos potenciales.
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P
from academic_core.domain.circuits.circuits import dispositivos_ext as X

CATALOGO = {
    "S08 e1 P3a": ("Dphi13 = 0,55 + 0,42 = 0,97 V (N_D1=1e20, N_A3=1e17)", "DISCREPANCIA: motor con 60 mV/dec da 0,60 + 0,42 = 1,02 V (xfail estricto)"),
    "S08 e2 P3e": ("P_estatica (VIN=5 V) = 16,8 mW", "PARCIAL: K de los datos, ID por biseccion y P = ID VDD en la prueba"),
    "S08 e2 P3d": ("Av = -gmn/(gon+gop) = -6,6", "PARCIAL: ID por biseccion en la prueba"),
    "F09 e2 P3a": ("ID,sat ~ 1,2 mA", "motor: calc_mos_canal (Cox de tox)"),
    "F09 e2 P3b": ("ro ~ 800 kohm", "motor: calc_mos_ps con la ID del motor (3a); K no interviene en ro"),
    "F09 e2 P1a": ("DQ = 1e-16 C", "PARCIAL: la prueba multiplica la carga por unidad de area por W L"),
    "F09 e2 P1c": ("gm = 1,5 uS, go = 1,1 uS, RL = 900 kohm, Av ~ -0,7", "NO SOPORTADO: ID(VGS,VDS) arbitraria del enunciado"),
    "F09 e2 P2": ("VFB = 1,5 phi_n, VT, Dvfb = -sigma t/eps", "NO SOPORTADO: MOS con dielectrico de constante dada y perfil de potencial propuesto"),
    "F09 e2 P3c-e": ("tabla NAND, anchos W_n = W_min, W_p = 2,5 W_min", "NO SOPORTADO: logica / dimensionado cualitativo"),
    "S08 e2 P1/P3a-c": ("cualitativo y curvas de transferencia", "NO SOPORTADO: respuestas cualitativas o graficas"),
    "S08 e2 P2f": ("v_CS(L/2) por integracion del canal", "NO SOPORTADO: expresion simbolica, la solucion no da cifra"),
    "S08 e2 P3f": ("P_estatica sub-umbral ~ 1e-17 W (I0 = 9,3e-7 A)", "motor: calc_mos_subumbral con W/L, mu y C*ox y VDD"),
    "S08 e1 P3b-f": ("rho(x), E(x), phi(x), C = eps/(L + xD)", "NO SOPORTADO: perfiles; cifra solo en (a)"),
    "F09 e1 P3": ("perfiles de exceso de portadores (generacion puntual)", "NO SOPORTADO: respuesta simbolica/grafica"),
    "F09 e1 P1c": ("diodos A/B: cual tiene mayor IS, mas exceso, mas vaciamiento", "NO SOPORTADO: respuestas cualitativas con explicacion"),
    "F09 e1 P1d(i)": ("p'(0-) = 2e12, n'(0+) = n'(1-) = 1e13, p'(1+) = 2e13 cm^-3 (y p_oE, n_oB, p_oC)", "motor: calc_bjt_base_corta"),
    "F09 e1 P1d(ii)(iii)": ("beta_F = 13,3; NDE = 3,75e18 cm^-3 para beta = 100", "motor: calc_bjt_base_corta"),
    "S06 e2 P2": ("beta_F = 100, r = 50, N_AB = 1e17, N_DE = 1e19", "NO SOPORTADO: lectura de curva Gummel y BJT por dopados"),
    "S06 e1 P2-P3": ("tau_min = 2,5 us, 3,2e13 cm-2 s-1, phi_b = 0,84 V, V1 = -2,4 V, C = 5e-9 F/cm2", "NO SOPORTADO en este fichero: aritmetica sin enunciado transcrito; no se reconstruye sin leer figuras"),
}


# xfail estricto: el test mide la discrepancia; el motor da 1,02 V
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="DISCREPANCIA S08 e1 P3a: oficial 0,97 V (0,55 + 0,42); la regla de 60 mV/dec da 0,60 + 0,42 = 1,02 V")
def test_s08_e1_p3a_potencial_total_n_mas_p():
    pn = P.calc_pn_potenciales("1e23", "1e26", ni="1e16", phi_decada="0.06 V")           # N_A3 = 1e17, N_D1 = 1e20 cm^-3
    assert float(pn.valor["phi_B"]) == pytest.approx(0.97, abs=0.005)                       # oficial: 0,55 + 0,42 = 0,97 V


def _bisect_lineal(f, lo, hi, objetivo, n=200):
    creciente = f(hi) > f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        if (f(m) < objetivo) == creciente:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


K_P = 25 * 200 * 6e-7 / 2        # (Wp/Lp) mu_h C'ox / 2 en A/V2 (K del motor: ID = K Vov^2); datos del enunciado S08 e2 P3


def test_s08_e2_p3e_potencia_estatica_parcial():
    # ID tal que el motor dé Vov = VDD - VGG - |VT| = 5 - 2,5 - 1 = 1,5 V (se busca con el motor, no se calcula a mano)
    idd = _bisect_lineal(lambda i: float(D.calc_mos_ps(f"{i:.12g} A", f"{K_P:.12g}", "1 V").valor["Vov"]), 1e-6, 1e-1, 1.5)
    assert idd * 5.0 * 1e3 == pytest.approx(16.8, abs=0.1)        # oficial: 16,8 mW (el impreso trunca 16,875)


def test_s08_e2_p3d_ganancia_en_el_punto_de_umbral_parcial():
    idd = _bisect_lineal(lambda i: float(D.calc_mos_ps(f"{i:.12g} A", f"{K_P:.12g}", "1 V").valor["Vov"]), 1e-6, 1e-1, 1.5)
    p = D.calc_mos_ps(f"{idd:.12g} A", f"{K_P:.12g}", "1 V", "0.1")                             # p: su ro es la carga del n
    n = D.calc_mos_ps(f"{idd:.12g} A", f"{K_P:.12g}", "1 V", "0.1", rd=f"{float(p.valor['ro']):.12g} ohm")
    assert float(n.valor["Av"]) == pytest.approx(-6.6, abs=0.1)                                 # oficial: -6,6 (2/(1,5*0.2) = 6,67)


def _id_f09e2():
    # W/L = 135/35 (nm), mu_e = 500 cm2/Vs = 0,05 m2/Vs, C'ox = 3,5e-13/1e-7 F/cm2 = 3,5e-2 F/m2, VGS - VT = 0,6 V, VDS = 1 V
    r = P.calc_mos_canal(None, "135 nm", "35 nm", "0.05", "1 V", "1 V", vt="0.4 V", tox="1 nm", eps_ox="3.5e-11")   # eps_ox = 3,5e-13 F/cm
    assert r.valor["region"].startswith("satur")
    return float(r.valor["ID"])


def test_f09_e2_p3a_corriente_de_saturacion():
    assert _id_f09e2() * 1e3 == pytest.approx(1.2, rel=0.02)         # oficial: ~1,2 mA (con (1+lambda(VDS-VDSsat)) = 1,0006)


def test_f09_e2_p3b_resistencia_de_salida():
    idd = _id_f09e2()
    ro = float(D.calc_mos_ps(f"{idd:.12g} A", "1e-3", "0.4 V", "1e-3").valor["ro"])             # lambda = 1e-3 V^-1
    assert ro == pytest.approx(8.0e5, rel=0.05)                      # oficial: ~800 000 ohm (10^-6/1,2 = 833 k)


def test_f09_e2_p1a_carga_adicional_en_la_inversion_parcial():
    r = P.calc_mos_canal("1e-4", "5e-6", "2e-7", "0.05", "2 V", "1e-6 V", vt="1 V")        # C'ox = 1e-8 F/cm2; W = 5e-4 cm; L = 2e-5 cm
    qtot = abs(float(r.valor["Qn0"])) * 5e-6 * 2e-7
    assert qtot == pytest.approx(1e-16, rel=1e-3)                    # oficial: 1e-16 C


def test_s08_e2_p3f_potencia_estatica_subumbral():
    """Datos de la solucion: Wn/Ln = 10, mu_e = 500 cm^2/Vs, C*ox = 6e-7 F/cm^2, n = 1,5, kT/q = 0,025 V, VTn = 1 V, VDD = 5 V;
    con VIN = 0 el nMOS tiene VGS = 0. La respuesta impresa es un orden de magnitud («~1e-17 W ~ 0»): se compara el
    exponente decimal (media decada). El I_D intermedio no se compara: la solucion aproxima e^(-26,7) por «e^-27 ~ 1,6e-12»."""
    r = X.calc_mos_subumbral(None, "0 V", "1 V", "1.5", "0.025 V", w="10 um", l="1 um", mu="500 cm2/Vs",
                             cox="6e-7 F/cm2", vdd="5 V")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["I0"]) == pytest.approx(9.3e-7, rel=0.01)              # oficial: 9,3e-7 (prefactor)
    assert math.log10(float(r.valor["P"])) == pytest.approx(-17, abs=0.5)        # oficial: P ~ 1e-17 W


def test_f09_e1_p1d_bjt_de_base_corta():
    """F09 examen 1, P1(d): dopados y anchuras de la figura (emisor de -1 a 0 um, base de 0 a 1 um), De y Dh del enunciado,
    ni = 1e10 cm^-3 (P1(a)) y la regla de 60 mV/decada de la nota 3 de la portada."""
    r = P.calc_bjt_base_corta("5e17 cm-3", "1e17 cm-3", "5e16 cm-3", "1 um", "1 um", "40 cm2/s", "15 cm2/s",
                              vbe="0.6 V", vbc="0.6 V", ni="1e10 cm-3", regla_60mv=True, beta_objetivo="100")
    v = {k: float(x) for k, x in r.valor.items() if x is not None}
    assert r.sello.veredicto == "verificado"
    cm3 = 1e6                                                                      # m^-3 por cm^-3
    assert v["p_oE"] / cm3 == pytest.approx(2e2, rel=1e-9)                        # oficial: poE = 2e2 cm^-3
    assert v["n_oB"] / cm3 == pytest.approx(1e3, rel=1e-9)                        # oficial: noB = 1e3
    assert v["p_oC"] / cm3 == pytest.approx(2e3, rel=1e-9)                        # oficial: poC = 2e3
    assert v["p_E"] / cm3 == pytest.approx(2e12, rel=1e-6)                        # oficial: p'(0-) = 2e12
    assert v["n_B0"] / cm3 == pytest.approx(1e13, rel=1e-6)                       # oficial: n'(0+) = 1e13
    assert v["n_BW"] / cm3 == pytest.approx(1e13, rel=1e-6)                       # oficial: n'(1-) = 1e13
    assert v["p_C"] / cm3 == pytest.approx(2e13, rel=1e-6)                        # oficial: p'(1+) = 2e13
    assert v["beta_F"] == pytest.approx(13.3, abs=0.05)                           # oficial: beta_F = 13,3
    assert v["NDE_para_beta"] / cm3 == pytest.approx(3.75e18, rel=1e-9)           # oficial: NDE = 3,75e18 cm^-3


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    dis = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(dis), len(ns), len(par)) == (5, 1, 10, 3) and len(CATALOGO) == 19
