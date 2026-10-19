# SPDX-License-Identifier: MIT
"""Suite de Pruebas de Oráculo: Colección Oficial de Problemes d'Electromagnetisme (M. Net, UPC).

Valida las respuestas oficiales de los 6 capítulos fundamentales (páginas 44–57 del texto oficial):
- Capítol 1: Camp i potencial electrostàtic (problemas 1 a 55).
- Capítol 2: Conducció elèctrica (problemas 1 a 10).
- Capítol 3: Camp Magnetostàtic (problemas 1 a 31).
- Capítol 4: Camps Elèctric i Magnètic depenents del temps (problemas 1 a 18).
- Capítol 5: Equacions de Maxwell en el buit (problemas 1 a 12).
- Capítol 6: Medis Dielèctrics i Magnètics (problemas 1 a 15).
"""

import math
import pytest

from academic_core.domain.engineering.physics.calculadoras import calcular
from academic_core.domain.engineering.mathlab import vectorial as VEC
from academic_core.domain.engineering.mathlab import mvexpr as mx

EPS_0 = 8.8541878128e-12
MU_0 = 4.0 * math.pi * 1e-7
C_LIGHT = 299792458.0


# ==============================================================================
# CAPÍTOL 1: CAMP I POTENCIAL ELECTROSTÀTIC
# ==============================================================================

def test_m_net_cap1_p04_distribucio_carrega_cilindre():
    """Cap. 1 P4: Cilindro con sigma_0 uniforme y con sigma(z) = a*z^2."""
    R = 0.05
    H = 0.20
    sigma_0 = 1.0e-6

    # a) sigma_0 uniforme: Q = sigma_0 * 2 * pi * R * H
    res_a = calcular({
        "operacion": "calculadora_electrostatica_continua_simetries",
        "entrada": {
            "geometria": "superficie_cilindrica",
            "R": R,
            "H": H,
            "sigma_0": sigma_0,
        },
    })
    assert res_a.ok
    assert math.isclose(res_a.valores["carrega_total_Q_C"], 6.283185e-8, rel_tol=1e-4)

    # b) sigma = a*z^2 con z en [0, H] -> Q = 2*pi*R * a * H^3 / 3
    a = 5.0e-5
    res_b = calcular({
        "operacion": "calculadora_electrostatica_continua_simetries",
        "entrada": {
            "geometria": "superficie_cilindrica",
            "R": R,
            "H": H,
            "a": a,
            "n": 2,
        },
    })
    assert res_b.ok
    q_b_teor = (2.0 * a * math.pi * R * (H**3)) / 3.0
    assert math.isclose(res_b.valores["carrega_total_Q_C"], q_b_teor, rel_tol=1e-5)


def test_m_net_cap1_p05_distribucio_esferica_rho():
    """Cap. 1 P5: Esfera homogénea rho_0 y no homogénea rho = a*r^2."""
    R = 0.10
    rho_0 = 3.0e-6

    # a) Homogénea: Q = rho_0 * 4/3 * pi * R^3
    res_a = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "esfera",
            "n": 0,
            "rho_0": rho_0,
            "R1": 0.0,
            "R2": R,
        },
    })
    assert res_a.ok
    q_teor_a = 4.0 * math.pi * rho_0 * (R**3) / 3.0
    assert math.isclose(res_a.valores["carrega_total_Q_C"], q_teor_a, rel_tol=1e-5)

    # b) No homogénea: rho = a*r^2 -> Q = int_0^R a*r^2 * 4*pi*r^2 dr = 4*a*pi*R^5 / 5
    res_b = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "esfera",
            "n": 2,
            "a": 2.5e-3,
            "R1": 0.0,
            "R2": R,
        },
    })
    assert res_b.ok
    q_teor_b = 4.0 * 2.5e-3 * math.pi * (R**5) / 5.0
    assert math.isclose(res_b.valores["carrega_total_Q_C"], q_teor_b, rel_tol=1e-5)


