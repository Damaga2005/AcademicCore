# SPDX-License-Identifier: MIT
"""ALOHA puro y ranurado: oráculo independiente en float (sin caso oficial).

El motor calcula en Decimal (``satcom.link_problems.aloha_*``); aquí se comprueba contra una
transcripción float del modelo y contra sus máximos analíticos conocidos (ranurado 1/e en
G = 1; puro 1/(2e) en G = 1/2), además de propiedades (S(0) = 0, ranurado > puro para G > 0,
decrecimiento tras el máximo) y rechazos de dominio. No hay ejercicio oficial: el ítem PH-12
del inventario pasa de HUECO a PARCIAL (throughput sí; retardo de acceso no implementado).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def _rel_close(value: D, expected: float, tol: float = 1e-12) -> bool:
    return abs(float(value) - expected) <= tol * max(1.0, abs(expected))


def test_desde_el_enunciado_cadena_completa():
    # Enunciado transcrito: λ = 100 paquetes/s, paquete de 10 ms -> G = 1 (el motor lo calcula).
    g = LP.aloha_offered_load(arrival_rate_per_s=100, packet_duration_ms=10)
    assert g == 1
    assert _rel_close(LP.aloha_throughput(offered_load=g, slotted=True), math.exp(-1))
    assert _rel_close(LP.aloha_throughput(offered_load=g, slotted=False), math.exp(-2))  # G=1: 1·e^-2


def test_valores_contra_oraculo_float():
    for g in (D("0.1"), D("0.25"), D("0.5"), D("1"), D("1.5"), D("3")):
        gf = float(g)
        assert _rel_close(LP.aloha_throughput(offered_load=g, slotted=True), gf * math.exp(-gf)), g
        assert _rel_close(LP.aloha_throughput(offered_load=g, slotted=False), gf * math.exp(-2 * gf)), g


def test_maximos_analiticos_y_localizacion_por_barrido():
    assert _rel_close(LP.aloha_max_throughput(slotted=True), 1 / math.e, tol=1e-15)
    assert _rel_close(LP.aloha_max_throughput(slotted=False), 1 / (2 * math.e), tol=1e-15)
    # El máximo del motor se alcanza donde dice el modelo: barrido float independiente.
    grid = [i / 1000 for i in range(0, 3001)]
    g_puro = max(grid, key=lambda x: x * math.exp(-2 * x))
    g_ran = max(grid, key=lambda x: x * math.exp(-x))
    assert abs(g_puro - 0.5) <= 0.001 and abs(g_ran - 1.0) <= 0.001
    assert _rel_close(LP.aloha_throughput(offered_load=D("0.5"), slotted=False),
                      float(LP.aloha_max_throughput(slotted=False)), tol=1e-15)
    assert _rel_close(LP.aloha_throughput(offered_load=1, slotted=True),
                      float(LP.aloha_max_throughput(slotted=True)), tol=1e-15)


def test_propiedades():
    assert LP.aloha_throughput(offered_load=0, slotted=True) == 0
    assert LP.aloha_throughput(offered_load=0, slotted=False) == 0
    for g in (D("0.1"), D("0.5"), D("1"), D("2")):
        assert LP.aloha_throughput(offered_load=g, slotted=True) > LP.aloha_throughput(offered_load=g, slotted=False)
    # tras el máximo, más carga ofrecida rinde menos (colapso ALOHA)
    assert LP.aloha_throughput(offered_load=2, slotted=True) < LP.aloha_throughput(offered_load=1, slotted=True)
    assert LP.aloha_throughput(offered_load=1, slotted=False) < LP.aloha_throughput(offered_load=D("0.5"), slotted=False)
    # ningún throughput supera el máximo teórico de su modo
    for g in (D("0.3"), D("0.8"), D("1.4")):
        assert LP.aloha_throughput(offered_load=g, slotted=True) <= LP.aloha_max_throughput(slotted=True)
        assert LP.aloha_throughput(offered_load=g, slotted=False) <= LP.aloha_max_throughput(slotted=False)


def test_intentos_esperados_contra_oraculo():
    # Sin límite de reintentos: 1/P(éxito) = e^G (ranurado) / e^(2G) (puro); también = G/S.
    for g in (D("0.25"), D("0.5"), D("1"), D("2")):
        gf = float(g)
        assert abs(float(LP.aloha_expected_transmissions(offered_load=g, slotted=True)) - math.exp(gf)) <= 1e-12 * math.exp(gf), g
        assert abs(float(LP.aloha_expected_transmissions(offered_load=g, slotted=False)) - math.exp(2 * gf)) <= 1e-12 * math.exp(2 * gf), g
        for slotted in (True, False):
            s = float(LP.aloha_throughput(offered_load=g, slotted=slotted))
            attempts = float(LP.aloha_expected_transmissions(offered_load=g, slotted=slotted))
            assert abs(attempts - gf / s) <= 1e-9 * attempts, (g, slotted)
    # En el óptimo de cada modo (G = 1 ranurado, G = 1/2 puro) los intentos esperados coinciden: e.
    assert abs(float(LP.aloha_expected_transmissions(offered_load=1, slotted=True)) - math.e) < 1e-12
    assert abs(float(LP.aloha_expected_transmissions(offered_load=D("0.5"), slotted=False)) - math.e) < 1e-12


@pytest.mark.parametrize("call", [
    lambda: LP.aloha_offered_load(arrival_rate_per_s=D("-1"), packet_duration_ms=10),
    lambda: LP.aloha_offered_load(arrival_rate_per_s=100, packet_duration_ms=0),
    lambda: LP.aloha_offered_load(arrival_rate_per_s=100, packet_duration_ms=D("-4")),
    lambda: LP.aloha_offered_load(arrival_rate_per_s=1.0, packet_duration_ms=10),      # float no Decimal/int
    lambda: LP.aloha_offered_load(arrival_rate_per_s=True, packet_duration_ms=10),     # bool no es un número
    lambda: LP.aloha_throughput(offered_load=D("-0.5"), slotted=True),
    lambda: LP.aloha_throughput(offered_load=1, slotted=1),                            # entero no es el flag
    lambda: LP.aloha_throughput(offered_load=1, slotted="ranurado"),
    lambda: LP.aloha_max_throughput(slotted=None),
    lambda: LP.aloha_expected_transmissions(offered_load=D("-1"), slotted=True),
    lambda: LP.aloha_expected_transmissions(offered_load=1, slotted=0),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()