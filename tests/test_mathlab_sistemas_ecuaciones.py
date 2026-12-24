"""Sistemas de ecuaciones escritos con sus letras, desigualdades a la vez, números en primos y la recta tangente."""

import random
import re
from fractions import Fraction

import pytest

from academic_core.application import math_entry as E
from academic_core.application import math_solver as M
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, sistemas_ecuaciones
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def rows(system: str) -> list[str]:
    s = M.solve("resolver", {"ecuaciones": system})
    assert s.seal["id"] == "ok", s.seal
    return [r["text"] for r in s.rows]


@pytest.mark.parametrize(("system", "answer"), [
    ("x+y=3; x-y=1", ["x = 2", "y = 1"]),
    ("x+y+z=6; 2x-y=0; z=3", ["x = 1", "y = 2", "z = 3"]),
    ("x+y=1; 2x+2y=2", ["x = -y + 1"]),
    ("x^2+y^2=25; x+y=7", ["x = 3, y = 4", "x = 4, y = 3"]),
    ("x^2+y^2=25; x*y=12", ["x = -4, y = -3", "x = -3, y = -4", "x = 3, y = 4", "x = 4, y = 3"]),
    ("x^2+y^2=25; x^2-y^2=7", ["x = -4, y = -3", "x = -4, y = 3", "x = 4, y = -3", "x = 4, y = 3"]),
    ("x^2+x*y+y^2=7; x^2-x*y+y^2=3", ["x = -2, y = -1", "x = -1, y = -2", "x = 1, y = 2", "x = 2, y = 1"]),
    ("x^2+y^2=1; x+y=5", ["sin solución real"]),
    ("x*(y-1)=0; (x-2)*y=0", ["x = 0, y = 0", "x = 2, y = 1"]),                # donde no se puede despejar también hay solución
    ("2^x+2^y=12; x+y=5", ["x = 2, y = 3", "x = 3, y = 2"]),
    ("sqrt(x)+y=5; x+y=7", ["x = 4", "y = 3"]),
    ("1/x+1/y=5/6; x+y=5", ["x = 2, y = 3", "x = 3, y = 2"]),
    ("x+y+z=6; x*y=2; x^2+y^2+z^2=14", ["x = 1, y = 2, z = 3", "x = 2, y = 1, z = 3"]),
    ("x^2+y^2=5; x+y=1; x-y=3", ["x = 2", "y = -1"]),                          # más ecuaciones que incógnitas
])
def test_known_systems(system: str, answer: list[str]) -> None:
    assert rows(system) == answer


def test_no_solution_and_infinitely_many() -> None:
    assert rows("x+y=1; 2x+2y=5")[0].startswith("sin solución (incompatible")
    s = M.solve("resolver", {"ecuaciones": "x+y=1; 2x+2y=2"})
    assert "infinitas soluciones" in s.notes[0]
    with pytest.raises(UnsupportedError, match="infinitas"):
        sistemas_ecuaciones.resolver("x*y=0; x*(y+1)=0", Trace())


@pytest.mark.parametrize("bad", ["x+y=1", "x+y; x=2", "x<1; y=2"])
def test_what_is_not_a_system(bad: str) -> None:
    with pytest.raises(ValidationError):
        M.solve("resolver", {"ecuaciones": bad})


def test_curves_through_a_known_point_always_give_that_point() -> None:
    """Se eligen dos curvas que pasan por un punto; el punto tiene que estar, y todo lo que sale tiene que cumplir las dos."""
    rnd, seen = random.Random(2024), 0
    for _ in range(40):
        x, y = Fraction(rnd.choice((-3, -2, -1, 1, 2, 3))), Fraction(rnd.choice((-3, -2, -1, 1, 2, 3)))
        both = []
        for _k in range(2):
            terms = rnd.sample(("x", "y", "x*y", "x^2", "y^2"), 2)
            coefs = [rnd.choice((-2, -1, 1, 2, 3)) for _t in terms]
            value = sum(c * {"x": x, "y": y, "x*y": x * y, "x^2": x * x, "y^2": y * y}[t] for c, t in zip(coefs, terms, strict=True))
            both.append((" + ".join(f"({c})*{t}" for c, t in zip(coefs, terms, strict=True)), value))
        if not all(any(v in e for e, _v in both) for v in "xy"):
            continue
        try:
            s = M.solve("resolver", {"ecuaciones": "; ".join(f"{e} = {v}" for e, v in both)})
        except UnsupportedError:
            continue
        if any("infinitas" in n for n in s.notes):
            continue
        texts = [r["text"] for r in s.rows]
        if len(texts) == 2 and texts[1].startswith("y"):
            texts = [", ".join(texts)]
        points = []
        for t in texts:
            t = re.sub(r"raiz\(([^;]*); 3\)", r"raiz(\1, 3)", t)
            values = {p[0]: re.split(r" [=≈] ", p)[-1].replace(",", ".") if "raiz" not in p or "≈" in p else p[4:] for p in re.split(r", (?=[xy] [=≈] )", t)}
            points.append({k: mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(v), {}) for k, v in values.items()})
        assert any(abs(p["x"] - x) < 1e-6 and abs(p["y"] - y) < 1e-6 for p in points), (both, texts)
        for p in points:
            for e, v in both:
                assert abs(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(e), p) - v) < 1e-4 * (1 + abs(p["x"]) + abs(p["y"])) ** 2, (both, p)
        seen += 1
    assert seen >= 20


