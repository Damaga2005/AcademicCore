# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: casos de exámenes UPC (Física y Electromagnetismo) con solución oficial.

Fuente: exámenes resueltos por el profesorado de la ETSETB (copias del alumno, leídas como imagen
porque la capa de texto pierde los signos menos). Cada caso transcribe los datos del enunciado (en
las unidades de la clave de entrada) y la respuesta impresa o manuscrita; el motor produce el valor.
g = 9,8 m/s² es la convención de esas soluciones; los exámenes de Electromagnetismo declaran
K = 9·10⁹ (0,13 % sobre CODATA) y redondean, de ahí las tolerancias de 0,5-1 %.

Cada caso valida solo las magnitudes listadas, no la operación entera.
"""

from __future__ import annotations

from typing import Any

_ESFERAS = {"R1": 0.02, "R2": 0.05, "R3": 0.06, "Q1": 10.0e-9, "Q2": 30.0e-9}
_TRINEO = {"particulas": [{"m": 20.0, "r": [0.0, 0.0, 0.0], "v": [10.0, 0.0, 0.0]},
                          {"m": 30.0, "r": [50.0, -100.0, 0.0], "v": [0.0, 20.0, 0.0]}]}
_DOS = [{"m": 4.0, "r": [0.0, 1.0, 0.0], "v": [2.0, 1.0, 0.0]},
        {"m": 2.0, "r": [0.0, -5.0, 0.0], "v": [2.0, -2.0, 0.0]}]

#: (id, fuente, operación, entrada, ((magnitud, respuesta, unidad, tol_rel), ...), nota)
CASOS: tuple[tuple[str, str, str, dict[str, Any], tuple[tuple[str, float, str, float], ...], str], ...] = (
    ("U01", "UPC Física, parcial 20/12/2021, cuestiones 1-2", "centro_de_masas_discreto", _TRINEO,
     (("r_CM.0", 30.0, "m", 1e-9), ("r_CM.1", -60.0, "m", 1e-9),
      ("v_CM.0", 4.0, "m/s", 1e-9), ("v_CM.1", 12.0, "m/s", 1e-9)), "respuesta exacta"),
    ("U02", "UPC Física, parcial 19/12/2018, problema A.1-2", "centro_de_masas_discreto",
     {"particulas": _DOS}, (("r_CM.1", -1.0, "m", 1e-9), ("v_CM.0", 2.0, "m/s", 1e-9)),
     "respuesta exacta"),
    ("U03", "UPC Física, parcial 19/12/2018, problema A.3-4", "teorema_konig_energia",
     {"particulas": [{"m": p["m"], "v": p["v"]} for p in _DOS]},
     (("energia_cinetica_CM_orbital", 12.0, "J", 1e-9), ("energia_cinetica_interna_SCM", 6.0, "J", 1e-9)),
     "respuesta exacta"),
    ("U04", "UPC Física, parcial 1 (curso 2021-22), problema 3c (talud circular)", "talud_cilindrico_despegue",
     {"g": 9.8, "r": 5.0, "m": 2.0, "v0": 0.70},
     (("velocidad_despegue_vc_m_s", 5.7, "m/s", 1e-2), ("angulo_despegue_grados", 42.0, "deg", 5e-3)),
     "2 cifras"),
    ("U05", "UPC Física, parcial 22/12/2020, problema 2 (escalera)", "escalera_apoyada_estatica",
     {"g": 9.8, "M_persona": 0.0, "L_persona": 0.0, "L": 3.0, "M": 20.0, "alpha_grados": 60.0, "mu": 0.30},
     (("normal_suelo_N1", 196.0, "N", 5e-3), ("fuerza_rozamiento_suelo_Fr", 56.6, "N", 5e-3),
      ("coeficiente_rozamiento_minimo", 0.29, "1", 1e-2)), "2-3 cifras"),
    ("U06", "UPC Electromagnetismo, final 13/06/2023, problema 1 (rho = a r)",
     "densitat_volum_no_uniforme_esfera_cilindre",
     {"geometria": "esfera", "n": 1, "a": 3.0e-3, "R1": 0.03, "R2": 0.06, "r_eval_m": 0.045},
     (("carga_total_Q", 115.0e-9, "C", 5e-3), ("potencial_V_R2_V", 17250.0, "V", 1e-2),
      ("potencial_V_R1_V", 21445.0, "V", 1e-2)), "K = 9e9 y Q redondeada a 115 nC"),
    ("U07", "UPC Electromagnetismo, final 03/06/2022, problema 2 (níquel recubierto de cobre)",
     "conductor_bimetal_lic_coaxial_paral_lel",
     {"L": 1.0, "R1": 1.0e-4, "gruix": 5.0e-5, "sigma1": 1.46e7, "sigma2": 5.98e7, "Delta_V": 10.0,
      "mode": "paral_lel"},
     (("camp_E_V_m", 10.0, "V/m", 1e-9), ("j1_A_m2", 1.46e8, "A/m2", 1e-9), ("j2_A_m2", 5.98e8, "A/m2", 1e-9),
      ("I1_A", 4.58, "A", 5e-3), ("I2_A", 23.5, "A", 5e-3), ("resistencia_total_Ohm", 0.356, "Ohm", 5e-3)),
     "3 cifras"),
    ("U08", "UPC Electromagnetismo, final 03/06/2021, problema 5 (hilo y espira cuadrada)",
     "fil_indefinit_espira_rectangular_forca_i_fem",
     {"dI_dt_A_s": 0.0, "I1": 10.0, "I2": 2.0, "a": 0.02, "b": 0.04, "c": 0.04},
     (("fuerza_neta_N", 5.3e-6, "N", 1e-2),), "2 cifras (5,3 µN, módulo)"),
    ("U09", "UPC Electromagnetismo, final 29/05/2024, problema 1b-c (esfera y corona conductoras)",
     "esferes_conductores_closca_connexio_terra", {**_ESFERAS, "accio": "cap"},
     (("V1_inicial_V", 8700.0, "V", 5e-3), ("V3_inicial_V", 6000.0, "V", 5e-3),
      ("energia_inicial_J", 133.0e-6, "J", 5e-3)), "K = 9e9"),
    ("U10", "UPC Electromagnetismo, final 29/05/2024, problema 1d-e (interior a tierra)",
     "esferes_conductores_closca_connexio_terra", {**_ESFERAS, "accio": "terra_interior"},
     (("Q1_final_C", -10.7e-9, "C", 5e-3), ("energia_final_J", 43.5e-6, "J", 5e-3)), "3 cifras, K = 9e9"),
    ("U11", "UPC Electromagnetismo, final 03/06/2021, problema 2b-c (corona a tierra)",
     "esferes_conductores_closca_connexio_terra", {**_ESFERAS, "accio": "terra_exterior"},
     (("V1_final_V", 2700.0, "V", 5e-3), ("energia_final_J", 13.0e-6, "J", 4e-2)),
     "K = 9e9; la energía oficial trunca 13,5 µJ a «13 µJ»"),
    ("U12", "UPC Electromagnetismo, parcial 04/04/2022, problema 3c (flujo de V = x² + y² + 4)",
     "potencial_polinomic_i_flux_cub",
     {"coeficientes": {"x3": 0.0, "y3": 0.0, "z3": 0.0, "x2": 1.0, "y2": 1.0, "z2": 0.0, "xy": 0.0, "yz": 0.0,
                       "xz": 0.0, "x": 0.0, "y": 0.0, "z": 0.0, "c": 4.0},
      "punto_evaluacion": [0.0, 0.0, 0.0], "caja_gaussiana": {"x": [0.0, 0.1], "y": [0.0, 0.1], "z": [0.0, 0.1]}},
     (("flux_total_N_m2_C", -4.0e-3, "N·m²/C", 1e-3),),
     "la carga de 3d se imprime sin signo en la solución oficial y no se compara"),
    ("U13", "UPC Electromagnetismo, parcial 09/04/2025, problema 1b (semicircunferencia λ = a sin(θ/4))",
     "distribucio_lineal_no_uniforme_arc_varetes",
     {"theta_1": 0.0, "theta_2": 3.141592653589793, "mode": "arc_sin_theta_4", "R": 0.05, "a": 1e-06},
     (("Ey_sobre_Ka_R", -0.754, "K a/R", 2e-3),),
     "coeficiente independiente de a y R; la Ex oficial (-0,455) tiene el signo errado y no se compara"),
    ("U14", "UPC Electromagnetismo, parcial 05/04/2024, problema 1c-d (dos hilos en L)",
     "distribucio_lineal_no_uniforme_arc_varetes",
     {"mode": "varetes", "segmentos": [{"p1": [0.0, 0.0, 0.0], "p2": [0.04, 0.0, 0.0], "lambda": 2e-6},
                                       {"p1": [0.0, 0.0, 0.0], "p2": [0.0, 0.04, 0.0], "lambda": 2e-6}],
      "punto_evaluacion": [0.02, 0.02, 0.0], "carga_prueba_q": 3e-9},
     (("Ex_total_V_m", 1.27e6, "N/C", 5e-3), ("Ey_total_V_m", 1.27e6, "N/C", 5e-3),
      ("Fx_total_N", 3.81e-3, "N", 5e-3), ("Fy_total_N", 3.81e-3, "N", 5e-3)), "3 cifras, K = 9e9"),
    ("U15", "UPC Electromagnetismo, parcial 04/04/2022, problema 4a (condensador cilíndrico)",
     "capacitat_geometries_fonamentals", {"tipo": "cilindric", "L": 0.1, "R1": 0.01, "R2": 0.02},
     (("capacidad_F", 8.02e-12, "F", 2e-3),), "ε0 = 8,85e-12"),
    ("U16", "UPC Electromagnetismo, parcial 05/04/2024, problema 4b (condensador cilíndrico)",
     "capacitat_geometries_fonamentals", {"tipo": "cilindric", "L": 0.1, "R1": 0.01, "R2": 0.03},
     (("capacidad_F", 5.0e-12, "F", 2e-2),), "1 cifra (5 pF)"),
    ("U17", "UPC Electromagnetismo, parcial 15/04/2020, problema 4a (dos barras en serie)",
     "conductor_bimetal_lic_coaxial_paral_lel",
     {"mode": "serie", "l": 2.0, "R1": 0.3e-3, "R2": 0.2e-3, "sigma": 6.0e7, "I": 1.0},
     (("j1_A_m2", 3.5e6, "A/m²", 2e-2), ("j2_A_m2", 8.0e6, "A/m²", 1e-2),
      ("E1_V_m", 5.9e-2, "V/m", 1e-2), ("E2_V_m", 0.13, "V/m", 3e-2)), "2 cifras"),
    ("U18", "UPC Electromagnetismo Aplicado y Fotónica, final 10/01/2024, problema 2b",
     "calculadora_medis_amb_perdues_general",
     {"modo": "conduccion_equivalente", "c": 3.0e8, "frecuencia_hz": 1.2e9, "n": 1.5, "tan_delta": 0.2},
     (("conductividad_equivalente_S_m", 0.030, "S/m", 1e-2),), "solución manuscrita: «≈30 mS/m»"),
)
