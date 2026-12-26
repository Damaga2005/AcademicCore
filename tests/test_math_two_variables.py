# SPDX-License-Identifier: MIT
"""Dos variables: las rectas de regresión, estimar un valor y otros ajustes, contra scipy y numpy; y cómo se piden con palabras."""

import math
import random

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.application.math_phrases_two_variables import two_variables
from academic_core.errors import AcademicCoreError

np = pytest.importorskip("numpy")
st = pytest.importorskip("scipy.stats")


def value(text):
    text = text.replace("−", "-").replace(",", ".").replace("≈", "").strip()
    top, _slash, low = text.partition("/")
    return float(top) / float(low or 1)


def rows(entry):
    s = math_solver.solve("regresion", entry)
    assert s.steps
    return {r["label"]: r["text"] for r in s.rows}


def line_of(text):
    """(a, b) de «y = 2,2 + 0,6·x»."""
    letter = "y" if text.startswith("x") else "x"
    said = text.split("=")[1].replace("·", "").replace("− ", "+ −").split("+")
    a, b = 0.0, 0.0
    for part in filter(str.strip, said):
        if letter in part:
            n = part.replace(letter, "").strip()
            b = value({"": "1", "−": "−1"}.get(n, n))
        else:
            a = value(part)
    return a, b


def test_against_scipy_at_random():
    r = random.Random(7)
    for _ in range(60):
        n = r.randint(3, 9)
        x, y = [round(r.uniform(-20, 60), 1) for _ in range(n)], [round(r.uniform(-20, 60), 1) for _ in range(n)]
        f = [r.randint(1, 5) for _ in range(n)] if r.random() < 0.4 else None
        at = round(r.uniform(-20, 60), 1)
        got = rows({"desde": "datos", "x": [str(v) for v in x], "y": [str(v) for v in y], "pide": "ambas", "en_x": str(at)} | ({"frecuencias": f} if f else {}))
        X, Y = (np.repeat(v, f) if f else np.array(v) for v in (x, y))
        yx, xy = st.linregress(X, Y), st.linregress(Y, X)
        a, b = line_of(got["Recta de Y sobre X"])
        c, d = line_of(got["Recta de X sobre Y"])
        assert (a, b) == pytest.approx((yx.intercept, yx.slope), rel=1e-4, abs=1e-5)
        assert (c, d) == pytest.approx((xy.intercept, xy.slope), rel=1e-4, abs=1e-5)
        assert value(got["r"]) == pytest.approx(yx.rvalue, rel=1e-5, abs=1e-6)
        assert value(next(v for k, v in got.items() if k.startswith("y para x"))) == pytest.approx(yx.intercept + yx.slope * at, rel=1e-4, abs=1e-4)
        assert value(got["Covarianza"]) == pytest.approx(np.cov(X, Y, ddof=0)[0, 1], rel=1e-4, abs=1e-4)


def test_curves_against_numpy_at_random():
    r = random.Random(8)
    for _ in range(40):
        n = r.randint(4, 8)
        x, y = [round(k + r.uniform(0.2, 1), 2) for k in range(n)], [round(r.uniform(0.5, 30), 2) for _ in range(n)]
        at = round(r.uniform(x[0], x[-1]), 2)
        for model, wanted in (("parabola", lambda: np.polyval(np.polyfit(x, y, 2), at)), ("exponencial", lambda: math.exp(np.polyval(np.polyfit(x, np.log(y), 1), at))),
                              ("potencial", lambda: math.exp(np.polyval(np.polyfit(np.log(x), np.log(y), 1), math.log(at)))), ("logaritmica", lambda: np.polyval(np.polyfit(np.log(x), y, 1), math.log(at)))):
            got = rows({"desde": "datos", "modelo": model, "x": [str(v) for v in x], "y": [str(v) for v in y], "en_x": str(at)})
            assert value(next(v for k, v in got.items() if k.startswith("y para x"))) == pytest.approx(wanted(), rel=1e-4, abs=1e-4), (model, x, y)


