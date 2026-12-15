# SPDX-License-Identifier: MIT
"""Diagonalizacion y nucleo en torres, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: diagonalizar.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.algebra_lineal_base import (
    _a_frac,
    _cuadrada,
    _error,
    _no,
)
from academic_core.domain.circuits.mathlab.autovalores_exactos import (
    autovalores,
    autovectores,
    texto_autovalor,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _num_mx(e):
    """El Fraction de un mx.Num (o de su Neg), o None si no es un racional escrito."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    if isinstance(e, mx.Num):
        return e.value
    if isinstance(e, mx.Neg) and isinstance(e.arg, mx.Num):
        return -e.arg.value
    return None


def _raiz_mx(e):
    """(coef, d) si e = coef·√d con coef ∈ ℚ y d ∈ ℚ⁺; si no, None."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    signo = Fraction(1)
    while isinstance(e, mx.Neg):
        signo = -signo
        e = e.arg
    if isinstance(e, mx.Root) and e.degree == 2:
        d = _num_mx(e.radicand)
        return None if d is None or d <= 0 else (signo, d)
    if isinstance(e, mx.Mul):
        a, b = _num_mx(e.left), _num_mx(e.right)
        if a is not None and b is None:
            r, escalar = _raiz_mx(e.right), a
        elif b is not None and a is None:
            r, escalar = _raiz_mx(e.left), b
        else:
            return None
        return None if r is None else (signo * escalar * r[0], r[1])
    return None


def _cuad_mx(v):
    """(p, q, d) con v = p + q·√d y d entero positivo; None si no es de esa forma."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    if isinstance(v, (mx.Add, mx.Sub)):
        p = _num_mx(v.left)
        r = _raiz_mx(v.right) if p is not None else None
        if r is None:
            return None
        coef, d = (-r[0] if isinstance(v, mx.Sub) else r[0]), r[1]
    else:
        p = Fraction(0)
        r = _raiz_mx(v)
        if r is None:
            return None
        coef, d = r
    if d.denominator != 1:
        # √(a/b) = √(a·b)/b: el radicando de la torre se deja como entero
        coef, d = coef / d.denominator, d.numerator * d.denominator
    return (p, coef, d)


def _nucleo_torre(M, K) -> list[list]:
    """Base de ker(M) por eliminación gaussiana exacta sobre la torre K (Elem)."""
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as ALG

    n = len(M)
    A = [list(fila) for fila in M]
    cero = ALG.Elem.racional(K, 0)
    pivotes, fila = [], 0
    for col in range(n):
        piv = next((r for r in range(fila, n) if bool(A[r][col])), None)
        if piv is None:
            continue
        A[fila], A[piv] = A[piv], A[fila]
        inv = A[fila][col].inversa()
        A[fila] = [x * inv for x in A[fila]]
        for r in range(n):
            if r != fila and bool(A[r][col]):
                f = A[r][col]
                A[r] = [x - f * y for x, y in zip(A[r], A[fila])]
        pivotes.append(col)
        fila += 1
    base = []
    for libre in (j for j in range(n) if j not in pivotes):
        v = [cero] * n
        v[libre] = ALG.Elem.racional(K, 1)
        for k, c in enumerate(pivotes):
            v[c] = -A[k][libre]
        base.append(v)
    for v in base:
        for f in M:
            s = cero
            for a, b in zip(f, v):
                s = s + a * b
            if bool(s):
                raise _error("INTERNAL", "un vector del núcleo no se anula en la torre")
    return base


