# SPDX-License-Identifier: MIT
"""UI-11, «Tiempos». Lo esperado sale de recorrer uno a uno todos los caminos (sin el motor), de cuentas escritas a mano o de soluciones
publicadas (regla 11: los casos y sus fuentes están en ``docs/labs/DIGITAL_VALIDACION_OFICIAL.md``)."""

from __future__ import annotations

import math
import random
from decimal import Decimal as D

import pytest
from test_dl8_validacion_oficial import _HH_CLB, _HH_LE, _hh_cadena, _tflop_red, _w17seq_p1, _w17seq_p2, _w17seq_p4, _wustl_ex1, _wustl_ex2

from academic_core.application import logic_timing as L
from academic_core.errors import ValidationError


def _all_paths(net):
    """(origen, destino, piezas) de cada camino, por fuerza bruta."""
    regs, logic = {r[0]: r for r in net.regs}, {r[0]: r for r in net.logic}

    def back(node, tail):
        for x in L.feeds((regs | logic)[node][1]) if not tail or node in logic else []:
            if x in logic:
                yield from back(x, (x, *tail))
            elif x in regs:
                yield x, tail

    return [(a, r, via) for r in regs for a, via in back(r, ())]


def _dec(x):
    return D(x.replace(",", "."))


def _brute(net, skew=D(0)):
    regs, logic = {r[0]: [_dec(x) for x in r[2:]] for r in net.regs}, {r[0]: [_dec(x) for x in r[2:]] for r in net.logic}
    need, spare = {}, {}
    for a, b, via in _all_paths(net):
        k = skew if a != b else 0
        shift = regs[a][4] - regs[b][4]
        n = regs[a][1] + sum(logic[c][1] for c in via) + regs[b][2] + shift + k
        s = regs[a][0] + sum(logic[c][0] for c in via) - regs[b][3] + shift - k
        need[a, b], spare[a, b] = max(need.get((a, b), n), n), min(spare.get((a, b), s), s)
    return need, spare


def _random(r, moved=False):
    n, m = r.randint(1, 4), r.randint(0, 6)
    logic, regs = [], []
    for i in range(m):
        src = r.sample([f"C{j}" for j in range(i)] + [f"R{j}" for j in range(n)] + ["E", "1"], r.randint(1, 3 if i + n > 1 else 2))
        lo = r.randint(0, 40)
        logic.append([f"C{i}", " ".join(src), str(lo), str(lo + r.randint(0, 90))])
    for i in range(n):
        lo = r.randint(0, 30)
        regs.append([f"R{i}", " ".join(r.sample([x[0] for x in logic] + [f"R{j}" for j in range(n)] + ["E"], r.randint(1, 2))), str(lo), str(lo + r.randint(0, 40)), str(r.randint(0, 50)), str(r.randint(-10, 60)), str(r.randint(-20, 20)) if moved else "0"])
    return L.Net(regs, logic, [["S", "R0"]])


def test_every_path_against_brute_force():
    r = random.Random(5)
    seen = 0
    for k in range(400):
        net, skew = _random(r, moved=k % 3 == 0), 0 if k % 3 == 0 else r.choice((0, 0, 7, 25))
        need, spare = _brute(net, D(skew))
        s = L.study(net, str(skew))
        assert {(p.start, p.end): p.need for p in s.paths} == need and {(p.start, p.end): p.spare for p in s.paths} == spare
        assert s.period == max(need.values(), default=None)
        routes = _all_paths(net)
        for p in s.paths:                                   # los caminos que se enseñan existen y suman lo que dicen
            assert (p.start, p.end, p.slow) in routes and (p.start, p.end, p.fast) in routes
            assert sum(v for _n, v in p.setup_terms) == p.need and sum(v for _n, v in p.hold_terms) == p.spare
        for b in s.blocks:
            other = net.copy()
            row = next(x for x in other.logic if x[0] == b.name)
            through = any(b.name in via for _a, _b, via in routes)
            assert (b.margin is None) == (not through or not need)
            if b.margin is not None:
                row[3] = str(_dec(row[3]) + b.margin)
                assert max(_brute(other, D(skew))[0].values()) == s.period
                row[3] = str(_dec(row[3]) + 1)
                assert max(_brute(other, D(skew))[0].values()) == s.period + 1
                row[2] = row[3] = "0"
                assert max(_brute(other, D(skew))[0].values()) == b.least
                seen += 1
    assert seen > 200


