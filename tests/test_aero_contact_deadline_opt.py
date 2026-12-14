# SPDX-License-Identifier: MIT
"""Óptimo exacto con deadlines por B&B (capa 83, AE-GND-001).

Oráculo de fuerza bruta independiente: el test reimplementa el relleno
por tarea en una ordenación (ventanas cronológicas, serialización
estación/satélite, tope por deadline) y enumera todas las
permutaciones en instancias pequeñas con deadlines aleatorios; el
motor B&B debe igualar su objetivo lexicográfico y su orden.
"""

from __future__ import annotations

import itertools
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import (
    ControlError,
    ControlStatus,
)
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    contact_schedule_deadlines_optimal,
)


def _fill_eval(windows, tasks, order):
    by_id = {t[0]: t for t in tasks}
    ws = sorted(windows, key=lambda w: (w[3], w[1], w[2], w[0]))
    station_free, sat_free = {}, {}
    finishes, leftovers = {}, {}
    total = D(0)
    for tid in order:
        _tid, sat, vol, ready, deadline = by_id[tid]
        remaining = vol
        finish = D(0) if vol == 0 else None
        for wid, station, wsat, t0, t1, rate in ws:
            if remaining <= 0:
                break
            if wsat != sat:
                continue
            start = max(t0, ready, station_free.get(station, D(0)),
                        sat_free.get(sat, D(0)))
            limit = t1 if deadline is None else min(t1, deadline)
            if start >= limit:
                continue
            xfer = min(remaining, (limit - start) * rate)
            end = start + xfer / rate
            station_free[station] = end
            sat_free[sat] = end
            remaining -= xfer
            if remaining == 0:
                finish = end
        finishes[tid] = finish
        leftovers[tid] = remaining
        total += vol - remaining
    completed = sum(1 for v in finishes.values() if v is not None)
    return (completed, total), finishes, leftovers


def _brute(windows, tasks):
    best = None
    for perm in itertools.permutations([t[0] for t in tasks]):
        key, finishes, leftovers = _fill_eval(windows, tasks, perm)
        if best is None or key > best[0] or (key == best[0] and perm < best[1]):
            best = (key, perm, finishes, leftovers)
    return best


def test_contraejemplo_deadlines():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)),
               ("W3", "STA", "SAT", D(20), D(30), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(30)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20)))
    greedy_key, _, _ = _fill_eval(windows, tasks, ("BIG", "S1", "S2"))
    assert greedy_key == (1, D(20))  # BIG completa 15 y S2 transfiere 5 parciales
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    assert r.order == ("S1", "S2", "BIG")
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20) and fin["BIG"] is None
    assert r.schedule.total_bits_transferred == D(30)
    assert r.schedule.unscheduled == (("BIG", D(5)),)


def test_fuerza_bruta_aleatoria():
    rng = random.Random(7)
    for _trial in range(4):
        windows = []
        t = 0
        for wi in range(3):
            dur = rng.randint(5, 15)
            windows.append((f"W{wi}", "STA", "SAT", D(t), D(t + dur),
                            D(rng.randint(1, 3))))
            t += dur
        tasks = []
        for ti in range(6):
            ready = rng.randint(0, 15)
            deadline = (None if rng.random() < 0.3
                        else D(ready + rng.randint(5, 40)))
            tasks.append((f"T{ti}", "SAT", D(rng.randint(0, 20)),
                          D(ready), deadline))
        windows_t, tasks_t = tuple(windows), tuple(tasks)
        r = contact_schedule_deadlines_optimal(windows=windows_t,
                                               tasks=tasks_t)
        key, perm, finishes, _left = _brute(windows_t, tasks_t)
        assert r.order <= perm  # empate: el motor (prec50) puede dar el orden lexicográfico menor
        seg_total = sum((s.bits_transferred for s in r.schedule.segments), D(0))
        assert abs(float(seg_total)
                   - float(r.schedule.total_bits_transferred)) < 1e-9
        last_end = {}
        for seg in r.schedule.segments:
            last_end[seg.task_id] = seg.end_s
        for tid, fin in r.schedule.completion_times:
            if fin is not None:
                assert last_end[tid] == fin
        completed = sum(1 for v in finishes.values() if v is not None)
        assert completed == key[0]
        assert abs(float(r.schedule.total_bits_transferred) - float(key[1])) < 1e-9


def test_dominio_bnb():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),)
    tasks = tuple((f"T{i}", "SAT", D(5), D(0), D(10)) for i in range(1061))
    with pytest.raises(ControlError) as exc:
        contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    assert exc.value.status == ControlStatus.UNSUPPORTED
    few = tuple((f"T{i}", "SAT", D(5), D(0), D(10)) for i in range(6))
    with pytest.raises(ControlError) as exc2:
        contact_schedule_deadlines_optimal(windows=windows, tasks=few,
                                           node_budget=3)
    assert exc2.value.status == ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError):
        contact_schedule_deadlines_optimal(
            windows=windows,
            tasks=(("A", "SAT", D(1), D(5), D(2)),))