# SPDX-License-Identifier: MIT
"""Segundos caminos de niveles moleculares: tabla de Dunham genérica evaluada como producto matricial."""

from __future__ import annotations

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import segundo

H, C0, QE = 6.62607015e-34, 299792458.0, 1.602176634e-19

# clave de entrada -> (grado vibracional, grado rotacional, signos de Huber–Herzberg)
_VIB = (("constante_y_e", 3), ("constante_z_e", 4), ("constante_f_e", 5), ("constante_g_e", 6),
        ("constante_h_e_vib", 7))
_ROT = (("constante_distorsion_centrifuga_Hz", 2), ("constante_H_e_Hz", 3), ("constante_L_e_Hz", 4),
        ("constante_M_e_Hz", 5), ("constante_N_e_Hz", 6), ("constante_O_e_Hz", 7))


def _transicion(e, tabla):
    v, j = int(e["v_inicial"]), int(e["J_inicial"])
    jf = j + 1 if e["rama"] == "R" else j - 1
    C = np.zeros((9, 9))
    for (k, m), c in tabla.items():
        C[k, m] = c

    def nivel(vv, jj):
        return float(np.power(vv + 0.5, np.arange(9)) @ C @ np.power(float(jj * (jj + 1)), np.arange(9)))

    dE = H * (nivel(v + 1, jf) - nivel(v, j))
    if dE <= 0:
        return {}
    return {"delta_E_J": dE, "delta_E_eV": dE / QE, "lambda_m": H * C0 / dE}


def _tabla(e):
    nu = float(e["frecuencia_vibracion_Hz"])
    tabla = {(1, 0): nu, (0, 1): float(e["constante_rotacional_Hz"])}
    if "constante_anarmonicidad_xe" in e:
        tabla[(2, 0)] = -nu * float(e["constante_anarmonicidad_xe"])
    if "constante_acoplamiento_Hz" in e:
        tabla[(1, 1)] = -float(e["constante_acoplamiento_Hz"])
    for clave, k in _VIB:
        if clave in e:
            tabla[(k, 0)] = nu * float(e[clave])
    for clave, m in _ROT:
        if clave in e:
            tabla[(0, m)] = (-1 if m == 2 else 1) * float(e[clave])  # Huber–Herzberg: −D, +H, +L…
    return tabla


def _camino(e, v):
    return _transicion(e, _tabla(e))


for _op in ("rotovibracionales", "acoplados", "anarmonicos", "distorsion_centrifuga", "orden_superior",
            "tercer_orden", "cuarto_orden", "quinto_orden", "sexto_orden"):
    segundo(f"niveles_moleculares_{_op}", "tabla de Dunham genérica", 1e-9)(_camino)


@segundo("niveles_moleculares_dunham_completo", "tabla de Dunham genérica", 1e-9)
def dunham(e, v):
    tabla = {(int(k[1]), int(k[2])): float(x) for k, x in e.items() if len(k) == 6 and k[0] == "Y"}
    return _transicion(e, tabla)
