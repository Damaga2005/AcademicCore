# SPDX-License-Identifier: MIT
"""Partir un ejercicio en sus apartados."""

from __future__ import annotations

import pytest

from academic_core.application.physics_phrases import by_topic
from academic_core.application.statement_parts import parts
from tests.test_physics_validacion_oficial_evau_madrid import ENUNCIADOS, EXAMENES


def test_cada_apartado_lleva_lo_comun_y_los_datos_del_final():
    a, b = parts("Un coche va a 20 m/s. Calcule:\n  a) La distancia en 5 s.\n  b) El tiempo para 1 km. Dato: g = 9,8 m/s²")
    assert a.text == "Un coche va a 20 m/s. Calcule: La distancia en 5 s. Dato: g = 9,8 m/s²"
    assert (b.label, b.asks) == ("b", "El tiempo para 1 km.") and b.text.endswith("El tiempo para 1 km. Dato: g = 9,8 m/s²")


@pytest.mark.parametrize("texto, marcas", [
    ("Halla a) x b) y c) z", "abc"), ("Halla (a) x (b) y", "ab"), ("Halla A) x B) y", "ab"), ("Halla 1) x 2) y", "12"), ("Halla a.- x b.- y", "ab"),
    ("Halla a) x b) con lo del apartado a) y c) z", "abc"),
    ("Halla a) x", ""), ("Halla b) x c) y", ""), ("La función f(a) = 2 y f(b) = 3", ""), ("(a, b) y (c, d)", ""), ("Los puntos (b, a) y (a, b). Halla a) x b) y", "ab"), ("", ""), ("a) b)", "")])
def test_las_marcas(texto, marcas):
    assert "".join(p.label for p in parts(texto)) == marcas


@pytest.mark.parametrize("curso, ejercicio", [(c, e) for c, ex in EXAMENES.items() for e in ex])
def test_un_ejercicio_oficial_entero_se_lee_igual_que_por_apartados(curso, ejercicio):
    comun, *cada = EXAMENES[curso][ejercicio]
    entero = comun.format("\n".join(f"  {k}) {t}" for k, t in zip("abc", cada, strict=False)))
    hay = parts(entero)
    assert len(hay) == len(cada) and all(p.asks.startswith(t) for p, t in zip(hay, cada, strict=True))
    for p in hay:
        junto, solo = by_topic(p.text), by_topic(ENUNCIADOS[curso, ejercicio + p.label])
        assert (junto and junto.entry) == (solo and solo.entry)
