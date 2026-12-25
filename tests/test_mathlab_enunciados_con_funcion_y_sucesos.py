# SPDX-License-Identifier: MIT
"""«Sea f(x) = …. Halle…», varios sucesos a la vez, tres grupos contados, encuestas y funciones a trozos con su dominio y sus asíntotas."""

from __future__ import annotations

import itertools
import random
from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.application.math_phrases_statement import rewritten


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok", r.seal
    return {f["label"]: f["text"] for f in r.rows}, r


@pytest.mark.parametrize(("texto", "etiqueta", "sale"), [
    ("Sea la función f(x) = x²-4x+3. Calcula el área entre la gráfica de f(x) y el eje horizontal en el intervalo [0, 3]", "Área", "8/3"),
    ("Considere la función real de variable real f(x) = x³-3x. Halle los extremos relativos de f(x)", "Extremos relativos", "máximo relativo en (-1, 2); mínimo relativo en (1, -2)"),
    ("Dada la función f(x) = x·e^x, halle la recta tangente a la gráfica de f(x) en x = 0", "Recta tangente", "y = x"),
    ("Sea f(x) = ln(x)/x. Determine el dominio de f", "Dominio", "(0, +∞)"),
    ("Sea f(x)=x³-3x+2. Calcula la integral de f(x) entre 0 y 2", "", "2"),
    ("Sea la función f(x) = x²·e^(-x). Estudie sus intervalos de crecimiento y decrecimiento", "Crece en", "(0, 2)"),
    ("Dada la función f(x) = 3x²+2x, halla la primitiva F(x) que cumple F(1) = 5", "f(x)", "x³ + x² + 3"),
    ("Sea f(x)=x²+ax+3. ¿Para qué valores de a es f'(1) positiva?", "a", "(-2, +∞)"),
    ("Sea f(x)=x²+1. Calcula f'(3)", "Derivada en x = 3", "6"),
    ("Dada f(x) = (x²-1)/(x²+1). Calcule f'(x)", "", "4·x/(x² + 1)²"),
    ("Sean f(x)=x² y g(x)=2x. Halle el área entre f(x) y g(x)", "Área", "= 4/3"),
    ("Dada la función f(x) = x³ + ax² + bx + c. Halle a, b y c para que pase por (0,1) y tenga un mínimo en (1,0)", "f(x)", "x³ - x² - x + 1"),
    ("Sea la función de costes C(x) = x² - 10x + 40. ¿Cuántas unidades hacen mínimo el coste?", "Extremos relativos", "mínimo relativo en (5, 15)"),
    ("Sea f(x) = 3/x. ¿Es continua en x = 0?", "Discontinuidades", "x = 0 (infinita (asíntota vertical))"),
    ("Considere la función f(x) = x² - 6x + 8. Calcule el valor máximo y el mínimo de f en [0, 4]", "", "absoluto"),
    ("matriz A = [1, 2; 3, 4], B = [1,0; 0,2]. Calcule la matriz C·B siendo C = A - 2I", "", "[-1, 4; 3, 4]"),
    ("plano tangente a z=x²+y² en (1,1)", "Plano tangente", "z = 2·x + 2·y - 2"),
])
def test_la_funcion_se_define_y_luego_se_pregunta(texto, etiqueta, sale):
    assert sale in _sale(texto)[0][etiqueta]


def test_varias_preguntas_dan_varias_propuestas_y_se_dice_la_que_no_se_entiende():
    base = "Sea f(x)=x³-3x. a) Halle el dominio. b) Calcule sus extremos relativos. c) "
    bien = math_detect.detect(base + "Obtenga las asíntotas")
    assert [g.why[:10] for g in bien] == ["Apartado a", "Apartado b", "Apartado c"]
    raro = base + "Explique qué le pasa a un ganadero"
    dos = math_detect.detect(raro)
    assert [g.why[:10] for g in dos] == ["Apartado a", "Apartado b"] and math_detect.unread(raro, dos) == ("c",)


