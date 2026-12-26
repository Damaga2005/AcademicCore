# SPDX-License-Identifier: MIT
"""Enunciados con una distribución dada entera, dados tirados varias veces, χ² y grupos que se pisan. Cada valor está contado o calculado aparte aquí."""

import itertools
from fractions import Fraction as F
from math import comb

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.errors import AcademicCoreError


def _first(text):
    guess = detect(text)[0]
    return solve(guess.op, guess.entry).rows


def _binomial(n, p, ks):
    return sum(comb(n, k) * p**k * (1 - p) ** (n - k) for k in ks)


_ROLLS = list(itertools.product(range(1, 7), repeat=2))
_CASES = {
    # antes decía «P(sale 5) = 1/6»
    "probabilidad de que en 5 tiradas de un dado salgan exactamente dos seises": _binomial(5, F(1, 6), [2]),
    "probabilidad de que al tirar un dado 4 veces salga al menos un 6": 1 - F(5, 6) ** 4,
    "en 6 lanzamientos de un dado, probabilidad de que no salga ningún 5": F(5, 6) ** 6,
    "probabilidad de que al tirar una moneda 5 veces salgan 3 caras": _binomial(5, F(1, 2), [3]),
    "tiro dos dados, probabilidad de que la suma sea 7 o 11": F(sum(sum(r) in (7, 11) for r in _ROLLS), 36),
    "probabilidad de sacar al menos un as en 5 cartas de una baraja española": 1 - F(comb(36, 5), comb(40, 5)),
    "varianza de 3X+2 si Var(X)=4": F(36),
    "media de 2X-1 si E(X)=5": F(9),
    "P(X=0)=0.2, P(X=1)=0.5, P(X=2)=0.3. Calcula la media y la varianza": F(11, 10),
    "f(x)=k*x entre 0 y 2 es función de densidad. Halla k y la media": F(1, 2),
    "f(x)=k(4-x^2) en [0,2] es una función de densidad. Halla k": F(3, 16),
    "una máquina A hace el 60% de las piezas con un 2% de defectos y B el 40% con un 5%. Si una es defectuosa, ¿qué probabilidad hay de que sea de A?": F(12, 32),
    "En una clase de 30 alumnos, 18 estudian inglés, 15 francés y 8 los dos. ¿Cuántos no estudian ninguno?": F(5),
    "De 100 personas, 60 leen el periódico A, 45 leen el periódico B y 20 no leen ninguno. ¿Cuántas leen los dos?": F(25),
    "En una encuesta a 120 personas, 70 toman café, 50 toman té y 30 ambas cosas. ¿Cuántas toman al menos una?": F(90),
    "En un grupo de 50 estudiantes, 30 juegan al fútbol, 25 al baloncesto y 10 a ambos. ¿Cuántos juegan solo al fútbol?": F(20),
}


@pytest.mark.parametrize("text", _CASES)
def test_enunciado(text):
    said = _first(text)[0]["text"].split(" = ")[0].split(" ≈ ")[0]
    assert F(said.replace(",", ".")) == _CASES[text]


def test_tres_grupos_contra_un_reparto_conocido():
    rows = {r["label"]: r["text"] for r in _first("En una clase de 40 alumnos, 20 aprueban matemáticas, 18 física, 15 química, 8 matemáticas y física, 6 matemáticas y química, 7 física y química y 3 las tres. ¿Cuántos no aprueban ninguna?")}
    assert (rows["Ninguno"], rows["Los tres"], rows["Solo matemáticas"], rows["En total"]) == ("5", "3", "9", "40")


@pytest.mark.parametrize("datos, motivo", [
    ("total = 20; inglés = 18; francés = 15; inglés y francés = 8", "BAD_INPUT"),
    ("total = 30; inglés = 18; francés = 15", "UNSUPPORTED"),
    ("total = 30; inglés = 18; francés = 5; inglés y francés = 8", "BAD_INPUT"),
    ("total = 30; inglés = -18; francés = 15; inglés y francés = 8", "BAD_INPUT"),
    ("total = 30; inglés = 18; francés = 15; inglés y francés = 8; ninguno = 7", "BAD_INPUT"),
    ("total = 30; alemán = 18", "BAD_INPUT"),
])
def test_grupos_con_datos_que_no_cuadran_o_no_bastan(datos, motivo):
    with pytest.raises(AcademicCoreError, match=motivo):
        solve("discreta", {"calculo": "recuento", "grupos": "inglés; francés", "datos": datos, "pide": "ninguno"})


@pytest.mark.parametrize("n", range(12))
def test_grupos_contra_gente_inventada(n):
    """Se reparte gente, se cuenta por grupos y se pide volver a los trozos."""
    who = [(5 * i + 3 * n + i * i) % 8 for i in range(20 + n)]
    name = {0: "a1", 1: "b1", 2: "c1"}
    facts = [f"total = {len(who)}"]
    for s in range(1, 8):
        inside = [name[i] for i in range(3) if s >> i & 1]
        facts.append(f"{' y '.join(inside)} = {sum(w & s == s for w in who)}")
    rows = {r["label"]: int(r["text"]) for r in solve("discreta", {"calculo": "recuento", "grupos": "a1; b1; c1", "datos": facts, "pide": "solo uno; alguno"}).rows}
    assert rows["Solo uno"] == sum(w.bit_count() == 1 for w in who) and rows["Alguno"] == sum(w > 0 for w in who)
    assert rows["Ninguno"] == who.count(0) and rows["Los tres"] == who.count(7) and rows["Solo a1 y c1"] == who.count(5)


@pytest.mark.parametrize("entry", [
    {"tipo": "bondad", "observadas": [10, 12, 8, 10, 9, 11], "probabilidades": ["1/6", "1/6", "1/6", "1/6", "1/3"]},      # antes tiraba un recuento sin decirlo
    {"tipo": "bondad", "observadas": [10, 12], "probabilidades": ["3/2", "-1/2"]},
    {"tipo": "bondad", "observadas": [10, -2, 5]},
    {"tipo": "independencia", "tabla": [[-1, 5], [30, 40]]},
    {"tipo": "independencia", "tabla": [[1, 5], [30]]},
    {"tipo": "independencia", "tabla": [[0, 0], [30, 40]]},
])
def test_chi_cuadrado_con_datos_imposibles(entry):
    with pytest.raises(AcademicCoreError, match="BAD_INPUT"):
        solve("contraste", entry)


def test_chi_cuadrado_avisa_si_se_esperan_pocos_casos():
    rows = {r["label"]: r["text"] for r in _first("chi cuadrado de la tabla [10 20; 30 40]")}
    assert rows["Exacto"] == str(sum((o - e) ** 2 / e for o, e in ((10, F(12)), (20, F(18)), (30, F(28)), (40, F(42)))))
    assert any("menos de 5" in n for n in solve("contraste", {"tipo": "bondad", "observadas": [1, 2, 3]}).notes)
    assert not solve("contraste", {"tipo": "independencia", "tabla": [[10, 20], [30, 40]]}).notes


@pytest.mark.parametrize("text", ["En una clase de 30 alumnos, 12 son chicos. ¿Cuántas chicas hay?", "tiro dos dados, probabilidad de que la suma sea 7 o más de 10"])
def test_lo_que_no_se_entiende_no_se_contesta_como_otra_cosa(text):
    assert not [g for g in detect(text) if g.entry and ("uno_de" in str(g.entry) or "recuento" in str(g.entry))]
