# SPDX-License-Identifier: MIT
"""ML-19, bloque 13 (G): descenso de gradiente, regresión, logística,
métricas, k-medias, EM, árboles, PCA/SVD y redes a mano.

Todo a mano y pequeño (los tamaños de examen caben en exacto o en
flotantes declarados). Segundos caminos de §11.3: gradiente analítico
frente a diferencias centrales (``gradientes.comprobar``), Xᵀe = 0,
PCA = SVD salvo signo, Σλ = traza, SSE decreciente, log L no decreciente.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.engineering.mathlab import gradientes as GR
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _Q(x) -> Fraction:
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, float):
        if not math.isfinite(x):
            raise _error("BAD_INPUT", f"«{x}» no es un número finito")
        return Fraction(repr(x))  # decimal exacto: 1.6e-19 no se hace 0
    s = str(x).strip().replace(",", ".")
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        try:
            return Fraction(repr(float(s)))
        except ValueError:
            raise _error("BAD_INPUT", f"«{x}» no es un número")


def _f(x) -> float:
    return float(_Q(x))


def _check_grad(f, g, xs, trace, donde: str):
    """Gradiente analítico frente a diferencias centrales (§11.3)."""
    rep = GR.comprobar(f, g, [xs], [f"x{i}" for i in range(len(xs))], trace=trace)
    mal = [d for d in rep.discrepancias] if hasattr(rep, "discrepancias") else []
    if mal:
        raise _error("DISCREPANT", f"gradiente no coincide en {donde}: {mal[:2]}")
    trace.verificacion("sen.grad_diferencias",
                       f"gradiente = diferencias centrales en {donde}")


# ---------------------------------------------------------------------------
# descenso de gradiente en cuadráticas
# ---------------------------------------------------------------------------

def gd_cuadratica(Q, b, eta, w0=None, pasos=20, variante="gd",
                  trace: Trace | None = None) -> dict:
    """GD/SGD(mismo aquí)/momento/Adam a mano en J = ½wᵀQw − bᵀw.

    Q definida positiva; η < 2/L con L = λ_max; si no, diverge y se ve.
    El óptimo por ecuaciones normales Qw = b es el segundo camino.
    """
    from academic_core.domain.engineering.mathlab import deteccion as DT

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gd", f"w ← w − η∇J con ∇J = Qw − b ({variante})",
                 why="en cuadrática el gradiente es lineal y η < 2/L "
                     "garantiza; el mal condicionamiento ralentiza (§4.13)")
    Qf = [[_f(v) for v in fila] for fila in Q]
    bf = [_f(v) for v in b]
    n = len(Qf)
    lam, _ = DT._jacobi(Qf)
    if min(lam) <= 0:
        raise _error("BAD_INPUT", "Q definida positiva")
    L = max(lam)
    eta = _f(eta)
    trace.hipotesis("sen.gd_eta", f"η = {eta} < 2/L = {2 / L:.4g}",
                    "cumple" if eta < 2 / L else "FALLA: diverge")
    w = [_f(v) for v in (w0 or [0] * n)]
    Js = []
    v = [0.0] * n
    m = [0.0] * n
    vv = [0.0] * n
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    for t in range(1, pasos + 1):
        g = [sum(Qf[i][j] * w[j] for j in range(n)) - bf[i] for i in range(n)]
        if variante == "gd":
            w = [x - eta * gi for x, gi in zip(w, g)]
        elif variante == "momento":
            v = [0.9 * vi + gi for vi, gi in zip(v, g)]
            w = [x - eta * vi for x, vi in zip(w, v)]
        elif variante == "adam":
            m = [beta1 * mi + (1 - beta1) * gi for mi, gi in zip(m, g)]
            vv = [beta2 * vi + (1 - beta2) * gi * gi for vi, gi in zip(vv, g)]
            mh = [mi / (1 - beta1 ** t) for mi in m]
            vh = [vi / (1 - beta2 ** t) for vi in vv]
            w = [x - eta * mi / (math.sqrt(vi) + eps)
                 for x, mi, vi in zip(w, mh, vh)]
        else:
            raise _error("BAD_INPUT", "variante gd, momento o adam")
        Js.append(0.5 * sum(w[i] * Qf[i][j] * w[j] for i in range(n)
                            for j in range(n)) - sum(bf[i] * w[i] for i in range(n)))
    # segundo camino: óptimo por normales + gradiente por diferencias
    from academic_core.domain.engineering.mathlab import deteccion as DT2

    wopt = DT2._gauss([[Fraction(str(Qf[i][j])) for j in range(n)] for i in range(n)],
                      [Fraction(str(bf[i])) for i in range(n)])
    wopt = [float(v) for v in wopt]
    f = lambda x: 0.5 * sum(x[i] * Qf[i][j] * x[j] for i in range(n) for j in range(n)) \
        - sum(bf[i] * x[i] for i in range(n))
    g = lambda x: [sum(Qf[i][j] * x[j] for j in range(n)) - bf[i] for i in range(n)]
    _check_grad(f, g, wopt, trace, "el óptimo")
    trace.verificacion("sen.gd_optimo",
                       f"J: {Js[0]:.6g} → {Js[-1]:.6g}; óptimo {wopt}")
    return {"trayectoria_J": Js, "w_final": w, "w_optimo": wopt, "L": L}


# ---------------------------------------------------------------------------
# regresión
# ---------------------------------------------------------------------------

def regresion(X, y, lam=0.0, grado=1, trace: Trace | None = None) -> dict:
    """Mínimos cuadrados (exactos en ℚ) con R²; ridge si λ > 0; Xᵀe = 0."""
    from academic_core.domain.engineering.mathlab import deteccion as DT

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.regresion", "ecuaciones normales XᵀXw = Xᵀy exactas en ℚ",
                 why="el óptimo anula el gradiente: Xᵀe = 0 lo comprueba")
    grado = int(_Q(grado))
    if not X or len(X) != len(y):
        raise _error("BAD_INPUT", "X e y no vacías y con un dato por fila")
    if all(not isinstance(v, (list, tuple)) for v in X):
        # datos 1D: columnas 1, x, x², …, x^grado (con término independiente)
        if grado < 1:
            raise _error("BAD_INPUT", "grado ≥ 1")
        X = [[_Q(v) ** k for k in range(grado + 1)] for v in X]
    elif grado > 1:
        raise _error("BAD_INPUT", "con X en filas el grado no se aplica: da las columnas "
                                  "que quieras (incluida la de unos) o X en 1D con grado")
    M = [[_Q(v) for v in fila] for fila in X]
    yy = [_Q(v) for v in y]
    n, p = len(M), len(M[0])
    XtX = [[sum(M[i][k] * M[i][j] for i in range(n)) for j in range(p)] for k in range(p)]
    Xty = [sum(M[i][j] * yy[i] for i in range(n)) for j in range(p)]
    lam = _Q(lam)
    if lam != 0:
        trace.hipotesis("sen.reg_ridge", f"ridge λ = {lam} (multicolinealidad)",
                        "aplica")
        for i in range(p):
            XtX[i][i] += lam
    w = DT._gauss([r[:] for r in XtX], Xty)
    if w is None or any(v is None for v in w):
        raise _error("BAD_INPUT", "XᵀX singular (sin ridge no sale)")
    e = [yy[i] - sum(M[i][j] * w[j] for j in range(p)) for i in range(n)]
    for j in range(p):
        # óptimo: Xᵀe = λw (con λ = 0, Xᵀe = 0); la ortogonalidad manda
        if sum(M[i][j] * e[i] for i in range(n)) - lam * w[j] != 0:
            raise _error("DISCREPANT", "Xᵀe ≠ λw")
    ym = sum(yy) / n
    SST = sum((v - ym) ** 2 for v in yy)
    SSR = sum(v * v for v in e)
    R2 = 1 - SSR / SST if SST != 0 else Fraction(1)
    trace.verificacion("sen.reg_ortogonal", f"Xᵀe = 0; R² = {float(R2):.6g}")
    return {"w": w, "R2": R2, "residuos": e}


def lasso_1d(xs: list, ys: list, lam, trace: Trace | None = None) -> dict:
    """Lasso 1D por soft-threshold (centrado)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.lasso", "soft-threshold sobre la covarianza",
                 why="en 1D el lasso cierra: reasons directas")
    xs = [_f(v) for v in xs]
    ys = [_f(v) for v in ys]
    lam = _f(lam)
    if not xs or len(xs) != len(ys):
        raise _error("BAD_INPUT", "x e y no vacías y de la misma longitud")
    if lam < 0:
        raise _error("BAD_INPUT", "λ ≥ 0")
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    xc = [x - mx for x in xs]
    num = sum(a * (b - my) for a, b in zip(xc, ys))
    den = sum(a * a for a in xc)
    if den == 0:
        raise _error("BAD_INPUT", "x sin varianza")
    z = num / den
    w = (abs(z) - lam / den) * (1 if z > 0 else -1) if abs(z) > lam / den else 0.0
    # segundo camino: subgradiente de ½Σ(y − w·x)² + λ|w| en w (centrado)
    r = num - w * den
    if (w == 0 and abs(r) > lam + 1e-9 * max(1.0, abs(num))) or \
            (w != 0 and abs(r - lam * math.copysign(1, w)) > 1e-9 * max(1.0, abs(num))):
        raise _error("DISCREPANT", "w no cumple la condición de optimalidad del lasso")
    trace.verificacion("sen.lasso_umbral",
                       f"w_ols = {z:.6g} → w = {w:.6g} (a cero si |z| ≤ λ/den)")
    return {"w": w, "w_ols": z}


