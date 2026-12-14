# SPDX-License-Identifier: MIT
"""Campos gf(2^m), en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: gf2m_irreducible, gf2m_tabla.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab.codigos_base import _ent, _error
from academic_core.domain.circuits.mathlab.trace import Trace


def _g2_mul(a: int, b: int, mod: int) -> int:
    deg = mod.bit_length() - 1
    p = 0
    while b:
        if b & 1:
            p ^= a
        a <<= 1
        if a >> deg:
            a ^= mod
        b >>= 1
    return p


def _g2_grado(a: int) -> int:
    return a.bit_length() - 1


def _g2_divmod(a: int, b: int) -> tuple[int, int]:
    q = 0
    while _g2_grado(a) >= _g2_grado(b) and a:
        s = _g2_grado(a) - _g2_grado(b)
        q ^= 1 << s
        a ^= b << s
    return q, a


def gf2m_irreducible(poli: int, trace: Trace | None = None) -> bool:
    """Rabin: x^(2^m) ≡ x (mod f) y sin factores de grado divisor."""
    m = _g2_grado(poli)
    x = 0b10

    def pot(e: int) -> int:
        r, b, ee = 1, x, e
        while ee:
            if ee & 1:
                r = _g2_divmod(_g2_mul(r, b, poli), poli)[1]
            b = _g2_divmod(_g2_mul(b, b, poli), poli)[1]
            ee >>= 1
        return r
    if pot(2 ** m) ^ x:
        return False
    divs = set()
    d = 1
    while d * d <= m:
        if m % d == 0:
            divs.add(d)
            divs.add(m // d)
        d += 1
    for dd in divs:
        if dd < m:
            g = pot(2 ** dd) ^ x
            # mcd(g, f): Euclides binario
            u, v = g, poli
            while u:
                _, r = _g2_divmod(v, u)
                v, u = u, r
            if v != 1:
                return False
    return True


def gf2m_tabla(m: int, poli: int | None = None,
               trace: Trace | None = None) -> dict:
    """Tabla log/antilog de GF(2^m): potencias de α, inversos, 2^m elementos."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gf2m", "polinomios de grado < m con reducción por el "
                 "irreducible; tabla de α",
                 why="la tabla log/antilog convierte el producto en suma de "
                     "exponentes (§4.9)")
    m = _ent(m)
    if not 1 <= m <= 8:
        raise _error("BAD_INPUT", "1 ≤ m ≤ 8")
    mod = poli if poli is not None else {1: 0b11, 2: 0b111, 3: 0b1011,
                                         4: 0b10011, 5: 0b100101, 6: 0b1000011,
                                         7: 0b10000011,
                                         8: 0b100011011}[m]
    if not gf2m_irreducible(mod):
        raise _error("BAD_INPUT", "el módulo no es irreducible: no es cuerpo")
    trace.hipotesis("sen.gf2m_irred", "módulo irreducible", "cumple")
    N = 2 ** m
    pot, visto, al = [1], {1: 0}, [0] * N
    al[1] = 0
    for k in range(1, N):
        pot.append(_g2_divmod(_g2_mul(pot[-1], 0b10, mod), mod)[1])
        if pot[-1] in visto:
            break
        visto[pot[-1]] = k
        al[pot[-1]] = k
    primitivo = len(visto) == N - 1

    def _mul_plain(a: int, b: int) -> int:
        p = 0
        while b:
            if b & 1:
                p ^= a
            a <<= 1
            b >>= 1
        return p

    inv = {}
    for u in range(1, N):
        # Euclides extendido binario: t0·u + s0·mod = mcd; si es 1, t0 = u⁻¹
        r0, r, t0, t = mod, u, 0, 1
        while r:
            qq, rr = _g2_divmod(r0, r)
            r0, r = r, rr
            t0, t = t, t0 ^ _mul_plain(qq, t)
        inv[u] = t0
    for u in range(1, N):
        if _g2_divmod(_g2_mul(u, inv[u], mod), mod)[1] != 1:
            raise _error("DISCREPANT", "u·u⁻¹ ≠ 1")
    trace.verificacion("sen.gf2m_axiomas",
                       f"{N} elementos; α^{N - 1} = 1"
                       f"{'' if primitivo else ' (α no primitivo)'}")
    return {"potencias": pot[:N - 1] if primitivo else pot, "primitivo": primitivo,
            "orden": N - 1 if primitivo else len(visto)}
