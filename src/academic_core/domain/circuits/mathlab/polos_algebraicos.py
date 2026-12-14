"""Residuos exactos en polos algebraicos (auditoría del 2026-12-07).

Antes ``integral_contorno`` y ``residuo`` solo sabían trabajar en polos de
ℚ(i): con 1/(z² + 2) (polo i·√2), 1/(z² + z + 1) o 1/(z³ − 2) fallaban
cerrados. Aquí se calcula en el anillo ℚ[x]/(s), donde s es un factor libre de
cuadrados del denominador (descomposición de Yun) y x representa «una raíz
cualquiera de s»:

* la serie de Laurent de P/Q en una raíz r de s de multiplicidad k tiene
  coeficientes en ℚ[x]/(s): el residuo es un polinomio A(x) de grado < deg s;
* la suma de A(r) sobre las raíces de un factor racional g de s es la traza
  Tr(A mod g) = Σ aⱼ·pⱼ, con pⱼ las sumas de potencias de las raíces de g
  (identidades de Newton): un racional exacto, sin escribir las raíces;
* si g no existe (los polos interiores no forman un factor racional), el valor
  es numérico y se declara así.

Los polinomios son listas de ``Fraction`` de grado 0 en adelante.

Spec: MATH_LAB, residuos exactos en polos algebraicos (auditoría 2026-12-07) (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: norm, es_cero, suma, escala, resta, mul, divmod_, mod, deriva, monico, mcd, inverso_mod, evalua, taylor, yun, sumas_potencias, traza, raices, factor_de, Polo, coeficientes_laurent, residuo_en_anillo, polos_de, gaussiano, cerca.
"""

from __future__ import annotations

import cmath
from dataclasses import dataclass
from fractions import Fraction
from math import factorial

Pol = list  # list[Fraction], grado 0 primero


# ---------------------------------------------------------------- polinomios

def norm(a: Pol) -> Pol:
    a = [Fraction(c) for c in a]
    while len(a) > 1 and a[-1] == 0:
        a.pop()
    return a or [Fraction(0)]


def es_cero(a: Pol) -> bool:
    return all(c == 0 for c in a)


def suma(a: Pol, b: Pol) -> Pol:
    n = max(len(a), len(b))
    return norm([(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(n)])


def escala(a: Pol, k) -> Pol:
    return norm([c * k for c in a])


def resta(a: Pol, b: Pol) -> Pol:
    return suma(a, escala(b, -1))


def mul(a: Pol, b: Pol) -> Pol:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] += x * y
    return norm(out)


def divmod_(a: Pol, b: Pol) -> tuple[Pol, Pol]:
    a, b = norm(a), norm(b)
    if es_cero(b):
        raise ZeroDivisionError("división por el polinomio 0")
    if len(a) < len(b):
        return [Fraction(0)], a
    q = [Fraction(0)] * (len(a) - len(b) + 1)
    r = list(a)
    for k in range(len(a) - len(b), -1, -1):
        c = r[k + len(b) - 1] / b[-1]
        q[k] = c
        if c:
            for j, y in enumerate(b):
                r[k + j] -= c * y
    return norm(q), norm(r[:len(b) - 1] or [Fraction(0)])


def mod(a: Pol, m: Pol) -> Pol:
    return divmod_(a, m)[1]


def deriva(a: Pol) -> Pol:
    return norm([k * c for k, c in enumerate(a)][1:] or [Fraction(0)])


def monico(a: Pol) -> Pol:
    a = norm(a)
    return [c / a[-1] for c in a]


def mcd(a: Pol, b: Pol) -> Pol:
    a, b = norm(a), norm(b)
    while not es_cero(b):
        a, b = b, mod(a, b)
    return monico(a) if not es_cero(a) else a


def inverso_mod(a: Pol, m: Pol) -> Pol:
    """a⁻¹ en ℚ[x]/(m); ValueError si a no es invertible (comparte raíz con m)."""
    r0, r1 = norm(m), mod(a, m)
    s0, s1 = [Fraction(0)], [Fraction(1)]
    while not es_cero(r1):
        q, r = divmod_(r0, r1)
        r0, r1 = r1, r
        s0, s1 = s1, resta(s0, mul(q, s1))
    if len(r0) != 1:
        raise ValueError("no invertible: comparte una raíz con el módulo")
    return mod(escala(s0, 1 / r0[0]), m)


def evalua(a: Pol, z: complex) -> complex:
    t = 0j
    for c in reversed(a):
        t = t * z + float(c)
    return t


def taylor(a: Pol, j: int) -> Pol:
    """a⁽ʲ⁾/j!"""
    d = a
    for _ in range(j):
        d = deriva(d)
    return escala(d, Fraction(1, factorial(j)))


def yun(q: Pol) -> list[tuple[Pol, int]]:
    """Descomposición libre de cuadrados: q = c·Π sᵢ^i, con sᵢ mónicos coprimos."""
    q = norm(q)
    out = []
    a = mcd(q, deriva(q))
    b = divmod_(q, a)[0]
    c = divmod_(deriva(q), a)[0]
    d = resta(c, deriva(b))
    i = 1
    while len(b) > 1:
        a = mcd(b, d)
        if len(a) > 1:
            out.append((monico(a), i))
        b = divmod_(b, a)[0]
        c = divmod_(d, a)[0]
        d = resta(c, deriva(b))
        i += 1
    return out


