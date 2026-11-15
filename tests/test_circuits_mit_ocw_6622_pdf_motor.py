# SPDX-License-Identifier: MIT
"""MIT OCW 6.622 PS10.1 (KPVS 26.1, filtro de entrada de un buck): el MOTOR resuelve y se compara con lo impreso (regla 11).

Esperados LEIDOS en ``mit6_622_s23_ps10_sol.pdf`` (texto, 2026-11-15): D in [0,4, 0,5] y IL in [5, 10] A (Vo = 10 V; Vin = 25 y 20 V; Po = 50 y 100 W).
Entrada: ``calc_dcdc("buck", ...)`` con Vo objetivo y R = Vo^2/Po. Los datos del enunciado (KPVS 26.1) NO estan en OCW: Vin 20-25 V, Vo 10 V y Po 50-100 W
se toman de lo que imprime la solucion. Tolerancia: 1e-9 (resultado exacto impreso).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import convertidores as C

CATALOGO = {
    "PS10.1 D y IL": ("D in [0,4; 0,5], IL in [5; 10] A", "motor: calc_dcdc"),
    "PS10.1 Ix,1 = 6,36 A, Iy,1 = 5 mA": ("armonico fundamental", "NO SOPORTADO: sin calculadora de armonicos"),
    "PS10.2 / PS10.3": ("separador EMI, asintotas de un filtro con parasitos", "NO SOPORTADO en este fichero: valores de Lf/Lc no impresos (KPVS)"),
}


@pytest.mark.parametrize("vin,po,d_of,il_of", [(25.0, 50.0, 0.4, 5.0), (20.0, 100.0, 0.5, 10.0)])
def test_ps10_1_ciclo_y_corriente_de_inductor(vin, po, d_of, il_of):
    r = C.calc_dcdc("buck", f"{vin} V", "500 kHz", "10 uH", "10 uF", f"{10.0 ** 2 / po} ohm", vo="10 V")
    assert float(r.valor["D"]) == pytest.approx(d_of, abs=1e-9)
    assert float(r.valor["IL"]) == pytest.approx(il_of, abs=1e-9)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (1, 2)
