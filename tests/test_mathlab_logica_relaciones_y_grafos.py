# SPDX-License-Identifier: MIT
"""Formas normales, negaciones, relaciones, grafos eulerianos y cuentas en otra base, contra la definición aplicada a mano sobre todos los casos pequeños."""

from __future__ import annotations

import itertools
import random
import re

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import cuentas_en_otra_base, formas_normales_logica, recorridos_de_grafos, relaciones_binarias
from academic_core.domain.circuits.mathlab.grafos import grafo
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _value(text: str, env: dict[str, bool]) -> bool:
    """Lo escrito con ¬ ∧ ∨, leído por Python y no por el motor."""
    out = re.sub(r"[pqrs]", lambda m: str(env[m[0]]), text).replace("¬", " not ").replace("∧", " and ").replace("∨", " or ")
    return eval(out, {"__builtins__": {}})  # noqa: S307 - solo letras y signos nuestros


def _formula(rng: random.Random, deep: int) -> tuple[str, object]:
    if deep == 0 or rng.random() < 0.15:
        v = rng.choice("pqrs")
        return v, lambda env: env[v]
    kind = rng.choice(["no", "y", "o", "->", "<->"])
    a, fa = _formula(rng, deep - 1)
    if kind == "no":
        return f"no ({a})", lambda env: not fa(env)
    b, fb = _formula(rng, deep - 1)
    f = {"y": lambda env: fa(env) and fb(env), "o": lambda env: fa(env) or fb(env), "->": lambda env: (not fa(env)) or fb(env), "<->": lambda env: fa(env) == fb(env)}[kind]
    return f"({a}) {kind} ({b})", f


def test_normal_forms_and_negations_mean_the_same():
    rng = random.Random(5)
    for _ in range(300):
        text, f = _formula(rng, 3)
        cases = [dict(zip("pqrs", c)) for c in itertools.product([True, False], repeat=4)]
        for kind, out, inn in (("conjuntiva", "∧", "∨"), ("disyuntiva", "∨", "∧")):
            got = formas_normales_logica.forma_normal(text, kind, Trace())[f"Forma normal {kind}"]
            if got.startswith("siempre"):
                assert {f(c) for c in cases} == {got == "siempre verdadera"}, text
                continue
            assert [_value(got, c) for c in cases] == [f(c) for c in cases], (text, got)
            groups = re.findall(r"\(([^()]*)\)", got)
            assert out not in " ".join(groups) and (not groups or inn not in re.sub(r"\([^()]*\)", "", got)), got
        no = formas_normales_logica.negar(text, Trace())
        assert [_value(no, c) for c in cases] == [not f(c) for c in cases], (text, no)


@pytest.mark.parametrize("claim", ["x < y", "x + y = 0", "x = y o x > 1", "x < 1 y y > 0", "x > 0 -> x + y > 1", "(x > 0 o y > 0) y x = y", "x = 1 -> (y = 0 o y = 2)"])
@pytest.mark.parametrize("chain", ["∀x", "∃x", "∀x ∃y", "∃x ∀y", "∀x ∀y", "∃x ∃y"])
def test_a_negated_phrase_is_true_exactly_when_the_phrase_is_false(chain, claim):
    if "y" not in chain:
        chain += " ∀y"
    names = re.findall(r"([∀∃])(\w)", chain)

    def true(names, text, env):
        if not names:
            py = re.sub(r"\((.*?)\) -> \((.*?)\)$|^(.*?) -> (.*)$", lambda m: f"(not ({m[1] or m[3]})) or ({m[2] or m[4]})", text)
            py = re.sub(r"(?<=[\d)xy]) y (?=[(xy\d])", " and ", py)
            py = re.sub(r" o ", " or ", py).replace("∧", " and ").replace("∨", " or ").replace("≠", "!=").replace("≤", "<=").replace("≥", ">=")
            return bool(eval(re.sub(r"(?<![<>!=])=(?!=)", "==", py), {"__builtins__": {}}, env))  # noqa: S307
        (q, v), *rest = names
        return (all if q == "∀" else any)(true(rest, text, env | {v: k}) for k in (-1, 0, 1, 2))
    got = formas_normales_logica.niega_cuantificadores([list(n) for n in names], claim, Trace())["Negación"]
    head, _, body = got.partition(": ")
    assert true(re.findall(r"([∀∃])(\w)", head), body, {}) != true(names, claim, {}), got


