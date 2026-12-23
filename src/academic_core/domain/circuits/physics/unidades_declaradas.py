# SPDX-License-Identifier: MIT
"""Unidad de una magnitud de salida cuando la operación no la declaró.

Solo se toma de lo que el propio nombre dice sin ambigüedad (``velocidad_m_s``, ``energia_J``) o
de una familia adimensional (``factor_``, ``fraccion_``…). Lo demás se queda sin unidad.
"""

from __future__ import annotations

from typing import Any

#: sufijos compuestos: identifican la unidad por sí solos (de más largo a más corto)
_COMPUESTOS = tuple(sorted({
    "kg_m_s": "kg·m/s", "kg_m3": "kg/m^3", "C_m2": "C/m^2", "A_m2": "A/m^2", "W_m2": "W/m^2",
    "J_m3": "J/m^3", "J_m2": "J/m^2", "J_kg": "J/kg", "N_m2_C": "N·m^2/C", "N_C": "N/C", "N_kg": "N/kg",
    "V_m": "V/m", "kV_m": "kV/m", "V_cm": "V/cm", "A_m": "A/m", "mA_cm": "mA/cm", "rad_m": "rad/m",
    "rad_s2": "rad/s^2", "rad_s": "rad/s", "m_s2": "m/s^2", "m_s": "m/s", "km_s": "km/s",
    "mW_cm2": "mW/cm^2",
}.items(), key=lambda par: -len(par[0])))
#: sufijos de unidad simple; los de una letra solo valen tras una palabra descriptiva
_SIMPLES = {
    "kg": "kg", "km": "km", "cm": "cm", "mm": "mm", "nm": "nm", "pm": "pm", "rad": "rad", "deg": "deg",
    "grados": "deg", "Hz": "Hz", "hz": "Hz", "MHz": "MHz", "GHz": "GHz", "ns": "ns", "uJ": "µJ", "nJ": "nJ",
    "uC": "µC", "nC": "nC", "uF": "µF", "nF": "nF", "pF": "pF", "eV": "eV", "ev": "eV", "MeV": "MeV",
    "Ohm": "Ω", "ohm": "Ω", "atm": "atm", "bar": "bar", "litros": "L", "porcentaje": "%", "u": "u",
    "m": "m", "s": "s", "J": "J", "C": "C", "V": "V", "W": "W", "N": "N", "A": "A", "T": "T", "F": "F",
    "H": "H", "K": "K", "Pa": "Pa",
}
_ADIMENSIONALES = ("numero_", "factor_", "razon_", "relacion_", "coeficiente_", "fraccion_", "rendimiento_",
                   "probabilidad_", "aumento_", "nucleos_", "reflectancia", "transmitancia", "reflectividad", "rho_", "tau_", "error_relativo",
                   "excentricidad", "determinante", "vswr", "roe_vswr", "stokes_", "n_")
#: palabras tras las que una letra final es un símbolo, no una unidad (p. ej. numero_moleculas_N)
_LETRA_ES_SIMBOLO = ("numero_", "nucleos_", "aumento_", "factor_", "modulo_", "radio_R", "u_", "e_", "v_")


