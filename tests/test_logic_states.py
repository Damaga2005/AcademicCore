# SPDX-License-Identifier: MIT
"""UI-11, «Estados». Lo esperado sale de cuentas que no pasan por el motor (buscar en la cadena, seguir la lista de un contador, evaluar
con Python) o de soluciones publicadas (regla 11: los casos y sus fuentes están en ``docs/labs/DIGITAL_VALIDACION_OFICIAL.md``)."""

from __future__ import annotations

import random
from itertools import product

import pytest
from test_dl8_validacion_oficial import _t07_p8, _w17_p4, _w17_p6
from test_dl12_validacion_oficial_seq import CASOS

from academic_core.application import logic_states as L
from academic_core.application import logic_table as T
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError


def _outs(m, word):
    return [p.salida for p in F.simular(m, word)[0]]


# -- soluciones publicadas
@pytest.mark.parametrize("case", CASOS, ids=[c[0] for c in CASOS])
def test_published_equations_are_right_and_a_changed_one_is_not(case):
    _id, _src, table, _ins, _bits, start, eqs, _outs_ = case
    text = "\n".join([f"inicial: {start}", *(f"{k} = {v}" for k, v in eqs.items())])
    m = L.read(table)
    assert L.judge(text, m)["good"]
    out = next(k for k in eqs if not k.startswith("D_"))
    wrong = L.judge("\n".join([f"inicial: {start}", *(f"{k} = " + (f"({v})'" if k == out else v) for k, v in eqs.items())]), m)
    assert not wrong["good"] and wrong["said"].startswith("No hace lo mismo")


def test_published_state_reductions():
    # 6.004 S09, tutorial 7, P8: S1 y S3 son el mismo; 2017, hoja de FSM, P4C: {S1, S3} y {S4, S5}; P6A: {E, S}
    for m, want in ((_t07_p8(), {("S1", "S3")}), (_w17_p4(), {("S1", "S3"), ("S4", "S5")}), (_w17_p6(), {("E", "S")})):
        s = L.study(m, True, "binario", "D", "indiferente")
        assert {c for c in s.small.clases if len(c) > 1} == want and s.checked


def test_a_published_analysis():
    # 6.004, hoja de 2017, P2: dos D en cadena y O = S0·S1
    g = L.equations("D_S0 = I\nD_S1 = S0\nO = S0·S1")
    want = {"000": "000", "001": "100", "010": "000", "011": "100", "100": "010", "101": "110", "110": "011", "111": "111"}
    assert g.bits == ("S0", "S1") and {e + str(x): g.machine.siguiente[(e, x)] + g.machine.sal(e, x) for e in g.machine.estados for x in (0, 1)} == want


# -- enunciados
@pytest.mark.parametrize(("pattern", "overlap", "kind"), [("1011", True, "moore"), ("1011", False, "mealy"), ("11", True, "mealy"), ("010", False, "moore")])
def test_a_detector_finds_what_a_search_finds(pattern, overlap, kind):
    m = L.detector(" ".join(pattern), overlap, kind)
    for word in product("01", repeat=8):
        text, want, last = "".join(word), [], 0
        for k in range(1, 9):
            hit = k - last >= len(pattern) and text[:k].endswith(pattern) if not overlap else text[:k].endswith(pattern)
            last = k if hit and not overlap else last
            want.append(str(int(hit)))
        got = _outs(m, word)
        assert got == want if kind == "mealy" else got[1:] == want[:-1]


def test_counters():
    assert L.sequence("0..5") == [format(k, "03b") for k in range(6)] and L.sequence("3, 1 → 2") == ["11", "01", "10"] and L.sequence("00 01 11 10") == ["00", "01", "11", "10"] and L.sequence("3..0")[0] == "11"
    values = [0, 3, 5, 1, 6]
    m = L.counter("0 3 5 1 6", "M", "E")
    r = random.Random(3)
    k, word, want = 0, [], []
    for _ in range(200):
        up, on = r.randrange(2), r.randrange(2)
        word.append(f"{up}{on}")
        want.append(format(values[k], "03b"))
        k = (k + (0 if not on else 1 if up else -1)) % 5
    assert _outs(m, word) == want
    for bad in ("", "0", "0 1 0", "0 x", "0..99"):
        with pytest.raises(ValidationError):
            L.sequence(bad)


