# SPDX-License-Identifier: MIT
"""Con letras: ecuaciones por cambio de variable, complejos, extremos y recorrido, potencias, exponenciales por polinomios y ecuaciones diferenciales."""

from __future__ import annotations

import cmath
import math
import random
import re

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
from academic_core.domain.circuits.mathlab import mvexpr_parser as P


def solve(text: str):
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    s = math_solver.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok", (text, s.seal, [r["text"] for r in s.rows])
    return s


def rows(text: str) -> list[str]:
    return [f"{r['label']}: {r['text']}" if r["label"] else r["text"] for r in solve(text).rows]


def value(text: str, **env: float) -> float | None:
    t = text.replace("·", "*").replace("²", "^2").replace("³", "^3").replace("⁴", "^4").replace("−", "-")
    return E.valor_real(P.parse(re.sub(r"√(\w)", r"√(\1)", t).replace("√(", "sqrt(")), env)


@pytest.mark.parametrize("text, f, letters", [
    ("e^x + a*e^(-x) = 2b", lambda x, a, b: math.exp(x) + a * math.exp(-x) - 2 * b, "ab"), ("cosh(x) = a", lambda x, a: math.cosh(x) - a, "a"), ("sinh(x) = a", lambda x, a: math.sinh(x) - a, "a"),
    ("x^4+a*x^2+b=0", lambda x, a, b: x ** 4 + a * x * x + b, "ab"), ("4^x-2^x=a", lambda x, a: 4 ** x - 2 ** x - a, "a"), ("9^x-(a+1)*3^x+a=0", lambda x, a: 9 ** x - (a + 1) * 3 ** x + a, "a"),
    ("ln(x)^2=a", lambda x, a: math.log(x) ** 2 - a if x > 0 else 1.0, "a"), ("3^(2x+1)-a*3^x=0", lambda x, a: 3 ** (2 * x + 1) - a * 3 ** x, "a")])
def test_equations_solved_by_substitution(text, f, letters):
    """Con números en las letras: cada solución que existe anula la ecuación, y no hay más cambios de signo que ellas."""
    rng = random.Random(5)
    out = [r.split(" = ", 1)[1] for r in rows(text)]
    checked = 0
    for _ in range(40):
        env = {c: rng.uniform(-3, 4) for c in letters}
        real = []
        for t in out:
            try:
                x = value(t, **env)
            except (ValueError, ZeroDivisionError):
                continue
            if x is not None and abs(x) < 30:
                assert abs(f(x, **env)) < 1e-6 * (1 + abs(x) + math.exp(min(abs(x), 20)))
                real.append(x)
                checked += 1
        grid = [-5.013 + 0.03 * k for k in range(334)]
        for u, v in zip(grid, grid[1:]):
            if (u > 0 or "ln" not in text) and f(u, **env) * f(v, **env) < 0:
                assert any(u - 1e-6 <= x <= v + 1e-6 for x in real), (env, u)
    assert checked > 15


def test_the_condition_loses_its_common_number_and_disappears_when_always_true():
    assert "Reales si a² - b² ≥ 0" in solve("x^2+2a*x+b^2=0").notes
    assert not [n for n in solve("x^2-a^2*x-1=0").notes if "eales" in n]
    assert rows("sinh(x) = a") == ["x = ln(√(a² + 1) + a)"]


@pytest.mark.parametrize("text, expected", [
    ("módulo de a+b·i", ["√(a² + b²)"]), ("(a+b*i)*(a-b*i)", ["a² + b²"]), ("conjugado de a+b*i", ["a - b·i"]), ("Halla el valor de a para que (2+ai)/(1−i) sea un número real", ["a = -2: 2"]),
    ("Halla x para que (x+2i)*(3-i) sea imaginario puro", ["x = -2/3: 20/3·i"]), ("Halla a para que |3+ai| = 5", ["a = -4: 3 - 4·i", "a = 4: 3 + 4·i"]),
    ("Halla los números reales x e y para que (x+yi)(2−i) = 5", ["x: 2", "y: 1"]), ("Calcula x e y tales que (x+yi)² = 3+4i", ["Solución 1: x = -2, y = -1", "Solución 2: x = 2, y = 1"]), ("|3+4i|", ["5"])])
def test_complex_numbers_with_letters(text, expected):
    assert rows(text) == expected


def test_random_complex_conditions():
    rng = random.Random(8)
    seen = 0
    for _ in range(40):
        a, b, c, d = (rng.randint(-5, 5) for _ in range(4))
        if not (c or d) or not c * b and not d * b:
            continue
        for kind, part in (("real", 1), ("imaginario puro", 0)):
            s = solve(f"halla k para que ({a}+({b})*k*i)/({c}+({d})*i) sea {kind}")
            for r in s.rows:
                if m := re.fullmatch(r"k = (-?\d+)(?:/(\d+))?", r["label"]):
                    k = int(m[1]) / int(m[2] or 1)
                    z = complex(a, b * k) / complex(c, d)
                    assert abs((z.real, z.imag)[part]) < 1e-9
                    seen += 1
    assert seen > 25
    assert abs(cmath.phase(1)) == 0


@pytest.mark.parametrize("text", ["halla a para que 2+3i sea real", "Halla a para que x²+a sea real"])
def test_complex_statements_that_do_not_hold_together(text):
    assert math_detect.detect(text) == []


