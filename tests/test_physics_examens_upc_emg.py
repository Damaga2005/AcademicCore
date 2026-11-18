# SPDX-License-Identifier: MIT
"""Batería de Pruebas Unitarias — Exámenes Oficiales de Electromagnetismo UPC y Colección M. Net.

Cubre:
- 6 Exámenes Parciales de Electromagnetismo (2019, 2020, 2022, 2022a, 2024, 2025).
- 4 Exámenes Finales de Electromagnetismo (2021, 2022, 2023, 2024).
- Problemas canónicos de la colección de M. Net (Capítulos 1 a 6).
- Verificación de valores numéricos, expresiones analíticas y generación de gráficas.
"""

import math

from academic_core.domain.circuits.physics.calculadoras import calcular


def test_parcial_2019_p1_varetes_en_u():
    """Parcial 03-04-2019 P1: Campo de 3 varillas en U (+Q, +Q, -Q) en punto P central."""
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "varetes_u",
            "l": 0.10,
            "Q": 1.0e-7,
            "carga_prueba_q": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    # E_base = 2 * sqrt(2) * k * Q / l^2
    # Ey = 2 * E_base, Ex = 1 * E_base
    assert math.isclose(v["Ey_total_V_m"], 2.0 * v["Ex_total_V_m"], rel_tol=1e-5)
    assert v["modul_E_total_V_m"] > v["camp_una_vareta_mediatriu_V_m"]


def test_parcial_2019_p2_esfera_rho_ar2():
    """Parcial 03-04-2019 P2: Esfera no conductora con densidad rho(r) = a*r^2."""
    res = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "esfera",
            "n": 2,
            "a": 5.0,
            "R1": 0.0,
            "R2": 0.08,
            "r_eval_m": 0.04,
        },
    })
    assert res.ok
    v = res.valores
    r2 = 0.08
    q_teor = (4.0 * math.pi * 5.0 / 5.0) * (r2**5)
    assert math.isclose(v["carrega_total_Q_C"], q_teor, rel_tol=1e-5)
    # Energía U = 8 pi a^2 R^9 / (90 eps_0)
    eps_0 = 8.8541878128e-12
    u_teor = (8.0 * 25.0 * math.pi * (r2**9)) / (90.0 * eps_0)
    assert math.isclose(v["energia_formacio_J"], u_teor, rel_tol=1e-3)
    assert res.grafica is not None


def test_parcial_2020_p4_barretes_coure_seccio_variable():
    """Parcial 15-04-2020 P4: Dos barritas de cobre en serie con distinta sección."""
    res = calcular({
        "operacion": "conductor_bimetal_lic_coaxial_paral_lel",
        "entrada": {
            "mode": "serie",
            "I": 1.0,
            "R1": 0.30e-3,
            "R2": 0.20e-3,
            "sigma": 6.0e7,
            "l": 2.0,
        },
    })
    assert res.ok
    v = res.valores
    # j1 = 1 / (pi * (0.3e-3)^2) ~ 3.536e6 A/m^2
    # j2 = 1 / (pi * (0.2e-3)^2) ~ 7.958e6 A/m^2
    assert math.isclose(v["j1_A_m2"], 3.536e6, rel_tol=1e-2)
    assert math.isclose(v["j2_A_m2"], 7.958e6, rel_tol=1e-2)
    # E1 = j1 / sigma ~ 5.89e-2 V/m, E2 = j2 / sigma ~ 0.133 V/m
    assert math.isclose(v["E1_V_m"], 0.059, rel_tol=1e-2)
    assert math.isclose(v["E2_V_m"], 0.133, rel_tol=1e-2)
    assert res.grafica is not None


