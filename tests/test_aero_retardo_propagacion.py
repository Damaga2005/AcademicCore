# SPDX-License-Identifier: MIT
"""Retardo de propagación d/c y RTT ideal: oráculo independiente en float (sin caso oficial).

El motor calcula en Decimal con c exacta (``satcom.link_problems.propagation_delay_s`` y
``round_trip_delay_s``); aquí se comprueba contra la división float con la misma constante
definitoria del SI y contra identidades. No hay ejercicio oficial que calcule el retardo
desde la distancia: los casos TCP/TDMA de NPTEL reciben el retardo como dato. El ítem EN-19
del inventario pasa de HUECO a ORACULO.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP

C = 299792458.0  # m/s, constante exacta del SI


def test_desde_el_enunciado_distancias_conocidas():
    # Trayecto oblicuo GEO de NPTEL S3-P6 (35 780 km como dato) y distancia Tierra-Luna media.
    for d_km in (35780, 384400, 1000):
        expected = float(d_km) * 1000 / C
        got = float(LP.propagation_delay_s(distance_km=d_km))
        assert abs(got - expected) <= 1e-12 * expected, d_km


def test_identidades():
    for d_km in (1, 420, 20200, 35786):
        one = LP.propagation_delay_s(distance_km=d_km)
        rtt = LP.round_trip_delay_s(distance_km=d_km)
        # identidad 2·d/c (la comparación en float no exige la última cifra Decimal)
        assert abs(float(rtt) - 2 * float(one)) <= 1e-12 * float(rtt)
        assert one > 0
    # el doble de distancia, el doble de retardo (linealidad)
    una = LP.propagation_delay_s(distance_km=1000)
    dos = LP.propagation_delay_s(distance_km=2000)
    assert abs(float(dos) - 2 * float(una)) <= 1e-12 * float(dos)
    # GEO: el RTT de un trayecto GEO redondea a los ~0,24 s conocidos del enlace satelital
    rtt_geo = float(LP.round_trip_delay_s(distance_km=35786))
    assert abs(rtt_geo - 2 * 35786e3 / C) < 1e-12


@pytest.mark.parametrize("call", [
    lambda: LP.propagation_delay_s(distance_km=0),
    lambda: LP.propagation_delay_s(distance_km=D("-40000")),
    lambda: LP.propagation_delay_s(distance_km=1.5),       # float no Decimal/int
    lambda: LP.propagation_delay_s(distance_km=True),      # bool no es un número
    lambda: LP.propagation_delay_s(distance_km="40000"),   # la unidad la da el nombre, no un texto
    lambda: LP.round_trip_delay_s(distance_km=0),
    lambda: LP.round_trip_delay_s(distance_km=D("-1")),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()