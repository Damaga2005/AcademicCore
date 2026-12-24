# SPDX-License-Identifier: MIT
"""Exponencial, normas y condición de una matriz; recurrencias con raíces complejas; decimales en fracción; vectores escritos a mano; ecuaciones en un intervalo; y las frases de cuentas de cada día. Con otro camino siempre que se puede: NumPy, sumar término a término y dividir."""

from __future__ import annotations

import math
import random
from fractions import Fraction

import numpy as np
import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import decimales_escritura, expresiones_ast, exponencial_matriz, letra_de_la_funcion, mvexpr_evaluacion_especiales, recurrencia_general
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError


def _filas(texto: str) -> dict[str, str]:
    g = detect(texto)
    assert g, f"no se entiende «{texto}»"
    r = solve(g[0].op, g[0].entry)
    assert r.seal["id"] != "bad", (texto, r.seal)
    return {f["label"]: f["text"] for f in r.rows}


def _todas(texto: str) -> list[str]:
    g = detect(texto)
    assert g, f"no se entiende «{texto}»"
    return [f["text"] for f in solve(g[0].op, g[0].entry).rows]


# -- lo que se contestaba mal
@pytest.mark.parametrize(("frase", "valor"), [("y'=2xy", "y = exp(x^2)*C"), ("dy/dx=xy", "y = exp(1/2*x^2)*C"), ("y'+2xy=x", "y = exp(-x^2)*C + 1/2"), ("y'=2xt*y", "y = exp(t^2*x)*C")])
def test_xy_are_two_letters_in_a_differential_equation(frase, valor):
    """«y' = 2xy» daba e^(2tx), con el sello «Verificado»: la x pegada a la y no se veía."""
    assert _todas(frase)[0] == valor


def test_a_glued_equation_that_cannot_be_solved_is_refused():
    with pytest.raises(UnsupportedError):                   # daba «C1 + C2·x + y·x³/6»
        solve("edo", "y''-xy=0")


def test_only_products_are_split():
    separa = letra_de_la_funcion.separa
    assert separa("2xy", "y") == "2x*y" and separa("txy'", "y") == "t*x*y'"
    assert separa("y(1-y)", "y") == "y*(1-y)" and separa("x(1-y)", "y") == "x*(1-y)"
    for t in ("dy/dx", "y(0)", "y(x)", "sin(x)*y", "exp(y)", "x(t+1)"):
        assert separa(t, "y") == t


@pytest.mark.parametrize(("frase", "valor"), [
    ("(1,2)·(3,4)", "u·v = 11"), ("2(1,2)-(3,4)", "(-1, 0)"), ("(1,2,3)×(4,5,6)", "u×v = (-3, 6, -3)"), ("(1,2)+(3,4)", "(4, 6)"), ("-(1,2,3)+2(1,1,1)", "(1, 0, -1)"), ("3·(1,5)", "(3, 15)"),
])
def test_two_numbers_in_brackets_are_a_vector(frase, valor):
    """(1,2)·(3,4) daba 4,08: leía 1,2 por 3,4."""
    assert _todas(frase)[0] == valor


def test_the_decimal_reading_is_still_offered():
    g = detect("(1,5)·(2,5)")
    assert g[0].op == "vectores" and g[1].op == "simplificar" and "decimales" in g[1].why


@pytest.mark.parametrize(("entrada", "sale"), [("3/6", "1/2"), ("4/6+x", "2/3 + x"), ("4x/6", "2·x/3"), ("1/2", "1/2"), ("0/5", "0")])
def test_a_fraction_of_numbers_is_reduced(entrada, sale):
    assert solve("simplificar", entrada).rows[0]["text"] == sale


# -- matrices
def _numeros(M, t):
    return np.array([[mvexpr_evaluacion_especiales.valor_real(x, {"t": t}) for x in f] for f in M])