def test_argument_with_letters_goes_by_quadrants():
    """Se rechazaba; ahora se da por casos, y arctan(b/a) a secas solo donde vale."""
    rows = {r["label"]: r["text"] for r in math_solver.solve("complejo", {"z": "a+b*i", "forma": "argumento"}).rows}
    assert rows["Argumento si a > 0"] == "arctan(b/a)" and rows["Argumento si a < 0 y b < 0"] == "arctan(b/a) - π" and "Argumento" not in rows


@pytest.mark.parametrize("text, expected", [
    ("a*x²+b", "[b, +∞)"), ("b-a*x²", "(−∞, b]"), ("sqrt(a²-x²)", "[0, a]"), ("x*ln(x/a)", "[-a/e, +∞)"), ("a/(x²+b)", "(0, a/b]"), ("(a*x+1)/(x-b)", "(−∞, a) ∪ (a, +∞)"),
    ("x+a/x", "(−∞, -2·√a] ∪ [2·√a, +∞)"), ("sqrt(x-a)+b", "[b, +∞)"), ("ln(x-a)", "ℝ")])
def test_range_with_letters(text, expected):
    assert rows(f"recorrido de {text}")[0] == f"Recorrido: {expected}"


@pytest.mark.parametrize("text, expected", [
    ("sqrt(a²-x²)", "máximo relativo en (0, a)"), ("x*sqrt(a²-x²)", "mínimo relativo en (-a·√2/2, -a²/2); máximo relativo en (a·√2/2, a²/2)"), ("x*ln(x/a)", "mínimo relativo en (e^(-1)·a, -a/e)"),
    ("sen(a*x)", "máximo relativo en ((1/2·π + 2·π·n)/a, 1); mínimo relativo en ((-1/2·π + 2·π·n)/a, -1)")])
def test_extrema_with_letters(text, expected):
    assert rows(f"extremos de {text}")[0] == f"Extremos relativos: {expected}"


@pytest.mark.parametrize("text, expected", [
    ("derivada de x^n*ln(x)", "x^(n - 1)·(ln(x)·n + 1)"), ("derivada de ln(x)/x^n", "(1 - ln(x)·n)/x^(n + 1)"), ("derivada de x^a*x^(1-a)", "1"), ("derivada de x^n*e^(-a*x)", "x^(n - 1)·exp(-a·x)·(n - a·x)"),
    ("integral de x*x^(-a)", "x^(-a + 2)/(-a + 2)"), ("integral de e^(a*x)*e^(-b*x)", "exp(a·x - b·x)/(a - b)"), ("integral de x^2*e^(-a*x)", "-exp(-a·x)·(a²·x² + 2·a·x + 2)/a³"),
    ("integral de lambda*e^(-lambda*x)", "-exp(-x·λ)"), ("integral de x*sin(a*x)", "-x·cos(a·x)/a + sen(a·x)/a²")])
def test_short_forms(text, expected):
    assert rows(text) == [expected]


@pytest.mark.parametrize("p, alpha, wave", [(p, al, w) for p in ("x", "x^2", "3*x^3-x+2", "1") for al in ("a*x", "-a*x", "(a-b)*x", "2*x") for w in ("", "*cos(b*x)", "*sin(b*x+c)")])
def test_polynomial_times_exponential_differentiates_back(p, alpha, wave, monkeypatch):
    monkeypatch.setattr(P, "MAX_SOURCE", 5000)              # solo para volver a leer aquí la respuesta larga
    f = f"({p})*exp({alpha}){wave}"
    s = math_solver.solve("primitiva", {"expr": f, "var": "x"})
    rng = random.Random(3)
    for _ in range(6):
        env = {"a": rng.uniform(0.4, 2), "b": rng.uniform(2.2, 3), "c": rng.uniform(-1, 1)}
        x, h = rng.uniform(-1, 1), 1e-4
        g = [value(s.rows[0]["text"].replace("sen(", "sin("), x=x + k * h, **env) for k in (-2, -1, 1, 2)]
        slope = (g[0] - 8 * g[1] + 8 * g[2] - g[3]) / (12 * h)
        assert slope == pytest.approx(value(f, x=x, **env), rel=1e-5, abs=1e-5)


@pytest.mark.parametrize("text, expected", [
    ("x*y' = a*y", "y = C*x^a"), ("y' = a*y/x + x", "y = -x^2/(a - 2) + x^a*C"), ("y'+a*y=e^(-b*x)", "y = exp(-b*x)/(a - b) + exp(-a*x)*C"), ("y''+a*y'=0", "y = C1 + C2·e^(-a·t)")])
def test_differential_equations_with_letters(text, expected):
    assert rows(text) == [expected]


@pytest.mark.parametrize("name, letter", [("tau", "τ"), ("omega", "ω"), ("lambda", "λ"), ("alpha", "α"), ("mu", "μ")])
def test_a_greek_name_is_one_letter_and_not_a_product(name, letter):
    """Antes «tau» era t·a·u, y la derivada de e^(−t/tau) salía mal con el sello en verde."""
    assert P.parse(f"2*{name}") == P.parse(f"2*{letter}")
    assert rows(f"derivada de sin({name}*x)") == [f"cos(x·{letter})·{letter}"] or rows(f"derivada de sin({name}*x)") == [f"cos({letter}·x)·{letter}"]


def test_pi_is_not_p_times_i():
    assert math_solver.solve("complejo", "e^(i*pi)").rows[0]["text"] == "-1"
    assert rows("(a+pi*i)*(a-pi*i)") == ["a² + π²"]
