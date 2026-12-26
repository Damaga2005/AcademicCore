# SPDX-License-Identifier: MIT
"""Sellos que comparaban con 1 en vez de con el propio campo: daban por bueno lo que no cuadraba si el campo es pequeño."""

from __future__ import annotations

import cmath

import pytest

from academic_core.application import physics_desk as P
from academic_core.domain.circuits.physics.constantes import valor

CONTORNO, GAUGE, PERDIDAS = "verificacion_contorno_interfaz", "potenciales_gauge", "calculadora_medis_amb_perdues_general"


def _sello(op, **cambios):
    return P._run(op, dict(P.datos(op, ""), **cambios)).sello.verdict


@pytest.mark.parametrize("cambio", [
    {"sigma_libre_C_m2": 0.0},                                                     # D salta 8,85e-11 C/m² y no hay carga que lo explique
    {"B1_T": [0.0, 0.0, 1e-10], "B2_T": [0.0, 0.0, 2e-10]},                        # B normal, el doble a un lado
    {"E1_V_m": [1e-10, 2e-10, 0.0], "E2_V_m": [2e-10, 2e-10, 0.0], "sigma_libre_C_m2": 0.0},
])
def test_contorno_no_se_verifica_con_campos_pequenos_que_no_cuadran(cambio):
    assert _sello(CONTORNO) == "verificado"
    assert _sello(CONTORNO, **cambio) == "discrepa"


def test_gauge_no_se_verifica_con_un_campo_pequeno_que_no_cuadra():
    cero = [[0.0] * 3 for _ in range(3)]
    assert _sello(GAUGE) == "verificado"
    assert _sello(GAUGE, B_dado_T=[0.0, 0.0, 2e-10], matriz_M_3x3=cero) == "discrepa"
    assert _sello(GAUGE, E_dado_V_m=[-2e-10, 0.0, 0.0], grad_phi_V_m=[1e-10, 0.0, 0.0]) == "discrepa"


def test_medio_magnetico_con_la_impedancia_del_vacio_no_refleja():
    """Con ε_r = μ_r y sin pérdidas la impedancia es la del vacío: no hay reflexión aunque n = 4."""
    r = P._run(PERDIDAS, dict(P.datos(PERDIDAS, "general"), epsilon_r=4.0, mu_r=4.0, tan_delta=0.0, conductividad_S_m=0.0))
    v = r.valores
    assert v["n_r"] == pytest.approx(4.0)
    assert v["coeficiente_reflexion_rho"]["modulo"] == pytest.approx(0.0, abs=1e-12)
    assert v["potencia_transmitida_z0_W_m2"] == pytest.approx(v["potencia_incidente_W_m2"])


def test_desde_un_medio_denso_la_potencia_incidente_usa_su_impedancia():
    """De n₁ = 2 a n = 2 sin pérdidas no cambia nada: pasa todo, y lleva el doble de potencia que en el aire."""
    v = P._run(PERDIDAS, dict(P.datos(PERDIDAS, "general"), epsilon_r=4.0, tan_delta=0.0, conductividad_S_m=0.0, n1=2.0)).valores
    eta0 = (valor("mu0") / valor("eps0")) ** 0.5
    assert v["potencia_incidente_W_m2"] == pytest.approx(2 * 10.0**2 / (2 * eta0), rel=1e-3)      # el motor usa η₀ = 120π
    assert v["potencia_transmitida_z0_W_m2"] == pytest.approx(v["potencia_incidente_W_m2"])


def test_el_muro_de_una_pasada_no_se_da_por_verificado():
    """No cuenta los rebotes dentro del muro: su balance de potencias no cierra."""
    r = P._run(PERDIDAS, P.datos(PERDIDAS, "muro_estratificado_d"))
    assert abs(r.valores["suma_balance_potencias"] - 1) > 0.01
    assert r.sello.verdict == "solo_numerico"


@pytest.mark.parametrize("cambios", [{}, {"grosor_muro_m": 0.05}, {"epsilon_r": 9.0, "tan_delta": 0.0, "conductividad_S_m": 0.0}])
def test_el_muro_con_rebotes_cumple_la_ecuacion_de_ondas(cambios):
    """Referencia: E″ = −(ñ·k₀)²·E integrada hacia atrás desde la cara de salida, donde solo sale una onda."""
    e = dict(P.datos(PERDIDAS, "muro_estratificado_d"), **cambios)
    v = P._run(PERDIDAS, e).valores
    k0 = 2 * cmath.pi * e["frecuencia_hz"] / e["c"]
    n2 = complex(v["n_r"], -v["n_i"]) ** 2
    E, D, h = 1.0 + 0j, -1j * k0, -e["grosor_muro_m"] / 4000
    for _ in range(4000):
        g = lambda a, b: (b, -n2 * k0 ** 2 * a)  # noqa: E731
        a1, b1 = g(E, D)
        a2, b2 = g(E + h / 2 * a1, D + h / 2 * b1)
        a3, b3 = g(E + h / 2 * a2, D + h / 2 * b2)
        a4, b4 = g(E + h * a3, D + h * b3)
        E, D = E + h / 6 * (a1 + 2 * a2 + 2 * a3 + a4), D + h / 6 * (b1 + 2 * b2 + 2 * b3 + b4)
    ida, vuelta = (E + 1j * D / k0) / 2, (E - 1j * D / k0) / 2
    R, T = abs(vuelta / ida) ** 2, 1 / abs(ida) ** 2
    assert v["ratio_reflejada_con_rebotes"] == pytest.approx(R, abs=1e-7)
    assert v["ratio_transmitida_con_rebotes"] == pytest.approx(T, abs=1e-7)
    assert v["ratio_absorbida_con_rebotes"] == pytest.approx(1 - R - T, abs=1e-7)
    assert v["amplitud_transmitida_con_rebotes_V_m"] == pytest.approx(e["E0_incidente_V_m"] / abs(ida), rel=1e-7)
    if not v["n_i"]:
        assert v["ratio_absorbida_con_rebotes"] == pytest.approx(0, abs=1e-12)