def test_the_exponential_against_numpy():
    rnd = random.Random(11)
    hechas = 0
    for _ in range(120):
        n = rnd.choice([1, 2, 2, 2, 3])
        a = [[Fraction(rnd.randint(-3, 3)) for _ in range(n)] for _ in range(n)]
        try:
            e = exponencial_matriz.exponencial(a, expresiones_ast.Sym("t"), Trace())
        except UnsupportedError:
            assert n == 3
            continue
        x = np.array(a, dtype=float) * 0.6
        s = np.linalg.matrix_power(sum((np.linalg.matrix_power(x / 64, k) / math.factorial(k) for k in range(12)), np.zeros((n, n))), 64)
        assert np.allclose(_numeros(e, 0.6), s, rtol=1e-7, atol=1e-7 * max(1.0, float(np.abs(s).max())))
        hechas += 1
    assert hechas > 80


@pytest.mark.parametrize(("matriz", "t", "sale"), [
    ([[0, 1], [-1, 0]], "t", "[cos(t), sen(t); -sen(t), cos(t)]"), ([[2, 1], [0, 2]], "t", "[exp(2·t), t·exp(2·t); 0, exp(2·t)]"), ([[0, 1], [0, 0]], None, "[1, 1; 0, 1]"), ([[0, 1], [-1, 0]], "1", "[cos(1), sen(1); -sen(1), cos(1)]"),
])
def test_known_exponentials(matriz, t, sale):
    r = solve("lineal", {"calculo": "exponencial", "matriz": matriz} | ({"t": t} if t else {}))
    assert r.rows[0]["text"] == sale and r.seal["id"] == "ok"


def test_norms_and_condition_against_numpy():
    rnd = random.Random(2)
    num = lambda s: float(s.split("≈")[-1].split("(")[0].replace(",", ".")) if "≈" in s else float(Fraction(s.split(" (")[0]))
    for _ in range(60):
        n = rnd.choice([2, 2, 3])
        a = [[Fraction(rnd.randint(-5, 5)) for _ in range(n)] for _ in range(n)]
        x = np.array(a, dtype=float)
        r = exponencial_matriz.normas(a, Trace())
        for k, o in (("Norma 2", 2), ("Frobenius", "fro"), ("Norma 1", 1), ("Norma ∞", np.inf)):
            assert num(r[k]) == pytest.approx(np.linalg.norm(x, o), rel=1e-7)
        c = exponencial_matriz.condicion(a, Trace())
        if abs(np.linalg.det(x)) < 1e-9:
            assert "infinito" in c["Número de condición"]
            continue
        for k, o in (("Con la norma 2", 2), ("Con la norma 1", 1), ("Con la norma ∞", np.inf)):
            assert num(c[k]) == pytest.approx(np.linalg.cond(x, o), rel=1e-6)


@pytest.mark.parametrize(("frase", "op", "calculo"), [
    ("e^[0 1; -1 0]", "lineal", "exponencial"), ("exp([1 2; 3 4]*t)", "lineal", "exponencial"), ("norma de [1 2; 3 4]", "lineal", "norma"), ("número de condición de [1 2; 3 4]", "lineal", "condicion"),
    ("imagen de la matriz [1 2; 2 4]", "espacios", "nucleo_imagen"), ("mínimos cuadrados [1 1; 1 2; 1 3] x = [1; 2; 2]", "lineal", "minimos"), ("[1 2; 3 4] - 2I", "matriz", "resta"), ("det([1 2; 3 4])", "matlab", None),
])
def test_matrices_as_they_are_asked(frase, op, calculo):
    g = detect(frase)[0]
    assert g.op == op and (calculo is None or g.entry["calculo"] == calculo)


def test_a_number_plus_a_matrix_is_not_answered():
    assert not detect("[1 2; 3 4] + 1")


