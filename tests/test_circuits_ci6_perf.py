# SPDX-License-Identifier: MIT
"""CI-6 §8.15: rendimiento de la simulación nativa frente a los objetivos.

`perf`: se lanza a mano (``pytest -m perf``); los umbrales no se relajan. Las
mediciones dependen de la máquina («portátil medio» en la spec): el gate
registra las cifras de la máquina en que se midieron.

| Operación (§8.15) | Objetivo |
|---|---|
| OP de 100 nodos (lineal) | < 20 ms |
| AC 200 puntos, 100 nodos | < 300 ms |
| Transitorio 10 000 pasos, 50 nodos | < 2 s |
| Monte Carlo 1 000 muestras OP (50 nodos) | < 5 s |
"""

from __future__ import annotations

import time
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.perf


def escalera(n: int, condensadores: bool = False) -> Circuit:
    c = Circuit(f"escalera{n}")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}}
                    if condensadores else {}, {}))
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        if condensadores:
            c.add(Component(f"C{i + 1}", "C", q("1 nF"), {"1": f"n{i + 1}", "2": "0"}))
        else:
            c.add(Component(f"R{1000 + i}", "R", q("10 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    return c


def _mide(fun, repeticiones: int = 1) -> float:
    mejor = float("inf")
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        fun()
        mejor = min(mejor, time.perf_counter() - t0)
    return mejor


def test_op_100_nodos_motor_lineal():
    from academic_core.domain.circuits.mna.solver import solve_linear_dc
    c = escalera(100)
    t = _mide(lambda: solve_linear_dc(c), 3)
    print(f"OP 100 nodos (solve_linear_dc): {t * 1000:.1f} ms")
    assert t < 0.020


def test_op_100_nodos_por_corre():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    c = escalera(100)
    t = _mide(lambda: corre(c, Analisis("OP")), 1)
    print(f"OP 100 nodos (corre, sellado CI-1): {t * 1000:.1f} ms")
    assert t < 0.020


def test_ac_200_puntos_100_nodos():
    from academic_core.domain.circuits.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c = escalera(100, condensadores=True)
    fs = [Quantity(D(10) * D(10) ** (D(k) / 40), parse_unit("Hz")) for k in range(200)]
    d = ResponseDefinition("transfer", (Endpoint("voltage", "n0", "0"),
                                        Endpoint("voltage", "n100", "0"), "V1"))
    t = _mide(lambda: frequency_response(c, d, fs), 1)
    print(f"AC 200 puntos, 100 nodos: {t:.2f} s")
    assert t < 0.300


def test_transitorio_10000_pasos_50_nodos():
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    c = escalera(50, condensadores=True)
    h = D("1e-8")
    cfg = TransientConfig("TR", h * 10000, h, h, h, D("1e-9"), D("1e-12"), adaptive=False)
    t = _mide(lambda: solve_transient(c, cfg), 1)
    print(f"Transitorio 10 000 pasos, 50 nodos: {t:.1f} s")
    assert t < 2.0


def test_monte_carlo_1000_muestras_op_50_nodos():
    from academic_core.domain.circuits.circuits import sim_mc
    c = escalera(50)
    vars_ = {f"R{i + 1}": {"tipo": "uniforme", "min": 990, "max": 1010} for i in range(5)}
    t = _mide(lambda: sim_mc.monte_carlo(c, vars_, sim_mc.medida_nudo("n50"), 1000, 1), 1)
    print(f"Monte Carlo 1000 muestras OP 50 nodos: {t:.1f} s")
    assert t < 5.0
