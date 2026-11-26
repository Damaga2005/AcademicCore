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
    "6.622 PS5.1 (1 disp.)": ("50 W", "DISCREPANCIA: con los datos impresos y la TA de 36,67 W el motor da 53,6 W (xfail estricto)"),
    "6.622 PS5.2": ("R_via = 134,83; n.o de vias 3,43", "NO SOPORTADO: resistencia de conduccion de un via (geometria): sin calculadora"),
    "6.622 PS5.3 I_pk": ("I_pk = 14,89 A", "DISCREPANCIA: motor 14,91 A (xfail estricto)"),
    "6.622 PS5.3 R_SA": ("R_SA = 5,84 K/W", "DISCREPANCIA: motor 5,64 K/W (xfail estricto)"),
    "6.013 PS4.3(a)": ("C_total = C_a/2 a alta frecuencia", "motor: solve_ac"),
}


def _pmax(rth, ta):
    return float(D.calc_termica(ta=f"{ta}", rth=f"{rth}", tjmax="150").valor["Pmax"])


def _ta_para(rth, p_oficial):
    lo, hi = -100.0, 149.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _pmax(rth, mid) > p_oficial else (lo, mid)
    return (lo + hi) / 2


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA 6.622 PS5.1: con R_jC=1,2, R_CS=0,2, R_SA=1,2 y la TA que da 36,67 W (2 disp.), un disp. da 53,6 W, no 50 W")
def test_ps5_1_un_dispositivo_oficial_vs_motor():
    ta = _ta_para(2 * 1.2 + 1.2 + 0.2, 36.67)                # TA hallada con el motor para reproducir 36,67 W (no impresa)
    assert _pmax(1.2 + 1.2 + 0.2, ta) == pytest.approx(50.0, abs=0.005)       # oficial: 50 W


def _rsa_para(p_w, tj, ta, resto):
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        t = float(D.calc_red_termica(f"{p_w}", ta=f"{ta}", etapas=[("jc", resto[0]), ("cs", resto[1]), ("sa", mid)]).valor["Tj"])
        lo, hi = (mid, hi) if t < tj else (lo, mid)
    return (lo + hi) / 2


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA 6.622 PS5.3 R_SA: oficial 5,84 K/W; motor 5,64 K/W (la solucion no cuadra con sus 11,25 W)")
def test_ps5_3_rsa_oficial_vs_motor():
    assert _rsa_para(11.25, 150, 50, (2.5, 0.75)) == pytest.approx(5.84, abs=0.005)


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA 6.622 PS5.3 I_pk: oficial 14,89 A; motor 14,91 A")
def test_ps5_3_ipk_oficial_vs_motor():
    pmax = float(D.calc_termica(ta="50", rth="0.25", tjmax="150").valor["Pmax"])   # Zjc = 0,25 K/W, Tj - Tc = 100 K
    assert math.sqrt(pmax / 1.8) == pytest.approx(14.89, abs=0.005)


def test_6013_ps4_3_a_capacitancia_de_alta_frecuencia():
    """A alta frecuencia los R quedan en cortocircuito frente a las C: reparto de tension 1/2 en el punto medio (C_total = C_a/2)."""
    c = Circuit("ps4p3")
    for ref, t, v, pins in (("V1", "V", "1 V", {"+": "t", "-": "0"}), ("R1", "R", "1 ohm", {"1": "t", "2": "m"}),
                            ("R2", "R", "10 ohm", {"1": "m", "2": "0"}), ("C1", "C", "1 F", {"1": "t", "2": "m"}),
                            ("C2", "C", "1 F", {"1": "m", "2": "0"})):
        c.add(Component(ref, t, q(v), pins))
    sol = solve_ac(c, "1e9 Hz")
    assert sol.status.name == "SOLVED", sol.diagnostics
    vm = sol.voltage_of("m") if hasattr(sol, "voltage_of") else None
    assert vm is not None and abs(complex(float(vm.re), float(vm.im))) == pytest.approx(0.5, abs=1e-6)   # oficial: C_a C_b/(C_a + C_b) = C_a/2


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    dis = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert (len(ok), len(dis), len(ns)) == (1, 3, 2) and len(CATALOGO) == 6
