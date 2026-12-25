# SPDX-License-Identifier: MIT
"""PAU de Matemáticas Aplicadas a las Ciencias Sociales II, universidades públicas de Madrid, curso 2025-2026: un examen modelo con sus soluciones.

Fuente: UAM, «maccss-ii-rep3» (https://www.uam.es/uam/media/doc/1606874150652/maccss-ii-rep3.pdf), con el apartado «SOLUCIONES» en el mismo PDF.
Cada apartado se escribe como en el enunciado y pasa por lo mismo que usa la pantalla, «Detectar» y la calculadora. Las rayas de suceso contrario del
PDF se escriben «no C», y las fórmulas dibujadas en dos pisos, en una línea.

Tolerancias: texto exacto si la respuesta es exacta; media unidad de la última cifra impresa si es decimal; las dos respuestas con λ se comparan con
la fórmula oficial en varios λ y x (1e-9), porque la misma expresión se puede escribir de varias maneras.
"""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application import math_detect, math_solver

VIVIENDA = ("El barómetro de octubre de 2025 del Centro de Investigaciones Sociológicas (CIS) recoge las entrevistas realizadas a una muestra de 4029 personas. La Pregunta 10R plantea al entrevistado: "
            "“¿Cuál es, a su juicio, el principal problema que existe actualmente en España? ¿Y el segundo? ¿Y el tercero?” De los 333 entrevistados entre 18 y 24 años, un 35,5 % mencionan como alguno de "
            "los tres problemas “la vivienda”, un 26,7 % “la inmigración” y un 25,1 % “los problemas relacionados con la calidad del empleo”. En los barómetros de septiembre y julio de 2025, “la vivienda” fue "
            "mencionada como respuesta a la Pregunta 10R por el 31,9 % y el 29,3 % de los jóvenes en la misma franja de edad, respectivamente. ")
F1 = "Considere la función real de variable real f(x) = x(1 − x²) + e^(−λx), donde λ es un parámetro real sin especificar. "
F2 = "Sea la función real de variable real definida por f(x) = (x+2)/(x−2)² si x < 0, (x²+x³)/(x²+1) si x ≥ 0. "
AB = "Considere las siguientes matrices: A = [1/2, 1, 3/2; 1, 1/2, 1; 3/2, 1, 1/2] y B = [1, 0, 0; 0, 1/2, 0; 0, 0, 1/4]. "
S = "Considere la región S del plano delimitada por las siguientes restricciones: x ≤ 6, 3y − 2x ≤ 10, 3y ≥ 2 − 2x, x ≤ 10 − y, y ≥ x − 6. "
ABC = ("Sean A, B y C tres sucesos de los que se conoce la siguiente información: P(A) = 0,4, P(B) = 0,6, P(C) = 0,5, P(A | C) = 0,6, P(B | C) = 0,8, P(A ∩ B | C) = P(A | C)P(B | C), P(A ∩ B | no C) = 0,08. ")
TEST = ("En un laboratorio farmacéutico se realiza un test de control de calidad para detectar productos defectuosos antes de su distribución. Se conoce la siguiente información: El 3 % de los productos presenta un "
        "defecto grave, el 7 % un defecto leve y el resto no presenta defectos. Si el defecto es grave, el test da positivo el 98 % de las veces. Si el defecto es leve, el test da positivo el 80 % de las veces. "
        "Si el producto no tiene defectos, el test da positivo el 5 % de las veces. ")

