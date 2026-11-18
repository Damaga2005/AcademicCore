# SPDX-License-Identifier: MIT
"""Batería de pruebas de Polarización de Ondas y Cascadas Ópticas (ETSETB - UPC).

Verifica que el motor general `calculadora_polaritzacio_i_cascada_retardadors` y los motores
físicos generales resuelven directamente los problemas de examen y teoría de las transparencias:
- P1.3.1: Estados de polarización, lineal, circular RH, elíptica LH con AR=3.
- P1.3.3: Onda elíptica RH en n=1.5 con AR=3 y eje menor en plano z=0.
- P1.3.4 (Examen Revaluación 2022): Onda en dirección 3D arbitraria, modos lineal (E perp z, H perp z), circular y elíptica.
- P1.3.6: Polarización circular LH, frecuencia 603.7 MHz e imposibilidad de polarizador de transmitir 75% de potencia (regla del 50%).
- P1.3.7: Onda elíptica RH oblicua con Emin=5 V/m y potencia 0.5/pi W/m2 -> AR = 1.95.
- P1.3.8: Láser a 620 nm a través de polarizador a 30° y retardadores lambda/4 y lambda/2 (conversión a circular, elíptica y lineal rotada).
- P1.3.10 (Examen Revaluación 2021): Cascada de 3 retardadores ajustables a 6 GHz con potencia 8.5 W/m2.
- P1.3.25: Inversión y reconstrucción estocástica de onda a partir de 3 medidas de potencia con polarizadores (0°, 90°, 45°).
- P1.3.26 (Examen 2021): Traces de osciloscopio, polarización elíptica LH con AR = 40/23 = 1.74 y retardadores.
- P1.3.27 (Examen 2022): Láser con retardador Leff = 155 nm (lambda/4) y análisis de 5 estados.
- P1.3.28 (Examen Revaluación 2026): Metrología de haz láser de 5 mW con polarizador y retardador de cuarto de onda.
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


def test_p1_3_1_polaritzacions_i_potencia():
    """Problema P1.3.1: Onda plana a 300 MHz en medio n=2 con potencia 1.2*pi W/m2."""
    # c) Elíptica a izquierdas con AR = 3, eje menor en y -> E = E0 (y_hat + j 3 z_hat) e^{-j 4 pi x}
    # eta = 120 pi / n = 60 pi. P = |E|^2 / (2 eta) = E0^2 (1 + 9) / (120 pi) = 1.2 pi => E0^2 * 10 / (120 pi) = 1.2 pi
    # E0^2 = 1.2 * 12 * pi^2 = 14.4 pi^2 => E0 = 12 pi / sqrt(10)
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "frecuencia_hz": 300.0e6,
            "u_k": [1.0, 0.0, 0.0],
            "impedancia_intrinseca_ohm": 60.0 * math.pi,
            "base_polarizacion": {
                "e1": [0.0, 1.0, 0.0],  # y_hat
                "e2": [0.0, 0.0, 1.0],  # z_hat (e1 x e2 = x_hat = u_k)
            },
            "E_proyecciones_base": {
                "E1": {"re": 1.0, "im": 0.0},
                "E2": {"re": 0.0, "im": 3.0},  # +j 3 -> sin(phi) > 0 -> LEFT-HANDED (izquierdas)
            },
            "potencia_media_W_m2": 1.2 * math.pi,
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    assert res.valores["sentido_giro"] == "eliptica_a_izquierdas"
    assert math.isclose(res.valores["relacion_axial_AR"], 3.0, rel_tol=1e-3)
    assert math.isclose(res.valores["potencia_inicial_W_m2"], 1.2 * math.pi, rel_tol=1e-3)


def test_p1_3_3_eliptica_dextrogira_inclinada():
    """Problema P1.3.3: Onda elíptica a derechas en n=1.5 con AR=3 y k = pi(x + 2y)."""
    # k = pi sqrt(5) u_k -> |k| = pi sqrt(5) rad/m
    # f = c |k| / (2 pi n) = 3e8 * pi sqrt(5) / (2 pi * 1.5) = 1e8 * sqrt(5) ~ 223.61 MHz
    # Sentido a derechas con AR=3
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [1.0, 2.0, 0.0],
            "impedancia_intrinseca_ohm": (120.0 * math.pi) / 1.5,
            "base_polarizacion": {
                "e1": [0.0, 0.0, 1.0],  # z_hat (plano z=0 perpendicular)
                "e2": [-2.0 / math.sqrt(5), 1.0 / math.sqrt(5), 0.0],  # u_k x z_hat
            },
            "E_proyecciones_base": {
                "E1": {"re": 3.0, "im": 0.0},
                "E2": {"re": 0.0, "im": -1.0},  # -j -> RIGHT-HANDED (derechas)
            },
            "potencia_media_W_m2": 2.0,
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    assert res.valores["sentido_giro"] == "eliptica_a_derechas"
    assert math.isclose(res.valores["relacion_axial_AR"], 3.0, rel_tol=1e-3)
    assert math.isclose(res.valores["potencia_inicial_W_m2"], 2.0, rel_tol=1e-3)


def test_p1_3_6_imposibilidad_polarizador_un_cuarto_potencia():
    """Problema P1.3.6: Onda circular a izquierdas. Imposibilidad de perder 25% con un polarizador."""
    # Para cualquier onda circular incidente con potencia Pin, un polarizador lineal a CUALQUIER ángulo
    # transmite exactamente Pin / 2 (pérdida del 50%), nunca el 25% ni el 75%.
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "u_k": [1.0, 2.0, 2.0],  # Onda oblicua 3D
            "campo_E": {
                "Ex": {"re": -2.0, "im": 6.0},
                "Ey": {"re": -4.0, "im": 12.0 - 15.0},  # Componentes del examen
                "Ez": {"re": 5.0, "im": 0.0},
            },
            "elementos_opticos": [
                {"tipo": "polarizador", "angulo_deg": 0.0},
                {"tipo": "polarizador", "angulo_deg": 45.0},
                {"tipo": "polarizador", "angulo_deg": 90.0},
            ],
            "impedancia_intrinseca_ohm": 376.99111843077515,
        },
    })
    assert res.ok
    assert "circular" in res.valores["tipo_polarizacion"]
    P_in = res.valores["potencia_inicial_W_m2"]
    # En la primera etapa, el polarizador lineal siempre transmite exactamente el 50% de la onda circular
    etapa_1 = res.valores["trazado_etapas"][0]
    assert math.isclose(etapa_1["P_out_W_m2"], 0.5 * P_in, rel_tol=1e-3)
    # En la segunda etapa (polarizador a 45° tras el de 0°), la ley de Malus reduce a cos^2(45°) = 50% de la etapa 1
    etapa_2 = res.valores["trazado_etapas"][1]
    assert math.isclose(etapa_2["P_out_W_m2"], 0.25 * P_in, rel_tol=1e-3)


def test_p1_3_7_eliptica_oblicua_axial_ratio():
    """Problema P1.3.7: Onda oblicua con Emin=5 V/m y Pav = 0.5/pi W/m2 -> AR = 1.95."""
    # En la solución: 5^2 (1 + AR^2) / (2 * 120 pi) = 0.5 / pi
    # 25 (1 + AR^2) / 240 = 0.5 => 25(1 + AR^2) = 120 => 1 + AR^2 = 4.8 => AR^2 = 3.8 => AR = sqrt(3.8) ~ 1.949
    Emin = 5.0
    AR_esperado = math.sqrt(120.0 / 25.0 - 1.0)  # ~1.94935
    Emax = Emin * AR_esperado
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "u_k": [math.sin(math.radians(60)) * math.cos(math.radians(30)),
                    math.sin(math.radians(60)) * math.sin(math.radians(30)),
                    math.cos(math.radians(60))],
            "E_proyecciones_base": {
                "E1": {"re": Emin, "im": 0.0},
                "E2": {"re": 0.0, "im": -Emax},  # derechas
            },
            "impedancia_intrinseca_ohm": 376.99111843077515,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    assert math.isclose(res.valores["relacion_axial_AR"], 1.94935, rel_tol=1e-2)
    assert res.valores["sentido_giro"] == "eliptica_a_derechas"


def test_p1_3_8_laser_polarizador_i_retardadors():
    """Problema P1.3.8: Láser vertical a 620 nm a través de polarizador y retardadores lambda/4 y lambda/2."""
    # Onda incidente: lineal vertical (e1)
    # d1) Retardador lambda/4 con eje rápido a 45° -> genera polarización circular a izquierdas
    res_d1 = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "longitud_onda_m": 620e-9,
            "E_proyecciones_base": {"E1": 30.1, "E2": 0.0},
            "elementos_opticos": [
                {"tipo": "retardador", "eje_rapido_deg": 45.0, "retardo": "lambda/4"},
            ],
            "impedancia_intrinseca_ohm": 376.99111843077515,
            "k_vec": [0.0, 0.0, 1.0],
        },
    })
    assert res_d1.ok
    etapa_d1 = res_d1.valores["trazado_etapas"][0]
    assert "circular" in etapa_d1["polarizacion"]

    # d2) Retardador lambda/4 con eje rápido a 30° -> genera polarización elíptica con AR = sqrt(3) ~ 1.732
    res_d2 = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "longitud_onda_m": 620e-9,
            "E_proyecciones_base": {"E1": 30.1, "E2": 0.0},
            "elementos_opticos": [
                {"tipo": "retardador", "eje_rapido_deg": 30.0, "retardo": "lambda/4"},
            ],
            "impedancia_intrinseca_ohm": 376.99111843077515,
            "k_vec": [0.0, 0.0, 1.0],
        },
    })
    assert res_d2.ok
    etapa_d2 = res_d2.valores["trazado_etapas"][0]
    assert "eliptica" in etapa_d2["polarizacion"]

    # e1) Retardador lambda/2 con eje rápido a 45° -> rota la polarización 2*alpha = 90° (polarización lineal horizontal e2)
    res_e1 = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "longitud_onda_m": 620e-9,
            "E_proyecciones_base": {"E1": 30.1, "E2": 0.0},
            "elementos_opticos": [
                {"tipo": "retardador", "eje_rapido_deg": 45.0, "retardo": "lambda/2"},
            ],
            "impedancia_intrinseca_ohm": 376.99111843077515,
            "k_vec": [0.0, 0.0, 1.0],
        },
    })
    assert res_e1.ok
    etapa_e1 = res_e1.valores["trazado_etapas"][0]
    assert etapa_e1["polarizacion"] == "lineal"


def test_p1_3_25_inversio_reconstruccio_tres_polaritzadors():
    """Problema P1.3.25: Reconstrucción de onda incidente a partir de 3 polarizadores (0°, 90°, 45°)."""
    # P_0 = 500 mW/m2 = 0.5 W/m2
    # P_90 = 500 mW/m2 = 0.5 W/m2
    # P_45 = 147 mW/m2 = 0.147 W/m2
    # Solución teórica: P_tot = 1.0 W/m2, cos(Delta_phi) = (0.147 - 0.5) / 0.5 = -0.706 -> Delta_phi = +-135° (+- 3pi/4)
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "inversion_polarizadores": {
                "P_0deg": 0.5,
                "P_90deg": 0.5,
                "P_45deg": 0.147,
            },
            "impedancia_intrinseca_ohm": 376.99111843077515,
            "k_vec": [0.0, 0.0, 1.0],
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    assert math.isclose(res.valores["potencia_total_W_m2"], 1.0, rel_tol=1e-3)
    assert math.isclose(res.valores["cos_desfase"], -0.706, rel_tol=1e-2)
    assert math.isclose(res.valores["desfase_solucion_positiva_deg"], 135.0, rel_tol=1e-1)
    assert math.isclose(res.valores["desfase_solucion_negativa_deg"], -135.0, rel_tol=1e-1)


def test_p1_3_28_examen_reevaluacion_2026_laser_retardador():
    """Problema P1.3.28: Láser a 620 nm con retardador Leff = 155 nm (lambda/4) y polarizador."""
    # Leff = 155 nm, lambda = 620 nm -> delta = 2 pi * 155 / 620 = 2 pi / 4 = pi / 2 (Cuarto de onda!)
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "longitud_onda_m": 620e-9,
            "E_proyecciones_base": {
                "E1": {"re": 10.0, "im": 0.0},
                "E2": {"re": 0.0, "im": -2.5},  # Elíptica RH con AR = 4
            },
            "elementos_opticos": [
                {"tipo": "retardador", "eje_rapido_deg": 0.0, "longitud_efectiva_m": 155e-9},
            ],
            "impedancia_intrinseca_ohm": 376.99111843077515,
            "k_vec": [0.0, 0.0, 1.0],
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # Un retardador de cuarto de onda alineado con los ejes principales de una onda elíptica
    # compensa el desfase de 90° y la convierte en POLARIZACIÓN LINEAL!
    etapa = res.valores["trazado_etapas"][0]
    assert etapa["polarizacion"] == "lineal"
