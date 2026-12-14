# SPDX-License-Identifier: MIT
"""K-medias, em, arboles, pca y svd, en el bloque escindido de ``aprende.py`` (§17).

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``aprende.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: kmedias, em_1d, arbol, pca, svd_2d.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.aprende_base import _Q, _error
from academic_core.domain.circuits.mathlab.trace import Trace


def kmedias(puntos: list, k: int, inicios=None, iters=100,
            trace: Trace | None = None) -> dict:
    """Lloyd a mano; SSE decrece; silueta en [−1,1]."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.kmedias", "asignar → recalcular → repetir (Lloyd)",
                 why="cada paso baja el SSE: converge a un mínimo local (§4.13)")
    X = [[float(_Q(v)) for v in p] for p in puntos]
    k = int(_Q(k))
    if not (1 <= k <= len(X)):
        raise _error("BAD_INPUT", "1 ≤ k ≤ n")
    C = [list(map(float, X[i])) for i in (inicios or range(k))]
    for _ in range(int(iters)):
        asig = [min(range(k), key=lambda j: sum((a - b) ** 2 for a, b in zip(x, C[j])))
                for x in X]
        nuevo = []
        for j in range(k):
            miembros = [X[i] for i in range(len(X)) if asig[i] == j]
            nuevo.append([sum(v[d] for v in miembros) / len(miembros)
                          for d in range(len(X[0]))] if miembros else list(C[j]))
        if all(all(abs(a - b) < 1e-12 for a, b in zip(p, q))
               for p, q in zip(nuevo, C)):
            C = nuevo
            break
        C = nuevo
    sse = sum(sum((a - b) ** 2 for a, b in zip(X[i], C[asig[i]])) for i in range(len(X)))
    # silueta media en [−1,1]
    sil = []
    for i in range(len(X)):
        mismo = [j for j in range(len(X)) if asig[j] == asig[i] and j != i]
        otros = {}
        for j in range(len(X)):
            if asig[j] != asig[i]:
                otros.setdefault(asig[j], []).append(j)
        a = (sum(math.dist(X[i], X[j]) for j in mismo) / len(mismo)) if mismo else 0.0
        b = min((sum(math.dist(X[i], X[j]) for j in v) / len(v) for v in otros.values()),
                default=0.0)
        sil.append((b - a) / max(a, b) if max(a, b) else 0.0)
    if any(not -1 - 1e-9 <= v <= 1 + 1e-9 for v in sil):
        raise _error("DISCREPANT", "silueta fuera de [−1,1]")
    trace.verificacion("sen.kmedias_sse", f"SSE = {sse:.6g}; silueta media "
                       f"{sum(sil) / len(sil):.4g}")
    return {"centroides": C, "SSE": sse, "silueta": sum(sil) / len(sil)}


def em_1d(xs: list, inicios=None, iters=100, trace: Trace | None = None) -> dict:
    """EM de mezcla de 2 gaussianas 1D; log L no decrece; BIC."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.em", "responsabilidades → parámetros → log L",
                 why="el paso M maximiza la verosimilitud esperada: log L no "
                     "decrece (§4.13)")
    X = [float(_Q(v)) for v in xs]
    n = len(X)
    if inicios and len(inicios) == 2:
        m1, m2 = float(inicios[0]), float(inicios[1])
    else:
        m1, m2 = min(X), max(X)
    v1 = v2 = sum((x - sum(X) / n) ** 2 for x in X) / n or 1.0
    pi = 0.5
    prev = None
    for _ in range(int(iters)):
        g1 = [pi / math.sqrt(2 * math.pi * v1) * math.exp(-(x - m1) ** 2 / (2 * v1))
              for x in X]
        g2 = [(1 - pi) / math.sqrt(2 * math.pi * v2) * math.exp(-(x - m2) ** 2 / (2 * v2))
              for x in X]
        r = [a / (a + b) if a + b else 0.5 for a, b in zip(g1, g2)]
        n1, n2 = sum(r), n - sum(r)
        pi = n1 / n
        m1 = sum(a * x for a, x in zip(r, X)) / n1
        m2 = sum((1 - a) * x for a, x in zip(r, X)) / n2
        v1 = sum(a * (x - m1) ** 2 for a, x in zip(r, X)) / n1
        v2 = sum((1 - a) * (x - m2) ** 2 for a, x in zip(r, X)) / n2
        L = sum(math.log(max(a + b, 1e-300)) for a, b in zip(g1, g2))
        if prev is not None and L < prev - 1e-9:
            raise _error("DISCREPANT", "log L decrece")
        prev = L
    bic = math.log(n) * 5 - 2 * prev
    trace.verificacion("sen.em_logl", f"log L = {prev:.6g} (no decrece); BIC = {bic:.6g}")
    return {"mus": (m1, m2), "vars": (v1, v2), "pi": pi, "logL": prev, "BIC": bic}


def _impureza(ys: list, modo="entropia") -> float:
    n = len(ys)
    if n == 0:
        return 0.0
    p = sum(ys) / n
    if modo == "gini":
        return 2 * p * (1 - p)
    import math as _m
    return (-p * _m.log2(p) - (1 - p) * _m.log2(1 - p)) if 0 < p < 1 else 0.0


def arbol(xs: list, ys: list, modo="entropia", trace: Trace | None = None) -> dict:
    """Mejor división 1D por ganancia de información (o Gini)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.arbol", "impureza del padre menos la ponderada de los "
                 "hijos, barriendo umbrales ordenados",
                 why="la ganancia máxima es la mejor pregunta binaria (§4.13)")
    X = [float(_Q(v)) for v in xs]
    Y = [int(_Q(v)) for v in ys]
    if any(v not in (0, 1) for v in Y) or len(X) != len(Y) or not X:
        raise _error("BAD_INPUT", "binario con igual longitud no vacía")
    base = _impureza(Y, modo)
    mejor, umbral = -1.0, None
    for c in sorted(set(X))[:-1]:
        iz = [y for x, y in zip(X, Y) if x <= c]
        de = [y for x, y in zip(X, Y) if x > c]
        if not iz or not de:
            continue
        g = base - (len(iz) * _impureza(iz, modo) + len(de) * _impureza(de, modo)) / len(Y)
        if g > mejor:
            mejor, umbral = g, c
    if mejor is None or mejor < -1e-12:
        raise _error("DISCREPANT", "ganancia negativa")
    trace.verificacion("sen.arbol_ganancia",
                       f"ganancia {mejor:.6g} ≥ 0 en x ≤ {umbral}")
    return {"umbral": umbral, "ganancia": max(mejor, 0.0)}


