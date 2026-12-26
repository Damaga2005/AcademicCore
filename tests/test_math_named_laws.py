# SPDX-License-Identifier: MIT
"""Leyes de probabilidad dichas por su nombre, en cualquier orden, contra scipy.stats."""

import math
import random

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.application.math_phrases_named_laws import named_law

st = pytest.importorskip("scipy.stats")

ASKED = {
    "t de student con 8 grados de libertad, P(T>2,1)": lambda: st.t.sf(2.1, 8),
    "X sigue una t de Student con 10 grados de libertad. Halla P(X>1,812)": lambda: st.t.sf(1.812, 10),
    "t(10) P(T<-1,5)": lambda: st.t.cdf(-1.5, 10),
    "P(|T|>2,5) con T una t de student con 6 g.l.": lambda: 2 * st.t.sf(2.5, 6),
    "cuantil 0,975 de una t con 12 grados de libertad": lambda: st.t.ppf(0.975, 12),
    "valor de una t de student con 12 grados de libertad que deja a la derecha 0,025": lambda: st.t.isf(0.025, 12),
    "P(-k<T<k)=0,95 con T t de student de 9 grados de libertad": lambda: st.t.ppf(0.975, 9),
    "chi cuadrado con 5 grados de libertad P(X>11,07)": lambda: st.chi2.sf(11.07, 5),
    "k tal que P(X>k)=0,05 con X chi cuadrado de 5 grados de libertad": lambda: st.chi2.isf(0.05, 5),
    "F con 3 y 10 grados de libertad P(F>3,5)": lambda: st.f.sf(3.5, 3, 10),
    "F(3, 10) P(F>3,5)": lambda: st.f.sf(3.5, 3, 10),
    "exponencial de media 5, P(X>7)": lambda: st.expon.sf(7, scale=5),
    "gamma con forma 2 y escala 3, P(X<5)": lambda: st.gamma.cdf(5, 2, scale=3),
    "beta 2 3 P(X<0,4)": lambda: st.beta.cdf(0.4, 2, 3),
    "weibull forma 2 escala 5 P(X>3)": lambda: st.weibull_min.sf(3, 2, scale=5),
    "rayleigh de sigma 2, P(X>3)": lambda: st.rayleigh.sf(3, scale=2),
    "X hipergeométrica con N=50, K=10 y n=5, P(X>=2)": lambda: st.hypergeom.sf(1, 50, 10, 5),
    "binomial negativa r=3 p=0,4 P(X=5)": lambda: st.nbinom.pmf(2, 3, 0.4),      # X cuenta los ensayos, no los fallos
    "geométrica con p=0,2 P(X>3)": lambda: 0.8**3,
    "X sigue una binomial de n=10 y p=0,3. Calcula P(X=4)": lambda: st.binom.pmf(4, 10, 0.3),
    "P(X>=1) si X es una binomial con n=5 y p=20 %": lambda: 1 - 0.8**5,
    "X es normal de media 10 y varianza 4, P(X<12)": lambda: st.norm.cdf(12, 10, 2),
    "normal estándar P(Z<1,96)": lambda: st.norm.cdf(1.96),
    "P(|Z|<2)": lambda: 1 - 2 * st.norm.sf(2),
    "P(|Z|>1,96)": lambda: 2 * st.norm.sf(1.96),
    "k tal que P(Z<k)=0,9": lambda: st.norm.ppf(0.9),
    "P(Z<z)=0,975": lambda: st.norm.ppf(0.975),
    "lognormal con mu=1 y sigma=0,5, P(X>4)": lambda: st.lognorm.sf(4, 0.5, scale=math.e),
    "X sigue una lognormal(1, 0,5). P(X<3)": lambda: st.lognorm.cdf(3, 0.5, scale=math.e),
    "lognormal de media 10 y desviación típica 4, P(X>15)": lambda: st.lognorm.sf(15, math.sqrt(math.log(1.16)), scale=10 / math.sqrt(1.16)),
    "ln X sigue una normal de media 2 y varianza 0,25, P(X<8)": lambda: st.lognorm.cdf(8, 0.5, scale=math.exp(2)),
    "el logaritmo de X es normal de media 2 y desviación típica 0,5. Calcula P(X>10)": lambda: st.lognorm.sf(10, 0.5, scale=math.exp(2)),
    "percentil 95 de una lognormal con μ=0 y σ=1": lambda: st.lognorm.ppf(0.95, 1),
    "pareto con alfa=3 y xm=1000, P(X>2000)": lambda: 0.125,
    "k tal que P(X>k)=0,1 si X es de Pareto con α=2 y mínimo 5": lambda: 5 * math.sqrt(10),
    "triangular con mínimo 2, moda 5 y máximo 10. P(X<4)": lambda: st.triang.cdf(4, 3 / 8, 2, 8),
    "triangular de mínimo 0, máximo 10 y valor más probable 3, P(X>=7)": lambda: st.triang.sf(7, 0.3, 0, 10),
}


