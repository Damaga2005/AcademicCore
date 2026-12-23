# SPDX-License-Identifier: MIT
"""Vapor sobrecalentado por la ecuación fundamental IAPWS-IF97 de la región 2.

Fuente: IAPWS R7-97(2012), ecuaciones 15 a 17 y tablas 10 y 11 (iapws.org). Se
comprueba contra los valores de control de su tabla 15.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import segundo

R = 0.461526  # kJ/(kg·K), ec. 1

_IDEAL = (
    (0, -0.96927686500217e1),
    (1, 0.10086655968018e2),
    (-5, -0.56087911283020e-2),
    (-4, 0.71452738081455e-1),
    (-3, -0.40710498223928),
    (-2, 0.14240819171444e1),
    (-1, -0.43839511319450e1),
    (2, -0.28408632460772),
    (3, 0.21268463753307e-1),
)
_RESIDUAL = (
    (1, 0, -0.17731742473213e-2),
    (1, 1, -0.17834862292358e-1),
    (1, 2, -0.45996013696365e-1),
    (1, 3, -0.57581259083432e-1),
    (1, 6, -0.50325278727930e-1),
    (2, 1, -0.33032641670203e-4),
    (2, 2, -0.18948987516315e-3),
    (2, 4, -0.39392777243355e-2),
    (2, 7, -0.43797295650573e-1),
    (2, 36, -0.26674547914087e-4),
    (3, 0, 0.20481737692309e-7),
    (3, 1, 0.43870667284435e-6),
    (3, 3, -0.32277677238570e-4),
    (3, 6, -0.15033924542148e-2),
    (3, 35, -0.40668253562649e-1),
    (4, 1, -0.78847309559367e-9),
    (4, 2, 0.12790717852285e-7),
    (4, 3, 0.48225372718507e-6),
    (5, 7, 0.22922076337661e-5),
    (6, 3, -0.16714766451061e-10),
    (6, 16, -0.21171472321355e-2),
    (6, 35, -0.23895741934104e2),
    (7, 0, -0.59059564324270e-17),
    (7, 11, -0.12621808899101e-5),
    (7, 25, -0.38946842435739e-1),
    (8, 8, 0.11256211360459e-10),
    (8, 36, -0.82311340897998e1),
    (9, 13, 0.19809712802088e-7),
    (10, 4, 0.10406965210174e-18),
    (10, 10, -0.10234747095929e-12),
    (10, 14, -0.10018179379511e-8),
    (16, 29, -0.80882908646985e-10),
    (16, 50, 0.10693031879409),
    (18, 57, -0.33662250574171),
    (20, 20, 0.89185845355421e-24),
    (20, 35, 0.30629316876232e-12),
    (20, 48, -0.42002467698208e-5),
    (21, 21, -0.59056029685639e-25),
    (22, 53, 0.37826947613457e-5),
    (23, 39, -0.12768608934681e-14),
    (24, 26, 0.73087610595061e-28),
    (24, 40, 0.55414715350778e-16),
    (24, 58, -0.94369707241210e-6),
)


def region2(p_MPa: float, T_K: float) -> dict[str, float]:
    """v (m³/kg), h (kJ/kg) y s (kJ/kg·K) en la región 2; ValueError fuera de ella."""
    limite = 100.0 if T_K > 863.15 else None
    if T_K > 623.15:
        theta = T_K  # ec. 5, frontera B23
        limite = 0.34805185628969e3 - 0.11671859879975e1 * theta + 0.10192970039326e-2 * theta * theta
        limite = min(limite, 100.0) if T_K <= 863.15 else 100.0
    if not (p_MPa > 0 and 273.15 <= T_K <= 1073.15) or (limite is not None and p_MPa > limite):
        raise ValueError("fuera de la región 2")
    pi, tau = p_MPa, 540.0 / T_K
    g = math.log(pi) + sum(n * tau ** J for J, n in _IDEAL)
    g_tau = sum(n * J * tau ** (J - 1) for J, n in _IDEAL)
    g_pi = 1.0 / pi
    x = tau - 0.5
    for i, J, n in _RESIDUAL:
        g += n * pi ** i * x ** J
        g_pi += n * i * pi ** (i - 1) * x ** J
        g_tau += n * pi ** i * J * x ** (J - 1)
    return {"v": R * T_K * pi * g_pi / p_MPa / 1000.0, "h": R * T_K * tau * g_tau, "s": R * (tau * g_tau - g)}


@segundo("propiedades_sobrecalentado_agua", "ecuación fundamental IAPWS-IF97 de la región 2 en el punto pedido", 1e-4)
def vapor(e, v):
    if v["interpolado"]:
        return {}  # entre nodos la tabla no reproduce la ecuación: no hay nada que certificar
    T = e["T_C"] if "T_C" in e else e["temperatura_C"]
    try:
        p = region2(float(e["presion_MPa"]), float(T) + 273.15)
    except ValueError:
        return {}
    return {"volumen_m3_kg": p["v"], "entalpia_kJ_kg": p["h"], "entropia_kJ_kgK": p["s"]}
