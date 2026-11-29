# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Discrepancias motor-vs-oficial de ``test_circuits_ejercicios_cce_transitorios.py`` como ``xfail`` estricto (regla 11).

Cada prueba pasa el ejercicio por el motor y lo compara con la cifra IMPRESA en la resolucion oficial; falla porque la resolucion
aproxima, trunca o se equivoca (``DISCREPANCIAS`` del fichero original). ``xfail(strict=True)``: si el motor pasara a coincidir,
la prueba falla y obliga a revisar el catalogo. Tolerancia: media unidad de la ultima cifra impresa (``_redondeo``).
"""
from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_con_diodos, solve_transitorio
from tests import test_circuits_ejercicios_cce_transitorios as T

m, u, red, _redondeo, _salto, _x0, _uno = T.m, T.u, T.red, T._redondeo, T._salto, T._x0, T._uno

CATALOGO = []


def disc(clave, oficial, motor):
    def deco(fn):
        CATALOGO.append((clave, oficial, motor))
        # raises=AssertionError (2026-11-29): un error de otro tipo (un nombre que ya no existe, una
        # entrada rechazada) NO cuenta como «la discrepancia sigue»: falla la prueba
        return pytest.mark.xfail(strict=True, raises=AssertionError,
                                 reason=f"DISCREPANCIA {clave}: oficial {oficial}; {motor}")(fn)
    return deco


@disc("02/03 P", "v_L(2us+) = -6,15 V", "motor -6,16 V")
def test_0203_vl():
    s = solve_transitorio([Tramo(T._p0203(5), F(0), 2 * u), Tramo(T._p0203(-3), 2 * u, None)],
                          "L1", EstadoInicial("permanente", circuito_previo=T._p0203(0)))
    _redondeo(_salto(s.tramos[1], 6 * m), "-6.15")


@disc("C i L P2 (04/05 P)", "t1 - t0 = 1,24 ms (umbral 3,7 V)", "motor 1,39 ms (umbral 3,6 V)")
def test_0405_t1():
    _redondeo(F(T._sol0405().tramos[0].t_fin) / m, "1.24")


def _p1112(ig):
    antes = "VG s 0 DC 2\nR1 s n 1k\nC1 n 0 150u\n"
    return _uno(antes, antes + f"R2 n 0 2k\nIG n 0 {ig}\n")


@disc("11/12 P v_C(inf)", "-2 V", "motor -4/3 V con I_G = 4 mA del enunciado")
def test_1112_vcinf():
    _redondeo(F(_p1112("4m").xinf), "-2")


@disc("11/12 P i_C(0+)", "-6 mA", "motor -5 mA con I_G = 4 mA")
def test_1112_ic():
    _redondeo(_salto(_p1112("4m"), 150 * u) / m, "-6")


@disc("11/12 P E_C(inf)", "300 uJ", "motor 133 uJ con I_G = 4 mA")
def test_1112_e_parcial():
    """PARCIAL: ½·C·v² lo calcula la prueba con el v_C(∞) del motor."""
    t = _p1112("4m")
    _redondeo(F(1, 2) * 150 * u * F(t.xinf) ** 2 / u, "300")


def _p1213():
    return _uno("IS 0 n 5m\nRS n 0 2k\nR n 0 3k\nC1 n 0 1u\n", "R n 0 3k\nC1 n 0 1u\nRG n s 6k\nVG s 0 DC 3\n")


@disc("12/13 P v_C(0)", "3 V", "motor 6 V (1,2 kOhm x 5 mA)")
def test_1213_vc0():
    _redondeo(_x0(_p1213()), "3")


@disc("12/13 P i_C(0+)", "-1 mA", "motor -2,5 mA")
def test_1213_ic():
    _redondeo(_salto(_p1213(), u) / m, "-1")


@disc("13/14 T", "v_C(tau) = 0,77 V (tabla)", "motor 0,776 V")
def test_1314_tabla():
    antes = "IG 0 n 2m\nR1 n 0 1k\nC1 n 0 1u\nR2 n 0 2k\nR3 n v 2k\nV1 v 0 DC 1\n"
    s = solve_transitorio([Tramo(red("C1 n 0 1u\nR2 n 0 2k\nR3 n v 2k\nV1 v 0 DC 1\n"), F(0), None)],
                          "C1", EstadoInicial("permanente", circuito_previo=red(antes)))
    _redondeo(F(s.evalua(m)), "0.77")


@disc("14-15 T (C i L P3)", "amplitud 3e-3 V", "motor 3,7 mV")
def test_1415_amplitud():
    carga = red("I1 0 o 1m\nR1 o 0 10k\nC1 o 0 1n\nD1 o k DF\nV1 k 0 DC 5.6\n")
    descarga = red("C1 o 0 1n\nD1 o 0 DF\n")
    md = {"D1": ModeloDiodo("D1", "VGAMMA_RS", F(7, 10), F(10))}
    s = solve_con_diodos([Tramo(carga, F(0), F(1)), Tramo(descarga, F(1), None)], "C1", md,
                         EstadoInicial("valor", F(0)), Traza())
    _redondeo(s.amplitud(1) * 1000, "3")                                         # x∞ − x(0⁺) del 2.º tramo, del motor


def _dcp2(modelo):
    despues = red("C1 o k 1u\nVK k 0 DC 10\nRO o 0 2k\nD1 o d DF\nR1 d e 2k\nV1 e 0 DC 4\n")
    return solve_con_diodos([Tramo(despues, F(0), None)], "C1", {"D1": modelo}, EstadoInicial("valor", F(0)), Traza())


@disc("D+C P2", "t1 = 1,2 ms (V_gamma = 0,7 V)", "motor con diodo ideal del enunciado: 1,386 ms")
def test_dcp2_ideal():
    _redondeo(F(_dcp2(ModeloDiodo("D1", "IDEAL", F(0))).tramos[0].t_fin) / m, "1.2")


def _dcp4():
    c = red("V1 s 0 DC 20\nR1 s a 1k\nD1 a n DF\nR2 n 0 2k\nC1 n 0 1u\nR3 n 0 2k\n"
            "D2 q n DF\nD3 n q DF\nR4 q 0 1k\n")
    md = {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10)), "D2": ModeloDiodo("D2", "VGAMMA", F(7, 10)),
          "D3": ModeloDiodo("D3", "VGAMMA", F(56, 10))}
    return solve_con_diodos([Tramo(c, F(0), None)], "C1", md, EstadoInicial("valor", F(0)), Traza()).tramos


@disc("D+C P4 v_C(inf)", "9,96 V", "motor 8,3 V (R_th = 1/3 kOhm)")
def test_dcp4_vinf():
    _redondeo(F(_dcp4()[1].xinf), "9.96")


@disc("D+C P4 tau", "0,4 ms", "motor 0,333 ms")
def test_dcp4_tau():
    _redondeo(F(_dcp4()[1].tau) / m, "0.4")


@disc("C i L P7", "v_L(1us+) = -2,16 V", "motor -2,17 V")
def test_cilp7():
    s = solve_transitorio([Tramo(T._p7(0), F(0), u / 2), Tramo(T._p7(3), u / 2, u), Tramo(T._p7(0), u, None)],
                          "L1", EstadoInicial("valor", F(0)))
    _redondeo(_salto(s.tramos[2], m), "-2.16")


def test_catalogo_cuenta():
    claves = {c[0].split(" v_C")[0].split(" i_C")[0].split(" E_C")[0].split(" tau")[0] for c in CATALOGO}
    assert len(CATALOGO) == 13 and len(claves) == 9           # 9 discrepancias declaradas -> 13 cifras impresas distintas
