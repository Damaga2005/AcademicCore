# SPDX-License-Identifier: MIT
"""UI-11, «Tabla de verdad → circuito». Lo que da el motor se contrasta aquí con cuentas que no pasan por él: las expresiones se
evalúan con Python, la mínima se busca por fuerza bruta y el circuito se lee de su propio dibujo."""

from __future__ import annotations

import random
import re
from itertools import combinations, product

import pytest

from academic_core.application import logic_hand as H
from academic_core.application import logic_rails as R
from academic_core.application import logic_table as T
from academic_core.errors import AcademicCoreError, ValidationError


def by_python(text: str, names, m: int) -> int:
    """Una suma de productos o un producto de sumas con letras sueltas, sin usar el intérprete del motor."""
    env = {v: m >> (len(names) - 1 - k) & 1 for k, v in enumerate(names)}
    code = re.sub(r"([A-Za-z]\w*?)(')?(?=[A-Z\s()'·+]|$)", lambda x: f"({1 - env[x[1]] if x[2] else env[x[1]]})", text.replace(" ", ""))
    code = re.sub(r"\)(?=\()", ")&", code).replace("·", "&").replace("+", "|")
    return eval(code)  # noqa: S307 - texto construido aquí


def tables(count: int, sizes, seed: int):
    rng = random.Random(seed)
    for _ in range(count):
        n = rng.choice(sizes)
        yield T.Table(tuple("ABCDE"[:n]), (("F", "".join(rng.choice("0011X") for _ in range(1 << n))),))


def fits(values: str, given) -> bool:
    return all(v == "X" or int(v) == g for v, g in zip(values, given, strict=True))


def least(n: int, values: str, one: str) -> int:
    """Letras de la mejor cobertura, probando todas las combinaciones de cubos (3 entradas como mucho)."""
    other = {"1": "0", "0": "1"}[one]
    cubes = []
    for pattern in product("01-", repeat=n):
        cells = {m for m in range(1 << n) if all(p in ("-", b) for p, b in zip(pattern, f"{m:0{n}b}", strict=True))}
        if not any(values[c] == other for c in cells) and any(values[c] == one for c in cells):
            cubes.append((cells, n - pattern.count("-")))
    want = {m for m, v in enumerate(values) if v == one}
    if not want:
        return 0
    return min(sum(c[1] for c in pick) for k in range(1, 5) for pick in combinations(cubes, k) if want <= set().union(*(c[0] for c in pick)))


def test_reading_every_way_of_writing_a_function():
    assert T.read("A'B + AB'C + ABC").outs == (("F", "00110101"),)
    assert T.read("Y = A ^ B").outs == (("Y", "0110"),)
    assert T.read("F(B,A) = A").outs == (("F", "0101"),)                      # el orden lo pone la cabecera
    assert T.read("Σm(1,2)+d(3)").outs == (("F", "011X"),)
    assert T.read("0 1 1 -").outs == (("F", "011X"),)
    assert T.read("ΠM(0)").names == ("A",)
    full = T.read("S = A ⊕ B ⊕ C; Cs = A·B + A·C + B·C")
    assert full.names == ("A", "B", "C") and full.outs == (("S", "01101001"), ("Cs", "00010111"))
    assert T.read("x10 + x2").names == ("x2", "x10")
    assert T.read("G = A·B\nH = C").outs[1] == ("H", "01010101")


@pytest.mark.parametrize(("text", "said"), [("", "Escribe"), ("01011", "5 valores"), ("A = B; B = C", "ya es el nombre"), ("F(A,B)=A; G(A,C)=C", "mismas entradas"),
                                            ("Σm(9); A+B", "necesita 4"), ("a+b+c+d+e+f+g+h+i", "9 entradas"), (";".join(f"F{i} = A" for i in range(9)), "9 salidas")])
def test_what_cannot_be_read_says_why(text, said):
    with pytest.raises(ValidationError, match=re.escape(said)):
        T.read(text)


def test_writing_a_table_and_reading_it_back():
    for t in tables(40, (2, 3, 4), 5):
        assert T.read(T.written(t)).outs == t.outs


def test_a_row_goes_round_and_drops_the_expression():
    t = T.read("A·B")
    seen = []
    for _ in range(3):
        t = T.flip(t, 0)
        seen.append(t.outs[0][1][0])
    assert seen == ["1", "X", "0"] and t.texts == ("",)


