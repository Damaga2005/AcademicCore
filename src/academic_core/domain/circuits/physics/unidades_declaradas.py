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
                   "probabilidad_", "reflectancia", "transmitancia", "reflectividad", "rho_", "tau_", "error_relativo",
                   "excentricidad", "determinante", "vswr", "roe_vswr", "stokes_", "n_")
#: palabras tras las que una letra final es un símbolo, no una unidad (p. ej. numero_moleculas_N)
_LETRA_ES_SIMBOLO = ("numero_", "factor_", "modulo_", "radio_R", "u_", "e_", "v_")


def unidad_por_nombre(clave: str) -> str:
    """Unidad que declara el nombre ``clave`` («» si no se puede saber sin suponer)."""
    for sufijo, unidad in _COMPUESTOS:
        if clave.endswith("_" + sufijo):
            return unidad
    cabeza, _, ultimo = clave.rpartition("_")
    if cabeza and ultimo in _SIMPLES:
        if len(ultimo) > 1:
            return _SIMPLES[ultimo]
        if not clave.startswith(_LETRA_ES_SIMBOLO) and len(cabeza) > 2:
            return _SIMPLES[ultimo]
    if clave.startswith(_ADIMENSIONALES):
        return "1"
    return ""


def completar(valores: dict[str, Any], unidades: dict[str, str]) -> dict[str, str]:
    """``unidades`` más las que faltan y el nombre declara; textos y banderas no llevan."""
    salida = dict(unidades)
    for clave, valor in valores.items():
        if (clave in salida and salida[clave]) or isinstance(valor, (bool, str)):
            continue
        unidad = unidad_por_nombre(clave)
        if unidad:
            salida[clave] = unidad
    return salida
