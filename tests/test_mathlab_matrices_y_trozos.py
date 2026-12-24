# SPDX-License-Identifier: MIT
"""Propiedades y potencias de matrices, racionalizar, funciones a trozos, segundo grado con una letra y dos sucesos.

Los valores esperados son cuentas hechas a mano o identidades; donde se puede, además se comprueban con otra vía (números al azar, multiplicar de verdad, NumPy). No son ejercicios oficiales.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest

from academic_core.application import math_detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import funcion_a_trozos as FT
from academic_core.domain.circuits.mathlab import matriz_ortogonal_exacta, matriz_potencia_cholesky, numeros_con_raices, valores_exactos
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as EV
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_presentacion
from academic_core.domain.circuits.mathlab.propiedades_matriz import _por, propiedades
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def lines(op, entry, seal="ok"):
    r = solve(op, entry)
    assert r.seal["id"] == seal, (op, entry, r.rows)
    return [f"{x['label']}: {x['text']}" if x["label"] else x["text"] for x in r.rows]


def said(text):
    found = math_detect.detect(text)
    assert found, text
    return found[0]


def rows(text):
    g = said(text)
    return lines(g.op, g.entry)


F = Fraction


def matrix(text):
    return [[F(x) for x in f.split()] for f in text.split(";")]


# -- matrices

def test_lo_que_no_se_entiende_no_es_el_determinante():
    """«es ortogonal […]» y «descomposición LU de […]» contestaban el determinante sin avisar."""
    assert "Ortogonal: sí" in rows("es ortogonal [0 1; 1 0]")
    assert said("descomposición LU de [2 1; 4 5]").entry["calculo"] == "lu"
    for text in ("norma de [1 2; 3 4]", "condición de [1 2; 3 4]", "sen([1 2; 3 4])", "[1 2; 3 4] + 1", "e^[1 2; 3 4]", "[1 2; 3 4] - x"):
        assert all(g.entry.get("calculo") != "determinante" for g in math_detect.detect(text) if isinstance(g.entry, dict)), text
    assert said("[1 1; 0 1]^n").entry["calculo"] == "potencia"
    assert said("[1 2; 3 4]^T").entry["calculo"] == "transpuesta" and said("[1 2; 3 4]^-1").entry["calculo"] == "inversa"
    g = said("determinante de [1 2 3; 4 5 6]")
    with pytest.raises(ValidationError, match="cuadrada"):
        solve(g.op, g.entry)


@pytest.mark.parametrize("m, forma", [("2 -1; -1 2", "definida positiva"), ("-2 1; 1 -2", "definida negativa"), ("0 1; 1 0", "indefinida"), ("1 1; 1 1", "semidefinida positiva"), ("0 0; 0 -3", "semidefinida negativa"), ("0 0; 0 0", "nula")])
def test_formas_cuadraticas(m, forma):
    assert propiedades(matrix(m))["Forma cuadrática"] == forma


def test_propiedades_contra_numpy():
    np = pytest.importorskip("numpy")
    azar = random.Random(7)
    for _ in range(60):
        n = azar.choice((2, 3))
        a = [[F(azar.randint(-3, 3)) for _ in range(n)] for _ in range(n)]
        a = [[a[min(i, j)][max(i, j)] for j in range(n)] for i in range(n)]
        w = np.linalg.eigvalsh(np.array(a, dtype=float))
        mas, menos = (w > 1e-9).sum(), (w < -1e-9).sum()
        esperado = "definida positiva" if mas == n else "definida negativa" if menos == n else "indefinida" if mas and menos else "semidefinida positiva" if mas else "semidefinida negativa" if menos else "nula"
        assert propiedades(a)["Forma cuadrática"] == esperado


@pytest.mark.parametrize("m", ["1 1; 0 1", "2 1; 1 2", "0 1; 0 0", "3 1 0; 0 3 1; 0 0 3", "0 1 0; 0 0 0; 0 0 2", "1/2 0; 1 -1", "0 0; 0 0"])
def test_potencia_n_contra_multiplicar(m):
    a = matrix(m)
    formula, desde = matriz_potencia_cholesky.enesima(a, Trace())
    p = [[F(i == j) for j in range(len(a))] for i in range(len(a))]
    for n in range(12):
        if n >= desde:
            assert [[EV.valor_real(x, {"n": n}) for x in f] for f in formula] == [[pytest.approx(float(x)) for x in f] for f in p], n
        p = _por(p, a)
    if desde:                                                 # y justo antes no vale
        antes = [[F(i == j) for j in range(len(a))] for i in range(len(a))]
        for _ in range(desde - 1):
            antes = _por(antes, a)
        assert [[EV.valor_real(x, {"n": desde - 1}) for x in f] for f in formula] != [[float(x) for x in f] for f in antes]


def test_potencia_n_con_autovalores_irracionales_se_rechaza():
    with pytest.raises(UnsupportedError):
        matriz_potencia_cholesky.enesima(matrix("1 1; 1 0"), Trace())


def test_cholesky_qr_y_espectral():
    assert lines("lineal", {"calculo": "cholesky", "matriz": [[4, 2], [2, 3]]}) == ["L: [2, 0; 1, √2]"]
    for m, que in (("1 2; 2 1", "indefinida"), ("1 2; 0 1", "simétrica")):
        with pytest.raises(ValidationError, match=que):
            matriz_potencia_cholesky.cholesky(matrix(m), Trace())
    assert matriz_ortogonal_exacta.qr(matrix("1 1; 1 0"), Trace()) == {"Q": "[√2/2, √2/2; √2/2, -√2/2]", "R": "[√2, √2/2; 0, √2/2]"}
    assert matriz_ortogonal_exacta.espectral(matrix("2 1; 1 2"), Trace())["D"] == "[3, 0; 0, 1]"
    with pytest.raises(ValidationError):
        matriz_ortogonal_exacta.qr(matrix("1 2; 2 4"), Trace())


# -- números con raíces

@pytest.mark.parametrize("entra, sale", [("1/(sqrt(3)-1)", "(√3 + 1)/2"), ("3/sqrt(6)", "√6/2"), ("1/root(2,3)", "raiz(4, 3)/2"), ("x/(sqrt(x+1)-1)", "√(x + 1) + 1"), ("1/(sqrt(2)+sqrt(3)+sqrt(5))", "(2·√3 + 3·√2 - √30)/12")])
def test_racionalizar(entra, sale):
    assert lines("transformar", {"expr": entra, "objetivo": "racionalizar"}) == [sale]
    assert rows(f"racionaliza {entra}") == [sale]


def test_racionalizar_al_azar():
    azar = random.Random(3)
    for _ in range(80):
        x = {k: F(azar.randint(-6, 6), azar.randint(1, 4)) for k in (1, 2, 3, 5, 6, 10)}
        x = {k: v for k, v in x.items() if v} or {2: F(1)}
        y = numeros_con_raices.inverso(x)
        assert numeros_con_raices.por(x, y) == {1: 1}


def test_racionalizar_sin_raiz_se_rechaza():
    with pytest.raises(ValidationError, match="raíz"):
        solve("transformar", {"expr": "1/(x+1)", "objetivo": "racionalizar"})


def test_potencias_de_numeros_y_arcos():
    assert rows("2^10") == ["1024"]
    assert lines("simplificar", "9^9^9") == ["9^387420489"]
    for k in (F(1, 12), F(5, 12), F(1, 8), F(3, 10), F(7, 12), F(-1, 12)):
        for f in ("sin", "tan"):
            if abs(k) < F(1, 2):
                a = valores_exactos.arco(f, valores_exactos._angulo(f, k))
                assert EV.valor_real(a, {}) == pytest.approx(float(k) * math.pi)
    assert valores_exactos.arco("cos", mvexpr_parser.parse("1/3")) is None
    assert sorted(rows("sen(x)*cos(x) = 1/4")) == ["x = 1/12·π + π·k,  k ∈ ℤ", "x = 5/12·π + π·k,  k ∈ ℤ"]


# -- funciones a trozos

@pytest.mark.parametrize("trozos, continua, derivable", [
    ([["x+1", "x<1"], ["x^2+1", "x>=1"]], "en todo su dominio", "salvo en x = 1"),
    ([["x+1", "x<1"], ["x^2+3", "x>=1"]], "salvo en x = 1 (salto finito)", "salvo en x = 1"),
    ([["sin(x)/x", "x!=0"], ["2", "x=0"]], "salvo en x = 0 (discontinuidad evitable)", "salvo en x = 0"),
    ([["sin(x)/x", "x!=0"], ["1", "x=0"]], "en todo su dominio", "en todo su dominio"),
    ([["x^2*sin(1/x)", "x!=0"], ["0", "x=0"]], "en todo su dominio", "en todo su dominio"),
    ([["1/(x-3)", "x<4"], ["x-3", "x>=4"]], "salvo en x = 3 (salto infinito)", "salvo en x = 3, x = 4"),
    ([["x", "x<=1"], ["1/x", "x>=1"]], "en todo su dominio", "salvo en x = 1"),
    ([["x^2", "x<=1"], ["1/x", "x>2"]], "en todo su dominio", "en todo su dominio"),
])
def test_continuidad_por_tramos(trozos, continua, derivable):
    r = lines("a_trozos", {"trozos": trozos})
    assert r[0] == "Continua: " + continua and r[1] == "Derivable: " + derivable


@pytest.mark.parametrize("trozos, letras, derivable, sale", [
    ([["k*x", "x<1"], ["x^2+1", "x>=1"]], ["k"], False, "Continua con: k = 2"),
    ([["x+a", "x<0"], ["b*x+1", "0<=x<2"], ["x^2", "x>=2"]], ["a", "b"], False, "Continua con: a = 1, b = 3/2"),
    ([["a*x+b", "x<1"], ["x^2", "x>=1"]], ["a", "b"], True, "Continua y derivable con: a = 2, b = -1"),
    ([["a^2*x", "x<=1"], ["a+x+1", "x>1"]], ["a"], False, "Continua con: a = -1 o a = 2"),
    ([["a*x", "x<1"], ["a*x+1", "x>=1"]], ["a"], False, "Continua con: ningún valor de las letras lo cumple"),
    ([["sin(a*x)/x", "x!=0"], ["2", "x=0"]], ["a"], False, "Continua con: a = 2"),
])
def test_letras_para_que_sea_continua(trozos, letras, derivable, sale):
    assert lines("a_trozos", {"trozos": trozos, "parametros": letras, "derivable": derivable})[0] == sale


@pytest.mark.parametrize("trozos, que", [([["x", "x<1"]], "dos parejas"), ([["x", "x<2"], ["1", "x>1"]], "se pisan"), ([["x", "x<=1"], ["3", "x>=1"]], "distintos"), ([["x", "hoy"], ["1", "x>1"]], "no se entiende"), ([["b*x", "x<1"], ["1", "x>=1"]], "«b»")])
def test_trozos_mal_dados(trozos, que):
    with pytest.raises(ValidationError, match=que):
        FT.lee(trozos, "x", [])


def test_frases_de_funciones_a_trozos():
    assert rows("k para que f(x) = k*x si x<1, x^2+1 si x>=1 sea continua")[0] == "Continua con: k = 2"
    assert rows("valores de a y b para que f(x) = {a*x+b si x<1; x^2 si x>=1} sea derivable")[0] == "Continua y derivable con: a = 2, b = -1"
    assert rows("estudia la continuidad de f(x) = x^2 si x ≤ 1, 2x en otro caso")[0] == "Continua: salvo en x = 1 (salto finito)"


# -- segundo grado con una letra

def test_discriminante_con_letra():
    r = lines("polinomios", {"calculo": "discriminante", "ecuacion": "x^2+m*x+4=0", "letra": "m"})
    assert r == ["b² − 4ac: m² - 16", "Una solución doble: m = -4 o m = 4", "Dos soluciones: m ∈ (−∞, -4) ∪ (4, +∞)", "Ninguna solución real: m ∈ (-4, 4)"]
    r = rows("valores de k para que k*x^2 - 4x + 1 = 0 tenga dos soluciones reales")
    assert "Una solución doble: k = 4" in r and "Dos soluciones: k ∈ (−∞, 4) y k ≠ 0" in r
    r = lines("polinomios", {"calculo": "discriminante", "ecuacion": "x^2-2*m*x+m^2+1=0", "letra": "m"})
    assert "Una solución doble: nunca" in r and "Ninguna solución real: con cualquier m" in r
    for mala in ("m*x+1=0", "x^3+m=0", "x^2+a*x+m=0"):
        with pytest.raises(ValidationError):
            solve("polinomios", {"calculo": "discriminante", "ecuacion": mala, "letra": "m"})


# -- dos sucesos, divisores y primos

def test_dos_sucesos():
    r = rows("P(A|B) si P(A)=0.3, P(B)=0.5, P(A∩B)=0.1")
    assert r[:4] == ["P(A|B): 1/5", "P(B|A): 1/3", "P(A∩B): 1/10", "P(A∪B): 7/10"]
    for datos, que in (({"A": "2"}, "entre 0 y 1"), ({"A": "0.5", "B": "0.4"}, "no basta"), ({"A": "0.5", "B": "0.4", "A∪B": "0.2"}, "no cuadran"), ({"A": "0.2", "B": "0.4", "A∩B": "0.3"}, "no cuadran|probable"), ({"A": "1/2", "B": "1/2", "A∩B": "1/4", "A∪B": "1/2"}, "no cuadran")):
        with pytest.raises(ValidationError, match=que):
            solve("probabilidad", {"calculo": "condicionada", "datos": datos})
    assert lines("probabilidad", {"calculo": "condicionada", "datos": {"A": "1/2", "B": "1/3", "A∩B": "1/6"}})[-1].startswith("¿Independientes?: sí")


def test_divisores_y_primos():
    assert rows("divisores de 36") == ["Divisores de 36: 1, 2, 3, 4, 6, 9, 12, 18, 36", "Cuántos: 9", "Suman: 91"]
    assert rows("números primos hasta 30")[0].endswith("2, 3, 5, 7, 11, 13, 17, 19, 23, 29")
    for op, n in (("divisores", 0), ("primos", 1), ("primos", 5000)):
        with pytest.raises(ValidationError):
            solve("modular", {"calculo": op, "n": n})


@pytest.mark.parametrize("text, sale", [
    ("polinomio de taylor de e^x en x=1 de orden 2", "e + e·(x - 1) + 1/2·e·(x - 1)²"), ("factor común de 6x^2 + 9x", "3·x·(2·x + 3)"), ("suma de (1/3)^n desde 0 a infinito", "3/2"),
    ("sum k^2 from 1 to n", "n·(2·n + 1)·(n + 1)/6"), ("sum 1/n^2 from 1 to 10", "1968329/1270080"), ("suma telescópica 1/(n(n+1))", "1"), ("laplace inversa 1/(s(s+1))", "-exp(-t) + 1"),
    ("seno de 30 grados", "1/2"), ("simplifica raíz de 72", "6·√2"), ("área del círculo de radio 3", "9·π"), ("volumen de la esfera de radio 2", "32/3·π"), ("cambio de base (1,2) a la base (1,1), (1,-1)", "(3/2, -1/2)"),
    ("valor medio de x^2 en [0,3]", "Valor medio: 1/3·∫_0^3 (x^2) dx = 3"), ("regla de la cadena sen(x^2)", "2·cos(x²)·x"),
])
def test_frases_de_examen(text, sale):
    assert rows(text)[0] == sale


def test_suma_uno_a_uno_contra_fracciones():
    total = sum(F(1, n * n) for n in range(1, 11))
    assert lines("serie", {"calculo": "suma_finita", "termino": "1/n^2", "desde": 1, "hasta": 10, "var": "n"}) == [f"{total}"]


def test_todo_lo_que_enseña_se_puede_volver_a_leer():
    for x in ({2: F(3, 4), 1: F(-1, 2)}, {6: F(1), 2: F(-1)}, {}):
        e = numeros_con_raices.expresion(x)
        assert numeros_con_raices.leer(mvexpr_parser.parse(mvexpr_presentacion.text(e))) == x