ASKED = {
    "Halla la recta de regresión de Y sobre X para x: 1, 2, 3, 4, 5 e y: 2, 4, 5, 4, 5": ("Recta de Y sobre X", "y = 2,2 + 0,6·x"),
    "Recta de regresión de los puntos (1,2), (2,3), (3,5), (4,4). Estima y para x=6": ("y para x = 6", "6,3"),
    "Las notas de matemáticas de 5 alumnos son 5, 6, 7, 8, 9 y las de física 4, 6, 6, 8, 9. Calcula el coeficiente de correlación": ("r", "0,9733285268"),
    "Las notas de matemáticas son 5, 6, 7, 8, 9 y las de física 4, 6, 6, 8, 9. ¿Qué nota se espera en física para un 7 en matemáticas? Usa la recta de regresión": ("y para x = 7", "6,6"),
    "Con x = 1, 2, 3, 4 e y = 3, 5, 7, 9, ¿qué valor de y se espera para x = 10?": ("y para x = 10", "21"),
    "Media 5 y desviación 2 en X, media 10 y desviación 3 en Y, coeficiente de correlación 0,8. Recta de regresión de Y sobre X": ("Recta de Y sobre X", "y = 4 + 1,2·x"),
    "x̄ = 5, ȳ = 10, σx = 2, σy = 3, r = 0,8. Halla las dos rectas de regresión": ("Recta de Y sobre X", "y = 4 + 1,2·x"),
    "x̄=5, σx²=4, ȳ=10, σy²=9, σxy=4,8. Estima y para x = 7 con la recta de regresión": ("y para x = 7", "12,4"),
    "La recta de regresión de y sobre x es y = 2x + 1 y la de x sobre y es x = 0,4y + 3. Halla las medias y el coeficiente de correlación": ("x̄", "17"),
    "Las rectas de regresión de una distribución son 3x + 2y = 26 y 6x + y = 31. Calcula las medias y r": ("x̄", "4"),
    "R² de la recta que ajusta (0,1), (1,3), (2,4), (3,8)": ("r²", "≈ 0,930769"),
    "Ajusta una parábola a los puntos (0,1), (1,2), (2,5), (3,10)": ("Curva", "y = 1 + x²"),
    "Ajusta una exponencial y = a e^(bx) a (0,2), (1,5.4), (2,14.8)": ("Curva", "y = 1,99501·e^(1,00074·x)"),
    "xi: 1 2 3, yi: 2 4 5, fi: 3 5 2. Recta de regresión de Y sobre X": ("Recta de Y sobre X", "y = 0,653061 + 1,55102·x"),
    "La altura en cm de 4 personas es 160, 170, 175, 180 y su peso 55, 65, 70, 80. Halla la recta de regresión del peso sobre la altura": ("Recta de Y sobre X", "y = −138 + 1,2·x"),
    "La altura en cm de 4 personas es 160, 170, 175, 180 y su peso 55, 65, 70, 80. Halla la recta de regresión de la altura sobre el peso": ("Recta de X sobre Y", None),
}


@pytest.mark.parametrize("text", ASKED)
def test_said_with_words(text):
    (g, *_others) = math_detect.detect(text)
    assert g.op == "regresion"
    label, said = ASKED[text]
    first = math_solver.solve(g.op, g.entry).rows[0]
    assert first["label"] == label and (said is None or first["text"] == said)


def test_two_lines_unlabelled_only_fit_one_way():
    """3x + 2y = 26 es la de Y sobre X y 6x + y = 31 la de X sobre Y; al revés r² saldría 4."""
    (g,) = two_variables("Las rectas de regresión son 6x + y = 31 y 3x + 2y = 26. Halla r")
    got = rows(g.entry)
    assert (got["x̄"], got["ȳ"], got["r"]) == ("4", "7", "−0,5")


@pytest.mark.parametrize("entry, said", [
    ({"desde": "resumen", "media_x": 5, "desviacion_x": 2, "media_y": 10, "desviacion_y": 3, "covarianza": 9}, "de −1 a 1"),
    ({"desde": "datos", "x": [1, 1], "y": [2, 3]}, "todos los valores de x son iguales"),
    ({"desde": "datos", "x": [1, 2, 3], "y": [2, 3]}, "por parejas"),
    ({"desde": "datos", "modelo": "exponencial", "x": [1, 2], "y": [2, -3]}, "no son positivos"),
    ({"desde": "datos", "modelo": "parabola", "x": [1, 2, 1], "y": [2, 3, 4]}, "tres x distintas"),
])
def test_what_cannot_be_done_is_said(entry, said):
    with pytest.raises(AcademicCoreError, match=said):
        math_solver.solve("regresion", entry)


def test_outside_the_data_it_warns():
    got = rows({"desde": "datos", "x": [1, 2, 3], "y": [2, 4, 5], "en_x": 9})
    assert "extrapolación" in got["Ojo"]
    assert "Ojo" not in rows({"desde": "datos", "x": [1, 2, 3], "y": [2, 4, 5], "en_x": "2.5"})


@pytest.mark.parametrize("text", ["Halla la recta de regresión sabiendo que x vale 1, 2", "recta que pasa por (1,2) y (3,4)", "recta de regresión de x: 1, 2, 3 e y: 2, 4, 5, 8 y otros 7", "x = 1, y = 2", "autocorrelación de 1, 2, 3",
                                  "La recta de regresión de y sobre x es y = 2x + 1 y la de x sobre y es x = 4y + 3. Halla las medias"])
def test_if_something_is_left_over_it_is_not_read(text):
    assert two_variables(text) == []