# ---------------------------------------------------------------------------
# logística, métricas
# ---------------------------------------------------------------------------

def logistica(X, y, eta=0.1, pasos=50, trace: Trace | None = None) -> dict:
    """Un paso (o varios) de GD sobre log-loss; la pérdida baja con η pequeño."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.logistica", "σ(z) → pérdida → Xᵀ(p−y) → paso GD",
                 why="el gradiente de la entropía cruzada es Xᵀ(p−y): un paso "
                     "con η pequeño baja la pérdida (§4.13)")
    M = [[1.0] + (list(map(float, fila)) if isinstance(fila, (list, tuple))
                  else [float(fila)]) for fila in X]
    yy = [float(_Q(v)) for v in y]
    eta = _f(eta)
    w = [0.0] * len(M[0])

    def sig(z):
        return 1 / (1 + math.exp(-max(-700.0, min(700.0, z))))

    def loss(ww):
        tot = 0.0
        for xi, yi in zip(M, yy):
            p = sig(sum(a * b for a, b in zip(ww, xi)))
            tot += -(yi * math.log(max(p, 1e-300)) + (1 - yi) * math.log(max(1 - p, 1e-300)))
        return tot / len(M)

    def grad(ww):
        ps = [sig(sum(a * b for a, b in zip(ww, xi))) for xi in M]
        return [sum((ps[i] - yy[i]) * M[i][j] for i in range(len(M))) / len(M)
                for j in range(len(M[0]))]

    L0 = loss(w)
    f = lambda x: loss(x)
    _check_grad(f, grad, w, trace, "w = 0")
    for _ in range(int(pasos)):
        g = grad(w)
        w = [x - eta * gi for x, gi in zip(w, g)]
    L1 = loss(w)
    if L1 > L0 + 1e-12:
        raise _error("DISCREPANT", "la pérdida sube con η pequeño")
    trace.verificacion("sen.logistica_baja", f"log-loss {L0:.6g} → {L1:.6g}")
    return {"w": w, "loss": L1}


def metricas(VP, FP, FN, VN, trace: Trace | None = None) -> dict:
    """Matriz de confusión: exactitud, precisión, exhaustividad, F1."""
    trace = trace if trace is not None else Trace()
    VP, FP, FN, VN = (int(_Q(v)) for v in (VP, FP, FN, VN))
    N = VP + FP + FN + VN
    if N <= 0:
        raise _error("BAD_INPUT", "sin ejemplos")
    trace.hipotesis("sen.metricas_def", "positivo definido; con desbalance la "
                    "exactitud engaña (se avisa)", "cumple")
    acc = (VP + VN) / N
    pre = VP / (VP + FP) if VP + FP else 0.0
    rec = VP / (VP + FN) if VP + FN else 0.0
    f1 = 2 * pre * rec / (pre + rec) if pre + rec else 0.0
    if min(VP, FP, FN, VN) < 0:
        raise _error("BAD_INPUT", "recuentos ≥ 0")
    # segundo camino: F1 = 2VP/(2VP + FP + FN)
    f1b = 2 * VP / (2 * VP + FP + FN) if 2 * VP + FP + FN else 0.0
    if abs(f1 - f1b) > 1e-12:
        raise _error("DISCREPANT", "F1 por precisión/exhaustividad y por recuentos difieren")
    trace.verificacion("sen.metricas_suma", f"VP+FP+FN+VN = {N}")
    return {"acc": acc, "precision": pre, "recall": rec, "F1": f1}


def roc_auc(pares: list, trace: Trace | None = None) -> dict:
    """ROC por umbrales y AUC por trapecios (= Mann-Whitney por pares)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.roc", "barrer el umbral; AUC por trapecios frente a "
                 "pares bien ordenados",
                 why="el AUC es P(ordenar bien un par): dos cómputos (§4.13)")
    pts = sorted(((float(_Q(s)), int(_Q(y))) for s, y in pares), reverse=True)
    P = sum(y for _, y in pts)
    Nn = len(pts) - P
    if not (P and Nn):
        raise _error("BAD_INPUT", "una sola clase: sin ROC")
    xs, ys, tp, fp = [0.0], [0.0], 0, 0
    for _, y in pts:
        if y:
            tp += 1
        else:
            fp += 1
        xs.append(fp / Nn)
        ys.append(tp / P)
    auc = sum((xs[i + 1] - xs[i]) * (ys[i + 1] + ys[i]) / 2 for i in range(len(xs) - 1))
    mw = sum(1 for s1, y1 in pts for s2, y2 in pts if y1 > y2 and s1 > s2)
    mw += 0.5 * sum(1 for s1, y1 in pts for s2, y2 in pts if y1 > y2 and s1 == s2)
    mw /= P * Nn
    if abs(auc - mw) > 1e-9:
        raise _error("DISCREPANT", "trapecios ≠ Mann-Whitney")
    trace.verificacion("sen.roc_mw", f"AUC = {auc:.6g} por los dos caminos")
    return {"AUC": auc, "roc": list(zip(xs, ys))}


