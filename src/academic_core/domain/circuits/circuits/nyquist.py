# SPDX-License-Identifier: MIT
"""CI-7: la curva de Nyquist del laboratorio (§17.5).

La Nyquist es la **trayectoria de H(jω)** en el plano complejo ✓.  El análisis
en alterna ya trae el Bode (`BodeData` ✓, con la magnitud en dB y la fase ✓),
así que la Nyquist sale de ahí **sin motor nuevo** ✓:

    |H| = 10^(dB/20)   y   H = |H|·(cos φ + j·sin φ) ✓

El punto de partida (la frecuencia más baja barrida) y el crítico (−1) se
marcan con **marcadores nombrados**, no solo con color (§17.7).

Lo que la curva es y lo que no (auditoría 2026-10-23): es la ``H(jω)`` del
circuito entre la frecuencia mínima y la máxima del barrido, más su espejo
``H(−jω) = conj(H(jω))`` para ``ω < 0``. No es el contorno de Nyquist
completo (faltan los tramos de ``ω → 0`` y ``ω → ∞`` que el barrido no
cubre) y el −1 solo decide la estabilidad si ``H`` es la **ganancia de
lazo** ``L(jω)``, no la función de transferencia del circuito ya cerrado.
Eso se dice en ``ResultadoNyquist.aviso``.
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

    puntos: tuple = ()             # los puntos de la trayectoria (ω > 0)
    inicio: tuple | None = None    # el punto de la frecuencia más baja barrida
    critico: tuple = (Decimal(-1), Decimal(0))   # el -1 critico
    espejo: tuple = ()             # H(−jω) = conj(H(jω)), de ω = −f_max a −f_min
    f_min: Decimal | None = None
    f_max: Decimal | None = None
    aviso: str = ""


AVISO_NYQUIST = (
    "Es la H(jω) del circuito entre f_min y f_max (continua) y su espejo para "
    "ω < 0 (discontinua). El −1 solo sirve para el criterio de Nyquist si H "
    "es la ganancia de lazo L(jω), no la H del circuito ya cerrado, y el "
    "criterio necesita además los tramos de ω → 0 y ω → ∞ que el barrido no "
    "cubre: no se cuentan vueltas ni se da un veredicto de estabilidad.")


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
    """La trayectoria del barrido, su espejo para ω < 0 y lo que no es."""
    puntos = puntos_nyquist(bode)
    if not puntos:
        return ResultadoNyquist(aviso=AVISO_NYQUIST)
    espejo = tuple(PuntoNyquist(p.re, -p.im, -p.frecuencia)
                   for p in reversed(puntos))
    return ResultadoNyquist(puntos=puntos, inicio=(puntos[0].re, puntos[0].im),
                            espejo=espejo, f_min=puntos[0].frecuencia,
                            f_max=puntos[-1].frecuencia, aviso=AVISO_NYQUIST)
