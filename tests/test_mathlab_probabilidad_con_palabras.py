# SPDX-License-Identifier: MIT
"""Problemas de probabilidad contados: urnas, dados y cartas contados a mano por fuerza bruta, y las leyes contra SciPy."""

from __future__ import annotations

import itertools
import random
from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import casos_favorables as K
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

stats = pytest.importorskip("scipy.stats")


def solved(text: str) -> math_solver.Solved:
    g = math_detect.detect(text)
    assert g, f"no se ha entendido «{text}»"
    return math_solver.solve(g[0].op, g[0].entry)


def last(text: str) -> tuple[str, float]:
    """(la fila del suceso, su valor)."""
    s = solved(text)
    assert s.seal["id"] == "ok", s.seal
    row = next(r for r in s.rows if r["label"].startswith("P("))
    t = row["text"].split("≈")[-1].strip().replace(",", ".")
    try:
        return row["label"], float(Fraction(t))
    except ValueError:
        return row["label"], float(s.approx.replace(",", ".")) if isinstance(s.approx, str) else float(s.approx)


# -- la urna, contra todas las extracciones posibles
def _brute(has: dict[str, int], n: int, back: bool, ok) -> Fraction:
    balls = [c for c, k in has.items() for _ in range(k)]
    draws = list(itertools.product(balls, repeat=n) if back else itertools.permutations(balls, n))
    return Fraction(sum(ok(d) for d in draws), len(draws))


def test_urn_against_every_draw():
    rng = random.Random(25)
    for _ in range(60):
        has = {"rojas": rng.randint(1, 3), "negras": rng.randint(1, 3), "verdes": rng.randint(0, 2)}
        n, back = rng.randint(1, 3), rng.random() < 0.5
        k = rng.randint(0, n)
        tests = [({"tipo": "mismo"}, lambda d: len(set(d)) == 1), ({"tipo": "distinto"}, lambda d, n=n: len(set(d)) == n), ({"tipo": "todas", "color": "rojas"}, lambda d, n=n: d.count("rojas") == n),
                 ({"tipo": "ninguna", "color": "negras"}, lambda d: "negras" not in d), ({"tipo": "exactas", "color": "rojas", "k": k}, lambda d, k=k: d.count("rojas") == k),
                 ({"tipo": "al_menos", "color": "negras", "k": k}, lambda d, k=k: d.count("negras") >= k), ({"tipo": "como_mucho", "color": "verdes", "k": k}, lambda d, k=k: d.count("verdes") <= k),
                 ({"tipo": "reparto", "cuantas": {"rojas": k, "negras": n - k}}, lambda d, k=k, n=n: d.count("rojas") == k and d.count("negras") == n - k)]
        for event, ok in tests:
            assert next(iter(K.urna(has, n, back, event, Trace()).values())) == _brute(has, n, back, ok), (has, n, back, event)
        order = [rng.choice(["rojas", "negras", None]) for _ in range(n)]
        if any(order):
            got = next(iter(K.urna(has, n, back, {"tipo": "orden", "colores": order}, Trace()).values()))
            assert got == _brute(has, n, back, lambda d, o=order: all(c is None or c == b for c, b in zip(o, d, strict=True)))


@pytest.mark.parametrize("bad", [
    {"bolas": {"rojas": 2}, "n": 3, "suceso": {"tipo": "mismo"}}, {"bolas": {"rojas": 2}, "n": 0, "suceso": {"tipo": "mismo"}}, {"bolas": {}, "n": 1, "suceso": {"tipo": "mismo"}},
    {"bolas": {"rojas": -2, "negras": 4}, "n": 1, "suceso": {"tipo": "mismo"}}, {"bolas": {"rojas": 2, "negras": 4}, "n": 1, "suceso": {"tipo": "todas", "color": "azules"}},
    {"bolas": {"rojas": 2, "negras": 4}, "n": 2, "suceso": {"tipo": "exactas", "color": "rojas", "k": 3}}, {"bolas": {"rojas": 2, "negras": 4}, "n": 2, "suceso": {"tipo": "otra"}},
    {"bolas": {"rojas": 2, "negras": 4}, "n": 2, "suceso": {"tipo": "mismo"}, "sabiendo": ["rojas", None]}])
def test_bad_urns_say_so(bad):
    with pytest.raises(AcademicCoreError):
        K.urna(bad["bolas"], bad["n"], False, bad["suceso"], Trace(), bad.get("sabiendo"))