@pytest.mark.parametrize("text", ASKED)
def test_what_is_asked_of_a_named_law(text):
    (g, *_others) = math_detect.detect(text)
    s = math_solver.solve(g.op, g.entry)
    assert float(s.approx.replace("−", "-").replace(",", ".")) == pytest.approx(ASKED[text](), rel=1e-7)


def test_two_questions_are_two_answers():
    """Antes se contestaba la primera y se callaba la segunda; y «P(Z>1) y P(Z<2)» se leía como una Poisson."""
    found = math_detect.detect("binomial n=10 p=0,3 P(X=4) y P(X>2)")
    assert [g.entry["suceso"] for g in found] == ["P(X=4)", "P(X>2)"]
    assert [g.entry["dist"] for g in math_detect.detect("P(Z>1) y P(Z<2)")] == ["normal", "normal"]


@pytest.mark.parametrize("text", [
    "normal de media 10 P(X>3)", "una normal de media 100 y desviación 15, se toman 4 personas, P(X>120)", "P(A)=0,3 y P(B)=0,4", "tiempo exponencial de media 5",
    "P(X>3) sabiendo que X<5 con X exponencial de media 5", "normal de media 10 y varianza 4 de la que se toman muestras de 25, P(X>11)", "transformada de laplace de t", "x=t y=f", "gamma 2 3 P(X<5)"])
def test_if_something_is_left_over_it_is_not_read(text):
    assert named_law(text) == []


def test_the_three_new_laws_against_scipy_at_random():
    r = random.Random(20261225)
    for _ in range(90):
        kind = r.choice(["lognormal", "pareto", "triangular"])
        if kind == "lognormal":
            m, s = round(r.uniform(-2, 4), 2), round(r.uniform(0.1, 1.8), 2)
            pars, law = {"mu": m, "sigma": s}, st.lognorm(s, scale=math.exp(m))
        elif kind == "pareto":
            a, x = round(r.uniform(0.5, 6), 2), round(r.uniform(0.5, 50), 2)
            pars, law = {"alfa": a, "xm": x}, st.pareto(a, scale=x)
        else:
            a, c, b = sorted(round(r.uniform(-5, 20), 2) for _ in range(3))
            pars, law = {"a": a, "c": c, "b": b}, st.triang((c - a) / (b - a), a, b - a)
        x1, x2 = sorted(float(f"{law.ppf(r.uniform(0.03, 0.97)):.4g}") for _ in range(2))
        s = math_solver.solve("variable_aleatoria", {"dist": kind, "parametros": {k: str(v) for k, v in pars.items()}, "suceso": f"P({x1}<X<{x2})"})
        assert float(s.approx.replace("−", "-").replace(",", ".")) == pytest.approx(law.cdf(x2) - law.cdf(x1), abs=1e-7), (kind, pars, x1, x2)


def test_the_right_tail_is_written_as_what_is_left():
    """El paso decía «P(4 < X) = F(x) = …», que es la cola izquierda; el número estaba bien."""
    (g, *_others) = math_detect.detect("exponencial de media 5, P(X>7)")
    (said,) = [p["title"] for p in math_solver.solve(g.op, g.entry).steps if p["rule"] == "dist.suceso"]
    assert said.startswith("P(X > 7) = 1 − F(7) = ")


@pytest.mark.parametrize("text, start", [("binomial n=10 p=0,3 P(X>=4)", "P(X ≥ 4) = 1 − F(3) = "), ("poisson de media 3, P(2<=X<5)", "P(2 ≤ X < 5) = F(4) − F(1) = "),
                                         ("geométrica con p=0,2 P(X>3)", "P(X > 3) = 1 − F(3) = 64/125")])
def test_with_whole_numbers_the_ends_are_the_right_ones(text, start):
    (g, *_others) = math_detect.detect(text)
    (said,) = [p["title"] for p in math_solver.solve(g.op, g.entry).steps if p["rule"] == "dist.suceso"]
    assert said.startswith(start)
