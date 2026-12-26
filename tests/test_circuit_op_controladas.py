# SPDX-License-Identifier: MIT
"""Punto de trabajo no lineal con fuentes controladas (E, G, H, F), y circuitos de una sola línea."""

from __future__ import annotations

import pytest

from academic_core.application import circuit_rig as G
from academic_core.domain.circuits.circuits.resolutor import _circuito

BASE = "V1 a 0 5\nR1 a b 1k\nD1 b 0 DM\n.model DM D(Is=1e-14)\n"


def _op(text, node):
    rig = G.load(G.rig(text), [f"V({n})" for n in ("b", node)])
    p = dict(G.execute(rig.circuit, "OP", {}).puntos)
    return float(p["b"]), float(p[node])


@pytest.mark.parametrize(("line", "factor"), [("E1 o 0 b 0 3\nR2 o 0 1k", 3), ("G1 0 o b 0 2m\nR2 o 0 1k", 2)])
def test_controlled_by_a_voltage_of_the_diode(line, factor):
    b, o = _op(BASE + line, "o")
    assert b == pytest.approx(0.693, abs=0.002) and o == pytest.approx(factor * b, rel=1e-9)


@pytest.mark.parametrize(("line", "gain"), [("H1 o 0 V1 500\nR2 o 0 1k", 500), ("F1 0 o V1 2\nR2 o 0 1k", 2000)])
def test_controlled_by_the_current_of_the_source(line, gain):
    b, o = _op(BASE + line, "o")
    assert abs(o) == pytest.approx(gain * (5 - b) / 1000, rel=1e-6)


def test_a_circuit_of_one_line_is_read():
    assert [c.ref for c in _circuito("R1 a 0 1k")[0].components] == ["R1"]