def test_repairing_the_hold():
    r, fixed = random.Random(8), 0
    for _ in range(150):
        net = _random(r)
        need, spare = _brute(net)
        if not spare or min(spare.values()) >= 0:
            assert L.repair(net).added == ()
            continue
        got = L.repair(net)
        after, left = _brute(got.net)
        assert min(left.values()) >= 0 and got.after == max(after.values()) and got.before == max(need.values()) and got.added
        assert set(after) == set(need)                      # no cambia quién alimenta a quién
        fixed += 1
    assert fixed > 40
    quick = L.read(L.EXAMPLES[4][4])
    got = L.repair(quick)
    assert got.added == (("B1", "R1", "OR", D(35)),) and got.before == got.after == 360      # en la rama corta, el periodo no sube


# -- soluciones publicadas
OFFICIAL = {
    "W17SEQ-P1A": (_w17seq_p1, "0", "period", D("6.2")), "W17SEQ-P2B": (lambda: _w17seq_p2(2), "0", "period", D(12)), "W17SEQ-P4B": (_w17seq_p4, "0", "period", D(12)), "W17SEQ-P4D": (lambda: _w17seq_p4(dos=True), "0", "period", D(16)),
    "W17SEQ-P5B": (_tflop_red, "0", "period", D(780)), "HH2E-5-57B": (lambda: _hh_cadena(1, *_HH_LE), "0", "period", D(902)), "WUSTL-T-EX1": (_wustl_ex1, "0.5", "period", D("6.5")), "WUSTL-T-EX2B": (_wustl_ex2, "0.3", "period", D("10.3")),
    "W17SEQ-P1B": (_w17seq_p1, "0", "inputs", (D("4.6"), D("0.05"))), "W17SEQ-P2C": (lambda: _w17seq_p2(2), "0", "inputs", (D(10), D(0))), "W17SEQ-P4A": (_w17seq_p4, "0", "inputs", (D(8), D("1.5"))), "W17SEQ-P5A": (_tflop_red, "0", "inputs", (D(480), D(0))),
    "W17SEQ-P2D": (lambda: _w17seq_p2(2), "0", "outputs", (D(0), D(2))), "WUSTL-T-EX2D": (_wustl_ex2, "0", "latest", D(7)),
    "HH2E-3-35B": (lambda: _hh_cadena(1, *_HH_CLB), "0", "skew", D("0.8")), "HH2E-5-57C-SKEW": (lambda: _hh_cadena(1, *_HH_LE), "0", "skew", D(826)),
    "W17SEQ-P1C": (lambda: _w17seq_p1("0.05", "0.7"), "0", "hold", False), "WUSTL-T-EX2A": (_wustl_ex2, "0.3", "hold", True),
}


@pytest.mark.parametrize("case", OFFICIAL)
def test_published_answers(case):
    make, skew, what, want = OFFICIAL[case]
    net = L.read(L._net(make()).text())                     # por el texto, como lo escribe quien la usa
    s = L.study(net, skew)
    rep = s.report
    got = {"period": lambda: s.period, "inputs": lambda: (max(rep.setup_por_entrada.values()), max(rep.hold_por_entrada.values())), "outputs": lambda: (min(rep.tcd_salida.values()), max(rep.tpd_salida.values())), "latest": lambda: max(rep.tpd_salida.values()),
           "skew": lambda: L.tolerated(s), "hold": lambda: min(p.spare for p in s.paths) >= 0}[what]()
    assert got == want


