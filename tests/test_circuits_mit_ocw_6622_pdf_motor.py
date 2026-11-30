# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 PS10.1 (KPVS 26.1, filtro de entrada de un buck): el MOTOR resuelve y se compara con lo impreso (regla 11).

Esperados LEIDOS en ``mit6_622_s23_ps09_sol.pdf`` (Mc > 368 kA/s) y ``mit6_622_s23_ps10_sol.pdf`` (texto, 2026-11-15): D in [0,4, 0,5] y IL in [5, 10] A (Vo = 10 V; Vin = 25 y 20 V; Po = 50 y 100 W).
Entrada: ``calc_dcdc("buck", ...)`` con Vo objetivo y R = Vo^2/Po. Los datos del enunciado (KPVS 26.1) NO estan en OCW: Vin 20-25 V, Vo 10 V y Po 50-100 W
se toman de lo que imprime la solucion. Tolerancia: 1e-9 (resultado exacto impreso).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_potencia_conmutada as PC
from academic_core.domain.circuits.circuits import convertidores as C

CATALOGO = {
    "PS10.1 D y IL": ("D in [0,4; 0,5], IL in [5; 10] A", "motor: calc_dcdc (con Po: R = Vo^2/Po la calcula el motor)"),
    "PS9.1 Mc": ("Mc > 368 kA/s (Vin 15 V, Vo 10 V, L 6,8 uH)", "PARCIAL: f, C y R no los da el enunciado y los elige la prueba (Mc no depende de ellos)"),
    "PS10.1 Ix,1 = 6,36 A": ("caso peor del armonico fundamental de la corriente de entrada", "motor: calc_buck_entrada_armonico"),
    "PS10.1 Iy,1 = 5 mA": ("requisito de rizado con un factor 3 de margen", "NO SOPORTADO: el requisito viene del ejemplo 26.1 de KPVS, no impreso"),
    "PS10.2 / PS10.3": ("separador EMI, asintotas de un filtro con parasitos", "NO SOPORTADO en este fichero: valores de Lf/Lc no impresos (KPVS)"),
}


@pytest.mark.parametrize("vin,po,d_of,il_of", [(25.0, 50.0, 0.4, 5.0), (20.0, 100.0, 0.5, 10.0)])
def test_ps10_1_ciclo_y_corriente_de_inductor(vin, po, d_of, il_of):
    r = C.calc_dcdc("buck", f"{vin} V", "500 kHz", "10 uH", "10 uF", None, vo="10 V", po=f"{po} W")
    assert float(r.valor["D"]) == pytest.approx(d_of, abs=1e-9)
    assert float(r.valor["IL"]) == pytest.approx(il_of, abs=1e-9)


def test_ps10_1_armonico_fundamental_caso_peor():
    r = PC.calc_buck_entrada_armonico("20 V", "25 V", "10 V", "50 W", "100 W", "1")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["D_peor"]) == pytest.approx(0.5, abs=1e-9)                # oficial: caso peor en D = 0,5
    assert float(r.valor["IL_peor"]) == pytest.approx(10.0, abs=1e-9)              # oficial: e IL = 10 A
    assert float(r.valor["Ix_n_peor"]) == pytest.approx(6.36, abs=0.01)            # oficial: Ix,1 = 6,36 A (2*10/pi = 6,366)


def test_ps9_1_rampa_de_compensacion_minima_parcial():
    """PARCIAL: f, C y R los elige la prueba (no estan en el enunciado; Mc no depende de ellos). Mc_min lo da el motor."""
    r = C.calc_dcdc("buck", "15 V", "500 kHz", "6.8 uH", "100 uF", "1 ohm", vo="10 V")
    assert float(r.valor["Mc_min"]) == pytest.approx(368e3, abs=0.5e3)       # oficial: Mc > 368 kA/s (367,6 exacto)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(par), len(ns)) == (2, 1, 2)
