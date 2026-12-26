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
    ("derivar x^2*sen(x)", "x·(x·cos(x) + 2·sen(x))"), ("derivada parcial de x^2*y^3 respecto a x", "2·x·y³"), ("d^2/dx^2 sen(x)", "-sen(x)"),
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


@pytest.mark.parametrize(("text", "answer"), [
    # con una condición, en un punto o en una dirección
    ("máximos y mínimos de x^2+y^2 con x+y=1", "(1/2, 1/2): f = 1/2, mínimo relativo"), ("maximiza x*y sujeto a x+y=10", "(5, 5): f = 25, máximo relativo"), ("derivada direccional de x^2*y en (1,2) en la dirección (3,4)", "16/5"),
    ("gradiente de x^2*y en (1,2)", "Gradiente en el punto: (4, 1)"), ("plano tangente a z=x^2+y^2 en (1,1)", "Plano tangente: z = 2·x + 2·y - 2"), ("plano tangente a z=x^2+y^2 en (1,1,2)", "Plano tangente: z = 2·x + 2·y - 2"),
    # otra forma de lo mismo
    ("fracciones simples de 1/(x^2-1)", "-1/(2·(x + 1)) + 1/(2·(x - 1))"), ("descompón (x+1)/(x^2-4) en fracciones simples", "1/(4·(x + 2)) + 3/(4·(x - 2))"), ("completar cuadrados x^2+6x+5", "(x + 3)² - 4"),
    ("función inversa de 2x+3", "f⁻¹(x): (x - 3)/2"), ("composición de x^2 y x+1", "(x + 1)²"), ("racionaliza 1/(1+sqrt(2))", "√2 - 1"), ("2sen²x - 1 = 0", "x = 1/4·π + 1/2·π·k,  k ∈ ℤ"),
    # números
    ("convierte 255 a binario", "255 en base 2 es 11111111"), ("FF de hexadecimal a decimal", "FF en base 16 es 255 en base 10"), ("e^(i*pi)", "-1"), ("conjugado de 2-3i", "2 + 3i"), ("argumento de 1+i", "Argumento: 1/4·π"), ("raíces cúbicas de 8i", "√3 + i"),
    ("autovectores de [2 0; 0 3]", "λ = 2: (1, 0)"), ("regresión lineal de (1,2),(2,3),(3,5)", "Recta de Y sobre X: y = 1/3 + 1,5·x"),
    # series, áreas y diferenciales
    ("radio de convergencia de x^n/n", "R = 1"), ("serie de fourier de x en [-pi, pi]", "bₙ = -2*(-1)^n/n"), ("(x^2+y^2)dx + 2xy dy = 0", "x*y^2 + 1/3*x^3 = C"),
    # geometría
    ("recta que pasa por (1,2) y (3,6)", "Recta: y = 2·x"), ("plano que pasa por (1,0,0), (0,1,0) y (0,0,1)", "Plano: x + y + z - 1 = 0"), ("distancia de (1,2) a la recta 3x+4y=1", "Distancia: 2"), ("distancia del punto (1,2,3) al plano x+2y-z=3", "Proyección: (7/6, 7/3, 17/6)"),
    ("paralela a y=2x+1 que pasa por (0,3)", "Paralela por el punto: 2·x - y + 3 = 0"), ("intersección de las rectas y=2x+1 y y=-x+4", "Punto de corte: (1, 3)"), ("focos de la elipse x^2/9+y^2/4=1", "Focos: (√5, 0), (-√5, 0)"), ("x^2+y^2=9", "Radio: 3"), ("y^2=8x", "Directriz: x = -2"),
])
def test_asked_another_way(text, answer):
    assert answer in solved(text)


@pytest.mark.parametrize(("text", "start"), [
    ("área entre y=x^2 y y=x", "Área: ∫_0^1 (x - x^2) = 1/6"), ("convergencia de sum 1/n", "diverge"), ("converge la serie 1/n!", "converge absolutamente"),
])
def test_asked_another_way_long_answers(text, start):
    assert any(r.startswith(start) for r in solved(text))


@pytest.mark.parametrize("text", ["y = x^2", "y = 2x + 1", "x^3 + y^3 = 6xy", "y = sen(x)", "x + y = 3", "x^2 = 9"])
def test_not_everything_with_an_equals_sign_is_a_conic(text):
    """Una cónica pide un cuadrado en x o en y con las dos letras; lo de siempre sigue yendo a donde iba."""
    first = D.detect(text)[0]
    assert first.op != "geometria", first


