# SPDX-License-Identifier: MIT
"""Regresiones de dos defectos hallados en D2 y D3 y corregidos después del barrido de defaults.

1. ``calculadora_sensors_triangulacio_multicami`` en modo ``triangulacio_multicami`` devolvía como
   resultado la altura y la distancia del avión que recibía como datos. Ahora resuelve la geometría
   del rayo directo y el reflejado en el suelo.
   Caso de examen (rule 11): Final EAFO 19-01-2026 P2, H_T = 67,5 m, ΔT = 360 ns, θ1 = 45°, θ2 = 150°;
   solución oficial H_A = 252,017 m y L_A = 184,5 m, tal como la recoge el test existente
   ``test_final_2026_01_19_p2_radar_aeropuerto_sonda_pista``. Con c = 3·10⁸ m/s (la del enunciado) el
   motor da H_A = 252,01703 m. Tolerancia: 10⁻⁵ relativa en H_A (la oficial tiene 6 cifras); 10⁻³ en
   L_A (la oficial está redondeada a 184,5).
2. ``calculadora_electrostatica_continua_simetries`` con simetría plana usaba fórmulas del cilindro
   para el potencial fuera de la placa y para la energía (y exigía ``longitud_L_m``), e ignoraba R1 en
   la carga encerrada. Valores esperados de fórmulas cerradas de la placa escritas aquí.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics.contrato import VERIFIED
from academic_core.errors import ValidationError

EPS0 = 8.8541878128e-12
TRI = "calculadora_sensors_triangulacio_multicami"
GAUSS = "calculadora_electrostatica_continua_simetries"
RADAR = {"modo": "triangulacio_multicami", "c": 3.0e8, "n": 1.0, "H_radar_m": 67.5, "delta_T_s": 360e-9,
         "theta1_deg": 45.0, "theta2_deg": 150.0}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def test_triangulacion_multicamino_resuelve_el_examen_oficial():
    r = _calc(TRI, RADAR)
    assert r.valores["H_aeronave_m"] == pytest.approx(252.017, rel=1e-5)
    assert r.valores["L_horizontal_m"] == pytest.approx(184.5, rel=1e-3)
    assert r.sello.verdict == VERIFIED


def test_triangulacion_ya_no_acepta_el_resultado_como_dato():
    with pytest.raises(ValidationError, match="es el resultado"):
        _calc(TRI, RADAR | {"H_avion_estimada_m": 252.0, "L_avion_estimada_m": 184.5})


def test_triangulacion_depende_de_los_datos():
    # antes el resultado no dependía de ΔT (era la entrada): ahora sí
    a = _calc(TRI, RADAR).valores["H_aeronave_m"]
    b = _calc(TRI, RADAR | {"delta_T_s": 400e-9}).valores["H_aeronave_m"]
    assert a != b
    # medio con n = 2: v = c/2, misma diferencia de caminos con el doble de ΔT
    c2 = _calc(TRI, RADAR | {"n": 2.0, "delta_T_s": 720e-9}).valores["H_aeronave_m"]
    assert c2 == pytest.approx(a, rel=1e-12)


@pytest.mark.parametrize("cambio", [{"theta1_deg": 95.0}, {"theta2_deg": 80.0}, {"delta_T_s": -1e-9}])
def test_triangulacion_rechaza_geometria_imposible(cambio):
    with pytest.raises(ValidationError):
        _calc(TRI, RADAR | cambio)


PLACA = {"simetria": "plana", "radio_exterior_m": 0.1, "R1": 0.0, "n": 0.0, "rho_0": 1e-6, "area_m2": 1.0}


def test_placa_no_pide_longitud_y_su_potencial_exterior_es_lineal():
    # antes: V fuera con el logaritmo del cilindro y longitud_L_m obligatoria
    v = _calc(GAUSS, PLACA | {"r_eval_m": 0.2}).valores
    e_fuera = 1e-6 * 0.1 / EPS0  # E = Q/(2 ε0 A) = ρ0 R/ε0
    assert v["E_eval_V_m"] == pytest.approx(e_fuera, rel=1e-9)
    assert v["V_eval_V"] == pytest.approx(-e_fuera * (0.2 - 0.1), rel=1e-9)


def test_placa_potencial_interior_y_energia():
    r = _calc(GAUSS, PLACA | {"r_eval_m": 0.05})
    v = r.valores
    assert v["V_eval_V"] == pytest.approx(1e-6 / (2 * EPS0) * (0.1**2 - 0.05**2), rel=1e-6)
    # U = A ρ0² R³ / (3 ε0) para n = 0 (antes: elemento de volumen del cilindro)
    assert v["energia_electrostatica_J"] == pytest.approx(1.0 * 1e-12 * 0.1**3 / (3 * EPS0), rel=1e-9)
    assert r.sello.verdict == VERIFIED  # la cuadratura coincide con la fórmula cerrada


def test_placa_hueca_descuenta_r1():
    # antes la carga encerrada se integraba desde 0, ignorando R1
    v = _calc(GAUSS, PLACA | {"n": 2.0, "R1": 0.02, "r_eval_m": 0.05}).valores
    q = 2 * 1.0 * 1e-6 / (3 * 0.1**2) * (0.1**3 - 0.02**3)
    assert v["carga_total_Q"] == pytest.approx(q, rel=1e-12)
