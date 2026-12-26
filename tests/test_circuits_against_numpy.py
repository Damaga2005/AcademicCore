# SPDX-License-Identifier: MIT
"""Redes lineales al azar en «Simular y medir», contra un cálculo nodal escrito aparte con numpy.

Llevan R, C, L, fuentes de tensión y de corriente y fuentes dependientes de tensión. El transitorio de comparación es Radau IIA de dos etapas, otro método
que el del motor. Coincidir aquí no prueba los circuitos con diodos, transistores u op-amps."""
import random
from decimal import Decimal as D

import pytest

np = pytest.importorskip("numpy")
la = pytest.importorskip("scipy.linalg")

from academic_core.application import circuit_simulate as S  # noqa: E402
from academic_core.domain.circuits.circuits.arranque_coherente import arranque  # noqa: E402
from academic_core.domain.circuits.circuits.spice import parse_spice  # noqa: E402


def _net(rng):
    n, parts, lines = rng.randint(2, 5), [], []

    def add(kind, a, b, value, text, ctrl=()):
        parts.append((kind, a, b, value, ctrl))
        lines.append(" ".join([f"{kind}{len(parts)}", str(a), str(b), *map(str, ctrl), text]))

    volts = rng.randint(1, 24)
    add("V", 1, 0, volts, str(volts))
    for k in range(2, n + 1):
        r = rng.randint(1, 90)
        add("R", k, rng.randint(1, k - 1), r * 1e3, f"{r}k")
    for _ in range(rng.randint(2, 5)):
        (a, b), (c, d), r, t = rng.sample(range(n + 1), 2), rng.sample(range(n + 1), 2), rng.randint(1, 90), rng.random()
        if t < 0.35:
            add("R", a, b, r * 1e3, f"{r}k")
        elif t < 0.55:
            add("C", a, b, r * 1e-9, f"{r}n")
        elif t < 0.7:
            add("L", a, b, r * 1e-3, f"{r}m")
        elif t < 0.8:
            add("I", a, b, r * 1e-4, f"{r * 100}u")
        elif t < 0.9:
            add("G", a, b, r * 1e-6, f"{r}u", (c, d))
        else:
            add("E", n + 1, b, 1 + r % 5, str(1 + r % 5), (c, d))
            add("R", n + 1, a, 2e3, "2k")
            n += 1
    return n, parts, "\n".join(lines)


def _matrices(n, parts):
    """``E·x' + A·x = b``, con x = tensiones de nudo y corrientes de V, L y E."""
    branch = [i for i, p in enumerate(parts) if p[0] in "VLE"]
    size = n + 1 + len(branch)
    a, e, dc, ac = np.zeros((size, size)), np.zeros((size, size)), np.zeros(size), np.zeros(size)
    for i, (kind, p, q, v, ctrl) in enumerate(parts):
        if kind in "RC":
            m, y = (a, 1 / v) if kind == "R" else (e, v)
            m[p, p] += y
            m[q, q] += y
            m[p, q] -= y
            m[q, p] -= y
        elif kind == "I":
            dc[p] -= v
            dc[q] += v
        elif kind == "G":
            c, d = ctrl
            a[p, c] += v
            a[p, d] -= v
            a[q, c] -= v
            a[q, d] += v
        else:
            j = n + 1 + branch.index(i)
            a[p, j] += 1
            a[q, j] -= 1
            a[j, p] += 1
            a[j, q] -= 1
            if kind == "V":
                dc[j], ac[j] = v, 1
            elif kind == "L":
                e[j, j] = -v
            else:
                a[j, ctrl[0]] -= v
                a[j, ctrl[1]] += v
    return a[1:, 1:], e[1:, 1:], dc[1:], ac[1:]


def _radau(a, e, b, end, steps=20000):
    h, m = end / steps, len(a)
    lu = la.lu_factor(np.block([[e + h * 5 / 12 * a, -h / 12 * a], [h * 3 / 4 * a, e + h / 4 * a]]))
    x, out, push = np.zeros(m), [np.zeros(m)], np.concatenate([h * b / 3, h * b])
    for _ in range(steps):
        x = la.lu_solve(lu, push + np.concatenate([e @ x, e @ x]))[m:]
        out.append(x)
    return np.linspace(0, end, steps + 1), np.array(out)


@pytest.mark.parametrize("seed", range(40))
def test_operating_point_and_bode(seed):
    n, parts, text = _net(random.Random(seed))
    a, e, dc, ac = _matrices(n, parts)
    run = S.simulate(text, "op", [], {})
    if np.linalg.cond(a) < 1e12:
        assert run.error == "" and [float(run.data["nodes"][str(i)]) for i in range(1, n + 1)] == pytest.approx(la.solve(a, dc)[:n], rel=1e-7, abs=1e-9)
    else:
        assert run.error and "V97" not in run.error                      # las piezas internas no se nombran
    run = S.simulate(text.replace("\n", " AC 1\n", 1), "ac", [f"V({n})"], {"from": "100", "to": "100k"})
    if run.error:
        assert "no se mueve de cero" in run.error
        return
    c = run.curves[0]
    for k in range(0, len(c.x), 30):
        v = la.solve(a + 2j * np.pi * float(c.x[k]) * e, ac)[n - 1]
        if abs(v) > 1e-12:
            assert float(c.y[k]) == pytest.approx(20 * np.log10(abs(v)), abs=1e-4) and abs((np.degrees(np.angle(v)) - float(c.phase[k]) + 180) % 360 - 180) < 1e-3


