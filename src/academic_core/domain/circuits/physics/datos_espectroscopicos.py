# SPDX-License-Identifier: MIT
"""Dataset espectroscopico diatomico con fuente (CO, monoxido de carbono).

Transcripcion literal de la tabla "Detailed diatomic data" de la ficha de
CO en NIST CCCBDB (Computational Chemistry Comparison and Benchmark
Database, Release 22, May 2022, Standard Reference Database 101), con
referencia 2007Iri:389 en esa tabla para las constantes; el fundamental
de 2143 cm-1 aparece en la misma ficha con referencia 1979HUB/HER
(Huber & Herzberg, Constants of Diatomic Molecules). Nada de aqui se ha
inventado ni ajustado: son los valores publicados, en cm-1.

Uso: entrada_co_orden_superior() convierte esos valores a las unidades
que consume la operacion niveles_moleculares_orden_superior
(frecuencia en Hz, x_e/y_e adimensionales, B_e/alpha_e en Hz).
D_e y H_e no figuran en la tabla CCCBDB transcrita; se devuelve 0.0 con
truncamiento Dunham declarado (no es un dato de la fuente).
"""

from __future__ import annotations

C_M_S = 299792458.0

# Valores transcritos (cm-1, salvo r_e en angstrom y B0 en cm-1).
CO = {
    "omega_e_cm1": 2169.756,
    "omega_e_x_e_cm1": 13.28803,
    "omega_e_y_e_cm1": 0.0104109,
    "B_e_cm1": 1.931602,
    "alpha_e_cm1": 0.01750513,
    "zpe_cm1": 1081.747,
    "fundamental_cm1": 2143.0,
    "B0_cm1": 1.92253,
    "r_e_angstrom": 1.1282,
}

PROCEDENCIA_CO = {
    "fuente": "NIST CCCBDB (SRDB 101), Release 22 (May 2022), ficha de CO: tabla 'Detailed diatomic data'",
    "referencia_constantes": "2007Iri:389 (segun la tabla CCCBDB)",
    "referencia_fundamental": "1979HUB/HER (Huber & Herzberg), segun la tabla de frecuencias CCCBDB",
    "url": "https://cccbdb.nist.gov/exp2x.asp?casno=630080",
    "acceso": "2026-12-13",
}


def entrada_co_orden_superior(incluir_rotacion: bool = True) -> dict:
    """Entrada lista para niveles_moleculares_orden_superior desde CO (CCCBDB).

    Conversion exacta: 1 cm-1 = 100 * c Hz con c = 299792458 m/s.
    x_e = omega_e x_e / omega_e e y_e = omega_e y_e / omega_e (adimensionales).
    Con incluir_rotacion=False se anula B_e/alpha_e para aislar el
    intervalo vibracional puro G(1)-G(0) (truncamiento declarado).
    """
    factor = 100.0 * C_M_S
    omega_e = CO["omega_e_cm1"]
    return {
        "frecuencia_vibracion_Hz": omega_e * factor,
        "constante_anarmonicidad_xe": CO["omega_e_x_e_cm1"] / omega_e,
        "constante_y_e": CO["omega_e_y_e_cm1"] / omega_e,
        "constante_rotacional_Hz": CO["B_e_cm1"] * factor if incluir_rotacion else 0.0,
        "constante_acoplamiento_Hz": CO["alpha_e_cm1"] * factor if incluir_rotacion else 0.0,
        "constante_distorsion_centrifuga_Hz": 0.0,
        "constante_H_e_Hz": 0.0,
        "rama": "R",
        "v_inicial": 0,
        "J_inicial": 0,
    }
