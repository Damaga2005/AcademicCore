# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""TU Delft ET4252 (Serdijn), Q2(a) y Q1(e): el MOTOR resuelve el puente de diodos y el diseno del VCO LC y se compara con lo impreso (regla 11).

Q1(e) (2026-11-30): ``rf_sistemas.calc_vco_lc`` con los requisitos del enunciado; respuestas leidas de ``Answers_Exam_ET4252_20080123.pdf``
y ``..._20080828.pdf`` (texto) ese dia.

Esperados: corrientes (mA) impresas en ``Answers_Exam_ET4252_*.pdf`` tal como las transcribio ``test_circuits_tudelft_et4252.py`` (retirado el 2026-11-29)
(PDF no versionado ni disponible en esta sesion: no recontrastado). Entrada del motor: ``solve_nonlinear_dc`` (diodos de Shockley
identicos, Is = 1e-14 A). TOPOLOGIA VERIFICADA contra la figura de la pagina 8 de cada PDF (2007-08-30, 2008-01-23, 2008-08-28, 2009-01-21; huellas SHA-256 en el manifiesto, descargados 2026-11-15) y coincide con las ecuaciones nodales y del lazo impresos:
nodo X recibe ``a`` y alimenta D1 y D2; el catodo de D1 recibe ``b`` y alimenta D3; el de D2 recibe ``c`` y alimenta D4;
D3 y D4 al nodo 0. Para 2008-08-28 el lazo impreso es I1 I2 = I3 I4: otra topologia (X' -> D1,D3 por el nodo comun).
Ayuda numerica no del enunciado: 1 Gohm de cada nodo a masa (``_gmin``) y ``limit_junctions=True`` (pnjlim), pues Newton parte de 0 V.
Tolerancia: 1 % relativo (las corrientes impresas son enteras en mA; el motor resuelve exponenciales).
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "ET4252 Q2(a) 2007-08-30": ("I = (2, 4, 12, 6) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q2(a) 2008-01-23": ("I = (2, 3, 9, 6) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q2(a) 2009-01-21": ("I = (2, 3, 6, 4) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q2(a) 2008-08-28": ("I = (4, 6, 2, 12) mA", "motor: solve_nonlinear_dc"),
    "ET4252 Q1(e) 2008-01-23": ("Q = 12; GTK >= 5,6e-4; L <= 1,6 nH; C >= 0,30 pF; Itail = 0,35 mA", "motor: rf_sistemas.calc_vco_lc"),
    "ET4252 Q1(e) lazo 2008-01-23": ("gm/2GTK = 6,0", "DISCREPANCIA: con GTK e Itail sin redondear el motor da 6,06 (6,1)"),
    "ET4252 Q1(e) 2008-08-28": ("Q = 10; GTK >= 1,1e-3; L <= 1,0 nH; C >= 0,47 pF; Itail = 0,67 mA", "motor: rf_sistemas.calc_vco_lc"),
    "ET4252 Q1(e) 2007-08-30": ("Q = 19,2; GTK >= 1,14e-6; L <= 0,64 uH; CV >= 2,4 fF; Itail = 0,72 uA; lazo 6,1",
                                "motor: calc_vco_lc con C fija en serie (C = CV, QC = 2 QCV del enunciado)"),
    "ET4252 Q1(e) 2009-01-21 lazo": ("gm/2GTK = 6", "motor: calc_vco_lc con C fija en serie (C = CV; QC = 40, QCV = 30)"),
    "ET4252 Q1(e) 2009-01-21": ("QTK ~ 10; GTK = 5,0e-5; L <= 88 nH; C >= 0,18 pF; Itail = 31 uA",
                                "DISCREPANCIA: la solucion redondea 1/QTK = 23/240 a 1/10; con QTK = 10,43 el motor da "
                                "4,6e-5, 92 nH, 0,17 pF y 29 uA"),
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


# Q1(e): requisitos del enunciado (f0, ruido de fase a un offset, vs = 0,4 V de pico, QL, QC, A) y constantes de la portada
# (k = 1,38e-23 J/K, T = 300 K, VT = 25,9 mV). Respuestas impresas con 2 cifras: tolerancia de media unidad de la ultima.
@pytest.mark.parametrize(("args", "of"), [
    (("7.2 GHz", "-100", "1 MHz", "0.4 V", "20", "30", "5"), (12, 5.6e-4, 1.6e-9, 0.30e-12, 0.35e-3)),
    (("7.2 GHz", "-120", "10 MHz", "0.4 V", "15", "30", "7"), (10, 1.1e-3, 1.0e-9, 0.47e-12, 0.67e-3)),
], ids=["2008-01-23", "2008-08-28"])
def test_q1_e_diseno_del_vco(args, of):
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_vco_lc
    r = calc_vco_lc(*args, k="1.38e-23", t="300 K", vt="25.9 mV")
    v = {k: float(x) for k, x in r.valor.items()}
    assert r.sello.veredicto == "verificado"
    q_, gtk, l_, c_, it = of
    assert v["Q"] == pytest.approx(q_, abs=1e-9)                                    # oficial: Q
    assert v["GTK_min"] == pytest.approx(gtk, rel=0.05 / (gtk / 10 ** math.floor(math.log10(gtk))))   # media unidad de 2 cifras
    assert v["L_max"] == pytest.approx(l_, abs=0.05e-9)                             # oficial: L <= … nH
    assert v["C_min"] == pytest.approx(c_, abs=0.005e-12)                           # oficial: C >= … pF
    assert v["Itail"] == pytest.approx(it, abs=0.005e-3)                            # oficial: Itail = … mA


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la solucion usa GTK = 5,6e-4 e Itail = 0,35 mA redondeados; sin redondear el lazo vale 6,06")
def test_q1_e_ganancia_de_lazo_2008_01_23():
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_vco_lc
    r = calc_vco_lc("7.2 GHz", "-100", "1 MHz", "0.4 V", "20", "30", "5", k="1.38e-23", t="300 K", vt="25.9 mV")
    assert float(r.valor["ganancia_lazo"]) == pytest.approx(6.0, abs=0.05)          # oficial: 6,0 >= 1


def test_q1_e_2007_tanque_con_c_en_serie():
    """2007-08-30: C fija en serie con el varactor, C = CV en f0 y QC = 2 QCV (enunciado); 5,7 GHz, -80 dBc/Hz a 1 MHz,
    vs = 0,4 V, QL = 30, QCV = 40, A = 4."""
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_vco_lc
    r = calc_vco_lc("5.7 GHz", "-80", "1 MHz", "0.4 V", "30", "40", "4", k="1.38e-23", t="300 K", vt="25.9 mV",
                    q_fijo="2*QCV", c_fijo_sobre_cv="1")
    v = {k: float(x) for k, x in r.valor.items()}
    assert r.sello.veredicto == "verificado"
    assert v["Q"] == pytest.approx(19.2, abs=0.05)                                  # oficial: 1/Q = 1/19,2
    assert v["GTK_min"] == pytest.approx(1.14e-6, abs=0.005e-6)                     # oficial: 1,14e-6
    assert v["L_max"] == pytest.approx(0.64e-6, abs=0.005e-6)                       # oficial: L <= 0,64 uH
    assert v["C_min"] == pytest.approx(2.4e-15, abs=0.05e-15)                       # oficial: CV >= 2,4 fF
    assert v["Itail"] == pytest.approx(0.72e-6, abs=0.005e-6)                       # oficial: 0,72 uA
    assert v["ganancia_lazo"] == pytest.approx(6.1, abs=0.05)                       # oficial: 6,1


def _vco_2009():
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_vco_lc
    return calc_vco_lc("1.8 GHz", "-120", "10 MHz", "0.4 V", "15", "30", "5", k="1.38e-23", t="300 K", vt="25.9 mV",
                       q_fijo="40", c_fijo_sobre_cv="1")


def test_q1_e_2009_ganancia_de_lazo():
    assert float(_vco_2009().valor["ganancia_lazo"]) == pytest.approx(6, abs=0.5)  # oficial: 6 (una cifra)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la solucion redondea QTK = 240/23 = 10,43 a 10 y arrastra el redondeo")
def test_q1_e_2009_diseno():
    v = {k: float(x) for k, x in _vco_2009().valor.items()}
    assert v["GTK_min"] == pytest.approx(5.0e-5, abs=0.05e-5)                       # oficial: 5,0e-5
    assert v["L_max"] == pytest.approx(88e-9, abs=0.5e-9)                           # oficial: 88 nH


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    dis = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert (len(ok), len(ns), len(dis)) == (8, 2, 2) and len(CATALOGO) == 12