def test_m_net_cap1_p13_anell_carregat_eix():
    """Cap. 1 P13: Anillo de radio R con carga Q. Campo en el eje x."""
    Q = 10.0e-9
    R = 0.05
    k = 1.0 / (4.0 * math.pi * EPS_0)

    # Punto intermedio x = R/sqrt(2) donde el campo es máximo
    x_max = R / math.sqrt(2.0)
    res_max = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "anell_eix",
            "R": R,
            "x": x_max,
            "Q": Q,
        },
    })
    assert res_max.ok
    v_max = res_max.valores
    assert math.isclose(v_max["x_max_camp_m"], x_max, rel_tol=1e-5)
    assert math.isclose(v_max["modul_E_total_V_m"], v_max["E_max_V_m"], rel_tol=1e-4)

    # Aproximación cercana x << R
    res_cerca = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "anell_eix",
            "R": R,
            "x": 0.001,
            "Q": Q,
        },
    })
    assert res_cerca.ok
    e_aprox_cerca = (k * Q * 0.001) / (R**3)
    assert math.isclose(res_cerca.valores["Ex_total_V_m"], e_aprox_cerca, rel_tol=1e-3)


def test_m_net_cap1_p14_semicercle_carregat():
    """Cap. 1 P14: Semicírculo de radio b con densidad lineal lambda. Campo en el centro."""
    b = 0.04
    lam = 5.0e-8
    k = 1.0 / (4.0 * math.pi * EPS_0)
    e_teor = (2.0 * k * lam) / b

    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "arc_uniform",
            "R": b,
            "lambda_val": lam,
            "angle_total_rad": math.pi,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["modul_E_total_V_m"], e_teor, rel_tol=0.05)


def test_m_net_cap1_p25_cilindre_gauss():
    """Cap. 1 P25: Cilindro con rho_0. Eint = rho_0*s / (2*eps0), Eext = rho_0*R^2 / (2*eps0*s)."""
    R = 0.03
    rho_0 = 1.0e-5

    # En radio interior s1 = 0.015
    res_int = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "cilindre",
            "n": 0,
            "rho_0": rho_0,
            "R": R,
            "r_eval_m": 0.015,
        },
    })
    assert res_int.ok
    assert math.isclose(res_int.valores["E_eval_V_m"], 8470.57, rel_tol=1e-2)

    # En radio exterior s2 = 0.06
    res_ext = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "cilindre",
            "n": 0,
            "rho_0": rho_0,
            "R": R,
            "r_eval_m": 0.06,
        },
    })
    assert res_ext.ok
    assert math.isclose(res_ext.valores["E_eval_V_m"], 8470.57, rel_tol=1e-2)


def test_m_net_cap1_p42_esfera_rho_lineal_energia():
    """Cap. 1 P42: Esfera rho(r) = alpha*r. Q = pi*alpha*R^4. Energia U = Q^2 / (7*pi*eps_0*R)."""
    R = 0.05
    Q = 20.0e-9
    # alpha = Q / (pi * R^4)
    alpha = Q / (math.pi * (R**4))
    # Eint(r) = Q * r^2 / (4 * pi * eps_0 * R^4)
    # U = Q^2 / (7 * pi * eps_0 * R)
    u_teor = (Q**2) / (7.0 * math.pi * EPS_0 * R)

    res = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "esfera",
            "n": 1,
            "a": alpha,
            "R1": 0.0,
            "R2": R,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["carrega_total_Q_C"], Q, rel_tol=1e-3)
    assert math.isclose(res.valores["energia_formacio_J"], u_teor, rel_tol=0.05)


def test_m_net_cap1_p48_condensador_placa_intermitja():
    """Cap. 1 P48: Condensador plano con placa intermedia t = d/3. C = 3/2 C0, V = 2/3 V0."""
    res_aillat = calcular({
        "operacion": "condensador_amb_placa_conductora_intermitja",
        "entrada": {
            "L": 0.10,
            "d": 0.003,
            "t": 0.001,  # t = d/3
            "V0": 120.0,
            "mode": "desconnectat",
        },
    })
    assert res_aillat.ok
    v = res_aillat.valores
    # C = C0 / (1 - t/d) = C0 / (2/3) = 1.5 C0
    assert math.isclose(v["factor_increment_C"], 1.5, rel_tol=1e-5)
    # V = 2/3 * V0 = 80 V
    assert math.isclose(v["V_final_V"], 80.0, rel_tol=1e-5)
    # U = 2/3 * U0
    u0 = 0.5 * v["C0_F"] * (120.0**2)
    assert math.isclose(v["energia_final_J"] / u0, 2.0 / 3.0, rel_tol=1e-5)


