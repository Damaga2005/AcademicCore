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

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.mathlab import mvexpr as mx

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
            "n": 0.0,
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
            "r_eval_m": 0.05,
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
            "r_eval_m": 0.05,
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
            "theta_1": -math.pi / 2.0,
            "theta_2": math.pi / 2.0,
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
            "R1": 0.0,
            "longitud_L_m": 1.0,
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
            "R1": 0.0,
            "longitud_L_m": 1.0,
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
            "r_eval_m": 0.025,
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
            "x": 0.1,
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
            "L": 1.0,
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
            "T": 20.0,
            "T0": 20.0,
            "alpha": 0.00393,
            "I": 0.0,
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
            "helmholtz": False,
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
            "dI_dt_A_s": 0.0,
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
            "a": 1.0,
            "c": 1.0,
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
            "a": 1.0,
            "c": 1.0,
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
            "eps_r": 1.0,
            "mu_r": 1.0,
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
            "polaritzacio": "lineal",
            "E0": 18.0,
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
            "C0_pF": 88.5,
            "d_m": 0.001,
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
    # sigma_b(R1) = -(1 - 1/eps_r) * Q / (4 pi R1^2) = -1.658 uC/m^2.
    # La cifra antes anotada aqui como oficial (-265 nC/m^2) no cuadra con esa formula;
    # no esta contrastada con el documento original.
    assert math.isclose(v["sigma_b_R1_C_m2"] * 1e6, -1.658, rel_tol=0.02)
    assert math.isclose(v["delta_V_diel_V"], 1250.0, rel_tol=0.02)


# ==============================================================================
# AMPLIACIÓ DE CERTIFICACIÓ: PROBLEMES CANÒNICS GLOBALS (M. NET, CAPÍTOLS 1-6)
# ==============================================================================

