# SPDX-License-Identifier: MIT
"""La mayúscula del principio, las tildes y los espacios de más no cambian lo que se pide; mcm y relaciones entre raíces de polinomios."""

from __future__ import annotations

import unicodedata
from fractions import Fraction

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve


def first(text: str):
    g = detect(text)[0]
    return g.op, g.entry


def bare(text: str) -> str:
    return unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", text) if c != "\u0301"))


@pytest.mark.parametrize("text", [
    "combinaciones de 10 sobre 3", "variaciones de 5 sobre 2", "convergencia de n!/n^n", "serie de 1/(n²+n)", "arg(z-i)=π/4", "log2(32)", "int x^2 dx from 0 to 3",
    "tres números consecutivos suman 48", "mínimo común múltiplo de x^2-1 y x^2-2x+1", "mínimo común múltiplo de 12 y 18", "máximo común divisor de 12 y 18",
    "resuelve [2 1;1 3]*X=[3;5]", "clasifica el conjunto x>0, y>0", "para qué valores de a es invertible A=[a 1;1 a]",
])
def test_capital_accents_and_spaces_change_nothing(text):
    want = first(text)
    assert first(text[0].upper() + text[1:]) == want
    assert first(text.replace(" ", "  ")) == want
    assert first(bare(text)) == want


def test_least_common_multiple_is_not_the_divisor():
    for text in ("mínimo común múltiplo de 12 y 18", "minimo comun multiplo de 12 y 18"):
        op, entry = first(text)
        assert solve(op, entry).rows[0]["text"] == "36"
    op, entry = first("mínimo común múltiplo de a^2-b^2 y a^2+ab")
    assert entry["calculo"] == "mcm"


@pytest.mark.parametrize("p, q, want", [
    ("x^2-1", "x^2-2*x+1", lambda x: (x + 1) * (x - 1) ** 2),
    ("2*x", "3*x^2", lambda x: 6 * x**2),
    ("4*x^2-4", "6*x+6", lambda x: 12 * (x**2 - 1)),
    ("x", "x+1", lambda x: x * (x + 1)),
])
def test_polynomial_lcm(p, q, want):
    r = solve("polinomios", {"calculo": "mcm", "p": p, "q": q})
    assert r.seal["id"] == "ok"
    text = r.rows[0]["text"].replace("·", "*").replace("²", "**2").replace("³", "**3").replace("^", "**")
    for x in (2, 5, -3):
        assert eval(text, {"x": Fraction(x)}) == want(x)      # noqa: S307 - la respuesta del motor, en un punto


@pytest.mark.parametrize("p, roots", [("(x-1)*(x-2)*(x-3)", (1, 2, 3)), ("2*(x-1/2)*(x+4)", (Fraction(1, 2), -4)), ("(x-2)^2*(x+1)", (2, 2, -1)), ("x*(x-5)", (0, 5)), ("(x-1)*(x+1)*(x-2)*(x+2)", (1, -1, 2, -2))])
def test_vieta(p, roots):
    r = solve("polinomios", {"calculo": "raices_coeficientes", "p": p})
    got = {x["label"]: Fraction(x["text"].replace("−", "-")) for x in r.rows}
    prod = Fraction(1)
    for x in roots:
        prod *= x
    assert (got["Suma de las raíces"], got["Producto de las raíces"], got["Suma de los cuadrados"]) == (sum(roots), prod, sum(x * x for x in roots))
    assert ("Suma de los inversos" in got) == bool(prod)
    if prod:
        assert got["Suma de los inversos"] == sum(1 / Fraction(x) for x in roots)


def test_dots_at_the_end_of_a_decimal():
    op, entry = first("fracción generatriz de 1,2333...")
    assert solve(op, entry).rows[0]["text"] == "37/30"


def test_a_name_keeps_its_capital():
    for text in ("Juan tiene 5 cromos más que Ana y entre los dos tienen 25. ¿Cuántos tiene cada uno?", "Ana tiene el triple de años que Luis y dentro de 10 años tendrá el doble que él. ¿Qué edad tienen?"):
        op, entry = first(text)
        names = {x["label"] for x in solve(op, entry).rows}
        assert {n for n in ("Juan", "Ana", "Luis") if n in text} <= {w for n in names for w in n.split()}


def test_counts_too_big_to_list_are_counted_another_way():
    from academic_core.domain.circuits.mathlab import prob_basica as B

    for kind in ("variaciones", "variaciones_rep", "permutaciones", "circulares", "combinaciones", "combinaciones_rep", "ocupacion_distinguibles", "ocupacion_indistinguibles", "sobreyecciones", "desarreglos"):
        for n in range(1, 6):
            for k in (None,) if kind in ("permutaciones", "circulares", "desarreglos") else range(0, 6):
                listed = B.combinatoria(kind, n, k).enumerado
                assert listed is not None and B._paso_a_paso(kind, n, k, []) == listed, (kind, n, k)
    r = solve("probabilidad", {"calculo": "combinatoria", "tipo": "permutaciones_rep", "n": 11, "grupos": [4, 4, 2, 1]})
    assert r.rows[0]["text"] == "34650" and r.seal["id"] == "ok"
    assert solve("probabilidad", {"calculo": "combinatoria", "tipo": "combinaciones", "n": 49, "k": 6}).seal["id"] == "ok"


def test_the_variable_of_a_fourier_transform_may_be_x():
    r = solve("fourier", {"calculo": "transformada", "x": "e^(-x^2)"})
    assert "δ" not in " ".join(x["text"] for x in r.rows) and r.rows[0]["text"] == solve("fourier", {"calculo": "transformada", "x": "e^(-t^2)"}).rows[0]["text"]
    assert solve("fourier", {"calculo": "transformada", "x": "exp(-2*x)*u(x)"}).rows[0]["text"] == solve("fourier", {"calculo": "transformada", "x": "exp(-2*t)*u(t)"}).rows[0]["text"]