def test_a_conic_is_drawn_with_the_same_scale_on_both_axes():
    g = D.detect("x^2+y^2=9")[0]
    s = M.solve(g.op, g.entry)
    assert s.equal and max(s.curves[0][1]) == pytest.approx(3) and max(s.curves[0][2]) == pytest.approx(3)
    assert not M.solve("estudio", "x^2").equal


@pytest.mark.parametrize(("text", "answer"), [
    ("derivada n-ésima de e^(2x)", "Derivada de orden n: 2^n·exp(2·x)"), ("int x^2 dx from 0 to 3", "9"), ("calcula la integral de 1/(1+x^2) entre 0 e infinito", "converge y vale 1/2·π"), ("límite por la derecha de 1/x en 0", "+∞"),
    ("despeja t en v = v0 + a*t", "t = (v - v0)/a"), ("resuelve log2(x) + log2(x-2) = 3", "x = 4"), ("z^2 + 1 = 0", "z = i"), ("x^2+1=0 en los complejos", "x = -i"), ("L{t^2}", "2/s³"), ("desarrollo en serie de sen(x)", "x - 1/6·x³ + 1/120·x⁵"),
    # probabilidad
    ("P(X<=2) si X es Poisson de media 3", "P(X<=2): 17/2*e^(-3)"), ("P(X>70) con X normal de media 65 y desviación 5", "P(X>70): 1 − Φ(1) ≈ 0,1586552539"), ("P(X<2) con X normal de media 1 y varianza 4", "P(X<2): Φ(0,5) ≈ 0,6914624613"),
    ("P(Z < 1.96)", "P(X<1.96): Φ(1,96) ≈ 0,9750021049"), ("X ~ N(0,1), P(X>1)", "P(X>1): 1 − Φ(1) ≈ 0,1586552539"), ("probabilidad de sacar 3 caras en 5 lanzamientos", "P(X=3): 5/16"), ("C(10,3)", "120"),
    # métodos numéricos y cuentas
    ("interpola (0,1), (1,3), (2,7)", "P(x) = x^2 + x + 1"), ("regla de tres 3 es a 5 como 6 es a x", "x = 10"), ("suma de los 100 primeros números", "5050"), ("suma de los primeros n números impares", "n²"), ("serie geométrica de razón 1/2", "2"),
    ("resto de x^3-1 entre x-2", "resto: 7"), ("3/4 de 200", "150"), ("convierte 180 grados a radianes", "π"), ("pi/4 en grados", "45"),
    # vectores, matrices y varias variables
    ("2*[1 2; 3 4]", "[2, 4; 6, 8]"), ("[1 2; 3 4] - [1 0; 0 1]", "[0, 2; 3, 3]"), ("son linealmente independientes (1,2,3), (4,5,6), (7,8,9)", "Respuesta: linealmente dependientes"), ("base ortonormal de (3,4), (1,0)", "Base ortonormal: (3/5, 4/5), (4/5, -3/5)"),
    ("integral doble de x*y en [0,1]x[0,2]", "1"), ("integral doble de x en [0,1]x[0,3]", "3/2"), ("integral triple de x*y*z en [0,1]x[0,1]x[0,1]", "1/8"), ("integral de línea de (y, x) entre (0,0) y (1,1)", "∫ F·dr: 1"), ("potencial de (2x*y, x^2)", "φ = x^2*y + C"),
    ("derivada parcial respecto de y de x*y^2", "2·x·y"), ("jacobiano de (r*cos(t), r*sin(t))", "[cos(t), -sin(t)*r; sin(t), cos(t)*r]"),
])
def test_exam_wordings(text, answer):
    assert answer in solved(text)


@pytest.mark.parametrize(("text", "op"), [("newton raphson x^3 - x - 2 = 0 desde 1.5", "metodo_numerico"), ("bisección de cos(x) - x en [0,1]", "metodo_numerico"), ("trapecio de x^2 entre 0 y 1 con 4 intervalos", "metodo_numerico"), ("método de la secante para x^2-2 entre 1 y 2", "numericos")])
def test_numerical_methods_say_they_are_approximate(text, op):
    g = D.detect(text)[0]
    assert g.op == op and M.solve(g.op, g.entry).seal["id"] == "warn"


