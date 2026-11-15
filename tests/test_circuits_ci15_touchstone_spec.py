# SPDX-License-Identifier: MIT
"""CI-15 3.ª pasada: los **ejemplos de la propia especificación Touchstone 2.0** (IBIS Open Forum,
`touchstone_ver2_0.pdf`, ejemplos 5–14 y 16–20) como entradas externas.

Oráculos: lo que dice el texto de la especificación sobre cada ejemplo (puertas, parámetro,
número de frecuencias y de datos de ruido), `scikit-rf` para los de parámetros S de la v1, y la
coherencia entre ejemplos (el 17 es el 19 con la línea `[Two-Port Data Order]`).

Límites: los ejemplos 1–4 y 15 no se usan (el PDF los trocea con otras secciones o son una plantilla
sin datos); el 16 es de modo mixto (no soportado, se rehúsa); los ejemplos 19 y 20 son de la v2 con 2
puertas **sin** `[Two-Port Data Order]`, que la propia especificación declara obligatorio: se
rehúsan a propósito (con el orden 12/21 intercambiado la red sería otra) y se prueba que con la línea
añadida dan la red del ejemplo 17. Son 15 ficheros, no una muestra de lo que hay en el mundo.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits import touchstone as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

SPEC_EJEMPLOS = {
 "5": "! 4-port S-parameter data\n! Default impedance is overridden by the [Reference] keyword arguments\n! Data cannot be represented using 1.0 syntax\n[Version] 2.0\n# GHz S MA R 50\n[Number of Ports] 4\n[Number of Frequencies] 1\n[Reference] 50 75 0.01 0.01\n[Matrix Format] Full\n[Network Data]\n5.00000 0.60 161.24 0.40 -42.20 0.42 -66.58 0.53 -79.34 !row 1\n        0.40 -42.20 0.60 161.20 0.53 -79.34 0.42 -66.58 !row 2\n        0.42 -66.58 0.53 -79.34 0.60 161.24 0.40 -42.20 !row 3\n        0.53 -79.34 0.42 -66.58 0.40 -42.20 0.60 161.24 !row 4\n",
 "6": "! 4-port S-parameter data\n! Default impedance is overridden by the [Reference] keyword arguments\n! Note that [Reference] arguments are split across two lines\n! Data cannot be represented using 1.0 syntax\n[Version] 2.0\n# GHz S MA R 50\n[Number of Ports] 4\n[Number of Frequencies] 1\n[Reference] 50 75\n0.01 0.01\n[Matrix Format] Lower\n[Network Data]\n5.00000 0.60 161.24                                     !row 1\n        0.40 -42.20 0.60 161.20                         !row 2\n        0.42 -66.58 0.53 -79.34 0.60 161.24             !row 3\n        0.53 -79.34 0.42 -66.58 0.40 -42.20 0.60 161.24 !row 4\n",
 "7": "!1-port Z-parameter file, multiple frequency points\n[Version] 2.0\n# MHz Z MA\n[Number of Ports] 1\n[Number of Frequencies] 5\n[Reference] 20.0\n[Network Data]\n!freq  magZ11 angZ11\n100    74.25   -4\n200    60      -22\n300    53.025  -45\n400    30      -62\n500    0.75    -89\n",
 "8": "!1-port S-parameter file, single frequency point\n# MHz S MA R 50\n!freq magS11 angS11\n2.000 0.894  -12.136\n",
 "9": "!1-port Z-parameter file, multiple frequency points\n# MHz Z MA R 75\n!freq  magZ11 angZ11\n100    0.99   -4\n200    0.80   -22\n300    0.707  -45\n400    0.40   -62\n500    0.01   -89\n",
 "10": "!1-port Z-parameter file, multiple frequency points\n[Version] 2.0\n# MHz Z MA\n[Number of Ports] 1\n[Number of Frequencies] 5\n[Reference] 20.0\n[Network Data]\n!freq  magZ11 angZ11\n100    74.25   -4\n200    60      -22\n300    53.025  -45\n400    30      -62\n500    0.75    -89\n",
 "11": "!2-port H-parameter file, single frequency point\n# kHz H MA R 1\n! freq magH11 angH11 magH21 angH21 magH12 angH12 magH22 angH22\n2 .95 -26 3.57 157 .04 76 .66 -14\n",
 "12": "!2-port H-parameter file, single frequency point\n[Version 2.0]\n# kHz H MA R 1\n[Number of Ports] 2\n[Two-Port Data Order] 21_12\n[Number of Frequencies] 1\n[Matrix Format] Full\n[Network Data]\n! freq magH11 angH11 magH21 angH21 magH12 angH12 magH22 angH22\n2 .95 -26 3.57 157 .04 76 .66 -14\n",
 "13": "!2-port S-parameter file, three frequency points\n# GHz S RI R 50.0\n!freq  ReS11  ImS11    ReS21   ImS21   ReS12   ImS12  ReS22   ImS22\n1.0000 0.3926 -0.1211 -0.0003 -0.0021 -0.0003 -0.0021 0.3926 -0.1211\n2.0000 0.3517 -0.3054 -0.0096 -0.0298 -0.0096 -0.0298 0.3517 -0.3054\n10.000 0.3419  0.3336 -0.0134  0.0379 -0.0134  0.0379 0.3419  0.3336\n",
 "14": "! 4-port S-parameter data, taken at three frequency points\n! note that data points need not be aligned\n# GHz S MA R 50\n5.00000 0.60 161.24 0.40 -42.20 0.42 -66.58 0.53 -79.34 !row 1\n        0.40 -42.20 0.60 161.20 0.53 -79.34 0.42 -66.58 !row 2\n        0.42 -66.58 0.53 -79.34 0.60 161.24 0.40 -42.20 !row 3\n        0.53 -79.34 0.42 -66.58 0.40 -42.20 0.60 161.24 !row 4\n\n6.00000 0.57 150.37 0.40 -44.34 0.41 -81.24 0.57 -95.77 !row 1\n        0.40 -44.34 0.57 150.37 0.57 -95.77 0.41 -81.24 !row 2\n        0.41 -81.24 0.57 -95.77 0.57 150.37 0.40 -44.34 !row 3\n        0.57 -95.77 0.41 -81.24 0.40 -44.34 0.57 150.37 !row 4\n\n7.00000 0.50 136.69 0.45 -46.41 0.37 -99.09 0.62 -114.19 !row 1\n0.45  -46.41 0.50  136.69 0.62 -114.19 0.37 -99.09 !row 2\n0.37  -99.09 0.62 -114.19 0.50  136.69 0.45 -46.41 !row 3\n0.62 -114.19 0.37  -99.09 0.45  -46.41 0.50 136.69 !row 4\n",
 "17": "!2-port network, S-parameter and noise data\n!Default MA format, GHz frequencies, 50 ohm reference, S-parameters\n[Version] 2.0\n#\n[Number of Ports] 2\n[Two-Port Data Order] 21_12\n[Number of Frequencies] 2\n[Number of Noise Frequencies] 2\n[Reference] 50 25.0\n[Network Data]\n2  .95 -26  3.57 157 .04 76 .66 -14\n22 .60 -144 1.30 40  .14 40 .56 -85\n[Noise Data]\n4   .7 .64  69 19\n18 2.7 .46 -33 20\n",
 "18": "!2-port network, S-parameter and noise data\n!Default MA format, GHz frequencies, 50 ohm reference, S-parameters\n#\n! NETWORK PARAMETERS\n2  .95 -26  3.57 157 .04 76 .66 -14\n22 .60 -144 1.30 40  .14 40 .56 -85\n! NOISE PARAMETERS\n4   .7 .64  69 .38\n18 2.7 .46 -33 .40\n",
 "19": "!2-port network, S-parameter and noise data\n!Default MA format, GHz frequencies, 50 ohm reference, S-parameters\n[Version] 2.0\n#\n[Number of Ports] 2\n[Number of Frequencies] 2\n[Number of Noise Frequencies] 2\n[Reference] 50 25.0\n[Network Data]\n! NETWORK PARAMETERS\n2  .95 -26  3.57 157 .04 76 .66 -14\n22 .60 -144 1.30 40  .14 40 .56 -85\n[Noise Data]\n! NOISE PARAMETERS\n4   .7 .64  69 19\n18 2.7 .46 -33 20\n\n\n[End]\n",
 "20": "!2-port network, S-parameter and noise data\n!Default MA format, GHz frequencies, 50 ohm reference, S-parameters\n[Version] 2.0\n#\n[Number of Ports] 2\n[Number of Frequencies] 2\n[Number of Noise Frequencies] 2\n[Reference] 50 25.0\n[Network Data]\n! NETWORK PARAMETERS\n2  .95 -26  3.57 157 .04 76 .66 -14\n22 .60 -144 1.30 40  .14 40 .56 -85\n[Noise Data]\n! NOISE PARAMETERS\n4   .7 .64  69 19\n18 2.7 .46 -33 20\n[End]\n",
 "16": "!6-port component shown; note that all five ports are used in some\n!relationship\n[Version] 2.0\n# MHz Y RI R 50\n[Number of Ports] 6\n[Number of Frequencies] 1\n[Reference] 50 75 75 50 0.01 0.01\n# MHz Y RI R 50\n\n[Mixed-Mode Order] D2,3 D6,5 C2,3 C6,5 S4 S1\n[Network Data]\n5.00 8.0  9.0  2.0  -1.0  3.0 -2.0  1.0  3.0  1.0   0.1  0.2 -0.2\n     2.0 -1.0  7.0   7.0  1.8 -2.0 -1.0 -1.0 -0.5  0.5  0.2 -0.1\n     3.0 -2.0  1.8  -2.0  5.8  6.0  1.2  0.8  0.9  0.7  0.3 -0.5\n     1.0  3.0 -1.0  -1.0  1.2  0.8  6.3  8.0  2.0 -0.5  1.5  0.6\n     1.0  0.1 -0.5   0.5  0.9  0.7  2.0 -0.5  4.7 -6.0 -1.0  2.0\n     0.2 -0.2  0.2  -0.1  0.3 -0.5  1.5  0.6 -1.0  2.0  5.5 -7.0\n\n\n[Noise Data]\n"
}


# (puertas, parámetro, frecuencias, datos de ruido) según el texto de la especificación
ESPERADO = {
    "5": (4, "S", 1, 0), "6": (4, "S", 1, 0), "7": (1, "Z", 5, 0), "8": (1, "S", 1, 0),
    "9": (1, "Z", 5, 0), "10": (1, "Z", 5, 0), "11": (2, "H", 1, 0), "12": (2, "H", 1, 0),
    "13": (2, "S", 3, 0), "14": (4, "S", 3, 0), "17": (2, "S", 2, 2), "18": (2, "S", 2, 2),
}


def _puertas(n: str) -> int:
    return ESPERADO[n][0]


@pytest.mark.parametrize("n", sorted(ESPERADO, key=int))
def test_cada_ejemplo_se_lee_con_la_forma_que_dice_la_especificacion(n):
    red = T.lee_touchstone(SPEC_EJEMPLOS[n], puertos=_puertas(n))
    assert (red.puertos, red.parametro, len(red.frecuencias), len(red.ruido)) == ESPERADO[n]


@pytest.mark.parametrize("n", sorted(ESPERADO, key=int))
@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("formato", ["RI", "MA", "DB"])
def test_cada_ejemplo_va_y_vuelve_sin_cambiar_de_red(n, version, formato):
    red = T.lee_touchstone(SPEC_EJEMPLOS[n], puertos=_puertas(n))
    if version == 1 and len(set(red.z0)) != 1:
        pytest.skip("la v1 solo admite una R")
    if formato == "DB" and any(z.modulus() == 0 for m in red.matrices for f in m for z in f):
        pytest.skip("dB de un cero")
    try:
        texto = T.escribe_touchstone(red, version=version, formato=formato)
    except EntradaInvalida:
        pytest.skip("no representable en ese formato")
    vuelta = T.lee_touchstone(texto, puertos=_puertas(n))
    assert vuelta.normalizada == (version == 1)
    vuelta_digest = vuelta.digest()
    vuelta = T.cambia_normalizacion(vuelta, red.normalizada)        # misma convención para comparar
    assert vuelta_digest == red.digest() or formato != "RI"       # RI es exacto; MA/DB a 20 cifras
    for a, b in zip(vuelta.matrices, red.matrices):
        for fa, fb in zip(a, b):
            for x, y in zip(fa, fb):
                assert (x - y).modulus() <= max(y.modulus(), D(1)) * D("1e-15")


def test_el_ejemplo_17_es_el_19_con_la_linea_del_orden_de_datos():
    r17 = T.lee_touchstone(SPEC_EJEMPLOS["17"])
    con_orden = SPEC_EJEMPLOS["19"].replace("[Number of Ports] 2\n", "[Number of Ports] 2\n[Two-Port Data Order] 21_12\n")
    r19 = T.lee_touchstone(con_orden)
    assert r17.matrices == r19.matrices and r17.ruido == r19.ruido and r17.z0 == r19.z0


@pytest.mark.parametrize("n", ["19", "20"])
def test_los_ejemplos_19_y_20_sin_orden_de_datos_se_rehusan_a_proposito(n):
    with pytest.raises(EntradaInvalida, match="Two-Port Data Order"):
        T.lee_touchstone(SPEC_EJEMPLOS[n])


def test_el_ejemplo_16_de_modo_mixto_se_rehusa():
    with pytest.raises(EntradaInvalida, match="Mixed-Mode"):
        T.lee_touchstone(SPEC_EJEMPLOS["16"])


def test_el_ejemplo_9_normalizado_y_el_10_real_coinciden_al_cambiar_de_convencion():
    v1 = T.lee_touchstone(SPEC_EJEMPLOS["9"], puertos=1)
    v2 = T.lee_touchstone(SPEC_EJEMPLOS["10"])
    real = T.cambia_normalizacion(v1, False)
    for a, b in zip(real.matrices, v2.matrices):
        assert (a[0][0] - b[0][0]).modulus() < 1e-20


skrf = pytest.importorskip("skrf")


@pytest.mark.parametrize("n", ["8", "13", "14", "18"])
def test_los_ejemplos_de_s_de_la_v1_coinciden_con_scikit_rf(n, tmp_path):
    import numpy as np
    red = T.lee_touchstone(SPEC_EJEMPLOS[n], puertos=_puertas(n))
    ruta = tmp_path / f"e{n}.s{_puertas(n)}p"
    ruta.write_text(SPEC_EJEMPLOS[n], encoding="utf-8", newline="\n")
    net = skrf.Network(str(ruta))
    mia = np.array([[[complex(float(x.re), float(x.im)) for x in f] for f in m] for m in red.matrices])
    assert np.allclose(net.f, [float(f) for f in red.frecuencias], rtol=1e-12)
    assert np.abs(net.s - mia).max() < 1e-9 * max(1.0, np.abs(mia).max())
