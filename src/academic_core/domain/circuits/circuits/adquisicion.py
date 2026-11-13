# SPDX-License-Identifier: MIT
"""CI-7 ola 35 (§8.10, osciloscopio: «resolución vertical, ruido», y
«promedio» entre sus funciones).

Una traza del motor es exacta. El osciloscopio real la **adquiere**: le suma
ruido, la cuantiza con su conversor y, si se pide, promedia varias
adquisiciones. Aquí se modela eso sobre la traza ya resuelta (la vista lo
aplica después del ancho de banda, ola 19); el motor no cambia.

Modelo (declarado):

* **Pantalla**: ``DIVISIONES`` = 8 divisiones verticales centradas en el
  offset: el conversor cubre ``[−4·V/div, +4·V/div]`` (en tensión del canal,
  ya con el offset aplicado, como ``y_div`` del motor).
* **Resolución**: ``bits`` (8 por defecto): paso ``q = 8·V/div / 2^bits``.
  Cada muestra se lleva al nivel más próximo ``k·q`` (redondeo a la mitad
  par, el de ``Decimal``) y se **satura** en los extremos (``k`` en
  ``[−2^(bits−1), 2^(bits−1) − 1]``), como un conversor real.
* **Ruido**: gaussiano blanco de ``sigma`` (V) por muestra, sembrado
  (``random.Random(semilla + k)`` en la adquisición k): reproducible.
* **Promedio**: media muestra a muestra de ``n`` adquisiciones (cada una con
  su ruido y su cuantización). El ruido baja como ``σ/√n``; la cuantización de
  una señal sin ruido **no** baja promediando (y con ruido, el ruido hace de
  *dither*).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

DIVISIONES = 8
_PRECISION = 50


@dataclass(frozen=True)
class Adquisicion:
    bits: int | None = 8          # None: sin cuantizar (ideal)
    sigma: Decimal = Decimal(0)   # V
    promedios: int = 1
    semilla: int = 1

    def __post_init__(self):
        if self.bits is not None and not (isinstance(self.bits, int) and 1 <= self.bits <= 24):
            raise EntradaInvalida("bits: entero de 1 a 24 (o None, ideal)")
        if not isinstance(self.sigma, Decimal) or not self.sigma.is_finite() or self.sigma < 0:
            raise EntradaInvalida("sigma: Decimal ≥ 0 (V)")
        if not isinstance(self.promedios, int) or not 1 <= self.promedios <= 4096:
            raise EntradaInvalida("promedios: entero de 1 a 4096")


def paso(voltios_div: Decimal, bits: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return Decimal(DIVISIONES) * voltios_div / (Decimal(2) ** bits)


def cuantiza(valores, voltios_div: Decimal, bits: int) -> tuple:
    """Cada valor al nivel ``k·q`` más próximo, saturado en la pantalla."""
    if not isinstance(voltios_div, Decimal) or not voltios_div > 0:
        raise EntradaInvalida("V/div: Decimal > 0")
    q = paso(voltios_div, bits)
    k_min, k_max = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
    salida = []
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for v in valores:
            k = (Decimal(v) / q).to_integral_value(rounding=ROUND_HALF_EVEN)
            k = max(Decimal(k_min), min(Decimal(k_max), k))
            salida.append(k * q)
    return tuple(salida)


def adquiere(valores, voltios_div: Decimal, config: Adquisicion,
             offset: Decimal = Decimal(0)) -> tuple:
    """La traza vista por el osciloscopio: ruido, cuantización y promedio.

    ``offset`` es el del canal (la pantalla está centrada en ``−offset``: se
    cuantiza ``v + offset`` y se le resta después)."""
    valores = tuple(Decimal(v) for v in valores)
    if config.sigma == 0 and config.bits is None:
        return valores
    acumulado = [Decimal(0)] * len(valores)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for k in range(config.promedios):
            r = random.Random(config.semilla + k)
            una = valores if config.sigma == 0 else tuple(
                v + config.sigma * Decimal(repr(r.gauss(0.0, 1.0))) for v in valores)
            if config.bits is not None:
                una = tuple(x - offset for x in
                            cuantiza(tuple(x + offset for x in una), voltios_div, config.bits))
            acumulado = [a + u for a, u in zip(acumulado, una)]
            if config.sigma == 0:
                # sin ruido todas las adquisiciones son iguales: no hace falta repetir
                return tuple(una)
        return tuple(a / config.promedios for a in acumulado)


def offset_del_canal(canal, voltios_div: Decimal) -> Decimal:
    """``offset = y_div·(V/div) − v`` (de la primera muestra)."""
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return Decimal(canal.y_div[0]) * voltios_div - Decimal(canal.coupled[0])


def voltios_por_division(canal) -> Decimal | None:
    """V/div de un canal del motor a partir de ``coupled`` y ``y_div``
    (``y_div = (v + offset)/(V/div)``): la diferencia entre dos muestras
    distintas elimina el offset. ``None`` si la traza es constante."""
    pares = list(zip(canal.coupled, canal.y_div))
    for (v0, y0), (v1, y1) in zip(pares, pares[1:]):
        if y1 != y0:
            with localcontext() as ctx:
                ctx.prec = _PRECISION
                return (Decimal(v1) - Decimal(v0)) / (Decimal(y1) - Decimal(y0))
    return None
