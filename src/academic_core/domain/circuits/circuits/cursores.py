# SPDX-License-Identifier: MIT
"""CI-7 ola 29 (§8.9.1 y §8.9.3): cursores A/B de una forma de onda.

El §8.9.1 pide en las formas de onda **cursores A/B** con ``Δt``, ``ΔV``,
**pendiente** y ``1/Δt``, y el §8.9.3 la **búsqueda de pico y de cruce**. Hasta
esta ola el osciloscopio solo tenía el cursor de disparo.

Todo sale de la **traza** (muestras ``(x, y)``, §8.9.2), no del solver: vale
igual para datos simulados, analíticos o medidos.

Convenciones (declaradas):

* Entre dos muestras la curva es la **recta** que las une (interpolación lineal,
  la misma que dibuja la gráfica). Fuera del intervalo muestreado no hay
  lectura: ``None``, nunca una extrapolación.
* Las abscisas deben ser **no decrecientes**. Una abscisa repetida es un salto
  (discontinuidad): en ella se lee la **primera** muestra (límite por la
  izquierda), y se dice en ``LecturaAB.avisos``.
* ``pendiente = ΔV/Δt`` es la de la **cuerda** entre A y B, no la derivada en
  un punto. Con ``Δt = 0`` no hay pendiente ni ``1/Δt`` (``None``).
* El pico es el máximo (o mínimo) de las **muestras** del tramo ``[A, B]``,
  más los extremos interpolados en A y B: con interpolación lineal el
  extremo de la recta está siempre en una muestra o en un extremo del tramo.
  La primera ocurrencia gana en un empate.
* Los cruces por un nivel se interpolan linealmente (``sim_medidas._cruces``,
  la misma regla que las medidas de §8.9.4): tocar el nivel y volver no cuenta;
  llegar al nivel en la última muestra sí cuenta.

Aritmética ``Decimal`` con 50 cifras. ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.sim_medidas import _cruces

_PRECISION = 50


def _dec(valor, nombre: str) -> Decimal:
    if isinstance(valor, bool) or isinstance(valor, float):
        raise EntradaInvalida(
            f"{nombre}: no se aceptan float (pierden cifras); usa Decimal, int, "
            "Fraction o texto")
    if isinstance(valor, Decimal):
        if not valor.is_finite():
            raise EntradaInvalida(f"{nombre}: tiene que ser un número finito")
        return valor
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, Fraction):
        with localcontext() as ctx:
            ctx.prec = _PRECISION
            return Decimal(valor.numerator) / Decimal(valor.denominator)
    if isinstance(valor, str):
        try:
            d = Decimal(valor.strip().replace(",", "."))
        except Exception as exc:  # noqa: BLE001 — se traduce
            raise EntradaInvalida(f"{nombre}: «{valor}» no es un número") from exc
        if not d.is_finite():
            raise EntradaInvalida(f"{nombre}: tiene que ser un número finito")
        return d
    raise EntradaInvalida(f"{nombre}: tipo {type(valor).__name__} no admitido")


def _muestras(puntos) -> tuple:
    xs, ys = [], []
    for i, punto in enumerate(puntos):
        try:
            x, y = punto
        except (TypeError, ValueError) as exc:
            raise EntradaInvalida(f"muestra {i}: tiene que ser un par (x, y)") from exc
        xs.append(_dec(x, f"x de la muestra {i}"))
        ys.append(_dec(y, f"y de la muestra {i}"))
    for i in range(1, len(xs)):
        if xs[i] < xs[i - 1]:
            raise EntradaInvalida(
                f"las abscisas tienen que ser no decrecientes: la muestra {i} "
                f"({xs[i]}) va antes que la {i - 1} ({xs[i - 1]})")
    return xs, ys


def valor_en(puntos, x):
    """El valor de la curva en ``x`` por interpolación lineal, o ``None``
    fuera del intervalo muestreado. En una abscisa repetida, la primera."""
    xs, ys = _muestras(puntos)
    return _valor(xs, ys, _dec(x, "x"))


def _valor(xs, ys, x):
    if not xs or x < xs[0] or x > xs[-1]:
        return None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for i, xi in enumerate(xs):
            if xi == x:
                return ys[i]
            if xi > x:
                x0, y0 = xs[i - 1], ys[i - 1]
                return y0 + (ys[i] - y0) * (x - x0) / (xi - x0)
    return None  # pragma: no cover — x ≤ xs[-1] ya devolvió


def _hay_salto(xs, x) -> bool:
    return sum(1 for xi in xs if xi == x) > 1


@dataclass(frozen=True)
class LecturaAB:
    """La lectura de los cursores A y B sobre una curva."""

    xa: Decimal
    xb: Decimal
    ya: object = None            # Decimal | None (fuera de la traza)
    yb: object = None
    dt: Decimal = Decimal(0)     # xb − xa
    dv: object = None            # yb − ya
    pendiente: object = None     # dv/dt (la cuerda)
    inverso_dt: object = None    # 1/dt (p. ej. la frecuencia si A–B es un periodo)
    avisos: tuple = field(default_factory=tuple)


def lectura_ab(puntos, xa, xb) -> LecturaAB:
    """``Δt``, ``ΔV``, pendiente de la cuerda y ``1/Δt`` entre A y B."""
    xs, ys = _muestras(puntos)
    a, b = _dec(xa, "cursor A"), _dec(xb, "cursor B")
    ya, yb = _valor(xs, ys, a), _valor(xs, ys, b)
    avisos = []
    for nombre, x, y in (("A", a, ya), ("B", b, yb)):
        if y is None:
            avisos.append(f"el cursor {nombre} (x = {x}) está fuera de la traza")
        elif _hay_salto(xs, x):
            avisos.append(f"el cursor {nombre} cae en un salto: se lee la "
                          "primera muestra (límite por la izquierda)")
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        dt = b - a
        dv = yb - ya if ya is not None and yb is not None else None
        if dt == 0:
            avisos.append("Δt = 0: sin pendiente ni 1/Δt")
            pendiente = inverso = None
        else:
            pendiente = dv / dt if dv is not None else None
            inverso = 1 / dt
    return LecturaAB(xa=a, xb=b, ya=ya, yb=yb, dt=dt, dv=dv,
                     pendiente=pendiente, inverso_dt=inverso, avisos=tuple(avisos))


def pico(puntos, desde=None, hasta=None, *, tipo: str = "max"):
    """El máximo (``tipo="max"``) o mínimo (``"min"``) en ``[desde, hasta]``
    como ``(x, y)``; ``None`` si el tramo no corta la traza."""
    if tipo not in ("max", "min"):
        raise EntradaInvalida("tipo de pico: «max» o «min»")
    xs, ys = _muestras(puntos)
    if not xs:
        return None
    a = xs[0] if desde is None else _dec(desde, "desde")
    b = xs[-1] if hasta is None else _dec(hasta, "hasta")
    if a > b:
        a, b = b, a
    a, b = max(a, xs[0]), min(b, xs[-1])
    if a > b:
        return None
    candidatos = [(a, _valor(xs, ys, a))]
    candidatos += [(x, y) for x, y in zip(xs, ys) if a < x < b]
    candidatos.append((b, _valor(xs, ys, b)))
    mejor = candidatos[0]
    for c in candidatos[1:]:
        if (tipo == "max" and c[1] > mejor[1]) or (tipo == "min" and c[1] < mejor[1]):
            mejor = c
    return mejor


def cruces(puntos, nivel, *, sentido: str = "ambos", desde=None) -> tuple:
    """Las abscisas donde la curva cruza ``nivel`` (interpoladas)."""
    if sentido not in ("ambos", "sube", "baja"):
        raise EntradaInvalida("sentido del cruce: «ambos», «sube» o «baja»")
    xs, ys = _muestras(puntos)
    n = _dec(nivel, "nivel")
    d = None if desde is None else _dec(desde, "desde")
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return tuple(_cruces(xs, ys, n, sentido, d))


def siguiente_cruce(puntos, nivel, desde, *, sentido: str = "ambos"):
    """El primer cruce estrictamente posterior a ``desde`` (o ``None``)."""
    d = _dec(desde, "desde")
    for x in cruces(puntos, nivel, sentido=sentido, desde=d):
        if x > d:
            return x
    return None
