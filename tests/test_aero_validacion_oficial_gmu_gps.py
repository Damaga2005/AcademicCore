# SPDX-License-Identifier: MIT
"""Validación oficial del solver GPS: ejemplo resuelto de George Mason MATH 447.

Fuente: «Solving the GPS Equations» (H. Arneja, A. Bender, S. Jugus, T. Reid; MATH 447,
George Mason University, mason.gmu.edu/~treid5/Math447/GPSEquations/, consultado
2026-12-10). Ejemplo Parte 1 impreso: satélites (km)
(15600, 7540, 20140), (18760, 2750, 18610), (17610, 14630, 13480), (19170, 610, 18390);
tiempos de vuelo (s) 0.07074, 0.07220, 0.07690, 0.07242; guess inicial (0, 0, 6370, 0).
Solución impresa por Newton multivariado: (x, y, z, d) =
(-41.772709, -16.789194, 6370.059559, -0.003201), con d el offset del reloj del receptor
en segundos. El test transcribe entradas y solución; calcula gnss_receiver_position.
Tolerancias: ±2e-6 km en posición (impresa a 6 decimales) y ±1e-6 s en el sesgo
(el motor da -0.00320157 s frente al -0.003201 impreso truncado/redondeado).
"""

from __future__ import annotations

from decimal import Decimal as D

from academic_core.domain.circuits.satcom import link_problems as LP

SATS = tuple(tuple(D(str(v)) for v in s) for s in
             ((15600, 7540, 20140), (18760, 2750, 18610), (17610, 14630, 13480), (19170, 610, 18390)))
TAUS = tuple(D(t) for t in ("0.07074", "0.07220", "0.07690", "0.07242"))


def test_gmu_posicion_y_sesgo_impresos():
    fix = LP.gnss_receiver_position(satellites_km=SATS, measured_delays_s=TAUS,
                                    initial_receiver_km=(0, 0, 6370))
    expected_xyz = (D("-41.772709"), D("-16.789194"), D("6370.059559"))
    for got, want in zip(fix.position_km, expected_xyz):
        assert abs(got - want) <= D("0.000002"), (got, want)
    assert abs(fix.clock_bias_s - D("-0.003201")) <= D("0.000001")