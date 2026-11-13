# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): cursores con pendiente en dB/década.

En el Bode el eje de frecuencia es logarítmico, así que la pendiente que
interesa no es ``ΔdB/Δf`` sino ``ΔdB/Δlog₁₀f`` (**dB/década**, y su equivalente
en dB/octava). Esta lectura es la de :func:`cursores.lectura_ab` pero con la
abscisa en escala logarítmica.

Convenciones (declaradas):

* Las abscisas (frecuencias) tienen que ser **> 0** y no decrecientes.
* Entre dos muestras la curva es la recta en el plano ``(log₁₀ f, y)`` — la
  que se dibuja en un eje log —; fuera de la traza no hay lectura (``None``).
* ``pendiente = (yb − ya)/log₁₀(fb/fa)`` es la de la **cuerda** entre A y B.
  Un polo simple lejos de su esquina da ≈ −20 dB/déc; un cero, +20.
* ``octavas = log₂(fb/fa)`` y ``pendiente_db_octava = pendiente·log₁₀2``.
* Con ``fa = fb`` no hay pendiente (``None``).

Aritmética ``Decimal`` con 50 cifras; ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec, _muestras

_PRECISION = 50


def _positiva(x: Decimal, nombre: str) -> Decimal:
    if x <= 0:
        raise EntradaInvalida(f"{nombre}: la escala logarítmica necesita valores > 0")
    return x


def _valor_log(xs, ys, x):
    """``y`` en ``x`` por interpolación lineal en ``log₁₀ x`` (o ``None``)."""
    if not xs or x < xs[0] or x > xs[-1]:
        return None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for i, xi in enumerate(xs):
            if xi == x:
                return ys[i]
            if xi > x:
                x0, y0 = xs[i - 1], ys[i - 1]
                t = (x / x0).log10() / (xi / x0).log10()
                return y0 + (ys[i] - y0) * t
    return None  # pragma: no cover


@dataclass(frozen=True)
class LecturaLog:
    """La lectura de dos cursores sobre una curva con eje x logarítmico."""

    xa: Decimal
    xb: Decimal
    ya: object = None
    yb: object = None
    decadas: Decimal = Decimal(0)        # log10(xb/xa)
    octavas: Decimal = Decimal(0)        # log2(xb/xa)
    dy: object = None
    pendiente_db_decada: object = None
    pendiente_db_octava: object = None
    avisos: tuple = field(default_factory=tuple)


def lectura_log(puntos, xa, xb) -> LecturaLog:
    """``Δy``, década, octava y pendiente (por década y por octava) entre A y B."""
    xs, ys = _muestras(puntos)
    for i, x in enumerate(xs):
        _positiva(x, f"abscisa de la muestra {i}")
    a = _positiva(_dec(xa, "cursor A"), "cursor A")
    b = _positiva(_dec(xb, "cursor B"), "cursor B")
    ya, yb = _valor_log(xs, ys, a), _valor_log(xs, ys, b)
    avisos = []
    for nombre, x, y in (("A", a, ya), ("B", b, yb)):
        if y is None:
            avisos.append(f"el cursor {nombre} (x = {x}) está fuera de la traza")
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        decadas = (b / a).log10()
        octavas = (b / a).ln() / Decimal(2).ln()
        dy = yb - ya if ya is not None and yb is not None else None
        if decadas == 0:
            avisos.append("A y B coinciden: sin pendiente")
            pend = octava = None
        elif dy is None:
            pend = octava = None
        else:
            pend = dy / decadas
            octava = pend * Decimal(2).log10()
    return LecturaLog(a, b, ya, yb, decadas, octavas, dy, pend, octava, tuple(avisos))
