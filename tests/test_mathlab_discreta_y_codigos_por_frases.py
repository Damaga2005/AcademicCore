# SPDX-License-Identifier: MIT
"""Conjuntos, coste de algoritmos, sucesiones, cifrados y códigos escritos como frase; los cálculos, contra otra cuenta hecha aquí."""

from __future__ import annotations

import itertools
import math
import random

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import complejidad_asintotica, expresiones_de_conjuntos, optimizacion_discreta, polinomios_gfp, progresiones
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def rows(text: str) -> dict[str, str]:
    g = detect(text)[0]
    r = solve(g.op, g.entry)
    assert r.seal["id"] != "bad", text
    return {x["label"] or f"fila {i}": x["text"] for i, x in enumerate(r.rows)}


@pytest.mark.parametrize("text, expected", [
    ("A={1,2,3}, B={3,4}, calcula A∩B", "{3}"),
    ("A = {1,2,3} y B = {3,4,5}. Calcula A ∪ B, A - B", "{1, 2, 3, 4, 5}"),
    ("diferencia simétrica de {1,2,3} y {3,4}", "{1, 2, 4}"),
    ("U={1,2,3,4,5}, A={1,2}, B={2,3}: calcula (A ∪ B)'", "{4, 5}"),
    ("producto cartesiano de {1,2} y {a,b}", "{(1, a), (1, b), (2, a), (2, b)}"),
    ("partes de {1,2}", "∅, {1}, {2}, {1, 2}"),
    ("T(n)=2T(n/2)+n", "caso 2: Θ(n·log n)"),
    ("T(n)=2T(n/2)+n log n", "caso 2: Θ(n·log²n)"),
    ("T(n)=8T(n/2)+n^2", "caso 1: Θ(n^3)"),
    ("T(n) = T(n/2) + 1", "caso 2: Θ(log n)"),
    ("ordena por crecimiento n^2, n!, 2^n, n^n, ln(n)", "ln(n) ≺ n^2 ≺ 2^n ≺ n! ≺ n^n"),
    ("factoriza x^2+1 en Z_5", "(x + 2)(x + 3)"),
    ("¿es irreducible x^3+x+1 en Z2?", "irreducible"),
    ("cifra HOLA con César 3", "KROD"),
    ("descifra KROD con César 3", "HOLA"),
    ("descifra ZCWS con vigenere clave SOL", "HOLA"),
    ("cambio de 6 con monedas de 1, 3 y 4", "3 + 3"),
    ("RSA con p=61, q=53, e=17, mensaje 65", "2790"),
    ("código CRC de 1101 con generador 1011", "1101001"),
    ("distancia de Hamming entre 10110 y 11100", "2"),
    ("¿es tautología p o no p?", "una tautología: siempre verdadera"),
    ("¿qué número sigue: 2, 6, 12, 20, 30?", "42"),
    ("término general de 1/2, 2/3, 3/4, 4/5", "aₙ = n/(n + 1)"),
])
def test_phrases_are_understood(text, expected):
    got = rows(text)
    assert any(v == expected or v.endswith("= " + expected) for v in got.values()), got


def test_sets_without_brackets_are_not_guessed():
    g = detect("A={1,2}, B={2,3}, C={3,4}, A ∪ B ∩ C")[0]
    with pytest.raises(AcademicCoreError, match="paréntesis"):
        expresiones_de_conjuntos.calcula(g.entry["cuentas"], g.entry["conjuntos"])
    with pytest.raises(AcademicCoreError, match="universal"):
        expresiones_de_conjuntos.calcula(["A'"], {"A": "{1}"})
    for malo in ("A ∪", "(A ∪ A", "A A", "A ∪ Z"):
        with pytest.raises(AcademicCoreError):
            expresiones_de_conjuntos.calcula([malo], {"A": "{1}"})


def test_de_morgan_on_random_sets():
    rnd = random.Random(3)
    for _ in range(40):
        u = set(range(8))
        a, b = ({x for x in u if rnd.random() < 0.5} for _ in "ab")
        r = expresiones_de_conjuntos.calcula(["(A ∪ B)'", "A' ∩ B'", "A △ B", "(A \\ B) ∪ (B \\ A)"], {"A": list(a), "B": list(b)}, list(u))
        v = list(r.values())
        assert v[0] == v[1] == expresiones_de_conjuntos.escribe(u - a - b) and v[2] == v[3] == expresiones_de_conjuntos.escribe(a ^ b)


def test_coins_against_every_combination():
    rnd = random.Random(5)
    for _ in range(60):
        coins = rnd.sample(range(1, 10), rnd.randint(1, 3))
        n = rnd.randint(0, 20)
        best = next((k for k in range(n + 1) if any(sum(c) == n for c in itertools.combinations_with_replacement(coins, k))), None)
        r = optimizacion_discreta.cambio_monedas(n, coins)
        assert r["optimo_pd"] == best
        assert r["monedas"] is None or (sum(r["monedas"]) == n and len(r["monedas"]) == best and set(r["monedas"]) <= set(coins))


