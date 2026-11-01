# SPDX-License-Identifier: MIT
"""Regresión CI-1: mallas con una cuerda paralela a una rama del árbol.

Defecto (2026-10-31, hallado al transcribir los transitorios de CCE): si una
cuerda unía los mismos dos nudos que una rama del árbol (fuente con una R en
paralelo, dos R en paralelo), `_arbol_y_mallas` usaba la cuerda en los dos
tramos de la malla. El sistema salía singular o daba tensiones erróneas que el
segundo camino rechazaba: circuitos válidos sin solución. Oráculo: NODAL.
"""

from __future__ import annotations

import itertools

import pytest

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.metodo_mallas import _arbol_y_mallas
from academic_core.domain.circuits.circuits.metodo_comun import halla_ref
from academic_core.domain.circuits.circuits.solver import resolver_dc

CASOS = {
    "fuente con R en paralelo y rama colgante": "V1 s 0 DC 5\nR2 s a 2k\nR3 s 0 3k\n",
    "dos R en paralelo": "V1 s 0 DC 6\nR1 s x 1k\nR2 x 0 2k\nR3 x 0 2k\nR4 s a 1k\n",
    "sonda de diodo apagado (D+C P1)": "V1 s 0 DC 5\nR2 s a 2k\nV9 o 0 DC 6.975\nR3 o 0 3k\n",
}


def _c(net):
    c, _ = SP.parse_spice("t\n" + net + ".end\n")
    return c


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_mallas_coincide_con_nodal(nombre):
    c = _c(CASOS[nombre])
    a = resolver_dc(c, metodo="MALLAS")
    b = resolver_dc(c, metodo="NODAL")
    assert a.sello.ok and b.sello.ok
    assert a.solucion.tensiones == b.solucion.tensiones


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_cada_malla_usa_su_cuerda_una_sola_vez(nombre):
    c = _c(CASOS[nombre])
    for malla in _arbol_y_mallas(c, halla_ref(c)):
        refs = [r for r, _d in malla]
        assert len(refs) == len(set(refs)), malla


@pytest.mark.parametrize("n", [2, 3, 4])
def test_ramas_paralelas_generadas(n):
    # n resistencias en paralelo en cada uno de dos tramos en serie: todas las
    # combinaciones de valores 1k/2k/3k, contra NODAL
    for vals in itertools.product((1, 2, 3), repeat=n):
        net = "V1 s 0 DC 12\n" + "".join(f"RA{i} s x {v}k\n" for i, v in enumerate(vals))
        net += "".join(f"RB{i} x 0 {v}k\n" for i, v in enumerate(reversed(vals)))
        c = _c(net)
        assert resolver_dc(c, metodo="MALLAS").solucion.tensiones == \
            resolver_dc(c, metodo="NODAL").solucion.tensiones
