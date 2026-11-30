# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) PS2 (``mit6_622_s23_ps02_sol.pdf``): el MOTOR resuelve y se compara con lo impreso (regla 11).

El PDF se leyo entero en texto el 2026-11-16. PS2.3 (KPVS 5.18, convertidor inversor tipo Cuk): Vo/Vg = -D/(1-D) (e) y |VC| = Vg/(1-D) (f).
El motor da |Vo|/Vg con ``calc_dcdc("cuk", ...)``: devuelve el modulo, no el signo (la inversion de polaridad no se informa); se compara el modulo.
Limites: PS2.1 (boost con resistencia de fuente: D = 0,733 o 0,85) lo cubre otro fichero; PS2.2 (interruptores del SEPIC), PS2.3(a)-(d) (cualitativo),
PS2.4 (buck: L >= 3,46 uH, C >= 5 uF; los datos Vin, D, f no se imprimen en la solucion) no tienen datos suficientes o calculadora.
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import convertidores as C

CATALOGO = {
    "PS2.3(e) |Vo|/Vg": ("D/(1-D) (con signo -)", "PARCIAL: la respuesta es simbolica en D; la prueba elige D, L, C y R"),
    "PS2.1": ("D = 0,733 o 0,85", "EN OTRO FICHERO: test_circuits_mit_ocw_6622.py (PARCIAL)"),
    "PS2.2, PS2.3(a)-(d)(f), PS2.4": ("interruptores, relaciones cualitativas, diseno de L y C sin datos", "NO SOPORTADO"),
}


@pytest.mark.parametrize("d", ["0.3", "0.5", "0.6"])
def test_ps2_3_e_relacion_de_conversion_parcial(d):
    r = C.calc_dcdc("cuk", "12 V", "100 kHz", "100 uH", "100 uF", "10 ohm", d=d, l2="100 uH", c1="10 uF")
    dd = float(d)
    assert float(r.valor["M"]) == pytest.approx(dd / (1 - dd), abs=1e-9)           # oficial: |Vo/Vg| = D/(1-D)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (0, 1) and len(CATALOGO) == 3