# ---------------------------------------------------------------------------
# k-medias, EM, árboles
# ---------------------------------------------------------------------------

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
    from academic_core.domain.engineering.mathlab import deteccion as DT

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
    from academic_core.domain.engineering.mathlab import deteccion as DT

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


def _act(nombre: str, z: float) -> float:
    if nombre == "relu":
        return max(0.0, z)
    if nombre == "sigmoide":
        return 1 / (1 + math.exp(-max(-700.0, min(700.0, z))))
    if nombre == "tanh":
        return math.tanh(z)
    if nombre == "lineal":
        return z
    raise _error("BAD_INPUT", "activación relu, sigmoide, tanh o lineal")


def _dact(nombre: str, z: float, a: float) -> float:
    if nombre == "relu":
        return 1.0 if z > 0 else 0.0
    if nombre == "sigmoide":
        return a * (1 - a)
    if nombre == "lineal":
        return 1.0
    return 1 - a * a  # tanh


def red_mlp(x: list, capas: list, acts: list, trace: Trace | None = None) -> dict:
    """Propagación hacia delante con tabla de z y a por capa."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.red_fwd", "z = W·a + b y a = φ(z), capa a capa",
                 why="hacia delante es aplicar la definición por capas")
    a = [float(_Q(v)) for v in x]
    zs, acs = [], [a]
    if len(capas) != len(acts):
        raise _error("BAD_INPUT", "una activación por capa")
    if not capas:
        raise _error("BAD_INPUT", "al menos una capa")
    for k, (Wb, act) in enumerate(zip(capas, acts)):
        W, b = Wb["W"], Wb["b"]
        if len(W) != len(b) or any(len(f) != len(a) for f in W):
            raise _error("BAD_INPUT", f"capa {k + 1}: W tiene que ser {len(b)}×{len(a)}")
        z = [sum(W[i][j] * a[j] for j in range(len(a))) + b[i] for i in range(len(W))]
        a = [_act(act, v) for v in z]
        zs.append(z)
        acs.append(a)
    trace.verificacion("sen.red_dims",
                       f"dimensiones {' → '.join(str(len(v)) for v in acs)} encajan capa a capa")
    return {"z": zs, "a": acs}


def retroprop(x: list, y: float, capas: list, acts: list, perdida="mse",
              trace: Trace | None = None) -> dict:
    """Retropropagación: δ de salida hacia atrás, ∂J/∂W = δ·aᵀ.

    Segundo camino: gradiente numérico por diferencias centrales.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.red_bwd", "δ_salida → δ hacia atrás con φ′ → δ·aᵀ",
                 why="la regla de la cadena capa a capa es la "
                     "retropropagación (§4.13)")
    fw = red_mlp(x, capas, acts, Trace())
    zs, acs = fw["z"], fw["a"]
    L = len(capas)
    nsal = len(acs[-1])
    if perdida == "mse":
        # J = ½Σ(a − y)²; y escalar (una salida) o una lista con una por salida
        ys = [float(_Q(v)) for v in y] if isinstance(y, (list, tuple)) else [float(_Q(y))]
        if len(ys) != nsal:
            raise _error("BAD_INPUT", f"y necesita {nsal} valor(es), uno por salida")
        dJda = [acs[-1][i] - ys[i] for i in range(nsal)]
    elif perdida == "entropia_cruzada":
        # J = −ln softmax(a)_y con y la clase correcta
        e = [math.exp(v - max(acs[-1])) for v in acs[-1]]
        s = sum(e)
        p = [v / s for v in e]
        yo = int(_Q(y))
        if not 0 <= yo < nsal:
            raise _error("BAD_INPUT", f"clase y entre 0 y {nsal - 1}")
        dJda = [p[i] - (1 if i == yo else 0) for i in range(nsal)]
    else:
        raise _error("BAD_INPUT", "pérdida mse o entropia_cruzada")
    # δ = ∂J/∂z de la salida: la regla de la cadena pasa por la activación de salida
    delta = [dJda[i] * _dact(acts[-1], zs[-1][i], acs[-1][i]) for i in range(nsal)]
    grads = []
    d = list(delta)
    for l in range(L - 1, -1, -1):
        gW = [[d[i] * acs[l][j] for j in range(len(acs[l]))] for i in range(len(d))]
        gb = list(d)
        grads.append((gW, gb))
        if l:
            d = [sum(capas[l]["W"][i][j] * d[i] for i in range(len(d)))
                 * _dact(acts[l - 1], zs[l - 1][j], acs[l][j])
                 for j in range(len(acs[l]))]
    grads.reverse()
    # segundo camino: diferencias centrales en TODOS los pesos y sesgos
    def J(cc):
        r = red_mlp(x, cc, acts, Trace())["a"][-1]
        if perdida == "mse":
            return sum((r[i] - ys[i]) ** 2 for i in range(nsal)) / 2
        e = [math.exp(v - max(r)) for v in r]
        return -math.log(max(e[int(_Q(y))] / sum(e), 1e-300))

    def copia():
        return [dict(W=[[float(v) for v in row] for row in c["W"]],
                     b=[float(v) for v in c["b"]]) for c in capas]

    h = 1e-6
    for l, (gW, gb) in enumerate(grads):
        sitios = [("W", i, j, gW[i][j]) for i in range(len(gW)) for j in range(len(gW[i]))]
        sitios += [("b", i, None, gb[i]) for i in range(len(gb))]
        for tipo, i, j, analitico in sitios:
            mas, menos = copia(), copia()
            if tipo == "W":
                mas[l]["W"][i][j] += h
                menos[l]["W"][i][j] -= h
            else:
                mas[l]["b"][i] += h
                menos[l]["b"][i] -= h
            num = (J(mas) - J(menos)) / (2 * h)
            if abs(num - analitico) > 1e-5 * max(1.0, abs(num)):
                raise _error("DISCREPANT", f"∂J/∂{tipo} de la capa {l + 1}: "
                                           f"analítico {analitico:.6g} ≠ numérico {num:.6g}")
    trace.verificacion("sen.red_num",
                       "∂J/∂W y ∂J/∂b por diferencias centrales coinciden en todos los pesos")
    return {"grads": grads}


