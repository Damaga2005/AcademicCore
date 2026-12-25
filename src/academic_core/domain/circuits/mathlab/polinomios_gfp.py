# SPDX-License-Identifier: MIT
"""Polinomios sobre gf(p), en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: poli_gfp.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import enteros as Z
from academic_core.domain.circuits.mathlab.codigos_base import _Q, _ent, _error
from academic_core.domain.circuits.mathlab.trace import Trace


def escribe(c) -> str:
    """[1, 0, 1] → x² + 1: los coeficientes van del término suelto hacia arriba."""
    ts = [(str(a) if a != 1 or not k else "") + ("" if not k else "x" if k == 1 else "x" + str(k).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")))
          for k, a in reversed(list(enumerate(c))) if a]
    return " + ".join(ts) or "0"


def poli_gfp(coefs: list, p: int, trace: Trace | None = None) -> dict:
    """Polinomio sobre GF(p): irreducibilidad (Rabin) y valores en el cuerpo."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.poligfp", "Rabin con el cuerpo primo como base",
                 why="sobre GF(p) la irreducibilidad se decide sin factorizar")
    p = _ent(p)
    if p < 2 or any(p % d == 0 for d in range(2, p)):
        raise _error("BAD_INPUT", "p primo")
    c = [int(_Q(v)) % p for v in coefs]
    while len(c) > 1 and c[-1] == 0:
        c.pop()
    n = len(c) - 1
    if n < 1:
        raise _error("BAD_INPUT", "grado ≥ 1")

    def mul(A, B):
        R = [0] * (len(A) + len(B) - 1)
        for i, a in enumerate(A):
            for j, b in enumerate(B):
                R[i + j] = (R[i + j] + a * b) % p
        return R

    def divmod_(A, B):
        A = list(A)
        q = [0] * max(1, len(A) - len(B) + 1)
        inv = Z.inverso_modular(B[-1], p, Trace())
        while len(A) >= len(B) and any(A):
            k = len(A) - len(B)
            f = A[-1] * inv % p
            q[k] = f
            for i in range(len(B)):
                A[k + i] = (A[k + i] - f * B[i]) % p
            while len(A) > 1 and A[-1] == 0:
                A.pop()
        return q, A

    def ppow(base, e, mod):
        r, b = [1], list(base)
        while e:
            if e & 1:
                r = divmod_(mul(r, b), mod)[1]
            b = divmod_(mul(b, b), mod)[1]
            e >>= 1
        return r

    x = [0, 1]
    resto = divmod_(ppow(x, p ** n, c), c)[1]
    es_x = n == 1 or len(resto) == 2 and resto[0] == 0 and resto[1] == 1      # de primer grado no hay nada que partir
    divs = {d for d in range(1, n) if n % d == 0}
    ok = es_x
    for dd in divs:
        g = ppow(x, p ** dd, c)
        g = [(g[i] if i < len(g) else 0) - (1 if i == 1 else 0)
             for i in range(max(len(g), 2))]
        while len(g) > 1 and g[-1] == 0:
            g.pop()
        if not any(g):
            ok = False
            continue
        # mcd(g, f) por Euclides (constante ⟺ coprimos)
        u, v = g, list(c)
        while any(u):
            _, r_ = divmod_(v, u)
            while len(r_) > 1 and r_[-1] == 0:
                r_.pop()
            v, u = u, r_
        while len(v) > 1 and v[-1] == 0:
            v.pop()
        if len(v) != 1:
            ok = False
    # segundo camino: probar todos los divisores mónicos de grado ≤ n/2 si caben
    import itertools
    factores = None
    if sum(p ** d for d in range(1, n // 2 + 1)) <= 20000:
        queda, factores, d = list(c), {}, 1
        while len(queda) - 1 >= 2 * d:                           # el de menor grado que divide es irreducible
            for cola in itertools.product(range(p), repeat=d):
                g = list(cola) + [1]
                while len(queda) - 1 >= d and not any(divmod_(queda, g)[1]):
                    queda = divmod_(queda, g)[0]
                    while len(queda) > 1 and queda[-1] == 0:
                        queda.pop()
                    factores[tuple(g)] = factores.get(tuple(g), 0) + 1
            d += 1
        lider = queda[-1]
        if len(queda) > 1:
            g = tuple(x * Z.inverso_modular(lider, p, Trace()) % p for x in queda)
            factores[g] = factores.get(g, 0) + 1
        prod = [lider]
        for g, k in factores.items():
            for _ in range(k):
                prod = mul(prod, list(g))
        if prod != c or (len(factores) == 1 and sum(factores.values()) == 1) != ok:
            raise _error("DISCREPANT", "los factores no dan el polinomio de partida")
        factores = (lider, factores)
        hay = False
        for d in range(1, n // 2 + 1):
            for cola in itertools.product(range(p), repeat=d):
                if not any(divmod_(c, list(cola) + [1])[1]):
                    hay = True
                    break
            if hay:
                break
        if hay == ok:
            raise _error("DISCREPANT", "Rabin y la búsqueda de divisores no coinciden")
    trace.verificacion("sen.poligfp_rabin",
                       f"{'irreducible' if ok else 'reducible'} sobre GF({p})")
    return {"irreducible": ok, "factores": factores, "coefs": c}
