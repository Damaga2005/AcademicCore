# SPDX-License-Identifier: MIT
"""Descenso de gradiente, regresion, logistica, metricas y svm, en el bloque escindido de ``aprende.py`` (§17).

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``aprende.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: gd_cuadratica, regresion, lasso_1d, logistica, metricas, roc_auc, svm_margen.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import gradientes as GR
from academic_core.domain.circuits.mathlab.aprende_base import _Q, _error, _f
from academic_core.domain.circuits.mathlab.trace import Trace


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
    from academic_core.domain.circuits.mathlab import deteccion as DT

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
    from academic_core.domain.circuits.mathlab import deteccion as DT2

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
    from academic_core.domain.circuits.mathlab import deteccion as DT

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