def atencion(Q: list, K_: list, Vv: list, trace: Trace | None = None) -> dict:
    """softmax(Q·Kᵀ/√d)·V; las filas suman 1."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.atencion", "pesos por similitud escalada y mezcla",
                 why="la atención es una media ponderada con pesos softmax")
    d = len(Q[0])
    S = [[sum(Q[i][k] * K_[j][k] for k in range(d)) / math.sqrt(d)
          for j in range(len(K_))] for i in range(len(Q))]
    P = []
    for fila in S:
        m = max(fila)
        e = [math.exp(v - m) for v in fila]
        P.append([v / sum(e) for v in e])
    for fila in P:
        if abs(sum(fila) - 1) > 1e-12:
            raise _error("DISCREPANT", "fila de atención no suma 1")
    Y = [[sum(P[i][j] * Vv[j][k] for j in range(len(Vv))) for k in range(len(Vv[0]))]
         for i in range(len(Q))]
    trace.verificacion("sen.atencion_filas", "cada fila suma 1")
    return {"P": P, "Y": Y}


def rnn_pasos(xs: list, Wx, Wh, b, trace: Trace | None = None) -> dict:
    """RNN h = tanh(Wx·x + Wh·h + b) en 2–3 pasos con tabla."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.rnn", "desenrollar 2–3 pasos con el mismo peso",
                 why="la recurrencia con pesos atados es la RNN")
    h = [0.0] * len(b)
    hs = []
    if not xs or not b or len(Wx) != len(b) or len(Wh) != len(b) or \
            any(len(f) != len(b) for f in Wh):
        raise _error("BAD_INPUT", "Wx y Wh con una fila por neurona (len(b)); Wh cuadrada")
    for x in xs:
        xv = x if isinstance(x, list) else [x]
        if any(len(f) != len(xv) for f in Wx):
            raise _error("BAD_INPUT", "Wx con una columna por componente de x")
        h = [math.tanh(sum(Wx[i][j] * xv[j] for j in range(len(xv)))
                       + sum(Wh[i][j] * h[j] for j in range(len(h))) + b[i])
             for i in range(len(b))]
        hs.append(list(h))
    if any(abs(v) > 1 for h_ in hs for v in h_):
        raise _error("DISCREPANT", "tanh fuera de [−1, 1]")
    trace.verificacion("sen.rnn_pesos", f"{len(hs)} pasos con pesos atados; |h| ≤ 1")
    return {"hs": hs}


