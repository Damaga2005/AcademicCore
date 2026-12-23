# SPDX-License-Identifier: MIT
"""Sylvester, gram-schmidt, minimos cuadrados, proyectores y nilpotencia, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: criterio_sylvester, gram_schmidt, simetria_hiperplano, cramer, minimos_cuadrados, pseudoinversa, proyector, analiza_proyector, nilpotente.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.algebra_lineal_base import (
    _a_frac,
    _cuadrada,
    _error,
)
from academic_core.domain.circuits.mathlab.autovalores_exactos import (
    polinomio_caracteristico,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def criterio_sylvester(G, trace: Trace | None = None) -> tuple[bool, list[Fraction]]:
    """Comprueba si G es simétrica definida positiva calculando sus menores principales Δₖ."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    G = _a_frac(G)
    n = _cuadrada(G)
    for i in range(n):
        for j in range(i + 1, n):
            if G[i][j] != G[j][i]:
                raise _error("NOT_SYMMETRIC", f"la matriz no es simétrica: G[{i}][{j}] = {G[i][j]} ≠ G[{j}][{i}] = {G[j][i]}")
    K = L.cuerpo("Q")
    menores: list[Fraction] = []
    for k in range(1, n + 1):
        sub = [[K.de(G[i][j]) for j in range(k)] for i in range(k)]
        det_k = L.determinante(sub, K)
        menores.append(Fraction(det_k))
    es_pos = all(m > 0 for m in menores)
    trace.regla("algebra.sylvester", f"menores principales Δ = {menores} → " +
                ("definida positiva (es métrica)" if es_pos else "NO definida positiva"),
                why="Criterio de Sylvester: G define un producto escalar si y solo si todos sus menores principales son estrictamente positivos")
    return es_pos, menores


def gram_schmidt(vects, G=None, trace: Trace | None = None) -> list[list[Fraction]]:
    """Base ortogonal exacta (sin normalizar) bajo métrica habitual o matriz de Gram G."""
    if isinstance(G, Trace):
        # la firma antigua era gram_schmidt(vects, trace): pasar la traza en la
        # posición de G daba un TypeError opaco dentro de _a_frac
        raise _error("BAD_INPUT", "gram_schmidt(vects, G=None, trace=None): la traza va por nombre")
    V = _a_frac(vects)
    if not V or not V[0]:
        raise _error("BAD_INPUT", "conjunto de vectores no vacío")
    dim = len(V[0])
    if any(len(v) != dim for v in V):
        raise _error("BAD_INPUT", "todos los vectores con la misma dimensión")
    if G is not None:
        G = _a_frac(G)
        if len(G) != dim or any(len(f) != dim for f in G):
            raise _error("BAD_INPUT", f"la matriz de Gram debe ser {dim}×{dim}")
        es_pos, _ = criterio_sylvester(G, trace)
        if not es_pos:
            raise _error("NOT_POSITIVE_DEFINITE", "la matriz G no define un producto escalar (no es definida positiva)")

    f0 = Fraction(0)

    def dot(a, b):
        if G is None:
            s = f0
            for x, y in zip(a, b):
                if x and y:
                    s += x * y
            return s
        s = f0
        for i in range(dim):
            ai = a[i]
            if ai:
                Gi = G[i]
                for j in range(dim):
                    bj = b[j]
                    if bj and Gi[j]:
                        s += ai * Gi[j] * bj
        return s

    orto: list[list[Fraction]] = []
    dens: list[Fraction] = []
    for i, v in enumerate(V):
        u = list(v)
        for w, den in zip(orto, dens):
            num = dot(v, w)
            if num:
                coef = num / den
                for k in range(dim):
                    wk = w[k]
                    if wk:
                        u[k] -= coef * wk
        u_den = dot(u, u)
        if u_den == 0:
            raise _error("DEPENDENT", f"v_{i + 1} es combinación de los anteriores: la familia es ligada")
        orto.append(u)
        dens.append(u_den)
        if trace is not None:
            trace.regla("algebra.gram_schmidt", f"u_{i + 1} = v_{i + 1} − Σ proy",
                        why="se resta la proyección sobre cada u anterior con la métrica dada")
    for i in range(len(orto)):
        for j in range(i + 1, len(orto)):
            if dot(orto[i], orto[j]) != 0:
                raise _error("INTERNAL", "la base no es ortogonal")
    if trace is not None:
        trace.verificacion("algebra.ortogonalidad", "⟨uᵢ, uⱼ⟩_G = 0 para i ≠ j, exacto")
    return orto


