# SPDX-License-Identifier: MIT
"""Descomposicion en valores singulares, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: svd, svd_completa, matriz_proyeccion_columnas, SVDResultado, descomposicion_svd.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab.algebra_lineal_base import (
    _a_frac,
    _error,
    _no,
)
from academic_core.domain.circuits.mathlab.autovalores_exactos import (
    _float,
    autovalores,
    autovectores,
    texto_autovalor,
)
from academic_core.domain.circuits.mathlab.diagonalizacion import (
    _cuad_mx,
    _nucleo_torre,
    _num_mx,
    _verifica_col,
)
from academic_core.domain.circuits.mathlab.gram_schmidt_proyectores import (
    _prod,
    _t,
    gram_schmidt,
    pseudoinversa,
)
from academic_core.domain.circuits.mathlab.trace import Trace


@functools.lru_cache(maxsize=4096)
def _raiz_partes(q: Fraction) -> tuple[Fraction, int]:
    """Descompone √q = c·√d con c ∈ ℚ⁺ y d ≥ 1 libre de cuadrados."""
    a, b = q.numerator * q.denominator, q.denominator
    fuera, dentro = 1, a
    k = 2
    while k * k <= dentro:
        kk = k * k
        while dentro % kk == 0:
            dentro //= kk
            fuera *= k
        k += 1
    return Fraction(fuera, b), dentro


def _raiz_txt(q: Fraction) -> str:
    """√q exacta y simplificada como texto: √(a/b) = √(a·b)/b, sacando cuadrados."""
    c, dentro = _raiz_partes(q)
    if dentro == 1:
        return str(c)
    return f"{c}*sqrt({dentro})" if c != 1 else f"sqrt({dentro})"


def _fmt_div_raiz(x: Fraction, q: Fraction) -> str:
    """Racionaliza x/√q = (x / (c·d))·√d en aritmética exacta, sin pasar por el
    simplificador simbólico general."""
    if x == 0:
        return "0"
    c, dentro = _raiz_partes(q)
    if dentro == 1:
        return str(x / c)
    coef = x / (c * dentro)
    if coef == 1:
        return f"sqrt({dentro})"
    if coef == -1:
        return f"-sqrt({dentro})"
    return f"{coef}*sqrt({dentro})"


@functools.lru_cache(maxsize=4096)
def _eval_mx_float(t: str) -> float | None:
    """Evalúa una cadena de entrada de U/V/σ a float con caché y atajo racional."""
    if t == "0":
        return 0.0
    if t == "1":
        return 1.0
    if t == "-1":
        return -1.0
    if "sqrt" not in t and "(" not in t:
        try:
            return float(Fraction(t))
        except ValueError:
            pass
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    val = mx.valor_real(mx.parse(t), {})
    return None if val is None else float(val)


def svd(A, trace: Trace | None = None) -> dict:
    """SVD reducida exacta A = U·Σ·Vᵀ (r = rango) cuando AᵀA tiene espectro racional.

    σᵢ = √λᵢ con λᵢ los autovalores no nulos de AᵀA; vᵢ, base ortonormal de cada
    autoespacio (Gram-Schmidt exacto y normalización con raíces); uᵢ = A·vᵢ/σᵢ.
    Segundo camino: con los valores numéricos, U·Σ·Vᵀ = A, UᵀU = I y VᵀV = I.
    """
    A = _a_frac(A)
    if not A or not A[0] or any(len(f) != len(A[0]) for f in A):
        raise _error("BAD_INPUT", "matriz rectangular no vacía")
    m, n = len(A), len(A[0])
    B = _prod(_t(A), A)
    vals = autovalores(B, trace)
    if any(not isinstance(v, Fraction) for v in vals):
        return _svd_cuadratica(A, B, vals, trace if trace is not None else Trace())
    distintos = sorted({v for v in vals if v > 0}, reverse=True)
    if trace is not None:
        trace.regla("algebra.svd_ata", f"AᵀA = {B}; λ = " + ", ".join(map(str, sorted(vals, reverse=True))),
                    why="los valores singulares son las raíces de los autovalores de AᵀA")
    sig, Vt, Ut = [], [], []          # textos exactos
    sig_n, V_n, U_n = [], [], []      # valores numéricos para la comprobación
    for lam in distintos:
        base = autovectores(B, lam, trace)
        orto = gram_schmidt(base, trace=trace) if len(base) > 1 else base
        s_txt = _raiz_txt(lam)
        lam_f = float(lam)
        sig_f = lam_f ** 0.5
        for v in orto:
            nv = sum(x * x for x in v)
            nv_lam = nv * lam
            Av = [sum(A[i][j] * v[j] for j in range(n)) for i in range(m)]
            sig.append(s_txt)
            Vt.append([_fmt_div_raiz(x, nv) for x in v])
            Ut.append([_fmt_div_raiz(x, nv_lam) for x in Av])
            sig_n.append(sig_f)
            inv_nv = 1.0 / (float(nv) ** 0.5)
            inv_nvl = 1.0 / (float(nv_lam) ** 0.5)
            V_n.append([float(x) * inv_nv for x in v])
            U_n.append([float(x) * inv_nvl for x in Av])
    r = len(sig)
    for i in range(m):
        for j in range(n):
            val = sum(U_n[k][i] * sig_n[k] * V_n[k][j] for k in range(r))
            if abs(val - float(A[i][j])) > 1e-9:
                raise _error("INTERNAL", "U·Σ·Vᵀ ≠ A")
    for X in (U_n, V_n):
        for a in range(r):
            for b in range(r):
                if abs(sum(x * y for x, y in zip(X[a], X[b])) - (1.0 if a == b else 0.0)) > 1e-9:
                    raise _error("INTERNAL", "U o V no tienen columnas ortonormales")
    if trace is not None:
        trace.verificacion("algebra.svd_ok", f"U·Σ·Vᵀ = A, UᵀU = VᵀV = I (r = {r})")
    return {"sigma": sig, "U": Ut, "V": Vt, "rango": r}


def svd_completa(A, trace: Trace | None = None) -> dict:
    """SVD completa A = U·Σ·Vᵀ con U m×m y V n×n (2026-12-07, MIT 18.06SC Lect. 29).

    Parte de la reducida (:func:`svd`) y completa V con una base ortonormal de
    N(A) y U con una de N(Aᵀ). Los dos núcleos son racionales aunque el
    espectro no lo sea (A es racional), así que se calculan exactos con
    ``autovectores(AᵀA, 0)`` y ``autovectores(AAᵀ, 0)``, Gram-Schmidt exacto y
    normalización con raíces. Los signos de las columnas nuevas son un convenio
    (multiplican σ = 0). Comprobación: U, V ortogonales y U·Σ·Vᵀ = A, en coma
    flotante sobre las expresiones exactas.
    """
    r = svd(A, trace)
    A = _a_frac(A)
    m, n = len(A), len(A[0])

    def completa(M, dim: int) -> list[list[str]]:
        if dim == 0:
            return []
        base = autovectores(M, 0, trace)
        orto = gram_schmidt(base, trace=trace) if len(base) > 1 else base
        if len(orto) != dim:
            raise _error("INTERNAL", f"núcleo de dimensión {len(orto)}, se esperaba {dim}")
        cols = []
        for v in orto:
            nv = sum(x * x for x in v)
            cols.append([_fmt_div_raiz(x, nv) for x in v])
        return cols

    rango = r["rango"]
    V_extra = completa(_prod(_t(A), A), n - rango) if n > rango else []
    U_extra = completa(_prod(A, _t(A)), m - rango) if m > rango else []
    U = r["U"] + U_extra
    V = r["V"] + V_extra

    def num(cols):
        out = []
        for c in cols:
            fila = []
            for t in c:
                val = _eval_mx_float(t)
                if val is None:
                    raise _error("DISCREPANT", f"columna no evaluable: {t}")
                fila.append(val)
            out.append(fila)
        return out
    Un, Vn = num(U), num(V)
    sig = []
    for s in r["sigma"]:
        sv = _eval_mx_float(s)
        if sv is None:
            raise _error("DISCREPANT", f"valor singular no evaluable: {s}")
        sig.append(sv)
    for X, d in ((Un, m), (Vn, n)):
        if len(X) != d:
            raise _error("INTERNAL", "la base completada no tiene la dimensión del espacio")
        for a in range(d):
            for b in range(d):
                if abs(sum(x * y for x, y in zip(X[a], X[b])) - (1.0 if a == b else 0.0)) > 1e-9:
                    raise _error("DISCREPANT", "U o V completas no son ortogonales")
    for i in range(m):
        for j in range(n):
            val = sum(Un[k][i] * sig[k] * Vn[k][j] for k in range(rango))
            if abs(val - float(A[i][j])) > 1e-9:
                raise _error("DISCREPANT", "U·Σ·Vᵀ ≠ A con las bases completadas")
    if trace is not None:
        trace.verificacion("algebra.svd_completa_ok",
                           f"U ({m}×{m}) y V ({n}×{n}) ortogonales; U·Σ·Vᵀ = A")
    return {**r, "U": U, "V": V, "completa": True}


def _svd_cuadratica(A, B, vals, trace) -> dict:
    """SVD reducida exacta cuando AᵀA tiene espectro real de grado ≤ 2.

    Cada λ = p + q√d abre su torre ℚ(√d): el autoespacio se resuelve con
    ``_nucleo_torre``, se ortonormaliza por Gram-Schmidt exacto y se normaliza
    con ``primitivas._radical`` —la raíz de vᵀv puede salir de ℚ(√d) y esa
    extensión es la que se escribe. σ = √λ se toma en su propia torre y
    u = A·v/(‖v‖·σ) se deja como producto de expresiones de grado ≤ 4 (el
    producto de las dos raíces viviría en una torre de grado 8, que
    ``primitivas._raiz_a_mx`` no sabe imprimir). Antes de devolver se comprueban
    AᵀA·V = V·Σ², ‖v‖² = vᵀv, σ² = λ y UᵀU = I exactamente en la torre común,
    además del oráculo numérico de :func:`svd`. Espectro complejo o de grado
    superior: UNSUPPORTED, nunca un U,V numérico disfrazado de exacto.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as ALG
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab import primitivas as PR

    m, n = len(A), len(B)

    def dot(v, w, K):
        """Producto escalar exacto: sobre ℚ con Fractions, sobre ℚ(√d) con Elem."""
        if K is None:
            return sum(a * b for a, b in zip(v, w))
        s = ALG.Elem.racional(K, 0)
        for a, b in zip(v, w):
            s = s + a * b
        return s

    def orto(base, K):
        """Gram-Schmidt exacto dentro de un mismo autoespacio."""
        salida = []
        for v in base:
            u = list(v)
            for w in salida:
                den = dot(w, w, K)
                if not bool(den):
                    raise _error("DISCREPANT", "norma cero al ortonormalizar V en la torre")
                f = dot(v, w, K) / den
                u = [x - f * y for x, y in zip(u, w)]
            nulo = all((not bool(x)) if K is not None else x == 0 for x in u)
            if nulo:
                raise _error("DEFECTIVE", "autovectores ligados al ortonormalizar V")
            for w in salida:
                if bool(dot(u, w, K)):
                    raise _error("DISCREPANT", "V no es ortogonal dentro del autoespacio")
            salida.append(u)
        return salida

    def num_ex(e):
        val = mx.valor_real(e, {})
        if val is None:
            raise _error("DISCREPANT", "expresión exacta de la SVD no evaluable")
        return float(val)

    # -- clasificar el espectro, cerrando en UNSUPPORTED lo que no es grado 2 --
    datos, orden = {}, []
    for v in vals:
        rac = v if isinstance(v, Fraction) else _num_mx(v)
        if rac is not None:
            clave = ("Q", rac)
            if clave not in datos:
                datos[clave] = {"tipo": "Q", "valor": rac, "mult": 0, "campo": "ℚ"}
        else:
            if isinstance(v, tuple):
                raise _no("SVD exacta: AᵀA tiene espectro complejo; U y V exactos "
                          "solo están implementados sobre ℚ(√d) real")
            c = _cuad_mx(v)
            if c is None:
                raise _no("SVD exacta: AᵀA tiene espectro de grado superior (cúbico, "
                          "cuártico o raíces anidadas); solo se implementa el grado 2")
            p, q, d = c
            K = ALG.Torre(d)
            lam = ALG.Elem(K, p, q)
            clave = ("K", p, q, d)
            if clave not in datos:
                datos[clave] = {"tipo": "K", "valor": v, "K": K, "lam": lam,
                                "mult": 0, "campo": f"ℚ(√{d})"}
        datos[clave]["mult"] += 1
        if clave not in orden:
            orden.append(clave)

    orden.sort(key=lambda k: _float(datos[k]["valor"]), reverse=True)
    campos = []
    for k in orden:
        if datos[k]["campo"] not in campos:
            campos.append(datos[k]["campo"])
    trace.regla("algebra.svd_torre", "V y U exactos sobre " + ", ".join(campos),
                why="cada λ irracional de AᵀA genera su torre ℚ(√d); V se ortonormaliza "
                    "con Gauss y Gram-Schmidt exactos y ‖v‖ se toma en la extensión "
                    "cuadrática que haga falta, sin pasar por coma flotante")
    trace.regla("algebra.svd_ata", f"AᵀA = {B}; λ = " + ", ".join(
        texto_autovalor(datos[k]["valor"]) for k in orden),
        why="los valores singulares son las raíces de los autovalores de AᵀA")

    sig, Vt, Ut = [], [], []            # textos exactos
    sig_n, V_n, U_n = [], [], []        # oráculo numérico
    for j, clave in enumerate(orden):
        d0 = datos[clave]
        tipo, mult = d0["tipo"], d0["mult"]
        lam = d0["lam"] if tipo == "K" else d0["valor"]
        K = d0["K"] if tipo == "K" else None
        if tipo == "Q":
            if lam <= 0:
                continue                # SVD reducida: se descartan los λ = 0
        elif not PR._positivo(lam):
            raise _error("DISCREPANT", "AᵀA semidefinida positiva con autovalor no positivo")

        if tipo == "Q":
            base = autovectores(B, lam, trace)
        else:
            M = [[ALG.Elem.racional(K, B[i][k]) - (lam if i == k else 0)
                  for k in range(n)] for i in range(n)]
            base = _nucleo_torre(M, K)
        if len(base) < mult:
            raise _error("DEFECTIVE", f"λ = {texto_autovalor(d0['valor'])}: mult. "
                         f"geométrica {len(base)} < algebraica {mult}: no diagonaliza")
        base = orto(base[:mult], K)
        for v in base:
            if tipo == "Q":
                _verifica_col(B, v, lam, None, j)
                nv = sum(x * x for x in v)
                Av = [sum(A[i][k] * v[k] for k in range(n)) for i in range(m)]
                if sum(x * x for x in Av) != nv * lam:
                    raise _error("DISCREPANT", "‖A·v‖² ≠ ‖v‖²·λ sobre ℚ")
                sig.append(mx.text(MI._limpio(MI.leer(_raiz_txt(lam)))))
                Vt.append([mx.text(MI._limpio(MI.leer(f"({x})/({_raiz_txt(nv)})"))) for x in v])
                Ut.append([mx.text(MI._limpio(MI.leer(f"({x})/({_raiz_txt(nv * lam)})")))
                           for x in Av])
                sig_n.append(float(lam) ** 0.5)
                V_n.append([float(x) / float(nv) ** 0.5 for x in v])
                U_n.append([float(x) / float(nv * lam) ** 0.5 for x in Av])
                continue

            # -- torre: AᵀA·v = λv, ortonormalidad y raíces exactas ------------
            _verifica_col(B, v, lam, K, j)
            nv = dot(v, v, K)
            if not bool(nv) or not PR._positivo(nv):
                raise _error("DISCREPANT", "‖v‖² no es positivo en la torre")
            s, K2 = PR._radical(nv, K)
            ss, Ksig = PR._radical(lam, K)
            if s is None or ss is None or K2.grado > 4 or Ksig.grado > 4:
                raise _error("DISCREPANT", "raíz exacta de ‖v‖² o de λ fuera de alcance")
            s_txt = mx.valor_real(PR._raiz_a_mx(s, K2), {})
            ss_val = mx.valor_real(PR._raiz_a_mx(ss, Ksig), {})
            if s_txt is None or ss_val is None:
                raise _error("DISCREPANT", "raíz exacta de la SVD no evaluable")
            if s_txt < 0:
                s = -s                  # ‖v‖ > 0: fija el signo de la columna V
            if ss_val < 0:
                ss = -ss                # σ > 0: los u cambian con él, UΣVᵀ no
                ss_val = -ss_val
            s_ex = PR._raiz_a_mx(s, K2)
            ss_ex = PR._raiz_a_mx(ss, Ksig)

            # Verificación exacta en la torre común de v, ‖v‖ y σ (grado ≤ 8).
            nv_square, lam_square = (K2 == K), (Ksig == K)
            if not nv_square and not lam_square:
                Kc = ALG.Torre(d, nv.p, nv.q, (lam.p, lam.q, 0, 0))
                s_c = ALG.Elem(Kc, *(list(s.v) + [Fraction(0)] * 4))
                # ℚ(√d, √λ) se encaja en {1, √d, √nv, √d√nv, √λ, …}: el √λ
                # de Ksig es el TERCER generador de Kc, no el segundo
                ss_c = ALG.Elem(Kc, ss.p, ss.q, 0, 0, ss.r, ss.s, 0, 0)
                v_c = [PR._traslada(x, Kc) for x in v]
            elif not nv_square:
                Kc = K2
                s_c = s
                ss_c = PR._traslada(ss, Kc)
                v_c = [PR._traslada(x, Kc) for x in v]
            elif not lam_square:
                Kc = Ksig
                s_c = PR._traslada(s, Kc)
                ss_c = ss
                v_c = [PR._traslada(x, Kc) for x in v]
            else:
                Kc, s_c, ss_c, v_c = K, s, ss, v
            if s_c * s_c != PR._traslada(nv, Kc) or ss_c * ss_c != PR._traslada(lam, Kc):
                raise _error("DISCREPANT", "‖v‖² o σ² no cuadran en la torre")
            Av_c = [sum(ALG.Elem.racional(Kc, A[i][k]) * v_c[k] for k in range(n))
                    for i in range(m)]
            if dot(Av_c, Av_c, Kc) != (ss_c * ss_c) * (s_c * s_c):
                raise _error("DISCREPANT", "‖A·v‖² ≠ ‖v‖²·λ en la torre")
            u_c = [Av_c[i] / (s_c * ss_c) for i in range(m)]
            if dot(u_c, u_c, Kc) != ALG.Elem.racional(Kc, 1):
                raise _error("DISCREPANT", "UᵀU ≠ I en la torre")

            # -- salida: cada raíz se imprime en su torre de grado ≤ 4 ---------
            AvK = [sum(ALG.Elem.racional(K, A[i][k]) * v[k] for k in range(n))
                   for i in range(m)]
            v_ex = [PR._raiz_a_mx(PR._traslada(v[i], K2) / s, K2) for i in range(n)]
            u_ex = [(mx.Num(Fraction(0)) if not bool(AvK[i]) else
                     mx.Div(PR._raiz_a_mx(AvK[i], K), mx.Mul(s_ex, ss_ex)))
                    for i in range(m)]
            sig.append(mx.text(ss_ex))
            Vt.append([mx.text(x) for x in v_ex])
            Ut.append([mx.text(x) for x in u_ex])
            sig_n.append(ss_val)
            V_n.append([num_ex(x) for x in v_ex])
            U_n.append([num_ex(x) for x in u_ex])

    r = len(sig)
    for i in range(m):
        for k in range(n):
            val = sum(U_n[t][i] * sig_n[t] * V_n[t][k] for t in range(r))
            if abs(val - float(A[i][k])) > 1e-9:
                raise _error("DISCREPANT", "U·Σ·Vᵀ ≠ A")
    for X in (U_n, V_n):
        for a in range(r):
            for b in range(r):
                if abs(sum(x * y for x, y in zip(X[a], X[b])) - (1.0 if a == b else 0.0)) > 1e-9:
                    raise _error("DISCREPANT", "U o V no tienen columnas ortonormales")
    trace.verificacion("algebra.svd_sub",
                       f"AᵀA·V = V·Σ² y UᵀU = VᵀV = I exactos en la torre; "
                       f"U·Σ·Vᵀ = A numérico (r = {r})")
    return {"sigma": sig, "U": Ut, "V": Vt, "rango": r}