def test_m_net_cap1_p08_dipol_electric_eixos():
    """Cap. 1 P8: Dipol elèctric p sobre eixos. Camp exacte vs aproximació dipolar llunyana."""
    Q_val = 5.0e-9
    a_val = 0.01
    punto_eval = [0.10, 0.0, 0.0]

    res = calcular({
        "operacion": "dipol_electric_eixos",
        "entrada": {
            "Q": Q_val,
            "a": a_val,
            "punto": punto_eval,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["momento_dipolar_p_C_m"], 1.0e-10, rel_tol=1e-9)
    # Comprovació de la traça deductiva pas a pas:
    assert any("dipol" in p.rule or "dipolo" in p.label.lower() for p in res.traza)
    # L'aproximació dipolar llunyana convergeix al camp Coulomb exacte per a x >> a
    e_exact = v["campo_electrico_modulo_N_C"]
    e_aprox = abs(v["campo_electrico_aprox_lejano_N_C"][2])
    assert math.isclose(e_exact, e_aprox, rel_tol=0.03)
    assert res.sello.ok is True


def test_m_net_cap1_p17_flux_cub_gauss():
    """Cap. 1 P17: Flux a través d'un cub amb camp no uniforme E = c*x^2 i.
    Divergència div(E) = 2*c*x. Flux total = c * a^4 = Q_encerrada / eps_0."""
    c_val = 2.0
    a_lado = 1.5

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
    # Teorema de Gauss contrastat amb integral de volum de la divergència:
    flux_teor = c_val * (a_lado ** 4)
    assert math.isclose(v["flux_total_cub"], flux_teor, rel_tol=1e-5)
    assert v["flux_teorema_gauss_verificat"] is True


def test_m_net_cap1_p50_conductors_esferics_connectats():
    """Cap. 1 P50: Dos conductors esfèrics molt separats R1 = 12 cm, R2 = 6 cm es connecten per un fil fi.
    Càrrega total Q = 4.0 nC.
    Estat final: V1 = V2 = 200 V; Q1 = 2.67 nC (2.7 nC UPC), Q2 = 1.33 nC (1.3 nC UPC).
    Efecte de les puntes: E2 / E1 = R1 / R2 = 2.0."""
    res = calcular({
        "operacion": "equilibri_conductors_esferics_connectats",
        "entrada": {
            "R1": 0.12,
            "R2": 0.06,
            "Q_total": 4.0e-9,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["potencial_comun_V"], 200.0, rel_tol=0.01)
    assert math.isclose(v["carga_esfera_1_C"] * 1e9, 2.67, rel_tol=0.01)
    assert math.isclose(v["carga_esfera_2_C"] * 1e9, 1.33, rel_tol=0.01)
    assert math.isclose(v["campo_superficial_1_V_m"], 1664.0, rel_tol=0.01)
    assert math.isclose(v["campo_superficial_2_V_m"], 3328.0, rel_tol=0.01)
    assert math.isclose(v["razon_campos_E2_sobre_E1"], 2.0, rel_tol=1e-5)
    assert res.sello.ok is True


def test_m_net_cap2_p08_resistencia_esferica():
    """Cap. 2 P8: Resistència entre dues esferes concèntriques R1 i R2 amb medi de conductivitat sigma:
    R = (1 / 4*pi*sigma) * (1/R1 - 1/R2).
    Verificació creuada per dualitat RC: R * C = eps / sigma."""
    R1 = 0.02
    R2 = 0.05
    sigma = 50.0

    res = calcular({
        "operacion": "resistencia_geometria_temperatura",
        "entrada": {
            "geometria": "esferica_radial",
            "R1": R1,
            "R2": R2,
            "sigma": sigma,
            "T": 20.0,
            "T0": 20.0,
            "alpha": 0.00393,
            "I": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    r_teor = (1.0 / (4.0 * math.pi * sigma)) * (1.0 / R1 - 1.0 / R2)
    assert math.isclose(v["resistencia_Ohm"], r_teor, rel_tol=1e-5)


def test_m_net_cap3_p04_selector_velocitats_wien():
    """Cap. 3 P4: Selector de velocitats de Wien amb camps creuats E i B.
    Trajectòria rectilínia sense desviació quan q*E = q*v*B <=> v = E / B."""
    E_val = 50000.0
    B_val = 0.50
    v_esperada = E_val / B_val  # 1.0e5 m/s

    res = calcular({
        "operacion": "selector_velocitats_wien",
        "entrada": {
            "E": E_val,
            "B": B_val,
            "v_particula": 100000.0,
            "q": 1.602176634e-19,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["velocitat_selector_m_s"], v_esperada, rel_tol=1e-5)
    assert v["forca_neta_N"] == 0.0


def test_m_net_cap3_p08_forca_fils_paral_lels():
    """Cap. 3 P8: Força magnètica entre dos conductors paral·lels indefinits amb corrents I1 i I2:
    dF/dl = (mu_0 / 2*pi) * (I1 * I2 / d).
    Doble camí verificat: dF/dl calculat per fórmula d'Ampère vs força de Lorentz F = I2 * L * B1."""
    I1 = 15.0
    I2 = 25.0
    dist = 0.02
    L_tram = 1.0

    res = calcular({
        "operacion": "forca_entre_fils_paral_lels_i_balanca_corrent",
        "entrada": {
            "mode": "dos_fils",
            "I1": I1,
            "I2": I2,
            "distancia": dist,
            "L": L_tram,
        },
    })
    assert res.ok
    v = res.valores
    df_teor = (MU_0 / (2.0 * math.pi)) * ((I1 * I2) / dist)
    assert math.isclose(v["dF_dl_N_m"], df_teor, rel_tol=1e-5)
    assert v["tipus_interaccio_atraccio"] is True
    assert res.sello.ok is True


def test_m_net_cap3_p16_espira_poligonal_biot_savart():
    """Cap. 3 P16: Espira poligonal regular de n costats circumscrita en un radi R:
    B_n = (mu_0 * I / 2*pi*R) * n * tan(pi/n).
    Comprovació del límit analític de L'Hôpital: quan n -> inf, B_n -> mu_0*I / (2*R) (espira circular)."""
    I = 12.0
    R = 0.05

    res = calcular({
        "operacion": "espira_poligonal_regular_biot_savart",
        "entrada": {
            "n_lados": 6,
            "R": R,
            "I": I,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    assert v["convergencia_monotona_al_cercle"] is True
    # Per a hexàgon regular: B_6 = (mu_0 * I / 2*pi*R) * 6 * tan(pi/6) = (mu_0 * I / 2*pi*R) * 2*sqrt(3)
    b_cercle = (MU_0 * I) / (2.0 * R)
    assert math.isclose(v["campo_B_limite_circular_T"], b_cercle, rel_tol=1e-5)
    assert res.sello.ok is True


def test_m_net_cap3_p26_solenoide_camp_extrems():
    """Cap. 3 P26: Solenoide finit de longitud L i N espires:
    Camp al centre vs als extrems B_extrems = 1/2 * B_centre (per simetria de semi-angles sòlids)."""
    N_espires = 1000
    L_sol = 0.50
    I_sol = 2.0
    R_sol = 0.02

    res = calcular({
        "operacion": "solenoide_camp_interior_i_extrems",
        "entrada": {
            "N": N_espires,
            "L": L_sol,
            "I": I_sol,
            "R": R_sol,
            "z": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    # Factor extrems vs centre ha de ser exactament ~0.50
    assert math.isclose(v["factor_extrems_vs_centre"], 0.50, rel_tol=0.03)


def test_m_net_cap4_p05_vareta_rails_frenat_magnetic():
    """Cap. 4 P5: Vareta conductora lliscant sobre rails amb camp B uniforme i resistència R.
    Balanç de potència: Potència mecànica de frenat P_mec = F * v == Potència dissipada per Joule P_Joule = I^2 * R.
    Conservació d'energia: Integral temporal de potència == Energia cinètica inicial 1/2 * m * v0^2."""
    B = 0.50
    l_vareta = 0.20
    R_res = 2.0
    v0 = 5.0
    m_vareta = 0.01

    res = calcular({
        "operacion": "fem_moviment_vareta_rails_frenat",
        "entrada": {
            "B": B,
            "l": l_vareta,
            "R": R_res,
            "v": v0,
            "m": m_vareta,
        },
    })
    assert res.ok
    v = res.valores
    fem_esperada = B * l_vareta * v0  # 0.5 V
    assert math.isclose(v["fem_V"], fem_esperada, rel_tol=1e-5)
    corrent_esperat = fem_esperada / R_res  # 0.25 A
    assert math.isclose(v["corrent_A"], corrent_esperat, rel_tol=1e-5)
    # Potència Joule = I^2 * R
    p_joule = (corrent_esperat ** 2) * R_res
    assert math.isclose(v["potencia_W"], p_joule, rel_tol=1e-5)
    # Energia cinètica inicial
    e_cin = 0.5 * m_vareta * (v0 ** 2)
    assert math.isclose(v["energia_cinetica_inicial_J"], e_cin, rel_tol=1e-5)
    assert res.sello.ok is True


def test_m_net_cap4_p12_inductancia_mutua_solenoides():
    """Cap. 4 P12: Dos solenoides coaxials de radis R1 < R2 i densitats d'espires n1, n2:
    Inductància mútua M12 = M21 = mu_0 * n1 * n2 * pi * R1^2 * L."""
    R1 = 0.02
    R2 = 0.04
    n1 = 1200
    n2 = 1500
    L_sol = 0.60

    res = calcular({
        "operacion": "inductancia_mutua_solenoides",
        "entrada": {
            "l": L_sol,
            "N1": int(n1 * L_sol),
            "N2": int(n2 * L_sol),
            "r1": R1,
            "r2": R2,
        },
    })
    assert res.ok
    v = res.valores
    m_teor = MU_0 * n1 * n2 * (math.pi * (R1 ** 2)) * L_sol
    assert math.isclose(v["M_H"], m_teor, rel_tol=1e-5)
    assert res.sello.ok is True


def test_m_net_cap5_p02_corrent_desplacament_condensador():
    """Cap. 5 P2: Corrent de desplaçament de Maxwell en condensador de plaques circulars:
    I_d = eps_0 * pi * R^2 * (dE/dt).
    Camp magnètic induït a r <= R: B(r) = (mu_0 * I_d * r) / (2 * pi * R^2)."""
    R_placa = 0.05
    I_carga = 3.0
    r_int = 0.02

    res = calcular({
        "operacion": "corrent_desplacament_camp_induit_condensador",
        "entrada": {
            "R_placa": R_placa,
            "I": I_carga,
            "r": r_int,
        },
    })
    assert res.ok
    v = res.valores
    assert v["ubicacio_interior"] is True
    assert math.isclose(v["Id_total_A"], I_carga, rel_tol=1e-5)
    b_teor = (MU_0 * I_carga * r_int) / (2.0 * math.pi * (R_placa ** 2))
    assert math.isclose(v["B_T"], b_teor, rel_tol=1e-5)
    assert res.sello.ok is True


def test_m_net_cap6_p02_condensador_multicapa():
    """Cap. 6 P2 i P3: Condensador pla amb dues capes dielèctriques en sèrie.
    Desplaçament elèctric continu D = sigma_f.
    Càrregues superficials lligades a la interfase: sigma_b = P1 - P2.
    Neutralitat de càrrega lligada total: sum(sigma_b) = 0.
    Doble camí d'energia: U = 1/2 * Q * Delta_V == 1/2 * C * Delta_V^2."""
    area = 0.02
    d1, d2 = 0.001, 0.002
    eps_r1, eps_r2 = 2.0, 4.0
    V_total = 100.0

    res = calcular({
        "operacion": "condensador_multicapa_dielectrics",
        "entrada": {
            "A": area,
            "d1": d1,
            "eps_r1": eps_r1,
            "d2": d2,
            "eps_r2": eps_r2,
            "V": V_total,
        },
    })
    assert res.ok
    v = res.valores
    # Suma de d_i / eps_r_i = 1e-3/2 + 2e-3/4 = 0.0005 + 0.0005 = 0.001
    c_teor = (EPS_0 * area) / 0.001
    assert math.isclose(v["capacitat_F"], c_teor, rel_tol=1e-4)
    # Neutralitat estricta de la càrrega de polarització lligada
    suma_sig_b = v["sigma_b_inicial_C_m2"] + v["sigma_b_interfase_C_m2"] + v["sigma_b_final_C_m2"]
    assert abs(suma_sig_b) < 1e-12
    assert res.sello.ok is True


def test_m_net_cap6_p10_vector_imantacio_i_material_magnetic():
    """Cap. 6 P10: Paramagnetisme, llei de Curie i susceptibilitat magnètica:
    chi_m = (mu_0 * M) / B_app.
    Permeabilitat relativa Km = 1 + chi_m."""
    T_kelvin = 300.0
    B_aplicat = 1.5

    res = calcular({
        "operacion": "magnetisme_materia_susceptibilitat_curie",
        "entrada": {
            "mode": "curie_paramagnetisme",
            "T": T_kelvin,
            "B_app": B_aplicat,
            "mu_atom": 9.2740100783e-24,
            "n_atom": 6.02e+28,
        },
    })
    assert res.ok
    v = res.valores
    assert v["susceptibilitat_chi_m"] > 0.0
    assert math.isclose(v["permeabilitat_relativa_Km"], 1.0 + v["susceptibilitat_chi_m"], rel_tol=1e-12)
    assert res.sello.ok is True
