# SPDX-License-Identifier: MIT
"""Ley de bragg y extinciones en cristalografia, en el bloque escindido de ``cristalografia_fiabilidad.py`` (§17).

Spec: MATH_LAB §17, cristalografía e ingeniería de fiabilidad (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``cristalografia_fiabilidad.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ResultadoBragg, bragg.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.cristalografia_fiabilidad_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class ResultadoBragg:
    hkl: tuple[int, int, int]
    distancia_interplanar_d: float
    longitud_onda_lambda: float
    orden_n: int
    angulo_theta_rad: float
    angulo_theta_deg: float
    angulo_dos_theta_deg: float
    permitido_por_red: bool
    tipo_red: str
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        regla_str = "PERMITIDO" if self.permitido_por_red else "EXTINGUIDO por factor de estructura"
        return (
            f"Difracción de Bragg (Red {self.tipo_red.upper()}, Plano ({self.hkl[0]} {self.hkl[1]} {self.hkl[2]})):\n"
            f"  Espaciado Interplanar d = {self.distancia_interplanar_d:.6f} Å\n"
            f"  Longitud de Onda λ = {self.longitud_onda_lambda:.4f} Å (orden n = {self.orden_n})\n"
            f"  Ángulo de Bragg θ = {self.angulo_theta_deg:.4f}° ({self.angulo_theta_rad:.6f} rad)\n"
            f"  Posición de Pico 2θ = {self.angulo_dos_theta_deg:.4f}°\n"
            f"  Estado de Reflexión: {regla_str}"
        )


def _regla_extincion(h: int, k: int, l: int, tipo_red: str) -> bool:
    """Verifica si la reflexión (h k l) está permitida por el factor de estructura F_hkl."""
    red = tipo_red.lower()
    if red in ("sc", "cubica_simple", "simple"):
        return True
    elif red in ("bcc", "centrada_en_el_cuerpo"):
        # h + k + l debe ser par
        return (h + k + l) % 2 == 0
    elif red in ("fcc", "centrada_en_las_caras"):
        # h, k, l deben ser todos pares o todos impares (unmixed)
        pares = [x % 2 == 0 for x in (h, k, l)]
        return all(pares) or not any(pares)
    return True


def bragg(longitud_onda: float, h: int, k: int, l: int,
          a: float, b: float | None = None, c: float | None = None,
          orden: int = 1, tipo_red: str = "cubica",
          trace: Trace | None = None) -> ResultadoBragg:
    """Calcula el espaciado interplanar d_hkl y el ángulo de difracción de Bragg θ."""
    trace = trace if trace is not None else Trace()
    if longitud_onda <= 0:
        raise _error("BAD_INPUT", "la longitud de onda λ debe ser > 0")
    if a <= 0:
        raise _error("BAD_INPUT", "la constante de red 'a' debe ser > 0")
    if h == 0 and k == 0 and l == 0:
        raise _error("BAD_INPUT", "los índices de Miller no pueden ser todos nulos (0, 0, 0)")

    red = tipo_red.lower()
    b_val = b if b is not None else a
    c_val = c if c is not None else a

    # Cálculo del espaciado interplanar d_hkl
    if red in ("cubica", "sc", "bcc", "fcc"):
        d = a / math.sqrt(h ** 2 + k ** 2 + l ** 2)
    elif red in ("tetragonal",):
        d = 1.0 / math.sqrt((h ** 2 + k ** 2) / (a ** 2) + (l ** 2) / (c_val ** 2))
    elif red in ("ortorrombica",):
        d = 1.0 / math.sqrt((h ** 2) / (a ** 2) + (k ** 2) / (b_val ** 2) + (l ** 2) / (c_val ** 2))
    elif red in ("hexagonal",):
        d = 1.0 / math.sqrt((4.0 / 3.0) * (h ** 2 + h * k + k ** 2) / (a ** 2) + (l ** 2) / (c_val ** 2))
    else:
        raise _error("BAD_INPUT", f"tipo de red no soportada '{tipo_red}'")

    trace.metodo("bragg.difraccion", "difracción de rayos X y ley de Bragg",
                 why="interferencia constructiva en planos atómicos cristalinos nλ = 2d sin(θ)")
    trace.regla("bragg.interplanar", f"Espaciado interplanar d_({h}{k}{l}) = {d:.6f} Å")

    # Ley de Bragg: n λ = 2 d sin(θ)
    sin_theta = (orden * longitud_onda) / (2.0 * d)
    if sin_theta > 1.0:
        raise _error("NO_DIFRACCION",
                     f"difracción físicamente imposible: sin(θ) = {sin_theta:.4f} > 1.0 para λ={longitud_onda} Å y d={d:.4f} Å")

    theta_rad = math.asin(sin_theta)
    theta_deg = math.degrees(theta_rad)
    dos_theta_deg = 2.0 * theta_deg

    permitido = _regla_extincion(h, k, l, red)

    trace.regla("bragg.angulo",
                f"sin(θ) = nλ/(2d) = {sin_theta:.4f} -> θ = {theta_deg:.4f}°, 2θ = {dos_theta_deg:.4f}°")

    # Verificación por segundo camino: 2 d sin(θ) == n λ
    verificado = abs(2.0 * d * math.sin(theta_rad) - (orden * longitud_onda)) < 1e-9
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "satisfacción exacta de la condición de interferencia constructiva de Bragg",
        f"2θ={dos_theta_deg:.2f}°, d={d:.4f}Å"
    )

    return ResultadoBragg(
        hkl=(h, k, l),
        distancia_interplanar_d=d,
        longitud_onda_lambda=longitud_onda,
        orden_n=orden,
        angulo_theta_rad=theta_rad,
        angulo_theta_deg=theta_deg,
        angulo_dos_theta_deg=dos_theta_deg,
        permitido_por_red=permitido,
        tipo_red=red,
        traza=trace,
        sello=sello,
    )