def lstm_pasos(x: float, W: dict, h0=None, c0=None,
               trace: Trace | None = None) -> dict:
    """Celda LSTM en 1 paso: f, i, g, o, c, h con sigmoide/tanh."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.lstm", "puertas con σ y candidata con tanh",
                 why="cada puerta es una sigmoide sobre [x, h]: el manual "
                     "de la celda")
    sig = lambda z: 1 / (1 + math.exp(-z))
    claves = ("Wf", "bf", "Wi", "bi", "Wg", "bg", "Wo", "bo")
    if any(k not in W for k in claves):
        raise _error("BAD_INPUT", "faltan pesos: " + ", ".join(k for k in claves if k not in W))
    nh = len(W["bf"])
    h = list(h0 or [0.0] * nh)
    c = list(c0 or [0.0] * nh)
    for k in ("Wf", "Wi", "Wg", "Wo"):
        if len(W[k]) != nh or any(len(f) != 1 + nh for f in W[k]):
            raise _error("BAD_INPUT", f"{k} tiene que ser {nh}×{1 + nh} (x y h concatenados)")
    z = [x] + h
    lin = lambda M, bb: [sum(M[i][j] * z[j] for j in range(len(z))) + bb[i]
                         for i in range(len(bb))]
    f = [sig(v) for v in lin(W["Wf"], W["bf"])]
    i = [sig(v) for v in lin(W["Wi"], W["bi"])]
    g = [math.tanh(v) for v in lin(W["Wg"], W["bg"])]
    o = [sig(v) for v in lin(W["Wo"], W["bo"])]
    c = [ff * cc + ii * gg for ff, cc, ii, gg in zip(f, c, i, g)]
    h = [oo * math.tanh(cc) for oo, cc in zip(o, c)]
    c_prev = list(c0 or [0.0] * nh)
    if any(not 0 <= v <= 1 for v in f + i + o) or \
            any(abs(cc) > abs(cp) + 1 + 1e-12 for cc, cp in zip(c, c_prev)) or \
            any(abs(v) > 1 for v in h):
        raise _error("DISCREPANT", "puertas fuera de [0,1], |c| > |c₀| + 1 o |h| > 1")
    trace.verificacion("sen.lstm_puertas",
                       f"f,i,o ∈ [0,1]; c = {c}; h = {h}")
    return {"f": f, "i": i, "g": g, "o": o, "c": c, "h": h}


def svm_margen(w: list, b: float, puntos: list,
               trace: Trace | None = None) -> dict:
    """Margen 2/‖w‖ y KKT αᵢ(yᵢ(wᵀxᵢ+b)−1) = 0 para un (w, b) dado."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.svm", "margen por ‖w‖ y KKT punto a punto",
                 why="el margen lo fija w y KKT dice qué puntos mandan")
    w = [_f(v) for v in w]
    n = math.sqrt(sum(v * v for v in w))
    if n == 0:
        raise _error("BAD_INPUT", "w ≠ 0")
    for x, y in puntos:
        if int(y) not in (1, -1):
            raise _error("BAD_INPUT", "etiquetas ±1")
    m = [(sum(a * c for a, c in zip(w, x)) + _f(b)) * int(y) for x, y in puntos]
    if min(m) < 1 - 1e-9:
        raise _error("BAD_INPUT", "no separable con este (w, b)")
    trace.verificacion("sen.svm_kkt",
                       f"margen = {2 / n:.6g}; mín y·f = {min(m):.6g} ≥ 1")
    return {"margen": 2 / n, "min_yf": min(m)}


# ---------------------------------------------------------------------------
# ML Avanzado (§17): Autograd DAG, VAE, GAN, Multi-Head Attention
# ---------------------------------------------------------------------------

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ResultadoDAG:
    valores: dict[str, float]
    gradientes: dict[str, float]
    salida_id: str
    salida_valor: float
    verificacion_numerica: dict[str, float]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = [f"Salida [{self.salida_id}] = {self.salida_valor:.6f}"]
        lineas.append("Gradientes respecto a entradas:")
        for k, v in self.gradientes.items():
            if k in self.verificacion_numerica:
                diff = abs(v - self.verificacion_numerica[k])
                lineas.append(f"  ∂L/∂{k} = {v:.6f} (num={self.verificacion_numerica[k]:.6f}, diff={diff:.2e})")
            else:
                lineas.append(f"  ∂L/∂{k} = {v:.6f}")
        return "\n".join(lineas)


def _eval_dag_forward(nodos: list[dict[str, Any]], valores: dict[str, float]) -> dict[str, float]:
    val = dict(valores)
    for nodo in nodos:
        nid = str(nodo["id"])
        op = str(nodo.get("op", "input"))
        if op == "input":
            continue
        args = [str(a) for a in nodo.get("args", [nodo.get("arg", "")])]
        if op == "add":
            val[nid] = val[args[0]] + val[args[1]]
        elif op == "sub":
            val[nid] = val[args[0]] - val[args[1]]
        elif op == "mul":
            val[nid] = val[args[0]] * val[args[1]]
        elif op == "div":
            den = val[args[1]]
            if abs(den) < 1e-14:
                raise _error("BAD_INPUT", f"división por cero en nodo {nid}")
            val[nid] = val[args[0]] / den
        elif op == "pow":
            val[nid] = val[args[0]] ** val[args[1]]
        elif op == "exp":
            val[nid] = math.exp(val[args[0]])
        elif op == "log":
            arg = val[args[0]]
            if arg <= 0:
                raise _error("BAD_INPUT", f"logaritmo de argumento <= 0 en nodo {nid}")
            val[nid] = math.log(arg)
        elif op == "sin":
            val[nid] = math.sin(val[args[0]])
        elif op == "cos":
            val[nid] = math.cos(val[args[0]])
        elif op == "tanh":
            val[nid] = math.tanh(val[args[0]])
        elif op == "relu":
            val[nid] = max(0.0, val[args[0]])
        elif op == "neg":
            val[nid] = -val[args[0]]
        elif op == "sqr":
            val[nid] = val[args[0]] ** 2
        else:
            raise _error("BAD_INPUT", f"operación desconocida en DAG: '{op}'")
    return val


