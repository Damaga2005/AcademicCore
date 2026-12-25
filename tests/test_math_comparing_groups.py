# SPDX-License-Identifier: MIT
"""Contrastes que comparan grupos, contra scipy.stats, y las frases que los piden."""

import random

import pytest

from academic_core.application import math_catalog, math_detect, math_solver
from academic_core.domain.circuits.mathlab import estadistica
from academic_core.errors import ValidationError

np = pytest.importorskip("numpy")
st = pytest.importorskip("scipy.stats")
SIDE = {"distinta": "two-sided", "mayor": "greater", "menor": "less"}


def _p(e: dict) -> float:
    return estadistica.contraste(e).p_valor


@pytest.mark.parametrize("seed", range(20))
def test_against_scipy(seed):
    r = random.Random(seed)
    a, b, c = ([round(r.gauss(m, s), 1) for _ in range(n)] for m, s, n in ((10, 2, r.randint(4, 12)), (r.choice([10, 12]), r.choice([1, 4]), r.randint(4, 12)), (11, 2, 5)))
    side = r.choice(list(SIDE))
    text = {k: [str(v) for v in x] for k, x in (("a", a), ("b", b), ("c", c))}
    two = {"grupo1": {"datos": text["a"]}, "grupo2": {"datos": text["b"]}, "alternativa": side}
    assert _p({"tipo": "dif_medias", **two}) == pytest.approx(st.ttest_ind(a, b, alternative=SIDE[side]).pvalue, abs=1e-7)
    assert _p({"tipo": "dif_medias", "varianzas_iguales": False, **two}) == pytest.approx(st.ttest_ind(a, b, equal_var=False, alternative=SIDE[side]).pvalue, abs=1e-6)
    assert _p({"tipo": "anova", "grupos": list(text.values())}) == pytest.approx(st.f_oneway(a, b, c).pvalue, abs=1e-7)
    n = min(len(a), len(b))
    assert _p({"tipo": "pareadas", "antes": text["a"][:n], "despues": text["b"][:n], "alternativa": side}) == pytest.approx(st.ttest_rel(b[:n], a[:n], alternative=SIDE[side]).pvalue, abs=1e-7)
    ratio, law = np.var(a, ddof=1) / np.var(b, ddof=1), st.f(len(a) - 1, len(b) - 1)
    want = {"distinta": 2 * min(law.cdf(ratio), law.sf(ratio)), "mayor": law.sf(ratio), "menor": law.cdf(ratio)}[side]
    assert _p({"tipo": "dos_varianzas", **two}) == pytest.approx(want, abs=1e-7)


def test_two_proportions_and_known_deviations_by_hand():
    p = 105 / 220
    z = (0.45 - 0.5) / (p * (1 - p) * (1 / 100 + 1 / 120)) ** 0.5
    assert _p({"tipo": "dif_proporciones", "grupo1": {"n": 100, "exitos": 45}, "grupo2": {"n": 120, "exitos": 60}}) == pytest.approx(2 * st.norm.cdf(z), abs=1e-9)
    z = (5 - 6) / (1 / 10 + 1.44 / 12) ** 0.5
    assert _p({"tipo": "dif_medias", "grupo1": {"n": 10, "media": 5, "sigma": 1}, "grupo2": {"n": 12, "media": 6, "sigma": "1.2"}, "alternativa": "menor"}) == pytest.approx(st.norm.cdf(z), abs=1e-9)


@pytest.mark.parametrize("e", [
    {"tipo": "dif_medias", "grupo1": {"datos": [1, 1]}, "grupo2": {"datos": [2, 2]}}, {"tipo": "dif_medias", "grupo1": {"datos": [1, 2]}}, {"tipo": "pareadas", "antes": [1, 2, 3], "despues": [1, 2]},
    {"tipo": "pareadas", "antes": [1, 2, 3], "despues": [2, 3, 4]}, {"tipo": "anova", "grupos": [[1, 2, 3]]}, {"tipo": "anova", "grupos": [[1, 1], [2, 2]]}, {"tipo": "dos_varianzas", "grupo1": {"n": 5, "s": 0}, "grupo2": {"n": 5, "s": 1}},
    {"tipo": "dif_proporciones", "grupo1": {"n": 10, "exitos": 0}, "grupo2": {"n": 10, "exitos": 0}}, {"tipo": "dif_proporciones", "grupo1": {"n": 10, "exitos": 11}, "grupo2": {"n": 10, "exitos": 1}}])
def test_what_cannot_be_compared_is_said(e):
    with pytest.raises(ValidationError):
        estadistica.contraste(e)


@pytest.mark.parametrize(("text", "kind"), [
    ("¿Hay diferencia entre [5,1; 4,9; 5,6] y [6,0; 5,8; 6,3]?", "dif_medias"), ("anova de [5, 6, 7], [8, 9, 7] y [4, 5, 5]", "anova"), ("antes [120, 130, 125, 140], después [115, 128, 120, 133]", "pareadas"),
    ("Contraste de medias: n1=10, media1=5, s1=1, n2=12, media2=6, s2=1,2", "dif_medias"), ("contraste de proporciones: 45 de 100 y 60 de 120", "dif_proporciones"),
    ("contraste de igualdad de varianzas de [5.1, 4.9, 5.6] y [6.0, 5.8, 6.3]", "dos_varianzas"), ("grupo 1: 5,1 4,9 5,6; grupo 2: 6,0 5,8 6,3. ¿Son iguales las medias?", "dif_medias")])
def test_how_it_is_asked(text, kind):
    (g, *_more) = math_detect.detect(text)
    assert (g.op, g.entry["tipo"]) == ("contraste", kind)
    assert math_solver.solve(g.op, g.entry).rows


def test_data_level_and_side_are_read():
    e = math_detect.detect("Compara las medias de [5,1; 4,9] y [6,0; 5,8] con varianzas distintas al 1 %")[0].entry
    assert e["grupo1"] == {"datos": ["5.1", "4.9"]} and e["alfa"] == "0.01" and e["varianzas_iguales"] is False
    assert math_detect.detect("¿Es la media del segundo grupo mayor? compara [5, 6, 7] y [3, 4, 5]")[0].entry["alternativa"] == "menor"


@pytest.mark.parametrize("text", ["¿son mayores? compara [5,6,7] y [3,4,5]", "diferencia entre [1,2,3] y [2,3]", "diferencia simétrica de {1,2,3} y {2,3,4}", "compara 3/4 y 5/6", "diferencia de cuadrados"])
def test_if_it_is_not_clear_it_is_not_a_test(text):
    assert not [g for g in math_detect.detect(text) if g.op == "contraste"]


@pytest.mark.parametrize("op", ["contraste", "intervalo_confianza"])
def test_every_example_on_the_shelf_works(op):
    for name, e in math_catalog.examples(op):
        assert math_solver.solve(op, e).rows, name
