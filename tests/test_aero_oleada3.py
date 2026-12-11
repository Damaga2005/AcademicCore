# SPDX-License-Identifier: MIT
"""Oleada 3 (capa 57): cadena regenerativa, planificación de contactos y DTN.

Oráculos: C/N0 de bajada recomputado en float (FSPL clásica) independiente
del motor; segmentos/completaciones del planificador y llegadas DTN
calculados a mano en el diseño del test; TTL y dominios fail-closed.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    contact_schedule,
    dtn_route_bundles,
)
from academic_core.domain.circuits.satcom import link_problems as LP


def test_regenerativo_contra_calculo_independiente():
    r = LP.regenerative_transponder_budget(
        symbol_rate_msps=D(30), rolloff=D("0.2"), uplink_esno_db=D(10),
        link_margin_db=D(1), downlink_sat_eirp_dbw=D(40),
        downlink_distance_km=D(38000), downlink_frequency_ghz=D(12),
        earth_g_over_t_dbk=D(25))
    fspl = 92.45 + 20 * math.log10(38000) + 20 * math.log10(12)
    cn0_exp = 40 - fspl + 25 + 228.5991
    assert abs(float(r.downlink_cn0_dbhz) - cn0_exp) < 0.05
    up = LP.acm_select_modcod(available_esno_db=D(10), link_margin_db=D(1))
    rs_sym = 30e6 / 1.2
    assert r.uplink_modcod_name == up.modcod.name
    assert abs(float(r.uplink_rate_bps)
               - float(up.modcod.spectral_efficiency_bps_per_symbol) * rs_sym) < 1.0
    assert r.bottleneck == "uplink"
    assert float(r.delivered_rate_bps) == float(r.uplink_rate_bps)
    assert r.downlink_modcod_name is not None and r.downlink_margin_db is not None
    muerto = LP.regenerative_transponder_budget(
        symbol_rate_msps=D(30), rolloff=D("0.2"), uplink_esno_db=D(-5),
        downlink_sat_eirp_dbw=D(40), downlink_distance_km=D(38000),
        downlink_frequency_ghz=D(12), earth_g_over_t_dbk=D(25))
    assert muerto.delivered_rate_bps == 0 and muerto.bottleneck == "uplink"


def test_planificador_contactos_a_mano():
    sch = contact_schedule(
        windows=(("W1", "STA", "SAT1", D(0), D(100), D(1000)),
                 ("W3", "STA", "SAT1", D(120), D(200), D(500)),
                 ("W2", "STB", "SAT1", D(150), D(250), D(2000))),
        tasks=(("T1", "SAT1", D(150000), D(0)), ("T2", "SAT1", D(50000), D(0))))
    segs = [(s.task_id, s.window_id, float(s.start_s), float(s.end_s),
             float(s.bits_transferred)) for s in sch.segments]
    assert segs == [("T1", "W1", 0.0, 100.0, 100000.0),
                    ("T1", "W3", 120.0, 200.0, 40000.0),
                    ("T1", "W2", 200.0, 205.0, 10000.0),
                    ("T2", "W2", 205.0, 230.0, 50000.0)]
    assert [(t, float(c)) for t, c in sch.completion_times] == [("T1", 205.0),
                                                                 ("T2", 230.0)]
    assert sch.unscheduled == ()
    falta = contact_schedule(
        windows=(("W1", "STA", "SAT1", D(0), D(10), D(100)),),
        tasks=(("TX", "SAT1", D(5000), D(0)),))
    assert falta.completion_times == (("TX", None),)
    assert falta.unscheduled == (("TX", D(4000)),)
    with pytest.raises(ControlError):
        contact_schedule(
            windows=(("W1", "STA", "SAT1", D(10), D(10), D(100)),), tasks=())


def test_dtn_store_and_forward_y_ttl():
    contacts = (("c1", "A", "B", D(0), D(100), D(1000)),
                ("c2", "B", "C", D(50), D(200), D(1000)),
                ("c3", "A", "C", D(0), D(10), D(1000)))
    r = dtn_route_bundles(
        contacts=contacts,
        bundles=(("B1", "A", "C", D(50000), D(0), D(1000)),
                 ("B2", "A", "C", D(10000), D(0), D(1000)),
                 ("B3", "A", "C", D(10000), D(0), D(5))))
    d = {x.bundle_id: x for x in r.deliveries}
    assert d["B1"].delivered and float(d["B1"].arrival_s) == 100.0
    assert d["B1"].hops == ("c1", "c2")
    assert d["B2"].delivered and float(d["B2"].arrival_s) == 10.0
    assert d["B2"].hops == ("c3",)
    assert not d["B3"].delivered and "B3" in r.undelivered
    assert ("c1", D(50)) in r.contact_busy_until
    with pytest.raises(ControlError):
        dtn_route_bundles(
            contacts=(("c1", "A", "B", D(0), D(10), D(100)),
                      ("c1", "B", "C", D(0), D(10), D(100))),
            bundles=(("B", "A", "C", D(10), D(0), D(100)),))