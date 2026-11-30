# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) PS3 y PS7 (``mit6_622_s23_ps03_sol.pdf``, ``mit6_622_s23_ps07_sol.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

Leidos enteros en texto el 2026-11-16. PS3 3.2.A (KPVS 18.8, boost): Vin = 12 V, Vout = 36 V, L = 3 uH (se lee de la cuenta impresa
(12)(2/3)(1/500k)/3u), f = 500 kHz, Pin = 100 W: D = 2/3, dIL,pp = 5,33 A, IL = 8,33 A, iL,max = 11 A, razon de rizado 0,32.
La carga R = Vo^2/P se calcula con la potencia impresa (sin perdidas). Tolerancia: media unidad de la ultima cifra impresa.
PS7 7.1 (2026-11-30): ``calc_rectificador_linea``; el enunciado (KPVS 9.6) no esta en OCW y se transcribe como lo plantea la solucion.
PS3 3.1(b)-(e) (2026-11-30): ``magneticos.calc_nucleo`` con la hoja de la figura.
Limites: el resto de PS3 (diseno del inductor con datos de hoja de caracteristicas no impresos) y PS7
7.2-7.4 (12 pulsos, inversor PWM; enunciados de KPVS no incluidos en OCW) no tienen calculadora en el motor.
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_potencia_conmutada as PC
from academic_core.domain.circuits.circuits import convertidores as C
from academic_core.domain.circuits.circuits import magneticos as MG

CATALOGO = {
    "PS3 3.2.A boost": ("D = 2/3; dIL,pp = 5,33 A; IL = 8,33 A; iL,max = 11 A; rizado 0,32", "motor: calc_dcdc"),
    "PS3 3.1(a)": ("modelo de circuito magnetico (dibujo y expresiones)", "NO SOPORTADO: respuesta en dibujo"),
    "PS3 3.1(b)-(e)": ("AL = 2,8 uH/vuelta^2; 12,4 A.vueltas; 1,24 A; Rgap 19,83e5; 42,8 uH; 8,18 A; 1,43 mJ; 0,22 mJ; x6,6",
                       "motor: magneticos.calc_nucleo con la hoja de la figura 1"),
    "PS3 3.2.B": ("RM10, N = 2, entrehierro 142 um, hilo AWG11, perdidas 766 mW", "NO SOPORTADO: diseno de inductor (magneticos)"),
    "PS7 7.1": ("FP trifasico 3/pi = 0,955; monofasico 2 raiz2/pi = 0,900", "motor: calc_rectificador_linea (puente de diodos, I_d constante)"),
    "PS7 7.2-7.4": ("12 pulsos, inversor trifasico, PWM con tercer armonico", "NO SOPORTADO: formas de onda sin calculadora"),
}


def test_ps3_3_2_a_boost():
    r = C.calc_dcdc("boost", "12 V", "500 kHz", "3 uH", "100 uF", None, vo="36 V", po="100 W")
    v = r.valor
    assert float(v["D"]) == pytest.approx(2 / 3, abs=1e-9)                         # oficial: D = 2/3
    assert float(v["dIL"]) == pytest.approx(5.33, abs=0.005)                        # oficial: 5,33 A
    assert float(v["IL"]) == pytest.approx(8.33, abs=0.005)                         # oficial: 8,33 A
    assert float(v["seleccion"]["IL_max"]) == pytest.approx(11.0, abs=0.005)        # oficial: iL,max = 11 A
    assert float(v["rizado_rel"]) == pytest.approx(0.32, abs=0.005)                # oficial: 0,32


# PS3 3.1: datos de la figura 1 (hoja Ferroxcube ER35/21/11: le = 90,8 mm, Ae = 107 mm^2, Amin = 100 mm^2, pierna central
# de 11,3 mm de diametro) y del texto (3C90, mu = 1900 mu0, Bs = 0,35 T; N = 10; entrehierro de 250 um en la pierna central).
# La solucion imprime varias cifras truncadas (8,187 -> 8,18; 19,837e5 -> 19,83e5): tolerancia de una unidad de la ultima cifra.
_ER35 = dict(le="90.8 mm", ae="107 mm2", mur="1900", bsat="0.35 T", n="10", amin="100 mm2")


def test_ps3_3_1_b_d_sin_entrehierro():
    r = MG.calc_nucleo(**_ER35)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["AL"]) * 1e6 == pytest.approx(2.8, abs=0.05)                # oficial: AL ~ 2,8 uH/vuelta^2
    assert float(r.valor["NI_max"]) == pytest.approx(12.4, abs=0.1)                  # oficial: (Ni)max ~ 12,4 A.vueltas
    assert float(r.valor["I_sat"]) == pytest.approx(1.24, abs=0.01)                  # oficial: Is ~ 1,24 A (N = 10)


def test_ps3_3_1_e_con_entrehierro():
    r = MG.calc_nucleo(**_ER35, lg="250 um", dg="11.3 mm")
    v = r.valor
    assert r.sello.veredicto == "verificado"
    assert float(v["R_gap"]) / 1e5 == pytest.approx(19.83, abs=0.01)                 # oficial: Rgap ~ 19,83e5 A/Wb
    assert float(v["L"]) * 1e6 == pytest.approx(42.8, abs=0.05)                      # oficial: L' ~ 42,8 uH
    assert float(v["I_sat"]) == pytest.approx(8.18, abs=0.01)                        # oficial: Is' ~ 8,18 A
    assert float(v["energia"]) * 1e3 == pytest.approx(1.43, abs=0.005)               # oficial: 1,43 mJ
    assert float(v["energia_sin_gap"]) * 1e3 == pytest.approx(0.22, abs=0.005)       # oficial: 0,22 mJ
    assert float(v["ganancia_energia"]) == pytest.approx(6.6, abs=0.05)              # oficial: x6,6


# PS7 7.1 (KPVS 9.6): el enunciado del libro no esta en OCW; se transcribe como lo plantea la solucion impresa: puente de
# diodos (alfa = 0) con corriente continua I_d constante, una fase frente a tres. El FP no depende de I_d: no se da.
@pytest.mark.parametrize(("fases", "oficial"), [("3", 0.955), ("1", 0.900)])
def test_ps7_7_1_factor_de_potencia(fases, oficial):
    r = PC.calc_rectificador_linea(fases)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["PF"]) == pytest.approx(oficial, abs=0.0005)               # oficial: 3/pi = 0,955; 2 raiz2/pi = 0,900


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (3, 3) and len(CATALOGO) == 6
