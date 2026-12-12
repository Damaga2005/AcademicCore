# SPDX-License-Identifier: MIT
"""Planificación óptima exacta de contactos (capa 82, AE-GND-001).

Oráculo de fuerza bruta: enumeración independiente de todas las
permutaciones de prioridad ejecutadas con el greedy existente; el
óptimo del motor debe igualar su objetivo lexicográfico
(completadas, bits) y su desempate por tupla de ids, tanto en el
contraejemplo manual como en instancias pequeñas pseudoaleatorias.
"""

from __future__ import annotations

import itertools
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    contact_schedule,
    contact_schedule_optimal,
)


def _objective(schedule):
    completed = sum(1 for _tid, fin in schedule.completion_times
                    if fin is not None)
    return (completed, schedule.total_bits_transferred)


def _brute(windows, tasks):
    by_id = {t[0]: t for t in tasks}
    best = None
    for perm in itertools.permutations(by_id.keys()):
        sched = contact_schedule(
            windows=windows, tasks=tuple(by_id[tid] for tid in perm))
        key = (_objective(sched),)
        if best is None or key > best[0] or (key == best[0] and perm < best[1]):
            best = (key, perm, sched)
    return best


def test_contraejemplo_greedy():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0)), ("S1", "SAT", D(10), D(0)),
             ("S2", "SAT", D(10), D(0)))
    greedy = contact_schedule(windows=windows, tasks=tasks)
    assert _objective(greedy)[0] == 1
    r = contact_schedule_optimal(windows=windows, tasks=tasks)
    assert r.order == ("S1", "S2", "BIG")
    assert _objective(r.schedule) == (2, D(20))
    assert r.permutations_evaluated == 6


def test_fuerza_bruta_instancias_pequenas():
    rng = random.Random(42)
    for trial in range(6):
        windows = []
        t = 0
        for wi in range(3):
            dur = rng.randint(5, 15)
            windows.append((f"W{wi}", f"ST{wi % 2}", "SAT", D(t),
                            D(t + dur), D(rng.randint(1, 3))))
            t += dur + rng.randint(0, 5)
        tasks = tuple(
            (f"T{ti}", "SAT", D(rng.randint(0, 25)),
             D(rng.randint(0, 20))) for ti in range(5))
        windows_t = tuple(windows)
        r = contact_schedule_optimal(windows=windows_t, tasks=tasks)
        _key, perm, sched = _brute(windows_t, tasks)
        assert r.order == perm
        assert _objective(r.schedule) == _objective(sched)
        assert r.schedule.completion_times == sched.completion_times
        greedy = contact_schedule(windows=windows_t, tasks=tasks)
        assert _objective(r.schedule) >= _objective(greedy)
        assert r.permutations_evaluated == 120


def test_dominio_optimo():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),)
    nine = tuple((f"T{i}", "SAT", D(1), D(0)) for i in range(9))
    with pytest.raises(ControlError):
        contact_schedule_optimal(windows=windows, tasks=nine)
    dup = (("A", "SAT", D(1), D(0)), ("A", "SAT", D(1), D(0)))
    with pytest.raises(ControlError):
        contact_schedule_optimal(windows=windows, tasks=dup)