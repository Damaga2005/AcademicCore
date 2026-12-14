# SPDX-License-Identifier: MIT
"""Reparto de shamir, rsa y diffie-hellman, en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: shamir_reparto, shamir_reconstruye, rsa, diffie_hellman.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import enteros as Z
from academic_core.domain.circuits.mathlab.codigos_base import (
    _Q,
    AVISO_PEDAGOGICO,
    _error,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def shamir_reparto(t: int, n: int, p: int, secreto: int, semilla: int = 7,
                   trace: Trace | None = None) -> dict:
    """Shamir (t,n) sobre GF(p): polinomio de grado t−1, partes f(i)."""
    from academic_core.domain.circuits.mathlab import eventos as EV

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.shamir", "término libre = secreto; coeficientes "
                 "sembrados; partes f(1)..f(n)",
                 why="el secreto vive solo en f(0): con t−1 partes cada valor "
                     "es compatible (§4.10)")
    t, n, p, secreto = int(_Q(t)), int(_Q(n)), int(_Q(p)), int(_Q(secreto))
    if not (p > n and p > secreto and 1 < t <= n):
        raise _error("BAD_INPUT", "p primo, p > n, p > secreto, 1 < t ≤ n")
    if any(p % d == 0 for d in range(2, p)):
        raise _error("BAD_INPUT", "p primo")
    trace.hipotesis("sen.shamir_hip", f"p = {p} primo, xᵢ distintos no nulos",
                    "cumple")
    g = EV.Generador(semilla)
    coef = [secreto] + [int(g.uniforme() * p) for _ in range(t - 1)]
    partes = [(i, sum(c * pow(i, k, p) for k, c in enumerate(coef)) % p)
              for i in range(1, n + 1)]
    if shamir_reconstruye(partes[:t], p, t, Trace())["secreto"] != secreto:
        raise _error("DISCREPANT", "las t primeras partes no reconstruyen el secreto")
    trace.verificacion("sen.shamir_grado",
                       f"grado ≤ {t - 1} con f(0) = {secreto}; t partes lo reconstruyen")
    return {"coefs": coef, "partes": partes}


def shamir_reconstruye(partes: list, p: int, t: int,
                        trace: Trace | None = None) -> dict:
    """f(0) por Lagrange; dos subconjuntos deben dar lo mismo."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.shamir_lagrange", "f(0) = Σ yᵢ·Πⱼ≠ᵢ(−xⱼ)/(xᵢ−xⱼ) (mod p)",
                 why="Lagrange en 0 recupera el término libre sin el polinomio")
    p, t = int(_Q(p)), int(_Q(t))
    if p < 2 or any(p % d == 0 for d in range(2, math.isqrt(p) + 1)):
        raise _error("BAD_INPUT", "p primo")
    pts = [(int(_Q(x)) % p, int(_Q(y)) % p) for x, y in partes]
    if len({x for x, _ in pts}) != len(pts) or any(x == 0 for x, _ in pts):
        raise _error("BAD_INPUT", "xᵢ distintos y no nulos (módulo p)")
    if len(pts) < t:
        raise _error("BAD_INPUT", f"hacen falta t = {t} partes y hay {len(pts)}: con "
                                  f"menos del umbral el secreto no está determinado")
    s = 0
    for i, (xi, yi) in enumerate(pts):
        num, den = 1, 1
        for j, (xj, _) in enumerate(pts):
            if i != j:
                num = num * (-xj) % p
                den = den * (xi - xj) % p
        s = (s + yi * num * Z.inverso_modular(den, p, Trace())) % p
    # segundo camino: resolver el sistema de Vandermonde mod p por Gauss
    m = len(pts)
    A = [[pow(x, k, p) for k in range(m)] + [y] for x, y in pts]
    for col in range(m):
        piv = next(r for r in range(col, m) if A[r][col])
        A[col], A[piv] = A[piv], A[col]
        inv = pow(A[col][col], p - 2, p)
        A[col] = [v * inv % p for v in A[col]]
        for r in range(m):
            if r != col and A[r][col]:
                f = A[r][col]
                A[r] = [(v - f * w) % p for v, w in zip(A[r], A[col])]
    if A[0][m] != s:
        raise _error("DISCREPANT", f"Lagrange da {s} y Vandermonde {A[0][m]}")
    trace.verificacion("sen.shamir_s", f"secreto = {s} (Lagrange y Vandermonde)")
    return {"secreto": s}


def rsa(p: int, q: int, e: int, m: int, trace: Trace | None = None) -> dict:
    """RSA pedagógico: n, φ, d = e⁻¹, c = mᵉ, m = c^d."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.rsa", "φ → d por Euclides → cuadrados sucesivos",
                 why="cada paso es aritmética modular con su hipótesis")
    p, q, e, m = (int(_Q(v)) for v in (p, q, e, m))
    if p == q or m < 0:
        raise _error("BAD_INPUT", "p ≠ q primos y 0 ≤ m < n")
    for primo in (p, q):
        if primo < 2 or any(primo % d == 0 for d in range(2, primo)):
            raise _error("BAD_INPUT", f"{primo} no es primo")
    n, phi = p * q, (p - 1) * (q - 1)
    if not m < n:
        raise _error("BAD_INPUT", "m < n")
    trace.hipotesis("sen.rsa_hip", "p ≠ q primos; m < n", "cumple")
    if math.gcd(e, phi) != 1:
        raise _error("BAD_INPUT", "gcd(e, φ) = 1 para que exista d")
    d = Z.inverso_modular(e, phi, Trace())
    c = pow(m, e, n)
    m2 = pow(c, d, n)
    if m2 != m % n or (e * d) % phi != 1:
        raise _error("DISCREPANT", "m^(ed) ≠ m")
    trace.verificacion("sen.rsa_ida_vuelta", f"c = {c}; m^(e·d) ≡ m (mod n)")
    trace.aviso("sen.rsa_aviso", AVISO_PEDAGOGICO)
    return {"n": n, "phi": phi, "d": d, "c": c, "m2": m2, "aviso": AVISO_PEDAGOGICO}


def diffie_hellman(p: int, g: int, a: int, b: int,
                   trace: Trace | None = None) -> dict:
    """DH: A = g^a, B = g^b, s = B^a = A^b (mod p)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.dh", "cada uno eleva lo del otro a su secreto",
                 why="la conmutatividad del exponente da el mismo secreto")
    p, g, a, b = (int(_Q(v)) for v in (p, g, a, b))
    A, B = pow(g, a, p), pow(g, b, p)
    s1, s2 = pow(B, a, p), pow(A, b, p)
    if s1 != s2:
        raise _error("DISCREPANT", "los secretos difieren")
    trace.verificacion("sen.dh_comun", f"secreto común {s1}")
    trace.aviso("sen.dh_aviso", AVISO_PEDAGOGICO)
    return {"A": A, "B": B, "s": s1, "aviso": AVISO_PEDAGOGICO}
