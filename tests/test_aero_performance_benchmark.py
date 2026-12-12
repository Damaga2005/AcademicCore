# SPDX-License-Identifier: MIT
"""Benchmarks de rendimiento/escalabilidad (Oleada 6, capa 68).

Los tiempos absolutos dependen de la máquina (mínimo de reps con
perf_counter); las aserciones son de estructura y de ratios de escalado
con cotas laxas: por llamada Kepler ~1 al duplicar llamadas, RK4 ~2 al
duplicar pasos, FEM superlineal al crecer la malla (resolución densa).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    engine_performance_benchmark,
)


def test_benchmark_escalados():
    r = engine_performance_benchmark(repeats=3)
    assert r.repeats == 3 and len(r.rows) == 7
    assert all(row.seconds_per_batch > 0 for row in r.rows)
    assert 0.5 < r.kepler_scaling < 2.0
    assert 1.2 < r.rk4_scaling < 4.0
    assert r.fem_scaling > 2.0
    names = [row.name for row in r.rows]
    assert "collision_probability" in names
    with pytest.raises(ControlError):
        engine_performance_benchmark(repeats=0)