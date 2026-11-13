# SPDX-License-Identifier: MIT
"""CI-7 ola 37 (§8.9.1): carriles digitales y marcadores de evento.

El §8.9.1 pide en las formas de onda «varios carriles analógico **y digital**,
apilado/superpuesto» y **marcadores de evento**. Este módulo calcula, sobre la
**traza** (muestras ``(x, y)``, igual que ``cursores``), lo que la vista dibuja:

* :func:`digitaliza` — el carril digital de una señal analógica con un
  comparador de **dos umbrales** (disparador de Schmitt): sube cuando la señal
  *alcanza* ``alto``, baja cuando *alcanza* ``bajo``. Entre ambos umbrales
  conserva el estado. Los instantes de flanco se interpolan linealmente (la
  misma recta que dibuja la gráfica); la salida es una **escalera** exacta
  (cada flanco son dos puntos con la misma abscisa).
* :func:`eventos` — los marcadores: cruces del nivel (↑/↓), máximo y mínimo.

Convenciones (declaradas):

* Estado inicial: ``1`` si la primera muestra es ``≥ alto``; ``0`` en cualquier
  otro caso (también dentro de la banda de histéresis, donde no se puede saber).
* Una abscisa repetida es un salto: el flanco cae en esa abscisa.
* ``bajo`` por omisión es ``alto`` (sin histéresis); ``bajo > alto`` es un error.
* Fuera de la traza no hay datos: no se extrapola.

Aritmética ``Decimal`` con 50 cifras. ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec, _muestras, cruces, pico

_PRECISION = 50


@dataclass(frozen=True)
class Digital:
    """El carril digital: la escalera y sus flancos."""

    puntos: tuple                       # ((x, 0|1), ...) escalera
    flancos: tuple = field(default_factory=tuple)   # ((x, "sube"|"baja"), ...)
    estado_inicial: int = 0
    alto: Decimal = Decimal(0)
    bajo: Decimal = Decimal(0)


def digitaliza(puntos, alto, bajo=None) -> Digital:
    """Comparador con histéresis sobre la traza ``puntos``."""
    xs, ys = _muestras(puntos)
    a = _dec(alto, "umbral alto")
    b = a if bajo is None else _dec(bajo, "umbral bajo")
    if b > a:
        raise EntradaInvalida("el umbral bajo no puede superar al alto")
    if not xs:
        return Digital((), (), 0, a, b)
    estado = 1 if ys[0] >= a else 0
    inicial = estado
    escalera = [(xs[0], estado)]
    flancos = []
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for i in range(1, len(xs)):
            x0, y0, x1, y1 = xs[i - 1], ys[i - 1], xs[i], ys[i]
            if estado == 0 and y1 >= a:
                x = x0 if x1 == x0 or y0 >= a else x0 + (a - y0) / (y1 - y0) * (x1 - x0)
                nuevo, tipo = 1, "sube"
            elif estado == 1 and y1 <= b:
                x = x0 if x1 == x0 or y0 <= b else x0 + (y0 - b) / (y0 - y1) * (x1 - x0)
                nuevo, tipo = 0, "baja"
            else:
                continue
            escalera.append((x, estado))
            escalera.append((x, nuevo))
            flancos.append((x, tipo))
            estado = nuevo
        if escalera[-1][0] < xs[-1]:
            escalera.append((xs[-1], estado))
    return Digital(tuple(escalera), tuple(flancos), inicial, a, b)


@dataclass(frozen=True)
class Evento:
    """Un marcador de evento sobre la traza."""

    x: Decimal
    y: Decimal
    tipo: str          # "sube" | "baja" | "max" | "min"
    etiqueta: str


def eventos(puntos, nivel) -> tuple:
    """Cruces de ``nivel`` (↑ y ↓), máximo y mínimo, ordenados por abscisa."""
    n = _dec(nivel, "nivel")
    salida = []
    for sentido, tipo, marca in (("sube", "sube", "↑"), ("baja", "baja", "↓")):
        for x in cruces(puntos, n, sentido=sentido):
            salida.append(Evento(x, n, tipo, f"{marca} {n.normalize():f}"))
    for tipo, texto in (("max", "máx"), ("min", "mín")):
        p = pico(puntos, tipo=tipo)
        if p is not None:
            salida.append(Evento(p[0], p[1], tipo, f"{texto} {p[1].normalize():f}"))
    return tuple(sorted(salida, key=lambda e: (e.x, e.tipo)))
