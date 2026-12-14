# SPDX-License-Identifier: MIT
"""K-anonimato, microagregacion y privacidad diferencial, en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: k_anonimato, microagregacion, dp_laplace.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.codigos_base import (
    _Q,
    AVISO_PEDAGOGICO,
    _ent,
    _error,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def k_anonimato(registros: list[dict], quasis: list[str],
                trace: Trace | None = None) -> dict:
    """Clases de equivalencia en los quasi-identificadores; k alcanzado."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.kanon", "agrupar por quasi-identificadores y contar",
                 why="k-anonimato = toda clase con ≥ k registros")
    if not registros or not quasis:
        raise _error("BAD_INPUT", "faltan los registros o los cuasi-identificadores")
    clases: dict[tuple, int] = {}
    for r in registros:
        k = tuple(r.get(q) for q in quasis)
        clases[k] = clases.get(k, 0) + 1
    kmin = min(clases.values())
    if sum(clases.values()) != len(registros):
        raise _error("DISCREPANT", "las clases no reparten todos los registros")
    trace.verificacion("sen.kanon_k", f"k alcanzado = {kmin}")
    return {"k": kmin, "clases": len(clases)}


def microagregacion(registros: list, k: int, trace: Trace | None = None) -> dict:
    """Microagregación MDAV: grupos de al menos k registros sustituidos por su centroide.

    Con el centroide global, el registro más lejano r forma grupo con sus k − 1
    vecinos más cercanos, y el más lejano a r con los suyos; se repite hasta que
    quedan menos de 2k (un grupo, o dos si quedan entre 2k y 3k − 1). La pérdida de
    información es SSE/SST. Se comprueba que cada grupo tiene ≥ k registros, que
    todo registro está en un grupo y que la media global no cambia.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.microagregacion", "MDAV: grupos de ≥ k vecinos sustituidos por su media",
                 why="cada registro publicado coincide con al menos k − 1 más: k-anonimato "
                     "en los atributos numéricos con la menor distorsión posible")
    X = [[_Q(v) for v in (r if isinstance(r, (list, tuple)) else [r])] for r in registros]
    k = _ent(k, "k")
    if k < 2 or len(X) < k or any(len(r) != len(X[0]) for r in X):
        raise _error("BAD_INPUT", "k ≥ 2, al menos k registros, todos con los mismos atributos")

    def media(idx):
        return [sum(X[i][j] for i in idx) / len(idx) for j in range(len(X[0]))]

    def d2(a, b):
        return sum((x - y) ** 2 for x, y in zip(a, b))

    resto = list(range(len(X)))
    grupos: list[list[int]] = []

    def grupo_de(centro):
        orden = sorted(resto, key=lambda i: (d2(X[i], centro), i))
        g = orden[:k]
        for i in g:
            resto.remove(i)
        grupos.append(sorted(g))

    while len(resto) >= 3 * k:
        c = media(resto)
        r = max(resto, key=lambda i: (d2(X[i], c), -i))
        grupo_de(X[r])
        s_ = max(resto, key=lambda i: (d2(X[i], X[r]), -i))
        grupo_de(X[s_])
    if len(resto) >= 2 * k:
        c = media(resto)
        r = max(resto, key=lambda i: (d2(X[i], c), -i))
        grupo_de(X[r])
    if resto:
        grupos.append(sorted(resto))
    publicado = [None] * len(X)
    for g in grupos:
        m = media(g)
        for i in g:
            publicado[i] = m
    total = media(list(range(len(X))))
    sst = sum(d2(r, total) for r in X)
    sse = sum(d2(X[i], publicado[i]) for i in range(len(X)))
    if any(len(g) < k for g in grupos) or sorted(i for g in grupos for i in g) != list(range(len(X))) \
            or media(list(range(len(X)))) != [sum(p[j] for p in publicado) / len(X)
                                              for j in range(len(X[0]))]:
        raise _error("DISCREPANT", "algún grupo con menos de k o la media global cambia")
    perdida = sse / sst if sst else Fraction(0)
    trace.verificacion("sen.microagregacion_k",
                       f"{len(grupos)} grupos, todos con ≥ {k}; media global intacta; "
                       f"pérdida SSE/SST = {float(perdida):.4g}")
    return {"grupos": grupos, "publicado": publicado, "perdida": perdida,
            "aviso": AVISO_PEDAGOGICO}


def dp_laplace(datos: list[float], f_suma, epsilon: float, semilla: int = 1,
               trace: Trace | None = None) -> dict:
    """Mecanismo de Laplace: b = Δf/ε con ruido sembrado; razón ≤ e^ε."""
    from academic_core.domain.circuits.mathlab import eventos as EV

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.dp", "sensibilidad → escala b → ruido sembrado",
                 why="el ruido calibrado a Δf/ε es la garantía (D12)")
    xs = [float(_Q(v)) for v in datos]
    sens = float(_Q(f_suma))
    eps = float(_Q(epsilon))
    if not (eps > 0 and sens >= 0):
        raise _error("BAD_INPUT", "ε > 0, Δf ≥ 0")
    trace.hipotesis("sen.dp_hip", "ε > 0; registros independientes", "cumple")
    b = sens / eps
    g = EV.Generador(int(semilla))
    ruidos = []
    for _ in xs:
        u = g.uniforme() - 0.5
        ruidos.append(-b * math.copysign(math.log(1 - 2 * abs(u)), u)
                      if u != 0 else 0.0)
    # segundo camino: cada ruido devuelve su uniforme por la CDF de Laplace(0, b)
    g2 = EV.Generador(int(semilla))
    for x in ruidos:
        u = g2.uniforme() - 0.5
        if b > 0 and u != 0:
            F = 0.5 * math.exp(x / b) if x < 0 else 1 - 0.5 * math.exp(-x / b)
            if abs(F - (0.5 - u)) > 1e-9:     # X = −b·sgn(u)·ln(1−2|u|) ⇒ F(X) = ½ − u
                raise _error("DISCREPANT", "el ruido no sigue la ley de Laplace(0, b)")
    trace.verificacion("sen.dp_ruido",
                       f"b = Δf/ε = {b:.4g}; cada ruido invierte la CDF de Laplace; "
                       f"E|ruido| = b")
    trace.aviso("sen.dp_aviso", AVISO_PEDAGOGICO)
    return {"b": b, "ruidos": ruidos, "aviso": AVISO_PEDAGOGICO}
