"""Casos con solución oficial de la National Taiwan Normal University (普物期末考, Física General).

Fuente: https://phy.ntnu.edu.tw/~chchang/Notes25%20GR/Final-25a.pdf (enunciado y solución del profesorado).
Formato: (id, fuente, operación, datos, ((magnitud, oficial, unidad, tol), ...), nota).
"""

CASOS: tuple = (
    ("N01", "NTNU Física General, examen final dic. 2025, problema 2A/2B", "rotacion_radio_variable",
     # m: el enunciado no la da y la respuesta no depende de ella (relleno, probado en los tests)
     {"m": 1.0, "R1": 1.5, "R2": 0.3, "omega1": 6.283185307179586},
     (("omega2_rad_s", 157.07963267948966, "rad/s", 1e-9), ("omega2_rpm", 1500.0, "rpm", 1e-9)),
     "mancuernas acercadas al eje: 50π rad/s, 25 vueltas por segundo"),
)