# -- los enunciados
@pytest.mark.parametrize("text, value", [
    ("una urna tiene 3 bolas rojas y 5 negras, se sacan 2 sin reemplazo, probabilidad de que sean del mismo color", Fraction(13, 28)),
    ("Una urna contiene 3 bolas rojas, 5 negras y 2 verdes. Se extraen 2 bolas al azar. ¿Cuál es la probabilidad de que sean de distinto color?", Fraction(31, 45)),
    ("Una bolsa tiene 4 bolas blancas y 6 negras. Se sacan 3 bolas con reemplazamiento. Probabilidad de que al menos una sea blanca", 1 - Fraction(6, 10) ** 3),
    ("Una caja contiene 4 bolas blancas y 6 negras. Se extraen dos bolas sin devolución. Probabilidad de que la primera sea blanca y la segunda negra", Fraction(4 * 6, 90)),
    ("Una caja contiene 4 bolas blancas y 6 negras. Se extraen dos bolas. Si la primera es blanca, probabilidad de que la segunda sea negra", Fraction(6, 9)),   # contestaba 3/5, sin la condición
    ("Una caja contiene 4 bolas blancas y 6 negras. Se extraen dos bolas. Probabilidad de sacar una blanca y una negra", Fraction(8, 15)),
    ("probabilidad de sacar 2 bolas rojas de una urna con 3 rojas y 5 negras", Fraction(3, 28)),
    ("probabilidad de sacar un as o un oro de una baraja española", Fraction(13, 40)), ("probabilidad de sacar el rey de copas de una baraja", Fraction(1, 40)),
    ("probabilidad de sacar una figura de una baraja francesa", Fraction(12, 52)),                       # la contaba con 40 cartas
    ("probabilidad de sacar dos ases de una baraja francesa", Fraction(1, 221)),
    ("probabilidad de sacar un número par al lanzar un dado", Fraction(1, 2)), ("probabilidad de que la suma sea 7 al lanzar dos dados", Fraction(1, 6)),
    ("se lanzan dos dados, probabilidad de que la suma sea mayor que 9", Fraction(1, 6)), ("Se lanzan 2 dados. Probabilidad de que la suma sea múltiplo de 3", Fraction(1, 3)),
    ("Se lanzan dos dados. Probabilidad de que salga el mismo número", Fraction(1, 6)), ("Se lanzan tres dados. Probabilidad de que salgan números distintos", Fraction(120, 216)),
    ("se lanza una moneda 5 veces, probabilidad de obtener al menos 3 caras", Fraction(1, 2)), ("probabilidad de sacar al menos una cara en 3 lanzamientos de una moneda", Fraction(7, 8)),
    ("se lanza un dado 4 veces, probabilidad de que salga al menos un 6", 1 - Fraction(5, 6) ** 4), ("se lanza un dado 4 veces, probabilidad de sacar exactamente dos seises", Fraction(25, 216)),
])
def test_counted_problems(text, value):
    assert last(text)[1] == pytest.approx(float(value), abs=1e-9)


_B, _N, _P, _E = stats.binom, stats.norm, stats.poisson, stats.expon


@pytest.mark.parametrize("text, value", [
    ("el 60% de los alumnos aprueba. Se eligen 5 al azar. Probabilidad de que aprueben al menos 3", _B.sf(2, 5, 0.6)),
    ("El 5% de las piezas son defectuosas. Se toman 10 piezas. Probabilidad de que haya exactamente 2 defectuosas", _B.pmf(2, 10, 0.05)),
    ("El 5% de las piezas son defectuosas. Se toman 10 piezas. Probabilidad de que no haya ninguna defectuosa", _B.pmf(0, 10, 0.05)),
    ("Un jugador encesta el 80% de los tiros. Lanza 10 tiros. Probabilidad de que enceste 8", _B.pmf(8, 10, 0.8)),
    ("La probabilidad de que un tirador acierte es 0,3. Dispara 5 veces. Probabilidad de que no acierte ninguna", _B.pmf(0, 5, 0.3)),
    ("El 60% de los alumnos no aprueba. Se eligen 5. Probabilidad de que aprueben 2", _B.pmf(2, 5, 0.4)),
    ("el 30% de la población fuma. Se eligen 4 personas. Probabilidad de que al menos 3 no fumen", _B.sf(2, 4, 0.7)),
    ("en una clase el 60% son chicas. Se eligen 3. Probabilidad de que todas sean chicas", 0.216),
    ("el peso sigue una normal de media 70 y desviación típica 10. Probabilidad de pesar más de 85", _N.sf(1.5)),
    ("El peso de los alumnos sigue una distribución normal de media 70 kg y desviación típica 10 kg. ¿Qué porcentaje de alumnos pesa entre 60 y 80 kg?", _N.cdf(1) - _N.cdf(-1)),
    ("Las notas siguen una N(6, 1.5). ¿Cuál es la probabilidad de sacar más de un 8?", _N.sf(2 / 1.5)),
    ("el peso sigue una normal de media 70 y varianza 100. Probabilidad de pesar menos de 60", _N.cdf(-1)),
    ("el peso sigue una normal de media 70 y desviación típica 10. Probabilidad de pesar más de 85 sabiendo que pesa más de 60", _N.sf(1.5) / _N.sf(-1)),
    ("el peso sigue una normal de media 70 y desviación típica 10. Probabilidad de que la media de una muestra de 25 personas esté entre 68 y 72", _N.cdf(1) - _N.cdf(-1)),
    ("la vida de una bombilla sigue una exponencial de media 1000 horas. Probabilidad de durar más de 1500 horas", _E.sf(1.5)),
    ("una centralita recibe una media de 4 llamadas por minuto. Probabilidad de recibir más de 5 llamadas en 2 minutos", _P.sf(5, 8)),
    ("una centralita recibe una media de 4 llamadas por minuto. Probabilidad de recibir 2 en un minuto", _P.pmf(2, 4)),
])
def test_laws_told_in_words(text, value):
    assert last(text)[1] == pytest.approx(float(value), abs=1e-8)


