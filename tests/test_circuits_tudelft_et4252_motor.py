# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""TU Delft ET4252 (Serdijn), Q2(a): el MOTOR resuelve el puente de diodos y se compara con las corrientes impresas (regla 11).

Esperados: corrientes (mA) impresas en ``Answers_Exam_ET4252_*.pdf`` tal como las transcribio ``test_circuits_tudelft_et4252.py`` (retirado el 2026-11-29)
(PDF no versionado ni disponible en esta sesion: no recontrastado). Entrada del motor: ``solve_nonlinear_dc`` (diodos de Shockley
identicos, Is = 1e-14 A). TOPOLOGIA VERIFICADA contra la figura de la pagina 8 de cada PDF (2007-08-30, 2008-01-23, 2008-08-28, 2009-01-21; huellas SHA-256 en el manifiesto, descargados 2026-11-15) y coincide con las ecuaciones nodales y del lazo impresos:
nodo X recibe ``a`` y alimenta D1 y D2; el catodo de D1 recibe ``b`` y alimenta D3; el de D2 recibe ``c`` y alimenta D4;
D3 y D4 al nodo 0. Para 2008-08-28 el lazo impreso es I1 I2 = I3 I4: otra topologia (X' -> D1,D3 por el nodo comun).
Ayuda numerica no del enunciado: 1 Gohm de cada nodo a masa (``_gmin``) y ``limit_junctions=True`` (pnjlim), pues Newton parte de 0 V.
Tolerancia: 1 % relativo (las corrientes impresas son enteras en mA; el motor resuelve exponenciales).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "ET4252 Q2(a) 2007-08-30": ("I = (2, 4, 12, 6) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q2(a) 2008-01-23": ("I = (2, 3, 9, 6) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q2(a) 2009-01-21": ("I = (2, 3, 6, 4) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q2(a) 2008-08-28": ("I = (4, 6, 2, 12) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q1 VCO x4": ("GTK, L, C, Itail", "NO SOPORTADO: sin calculadora de diseno de VCO LC (calc_oscilador_rf solo hace Leeson/arranque)"),
    "ET4252 Q2(b) x4": ("Iout y RL", "NO SOPORTADO: circuitos translineales sin figura; solo aritmetica"),
    "ET4252 Q3 x4": ("polo/cero de integradores DTL", "NO SOPORTADO: la FT sale de la ecuacion impresa, no de un circuito"),
}

_D = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.02585 V")}


def _dio(ref, a, k):
    return Component(ref, "D", None, {"A": a, "K": k}, dict(_D))


def _isrc(ref, entra, mA):
    return Component(ref, "I", q(f"{mA} mA"), {"+": entra, "-": "0"})   # el motor inyecta hacia `+` (comprobado: I1 sale como -6 mA en la rama)


def _gmin(circuito):
    """Ayuda numerica (como el GMIN de SPICE): 1 Gohm de cada nodo a masa; Newton parte de 0 V, donde la conductancia de los diodos
    (Is/Vt = 4e-13 S) queda bajo la tolerancia y el Jacobiano sale singular. Perturba las corrientes ~1e-7 relativo (< tolerancia)."""
    for i, n in enumerate(sorted(circuito.nets - {"0"})):
        circuito.add(Component(f"R{i + 1}", "R", q("1 Gohm"), {"1": n, "2": "0"}))
    return circuito


def _corrientes(circuito, refs):
    r = solve_nonlinear_dc(_gmin(circuito), limit_junctions=True)
    assert r.status == NonlinearStatus.CONVERGED, r.diagnostics
    d = {b.ref: float(b.current.to_base()) * 1e3 for b in r.branch_currents}
    return tuple(abs(d[x]) for x in refs)


def _puente_a(a, b, c):
    ck = Circuit("puente")
    for comp in (_isrc("I1", "x", a), _dio("D1", "x", "y"), _dio("D2", "x", "z"), _isrc("I2", "y", b), _isrc("I3", "z", c),
                 _dio("D3", "y", "0"), _dio("D4", "z", "0")):
        ck.add(comp)
    return ck


@pytest.mark.parametrize("a,b,c,oficial", [(6, 10, 2, (2, 4, 12, 6)), (5, 7, 3, (2, 3, 9, 6)), (5, 4, 1, (2, 3, 6, 4))])
def test_q2a_puente_lazo_i1_i3_igual_i2_i4(a, b, c, oficial):
    got = _corrientes(_puente_a(a, b, c), ("D1", "D2", "D3", "D4"))
    assert got == pytest.approx(oficial, rel=1e-2)


def test_q2a_2008_08_28_lazo_i1_i2_igual_i3_i4():
    """Nodal impreso: I1 + I3 = 6, I1 + 2 = I2, I3 + 10 = I4; lazo I1 I2 = I3 I4. X alimenta D1 y D3; el catodo de D1 recibe 2 mA y
    alimenta D2; el de D3 recibe 10 mA y alimenta D4; D2 y D4 al nodo 0."""
    ck = Circuit("puente2")
    for comp in (_isrc("I1", "x", 6), _dio("D1", "x", "y"), _dio("D3", "x", "z"), _isrc("I2", "y", 2), _isrc("I3", "z", 10),
                 _dio("D2", "y", "0"), _dio("D4", "z", "0")):
        ck.add(comp)
    got = _corrientes(ck, ("D1", "D2", "D3", "D4"))
    assert got == pytest.approx((4, 6, 2, 12), rel=1e-2)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(ns)) == (4, 3) and len(CATALOGO) == 7
