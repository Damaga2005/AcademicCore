# SPDX-License-Identifier: MIT
"""Datasets espectroscopicos diatomicos con fuente (NIST CCCBDB).

Transcripcion literal de la tabla "Experimental diatomic data" de NIST
CCCBDB (Computational Chemistry Comparison and Benchmark Database,
Release 22, May 2022, Standard Reference Database 101,
https://cccbdb.nist.gov/expdiatomicsx.asp): todas las especies neutras
con omega_e, omega_e x_e, B_e y alpha_e numericos en esa tabla (omega_e y_e
y D_e pueden faltar en la fuente; entonces valen None y la conversion a
entrada del motor usa 0.0 con truncamiento declarado). La referencia de
cada fila se conserva en su campo "referencia" (en su mayoria 2007Iri:389).
Para CO, H2, HF, HCl, N2 y O2 se incluye ademas zpe_from_fundamentals_cm1
transcrito de la ficha individual de cada molecula en CCCBDB (campo
"vibrational zero-point energy ... (from fundamental vibrations)", cuya
omega_e se cruzo con la tabla general antes de aceptarlo).

CO conserva su API previa (CO, PROCEDENCIA_CO, entrada_co_orden_superior)
con los valores de su ficha individual, verificados identicos a la tabla.
Nada de aqui se ha inventado ni ajustado.
"""

from __future__ import annotations

C_M_S = 299792458.0

# CO: ficha archivada (compatibilidad con la API previa).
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

PROCEDENCIA_TABLA = {
    "fuente": "NIST CCCBDB (SRDB 101), Release 22 (May 2022): tabla 'Experimental diatomic data'",
    "url": "https://cccbdb.nist.gov/expdiatomicsx.asp",
    "acceso": "2026-12-13",
    "nota": "Especies neutras con omega_e, omega_e x_e, B_e y alpha_e numericos; cationes/aniones excluidos; omega_e y_e y D_e None cuando la tabla los deja vacios.",
}

