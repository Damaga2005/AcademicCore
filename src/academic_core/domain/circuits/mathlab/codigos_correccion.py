# SPDX-License-Identifier: MIT
"""Codigos lineales, sindrome, crc, paridad y checksum, en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: codigo_lineal, cotas_codigo, sindrome, crc, paridad, checksum16.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.codigos_base import _ent, _error, _no
from academic_core.domain.circuits.mathlab.trace import Trace


def codigo_lineal(G: list[list[int]], trace: Trace | None = None) -> dict:
    """G → sistemática [I|P] → H = [Pᵀ|I]; 2ᵏ palabras, d_min, G·Hᵀ = 0."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.codigo", "Gauss a forma sistemática (bloque 9) y H "
                 "de la paridad; enumerar las 2ᵏ palabras",
                 why="la forma sistemática lee H directamente y H·c = 0 "
                     "decide pertenencia (§4.10)")
    k = len(G)
    n = len(G[0])
    M = [[x & 1 for x in fila] for fila in G]
    perm = list(range(n))
    fila = 0
    for col in range(n):
        piv = next((r for r in range(fila, k) if M[r][col]), None)
        if piv is None:
            continue
        M[fila], M[piv] = M[piv], M[fila]
        for r in range(k):
            if r != fila and M[r][col]:
                M[r] = [(x ^ y) for x, y in zip(M[r], M[fila])]
        if col != fila:
            for r_ in range(k):
                M[r_][col], M[r_][fila] = M[r_][fila], M[r_][col]
            perm[col], perm[fila] = perm[fila], perm[col]
        fila += 1
        if fila == k:
            break
    if fila < k:
        raise _error("BAD_INPUT", f"G de rango {fila} < {k}")
    P = [f[k:] for f in M]
    # H = [Pᵀ | I] en el orden permutado; se deshace la permutación
    H = [[P[r][c] for r in range(k)] + [1 if c == j else 0 for j in range(n - k)]
         for c in range(n - k)]
    Hh = [[0] * n for _ in range(n - k)]
    for i in range(n - k):
        for j in range(n):
            Hh[i][perm[j]] = H[i][j]
    # G·Hᵀ = 0 con la G original
    for i in range(k):
        for j in range(n - k):
            if sum(G[i][t] * Hh[j][t] for t in range(n)) % 2:
                raise _error("DISCREPANT", "G·Hᵀ ≠ 0")
    if k > 12:
        raise _no("k > 12: sin enumerar las 2ᵏ palabras (se dice)")
    pals = []
    for m in range(2 ** k):
        u = [(m >> i) & 1 for i in range(k)]
        pals.append([sum(u[i] * G[i][j] for i in range(k)) % 2 for j in range(n)])
    for c in pals:
        if any(sum(Hh[j][t] * c[t] for t in range(n)) % 2 for j in range(n - k)):
            raise _error("DISCREPANT", "palabra con síndrome ≠ 0")
    pesos = sorted(sum(c) for c in pals[1:])
    d = pesos[0]
    trace.verificacion("sen.codigo_ght",
                       f"G·Hᵀ = 0; {2 ** k} palabras; d = {d}")
    cot = cotas_codigo(n, k, d, trace)
    return {"H": Hh, "palabras": pals, "n": n, "k": k, "d": d,
            "detecta": d - 1, "corrige": (d - 1) // 2, **cot}


def cotas_codigo(n: int, k: int, d: int, trace: Trace | None = None) -> dict:
    """Cotas de un código binario [n, k, d]: Singleton d ≤ n − k + 1 (MDS si se
    alcanza) y Hamming (empaquetado) 2ᵏ·Σ_{i≤t} C(n, i) ≤ 2ⁿ (perfecto si se
    alcanza), con t = ⌊(d − 1)/2⌋. Un código que las viola no existe."""
    trace = trace if trace is not None else Trace()
    n, k, d = _ent(n, "n"), _ent(k, "k"), _ent(d, "d")
    if not (1 <= k <= n and 1 <= d <= n):
        raise _error("BAD_INPUT", "1 ≤ k ≤ n y 1 ≤ d ≤ n")
    t = (d - 1) // 2
    singleton = n - k + 1
    bola = sum(math.comb(n, i) for i in range(t + 1))
    if d > singleton or 2 ** k * bola > 2 ** n:
        raise _error("BAD_INPUT", f"no existe un código binario [{n},{k},{d}]: "
                     f"Singleton pide d ≤ {singleton}; Hamming, 2^{k}·{bola} ≤ 2^{n}")
    mds = d == singleton
    perfecto = 2 ** k * bola == 2 ** n
    trace.verificacion("sen.cotas",
                       f"Singleton: d = {d} ≤ n − k + 1 = {singleton}"
                       f"{' (MDS)' if mds else ''}; Hamming: 2^{k}·{bola} ≤ 2^{n}"
                       f"{' (perfecto)' if perfecto else ''}")
    return {"singleton": singleton, "mds": mds, "esfera": bola, "perfecto": perfecto}


def sindrome(H: list[list[int]], r: list[int],
             trace: Trace | None = None) -> dict:
    """s = H·r: 0, columna j (un error) o aviso de más errores."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.sindrome", "s = H·r; la columna idéntica marca el bit",
                 why="con ≤ t errores el síndrome localiza; con más, se avisa "
                     "en vez de corregir mal (§4.10)")
    n = len(r)
    if not H or n == 0 or any(len(f) != n for f in H):
        raise _error("BAD_INPUT", f"H tiene que tener {n} columnas (una por bit de r)")
    if any(v not in (0, 1) for f in H for v in f) or any(v not in (0, 1) for v in r):
        raise _error("BAD_INPUT", "H y r son binarias (0/1)")
    s = [sum(H[j][t] * r[t] for t in range(n)) % 2 for j in range(len(H))]
    if not any(s):
        trace.verificacion("sen.sindrome_cero", "s = 0: sin errores")
        return {"sindrome": s, "corrige": None}
    cols = [[H[j][t] for j in range(len(H))] for t in range(n)]
    if s in cols:
        j = cols.index(s)
        c = list(r)
        c[j] ^= 1
        if any(sum(H[i][t] * c[t] for t in range(n)) % 2 for i in range(len(H))):
            raise _error("DISCREPANT", "la palabra corregida no tiene síndrome 0")
        trace.verificacion("sen.sindrome_uno",
                           f"s = columna {j + 1}: se cambia ese bit y H·c = 0")
        return {"sindrome": s, "corrige": j, "palabra": c}
    trace.aviso("sen.sindrome_mas", "s sin columna: más de t errores, NO se corrige")
    raise _no("más errores de los corregibles: se avisa, no se inventa")


def distancia_hamming(a, b, trace: Trace | None = None) -> list[int]:
    """Los sitios, contando desde 1, en que dos palabras de bits son distintas."""
    trace = trace if trace is not None else Trace()
    a, b = str(a).strip(), str(b).strip()
    if not a or len(a) != len(b) or set(a + b) - {"0", "1"}:
        raise _error("BAD_INPUT", "las dos palabras tienen que ser de ceros y unos, e igual de largas")
    trace.metodo("sen.hamming", "Se comparan los bits uno a uno", why="la distancia de Hamming es el número de sitios en que no coinciden")
    r = [i for i, (x, y) in enumerate(zip(a, b, strict=True), 1) if x != y]
    if (int(a, 2) ^ int(b, 2)).bit_count() != len(r):
        raise _error("DISCREPANT", "los dos recuentos no coinciden")
    trace.verificacion("sen.hamming_xor", f"la suma sin llevadas tiene {len(r)} unos")
    return r


def _bits(xs) -> list[int]:
    if any(str(x) not in ("0", "1") for x in xs):
        raise _error("BAD_INPUT", "solo hay ceros y unos")
    return [int(x) for x in xs]


def crc(mensaje: list[int], generador: list[int],
        trace: Trace | None = None) -> dict:
    """CRC por división polinómica mod 2; la trama completa da resto 0."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.crc", "añadir r ceros, dividir con XOR, resto = CRC",
                 why="la división larga con XOR es el algoritmo del CRC")
    msg = _bits(mensaje)
    gen = _bits(generador)
    if not gen or gen[0] != 1 or gen[-1] != 1:
        raise _error("BAD_INPUT", "generador con término independiente 1")
    r = len(gen) - 1
    reg = msg + [0] * r
    for i in range(len(msg)):
        if reg[i]:
            for j in range(len(gen)):
                reg[i + j] ^= gen[j]
    resto = reg[len(msg):]
    trama = msg + resto
    reg2 = list(trama)
    for i in range(len(msg)):
        if reg2[i]:
            for j in range(len(gen)):
                reg2[i + j] ^= gen[j]
    if any(reg2[len(msg):]):
        raise _error("DISCREPANT", "la trama completa no da resto 0")
    trace.verificacion("sen.crc_resto0", f"CRC = {resto}; trama con resto 0")
    return {"crc": resto, "trama": trama}


