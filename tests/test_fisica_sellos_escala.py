# SPDX-License-Identifier: MIT
"""Sellos que comparaban con 1 en vez de con el propio campo: daban por bueno lo que no cuadraba si el campo es pequeño."""

from __future__ import annotations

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
