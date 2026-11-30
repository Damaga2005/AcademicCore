# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) PS4 (``mit6_622_s23_ps04_sol.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

El PDF se leyo entero en texto el 2026-11-16. PS4.2(c) (KPVS 7.24): V1 = 12 V, V2 = 60 V; convertidor indirecto no aislado (SEPIC) con D = 5/6 y parametro de estres
P/(D(1-D)) = 7,2 P; con transformador 5:1 se elige D = 0,5 y el estres es 4 P. Desde el 2026-11-30 el motor da D y el estres con ``calc_estres_indirecto`` (antes la prueba elegia L, C, R y f y hacia
1/(D(1-D))) y PS4.1 con ``calc_forward_reset``.
Limites: PS4.2(a)(b)(d) (SEPIC aislado, relacion de espiras, entrehierro), PS4.3 (puente completo)
y PS4.4 (convertidor de 200 W con esquema) no tienen calculadora (el motor solo trae buck, boost, buck-boost, Cuk y SEPIC no aislados).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_potencia_conmutada as PC

CATALOGO = {
    "PS4.2(c) D = 5/6": ("D = 5/6 (no aislado, 12 V -> 60 V)", "motor: calc_estres_indirecto (sin L, C, R ni f inventados)"),
    "PS4.2(c) estres 7,2 P": ("P/(D(1-D)) = 7,2 P", "motor: calc_estres_indirecto"),
    "PS4.2(c) estres 4 P": ("D = 0,5: 4 P", "NO SOPORTADO: D = 0,5 es una eleccion con transformador 5:1; sin calculadora aislada"),
    "PS4.1": ("Vc >= 12,5 V (11,1 V con V1 = 100 V)", "motor: calc_forward_reset"),
    "PS4.3, PS4.4": ("puente completo, convertidor de 200 W", "NO SOPORTADO: formas de onda y esquema"),
}


def test_ps4_2_c_ciclo_y_estres_del_convertidor_no_aislado():
    r = PC.calc_estres_indirecto("12 V", "60 V")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["D"]) == pytest.approx(5 / 6, abs=1e-9)                  # oficial: D = 5/6
    assert float(r.valor["estres_P"]) == pytest.approx(7.2, abs=1e-9)             # oficial: 7,2 P


# PS4.1 (KPVS 7.1): el enunciado del libro no esta en OCW; datos que cita la solucion: V2 = 5 V, N = 2, V1 de 50 a 100 V.
def test_ps4_1_tension_de_reset_del_forward():
    r = PC.calc_forward_reset("50 V", "100 V", "5 V", "2")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["Vc_min_en_V1max"]) == pytest.approx(11.1, abs=0.05)    # oficial: Vc = 11,1 V con V1 = 100 V
    assert float(r.valor["Vc_min_en_V1min"]) == pytest.approx(12.5, abs=0.05)    # oficial: Vc = 12,5 V con V1 = 50 V
    assert float(r.valor["Vc_min"]) == pytest.approx(12.5, abs=0.05)             # oficial: Vc >= 12,5 V en todo el rango


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (3, 2) and len(CATALOGO) == 5
