"""Casos con solución oficial de exámenes de la University of Saskatchewan (PHYS 117.3).

Fuente: https://artsandscience.usask.ca/physics/undergraduates/115-and-117/ (respuestas manuscritas
oficiales). Formato: (id, fuente, operación, datos del enunciado, ((magnitud, oficial, unidad, tol), ...), nota).
g = 9,80 m/s² y I0 = 1e-12 W/m² son los de la hoja de fórmulas del curso.
"""

_M16 = "PHYS 117.3 midterm, febrero 2016"
_M15 = "PHYS 117.3 midterm, febrero 2015"
_F16 = "PHYS 117.3 final, abril 2016"
_F15 = "PHYS 117.3 final, abril 2015"
_R21 = "PHYS 117.3 midterm ordinario, febrero 2021"
_A21 = "PHYS 117.3 midterm alternativo, febrero 2021"
_HID = "calculadora_hidrostatica_arquimedes"
_BER = "calculadora_hidrodinamica_bernoulli_poiseuille"
_ACU = "calculadora_acustica_i_decibels"
_CORONA = {"densidad_fluido_kg_m3": 1000.0, "gravedad_g_m_s2": 9.80, "masa_cuerpo_kg": 14.5,
           "peso_aparente_medido_n": 129.0}
_MADERA = {"densidad_fluido_kg_m3": 1000.0, "gravedad_g_m_s2": 9.80, "masa_cuerpo_kg": 4.00,
           "densidad_cuerpo_kg_m3": 650.0}
_IDEAL = {"fluido_ideal": True, "horizontal": True, "solo_diferencia": True}
_TUBO = {**_IDEAL, "densidad_fluido_kg_m3": 700.0, "diametro_1_m": 0.0250, "diametro_2_m": 0.0230, "velocidad_1_m_s": 2.75}
_VASO = {"horizontal": True, "solo_diferencia": True, "seccion_uniforme": True, "densidad_fluido_kg_m3": 1050.0, "viscosidad_dinamica_pa_s": 2.73e-3, "diametro_1_m": 0.0200,
         "velocidad_1_m_s": 0.405, "delta_p_viscosa_pa": 32.5}

CASOS: tuple = (
    ("S01", _M16 + " B1", _HID, _CORONA,
     (("empuje_arquimedes_n", 13.1, "N", 5e-3), ("volumen_cuerpo_m3", 1.34e-3, "m³", 5e-3),
      ("densidad_cuerpo_kg_m3", 1.08e4, "kg/m3", 5e-3)), "corona pesada en agua"),
    ("S02", _M15 + " B1a", _HID, {**_MADERA, "sumergido": True},
     (("empuje_arquimedes_n", 60.3, "N", 5e-3),), "bloque sujeto bajo el agua"),
    ("S03", _M15 + " B1c", _HID, _MADERA,
     (("fraccion_sumergida_pct", 65.0, "%", 2e-3),), "el mismo bloque flotando"),
    ("S04", _F16 + " B1", _BER, _TUBO,
     (("velocidad_2_m_s", 3.25, "m/s", 5e-3), ("caudal_masico_kg_s", 0.945, "kg/s", 5e-3),
      ("delta_p_venturi_kpa", 1.05, "kPa", 1e-2)), "estrechamiento horizontal"),
    ("S05", _F15 + " B1", _BER, _VASO,
     (("caudal_m3_s", 1.27e-4, "m³/s", 5e-3), ("caudal_masico_kg_s", 0.134, "kg/s", 5e-3),
      ("longitud_tuberia_m", 0.368, "m", 5e-3)), "vaso sanguíneo, Poiseuille"),
    ("S06", _M15 + " B3", _ACU, {"nivel_referencia_dB": 50.0, "distancia_referencia_m": 10.0e3, "distancia_m": 50.0},
     (("potencia_acustica_W", 126.0, "W", 5e-3), ("nivel_intensidad_dB", 96.0, "dB", 2e-3)), "bocina de tren"),
    ("S07", _M16 + " B3a", _ACU, {"nivel_referencia_dB": 135.0, "distancia_referencia_m": 10.0, "distancia_m": 100.0},
     (("intensidad_I_W_m2", 0.316, "W/m2", 5e-3),), "explosión"),
    ("S08", _M16 + " B3b", _ACU, {"nivel_referencia_dB": 135.0, "distancia_referencia_m": 10.0, "distancia_m": 200.0,
                                  "numero_fuentes": 2},
     (("nivel_intensidad_dB", 112.0, "dB", 2e-3),), "dos explosiones simultáneas"),
    ("S09", "PHYS 117.3 midterm alternativo, febrero 2021 pregunta 9", "choque_con_muelle_1d",
     {"m1": 3.96, "v1i": 6.86, "k": 1730.0},
     (("energia_total_E_J", 93.2, "J", 2e-3), ("compresion_maxima_muelle_m", 0.328, "m", 2e-3),
      ("frecuencia_si_queda_unido_Hz", 3.33, "Hz", 2e-3)), "bloque contra muelle fijo"),
    ("S10", _R21 + " pregunta 8", _BER,
     {**_IDEAL, "densidad_fluido_kg_m3": 700.0, "radio_1_m": 0.0250, "radio_2_m": 0.0170, "delta_p_pa": 1.70e3},
     (("velocidad_2_m_s", 2.49, "m/s", 3e-3), ("caudal_m3_s", 0.00226, "m³/s", 3e-3)), "tubo de Venturi"),
    ("S11", _A21 + " pregunta 2", _BER,
     {**_IDEAL, "densidad_fluido_kg_m3": 1000.0, "radio_1_m": 0.120, "radio_2_m": 0.240, "velocidad_1_m_s": 1.10},
     (("velocidad_2_m_s", 0.275, "m/s", 2e-3),), "ensanchamiento (continuidad)"),
    ("S12", _R21 + " pregunta 10a", "calculadora_ones_estacionaries_tubs",
     {"sistema": "tub_obert_tancat", "longitud_L_m": 0.252, "velocidad_sonido_0C_m_s": 331.0, "temperatura_C": 31.0,
      "armonico_n": 1},
     (("frecuencia_fundamental_hz", 347.0, "Hz", 2e-3),), "tubo cerrado por un extremo"),
    ("S13", "PHYS 117.3 final, abril 2021 pregunta 16", "calculadora_fisica_nuclear_i_particules",
     {"modo": "radiactividad", "actividad_inicial_Bq": 10.0e3, "actividad_medida_Bq": 8.40e3,
      "t_medida_s": 4.30 * 3600, "t": 30.0 * 3600},
     (("constante_radiactiva_lambda_s1", 0.0405 / 3600, "s⁻¹", 3e-3),
      ("periodo_semidesintegracion_T_half_s", 17.1 * 3600, "s", 3e-3),
      ("actividad_actual_A_t_Bq", 2.96e3, "Bq (desintegraciones/s)", 3e-3)), "actividad medida dos veces"),
    ("S14", "PHYS 117.3 final, abril 2019 B30-B31", "calculadora_vibracions_ones_harmonica_optica",
     {"modo": "optica_geometrica", "submodo": "lente", "focal_imagen_f_prime_m": 0.102, "s_objeto_m": -0.108,
      "y_objeto_m": 0.0330},
     (("distancia_imagen_s_prime_m", 1.836, "m", 1e-3), ("altura_imagen_y_prime_m", -0.561, "m", 2e-3)),
     "proyector de diapositivas"),
)