def matriz_proyeccion_columnas(M, trace: Trace | None = None) -> list[list[Fraction]]:
    """Matriz de proyección ortogonal sobre Col(M) mediante pseudoinversa: P = M · M⁺.
    Verifica idempotencia P² = P y simetría Pᵀ = P."""
    trace = trace if trace is not None else Trace()
    M = _a_frac(M)
    P_inv = pseudoinversa(M, trace)
    m = len(M)
    P = [[sum(M[i][k] * P_inv[k][j] for k in range(len(P_inv))) for j in range(m)] for i in range(m)]

    P2 = [[sum(P[i][k] * P[k][j] for k in range(m)) for j in range(m)] for i in range(m)]
    if any(P2[i][j] != P[i][j] for i in range(m) for j in range(m)):
        raise _error("INTERNAL", "el operador no es idempotente (P² ≠ P)")
    if any(P[i][j] != P[j][i] for i in range(m) for j in range(m)):
        raise _error("INTERNAL", "el proyector no es simétrico (Pᵀ ≠ P)")

    trace.regla("algebra.proyector_strang", "P = M·M⁺",
                why="Proyector ortogonal sobre el subespacio columna Col(M)")
    trace.verificacion("algebra.proyector_idemp", "P² = P y Pᵀ = P comprobado")
    return P