def test_the_trapezoid_rule_bounds_its_error_when_the_second_derivative_is_constant():
    g = D.detect("trapecio de x^2 entre 0 y 1 con 4 intervalos")[0]
    assert "error ≤ 0,0104" in M.solve(g.op, g.entry).rows[0]["text"]


@pytest.mark.parametrize(("text", "natural", "ten"), [("log(100)", "ln(100)", "2"), ("log 100", "ln(100)", "2"), ("log(x)=2", "x = e^2", "x = 100"), ("log(2,8)", "3", None), ("ln(x)=2", "x = e^2", None)])
def test_log_without_a_base_offers_both_readings(text, natural, ten):
    found = D.detect(text)
    assert M.solve(found[0].op, found[0].entry).rows[0]["text"] == natural
    other = [g for g in found if "base 10" in g.why]
    assert ("neperiano" in found[0].why) == bool(other) == (ten is not None)
    if other:
        assert M.solve(other[0].op, other[0].entry).rows[0]["text"] == ten


@pytest.mark.parametrize(("text", "answer"), [
    ("autovectores de [0 -1; 1 0]", "λ = i: (i, 1)"), ("integral doble de x*y sobre el triángulo (0,0), (1,0), (1,1)", "1/8"), ("integral doble de x^2+y^2 en el círculo de radio 2", "8*pi"), ("integral triple de x^2+y^2 en la esfera de radio 1", "8/15*pi"),
    ("flujo de (x,y,z) a través de la esfera de radio 2", "∭ ∇·F dV: 32*pi ≈ 100,530964915"), ("probabilidad de obtener suma 7 con dos dados", "Probabilidad: 1/6"), ("combinaciones de 8 elementos de 3 en 3", "56"),
    ("variaciones con repetición de 4 elementos tomados de 2 en 2", "16"), ("interés compuesto 1000 al 5% durante 3 años", "C = 1157,63"), ("interés simple de 250000 € al 3,5 % en 10 años", "C = 337500,00"),
    ("resuelve x' = y, y' = -x, x(0)=1, y(0)=0", "y(t): -sen(t)"),
])
def test_more_exam_wordings(text, answer):
    assert answer in solved(text)


@pytest.mark.parametrize("text", ["x'=x*y; y'=x", "x'=x+y+1; y'=x", "x' = y; y' = x; x(0) = 1"])
def test_a_system_that_does_not_fit_is_not_half_read(text):
    assert all(g.op != "edo" or g.entry.get("calculo") != "sistema" for g in D.detect(text) if isinstance(g.entry, dict))


def test_limits_said_in_any_order():
    for text, want in {
        "límite cuando x tiende a 0 de sin(3x)/x": ("sin(3x)/x", "x", "0", None), "calcula el límite cuando x tiende a infinito de (2x+1)/(x-3)": ("(2x+1)/(x-3)", "x", "oo", None),
        "límite por la izquierda cuando x tiende a 1 de 1/(x-1)": ("1/(x-1)", "x", "1", "-"), "límite cuando x tiende a 1 por la derecha de 1/(x-1)": ("1/(x-1)", "x", "1", "+"),
        "limite en x=2 de (x^2-4)/(x-2)": ("(x^2-4)/(x-2)", "x", "2", None), "límite de (x^2-1)/(x-1) cuando x se acerca a 1": ("(x^2-1)/(x-1)", "x", "1", None),
        "¿hacia qué tiende (2n+1)/(n+3)?": ("(2n+1)/(n+3)", "n", "oo", None), "límite cuando x tiende a menos infinito de e^x": ("e^x", "x", "-oo", None),
        "cuánto vale (x^2-1)/(x-1) cuando x se acerca a 1": ("(x^2-1)/(x-1)", "x", "1", None), "límite cuando x tiende a 0+ de ln(x)": ("ln(x)", "x", "0", "+"),
    }.items():
        (g, *_rest) = D.detect(text)
        assert (g.op, g.entry["expr"], g.entry["var"], g.entry["punto"], g.entry.get("lado")) == ("limite", *want), text
    for text in ("límite elástico de un muelle", "la temperatura tiende a 20 grados", "x→0", "límite de velocidad 120 km/h"):
        assert not [g for g in D.detect(text) if g.op == "limite"], text
