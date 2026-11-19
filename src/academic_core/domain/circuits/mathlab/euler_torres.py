# SPDX-License-Identifier: MIT
"""Forma 1 de Euler con √a irracional (ML-26).

Cuando `a > 0` pero `√a ∉ ℚ`, la forma 1 `√Q = t − √a·x` todavía es válida:
sus coeficientes viven en la torre ℚ(√a). Para integrandas `P(x)·(√Q)^±1` con
`P` polinómico racional, el integrando en `t` tiene como denominador una potencia
del único factor lineal `D = b + 2√a·t`. Se integra sobre la torre con aritmética
exacta de `algebraico.Elem` y se verifica derivando al final.
"""
from __future__ import annotations

from fractions import Fraction as F

from academic_core.domain.circuits.mathlab import algebraico as AL
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import euler as EU
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V

CERO = F(0)
UNO = F(1)


def _elem(torre, valor) -> AL.Elem:
    return AL.Elem(torre, F(valor))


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
        raise C.unsupported("el denominador de la forma 1 no es lineal")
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


def _p_a_mx(p: list, u_mx: mx.Expr) -> mx.Expr:
    """Elem ∈ ℚ(√a) → mx.Expr con `Root(2, a)`."""
    def uno(c):
        if c.q == 0:
            return mx.Num(F(c.p))
        if c.p == 0:
            return mx.Mul(mx.Num(F(c.q)), u_mx)
        return mx.Add(mx.Num(F(c.p)), mx.Mul(mx.Num(F(c.q)), u_mx))

    out = mx.Num(F(0))
    for i, c in enumerate(p):
        term = uno(c)
        if i:
            term = mx.Mul(term, mx.Pow(mx.Sym("t"), mx.Num(F(i))))
        out = mx.Add(out, term)
    return out


def _parte(f: mx.Expr, radicando: mx.Expr):
    """`(P(x), exponente)` para `P·(√Q)^±1`, o None si la forma no es aceptada."""
    if isinstance(f, mx.Root) and f.degree == 2 and f.radicand == radicando:
        return mx.Num(F(1)), 1
    if isinstance(f, mx.Div):
        if EU._contiene(f.right, radicando) and not EU._contiene(f.left, radicando):
            return f.left, -1
    if isinstance(f, mx.Mul):
        for factor, otro in ((f.left, f.right), (f.right, f.left)):
            if isinstance(factor, mx.Root) and factor.radicand == radicando \
                    and not EU._contiene(otro, radicando):
                return otro, 1
    return None


def integra_irracional(f: mx.Expr, var: str, a: F, b: F, c: F,
                       radicando: mx.Expr) -> dict:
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
    u_mx = mx.Root(2, mx.Num(F(a)))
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
    prim = mx.Num(F(0))
    for i, coef in enumerate(coc):
        if coef == 0:
            continue
        div = F(i + 1)
        term = mx.Mul(_p_a_mx([coef / div], u_mx),
                      mx.Pow(mx.Sym("t"), mx.Num(F(i + 1))))
        prim = mx.Add(prim, term)

    r0 = -_elem(torre, b) / (2 * u)                # t = b/(−2√a)
    escala = (2 * u) ** potencia
    resto = [x / escala for x in resto]
    cocientes = []
    actual = list(resto)
    for _ in range(len(actual)):
        cocientes.append(_p_eval(actual, r0))
        actual = _p_div_lineal(actual, r0)
    w = mx.Sub(mx.Sym("t"), _p_a_mx([r0], u_mx))
    for j, coef in enumerate(cocientes):
        if coef == 0:
            continue
        exp = j - potencia
        if exp == -1:
            term = mx.Mul(_p_a_mx([coef], u_mx), mx.Call("ln", (mx.Call("abs", (w,)),)))
        else:
            term = mx.Mul(_p_a_mx([coef / F(exp + 1)], u_mx),
                          mx.Pow(w, mx.Num(F(exp + 1))))
        prim = mx.Add(prim, term)

    T = mx.Add(mx.Root(2, radicando), mx.Mul(u_mx, mx.Sym(var)))
    vuelta = mx.substitute(prim, "t", T)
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
        "primitiva": mx.pretty(vuelta),
        "comprobacion": detalle,
    }