@pytest.mark.parametrize("text, letter, value", [
    ("X~N(70,10), halla k tal que P(X<k)=0.9", "k", _N.ppf(0.9, 70, 10)), ("X~N(70,10), halla k tal que P(X>k)=0.05", "k", _N.ppf(0.95, 70, 10)),
    ("halla c tal que P(X<c)=0.2 con X normal de media 70 y desviación 10", "c", _N.ppf(0.2, 70, 10)), ("X sigue una N(70,10). Halla a para que P(70-a<X<70+a)=0,95", "a", 10 * _N.ppf(0.975)),
    ("el peso sigue una normal de media 70 y desviación típica 10. ¿Qué peso supera el 10% de los alumnos?", "k", _N.ppf(0.9, 70, 10)),
    ("el peso sigue una normal de media 70 y desviación típica 10. ¿Qué peso deja por debajo al 90%?", "k", _N.ppf(0.9, 70, 10))])
def test_the_value_with_that_probability(text, letter, value):
    s = solved(text)
    assert s.seal["id"] == "ok" and s.rows[0]["label"] == letter
    assert float(s.rows[0]["text"].replace(",", ".")) == pytest.approx(value, abs=1e-6)


def test_bayes_told_in_words():
    s = solved("Tres máquinas A, B y C hacen el 50%, el 30% y el 20% de las piezas. Son defectuosas el 1%, el 2% y el 3%. Si es defectuosa, probabilidad de que sea de A")
    rows = {r["label"]: r["text"] for r in s.rows}
    assert rows["P(defectuosa)"] == "17/1000" and rows["P(A | defectuosa)"] == "5/17"
    s = solved("El 40% de los socios son mujeres y el resto hombres. El 30% de las mujeres y el 20% de los hombres juegan al tenis. Si juega al tenis, probabilidad de que sea mujer")
    assert {r["label"]: r["text"] for r in s.rows} == {"P(mujeres | juegan al tenis)": "1/2", "P(juegan al tenis)": "6/25", "P(hombres | juegan al tenis)": "1/2"}                                          # 0,12 + 0,12


# -- lo que no se entiende entero no se contesta
@pytest.mark.parametrize("text", [
    "el 60% de los alumnos aprueba. Se eligen 5 al azar. Probabilidad de que suspendan al menos 3",                 # pregunta por lo contrario
    "El 5% de las piezas son defectuosas. Se toman 10 piezas. Probabilidad de que al menos 8 piezas sean buenas",
    "La probabilidad de que un tirador acierte es 0,3. Dispara 5 veces. Probabilidad de que falle 2",
    "el 30% de la población fuma. Se eligen 4 personas. Probabilidad de que no fumen más de 2",                     # ¿no más de 2, o más de 2 que no?
    "Una caja contiene 4 bolas blancas y 6 negras. Se extraen dos bolas. Sabiendo que son del mismo color, probabilidad de que sean blancas",
    "Una caja contiene 4 bolas blancas y 6 negras. Se extraen dos bolas. Probabilidad de que no sean del mismo color",
    "el peso sigue una normal de media 1.500 y desviación típica 100. Probabilidad de pesar más de 1600",           # ¿mil quinientos o uno y medio?
    "el peso sigue una normal de media 70 y desviación típica 10. Se eligen 5 personas. Probabilidad de que pesen más de 85",
    "se lanzan dos dados trucados. Probabilidad de que la suma sea 7", "se lanzan dos dados. Probabilidad de que la suma no sea 7",
    "Un examen tiene 10 preguntas con 4 opciones. Probabilidad de acertar 5", "probabilidad de que llueva"])