@pytest.mark.parametrize("seed", [s for s in range(60) if any(p[0] in "CL" for p in _net(random.Random(s))[1])])
def test_transient_from_rest(seed):
    n, parts, text = _net(random.Random(seed))
    a, e, dc, _ac = _matrices(n, parts)
    if np.linalg.cond(a) > 1e12:
        return
    run = S.simulate(text, "tr", [f"V({n})"], {"start": "rest"})
    if run.error:                                                        # se niega; nunca enseña una curva mala
        assert "paso más fino" in run.error
        return
    c = run.curves[0]
    t, y = _radau(a, e, dc, float(c.x[-1]))
    want = np.interp([float(x) for x in c.x], t, y[:, n - 1])
    assert np.max(np.abs(np.array([float(v) for v in c.y]) - want)[2:]) < 0.01 * max(np.max(np.abs(want)), 1e-9)


# -- el arranque ---------------------------------------------------------------------------------------
def _start(text, state, sources):
    return arranque(parse_spice("título\n" + text)[0], {k: D(v) for k, v in state.items()}, {k: D(v) for k, v in sources.items()})


def test_what_jumps_at_the_start():
    keep, jumps = _start("V1 1 0 10\nR1 1 2 1k\nC1 2 0 1u\nC2 2 0 3u", {"C1": "0", "C2": "0"}, {"V1": "10"})
    assert keep == {"C1": 0} and not jumps                               # en paralelo y de acuerdo: basta con una
    keep, jumps = _start("V1 1 0 10\nR1 1 2 1k\nC1 2 0 1u\nC2 2 0 3u", {"C1": "8", "C2": "0"}, {"V1": "10"})
    assert keep == {"C1": 2} and jumps == {"C1": (8, 2), "C2": (0, 2)}   # se reparten la carga: 8 µC entre 4 µF
    keep, jumps = _start("V1 1 0 10\nR1 1 0 1k\nC1 1 0 1u", {"C1": "0"}, {"V1": "10"})
    assert keep == {} and jumps == {"C1": (0, 10)}
    keep, jumps = _start("V1 1 0 12\nC1 1 2 1u\nC2 2 0 2u\nR1 2 0 1k", {"C1": "0", "C2": "0"}, {"V1": "12"})
    assert {k: v[1] for k, v in jumps.items()} == {"C1": 8, "C2": 4} and len(keep) == 1            # divisor capacitivo
    keep, jumps = _start("V1 1 0 10\nR1 1 2 1k\nL1 2 3 1m\nL2 3 0 3m", {"L1": "4", "L2": "0"}, {"V1": "10"})
    assert jumps == {"L1": (4, 1), "L2": (0, 1)} and len(keep) == 1      # mismo flujo: 4 mWb entre 4 mH
    assert _start("V1 1 0 10\nR1 1 2 1k\nC1 2 0 1u", {"C1": "3"}, {"V1": "10"}) == ({"C1": 3}, {})


def test_it_is_told_in_words():
    run = S.simulate("V1 1 0 10\nC1 1 0 1u\nR1 1 2 1k\nC2 2 0 1u\nC3 2 0 1u", "tr", ["V(2)"], {"start": "rest"})
    assert run.error == "" and any(n.startswith("C1 pasa de golpe a 10 V") for n in run.notes) and not any(n.startswith("C2 pasa") for n in run.notes)
    assert float(run.curves[0].y[-1]) == pytest.approx(10 * (1 - np.exp(-5)), abs=0.01)
    slow = S.simulate("V1 1 0 1\nR1 1 2 300k\nL1 2 0 1m\nC1 2 0 1u", "tr", ["V(2)"], {"start": "rest"})
    assert slow.error == "" and any("tarda unos" in n for n in slow.notes)                          # mil oscilaciones no caben en la pantalla
    for text, said in (("V1 1 0 5\nV2 1 0 3\nR1 1 0 1k", "bucle"), ("V1 1 0 5\nR1 1 2 1k\nR3 3 4 1k\nV3 3 4 3", "ningún camino hasta la masa (nudo 0) desde: 3, 4"),
                       ("V1 1 0 5\nR1 1 2 1k\nC1 2 3 1u\nR2 3 4 1k", "3, 4 sin camino DC a tierra")):
        assert said in S.simulate(text, "op", [], {}).error


def test_a_diode_that_ends_up_off_does_not_ask_for_months():
    run = S.simulate("V1 1 0 10\nR1 1 2 1k\nD1 2 3 DX\nC1 3 0 2u\n.model DX D(IS=1e-14)", "tr", ["V(3)"], {"start": "rest"})
    assert run.error == "" and run.used["end"] == "10m" and 9 < float(run.curves[0].y[-1]) < 10