DIATOMICAS = {
    "Al2": {
        "nombre": "Aluminum diatomic",
        "omega_e_cm1": 285.8,
        "omega_e_x_e_cm1": 0.9,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.17127,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0008,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "AlBr": {
        "nombre": "Aluminum monobromide",
        "omega_e_cm1": 378,
        "omega_e_x_e_cm1": 1.28,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1591971,
        "D_e_cm1": 1.1285e-7,
        "alpha_e_cm1": 0.00086044,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "AlC": {
        "nombre": "Aluminum carbide",
        "omega_e_cm1": 654.836,
        "omega_e_x_e_cm1": 4.2933,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.531006,
        "D_e_cm1": 0.000001408,
        "alpha_e_cm1": 0.005147,
        "referencia": "1993Bra:2790",
        "zpe_from_fundamentals_cm1": None
    },
    "AlCl": {
        "nombre": "Aluminum monochloride",
        "omega_e_cm1": 481.7747,
        "omega_e_x_e_cm1": 2.101811,
        "omega_e_y_e_cm1": 0.0066384,
        "B_e_cm1": 0.2439301,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.001611082,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "AlF": {
        "nombre": "Aluminum monofluoride",
        "omega_e_cm1": 802.3245,
        "omega_e_x_e_cm1": 4.849915,
        "omega_e_y_e_cm1": 0.0195738,
        "B_e_cm1": 0.5524802,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.004984261,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "AlH": {
        "nombre": "aluminum monohydride",
        "omega_e_cm1": 1682.375,
        "omega_e_x_e_cm1": 29.05098,
        "omega_e_y_e_cm1": 0.247615,
        "B_e_cm1": 6.393784,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.1870527,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "AlI": {
        "nombre": "Aluminum monoiodide",
        "omega_e_cm1": 316.25,
        "omega_e_x_e_cm1": 0.981,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1176999,
        "D_e_cm1": 6.521178e-8,
        "alpha_e_cm1": 0.0005585864,
        "referencia": "1972Wys/Gor:2130-2136",
        "zpe_from_fundamentals_cm1": None
    },
    "AlO": {
        "nombre": "Aluminum monoxide",
        "omega_e_cm1": 979.4852,
        "omega_e_x_e_cm1": 7.0121,
        "omega_e_y_e_cm1": -0.00206,
        "B_e_cm1": 0.6413856,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0057796,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "AlS": {
        "nombre": "Aluminum sulfide",
        "omega_e_cm1": 617.1169,
        "omega_e_x_e_cm1": 3.331,
        "omega_e_y_e_cm1": -0.00924,
        "B_e_cm1": 0.2800368,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00178225,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "Ar2": {
        "nombre": "Argon diatomic",
        "omega_e_cm1": 29.75706,
        "omega_e_x_e_cm1": 2.20388,
        "omega_e_y_e_cm1": -0.0209,
        "B_e_cm1": 0.05975,
        "D_e_cm1": 0.00000113,
        "alpha_e_cm1": 0.00375,
        "referencia": "derived from 1976Col/Dou:1741",
        "zpe_from_fundamentals_cm1": None
    },
    "AsN": {
        "nombre": "Arsenic mononitride",
        "omega_e_cm1": 1068.54,
        "omega_e_x_e_cm1": 5.41,
        "omega_e_y_e_cm1": 0.04,
        "B_e_cm1": 0.54551,
        "D_e_cm1": 5.3e-7,
        "alpha_e_cm1": 0.003366,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "AsO": {
        "nombre": "Arsenic monoxide",
        "omega_e_cm1": 967.08,
        "omega_e_x_e_cm1": 4.85,
        "omega_e_y_e_cm1": -0.0015,
        "B_e_cm1": 0.48482,
        "D_e_cm1": 4.9e-7,
        "alpha_e_cm1": 0.003299,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "AsP": {
        "nombre": "Arsenic monophosphide",
        "omega_e_cm1": 604.02,
        "omega_e_x_e_cm1": 1.98,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1925,
        "D_e_cm1": 7.8e-8,
        "alpha_e_cm1": 0.0008,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "B2": {
        "nombre": "Boron diatomic",
        "omega_e_cm1": 1059.68,
        "omega_e_x_e_cm1": 15.66,
        "omega_e_y_e_cm1": 1.489,
        "B_e_cm1": 1.2211,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.02102,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BBr": {
        "nombre": "Boron monobromide",
        "omega_e_cm1": 684.31,
        "omega_e_x_e_cm1": 3.52,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.4894,
        "D_e_cm1": 0.000001,
        "alpha_e_cm1": 0.0035,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "BCl": {
        "nombre": "boron monochloride",
        "omega_e_cm1": 840.2947,
        "omega_e_x_e_cm1": 5.4917,
        "omega_e_y_e_cm1": 0.02995,
        "B_e_cm1": 0.6842822,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00681236,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BF": {
        "nombre": "Boron monofluoride",
        "omega_e_cm1": 1402.159,
        "omega_e_x_e_cm1": 11.82106,
        "omega_e_y_e_cm1": 0.051595,
        "B_e_cm1": 1.516744,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01904848,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BH": {
        "nombre": "Boron monohydride",
        "omega_e_cm1": 2366.729,
        "omega_e_x_e_cm1": 49.33983,
        "omega_e_y_e_cm1": 0.36227,
        "B_e_cm1": 12.02575,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.421565,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BN": {
        "nombre": "boron nitride",
        "omega_e_cm1": 1514.6,
        "omega_e_x_e_cm1": 12.3,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 1.666,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.025,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BO": {
        "nombre": "boron monoxide",
        "omega_e_cm1": 1885.286,
        "omega_e_x_e_cm1": 11.694,
        "omega_e_y_e_cm1": -0.00952,
        "B_e_cm1": 1.78111,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.016516,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BS": {
        "nombre": "boron sulfide",
        "omega_e_cm1": 1179.91,
        "omega_e_x_e_cm1": 6.25,
        "omega_e_y_e_cm1": -0.0083,
        "B_e_cm1": 0.79478,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00578,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BeH": {
        "nombre": "beryllium monohydride",
        "omega_e_cm1": 2061.235,
        "omega_e_x_e_cm1": 37.32666,
        "omega_e_y_e_cm1": 0.084,
        "B_e_cm1": 10.31992,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.3084176,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BeO": {
        "nombre": "beryllium oxide",
        "omega_e_cm1": 1457.09,
        "omega_e_x_e_cm1": 11.311,
        "omega_e_y_e_cm1": 0.0143,
        "B_e_cm1": 1.5847,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01784,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "BeS": {
        "nombre": "beryllium sulfide",
        "omega_e_cm1": 997.94,
        "omega_e_x_e_cm1": 6.137,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.79059,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00664,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "C2": {
        "nombre": "Carbon diatomic",
        "omega_e_cm1": 1855.066,
        "omega_e_x_e_cm1": 13.6007,
        "omega_e_y_e_cm1": -0.116,
        "B_e_cm1": 1.820053,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0179143,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CBr": {
        "nombre": "Carbon monobromide",
        "omega_e_cm1": 727.9894,
        "omega_e_x_e_cm1": 3.9518,
        "omega_e_y_e_cm1": 0.00904,
        "B_e_cm1": 0.491221,
        "D_e_cm1": 8.31e-7,
        "alpha_e_cm1": 0.00415328,
        "referencia": "1997Mar/Sea:413",
        "zpe_from_fundamentals_cm1": None
    },
    "CCl": {
        "nombre": "carbon monochloride",
        "omega_e_cm1": 876.8975,
        "omega_e_x_e_cm1": 5.44698,
        "omega_e_y_e_cm1": 0.02607,
        "B_e_cm1": 0.697137,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00685277,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CF": {
        "nombre": "Fluoromethylidyne",
        "omega_e_cm1": 1307.93,
        "omega_e_x_e_cm1": 11.08,
        "omega_e_y_e_cm1": 0.093,
        "B_e_cm1": 1.41626,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01844,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CH": {
        "nombre": "Methylidyne",
        "omega_e_cm1": 2860.751,
        "omega_e_x_e_cm1": 64.4387,
        "omega_e_y_e_cm1": 0.3634,
        "B_e_cm1": 14.45988,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.53654,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CN": {
        "nombre": "Cyano radical",
        "omega_e_cm1": 2068.648,
        "omega_e_x_e_cm1": 13.0971,
        "omega_e_y_e_cm1": -0.0124,
        "B_e_cm1": 1.899783,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.017372,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CO": {
        "nombre": "Carbon monoxide",
        "omega_e_cm1": 2169.756,
        "omega_e_x_e_cm1": 13.28803,
        "omega_e_y_e_cm1": 0.0104109,
        "B_e_cm1": 1.931602,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01750513,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": 1071.6
    },
    "CP": {
        "nombre": "Carbon monophosphide",
        "omega_e_cm1": 1239.799,
        "omega_e_x_e_cm1": 6.833769,
        "omega_e_y_e_cm1": -0.0013769,
        "B_e_cm1": 0.7988678,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00596933,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CS": {
        "nombre": "carbon monosulfide",
        "omega_e_cm1": 1285.155,
        "omega_e_x_e_cm1": 6.502605,
        "omega_e_y_e_cm1": 0.0038873,
        "B_e_cm1": 0.8200436,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.005918345,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CSe": {
        "nombre": "Carbon monoselenide",
        "omega_e_cm1": 1035.36,
        "omega_e_x_e_cm1": 4.86,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.575,
        "D_e_cm1": 7.1e-7,
        "alpha_e_cm1": 0.00379,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "Ca2": {
        "nombre": "Calcium diatomic",
        "omega_e_cm1": 64.928,
        "omega_e_x_e_cm1": 1.0651,
        "omega_e_y_e_cm1": 0.00259,
        "B_e_cm1": 0.046113,
        "D_e_cm1": 9.52e-8,
        "alpha_e_cm1": 0.0007028,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "CaS": {
        "nombre": "Calcium sulfide",
        "omega_e_cm1": 462.273,
        "omega_e_x_e_cm1": 1.7926,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.176683,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0008393,
        "referencia": "2002Mel/Cox:8271",
        "zpe_from_fundamentals_cm1": None
    },
    "Cl2": {
        "nombre": "Chlorine diatomic",
        "omega_e_cm1": 559.751,
        "omega_e_x_e_cm1": 2.69427,
        "omega_e_y_e_cm1": -0.0033253,
        "B_e_cm1": 0.24415,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.001516,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "ClF": {
        "nombre": "Chlorine monofluoride",
        "omega_e_cm1": 783.4534,
        "omega_e_x_e_cm1": 4.9487,
        "omega_e_y_e_cm1": -0.0176,
        "B_e_cm1": 0.5164805,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0043385,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "ClO": {
        "nombre": "Monochlorine monoxide",
        "omega_e_cm1": 853.6427,
        "omega_e_x_e_cm1": 5.518278,
        "omega_e_y_e_cm1": -0.01256,
        "B_e_cm1": 0.623458,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.005935713,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "CuF": {
        "nombre": "Copper monofluoride",
        "omega_e_cm1": 622.65,
        "omega_e_x_e_cm1": 3.95,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.3794029,
        "D_e_cm1": 5.63e-7,
        "alpha_e_cm1": 0.0032298,
        "referencia": "1979HUB/HER",
        "zpe_from_fundamentals_cm1": None
    },
    "D2": {
        "nombre": "Deuterium diatomic",
        "omega_e_cm1": 3115.5,
        "omega_e_x_e_cm1": 61.82,
        "omega_e_y_e_cm1": 0.562,
        "B_e_cm1": 30.4436,
        "D_e_cm1": None,
        "alpha_e_cm1": 1.0786,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "DCl": {
        "nombre": "Hydrochloric acid-d",
        "omega_e_cm1": 2145.133,
        "omega_e_x_e_cm1": 27.15926,
        "omega_e_y_e_cm1": 0.07993137,
        "B_e_cm1": 5.448784,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.1132345,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "DO": {
        "nombre": "Hydroxyl-d",
        "omega_e_cm1": 2720.24,
        "omega_e_x_e_cm1": 44.055,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 10.0209,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.2757,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "F2": {
        "nombre": "Fluorine diatomic",
        "omega_e_cm1": 916.929,
        "omega_e_x_e_cm1": 11.3221,
        "omega_e_y_e_cm1": -0.10572,
        "B_e_cm1": 0.889294,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0125952,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "FO": {
        "nombre": "Oxygen monofluoride",
        "omega_e_cm1": 1053.014,
        "omega_e_x_e_cm1": 9.919395,
        "omega_e_y_e_cm1": -0.06095684,
        "B_e_cm1": 1.058708,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01329513,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "GaBr": {
        "nombre": "Gallium monobromide",
        "omega_e_cm1": 266.661,
        "omega_e_x_e_cm1": 0.658,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.08279343,
        "D_e_cm1": 3.192475e-8,
        "alpha_e_cm1": 0.0003278268,
        "referencia": "NISTDiatomics",
        "zpe_from_fundamentals_cm1": None
    },
    "GaCl": {
        "nombre": "Gallium monochloride",
        "omega_e_cm1": 365.3,
        "omega_e_x_e_cm1": 1.2,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1499045,
        "D_e_cm1": 1.01e-7,
        "alpha_e_cm1": 0.0007936,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "GaF": {
        "nombre": "Gallium monofluoride",
        "omega_e_cm1": 622.2,
        "omega_e_x_e_cm1": 3.2,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.3595161,
        "D_e_cm1": 5e-7,
        "alpha_e_cm1": 0.0028642,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "GaH": {
        "nombre": "Gallium monohydride",
        "omega_e_cm1": 1604.52,
        "omega_e_x_e_cm1": 28.77,
        "omega_e_y_e_cm1": 0.36,
        "B_e_cm1": 6.137,
        "D_e_cm1": 0.000342,
        "alpha_e_cm1": 0.181,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "GeCl": {
        "nombre": "Germanium monochloride",
        "omega_e_cm1": 405.79,
        "omega_e_x_e_cm1": 1.569,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1516787,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0007538549,
        "referencia": "2008Tan/Hon:369",
        "zpe_from_fundamentals_cm1": None
    },
    "GeF": {
        "nombre": "Germanium monofluoride",
        "omega_e_cm1": 665.67,
        "omega_e_x_e_cm1": 3.15,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.36578,
        "D_e_cm1": 4.47,
        "alpha_e_cm1": 0.002675,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "GeH": {
        "nombre": "germylidene",
        "omega_e_cm1": 1833.77,
        "omega_e_x_e_cm1": 37,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 6.725,
        "D_e_cm1": 0.000326,
        "alpha_e_cm1": 0.1916,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "GeO": {
        "nombre": "Germanium monoxide",
        "omega_e_cm1": 985.5,
        "omega_e_x_e_cm1": 4.29,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.4856962,
        "D_e_cm1": 4.72e-7,
        "alpha_e_cm1": 0.0030756,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "GeS": {
        "nombre": "Germanium monosulfide",
        "omega_e_cm1": 579.2035,
        "omega_e_x_e_cm1": 1.687161,
        "omega_e_y_e_cm1": 0.000546407,
        "B_e_cm1": 0.1897855,
        "D_e_cm1": 8.150555e-8,
        "alpha_e_cm1": 0.0007685932,
        "referencia": "2001She/Kri:25",
        "zpe_from_fundamentals_cm1": None
    },
    "GeSe": {
        "nombre": "Germanium monoselenide",
        "omega_e_cm1": 408.7,
        "omega_e_x_e_cm1": 1.36,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.09634051,
        "D_e_cm1": 2.2071e-8,
        "alpha_e_cm1": 0.00028904,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "H2": {
        "nombre": "Hydrogen diatomic",
        "omega_e_cm1": 4401.213,
        "omega_e_x_e_cm1": 121.336,
        "omega_e_y_e_cm1": 0.8129,
        "B_e_cm1": 60.853,
        "D_e_cm1": None,
        "alpha_e_cm1": 3.0622,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": 2080.6
    },
    "HCl": {
        "nombre": "Hydrogen chloride",
        "omega_e_cm1": 2990.925,
        "omega_e_x_e_cm1": 52.79996,
        "omega_e_y_e_cm1": 0.21803,
        "B_e_cm1": 10.5933,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.3069985,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": 1443
    },
    "HD": {
        "nombre": "Deuterium hydride",
        "omega_e_cm1": 3813.15,
        "omega_e_x_e_cm1": 91.65,
        "omega_e_y_e_cm1": 0.723,
        "B_e_cm1": 45.655,
        "D_e_cm1": None,
        "alpha_e_cm1": 1.986,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "HF": {
        "nombre": "Hydrogen fluoride",
        "omega_e_cm1": 4138.385,
        "omega_e_x_e_cm1": 89.94319,
        "omega_e_y_e_cm1": 0.924488,
        "B_e_cm1": 20.95371,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.7933704,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": 1980.7
    },
    "HI": {
        "nombre": "Hydrogen iodide",
        "omega_e_cm1": 2309.014,
        "omega_e_x_e_cm1": 39.6435,
        "omega_e_y_e_cm1": -0.02,
        "B_e_cm1": 6.426365,
        "D_e_cm1": 0.0002069,
        "alpha_e_cm1": 0.16886,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "HS": {
        "nombre": "Mercapto radical",
        "omega_e_cm1": 2696.248,
        "omega_e_x_e_cm1": 48.742,
        "omega_e_y_e_cm1": 0.1124,
        "B_e_cm1": 9.600247,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.2799,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "I2": {
        "nombre": "Iodine diatomic",
        "omega_e_cm1": 214.502,
        "omega_e_x_e_cm1": 0.6147,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.037372,
        "D_e_cm1": 4.25e-9,
        "alpha_e_cm1": 0.0001138,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "IBr": {
        "nombre": "Iodine monobromide",
        "omega_e_cm1": 268.64,
        "omega_e_x_e_cm1": 0.814,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.0568325,
        "D_e_cm1": 1.02e-8,
        "alpha_e_cm1": 0.0001969,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "ICl": {
        "nombre": "Iodine monochloride",
        "omega_e_cm1": 384.29,
        "omega_e_x_e_cm1": 1.501,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1141587,
        "D_e_cm1": 4.03e-8,
        "alpha_e_cm1": 0.0005354,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "IF": {
        "nombre": "Iodine monofluoride",
        "omega_e_cm1": 610.24,
        "omega_e_x_e_cm1": 3.123,
        "omega_e_y_e_cm1": -0.00347,
        "B_e_cm1": 0.27971,
        "D_e_cm1": 2.37e-7,
        "alpha_e_cm1": 0.001873,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "K2": {
        "nombre": "Potassium diatomic",
        "omega_e_cm1": 92.021,
        "omega_e_x_e_cm1": 0.2829,
        "omega_e_y_e_cm1": -0.002055,
        "B_e_cm1": 0.056743,
        "D_e_cm1": 8.63e-8,
        "alpha_e_cm1": 0.000165,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "KBr": {
        "nombre": "Potassium Bromide",
        "omega_e_cm1": 213,
        "omega_e_x_e_cm1": 0.8,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.08122109,
        "D_e_cm1": 4.4619e-8,
        "alpha_e_cm1": 0.00040481,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "KCl": {
        "nombre": "Potassium Chloride",
        "omega_e_cm1": 281,
        "omega_e_x_e_cm1": 1.3,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1286348,
        "D_e_cm1": 1.0874,
        "alpha_e_cm1": 0.0007899,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "KI": {
        "nombre": "Potassium Iodide",
        "omega_e_cm1": 186.53,
        "omega_e_x_e_cm1": 0.574,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.06087473,
        "D_e_cm1": 2.5934e-8,
        "alpha_e_cm1": 0.00026776,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "Li2": {
        "nombre": "Lithium diatomic",
        "omega_e_cm1": 351.4066,
        "omega_e_x_e_cm1": 2.58324,
        "omega_e_y_e_cm1": -0.005832,
        "B_e_cm1": 0.6725297,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0070461,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "LiCl": {
        "nombre": "lithium chloride",
        "omega_e_cm1": 642.9545,
        "omega_e_x_e_cm1": 4.47253,
        "omega_e_y_e_cm1": 0.020118,
        "B_e_cm1": 0.7065225,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00801019,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "LiF": {
        "nombre": "lithium fluoride",
        "omega_e_cm1": 910.5727,
        "omega_e_x_e_cm1": 8.207956,
        "omega_e_y_e_cm1": 0.569166,
        "B_e_cm1": 1.345257,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.02028749,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "LiH": {
        "nombre": "Lithium Hydride",
        "omega_e_cm1": 1405.498,
        "omega_e_x_e_cm1": 23.1679,
        "omega_e_y_e_cm1": 0.170928,
        "B_e_cm1": 7.513731,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.2163911,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "LiI": {
        "nombre": "Lithium Iodide",
        "omega_e_cm1": 498.1,
        "omega_e_x_e_cm1": 3.3,
        "omega_e_y_e_cm1": 0.08,
        "B_e_cm1": 0.5130686,
        "D_e_cm1": 0.000001448,
        "alpha_e_cm1": -0.005099861,
        "referencia": "Webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "LiO": {
        "nombre": "lithium oxide",
        "omega_e_cm1": 814.62,
        "omega_e_x_e_cm1": 7.78,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 1.212829,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01789898,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "Mg2": {
        "nombre": "Magnesium diatomic",
        "omega_e_cm1": 51.121,
        "omega_e_x_e_cm1": 1.645,
        "omega_e_y_e_cm1": 0.01624,
        "B_e_cm1": 0.09287,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.003776,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "MgH": {
        "nombre": "magnesium monohydride",
        "omega_e_cm1": 1492.776,
        "omega_e_x_e_cm1": 29.84682,
        "omega_e_y_e_cm1": -0.30481,
        "B_e_cm1": 5.825523,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.1772981,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "MgO": {
        "nombre": "magnesium oxide",
        "omega_e_cm1": 785.2183,
        "omega_e_x_e_cm1": 5.1327,
        "omega_e_y_e_cm1": 0.01649,
        "B_e_cm1": 0.5748414,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0053223,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "MgS": {
        "nombre": "magnesium sulfide",
        "omega_e_cm1": 528.74,
        "omega_e_x_e_cm1": 2.704,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.26797,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00176,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "N2": {
        "nombre": "Nitrogen diatomic",
        "omega_e_cm1": 2358.57,
        "omega_e_x_e_cm1": 14.324,
        "omega_e_y_e_cm1": -0.00226,
        "B_e_cm1": 1.998241,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.017318,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": 1165
    },
    "NBr": {
        "nombre": "nitrogen monobromide",
        "omega_e_cm1": 691.75,
        "omega_e_x_e_cm1": 4.71,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.444,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.004,
        "referencia": "1992Ser/Win:247",
        "zpe_from_fundamentals_cm1": None
    },
    "NCl": {
        "nombre": "nitrogen monochloride",
        "omega_e_cm1": 827.9576,
        "omega_e_x_e_cm1": 5.30015,
        "omega_e_y_e_cm1": -0.0048,
        "B_e_cm1": 0.6497674,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00641432,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NF": {
        "nombre": "nitrogen fluoride",
        "omega_e_cm1": 1141.37,
        "omega_e_x_e_cm1": 8.99,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 1.205679,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.014889,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NH": {
        "nombre": "Imidogen",
        "omega_e_cm1": 3282.721,
        "omega_e_x_e_cm1": 79.0415,
        "omega_e_y_e_cm1": 0.3668,
        "B_e_cm1": 16.66792,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.650379,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NH3NH3": {
        "nombre": "Ammonia Dimer",
        "omega_e_cm1": 567.9,
        "omega_e_x_e_cm1": 1.97,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.18476,
        "D_e_cm1": 7.8e-8,
        "alpha_e_cm1": 0.00082,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "NO": {
        "nombre": "Nitric oxide",
        "omega_e_cm1": 1904.135,
        "omega_e_x_e_cm1": 14.08836,
        "omega_e_y_e_cm1": 0.0100467,
        "B_e_cm1": 1.704888,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.01754158,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NS": {
        "nombre": "Mononitrogen monosulfide",
        "omega_e_cm1": 1218.7,
        "omega_e_x_e_cm1": 7.28,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.772379,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.006284114,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NSe": {
        "nombre": "Nitrogen monoselenide",
        "omega_e_cm1": 956.81,
        "omega_e_x_e_cm1": 5.64,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.5182,
        "D_e_cm1": 6.5e-7,
        "alpha_e_cm1": 0.004,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "Na2": {
        "nombre": "Sodium diatomic",
        "omega_e_cm1": 159.0855,
        "omega_e_x_e_cm1": 0.7086557,
        "omega_e_y_e_cm1": -0.004632416,
        "B_e_cm1": 0.1547354,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.000863753,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NaCl": {
        "nombre": "Sodium Chloride",
        "omega_e_cm1": 364.6842,
        "omega_e_x_e_cm1": 1.776085,
        "omega_e_y_e_cm1": 0.0059369,
        "B_e_cm1": 0.218063,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.001624788,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NaF": {
        "nombre": "sodium fluoride",
        "omega_e_cm1": 535.658,
        "omega_e_x_e_cm1": 3.57523,
        "omega_e_y_e_cm1": 0.018453,
        "B_e_cm1": 0.4369015,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.004559178,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NaH": {
        "nombre": "sodium hydride",
        "omega_e_cm1": 1171.968,
        "omega_e_x_e_cm1": 19.703,
        "omega_e_y_e_cm1": 0.175,
        "B_e_cm1": 4.90327,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.137,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "NaI": {
        "nombre": "Sodium Iodide",
        "omega_e_cm1": 258,
        "omega_e_x_e_cm1": 1,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1178056,
        "D_e_cm1": 9.734e-8,
        "alpha_e_cm1": 0.0006477,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "NaLi": {
        "nombre": "lithium sodium",
        "omega_e_cm1": 256.5412,
        "omega_e_x_e_cm1": 1.622712,
        "omega_e_y_e_cm1": -0.004946511,
        "B_e_cm1": 0.375862,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.003146547,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "O2": {
        "nombre": "Oxygen diatomic",
        "omega_e_cm1": 1580.161,
        "omega_e_x_e_cm1": 11.95127,
        "omega_e_y_e_cm1": 0.0458489,
        "B_e_cm1": 1.44562,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0159305,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": 778.2
    },
    "OH": {
        "nombre": "Hydroxyl radical",
        "omega_e_cm1": 3737.761,
        "omega_e_x_e_cm1": 84.8813,
        "omega_e_y_e_cm1": 0.5409,
        "B_e_cm1": 18.9108,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.7242,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "P2": {
        "nombre": "Phosphorus diatomic",
        "omega_e_cm1": 780.77,
        "omega_e_x_e_cm1": 2.835,
        "omega_e_y_e_cm1": -0.00462,
        "B_e_cm1": 0.30362,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00149,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "PBr": {
        "nombre": "Phosphorus monobromide",
        "omega_e_cm1": 458.35,
        "omega_e_x_e_cm1": 1.6,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.16067,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00069,
        "referencia": "1979Col:1051",
        "zpe_from_fundamentals_cm1": None
    },
    "PCl": {
        "nombre": "phosphorus chloride",
        "omega_e_cm1": 551.384,
        "omega_e_x_e_cm1": 2.22594,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.252874,
        "D_e_cm1": 2.124e-7,
        "alpha_e_cm1": 0.00151188,
        "referencia": "1985Kan/Yam:4945",
        "zpe_from_fundamentals_cm1": None
    },
    "PF": {
        "nombre": "phosphorus monofluoride",
        "omega_e_cm1": 846.75,
        "omega_e_x_e_cm1": 4.489,
        "omega_e_y_e_cm1": 0.019,
        "B_e_cm1": 0.5667427,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00456,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "PH": {
        "nombre": "phosphorus monohydride",
        "omega_e_cm1": 2363.773,
        "omega_e_x_e_cm1": 43.9074,
        "omega_e_y_e_cm1": 0.1059,
        "B_e_cm1": 8.53904,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.253387,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "PN": {
        "nombre": "Phosphorus mononitride",
        "omega_e_cm1": 1336.948,
        "omega_e_x_e_cm1": 6.8958,
        "omega_e_y_e_cm1": -0.00605,
        "B_e_cm1": 0.7864844,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0055337,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "PO": {
        "nombre": "Phosphorus monoxide",
        "omega_e_cm1": 1233.34,
        "omega_e_x_e_cm1": 6.56,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.7332237,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.005466162,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "S2": {
        "nombre": "Sulfur diatomic",
        "omega_e_cm1": 725.7102,
        "omega_e_x_e_cm1": 2.8582,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.2953952,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00159754,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SF": {
        "nombre": "Monosulfur monofluoride",
        "omega_e_cm1": 837.6418,
        "omega_e_x_e_cm1": 4.46953,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.555173,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.004459,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SO": {
        "nombre": "Sulfur monoxide",
        "omega_e_cm1": 1150.791,
        "omega_e_x_e_cm1": 6.4096,
        "omega_e_y_e_cm1": 0.01306,
        "B_e_cm1": 0.7208221,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.005750797,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SbF": {
        "nombre": "Antimony monofluoride",
        "omega_e_cm1": 605,
        "omega_e_x_e_cm1": 2.6,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.2792,
        "D_e_cm1": 2.3e-7,
        "alpha_e_cm1": 0.002,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "SbN": {
        "nombre": "Antimony nitride",
        "omega_e_cm1": 864.8,
        "omega_e_x_e_cm1": 4.75,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.3988,
        "D_e_cm1": 5.7e-7,
        "alpha_e_cm1": 0.0026,
        "referencia": "1978Jen/Dau:30",
        "zpe_from_fundamentals_cm1": None
    },
    "ScF": {
        "nombre": "Scandium monofluoride",
        "omega_e_cm1": 735.6,
        "omega_e_x_e_cm1": 3.8,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.395,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00266,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "ScO": {
        "nombre": "Scandium monoxide",
        "omega_e_cm1": 964.9,
        "omega_e_x_e_cm1": 4.2,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.51343,
        "D_e_cm1": 5.85e-7,
        "alpha_e_cm1": 0.0033,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "SeO": {
        "nombre": "Selenium monoxide",
        "omega_e_cm1": 914.69,
        "omega_e_x_e_cm1": 4.52,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.4655,
        "D_e_cm1": 5e-7,
        "alpha_e_cm1": 0.00323,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "Si2": {
        "nombre": "Silicon diatomic",
        "omega_e_cm1": 510.98,
        "omega_e_x_e_cm1": 2.02,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.239,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00135,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiBr": {
        "nombre": "Silicon monobromide",
        "omega_e_cm1": 424.14,
        "omega_e_x_e_cm1": 1.41,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1671,
        "D_e_cm1": 1.2e-7,
        "alpha_e_cm1": 0.0008,
        "referencia": "1981Bos/LeB:787",
        "zpe_from_fundamentals_cm1": None
    },
    "SiCl": {
        "nombre": "Clorosilylidyne",
        "omega_e_cm1": 535.59,
        "omega_e_x_e_cm1": 2.1757,
        "omega_e_y_e_cm1": 0.00604,
        "B_e_cm1": 0.256103,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.0015817,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiF": {
        "nombre": "silicon monofluoride",
        "omega_e_cm1": 857.3251,
        "omega_e_x_e_cm1": 4.83419,
        "omega_e_y_e_cm1": 0.019807,
        "B_e_cm1": 0.5812573,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00503859,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiH": {
        "nombre": "Silylidyne",
        "omega_e_cm1": 2042.523,
        "omega_e_x_e_cm1": 36.0552,
        "omega_e_y_e_cm1": 0.1254,
        "B_e_cm1": 7.503898,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.21814,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiN": {
        "nombre": "Silicon nitride",
        "omega_e_cm1": 1151.284,
        "omega_e_x_e_cm1": 6.455,
        "omega_e_y_e_cm1": -0.0069,
        "B_e_cm1": 0.730927,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.005685,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiO": {
        "nombre": "Silicon monoxide",
        "omega_e_cm1": 1241.544,
        "omega_e_x_e_cm1": 5.97437,
        "omega_e_y_e_cm1": 0.006090213,
        "B_e_cm1": 0.726752,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00503784,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiS": {
        "nombre": "silicon monosulfide",
        "omega_e_cm1": 749.6456,
        "omega_e_x_e_cm1": 2.586232,
        "omega_e_y_e_cm1": 0.001048392,
        "B_e_cm1": 0.3035279,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.00147313,
        "referencia": "2007Iri:389",
        "zpe_from_fundamentals_cm1": None
    },
    "SiSe": {
        "nombre": "Silicon Monoselenide",
        "omega_e_cm1": 580,
        "omega_e_x_e_cm1": 1.78,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.1920117,
        "D_e_cm1": 8.42e-8,
        "alpha_e_cm1": 0.0007767,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "Te2": {
        "nombre": "Tellurium diatomic",
        "omega_e_cm1": 247.07,
        "omega_e_x_e_cm1": 0.5148,
        "omega_e_y_e_cm1": -0.00055,
        "B_e_cm1": 0.039681,
        "D_e_cm1": None,
        "alpha_e_cm1": 0.000106,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "TeO": {
        "nombre": "Tellurium monoxide",
        "omega_e_cm1": 797.11,
        "omega_e_x_e_cm1": 4,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.3554,
        "D_e_cm1": 2.7e-7,
        "alpha_e_cm1": 0.00237,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "TiO": {
        "nombre": "Titanium monoxide",
        "omega_e_cm1": 1009.02,
        "omega_e_x_e_cm1": 4.498,
        "omega_e_y_e_cm1": -0.0107,
        "B_e_cm1": 0.53541,
        "D_e_cm1": 6.03e-7,
        "alpha_e_cm1": 0.00301,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "VO": {
        "nombre": "Vanadium monoxide",
        "omega_e_cm1": 1011.3,
        "omega_e_x_e_cm1": 4.86,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.54825,
        "D_e_cm1": 6e-7,
        "alpha_e_cm1": 0.00352,
        "referencia": "webbook",
        "zpe_from_fundamentals_cm1": None
    },
    "ZnS": {
        "nombre": "Zinc sulfide",
        "omega_e_cm1": 459,
        "omega_e_x_e_cm1": 2.09,
        "omega_e_y_e_cm1": None,
        "B_e_cm1": 0.0038372,
        "D_e_cm1": 1.279952e-7,
        "alpha_e_cm1": 0.001085484,
        "referencia": "2009Zac/Ziu:213",
        "zpe_from_fundamentals_cm1": None
    }
}


def _entrada_desde(cm: dict, incluir_rotacion: bool = True) -> dict:
    factor = 100.0 * C_M_S
    omega_e = cm["omega_e_cm1"]
    def _nz(valor):  # None en la fuente -> 0.0 declarado en la conversion
        return 0.0 if valor is None else float(valor)
    return {
        "frecuencia_vibracion_Hz": omega_e * factor,
        "constante_anarmonicidad_xe": cm["omega_e_x_e_cm1"] / omega_e,
        "constante_y_e": _nz(cm.get("omega_e_y_e_cm1")) / omega_e,
        "constante_rotacional_Hz": cm["B_e_cm1"] * factor if incluir_rotacion else 0.0,
        "constante_acoplamiento_Hz": cm["alpha_e_cm1"] * factor if incluir_rotacion else 0.0,
        "constante_distorsion_centrifuga_Hz": _nz(cm.get("D_e_cm1")) * factor if incluir_rotacion else 0.0,
        "constante_H_e_Hz": 0.0,
        "rama": "R",
        "v_inicial": 0,
        "J_inicial": 0,
    }


def entrada_co_orden_superior(incluir_rotacion: bool = True) -> dict:
    """Entrada para niveles_moleculares_orden_superior desde el CO archivado."""
    return _entrada_desde(CO, incluir_rotacion=incluir_rotacion)


#: constantes rotacionales de la fuente que no pueden ser correctas: no se usan (la tabla no se retoca)
ROTACION_NO_FIABLE = {
    "ZnS": "B_e = 0,0038372 cm-1 implicaría un enlace Zn-S de unos 14 Å",
}

#: D_e de la fuente unas 1e7 veces mayor que la relación de Kratzer 4*B_e^3/omega_e^2:
#: no puede ser la distorsión centrífuga; la conversión la trata como ausente (0.0)
DISTORSION_NO_FIABLE = ("GeF", "KCl")


def entrada_diatomica_orden_superior(formula: str, incluir_rotacion: bool = True) -> dict:
    """Entrada para el motor desde cualquier especie de DIATOMICAS (clave normalizada)."""
    if incluir_rotacion and formula in ROTACION_NO_FIABLE:
        raise ValueError(f"{formula}: {ROTACION_NO_FIABLE[formula]}; use incluir_rotacion=False")
    cm = DIATOMICAS[formula]
    if formula in DISTORSION_NO_FIABLE:
        cm = {**cm, "D_e_cm1": None}
    return _entrada_desde(cm, incluir_rotacion=incluir_rotacion)


def formulas_disponibles() -> list[str]:
    return sorted(DIATOMICAS)
