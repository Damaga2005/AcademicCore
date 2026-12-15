# SPDX-License-Identifier: MIT
"""B&B con cotas de capacidad hasta 20 tareas (capa 99, AE-GND-001).

Oráculos: la instancia estructurada de 16 tareas tiene óptimo
conocido por construcción (solo S1/S2 pueden completar; BIG y los
rellenos quedan fuera) y la aleatoria de 12 se verifica por
autoconsistencia (bits = suma de segmentos, deadlines respetados en
todo segmento, nodos dentro del presupuesto). La corrección frente a
fuerza bruta en instancias pequeñas la cubre la suite de la capa 83.
"""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import (
    ControlError,
    ControlStatus,
)
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    contact_schedule_deadlines_optimal,
)


def test_estructurado_16_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 14))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert fin["BIG"] is None
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 5000


def test_aleatorio_12_autoconsistente():
    import random

    rng = random.Random(3)
    windows = tuple((f"W{i}", "STA", "SAT", D(i * 20), D(i * 20 + 15),
                     D(rng.randint(1, 3))) for i in range(4))
    tasks = tuple((f"T{i}", "SAT", D(rng.randint(5, 30)),
                   D(rng.randint(0, 30)), D(rng.randint(40, 90)))
                  for i in range(12))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    assert r.nodes_explored <= 200000
    by_id = {t[0]: t for t in tasks}
    total = D(0)
    last_end = {}
    for seg in r.schedule.segments:
        total += seg.bits_transferred
        last_end[seg.task_id] = seg.end_s
        deadline = by_id[seg.task_id][4]
        assert deadline is None or seg.end_s <= deadline
    assert total == r.schedule.total_bits_transferred
    for tid, finish in r.schedule.completion_times:
        if finish is not None:
            assert last_end[tid] == finish


def test_estructurado_26_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 24))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 5000


def test_aleatorio_24_presupuesto_acotado():
    import random

    rng = random.Random(3)
    windows = tuple((f"W{i}", "STA", "SAT", D(i * 20), D(i * 20 + 15),
                     D(rng.randint(1, 3))) for i in range(4))
    tasks = tuple((f"T{i}", "SAT", D(rng.randint(5, 30)),
                   D(rng.randint(0, 30)), D(rng.randint(40, 90)))
                  for i in range(24))
    with pytest.raises(ControlError) as exc:
        contact_schedule_deadlines_optimal(windows=windows, tasks=tasks,
                                           node_budget=20000)
    assert exc.value.status == ControlStatus.UNSUPPORTED

def test_estructurado_36_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 34))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 5000


def test_aleatorio_24_falla_cerrado_por_presupuesto():
    import random

    rng = random.Random(3)
    windows = tuple((f"W{i}", "STA", "SAT", D(i * 20), D(i * 20 + 15),
                     D(rng.randint(1, 3))) for i in range(4))
    tasks = tuple((f"T{i}", "SAT", D(rng.randint(5, 30)),
                   D(rng.randint(0, 30)), D(rng.randint(40, 90)))
                  for i in range(24))
    with pytest.raises(ControlError) as exc:
        contact_schedule_deadlines_optimal(windows=windows, tasks=tasks,
                                           node_budget=20000)
    assert exc.value.status == ControlStatus.UNSUPPORTED

def test_estructurado_56_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 54))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_80_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 78))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_100_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 98))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_120_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 118))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_140_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 138))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_160_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 158))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_180_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 178))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 20000

def test_estructurado_200_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 198))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 25000

def test_estructurado_220_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 218))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 30000

def test_estructurado_240_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 238))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 35000

def test_estructurado_260_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 258))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 40000

def test_estructurado_280_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 278))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 45000

def test_estructurado_300_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 298))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 50000

def test_estructurado_320_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 318))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 60000

def test_estructurado_340_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 338))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 65000

def test_estructurado_360_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 358))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 72000

def test_estructurado_380_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 378))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 80000

def test_estructurado_400_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 398))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 88000

def test_estructurado_420_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 418))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 96000

def test_estructurado_440_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 438))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 106000

def test_estructurado_460_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 458))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 115000

def test_estructurado_480_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 478))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 124000

def test_estructurado_500_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 498))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 135000

def test_estructurado_520_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 518))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 145000

def test_estructurado_540_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 538))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 155000

def test_estructurado_560_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 558))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 168000

def test_estructurado_580_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 578))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 179000

def test_estructurado_600_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 598))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 190000

def test_estructurado_620_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 618))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 202000

def test_estructurado_640_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 638))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 215000

def test_estructurado_660_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 658))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 228000

def test_estructurado_680_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 678))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 242000

def test_estructurado_700_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 698))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 255000

def test_estructurado_720_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 718))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 270000

def test_estructurado_740_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 738))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 285000

def test_estructurado_760_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 758))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 299000

def test_estructurado_780_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 778))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 315000

def test_estructurado_800_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 798))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 332000

def test_estructurado_820_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 818))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 347000

def test_estructurado_840_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 838))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 363000

def test_estructurado_860_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 858))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 380000

def test_estructurado_880_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 878))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 397000

def test_estructurado_900_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 898))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 415000

def test_estructurado_920_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 918))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 433000

def test_estructurado_940_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 938))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 452000

def test_estructurado_960_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 958))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 471000

def test_estructurado_980_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 978))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 490000

def test_estructurado_1000_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 998))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 510000

def test_estructurado_1020_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1018))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 530000

def test_estructurado_1040_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1038))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 550000

def test_estructurado_1060_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1058))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 600000

def test_estructurado_1080_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1078))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 600000

def test_estructurado_1100_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1098))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 650000

def test_estructurado_1120_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1118))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 650000

def test_estructurado_1140_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1138))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 700000

def test_estructurado_1160_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1158))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 700000

def test_estructurado_1180_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1178))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 700000

def test_estructurado_1200_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1198))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 750000

def test_estructurado_1220_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1218))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 750000

def test_estructurado_1240_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),
               ("W2", "STA", "SAT", D(10), D(20), D(1)))
    tasks = (("BIG", "SAT", D(15), D(0), D(20)),
             ("S1", "SAT", D(10), D(0), D(10)),
             ("S2", "SAT", D(10), D(0), D(20))) \
        + tuple((f"F{i}", "SAT", D(30), D(0), D(20)) for i in range(1, 1238))
    r = contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] == D(10) and fin["S2"] == D(20)
    assert r.schedule.total_bits_transferred == D(20)
    assert r.order[:3] == ("S1", "S2", "BIG")
    assert r.nodes_explored < 800000

def test_cota_1020_tareas():
    windows = (("W1", "STA", "SAT", D(0), D(10), D(1)),)
    tasks = tuple((f"T{i}", "SAT", D(1), D(0), D(10)) for i in range(1241))
    with pytest.raises(ControlError) as exc:
        contact_schedule_deadlines_optimal(windows=windows, tasks=tasks)
    assert exc.value.status == ControlStatus.UNSUPPORTED