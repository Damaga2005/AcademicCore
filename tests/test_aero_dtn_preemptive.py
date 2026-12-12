# SPDX-License-Identifier: MIT
"""QoS dinámico preemptivo DTN (capa 97, AE-NET-001).

Oráculos manuales de la línea temporal: preempción estricta por
prioridad con fragmentos exactos, sin preempción a igual prioridad,
truncamiento por expiración y reanudación entre contactos.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    dtn_preemptive_schedule,
)

C1 = (("C1", "A", "B", D(0), D(100), D(1)),)


def _segs(result, tid=None):
    return [(s.task_id, s.window_id, float(s.start_s), float(s.end_s),
             float(s.bits_transferred))
            for s in result.segments
            if tid is None or s.task_id == tid]


def test_preempcion_estricta():
    r = dtn_preemptive_schedule(
        contacts=C1,
        bundles=(("LOW", "A", "B", D(50), D(0), None, 1),
                 ("HIGH", "A", "B", D(10), D(10), None, 10)))
    assert _segs(r) == [("LOW", "C1", 0.0, 10.0, 10.0),
                        ("HIGH", "C1", 10.0, 20.0, 10.0),
                        ("LOW", "C1", 20.0, 60.0, 40.0)]
    fin = {d.bundle_id: d for d in r.deliveries}
    assert fin["HIGH"].delivered and fin["HIGH"].arrival_s == D(20)
    assert fin["LOW"].delivered and fin["LOW"].arrival_s == D(60)
    assert r.undelivered == ()


def test_igual_prioridad_no_preempta():
    r = dtn_preemptive_schedule(
        contacts=C1,
        bundles=(("LOW", "A", "B", D(50), D(0), None, 5),
                 ("SAME", "A", "B", D(10), D(10), None, 5)))
    assert _segs(r, "LOW") == [("LOW", "C1", 0.0, 50.0, 50.0)]
    fin = {d.bundle_id: d for d in r.deliveries}
    assert fin["SAME"].arrival_s == D(60)


def test_expiracion_y_reanudacion():
    r = dtn_preemptive_schedule(
        contacts=C1,
        bundles=(("LOW", "A", "B", D(50), D(0), D(15), 1),))
    assert _segs(r) == [("LOW", "C1", 0.0, 15.0, 15.0)]
    assert r.undelivered == ("LOW",)
    windows = (("C1", "A", "B", D(0), D(10), D(1)),
               ("C2", "A", "B", D(20), D(40), D(1)))
    r2 = dtn_preemptive_schedule(
        contacts=windows,
        bundles=(("LOW", "A", "B", D(25), D(0), None, 1),))
    assert _segs(r2) == [("LOW", "C1", 0.0, 10.0, 10.0),
                         ("LOW", "C2", 20.0, 35.0, 15.0)]
    assert r2.deliveries[0].arrival_s == D(35)
    assert r2.deliveries[0].hops == ("C1", "C2")


def test_dominio_preemptivo():
    with pytest.raises(ControlError):
        dtn_preemptive_schedule(
            contacts=C1,
            bundles=(("X", "A", "B", D(1), D(0), None, -1),))
    with pytest.raises(ControlError):
        dtn_preemptive_schedule(
            contacts=C1,
            bundles=(("X", "A", "B", D(1), D(0), None, 1),
                     ("X", "A", "B", D(1), D(0), None, 2)))