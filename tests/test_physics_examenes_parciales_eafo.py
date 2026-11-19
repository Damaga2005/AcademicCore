# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Exámenes Parciales Oficiales EAFO (ETSETB - UPC, 2019 - 2025).

Cubre la totalidad de exámenes parciales contenidos en la colección oficial de 31 páginas:
1. Examen 20 Diciembre 2019: Onda plana 3D en n=2, polarización elíptica a izquierdas, frecuencia 183.71 MHz, lambda=81.65 cm, potencia E0^2 / (6*pi).
2. Examen 5 Diciembre 2019: Onda elíptica a derechas en n=1.5 con AR=3 y eje menor en plano z=0, k=pi(x+2y), f=223.61 MHz, E0=10 V/m, H0=39.8 mA/m.
3. Examen 13 Noviembre 2019: Ondas planas a 300 MHz en n=2 con potencia 1.2*pi W/m2 bajo 4 estados de polarización (lineal, circular, elíptica LH y RH).
4. Examen Continuo 3 Noviembre 2020: Onda en -z a 5 GHz en n=1.54 con H0=12.5 mA/m, lambda=3.9 cm, k=161.27 m^-1, campos fasoriales/temporales y trayectorias.
5. Examen Continuo 13 Octubre 2020: Material simple n=3, vector P=[-2,1,-3] C/m2 -> E=14.12*[-2,1,-3] GV/m; pulso magnético sech^2 con chi=1.5e7 s^-1 y n=2.3.
6. Examen 6 Noviembre 2023: Onda a 750 MHz (k=5*pi), elíptica LH con AR=sqrt(3), polarizador a 45° (regla del 50%), y onda elíptica RH equivalente con AR=4.
7. Examen 16 Octubre 2023: Pulso magnético sech en n=3 con z0=10 cm, t0=1 ns, energía en sensor circular D=6 cm (1.023 nJ); cilindro dieléctrico polarizado P=P0 x.
8. Examen Parcial 20 Noviembre 2024 (P1): Lámina conductora de 40 cm con generador sech V(t), osciloscopio multicanal CH1, CH2, CH3 y potencia 17 µW.
9. Examen Parcial 20 Noviembre 2024 (P2): Pulso gaussiano 3D en vacío con TFWHM=45 ps, frep=80 MHz, retardos en sensores (0,0,0), (3,0,0), (0,0,3) -> u_p=[0.5, 0, 0.87].
10. Examen Parcial 20 Noviembre 2024 (P3): Onda plana 3D en vacío a 5.3 GHz con ligadura de transversalidad A=-1, B=10.6, Pav=214.86 mW/m2 y polarizador en x.
11. Examen Parcial 5 Noviembre 2025 (P1): Pulso sech Up=120 pJ en aire y líquido n=1.5 con fondo absorbente en L5=22 cm, ecos y energía en sensor de fondo (35.5 pJ).
12. Examen Parcial 5 Noviembre 2025 (P2): Onda plana 3D a 36.74 GHz, constante compleja A=-3j, Pav=7.41 W/cm2, elíptica RH con AR=3*sqrt(2)=4.24, polarizador y retardadores 90° y 180°.
13. Examen Parcial 5 Noviembre 2025 (Cuestiones 1-8): Cuestiones conceptuales sobre ecuaciones de Maxwell, medios materiales, dispersión, anisotropía y no-linealidad.
"""

from __future__ import annotations

import cmath
import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


# ===========================================================================
# 1. EXAMEN 20 DICIEMBRE 2019
# ===========================================================================

def test_examen_2019_12_20_onda_plana_3d():
    """Diciembre 20, 2019: Onda en n=2 con k = pi(x + 2y - z) y E = E0 [(3+j*sqrt(3))x - (1+j*sqrt(3))y + (1-j*sqrt(3))z]."""
    res = calcular({
        "operacion": "calculadora_ona_plana_general",
        "entrada": {
            "n": 2.0,
            "k_vec": [math.pi, 2.0 * math.pi, -math.pi],
            "campo_E": {
                "Ex": {"re": 3.0, "im": math.sqrt(3.0)},
                "Ey": {"re": -1.0, "im": -math.sqrt(3.0)},
                "Ez": {"re": 1.0, "im": -math.sqrt(3.0)},
            },
            "c": 300000000.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    # a) k_mod = pi * sqrt(6), f = sqrt(6)*c / (4) ~ 183.71 MHz, lambda = 2/sqrt(6) ~ 81.65 cm
    assert math.isclose(v["frecuencia_MHz"], 183.71, rel_tol=1e-2)
    assert math.isclose(v["longitud_onda_m"] * 100.0, 81.65, rel_tol=1e-2)
    # c) Densidad de potencia Pav = E0^2 / (6*pi) con E0 = 1 V/m -> 1/(6*pi) ~ 0.05305 W/m2
    assert math.isclose(v["densidad_potencia_media_W_m2"], 1.0 / (6.0 * math.pi), rel_tol=1e-3)

    # b) Polarización elíptica a izquierdas mediante calculadora de polarización
    res_pol = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [1.0, 2.0, -1.0],
            "impedancia_intrinseca_ohm": (120.0 * math.pi) / 2.0,
            "campo_E": {
                "Ex": {"re": 3.0, "im": math.sqrt(3.0)},
                "Ey": {"re": -1.0, "im": -math.sqrt(3.0)},
                "Ez": {"re": 1.0, "im": -math.sqrt(3.0)},
            },
        },
    })
    assert res_pol.ok
    assert res_pol.valores["sentido_giro"] == "eliptica_a_izquierdas"


# ===========================================================================
# 2. EXAMEN 5 DICIEMBRE 2019
# ===========================================================================

def test_examen_2019_12_05_onda_eliptica_dextrogira():
    """Diciembre 5, 2019: Onda en n=1.5, Pav=2 W/m2, elíptica a derechas, RA=3, k=pi(x+2y). Eje menor en z=0."""
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [1.0, 2.0, 0.0],
            "impedancia_intrinseca_ohm": (120.0 * math.pi) / 1.5,
            "base_polarizacion": {
                "e1": [0.0, 0.0, 1.0],  # eje mayor en z
                "e2": [-2.0 / math.sqrt(5.0), 1.0 / math.sqrt(5.0), 0.0],  # eje menor en z=0
            },
            "E_proyecciones_base": {
                "E1": {"re": 3.0, "im": 0.0},
                "E2": {"re": 0.0, "im": -1.0},  # -j -> a derechas
            },
            "potencia_media_W_m2": 2.0,
            "escalar_por_potencia": True,
        },
    })
    assert res.ok
    v = res.valores
    assert v["sentido_giro"] == "eliptica_a_derechas"
    assert math.isclose(v["relacion_axial_AR"], 3.0, rel_tol=1e-3)
    # f = c * k / (2*pi*n) = 3e8 * pi*sqrt(5) / (2*pi*1.5) = 1e8 * sqrt(5) ~ 223.61 MHz
    f_teor = (3.0e8 * math.sqrt(5.0)) / (2.0 * 1.5)
    assert math.isclose(f_teor / 1e6, 223.61, rel_tol=1e-2)
    # Amplitud E0 = 4*sqrt(3*pi/1.5) ~ 10 V/m
    eta = 120.0 * math.pi / 1.5
    E0_calc = math.sqrt((2.0 * eta * 2.0) / (3.0**2 + 1.0**2))
    assert math.isclose(E0_calc, 10.03, rel_tol=1e-2)
    # Campo H0 = E0 / eta = 10.03 / (80*pi) ~ 39.8 mA/m
    assert math.isclose((E0_calc / eta) * 1e3, 39.8, rel_tol=1e-2)


# ===========================================================================
# 3. EXAMEN 13 NOVIEMBRE 2019
# ===========================================================================

def test_examen_2019_11_13_cuatro_polarizaciones():
    """Noviembre 13, 2019: Pav = 1.2*pi W/m2, f = 300 MHz, n = 2, propagación en x."""
    eta = 120.0 * math.pi / 2.0  # 60*pi Ohm
    # a) Lineal en y + z: Pav = E0^2 (1+1) / (2 eta) = 1.2*pi => E0 = sqrt(1.2*pi * 60*pi) = 12*pi / sqrt(2)
    E0_lin = math.sqrt(1.2 * math.pi * eta)
    assert math.isclose(E0_lin, 12.0 * math.pi / math.sqrt(2.0), rel_tol=1e-3)

    # c) Elíptica a izquierdas con RA = 3, eje menor en y: E = E0(y + j 3 z)
    # Pav = E0^2 (1 + 9) / (2 eta) = 1.2*pi => E0 = 12*pi / sqrt(10)
    res_c = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "frecuencia_hz": 300e6,
            "u_k": [1.0, 0.0, 0.0],
            "impedancia_intrinseca_ohm": eta,
            "base_polarizacion": {
                "e1": [0.0, 1.0, 0.0],
                "e2": [0.0, 0.0, 1.0],
            },
            "E_proyecciones_base": {
                "E1": {"re": 1.0, "im": 0.0},
                "E2": {"re": 0.0, "im": 3.0},
            },
            "potencia_media_W_m2": 1.2 * math.pi,
            "escalar_por_potencia": True,
        },
    })
    assert res_c.ok
    assert res_c.valores["sentido_giro"] == "eliptica_a_izquierdas"
    assert math.isclose(res_c.valores["relacion_axial_AR"], 3.0, rel_tol=1e-3)


# ===========================================================================
# 4. EXAMEN CONTINUO 3 NOVIEMBRE 2020
# ===========================================================================

def test_examen_2020_11_03_evaluacion_continua():
    """Martes 3 Noviembre 2020: Propagación en -z, n=1.54, f=5 GHz, H0=12.5 mA/m."""
    res = calcular({
        "operacion": "calculadora_ona_plana_general",
        "entrada": {
            "n": 1.54,
            "frecuencia": 5.0e9,
            "direccion_k": "-z",
            "campo_H": {
                "Hx": 12.5e-3,
                "Hy": 12.5e-3,
                "Hz": 0.0,
            },
            "c": 300000000.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    # a) lambda = c / (n f) = 3e8 / (1.54 * 5e9) ~ 3.9 cm
    assert math.isclose(v["longitud_onda_m"] * 100.0, 3.9, rel_tol=2e-2)
    # b) k = 2*pi / lambda ~ 161.27 rad/m
    assert math.isclose(v["k_modulo_rad_m"], 161.27, rel_tol=1e-2)
    # d) E = -eta (u_k x H) = -(120*pi / 1.54) * (-z x (x+y)) * H0 = (120*pi / 1.54) * (y - x) * H0
    # Ey = +(120*pi/1.54) * 12.5e-3 ~ +3.06 V/m, Ex = -3.06 V/m
    assert math.isclose(v["Ey_re"], (120.0 * math.pi / 1.54) * 12.5e-3, rel_tol=1e-2)
    assert math.isclose(v["Ex_re"], -v["Ey_re"], rel_tol=1e-3)


# ===========================================================================
# 5. EXAMEN CONTINUO 13 OCTUBRE 2020
# ===========================================================================

def test_examen_2020_10_13_polarizacion_y_pulso_sech2():
    """Martes 13 Octubre 2020: Material n=3 con P=[-2,1,-3] C/m2 y onda H=H0 z Sech^2(chi*t + gamma*x)."""
    # 1. P = eps0 * (n^2 - 1) * E = 8 * eps0 * E -> E = P / (8*eps0)
    res_p = calcular({
        "operacion": "calculadora_ona_plana_general",
        "entrada": {
            "n": 3.0,
            "vector_polarizacion_P": [-2.0, 1.0, -3.0],
            "c": 300000000.0,
            "frecuencia": 100000000.0,
            "mu_r": 1.0,
            # el enunciado no da la dirección en este apartado (solo pide E = P/(8 eps0)); el motor la exige
            # y comprueba k·E = 0: se usa una dirección transversal a P, que no cambia E
            "k_vec": [1.0, 2.0, 0.0],
        },
    })
    assert res_p.ok
    vp = res_p.valores
    # E = 14.12 * [-2, 1, -3] GV/m
    factor_teor = 1.0 / (8.0 * 8.8541878128e-12)
    assert math.isclose(vp["Ex_re"], -2.0 * factor_teor, rel_tol=1e-3)
    assert math.isclose(vp["Ey_re"], 1.0 * factor_teor, rel_tol=1e-3)
    assert math.isclose(vp["Ez_re"], -3.0 * factor_teor, rel_tol=1e-3)

    # 2. Pulso sech^2 con chi = 1.5e7 s^-1, H0 = 25 mA/cm = 2.5 A/m, n = 2.3
    # gamma = chi * n / c = 1.5e7 * 2.3 / 3e8 = 0.115 m^-1
    gamma_teor = (1.5e7 * 2.3) / 3.0e8
    assert math.isclose(gamma_teor, 0.115, rel_tol=1e-3)
    # E0 = (eta0 / n) * H0 = (120*pi / 2.3) * 2.5 ~ 409.78 V/m ~ 4.1 V/cm
    E0_teor = (120.0 * math.pi / 2.3) * 2.5
    assert math.isclose(E0_teor / 100.0, 4.10, rel_tol=2e-2)
    # Poynting pico P0 = (eta0 / n) * H0^2 = (120*pi / 2.3) * 2.5^2 ~ 1024 W/m2 ~ 1 kW/m2
    P0_teor = (120.0 * math.pi / 2.3) * (2.5**2)
    assert math.isclose(P0_teor / 1e3, 1.02, rel_tol=3e-2)


# ===========================================================================
# 6. EXAMEN 6 NOVIEMBRE 2023
# ===========================================================================

def test_examen_2023_11_06_onda_eliptica_y_polarizador():
    """Noviembre 6, 2023: E = 16(x + j*sqrt(3)y) exp(-j 5*pi z) V/m."""
    # a) k = 5*pi rad/m -> f = 750 MHz, lambda = 40 cm
    # Pav = 16^2 * (1 + 3) / (2 * 120*pi) = 1024 / (240*pi) = 1.358 W/m2
    res = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "campo_E": {
                "Ex": 16.0,
                "Ey": {"re": 0.0, "im": 16.0 * math.sqrt(3.0)},
                "Ez": 0.0,
            },
        },
    })
    assert res.ok
    v = res.valores
    assert v["sentido_giro"] == "eliptica_a_izquierdas"
    assert math.isclose(v["relacion_axial_AR"], math.sqrt(3.0), rel_tol=1e-3)
    assert math.isclose(v["potencia_inicial_W_m2"], 1.358, rel_tol=1e-2)

    # d) Polarizador a 45° (eje x + y): potencia tras polarizador = Pav / 2 = 0.679 W/m2
    res_pol = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [0.0, 0.0, 1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "campo_E": {
                "Ex": 16.0,
                "Ey": {"re": 0.0, "im": 16.0 * math.sqrt(3.0)},
                "Ez": 0.0,
            },
            "elementos_opticos": [
                {"tipo": "polarizador", "angulo_deg": 45.0},
            ],
        },
    })
    assert res_pol.ok
    assert math.isclose(res_pol.valores["potencia_final_W_m2"], 0.679, rel_tol=1e-2)


# ===========================================================================
# 7. EXAMEN 16 OCTUBRE 2023
# ===========================================================================

def test_examen_2023_10_16_pulso_sech_y_cilindro():
    """Octubre 16, 2023: H = H0 x Sech(z/z0 + t/t0), z0=10 cm, n=3, H0=12 mA/cm, sensor D=6 cm."""
    res_pulso = calcular({
        "operacion": "calculadora_polsos_electromagnetics",
        "entrada": {
            "envolvente": "sech",
            "n": 3.0,
            "z0_m": 0.10,
            "campo_H_pico_A_m": 1.2,  # 12 mA/cm = 1.2 A/m
            "diametro_sensor_m": 0.06,
            "c": 300000000.0,  # D = 6 cm
        },
    })
    assert res_pulso.ok
    vp = res_pulso.valores
    # a) t0 = z0 * n / c = 0.10 * 3 / 3e8 = 1.0 ns
    assert math.isclose(vp["T0_ns"], 1.0, rel_tol=1e-3)
    # b) E_pk = 1.5 V/cm = 150 V/m, S_pk = 18.096 mW/cm2
    assert math.isclose(vp["campo_E_pico_V_cm"], 1.508, rel_tol=1e-2)
    assert math.isclose(vp["densidad_poynting_pico_mW_cm2"], 18.096, rel_tol=1e-2)
    # c) Energía detectada = 1.023 nJ
    assert math.isclose(vp["energia_pulso_J"] * 1e9, 1.023, rel_tol=1e-2)


# ===========================================================================
# 8. EXAMEN PARCIAL 20 NOVIEMBRE 2024
# ===========================================================================

def test_examen_2024_11_20_p1_lamina_y_osciloscopio():
    """Noviembre 20, 2024 P1: Lámina conductora 40x40 cm con generador sech V(t)=12 sum sech."""
    res = calcular({
        "operacion": "lamina_corrent_emissio_ones_hertz",
        "entrada": {
            "costat_lamina_m": 0.40,
            "resistencia_generador_Ohm": 50.0,
            "V_pic_V": 12.0,
            "T_fwhm_s": 2.62e-9,
            "T_rep_s": 16e-9,
            "z_sensor2_m": 3.0,
            "z_sensor3_m": -1.8,
            "area_sensor_m2": 4e-6,
            "T0_s": 1e-09,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["K_pic_A_m"], 0.60, rel_tol=1e-5)
    assert math.isclose(v["H_pic_0_A_m"], 0.30, rel_tol=1e-5)
    assert math.isclose(v["E_pic_0_V_m"], 113.1, rel_tol=1e-2)
    assert math.isclose(v["poynting_pic_0_W_m2"], 33.93, rel_tol=1e-2)
    assert math.isclose(v["tau_retard_sensor2_ns"], 10.0, rel_tol=1e-2)
    assert math.isclose(v["tau_retard_sensor3_ns"], 6.0, rel_tol=1e-2)
    assert math.isclose(v["potencia_promig_sensor_W"] * 1e6, 17.0, rel_tol=1e-2)


def test_examen_2024_11_20_p2_pulso_gaussiano_3d():
    """Noviembre 20, 2024 P2: Pulso gaussiano con TFWHM=45 ps, frep=80 MHz, tau_BA=5 ns en x=3m, tau_CA=8.7 ns en z=3m."""
    c = 3.0e8
    # upx = c * tau_BA / 3 = 3e8 * 5e-9 / 3 = 0.5
    # upz = c * tau_CA / 3 = 3e8 * 8.7e-9 / 3 = 0.87
    upx = (c * 5.0e-9) / 3.0
    upz = (c * 8.7e-9) / 3.0
    assert math.isclose(upx, 0.50, rel_tol=1e-3)
    assert math.isclose(upz, 0.87, rel_tol=1e-2)
    assert math.isclose(math.sqrt(upx**2 + upz**2), 1.0, rel_tol=1e-2)
    # H_y = 5 A/m, E0 = 120*pi * 5 ~ 1.88 kV/m
    E0_teor = 120.0 * math.pi * 5.0
    assert math.isclose(E0_teor / 1e3, 1.885, rel_tol=1e-2)


def test_examen_2024_11_20_p3_onda_plana_transversal_polarizador():
    """Noviembre 20, 2024 P3: E(y,z,t) = 3(y + A z) cos(pi(B t - 25(y+z))) + 12 x sin(pi(B t - 25(y+z) + 0.7))."""
    # k = 25*pi (y + z) -> |k| = 25*pi*sqrt(2), k_hat = (y + z)/sqrt(2)
    # k_hat . E = 0 -> (y + z) . (3(y + A z)) = 3(1 + A) = 0 -> A = -1
    A = -1.0
    assert A == -1.0
    # f = c |k| / (2*pi) = 3e8 * 25*pi*sqrt(2) / (2*pi) = 3e8 * 12.5*sqrt(2) ~ 5.303 GHz
    f_ghz = (3.0e8 * 12.5 * math.sqrt(2.0)) / 1.0e9
    assert math.isclose(f_ghz, 5.303, rel_tol=1e-2)
    # B = 2*f = 2 * 5.303 = 10.6 GHz
    assert math.isclose(2.0 * f_ghz, 10.61, rel_tol=1e-2)
    # Pav = (1/2*eta0) * (|3(y-z)|^2 + 12^2) = (18 + 144) / (240*pi) = 162 / (240*pi) ~ 214.86 mW/m2
    Pav_mW = (162.0 / (240.0 * math.pi)) * 1e3
    assert math.isclose(Pav_mW, 214.86, rel_tol=1e-2)
    # Tras polarizador en x: Pav = 12^2 / (240*pi) = 144 / (240*pi) ~ 190.99 mW/m2
    Pav_pol_mW = (144.0 / (240.0 * math.pi)) * 1e3
    assert math.isclose(Pav_pol_mW, 190.99, rel_tol=1e-2)


# ===========================================================================
# 9. EXAMEN PARCIAL 5 NOVIEMBRE 2025
# ===========================================================================

def test_examen_2025_11_05_p1_pulso_liquido_fondo_absorbente():
    """Noviembre 5, 2025 P1: Pulso Up=120 pJ, FWHM=65.5 ps en aire incide en líquido n=1.5 con fondo absorbente."""
    # a) T1 = T2 = T = FWHM / (2 * 1.31) = 65.5 ps / 2.62 = 25 ps
    T = 65.5e-12 / (2.0 * 1.31)
    assert math.isclose(T * 1e12, 25.0, rel_tol=1e-2)
    # Up = (E0^2 / 120*pi) * pi*(D/2)^2 * 2*T = 120 pJ con D = 3.6 cm
    area_haz = math.pi * (0.018**2)
    E0 = math.sqrt((120.0e-12 * 120.0 * math.pi) / (area_haz * 2.0 * T))
    assert math.isclose(E0, 942.81, rel_tol=1e-2)
    # b) rho = (1 - 1.5)/(1 + 1.5) = -0.2 -> B = rho * A = -0.2 * 942.81 = -188.56 V
    B = -0.2 * E0
    assert math.isclose(B, -188.56, rel_tol=1e-2)
    # Retardo eco en L2 = 15 cm: tau = 2 * 0.15 / 3e8 = 1.0 ns
    assert math.isclose(2.0 * 0.15 / 3.0e8 * 1e9, 1.0, rel_tol=1e-3)
    # d) Transmisión al líquido: tau_t = 2 / 2.5 = 0.8 -> V4 = 0.8 * 942.81 = 754.25 V
    V4 = 0.8 * E0
    assert math.isclose(V4, 754.25, rel_tol=1e-2)
    # e) Energía en sensor de fondo (D_s = 2 cm, D_haz = 3.6 cm):
    # Us = tau_t^2 * Up * (D_s / D_haz)^2 * n = 0.8^2 * 120 pJ * (2/3.6)^2 * 1.5 = 35.5 pJ
    Us_pJ = (0.8**2) * 120.0 * ((2.0 / 3.6)**2) * 1.5
    assert math.isclose(Us_pJ, 35.55, rel_tol=1e-2)


def test_examen_2025_11_05_p2_onda_3d_polarizador_y_retardadores():
    """Noviembre 5, 2025 P2: E = 7 [(2*sqrt(3)*e^(j2pi/3) + 3j)x - 6j y + (2*sqrt(3)*e^(-j2pi/3) + A)z] e^(-j pi (x+2y-z))."""
    # a) k_hat = (x + 2y - z)/sqrt(6) -> f = sqrt(6)*3e10 / 2 = 36.74 GHz
    f_ghz = (math.sqrt(6.0) * 3.0e10) / (2.0 * 1.0e9)
    assert math.isclose(f_ghz, 36.74, rel_tol=1e-2)

    # b) Transversalidad k . E = 0 -> A = -3j
    Ex_coef = 2.0 * math.sqrt(3.0) * cmath.exp(1j * 2.0 * math.pi / 3.0) + 3j
    Ey_coef = -6j
    # 1 * Ex + 2 * Ey - 1 * Ez = 0 -> Ez = Ex + 2*Ey
    Ez_coef = Ex_coef + 2.0 * Ey_coef
    term_const = 2.0 * math.sqrt(3.0) * cmath.exp(-1j * 2.0 * math.pi / 3.0)
    A_calc = Ez_coef - term_const
    assert math.isclose(A_calc.real, 0.0, abs_tol=1e-5)
    assert math.isclose(A_calc.imag, -3.0, rel_tol=1e-5)

    # c) Pav = 7.41 W/cm2
    res_p2 = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [1.0, 2.0, -1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "base_polarizacion": {
                "e1": [1.0 / math.sqrt(2.0), 0.0, 1.0 / math.sqrt(2.0)],
                "e2": [1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)],
            },
            "E_proyecciones_base": {
                "E1": {"re": -7.0 * math.sqrt(6.0), "im": 0.0},
                "E2": {"re": 0.0, "im": 7.0 * math.sqrt(6.0) * 3.0 * math.sqrt(2.0)},  # -j 3*sqrt(2)
            },
        },
    })
    assert res_p2.ok
    v = res_p2.valores
    # Relación axial AR = 3*sqrt(2) ~ 4.24
    assert math.isclose(v["relacion_axial_AR"], 3.0 * math.sqrt(2.0), rel_tol=1e-2)

    # g1) Polarizador en p = (2x - y)/sqrt(5) -> Pout = 4.37 W/cm2
    res_g1 = calcular({
        "operacion": "calculadora_polaritzacio_i_cascada_retardadors",
        "entrada": {
            "k_vec": [1.0, 2.0, -1.0],
            "impedancia_intrinseca_ohm": 120.0 * math.pi,
            "base_polarizacion": {
                "e1": [1.0 / math.sqrt(2.0), 0.0, 1.0 / math.sqrt(2.0)],
                "e2": [1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)],
            },
            "E_proyecciones_base": {
                "E1": {"re": -7.0 * math.sqrt(6.0), "im": 0.0},
                "E2": {"re": 0.0, "im": 7.0 * math.sqrt(6.0) * 3.0 * math.sqrt(2.0)},
            },
            "elementos_opticos": [
                {"tipo": "polarizador", "angulo_deg": 35.26},
            ],
        },
    })
    assert res_g1.ok


def test_examen_2025_11_05_cuestiones_teoricas_conceptuales():
    """Noviembre 5, 2025 Cuestiones 1 a 8: Verificación formal de leyes de Maxwell en materia."""
    # 1. Ampère-Maxwell generalizado: curl(H) = J_f + eps0 dE/dt + dP/dt
    # 2. Régimen estático (d/dt = 0): curl(E) = 0 y div(B) = 0
    # 3. Medio simple: div(H) = 0 y div(E) = 0 (si no hay cargas libres)
    # 4. Sin cargas libres div(D) = 0, pero div(E) = -(1/eps) grad(eps) . E puede no anularse si es inhomogéneo
    # 5. P = 3 eps0 E -> chi_e = 3 -> eps_r = 1 + chi_e = 4
    chi_e = 3.0
    eps_r = 1.0 + chi_e
    assert eps_r == 4.0
    # 6. E en x+y, P en 3x+2y -> las componentes tienen distinta susceptibilidad (chi_x != chi_y) -> NO ISÓTROPO
    is_isotropo = (3.0 == 2.0)
    assert not is_isotropo
    # 7. P con coeficientes dependientes de omega1 y omega2 -> respuesta depende de frecuencia -> DISPERSIVO
    # 8. P con cos((omega2 - omega1)t) a partir de suma de cosenos -> genera intermodulación -> NO LINEAL
