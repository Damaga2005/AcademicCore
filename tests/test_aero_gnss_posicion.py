# SPDX-License-Identifier: MIT
"""Solver GNSS posición+sesgo (Gauss-Newton Decimal): caso sintético con oráculo float.

El test construye el enunciado desde una posición y un sesgo verdaderos conocidos (los
retardos se calculan en float con math.dist, camino independiente del motor) y comprueba que
el motor los recupera desde una posición inicial desplazada. Sin caso oficial: EN-17 sigue
PARCIAL, pero resolver la posición desde seudorrangos deja de estar sin implementar.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP

C_KM_S = 299792.458
RECEIVER_TRUE = (1000.0, -2000.0, 6000.0)
BIAS_TRUE = 0.0002  # s
SATS = ((20000.0, 0.0, 5000.0), (0.0, 20000.0, 5000.0), (-20000.0, 0.0, 8000.0),
        (0.0, -20000.0, 8000.0), (5000.0, 5000.0, 25000.0))


def _statement():
    sats = tuple(tuple(D(str(v)) for v in s) for s in SATS)
    taus = tuple(D(str(math.dist(RECEIVER_TRUE, s) / C_KM_S + BIAS_TRUE)) for s in SATS)
    return sats, taus


def test_recupera_posicion_y_sesgo_desde_inicial_desplazada():
    sats, taus = _statement()
    fix = LP.gnss_receiver_position(satellites_km=sats, measured_delays_s=taus,
                                    initial_receiver_km=(2000, -1000, 5500))
    for got, want in zip(fix.position_km, RECEIVER_TRUE):
        assert abs(float(got) - want) < 1e-3, (got, want)          # < 1 m en cada coordenada
    assert abs(float(fix.clock_bias_s) - BIAS_TRUE) < 1e-8
    assert fix.iterations >= 1
    assert float(fix.max_abs_residual_km) < 1e-3
    # Y el sesgo con posición conocida (función previa) sobre la posición recuperada coincide.
    bias = LP.gnss_receiver_clock_offset_s(receiver_km=fix.position_km, satellites_km=sats,
                                           measured_delays_s=taus)
    assert abs(float(bias) - BIAS_TRUE) < 1e-8


@pytest.mark.parametrize("call", [
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0][:3],
                                      measured_delays_s=_statement()[1][:3],
                                      initial_receiver_km=(0, 0, 6000)),          # solo 3 satélites
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0],
                                      measured_delays_s=_statement()[1][:4],
                                      initial_receiver_km=(0, 0, 6000)),          # retardos desajustados
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0],
                                      measured_delays_s=_statement()[1],
                                      initial_receiver_km=(0, 0)),                # inicial sin 3D
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0],
                                      measured_delays_s=_statement()[1],
                                      initial_receiver_km=(0, 0, 6000), max_iterations=0),
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0],
                                      measured_delays_s=_statement()[1],
                                      initial_receiver_km=(0, 0, 6000), max_iterations=True),
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0],
                                      measured_delays_s=tuple(D("-1") for _ in SATS),
                                      initial_receiver_km=(0, 0, 6000)),          # retardo negativo
    lambda: LP.gnss_receiver_position(satellites_km=_statement()[0],
                                      measured_delays_s=_statement()[1],
                                      initial_receiver_km=(30000, 30000, 30000), max_iterations=1),  # sin converger
])
def test_fallo_cerrado(call):
    with pytest.raises(ControlError):
        call()


def test_singular_coplanarios_en_el_plano():
    # Cuatro satélites en z = 23002.5 (geometría tipo NPTEL S8-P9) y receptor inicial en ese
    # plano: la columna z del jacobiano es idéntica cero -> sistema singular -> UNSUPPORTED.
    sats = tuple(tuple(D(str(v)) for v in s) for s in
                 ((0.0, 13280.5, 23002.5), (0.0, -13280.5, 23002.5),
                  (13280.5, 0.0, 23002.5), (-13280.5, 0.0, 23002.5)))
    taus = tuple(D(str(math.dist(RECEIVER_TRUE, s) / C_KM_S + BIAS_TRUE)) for s in
                 ((0.0, 13280.5, 23002.5), (0.0, -13280.5, 23002.5),
                  (13280.5, 0.0, 23002.5), (-13280.5, 0.0, 23002.5)))
    with pytest.raises(ControlError):
        LP.gnss_receiver_position(satellites_km=sats, measured_delays_s=taus,
                                  initial_receiver_km=(0, 0, D("23002.5")))