@pytest.mark.parametrize("kind", ["D", "T", "JK", "SR"])
def test_a_given_circuit_against_its_flip_flops(kind):
    """Cada biestable, con su tabla escrita aquí."""
    body = {"D": "D1 = X·Q0\nD0 = X ⊕ Q1", "T": "T1 = X·Q0\nT0 = X ⊕ Q1", "JK": "J1 = X\nK1 = Q0\nJ0 = Q1'\nK0 = X", "SR": "S1 = X·Q1'\nR1 = X'·Q1\nS0 = Q1·Q0'\nR0 = Q0"}[kind]
    g = L.equations(body + "\nZ = Q1·Q0'·X")
    jk = lambda q, j, k: 1 - q if j and k else 1 if j else 0 if k else q  # noqa: E731
    for (q1, q0), x in product(product((0, 1), repeat=2), (0, 1)):
        want = {"D": (x & q0, x ^ q1), "T": (q1 ^ x & q0, q0 ^ x ^ q1), "JK": (jk(q1, x, q0), jk(q0, 1 - q1, x)), "SR": (jk(q1, x & 1 - q1, 1 - x & q1), jk(q0, q1 & 1 - q0, q0))}[kind]
        assert g.machine.siguiente[(f"{q1}{q0}", x)] == "{}{}".format(*want) and g.machine.sal(f"{q1}{q0}", x) == str(q1 & 1 - q0 & x)
        env = {"Q1": q1, "Q0": q0, "X": x}
        from academic_core.domain.digital.boolean.expr import evaluate
        from academic_core.domain.digital.boolean.parse import parse_expr
        assert tuple(evaluate(parse_expr(e), env) for _q, e in g.next) == want


@pytest.mark.parametrize(("text", "said"), [("", "No hay ningún biestable"), ("J0 = X", "falta K0"), ("D0 = Q1", "se usa Q1"), ("D0 = X\nD0 = 1", "Línea 2"), ("D0 = X·(", "Línea 1"), ("hola", "Línea 1"), ("D0 = Y\nY = X", "Y es una salida"), ("inicial: 010\nD0 = X", "1 cifras"), ("S0 = 1\nR0 = 1", "S = R = 1")])
def test_circuits_that_are_not_understood(text, said):
    with pytest.raises(Exception) as e:
        L.equations(text)
    out = L.failure(e.value)
    assert said.lower() in out.lower() and "INVALID" not in out


# -- lo que sale
@pytest.mark.parametrize("name", [n for n, _f in L.EXAMPLES])
def test_the_circuit_does_what_the_table_says(name):
    m = dict(L.EXAMPLES)[name]()
    r = random.Random(name)
    for code, flip, unused in ((c, f, u) for c, _t in L.CODES[:3] for f in L.FLIPS for u in ("indiferente", "inicial")):
        s = L.study(m, True, code, flip, unused)
        if s.synth is None:
            assert "variables" in s.refused
            continue
        assert s.checked
        c = L.S.a_circuito(s.synth)
        word = [r.randrange(m.n_comb) for _ in range(60)]
        assert [o for _c, _x, o, _s in C.simular(c, word)] == _outs(m, word)
        if unused == "inicial":
            assert not any(x.sin_salida for x in s.lost)
        for f in s.synth.ecuaciones:                        # lo que se manda a «Tabla de verdad» es la misma función
            if len(s.synth.variables[f]) <= 6:
                values = T.read(L.as_table(s.synth, f)).outs[0][1]
                from academic_core.domain.digital.boolean.expr import evaluate
                for k, v in enumerate(values):
                    env = {x: k >> (len(s.synth.variables[f]) - 1 - i) & 1 for i, x in enumerate(s.synth.variables[f])}
                    assert v == "X" or int(v) == evaluate(s.synth.ecuaciones[f], env)


def test_the_drawing_comes_back_as_the_same_machine():
    m = L.detector("101", True, "moore")
    s = L.study(m, True, "gray", "JK", "indiferente")
    back, bits = L.from_design(L.draw(s.synth))
    assert set(bits) == set(s.synth.bits) and back.salidas == ("Y",)
    for word in product("01", repeat=7):
        assert _outs(back, word) == _outs(m, word)
    from academic_core.application.logic_drawing import from_text
    with pytest.raises(ValidationError, match="biestables"):
        L.from_design(from_text("Y = A·B"))


def test_the_steps_of_the_reduction_are_true():
    m = dict(L.EXAMPLES)["Con estados de sobra"]()
    s = L.study(m, True, "binario", "D", "indiferente")
    out = L.splits(m, s.small)
    assert out[0]["groups"] == "{A, B, C, D, G}  {E, F}" and out[-1]["groups"] == "{A}  {B}  {C}  {D, G}  {E, F}"
    assert out[2]["why"] == ["D y G se separan de A: con X = 0 van a A y a B, que ya estaban en grupos distintos."]
    assert len(s.used.estados) == 5 and len(L.study(m, False, "binario", "D", "indiferente").used.estados) == 7


