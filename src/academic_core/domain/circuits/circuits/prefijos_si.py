# SPDX-License-Identifier: MIT
"""CI-7 ola 33 (§8.9.3): «Unidades y prefijos automáticos (mV, µA, kHz), eje
rotulado ``magnitud (unidad)``».

Las marcas de los ejes salían con ``.4g`` y sin prefijo (``0.0005``,
``2.5e+04``). Aquí se elige **un** prefijo de ingeniería por eje (potencias de
10³, de p a T) a partir del mayor valor absoluto visible, y las marcas se
escriben divididas por él; el rótulo pasa a ``magnitud (prefijo+unidad)``.

Convenciones (declaradas):

* Prefijo por **eje**, no por marca: todas las marcas de un eje comparten
  escala y se leen sin cambiar de unidad.
* Se elige el exponente ``3k`` con ``10^(3k) ≤ max|v| < 10^(3k+3)``; con
  ``max|v| = 0`` no hay prefijo.
* Unidades que no admiten prefijo (dB, °, %, adimensional): sin prefijo.
* La división es exacta (``Decimal``); solo la escritura redondea a 4 cifras
  significativas, como antes.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

PREFIJOS = {-12: "p", -9: "n", -6: "µ", -3: "m", 0: "", 3: "k", 6: "M", 9: "G", 12: "T"}
SIN_PREFIJO = frozenset({"", "dB", "°", "%", "rad", "deg", "1"})


def exponente_de(maximo_abs) -> int:
    """El exponente de ingeniería (múltiplo de 3, de −12 a 12) para ese máximo."""
    m = abs(Decimal(str(maximo_abs)))
    if m == 0 or not m.is_finite():
        return 0
    e = m.adjusted()                       # 10^e ≤ m < 10^(e+1)
    k = (e // 3) * 3
    return max(-12, min(12, k))


def escala_eje(minimo, maximo, unidad: str) -> tuple:
    """``(factor, sufijo)``: las marcas se escriben como ``v / factor`` y el
    rótulo lleva ``sufijo`` (p. ej. ``(Decimal('1e-3'), 'mV')``)."""
    if unidad in SIN_PREFIJO:
        return Decimal(1), unidad
    e = exponente_de(max(abs(Decimal(str(minimo))), abs(Decimal(str(maximo)))))
    return Decimal(10) ** e, PREFIJOS[e] + unidad


def marca(valor, factor: Decimal) -> str:
    """El valor de una marca dividido por el factor del eje, a 4 cifras."""
    with localcontext() as ctx:
        ctx.prec = 50
        v = Decimal(str(valor)) / factor
    # solo presentación: el formato «g» de Decimal conserva su exponente interno
    # (Decimal('2.5E+2') → '2.5e+2'); a 4 cifras el float no pierde nada visible
    texto = f"{float(v):.4g}"
    return "0" if texto in ("-0", "0") else texto


def rotulo(magnitud: str, sufijo: str) -> str:
    """``magnitud (sufijo)``, o solo la magnitud si no hay unidad."""
    return f"{magnitud} ({sufijo})" if sufijo else magnitud


def con_prefijo(valor, unidad: str) -> str:
    """Un valor suelto con su prefijo: ``con_prefijo(0.0047, 'F') == '4.7 mF'``."""
    factor, sufijo = escala_eje(valor, valor, unidad)
    return f"{marca(valor, factor)} {sufijo}".strip()