# ---------------------------------------------------------------------------
# PCA, SVD, redes, atención, RNN/LSTM, SVM
# ---------------------------------------------------------------------------

def pca(X: list, trace: Trace | None = None) -> dict:
    """PCA por autovalores de la covarianza; Σλ = traza; VᵀV = I."""
    from academic_core.domain.circuits.mathlab import deteccion as DT

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.pca", "centrar → covarianza → autovalores (simétrica)",
                 why="el teorema espectral da ejes ortogonales ordenados por "
                     "varianza (§4.13)")
    M = [[float(_Q(v)) for v in fila] for fila in X]
    n, p = len(M), len(M[0])
    med = [sum(f[i] for f in M) / n for i in range(p)]
    C = [[sum((M[k][i] - med[i]) * (M[k][j] - med[j]) for k in range(n)) / (n - 1)
          for j in range(p)] for i in range(p)]
    lam, V = DT._jacobi(C)
    idx = sorted(range(p), key=lambda i: -lam[i])
    lam = [lam[i] for i in idx]
    V = [[V[r][i] for i in idx] for r in range(p)]
    if abs(sum(lam) - sum(C[i][i] for i in range(p))) > 1e-9 * max(1.0, sum(lam)):
        raise _error("DISCREPANT", "Σλ ≠ traza")
    for i in range(p):
        for j in range(p):
            if abs(sum(V[r][i] * V[r][j] for r in range(p)) - (1 if i == j else 0)) > 1e-9:
                raise _error("DISCREPANT", "VᵀV ≠ I")
    tot = sum(lam)
    trace.verificacion("sen.pca_traza",
                       f"varianza explicada {[f'{v / tot:.4g}' for v in lam]}")
    return {"autovalores": lam, "ejes": V, "var_explicada": [v / tot for v in lam]}


def svd_2d(X: list, trace: Trace | None = None) -> dict:
    """SVD por valores propios de XᵀX; PCA por SVD da los mismos ejes."""
    from academic_core.domain.circuits.mathlab import deteccion as DT

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.svd", "V y σ² de XᵀX; U = XV/σ",
                 why="la SVD factoriza por los mismos ejes que la PCA")
    M = [[float(_Q(v)) for v in fila] for fila in X]
    n = len(M)
    if n == 0 or any(len(f) != 2 for f in M):
        raise _error("BAD_INPUT", "X con filas de 2 columnas")
    XtX = [[sum(M[k][i] * M[k][j] for k in range(n)) for j in range(2)] for i in range(2)]
    lam, V = DT._jacobi(XtX)
    idx = sorted(range(2), key=lambda i: -lam[i])
    lam = [max(lam[i], 0.0) for i in idx]
    sig = [math.sqrt(v) for v in lam]
    Vs = [[V[r][i] for i in idx] for r in range(2)]          # columnas en el orden de σ
    U = [[sum(M[r][j] * Vs[j][i] for j in range(2)) / sig[i] if sig[i] > 1e-12 else 0.0
          for i in range(2)] for r in range(n)]
    # segundo camino: U·Σ·Vᵀ reconstruye X
    esc = max(1.0, max(abs(v) for f in M for v in f))
    for r in range(n):
        for c in range(2):
            if abs(sum(U[r][k] * sig[k] * Vs[c][k] for k in range(2)) - M[r][c]) > 1e-9 * esc:
                raise _error("DISCREPANT", "U·Σ·Vᵀ no reconstruye X")
    # y U con columnas ortonormales (las de σ > 0): sin esto cualquier V ortogonal pasa
    for i in range(2):
        for j in range(2):
            if sig[i] > 1e-12 and sig[j] > 1e-12:
                uij = sum(U[r][i] * U[r][j] for r in range(n))
                if abs(uij - (1.0 if i == j else 0.0)) > 1e-9:
                    raise _error("DISCREPANT", "UᵀU ≠ I: los σ no son los valores singulares")
    trace.verificacion("sen.svd_singulares",
                       f"σ = {[f'{v:.6g}' for v in sig]}; U·Σ·Vᵀ = X")
    return {"sigma": sig, "U": U, "V": Vs}
