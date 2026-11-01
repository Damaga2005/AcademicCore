# SPDX-License-Identifier: MIT
"""Regresiones CI-2 (§4.7) halladas al transcribir los transitorios de CCE.

1. El contraste numérico de cada tramo medía el error relativo punto a punto:
   si x(t) cruza por cero (−3 V → 3 V) dividía por ~0 y rechazaba una fórmula
   correcta (fallaba cerrado sobre 11/12 T). Ahora el error es relativo al pico
   del tramo.
2. Tras un cruce de umbral, el estado siguiente salía de `solve_piecewise` en
   x(t*) redondeado a 50 cifras; con 4,2999… el diodo seguía OFF y el cruce se
   perdía: v_C bajaba hasta 0 con V_D > V_γ (D+C P1).
3. Corregido (2), el diodo recién cambiado veía su magnitud al otro lado del
   umbral por redondeo y se partía otra vez a 1e-55 s; el contraste numérico
   divergía con esa duración.
"""

from __future__ import annotations

from fractions import Fraction as F

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio import (
    EstadoInicial, Tramo, solve_con_diodos, solve_transitorio,
)


def red(cuerpo):
    c, _ = SP.parse_spice("t\n" + cuerpo + ".model DF D\n.end\n")
    return c


def test_tramo_que_cruza_por_cero_se_acepta():
    antes = red("IG n 0 1m\nR1 n 0 3k\nC1 n 0 1m\n")
    despues = red("IG n 0 1m\nR1 n 0 3k\nC1 n 0 1m\nR2 n s 6k\nVG s 0 DC 15\n")
    s = solve_transitorio([Tramo(despues, F(0), None)], "C1",
                          EstadoInicial("permanente", circuito_previo=antes))
    (t,) = s.tramos
    assert F(t.x0) == -3 and t.xinf == 3 and t.tau == 2


def _p1():
    def c(pos):
        f = {1: "V1 s 0 DC 10\nR1 s a 1k\n", 2: "V2 s 0 DC 5\nR2 s a 2k\n"}[pos]
        return red(f + "D1 a o DF\nC1 o 0 1n\nR3 o 0 3k\n")
    return solve_con_diodos([Tramo(c(2), F(0), None)], "C1",
                            {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                            EstadoInicial("permanente", circuito_previo=c(1)), Traza())


def test_el_diodo_que_cruza_cambia_de_estado():
    s = _p1()
    assert [t.estados["D1"] for t in s.tramos] == ["OFF", "ON"]
    assert s.tramos[1].xinf == F("2.58")
    assert abs(F(s.evalua(F(1, 1000))) - F("2.58")) < F(1, 10 ** 20)


def test_sin_particion_espuria_tras_el_cruce():
    s = _p1()
    assert len(s.tramos) == 2 and s.tramos[1].t_fin is None