def test_factors_modulo_p_multiply_back_and_have_no_smaller_ones():
    rnd = random.Random(9)
    for _ in range(40):
        p = rnd.choice([2, 3, 5])
        c = [rnd.randrange(p) for _ in range(rnd.randint(1, 5))] + [rnd.randrange(1, p)]
        r = polinomios_gfp.poli_gfp(c, p)
        lider, fs = r["factores"]
        for x in range(p):                                  # como funciones en todo el cuerpo, y con los grados cuadrando
            v = lider
            for g, k in fs.items():
                v = v * pow(sum(a * x**i for i, a in enumerate(g)), k) % p
            assert v == sum(a * x**i for i, a in enumerate(c)) % p
        assert sum((len(g) - 1) * k for g, k in fs.items()) == len(c) - 1
        assert all(polinomios_gfp.poli_gfp(list(g), p)["irreducible"] for g in fs)


@pytest.mark.parametrize("small, big", [("2^n", "n!"), ("n!", "n^n"), ("n^2*2^n", "3^n"), ("2^n", "exp(n)"), ("n^100", "2^n"), ("n^19", "n^20"), ("2^n", "n*2^n"), ("2^n", "2^(2*n)"), ("n^20", "exp(sqrt(n))"), ("n!", "2^(n^2)")])
def test_fast_growing_costs(small, big):
    assert complejidad_asintotica.compara_crecimiento(small, big)["clase"] == "o"
    assert complejidad_asintotica.compara_crecimiento(big, small)["clase"] == "ω"
    x = 3000.0 if "sqrt" not in big else 1e8                # ln f < ln g de verdad, bastante lejos
    ln = {"2^n": x * math.log(2), "n!": math.lgamma(x + 1), "n^n": x * math.log(x), "n^2*2^n": 2 * math.log(x) + x * math.log(2), "3^n": x * math.log(3), "exp(n)": x, "n^100": 100 * math.log(x),
          "n^19": 19 * math.log(x), "n^20": 20 * math.log(x), "n*2^n": math.log(x) + x * math.log(2), "2^(2*n)": 2 * x * math.log(2), "exp(sqrt(n))": math.sqrt(x), "2^(n^2)": x * x * math.log(2)}
    assert ln[small] < ln[big]


def test_constant_factors_do_not_count():
    assert complejidad_asintotica.compara_crecimiento("2^n", "5*2^n")["clase"] == "Θ"


@pytest.mark.parametrize("terms, nxt", [
    (["1/2", "2/3", "3/4", "4/5"], "5/6"), ([-1, "1/2", "-1/3", "1/4"], "-1/5"), (["1", "1/4", "1/9", "1/16"], "1/25"), ([1, -2, 3, -4], "5"),
    (["1/2", "3/4", "5/8", "7/16"], "9/32"), ([1, 1, 2, 3, 5, 8], "13"), ([2, 1, 3, 4, 7, 11], "18"),
])
def test_laws_of_a_list(terms, nxt):
    assert progresiones.termino_general(terms, Trace())["El siguiente"] == nxt


def test_a_list_without_a_law_is_refused():
    for terms in ([2, 3, 5, 7, 11, 13, 17], ["1/2", "3/7", "2/9", "8/5"], [1, 1, 2, 3, 5]):
        with pytest.raises(AcademicCoreError):
            progresiones.termino_general(terms, Trace())


def test_a_wrong_bit_is_counted_from_one():
    H = [[1, 1, 0, 1, 1, 0, 0], [1, 0, 1, 1, 0, 1, 0], [0, 1, 1, 1, 0, 0, 1]]
    good = next(w for w in itertools.product((0, 1), repeat=7) if any(w) and all(sum(a * b for a, b in zip(f, w)) % 2 == 0 for f in H))
    for i in range(7):
        bad = [b ^ (j == i) for j, b in enumerate(good)]
        r = {x["label"]: x["text"] for x in solve("codigos", {"calculo": "sindrome", "H": H, "r": bad}).rows}
        assert r["Bit equivocado"].startswith(f"el {i + 1}.º") and r["Palabra corregida"] == "".join(map(str, good))


def test_spaces_and_commas_stay_where_they_were():
    assert rows("cifra «Hola, mundo» con César 3") == {"fila 0": "KROD, PXQGR"}


def _group(**e) -> dict[str, str]:
    return {x["label"]: x["text"] for x in solve("grupos", e).rows}


def test_a_cyclic_group_lists_every_generator():
    assert _group(tipo="ciclico_aditivo", n=12, calculo="generadores")["Generadores"] == "1, 5, 7, 11"
    assert _group(tipo="producto_ciclico", modulos=[2, 3], calculo="generadores")["Generadores"] == "(1, 1); (1, 2)"
    assert "Generadores" not in _group(tipo="ciclico_multiplicativo", n=8, calculo="generadores")


@pytest.mark.parametrize("given", ["(1 2 3)", [2, 3, 1, 4], [1, 2, 0, 3]])
def test_a_permutation_can_be_written_three_ways(given):
    r = _group(tipo="simetrico", n=4, calculo="ciclos", elemento=given)
    assert r["Ciclos"] == "(1 2 3)" and r["Signo"] == "1"


def test_cycles_are_composed_from_right_to_left():
    # (1 2)(2 3): el 1 va al 2; el 2 va al 3 y ahí se queda; el 3 va al 2 y de ahí al 1
    assert _group(tipo="simetrico", n=3, calculo="ciclos", elemento="(1 2)(2 3)")["Ciclos"] == "(1 2 3)"
    with pytest.raises(AcademicCoreError):
        solve("grupos", {"tipo": "simetrico", "n": 3, "calculo": "ciclos", "elemento": "(1 4)"})
