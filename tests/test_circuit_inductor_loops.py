# SPDX-License-Identifier: MIT
"""Bobinas en paralelo (o en malla) y nudos que solo tienen condensadores, en Simular y en Transformar.

Los valores esperados son los de la solución de libro de cada circuito, no los del programa: con dos bobinas en paralelo
que parten sin corriente, L1·i1 = L2·i2 siempre, y juntas hacen de L1·L2/(L1+L2)."""

import math

import pytest

from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as C
from academic_core.application import circuit_transform as T
from academic_core.domain.circuits.circuits.modos_naturales import modos

PAIR = "V1 1 0 DC 10\nR1 1 2 1k\nL1 2 0 1m\nL2 2 0 3m"
TAU = 0.75e-3 / 1000


def natural(text):
    return modos(G.load(G.rig(text), []).circuit)


def test_two_inductors_in_parallel_from_rest():
    run = C.simulate(PAIR, "tr", ["V(2)", "I(L1)", "I(L2)"], {"start": "rest"})
    assert not run.error
    v, i1, i2 = run.curves
    for k in range(0, len(v.x), 37):
        t = float(v.x[k])
        assert float(v.y[k]) == pytest.approx(10 * math.exp(-t / TAU), abs=0.02)
        assert float(i1.y[k]) == pytest.approx(7.5e-3 * (1 - math.exp(-t / TAU)), abs=2e-5)
        assert float(i2.y[k]) == pytest.approx(2.5e-3 * (1 - math.exp(-t / TAU)), abs=2e-5)


def test_two_inductors_in_parallel_already_settled():
    run = C.simulate(PAIR, "tr", ["V(2)", "I(L1)", "I(L2)"], {"start": "op"})
    assert not run.error
    for curve, value in zip(run.curves, (0, 7.5e-3, 2.5e-3), strict=True):
        assert all(float(y) == pytest.approx(value, abs=1e-9) for y in curve.y)


def test_a_periodic_source_also_works_with_inductors_in_parallel():
    run = C.simulate(PAIR, "tr", ["I(L1)", "I(L2)"], {"signals": {"V1": {"shape": "square"}}})
    assert not run.error
    a, b = run.curves
    assert max(map(abs, a.y)) > 0
    assert all(abs(float(p) - 3 * float(q)) < 1e-7 for p, q in zip(a.y, b.y, strict=True))


def test_an_inductor_across_a_source_has_no_settled_state_and_it_is_said():
    text = "V1 1 0 DC 5\nL1 1 0 1m\nR1 1 0 1k"
    run = C.simulate(text, "tr", ["I(L1)"], {"start": "op"})
    assert "L1" in run.error and "V1" in run.error
    from_rest = C.simulate(text, "tr", ["I(L1)"], {"start": "rest"}).curves[0]
    assert float(from_rest.y[-1]) == pytest.approx(5 * float(from_rest.x[-1]) / 1e-3)
    story = T.transform(text, "thevenin", {"a": "1", "b": "0"})
    assert "L1" in story.error and "EquivalentStatus" not in story.error


@pytest.mark.parametrize("text, expected", [
    (PAIR, [-1 / TAU]),
    ("V1 1 0 5\nR1 1 2 1k\nC1 2 3 1u\nC2 3 0 1u", [-2000]),
    ("V1 1 0 5\nR1 1 2 100k\nC1 2 3 1u\nC2 3 0 1u\nR3 2 0 1meg", [-22]),
    ("V1 1 0 5\nL1 1 2 1m\nL2 1 2 1m\nC1 2 0 2u\nR1 2 0 1k", [complex(-250, -math.sqrt(1e9 - 250**2)), complex(-250, math.sqrt(1e9 - 250**2))]),
    ("I1 0 1 2m\nC1 1 0 1u", []),
])
def test_natural_modes_without_a_dc_solution(text, expected):
    found = sorted(natural(text), key=lambda z: z.imag)
    assert len(found) == len(expected)
    for a, b in zip(found, expected, strict=True):
        assert abs(a - b) < 1e-6 * abs(b)


def test_dc_equivalent_shares_the_current_between_the_inductors():
    story = T.transform("V1 1 0 10\nR1 1 2 1k\nLa 2 3 1m\nLb 2 3 3m\nR2 3 0 1k", "continua", {})
    assert not story.error
    assert [r[:3] for r in story.result["tables"][0]["rows"]] == [["La", "0 V", "3,75 mA"], ["Lb", "0 V", "1,25 mA"]]


def test_thevenin_with_inductors_in_parallel():
    story = T.transform("V1 1 0 10\nR1 1 2 1k\nLa 2 3 1m\nLb 2 3 3m\nR2 3 0 1k", "thevenin", {"a": "2", "b": "0"})
    assert not story.error
    assert [k["value"] for k in story.result["kpi"][:2]] == ["5 V", "500 Ω"]


def test_a_ringing_circuit_with_a_square_wave_gets_a_window_that_can_be_computed():
    run = C.simulate("V1 1 0 DC 5\nL1 1 2 0.5m\nC1 2 0 2u\nR1 2 0 1k", "tr", ["V(2)"], {"signals": {"V1": {"shape": "square"}}})
    assert not run.error
    assert max(map(float, run.curves[0].y)) == pytest.approx(5 * (1 + math.exp(-250 * math.pi / math.sqrt(1e9 - 250**2))), rel=5e-3)


def test_a_port_that_loses_its_only_ground_connection_is_explained():
    story = T.transform("V1 1 0 DC 14 AC 1\nR2 2 1 3400\nR3 3 2 5200\nC4 3 1 28n", "dos_puertos", {"a1": "1", "b1": "0", "a2": "2", "b2": "0"})
    assert "masa" in story.error and "terminal" not in story.error
