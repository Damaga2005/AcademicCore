"""Casos de validación con solución oficial de cursos del MIT (OpenCourseWare).

Mismo formato que validacion_examenes_upc.CASOS.
"""

CASOS = (
    ("M01", "MIT 3.091SC (OCW, Fall 2010), Session 19 Homework Solutions, problema 1a: vacantes en cobre",
     "vacantes_concentracion",
     {"H_formacion_eV": 1.03, "prefactor_A": 1.1, "T_K": 293.15, "densidad_atomica_m3": 8.47e28},
     (("fraccion_vacantes", 2.19e-18, "1", 3e-2),), "la solución usa T = °C + 273 y k = 1,38e-23"),
    ("M02", "MIT 3.091SC (OCW, Fall 2010), Session 19 Homework Solutions, problema 1b: vacantes en cobre",
     "vacantes_concentracion",
     {"H_formacion_eV": 1.03, "prefactor_A": 1.1, "T_K": 1358.15, "densidad_atomica_m3": 8.47e28},
     (("fraccion_vacantes", 0.000167, "1", 3e-2),), "la solución usa T = °C + 273 y k = 1,38e-23"),
    ("M03", "MIT 10.302 Transport Processes (OCW, Fall 2004), Exam 1, problema 2a-b (aguja con punta aislada)",
     "aleta_e_intercambiador_cruzado",
     {"modo": "aleta", "punta_adiabatica": True, "diametro_m": 0.01, "longitud_m": 0.35, "k_W_mK": 121.0,
      "h_W_m2K": 17.0, "T_base_K": 333.15, "T_fluido_K": 293.15},
     (("T_extremo_K", 298.75, "K", 1e-3), ("Q_aleta_W", 2.82, "W", 5e-3)),
     "25,6 °C (±0,3 K) y 2,82 W; solución manuscrita"),
    ("M04", "MIT 3.091SC (OCW, Fall 2010), self-assessment Reactions & Kinetics, quiz problema 2", "difusion_arrhenius",
     {"D_m2_s": 2.0e-17, "t_s": 1800.0},
     (("longitud_difusion_m", 1.90e-7, "m", 3e-3),), "difusión de B en Ge a 1200 K, 30 min"),
)
