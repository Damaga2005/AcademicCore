"""Tests unitarios para la Fase PH-3 (Electromagnetismo Extendido) del Laboratorio de Física.

Basado en Tipler & Mosca, Volumen 2:
- Capítol 25: Corrent continu, resistència, lleis de Kirchhoff i circuits RC.
- Capítol 26: Camp magnètic, força de Lorentz, selector de velocitats, Thomson, espectròmetre, ciclotró i efecte Hall.
- Capítol 27: Fonts de camp magnètic, Biot-Savart, espira/Helmholtz, Ampère, solenoide i magnetisme a la matèria.
- Capítol 28: Inducció magnètica, llei de Faraday, FEM de moviment, generador CA, autoinducció, inductància mútua i circuits RL.
- Capítol 30: Equacions de Maxwell, corrent de desplaçament, ones EM en el buit, vector de Poynting i pressió de radiació.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.calculadoras import calcular


# ==============================================================================
# Capítol 25: Corrent Continu i Circuits Elèctrics
# ==============================================================================

def test_velocitat_deriva_densitat_corrent():
    """Verifica velocidad de deriva y transporte microscópico (Tipler Exemple 25.1)."""
    res = calcular({
        "operacion": "velocitat_deriva_densitat_corrent",
        "entrada": {
            "I": 1.0,
            "radi": 0.815e-3,
            "n": 8.47e28,
            "L": 1.0,
            "q": 1.602176634e-19,
        },
    })
    assert res.ok
    v = res.valores
    # vd ~ 3.5e-5 m/s = 0.035 mm/s
    assert math.isclose(v["vd_m_s"], 3.535e-5, rel_tol=1e-2)
    assert v["vd_mm_s"] > 0.03
    assert v["carrega_per_metre_C_m"] > 2.0e4


def test_resistencia_geometria_temperatura():
    """Verifica resistencia geométrica y efecto de temperatura (Tipler Exemples 25.3, 25.4)."""
    res = calcular({
        "operacion": "resistencia_geometria_temperatura",
        "entrada": {
            "L": 1.0,
            "area": 2.08e-6,
            "rho0": 1.7e-8,
            "alpha": 3.93e-3,
            "T": 40.0,
            "T0": 20.0,
            "I": 1.3,
            "geometria": "fil_longitudinal",
        },
    })
    assert res.ok
    v = res.valores
    # R/L ~ 8.2e-3 Ohm/m a 20°C, a 40°C debe aumentar
    assert v["resistencia_Ohm"] > 8.0e-3
    assert v["camp_electric_V_m"] > 0.010


def test_balanc_potencia_fem_bateria():
    """Verifica circuito con batería real y resistencia interna (Tipler Exemple 25.6)."""
    res = calcular({
        "operacion": "balanc_potencia_fem_bateria",
        "entrada": {
            "fem": 6.0,
            "r_int": 1.0,
            "R_carrega": 11.0,
            "capacitat_Ah": 150.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["corrent_A"], 0.50, rel_tol=1e-3)
    assert math.isclose(v["voltatge_borns_V"], 5.50, rel_tol=1e-3)
    assert math.isclose(v["potencia_quimica_W"], 3.00, rel_tol=1e-3)
    assert math.isclose(v["potencia_carrega_W"], 2.75, rel_tol=1e-3)
    assert math.isclose(v["potencia_interna_W"], 0.25, rel_tol=1e-3)
    assert math.isclose(v["energia_emmagatzemada_MJ"], 3.24, rel_tol=1e-3)


def test_maxima_transferencia_potencia():
    """Verifica teorema de máxima transferencia de potencia (Tipler Exemple 25.7)."""
    res = calcular({
        "operacion": "maxima_transferencia_potencia",
        "entrada": {
            "fem": 12.0,
            "r_int": 2.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["R_optima_Ohm"], 2.0, rel_tol=1e-5)
    # P_max = fem^2 / (4 * r) = 144 / 8 = 18 W
    assert math.isclose(v["potencia_maxima_W"], 18.0, rel_tol=1e-5)
    assert math.isclose(v["rendiment_a_Pmax_percentatge"], 50.0, rel_tol=1e-5)


def test_associacio_resistencies_xarxes():
    """Verifica asociaciones en serie, paralelo, divisores y escala infinita (Tipler §25.4)."""
    # Paralelo 4 y 6 Ohm => 2.4 Ohm (Tipler Exemple 25.9)
    res_par = calcular({
        "operacion": "associacio_resistencies_xarxes",
        "entrada": {
            "mode": "paral_lel",
            "resistencies": [4.0, 6.0],
            "V": 12.0,
        },
    })
    assert res_par.ok
    assert math.isclose(res_par.valores["Req_Ohm"], 2.4, rel_tol=1e-4)
    assert math.isclose(res_par.valores["corrent_total_A"], 5.0, rel_tol=1e-4)

    # Escala infinita con R1 = R2 = 10 Ohm => Req = 10 * (1 + sqrt(5))/2 = 16.1803 Ohm
    res_esc = calcular({
        "operacion": "associacio_resistencies_xarxes",
        "entrada": {
            "mode": "escala_infinita",
            "R1": 10.0,
            "R2": 10.0,
        },
    })
    assert res_esc.ok
    req_esperat = 10.0 * (1.0 + math.sqrt(5.0)) / 2.0
    assert math.isclose(res_esc.valores["Req_Ohm"], req_esperat, rel_tol=1e-4)


def test_lleis_kirchhoff_malles_nusos():
    """Verifica resolución de red de múltiples mallas con KCL y KVL (Tipler Exemple 25.16)."""
    # Tipler Fig 25.32: Rama 1 (12 V, 3 Ohm), Rama 2 (0 V, 4 Ohm), Rama 3 (-5 V, 2 Ohm)
    res = calcular({
        "operacion": "lleis_kirchhoff_malles_nusos",
        "entrada": {
            "E1": 12.0,
            "R1": 3.0,
            "E2": 0.0,
            "R2": 4.0,
            "E3": 5.0,
            "R3": 2.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["V_nodo_superior_V"], 1.5 * 4.0, rel_tol=1e-2)  # Vb = 6.0 V
    assert math.isclose(v["I1_A"], 2.0, rel_tol=1e-2)
    assert math.isclose(v["I2_A"], -1.5, rel_tol=1e-2)  # 1.5 A hacia abajo
    assert math.isclose(v["I3_A"], -0.5, rel_tol=1e-2)  # 0.5 A hacia derecha


def test_transitori_circuit_rc_carrega_descarrega():
    """Verifica transitorio RC y conservación energética 50%-50% (Tipler Exemple 25.19)."""
    res = calcular({
        "operacion": "transitori_circuit_rc_carrega_descarrega",
        "entrada": {
            "mode": "carrega",
            "R": 100.0,
            "C": 2.0e-6,
            "fem": 6.0,
            "t": 0.00046,
        },
    })
    assert res.ok
    v = res.valores
    tau = 100.0 * 2.0e-6  # 0.20 ms
    assert math.isclose(v["tau_s"], tau, rel_tol=1e-5)
    # Al cabo de 0.46 ms (~2.3 tau), Q(t) ~ 90% de Qf = 12 uC
    q_final = 2.0e-6 * 6.0
    assert math.isclose(v["Q_t_C"], 0.90 * q_final, rel_tol=1e-2)
    # Teorema de conservación 50%-50%:
    assert math.isclose(v["energia_final_condensador_J"], v["energia_dissipada_final_resistencia_J"], rel_tol=1e-5)
    assert math.isclose(v["treball_total_bateria_J"], 2.0 * v["energia_final_condensador_J"], rel_tol=1e-5)


def test_adaptacio_galvanometre_amperimetre_voltimetre():
    """Verifica diseño de instrumentos de medida con galvanómetro (Tipler §25.5)."""
    # Amperímetro: Rg = 50 Ohm, Ifs = 50 uA, rango 100 mA
    res_a = calcular({
        "operacion": "adaptacio_galvanometre_amperimetre_voltimetre",
        "entrada": {
            "Rg": 50.0,
            "Ifs": 50.0e-6,
            "tipus": "amperimetre",
            "escala_max": 0.10,
        },
    })
    assert res_a.ok
    # Rp = 50 * 50e-6 / (0.10 - 50e-6) ~ 0.025 Ohm
    assert math.isclose(res_a.valores["R_shunt_Ohm"], 0.02501, rel_tol=1e-2)

    # Voltímetro: rango 10 V
    res_v = calcular({
        "operacion": "adaptacio_galvanometre_amperimetre_voltimetre",
        "entrada": {
            "Rg": 50.0,
            "Ifs": 50.0e-6,
            "tipus": "voltimetre",
            "escala_max": 10.0,
        },
    })
    assert res_v.ok
    # Rs ~ (10 - 0.0025) / 50e-6 ~ 199950 Ohm
    assert res_v.valores["R_serie_Ohm"] > 1.99e5
    assert math.isclose(res_v.valores["sensibilitat_Ohm_per_V"], 20000.0, rel_tol=1e-4)


# ==============================================================================
# Capítol 26: Camp Magnètic i Força de Lorentz
# ==============================================================================

def test_forca_lorentz_particula_i_fil():
    """Verifica fuerza de Lorentz vectorial y producto vectorial ortogonal (Tipler Exemples 26.1, 26.2)."""
    res = calcular({
        "operacion": "forca_lorentz_particula_i_fil",
        "entrada": {
            "mode": "particula",
            "q": 1.602176634e-19,
            "v_vec": [0.0, 1.0e7, 0.0],
            "B_vec": [0.0, 0.04 * math.cos(math.radians(70.0)), -0.04 * math.sin(math.radians(70.0))],
        },
    })
    assert res.ok
    v = res.valores
    assert abs(v["potencia_mecanica_W"]) < 1e-10  # Trabajo estrictamente nulo
    assert v["F_modul_N"] > 0.0


def test_moviment_carrega_camp_magnetic():
    """Verifica radio de ciclotrón y período independiente de velocidad (Tipler Exemple 26.4)."""
    res = calcular({
        "operacion": "moviment_carrega_camp_magnetic",
        "entrada": {
            "m": 1.67e-27,
            "q": 1.60e-19,
            "B": 0.40,
            "v": 8.05e6,
            "theta_deg": 90.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["radi_orbita_m"], 0.210, rel_tol=1e-2)
    assert math.isclose(v["periode_s"], 1.64e-7, rel_tol=1e-2)


def test_selector_velocitats_wien():
    """Verifica selector de velocidades con campos cruzados v = E / B (Tipler §26.2)."""
    res = calcular({
        "operacion": "selector_velocitats_wien",
        "entrada": {
            "E": 2.0e5,
            "B": 0.30,
            "v_particula": 666666.6666666667,
            "q": 1.602176634e-19,
        },
    })
    assert res.ok
    v_sel = 2.0e5 / 0.30  # 6.67e5 m/s
    assert math.isclose(res.valores["velocitat_selector_m_s"], v_sel, rel_tol=1e-4)


def test_experiment_thomson_relacio_qm():
    """Verifica deflexión en experimento de Thomson para q/m del electrón (Tipler Exemple 26.5)."""
    res = calcular({
        "operacion": "experiment_thomson_relacio_qm",
        "entrada": {
            "E": 3000.0,
            "B": 1.4e-4,
            "x1": 0.04,
            "x2": 0.30,
            "q": -1.602176634e-19,
            "m": 9.1093837015e-31,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["v0_m_s"], 2.14e7, rel_tol=1e-2)
    assert math.isclose(v["delta_y_total_mm"], 14.7, rel_tol=1e-1)


def test_espectrometre_masses_separacio_isotops():
    """Verifica resolución de isótopos 58Ni y 60Ni en espectrómetro (Tipler Exemple 26.6)."""
    res = calcular({
        "operacion": "espectrometre_masses_separacio_isotops",
        "entrada": {
            "Delta_V": 3000.0,
            "B": 0.12,
            "q": 1.60e-19,
            "m1": 9.62e-26,
            "m2": 9.62e-26 * (60.0 / 58.0),
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["r1_m"], 0.501, rel_tol=1e-2)
    # Separación diametral ~ 18 mm (2 * 9 mm)
    assert math.isclose(v["separacio_impacte_detector_mm"], 18.0, rel_tol=1e-1)


def test_ciclotro_energia_i_frequencia():
    """Verifica frecuencia de resonancia y energía cinética máxima en ciclotrón (Tipler Exemple 26.7)."""
    res = calcular({
        "operacion": "ciclotro_energia_i_frequencia",
        "entrada": {
            "m": 1.67e-27,
            "q": 1.60e-19,
            "B": 0.15,
            "R": 0.50,
            "Delta_V_gap": 50000.0,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["frequencia_MHz"], 2.29, rel_tol=1e-2)
    assert math.isclose(v["K_max_MeV"], 0.271, rel_tol=1e-2)


def test_moment_dipolar_magnetic_i_efecte_hall():
    """Verifica par dipolar y medición de efecto Hall clásico (Tipler Exemples 26.8, 26.12)."""
    # Dipolo
    res_dip = calcular({
        "operacion": "moment_dipolar_magnetic_i_efecte_hall",
        "entrada": {
            "mode": "dipol_espira",
            "N": 10.0,
            "I": 3.0,
            "radi": 0.02,
            "B": 0.80,
            "theta_deg": 30.0,
        },
    })
    assert res_dip.ok
    assert math.isclose(res_dip.valores["parell_torsio_tau_N_m"], 1.51e-2, rel_tol=1e-2)

    # Hall
    res_hall = calcular({
        "operacion": "moment_dipolar_magnetic_i_efecte_hall",
        "entrada": {
            "mode": "efecte_hall",
            "gruix_t": 0.001,
            "amplada_w": 0.015,
            "I": 2.5,
            "B": 1.25,
            "n": 5.85e28,
            "q": 1.602176634e-19,
        },
    })
    assert res_hall.ok
    assert math.isclose(res_hall.valores["voltatge_Hall_uV"], 0.334, rel_tol=1e-2)


# ==============================================================================
# Capítol 27: Fonts del Camp Magnètic i Llei d'Ampère
# ==============================================================================

def test_biot_savart_carrega_i_element_corrent():
    """Verifica ley de Biot-Savart para elemento de corriente y carga (Tipler §27.2)."""
    res = calcular({
        "operacion": "biot_savart_carrega_i_element_corrent",
        "entrada": {
            "mode": "element_corrent",
            "I": 2.0,
            "dl_vec": [0.0, 0.0, 0.002],
            "r_vec": [3.0, 0.0, 0.0],
        },
    })
    assert res.ok
    assert res.valores["dB_modul_T"] > 0.0


def test_espira_circular_i_bobina_helmholtz():
    """Verifica campo en el eje de espira y configuración de Helmholtz (Tipler Exemple 27.2)."""
    res_espira = calcular({
        "operacion": "espira_circular_i_bobina_helmholtz",
        "entrada": {
            "R": 0.05,
            "I": 4.0,
            "N": 12.0,
            "z": 0.0,
            "helmholtz": False,
        },
    })
    assert res_espira.ok
    # B(0) = mu0 * 12 * 4 / (2 * 0.05) ~ 6.03e-4 T
    assert math.isclose(res_espira.valores["B_centre_T"], 6.03e-4, rel_tol=1e-2)

    res_helm = calcular({
        "operacion": "espira_circular_i_bobina_helmholtz",
        "entrada": {
            "R": 0.05,
            "I": 4.0,
            "N": 12.0,
            "z": 0.0,
            "helmholtz": True,
        },
    })
    assert res_helm.ok
    factor_esperat = (4.0 / 5.0)**1.5
    assert math.isclose(res_helm.valores["factor_homogeneitat"], factor_esperat, rel_tol=1e-4)


def test_camp_fil_rectilini_i_espira_poligonal():
    """Verifica campo de hilo infinito y centro de espira cuadrada (Tipler Exemple 27.7)."""
    # Espira cuadrada de lado 50 cm con 1.5 A: B = 3.4e-6 T
    res_sq = calcular({
        "operacion": "camp_fil_rectilini_i_espira_poligonal",
        "entrada": {
            "mode": "espira_quadrada",
            "I": 1.5,
            "L": 0.50,
        },
    })
    assert res_sq.ok
    assert math.isclose(res_sq.valores["B_total_T"], 3.394e-6, rel_tol=1e-2)


def test_forca_entre_fils_paral_lels_i_balanca_corrent():
    """Verifica fuerza mutua entre conductores y balanza de corriente (Tipler Exemple 27.9)."""
    res = calcular({
        "operacion": "forca_entre_fils_paral_lels_i_balanca_corrent",
        "entrada": {
            "mode": "balanca_corrent",
            "I": 15.0,
            "distancia": 0.0015,
            "L": 0.50,
            "g": 9.80665,
        },
    })
    assert res.ok
    # Masa de equilibrio ~ 1.53 g
    assert math.isclose(res.valores["massa_equilibri_g"], 1.53, rel_tol=1e-2)


def test_llei_ampere_geometries_simetriques():
    """Verifica ley de Ampère en hilo cilíndrico y toroide (Tipler Exemple 27.11)."""
    res = calcular({
        "operacion": "llei_ampere_geometries_simetriques",
        "entrada": {
            "tipo": "fil_cilindric",
            "I": 10.0,
            "R": 0.02,
            "r": 0.01,
        },
    })
    assert res.ok
    assert res.valores["ubicacio_interior"]
    assert res.valores["B_T"] > 0.0


def test_solenoide_camp_interior_i_extrems():
    """Verifica solenoide finito e interior vs extremos (Tipler Exemple 27.6)."""
    res = calcular({
        "operacion": "solenoide_camp_interior_i_extrems",
        "entrada": {
            "N": 600.0,
            "L": 0.20,
            "R": 0.014,
            "I": 4.0,
            "z": 0.0,
        },
    })
    assert res.ok
    v = res.valores
    # B(0) ~ 1.50e-2 T (con factor 0.99 de corrección finita)
    assert math.isclose(v["B_centro_T"], 1.50e-2, rel_tol=1e-2)
    # B(extremo) ~ 50% de B(centro)
    assert math.isclose(v["factor_extrems_vs_centre"], 0.50, rel_tol=2e-2)


def test_magnetisme_materia_susceptibilitat_curie():
    """Verifica magnetización de núcleo de hierro y ley de Curie (Tipler Exemple 27.14)."""
    res = calcular({
        "operacion": "magnetisme_materia_susceptibilitat_curie",
        "entrada": {
            "mode": "solenoide_nucli_ferro",
            "n": 1200.0,
            "I": 0.50,
            "B_total": 1.36,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["B_app_T"], 7.54e-4, rel_tol=1e-2)
    assert math.isclose(v["Km_permeabilitat_relativa"], 1800.0, rel_tol=1e-2)
    assert math.isclose(v["magnetitzacio_M_A_m"], 1.08e6, rel_tol=1e-2)


# ==============================================================================
# Capítol 28: Inducció Magnètica, Faraday i Inductància
# ==============================================================================

def test_llei_faraday_camp_induit_no_conservatiu():
    """Verifica campo inducido circular no conservativo (Tipler Exemple 28.4)."""
    res = calcular({
        "operacion": "llei_faraday_camp_induit_no_conservatiu",
        "entrada": {
            "R_regio": 0.04,
            "dB_dt": 85.0,
            "r": 0.02,
            "N": 1.0,
        },
    })
    assert res.ok
    # E_nc = (r / 2) * dB/dt = 0.01 * 85 = 0.85 V/m
    assert math.isclose(res.valores["E_nc_V_m"], 0.85, rel_tol=1e-5)


def test_fem_moviment_vareta_rails_frenat():
    """Verifica varilla en raíles y frenado magnético (Tipler Exemple 28.8)."""
    res = calcular({
        "operacion": "fem_moviment_vareta_rails_frenat",
        "entrada": {
            "B": 0.60,
            "l": 0.15,
            "v": 8.0,
            "R": 25.0,
            "m": 0.05,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["fem_V"], 0.720, rel_tol=1e-3)
    assert math.isclose(v["corrent_A"], 0.0288, rel_tol=1e-3)
    assert math.isclose(v["forca_frenat_N"], 2.592e-3, rel_tol=1e-3)
    assert math.isclose(v["potencia_W"], 0.020736, rel_tol=1e-3)


def test_generador_corrent_altern_i_bobina_giratoria():
    """Verifica FEM de generador de CA y bobina giratoria (Tipler §28.4)."""
    res = calcular({
        "operacion": "generador_corrent_altern_i_bobina_giratoria",
        "entrada": {
            "mode": "generador_ca",
            "N": 250.0,
            "B": 0.40,
            "area": 3.0e-4,
            "frequencia_Hz": 60.0,
        },
    })
    assert res.ok
    # fem_max = N * B * A * omega = 250 * 0.4 * 3e-4 * (120*pi) ~ 11.31 V
    assert math.isclose(res.valores["fem_max_V"], 11.31, rel_tol=1e-2)


def test_autoinduccio_geometries_canoniques():
    """Verifica autoinducción de solenoide compacto (Tipler Exemple 28.10)."""
    res = calcular({
        "operacion": "autoinduccio_geometries_canoniques",
        "entrada": {
            "tipo": "solenoide",
            "N": 100.0,
            "l": 0.10,
            "area": 5.0e-4,
            "Km": 1.0,
        },
    })
    assert res.ok
    # L = mu0 * n^2 * A * l = 4*pi*1e-7 * 1000^2 * 5e-4 * 0.10 = 6.28e-5 H
    assert math.isclose(res.valores["L_H"], 6.283e-5, rel_tol=1e-2)


def test_inductancia_mutua_solenoides():
    """Verifica inductancia mutua entre solenoides coaxiales (Tipler §28.6)."""
    res = calcular({
        "operacion": "inductancia_mutua_solenoides",
        "entrada": {
            "l": 0.25,
            "N1": 300.0,
            "r1": 0.02,
            "N2": 1000.0,
            "r2": 0.05,
        },
    })
    assert res.ok
    assert res.valores["M_H"] > 0.0
    # k = r1 / r2 = 0.02 / 0.05 = 0.40
    assert math.isclose(res.valores["coeficient_acoblament_k"], 0.40, rel_tol=1e-4)


def test_energia_densitat_magnetica_inductor():
    """Verifica energía magnética Um = (1/2)*L*I^2 y densidad u_e+u_m (Tipler Exemple 28.11)."""
    res = calcular({
        "operacion": "energia_densitat_magnetica_inductor",
        "entrada": {
            "B": 0.02,
            "E": 2.5e6,
            "volum": 0.12**3,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["densitat_electrica_J_m3"], 27.7, rel_tol=1e-1)
    assert math.isclose(v["densitat_magnetica_J_m3"], 159.0, rel_tol=1e-1)
    assert math.isclose(v["densitat_total_J_m3"], 187.0, rel_tol=1e-1)
    assert math.isclose(v["energia_volum_J"], 0.323, rel_tol=1e-2)


def test_transitori_circuit_rl_i_superconductivitat():
    """Verifica transitorio de circuito RL y constante de tiempo (Tipler Exemple 28.12)."""
    res = calcular({
        "operacion": "transitori_circuit_rl_i_superconductivitat",
        "entrada": {
            "mode": "transitori_rl",
            "tipus": "establiment",
            "fem": 12.0,
            "R": 15.0,
            "L": 0.005,
            "t": 0.000333,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["I_final_A"], 0.800, rel_tol=1e-3)
    assert math.isclose(v["tau_us"], 333.3, rel_tol=1e-2)
    # A t = tau, I = If * (1 - 1/e) ~ 63%
    assert math.isclose(v["I_t_A"], 0.800 * (1.0 - math.exp(-1.0)), rel_tol=1e-2)


# ==============================================================================
# Capítol 30: Equacions de Maxwell i Ones Electromagnètiques
# ==============================================================================

def test_corrent_desplacament_camp_induit_condensador():
    """Verifica corriente de desplazamiento y campo B inducido entre placas (Tipler Exemple 30.2)."""
    res = calcular({
        "operacion": "corrent_desplacament_camp_induit_condensador",
        "entrada": {
            "R_placa": 0.03,
            "I": 2.5,
            "r": 0.02,
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["Id_total_A"], 2.5, rel_tol=1e-5)
    # B(r=2cm) = (mu0 * 2.5 * 0.02) / (2 * pi * 0.03^2) ~ 1.11e-5 T
    assert math.isclose(v["B_T"], 1.11e-5, rel_tol=1e-2)


def test_equacions_maxwell_sistema_integral():
    """Verifica velocidad teórica de las ondas electromagnéticas c = 1 / sqrt(mu0 * eps0)."""
    res = calcular({
        "operacion": "equacions_maxwell_sistema_integral",
        "entrada": {},
    })
    assert res.ok
    assert math.isclose(res.valores["c_m_s"], 2.9979e8, rel_tol=1e-4)
    assert math.isclose(res.valores["impedancia_buit_eta0_Ohm"], 376.73, rel_tol=1e-3)


def test_ona_electromagnetica_plana_relacions():
    """Verifica relaciones de onda plana E = c * B (Tipler §30.3)."""
    res = calcular({
        "operacion": "ona_electromagnetica_plana_relacions",
        "entrada": {
            "E0": 18.0,
            "frequencia_Hz": 1.0e8,
            "polaritzacio": "lineal",
        },
    })
    assert res.ok
    v = res.valores
    assert math.isclose(v["B0_T"], 18.0 / 2.99792458e8, rel_tol=1e-4)
    assert math.isclose(v["longitud_ona_m"], 2.9979, rel_tol=1e-3)


def test_vector_poynting_i_intensitat():
    """Verifica vector de Poynting e intensidad de radiación (Tipler §30.4)."""
    res = calcular({
        "operacion": "vector_poynting_i_intensitat",
        "entrada": {
            "I": 100.0,
        },
    })
    assert res.ok
    v = res.valores
    # Equipartición
    assert math.isclose(v["densitat_electrica_J_m3"], v["densitat_magnetica_J_m3"], rel_tol=1e-5)
    assert math.isclose(v["intensitat_W_m2"], 100.0, rel_tol=1e-5)


def test_pressio_radiacio_i_propulsio_fotonica():
    """Verifica presión de radiación y propulsor láser (Tipler Exemple 30.7)."""
    res = calcular({
        "operacion": "pressio_radiacio_i_propulsio_fotonica",
        "entrada": {
            "potencia_W": 1000.0,
            "massa_kg": 95.0,
            "distancia_m": 20.0,
            "superficie": "absorbent",
        },
    })
    assert res.ok
    v = res.valores
    # F = P / c = 1000 / 3e8 = 3.33e-6 N
    assert math.isclose(v["forca_fotonica_N"], 3.3356e-6, rel_tol=1e-3)
    # t = sqrt(2 * 20 / a) ~ 3.38e4 s ~ 9.4 horas
    assert math.isclose(v["temps_arribada_hores"], 9.38, rel_tol=1e-2)


def test_antena_dipol_radiacio_i_espectre():
    """Verifica detección de onda electromagnética por antena de espira (Tipler Exemple 30.5)."""
    res = calcular({
        "operacion": "antena_dipol_radiacio_i_espectre",
        "entrada": {
            "mode": "deteccio_espira",
            "radi_espira_m": 0.10,
            "E_rms": 0.150,
            "frequencia_Hz": 6.0e5,
        },
    })
    assert res.ok
    # fem_rms ~ 59.2 uV
    assert math.isclose(res.valores["fem_rms_uV"], 59.2, rel_tol=1e-2)


def test_profundidad_penetracion_casos():
    import pytest
    # Oraculos de libro: cobre a 1 MHz delta ~= 66 um (exacto general aqui:
    # 6.519240482692184e-05 m); dielectrico con perdidas a 1 GHz
    # (sigma=0.01, eps_r=4): delta = 1.0620353391889954 m, regimen intermedio.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "profundidad_penetracion_em", "entrada": entrada})
    r = _c({"frecuencia_Hz": 1e6, "conductividad_S_m": 5.96e7,
            "permitividad_relativa": 1.0, "permeabilidad_relativa": 1.0})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["profundidad_penetracion_m"] == pytest.approx(6.519240482692184e-05, rel=1e-9)
    assert r.valores["profundidad_penetracion_m"] == pytest.approx(66e-6, rel=0.02)
    assert r.valores["regimen"] == "buen_conductor"
    assert r.valores["error_relativo_aprox"] == pytest.approx(0.0, abs=1e-9)
    r2 = _c({"frecuencia_Hz": 1e9, "conductividad_S_m": 0.01,
             "permitividad_relativa": 4.0, "permeabilidad_relativa": 1.0})
    assert r2.ok
    assert r2.valores["profundidad_penetracion_m"] == pytest.approx(1.0620353391889954, rel=1e-9)
    assert r2.valores["regimen"] == "intermedio"


def test_profundidad_penetracion_errores():
    import pytest
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "profundidad_penetracion_em", "entrada": entrada})
    base = {"frecuencia_Hz": 1e6, "conductividad_S_m": 5.96e7,
            "permitividad_relativa": 1.0, "permeabilidad_relativa": 1.0}
    with pytest.raises(Exception):
        _c(dict(base, conductividad_S_m=0.0))
    with pytest.raises(Exception):
        _c(dict(base, frecuencia_Hz=0.0))
    with pytest.raises(Exception):
        _c(dict(base, permitividad_relativa=0.0))
