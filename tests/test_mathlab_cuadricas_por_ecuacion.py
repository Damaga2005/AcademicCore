# SPDX-License-Identifier: MIT
"""Las diecisiete formas de una cuádrica, giradas y trasladadas al azar (semilla fija): el tipo no puede cambiar. Los nombres son los de la clasificación afín."""

import random
from fractions import Fraction as F

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import cuadricas_por_ecuacion as CE
from academic_core.errors import AcademicCoreError

FORMAS = {                                                  # (coeficientes de x², y², z²; de x, y, z; número)
    "elipsoide": ((1, 2, 3), (0, 0, 0), -1),
    "un punto": ((1, 2, 3), (0, 0, 0), 0),
    "hiperboloide de una hoja": ((1, 2, -3), (0, 0, 0), -1),
    "hiperboloide de dos hojas": ((1, 2, -3), (0, 0, 0), 1),
    "cono elíptico": ((1, 2, -3), (0, 0, 0), 0),
    "paraboloide elíptico": ((1, 2, 0), (0, 0, -1), 0),
    "paraboloide hiperbólico": ((1, -2, 0), (0, 0, -1), 0),
    "cilindro elíptico": ((1, 2, 0), (0, 0, 0), -1),
    "una recta": ((1, 2, 0), (0, 0, 0), 0),
    "cilindro hiperbólico": ((1, -2, 0), (0, 0, 0), -1),
    "dos planos que se cortan": ((1, -2, 0), (0, 0, 0), 0),
    "cilindro parabólico": ((1, 0, 0), (0, -1, 0), 0),
    "dos planos paralelos": ((1, 0, 0), (0, 0, 0), -1),
    "un plano doble": ((1, 0, 0), (0, 0, 0), 0),
}
VACIAS = [((1, 2, 3), (0, 0, 0), 1), ((1, 2, 0), (0, 0, 0), 1), ((1, 0, 0), (0, 0, 0), 1)]


def _movida(forma, azar):
    """F(P·x + d), con P invertible, y a veces cambiada de signo."""
    q, b, c = forma
    while True:
        P = [[azar.randint(-2, 2) for _ in range(3)] for _ in range(3)]
        if P[0][0] * (P[1][1] * P[2][2] - P[1][2] * P[2][1]) - P[0][1] * (P[1][0] * P[2][2] - P[1][2] * P[2][0]) + P[0][2] * (P[1][0] * P[2][1] - P[1][1] * P[2][0]):
            break
    d, s = [azar.randint(-3, 3) for _ in range(3)], azar.choice((1, -1))
    u = [f"({P[i][0]}*x + ({P[i][1]})*y + ({P[i][2]})*z + ({d[i]}))" for i in range(3)]
    return f"({s})*(" + " + ".join(f"({q[i]})*{u[i]}^2 + ({b[i]})*{u[i]}" for i in range(3)) + f" + ({c})) = 0"


@pytest.mark.parametrize("nombre", [*FORMAS, *range(len(VACIAS))])
def test_el_tipo_no_cambia_al_mover_la_superficie(nombre):
    forma, sale = (VACIAS[nombre], "no tiene ningún punto real") if isinstance(nombre, int) else (FORMAS[nombre], nombre)
    azar = random.Random(11)
    for _ in range(12):
        ec = _movida(forma, azar)
        que = CE.tipo(*CE.lee(ec))
        assert que == sale, ec
        assert CE.comprueba(ec, que), ec


def _dice(ec):
    r = solve("geometria", {"calculo": "cuadrica", "ecuacion": ec})
    assert r.seal["id"] == "ok"
    return {x["label"]: x["text"] for x in r.rows}


def test_centro_vertice_radio_y_semiejes():
    assert _dice("x^2+y^2+z^2-2*x+4*y=0") == {"Tipo": "esfera", "Centro": "(1, -2, 0)", "Radio": "√5"}
    assert _dice("x^2+4*y^2+9*z^2=36")["Semiejes"] == "6, 3, 2"
    r = _dice("(x-1)^2 + 2*(y+2)^2 = z - 5")
    assert r["Tipo"] == "paraboloide elíptico" and r["Vértice"] == "(1, -2, 5)" and r["Dirección del eje"] == "(0, 0, 1)"
    assert _dice("(x+y)^2 + (x-y)^2/2 = 3*z + x")["Tipo"] == "paraboloide elíptico"


def test_el_vertice_esta_en_la_superficie_y_alli_el_gradiente_sigue_al_eje():
    azar = random.Random(5)
    for _ in range(15):
        A, b, c = CE.lee(_movida(FORMAS["paraboloide hiperbólico"], azar))
        n = CE._nucleo(A)[0]
        v = CE._vertice(A, b, c, n)
        assert sum(v[i] * A[i][j] * v[j] for i in range(3) for j in range(3)) + sum(p * q for p, q in zip(b, v)) + c == 0
        g = [2 * sum(A[i][j] * v[j] for j in range(3)) + b[i] for i in range(3)]
        assert [g[1] * n[2] - g[2] * n[1], g[2] * n[0] - g[0] * n[2], g[0] * n[1] - g[1] * n[0]] == [F(0)] * 3


def test_la_matriz_y_los_diez_coeficientes_dicen_lo_mismo():
    """Antes x² + y² + z² + 1 = 0 salía «elipsoide» por matriz, y x² + y² + 1 = 0, «cilindro elíptico» por coeficientes."""
    r = solve("vectorial", {"calculo": "cuadrica", "matriz": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "c": 1})
    assert r.rows[0]["text"] == "no tiene ningún punto real"
    r = solve("vectorial", {"calculo": "cuadrica", "matriz": [[4, 0, 0], [0, 1, 0], [0, 0, -1]], "c": 1})
    assert r.rows[0]["text"] == "hiperboloide de dos hojas"
    assert AL.clasificar_cuadrica(1, 1, 0, 0, 0, 0, 0, 0, 0, 1).tipo == "vacia"
    assert AL.clasificar_cuadrica(1, 0, 0, 0, 0, 0, 0, 0, 0, 0).tipo == "plano_doble"
    assert AL.clasificar_conica(1, 0, 0, 0, 0, 1).tipo == "vacia" and AL.clasificar_conica(1, 0, 0, 0, 0, -1).tipo == "rectas_paralelas"


@pytest.mark.parametrize("frase, sale", [("clasifica la cuádrica x^2+y^2-z^2=1", "hiperboloide de una hoja"), ("¿qué superficie es x^2+y^2-z^2=-1?", "hiperboloide de dos hojas"),
                                         ("identifica la superficie x^2+4y^2+9z^2=36", "elipsoide"), ("clasifica z=x^2+y^2", "paraboloide elíptico")])
def test_con_palabras(frase, sale):
    g = detect(frase)[0]
    assert solve(g.op, g.entry).rows[0]["text"] == sale


@pytest.mark.parametrize("ec", ["x + y + z = 1", "x^3 + y = z", "x^2 + a*y = 1", "x^2 + y^2", "x^2 = 1/0"])
def test_lo_que_no_es_una_cuadrica_se_dice(ec):
    with pytest.raises(AcademicCoreError):
        _dice(ec)
