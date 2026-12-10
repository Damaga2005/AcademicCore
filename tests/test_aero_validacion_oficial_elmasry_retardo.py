# SPDX-License-Identifier: MIT
"""Validación oficial de retardo de propagación: Elmasry (Wiley, 2012), cap. 6.4.

Fuente: G. F. Elmasry, «Tactical Wireless Communications and Networks», Wiley 2012,
§6.4 Satellite Delay Analysis (vista O'Reilly, ISBN 9781118445990, consultado 2026-12-10):
«For geostationary orbit satellites … the propagation delay from the Earth terminal to the
satellite could be as long as 120 ms. For a packet to be transmitted to the satellite and
back to the Earth terminal, a delay of 240 ms is expected.»

El test transcribe la distancia GEO (35786 km, altitud estándar como dato) y compara con
los valores impresos (120/240 ms) con tolerancia ±5 ms: la fuente los da aproximados
(«could be as long as», «expected») y redondos a la decena; el motor da 119.37/238.74 ms.
"""

from __future__ import annotations

from decimal import Decimal as D

from academic_core.domain.circuits.satcom import link_problems as LP


def test_elmasry_retardo_geo_ida_y_vuelta():
    one_way = LP.propagation_delay_s(distance_km=35786)
    assert abs(one_way * 1000 - D("120")) <= D("5")
    round_trip = LP.round_trip_delay_s(distance_km=35786)
    assert abs(round_trip * 1000 - D("240")) <= D("5")