# -- recurrencias con raíces complejas
def test_complex_roots_against_adding_up():
    rnd = random.Random(9)
    hechas = 0
    for _ in range(60):
        p, q = rnd.randint(-3, 3), rnd.randint(1, 6)         # raíces p ± i√q
        c, k, ini = [2 * p, -(p * p + q)], rnd.randint(-1, 1), [rnd.randint(-3, 3), rnd.randint(-3, 3)]
        e, _l = recurrencia_general.formula(c, k, ini, 0, Trace())
        a = list(ini)
        while len(a) < 12:
            a.append(c[0] * a[-1] + c[1] * a[-2] + k)
        for n in range(12):
            assert mvexpr_evaluacion_especiales.valor_real(e, {"n": n}) == pytest.approx(a[n], rel=1e-7, abs=1e-6)
        hechas += 1
    assert hechas == 60


def test_a_known_one_with_sines():
    assert _filas("a_n = a_{n-1} - a_{n-2}, a_0=0, a_1=1")["aₙ"] == "2·√3/3·sen(n·π/3)"


# -- decimales
def test_repeating_decimals_against_the_division():
    rnd = random.Random(4)
    for _ in range(200):
        q = Fraction(rnd.randint(1, 400), rnd.randint(2, 60))
        resto, visto, cifras = q % 1, {}, ""
        while resto and resto not in visto:
            visto[resto] = len(cifras)
            resto *= 10
            cifras += str(int(resto))
            resto %= 1
        texto = f"{int(q)}." + (cifras[: visto[resto]] + f"({cifras[visto[resto]:]})" if resto else cifras or "0")
        assert decimales_escritura.fraccion(texto, Trace())["Fracción"] == str(q)


@pytest.mark.parametrize(("frase", "valor"), [
    ("0.1666... en fracción", "1/6"), ("0,1(6) a fracción", "1/6"), ("convierte 0,75 a fracción", "3/4"), ("0.999... en fracción", "1"), ("0.333 en fracción", "333/1000"),
    ("notación científica de 0.00045", "4,5·10⁻⁴"), ("45000000 en notación científica", "4,5·10⁷"),
    ("de 80 a 100 qué porcentaje aumenta", "25 %"), ("qué porcentaje es 20 de 80", "25 %"), ("precio con IVA de 100", "121"), ("100 más 21%", "121"), ("100 - 20%", "80"), ("descuento del 20% sobre 50", "40"),
    ("área del triángulo de base 3 y altura 4", "6"), ("hipotenusa de un triángulo de catetos 3 y 4", "5"), ("volumen de un cono de radio 3 y altura 4", "12·π"), ("volumen de un cilindro de radio 2 y altura 5", "20·π"),
    ("media ponderada de 5,7,9 con pesos 1,2,3", "23/3"), ("covarianza de (1,2),(2,4),(3,5)", "1"), ("tres dados suman 10", "1/8"), ("probabilidad de sacar un 6", "1/6"), ("si x=3 cuánto vale x^2+1", "10"),
    ("límite de la sucesión n/(n+1)", "1"), ("integral por partes de x*sin(x)", "-cos(x)·x + sen(x)"), ("resuelve por laplace y''+y=0, y(0)=0, y'(0)=1", "y(t) = sen(t) (t ≥ 0)"),
    ("circunferencia de centro (1,2) y radio 3", "(x - 1)² + (y - 2)² = 9"), ("circunferencia de centro (1,2) que pasa por (2,4)", "(x - 1)² + (y - 2)² = 5"), ("parábola con foco (0,1) y directriz y=-1", "x² - 4·y = 0"),
])
def test_everyday_questions(frase, valor):
    assert _todas(frase)[0] == valor


def test_a_decimal_that_does_not_show_what_repeats():
    with pytest.raises(AcademicCoreError):
        decimales_escritura.fraccion("0.12345...", Trace())


