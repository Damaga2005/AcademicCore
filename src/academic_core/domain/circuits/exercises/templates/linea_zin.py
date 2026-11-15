# SPDX-License-Identifier: MIT
"""Plantilla ``linea-zin``: |Γ|, ROE y Z_in de una línea sin pérdidas con carga resistiva (§15.3).

La carga es real (Z_L = R_L) y la línea mide λ/4 o λ/2, de modo que Z_in es
real y entra en el lenguaje de fórmulas (sin complejos): λ/4 → Z0²/R_L;
λ/2 → R_L. El nivel sube la desadaptación (R_L/Z0). Segundo camino, en
``cmath`` y por **otra vía**: Z_in con la fórmula general
Z0·(Z_L·cos βl + j·Z0·sen βl)/(Z0·cos βl + j·Z_L·sen βl) y, aparte, con la
rotación de Γ (Z0·(1+Γe^(−2jβl))/(1−Γe^(−2jβl))); y la ROE desde |Γ|.
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import Plantilla, registra, texto

RATIOS = {1: [2], 2: [2, 4], 3: [Fraction(1, 2), 3, 5], 4: [Fraction(1, 4), 4, 8],
          5: [Fraction(1, 5), 8, 20]}
Z0S = [50, 75, 100]


def _genera(rng, nivel, trampas):
    z0 = Fraction(rng.choice(Z0S))
    rl = z0 * Fraction(rng.choice(RATIOS[nivel]))
    cuarto = rng.random() < 0.5
    objetivos = [
        {"id": "gamma", "magnitud": "G", "unidad": "1", "puntos": 3,
         "formula": "G = abs(RL-Z0)/(RL+Z0)", "pista": "Γ = (Z_L − Z0)/(Z_L + Z0)."},
        {"id": "roe", "magnitud": "S", "unidad": "1", "puntos": 3, "arrastre": True,
         "formula": "S = (1+G)/(1-G)", "pista": "ROE = (1 + |Γ|)/(1 − |Γ|)."},
        {"id": "zin", "magnitud": "Zin", "unidad": "ohm", "puntos": 4,
         "formula": "Zin = Z0*Z0/RL" if cuarto else "Zin = RL",
         "pista": "λ/4 invierte la impedancia normalizada; λ/2 la repite."},
    ]
    return {"enunciado": "Línea sin pérdidas de impedancia Z0 de longitud "
                         f"{'λ/4' if cuarto else 'λ/2'} terminada en R_L. Halla |Γ|, la ROE y la "
                         "impedancia de entrada.",
            "datos": {"Z0": texto(z0, "ohm"), "RL": texto(rl, "ohm")},
            "objetivos": objetivos, "solucion": {"cuarto": cuarto}, "dificultad": nivel,
            "bloque": "CI-AF-LINEA"}


def _verifica(ej, crudo):
    z0, rl = (float(ej.datos[k].to_base()) for k in ("Z0", "RL"))
    bl = math.pi / 2 if crudo["solucion"]["cuarto"] else math.pi
    zl = complex(rl)
    zin_a = z0 * (zl * math.cos(bl) + 1j * z0 * math.sin(bl)) / (z0 * math.cos(bl) + 1j * zl * math.sin(bl))
    gam = (zl - z0) / (zl + z0)
    giro = gam * cmath.exp(-2j * bl)
    zin_b = z0 * (1 + giro) / (1 - giro)
    assert abs(zin_a - zin_b) <= 1e-9 * abs(zin_a), "las dos vías de Zin no coinciden"
    assert abs(zin_a.imag) <= 1e-9 * abs(zin_a), "Zin debería ser real"
    ref = float(ej.objetivo("zin").referencia)
    assert abs(ref - zin_a.real) <= 1e-9 * ref, f"Zin: clave {ref}, vía general {zin_a.real}"
    g = abs(gam)
    assert abs(float(ej.objetivo("gamma").referencia) - g) <= 1e-9, "|Γ|"
    roe = (1 + g) / (1 - g)
    assert abs(float(ej.objetivo("roe").referencia) - roe) <= 1e-9 * roe, "ROE"
    assert abs(roe - max(rl / z0, z0 / rl)) <= 1e-9 * roe, "ROE contra el cociente de impedancias"


registra(Plantilla("linea-zin", 1, (), _genera, _verifica,
                   "desadaptación R_L/Z0 (2 en el nivel 1; de 1/5 a 20 en el 5); λ/4 o λ/2"))
