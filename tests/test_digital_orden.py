# SPDX-License-Identifier: MIT
"""Ordenar un logigrama: nada se pisa, todo va hacia la derecha y el circuito es el mismo."""

from __future__ import annotations

import random

import pytest

pytest.importorskip("PySide6")

from test_logic_drawing import _random  # noqa: E402

from academic_core.application import logic_drawing as D  # noqa: E402
from academic_core.application import logic_waves as W  # noqa: E402
from academic_core.application.digital_design import DigitalDesign  # noqa: E402
from academic_core.application.digital_galeria import EJEMPLOS  # noqa: E402
from academic_core.ui import digital_geometria as G  # noqa: E402
from academic_core.ui.digital_orden import ordenar  # noqa: E402


def _check(d: DigitalDesign) -> None:
    wires = list(d.wires)
    ordenar(d)
    assert d.wires == wires
    d.from_json(d.to_json())
    boxes = [G.caja(e).padded(0.4) for e in d.elements.values()]
    assert not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[:i])
    assert not G.enrutar(d.elements, d.wires).de_respaldo


@pytest.mark.parametrize("e", EJEMPLOS, ids=lambda e: e.id)
def test_the_gallery(e):
    _check(e.construir())


@pytest.mark.parametrize("t", W.EXAMPLES, ids=lambda t: t[0])
def test_the_written_ones(t):
    _check(D.from_text(t[1]))


@pytest.mark.parametrize("seed", range(15))
def test_random_ones_go_to_the_right(seed):
    d = _random(random.Random(seed))
    _check(d)
    for s, t, _p in d.wires:
        assert G.caja(d.elements[s]).x1 < d.elements[t]["x"]


def test_turned_pieces_notes_and_nothing():
    ordenar(DigitalDesign())
    d = D.from_text("Y = A·B")
    d.rotate("Y")
    n = d.add_note("hola", 0, 0)
    ordenar(d)
    assert "rot" not in d.elements["Y"] and d.elements[n]["y"] > max(e["y"] for k, e in d.elements.items() if k != n)
