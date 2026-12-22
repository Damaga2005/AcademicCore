"""Casos con solución oficial de UPC Dispositivos Electrónicos (cuestiones y ejercicios resueltos de la asignatura).

Material del usuario (OneDrive). Datos en SI: 1 cm^-3 = 1e6 m^-3, 1 cm^2/Vs = 1e-4 m^2/Vs.
Formato: (id, fuente, operación, datos, ((magnitud, oficial, unidad, tol), ...), nota).
"""

_F = "calculadora_semiconductors_fermi_i_dopatge"
_S = {"temperatura_k": 300.0, "ni_m3": 1e16, "sin_transporte": True}
_MU = {"temperatura_k": 300.0, "ni_m3": 1e16, "mu_n_movilidad": 0.13, "mu_p_movilidad": 0.035}
_C = "UPC Dispositivos Electrónicos, cuestiones de fundamentos de semiconductores, "

CASOS: tuple = (
    ("D01", _C + "cuestión 8", _F, {**_S, "nd_donantes_m3": 0.0, "na_aceptores_m3": 1e21},
     (("delta_ef_respecto_ei_ev", -0.297, "eV", 3e-3),), "Ei-EF = 0,297 eV"),
    ("D02", _C + "cuestión 9 (300 K)", _F, {**_S, "nd_donantes_m3": 0.0, "na_aceptores_m3": 1e23},
     (("concentracion_electrones_m3", 1e9, "m^-3", 1e-3), ("delta_ef_respecto_ei_ev", -0.4166, "eV", 1e-3)), "datos en SI; tolerancia por las cifras publicadas"),
    ("D03", _C + "cuestión 11", _F, {**_S, "nd_donantes_m3": 8e22, "na_aceptores_m3": 1e22},
     (("delta_ef_respecto_ei_ev", 0.407, "eV", 3e-3),), "datos en SI; tolerancia por las cifras publicadas"),
    ("D04", _C + "cuestión 13 (fósforo)", _F, {**_MU, "nd_donantes_m3": 1e22, "na_aceptores_m3": 0.0},
     (("resistividad_ohm_m", 0.0048, "ohm m", 1e-2),), "0,48 ohm cm"),
    ("D05", _C + "cuestión 13 (boro)", _F, {**_MU, "nd_donantes_m3": 0.0, "na_aceptores_m3": 1e22},
     (("resistividad_ohm_m", 0.0178, "ohm m", 1e-2),), "1,78 ohm cm"),
    ("D06", "UPC Dispositivos Electrónicos, examen final 08/01/2020, Q2a (tipo P)", _F,
     {**_S, "nd_donantes_m3": 0.0, "na_aceptores_m3": 1e21},
     (("delta_ef_respecto_ei_ev", -0.2976, "eV", 2e-3),), "Ei-EF = 297,6 meV"),
    ("D07", "UPC Dispositivos Electrónicos, examen final 08/01/2020, Q2a (tipo N compensado)", _F,
     {**_S, "nd_donantes_m3": 1.5e21, "na_aceptores_m3": 1e21},
     (("delta_ef_respecto_ei_ev", 0.2797, "eV", 2e-3),), "EF-Ei = 279,7 meV"),
    ("D08", "UPC Dispositivos Electrónicos, ejercicios de unión PN, ejercicio 1b", "union_pn_canonica",
     {"ni_m3": 1e16, "eps_r": 11.9, "T_K": 300.0, "Nd_m3": 5e22, "Na_m3": 1e21, "V_aplicada_V": 0.0},
     (("Vbi_V", 0.696, "V", 2e-3), ("anchura_W_m", 0.967e-6, "m", 3e-3), ("Emax_V_m", 1.44e6, "V/m", 5e-3)),
     "14,4 kV/cm (el oficial lo da con signo negativo; el motor da el módulo)"),
    ("D09", "UPC Dispositivos Electrónicos, entrega 1 resuelta, ejercicio 1", "cristalografia_reticular",
     # h, k, l: el enunciado no los da y la densidad no depende de ellos (relleno, probado en los tests)
     {"estructura": "fcc", "constante_red_m": 5.2e-10, "h": 1, "k": 1, "l": 1},
     (("densidad_atomica_m3", 2.84e28, "m^-3", 3e-3),), "2,84e22 at/cm3"),
    ("D10", "UPC Dispositivos Electrónicos, entrega 1 resuelta, ejercicio 4 (650 K)", _F,
     {"temperatura_k": 650.0, "ni_m3": 3.55e21, "sin_transporte": True,
      "nd_donantes_m3": 3e21, "na_aceptores_m3": 1e21},
     (("concentracion_electrones_m3", 4.688e21, "m^-3", 2e-3),), "4,688e15 cm^-3"),
)
