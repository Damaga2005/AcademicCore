# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Discrepancias motor-vs-oficial de ``test_circuits_parciales_ac_resueltos.py`` como ``xfail`` estricto (regla 11).

El motor resuelve y se compara con la cifra IMPRESA en la resolucion; falla por su aproximacion/error (``DISCREPANCIAS`` del
original). ``xfail(strict=True)``: si el motor pasara a coincidir, falla. Tolerancia: media unidad de la ultima cifra impresa.

NO MEDIBLE (no se convierte; consta aqui y no como validada): P2223-P2a (V_G 6,993 V frente a 7 V, I_D 9,987 frente a
10 mA, V_DS 5,019 frente a 5 V: dentro de la ultima cifra que imprime la resolucion). Ademas no se incluye F2324v-P1 v_C(inf) = 5,85 frente a 5,8
(justo en el borde de ½ unidad).
"""
from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_con_diodos, solve_transitorio
from tests import test_circuits_parciales_ac_resueltos as T

red, _redondeo, k = T.red, T._redondeo, T.k
CATALOGO = []


def disc(clave, oficial, motor):
    def deco(fn):
        CATALOGO.append((clave, oficial, motor))
        # raises=AssertionError (2026-11-29): un error de otro tipo (un nombre que ya no existe, una
        # entrada rechazada) NO cuenta como «la discrepancia sigue»: falla la prueba
        return pytest.mark.xfail(strict=True, raises=AssertionError,
                                 reason=f"DISCREPANCIA {clave}: oficial {oficial}; {motor}")(fn)
    return deco


@disc("P2122-P1i", "dID triodo = 6,5 mA", "motor 6,61 mA")
def test_p2122_p1i():
    r = T.calc_margen_dinamico_mos("5 mA", "5 V", "2 V", "1 V", "500 ohm", "10000 ohm", "50 ohm")
    _redondeo(F(r.valor["dID_triodo_exacto"]) * 1000, "6.5")


@disc("P2223-P2f", "13,88 V", "motor 13,83 V")
def test_p2223_p2f():
    r = T.calc_margen_dinamico_mos("10 mA", "5 V", "2 V", "1 V", "1000 ohm", "5000 ohm", "50 ohm")
    _redondeo(F(r.valor["puntos"]["corte"][0]), "13.88")             # corte de la recta ac con el eje v_DS (motor)


@disc("P2324-P2e dID", "4,4 mA", "motor 4,31 mA")
def test_p2324_p2e_did():
    r = T.calc_margen_dinamico_mos("10 mA", "5 V", "2 V", "1 V", "1000 ohm", "5000 ohm", "50 ohm")
    _redondeo(F(r.valor["dID_triodo_exacto"]) * 1000, "4.4")


@disc("P2324-P2e margen", "3,7 V", "motor 3,59 V")
def test_p2324_p2e_margen():
    r = T.calc_margen_dinamico_mos("10 mA", "5 V", "2 V", "1 V", "1000 ohm", "5000 ohm", "50 ohm")
    _redondeo(F(r.valor["Vo_pico"]), "3.7")


def _p2324_p1():
    base = "VA va 0 DC 9\nRA va a 2k\nD1 a c DF\nRB c 0 2k\nC1 c 0 10u\n"
    return solve_con_diodos([Tramo(red(base + "RC c e 2k\nVE e 0 DC 24\n"), F(0), None)], "C1", T._modelo(F(6, 10)),
                            EstadoInicial("permanente", circuito_previo=red(base)), T.Traza())


@disc("P2324-P1 i_C(t0+)", "9,85 mA", "motor 9,9 mA")
def test_p2324_p1_ic():
    _redondeo(_p2324_p1().dual(0) * 1000, "9.85")


@disc("P2324-P1 v_C(t1)", "9 V", "motor 8,4 V (continuidad)")
def test_p2324_p1_vc():
    _, b = _p2324_p1().tramos
    _redondeo(F(b.x0), "9")


@disc("P2021-P3", "t_y - t_x = 13,8 ms", "motor 13,86 ms")
def test_p2021_p3():
    base = "R2 c 0 2k\nC1 c 0 15u\nR3 c d 2k\nD1 vb d DF\nVB vb 0 DC 6.7\n"
    s = solve_con_diodos([Tramo(red("VA va 0 DC 15\nR1 va c 2k\n" + base), F(0), None)], "C1", T._modelo(F(7, 10)),
                         EstadoInicial("permanente", circuito_previo=red(base)), T.Traza())
    _redondeo(F(s.tramos[1].t_ini) * 1000, "13.8")


def _f2324v_p1():
    base = "R4 c 0 4k\nC1 c 0 10u\nD1 d c DF\nR5 d 0 4k\nI3 0 d DC 1m\n"
    return solve_con_diodos([Tramo(red("VT t 0 DC 10\nRT t c 2k\n" + base), F(0), None)], "C1", T._modelo(F(6, 10)),
                            EstadoInicial("permanente", circuito_previo=red(base)), T.Traza())


@disc("F2324v-P1 t1 - t0", "5,4 ms", "motor 5,27 ms")
def test_f2324v_p1_t1():
    _redondeo(F(_f2324v_p1().tramos[1].t_ini) * 1000, "5.4")


@disc("F2324v-P1 i_C(t1)", "2,2 mA", "motor 2,45 mA")
def test_f2324v_p1_ic():
    _redondeo(_f2324v_p1().dual(1) * 1000, "2.2")


@disc("F2324v-P2", "Q = (7 V, 1 mA)", "motor V_DSQ = 7,74 V (circuito del enunciado, otra variante)")
def test_f2324v_p2():
    q = T.calc_mos_q_rs("20 V", "1.4 Mohm", "600 kohm", "10 kohm", "3 kohm", "0.0002", "1 V")
    _redondeo(F(q.valor["VDS"]), "7")


def test_catalogo_cuenta():
    assert len(CATALOGO) == 10         # 7 de las 8 declaradas son medibles y aportan 10 cifras; 1 no medible (P2223-P2a)
