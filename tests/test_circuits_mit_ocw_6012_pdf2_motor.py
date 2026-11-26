# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 Quiz 2 otono 2005 P3 (diodo, rd y Cd al cambiar area/espesor): el MOTOR resuelve y se compara con lo impreso (regla 11).

Esperados LEIDOS en las imagenes de ``q2_soln.pdf`` y ``final_soln.pdf`` (P2d, P3c) (paginas de P3, 2026-11-15): rd = 25 ohm, Cd = 40 pF (base); (3a) misma corriente: 25 ohm, 40 pF;
(3b) area x2 a igual tension: 12,5 ohm, 80 pF; (3c) dopado x2 a igual corriente: 25 ohm, 40 pF; (3d) a igual tension: 50 ohm, 20 pF; (3e) espesor x2 a igual corriente: 25 ohm, 160 pF; (3f) espesor x2 a igual tension: 50 ohm, 80 pF.
Entrada del motor: ``calc_capacidad_difusion`` en regimen de base corta (tau = W^2/2D, de modo que duplicar W cuadruplica tau POR EL MOTOR);
base: I = 1 mA (rd = kT/qI = 25 ohm con kT/q = 25 mV del enunciado), W = 1 um, D = 5e-4 m2/s -> tau = 1 ns.
Reglas fisicas que fija el test (no el motor): area x2 a igual V -> I x2; espesor x2 a igual V -> I/2 (impreso: «I tambien baja por 2»).
Tolerancia: 5 % (el motor usa kT/q = 25,85 mV a 300 K; el enunciado 25 mV).
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import dispositivos_ext as X

CATALOGO = {
    "Q2 f05 P3(a)": ("rd = 25 ohm, Cd = 40 pF", "motor: calc_capacidad_difusion"),
    "Q2 f05 P3(b)": ("rd = 12,5 ohm, Cd = 80 pF", "motor: calc_capacidad_difusion"),
    "Q2 f05 P3(e)": ("rd = 25 ohm, Cd = 160 pF", "motor: calc_capacidad_difusion"),
    "Q2 f05 P3(f)": ("rd = 50 ohm, Cd = 80 pF", "motor: calc_capacidad_difusion"),
    "Q2 f05 P3(c)": ("dopado x2 a igual corriente: 25 ohm, 40 pF", "motor: calc_capacidad_difusion"),
    "Q2 f05 P3(d)": ("dopado x2 a igual tension: 50 ohm, 20 pF", "motor: calc_capacidad_difusion"),
    "Q2 f05 P4(a)": ("E = 1/2 CL VDD^2 = 1,25e-12 J", "NO SOPORTADO: el motor no calcula la energia de un condensador de carga de un inversor"),
    "Q2 f05 P1": ("Qn(L) = 6,2e-7, v = 1e6, VT 0,27 (leidos), Qn(0) 7,5e-7, v(0) 5,3e6", "motor: ver q2_finales_motor (cifras releidas: coinciden)"),
    "Final f05 P2(d)": ("Ic = 0,14 uA (VBE = 0,6 V, kT/q = 25 mV)", "motor: calc_is_diodo (I_S) y exp(VBE/25 mV) fuera"),
    "Final f05 P3(c)": ("VBIAS = 2,5 - 1,28 = 1,22 V", "motor: calc_mos_ps"),
    "Final f05 P3(e)": ("Av = 2,7e4 V/V (gm6 = 707 uS, rocc = 40 Mohm)", "DISCREPANCIA: el motor da gm8 = 400 uS (el impreso escribe 40 uS) -> Av ~ 1,8e5 (xfail estricto)"),
    "Final f05 P3(d)": ("M13 = 16/1", "NO SOPORTADO: espejo de corriente por razon W/L (aritmetica)"),
    "Final f05 P2(f)": ("xd = 0,037 um, Ic = 0,13 uA", "NO SOPORTADO: vaciamiento bajo puerta con VBS sin calculadora"),
    "Q2 f05 P2": ("RK = 16 V^-1 de las graficas", "NO SOPORTADO: lectura de graficas"),
}


def _rd_cd(i_ma, w_um):
    r = X.calc_capacidad_difusion(None, f"{i_ma} mA", ancho_neutro=f"{w_um}e-6 m", d="5e-4 m2/s", l_difusion="1 mm")
    return float(r.valor["rd"]), float(r.valor["Cd"]) * 1e12


@pytest.mark.parametrize("clave,i_ma,w_um,rd_of,cd_of", [
    ("3a", 1.0, 1.0, 25.0, 40.0), ("3c", 1.0, 1.0, 25.0, 40.0), ("3d", 0.5, 1.0, 50.0, 20.0), ("3b", 2.0, 1.0, 12.5, 80.0), ("3e", 1.0, 2.0, 25.0, 160.0), ("3f", 0.5, 2.0, 50.0, 80.0)])
def test_q2_f05_p3_rd_y_cd(clave, i_ma, w_um, rd_of, cd_of):
    rd, cd = _rd_cd(i_ma, w_um)
    assert rd == pytest.approx(rd_of, rel=0.05)
    assert cd == pytest.approx(cd_of, rel=0.05)


def test_final_f05_p2d_corriente_de_colector_del_bjt_lateral():
    # Dn = 20 cm2/s, Na = 1e17 cm-3, W_B = 0,15 um, A_E = x_j W = 0,25 um x 10 um; el termino de huecos se anula (Nd enorme, base ancha)
    r = X.calc_is_diodo("2e-3 m2/s", "1e-12 m2/s", "1 mm", "1 mm", "1e23 m-3", "1e30 m-3", "2.5e-12 m2", ni="1e16 m-3",
                        wp="0.15e-6 m", wn="1 mm")
    ic = float(r.valor["IS"]) * math.exp(0.6 / 0.025)
    assert ic == pytest.approx(0.14e-6, rel=0.05)                      # oficial: 0,14 uA (1,4e-7 A)


def test_final_f05_p3c_vbias():
    from academic_core.domain.circuits.circuits import calc_dispositivos as D
    k = 0.5 * 50e-6 * 50                                                  # M6: W/L = 50/1, mu_p Cox = 50 uA/V2 (K del motor)
    vov = float(D.calc_mos_ps("100 uA", f"{k}", "1 V").valor["Vov"])
    assert 2.5 - (vov + 1.0) == pytest.approx(1.22, abs=0.005)           # oficial: VSG = 1,28 V, VBIAS = 1,22 V


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA Final f05 P3(e): oficial 2,7e4 usa gm8 = 40 uS; sqrt(2 (8) 100u 100u) = 400 uS -> Av ~ 1,8e5")
def test_final_f05_p3e_ganancia_hasta_x():
    from academic_core.domain.circuits.circuits import calc_dispositivos as D

    def disp(w_l, mucox):
        r = D.calc_mos_ps("100 uA", f"{0.5 * mucox * w_l}", "1 V", lam="0.01")
        return float(r.valor["gm"]), float(r.valor["ro"])
    gm6, ro6 = disp(50, 50e-6)           # M6 = M7 (PMOS 50/1)
    gm8, ro8 = disp(8, 100e-6)           # M8 = M9 (NMOS 8/1); ro8 = ro9
    rocc = gm8 * ro8 * ro8
    gmro = gm6 * ro6 * ro6
    av = gm6 * (rocc * gmro / (rocc + gmro))
    assert av == pytest.approx(2.7e4, rel=0.05)                          # oficial: 2,7e4 V/V


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    dis = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert (len(ok), len(dis), len(ns)) == (9, 1, 4) and len(CATALOGO) == 14
