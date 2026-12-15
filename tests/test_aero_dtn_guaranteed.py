# SPDX-License-Identifier: MIT
"""Tasas garantizadas GPS fluidas (capa 98, AE-NET-001).

Oráculos manuales del reparto proporcional a pesos: con pesos
10/90 y tasa 100, gold recibe 10/s mientras best está presente;
llegada tardía y hueco entre ventanas con tiempos calculados a mano.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    dtn_guaranteed_rate_schedule,
)

W = (("C1", D(0), D(100), D(100)),)
RATES = (("gold", D(10)), ("best", D(90)))


def _fin(result):
    return dict(result.completions)


def test_reparto_proporcional():
    r = dtn_guaranteed_rate_schedule(
        contacts=W,
        bundles=(("G1", "gold", D(100), D(0)),
                 ("BE1", "best", D(1000), D(0))),
        guaranteed_rates=RATES)
    fin = _fin(r)
    assert fin["G1"] == D(10)
    assert fin["BE1"] == D(11)  # 900 bits a 90/s hasta t=10, resto a 100/s
    assert r.makespan_s == D(11) and r.overcommitted is False
    stats = {c.class_name: c for c in r.class_stats}
    assert float(stats["gold"].achieved_rate_bps) == pytest.approx(10.0)
    assert float(stats["best"].served_bits) == 1000.0


def test_llegada_tardia_y_hueco():
    r = dtn_guaranteed_rate_schedule(
        contacts=W,
        bundles=(("BE1", "best", D(2000), D(0)),
                 ("G1", "gold", D(100), D(10))),
        guaranteed_rates=RATES)
    fin = _fin(r)
    assert fin["G1"] == D(20)
    assert fin["BE1"] == D(21)
    windows = (("C1", D(0), D(10), D(10)), ("C2", D(20), D(30), D(10)))
    r2 = dtn_guaranteed_rate_schedule(
        contacts=windows,
        bundles=(("G1", "gold", D(150), D(0)),),
        guaranteed_rates=(("gold", D(10)),))
    assert _fin(r2)["G1"] == D(25)
    assert float(r2.class_stats[0].busy_s) == 15.0


def test_sobrecompromiso_y_dominio():
    r = dtn_guaranteed_rate_schedule(
        contacts=(("C1", D(0), D(100), D(50)),),
        bundles=(("G1", "gold", D(100), D(0)),
                 ("BE1", "best", D(1000), D(0))),
        guaranteed_rates=RATES)
    assert r.overcommitted is True
    fin = _fin(r)
    # reparto 50·10/100=5 y 45: gold acaba en 20
    assert fin["G1"] == D(20)
    with pytest.raises(ControlError):
        dtn_guaranteed_rate_schedule(
            contacts=W, bundles=(("X", "vip", D(1), D(0)),),
            guaranteed_rates=RATES)
    with pytest.raises(ControlError):  # ventanas solapadas
        dtn_guaranteed_rate_schedule(
            contacts=(("C1", D(0), D(50), D(10)),
                      ("C2", D(40), D(60), D(10))),
            bundles=(("G1", "gold", D(1), D(0)),),
            guaranteed_rates=RATES)


def test_dtn_guarantee_feasibility():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.orbital.contact_scheduling import (
        dtn_guarantee_feasibility,
    )

    win = (("C1", DD(0), DD(3600), DD(1000000)),)
    f1 = dtn_guarantee_feasibility(
        contacts=win, guaranteed_rates=(("A", DD(400000)), ("B", DD(400000))))
    assert f1.feasible and f1.total_guaranteed_bps == DD(800000)
    assert f1.worst_window_id is None and f1.worst_deficit_bps == DD(0)
    f2 = dtn_guarantee_feasibility(
        contacts=win, guaranteed_rates=(("A", DD(700000)), ("B", DD(700000))))
    assert not f2.feasible and f2.worst_window_id == "C1"
    assert f2.worst_deficit_bps == DD(400000)
    assert f2.windows == (("C1", DD(1000000), DD(400000)),)
    f3 = dtn_guarantee_feasibility(contacts=(), guaranteed_rates=(("A", DD(1)),))
    assert not f3.feasible and f3.worst_window_id is None
    assert f3.worst_deficit_bps == DD(1)
