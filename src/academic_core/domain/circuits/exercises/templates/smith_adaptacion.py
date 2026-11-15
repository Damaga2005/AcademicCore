# SPDX-License-Identifier: MIT
"""Plantilla ``smith-adaptacion``: red L que adapta una carga resistiva a Z0 (§15.3).

Carga R_L real distinta de Z0. Con R_alta/R_baja: Q = √(R_alta/R_baja − 1), reactancia
serie X_s = Q·R_baja y susceptancia paralelo X_p = R_alta/Q; el elemento en paralelo
va al lado de la resistencia **alta**. Se pide Γ_L (punto sobre la carta, con
``grafica`` de zona circular), Q, X_s, X_p y los valores L y C a la frecuencia f.
Segundo camino, en ``cmath`` y sin las fórmulas de diseño: se evalúa la impedancia de
entrada de la red completa (L serie + C paralelo en la posición correcta) a ω = 2πf
y debe ser Z0 + 0j (|Γ_in| < 1e-9), y Γ_L = (R_L − Z0)/(R_L + Z0) se recalcula
con la rotación en la carta. Trampa ``carga-baja``: R_L < Z0 (el elemento paralelo
pasa al lado de la fuente).
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import Plantilla, registra, texto

Z0S = [50, 75]
RATIOS = {1: [4], 2: [4, 9], 3: [2, 4, 9], 4: [2, 5, 9, 16], 5: [2, 3, 5, 9, 16, 25]}
FS = {1: [100], 2: [100, 500], 3: [50, 100, 500], 4: [10, 50, 100, 500], 5: [1, 10, 50, 100, 500, 1000]}   # MHz


def _primos(n: int) -> list:
    out, d = [], 2
    while n > 1:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    return out


def _genera(rng, nivel, trampas):
    baja = "carga-baja" in trampas
    for _ in range(100):
        z0 = Fraction(rng.choice(Z0S))
        k = Fraction(rng.choice(RATIOS[nivel]))
        rl = z0 / k if baja else z0 * k
        if all(p in (2, 5) for p in _primos(rl.denominator)):     # decimal exacto
            break
    f = Fraction(rng.choice(FS[nivel])) * 10 ** 6
    gamma = (rl - z0) / (rl + z0)
    objetivos = [
        {"id": "gl", "tipo": "grafica", "plano": "complejo", "puntos": 2,
         "esperado": f"{float(gamma):.9f}", "radio": "5%", "escala": 1,
         "pista": "Γ = (Z_L − Z0)/(Z_L + Z0): un punto real en la carta."},
        {"id": "q", "magnitud": "Q", "unidad": "1", "puntos": 2,
         "formula": "Q = sqrt(Rh/Rl-1)", "pista": "Q² = R_alta/R_baja − 1."},
        {"id": "xs", "magnitud": "Xs", "unidad": "ohm", "puntos": 2, "arrastre": True,
         "formula": "Xs = Q*Rl"},
        {"id": "xp", "magnitud": "Xp", "unidad": "ohm", "puntos": 2, "arrastre": True,
         "formula": "Xp = Rh/Q"},
        {"id": "l", "magnitud": "L", "unidad": "nH", "puntos": 1, "arrastre": True,
         "formula": "L = Xs/(2*pi*f)", "pista": "Serie inductiva: X = ωL."},
        {"id": "c", "magnitud": "C", "unidad": "pF", "puntos": 1, "arrastre": True,
         "formula": "C = 1/(2*pi*f*Xp)", "pista": "Paralelo capacitivo: X = 1/(ωC)."},
    ]
    rh, rlow = (z0, rl) if baja else (rl, z0)
    return {"enunciado": "Adapta con una red L sin pérdidas (inductancia en serie, condensador en "
                         "paralelo) la carga R_L a la línea de impedancia Z0 a la frecuencia f. "
                         "Indica Γ_L, Q, las reactancias y los valores de L y C.",
            "datos": {"Z0": texto(z0, "ohm"), "RL": texto(rl, "ohm"), "f": texto(f, "Hz"),
                      "Rh": texto(rh, "ohm"), "Rl": texto(rlow, "ohm")},
            "objetivos": objetivos, "solucion": {"baja": baja}, "dificultad": nivel,
            "bloque": "CI-AF-SMITH"}


def _verifica(ej, crudo):
    z0, rl, f = (float(ej.datos[k].to_base()) for k in ("Z0", "RL", "f"))
    baja = crudo["solucion"]["baja"]
    w = 2 * math.pi * f
    xl = w * float(ej.objetivo("l").referencia)
    xc = 1 / (w * float(ej.objetivo("c").referencia))
    # Red L: L en serie y C en paralelo. R_L > Z0 → C en paralelo con la carga y L hacia la fuente.
    # R_L < Z0 → C en paralelo con la entrada (lado de la fuente, donde está la R alta = Z0) y L con la carga.
    if not baja:
        z = 1j * xl + 1 / (1 / rl + 1j / xc)       # Y = 1/R + jωC = 1/R + j/Xc
    else:
        zl_serie = rl + 1j * xl
        z = 1 / (1 / zl_serie + 1j / xc)
    gin = (z - z0) / (z + z0)
    assert abs(gin) < 1e-6, f"la red no adapta: Zin = {z}, |Γ| = {abs(gin)}"
    g = (rl - z0) / (rl + z0)
    ref = ej.objetivo("gl")
    assert abs(float(ref.x) - g) < 1e-8 and abs(float(ref.y)) < 1e-12, "Γ_L de la clave"


registra(Plantilla("smith-adaptacion", 1, ("carga-baja",), _genera, _verifica,
                   "relación R_alta/R_baja (4 en el nivel 1; de 2 a 25 en el 5) y f de 1 MHz a 1 GHz"))
