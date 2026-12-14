# SPDX-License-Identifier: MIT
"""¿Tiene fórmula por radicales una raíz de un polinomio irreducible sobre ℚ?

Abel–Ruffini no dice que NINGÚN quíntico la tenga: x⁵ − 5x + 12 sí la tiene (su
grupo de Galois es D₅, resoluble). Lo que decide es el grupo, y aquí se CERTIFICA
que no es resoluble con el teorema de Dedekind: si p no divide al discriminante ni
al coeficiente principal, los grados de los factores de P módulo p son los ciclos de
un elemento del grupo de Galois. Con eso:

* **Gal = Sₙ** si P es irreducible (grupo transitivo), algún p da un (n−1)-ciclo
  (factores de grados n−1 y 1) y otro da un tipo con un solo 2 y el resto impares
  (una potencia suya es una trasposición): un grupo transitivo con un (n−1)-ciclo es
  doblemente transitivo, y uno doblemente transitivo con una trasposición es Sₙ.
  Sₙ no es resoluble para n ≥ 5.
* **n = 5**: los subgrupos transitivos de S₅ son C₅, D₅, F₂₀, A₅ y S₅; solo los dos
  últimos tienen orden múltiplo de 3. Un factor de grado 3 módulo p da un elemento
  de orden múltiplo de 3, y con él el grupo es A₅ o S₅: no resoluble.

Si no aparece certificado, NO se afirma que sea resoluble: se dice qué tipos se han
visto (en n = 5, solo los de F₂₀ apuntan a que sí lo es, sin probarlo).

Spec: MATH_LAB, teoría de Galois y resolubilidad por radicales (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Certificado, tipo_modulo, certifica.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import lcm

PRIMOS_MAX = 3000


@dataclass(frozen=True)
class Certificado:
    resoluble: bool | None      # False: probado no resoluble; None: sin decidir
    texto: str


def _primos(hasta: int):
    criba = bytearray([1]) * (hasta + 1)
    criba[:2] = b"\x00\x00"
    for i in range(2, int(hasta ** 0.5) + 1):
        if criba[i]:
            criba[i * i::i] = bytearray(len(criba[i * i::i]))
    return [i for i, v in enumerate(criba) if v]


# polinomios sobre GF(p): listas de enteros, índice = grado, sin ceros arriba

def _rec(a):
    while a and a[-1] == 0:
        a.pop()
    return a


def _mod(a, b, p):
    a = _rec(list(a))
    inv = pow(b[-1], p - 2, p)
    while len(a) >= len(b):
        c = a[-1] * inv % p
        k = len(a) - len(b)
        for i, bi in enumerate(b):
            a[i + k] = (a[i + k] - c * bi) % p
        _rec(a)
    return a


def _mul(a, b, p):
    if not a or not b:
        return []
    out = [0] * (len(a) + len(b) - 1)
    for i, u in enumerate(a):
        if u:
            for j, v in enumerate(b):
                out[i + j] = (out[i + j] + u * v) % p
    return _rec(out)


def _mcd(a, b, p):
    a, b = _rec(list(a)), _rec(list(b))
    while b:
        a, b = b, _mod(a, b, p)
    if a:
        inv = pow(a[-1], p - 2, p)
        a = [c * inv % p for c in a]
    return a


def _potencia_x(e: int, f, p):
    """x^e mod f."""
    resultado, base = [1], _mod([0, 1], f, p)
    while e:
        if e & 1:
            resultado = _mod(_mul(resultado, base, p), f, p)
        base = _mod(_mul(base, base, p), f, p)
        e >>= 1
    return resultado


def _resta(a, b, p):
    n = max(len(a), len(b))
    return _rec([((a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0)) % p
                 for i in range(n)])


def _division(a, b, p):
    a = _rec(list(a))
    inv = pow(b[-1], p - 2, p)
    q = [0] * max(len(a) - len(b) + 1, 1)
    while len(a) >= len(b):
        c = a[-1] * inv % p
        k = len(a) - len(b)
        q[k] = c
        for i, bi in enumerate(b):
            a[i + k] = (a[i + k] - c * bi) % p
        _rec(a)
    return _rec(q)


def tipo_modulo(enteros: list[int], p: int) -> list[int] | None:
    """Grados de los factores irreducibles de P mod p (factorización de grados
    distintos), o None si p no sirve (divide al principal o P mod p tiene raíces
    repetidas, es decir p divide al discriminante)."""
    f = _rec([c % p for c in enteros])
    if len(f) != len(enteros):
        return None
    der = _rec([(k * c) % p for k, c in enumerate(f)][1:])
    if not der or len(_mcd(f, der, p)) > 1:
        return None
    inv = pow(f[-1], p - 2, p)
    f = [c * inv % p for c in f]
    grados: list[int] = []
    h, d = [0, 1], 0
    while len(f) - 1 >= 2 * (d + 1):
        d += 1
        h = _potencia_x(p, f, p) if d == 1 else _mod(
            _potencia_x_compuesta(h, p, f), f, p)
        g = _mcd(f, _resta(h, [0, 1], p), p)
        if len(g) > 1:
            grados += [d] * ((len(g) - 1) // d)
            f = _division(f, g, p)
            h = _mod(h, f, p)
    if len(f) > 1:
        grados.append(len(f) - 1)
    return sorted(grados, reverse=True)


def _potencia_x_compuesta(h, p, f):
    """h^p mod f (Frobenius aplicado a h = x^(p^d))."""
    resultado, base, e = [1], _mod(h, f, p), p
    while e:
        if e & 1:
            resultado = _mod(_mul(resultado, base, p), f, p)
        base = _mod(_mul(base, base, p), f, p)
        e >>= 1
    return resultado


def certifica(coefs: list[Fraction]) -> Certificado:
    """Para P irreducible sobre ℚ de grado n ≥ 5 (coeficientes ascendentes)."""
    comun = lcm(*[Fraction(c).denominator for c in coefs])
    enteros = [int(Fraction(c) * comun) for c in coefs]
    n = len(enteros) - 1
    vistos: dict[tuple[int, ...], int] = {}
    ciclo_n1 = trasposicion = tres = None
    tipo_trasposicion: tuple[int, ...] = ()
    tipo_tres: tuple[int, ...] = ()
    for p in _primos(PRIMOS_MAX):
        t = tipo_modulo(enteros, p)
        if t is None:
            continue
        vistos.setdefault(tuple(t), p)
        if t == [n - 1, 1]:
            ciclo_n1 = ciclo_n1 or p
        if not trasposicion and t.count(2) == 1 and all(d % 2 == 1 for d in t if d != 2):
            trasposicion, tipo_trasposicion = p, tuple(t)
        if not tres and n == 5 and 3 in t:
            tres, tipo_tres = p, tuple(t)
        if ciclo_n1 and trasposicion:
            return Certificado(False, (
                f"grupo de Galois S{_sub(n)}, no resoluble: módulo {ciclo_n1} factoriza con "
                f"grados ({n - 1}, 1) —un {n - 1}-ciclo— y módulo {trasposicion} con grados "
                f"{tipo_trasposicion} —una potencia es una "
                f"trasposición— (Dedekind); transitivo por ser irreducible, así que no "
                f"existe fórmula por radicales para estas raíces"))
        if tres:
            return Certificado(False, (
                f"grupo de Galois A₅ o S₅, no resoluble: módulo {tres} factoriza con grados "
                f"{tipo_tres}, un elemento de orden múltiplo de 3 "
                f"(Dedekind), y C₅, D₅ y F₂₀ no lo tienen; no existe fórmula por radicales "
                f"para estas raíces"))
    tipos = ", ".join(str(k) for k in sorted(vistos))
    if n == 5:
        return Certificado(None, (
            f"sin certificado de no resolubilidad en los primos < {PRIMOS_MAX}: solo "
            f"aparecen los tipos {tipos}, todos de F₂₀. Eso apunta a un grupo resoluble "
            f"(C₅, D₅ o F₂₀) y a que SÍ hay fórmula por radicales; la operación «quintica» "
            f"lo decide con la resolvente séxtica y construye la fórmula"))
    return Certificado(None, (
        f"sin certificado: módulo los primos < {PRIMOS_MAX} aparecen los tipos {tipos}, "
        f"y con ellos no se decide si el grupo de Galois es resoluble"))


def _sub(n: int) -> str:
    return "".join("₀₁₂₃₄₅₆₇₈₉"[int(d)] for d in str(n))
