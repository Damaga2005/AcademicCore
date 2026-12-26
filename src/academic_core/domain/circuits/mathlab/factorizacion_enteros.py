# SPDX-License-Identifier: MIT
"""Factorización completa sobre ℚ, con una letra o con varias: x⁶ + x⁵ + …, a² − b², x³ + y³ + z³ − 3xyz.

Con una letra: se parte módulo un primo mayor que el doble de cualquier coeficiente que pueda tener un factor (cota de Mignotte) y se
recomponen los factores enteros probando grupos (Zassenhaus sin levantamiento, porque el primo ya es bastante grande).
Con varias: cada letra se cambia por una potencia de t tan separada que no se mezclan (Kronecker), se parte en t y se recompone.
En los dos casos se prueban todos los grupos posibles: lo que queda sin partir no se puede partir sobre ℚ.
"""

from __future__ import annotations

from collections.abc import Iterator
from fractions import Fraction
from itertools import combinations
from math import comb, gcd, isqrt, lcm

from academic_core.errors import UnsupportedError

#: polinomio de una letra: coeficientes enteros, grado 0 primero; de varias: {exponentes: coeficiente entero}
Uno = list[int]
Varias = dict[tuple[int, ...], int]
MAX_GRADO = 120
MAX_GRUPOS = 60_000