def simetria_hiperplano(n_vec, G=None, trace: Trace | None = None) -> list[list[Fraction]]:
    """Matriz de la simetría ortogonal respecto al hiperplano n^T G x = 0 (Householder):
    H = I - 2 * (n * n^T * G) / (n^T * G * n). Verifica H^2 = I y H^T G H = G."""
    trace = trace if trace is not None else Trace()
    n_vec = [Fraction(x) for x in n_vec]
    d = len(n_vec)
    if G is not None:
        G = _a_frac(G)
        criterio_sylvester(G, trace)
    else:
        G = [[Fraction(1 if i == j else 0) for j in range(d)] for i in range(d)]

    Gn = [sum(G[i][j] * n_vec[j] for j in range(d)) for i in range(d)]
    nGn = sum(n_vec[i] * Gn[i] for i in range(d))
    if nGn == 0:
        raise _error("BAD_INPUT", "el vector normal tiene norma cero")

    H = [[Fraction(1 if i == j else 0) - Fraction(2) * n_vec[i] * Gn[j] / nGn for j in range(d)] for i in range(d)]

    # Invariantes:
    H2 = [[sum(H[i][k] * H[k][j] for k in range(d)) for j in range(d)] for i in range(d)]
    if any(H2[i][j] != Fraction(1 if i == j else 0) for i in range(d) for j in range(d)):
        raise _error("INTERNAL", "la matriz de simetría no es una involución (H² ≠ I)")

    Ht = [[H[j][i] for j in range(d)] for i in range(d)]
    HtG = [[sum(Ht[i][k] * G[k][j] for k in range(d)) for j in range(d)] for i in range(d)]
    HtGH = [[sum(HtG[i][k] * H[k][j] for k in range(d)) for j in range(d)] for i in range(d)]
    if any(HtGH[i][j] != G[i][j] for i in range(d) for j in range(d)):
        raise _error("INTERNAL", "la transformación no conserva la métrica (Hᵀ G H ≠ G)")

    trace.regla("algebra.householder", "H = I − 2·(n·nᵀ·G)/(nᵀ·G·n)",
                why="Transformación de Householder: simetría ortogonal respecto al hiperplano n^⊥")
    trace.verificacion("algebra.householder_inv", "H² = I y Hᵀ G H = G comprobado")
    return H


