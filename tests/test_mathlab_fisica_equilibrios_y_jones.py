# SPDX-License-Identifier: MIT
"""Lo que salió al repasar los ejemplos de física uno a uno con fórmulas aparte."""

import pytest

from academic_core.application.math_solver import solve
from academic_core.application.math_text import pretty


def filas(op, entrada):
    return [f["text"] for f in solve(op, entrada).rows]


def pozo(*coef, **mas):
    return {"potencial": {"tipo": "poli", "coef": list(coef), "m": 1}, **mas}


def test_equilibrio_con_segunda_derivada_nula():
    assert filas("fisica", {"calculo": "equilibrio", **pozo(0, 0, 0, 1), "x0": -10, "x1": 10}) == ["x = 0 (no es máximo ni mínimo)"]
    assert filas("fisica", {"calculo": "equilibrio", **pozo(0, 0, 0, 0, -1, 0, 1), "x0": -10, "x1": 10})[1] == "x = 0 (inestable)"
    assert filas("fisica", {"calculo": "equilibrio", **pozo(0, 0, 0, 0, 1), "x0": -10, "x1": 10}) == ["x = 0 (estable)"]


def test_oscilacion_en_un_pozo_de_cuarto_grado():
    """T = 4∫₀¹ dx/√(2(1−x⁴)) = 4·1,3110287771/√2 (integral de la lemniscata)."""
    t = filas("fisica", {"calculo": "oscilacion", **pozo(0, 0, 0, 0, 1), "E": 1})
    assert "T = 3,70815 s" in t[1] and 4 * 1.3110287771 / 2 ** .5 == pytest.approx(3.70815, abs=5e-6)


def test_vectores_de_jones_con_la_unidad_imaginaria():
    """Circular contra lineal: la mitad de la potencia."""
    assert filas("polarizacion", {"calculo": "plf", "e1": [1, "i"], "e2": [1, 0]}) == ["0,5"]
    with pytest.raises(Exception):
        solve("polarizacion", {"calculo": "plf", "e1": [1, "1+i"], "e2": [1, "a"]})


def test_condensadores_en_paralelo():
    assert filas("campos", {"calculo": "condensador", "tipo": "paralelo", "caps": [1, 2]}) == ["C = 3 F"]


@pytest.mark.parametrize("antes, ahora", [("2*exp(-2*t) + exp(-t)", "2·e^(-2·t) + e⁻ᵗ"), ("exp(x)^2", "(eˣ)²"), ("exp(-1)*pi", "e⁻¹·π"), ("texp(2)", "texp(2)")])
def test_la_exponencial_en_pantalla(antes, ahora):
    assert pretty(antes) == ahora
