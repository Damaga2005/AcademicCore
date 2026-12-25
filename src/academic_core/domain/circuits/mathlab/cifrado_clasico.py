# SPDX-License-Identifier: MIT
"""Cifrado cesar, afín, vigenere y hill, en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: cesar, afin, vigenere, hill.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import enteros as Z
from academic_core.domain.circuits.mathlab.codigos_base import (
    _Q,
    _a_texto,
    _al_num,
    _con_lo_demas,
    _error,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def cesar(texto: str, k: int, trace: Trace | None = None) -> dict:
    """César (x+k) mod 26; descifra con −k; k ≡ k+26."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cesar", "letra → 0..25 → +k mod 26 → letra",
                 why="el desplazamiento cíclico es la definición del César")
    k = int(_Q(k)) % 26
    xs = _al_num(texto)
    trace.hipotesis("sen.cesar_alfabeto", "A-Z sin ñ ni tildes", "cumple")
    cif = [(x + k) % 26 for x in xs]
    if _a_texto([(c - k) % 26 for c in cif]) != _a_texto(xs):
        raise _error("DISCREPANT", "descifrar(cifrar(x)) ≠ x")
    trace.verificacion("sen.cesar_ida_vuelta", "descifrar(cifrar(x)) = x")
    return {"cifrado": _con_lo_demas(texto, _a_texto(cif)), "k": k}


def afin(texto: str, a: int, b: int, trace: Trace | None = None) -> dict:
    """Afín a·x+b mod 26 (descifra con a⁻¹); exige gcd(a,26) = 1."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.afin", "x → a·x+b mod 26 con a invertible",
                 why="sin inverso de a no hay descifrado único")
    a, b = int(_Q(a)) % 26, int(_Q(b)) % 26
    if math.gcd(a, 26) != 1:
        raise _error("BAD_INPUT", f"gcd({a},26) ≠ 1: sin inverso")
    inv = Z.inverso_modular(a, 26, Trace())
    xs = _al_num(texto)
    cif = [(a * x + b) % 26 for x in xs]
    if _a_texto([(inv * (c - b)) % 26 for c in cif]) != _a_texto(xs):
        raise _error("DISCREPANT", "ida y vuelta difieren")
    trace.verificacion("sen.afin_inverso", f"a·a⁻¹ ≡ 1 (a⁻¹ = {inv})")
    return {"cifrado": _con_lo_demas(texto, _a_texto(cif)), "a_inv": inv}


def vigenere(texto: str, clave: str, trace: Trace | None = None) -> dict:
    """Vigenère con clave repetida; descifra restando."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.vigenere", "cada letra con su desplazamiento de la clave",
                 why="Vigenère es César con clave que rota")
    xs, ks = _al_num(texto), _al_num(clave)
    if not ks:
        raise _error("BAD_INPUT", "clave vacía")
    cif = [(x + ks[i % len(ks)]) % 26 for i, x in enumerate(xs)]
    if _a_texto([(c - ks[i % len(ks)]) % 26 for i, c in enumerate(cif)]) != _a_texto(xs):
        raise _error("DISCREPANT", "ida y vuelta difieren")
    trace.verificacion("sen.vigenere_ida_vuelta", "descifrar(cifrar(x)) = x")
    return {"cifrado": _con_lo_demas(texto, _a_texto(cif))}


def _mat_vec_mod(M, v, n):
    return [sum(M[i][j] * v[j] for j in range(len(v))) % n for i in range(len(M))]


def _inv_mod_matriz(M, n, trace) -> list[list[int]]:
    # Gauss-Jordan mod n con pivotes unidad (si no, se dice)
    m = len(M)
    A = [[x % n for x in fila] + [1 if i == j else 0 for j in range(m)]
         for i, fila in enumerate(M)]
    for col in range(m):
        piv = next((r for r in range(col, m) if math.gcd(A[r][col], n) == 1), None)
        if piv is None:
            raise _error("BAD_INPUT", "pivote no invertible mod 26: matriz no válida")
        A[col], A[piv] = A[piv], A[col]
        inv = Z.inverso_modular(A[col][col], n, Trace())
        A[col] = [x * inv % n for x in A[col]]
        for r in range(m):
            if r != col and A[r][col] % n != 0:
                f = A[r][col]
                A[r] = [(x - f * y) % n for x, y in zip(A[r], A[col])]
    odd = [fila[m:] for fila in A]
    trace.regla("sen.hill_inversa", "Gauss-Jordan mod 26 con pivotes unidad",
                why="26 no es cuerpo: solo valen pivotes coprimos con 26")
    return odd


def hill(texto: str, matriz: list[list[int]],
         trace: Trace | None = None) -> dict:
    """Hill con matriz invertible mod 26 (det coprimo con 26)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.hill", "bloques por la matriz; A·A⁻¹ = I (mod 26)",
                 why="Hill es lineal sobre ℤ₂₆: la inversa existe si el "
                     "determinante es coprimo con 26")
    M = [[int(_Q(x)) % 26 for x in fila] for fila in matriz]
    m = len(M)
    xs = _al_num(texto)
    while len(xs) % m:
        xs.append(23)  # relleno X
    inv = _inv_mod_matriz(M, 26, trace)
    bloques = [xs[i:i + m] for i in range(0, len(xs), m)]
    cif = [y for bl in bloques for y in _mat_vec_mod(M, bl, 26)]
    rec = [y for bl in [cif[i:i + m] for i in range(0, len(cif), m)]
           for y in _mat_vec_mod(inv, bl, 26)]
    if rec != xs:
        raise _error("DISCREPANT", "A·A⁻¹ ≠ I (mod 26)")
    trace.verificacion("sen.hill_inversa_ok", "A·A⁻¹ = I (mod 26)")
    return {"cifrado": _a_texto(cif)}
