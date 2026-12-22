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
)