def test_a_published_answer_that_does_not_match():
    """WUSTL-T-EX2C ya está en el catálogo como discrepancia: la solución dice 5 y el camino de 5 ns más el setup de 2 dan 7."""
    assert L.study(L._net(_wustl_ex2())).report.setup_por_entrada["B"] == 7


def test_published_synchronisers():
    # Harris & Harris 3.37 (dos cifras) y TI SDYA006, SN74AS74 (dos cifras)
    y = L.synchroniser({"clock": "1000", "data": "0,5", "tpd": "0", "ts": "0,07", "tau": "0,1", "window": "0,11", "goal": "50"})
    assert [f"{1 / m:.1e}" for _n, _w, m in y.rows[:2]] == ["5.0e-6", "4.6e-10"] and y.needed == 3
    y = L.synchroniser({"clock": "25", "data": "10000", "tpd": "0", "ts": "15", "tau": "0,25", "window": "1,4e12", "goal": "1"})
    assert L.long_time(y.rows[0][2]) == "2,4·10²¹ años"


# -- el resto
def test_the_synchroniser_against_the_formula():
    given = {k: d for k, _n, d in L.SYNC}
    y = L.synchroniser(given)
    for n, wait, m in y.rows:
        w = (n - 1) * (1 / 200e6 - 0.8e-9)
        assert math.isclose(float(wait), w) and math.isclose(float(m), math.exp(w / 0.2e-9) / (0.1e-9 * 200e6 * 1e4), rel_tol=1e-9)
    assert y.needed == 3
    assert L.synchroniser(given | {"tau": "0,0001"}).rows[0][2] is None and L.synchroniser(given | {"tau": "0,0001"}).needed == 2
    assert L.synchroniser(given | {"tau": "5"}).needed is None
    for bad, said in (({"clock": "2000"}, "no queda tiempo"), ({"tau": "0"}, "mayor que 0"), ({"data": "x"}, "no es un número")):
        with pytest.raises(ValidationError, match=said):
            L.synchroniser(given | bad)
    assert [L.long_time(D(x)) for x in ("90", "7200", "0.0025", "1e-12", "31536000")] == ["1,5 min", "2 h", "2,5 ms", "menos de 1 ns", "1 año"]


@pytest.mark.parametrize(("change", "said"), [(("regs", 0, 2, ""), "R1, t_cq mínimo: falta"), (("regs", 0, 2, "90"), "mayor que el máximo"), (("regs", 1, 4, "-3"), "negativos"), (("logic", 0, 1, ""), "de dónde le llega"), (("logic", 0, 1, "C2"), "C1"), (("logic", 1, 0, "C1"), "se llaman C1"), (("logic", 0, 1, "S"), "S es una salida"), (("logic", 0, 3, "ocho"), "no es un número")])
def test_a_half_written_circuit_says_what_is_wrong(change, said):
    net = L.read(L.EXAMPLES[0][4])
    part, row, col, text = change
    getattr(net, part)[row][col] = text
    with pytest.raises(ValidationError) as e:
        L.study(net)
    assert said in L.failure(e.value) and "INVALID" not in L.failure(e.value)


def test_the_two_kinds_of_skew_do_not_mix():
    net = L.read(L.EXAMPLES[0][4])
    net.regs[1][6] = "10"
    s = L.study(net)
    assert s.moved and s.period == 230 and s.paths[0].spare == 55 and L.tolerated(s) is None      # el reloj de R2 llega 10 más tarde
    with pytest.raises(ValidationError, match="no los dos"):
        L.study(net, "5")
    with pytest.raises(ValidationError, match="negativo"):
        L.study(L.read(L.EXAMPLES[0][4]), "-5")
    with pytest.raises(ValidationError, match="Añade un registro"):
        L.study(L.Net())


def test_text_there_and_back():
    for _n, _u, _p, _k, text in L.EXAMPLES:
        net = L.read(text)
        assert L.read(net.text()) == net


