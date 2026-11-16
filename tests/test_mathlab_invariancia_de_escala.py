# SPDX-License-Identifier: MIT
"""Propiedad (2026-11-16): para las operaciones lineales del Math Lab, multiplicar la entrada por 1/k debe dar el resultado dividido por k, a CUALQUIER escala. Una tolerancia con suelo
absoluto (``max(1.0, |b|)``) hacia que ``integrar(x/10^13, 0..5)`` saliera x2 con sello «verificado»; esta prueba recorre escalas de 1 a 1e-16 en las operaciones lineales mas usadas
por los ejercicios de Circuits. No prueba corrección general: solo invarianza de escala de estas operaciones en estos casos."""
from __future__ import annotations

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx

ESCALAS = [1, 10 ** 3, 10 ** 6, 10 ** 9, 10 ** 12, 10 ** 13, 10 ** 14, 10 ** 16]


def _r(op, entrada):
    r = ML.calcular(ML.Peticion(op, entrada))
    assert r.sello.verdict == "verificado", (op, entrada, r.sello)
    return r


def _valor(r, env):
    if r.exacto_expr is not None:
        return mx.valor_real(r.exacto_expr, env)
    return float(r.aproximado.real)


@pytest.mark.parametrize("k", ESCALAS)
@pytest.mark.parametrize("op,entrada,env", [
    ("derivar", lambda k: {"expr": f"x^3/{k}", "var": "x"}, {"x": 1.7}),
    ("derivar", lambda k: {"expr": f"sin(x)*x/{k}", "var": "x"}, {"x": 0.9}),
    ("primitiva", lambda k: {"expr": f"x^2/{k}", "var": "x"}, {"x": 1.3}),
    ("primitiva", lambda k: {"expr": f"cos(x)/{k}", "var": "x"}, {"x": 0.4}),
    ("integrar", lambda k: {"expr": f"x/{k}", "var": "x", "a": "0", "b": "5"}, {}),
    ("integrar", lambda k: {"expr": f"x^2/{k}", "var": "x", "a": "0", "b": "3"}, {}),
    ("integrar", lambda k: {"expr": f"sin(x)^2/{k}", "var": "x", "a": "0", "b": "2*pi"}, {}),
    ("laplace", lambda k: f"e^(-t)*u(t)/{k}", {"s": 2.0}),
    ("transformada_z", lambda k: f"(1/2)^n*u[n]/{k}", {"z": 3.0}),
])
def test_las_operaciones_lineales_son_invariantes_de_escala(op, entrada, env, k):
    base, escalada = _r(op, entrada(1)), _r(op, entrada(k))
    v1, vk = _valor(base, env), _valor(escalada, env)
    assert vk * k == pytest.approx(v1, rel=1e-9), (op, k, v1, vk)


@pytest.mark.parametrize("k", ESCALAS)
def test_los_extremos_absolutos_son_invariantes_de_escala(k):
    r = _r("extremos_absolutos", {"expr": f"x*(2-x)/{k}", "var": "x", "a": "0", "b": "2"})
    assert r.exacto.startswith("máximo absoluto " + ("1" if k == 1 else f"1/{k}") + " en x = 1")
