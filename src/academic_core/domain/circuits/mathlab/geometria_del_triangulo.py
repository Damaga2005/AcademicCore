# SPDX-License-Identifier: MIT
"""Incentro, circunferencia inscrita, alturas y medianas de un triángulo dado por sus vértices, en el plano o en el espacio."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab.trace import Trace


def _incentro(vs: list[G.Punto], lados: list[G.Raiz], area: G.Raiz) -> tuple[str, str, list[float]]:
    """(a·A + b·B + c·C)/(a + b + c), con a el lado de enfrente de A. Exacto si los tres lados llevan la misma raíz; si no, con decimales."""
    r = {x.r if x.b else 1 for x in lados}
    if len(r) == 1:
        w = [x.b if x.b else x.a for x in lados]             # la raíz común se va al dividir
        total = sum(w)
        centro = tuple(sum((k * p[i] for k, p in zip(w, vs, strict=True)), Fraction(0)) / total for i in range(len(vs[0])))
        c2 = _entre_raiz(area.por(Fraction(2) / total), next(iter(r)))
        return G.escrito(centro), G.con_decimal(c2), [float(c) for c in centro]
    v = [x.valor() for x in lados]
    centro_f = [sum(k * float(p[i]) for k, p in zip(v, vs, strict=True)) / sum(v) for i in range(len(vs[0]))]
    return "≈ (" + ", ".join(f"{c:.8g}" if abs(c) > 1e-12 else "0" for c in centro_f) + ")", f"≈ {2 * area.valor() / sum(v):.10g}", centro_f


def _entre_raiz(x: G.Raiz, r: int) -> G.Raiz:
    """x/√r, con x = k·√s."""
    q = (x.b**2 * x.r if x.b else x.a**2) / r
    return G.raiz(q)


def elementos(a: G.Punto, b: G.Punto, c: G.Punto, trace: Trace) -> dict[str, str]:
    vs = [a, b, c]
    enfrente = [(b, c), (c, a), (a, b)]
    lados = [G.raiz(G.escalar(G.menos(p, q), G.menos(p, q))) for p, q in enfrente]
    u, v = G.menos(b, a), G.menos(c, a)
    n = G.vectorial(u + (Fraction(0),) * (3 - len(u)), v + (Fraction(0),) * (3 - len(v)))
    cuatro = G.escalar(n, n)                                 # el cuadrado del doble del área
    centro, radio, numeros = _incentro(vs, lados, G.raiz(cuatro / 4))
    trace.regla("geometria.incentro", f"Incentro: {centro}", why="es la media de los vértices, pesando cada uno con el lado de enfrente; está a la misma distancia de los tres lados")
    alturas, rectas, medianas = [], [], []
    for nombre, p, (q, r) in zip("ABC", vs, enfrente, strict=True):
        lado = G.menos(r, q)
        h2 = cuatro / G.escalar(lado, lado)
        k = G.escalar(G.menos(p, q), lado) / G.escalar(lado, lado)
        pie = tuple(x + k * d for x, d in zip(q, lado, strict=True))
        if G.escalar(G.menos(p, pie), G.menos(p, pie)) != h2:     # segundo camino: la distancia al pie, y no 2·área/lado
            raise G.discrepa("la altura no coincide con la distancia al pie")
        alturas.append(f"desde {nombre} {G.con_decimal(G.raiz(h2))}")
        if len(p) == 2:
            rectas.append(f"desde {nombre} {G.lineal(lado, -G.escalar(lado, p)).texto()}")
        medio = tuple((x + y) / 2 for x, y in zip(q, r, strict=True))
        medianas.append(f"desde {nombre} {G.con_decimal(G.raiz(G.escalar(G.menos(p, medio), G.menos(p, medio))))}")
    trace.verificacion("geometria.alturas", "Cada altura, 2·área entre su lado, coincide con la distancia del vértice a su pie")
    d = [_distancia(numeros, q, r) for q, r in enfrente]
    if max(d) - min(d) > 1e-6 * (1 + max(d)):
        raise G.discrepa("el incentro no está a la misma distancia de los tres lados")
    return {"Incentro": centro, "Radio de la inscrita": radio, "Alturas": "; ".join(alturas), **({"Rectas de las alturas": "; ".join(rectas)} if rectas else {}), "Medianas": "; ".join(medianas)}


def _distancia(p: list[float], q: G.Punto, r: G.Punto) -> float:
    lado = [float(y - x) for x, y in zip(q, r, strict=True)]
    w = [x - float(y) for x, y in zip(p, q, strict=True)]
    k = sum(x * y for x, y in zip(w, lado, strict=True)) / sum(x * x for x in lado)
    return math.dist(w, [k * x for x in lado])


__all__ = ["elementos"]