def test_minimal_forms_against_brute_force():
    done = 0
    for t in tables(60, (2, 3), 11):
        values = t.outs[0][1]
        s = T.study(t)
        for kind, one in (("sop", "1"), ("pos", "0")):
            f = s.forms[kind]
            if s.constant:
                assert f.answers[0].literals == 0
                continue
            assert f.answers[0].literals == least(len(t.names), values, one), (values, kind)
            for a in f.answers:
                assert fits(values, [by_python(a.text, t.names, m) for m in range(len(values))]), (values, a.text)
                done += 1
    assert done > 90


def test_known_functions():
    say = lambda text: T.study(T.read(text)).known  # noqa: E731
    assert say("A ⊕ B ⊕ C").startswith("la XOR") and say("AB+AC+BC").startswith("la mayoría")
    assert say("A·S' + B·S") == "un multiplexor 2 a 1: si S = 0 sale A, si S = 1 sale B"
    assert "si A = 0 sale C, si A = 1 sale B" in say("A·B + A'·C")
    assert say("(A·B)'").startswith("la NAND") and say("A'").endswith("negada")
    assert "AB es mayor que CD" in say("F(A,B,C,D) = Σm(4,8,9,12,13,14)")
    assert "4 a 1 con selección A, B" in say("F(A,B,C,D,E,G) = A'B'C + A'BD + AB'E + ABG")
    assert say("A'B'C + AD") == ""
    s = T.study(T.read("Σm(0,2,5,7,8,10,13,15)"))
    assert s.idle == ("A", "C") and s.known.startswith("la XNOR de B y D")


def test_inputs_that_are_not_needed_really_are_not():
    """Sin las que se quitan se puede rellenar la tabla sin contradecirla."""
    some = 0
    for t in tables(400, (2, 3), 3):
        names, values = T.needed(t.names, t.outs[0][1])
        some += len(names) < len(t.names)
        for m, v in enumerate(t.outs[0][1]):
            bits = dict(zip(t.names, f"{m:0{len(t.names)}b}", strict=True))
            kept = values[int("".join(bits[x] for x in names), 2)]
            assert v == "X" or kept in (v, "X") and kept != "X"
    assert some > 40


def test_groups_on_the_map_cover_their_cells_and_only_them():
    for t in tables(80, (2, 3, 4, 5), 8):
        s = T.study(t)
        if s.constant:
            continue
        grid = s.maps["maps"]
        for a in s.forms["sop"].answers[:3]:
            for g, drawn in zip(a.groups, T.outline(t.names, a.groups), strict=True):
                cells = [grid[p["map"]]["cells"][r][c] for p in drawn for r in range(p["row"], p["row"] + p["rows"]) for c in range(p["col"], p["col"] + p["cols"])]
                assert sorted(cells) == list(g.cells)
        rows, cols = s.maps["rows"], s.maps["cols"]
        assert all(sum(a != b for a, b in zip(x, y, strict=True)) == 1 for axis in (rows, cols) for x, y in zip(axis, axis[1:], strict=False))


def test_overlapping_groups_are_drawn_one_inside_another():
    s = T.study(T.read("AB+AC+BC"))
    a = s.forms["sop"].answers[0]
    assert len({o[0]["depth"] for o in T.outline(s.table.names, a.groups)}) == 3


def test_glitches_are_the_neighbours_no_group_joins():
    """Por definición: dos unos vecinos que ningún término cubre a la vez."""
    for t in tables(60, (3, 4), 21):
        s = T.study(t)
        if s.constant:
            continue
        f = s.forms["sop"]
        n = len(t.names)
        for a, found, cure in zip(f.answers, f.glitches, f.cures, strict=True):
            covered = [set(g.cells) for g in a.groups]
            on = set().union(*covered)
            want = {(m, m | 1 << k) for m in on for k in range(n) if not m >> k & 1 and m | 1 << k in on and not any({m, m | 1 << k} <= c for c in covered)}
            assert {tuple(sorted(g.rows)) for g in found} == want
            safe = covered + [set(g.cells) for g in cure]
            assert not cure or all(any({x, y} <= c for c in safe) for x, y in want)


# -- el circuito, leído de su dibujo
def _on(p, a, b) -> bool:
    return min(a[0], b[0]) - 1e-6 <= p[0] <= max(a[0], b[0]) + 1e-6 and min(a[1], b[1]) - 1e-6 <= p[1] <= max(a[1], b[1]) + 1e-6


