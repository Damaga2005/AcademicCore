# SPDX-License-Identifier: MIT
"""Área, volumen de revolución y longitud de arco con letras, frente a SciPy. No hay ejercicios oficiales."""

from __future__ import annotations

import math

import pytest
from scipy.integrate import quad

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.errors import AcademicCoreError


def pide(texto: str):
    g = math_detect.detect(texto)[0]
    assert g.op == "aplicacion_integral"
    return math_solver.solve(g.op, g.entry)


CASOS = [
    ("área entre y=x² e y=ax", {"a": 1.7}, lambda e: quad(lambda x: e["a"] * x - x * x, 0, e["a"])[0]),
    ("área entre y=ax e y=x² entre 0 y a", {"a": 0.6}, lambda e: quad(lambda x: e["a"] * x - x * x, 0, e["a"])[0]),
    ("área entre y=x² e y=a²", {"a": 1.7}, lambda e: quad(lambda x: e["a"] ** 2 - x * x, -e["a"], e["a"])[0]),
    ("área entre y=a/x e y=0 entre 1 y b", {"a": 2.0, "b": 3.0}, lambda e: quad(lambda x: e["a"] / x, 1, e["b"])[0]),
    ("longitud de arco de y=x² entre 0 y a", {"a": 1.3}, lambda e: quad(lambda x: math.sqrt(1 + 4 * x * x), 0, e["a"])[0]),
    ("longitud de arco de y=ax entre 0 y b", {"a": 1.3, "b": 2.0}, lambda e: math.hypot(e["b"], e["a"] * e["b"])),
    ("volumen de y=r·x/h alrededor de OX entre 0 y h", {"r": 1.3, "h": 2.0}, lambda e: math.pi * e["r"] ** 2 * e["h"] / 3),
    ("volumen de y=sqrt(r²-x²) alrededor de OX entre -r y r", {"r": 1.3}, lambda e: 4 / 3 * math.pi * e["r"] ** 3),
    ("volumen de y=x² entre 0 y a alrededor del eje y", {"a": 1.3}, lambda e: 2 * math.pi * quad(lambda x: x ** 3, 0, e["a"])[0]),
]


@pytest.mark.parametrize("texto, env, esperado", CASOS, ids=[c[0] for c in CASOS])
def test_frente_a_scipy(texto, env, esperado):
    r = pide(texto)
    assert r.seal["id"] == "ok"
    assert valor_real(mvexpr_parser.parse(r.rows[0]["text"]), env) == pytest.approx(esperado(env), rel=1e-9)
    assert any("> 0" in n for n in r.notes)


def test_el_orden_de_los_extremos_se_dice():
    assert "Si 1 < b" in pide("área entre y=a/x e y=0 entre 1 y b").notes


def test_si_las_curvas_se_cruzan_no_se_contesta():
    with pytest.raises(AcademicCoreError, match="se cruzan"):
        pide("área entre y=x e y=a entre 0 y 2a")


def test_con_numeros_sigue_igual():
    assert "1/6" in pide("área entre y=x² e y=x").rows[0]["text"]