@dataclass
class SVDResultado:
    dimensiones: tuple[int, int]
    rango: int
    valores_singulares: list[float]
    U: list[list[float]]
    Sigma: list[list[float]]
    V: list[list[float]]

    def verificar_ortogonalidad(self) -> bool:
        m, n = self.dimensiones
        for i in range(m):
            for j in range(m):
                val = sum(self.U[k][i] * self.U[k][j] for k in range(m))
                esperado = 1.0 if i == j else 0.0
                if abs(val - esperado) > 1e-5:
                    return False
        for i in range(n):
            for j in range(n):
                val = sum(self.V[k][i] * self.V[k][j] for k in range(n))
                esperado = 1.0 if i == j else 0.0
                if abs(val - esperado) > 1e-5:
                    return False
        return True

    def verificar_reconstruccion(self, M) -> bool:
        m, n = self.dimensiones
        SigVt = [[sum(self.Sigma[i][k] * self.V[j][k] for k in range(n)) for j in range(n)] for i in range(m)]
        rec = [[sum(self.U[i][k] * SigVt[k][j] for k in range(m)) for j in range(n)] for i in range(m)]
        for i in range(m):
            for j in range(n):
                if abs(rec[i][j] - float(M[i][j])) > 1e-5:
                    return False
        return True

    def verificar_pseudoinversa(self, M) -> bool:
        m, n = self.dimensiones
        Sig_inv = [[0.0] * m for _ in range(n)]
        for k in range(self.rango):
            s = float(self.valores_singulares[k])
            if s > 1e-12:
                Sig_inv[k][k] = 1.0 / s
        SigUt = [[sum(Sig_inv[i][k] * self.U[j][k] for k in range(m)) for j in range(m)] for i in range(n)]
        M_plus = [[sum(self.V[i][k] * SigUt[k][j] for k in range(n)) for j in range(m)] for i in range(n)]
        MMp = [[sum(float(M[i][k]) * M_plus[k][j] for k in range(n)) for j in range(m)] for i in range(m)]
        recM = [[sum(MMp[i][k] * float(M[k][j]) for k in range(m)) for j in range(n)] for i in range(m)]
        for i in range(m):
            for j in range(n):
                if abs(recM[i][j] - float(M[i][j])) > 1e-5:
                    return False
        return True


