# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) PS3 y PS7 (``mit6_622_s23_ps03_sol.pdf``, ``mit6_622_s23_ps07_sol.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

Leidos enteros en texto el 2026-11-16. PS3 3.2.A (KPVS 18.8, boost): Vin = 12 V, Vout = 36 V, L = 3 uH (se lee de la cuenta impresa
(12)(2/3)(1/500k)/3u), f = 500 kHz, Pin = 100 W: D = 2/3, dIL,pp = 5,33 A, IL = 8,33 A, iL,max = 11 A, razon de rizado 0,32.
La carga R = Vo^2/P se calcula con la potencia impresa (sin perdidas). Tolerancia: media unidad de la ultima cifra impresa.
Limites: el resto de PS3 (nucleo Ferroxcube, entrehierro, diseno del inductor con datos de hoja de caracteristicas no impresos) y PS7
(rectificadores trifasicos, 12 pulsos, inversor PWM; enunciados de KPVS no incluidos en OCW) no tienen calculadora en el motor.
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import convertidores as C

CATALOGO = {
    "PS3 3.2.A boost": ("D = 2/3; dIL,pp = 5,33 A; IL = 8,33 A; iL,max = 11 A; rizado 0,32", "motor: calc_dcdc"),
    "PS3 3.1 (A-E)": ("reluctancias, AL = 2,8 uH/vuelta^2, 12,4 A.vueltas, entrehierro 42,8 uH", "NO SOPORTADO: depende de la hoja de caracteristicas del nucleo, sin calculadora de magneticos"),
    "PS3 3.2.B": ("RM10, N = 2, entrehierro 142 um, hilo AWG11, perdidas 766 mW", "NO SOPORTADO: diseno de inductor (magneticos)"),
    "PS7 7.1": ("FP trifasico 3/pi = 0,955; monofasico 2 raiz2/pi = 0,900", "NO SOPORTADO: sin calculadora de factor de potencia de rectificadores"),
    "PS7 7.2-7.4": ("12 pulsos, inversor trifasico, PWM con tercer armonico", "NO SOPORTADO: formas de onda sin calculadora"),
}


def test_ps3_3_2_a_boost():
    r = C.calc_dcdc("boost", "12 V", "500 kHz", "3 uH", "100 uF", f"{36.0 ** 2 / 100} ohm", vo="36 V")
    v = r.valor
    assert float(v["D"]) == pytest.approx(2 / 3, abs=1e-9)                         # oficial: D = 2/3
    assert float(v["dIL"]) == pytest.approx(5.33, abs=0.005)                        # oficial: 5,33 A
    assert float(v["IL"]) == pytest.approx(8.33, abs=0.005)                         # oficial: 8,33 A
    assert float(v["seleccion"]["IL_max"]) == pytest.approx(11.0, abs=0.005)        # oficial: iL,max = 11 A
    assert float(v["dIL"]) / 2 / float(v["IL"]) == pytest.approx(0.32, abs=0.005)   # oficial: 0,32


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (1, 4) and len(CATALOGO) == 5