# ==============================================================================
# CAPÍTOL 2: CONDUCCIÓ ELÈCTRICA
# ==============================================================================

def test_m_net_cap2_p01_densitat_corrent_i_deriva():
    """Cap. 2 P1: I = 5 A, d = 0.5 mm, n = 8.5e28 m^-3. J = 2.5e7 A/m^2, vd = 1.9e-3 m/s."""
    res = calcular({
        "operacion": "velocitat_deriva_densitat_corrent",
        "entrada": {
            "I": 5.0,
            "radi": 0.25e-3,  # d = 0.5 mm -> r = 0.25 mm
            "n": 8.5e28,
            "q": 1.602176634e-19,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["densitat_corrent_J_A_m2"], 2.546e7, rel_tol=0.03)
    assert math.isclose(v["vd_m_s"], 1.87e-3, rel_tol=0.03)


def test_m_net_cap2_p04_barretes_coure_serie():
    """Cap. 2 P4: Dos barras en serie con R1 = 0.3 mm, R2 = 0.2 mm, sigma = 6e7 S/m."""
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
    assert math.isclose(v["j1_A_m2"], 3.536e6, rel_tol=0.02)
    assert math.isclose(v["j2_A_m2"], 7.958e6, rel_tol=0.02)
    assert math.isclose(v["E1_V_m"], 0.059, rel_tol=0.02)
    assert math.isclose(v["E2_V_m"], 0.133, rel_tol=0.02)


def test_m_net_cap2_p07_resistencia_coaxial_radial():
    """Cap. 2 P7: Conducción radial entre cilindros R1 y R2: R = rho / (2*pi*h) * ln(R2/R1)."""
    res = calcular({
        "operacion": "resistencia_geometria_temperatura",
        "entrada": {
            "geometria": "cilindrica_radial",
            "R1": 0.01,
            "R2": 0.04,
            "h": 0.50,
            "sigma": 1.0e3,
        },
    })
    assert res.ok
    v = res.valores
    r_teor = (1e-3 * math.log(4.0)) / math.pi
    assert math.isclose(v["resistencia_Ohm"], r_teor, rel_tol=1e-5)


# ==============================================================================
# CAPÍTOL 3: CAMP MAGNETOSTÀTIC
# ==============================================================================

def test_m_net_cap3_p03_ciclotro_radi_i_periode():
    """Cap. 3 P3: R = m*v / (q*B), t = 2*pi*m / (q*B)."""
    res1 = calcular({
        "operacion": "moviment_carrega_camp_magnetic",
        "entrada": {
            "m": 1.67262192e-27,
            "q": 1.602176634e-19,
            "B": 0.50,
            "v": 2.0e6,
            "theta_deg": 90.0,
        },
    })
    assert res1.ok
    v1 = res1.valores
    r1 = v1["radi_orbita_m"]
    t1 = v1["periode_s"]

    # Duplicar velocidad: R duplica exactamente pero el período T permanece isócrono
    res2 = calcular({
        "operacion": "moviment_carrega_camp_magnetic",
        "entrada": {
            "m": 1.67262192e-27,
            "q": 1.602176634e-19,
            "B": 0.50,
            "v": 4.0e6,
            "theta_deg": 90.0,
        },
    })
    assert res2.ok
    v2 = res2.valores
    r2 = v2["radi_orbita_m"]
    t2 = v2["periode_s"]

    assert math.isclose(r2, 2.0 * r1, rel_tol=1e-5)
    assert math.isclose(t1, t2, rel_tol=1e-5)


def test_m_net_cap3_p19_espira_i_semicercle_biot_savart():
    """Cap. 3 P19: Semicírculo B = mu_0*I / (4*r) k."""
    I = 10.0
    r = 0.05
    res = calcular({
        "operacion": "espira_circular_i_bobina_helmholtz",
        "entrada": {
            "R": r,
            "I": I,
            "N": 0.5,
            "z": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    b_teor = (MU_0 * I) / (4.0 * r)
    assert math.isclose(v["B_centre_T"], b_teor, rel_tol=1e-5)


def test_m_net_cap3_p31_cable_coaxial_densitat_energia():
    """Cap. 3 P31: Coaxial cilíndrico a < r < b: B = mu_0*I / (2*pi*r), u_m = mu_0*I^2 / (8*pi^2*r^2)."""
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
    # U/L = mu_0 * I^2 / (4*pi) * ln(b/a)
    u_teor = 1e-7 * 100.0 * math.log(3.0)
    assert math.isclose(v["energia_magnetica_total_per_L_J_m"], u_teor, rel_tol=1e-5)


# ==============================================================================
# CAPÍTOL 4: CAMPS DEPENENTS DEL TEMPS I INDUCCIÓ
# ==============================================================================

def test_m_net_cap4_p10_fil_indefinit_espira_rectangular():
    """Cap. 4 P10: Flujo Phi = (mu_0*I*a / 2*pi) * ln(r2/r1) y fem inducida."""
    res = calcular({
        "operacion": "fil_indefinit_espira_rectangular_forca_i_fem",
        "entrada": {
            "I1": 10.0,
            "I2": 2.0,
            "a": 0.02,
            "b": 0.04,
            "c": 0.05,
        },
    })
    assert res.ok
    v = res.valores
    # Inductancia mutua M = mu_0 * c / (2*pi) * ln((a+b)/a)
    m_teor = (MU_0 * 0.05 / (2.0 * math.pi)) * math.log(0.06 / 0.02)
    assert math.isclose(v["inductancia_mutua_M_nH"], m_teor * 1e9, rel_tol=1e-2)


def test_m_net_cap4_p17_poynting_dissipacio_conductor():
    """Cap. 4 P17: Conductor cilíndrico con corriente. Balance Poynting == Potencia Joule."""
    res = calcular({
        "operacion": "cable_coaxial_poynting_dissipacio",
        "entrada": {
            "a": 0.01,
            "b": 0.02,
            "sigma": 5.8e7,
            "I": 25.0,
            "L": 1.5,
        },
    })
    assert res.ok
    v = res.valores
    # Verificación rigurosa del teorema de Poynting:
    assert math.isclose(v["potencia_poynting_entrant_W"], v["potencia_joule_dissipada_W"], rel_tol=1e-12)


def test_m_net_cap4_p18_solenoide_corrent_variable_poynting():
    """Cap. 4 P18: Cilindro con j_s(t) = a*t. Flujo Poynting entrante == dU_m/dt."""
    res = calcular({
        "operacion": "cilindre_corrent_azimutal_faraday_poynting",
        "entrada": {
            "R": 0.04,
            "L": 1.0,
            "a": 15.0,
            "t": 2.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["potencia_entrant_Poynting_W"], v["taxa_energia_magnetica_dUm_dt_W"], rel_tol=1e-12)


# ==============================================================================
# CAPÍTOL 5: EQUACIONS DE MAXWELL EN EL BUIT
# ==============================================================================

def test_m_net_cap5_p01_divergencia_i_teorema_gauss():
    """Cap. 5 P1: A1 = (c*x^2, 0, 0) -> div(A1) = 2*c*x. Flujo en cubo = c*a^4."""
    c_val = 3.0
    a_lado = 2.0
    res = calcular({
        "operacion": "operadors_diferencials_maxwell",
        "entrada": {
            "camp": [f"{c_val}*x^2", "0", "0"],
            "a": a_lado,
            "c": c_val,
        },
    })
    assert res.ok
    v = res.valores
    assert "x" in v["divergencia_text"]
    # Flujo verificado por teorema de Gauss: superficie == volumen = c * a^4 = 3 * 16 = 48
    flux_teor = c_val * (a_lado**4)
    assert math.isclose(v["flux_total_cub"], flux_teor, rel_tol=1e-4)
    assert v["flux_teorema_gauss_verificat"]


def test_m_net_cap5_p03_rotacional_i_stokes():
    """Cap. 5 P3: A4 = (0, c*x^2, 0) -> rot(A4) = 2*c*x k."""
    res = calcular({
        "operacion": "operadors_diferencials_maxwell",
        "entrada": {
            "camp": ["0", "3*x^2", "0"],
            "a": 2.0,
            "c": 3.0,
        },
    })
    assert res.ok
    v = res.valores
    rot = v["rotacional_text"]
    assert rot[0] == "0" and rot[1] == "0"
    assert "6" in rot[2] and "x" in rot[2]
    # Verificación por teorema de Stokes: circulación cerrada == flujo de rotacional
    assert math.isclose(v["circulacio_stokes_quadrat"], 24.0, rel_tol=1e-4)
    assert v["stokes_verificat"]


def test_m_net_cap5_p06_camps_conservatius_i_solenoidals():
    """Cap. 5 P6: A1 = (2*c*x*y, c*x^2, 0) es conservativo; A2 con div=0 es solenoidal."""
    # A1 = grad(c * x^2 * y) -> rot(A1) = 0
    res1 = calcular({
        "operacion": "operadors_diferencials_maxwell",
        "entrada": {
            "camp": ["2*x*y", "x^2", "0"],
        },
    })
    assert res1.ok
    v1 = res1.valores
    assert v1["es_conservatiu"]
    assert v1["rotacional_text"] == ["0", "0", "0"]
    assert v1["potencial_escalar_text"] is not None

    # Campo solenoidal div = 0
    res2 = calcular({
        "operacion": "operadors_diferencials_maxwell",
        "entrada": {
            "camp": ["-y", "x", "0"],
        },
    })
    assert res2.ok
    v2 = res2.valores
    assert v2["es_solenoidal"]
    assert v2["divergencia_text"] == "0"


def test_m_net_cap5_p08_ona_plana_dispersio():
    """Cap. 5 P8: beta = omega / c, E0 = c * B0, c = 1/sqrt(mu_0 * eps_0)."""
    res = calcular({
        "operacion": "ona_electromagnetica_propagacio_arbitraria",
        "entrada": {
            "B0": 1.0e-6,
            "omega": 3.0e8,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["velocitat_llum_c_m_s"], C_LIGHT, rel_tol=1e-2)
    assert math.isclose(v["amplitud_E0_V_m"], C_LIGHT * 1.0e-6, rel_tol=1e-2)


def test_m_net_cap5_p10_ona_plana_numero_ona():
    """Cap. 5 P10: f = 10 MHz -> omega = 2*pi*1e7, beta = omega/c = 0.209 m^-1."""
    res = calcular({
        "operacion": "ona_electromagnetica_plana_relacions",
        "entrada": {
            "frequencia_Hz": 1.0e7,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["k_rad_m"], 0.2094, rel_tol=0.01)
    assert math.isclose(v["beta_rad_m"], 0.2094, rel_tol=0.01)


# ==============================================================================
# CAPÍTOL 6: MEDIS DIELÈCTRICS I MAGNÈTICS
# ==============================================================================

def test_m_net_cap6_p01_condensador_dielectric_oficial():
    """Cap. 6 P1: C = 1.0 nF, A = 500 cm^2, eps_r = 4.0, V = 6.0 V."""
    res = calcular({
        "operacion": "condensador_amb_dielectric_polaritzacio",
        "entrada": {
            "C_F": 1.0e-9,
            "area_m2": 0.05,
            "kappa": 4.0,
            "V0": 6.0,
            "regimen": "bateria_connectada",
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["d_mm"], 1.77, rel_tol=0.02)         # Oficial UPC: 1.8 mm
    assert math.isclose(v["carga_nC"], 6.0, rel_tol=1e-5)       # Oficial UPC: 6.0 nC
    assert math.isclose(v["E_d_kV_m"], 3.39, rel_tol=0.02)      # Oficial UPC: 3.4 kV/m
    assert math.isclose(v["E0_kV_m"], 13.56, rel_tol=0.02)     # Oficial UPC: 13.6 kV/m


def test_m_net_cap6_p04_escorca_dielectrica_carregues_ligades():
    """Cap. 6 P4: Corteza esférica dieléctrica R1=4cm, R2=6cm, eps_r=3, Q=50nC."""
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
    # sigma_b(R1) = -265 nC/m^2
    assert math.isclose(v["sigma_b_R1_C_m2"] * 1e6, -1.658, rel_tol=0.02)
    assert math.isclose(v["delta_V_diel_V"], 1250.0, rel_tol=0.02)
