# SPDX-License-Identifier: MIT
"""Regresión (2026-11-14, hallado al importar Falstad en la ola 49): varias partes del
motor (`sim_op.potencias_lineales`, `metodo_comun`, `thevenin`, `mna/problem`…) toman
los pines de una pieza en el orden del diccionario. Una fuente creada con
``{"-": …, "+": …}`` daba el balance de potencias con el signo de la fuente cambiado
(Σ P = 3/200 W en el divisor de CircuitJS) y el OP fallaba con `InvarianteRota`.
`Component` guarda ahora los pines en el orden canónico de su tipo."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import COMPONENT_PINS, Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def _divisor(pines_v, pines_r):
    c = Circuit("d")
    c.add(Component("V1", "V", q("10 V"), pines_v))
    c.add(Component("R1", "R", q("1 kohm"), pines_r("a", "b")))
    c.add(Component("R2", "R", q("1 kohm"), pines_r("b", "0")))
    return c


@pytest.mark.parametrize("pines_v", [{"+": "a", "-": "0"}, {"-": "0", "+": "a"}])
@pytest.mark.parametrize("al_reves", [False, True])
def test_el_op_no_depende_del_orden_de_los_pines(pines_v, al_reves):
    def pines_r(x, y):
        return {"2": y, "1": x} if al_reves else {"1": x, "2": y}
    r = corre(_divisor(pines_v, pines_r), Analisis("OP"))
    assert dict(r.puntos)["b"] == 5 and r.medidas["balance"] == 0
    assert r.medidas["potencias"]["V1"] == D("-0.05")              # entrega 50 mW


def test_component_guarda_el_orden_canonico():
    for tipo, pines in COMPONENT_PINS.items():
        if not pines:
            continue
        nets = {p: f"n{i}" for i, p in enumerate(pines)}
        al_reves = dict(reversed(list(nets.items())))
        ref = f"{tipo}1"
        params = {}
        if tipo == "Z":
            params = {"Z0": q("50 ohm"), "TD": q("1 ns")}
        try:
            c = Component(ref, tipo, None, al_reves, params)
        except Exception:  # noqa: BLE001 - tipos que piden valor o parámetros: no es lo probado
            continue
        assert list(c.pins) == list(pines), tipo
        assert c.pins == nets