def from_drawing(d: R.Drawing, names, row: int) -> int:
    """Qué sale, siguiendo los cables como quien mira la figura: se tocan si un extremo cae en otro cable o hay un punto."""
    wires = [i["points"] for i in d.items if i["kind"] == "wire"]
    dots = [i["points"][0] for i in d.items if i["kind"] == "dot"]
    group = list(range(len(wires)))

    def root(i):
        while group[i] != i:
            i = group[i]
        return i

    def holds(w, p):
        return any(_on(p, a, b) for a, b in zip(w, w[1:], strict=False))

    for spot in dots:
        near = [i for i, w in enumerate(wires) if holds(w, spot)]
        assert len(near) >= 2, "un punto que no une nada"
        for i in near[1:]:
            group[root(i)] = root(near[0])
    for i, w in enumerate(wires):                           # sin punto solo se tocan extremo con extremo
        for j, u in enumerate(wires[:i]):
            if any(p == q for p in (w[0], w[-1]) for q in (u[0], u[-1])):
                group[root(i)] = root(j)
    at = lambda p: next((root(i) for i, w in enumerate(wires) if holds(w, p)), None)  # noqa: E731
    value = {at([i["points"][0][0], 24]): row >> (len(names) - 1 - names.index(i["text"])) & 1 for i in d.items if i["kind"] == "text" and i["text"] in names and i["side"] == "center"}
    gates = []
    for g in (i for i in d.items if i["kind"] == "gate"):
        if g["down"]:
            pins, out = [at([g["x"] + g["w"] / 2, g["y"]])], at([g["x"] + g["w"] / 2, g["y"] + g["h"]])
        else:
            pins = [root(i) for i, w in enumerate(wires) if w[-1][0] == g["x"] and g["y"] < w[-1][1] < g["y"] + g["h"]]
            out = at([g["x"] + g["w"], g["y"] + g["h"] / 2])
        gates.append((g["type"], pins, out))
    for _ in range(len(gates) + 1):
        for kind, pins, out in gates:
            if all(p in value for p in pins):
                v = [value[p] for p in pins]
                value[out] = {"NOT": 1 - v[0], "AND": min(v), "NAND": 1 - min(v), "OR": max(v), "NOR": 1 - max(v)}[kind]
    label = next(i for i in d.items if i["kind"] == "text" and i["side"] == "right")
    return value[at([label["points"][0][0] - 6, label["points"][0][1]])]


@pytest.mark.parametrize("style", [s[0] for s in R.STYLES])
def test_the_drawn_circuit_gives_the_table(style):
    seen = 0
    for t in tables(40, (1, 2, 3, 4), 31):
        s = T.study(t)
        if s.constant:
            continue
        f = s.forms[R.STYLE[style][2]]
        groups = [g.literals for g in (*f.answers[0].groups, *f.cures[0])]
        net = R.wire(t.names, groups, style)
        R.check(net, t.outs[0][1])
        d = R.draw(net, "Sal")
        assert fits(t.outs[0][1], [from_drawing(d, t.names, m) for m in range(len(t.outs[0][1]))])
        allowed = {"nand": {"NAND", "NOT"}, "nor": {"NOR", "NOT"}}.get(style)
        assert not allowed or {g.kind for g in net.gates} <= allowed
        seen += 1
    assert seen > 25


def test_wires_of_different_signals_only_cross():
    """Ningún tramo se monta sobre otro de otra señal: parecerían unidos."""
    for t in tables(40, (3, 4, 5), 77):
        s = T.study(t)
        if s.constant:
            continue
        for style in ("and_or", "nor"):
            a = s.forms[R.STYLE[style][2]].answers[0]
            d = R.draw(R.wire(t.names, [g.literals for g in a.groups], style), "F")
            pieces = [(i["net"], a, b) for i in d.items if i["kind"] == "wire" for a, b in zip(i["points"], i["points"][1:], strict=False)]
            for (n1, a, b), (n2, c, e) in combinations(pieces, 2):
                if n1 == n2:
                    continue
                for k in (0, 1):
                    if a[k] == b[k] == c[k] == e[k]:
                        lo, hi = max(min(a[1 - k], b[1 - k]), min(c[1 - k], e[1 - k])), min(max(a[1 - k], b[1 - k]), max(c[1 - k], e[1 - k]))
                        assert hi - lo <= 1e-6, (n1, n2)