def test_what_a_flip_flop_needs():
    s = L.study(L.counter("0 1 2 3"), False, "own", "JK", "indiferente").synth
    assert L.explain(s, 1) == ["Q1 pasa de 0 a 1: J1 = 1 y K1 da igual.", "Q0 pasa de 1 a 0: J0 da igual y K0 = 1."] and L.explain(s, 99) == []
    assert {f: L.said(e) for f, e in s.ecuaciones.items() if f not in s.bits} == {"J1": "Q0", "K1": "Q0", "J0": "1", "K0": "1"} and L.cost(s)[0] == 2


def test_the_tour_goes_through_every_arrow():
    for name, make in L.EXAMPLES:
        m = make()
        seq = L.tour(m)
        used = {(p.estado, p.entrada) for p in F.simular(m, seq)[0]}
        assert used == {(e, c) for e in F.alcanzables(m) for c in range(m.n_comb)}, name
        assert L.steps(m, L.written(m, seq)) == seq


def test_waves_and_picture():
    m = L.detector("11", True, "moore")
    w = L.waves(m, [1, 1, 0], {"S0": "00", "S1": "01", "S2": "10"}, ("Q1", "Q0"))
    rows = {r["name"]: r["runs"] for r in w["rows"]}
    assert rows["Estado"] == [[0, 1, "S0"], [1, 2, "S1"], [2, 3, "S2"]] and rows["Y"] == [[0, 2, "0"], [2, 3, "1"]] and rows["Q1"] == [[0, 2, "0"], [2, 3, "1"]] and rows["X"] == [[0, 2, "1"], [2, 3, "0"]]
    p = L.picture(m, {"S1": (0.1, 0.2)})
    assert [n["start"] for n in p["nodes"]] == [True, False, False] and (p["nodes"][1]["x"], p["nodes"][1]["y"]) == (0.1, 0.2)
    assert {(a["from"], a["to"]): a["labels"] for a in p["arrows"]} == {("S0", "S0"): ["0"], ("S0", "S1"): ["1"], ("S1", "S0"): ["0"], ("S1", "S2"): ["1"], ("S2", "S0"): ["0"], ("S2", "S2"): ["1"]}


# -- la tabla que se escribe
def test_a_half_written_table_says_what_is_missing():
    s = L.sheet(L.detector("11", True, "moore"))
    assert L.read(s.text()).siguiente == s.machine().siguiente
    s.rows[1][1][0] = ""
    with pytest.raises(ValidationError, match="Falta a dónde va S1 con X = 0"):
        s.machine()
    s.rows[1][1][0] = "S9"
    with pytest.raises(ValidationError, match="S1 va a «S9» con X = 0"):
        s.machine()
    s.rows[1][1][0], s.rows[2][2][0] = "S0", "2"
    with pytest.raises(ValidationError, match="La salida de S2"):
        s.machine()
    s = L.sheet(L.detector("11", True, "moore"))
    s.kind = "mealy"
    s.inputs = ["X", "W"]
    s.fit()
    assert s.rows[0][1:] == [["S0", "S0", "S1", "S1"], ["0"] * 4] and s.machine().tipo == "mealy"


# -- a mano
@pytest.mark.parametrize("kind", [k for k, _t in L.TASKS])
def test_exercises(kind):
    for seed in range(12):
        t = L.task(kind, seed)
        assert t == L.task(kind, seed)
        assert L.judge(L.solution(t), t.machine, kind == "reduce")["good"]
        if kind == "reduce":
            v = L.judge(t.given, t.machine, True)
            assert not v["good"] and "sobran" in v["said"]
        if kind == "detector":
            p = t.text.split("secuencia ")[1].split(",")[0]
            out = _outs(t.machine, p + "0")
            assert "1" in out and out.index("1") == len(p) - (t.machine.tipo == "mealy")


def test_marking():
    m = L.detector("101", True, "moore")
    ok = "a | a b | 0\nb | c b | 0\nc | a d | 0\nd | c b | 1"
    assert L.judge(ok, m)["good"]                           # con otros nombres y sin cabeceras
    bad = L.judge(ok.replace("d | c b", "d | a b"), m)      # sin solapamiento: falla con 10101
    assert not bad["good"] and "1, 0, 1, 0, 1" in bad["said"] and bad["path"][-1][3] == "0" and bad["path"][-1][5] == "1"
    assert "La tuya es de tipo Mealy" in _refused("a | a a | 0 0", m)
    assert "tienen que ser X" in _refused("entradas: W\na | a a | 0", m)
    assert "no es una entrada" in _refused("D0 = W\nY = Q0", m)
    assert "Escribe" in _refused("  ", m)
    late = L.judge("D1 = Q0\nD0 = Q1'", L.counter("1 3 2 0"))
    assert not late["good"] and "arranca en 01" in late["said"]


def _refused(text, m) -> str:
    with pytest.raises((ValidationError, ValueError)) as e:
        L.judge(text, m)
    return L.failure(e.value)
