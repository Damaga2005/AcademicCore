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
)