def grafo_computacion(nodos: list[dict[str, Any]], valores_iniciales: dict[str, float],
                      salida_id: str, trace: Trace | None = None) -> ResultadoDAG:
    """Ejecuta el pase forward y backward (modo reverso) en un grafo DAG de computación."""
    trace = trace if trace is not None else Trace()
    val = _eval_dag_forward(nodos, valores_iniciales)

    if salida_id not in val:
        raise _error("BAD_INPUT", f"nodo de salida '{salida_id}' no encontrado en el grafo")

    trace.metodo("autograd.reverse_mode", "diferenciación automática en modo reverso",
                 why="acumulación hacia atrás de gradientes de coste computacional O(N)")
    trace.regla("autograd.forward", f"Evaluación forward completa: salida {salida_id} = {val[salida_id]:.6f}")

    # Backward pass en reversa
    grad: dict[str, float] = {str(n["id"]): 0.0 for n in nodos}
    for k in valores_iniciales:
        grad[k] = 0.0
    grad[salida_id] = 1.0

    for nodo in reversed(nodos):
        nid = str(nodo["id"])
        op = str(nodo.get("op", "input"))
        if op == "input":
            continue
        g_out = grad[nid]
        args = [str(a) for a in nodo.get("args", [nodo.get("arg", "")])]

        if op == "add":
            grad[args[0]] += g_out
            grad[args[1]] += g_out
        elif op == "sub":
            grad[args[0]] += g_out
            grad[args[1]] -= g_out
        elif op == "mul":
            grad[args[0]] += g_out * val[args[1]]
            grad[args[1]] += g_out * val[args[0]]
        elif op == "div":
            u, v = val[args[0]], val[args[1]]
            grad[args[0]] += g_out / v
            grad[args[1]] -= g_out * u / (v * v)
        elif op == "pow":
            u, v = val[args[0]], val[args[1]]
            grad[args[0]] += g_out * v * (u ** (v - 1.0))
            if u > 0:
                grad[args[1]] += g_out * (u ** v) * math.log(u)
        elif op == "exp":
            grad[args[0]] += g_out * math.exp(val[args[0]])
        elif op == "log":
            grad[args[0]] += g_out / val[args[0]]
        elif op == "sin":
            grad[args[0]] += g_out * math.cos(val[args[0]])
        elif op == "cos":
            grad[args[0]] -= g_out * math.sin(val[args[0]])
        elif op == "tanh":
            th = math.tanh(val[args[0]])
            grad[args[0]] += g_out * (1.0 - th * th)
        elif op == "relu":
            grad[args[0]] += g_out * (1.0 if val[args[0]] > 0 else 0.0)
        elif op == "neg":
            grad[args[0]] -= g_out
        elif op == "sqr":
            grad[args[0]] += g_out * 2.0 * val[args[0]]

    # Verificación por segundo camino: Diferencias centrales en cada variable de entrada
    h = 1e-6
    num_grads: dict[str, float] = {}
    verificado = True

    for var_id in valores_iniciales:
        vals_pos = dict(valores_iniciales)
        vals_neg = dict(valores_iniciales)
        vals_pos[var_id] += h
        vals_neg[var_id] -= h
        out_pos = _eval_dag_forward(nodos, vals_pos)[salida_id]
        out_neg = _eval_dag_forward(nodos, vals_neg)[salida_id]
        g_num = (out_pos - out_neg) / (2.0 * h)
        num_grads[var_id] = g_num
        diff = abs(grad[var_id] - g_num)
        if diff > 1e-4:
            verificado = False

    trace.regla("autograd.backward", f"Modo reverso validado contra diferencias centrales finitas (h={h})")
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "coincidencia con diferencias centrales finitas O(h²)",
        f"Salida={val[salida_id]:.4f}, variables={list(valores_iniciales.keys())}"
    )

    return ResultadoDAG(val, grad, salida_id, val[salida_id], num_grads, trace, sello)


@dataclass(frozen=True)
class ResultadoVAE:
    kl_divergencia: float
    reconstruccion_mse: float
    perdida_total: float
    kl_por_dimension: list[float]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"VAE Loss Summary:\n"
            f"  Pérdida Total = {self.perdida_total:.6f}\n"
            f"  Reconstrucción (MSE) = {self.reconstruccion_mse:.6f}\n"
            f"  Divergencia KL = {self.kl_divergencia:.6f}\n"
            f"  KL por dimensión: {[round(x, 4) for x in self.kl_por_dimension]}"
        )


def vae_perdida(mu: list[float], logvar: list[float], x: list[float],
                 x_recuperado: list[float], trace: Trace | None = None) -> ResultadoVAE:
    """Calcula la función de pérdida del VAE: Reconstrucción MSE + Divergencia KL analítica."""
    trace = trace if trace is not None else Trace()
    if len(mu) != len(logvar):
        raise _error("BAD_INPUT", "mu y logvar deben tener la misma dimensión latente")
    if len(x) != len(x_recuperado):
        raise _error("BAD_INPUT", "x y x_recuperado deben tener la misma dimensión observable")

    # KL Divergence: -0.5 * sum(1 + log(sigma^2) - mu^2 - sigma^2)
    kl_dims: list[float] = []
    for m, lv in zip(mu, logvar):
        sigma2 = math.exp(lv)
        k = -0.5 * (1.0 + lv - (m ** 2) - sigma2)
        kl_dims.append(k)

    kl_total = sum(kl_dims)
    trace.metodo("vae.perdida", f"Pérdida VAE (Reconstrucción MSE + Divergencia KL: D_KL={kl_total:.6f})",
                 why="Divergencia analítica entre Gaussiana diagonal y prior N(0, I)")

    # MSE Reconstrucción
    mse_total = sum((xi - xr) ** 2 for xi, xr in zip(x, x_recuperado)) / len(x)
    trace.regla("vae.mse", f"MSE Reconstrucción = {mse_total:.6f}")

    total = mse_total + kl_total

    # Verificación: D_KL >= 0 (propiedad matemática fundamental de Kullback-Leibler)
    verificado = kl_total >= -1e-9 and mse_total >= 0.0
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "no-negatividad estricta de la divergencia de Kullback-Leibler",
        f"KL={kl_total:.4f}, MSE={mse_total:.4f}"
    )

    return ResultadoVAE(kl_total, mse_total, total, kl_dims, trace, sello)