def test_what_is_not_understood_whole_is_not_answered(text):
    assert not math_detect.detect(text)


CLASS = "El 40% son chicas y el resto chicos. El 30% de las chicas aprueban y el 20% de los chicos suspenden."
CLUB = "El 40% son mujeres. El 30% de las mujeres y el 20% de los hombres juegan al tenis."
PLANT = "Dos máquinas A y B hacen el 60 % y el 40 % de las piezas; son defectuosas el 2 % y el 5 %."
TEST = "El 1% de la población tiene una enfermedad. El test da positivo en el 99% de los enfermos y en el 2% de los sanos."


@pytest.mark.parametrize("text, asked, value", [                  # cada valor, contado a mano sobre 100, 1000 o 10000 casos
    (f"{CLASS} Calcula la probabilidad de que apruebe", "P(aprueban)", "3/5"), (f"{CLASS} Si ha suspendido, probabilidad de que sea chico", "P(chicos | suspenden)", "3/10"),
    (f"{CLASS} Probabilidad de que sea chico y apruebe", "P(chicos ∩ aprueban)", "12/25"), (f"{CLASS} Probabilidad de que no apruebe si es chico", "P(suspenden | chicos)", "1/5"),
    (f"{CLASS} Calcula el porcentaje de alumnos que suspenden", "P(suspenden)", "2/5"), (f"{CLUB} Se elige un socio al azar. Probabilidad de que no juegue al tenis", "P(no juegan al tenis)", "19/25"),
    (f"{CLUB} Si no juega al tenis, probabilidad de que sea hombre", "P(hombres | no juegan al tenis)", "12/19"), (f"{CLUB} Probabilidad de que juegue al tenis sabiendo que es mujer", "P(juegan al tenis | mujeres)", "3/10"),
    (f"{CLUB} Probabilidad de que sea mujer y juegue al tenis", "P(mujeres ∩ juegan al tenis)", "3/25"), (f"{PLANT} Probabilidad de que sea defectuosa si es de A", "P(defectuosa | A)", "1/50"),
    (f"{PLANT} Si no es defectuosa, ¿cuál es la probabilidad de que la haya hecho la máquina B?", "P(B | no defectuosa)", "95/242"),
    (f"{TEST} Si da positivo, probabilidad de que esté enfermo", "P(enfermos | test da positivo)", "1/3"), (f"{TEST} Si da negativo, probabilidad de que esté sano", "P(sanos | test da negativo)", "9702/9703"),
    ("Una enfermedad afecta al 1% de la población. El test da positivo en el 99% de los enfermos y en el 2% de los sanos. Si da positivo, probabilidad de que esté enfermo", "P(enfermos | test da positivo)", "1/3"),
    ("El 85% viven en la localidad y el resto en pueblos. El 75% de los de pueblos llegan puntuales y el 5% de los de la localidad llegan tarde. Calcula la probabilidad de que llegue tarde", "P(llegan tarde)", "2/25")])
def test_the_tree_answers_first_what_is_asked(text, asked, value):
    row = solved(text).rows[0]
    assert (row["label"], row["text"]) == (asked, value)


@pytest.mark.parametrize("text", [
    f"{CLASS} Probabilidad de que sea chica", f"{CLASS} Probabilidad de que no sea chica si ha aprobado", f"{CLASS} Si ha aprobado y es rubio, probabilidad de que sea chica", f"{CLUB} Probabilidad de que juegue al fútbol",
    f"{CLUB} Si juega al tenis y es rubio, probabilidad de que sea mujer", f"{CLUB} Probabilidad de que sea mujer o juegue al tenis",
    "El 40% son chicas y el resto chicos. El 30% de las chicas aprueban y el 20% de los chicos estudian. Probabilidad de que apruebe"])
def test_the_tree_refuses_what_it_does_not_understand(text):
    assert math_detect.detect(text) == []


def test_an_unknown_question_to_the_tree_is_an_error():
    with pytest.raises(AcademicCoreError, match="no sé qué es"):
        math_solver.solve("probabilidad", {"calculo": "bayes", "previas": {"A": "0.5", "B": "0.5"}, "verosimilitudes": {"A": "0.1", "B": "0.3"}, "evidencia": "D", "pide": "P(C | D)"})