def cramer(A, b, trace: Trace | None = None) -> list[Fraction]:
    """xᵢ = det(Aᵢ)/det(A) con cada determinante por Gauss+Laplace; det = 0, motivo."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    A = _a_frac(A)
    b = [x if type(x) is Fraction else Fraction(x) for x in b]
    n = _cuadrada(A)
    if len(b) != n:
        raise _error("BAD_INPUT", "b con tantas componentes como filas A")
    K = L.cuerpo("Q")
    det = L.determinante(A, K, trace)
    if det == 0:
        raise _error("SINGULAR", "det(A) = 0: Cramer no vale (sistema no determinado)")
    sol = []
    for j in range(n):
        Aj = [list(fila) for fila in A]
        for i in range(n):
            Aj[i][j] = b[i]
        dj = L.determinante(Aj, K)
        sol.append(dj / det)
        if trace is not None:
            trace.regla("algebra.cramer", f"x_{j + 1} = det(A_{j + 1})/det(A) = {sol[-1]}",
                        why="se sustituye la columna j por b y se divide por det(A) ≠ 0")
    for i in range(n):
        if sum(A[i][j] * sol[j] for j in range(n)) != b[i]:
            raise _error("INTERNAL", "Cramer no cumple A·x = b")
    if trace is not None:
        trace.verificacion("algebra.cramer_sub", "A·x = b sustituido")
    return sol


def minimos_cuadrados(A, b, trace: Trace | None = None) -> tuple[list[Fraction], Fraction]:
    """x̂ = (AᵀA)⁻¹Aᵀb por ecuaciones normales; residuo ‖r‖² exacto."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    b = [Fraction(x) for x in b]
    m, n = len(A), len(A[0])
    AtA = [[sum(A[k][i] * A[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
    Atb = [sum(A[k][i] * b[k] for k in range(m)) for i in range(n)]
    K = L.cuerpo("Q")
    try:
        inv = L.inversa([[K.de(x) for x in fila] for fila in AtA], K, trace)
    except Exception as exc:
        raise _error("RANK", f"AᵀA singular: columnas ligadas ({exc})") from None
    x = [sum(inv[i][j] * Atb[j] for j in range(n)) for i in range(n)]
    x = [Fraction(v) for v in x]
    r2 = sum((sum(A[i][j] * x[j] for j in range(n)) - b[i]) ** 2 for i in range(m))
    trace.regla("algebra.minimos", f"x̂ = (AᵀA)⁻¹Aᵀb = {x}, ‖r‖² = {r2}",
                why="ecuaciones normales: el residuo es ortogonal a cada columna")
    for i in range(n):
        if sum(AtA[i][j] * x[j] for j in range(n)) != Atb[i]:
            raise _error("INTERNAL", "no cumple AᵀAx̂ = Aᵀb")
    trace.verificacion("algebra.mmcc_sub", "AᵀAx̂ = Aᵀb sustituido")
    return x, r2


def pseudoinversa(A, trace: Trace | None = None) -> list[list[Fraction]]:
    """Moore-Penrose exacta para cualquier rango: con A = C·R (C las columnas
    pivote de A, R las filas no nulas de su escalonada reducida, ambas de rango
    completo) es A⁺ = Rᵀ(RRᵀ)⁻¹(CᵀC)⁻¹Cᵀ. Con rango columna completo se reduce a
    (AᵀA)⁻¹Aᵀ; si es cuadrada invertible, directamente A⁻¹. Se comprueban las
    cuatro condiciones de Penrose."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    A = _a_frac(A)
    if not A or not A[0] or any(len(f) != len(A[0]) for f in A):
        raise _error("BAD_INPUT", "matriz rectangular no vacía")
    m, n = len(A), len(A[0])
    K = L.cuerpo("Q")
    esc = L.escalonar(A, K)
    r = esc.rango
    if r == 0:
        if trace is not None:
            trace.regla("algebra.pseudoinversa", "A = 0 ⇒ A⁺ = 0 (n×m)")
        return [[Fraction(0)] * m for _ in range(n)]

    if r == m == n:
        # Cuadrada invertible: A⁺ = A⁻¹ directamente
        P = L.inversa(A, K)
    elif r == n:
        # Rango columna completo: A⁺ = (AᵀA)⁻¹Aᵀ
        At = _t(A)
        P = _prod(L.inversa(_prod(At, A), K), At)
    elif r == m:
        # Rango fila completo: A⁺ = Aᵀ(AAᵀ)⁻¹
        At = _t(A)
        P = _prod(At, L.inversa(_prod(A, At), K))
    else:
        C = [[A[i][c] for c in esc.pivotes] for i in range(m)]
        R = [list(esc.matriz[k]) for k in range(r)]
        Rt, Ct = _t(R), _t(C)
        P = _prod(_prod(Rt, L.inversa(_prod(R, Rt), K)), _prod(L.inversa(_prod(Ct, C), K), Ct))
    if trace is not None:
        trace.regla("algebra.pseudoinversa", f"rango {r}: A = C·R, A⁺ = Rᵀ(RRᵀ)⁻¹(CᵀC)⁻¹Cᵀ",
                    why="factorización de rango completo: CᵀC y RRᵀ son invertibles (r×r)")
    _verifica_moore_penrose(A, P, trace)
    return P


def _verifica_moore_penrose(A, P, trace) -> None:
    AP, PA = _prod(A, P), _prod(P, A)
    if _prod(AP, A) != A or _prod(PA, P) != P or AP != _t(AP) or PA != _t(PA):
        raise _error("INTERNAL", "no cumple las cuatro condiciones de Penrose")
    if trace is not None:
        trace.verificacion("algebra.penrose", "AA⁺A = A, A⁺AA⁺ = A⁺, (AA⁺)ᵀ = AA⁺, (A⁺A)ᵀ = A⁺A")


def _prod(X, Y):
    m = len(X)
    k_len = len(Y)
    n = len(Y[0])
    f0 = Fraction(0)
    out = [[f0] * n for _ in range(m)]
    for i in range(m):
        Xi = X[i]
        Oi = out[i]
        for k in range(k_len):
            xik = Xi[k]
            if xik:
                Yk = Y[k]
                for j in range(n):
                    ykj = Yk[j]
                    if ykj:
                        Oi[j] += xik * ykj
    return out


def _t(X):
    return [list(c) for c in zip(*X)]


def _identidad(n: int) -> list[list[Fraction]]:
    return [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]


def proyector(generadores, trace: Trace | None = None) -> dict:
    """Proyector ortogonal sobre W = ⟨generadores⟩ y la simetría respecto de W.

    Con A cuyas columnas generan W, P = A·A⁺ (vale para cualquier rango: si A
    tiene rango columna completo es A(AᵀA)⁻¹Aᵀ). Q = I − P proyecta sobre W⊥ y
    S = 2P − I es la reflexión respecto de W. Se comprueban P² = P, Pᵀ = P,
    P·A = A, S² = I y traza P = dim W.
    """
    trace = trace if trace is not None else Trace()
    V = _a_frac(generadores)
    if not V or not V[0] or any(len(v) != len(V[0]) for v in V):
        raise _error("BAD_INPUT", "los generadores son vectores de la misma dimensión")
    if all(x == 0 for v in V for x in v):
        raise _error("BAD_INPUT", "W = {0}: hace falta algún generador no nulo")
    A = _t(V)                       # los generadores, como columnas
    n = len(A)
    P = _prod(A, pseudoinversa(A, trace))
    trace.regla("algebra.proyector", "P = A·A⁺ (columnas de A = generadores de W)",
                why="A·A⁺ es el proyector ortogonal sobre la imagen de A; con rango "
                    "columna completo es la fórmula del curso A(AᵀA)⁻¹Aᵀ")
    I = _identidad(n)
    Q = [[I[i][j] - P[i][j] for j in range(n)] for i in range(n)]
    S = [[2 * P[i][j] - I[i][j] for j in range(n)] for i in range(n)]
    dim = sum(P[i][i] for i in range(n))
    if _prod(P, P) != P or P != _t(P) or _prod(P, A) != A or _prod(S, S) != I \
            or dim.denominator != 1:
        raise _error("INTERNAL", "el proyector no cumple P² = P, Pᵀ = P, PA = A o S² = I")
    trace.verificacion("algebra.proyector_prop",
                       f"P² = P, Pᵀ = P, P·A = A, S² = I, traza P = dim W = {dim}")
    return {"P": P, "Q": Q, "S": S, "dim": int(dim)}


def analiza_proyector(M, trace: Trace | None = None) -> dict:
    """Propiedades de una matriz cuadrada dada: ¿proyector (M² = M), ortogonal
    (además Mᵀ = M), simetría (M² = I) y, si lo es, ortogonal (Mᵀ = M)?"""
    trace = trace if trace is not None else Trace()
    M = _a_frac(M)
    n = _cuadrada(M)
    I = _identidad(n)
    M2 = _prod(M, M)
    sim = M == _t(M)
    idem = M2 == M
    invol = M2 == I
    r = {"idempotente": idem, "simetrica": sim, "involutiva": invol,
         "proyector_ortogonal": idem and sim, "simetria_ortogonal": invol and sim}
    if idem:
        r["rango"] = int(sum(M[i][i] for i in range(n)))  # traza de un proyector
    trace.verificacion("algebra.analiza_proyector",
                       f"M² = M: {idem}; Mᵀ = M: {sim}; M² = I: {invol}")
    return r


def nilpotente(A, trace: Trace | None = None) -> dict:
    """¿Es A nilpotente? Índice m (mínimo con Aᵐ = 0) y estructura de Jordan.

    Por las potencias: rangos r_j = rg(Aʲ); el número de bloques de Jordan de
    tamaño ≥ j es r_{j−1} − r_j. Segundo camino: un nilpotente tiene polinomio
    característico λⁿ (todos los autovalores nulos) y la suma de los tamaños de
    bloque es n.
    """
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    K = L.cuerpo("Q")

    def rg(X):
        return L.rango([[K.de(x) for x in f] for f in X], K)

    rangos = [n]
    P = A
    m = None
    for j in range(1, n + 1):
        rangos.append(rg(P))
        trace.regla("algebra.nilpotente", f"rg(A^{j}) = {rangos[-1]}")
        if rangos[-1] == 0:
            m = j
            break
        P = _prod(P, A)
    caract = polinomio_caracteristico(A)
    solo_cero = all(c == 0 for c in caract[:-1])      # mónico: p(λ) = λⁿ
    if (m is not None) != solo_cero:
        raise _error("INTERNAL", "el índice de nilpotencia y el característico no concuerdan")
    if m is None:
        trace.verificacion("algebra.nilpotente_no", "Aⁿ ≠ 0: no es nilpotente "
                           "(algún autovalor no nulo)")
        return {"nilpotente": False}
    al_menos = [rangos[j - 1] - rangos[j] for j in range(1, m + 1)]   # bloques de tamaño ≥ j
    bloques = {j: al_menos[j - 1] - (al_menos[j] if j < m else 0) for j in range(1, m + 1)}
    bloques = {j: c for j, c in bloques.items() if c}
    if sum(j * c for j, c in bloques.items()) != n:
        raise _error("INTERNAL", "los bloques de Jordan no suman n")
    trace.verificacion("algebra.nilpotente_si",
                       f"A^{m} = 0 y A^{m - 1} ≠ 0; característico λ^{n}; bloques "
                       + ", ".join(f"{c}×J{j}" for j, c in sorted(bloques.items())))
    return {"nilpotente": True, "indice": m, "rangos": rangos, "bloques": bloques}