def paridad(bits: list[int], trace: Trace | None = None) -> dict:
    """Bit de paridad par: XOR de todos."""
    trace = trace if trace is not None else Trace()
    b = _bits(bits)
    if not b:
        raise _error("BAD_INPUT", "faltan los bits")
    p = sum(b) % 2
    x = 0
    for v in b + [p]:
        x ^= v
    if x != 0:
        raise _error("DISCREPANT", "el XOR de la palabra con su paridad no es 0")
    trace.verificacion("sen.paridad_xor", f"paridad = {p}; XOR de la palabra = 0")
    return {"paridad": p, "palabra": b + [p]}


def checksum16(palabras: list[int], trace: Trace | None = None) -> dict:
    """Checksum de Internet: suma en complemento a 1 de 16 bits."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.checksum", "suma con acarreo envolvente y complemento",
                 why="el complemento a 1 detecta el 0 y el desborde")
    s = 0
    for w in palabras:
        s += int(w) & 0xFFFF
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    chk = (~s) & 0xFFFF
    # segundo camino: mensaje + checksum suma 0xFFFF
    t = s
    t += chk
    t = (t & 0xFFFF) + (t >> 16)
    if t != 0xFFFF:
        raise _error("DISCREPANT", "mensaje + checksum no da 0xFFFF")
    trace.verificacion("sen.checksum_comp", f"checksum = {chk:#06x}")
    return {"checksum": chk}