def test_from_the_drawing():
    from academic_core.application.logic_drawing import from_text
    from academic_core.application.logic_states import detector, draw
    from academic_core.application.logic_states import study as states

    design = draw(states(detector("11", True, "moore"), True, "binario", "D", "indiferente").synth)
    net = L.from_design(design, "1", "0,5", "0,2")
    s = L.study(net)
    assert net.inputs() == ["X"] and {r[0] for r in net.regs} == {"Q1", "Q0"} and max(_brute(net)[0].values()) == s.period
    assert all(r[2:] == ["1", "1", "0,5", "0,2", "0"] for r in net.regs)
    slower = L.study(L.from_design(design, "2", "0,5", "0,2"))
    assert slower.period == 2 * (s.period - D("0.5")) + D("0.5")
    with pytest.raises(ValidationError) as e:
        L.from_design(from_text("Y = A·B"))
    assert "INVALID" not in L.failure(e.value)


def test_picture_and_edges():
    net = L.read(L.EXAMPLES[4][4])
    s = L.study(net)
    p = s.paths[0]
    pic = L.picture(net, s.red, (p.start, *p.fast, p.end))
    spot = {n["id"]: n for n in pic["nodes"]}
    assert pic["columns"] == 4 and [spot[k]["x"] for k in ("<R1", "LARGA", "OR", ">R2")] == [0, 1 / 3, 2 / 3, 1]
    assert {k for k, n in spot.items() if n["hot"]} == {"<R1", "OR", ">R2"} and sum(x["hot"] for x in pic["links"]) == 2
    assert next(x for x in pic["links"] if len(x["points"]) == 3 and x["hot"])            # R1 → OR rodea a LARGA
    e = L.edges(s, p, "setup", D(400), "ps")
    assert e["mark"] == 400 and e["rows"][2]["window"] == [350, 400] and e["rows"][2]["change"] == [35, 310] and not e["rows"][2]["bad"] and e["dims"][-1][0]["text"] == "sobran 40"
    e = L.edges(s, p, "hold", D(400), "ps")
    assert e["mark"] == 0 and e["rows"][2]["window"] == [0, 70] and e["rows"][2]["bad"] and e["dims"][-1][0]["text"] == "faltan 35"


@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    for seed in range(25):
        t = L.task(kind, seed)
        assert t == L.task(kind, seed) and L.judge(f" {L.say(t.answer)} ps", t) == (True, "Correcto.")
        need, spare = _brute(t.net)
        if kind == "period":
            assert t.answer == max(need.values())
        elif kind == "hold":
            assert t.answer == min(spare.values())
        elif kind == "skew":
            assert t.answer == min(_dec(t.period) - max(need.values()), min(spare.values()))
            assert min(_brute(t.net, t.answer)[1].values()) >= 0 and max(_brute(t.net, t.answer)[0].values()) <= _dec(t.period)
            assert min(_brute(t.net, t.answer + 1)[1].values()) < 0 or max(_brute(t.net, t.answer + 1)[0].values()) > _dec(t.period)
        elif kind == "least":
            for v, good in ((t.answer, True), (t.answer - 1, False)):
                other = t.net.copy()
                next(r for r in other.logic if f"de {r[0]}. " in t.text)[2] = str(v)
                assert (min(_brute(other)[1].values()) >= 0) == good
        for v, hint in t.traps:
            if v != t.answer:
                assert L.judge(str(v), t) == (False, next(h for x, h in t.traps if x == v))
        with pytest.raises(ValidationError, match="Tu respuesta"):
            L.judge("mucho", t)


def test_numbers():
    assert [L.say(D(x)) for x in ("0", "2.70", "-0.3", "1000", "4166.6667")] == ["0", "2,7", "−0,3", "1000", "4166,67"]
    assert L.rate(D(240), "ps") == "4,16667 GHz" and L.rate(D("2.5"), "ns") == "400 MHz" and L.rate(D(10) ** 10, "ns") == "0,1 Hz"
