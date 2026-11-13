# SPDX-License-Identifier: MIT
"""CI-7 ola 19 (§8.10): el ancho de banda finito del osciloscopio.

El §8.10 pide «BW finito» en el osciloscopio. El canal se modela como un
**paso bajo de primer orden** con ``f₋₃dB = BW`` (``τ = 1/(2π·BW)``), el modelo
habitual de un canal analógico; su tiempo de subida 10–90 % es
``τ·ln 9 ≈ 0,35/BW``.

El filtro se aplica a la **traza** (§8.9.2: el instrumento es una vista de los
datos del motor), y de forma **exacta** para la señal que la traza representa:
entre dos muestras la señal es una recta (la interpolación lineal que pinta la
gráfica), y para una entrada en rampa ``x(t) = x₀ + s·(t − t₀)`` la ecuación
``τ·y' = x − y`` tiene solución cerrada::

    y(t₀ + h) = x(t₀ + h) − s·τ + (y₀ − x₀ + s·τ)·e^(−h/τ)

Así el resultado no depende del paso salvo por lo que la propia traza pierde
entre muestras. Condición inicial declarada: ``y(t₀) = x(t₀)`` (el canal en
régimen antes de la ventana).

Límites: un polo, sin el retardo de grupo ni la forma de la respuesta de un
canal real (Gauss, Bessel…); las medidas automáticas del dominio se siguen
calculando sobre la señal **sin** filtrar, y la vista lo dice.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_CIFRAS = 40

#: Anchos de banda que ofrece la vista (Hz); ``None`` = sin límite.
ANCHOS_OSCILOSCOPIO = (None, Decimal("100000000"), Decimal("20000000"),
                       Decimal("1000000"), Decimal("10000"), Decimal("1000"))


def tau_de(bw) -> Decimal:
    """``τ = 1/(2π·BW)`` (s)."""
    bw = Decimal(bw)
    if not bw.is_finite() or bw <= 0:
        raise EntradaInvalida("el ancho de banda debe ser un número positivo")
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        return 1 / (2 * _PI * bw)


def tiempo_subida(bw) -> Decimal:
    """Tiempo de subida 10–90 % de un polo: ``τ·ln 9``."""
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        return tau_de(bw) * Decimal(9).ln()


def filtra_canal(tiempos, valores, bw) -> tuple:
    """La traza vista por un canal de ancho de banda ``bw`` (ver el módulo).

    ``bw = None`` devuelve la traza sin tocar. Los tiempos deben ser
    estrictamente crecientes; si no, se rehúsa (no se reordena una traza).
    """
    valores = tuple(Decimal(str(v)) for v in valores)
    if bw is None:
        return valores
    tiempos = tuple(Decimal(str(t)) for t in tiempos)
    if len(tiempos) != len(valores):
        raise EntradaInvalida("tiempos y valores de distinta longitud")
    if any(b <= a for a, b in zip(tiempos, tiempos[1:])):
        raise EntradaInvalida("los tiempos de la traza no son estrictamente crecientes")
    if not valores:
        return ()
    tau = tau_de(bw)
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        salida = [valores[0]]
        y = valores[0]
        for i in range(1, len(valores)):
            h = tiempos[i] - tiempos[i - 1]
            x0, x1 = valores[i - 1], valores[i]
            s = (x1 - x0) / h
            y = x1 - s * tau + (y - x0 + s * tau) * (-h / tau).exp()
            salida.append(+y)
    return tuple(salida)