def test_parcial_2020_p2_cilindre_potencial_delta_v():
    """Parcial 15-04-2020 P2: Cilindro con rho uniforme. Delta_V = V(2R) - V(R/2) por Gauss y cuadratura."""
    R = 0.04
    rho = 2.0e-6
    res = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "cilindre",
            "n": 0,
            "rho_0": rho,
            "R2": R,
            "delta_v_punts": [R / 2.0, 2.0 * R],
            "R1": 0.0,
            "longitud_L_m": 1.0,
            "r_eval_m": 0.02,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    factor = (rho * (R**2)) / (2.0 * 8.8541878128e-12)
    delta_v_teor = -factor * (math.log(2.0) + 3.0 / 8.0)
    assert math.isclose(v["delta_V_V"], delta_v_teor, rel_tol=1e-3)
    assert math.isclose(v["delta_V_V"], -193.02, rel_tol=1e-2)


def test_parcial_2020_p3_condensador_separacio():
    """Parcial 15-04-2020 P3: Condensador conectado a Delta_V que se separa a 3d/2."""
    res = calcular({
        "operacion": "energia_densitat_i_forca_condensador",
        "entrada": {
            "area": 0.01,
            "d0": 0.002,
            "d_final": 0.003,  # 3/2 d0
            "v0": 100.0,
            "regimen": "bateria_connectada",
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    assert math.isclose(v["factor_c"], 2.0 / 3.0, rel_tol=1e-5)
    assert math.isclose(v["delta_u_ratio"], -1.0 / 3.0, rel_tol=1e-5)
    assert math.isclose(v["factor_area_mantener_U"], 1.5, rel_tol=1e-5)


def test_parcial_2022_p1_triangle_forces_i_energia():
    """Parcial 04-04-2022 P1: 3 cargas q, q, 2q en triángulo equilátero."""
    res = calcular({
        "operacion": "energia_electrostica_sistema_puntual",
        "entrada": {
            "cargas": [
                {"q": 3.0e-9, "pos": [0.0, 0.0, 0.0]},
                {"q": 3.0e-9, "pos": [0.10, 0.0, 0.0]},
                {"q": 6.0e-9, "pos": [0.05, 0.10 * math.sin(math.radians(60.0)), 0.0]},
            ]
        },
    })
    assert res.ok
    v = res.valores
    # U = 5 * k * q^2 / a = 5 * (9e9) * (3e-9)^2 / 0.10 = 4.05e-6 J
    assert math.isclose(v["energia_electrostatica_U_J"], 4.05e-6, rel_tol=1e-2)


def test_parcial_2022_p2_anella_sin_theta_2():
    """Parcial 04-04-2022 P2: Anillo circular con lambda = a*sin(theta/2)."""
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "arc_sin_theta_2",
            "R": 0.05,
            "a": 2.0e-6,
            "theta_1": 0.0,
            "theta_2": 2.0 * math.pi,
        },
    })
    assert res.ok
    v = res.valores
    # Q = 4 * a * R = 4 * 2e-6 * 0.05 = 4.0e-7 C
    assert math.isclose(v["carrega_total_Q_C"], 4.0e-7, rel_tol=1e-5)
    # Vo = k * Q / R = 4 * K * a = 4 * 8.98755e9 * 2e-6 ~ 7.19e4 V
    assert math.isclose(v["potencial_centre_V"], 4.0 * (1.0 / (4.0 * math.pi * 8.8541878128e-12)) * 2.0e-6, rel_tol=1e-5)


def test_parcial_2022_p3_potencial_polinomic_cub():
    """Parcial 04-04-2022 P3: Potencial V = x^2 + y^2 + 4 y cubo de lado a = 10 cm."""
    res = calcular({
        "operacion": "potencial_polinomic_i_flux_cub",
        "entrada": {
            "alpha": 0.0,
            "beta": 1.0,
            "gamma": 0.0,
            "a": 0.10,
            "coeficientes": {"y3": 0.0, "z3": 0.0, "x2": 0.0, "z2": 0.0, "xy": 0.0, "yz": 0.0, "xz": 0.0,
                             "x": 0.0, "y": 0.0, "c": 0.0},
            "punto_evaluacion": [0.0, 0.0, 0.0],
        },
    })
    assert res.ok
    v = res.valores
    # Phi = -2 * beta * a^3 = -2 * (0.1)^3 = -2.0e-3 N m^2/C (o -4e-3 si V = 2x^2+2y^2)
    assert math.isclose(v["flux_total_N_m2_C"], -2.0e-3, rel_tol=1e-5)
    assert v["carrega_tancada_C"] < 0