def test_dos_preguntas_en_la_misma_frase_no_pierden_ninguna():
    """Antes se contestaba solo la integral, con el sello de verificado y sin decir nada de la derivada."""
    g = math_detect.detect("Sea f(x) = x²-2x. Halle la derivada de f(x) en x = 3 y la integral de f(x) entre 0 y 3")
    assert [x.op for x in g] == ["derivar", "integrar"]
    datos = "Sean A y B dos sucesos con P(A)=0,5, P(B|A)=0,4 y P(A∪B)=0,7. Calcule P(B) y "
    assert set(_sale(datos + "diga si son independientes")[0]) == {"P(B)", "¿Independientes?"}
    assert math_detect.detect(datos + "la probabilidad de que llueva") == []


def test_el_area_entre_ambas():
    assert "= 4/3" in _sale("Sea f(x) = x² y la recta y = 2x. Halle el área entre ambas")[0]["Área"]
    assert "= 64/3" in _sale("Dadas las funciones f(x) = x² - 4 y g(x) = 4 - x². Calcule el área del recinto limitado por ambas gráficas")[0]["Área"]      # ∫ (8 − 2x²) de −2 a 2
    assert math_detect.detect("Sea f(x) = x² y la recta y = 2x. Halle el área entre ambas y el eje") == []


def test_independientes_dicho_al_final():
    assert _sale("P(A)=0,4 y P(B)=0,5 independientes. P(A∪B)")[0]["P(A∪B)"] == "7/10 = 0,7"
    assert math_detect.detect("P(A)=0,4 y P(B)=0,5 no independientes. P(A∪B)") == []


def test_con_dos_funciones_hay_que_nombrar_las_dos():
    assert rewritten("Sean f(x)=x² y g(x)=2x. Halle el dominio de f(x)") == []


def test_no_se_toca_lo_que_no_es_un_enunciado():
    assert rewritten("f(x) = x²") == [] and rewritten("Sea f(x) = 1 si x < 0, 2 si x > 0. Halle el dominio") == []


@pytest.mark.parametrize(("texto", "etiqueta", "sale"), [
    ("dominio de x² si x<0, 1/(x-1) si x>=0", "Dominio", "(−∞, 1) ∪ (1, +∞)"),
    ("Sea f(x) = ln(x) si x < 2, 1/(x-3) si x ≥ 2. Determine el dominio", "Dominio", "(0, 3) ∪ (3, +∞)"),
    ("Sea f(x) = ln(x) si x < 2, 1/(x-3) si x ≥ 2. Calcula las asíntotas", "Asíntotas", "vertical x = 3 (por la izquierda → −∞, por la derecha → +∞); vertical x = 0 (por la derecha → −∞); horizontal y = 0 en +∞"),
    ("asíntotas de e^x si x<0, x²/(x+1) si x>=0", "Asíntotas", "horizontal y = 0 en −∞; oblicua y = x - 1 en +∞"),
    ("Sea la función f(x) = 1/x si x < 0, sqrt(x) si 0 ≤ x < 4, 2x-6 si x ≥ 4. Calcule sus asíntotas", "Asíntotas", "vertical x = 0 (por la izquierda → −∞); horizontal y = 0 en −∞"),
])
def test_dominio_y_asintotas_a_trozos(texto, etiqueta, sale):
    assert _sale(texto)[0][etiqueta] == sale


# -- sucesos: el oráculo reparte la probabilidad entre los ocho casos y suma
@pytest.mark.parametrize("semilla", range(12))
def test_tres_sucesos_contra_un_reparto_conocido(semilla):
    azar = random.Random(semilla)
    pesos = [azar.randint(1, 9) for _ in range(8)]
    casos = dict(zip(itertools.product((0, 1), repeat=3), (Fraction(w, sum(pesos)) for w in pesos)))
    p = lambda pred: sum((v for c, v in casos.items() if pred(*c)), Fraction(0))  # noqa: E731
    datos = {"P(C)": p(lambda a, b, c: c), "P(A|C)": p(lambda a, b, c: a and c) / p(lambda a, b, c: c), "P(A|no C)": p(lambda a, b, c: a and not c) / p(lambda a, b, c: not c),
             "P(B)": p(lambda a, b, c: b), "P(A∪B)": p(lambda a, b, c: a or b)}
    r = math_solver.solve("probabilidad", {"calculo": "sucesos", "datos": "; ".join(f"{k} = {v}" for k, v in datos.items()), "pide": "C|A; A∩B; no A∩no B; A-B"})
    quiere = [p(lambda a, b, c: a and c) / p(lambda a, b, c: a), p(lambda a, b, c: a and b), p(lambda a, b, c: not a and not b), p(lambda a, b, c: a and not b)]
    assert [Fraction(f["text"].split(" ")[0]) for f in r.rows] == quiere