def test_bayes_with_the_other_case():
    for frase in ("teorema de bayes P(A)=0.01 P(B|A)=0.99 P(B|no A)=0.05", "P(A|B) con P(A)=0.01, P(B|A)=0.99, P(B|no A)=0.05"):
        f = _filas(frase)
        assert Fraction(f["P(A|B)"]) == Fraction(1, 6) and Fraction(f["P(B)"]) == Fraction(594, 10000)


def test_a_confidence_interval_says_which_deviation_it_uses():
    known, sample = detect("intervalo de confianza media 50 desviación 10 n 100 al 95%")
    assert "sigma" in known.entry and "población" in known.why and "s" in sample.entry
    assert _filas("intervalo de confianza media 50 desviación 10 n 100 al 95%")["Intervalo"].startswith("48,04")


# -- inducción
@pytest.mark.parametrize(("frase", "sale"), [
    ("demuestra por inducción 1+2+...+n = n(n+1)/2", "Demostrada"), ("demuestra por inducción que 1+3+5+...+(2n-1) = n^2", "Demostrada"), ("inducción 1^2+2^2+...+n^2 = n(n+1)(2n+1)/6", "Demostrada"), ("demuestra por inducción 1+2+...+n = n^2", "Falsa"),
])
def test_induction_as_it_is_written(frase, sale):
    assert next(iter(_filas(frase))) == sale


def test_a_sum_whose_first_terms_do_not_fit_is_not_taken():
    assert not any(g.op == "demuestra" for g in detect("demuestra por inducción 1+4+...+n = n^2"))


# -- ecuaciones en un intervalo
@pytest.mark.parametrize(("frase", "sale"), [
    ("cos(x) = 1/2 entre 0 y 2pi", ["x = π/3", "x = 5·π/3"]), ("sin(x)=0 en [0,2pi]", ["x = 0", "x = π", "x = 2·π"]), ("x^2=4 entre 0 y 5", ["x = 2"]), ("x^2=4 entre 3 y 5", ["Ninguna entre esos números"]),
])
def test_the_solutions_between_two_numbers(frase, sale):
    assert [s.lower() for s in _todas(frase)] == [s.lower() for s in sale]


# -- lo que no existe
@pytest.mark.parametrize(("op", "entrada"), [
    ("simplificar", "tan(pi/2)"), ("simplificar", "tan(3*pi/2)+1"), ("simplificar", "ln(0)"), ("simplificar", "1/sin(pi)"), ("simplificar", "x/ln(1)"), ("aproximar", {"expr": "tan(pi/2)"}), ("aproximar", {"expr": "1/sin(pi)"}),
    ("evaluar", {"expr": "tan(x)", "valores": {"x": "pi/2"}}), ("evaluar", {"expr": "1/(x-1)", "valores": {"x": 1}}),
])
def test_what_does_not_exist_is_said(op, entrada):
    """tan(π/2) daba 1,6·10¹⁶ con el sello «Verificado», y 1/sen(π), «1/0»."""
    with pytest.raises(AcademicCoreError, match="no existe|no está definida"):
        solve(op, entrada)


@pytest.mark.parametrize("entrada", ["tan(pi/3)", "ln(2)", "1/sin(pi/2)", "1/(sqrt(2)-1)", "x/(ln(2)-1)", "tan(pi)"])
def test_what_exists_is_not_refused(entrada):
    assert solve("simplificar", entrada).seal["id"] == "ok"


def test_a_name_with_its_value_is_one_letter():
    assert solve("evaluar", {"expr": "Vcc^2/R", "valores": {"Vcc": 3, "R": 2}}).rows[0]["text"] == "9/2"


@pytest.mark.parametrize(("frase", "sale"), [("5%", "1/20"), ("50% de 80%", "2/5"), ("e^(iπ/3)", "1/2 + 1/2·√3·i"), ("ln(x^2)=2", "x = -exp(1)")])
def test_more_everyday_questions(frase, sale):
    assert _todas(frase)[0].startswith(sale)