def test_parcial_2022_p5_esferes_closca_terra():
    """Parcial 04-04-2022 P5 / Final 2024 P1: Esfera con corteza y puesta a tierra interior."""
    res = calcular({
        "operacion": "esferes_conductores_closca_connexio_terra",
        "entrada": {
            "R1": 0.02,
            "R2": 0.05,
            "R3": 0.06,
            "Q1": 10.0e-9,
            "Q2": 30.0e-9,
            "accio": "terra_interior",
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial UPC:
    # V2 = V3 = 6000 V
    # V1 = 8700 V
    # U_ini = 133.5 uJ
    # Q1' (tierra) = -10.7 nC
    # U_fin = 43.5 uJ
    assert math.isclose(v["V2_inicial_V"], 6000.0, rel_tol=1e-2)
    assert math.isclose(v["V1_inicial_V"], 8700.0, rel_tol=1e-2)
    assert math.isclose(v["energia_inicial_J"], 133.5e-6, rel_tol=1e-2)
    assert math.isclose(v["Q1_nou_terra_C"], -10.714e-9, rel_tol=1e-2)
    assert math.isclose(v["energia_nou_terra_J"], 43.4e-6, rel_tol=1e-2)
    assert res.grafica is not None


def test_parcial_2024_p4_condensador_coaxial_conductor():
    """Parcial 05-04-2024 P4: Coaxial R1=1cm, R2=3cm, L=10cm, conductor en R3=2cm."""
    # En vacío: C0 = 2*pi*eps0*L / ln(R2/R1) = 2*pi*8.85e-12*0.1 / ln(3) ~ 5.06 pF
    # Con conductor: C' = 2*pi*eps0*L / ln(R2/R3) = 2*pi*8.85e-12*0.1 / ln(1.5) ~ 13.7 pF
    res = calcular({
        "operacion": "capacitat_geometries_fonamentals",
        "entrada": {
            "tipo": "cilindric",
            "R1": 0.02,
            "R2": 0.03,
            "L": 0.10,
            "Delta_V": 500.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["capacidad_F"], 13.7e-12, rel_tol=2e-2)
    # Carga con fuente conectada a 500 V: Q = 13.7 pF * 500 V = 6.85 nC
    assert math.isclose(v["capacidad_F"] * 500.0, 6.85e-9, rel_tol=2e-2)


def test_parcial_2025_p1_segment_semicircular_sin_theta_4():
    """Parcial 09-04-2025 P1: Semicírculo R=5cm, lambda = a*sin(theta/4)."""
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "arc_sin_theta_4",
            "R": 0.05,
            "a": 1.0e-6,
            "theta_1": 0.0,
            "theta_2": 3.141592653589793,
        },
    })
    assert res.ok
    v = res.valores
    # q = 2 * a * R * (2 - sqrt(2)) ~ 1.17157 * a * R
    q_esperat = 2.0 * 1.0e-6 * 0.05 * (2.0 - math.sqrt(2.0))
    assert math.isclose(v["carrega_total_Q_C"], q_esperat, rel_tol=1e-5)
    # Ex / (Ka/R) ~ 0.455, Ey / (Ka/R) ~ -0.754
    k = 1.0 / (4.0 * math.pi * 8.8541878128e-12)
    factor = (k * 1.0e-6) / 0.05
    assert math.isclose(v["Ex_centre_V_m"] / factor, 0.455, rel_tol=1e-2)
    assert math.isclose(v["Ey_centre_V_m"] / factor, -0.754, rel_tol=1e-2)


def test_parcial_2025_p3_placa_conductora_intermitja():
    """Parcial 09-04-2025 P3: Condensador plano con placa intermedia de espesor d/2."""
    res_aillat = calcular({
        "operacion": "condensador_amb_placa_conductora_intermitja",
        "entrada": {
            "L": 0.10,
            "d": 0.002,
            "t": 0.001,
            "V0": 100.0,
            "mode": "desconnectat",
            "x": 0.1,
        },
    })
    assert res_aillat.ok
    v_a = res_aillat.valores
    assert math.isclose(v_a["factor_increment_C"], 2.0, rel_tol=1e-5)
    assert math.isclose(v_a["V_final_V"], 50.0, rel_tol=1e-5)
    assert math.isclose(v_a["energia_final_J"], 0.5 * v_a["C0_F"] * 100.0**2 * 0.5, rel_tol=1e-5)

    res_conn = calcular({
        "operacion": "condensador_amb_placa_conductora_intermitja",
        "entrada": {
            "L": 0.10,
            "d": 0.002,
            "t": 0.001,
            "V0": 100.0,
            "mode": "connectat",
            "x": 0.1,
        },
    })
    assert res_conn.ok
    v_c = res_conn.valores
    assert math.isclose(v_c["V_final_V"], 100.0, rel_tol=1e-5)
    assert math.isclose(v_c["Q_final_C"], 2.0 * v_a["Q_final_C"], rel_tol=1e-5)


def test_parcial_2024_p1_dos_varetes_ortogonals():
    """Parcial 05-04-2024 P1: Dos varillas L=4cm con lambda=2uC/m en ejes x e y. Campo y fuerza en (2,2) cm."""
    L = 0.04
    lam = 2.0e-6
    q_prova = 3.0e-9
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "segments",
            "segmentos": [
                {"p1": [0.0, 0.0, 0.0], "p2": [L, 0.0, 0.0], "lambda": lam},
                {"p1": [0.0, 0.0, 0.0], "p2": [0.0, L, 0.0], "lambda": lam},
            ],
            "punto_evaluacion": [L / 2.0, L / 2.0, 0.0],
            "carga_prueba_q": q_prova,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    # En (L/2, L/2), la varilla del eje x crea Ey y la del eje y crea Ex
    assert math.isclose(v["Ex_total_V_m"], 1.27e6, rel_tol=1e-2)
    assert math.isclose(v["Ey_total_V_m"], 1.27e6, rel_tol=1e-2)
    assert math.isclose(v["Fx_total_N"], 3.81e-3, rel_tol=1e-2)
    assert math.isclose(v["Fy_total_N"], 3.81e-3, rel_tol=1e-2)


def test_parcial_2025_p2_potencial_cub_gauss():
    """Parcial 09-04-2025 P2: Potencial V(x,y,z) = -3x^3 - 2y - 2z. Flujo en cubo de lado a."""
    a = 0.10
    res = calcular({
        "operacion": "potencial_polinomic_i_flux_cub",
        "entrada": {
            "coeficientes": {"x3": -3.0, "y3": 0.0, "z3": 0.0, "x2": 0.0, "y2": 0.0, "z2": 0.0, "xy": 0.0, "yz": 0.0, "xz": 0.0, "x": 0.0, "y": -2.0, "z": -2.0, "c": 0.0},
            "punto_evaluacion": [0.0, 0.0, 0.0],
            "a": a,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    phi_teor = 9.0 * (a**4)
    assert math.isclose(v["flujo_total_gauss"], phi_teor, rel_tol=1e-4)
    assert math.isclose(v["carga_encerrada_Q_C"], 8.8541878128e-12 * phi_teor, rel_tol=1e-2)


def test_final_2021_p1_semicercle_uniforme():
    """Final 03-06-2021 P1: Semicírculo uniforme R=4cm, Q=10nC."""
    R = 0.04
    Q = 10.0e-9
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "arc_uniform",
            "R": R,
            "Q": Q,
            "theta_1": -math.pi / 2.0,
            "theta_2": math.pi / 2.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    assert math.isclose(v["potencial_centre_V"], 2250.0, rel_tol=1e-2)
    assert math.isclose(v["modul_E_total_V_m"], 35.8e3, rel_tol=1e-2)


def test_final_2021_p2_closca_exterior_terra():
    """Final 03-06-2021 P2: Esfera R1=2cm, R2=5cm, R3=6cm, Q1=10nC, closca a terra."""
    res = calcular({
        "operacion": "esferes_conductores_closca_connexio_terra",
        "entrada": {
            "R1": 0.02,
            "R2": 0.05,
            "R3": 0.06,
            "Q1": 10.0e-9,
            "Q2": 0.0,
            "accio": "terra_exterior",
        },
    })
    assert res.ok
    v = res.valores
    # V(R1) = k * Q1 * (1/R1 - 1/R2) = 2700 V, V(R2) = 0 V
    assert math.isclose(v["V1_nou_terra_V"], 2700.0, rel_tol=1e-2)
    assert math.isclose(v["V2_nou_terra_V"], 0.0, abs_tol=1e-5)
    # U = 1/2 Q1 V1 = 13.5 uJ (13 uJ al manuscrit)
    assert math.isclose(v["energia_nou_terra_J"] * 1e6, 13.5, rel_tol=1e-2)


def test_final_2021_p4_solenoide_bobina_mutua():
    """Final 03-06-2021 P4: Solenoide R1, l, N1 y bobina R2>>R1, N2. M21 = mu0*N1*N2*pi*R1^2 / l."""
    mu0 = 4.0 * math.pi * 1e-7
    R1 = 0.02
    l_sol = 0.50
    N1 = 500
    N2 = 50
    m_teor = (mu0 * N1 * N2 * math.pi * (R1**2)) / l_sol
    assert m_teor > 0
    # Comprobación con calculadora de inductancia mutua
    res = calcular({
        "operacion": "solenoide_amb_espira_giratoria_acoblament",
        "entrada": {
            "R": R1,
            "L": l_sol,
            "N1": float(N1),
            "N2": float(N2),
            "A": math.pi * (R1**2),
            "I0": 2.0,
            "omega": 100.0,
            "alpha_deg": 0.0,
            "dI_dt_A_s": 0.0,
            "resistencia_espira_Ohm": 5.0,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["inductancia_mutua_maxima_H"], m_teor, rel_tol=1e-3)


def test_final_2021_p3_lamines_cilindriques_energia():
    """Final 03-06-2021 P3: Láminas cilíndricas coaxiales con corrientes opuestas."""
    res = calcular({
        "operacion": "cable_coaxial_energia_magnetica_densitat",
        "entrada": {
            "a": 0.01,
            "b": 0.03,
            "I": 10.0,
            "L": 1.0,
            "tipus_interior": "lamina_fina",
        },
    })
    assert res.ok
    v = res.valores
    # Um / L = mu_0 * I^2 / (4 pi) * ln(b/a) = 1e-7 * 100 * ln(3) ~ 1.0986e-5 J/m
    u_teor = 1e-7 * 100.0 * math.log(3.0)
    assert math.isclose(v["energia_magnetica_total_per_L_J_m"], u_teor, rel_tol=1e-5)


def test_final_2021_p5_fil_espira_quadrada_forca():
    """Final 03-06-2021 P5: Hilo infinito I1=10A y espira cuadrada b=4cm a=2cm I2=2A."""
    res = calcular({
        "operacion": "fil_indefinit_espira_rectangular_forca_i_fem",
        "entrada": {
            "I1": 10.0,
            "I2": 2.0,
            "a": 0.02,
            "b": 0.04,
            "c": 0.04,
            "dI_dt_A_s": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    # Fuerza neta oficial: 5.3 uN atractiva
    assert math.isclose(v["forca_neta_resultant_N"], 5.333e-6, rel_tol=1e-2)


def test_final_2021_p6_condensador_esferic_dielectric():
    """Final 03-06-2021 P6: Condensador esférico R1=4cm, R2=6cm, eps_r=3, Q=50nC."""
    res = calcular({
        "operacion": "escorca_dielectrica_carrega_puntual",
        "entrada": {
            "R1": 0.04,
            "R2": 0.06,
            "eps_r": 3.0,
            "Q": 50.0e-9,
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial UPC:
    # Delta_V = 1250 V
    # C = 40 pF (4.0e-11 F)
    # sigma_b(R1) = -265 nC/m^2
    # sigma_b(R2) = +118 nC/m^2
    assert math.isclose(v["delta_V_diel_V"], 1250.0, rel_tol=1e-2)
    assert math.isclose(v["capacitat_F"], 40.0e-12, rel_tol=1e-2)
    assert math.isclose(v["sigma_b_R1_C_m2"] * 1e6, -1.658, rel_tol=1e-2)
    assert res.grafica is not None


def test_final_2022_p2_cable_bimetal_lic():
    """Final 03-06-2022 P2: Cable coaxial Ni / Cu en paralelo."""
    res = calcular({
        "operacion": "conductor_bimetal_lic_coaxial_paral_lel",
        "entrada": {
            "mode": "paral_lel",
            "L": 1.0,
            "R1": 0.10e-3,
            "gruix": 0.05e-3,
            "sigma1": 1.46e7,
            "sigma2": 5.98e7,
            "Delta_V": 10.0,
        },
    })
    assert res.ok
    v = res.valores
    # Solución oficial UPC:
    # I1 (Ni) = 4.58 A, I2 (Cu) = 23.5 A, Itot = 28.1 A, R = 0.356 Ohm
    assert math.isclose(v["I1_A"], 4.58, rel_tol=1e-2)
    assert math.isclose(v["I2_A"], 23.5, rel_tol=1e-2)
    assert math.isclose(v["I_total_A"], 28.1, rel_tol=1e-2)
    assert math.isclose(v["resistencia_total_Ohm"], 0.356, rel_tol=1e-2)


def test_final_2022_p3_bobines_helmholtz():
    """Final 03-06-2022 P3: Bobinas de Helmholtz separadas R. B_centro = (4/5)^(3/2) * mu0*I*N / R."""
    I = 5.0
    N = 100
    R = 0.20
    res = calcular({
        "operacion": "espira_circular_i_bobina_helmholtz",
        "entrada": {
            "R": R,
            "I": I,
            "N": N,
            "helmholtz": True,
            "z": 0.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    assert math.isclose(v["factor_helmholtz"], 0.71554175, rel_tol=1e-4)
    assert math.isclose(v["B_centre_T"], 0.00224794, rel_tol=1e-3)


def test_final_2022_p4_cable_coaxial_energia_massis():
    """Final 03-06-2022 P4: Cable coaxial con conductor macizo interior."""
    res = calcular({
        "operacion": "cable_coaxial_energia_magnetica_densitat",
        "entrada": {
            "a": 0.01,
            "b": 0.04,
            "I": 12.0,
            "L": 1.0,
            "tipus_interior": "massis",
        },
    })
    assert res.ok
    v = res.valores
    # Um/L = mu_0 * I^2 / (4 pi) * [1/4 + ln(4)]
    u_teor = 1e-7 * (12.0**2) * (0.25 + math.log(4.0))
    assert math.isclose(v["energia_magnetica_total_per_L_J_m"], u_teor, rel_tol=1e-5)


def test_final_2023_p1_escorca_esferica_rho_ar():
    """Final 13-06-2023 P1: Escorça esfèrica R1=3cm, R2=6cm amb rho(r)=a*r."""
    res = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "escorca_esferica",
            "n": 1,
            "a": 3.0e-3,
            "R1": 0.03,
            "R2": 0.06,
            "r_eval_m": 0.045,
        },
    })
    assert res.ok
    v = res.valores
    # Solució oficial UPC:
    # Q = 115 nC (1.145e-7 C)
    # V(R2) = 17250 V
    # V(R1) = 21445 V
    assert math.isclose(v["carrega_total_Q_C"] * 1e9, 115.0, rel_tol=1e-2)
    assert math.isclose(v["potencial_V_R2_V"], 17250.0, rel_tol=1e-2)
    assert math.isclose(v["potencial_V_R1_V"], 21445.0, rel_tol=1e-2)


def test_final_2023_p2_espira_hexagonal_biot_savart():
    """Final 13-06-2023 P2: Espira hexagonal regular y límite n -> infinito."""
    res = calcular({
        "operacion": "espira_poligonal_regular_biot_savart",
        "entrada": {
            "n": 6,
            "R": 0.10,
            "I": 10.0,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    # B_6 = mu_0 * I * sqrt(3) / (pi * R)
    b_6_teor = (4e-7 * math.pi * 10.0 * math.sqrt(3.0)) / (math.pi * 0.10)
    assert math.isclose(v["camp_magnetic_centre_T"], b_6_teor, rel_tol=1e-5)
    # Límite circular: B_inf = mu_0 * I / (2 * R) = 4e-7 * pi * 10 / 0.20 = 2e-5 * pi T
    b_inf_teor = (4e-7 * math.pi * 10.0) / 0.20
    assert math.isclose(v["camp_cercle_limit_T"], b_inf_teor, rel_tol=1e-5)
    assert res.grafica is not None


def test_final_2023_p3_cilindre_azimutal_poynting():
    """Final 13-06-2023 P3: Cilindro con js(t) = a*t y flujo de Poynting."""
    res = calcular({
        "operacion": "cilindre_corrent_azimutal_faraday_poynting",
        "entrada": {
            "R": 0.05,
            "L": 1.0,
            "a": 20.0,
            "t": 3.0,
        },
    })
    assert res.ok
    v = res.valores
    # Comprobación de balance estricto: Potencia Poynting == dUm/dt
    assert math.isclose(v["potencia_entrant_Poynting_W"], v["taxa_energia_magnetica_dUm_dt_W"], rel_tol=1e-12)


def test_final_2023_p4_fil_espira_rectangular_mutua():
    """Final 13-06-2023 P4: Hilo y espira rectangular a=2cm, b=4cm, c=3cm."""
    res = calcular({
        "operacion": "fil_indefinit_espira_rectangular_forca_i_fem",
        "entrada": {
            "I1": 10.0,
            "I2": 1.0,
            "a": 0.02,
            "b": 0.04,
            "c": 0.03,
            "dI_dt_A_s": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    # M = 6.0e-9 * ln(3) ~ 6.59 nH (oficial UPC: M = 6.6 nH)
    assert math.isclose(v["inductancia_mutua_M_nH"], 6.6, rel_tol=1e-2)


def test_final_2023_p5_ona_electromagnetica_dispersio():
    """Final 13-06-2023 P5: Onda plana B = B0 * exp(-(alpha*x - beta*t)^2)."""
    res = calcular({
        "operacion": "ona_electromagnetica_propagacio_arbitraria",
        "entrada": {
            "B0": 2.0e-6,
            "omega": 1.0e8,
            "eps_r": 1.0,
            "mu_r": 1.0,
        },
    })
    assert res.ok
    v = res.valores
    # c = 1 / sqrt(mu0 * eps0) ~ 3.0e8 m/s
    assert math.isclose(v["velocitat_llum_c_m_s"], 3.0e8, rel_tol=1e-2)
    # E0 = c * B0 = 3e8 * 2e-6 = 600 V/m
    assert math.isclose(v["amplitud_E0_V_m"], 600.0, rel_tol=1e-2)


def test_final_2024_p2_condensador_dues_capes_dielectriques():
    """Final 29-05-2024 P2: Condensador con dos capas dieléctricas eps1=2, eps2=5."""
    res = calcular({
        "operacion": "condensador_multicapa_dielectrics",
        "entrada": {
            "A": 0.02,
            "d1": 0.001,
            "d2": 0.002,
            "eps_r1": 2.0,
            "eps_r2": 5.0,
            "Q": 10.0e-9,
        },
    })
    assert res.ok
    v = res.valores
    # D = Q / A = 10e-9 / 0.02 = 5.0e-7 C/m^2
    assert math.isclose(v["desplacament_D_C_m2"], 5.0e-7, rel_tol=1e-5)
    # C = eps0 * A / (d1/eps1 + d2/eps2) = 8.85e-12 * 0.02 / (0.001/2 + 0.002/5)
    # = 1.77e-13 / (0.0005 + 0.0004) = 1.77e-13 / 0.0009 ~ 1.967e-10 F
    assert math.isclose(v["capacitat_F"], 1.967e-10, rel_tol=1e-2)
    # Neutralidad de polarización
    assert math.isclose(v["sigma_b_inicial_C_m2"] + v["sigma_b_interfase_C_m2"] + v["sigma_b_final_C_m2"], 0.0, abs_tol=1e-15)
    assert res.grafica is not None


def test_final_2024_p3_tub_coaxial_poynting_joule():
    """Final 29-05-2024 P3: Tubo cilíndrico conductor exterior y vector de Poynting."""
    res = calcular({
        "operacion": "cable_coaxial_poynting_dissipacio",
        "entrada": {
            "a": 0.015,
            "b": 0.035,
            "sigma": 4.0e6,
            "I": 40.0,
            "L": 2.0,
        },
    })
    assert res.ok
    v = res.valores
    # El flujo de Poynting entrante coincide con la potencia Joule disipada
    assert math.isclose(v["potencia_poynting_entrant_W"], v["potencia_joule_dissipada_W"], rel_tol=1e-12)


def test_final_2024_p4_solenoide_espira_giratoria():
    """Final 29-05-2024 P4: Solenoide y bobina interior giratoria a omega."""
    res = calcular({
        "operacion": "solenoide_amb_espira_giratoria_acoblament",
        "entrada": {
            "R": 0.04,
            "L": 0.80,
            "N1": 800.0,
            "N2": 50.0,
            "A": 0.03 * 0.03,
            "I0": 4.0,
            "omega": 50.0,
            "alpha_deg": 45.0,
            "dI_dt_A_s": 0.0,
            "resistencia_espira_Ohm": 5.0,
        },
    })
    assert res.ok
    v = res.valores
    assert v["inductancia_mutua_maxima_H"] > 0
    assert math.isclose(v["inductancia_mutua_orientada_H"], v["inductancia_mutua_maxima_H"] * math.cos(math.radians(45.0)), rel_tol=1e-5)


def test_m_net_cap6_p1_condensador_dielectric():
    """M. Net Cap. 6 P1: C=1.0 nF, A=500 cm2, eps_r=4.0, V=6.0 V."""
    res = calcular({
        "operacion": "condensador_amb_dielectric_polaritzacio",
        "entrada": {
            "C0_pF": 250.0,
            "area_m2": 0.05,
            "kappa": 4.0,
            "V0": 6.0,
            "regimen": "bateria_connectada",
            "d_m": 0.001,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    assert math.isclose(v["carga_nC"], 6.0, rel_tol=1e-5)
    assert math.isclose(v["campo_electrico_V_m"], 3.39e3, rel_tol=1e-2)


def test_auditoria_completa_laboratorio_fisica():
    """Valida la integridad de todas las operaciones del catálogo con sus muestras canónicas."""
    from academic_core.domain.circuits.physics.muestras import audita_laboratorio_fisica

    res = audita_laboratorio_fisica()
    assert res["certifica"] is True
    assert res["total_operaciones"] >= 198
    assert res["comprobadas"] == res["total_operaciones"]
    assert res["sin_muestra"] == []
    assert res["fallos"] == []