def _verifica_col(A, v, lam, K, j) -> None:
    """A·v = λ·v exacto: sobre ℚ si K es None, sobre la torre si no.

    Como D es diagonal, verificar columna a columna equivale a A·P = P·D y no
    exige meter raíces de extensiones distintas en una sola torre.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as ALG

    n = len(A)
    if K is None:
        for i in range(n):
            if sum(A[i][k] * v[k] for k in range(n)) != lam * v[i]:
                raise _error("DISCREPANT", f"A·P ≠ P·D en la columna {j + 1} sobre ℚ")
        return
    cero = ALG.Elem.racional(K, 0)
    for i in range(n):
        Av = cero
        for k in range(n):
            Av = Av + ALG.Elem.racional(K, A[i][k]) * v[k]
        if Av != lam * v[i]:
            raise _error("DISCREPANT", f"A·P ≠ P·D en la columna {j + 1} sobre {K}")


def _diagonalizar_cuadratica(A, vals, trace) -> tuple:
    """(P, D) exactos cuando el espectro vive en ℚ y/o extensiones cuadráticas.

    Cada autoespacio se calcula como ker(A − λI) con Gauss exacto sobre la torre
    de su λ, se convierte a mx.Expr con raíces y se comprueba A·v = λ·v antes de
    devolverlo. Los espectros de grado ≥ 3 y los complejos se rechazan: no se
    inventa una forma «exacta» que no esté implementada.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as ALG
    from academic_core.domain.circuits.mathlab import primitivas as PR

    n = len(A)
    claves, datos, campos = [], {}, []
    for v in vals:
        rac = v if isinstance(v, Fraction) else _num_mx(v)
        if rac is not None:
            clave = ("Q", rac)
            if clave not in datos:
                datos[clave] = {"tipo": "Q", "valor": rac}
        else:
            if isinstance(v, tuple):
                raise _no("espectro complejo: los autovectores exactos sobre ℚ(√d) "
                          "no están implementados; fuera del alcance cuadrático real")
            c = _cuad_mx(v)
            if c is None:
                raise _no("espectro de grado superior (cúbico/cuártico o raíces "
                          "anidadas): los autovectores exactos solo están "
                          "implementados sobre una extensión cuadrática ℚ(√d)")
            p, q, d = c
            if q == 0:
                clave = ("Q", p)
                if clave not in datos:
                    datos[clave] = {"tipo": "Q", "valor": p}
            else:
                K, campo = ALG.Torre(d), f"ℚ(√{d})"
                clave = ("K", p, q, d)
                if clave not in datos:
                    datos[clave] = {"tipo": "K", "valor": v, "K": K,
                                    "lam": ALG.Elem(K, p, q), "campo": campo}
                    if campo not in campos:
                        campos.append(campo)
        claves.append(clave)

    if campos:
        trace.regla("algebra.extension_cuadratica",
                    "autovectores exactos sobre " + ", ".join(campos),
                    why="cada λ irracional de grado 2 genera su torre ℚ(√d); el núcleo "
                        "de (A − λI) se resuelve por Gauss exacto con la inversa de Elem, "
                        "sin pasar por coma flotante")

    for clave, m in {c: claves.count(c) for c in set(claves)}.items():
        d0 = datos[clave]
        if d0["tipo"] == "Q":
            lam, K = d0["valor"], None
            base = autovectores(A, lam, trace)
        else:
            K, lam = d0["K"], d0["lam"]
            M = [[ALG.Elem.racional(K, A[i][j]) - (lam if i == j else 0)
                  for j in range(n)] for i in range(n)]
            base = _nucleo_torre(M, K)
        if len(base) < m:
            raise _error("DEFECTIVE", f"λ = {texto_autovalor(d0['valor'])}: mult. "
                         f"geométrica {len(base)} < algebraica {m}: no diagonaliza")
        d0["base"], d0["cuerpo"] = base, K

    P_cols, D = [], []
    usados = dict.fromkeys(datos, 0)
    for j, clave in enumerate(claves):
        d0 = datos[clave]
        v = d0["base"][usados[clave]]
        usados[clave] += 1
        _verifica_col(A, v, d0["lam"] if d0["tipo"] == "K" else d0["valor"],
                      d0["cuerpo"], j)
        P_cols.append([PR._raiz_a_mx(x, d0["K"]) for x in v] if d0["tipo"] == "K"
                      else [Fraction(x) for x in v])
        D.append(d0["valor"])
    P = [[P_cols[j][i] for j in range(n)] for i in range(n)]
    trace.regla("algebra.diagonalizar",
                "D = diag(" + ", ".join(texto_autovalor(x) for x in D) + ")",
                why="P por columnas de autovectores; A·v = λ·v en cada cuerpo implica "
                    "A·P = P·D término a término")
    trace.verificacion("algebra.diag_sub",
                       "A·P = P·D comprobado exactamente en ℚ y en cada ℚ(√d)")
    return P, D


def diagonalizar(A, trace: Trace | None = None) -> tuple:
    """(P, D): A·P = P·D comprobado; si no hay base de autovectores, con su motivo."""
    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    vals = autovalores(A, trace)
    if any(not isinstance(v, Fraction) for v in vals):
        return _diagonalizar_cuadratica(A, vals, trace)
    if len(set(vals)) != n and any(vals.count(v) > 1 for v in set(vals)):
        mults = {v: vals.count(v) for v in set(vals)}
        total = 0
        vecs: dict = {}
        for v, m in mults.items():
            vecs[v] = autovectores(A, v, trace)
            total += len(vecs[v])
            if len(vecs[v]) < m:
                raise _error("DEFECTIVE", f"λ = {v}: mult. geométrica {len(vecs[v])} < "
                             f"algebraica {m}: no diagonaliza")
        if total != n:
            raise _error("DEFECTIVE", "faltan autovectores: no diagonaliza")
    else:
        vecs = {v: autovectores(A, v, trace) for v in vals}
    P_cols, D = [], []
    for v in vals:
        P_cols.append(vecs[v].pop(0))
        D.append(v)
    P = [[P_cols[j][i] for j in range(n)] for i in range(n)]
    AP = [[sum(A[i][k] * P[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    PD = [[P[i][j] * D[j] for j in range(n)] for i in range(n)]
    if AP != PD:
        raise _error("INTERNAL", "A·P ≠ P·D")
    trace.regla("algebra.diagonalizar", f"D = diag({', '.join(str(v) for v in D)})",
                why="P por columnas de autovectores; A·P = P·D término a término")
    trace.verificacion("algebra.diag_sub", "A·P = P·D comprobado")
    return P, D
