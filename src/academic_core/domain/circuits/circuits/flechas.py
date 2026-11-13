# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.1): flechas de sentido sobre una trayectoria (Nyquist).

El §8.9.1 pide en el Nyquist el **sentido de ω**. Este módulo reparte ``n``
flechas a **distancias iguales a lo largo de la trayectoria** y da la dirección
de avance (ω creciente) en cada una.

Convenciones (declaradas):

* La longitud de arco se mide en el plano **normalizado** por el rango de cada
  eje (``Δre``, ``Δim`` de la propia trayectoria), que es lo que se ve en una
  gráfica que llena su marco; así una curva muy alargada en un eje no
  concentra todas las flechas en un tramo. La dirección se da también
  normalizada (vector unitario en ese plano).
* Las flechas van en las posiciones ``(k + ½)/n`` de la longitud total
  (``k = 0 … n−1``): ni en el principio ni en el final.
* Los tramos de longitud 0 (puntos repetidos) no cuentan; con menos de dos
  puntos distintos no hay flechas.
* La trayectoria se da en el orden de ω creciente: la flecha apunta en el
  sentido en que se recorre la lista.

Aritmética ``Decimal`` (50 cifras); ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec

_PRECISION = 50


@dataclass(frozen=True)
class Flecha:
    x: Decimal
    y: Decimal
    ux: Decimal        # dirección unitaria (en el plano normalizado)
    uy: Decimal
    fraccion: Decimal  # posición a lo largo de la longitud total, en (0, 1)
    dx: Decimal = Decimal(0)   # la misma dirección en el espacio de datos: el cambio
    dy: Decimal = Decimal(0)   # de (x, y) por unidad de longitud normalizada (∥ a la cuerda)


def flechas(puntos, cantidad: int = 4) -> tuple:
    """``cantidad`` flechas a distancias iguales sobre ``puntos`` ``[(x, y), …]``."""
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 1:
        raise EntradaInvalida("la cantidad de flechas tiene que ser un entero ≥ 1")
    if cantidad > 200:
        raise EntradaInvalida("demasiadas flechas (máximo 200)")
    pts = []
    for i, p in enumerate(puntos):
        try:
            x, y = p
        except (TypeError, ValueError) as exc:
            raise EntradaInvalida(f"punto {i}: tiene que ser un par (x, y)") from exc
        pts.append((_dec(x, f"x del punto {i}"), _dec(y, f"y del punto {i}")))
    if len(pts) < 2:
        return ()
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        rx = max(p[0] for p in pts) - min(p[0] for p in pts)
        ry = max(p[1] for p in pts) - min(p[1] for p in pts)
        if rx == 0 and ry == 0:
            return ()
        rx = rx or Decimal(1)           # eje sin extensión: no distorsiona
        ry = ry or Decimal(1)
        tramos = []                     # (longitud, ux, uy, x0, y0, dx, dy)
        total = Decimal(0)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = (x1 - x0), (y1 - y0)
            nx, ny = dx / rx, dy / ry
            largo = (nx * nx + ny * ny).sqrt()
            if largo == 0:
                continue
            tramos.append((largo, nx / largo, ny / largo, x0, y0, dx, dy))
            total += largo
        if total == 0:
            return ()
        salida = []
        for k in range(cantidad):
            objetivo = total * (Decimal(2 * k + 1) / Decimal(2 * cantidad))
            acumulado = Decimal(0)
            for largo, ux, uy, x0, y0, dx, dy in tramos:
                if acumulado + largo >= objetivo:
                    t = (objetivo - acumulado) / largo
                    salida.append(Flecha(x0 + dx * t, y0 + dy * t, ux, uy,
                                         objetivo / total, dx / largo, dy / largo))
                    break
                acumulado += largo
        return tuple(salida)
