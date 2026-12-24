"""La caja «Detectar»: lo que se escribe con palabras llega a la operación que es, y lo que no se entiende no se resuelve.

El motor lee una palabra suelta como un producto de letras; antes «dominio de ln(x − 1)» daba «d·o·m·i·n·i·o·d·e·ln(x − 1)» con la marca de
comprobado, y «∫ de 0 a π de sen²x dx» daba 0.
"""

import pytest

from academic_core.application import math_detect as D
from academic_core.application import math_solver as M


def solved(text: str) -> list[str]:
    g = D.detect(text)
    assert g, text
    s = M.solve(g[0].op, g[0].entry)
    assert s.seal["id"] == "ok", (text, s.seal)
    return [f"{r['label']}: {r['text']}" if r["label"] else r["text"] for r in s.rows]


@pytest.mark.parametrize(("text", "answer"), [
    # integrales: los límites delante, detrás o en LaTeX, y potencias que no son límites
    ("∫ de 0 a pi de sin(x)^2 dx", "1/2·π"), ("integral definida de 0 a 1 de x^2 dx", "1/3"), (r"\int_{0}^{\sqrt{2}} x\,dx", "1"), ("∫_0^1 x^2 dx", "1/3"),
    ("∫ x^3/(x^2-1) dx", "1/2·ln|x + 1| + 1/2·ln|x - 1| + 1/2·x²"), ("∫ x^2 dx", "x³/3"), ("∫ e^x*cos(2x) dx", "1/5·cos(2·x)·exp(x) + 2/5·exp(x)·sen(2·x)"), ("integral de 1/x^2 de 1 a infinito", "converge y vale 1"),
    # sumas
    ("∑_{n=1}^{oo} 1/n^2", "1/6·π² ≈ 1,64493406685"), (r"\sum_{k=1}^{n} k^2", "n·(2·n + 1)·(n + 1)/6"), ("suma de k desde k=1 hasta n", "n·(n + 1)/2"), ("suma de 1/n^2", "1/6·π² ≈ 1,64493406685"), ("suma de 2^k con k=0 hasta 10", "2047"),
    # derivadas; la r de «derivar» se quedaba dentro de la función
    ("derivar x^2*sen(x)", "cos(x)·x² + 2·sen(x)·x"), ("derivada parcial de x^2*y^3 respecto a x", "2·x·y³"), ("d^2/dx^2 sen(x)", "-sen(x)"),
    # aritmética
    ("5!", "120"), ("mcm(4, 6)", "12"), ("es primo 97", "97 es primo"), ("factoriza 360", "360 = 2^3·3^2·5"), ("20% de 50", "10"), ("log en base 2 de 8", "3"), ("raíz cúbica de 27", "3"), ("sen(30°)", "1/2"), ("binomial(10,3)", "120"), ("2^10 mod 7", "2^10 ≡ 2 (mod 7)"),
    ("inverso de 3 módulo 11", "3⁻¹ ≡ 4 (mod 11)"), ("combinaciones de 5 en 2", "10"),
    # vectores y campos
    ("producto vectorial de (1,2,3) y (0,1,1)", "u×v = (-1, -1, 1)"), ("producto escalar de (1,2,3) y (4,5,6)", "u·v = 32"), ("módulo de (3,4)", "|u| = 5"), ("divergencia de (x^2, y^2, z^2)", "∇·F = 2·x + 2·y + 2·z"), ("laplaciano de x^2+y^2", "∇²V: 4"),
    # matrices: con dos, el producto o el sistema; antes salía el determinante de la primera
    ("[1 2; 3 4]*[0 1; 1 0]", "[2, 1; 4, 3]"), ("[1 1; 1 0]^10", "[89, 55; 55, 34]"), ("resuelve [2 1; 1 -1] x = [5; 1]", "Compatible determinado: x = (2, 1)"), ("polinomio característico de [2 1; 1 2]", "p(λ) = λ^2 − 4·λ + 3"),
    # funciones
    ("dominio de ln(x-1)", "Dominio: (1, +∞)"), ("valor de x^2+1 para x=3", "10"), ("f(x)=x^2; f(3)", "9"), ("raíces de x^2-5x+6", "x = 2"), ("desarrolla (a+b)^2", "a² + 2·a·b + b²"),
    # transformadas y complejos
    ("transformada inversa de laplace de 1/(s^2+1)", "sen(t)"), ("transformada z de n*(1/2)^n", "2·z/(2·z - 1)²"), ("convierte 3+4i a polar", "5·(cos(arctan(4/3)) + i·sen(arctan(4/3)))"),
    # desigualdades y datos en dos puntos
    ("1<x+2<5", "(-1, 3)"), ("x>1, x<5", "(1, 5)"), ("y''+y=0, y(0)=0, y(pi/2)=1", "y = sin(x) (solución única: determinante 1 ≠ 0)"),
])
def test_what_is_asked_with_words(text: str, answer: str) -> None:
    assert solved(text)[0] == answer


def test_the_tangent_line_comes_as_a_line() -> None:
    assert "Recta tangente: y = 2·x - 1" in solved("recta tangente a la curva y=x^2 en el punto x=1")
    assert "Derivada en x = 2: 12" in solved("f'(2) si f(x)=x^3")
    assert "Recta normal: x = 0" in solved("recta normal a x^2 en 0")


def test_a_probability_with_its_law() -> None:
    assert "P(X<=3): 406006699/625000000" in solved("P(X<=3) con X ~ B(10, 0.3)")
    normal = D.detect("P(3<X<7) con X ~ N(5,2)")[0]
    assert normal.entry["parametros"] == {"mu": 5, "sigma": 2} and "desviación típica" in normal.why


@pytest.mark.parametrize("text", ["hola que tal", "quiero aprobar matematicas", "∫∫ x*y dx dy", "¡Hola!", "el perro de san roque", "calcula 3 cosas de 0 a pi"])
def test_what_is_not_understood_is_not_solved(text: str) -> None:
    assert D.detect(text) == []


def test_a_system_with_a_parameter() -> None:
    g = D.detect("x + a y = 1; x - y = 2")[0]
    assert g.op == "lineal" and g.entry["matriz"] == [[1, "a"], [1, -1]] and g.entry["b"] == [1, 2] and "x, y" in g.why


def test_every_example_of_the_box_works() -> None:
    for text in D.EXAMPLES:
        assert solved(text), text
