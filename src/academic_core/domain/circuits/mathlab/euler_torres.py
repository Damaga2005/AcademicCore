# SPDX-License-Identifier: MIT
"""Sustituciones de Euler con coeficientes irracionales (ML-26/ML-27).

Cuando la raíz que pide una sustitución de Euler no es racional, los coeficientes
viven en una torre de extensiones cuadráticas y se integran con aritmética exacta
de ``algebraico.Elem`` (nunca ``float``). Se cubren las tres formas para
integrandas ``P(x)·(√Q)^±1`` con ``P`` polinómico racional:

1. ``a > 0``, ``√a ∉ ℚ``: `√Q = t − √a·x`. El denominador en `t` es la potencia
   de un lineal `D = b + 2√a·t`; se integra desplazando `t` a la raíz de `D`.
2. ``a > 0``, ``c > 0``, ``√c ∉ ℚ``: `√Q = t·x + √c`. El denominador es una
   potencia del único cuadrático `Δ = t² − a = (t−e)(t+e)`, con `e = √a` en la
   torre. Se descompone en fracciones simples sobre la torre.
3. ``a > 0``, ``D > 0``, ``√D ∉ ℚ``: `√Q = t·(x − α)`. El denominador vuelve a
   ser una potencia de `t² − a`; el generador de la torre es `√D`.

En las formas 2 y 3 hace falta `a > 0` para poder factorizar `t² − a` en factores
lineales reales dentro de la torre; si `a ≤ 0` se falla cerrado (el radicando
`√a` no existe en ℝ y el método de fracciones simples de aquí no se aplica).

Toda primitiva se verifica derivándola y comparando en puntos deterministas;
si la verificación no cierra, se falla cerrado con ``C.unsupported``.

Spec: MATH_LAB ML-26 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: integra_irracional.
"""
from __future__ import annotations

from fractions import Fraction as F

from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import euler as EU
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V

CERO = F(0)
UNO = F(1)


def _elem(torre, valor) -> AL.Elem:
    return AL.Elem(torre, F(valor))


# ---------------------------------------------------------------------------
# polinomios con coeficientes en ℚ o en una torre (los coeficientes se promueven
# solos gracias a Elem._promueve)
# ---------------------------------------------------------------------------


def _p_recorta(p: list) -> list:
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def _p_suma(p: list, q: list) -> list:
    n = max(len(p), len(q))
    return _p_recorta([(p[i] if i < len(p) else CERO) +
                       (q[i] if i < len(q) else CERO) for i in range(n)])


def _p_mul(p: list, q: list) -> list:
    out = [CERO for _ in range(len(p) + len(q) - 1)]
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return _p_recorta(out)


def _p_potencia(p: list, n: int) -> list:
    out = [UNO]
    for _ in range(n):
        out = _p_mul(out, p)
    return out


def _p_eval(p: list, x) -> AL.Elem:
    r = CERO
    for c in reversed(p):
        r = r * x + c
    return r


def _p_div_lineal(p: list, r) -> list:
    """Cociente de dividir `p` por `(t − r)`; el resto se descarta a propósito."""
    n = len(p)
    if n <= 1:
        return [CERO]
    q = [CERO] * (n - 1)
    q[n - 2] = p[n - 1]
    for i in range(n - 2, 0, -1):
        q[i - 1] = p[i] + r * q[i]
    return _p_recorta(q)


def _p_divmod(num: list, den: list):
    num, den = list(num), list(den)
    gra = len(den) - 1
    if gra < 1 or all(c == 0 for c in den):
        raise C.unsupported("el denominador de la sustitución de Euler no es válido")
    esc = den[gra]
    coc = [CERO] * max(1, len(num) - gra)
    while len(num) - 1 >= gra and not all(c == 0 for c in num):
        k = len(num) - 1 - gra
        f = num[-1] / esc
        coc[k] = f
        for i, c in enumerate(den):
            num[i + k] -= f * c
        _p_recorta(num)
    resto = _p_recorta(num)
    if len(resto) >= gra:
        resto = resto[:gra]
    return _p_recorta(coc), resto