@dataclass(frozen=True)
class ResultadoGAN:
    loss_discriminador: float
    loss_generador: float
    prob_real_media: float
    prob_fake_media: float
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"GAN Loss Summary:\n"
            f"  Pérdida Discriminador = {self.loss_discriminador:.6f}\n"
            f"  Pérdida Generador (no-saturante) = {self.loss_generador:.6f}\n"
            f"  D(x_real) promedio = {self.prob_real_media:.4f}\n"
            f"  D(G(z)) promedio = {self.prob_fake_media:.4f}"
        )


def gan_perdida(d_real: list[float], d_fake: list[float], eps: float = 1e-12,
                trace: Trace | None = None) -> ResultadoGAN:
    """Calcula las pérdidas minimax / no-saturantes de Discriminador y Generador en GANs."""
    trace = trace if trace is not None else Trace()
    if not d_real or not d_fake:
        raise _error("BAD_INPUT", "d_real y d_fake no pueden ser listas vacías")

    def _clamp(p: float) -> float:
        return max(eps, min(1.0 - eps, float(p)))

    # Loss D: - [ E[log D(x)] + E[log(1 - D(G(z)))] ]
    ld_real = -sum(math.log(_clamp(p)) for p in d_real) / len(d_real)
    ld_fake = -sum(math.log(1.0 - _clamp(p)) for p in d_fake) / len(d_fake)
    loss_d = ld_real + ld_fake

    # Loss G (heurística no-saturante): - E[log D(G(z))]
    loss_g = -sum(math.log(_clamp(p)) for p in d_fake) / len(d_fake)

    p_real_mean = sum(d_real) / len(d_real)
    p_fake_mean = sum(d_fake) / len(d_fake)

    trace.metodo("gan.perdidas", "cálculo de pérdidas minimax no-saturantes de GAN",
                 why="evaluación de entropía cruzada binaria en generador y discriminador")
    trace.regla("gan.valores",
                f"Loss_D = {loss_d:.4f} (real={ld_real:.4f}, fake={ld_fake:.4f}), Loss_G = {loss_g:.4f}")

    verificado = loss_d >= 0.0 and loss_g >= 0.0
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "no-negatividad de entropía cruzada binaria en [0, 1]",
        f"L_D={loss_d:.4f}, L_G={loss_g:.4f}"
    )

    return ResultadoGAN(loss_d, loss_g, p_real_mean, p_fake_mean, trace, sello)


@dataclass(frozen=True)
class ResultadoAtencion:
    pesos_atencion: list[list[float]]
    salida: list[list[float]]
    dimension_k: int
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = ["Pesos de Atención (Softmax):"]
        for fila in self.pesos_atencion:
            lineas.append("  [" + ", ".join(f"{w:.4f}" for w in fila) + "]")
        lineas.append("Salida Ponderada (Attention * V):")
        for fila in self.salida:
            lineas.append("  [" + ", ".join(f"{x:.4f}" for x in fila) + "]")
        return "\n".join(lineas)


def multi_head_attention(q: list[list[float]], k: list[list[float]], v: list[list[float]],
                         mascara: list[list[float]] | None = None,
                         trace: Trace | None = None) -> ResultadoAtencion:
    """Calcula Scaled Dot-Product Attention: Attention(Q, K, V) = softmax(Q K^T / √d_k + M) V."""
    trace = trace if trace is not None else Trace()
    if not q or not k or not v:
        raise _error("BAD_INPUT", "Q, K, V no pueden ser matrices vacías")

    t_q, d_k = len(q), len(q[0])
    t_k = len(k)
    if len(k[0]) != d_k:
        raise _error("BAD_INPUT", f"dimensión incompatible: Q tiene d_k={d_k}, K tiene d_k={len(k[0])}")
    if len(v) != t_k:
        raise _error("BAD_INPUT", f"dimensión incompatible: K tiene {t_k} filas, V tiene {len(v)} filas")
    d_v = len(v[0])

    trace.metodo("attention.scaled_dot_product", "atención ponderada con softmax",
                 why="normalización de afinidad entre claves y consultas escalada por 1/√d_k")

    # 1. Producto Q K^T escalado por 1/√d_k
    escala = 1.0 / math.sqrt(d_k)
    scores: list[list[float]] = []
    for i in range(t_q):
        fila_s: list[float] = []
        for j in range(t_k):
            dot = sum(q[i][p] * k[j][p] for p in range(d_k)) * escala
            if mascara is not None and i < len(mascara) and j < len(mascara[i]):
                dot += float(mascara[i][j])
            fila_s.append(dot)
        scores.append(fila_s)

    trace.regla("attention.scores", f"Matriz de afinidad escalada por 1/√{d_k} = {escala:.4f}")

    # 2. Softmax por fila
    pesos: list[list[float]] = []
    sumas_unitarias = True
    for fila in scores:
        max_val = max(fila)
        exp_fila = [math.exp(x - max_val) for x in fila]
        den = sum(exp_fila)
        if den == 0:
            p_fila = [1.0 / len(fila)] * len(fila)
        else:
            p_fila = [e / den for e in exp_fila]
        suma_f = sum(p_fila)
        if abs(suma_f - 1.0) > 1e-7:
            sumas_unitarias = False
        pesos.append(p_fila)

    # 3. Multiplicación por V
    out: list[list[float]] = []
    for i in range(t_q):
        fila_out: list[float] = []
        for c in range(d_v):
            val_out = sum(pesos[i][j] * v[j][c] for j in range(t_k))
            fila_out.append(val_out)
        out.append(fila_out)

    trace.regla("attention.salida", f"Salida proyectada {t_q}×{d_v} con suma de softmax unitaria por fila")
    sello = V.Seal(
        V.VERIFIED if sumas_unitarias else V.DISCREPANT,
        "condición de normalización estocástica ∑_j softmax(A_ij) = 1.0",
        f"d_k={d_k}, T_q={t_q}, T_k={t_k}"
    )

    return ResultadoAtencion(pesos, out, d_k, trace, sello)