def sumas_potencias(g: Pol, hasta: int) -> list[Fraction]:
    """pⱼ = Σ rʲ sobre las raíces de g mónico, j = 0..hasta (Newton)."""
    g = monico(g)
    d = len(g) - 1
    e = [g[d - k] for k in range(d + 1)]          # e[0] = 1, e[k] = coef de z^(d−k)
    p = [Fraction(d)]
    for m in range(1, hasta + 1):
        t = Fraction(0)
        for k in range(1, min(m, d) + 1):
            t -= e[k] * (p[m - k] if m - k > 0 else 0)
        if m <= d:
            t -= m * e[m]
        p.append(t)
    return p


def traza(a: Pol, g: Pol) -> Fraction:
    """Σ a(r) sobre las raíces r de g (con su multiplicidad en g)."""
    a = mod(a, g)
    p = sumas_potencias(g, len(a))
    return sum((c * p[j] for j, c in enumerate(a)), Fraction(0))


# ---------------------------------------------------------- raíces numéricas

def raices(s: Pol) -> list[complex]:
    """Raíces de s (libre de cuadrados), Durand-Kerner pulido con Newton."""
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    s = monico(s)
    if len(s) == 2:
        return [complex(-s[0])]
    r = autovalores_exactos.raices_complejas(s)
    ds = deriva(s)
    pulidas = []
    for z in r:
        z = complex(z)
        for _ in range(60):
            d = evalua(ds, z)
            if d == 0:
                break
            paso = evalua(s, z) / d
            z -= paso
            if abs(paso) < 1e-17 * max(1.0, abs(z)):
                break
        pulidas.append(z)
    return pulidas


def _racional(x: float, tol: float = 1e-9) -> Fraction | None:
    q = Fraction(x).limit_denominator(10 ** 7)
    return q if abs(float(q) - x) <= tol * max(1.0, abs(x)) else None


def factor_de(raices_: list[complex], s: Pol) -> Pol | None:
    """El polinomio mónico Π(z − r) si tiene coeficientes racionales y divide a s
    exactamente; None si no (la conjetura numérica se comprueba con aritmética
    exacta, nunca se acepta sin más)."""
    g = [1 + 0j]
    for r in raices_:
        g = [(g[k - 1] if k > 0 else 0) - r * (g[k] if k < len(g) else 0)
             for k in range(len(g) + 1)]
    exacto = []
    for c in g:
        if abs(c.imag) > 1e-9 * max(1.0, abs(c)):
            return None
        q = _racional(c.real)
        if q is None:
            return None
        exacto.append(q)
    exacto = norm(exacto)
    if es_cero(divmod_(s, exacto)[1]):
        return exacto
    return None


# ----------------------------------------------- serie de Laurent en ℚ[x]/(s)

@dataclass(frozen=True)
class Polo:
    s: Pol                 # factor libre de cuadrados (mónico) al que pertenece
    k: int                 # multiplicidad en Q
    numerico: complex      # la raíz, pulida
    menor: Pol | None      # factor racional de grado ≤ 2 que la contiene, si existe


def coeficientes_laurent(P: Pol, Q: Pol, s: Pol, k: int, n: int) -> list[Pol]:
    """[c₀, …, c_{n−1}] en ℚ[x]/(s) con P/Q(r + u) = u^(−k)·Σ cⱼ uʲ para toda raíz
    r de s (de multiplicidad k en Q)."""
    q = [mod(taylor(Q, j), s) for j in range(k + n)]
    for j in range(k):
        if not es_cero(q[j]):
            raise ValueError("s no tiene la multiplicidad declarada en Q")
    p = [mod(taylor(P, j), s) for j in range(n)]
    inv = inverso_mod(q[k], s)
    c: list[Pol] = []
    for j in range(n):
        t = p[j]
        for l in range(1, j + 1):
            if k + l < len(q):
                t = resta(t, mod(mul(q[k + l], c[j - l]), s))
        c.append(mod(mul(t, inv), s))
    return c


def residuo_en_anillo(P: Pol, Q: Pol, s: Pol, k: int) -> Pol:
    """A(x) con Res(P/Q, r) = A(r) para toda raíz r de s."""
    return coeficientes_laurent(P, Q, s, k, k)[k - 1]


def polos_de(Q: Pol) -> list[Polo]:
    """Todos los polos de 1/Q con su factor libre de cuadrados y, si existe, el
    factor racional de grado ≤ 2 (lineal o cuadrático) que los contiene."""
    out = []
    for s, k in yun(Q):
        rs = raices(s)
        for i, r in enumerate(rs):
            menor = factor_de([r], s)
            if menor is None:
                for j, w in enumerate(rs):
                    if j != i:
                        menor = factor_de([r, w], s)
                        if menor is not None:
                            break
            out.append(Polo(s, k, r, menor))
    return out


def gaussiano(r: complex, s: Pol) -> tuple[Fraction, Fraction] | None:
    """(a, b) racionales con r = a + b·i y s(r) = 0 exactamente, o None."""
    a, b = _racional(r.real), _racional(r.imag)
    if a is None or b is None:
        return None
    re, im = Fraction(0), Fraction(0)
    for c in reversed(s):          # Horner exacto en ℚ(i)
        re, im = re * a - im * b + c, re * b + im * a
    return (a, b) if re == 0 and im == 0 else None


def cerca(r: complex, w: complex) -> bool:
    return abs(r - w) <= 1e-9 * max(1.0, abs(r))


__all__ = ["Polo", "coeficientes_laurent", "residuo_en_anillo", "polos_de", "traza",
           "factor_de", "raices", "yun", "gaussiano", "cerca", "evalua", "mod", "taylor",
           "norm", "monico", "divmod_", "mul", "suma", "escala", "cmath"]
