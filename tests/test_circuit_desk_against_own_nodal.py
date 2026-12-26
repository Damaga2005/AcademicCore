# SPDX-License-Identifier: MIT
"""Lo que contesta «Resolver un circuito» frente a un cálculo aparte.

El oráculo es independiente del motor: nodal modificado con numpy para la continua y el equivalente de Thévenin, y
exponencial de la matriz de estado (scipy) para los transitorios. Son circuitos sorteados con semilla fija: valen
para esos circuitos, no demuestran el caso general.
"""

from __future__ import annotations

import random
import re
from decimal import Decimal

import numpy as np
import pytest
from scipy.linalg import expm

from academic_core.application import circuit_desk as desk


def _drawn(r: random.Random, reactive: bool):
    n = r.randint(2, 4)
    parts = [("V", 1, 0, r.randint(1, 24), ())] + [("R", k, r.randint(1, k - 1), r.randint(1, 90) * 100, ()) for k in range(2, n + 1)]
    if reactive:
        for _ in range(r.randint(1, 2)):
            a, b = r.sample(range(n + 1), 2)
            parts.append(("C", a, b, r.randint(1, 90) * 1e-9, ()) if r.random() < .6 else ("L", a, b, r.randint(1, 90) * 1e-3, ()))
    for _ in range(r.randint(1, 3)):
        (a, b), dice = r.sample(range(n + 1), 2), r.random()
        parts.append(("R", a, b, r.randint(1, 90) * 100, ()) if dice < .6 else ("I", a, b, r.randint(1, 9) * 1e-3, ()) if dice < .8
                     else ("G", a, b, r.randint(1, 9) * 1e-5, tuple(r.sample(range(n + 1), 2))))
    return n, parts


def _text(parts, start=None) -> str:
    return "\n".join(f"{k}{i + 1} {a} {b} {''.join(f'{c} ' for c in x)}{v:g}{f' IC={start[i]:g}' if start and i in start else ''}"
                     for i, (k, a, b, v, x) in enumerate(parts))


def _nodal(n, parts, state=None, sources=1.0, probe=None):
    """Tensiones y corrientes; cada C es una fuente de tensión y cada L una de corriente con su estado. None si es singular."""
    state = state or {}
    extra = [i for i, p in enumerate(parts) if p[0] in "VC"]
    size = n + 1 + len(extra)
    m, z = np.zeros((size, size)), np.zeros(size)
    for i, (k, a, b, v, x) in enumerate(parts):
        if k == "R":
            m[a, a] += 1 / v
            m[b, b] += 1 / v
            m[a, b] -= 1 / v
            m[b, a] -= 1 / v
        elif k in "IL":
            out = v * sources if k == "I" else state[i]
            z[a] -= out
            z[b] += out
        elif k == "G":
            m[a, x[0]] += v
            m[a, x[1]] -= v
            m[b, x[0]] -= v
            m[b, x[1]] += v
        else:
            j = n + 1 + extra.index(i)
            m[a, j] += 1
            m[b, j] -= 1
            m[j, a] += 1
            m[j, b] -= 1
            z[j] = v * sources if k == "V" else state[i]
    if probe:
        z[probe[0]] += 1
        z[probe[1]] -= 1
    if np.linalg.cond(m[1:, 1:]) > 1e12:
        return None
    y = np.concatenate([[0.0], np.linalg.solve(m[1:, 1:], z[1:])])
    amps = [{"R": lambda: (y[a] - y[b]) / v, "I": lambda: v, "G": lambda: v * (y[x[0]] - y[x[1]]), "L": lambda: state[i]}.get(k, lambda: y[n + 1 + extra.index(i)])()
            for i, (k, a, b, v, x) in enumerate(parts)]
    return y[:n + 1], amps


def _near(got: float, true: float, rel: float = 1e-3) -> bool:
    return abs(got - true) <= rel * abs(true) + 1e-9


@pytest.mark.parametrize("seed", range(20))
def test_every_method_offered_gives_the_same_as_an_independent_nodal(seed):
    r = random.Random(seed)
    n, parts = _drawn(r, False)
    volts, amps = _nodal(n, parts)
    text = _text(parts)
    facts = desk.study(text)
    assert not facts.error and facts.table is not None
    for e in facts.table.elementos:
        i = int(re.sub(r"\D", "", e.ref)) - 1
        drop = volts[parts[i][1]] - volts[parts[i][2]]
        assert _near(float(e.v), drop) and _near(float(e.i), amps[i]) and _near(float(e.p), drop * amps[i])
    i, node = r.randrange(len(parts)), r.randint(1, n)
    ref, drop = f"{parts[i][0]}{i + 1}", volts[parts[i][1]] - volts[parts[i][2]]
    for ask, true in ((f"V({node})", volts[node]), (f"I({ref})", amps[i]), (f"P({ref})", drop * amps[i])):
        for method in ["", *(m[0] for m in facts.methods if m[2])]:
            said = desk.answer(text, ask, method)
            assert not said.error, (method, said.error)                 # un método que se ofrece, funciona
            assert _near(said.value, true), (ask, method, said.text, true)
            assert not [x for s in said.steps for x in s["lines"] if re.search(r"·10[¹²³]\d*[⁰-⁹]", x)], "una fracción ilegible"


