# SPDX-License-Identifier: MIT
"""Batería de pruebas rigurosas para Ondas Mecánicas, Acústica y Óptica en PHYSICS_LAB."""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED, PeticionFisica


def test_ona_mecanica_corda_potencia_i_velocitat():
    res = calcular({
        "operacion": "calculadora_ona_mecanica_corda",
        "entrada": {
            "tension_T_N": 100.0,
            "densidad_lineal_mu_kg_m": 0.01,
            "frecuencia_hz": 50.0,
            "amplitud_A_m": 0.02,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    # v = sqrt(100 / 0.01) = 100 m/s
    assert math.isclose(res.valores["velocidad_fase_m_s"], 100.0, rel_tol=1e-4)
    # lambda = 100 / 50 = 2 m
    assert math.isclose(res.valores["longitud_onda_m"], 2.0, rel_tol=1e-4)
    # Pav = 1/2 * mu * v * omega^2 * A^2
    # omega = 100 * pi, omega^2 = 10000 * pi^2 ~ 98696.04
    # Pav = 0.5 * 0.01 * 100 * 98696.04 * 0.0004 ~ 19.739 W
    assert math.isclose(res.valores["potencia_media_W"], 19.7392, rel_tol=1e-3)


def test_acustica_velocitat_i_decibels():
    res = calcular({
        "operacion": "calculadora_acustica_i_decibels",
        "entrada": {
            "temperatura_K": 293.15,
            "potencia_acustica_W": 1.0,
            "distancia_m": 10.0,
            "coeficiente_adiabatico_gamma": 1.4,
            "masa_molar_kg_mol": 0.02897,
            "presion_estatica_Pa": 101325.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    # v_sonido a 20°C ~ 343 m/s
    assert 340.0 <= res.valores["velocidad_sonido_m_s"] <= 345.0
    # Intensidad a 10m: I = P / (4 * pi * r^2) = 1 / (400 pi) ~ 7.9577e-4 W/m2
    assert math.isclose(res.valores["intensidad_I_W_m2"], 7.9577e-4, rel_tol=1e-2)
    # dB = 10 log10(I / 1e-12) ~ 89.0 dB
    assert 88.0 <= res.valores["nivel_intensidad_dB"] <= 90.0


def test_ones_estacionaries_tubs_armonics():
    # Tubo abierto-cerrado L = 1.0 m, v = 340 m/s, armónico 1 (fundamental)
    res = calcular({
        "operacion": "calculadora_ones_estacionaries_tubs",
        "entrada": {
            "sistema": "tub_obert_tancat",
            "longitud_L_m": 1.0,
            "velocidad_propagacion_m_s": 340.0,
            "armonico_n": 1,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    # f1 = v / (4L) = 340 / 4 = 85 Hz
    assert math.isclose(res.valores["frecuencia_fundamental_hz"], 85.0, rel_tol=1e-4)
    assert math.isclose(res.valores["longitud_onda_armonico_m"], 4.0, rel_tol=1e-4)

    # Segundo armónico impar (m=3): f = 3 * 85 = 255 Hz
    res_3 = calcular({
        "operacion": "calculadora_ones_estacionaries_tubs",
        "entrada": {
            "sistema": "tub_obert_tancat",
            "longitud_L_m": 1.0,
            "velocidad_propagacion_m_s": 340.0,
            "armonico_n": 2,
        },
    })
    assert math.isclose(res_3.valores["frecuencia_armonico_hz"], 255.0, rel_tol=1e-4)


def test_doppler_acustic_aproximacio():
    res = calcular({
        "operacion": "calculadora_doppler_acustic",
        "entrada": {
            "velocidad_sonido_m_s": 340.0,
            "frecuencia_fuente_hz": 1000.0,
            "velocidad_observador_m_s": 0.0,
            "velocidad_fuente_m_s": 34.0,
            "fuente_se_acerca": True,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    # f' = 1000 * 340 / (340 - 34) = 1000 * 340 / 306 ~ 1111.11 Hz
    assert math.isclose(res.valores["frecuencia_percibida_hz"], 1111.11, rel_tol=1e-3)


def test_snell_reflexio_total_i_prisma():
    # Vidrio (n=1.5) a aire (n=1.0)
    # Angulo crítico = asin(1/1.5) ~ 41.81°
    res_crit = calcular({
        "operacion": "calculadora_snell_reflexio_total",
        "entrada": {
            "n1": 1.5,
            "n2": 1.0,
            "angulo_incidencia_deg": 45.0,  # Mayor que crítico -> reflexión total
        },
    })
    assert res_crit.ok
    assert res_crit.valores["reflexion_total_interna"] is True
    assert math.isclose(res_crit.valores["angulo_critico_deg"], 41.8103, rel_tol=1e-3)
    assert res_crit.valores["reflectancia_R"] == 1.0

    # Ángulo menor que crítico (30°)
    res_refr = calcular({
        "operacion": "calculadora_snell_reflexio_total",
        "entrada": {
            "n1": 1.5,
            "n2": 1.0,
            "angulo_incidencia_deg": 30.0,
        },
    })
    assert res_refr.ok
    assert res_refr.valores["reflexion_total_interna"] is False
    # sin(theta2) = 1.5 * sin(30°) = 0.75 -> theta2 ~ 48.59°
    assert math.isclose(res_refr.valores["angulo_refraccion_deg"], 48.5904, rel_tol=1e-3)


def test_lents_primes_gauss():
    # Lente convergente f' = 0.20 m, objeto real a s = -0.30 m
    # 1/s' - 1/s = 1/f' => 1/s' = 1/0.20 + 1/(-0.30) = 5 - 3.333 = 1.6667 => s' = 0.60 m
    res = calcular({
        "operacion": "calculadora_lents_primes_i_dioptres",
        "entrada": {
            "tipo": "lente_delgada",
            "distancia_focal_f_m": 0.20,
            "posicion_objeto_s_m": -0.30,
            "altura_objeto_y_m": 0.02,
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    assert math.isclose(res.valores["posicion_imagen_s_prima_m"], 0.60, rel_tol=1e-3)
    assert res.valores["tipo_imagen"] == "real_invertida"
    # Aumento m = s' / s = 0.60 / (-0.30) = -2.0
    assert math.isclose(res.valores["aumento_lateral_m"], -2.0, rel_tol=1e-3)


def test_optica_matricial_abcd_cascada():
    # Sistema: propagación 0.1m -> lente f=0.1m -> propagación 0.1m
    res = calcular({
        "operacion": "calculadora_optica_matricial_abcd",
        "entrada": {
            "elementos": [
                {"tipo": "propagacion", "d": 0.10},
                {"tipo": "lente", "f": 0.10},
                {"tipo": "propagacion", "d": 0.10},
            ],
        },
    })
    assert res.ok
    assert res.sello.verdict == VERIFIED
    # Det M debe ser 1.0 (conservación de invariante de Lagrange-Smith)
    assert math.isclose(res.valores["determinante"], 1.0, rel_tol=1e-3)
    # Comprobación de cavidad estable
    assert res.valores["cavidad_resonadora_estable"] is True


def test_interferencia_young_i_antirreflectant():
    # Doble rendija
    res_young = calcular({
        "operacion": "calculadora_interferencia_young_films",
        "entrada": {
            "modo": "doble_rendija",
            "longitud_onda_m": 600e-9,
            "distancia_pantalla_m": 2.0,
            "separacion_rendijas_d_m": 0.2e-3,
        },
    })
    assert res_young.ok
    # Delta_y = lambda * D / d = 600e-9 * 2.0 / 0.2e-3 = 6.0 mm = 0.006 m
    assert math.isclose(res_young.valores["interfranja_Delta_y_m"], 0.006, rel_tol=1e-4)

    # Recubrimiento antirreflectante MgF2 (n=1.38) sobre vidrio (n=1.52)
    # t = lambda / (4 * n)
    res_film = calcular({
        "operacion": "calculadora_interferencia_young_films",
        "entrada": {
            "modo": "pelicula_delgada",
            "longitud_onda_m": 550e-9,
            "n_medio_exterior": 1.0,
            "n_pelicula": 1.38,
            "n_substrato": 1.52,
        },
    })
    assert res_film.ok
    grosor_esperado = 550e-9 / (4.0 * 1.38)
    assert math.isclose(res_film.valores["grosor_minimo_t_m"], grosor_esperado, rel_tol=1e-4)


def test_difraccio_xarxes_i_polaritzacio():
    # Red de difracción: 500 líneas/mm -> d = 2e-6 m. Para lambda = 500 nm, orden m=1 -> sin(theta) = 500e-9 / 2e-6 = 0.25
    res_xarxa = calcular({
        "operacion": "calculadora_difraccio_fraunhofer_i_xarxes",
        "entrada": {
            "tipo": "red_difraccion",
            "longitud_onda_m": 500e-9,
            "densidad_lineas_por_mm": 500.0,
            "orden_m": 1,
            "numero_lineas_iluminadas": 2000,
        },
    })
    assert res_xarxa.ok
    theta_rad = math.asin(0.25)
    assert math.isclose(res_xarxa.valores["angulo_difraccion_deg"], math.degrees(theta_rad), rel_tol=1e-3)
    # Poder de resolución R = m * N = 1 * 2000 = 2000
    assert math.isclose(res_xarxa.valores["poder_resolucion_cromatica_R"], 2000.0, rel_tol=1e-3)

    # Ley de Brewster: tan(theta_B) = n2 / n1 = 1.5 / 1.0 = 1.5 -> theta_B ~ 56.31°
    res_brew = calcular({
        "operacion": "calculadora_polaritzacio_malus_brewster",
        "entrada": {
            "modo": "brewster",
            "n1": 1.0,
            "n2": 1.5,
        },
    })
    assert res_brew.ok
    assert math.isclose(res_brew.valores["angulo_brewster_deg"], 56.3099, rel_tol=1e-3)


def test_actividad_optica_biot():
    # Enunciado transcrito: sacarosa [alfa] = +66.5 deg cm3/(g dm) (valor
    # de libro suministrado como entrada), l = 1 dm, c = 0.1 g/mL,
    # exceso enantiomerico 1 -> theta = 6.65 grados (ley de Biot).
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "actividad_optica", "entrada": entrada})
    r = _c({"rotacion_especifica_deg_cm3_g_dm": 66.5, "longitud_dm": 1.0,
            "concentracion_g_ml": 0.1, "exceso_enantiomerico": 1.0})
    assert r.ok and r.sello.verdict == "solo_numerico"
    assert r.valores["angulo_rotacion_grados"] == pytest.approx(6.65, abs=1e-9)
    r_half = _c({"rotacion_especifica_deg_cm3_g_dm": 66.5, "longitud_dm": 1.0,
                 "concentracion_g_ml": 0.1, "exceso_enantiomerico": 0.5})
    assert r_half.valores["angulo_rotacion_grados"] == pytest.approx(3.325, abs=1e-9)
    r_lev = _c({"rotacion_especifica_deg_cm3_g_dm": -66.5, "longitud_dm": 2.0,
                "concentracion_g_ml": 0.1, "exceso_enantiomerico": 1.0})
    assert r_lev.valores["angulo_rotacion_grados"] == pytest.approx(-13.3, abs=1e-9)
    with pytest.raises(Exception):
        _c({"rotacion_especifica_deg_cm3_g_dm": 66.5, "longitud_dm": 1.0,
            "concentracion_g_ml": 0.1, "exceso_enantiomerico": 1.5})
    with pytest.raises(Exception):
        _c({"rotacion_especifica_deg_cm3_g_dm": 66.5, "longitud_dm": 0.0,
            "concentracion_g_ml": 0.1, "exceso_enantiomerico": 1.0})