@pytest.mark.parametrize(("datos", "pide", "dice"), [
    ("P(A)=0,3; P(B)=0,2", "A∪B", "faltan datos"), ("P(A)=0,1; P(A∪B)=0,05", "A∩B", "se contradicen"), ("P(A)=0,6; P(B)=0,7; P(A∩B)=0,2", "A", "se contradicen"),
    ("P(A)=1,2; P(B)=0,1", "A", "entre 0 y 1"), ("P(A)=0; P(B)=0,1", "B|A", "no se puede condicionar"),
])
def test_sucesos_imposibles_o_sin_datos(datos, pide, dice):
    with pytest.raises(Exception, match=dice):
        math_solver.solve("probabilidad", {"calculo": "sucesos", "datos": datos, "pide": pide})


@pytest.mark.parametrize(("texto", "etiqueta", "sale"), [
    ("Sean A y B dos sucesos incompatibles con P(A)=0,3 y P(B)=0,5. Calcula P(A∪B)", "P(A∪B)", "4/5 = 0,8"),
    ("P(A)=0,5, P(B)=0,4 y P(C)=0,3, siendo A, B y C independientes. Calcula P(A∪B∪C)", "P(A∪B∪C)", "79/100 = 0,79"),
    ("P(A)=0,3, P(B)=0,5, P(A∩B)=0,1. Calcula la probabilidad de que no ocurra A ni B", "P(no A∩no B)", "3/10 = 0,3"),
    ("El 50% de los tornillos los hace la máquina A, el 30% la B y el 20% la C. Son defectuosos el 2% de los de la A, el 3% de los de la B y el 4% de los de la C. Calcula la probabilidad de que un tornillo sea defectuoso", "P(defectuosos)", "27/1000"),
    ("En un estudio participan un 30 % de estudiantes de Humanidades, un 45 % de estudiantes de Ciencias y un 25 % de estudiantes de Derecho. En Humanidades el 15 % de los estudiantes utilizan la IA, en Ciencias el 5 % y en Derecho el 25 %. "
     "Si un estudiante no utiliza la IA, calcula la probabilidad de que sea de Derecho", "P(derecho | no utilizan ia)", "25/116"),        # 0,25·0,75/0,87
    ("El 60% de los clientes son jóvenes, el 30% adultos y el resto jubilados. Si es joven, paga con tarjeta el 80% de las veces; si es adulto, el 50%; si es jubilado, el 10%. ¿Cuál es la probabilidad de que un cliente pague con tarjeta?", "P(paga con tarjeta)", "16/25"),
    ("Se pregunta a 400 personas y 240 dicen que sí. Calcula el intervalo de confianza al 95% para la proporción de personas que dicen que sí", "Intervalo", "0,5519908832; 0,6480091168"),
    ("¿qué tamaño de muestra hace falta para estimar la media con un error de 2 si la desviación típica es 10 y la confianza del 95 %?", "Tamaño de la muestra", "97"),     # (1,96·10/2)² = 96,04
])
def test_contado_con_palabras(texto, etiqueta, sale):
    assert _sale(texto)[0][etiqueta] == sale


@pytest.mark.parametrize("texto", [
    "De 500 votantes, el 40 % vota a A y el 35 % a B. Intervalo de confianza al 95 % para la proporción de los que votan",
    "El 60% son jóvenes y el 30% adultos. Si es joven paga con tarjeta el 80%. ¿Cuál es la probabilidad de que pague con tarjeta?",
])
def test_si_no_esta_claro_no_se_propone(texto):
    assert not [g for g in math_detect.detect(texto) if g.op in ("intervalo_confianza", "probabilidad")]
