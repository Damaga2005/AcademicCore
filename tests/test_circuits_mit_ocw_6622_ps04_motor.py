# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) PS4 (``mit6_622_s23_ps04_sol.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

El PDF se leyo entero en texto el 2026-11-16. PS4.2(c) (KPVS 7.24): V1 = 12 V, V2 = 60 V; convertidor indirecto no aislado (SEPIC) con D = 5/6 y parametro de estres
P/(D(1-D)) = 7,2 P; con transformador 5:1 se elige D = 0,5 y el estres es 4 P. El motor da D del SEPIC no aislado con ``calc_dcdc("sepic", ...)``; el estres usa la formula impresa
P/(D(1-D)) con ese D. Los valores L, C, R, f son arbitrarios (D no depende de ellos en CCM ideal).
Limites: PS4.1 (forward con devanado de desmagnetizacion: Vc >= 12,5 V; 11,1 V), PS4.2(a)(b)(d) (SEPIC aislado, relacion de espiras, entrehierro), PS4.3 (puente completo)
y PS4.4 (convertidor de 200 W con esquema) no tienen calculadora (el motor solo trae buck, boost, buck-boost, Cuk y SEPIC no aislados).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import convertidores as C

CATALOGO = {
    "PS4.2(c) D = 5/6": ("D = 5/6 (no aislado, 12 V -> 60 V)", "PARCIAL: f, L, C y R no estan en el enunciado y los elige la prueba (D no depende de ellos)"),
    "PS4.2(c) estres 7,2 P": ("P/(D(1-D)) = 7,2 P", "PARCIAL: 1/(D(1-D)) lo calcula la prueba"),
    "PS4.2(c) estres 4 P": ("D = 0,5: 4 P", "NO SOPORTADO: D = 0,5 es una eleccion con transformador 5:1; sin calculadora aislada"),
    "PS4.1": ("Vc >= 12,5 V (11,1 V con V1 = 100 V)", "NO SOPORTADO: forward con devanado de desmagnetizacion"),
    "PS4.3, PS4.4": ("puente completo, convertidor de 200 W", "NO SOPORTADO: formas de onda y esquema"),
}


def _d_sepic():
    r = C.calc_dcdc("sepic", "12 V", "100 kHz", "100 uH", "100 uF", "10 ohm", vo="60 V", l2="100 uH", c1="10 uF")
    return float(r.valor["D"])


def test_ps4_2_c_ciclo_del_convertidor_no_aislado_parcial():
    assert _d_sepic() == pytest.approx(5 / 6, abs=1e-9)                          # oficial: D = 5/6


def test_ps4_2_c_parametro_de_estres_parcial():
    d = _d_sepic()
    assert 1 / (d * (1 - d)) == pytest.approx(7.2, abs=1e-9)                     # oficial: 7,2 P (formula impresa P/(D(1-D)))


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (0, 3) and len(CATALOGO) == 5