#: magnitudes cuyo nombre no dice la unidad: asignada a mano («según…»: depende de lo que se dé)
_POR_CLAVE = {
    "e_t": "1",
    "e_n": "1",
    "e_r": "1",
    "e_phi": "1",
    "decaimiento_logaritmico_delta": "1",
    "perdida_energia_por_ciclo_exacta": "1",
    "perdida_energia_por_ciclo_aprox_alta_Q": "1",
    "emisividad_alfa": "1",
    "grados_libertad_f": "1",
    "COP_refrigerador": "1",
    "COP_bomba_calor": "1",
    "ln_razon_microestados": "1",
    "coseno_angulo_despegue": "1",
    "seno_angulo_despegue": "1",
    "poblacion_inferior_N1": "1",
    "poblacion_superior_N2": "1",
    "poblacion_superior_entera": "1",
    "poblacion_total": "1",
    "delta_u_ratio": "1",
    "constante_dielectrica_kappa": "1",
    "ratio_convergencia": "1",
    "cociente_con_circular": "1",
    "u_p": "1",
    "u_e": "1",
    "u_h": "1",
    "u_k": "1",
    "u_E": "1",
    "u_H": "1",
    "indice_refraccion": "1",
    "direccion_k": "1",
    "direccion_E": "1",
    "aprox_onda_plana_valida": "1",
    "base_e1": "1",
    "base_e2": "1",
    "armonico_n": "1",
    "n1": "1",
    "n2": "1",
    "aumento_lateral": "1",
    "A": "1",
    "D": "1",
    "parametro_estabilidad_cavidad": "1",
    "poder_resolucion_R": "1",
    "poder_resolucion_cromatica_R": "1",
    "emisividad": "1",
    "nivel_n": "1",
    "permitividad_compleja": "1",
    "tangente_perdidas_total": "1",
    "velocidad_fraccion_c_beta": "1",
    "Z_protones": "1",
    "N_neutrones": "1",
    "A_nucleones": "1",
    "t_med_v": "s",
    "t_med_a": "s",
    "v_arrastre": "m/s",
    "v_cartesiana": "m/s",
    "u1i_SCM": "m/s",
    "u2i_SCM": "m/s",
    "u1f_SCM": "m/s",
    "u2f_SCM": "m/s",
    "velocidad_u1f_SCM": "m/s",
    "velocidad_u2f_SCM": "m/s",
    "vector_velocidad_impacto": "m/s",
    "a_arrastre": "m/s^2",
    "a_cartesiana": "m/s^2",
    "aceleracion_tangencial_despegue": "m/s^2",
    "aceleracion_normal_despegue": "m/s^2",
    "aceleracion_lineal_deslizamiento": "m/s^2",
    "aceleracion_angular_deslizamiento": "rad/s^2",
    "momento_cinetico_modulo": "kg·m^2/s",
    "potencia_coef_lineal": "W/s",
    "potencia_coef_indep": "W",
    "energia_cinetica_media": "J",
    "energia_potencial_media": "J",
    "resistencias_capas": "K/W",
    "Cv_molar": "J/(mol·K)",
    "Cp_molar": "J/(mol·K)",
    "moles_equivalentes": "mol",
    "moles_n": "mol",
    "densidad_probabilidad_f_v": "s/m",
    "porcentaje_superar_barrera": "%",
    "radio_R": "m",
    "d_m": "m",
    "radio_R_m": "m",
    "tension_fondo_en_mg": "mg (veces el peso)",
    "campo_E_vector": "V/m",
    "campo_inst_t0": "V/m",
    "modulo_A": "V/m",
    "A_re": "V/m",
    "A_im": "V/m",
    "Ex_re": "V/m",
    "Ex_im": "V/m",
    "Ey_re": "V/m",
    "Ey_im": "V/m",
    "Ez_re": "V/m",
    "Ez_im": "V/m",
    "E1_proyeccion": "V/m",
    "E2_proyeccion": "V/m",
    "Hx_re": "A/m",
    "Hx_im": "A/m",
    "Hy_re": "A/m",
    "Hy_im": "A/m",
    "Hz_re": "A/m",
    "Hz_im": "A/m",
    "vector_poynting_medio": "W/m^2",
    "vector_onda_k": "rad/m",
    "flujo_total_gauss": "V·m",
    "derivada_segunda_U": "N/m",
    "vueltas_recorridas": "vueltas",
    "resultado": "según los datos",
    "incertidumbre_absoluta": "según los datos",
    "incertidumbre_gaussiana": "según los datos",
    "media_muestral": "según los datos",
    "desviacion_estandar_s": "según los datos",      # la s es su símbolo, no segundos
    "constante_elastica_k_N_m": "N/m",
    "error_estandar_media": "según los datos",
    "camp_vectorial": "según el campo",
    "rotacional_text": "según el campo",
    "c_val": "según el campo",
    "flux_total_cub": "según el campo",
    "flux_superficie_cub": "según el campo",
    "circulacio_stokes_quadrat": "según el campo",
    "flux_rotacional_quadrat": "según el campo",
    "Ax": "según el campo",
    "Ay": "según el campo",
    "Az": "según el campo",
    "parametro_a": "según el planteamiento",
    "parametro_c": "según el planteamiento",
    "producte_escalar_pq": "según el planteamiento",
    "p_paralelo": "según el planteamiento",
    "q_ortogonal": "según el planteamiento",
    "vector_destino": "según el planteamiento",
    "vector_cartesiano": "según el planteamiento",
    "posicion_destino": "m y rad (según coordenadas)",
    "posicion_cartesiana": "m y rad (según coordenadas)",
    "punt_cartesia": "m y rad (según coordenadas)",
    "punt_cilindric": "m y rad (según coordenadas)",
    "punt_esferic": "m y rad (según coordenadas)",
    "menor_tiempo": "varias",
    "cruce_enfrente": "varias",
    "estados": "varias",
    "trazado_etapas": "varias",
    "equilibrios": "varias",
    "tabla_modos_corte": "varias",
    "modos_propagantes": "varias",
}


def unidad_por_nombre(clave: str) -> str:
    """Unidad que declara el nombre ``clave`` («» si no se puede saber sin suponer)."""
    for sufijo, unidad in _COMPUESTOS:
        if clave.endswith("_" + sufijo):
            return unidad
    cabeza, _, ultimo = clave.rpartition("_")
    if cabeza and ultimo in _SIMPLES:
        if len(ultimo) > 1:
            return _SIMPLES[ultimo]
        # «transmitancia_T» o «fraccion_…_F»: el nombre ya dice que es un cociente; la letra es su símbolo
        if not clave.startswith(_LETRA_ES_SIMBOLO + _ADIMENSIONALES) and len(cabeza) > 2:
            return _SIMPLES[ultimo]
    if clave.startswith(_ADIMENSIONALES):
        return "1"
    return ""


def sin_unidad(nombre: str, unidad: str) -> str:
    """El nombre sin el sufijo que repite la unidad («v_m_s» en m/s → «v»), para rotularlo junto a ella."""
    if unidad and unidad != "1":
        for sufijo, u in (*_COMPUESTOS, *_SIMPLES.items()):
            if u == unidad and nombre.endswith("_" + sufijo) and len(nombre) > len(sufijo) + 1:
                return nombre[: -len(sufijo) - 1]
    return nombre


def completar(valores: dict[str, Any], unidades: dict[str, str]) -> dict[str, str]:
    """``unidades`` más las que faltan y el nombre declara; textos y banderas no llevan."""
    salida = dict(unidades)
    for clave, valor in valores.items():
        if (clave in salida and salida[clave]) or isinstance(valor, (bool, str)):
            continue
        unidad = _POR_CLAVE[clave] if clave in _POR_CLAVE else unidad_por_nombre(clave)
        if unidad:
            salida[clave] = unidad
    return salida