def test_every_relation_on_three_elements():
    every = list(itertools.product("abc", repeat=2))
    equivalences = 0
    for k in range(1, 512):
        R = {p for i, p in enumerate(every) if k >> i & 1}
        got = relaciones_binarias.estudia([list(p) for p in R], ["a", "b", "c"], Trace())
        ref, sym = all((a, a) in R for a in "abc"), all((b, a) in R for a, b in R)
        anti, tra = all(a == b or (b, a) not in R for a, b in R), all((a, d) in R for a, b in R for c, d in R if b == c)
        assert [got[n] == "sí" for n in ("Reflexiva", "Simétrica", "Antisimétrica", "Transitiva")] == [ref, sym, anti, tra]
        assert ("equivalencia" in got["Es"] and "ni de" not in got["Es"]) == (ref and sym and tra)
        equivalences += ref and sym and tra
    assert equivalences == 5                                 # el número de Bell B₃


def _trail(edges: list[tuple[str, str]], closed: bool) -> bool:
    """¿Hay un recorrido que gasta todas las aristas? Probándolos todos."""
    def go(at, left, start):
        if not left:
            return not closed or at == start
        return any(go(b if a == at else a, left[:i] + left[i + 1:], start) for i, (a, b) in enumerate(left) if at in (a, b))
    return any(go(n, edges, n) for n in {x for e in edges for x in e})


def test_every_graph_on_four_points_and_a_few_with_five():
    rng = random.Random(3)
    some = [[e for i, e in enumerate(itertools.combinations("abcd", 2)) if k >> i & 1] for k in range(1, 64)]
    some += [rng.sample(list(itertools.combinations("abcde", 2)), rng.randint(4, 8)) for _ in range(40)]
    for edges in some:
        G = grafo([list(e) for e in edges])
        got = recorridos_de_grafos.euler(G, Trace())
        assert got["Euleriano"].startswith("sí") == _trail(edges, True) and ("Camino" in got) == (not _trail(edges, True) and _trail(edges, False)), edges
        points = sorted({x for e in edges for x in e})
        two = any(all((a in s) != (b in s) for a, b in edges) for n in range(len(points)) for s in map(set, itertools.combinations(points, n)))
        assert (recorridos_de_grafos.dos_colores(G, Trace())["Bipartito"] == "sí") == two, edges


def _in(n: int, base: int) -> str:
    out = ""
    while n:
        n, c = divmod(n, base)
        out = "0123456789ABCDEF"[c] + out
    return out or "0"


