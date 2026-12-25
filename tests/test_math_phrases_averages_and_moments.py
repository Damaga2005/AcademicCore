# SPDX-License-Identifier: MIT
"""Medias, varianzas y juegos contados con palabras; el valor de cada uno está calculado a mano aquí."""

from fractions import Fraction as F
from math import comb

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve

_CASES = {
    "la media de 5 números es 8. Si cuatro de ellos son 6, 7, 9 y 10, ¿cuál es el quinto?": F(40 - 32),
    "tengo un 5, un 6 y un 7. ¿Qué nota necesito para que la media sea 7?": F(28 - 18),
    "si la nota media de 20 alumnos es 6 y entra uno con un 9, ¿cuál es la nueva media?": F(129, 21),
    "la nota media de 12 chicos es 6,5 y la de 18 chicas es 7. ¿Cuál es la media de la clase?": F(78 + 126, 30),
    "notas 5, 6, 7 con pesos 20%, 30%, 50%": F(100 + 180 + 350, 100),
    "tabla de frecuencias: 1 (3 veces), 2 (5 veces), 3 (2 veces). Calcula la media": F(19, 10),
    "dado un dado, si sale par gano 3 € y si sale impar pierdo 2 €. ¿Cuál es la ganancia esperada?": F(1, 2),
    "se tira un dado; si sale 6 se ganan 10 € y en otro caso se pierden 2 €. ¿Cuál es la esperanza?": F(0),
    "una moneda trucada sale cara el 60% de las veces. Se tira 4 veces, probabilidad de 3 caras": comb(4, 3) * F(3, 5) ** 3 * F(2, 5),
    "E(X)=3 y E(X^2)=13, halla la varianza": F(4),
    "Var(X)=4, Var(Y)=9, Cov(X,Y)=2, calcula Var(X+Y)": F(17),
    "Var(X)=4, Var(Y)=9, Cov(X,Y)=2, calcula Var(2X-3Y)": F(16 + 81 - 24),
    "correlación si Cov=2, sigma_x=2 y sigma_y=5": F(1, 5),
    "media de 3, 4 y 5": F(4),
    "media de 3,5 y 4,5": F(4),
}


@pytest.mark.parametrize("text", _CASES)
def test_valor(text):
    guess = detect(text)[0]
    assert F(solve(guess.op, guess.entry).rows[0]["text"].split(" ≈ ")[0].replace(",", ".")) == _CASES[text]


def test_valor_critico_de_la_t():
    guess = detect("distribución t de student con 10 grados de libertad, valor crítico al 95%")[0]
    assert solve(guess.op, guess.entry).rows[1]["text"].replace(",", ".") == "2.228"          # el de las tablas


@pytest.mark.parametrize("text", [
    "E(X)=3 y E(X^2)=5, halla la varianza",                                  # saldría −4
    "Var(X)=1, Var(Y)=1, Cov(X,Y)=5, calcula Var(X+Y)",                      # correlación 5
    "si sale 6 en un dado gano 10 €. ¿Cuál es la ganancia esperada?",        # no dice qué pasa si no
    "notas 5, 6, 7 con pesos 20%, 30%, 40%",                                 # no suman 100
])
def test_datos_que_no_pueden_ser_o_no_bastan(text):
    assert not [g for g in detect(text) if g.op in ("evaluar", "estadistica")]
