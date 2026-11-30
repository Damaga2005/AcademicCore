# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (PS5 termico) y 6.013 (PS4.3 a): el MOTOR resuelve y se compara con la cifra impresa (regla 11).

Esperados: cifras de ``mit6_622_s23_ps05_sol.pdf`` y ``MIT6_013S09_sol_pset04.pdf`` tal como las transcribieron
``test_circuits_mit_ocw_6622_ampliacion.py`` y ``test_circuits_mit_ocw_6013_ampliacion.py`` (PDF descargados el 2026-11-15, huellas
82/82 OK; lo transcrito de PS5.3 y de PS4.3 se contrasto con el PDF). PS5.1 CORREGIDO tras leer el PDF: la solucion imprime
R_jC = 1,2, R_CS = 0,2, R_SA = 1,2 C/W y Tj <= 150 C (el problema es «KPVS 25.4», no esta en OCW; TA no se imprime). Con esos datos
los dos resultados impresos (36,67 W con 2 dispositivos y 50 W con 1) NO son compatibles con una misma TA: ver el xfail estricto.
(La version anterior de este fichero «deducia» R_SA = 0,8 y R_jC + R_CS = 1,4 para que cuadraran: era un dato inventado.)
Tolerancia: media unidad de la ultima cifra impresa.
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "6.622 PS5.1 (2 disp.)": ("36,67 W con TA que el PDF no imprime", "NO SOPORTADO: TA no impresa (solo se puede deducir TA = 10,7 C de este resultado)"),
    "6.622 PS5.1 (1 disp.)": ("50 W", "PARCIAL; DISCREPANCIA: TA buscada por biseccion en la prueba; con los datos impresos y la TA de 36,67 W el motor da 53,6 W (xfail estricto)"),
    "6.622 PS5.2(a)": ("R_FR4 = 69,6; R_via = 134,83; 5,39 -> 6 vias; con FR4 -> 4 vias", "motor: calc_vias_termicas (rho de TI AN-2020, que cita el enunciado)"),
    "6.622 PS5.2(a) 3,43": ("n con FR4 = 3,43", "DISCREPANCIA: (1/25 - 1/69,6) x 134,83 = 3,456; el 3,43 impreso es un error de cuenta"),
    "6.622 PS5.3 I_pk": ("I_pk = 14,89 A", "PARCIAL; DISCREPANCIA: sqrt(P/R) en la prueba; motor 14,91 A (xfail estricto)"),
    "6.622 PS5.3 R_SA": ("R_SA = 5,84 K/W", "PARCIAL; DISCREPANCIA: R_SA por biseccion en la prueba; motor 5,64 K/W (xfail estricto)"),
    "6.013 PS4.3(a)": ("C_total = C_a/2 a alta frecuencia", "EN OTRO FICHERO: test_circuits_mit_ocw_6013_ampliacion.py (PARCIAL)"),
}


def _pmax(rth, ta):
    return float(D.calc_termica(ta=f"{ta}", rth=f"{rth}", tjmax="150").valor["Pmax"])


def _ta_para(rth, p_oficial):
    lo, hi = -100.0, 149.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _pmax(rth, mid) > p_oficial else (lo, mid)
    return (lo + hi) / 2


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA 6.622 PS5.1: con R_jC=1,2, R_CS=0,2, R_SA=1,2 y la TA que da 36,67 W (2 disp.), un disp. da 53,6 W, no 50 W")
def test_ps5_1_un_dispositivo_oficial_vs_motor_parcial():
    ta = _ta_para(2 * 1.2 + 1.2 + 0.2, 36.67)                # TA hallada con el motor para reproducir 36,67 W (no impresa)
    assert _pmax(1.2 + 1.2 + 0.2, ta) == pytest.approx(50.0, abs=0.005)       # oficial: 50 W


def _rsa_para(p_w, tj, ta, resto):
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        t = float(D.calc_red_termica(f"{p_w}", ta=f"{ta}", etapas=[("jc", resto[0]), ("cs", resto[1]), ("sa", mid)]).valor["Tj"])
        lo, hi = (mid, hi) if t < tj else (lo, mid)
    return (lo + hi) / 2


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA 6.622 PS5.3 R_SA: oficial 5,84 K/W; motor 5,64 K/W (la solucion no cuadra con sus 11,25 W)")
def test_ps5_3_rsa_oficial_vs_motor_parcial():
    assert _rsa_para(11.25, 150, 50, (2.5, 0.75)) == pytest.approx(5.84, abs=0.005)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA 6.622 PS5.3 I_pk: oficial 14,89 A; motor 14,91 A")
def test_ps5_3_ipk_oficial_vs_motor_parcial():
    pmax = float(D.calc_termica(ta="50", rth="0.25", tjmax="150").valor["Pmax"])   # Zjc = 0,25 K/W, Tj - Tc = 100 K
    assert math.sqrt(pmax / 1.8) == pytest.approx(14.89, abs=0.005)


# PS5.2(a): FR4 de 1,6 mm, 1 cm^2, vias de 12 mil con chapado de 1 oz (35 um, como la solucion), objetivo 25 C/W;
# resistividades termicas de TI AN-2020 Tabla 1 (la nota que cita el enunciado): FR4 435 C.cm/W, cobre 0,25 C.cm/W.
def _vias():
    from academic_core.domain.circuits.circuits.calc_potencia_conmutada import calc_vias_termicas
    return calc_vias_termicas("1.6 mm", "1 cm2", "435 °C·cm/W", "12 mil", "35 um", "0.25 °C·cm/W", "25")


def test_6622_ps5_2_a_granja_de_vias():
    r = _vias()
    v = {k: float(x) for k, x in r.valor.items()}
    assert r.sello.veredicto == "verificado"
    assert v["R_placa"] == pytest.approx(69.6, abs=0.05)                             # oficial: 69,6 C/W
    assert v["R_via"] == pytest.approx(134.83, abs=0.005)                            # oficial: 134,83 C/W
    assert v["n_sin_placa_exacto"] == pytest.approx(5.39, abs=0.005)                 # oficial: 5,39
    assert (v["n_sin_placa"], v["n_con_placa"]) == (6, 4)                            # oficial: 6 vias; 4 con el FR4


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA: el motor da 3,456; la solucion imprime 3,43")
def test_6622_ps5_2_a_vias_con_fr4_exacto():
    assert float(_vias().valor["n_con_placa_exacto"]) == pytest.approx(3.43, abs=0.005)   # oficial: 3,43


def test_catalogo_cuenta_honestamente():
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(par), len(ns)) == (3, 1) and len(CATALOGO) == 7