def test_sums_by_hand_in_other_bases():
    rng = random.Random(8)
    for _ in range(400):
        base, a, b = rng.choice([2, 3, 8, 16]), rng.randint(0, 5000), rng.randint(0, 300)
        x, y = _in(a, base), _in(b, base)
        assert cuentas_en_otra_base.cuenta(x, "+", y, base, Trace())["Suma"] == _in(a + b, base)
        assert cuentas_en_otra_base.cuenta(x, "-", y, base, Trace())["Resta"] == ("-" if a < b else "") + _in(abs(a - b), base)
        assert cuentas_en_otra_base.cuenta(x, "*", y, base, Trace())["Producto"] == _in(a * b, base)
        if b:
            got = cuentas_en_otra_base.cuenta(x, "/", y, base, Trace())
            assert (got["Cociente"], got["Resto"]) == (_in(a // b, base), _in(a % b, base))
    for bad in (("12", "+", "1", 2), ("1", "/", "0", 2), ("1", "+", "1", 40), ("", "+", "1", 2)):
        with pytest.raises(ValidationError):
            cuentas_en_otra_base.cuenta(*bad, Trace())


ASKED = {
    "¿son equivalentes p->q y no p o q?": "equivalentes",
    "¿son equivalentes no (p y q) y no p o no q?": "equivalentes",
    "¿son equivalentes p->q y q->p?": "NO equivalentes",
    "forma normal conjuntiva de p -> (q y r)": "(¬p ∨ q) ∧ (¬p ∨ r)",
    "forma normal disyuntiva de no (p -> q)": "p ∧ ¬q",
    "niega p -> q": "p ∧ ¬q",
    "negación de (p y q) o r": "(¬p ∨ ¬q) ∧ ¬r",
    "niega para todo x existe y tal que x<y": "∃x ∀y: x ≥ y",
    "¬(∀x ∃y: x+y=0)": "∃x ∀y: x+y ≠ 0",
    "¿es de equivalencia {(1,1),(2,2),(1,2),(2,1)} en {1,2}?": "una relación de equivalencia",
    "¿es de orden {(1,1),(2,2),(3,3),(1,2),(1,3),(2,3)}?": "una relación de orden total",
    "relación R={(1,2),(2,3)} en {1,2,3}: ¿es transitiva?": "no: están (1, 2) y (2, 3) y falta (1, 3)",
    "grafo con aristas ab, bc, ca: ¿es euleriano?": "sí: se recorren todas las aristas y se vuelve al principio",
    "camino más corto de A a D con AB=1, BC=2, CD=3, AD=10": "A → B → C → D",
    "Dijkstra desde A con AB=4, AC=2, CB=1, BD=5": "B: 3 (A → C → B)",
    "árbol de expansión mínima de AB=1, BC=2, CA=3": "A–B (1), B–C (2)",
    "¿es bipartito el grafo ab, bc, cd, da?": "sí",
    "entropía de 0.5, 0.25, 0.25": "H = 1,5 bits",
    "entropía de una moneda con probabilidad 0.9": "H = 0,468996 bits",
    "capacidad de un canal con ancho de banda 3000 Hz y SNR 30 dB": "C = 29901,7 bits/s",
    "capacidad de un canal con ancho de banda 3 kHz y SNR 1000": "C = 29901,7 bits/s",
    "suma en binario 1011 + 110": "10001",
    "FF + 1A en hexadecimal": "119",
    "divide en binario 11011 entre 101": "101",
    "último dígito de 7^2023": "7^2023 ≡ 3 (mod 10)",
    "teorema chino del resto x=2 mod 3, x=3 mod 5": "x ≡ 8 (mod 15)",
    "recurrencia a_n = 3a_(n-1) - 2a_(n-2), a0=0, a1=1": "2^n - 1",
    "coeficiente de correlación entre x: 1,2,3 e y: 2,4,7": "0,9933992678",
    "probabilidad de al menos un 6 en 4 tiradas": "671/1296",
    "chi cuadrado observados 10,20,30 esperados 20,20,20": "bondad de ajuste χ²",
    "percentil 25 de 1,2,3,4,5": "2",
}


@pytest.mark.parametrize("text, answer", ASKED.items())
def test_the_question_as_written(text, answer):
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.rows[0]["text"] == answer and r.seal["id"] == "ok"


@pytest.mark.parametrize("text", ["entropía de 0.5, 0.2", "camino más corto de A a Z con AB=1, BC=2", "¿es de equivalencia {1,2}?", "suma en binario 12 + 3"])
def test_what_makes_no_sense_gets_no_answer(text):
    for g in detect(text)[:1]:
        with pytest.raises(Exception, match=r"BAD_INPUT|PARSE|UNSUPPORTED"):
            solve(g.op, g.entry)


def test_every_field_of_the_examples_has_a_name():
    import json
    from importlib.resources import files

    from academic_core.application import math_entry

    examples = json.loads((files("academic_core") / "resources" / "math_examples.json").read_text(encoding="utf-8"))
    raw = [(op, k) for op in ("discreta", "grafo", "modular", "informacion", "aproximar") for _name, e in examples[op] if isinstance(e, dict) for k, v in e.items() if k != "calculo" and len(k) > 2 and math_entry.label(k, v, op) == k]
    assert not raw
    assert math_entry.label("origen", "A", "grafo") == "Desde el punto" and math_entry.label("sistema", [1, 5], "discreta") == "Monedas que hay"


@pytest.mark.parametrize("text", ["distancia entre los puntos (1,2,2) y (0,0,0)", "distancia entre (1,2) y (4,6)", "distancia de (1,2) a (3,4)"])
def test_points_are_not_a_graph(text):
    assert all(g.op != "grafo" for g in detect(text))