def _limite(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# -- módulo p
def _recorta(a: Uno) -> Uno:
    while a and a[-1] == 0:
        a.pop()
    return a


def _divide(a: Uno, b: Uno, p: int) -> tuple[Uno, Uno]:
    a = a[:]
    inverso, q = pow(b[-1], -1, p), [0] * max(0, len(a) - len(b) + 1)
    for k in range(len(a) - len(b), -1, -1):
        c = a[k + len(b) - 1] * inverso % p
        q[k] = c
        if c:
            for i, v in enumerate(b):
                a[k + i] = (a[k + i] - c * v) % p
    return _recorta(q), _recorta(a[:len(b) - 1])


def _por(a: Uno, b: Uno, p: int) -> Uno:
    if not a or not b:
        return []
    out = [0] * (len(a) + len(b) - 1)
    for i, u in enumerate(a):
        if u:
            for j, v in enumerate(b):
                out[i + j] += u * v
    return _recorta([c % p for c in out])


def _menos(a: Uno, b: Uno, p: int) -> Uno:
    n = max(len(a), len(b))
    return _recorta([((a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0)) % p for i in range(n)])


def _mcd(a: Uno, b: Uno, p: int) -> Uno:
    while b:
        a, b = b, _divide(a, b, p)[1]
    if not a:
        return a
    k = pow(a[-1], -1, p)
    return [c * k % p for c in a]


def _elevado(a: Uno, n: int, m: Uno, p: int) -> Uno:
    out: Uno = [1]
    a = _divide(a, m, p)[1]
    while n:
        if n & 1:
            out = _divide(_por(out, a, p), m, p)[1]
        a = _divide(_por(a, a, p), m, p)[1]
        n >>= 1
    return out


def _modulo_p(f: Uno, p: int) -> list[Uno]:
    """Factores mónicos de f módulo p; f no tiene factores repetidos módulo p. Primero por grados y luego probando polinomios de una serie fija (Cantor–Zassenhaus)."""
    semilla = 1
    k = pow(f[-1], -1, p)
    f = [c * k % p for c in f]
    out: list[Uno] = []
    grado, x = 0, [0, 1]
    while len(f) > 1:
        grado += 1
        if 2 * grado > len(f) - 1:
            out.append(f)
            break
        x = _elevado(x, p, f, p)
        g = _mcd(f, _menos(x, [0, 1], p), p)
        if len(g) > 1:
            pila = [g]
            while pila:
                h = pila.pop()
                if len(h) - 1 == grado:
                    out.append(h)
                    continue
                while True:
                    r = []
                    for _ in range(len(h) - 1):
                        semilla = (semilla * 6364136223846793005 + 1442695040888963407) % 2 ** 64
                        r.append((semilla >> 16) % p)
                    r = _recorta(r)
                    d = _mcd(h, _menos(_elevado(r, (p ** grado - 1) // 2, h, p), [1], p), p) if len(r) > 1 else []
                    if 1 < len(d) < len(h):
                        pila += [d, _divide(h, d, p)[0]]
                        break
            f = _divide(f, g, p)[0]
            x = _divide(x, f, p)[1] if len(f) > 1 else x
    return out


def _es_primo(n: int) -> bool:
    if n < 2 or any(n % q == 0 for q in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37) if n != q):
        return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d, s = d // 2, s + 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if a % n == 0:
            continue
        x = pow(a, d, n)
        if x not in (1, n - 1) and all((x := x * x % n) != n - 1 for _ in range(s - 1)):
            return False
    return True


# -- una letra, con enteros
def _primitivo(f: Uno) -> Uno:
    g = gcd(*f) or 1
    return [c // (g if f[-1] > 0 else -g) for c in f]


def _cociente(a: Uno, b: Uno) -> Uno | None:
    """a / b si sale exacto con enteros."""
    a, q = a[:], [0] * (len(a) - len(b) + 1)
    for k in range(len(q) - 1, -1, -1):
        c, r = divmod(a[k + len(b) - 1], b[-1])
        if r:
            return None
        q[k] = c
        if c:
            for i, v in enumerate(b):
                a[k + i] -= c * v
    return None if any(a) else q


def _mcd_enteros(a: Uno, b: Uno) -> Uno:
    while b:
        r = [Fraction(c) for c in a]
        while len(r) >= len(b):
            c = r[-1] / b[-1]
            for i, v in enumerate(b):
                r[len(r) - len(b) + i] -= c * v
            while r and r[-1] == 0:
                r.pop()
        m = lcm(*(c.denominator for c in r)) if r else 1
        a, b = b, _primitivo([int(c * m) for c in r]) if r else []
    return _primitivo(a)


def _sin_repetir(f: Uno) -> list[Uno]:
    """Factores irreducibles de f, primitivo y sin factores repetidos."""
    n = len(f) - 1
    if n <= 1:
        return [f]
    cota = 2 * abs(f[-1]) * comb(n, n // 2) * (isqrt(sum(c * c for c in f)) + 1) + 1
    p = cota | 1
    while True:
        if _es_primo(p) and f[-1] % p:
            m = [c % p for c in f]
            if len(_mcd(m, _recorta([i * c % p for i, c in enumerate(m)][1:]), p)) == 1:
                break
        p += 2
    trozos = _modulo_p(m, p)
    out: list[Uno] = []
    tamano, probados = 1, 0
    while 2 * tamano <= len(trozos):
        for grupo in combinations(range(len(trozos)), tamano):
            probados += 1
            if probados > MAX_GRUPOS:
                raise _limite("hay demasiados grupos de factores que probar")
            # ese producto, si vale, divide a f[-1]·f: su término independiente también, y mirar solo ese es mucho más rápido
            c0 = f[-1] % p
            for i in grupo:
                c0 = c0 * trozos[i][0] % p
            c0 = c0 - p if c0 > p // 2 else c0
            if f[-1] * f[0] % c0 if c0 else f[0]:
                continue
            g: Uno = [f[-1] % p]
            for i in grupo:
                g = _por(g, trozos[i], p)
            g = _primitivo([c - p if c > p // 2 else c for c in g])
            if (q := _cociente(f, g)) is not None:
                out.append(g)
                f = _primitivo(q)
                trozos = [t for i, t in enumerate(trozos) if i not in grupo]
                break
        else:
            tamano += 1
    return [*out, f] if len(f) > 1 else out


def una(f: Uno) -> list[tuple[Uno, int]]:
    """(factor irreducible, veces) de un polinomio con coeficientes enteros; el número que multiplica a todo no va."""
    f = _primitivo(_recorta(f[:]))
    if len(f) - 1 > MAX_GRADO:
        raise _limite(f"el grado pasa de {MAX_GRADO}")
    if len(f) < 2:
        return []
    base = _cociente(f, _mcd_enteros(f, _recorta([i * c for i, c in enumerate(f)][1:])))
    out = []
    for g in _sin_repetir(_primitivo(base or f)):
        veces = 0
        while len(f) >= len(g) and (q := _cociente(f, g)) is not None:
            f, veces = q, veces + 1
        out.append((g, veces))
    return out


# -- varias letras
def _cociente_varias(a: Varias, b: Varias) -> Varias | None:
    a, q, guia = dict(a), {}, max(b)
    while a:
        m = max(a)
        c, r = divmod(a[m], b[guia])
        e = tuple(u - v for u, v in zip(m, guia))
        if r or min(e) < 0:
            return None
        q[e] = c
        for k, v in b.items():
            s = tuple(u + w for u, w in zip(e, k))
            a[s] = a.get(s, 0) - c * v
            if not a[s]:
                del a[s]
    return q


def _grupos(piezas: list[tuple[Uno, int]]) -> Iterator[tuple[int, ...]]:
    """Cuántas veces entra cada pieza, de menos piezas a más."""
    def reparte(k: int, quedan: int) -> Iterator[tuple[int, ...]]:
        if k == len(piezas):
            if not quedan:
                yield ()
            return
        for v in range(min(piezas[k][1], quedan) + 1):
            for resto in reparte(k + 1, quedan - v):
                yield (v, *resto)
    for total in range(1, sum(m for _f, m in piezas) + 1):
        yield from reparte(0, total)


def _signo(f: Varias) -> Varias:
    g = gcd(*f.values()) * (1 if f[max(f, key=lambda m: (sum(m), m))] > 0 else -1)
    return {m: c // g for m, c in f.items()}


def varias(f: Varias) -> list[tuple[Varias, int]]:
    """(factor irreducible, veces) de un polinomio de varias letras con coeficientes enteros; sin el número de delante."""
    n = len(next(iter(f)))
    out: list[tuple[Varias, int]] = []
    menor = tuple(min(m[i] for m in f) for i in range(n))
    for i, k in enumerate(menor):
        if k:
            out.append(({tuple(int(i == j) for j in range(n)): 1}, k))
    f = _signo({tuple(u - v for u, v in zip(m, menor)): c for m, c in f.items()})
    grados = {sum(m) for m in f}
    if len(grados) == 1 and grados != {0} and n > 1:       # todos los términos del mismo grado: a² − b² es t² − 1 y se vuelve a poner la b
        ultima = max(i for i in range(n) if any(m[i] for m in f))
        llano = {tuple(0 if i == ultima else v for i, v in enumerate(m)): c for m, c in f.items()}
        for g, k in varias(llano):
            d = max(map(sum, g))
            out.append((_signo({tuple(d - sum(m) if i == ultima else v for i, v in enumerate(m)): c for m, c in g.items()}), k))
        return out
    bases, paso = [], 1
    for i in range(n):
        bases.append(paso)
        paso *= max(m[i] for m in f) + 1
    grado = max(sum(e * b for e, b in zip(m, bases)) for m in f)
    if grado == 0:
        return out
    if grado > MAX_GRADO:
        raise _limite("hay demasiadas letras o exponentes demasiado altos para probar todos los factores")

    def llana(g: Varias) -> Uno:
        t = [0] * (max(sum(e * b for e, b in zip(m, bases)) for m in g) + 1)
        for m, c in g.items():
            t[sum(e * b for e, b in zip(m, bases))] = c
        return t

    def vuelta(t: Uno) -> Varias:
        g = {}
        for k, c in enumerate(t):
            if c:
                m = []
                for b in reversed(bases):
                    e, k = divmod(k, b)
                    m.append(e)
                g[tuple(reversed(m))] = c
        return g

    piezas, probados = una(llana(f)), 0
    while piezas:
        for grupo in _grupos(piezas):
            probados += 1
            if probados > MAX_GRUPOS:
                raise _limite("hay demasiados grupos de factores que probar")
            g: Uno = [1]
            for (t, _m), v in zip(piezas, grupo):
                for _ in range(v):
                    s = [0] * (len(g) + len(t) - 1)
                    for i, a in enumerate(g):
                        for j, b in enumerate(t):
                            s[i + j] += a * b
                    g = s
            h = vuelta(g)
            q = _cociente_varias(f, h)
            if q is None:
                continue
            veces = 0
            while q is not None:
                f, veces = q, veces + 1
                q = _cociente_varias(f, h)
            out.append((_signo(h), veces))
            piezas = [(t, m - v * veces) for (t, m), v in zip(piezas, grupo) if m - v * veces]
            break
        else:
            break
    return out


def multiplicado(factores: list[tuple[Varias, int]]) -> Varias:
    """El producto, para comprobar."""
    n = len(next(iter(factores[0][0])))
    out: Varias = {(0,) * n: 1}
    for f, k in factores:
        for _ in range(k):
            s: Varias = {}
            for a, u in out.items():
                for b, v in f.items():
                    m = tuple(i + j for i, j in zip(a, b))
                    s[m] = s.get(m, 0) + u * v
            out = {m: c for m, c in s.items() if c}
    return out


def en_enteros(f: dict[tuple[int, ...], Fraction]) -> tuple[Fraction, Varias]:
    """f = número · (polinomio de coeficientes enteros sin factor común)."""
    m = lcm(*(c.denominator for c in f.values()))
    enteros = {k: int(c * m) for k, c in f.items() if c}
    limpio = _signo(enteros)
    k = next(iter(limpio))
    return Fraction(enteros[k], limpio[k] * m), limpio


__all__ = ["en_enteros", "multiplicado", "una", "varias"]
