# SPDX-License-Identifier: MIT
"""CI-9 (ola 25): demostración exacta de Ap y As en **toda** una banda.

El muestreo de las bandas (40 puntos) es evidencia en esos puntos. Aquí se
demuestra la desigualdad en el intervalo entero para la `H(s)` diseñada:

`|H(jω)|² = N(x)/D(x)` con `x = ω²` (polinomios reales). «Atenuación ≤ L»
equivale a `P(x) = N(x) − κ·D(x) ≥ 0` con `κ = 10^(−L/10)`, y «≥ L» a
`κ·D(x) − N(x) ≥ 0`. Con los coeficientes pasados **exactamente** a
fracciones, la sucesión de **Sturm** cuenta las raíces reales de `P` en el
intervalo (sin coma flotante); si no hay ninguna y `P` es positivo en un
extremo, la desigualdad vale en todo el intervalo.

Lo que se demuestra, exactamente: la desigualdad con un margen `δ`
(1e-20 dB por defecto) para la `H(s)` con sus coeficientes de 50 cifras. El
margen hace falta porque Chebyshev y el elíptico **tocan** `Ap` y `As` en
varios puntos (igualdad exacta en aritmética exacta, que el redondeo de los
coeficientes puede mover a uno u otro lado en 1e-48).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.control.tf import TransferFunctionTF
from academic_core.domain.engineering.math.trig import decimal_pi, make_context

__all__ = ["prueba_banda"]


def _par(coefs: tuple) -> list:
    """`p(s)·p(−s)` como polinomio en `x = ω²` (`s² = −x`), ascendente."""
    n = len(coefs) - 1
    asc = [Fraction(c) for c in reversed(coefs)]          # a_k s^k
    espejo = [a if k % 2 == 0 else -a for k, a in enumerate(asc)]
    q = [Fraction(0)] * (2 * n + 1)
    for i, a in enumerate(asc):
        if a == 0:
            continue
        for j, b in enumerate(espejo):
            q[i + j] += a * b
    # q(s) es par: s^(2k) = (−x)^k
    return [q[2 * k] * (-1) ** k for k in range(n + 1)]


def _quita_ceros(p: list) -> list:
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def _a_enteros(p: list) -> list:
    """Multiplica por el mcm de los denominadores y divide por el mcd."""
    from math import gcd, lcm
    m = 1
    for c in p:
        m = lcm(m, c.denominator)
    enteros = [int(c * m) for c in p]
    g = 0
    for c in enteros:
        g = gcd(g, abs(c))
    return [c // g for c in enteros] if g else enteros


def _resto(a: list, b: list) -> list:
    """Pseudo-resto de `a` entre `b` con multiplicadores positivos (enteros,
    ascendentes): conserva el signo del resto verdadero."""
    a = a[:]
    lb = b[-1]
    while len(a) >= len(b) and any(a):
        if a[-1] == 0:
            a.pop()
            continue
        la = a[-1]
        desplaza = len(a) - len(b)
        factor = abs(lb)
        signo = 1 if lb > 0 else -1
        a = [c * factor for c in a]
        for i, c in enumerate(b):
            a[i + desplaza] -= signo * la * c
        a.pop()
    return _quita_ceros(a) if a else [0]


def _sturm(p: list) -> list:
    derivada = [k * c for k, c in enumerate(p)][1:] or [0]
    sucesion = [_a_enteros(p), _a_enteros(derivada)]
    while len(sucesion[-1]) > 1 or sucesion[-1][0] != 0:
        r = _resto(sucesion[-2], sucesion[-1])
        if not any(r):
            break
        r = _a_enteros([-c for c in r])
        sucesion.append(r)
        if len(r) == 1:
            break
    return sucesion


def _evalua(p: list, x: Fraction) -> Fraction:
    acc = Fraction(0)
    for c in reversed(p):
        acc = acc * x + c
    return acc


def _signo_infinito(p: list) -> int:
    return (p[-1] > 0) - (p[-1] < 0)


def _variaciones(signos: list) -> int:
    limpios = [s for s in signos if s != 0]
    return sum(1 for a, b in zip(limpios, limpios[1:]) if a != b)


def prueba_banda(tf: TransferFunctionTF, f_bajo: Decimal, f_alto: Decimal | None,
                 limite_db: Decimal, como: str,
                 margen_db: Decimal = Decimal("1e-20")) -> tuple:
    """`(demostrado, raíces, texto)` para `f ∈ [f_bajo, f_alto]` (Hz).

    `como`: `"max"` (atenuación ≤ límite, banda de paso) o `"min"`
    (atenuación ≥ límite, banda de rechazo). `f_alto = None` es infinito.
    """
    ctx = make_context()
    n = _par(tf.num.coeffs)
    d = _par(tf.den.coeffs)
    if como == "max":
        kappa = ctx.power(Decimal(10), -(limite_db + margen_db) / Decimal(10))
        k = Fraction(kappa)
        p = [a - k * b for a, b in _rellena(n, d)]
    else:
        kappa = ctx.power(Decimal(10), -(limite_db - margen_db) / Decimal(10))
        k = Fraction(kappa)
        p = [k * b - a for a, b in _rellena(n, d)]
    p = _quita_ceros(p)
    dos_pi = Fraction(2 * decimal_pi())
    x1 = (dos_pi * Fraction(f_bajo)) ** 2
    x2 = None if f_alto is None else (dos_pi * Fraction(f_alto)) ** 2
    if len(p) == 1:
        ok = p[0] > 0
        return ok, 0, "P constante " + ("positivo" if ok else "no positivo")
    sucesion = _sturm(p)
    v1 = _variaciones([(lambda v: (v > 0) - (v < 0))(_evalua(q, x1)) for q in sucesion])
    if x2 is None:
        v2 = _variaciones([_signo_infinito(q) for q in sucesion])
    else:
        v2 = _variaciones([(lambda v: (v > 0) - (v < 0))(_evalua(q, x2)) for q in sucesion])
    raices = v1 - v2
    positivo = _evalua(p, x1) > 0
    texto = (f"Sturm sobre |H|² en x = ω² ∈ [{float(x1):.6g}, "
             f"{'∞' if x2 is None else f'{float(x2):.6g}'}]: {raices} raíz(ces) de "
             f"P de grado {len(p) - 1}; margen {margen_db} dB")
    return raices == 0 and positivo, raices, texto


def _rellena(a: list, b: list) -> list:
    m = max(len(a), len(b))
    a = a + [Fraction(0)] * (m - len(a))
    b = b + [Fraction(0)] * (m - len(b))
    return list(zip(a, b))