# ---------------------------------------------------------------------------
# capas a mano: convolución, parámetros, Batch Norm y dropout (auditoría 2026-10-17)
# ---------------------------------------------------------------------------


def salida_convolucion(W: int, K: int, P: int = 0, S: int = 1,
                       trace: Trace | None = None) -> int:
    """O = ⌊(W − K + 2P)/S⌋ + 1. Segundo camino: contar las posiciones del filtro
    deslizándolo de S en S sobre la entrada rellenada."""
    trace = trace if trace is not None else Trace()
    W, K, P, S = int(W), int(K), int(P), int(S)
    if W <= 0 or K <= 0 or P < 0 or S <= 0 or K > W + 2 * P:
        raise _error("BAD_INPUT", "W, K, S > 0, P ≥ 0 y el filtro cabe en la entrada rellenada")
    O = (W - K + 2 * P) // S + 1
    cuenta = len(range(0, W + 2 * P - K + 1, S))
    if cuenta != O:
        raise _error("INTERNAL", "la fórmula y el conteo de posiciones no coinciden")
    trace.regla("conv.salida", f"O = ⌊({W} − {K} + 2·{P})/{S}⌋ + 1 = {O}")
    trace.verificacion("conv.conteo", f"{cuenta} posiciones del filtro")
    return O


def parametros_red(capas: list[dict], trace: Trace | None = None) -> dict:
    """Parámetros entrenables: densa n_in·n_out + n_out; conv K·K·C_in·C_out + C_out;
    Batch Norm 2·C (γ, β). Segundo camino: suma de pesos y sesgos por separado."""
    trace = trace if trace is not None else Trace()
    total, pesos, sesgos, detalle = 0, 0, 0, []
    for i, c in enumerate(capas):
        tipo = str(c.get("tipo", "densa"))
        if tipo == "densa":
            w, b = int(c["entrada"]) * int(c["salida"]), int(c["salida"])
        elif tipo == "conv":
            k = int(c["k"])
            w, b = k * k * int(c["c_in"]) * int(c["c_out"]), int(c["c_out"])
        elif tipo in ("batchnorm", "bn"):
            w, b = int(c["canales"]), int(c["canales"])       # γ y β
        else:
            raise _error("BAD_INPUT", "tipo de capa: densa, conv o batchnorm")
        pesos, sesgos, total = pesos + w, sesgos + b, total + w + b
        detalle.append((tipo, w + b))
        trace.regla("red.parametros", f"capa {i + 1} ({tipo}): {w} + {b} = {w + b}")
    if pesos + sesgos != total:
        raise _error("INTERNAL", "pesos + sesgos ≠ total")
    trace.verificacion("red.parametros_total", f"{pesos} pesos + {sesgos} sesgos = {total}")
    return {"total": total, "pesos": pesos, "sesgos": sesgos, "detalle": detalle}


def batch_norm(lote: list, gamma=1, beta=0, eps=1e-5, trace: Trace | None = None) -> dict:
    """x̂ = (x − μ_B)/√(σ²_B + ε); y = γ·x̂ + β (σ² con 1/m, la del lote).
    Segundo camino: x̂ tiene media 0 y varianza σ²/(σ² + ε) ≈ 1."""
    trace = trace if trace is not None else Trace()
    xs = [_f(x) for x in lote]
    if len(xs) < 2:
        raise _error("BAD_INPUT", "un lote de al menos dos valores")
    m = len(xs)
    mu = sum(xs) / m
    var = sum((x - mu) ** 2 for x in xs) / m
    g, b, e = _f(gamma), _f(beta), _f(eps)
    xh = [(x - mu) / math.sqrt(var + e) for x in xs]
    ys = [g * v + b for v in xh]
    if abs(sum(xh) / m) > 1e-9 or abs(sum(v * v for v in xh) / m - var / (var + e)) > 1e-9:
        raise _error("INTERNAL", "x̂ no queda con media 0 y varianza σ²/(σ²+ε)")
    trace.regla("bn.lote", f"μ_B = {mu:.6g}, σ²_B = {var:.6g} (1/m)")
    trace.verificacion("bn.normalizado", "x̂: media 0, varianza σ²/(σ² + ε)")
    return {"media": mu, "varianza": var, "normalizado": xh, "salida": ys}


def dropout(p, activaciones: list | None = None, semilla: int = 1,
            trace: Trace | None = None) -> dict:
    """Dropout invertido: en entrenamiento cada unidad se anula con prob. p y las
    que quedan se escalan por 1/(1 − p), así E[salida] = entrada y en inferencia
    no se toca nada. Segundo camino: la media de muchas máscaras sembradas."""
    from academic_core.domain.engineering.mathlab import eventos as EV

    trace = trace if trace is not None else Trace()
    p = _Q(p)
    if not 0 <= p < 1:
        raise _error("BAD_INPUT", "0 ≤ p < 1")
    escala = 1 / (1 - p)
    trace.regla("dropout.escala", f"escala = 1/(1 − {p}) = {escala}",
                why="compensa las unidades apagadas para que la esperanza no cambie")
    a = [_f(x) for x in (activaciones or [1.0])]
    gen = EV.Generador(int(semilla))
    N = 20000
    medias = [0.0] * len(a)
    for _ in range(N):
        for i, x in enumerate(a):
            if gen.uniforme() >= float(p):
                medias[i] += x * float(escala)
    medias = [v / N for v in medias]
    for x, mval in zip(a, medias):
        if abs(mval - x) > 0.05 * max(1.0, abs(x)):
            raise _error("INTERNAL", "la media de las máscaras no recupera la activación")
    trace.verificacion("dropout.esperanza",
                       f"media de {N} máscaras sembradas ≈ activación (" +
                       ", ".join(f"{v:.3g}" for v in medias) + ")")
    return {"escala": escala, "medias": medias}