def test_a_wrong_circuit_is_not_drawn():
    with pytest.raises(ValidationError, match="fila 3"):
        R.check(R.wire(("A", "B"), [[("A", False), ("B", True)]], "and_or"), "0011")
    with pytest.raises(ValidationError, match="constante"):
        R.wire(("A",), [[]], "and_or")


def test_transistors():
    """NAND de dos entradas, 4; inversor, 2; AND, los de la NAND y su inversor."""
    two = [[("A", False), ("B", False)]]
    assert R.wire(("A", "B"), two, "and_or").transistors == 6
    assert R.wire(("A", "B"), two, "nand").transistors == 6 and R.wire(("A", "B"), [*two, [("C", False), ("D", False)]], "nand").transistors == 12


# -- a mano
@pytest.mark.parametrize("level", [i for i, _q in H.LEVELS])
def test_exercises_can_be_simplified_and_do_not_repeat(level):
    texts = [H.exercise(level, s) for s in range(25)]
    assert len(set(texts)) > 20 and texts == [H.exercise(level, s) for s in range(25)]
    for x in texts:
        t = T.read(x)
        assert len(t.names) == int(level[0]) and "0" in t.outs[0][1] and ("X" in t.outs[0][1]) == level.endswith("x")


def test_marking_the_hand_work():
    t = T.read("A'B + AB'C + ABC")
    level = lambda text: H.expression_mark(t, text).level  # noqa: E731
    assert [level(x) for x in ("A'B + AC", "AC+BA'", "(A+B)(A'+C)", "F = A'·B + A·C")] == ["ok"] * 4
    assert level("A'B + AC + BC") == "warn" and "se puede con 4" in H.expression_mark(t, "A'B+AC+BC").text
    assert level("A'(B) + A(C + C·B)") == "warn"
    assert "A = 1, B = 0, C = 1 (fila 5)" in H.expression_mark(t, "A'B").text
    assert [level(x) for x in ("A'B + Z", "A +", "Σm(1)")] == ["bad"] * 3
    assert H.sum_mark(t, "7, 5, 3, 2").level == H.sum_mark(t, "F = Σm(2,3,5,7)").level == "ok"
    assert H.sum_mark(t, "2,3,4").text == "Mintérminos: faltan 5, 7 y sobra 4."
    assert H.table_mark(t, ["0", "0", "1", "1", "0", "1", "0", "1"]).level == "ok"
    assert H.table_mark(t, ["1", "", "1", "1", "0", "1", "0", "1"]).text == "6 de 8 filas bien, 1 mal y 1 sin rellenar."
    assert [m.level for m in H.group_marks(t, [[2, 3], [5, 7]])] == ["ok"] * 3
    assert any("sobra" in m.text for m in H.group_marks(t, [[2, 3], [5, 7], [3, 7]]))
    assert H.group_marks(t, [[2, 3, 5]])[0].level == "bad"


def test_dont_cares_accept_anything():
    t = T.read("F(A,B) = Σm(3) + d(1,2)")
    assert H.table_mark(t, ["0", "1", "0", "1"]).level == "ok" and H.sum_mark(t, "3").level == H.sum_mark(t, "1,3").level == H.sum_mark(t, "Σm(3) + d(1,2)").level == "ok"
    assert H.expression_mark(t, "A").level == H.expression_mark(t, "B").level == "ok"


def test_the_algebra_and_the_other_blocks_come_with_it():
    s = T.study(T.read("A'B + AB'C + ABC"))
    assert s.algebra and s.algebra[-1][2] == "A'B + AC"
    for _law, _what, after in s.algebra:
        assert fits("00110101", [by_python(after, "ABC", m) for m in range(8)])
    assert [b[0] for b in s.blocks] == ["mux", "decodificador", "rom", "multinivel"]
    two = T.study(T.read("F = A'B + AC; G = A'B + BC'"))
    assert two.shared["shared"] == ["A'B"] and two.shared["together"][0] < two.shared["apart"][0]


def test_eight_inputs_do_not_break():
    rng = random.Random(1)
    t = T.Table(tuple("ABCDEGHI"), (("F", "".join(rng.choice("000001") for _ in range(256))),))
    s = T.study(t)
    assert s.maps == {} and T.outline(t.names, s.forms["sop"].answers[0].groups) == []
    with pytest.raises(AcademicCoreError):
        T.blank(9)
