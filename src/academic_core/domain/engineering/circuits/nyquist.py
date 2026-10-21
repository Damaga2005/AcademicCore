# SPDX-License-Identifier: MIT
"""CI-7: la curva de Nyquist del laboratorio (§17.5).

La Nyquist es la **trayectoria de H(jω)** en el plano complejo ✓.  El análisis
en alterna ya trae el Bode (`BodeData` ✓, con la magnitud en dB y la fase ✓),
así que la Nyquist sale de ahí **sin motor nuevo** ✓:

    |H| = 10^(dB/20)   y   H = |H|·(cos φ + j·sin φ) ✓

El punto de partida (ω → 0) y el crítico (−1, el del lazo inestable ✓) se
marcan con **marcadores nombrados** ✓, no solo con color ✓ (§17.7 ✓).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.math.trig import (
    decimal_cos,
    decimal_sin,
    make_context,
)


@dataclass(frozen=True)
class PuntoNyquist:
    """Un punto de la trayectoria: la parte real y la imaginaria ✓."""

    re: Decimal
    im: Decimal
    frecuencia: Decimal = Decimal(0)


@dataclass(frozen=True)
class ResultadoNyquist:
    """La trayectoria con lo que hay que dibujar encima ✓."""

    puntos: tuple = ()             # los puntos de la trayectoria
    inicio: tuple | None = None    # el punto de ω → 0 (marcado)
    critico: tuple = (Decimal(-1), Decimal(0))   # el -1 critico ✓


def puntos_nyquist(bode) -> tuple:
    """La trayectoria de Nyquist a partir de un ``BodeData`` ✓.

    Los puntos sin magnitud o sin fase (fallidos ✓) se saltan ✓: un punto
    fallido no es un punto ✓.
    """
    puntos = []
    for punto in getattr(bode, "points", ()):
        db = getattr(punto, "db", None)
        fase = getattr(punto, "unwrapped_rad", None)
        if db is None or fase is None:
            continue
        magnitud = Decimal(10) ** (Decimal(str(db)) / Decimal(20))
        reales = decimal_cos(Decimal(str(fase)), make_context()) * magnitud
        imaginarios = decimal_sin(Decimal(str(fase)), make_context()) * magnitud
        puntos.append(PuntoNyquist(reales, imaginarios,
                                   Decimal(str(punto.frequency_hz))))
    return tuple(puntos)


def nyquist_desde_bode(bode) -> ResultadoNyquist:
    """La trayectoria completa: los puntos y el punto de partida ✓."""
    puntos = puntos_nyquist(bode)
    inicio = (puntos[0].re, puntos[0].im) if puntos else None
    return ResultadoNyquist(puntos=puntos, inicio=inicio)