#: (apartado, lo que se escribe, etiqueta de la fila, respuesta oficial)
CASOS = (
    ("1a", VIVIENDA + "Calcule el intervalo de confianza al 95 % para la proporción de jóvenes de 18 a 24 años que consideran la vivienda como uno de los tres principales problemas de España en octubre de 2025.", "Intervalo", (0.3036, 0.4064)),
    ("1b", "Para el barómetro de noviembre se desea volver a estimar la proporción de jóvenes de 18 a 24 años que consideran la vivienda como uno de los tres principales problemas de España. Se quiere que esta estimación tenga un margen de "
           "error de cinco puntos porcentuales y un nivel de confianza del 97 %. Calcule el tamaño de muestra que sería necesario asumiendo que la proporción es p = 0,355.", "Tamaño de la muestra", "432"),
    ("2.1a", F1 + "Calcule F(x), la primitiva de f(x), tal que F(0) = 1.", "f(x)", lambda x, k: x ** 2 / 2 - x ** 4 / 4 - math.exp(-k * x) / k + (k + 1) / k),
    ("2.1b", F1 + "Obtenga el área entre la curva de f(x) y el eje horizontal en el intervalo [0, 1].", "", lambda x, k: 1 / 4 + (1 - math.exp(-k)) / k),
    ("2.1c", F1 + "¿Para qué valores de λ es f′(0) positiva?", "λ", "(−∞, 1)"),
    ("2.2a", F2 + "Determine razonadamente el dominio de f(x).", "Dominio", "ℝ"),
    ("2.2b", F2 + "Estudie la continuidad de f(x) en x = 0.", "En x = 0", "por la izquierda 1/2, por la derecha 0, f = 0"),
    ("2.2b", F2 + "Estudie la continuidad de f(x) en x = 0.", "Continua", "salvo en x = 0 (salto finito)"),
    ("2.2c", F2 + "Calcule la asíntota de f(x) cuando x → −∞.", "Asíntotas", "horizontal y = 0 en −∞; oblicua y = x + 1 en +∞"),
    ("2.2d", F2 + "Calcule la asíntota de f(x) cuando x → +∞.", "Asíntotas", "horizontal y = 0 en −∞; oblicua y = x + 1 en +∞"),
    ("3.1a", AB + "Calcule la matriz X en la ecuación matricial AXB = A + B.", "X", "[1/4, 1, 1/4; 1, 0, 1; 1/4, 1, 13/4]"),
    ("3.1b", AB + "Calcule el determinante |C²B|, siendo C = 2(A⁻¹)ᵗ", "", "8"),
    ("3.2a", S + "Calcule las coordenadas de los vértices de S y represente gráficamente la región S.", "VÉRTICES", {(4, 6), (6, 4), (6, 0), (4, -2), (-2, 2)}),
    ("3.2b", S + "Se desea minimizar el triple de y menos la mitad de x en S. Indique el valor mínimo y el punto de la región en el cual se alcanza.", "Mínimo", "-8, en x = 4, y = -2"),
    ("4.1a", ABC + "Determine si A y B son independientes.", "¿Independientes?", "no: P(A)·P(B) = 6/25, y P(A∩B) = 7/25"),        # 0,24 y 0,28
    ("4.1b", ABC + "Determine la probabilidad de que C ocurra sabiendo que A y B ocurrieron.", "P(C|A∩B)", 0.8571),
    ("4.2a", TEST + "Calcule la probabilidad de que el test de un producto seleccionado al azar dé negativo.", "P(negativo)", 0.8696),
    ("4.2b", TEST + "Si el test de un producto ha dado positivo, calcule la probabilidad de que el defecto sea grave.", "P(grave | positivo)", 0.2255),
)


def _numero(texto: str) -> float:
    t = re.split(r"\s*[=≈]\s*", texto)[0].replace(",", ".")
    a, _s, b = t.partition("/")
    return float(a) / float(b or 1)


def _vale(texto: str, x: float, k: float) -> float:
    """Lo que escribe el motor, con números: «-exp(-x·λ)/λ + 1/2·x² + (1 + λ)/λ»."""
    t = texto.replace("·", "*").replace("²", "**2").replace("⁴", "**4").replace("λ", "k")
    assert re.fullmatch(r"[-+*/() .\dxk]*(?:exp[-+*/() .\dxk]*)*", t), t
    return eval(t, {"__builtins__": {}}, {"exp": math.exp, "x": x, "k": k})  # noqa: S307 - solo cuentas, comprobado arriba


@pytest.mark.parametrize(("apartado", "texto", "etiqueta", "oficial"), CASOS, ids=[f"{c[0]}-{c[2] or 'valor'}" for c in CASOS])
def test_el_motor_da_la_respuesta_oficial(apartado, texto, etiqueta, oficial):
    propuestas = math_detect.detect(texto)
    assert propuestas, f"{apartado}: no se entiende el enunciado"
    r = math_solver.solve(propuestas[0].op, propuestas[0].entry)
    assert r.seal["id"] == "ok", r.seal
    if etiqueta == "VÉRTICES":
        fila = next(f["text"] for f in r.rows if f["label"] == "Vértices")
        assert {(int(a), int(b)) for a, b in re.findall(r"\((-?\d+), (-?\d+)\)", fila)} == oficial
        assert fila.count("(") == 5 and r.curves, "también se dibuja"
        return
    fila = next(f["text"] for f in r.rows if f["label"] == etiqueta)
    if callable(oficial):
        for x in (-1.3, 0.0, 0.7, 2.1):
            for k in (-1.7, 0.4, 1.0, 3.2):
                assert _vale(fila, x, k) == pytest.approx(oficial(x, k), rel=1e-9, abs=1e-9)
    elif isinstance(oficial, str):
        assert fila == oficial
    elif isinstance(oficial, tuple):
        assert [float(v.replace(",", ".")) for v in fila.strip("()[]").split("; ")] == pytest.approx(list(oficial), abs=5e-5)
    else:
        assert _numero(fila) == pytest.approx(oficial, abs=5e-5)


def test_estan_los_17_apartados():
    assert len({c[0] for c in CASOS}) == 17
