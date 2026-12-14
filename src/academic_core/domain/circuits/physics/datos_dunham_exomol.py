# SPDX-License-Identifier: MIT
"""Coeficientes Dunham de CO derivados de ExoMol Li2015 (conjunto derivado declarado).

Ajuste por minimos cuadrados (declarado, no transcripcion directa) de los
niveles rovibracionales X 1Sigma+ de 12C16O del fichero de estados Li2015
(ExoMol; Zenodo 10.5281/zenodo.5716770; Li et al., ApJS 216, 15 (2015)) a
la base exacta de las ops de niveles moleculares: vibracional
suma_l A_l (v+1/2)^l (l=1..5, Chebyshev en (v+1/2) sobre v=0..12 a J=0) y
rotacional por etapas (por cada v<=9, polinomio en J(J+1) hasta grado 5
con J<=40; c1(v) lineal en (v+1/2) y c2..c5 constantes en v). Residuo
maximo del modelo completo en el dominio de ajuste (v<=9, J<=40):
0.023357047161880473 cm-1. Esto va mas alla de CCCBDB (que no publica z_e, f_e ni
L_e/M_e para ninguna especie): alimenta hasta cuarto orden. Los niveles
son relativos a (v=0, J=0); el termino constante del ajuste vibracional
se descarta (se cancela en toda diferencia de niveles).
"""

from __future__ import annotations

import math

C_CM_S = 299792458.0

PROCEDENCIA_CO_EXOMOL = {
    "fuente": "ExoMol Li2015, fichero de estados 12C-16O__Li2015.states (Zenodo 10.5281/zenodo.5716770); Li et al., ApJS 216, 15 (2015)",
    "url": "https://zenodo.org/api/records/5716770/files/12C-16O__Li2015.states.bz2/content",
    "acceso": "2026-12-14",
    "metodo": "ajuste LSQ por etapas declarado en el docstring del modulo (no transcripcion directa)",
    "residuo_max_cm1_dominio_ajuste": 0.023357047161880473,
}

# Coeficientes crudos del ajuste en cm-1 (base de la op de cuarto orden):
# A1..A5 vibracionales; BR1, BR2 rotacionales ((B1+B2*vv)*jj); RC2..RC5
# constantes en v de jj^2..jj^5.
CO_CRUDOS_CM1 = {
    "A1": 2169.8123014541247, "A2": -13.287608919094263, "A3": 0.010334211746768867, "A4": 7.931835297093227e-05, "A5": -3.431372471149893e-07,
    "BR1": 1.9312666206801752, "BR2": -0.0174969308295592,
    "RC2": -6.122274819858125e-06, "RC3": 5.211304903360853e-12, "RC4": -1.0303210754489963e-16, "RC5": 1.6624520652228184e-20,
}


def entrada_co_cuarto_orden(v_inicial: int, J_inicial: int, rama: str) -> dict:
    """Entrada lista para niveles_moleculares_cuarto_orden (CO Li2015 derivado)."""
    c = CO_CRUDOS_CM1
    nu_e_cm = c["A1"]
    factor = 100.0 * C_CM_S
    return {
        "frecuencia_vibracion_Hz": nu_e_cm * factor,
        "constante_anarmonicidad_xe": -c["A2"] / nu_e_cm,
        "constante_y_e": c["A3"] / nu_e_cm,
        "constante_z_e": c["A4"] / nu_e_cm,
        "constante_f_e": c["A5"] / nu_e_cm,
        "constante_rotacional_Hz": c["BR1"] * factor,
        "constante_acoplamiento_Hz": -c["BR2"] * factor,
        "constante_distorsion_centrifuga_Hz": -c["RC2"] * factor,
        "constante_H_e_Hz": -c["RC3"] * factor,
        "constante_L_e_Hz": -c["RC4"] * factor,
        "constante_M_e_Hz": -c["RC5"] * factor,
        "v_inicial": v_inicial,
        "J_inicial": J_inicial,
        "rama": rama,
    }


def nivel_co_cm1(v: int, J: int) -> float:
    """Nivel F(v,J) en cm-1 (relativo a (0,0)) del modelo ajustado."""
    c = CO_CRUDOS_CM1
    vv = v + 0.5
    jj = J * (J + 1)
    vib = sum(c[f"A{l}"] * vv ** l for l in range(1, 6))
    rot = ((c["BR1"] + c["BR2"] * vv) * jj + c["RC2"] * jj ** 2 + c["RC3"] * jj ** 3
           + c["RC4"] * jj ** 4 + c["RC5"] * jj ** 5)
    return vib + rot - (c["A1"] * 0.5 + c["A2"] * 0.25 + c["A3"] * 0.125
                        + c["A4"] * 0.0625 + c["A5"] * 0.03125)
