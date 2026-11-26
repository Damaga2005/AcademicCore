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

Qué se mide (2026-11-12, `GATE-CIRCUITS-LAB-CI6-3.md` §2): la operación que
ejecuta la simulación, `corre(...)`, con todo lo que hace (elección de motor,
segundo camino, medidas). Desde 40 nudos `corre` usa el motor rápido
(`mna.rapido`, coma flotante); antes estas pruebas medían directamente los
motores exactos (`frequency_response`, `solve_transient`, Newton por
muestra), que no han cambiado y siguen lejos de los objetivos a este tamaño.
El OP se mide en el motor exacto (`solve_linear_dc`) y por `corre` (sellado
de CI-1 con pasos), los dos en fracciones exactas.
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
    # CI-16 (2026-11-26): el mejor de 15, no de 3. El ruido de la máquina solo suma; con 3
    # vueltas el mínimo oscilaba 15–33 ms en el contenedor (13–16 ms el mejor de 30). El
    # umbral de 20 ms no cambia.
    t = _mide(lambda: corre(c, Analisis("OP")), 15)
    print(f"OP 100 nodos (corre, sellado CI-1): {t * 1000:.1f} ms")
    assert t < 0.020


def test_ac_200_puntos_100_nodos():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    c = escalera(100, condensadores=True)
    a = Analisis("AC", {"f1": "10", "f2": "1e7", "n": 200, "fuente": "V1",
                        "entrada": "n0", "salida": "n100"})
    r = corre(c, a)
    assert r.medidas["motor"] == "rapido" and len(r.puntos) == 200
    t = _mide(lambda: corre(c, a), 3)
    print(f"AC 200 puntos, 100 nodos (corre): {t:.3f} s")
    assert t < 0.300


def test_transitorio_10000_pasos_50_nodos():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    c = escalera(50, condensadores=True)
    a = Analisis("TRAN", {"mira": "n50", "tstop": "1e-4", "h": "1e-8"})
    t0 = time.perf_counter()
    r = corre(c, a)
    t = time.perf_counter() - t0
    assert r.medidas["motor"] == "rapido" and len(r.puntos) == 10001
    print(f"Transitorio 10 000 pasos, 50 nodos (corre, con TR/2): {t:.2f} s")
    assert t < 2.0


def test_monte_carlo_1000_muestras_op_50_nodos():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    c = escalera(50)
    vars_ = {f"R{i + 1}": {"tipo": "uniforme", "min": 990, "max": 1010} for i in range(5)}
    a = Analisis("MC", {"vars": vars_, "n": 1000, "semilla": 1, "mira": ["n50"]})
    t0 = time.perf_counter()
    r = corre(c, a)
    t = time.perf_counter() - t0
    assert r.medidas["motor"] == "rapido" and r.medidas["n"] == 1000
    print(f"Monte Carlo 1000 muestras OP 50 nodos (corre): {t:.2f} s")
    assert t < 5.0