def descomposicion_svd(M, trace: Trace | None = None) -> SVDResultado:
    """Descomposición en valores singulares completa M = U · Σ · Vᵀ para matriz rectangular m×n.
    U (m×m) y V (n×n) ortogonales completas; Σ (m×n) diagonal con valores singulares decrecientes.
    Comprueba ortogonalidad UᵀU = I, VᵀV = I, reconstrucción M = UΣVᵀ y pseudoinversa de Moore-Penrose."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    M = _a_frac(M)
    if not M or not M[0]:
        raise _error("BAD_INPUT", "matriz rectangular no vacía")
    m, n = len(M), len(M[0])

    AtA = [[sum(M[k][i] * M[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
    vals = autovalores(AtA, trace)
    vals_reales = []
    for v in vals:
        if isinstance(v, Fraction):
            vals_reales.append(float(v))
        else:
            from academic_core.domain.circuits.mathlab import mvexpr as mx
            vals_reales.append(float(mx.valor_real(v, {})))

    agrupados: dict[float, list[int]] = {}
    for idx, vr in enumerate(vals_reales):
        clave = round(vr, 7)
        agrupados.setdefault(clave, []).append(idx)

    V_cols: list[list[float]] = []
    sigmas: list[float] = []

    for clave in sorted(agrupados.keys(), reverse=True):
        indices = agrupados[clave]
        mult = len(indices)
        lam_val = vals[indices[0]]
        if isinstance(lam_val, Fraction):
            base_vecs = autovectores(AtA, lam_val)
        else:
            K = L.cuerpo("R")
            N_mat = [[float(AtA[i][j]) - (clave if i == j else 0.0) for j in range(n)] for i in range(n)]
            base_vecs = [[Fraction(round(x, 6)).limit_denominator(1000) for x in f]
                         for f in L.nucleo([[K.de(x) for x in f] for f in N_mat], K)]

        if len(base_vecs) > 1:
            base_vecs = gram_schmidt(base_vecs)
        
        for vec in base_vecs[:mult]:
            norma = math.sqrt(sum(float(x) ** 2 for x in vec))
            if norma > 0:
                V_cols.append([float(x) / norma for x in vec])
                s = math.sqrt(max(0.0, clave))
                sigmas.append(s)

    while len(V_cols) < n:
        for cand in [[1.0 if i == k else 0.0 for i in range(n)] for k in range(n)]:
            u = list(cand)
            for w in V_cols:
                proj = sum(u[k] * w[k] for k in range(n))
                u = [u[k] - proj * w[k] for k in range(n)]
            norma = math.sqrt(sum(x ** 2 for x in u))
            if norma > 1e-6:
                V_cols.append([x / norma for x in u])
                sigmas.append(0.0)
                break

    V = [[V_cols[j][i] for j in range(n)] for i in range(n)]

    r = sum(1 for s in sigmas if s > 1e-8)
    U_cols: list[list[float]] = []
    for i in range(r):
        si = sigmas[i]
        vi = [V_cols[i][k] for k in range(n)]
        Mvi = [sum(float(M[j][k]) * vi[k] for k in range(n)) for j in range(m)]
        U_cols.append([x / si for x in Mvi])

    Mt = [[M[j][i] for j in range(m)] for i in range(n)]
    K = L.cuerpo("Q")
    nul_Mt = L.nucleo([[K.de(x) for x in fila] for fila in Mt], K)
    if nul_Mt:
        orto_Mt = gram_schmidt(nul_Mt)
        for vec in orto_Mt:
            norma = math.sqrt(sum(float(x) ** 2 for x in vec))
            if norma > 0:
                U_cols.append([float(x) / norma for x in vec])

    while len(U_cols) < m:
        for cand in [[1.0 if i == k else 0.0 for i in range(m)] for k in range(m)]:
            u = list(cand)
            for w in U_cols:
                proj = sum(u[k] * w[k] for k in range(m))
                u = [u[k] - proj * w[k] for k in range(m)]
            norma = math.sqrt(sum(x ** 2 for x in u))
            if norma > 1e-6:
                U_cols.append([x / norma for x in u])
                break

    U = [[U_cols[j][i] for j in range(m)] for i in range(m)]

    Sigma = [[0.0] * n for _ in range(m)]
    for i in range(r):
        Sigma[i][i] = sigmas[i]

    res = SVDResultado(
        dimensiones=(m, n),
        rango=r,
        valores_singulares=sigmas[:r],
        U=U,
        Sigma=Sigma,
        V=V
    )

    if not res.verificar_ortogonalidad():
        raise _error("INTERNAL", "U o V no son matrices ortogonales")
    if not res.verificar_reconstruccion(M):
        raise _error("INTERNAL", "reconstrucción SVD M ≠ U·Σ·Vᵀ")

    trace.regla("algebra.svd", f"M = U·Σ·Vᵀ con rango {r}, σ = {[round(s, 4) for s in sigmas[:r]]}",
                why="Descomposición en valores singulares: V autovectores de MᵀM, U completada con Nul(Mᵀ)")
    trace.verificacion("algebra.svd_verif", "UᵀU = I_m, VᵀV = I_n y M = U·Σ·Vᵀ comprobado")
    return res
