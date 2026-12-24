# SPDX-License-Identifier: MIT
"""«Datos medidos»: errores, transformaciones, unidades y significado físico. Los valores verdaderos son los de la simulación."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import physics_data as X
from academic_core.application.point_table import parse
from academic_core.domain.circuits.physics import ajuste_leyes as A
from academic_core.errors import ValidationError

TRUTH = {   # práctica → (magnitud, valor con el que se simuló, en la unidad en que se da)
    "pendulo": ("Gravedad", 9.81), "muelle": ("Constante del muelle", 25), "caida": ("Aceleración", 9.81), "pila": ("Fem, o tensión con corriente nula", 4.5), "descarga": ("Constante de tiempo", 47),
    "enfriar": ("Temperatura del ambiente", 21), "lente": ("Distancia focal", 15), "planck": ("Constante de Planck", 6.62607e-34), "boyle": ("Producto p·V", 2.432), "rlc": ("Factor de calidad", 8),
    "amortiguado": ("Tiempo en que la amplitud baja a 1/e", 8), "desintegracion": ("Semivida", 3.7 * math.log(2)),
}


def _table(head, rows):
    return "\n".join([head, *(", ".join(map(repr, r)) for r in rows)])


@pytest.mark.parametrize("pid", [p.id for p in X.PRACTICES])
def test_each_practice_gives_back_what_it_was_made_with(pid):
    s = X.study(X.practice(pid)[0])
    name, true = TRUTH[pid]
    m = next(q for q in s.lines if q.label == name)
    assert m.u > 0 and abs(m.value - true) < 3.5 * m.u
    assert m.u < 0.06 * abs(true)
    assert X.report(s).count("±") >= 2


def test_the_errors_mean_what_they_say():
    """De 300 repeticiones, cerca de un 68 % acierta dentro de una incertidumbre: con errores dados y con errores en x."""
    rng = random.Random(5)
    for sx in (0.0, 0.05):
        hits = 0
        for _ in range(300):
            P = [(x + rng.gauss(0, sx) if sx else x, 2 * x + 1 + rng.gauss(0, 0.1)) for x in range(1, 11)]
            f = A.ajustar("recta", P, [0.1] * 10, [sx] * 10)
            hits += abs(f.p[0] - 2) < f.u(0)
        assert 0.60 < hits / 300 < 0.76                     # tres desviaciones de una binomial


def test_weights_follow_the_errors():
    P = [(0, 0.0), (1, 1.0), (2, 2.0), (3, 30.0)]
    f = A.ajustar("proporcional", P, [0.1, 0.1, 0.1, 1e4])
    assert f.p[0] == pytest.approx(1, abs=1e-6)


def test_chi_square_probability():
    # tablas de χ²: 5 % en 18,307 con 10 grados y 1 % en 6,635 con 1
    assert A.probabilidad(18.307, 10) == pytest.approx(0.05, abs=1e-5)
    assert A.probabilidad(6.6349, 1) == pytest.approx(0.01, abs=1e-6)


def test_a_wrong_law_is_told_apart():
    text = _table("t (s), y (m)", [(float(t), 5.0 * t * t) for t in range(1, 17)])
    s = X.study(X.Ask(text, err_y="0,1", law="recta"))
    assert s.verdict[0][0] == "bad" and any("zonas" in t for _l, t in s.verdict)
    assert X.study(X.Ask(text, err_y="0,1")).fit.ley == "cuadrado"


def test_units_and_turns():
    rows = [(float(x), 2 * math.pi * math.sqrt(x / 100 / 9.8) * 1000) for x in range(20, 120, 10)]
    s = X.study(X.Ask(_table("L (cm), T (ms)", rows), turn_y="cuadrado", law="proporcional"))
    assert s.lines[0].value == pytest.approx(9.8, rel=1e-9) and (s.y_name, s.y_unit) == ("T²", "ms²")
    s = X.study(X.Ask(_table("t (min), N", [(float(t), 500 * math.exp(-t / 5)) for t in range(12)]), turn_y="ln", law="recta"))
    assert s.lines[0].value == pytest.approx(5) and s.lines[0].unit == "min"
    s = X.study(X.Ask(_table("i (°), r (°)", [(float(i), math.degrees(math.asin(math.sin(math.radians(i)) / 1.5))) for i in range(10, 80, 10)]), turn_x="seno", turn_y="seno", law="proporcional"))
    assert s.lines[0].value == pytest.approx(1.5)
    s = X.study(X.Ask(_table("T (°C), p (kPa)", [(float(t), 100 * (t + 273.15) / 273.15) for t in range(0, 100, 10)]), law="recta"))
    assert s.lines[0].value == pytest.approx(-273.15)


def test_extra_data_and_the_accepted_value():
    text = _table("I (A), V (V)", [(i / 10, 1.7 * i / 10) for i in range(1, 9)])
    ask = X.Ask(text, law="proporcional", known=(("L", "2 m"), ("S", "1e-6")), target="1,7")
    s = X.study(ask)
    assert {m.label: m.value for m in s.lines}["Resistividad"] == pytest.approx(0.85e-6)
    assert s.compared == "Coincide con el aceptado."
    with pytest.raises(ValidationError):
        X.study(X.Ask(text, law="proporcional", target="5 kg"))


def test_error_columns_are_recognised():
    for head in ("T, ± T", "T (s), ΔT (s)", "T, u(T)", "T, σ_T", "T, error de T"):
        assert X.error_column(parse(head.replace("T", "T") + "\n1, 0.1\n2, 0.1"), 0) == 1, head
    assert X.error_column(parse("t, T\n1, 2\n2, 3"), 0) == -1


@pytest.mark.parametrize("ask, words", [
    (X.Ask("x, y\n1, 1\n2, 2\n3, 3", err_y="-"), "no es un número"), (X.Ask("x, y\n1, 1\n2, 2\n3, 3", err_y="1 kg"), "no es una unidad"),
    (X.Ask("x, y\n0, 0\n2, 2\n3, 3", err_y="5 %"), "error de todas"), (X.Ask("x, y, e\n1, 1, 1\n2, 2, -1\n3, 3, 1", err_y="col:2"), "columna de errores"),
])
def test_bad_errors_are_refused(ask, words):
    with pytest.raises(ValidationError, match=words):
        X.study(ask)


@pytest.mark.parametrize("text", ["", "x", "x, y", "1, 2", "1, 2\n1, 3\n1, 4", "1, 0\n2, 0\n3, 0", "1, 2\n2, 3"])
def test_too_little_gives_nothing(text):
    s = X.study(X.Ask(text))
    assert s.fit is None and X.report(s) == ""


def test_exact_data_choose_the_simplest():
    s = X.study(X.Ask(_table("x, y", [(float(x), 3.0 * x) for x in range(1, 8)])))
    assert s.fits[0][0].ley == "proporcional" and s.params[0].value == pytest.approx(3)
