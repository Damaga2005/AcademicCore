# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Discrepancias motor-vs-oficial de ``test_circuits_examenes_tc_resueltos.py`` como ``xfail`` estricto (regla 11).

Cada prueba pasa el ejercicio por el motor y compara con lo IMPRESO en la resolucion; falla por la aproximacion/error de esta
(``DISCREPANCIAS`` del original). ``xfail(strict=True)``: si el motor pasara a coincidir, la prueba falla.
Tolerancia numerica: media unidad de la ultima cifra impresa.

NO MEDIBLES (3 de las 16 declaradas, no se convierten): F1819-P4 y F1920-P4 (la resolucion da una forma general que incluye el
caso sin ceros: no hay cifra distinta) y R20-P5 (transcripcion ambigua «1000s^2»). Constan como no medibles, no como validadas.
"""
from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_con_diodos, solve_transitorio
from tests import test_circuits_examenes_tc_resueltos as T

red, _redondeo, _cerca, _rac, _dec, _grados, PI = T.red, T._redondeo, T._cerca, T._rac, T._dec, T._grados, T.PI
CATALOGO = []


def disc(clave, oficial, motor):
    def deco(fn):
        CATALOGO.append((clave, oficial, motor))
        # raises=AssertionError (2026-11-29): un error de otro tipo (un nombre que ya no existe, una
        # entrada rechazada) NO cuenta como «la discrepancia sigue»: falla la prueba
        return pytest.mark.xfail(strict=True, raises=AssertionError,
                                 reason=f"DISCREPANCIA {clave}: oficial {oficial}; {motor}")(fn)
    return deco


@disc("F1213-P1 modulo", "44,7 mV", "motor 44,58 mV (exacto)")
def test_f1213_p1_modulo():
    r = solve_fasorial(red("I1 0 a AC 10m\nR1 a 0 5\nC1 a 0 320u\nL1 a 0 16m\n"), "100 Hz")
    _redondeo(F(r.tensiones["a"][0]) * 1000, "44.7")


@disc("F1213-P1 fase", "-26,6 grados", "motor -26,93 grados")
def test_f1213_p1_fase():
    r = solve_fasorial(red("I1 0 a AC 10m\nR1 a 0 5\nC1 a 0 320u\nL1 a 0 16m\n"), "100 Hz")
    _redondeo(_grados(r.tensiones["a"][1]), "-26.6")


@disc("R13-P1", "|I| = 1/18 A = 0,0556", "motor 0,0546 A (exacto)")
def test_r13_p1():
    r = solve_fasorial(red("V1 a 0 AC 1\nR1 a b 5\nC1 b c 320u\nL1 c 0 16m\n"), "200 Hz")
    _redondeo(F(r.corrientes["L1"][0]), "0.0556")


@disc("R13-P2", "V_C(s) con i_L(0)*C", "motor i_L(0)/C")
def test_r13_p2():
    VF, R1, R2, L, C = 4, 1, 1, F(1, 2), F(1, 4)
    from academic_core.domain.circuits.circuits.transitorio_orden_n import permanente_de_todos
    ini = permanente_de_todos(red(f"V1 f 0 DC {VF}\nR1 f t {R1}\nL1 t a 0.5\nR2 a 0 {R2}\nC1 a 0 0.25\n"), T.Traza())
    vc0, il0 = ini["C1"], ini["L1"]
    vs = T.tension_en_s(red(f"L1 0 a 0.5\nC1 a 0 {_dec(C)}\nR2 a 0 {R2}\n"), "a", {"C1": vc0, "L1": il0})
    assert vs == T.oficial(_rac([vc0, il0 * C], [1, 1 / (R2 * C), 1 / (L * C)]))


@disc("F1314-P2", "v_C(t1) = 3,1 V", "motor 3,16 V")
def test_f1314_p2():
    R, C = 1000, F(1, 10 ** 6)
    antes = red("R4 b c 1k\nR3 b 0 2k\nC1 c 0 1u\n")
    t1 = T.enunciado(3 * R * C / 2)
    s = solve_transitorio([Tramo(T._f1314(False), F(0), t1), Tramo(T._f1314(True), t1, None)], "C1",
                          EstadoInicial("permanente", circuito_previo=antes))
    _redondeo(F(s.tramos[1].x0), "3.1")


@disc("F1314-P3", "V_O sin el +V_A de la pila (directo)", "motor V_A + g(...)")
def test_f1314_p3():
    beta, vg, vz, va = 50, F(7, 10), 5, 2
    vin = F(20)
    vth, g = T.oficial(F(1 + beta, 2 + beta) * vin / 2), T.oficial(F(2 + beta, 6 + beta))
    est, vo = T._zener(vin, beta, vg, vz, va)
    assert est == "directo"
    _cerca(vo, T.oficial(g * (vth - vg - va)), rel=F(1, 1000))


@disc("F1617-P3", "K = 1,25e6", "motor 1,2566e6")
def test_f1617_p3_parcial():
    """PARCIAL: K lo calcula la prueba (ver PARCIALES del fichero original)."""
    _redondeo(F(4 * 10 ** 5 * PI) / 10 ** 6, "1.25")


@disc("F1617-P5 omega0(1 pF)", "31,4e6 rad/s", "motor 31,62e6 rad/s")
def test_f1617_p5_w0_parcial():
    """PARCIAL: ω0 = 1/√(LC) lo calcula la prueba."""
    _redondeo(F(1 / (Decimal("1e-3") * Decimal("1e-12")).sqrt()) / 10 ** 6, "31.4")


def _armonicos(r_):
    from academic_core.domain.circuits.circuits.respuesta_general import calc_fourier_filtro
    L = F(1, 1000)
    w3 = round((2 * PI * 3 * 10 ** 6) ** 2)
    res = calc_fourier_filtro("triangular", "1", "1e-6", [str(F(r_) / L), "0"], ["1", str(F(r_) / L), str(w3)])
    return {a["n"]: a for a in res.valor["armonicos"]}


@disc("F1617-P5 fase 5.o armonico", "+pi/2", "motor -pi/2")
def test_f1617_p5_fase_parcial():
    """PARCIAL: los coeficientes de H y la sintonía de ``_armonicos`` los calcula la prueba."""
    _redondeo(F(_armonicos(100)[5]["fase_out"]), "1.57")


@disc("F1617-P5 R del enunciado", "8,06e-4 con R = 100 ohm", "motor 8,06e-5 con R = 10 ohm del enunciado")
def test_f1617_p5_r_parcial():
    """PARCIAL: los coeficientes de H de ``_armonicos`` los calcula la prueba."""
    _redondeo(F(_armonicos(10)[1]["c_out"]) * 10 ** 4, "8.06")


def _r17():
    return solve_fasorial(red("V1 i 0 AC 1\nR1 i a 20\nL1 a 0 2\nR2 a o 10\nC1 o 0 1\n"),
                          f"{Decimal(100) / (2 * PI)} Hz")


@disc("R17-P4 P", "16,6 mW", "motor 16,68 mW")
def test_r17_p4_p():
    _redondeo(-F(_r17().potencias["V1"][0]) * 1000, "16.6")


@disc("R17-P4 |V_out|", "3,32e-4", "motor 3,332e-4")
def test_r17_p4_vout():
    _redondeo(F(_r17().tensiones["o"][0]) * 10 ** 4, "3.32")


@disc("F1718-P5 K = 1", "polos (-3 +- raiz5)/2RC", "motor polo doble en -1/RC (a1 = 2)")
def test_f1718_p5():
    from academic_core.domain.circuits.circuits import simbolico as SB
    h = T._h(T._sk_hp(), {"C1": "C1", "C2": "C2", "R1": "R1", "R2": "R2", "E1": "K"})
    c = red("V1 in 0 DC 1\nC1 in x 1u\nC2 x p 1u\nR1 p 0 1k\nR2 x out 1k\nE1 out 0 p 0 1\n")
    assert T.tension_en_s(c, "out", None, escalon=False).den == T.oficial((1, 3000, 10 ** 6))   # oficial: s² + 3s/RC + 1/RC²


@disc("R18-P3 armonicos", "2/(3 pi) en w0 (corrido un indice)", "motor 2/pi")
def test_r18_p3_armonicos_parcial():
    """PARCIAL: la H(s) sale de la lectura del Bode (PARCIAL en el fichero original)."""
    from academic_core.domain.circuits.circuits.respuesta_general import calc_fourier_filtro
    res = calc_fourier_filtro("cuadrada", "1/2", "1/500", ["1112", "0"], ["1", "113", "39478418"])
    a = {x["n"]: x for x in res.valor["armonicos"]}
    assert abs(F(a[1]["c_in"]) - F(2 / (3 * PI))) < F(1, 100)


@disc("R19-P7", "x(s) = F/d - (ms+b)x0/d - m v0/d", "motor con signos +")
def test_r19_p7_parcial():
    """PARCIAL: la analogía masa–muelle la elige la prueba."""
    mm, b, kk, x0, v0, f0 = 2, 3, 5, 7, 11, 13
    vc = T._masa_muelle(mm, b, kk, x0, v0, f0)
    s = F(2)
    d = mm * s * s + b * s + kk
    assert T._evr(vc, s) / kk == F(f0) / d - (mm * s + b) * x0 / d - F(mm * v0) / d


@disc("R20-P6", "B = -(0, 1/m)^T", "motor B = +(0, 1/m)^T")
def test_r20_p6_parcial():
    """PARCIAL: la analogía y las matrices las escribe la prueba."""
    mm, b, kk = F(2), F(3), F(5)
    vc = T._masa_muelle(2, 3, 5, 0, 0, 1)
    A, C, D = [[F(0), F(1)], [-kk / mm, -b / mm]], [F(0), F(1)], F(0)
    s = F(2)
    mal, _ = T._ss(A, [F(0), -1 / mm], C, D, s)
    assert mal == s * T._evr(vc, s) / kk


@disc("R24-P1", "t1 - t0 = 5,24 ms", "motor 26,94 ms")
def test_r24_p1():
    s = solve_con_diodos([Tramo(T._r24(True), F(0), None)], "C1",
                         {"D1": T.ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                         EstadoInicial("permanente", circuito_previo=T._r24(False)), T.Traza())
    _redondeo(F(s.tramos[1].t_ini) * 1000, "5.24")


def test_catalogo_cuenta():
    assert len(CATALOGO) == 17         # 13 discrepancias medibles de las 16 declaradas (F1617-P5 aporta 3 cifras, R17-P4 2, F1213-P1 2)