@pytest.mark.parametrize(("text", "answer"), [
    ("1<x+2<5", "(-1, 3)"), ("1<=x<=1", "{1}"), ("1 > x > -3", "(-3, 1)"), ("-1<=x^2-1<3", "(-2, 2)"), ("x^2>4; x<10", "(−∞, -2) ∪ (2, 10)"), ("x^2>=1; x<=1", "(−∞, -1] ∪ {1}"), ("x>1; x<0", "∅"), ("0<ln(x)<=1", "(1, exp(1)]"),
])
def test_inequalities_at_the_same_time(text: str, answer: str) -> None:
    s = M.solve("resolver_inequidad", text)
    assert s.rows[0]["text"] == answer and s.seal["id"] == "ok"


def test_a_chain_has_to_point_one_way() -> None:
    with pytest.raises(ValidationError, match="mismo lado"):
        M.solve("resolver_inequidad", "1<x>3")


def test_a_set_keeps_its_braces_when_typeset() -> None:
    assert M.solve("resolver_inequidad", "1<=x<=1").rows[0]["tex"] == r"\left\{1\right\}"


@pytest.mark.parametrize(("n", "answer"), [("360", "360 = 2^3·3^2·5"), ("97", "97 es primo"), ("-12", "-12 = -1·2^2·3"), ("1", "1 no se parte en primos")])
def test_numbers_into_primes(n: str, answer: str) -> None:
    assert M.solve("factorizar", n).rows[0]["text"] == answer


@pytest.mark.parametrize(("expr", "answer"), [("(x+1)^3", "x³ + 3·x² + 3·x + 1"), ("(x-2)*(x+3)", "x² + x - 6"), ("sin(x+y)", "sen(x)·cos(y) + cos(x)·sen(y)")])
def test_expanding_multiplies_the_brackets(expr: str, answer: str) -> None:
    assert M.solve("transformar", {"expr": expr, "objetivo": "expandir"}).rows[0]["text"] == answer


@pytest.mark.parametrize(("expr", "at", "tangent", "normal"), [
    ("x^3", "2", "y = 12·x - 16", "y = -1/12·x + 49/6"), ("x^2", "0", "y = 0", "x = 0"), ("sin(x)", "0", "y = x", "y = -x"), ("ln(x)", "1", "y = x - 1", "y = -x + 1"),
])
def test_tangent_and_normal(expr: str, at: str, tangent: str, normal: str) -> None:
    got = {r["label"]: r["text"] for r in M.solve("derivar", {"expr": expr, "var": "x", "punto": at}).rows}
    assert got["Recta tangente"] == tangent and got["Recta normal"] == normal


def test_a_straight_line_can_be_studied() -> None:
    got = {r["label"]: r["text"] for r in M.solve("estudio", {"expr": "2*x+1", "var": "x"}).rows}
    assert got["Crece en"] == "(−∞, +∞)" and got["Asíntotas"] == "ninguna" and got["Extremos relativos"] == "ninguno"


def test_taylor_goes_up() -> None:
    assert M.solve("taylor", {"expr": "exp(x)", "centro": "0", "orden": 3}).rows[0]["text"] == "1 + x + 1/2·x² + 1/6·x³"


def test_greek_letters_are_typeset() -> None:
    """El motor no lee letras griegas; al escribirlas tienen que salir igual y no como texto."""
    row = M.solve("algebra", {"calculo": "caracteristico", "matriz": [[2, 1], [1, 2]]}).rows[0]
    assert row["tex"] == r"p\left(\lambda\right) = \lambda^{2} - 4 \lambda + 3"
    assert E.tex("ω*t + J") == r"\omega t + J" and E.tex("λ") == r"\lambda"


def test_a_chain_is_typeset_as_written() -> None:
    assert E.statement("resolver_inequidad", "1 < x+2 <= 5") == r"1 < x + 2 \leq 5"
    assert E.statement("resolver", {"ecuaciones": "x+y=3; x-y=1"}) == r"\begin{cases}x + y = 3 \\ x - y = 1\end{cases}"
