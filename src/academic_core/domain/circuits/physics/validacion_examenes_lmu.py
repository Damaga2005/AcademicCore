"""Casos con solución oficial de la LMU München, PN1 (Prof. J. Lipfert), examen final WS 2018/19.

Fuente: https://www2.physik.uni-muenchen.de/lehre/vorlesungen/wise_21_22/pn1/vorlesung/ws1819_klausur_1_lsg.pdf
(solución manuscrita oficial). Formato: (id, fuente, operación, datos, ((magnitud, oficial, unidad, tol), ...), nota).
"""

CASOS: tuple = (
    ("L01", "LMU PN1 WS 2018/19, examen final, problema 3b", "leyes_newton",
     {"m": 21000.0, "gravedad_m_s2": 9.8,
      "fuerzas": [[0.0, 70.0e3, 0.0]] * 2 + [[0.0, 20.0e3, 0.0]] * 8},
     (("aceleracion.1", 4.49, "m/s^2", 3e-3),), "despegue vertical del Do-31"),
)