def _p_a_mx(p: list, u_mx: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Coeficientes de ℚ(√a) → expresiones_ast.Expr con `Root(2, a)` (forma 1)."""
    def uno(c):
        if c.q == 0:
            return expresiones_ast.Num(F(c.p))
        if c.p == 0:
            return expresiones_ast.Mul(expresiones_ast.Num(F(c.q)), u_mx)
        return expresiones_ast.Add(expresiones_ast.Num(F(c.p)), expresiones_ast.Mul(expresiones_ast.Num(F(c.q)), u_mx))

    out = expresiones_ast.Num(F(0))
    for i, c in enumerate(p):
        term = uno(c)
        if i:
            term = expresiones_ast.Mul(term, expresiones_ast.Pow(expresiones_ast.Sym("t"), expresiones_ast.Num(F(i))))
        out = expresiones_ast.Add(out, term)
    return out


def _elem_a_mx(elem: AL.Elem, bases: list) -> expresiones_ast.Expr:
    """Elem de una torre → expresiones_ast.Expr; `bases[i]` es el i-ésimo elemento de la base."""
    out = expresiones_ast.Num(F(0))
    for i, coef in enumerate(elem.v):
        if coef == 0:
            continue
        termino = expresiones_ast.Num(F(coef))
        if i:
            termino = expresiones_ast.Mul(termino, bases[i])
        out = expresiones_ast.Add(out, termino)
    return out


def _parte(f: expresiones_ast.Expr, radicando: expresiones_ast.Expr):
    """`(P(x), exponente)` para `P·(√Q)^±1`, o None si la forma no es aceptada."""
    if isinstance(f, expresiones_ast.Root) and f.degree == 2 and f.radicand == radicando:
        return expresiones_ast.Num(F(1)), 1
    if isinstance(f, expresiones_ast.Div):
        if EU._contiene(f.right, radicando) and not EU._contiene(f.left, radicando):
            return f.left, -1
    if isinstance(f, expresiones_ast.Mul):
        for factor, otro in ((f.left, f.right), (f.right, f.left)):
            if isinstance(factor, expresiones_ast.Root) and factor.radicand == radicando \
                    and not EU._contiene(otro, radicando):
                return otro, 1
    return None


def _raiz_de_a(r1: F, a: F, torre1, g1):
    """`√a` en una torre que ya contiene `√r1`; devuelve `(e, torre)`.

    Primero se mira si `a` ya es cuadrado en la torre (racional, o múltiplo
    racional de `r1`, para no construir una extensión degenerada); si no, se
    añade un segundo generador con `con_segundo`.
    """
    ra = EU._raiz_racional(a)
    if ra is not None:
        return AL.Elem(torre1, ra), torre1
    rr = EU._raiz_racional(a / r1)
    if rr is not None:
        return rr * g1, torre1
    torre2 = AL.con_segundo(r1, a, 0)
    return AL.Elem(torre2, 0, 0, 1, 0), torre2


# ---------------------------------------------------------------------------
# forma 1: denominador lineal en t
# ---------------------------------------------------------------------------


def _integra_forma1(f, var, a, b, c, radicando) -> dict:
    pareja = _parte(f, radicando)
    if pareja is None:
        raise C.unsupported("la forma 1 irracional solo cubre P(x)·(√Q)^±1 con P polinómico")
    P, signo = pareja
    coefs = EU._coefs(P, var)
    if any(k > 12 for k in coefs):
        raise C.unsupported("el polinomio P(x) es demasiado grado para la forma irracional")
    m = max(coefs, default=0)

    torre = AL.Torre(a)
    u = AL.Elem(torre, 0, 1)                       # √a
    u_mx = expresiones_ast.Root(2, expresiones_ast.Num(F(a)))
    N = [_elem(torre, -c), CERO, UNO]              # t² − c
    D = [_elem(torre, b), UNO * 2 * u]             # b + 2√a·t
    A = [_elem(torre, c) * u, _elem(torre, b), u]  # √a·t² + b·t + √a·c

    num = [CERO]
    for i in range(m + 1):
        termino = _p_mul(_p_potencia(N, i), _p_potencia(D, m - i))
        termino = [coefs.get(i, CERO) * x for x in termino]
        num = _p_suma(num, termino)
    num = [F(2) * x for x in num]
    potencia = m + 1 if signo == -1 else m + 3
    if signo == 1:
        num = _p_mul(num, _p_mul(A, A))
    den = _p_potencia(D, potencia)

    coc, resto = _p_divmod(num, den)
    prim = expresiones_ast.Num(F(0))
    for i, coef in enumerate(coc):
        if coef == 0:
            continue
        div = F(i + 1)
        term = expresiones_ast.Mul(_p_a_mx([coef / div], u_mx),
                      expresiones_ast.Pow(expresiones_ast.Sym("t"), expresiones_ast.Num(F(i + 1))))
        prim = expresiones_ast.Add(prim, term)

    r0 = -_elem(torre, b) / (2 * u)                # t = b/(−2√a)
    escala = (2 * u) ** potencia
    resto = [x / escala for x in resto]
    cocientes = []
    actual = list(resto)
    for _ in range(len(actual)):
        cocientes.append(_p_eval(actual, r0))
        actual = _p_div_lineal(actual, r0)
    w = expresiones_ast.Sub(expresiones_ast.Sym("t"), _p_a_mx([r0], u_mx))
    for j, coef in enumerate(cocientes):
        if coef == 0:
            continue
        exp = j - potencia
        if exp == -1:
            term = expresiones_ast.Mul(_p_a_mx([coef], u_mx), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (w,)),)))
        else:
            term = expresiones_ast.Mul(_p_a_mx([coef / F(exp + 1)], u_mx),
                          expresiones_ast.Pow(w, expresiones_ast.Num(F(exp + 1))))
        prim = expresiones_ast.Add(prim, term)

    T = expresiones_ast.Add(expresiones_ast.Root(2, radicando), expresiones_ast.Mul(u_mx, expresiones_ast.Sym(var)))
    vuelta = mvexpr_walk.substitute(prim, "t", T)
    try:
        derivada = EU._deriva(vuelta, var)
        ok, _metodo, detalle = V.numeric_agreement(derivada, f, samples=16)
    except Exception as exc:  # noqa: BLE001
        raise C.unsupported(f"la forma 1 irracional no se pudo verificar: {exc}") from exc
    if not ok:
        raise C.unsupported(f"la primitiva de la forma 1 irracional no se verifica: {detalle}")
    return {
        "tipo": 1,
        "sustitucion": f"√Q = t − √({a})·{var} (coeficientes en ℚ(√{a}))",
        "integrando": "racional sobre ℚ(√a)",
        "primitiva": mvexpr_presentacion.pretty(vuelta),
        "primitiva_texto": mvexpr_presentacion.text(vuelta),
        "comprobacion": detalle,
    }


# ---------------------------------------------------------------------------
# formas 2 y 3: denominador (t² − a)^k, fracciones simples sobre la torre
# ---------------------------------------------------------------------------


def _integra_forma23(f, var, a, b, c, radicando, forma: int) -> dict:
    from academic_core.domain.circuits.mathlab import primitivas_factorizacion

    if a <= 0:
        raise C.unsupported(
            f"la forma {forma} irracional necesita a > 0 para factorizar t² − a en la torre")
    d = b * b - 4 * a * c
    if forma == 2:
        if c <= 0:
            raise C.unsupported("la forma 2 irracional necesita c > 0")
        r1 = c                                   # generador: √c
    elif forma == 3:
        if d <= 0:
            raise C.unsupported("la forma 3 irracional necesita D > 0")
        r1 = d                                   # generador: √D
    else:
        raise C.unsupported(f"forma de Euler desconocida: {forma}")

    pareja = _parte(f, radicando)
    if pareja is None:
        raise C.unsupported(
            f"la forma {forma} irracional solo cubre P(x)·(√Q)^±1 con P polinómico")
    P, signo = pareja
    coefs = EU._coefs(P, var)
    if any(k > 12 for k in coefs):
        raise C.unsupported("el polinomio P(x) es demasiado grado para la forma irracional")
    m = max(coefs, default=0)

    # torre: ℚ(√r1) y, si hace falta, √a como segundo generador
    torre1 = AL.base(r1)
    g1 = AL.Elem(torre1, 0, 1)
    e, torre = _raiz_de_a(r1, a, torre1, g1)
    profunda = torre.profundidad == 2
    u1 = AL.Elem(torre, 0, 1, 0, 0) if profunda else AL.Elem(torre, 0, 1)
    bases = [expresiones_ast.Num(F(1)), expresiones_ast.Root(2, expresiones_ast.Num(F(r1)))]
    if profunda:
        bases.append(expresiones_ast.Root(2, expresiones_ast.Num(F(a))))
        bases.append(expresiones_ast.Mul(bases[1], bases[2]))

    ar = AL.Elem.racional(torre, a)
    Delta = [-ar, CERO, UNO]                      # t² − a
    if forma == 2:
        v = u1                                    # √c
        N = [AL.Elem.racional(torre, b), -2 * v]  # b − 2√c·t  (numerador de X)
        A = [v * a, AL.Elem.racional(torre, -b), v]  # √c·t² − b·t + √c·a
        factor_s2 = _p_mul(A, A)                  # (√c·t² − b·t + √c·a)²
    else:
        s = u1                                    # √D
        al = (AL.Elem.racional(torre, -b) + s) / (2 * a)
        be = (AL.Elem.racional(torre, -b) - s) / (2 * a)
        N = [be * (-a), CERO, al]                 # α·t² − a·β
        factor_s2 = [CERO, CERO, AL.Elem.racional(torre, d)]  # s²·t² = D·t²
        al_mx = expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Num(F(-b)), expresiones_ast.Root(2, expresiones_ast.Num(F(d)))),
                       expresiones_ast.Num(F(2 * a)))

    # P(X) = [Σ coefs[i]·N^i·Δ^(m−i)] / Δ^m ; integrando = −2·(factor)·P(X)/Δ^k
    pnum = [CERO]
    for i in range(m + 1):
        termino = _p_mul(_p_potencia(N, i), _p_potencia(Delta, m - i))
        termino = [coefs.get(i, CERO) * x for x in termino]
        pnum = _p_suma(pnum, termino)
    k = m + 1 if signo == -1 else m + 3
    if signo == 1:
        pnum = _p_mul(pnum, factor_s2)
    num = [F(-2) * x for x in pnum]
    den = _p_potencia(Delta, k)

    coc, resto = _p_divmod(num, den)
    prim = expresiones_ast.Num(F(0))
    for i, coef in enumerate(coc):
        if coef == 0:
            continue
        exp = i + 1
        prim = expresiones_ast.Add(prim, expresiones_ast.Mul(_elem_a_mx(coef / exp, bases),
                                   expresiones_ast.Pow(expresiones_ast.Sym("t"), expresiones_ast.Num(F(exp)))))

    # resto/[(t−e)^k (t+e)^k] = Σ A_j/(t−e)^j + Σ B_j/(t+e)^j
    tmenos, tmas = [-e, UNO], [e, UNO]
    cols = []
    for j in range(1, k + 1):
        cols.append(_p_mul(_p_potencia(tmenos, k - j), _p_potencia(tmas, k)))
    for j in range(1, k + 1):
        cols.append(_p_mul(_p_potencia(tmas, k - j), _p_potencia(tmenos, k)))
    n = 2 * k
    filas = [[cols[columna][fila] if fila < len(cols[columna]) else CERO
              for columna in range(n)] for fila in range(n)]
    objetivo = [resto[fila] if fila < len(resto) else CERO for fila in range(n)]
    sol = primitivas_factorizacion._resuelve_campo(filas, objetivo, torre)
    if sol is None:
        raise C.unsupported(f"la descomposición en fracciones simples de la forma {forma} no cerró")

    e_mx = _elem_a_mx(e, bases)
    base_menos = expresiones_ast.Sub(expresiones_ast.Sym("t"), e_mx)
    base_mas = expresiones_ast.Add(expresiones_ast.Sym("t"), e_mx)
    for j in range(1, k + 1):
        for coef, base in ((sol[j - 1], base_menos), (sol[k + j - 1], base_mas)):
            if coef == 0:
                continue
            if j == 1:
                termino = expresiones_ast.Mul(_elem_a_mx(coef, bases),
                                 expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (base,)),)))
            else:
                exp = 1 - j
                termino = expresiones_ast.Mul(_elem_a_mx(coef / exp, bases),
                                 expresiones_ast.Pow(base, expresiones_ast.Num(F(exp))))
            prim = expresiones_ast.Add(prim, termino)

    rq = expresiones_ast.Root(2, radicando)
    if forma == 2:
        v_mx = expresiones_ast.Root(2, expresiones_ast.Num(F(c)))
        T = expresiones_ast.Div(expresiones_ast.Sub(rq, v_mx), expresiones_ast.Sym(var))
        desc = f"√Q = t·{var} + √{c} (coeficientes en ℚ(√{c}, √{a}))"
    else:
        T = expresiones_ast.Div(rq, expresiones_ast.Sub(expresiones_ast.Sym(var), al_mx))
        desc = f"√Q = t·({var} − α), α = (−{b}+√{d})/({2*a}) (coeficientes en ℚ(√{d}, √{a}))"

    vuelta = mvexpr_walk.substitute(prim, "t", T)
    try:
        derivada = EU._deriva(vuelta, var)
        ok, _metodo, detalle = V.numeric_agreement(derivada, f, samples=16)
    except Exception as exc:  # noqa: BLE001
        raise C.unsupported(f"la forma {forma} irracional no se pudo verificar: {exc}") from exc
    if not ok:
        raise C.unsupported(f"la primitiva de la forma {forma} irracional no se verifica: {detalle}")
    return {
        "tipo": forma,
        "sustitucion": desc,
        "integrando": f"racional sobre la torre con √{r1} y √{a}",
        "primitiva": mvexpr_presentacion.pretty(vuelta),
        "primitiva_texto": mvexpr_presentacion.text(vuelta),
        "comprobacion": detalle,
    }


def integra_irracional(f: expresiones_ast.Expr, var: str, a: F, b: F, c: F,
                       radicando: expresiones_ast.Expr, forma: int = 1) -> dict:
    """Integra `f` por la forma de Euler irracional indicada (1 por omisión)."""
    if forma == 1:
        return _integra_forma1(f, var, a, b, c, radicando)
    if forma in (2, 3):
        return _integra_forma23(f, var, a, b, c, radicando, forma)
    raise C.unsupported(f"forma de Euler desconocida: {forma}")