def _starts(r, parts):
    return {i: r.randint(-5, 5) * (1.0 if p[0] == "C" else 1e-3) for i, p in enumerate(parts) if p[0] in "CL"}


@pytest.mark.parametrize("seed", [s for s in range(5000, 5030)])
def test_transients_match_the_exponential_of_the_state_matrix(seed):
    r = random.Random(seed)
    n, parts = _drawn(r, True)
    start = _starts(r, parts)
    keys = list(start)

    def slope(state, sources):
        solved = _nodal(n, parts, state, sources)
        if solved is None:
            return None
        volts, amps = solved
        return np.array([amps[i] / parts[i][3] if parts[i][0] == "C" else (volts[parts[i][1]] - volts[parts[i][2]]) / parts[i][3] for i in keys])

    push = slope(dict.fromkeys(keys, 0.0), 1.0)
    if push is None:                        # condensadores en malla o bobinas en corte: este oráculo no llega
        assert all(desk.answer(_text(parts, start), f"x({parts[i][0]}{i + 1})").text for i in keys)
        return
    a = np.column_stack([slope({j: float(j == i) for j in keys}, 0.0) for i in keys])
    big = np.block([[a, push[:, None]], [np.zeros((1, len(keys) + 1))]])
    x0 = np.array([*start.values(), 1.0])
    for row, i in enumerate(keys):
        said = desk.answer(_text(parts, start), f"x({parts[i][0]}{i + 1})")
        assert not said.error, (_text(parts, start), said.error)
        if not said.curves:
            assert "·t" not in said.text and "e^" not in said.text       # solo una constante va sin gráfica
            continue
        curve, top = said.curves[0], 0.0
        for k in range(0, len(curve["x"]), 20):
            true = (expm(big * float(curve["x"][k])) @ x0)[row]
            top = max(top, abs(true))
            assert abs(float(curve["y"][k]) - true) <= 2e-3 * top + 1e-12, (_text(parts, start), said.text)


@pytest.mark.parametrize("text, ask, says", [
    ("V1 1 0 4\nL1 1 0 10m\nR1 1 0 1k", "x(L1)", "i_L1(t) = 400 A/s·t"),                       # v = L·di/dt
    ("I1 0 1 5m\nC1 1 0 1u IC=2\nR1 2 0 1k\nV1 2 0 1", "x(C1)", "v_C1(t) = 2 V + 5 kV/s·t"),    # i = C·dv/dt
    ("I1 0 1 2\nL1 1 0 1m", "x(L1)", "i_L1(t) = 2 A"),
    ("V1 1 0 5\nC1 1 0 1u IC=5\nR1 1 0 1k", "x(C1)", "v_C1(t) = 5 V")])
def test_a_store_that_sees_no_resistance_has_no_time_constant_but_has_an_answer(text, ask, says):
    said = desk.answer(text, ask)
    assert (said.text, said.error) == (says, "")
    assert bool(said.curves) == ("·t" in says)


def test_a_forced_jump_is_said():
    said = desk.answer("V1 1 0 5\nC1 1 0 1u IC=2\nR1 1 0 1k", "x(C1)")
    assert said.text == "v_C1(t) = 5 V"
    assert any("partía de 2 V" in n and "5 V" in n for n in said.notes)
    calm = desk.answer("V1 1 0 5\nR1 1 2 1k\nC1 2 0 1u IC=2", "x(C1)")
    assert calm.text and not any("partía" in n for n in calm.notes)


def test_a_part_drawn_from_ground_is_the_same_part():
    down = desk.answer("V1 1 0 17\nR1 2 1 5200\nL1 0 2 6m\nL2 0 2 24m", "x(L1)")
    up = desk.answer("V1 1 0 17\nR1 2 1 5200\nL1 2 0 6m\nL2 2 0 24m", "x(L1)")
    assert not down.error and not up.error
    assert float(down.curves[0]["y"][100]) == pytest.approx(-float(up.curves[0]["y"][100]))


def test_a_wrong_formula_is_still_refused(monkeypatch):
    """Afinar el contraste no lo ha aflojado: con un 0,15 % de error la fórmula no se enseña."""
    from academic_core.domain.circuits.circuits import transitorio_orden_n as order
    honest = order._contraste_numerico
    text = "V1 1 0 DC 11\nR2 2 1 4900\nR3 3 2 4600\nR4 4 2 4600\nC5 2 3 7.6e-08 IC=2\nL6 1 2 0.063 IC=0.002\nG7 2 0 4 2 5e-05\nR8 3 4 4100"
    assert desk.answer(text, "x(L6)").text
    monkeypatch.setattr(order, "_contraste_numerico", lambda tr, ref, kind, start, f, *more: honest(tr, ref, kind, start, lambda t: f(t) * Decimal("1.0015"), *more))
    assert "no se muestra" in desk.answer(text, "x(L6)").error


def test_resistors_that_close_no_path_are_not_sold_as_series_parallel():
    text = "V1 1 0 4\nR2 2 1 7300\nR3 3 1 6000\nR4 4 2 7600\nR5 3 4 2600"
    facts = desk.study(text)
    fits = {m[0]: m[2] for m in facts.methods}
    assert fits["SERIE_PARALELO"] is False
    assert desk.answer(text, "V(3)").value == pytest.approx(4)
