# SPDX-License-Identifier: MIT
"""Una derivada como se escribe en clase: −2/(2x + 3)² y no −2/(4x² + 12x + 9), en una sola fracción y sin sumar ceros."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _sin_menos, reducida
from academic_core.errors import AcademicCoreError

_S = "zraiz"
LARGA = 600             # letras: más larga no se toca


def _abajo(e: A.Expr) -> bool:
    return any(isinstance(n, A.Div) and mvexpr_walk.variables(n.right) for n in mvexpr_walk._walk(e))


def _factores(e: A.Expr) -> list[A.Expr]:
    return [*_factores(e.left), *_factores(e.right)] if isinstance(e, A.Mul) else [e]


def _con_su_raiz(fs: list[A.Expr]) -> tuple[list[A.Expr], bool]:
    """(x + 1)·(x − 1)·√(1 − x²) es −(1 − x²)·√(1 − x²): los factores, y si cambia el signo."""
    for raiz in (f for f in fs if isinstance(f, A.Root) and f.degree == 2):
        sumas = [f for f in fs if isinstance(f, (A.Add, A.Sub))]
        r = P.as_poly(raiz.radicand)
        if not sumas or P.atoms_of(r):
            continue
        junto = P.as_poly(sumas[0])
        for f in sumas[1:]:
            junto = P.mul(junto, P.as_poly(f))
        if junto in (r, P.scale(r, -1)):
            return [*(f for f in fs if f not in sumas and f != raiz), raiz.radicand, raiz], junto != r
    return fs, False


def _delante(e: A.Expr, var: str) -> A.Expr:
    """2/(a − x)³ es −2/(x − a)³: en el denominador, la variable con signo más."""
    menos = isinstance(e, A.Neg)
    q = e.arg if menos else e
    if not isinstance(q, A.Div):
        return e
    fs = []
    abajo, cambia = _con_su_raiz(_factores(q.right))
    menos ^= cambia
    radicandos = [f.radicand for f in abajo if isinstance(f, A.Root)]
    for f in abajo:
        base, k = (f.base, f.exponent) if isinstance(f, A.Pow) and isinstance(f.exponent, A.Num) and f.exponent.value.denominator == 1 else (f, None)
        if isinstance(base, (A.Add, A.Sub)):
            p = P.as_poly(base)
            grado = max((P.mono_exp(m, var) for m in p), default=0)
            alto = [c for m, c in p.items() if P.mono_exp(m, var) == grado]
            if base not in radicandos and grado and not P.atoms_of(p) and len(alto) == 1 and alto[0] < 0:
                x = P.scale(p, -1)
                primero = {m: c for m, c in x.items() if P.mono_exp(m, var)}
                resto = {m: c for m, c in x.items() if m not in primero}
                base = P.ordenado(primero)
                if resto:
                    r = P.ordenado(resto)
                    base = A.Sub(base, r.arg) if isinstance(r, A.Neg) else A.Sub(base, A.Num(-r.value)) if isinstance(r, A.Num) and r.value < 0 else A.Add(base, r)
                menos ^= k is None or k.value % 2 == 1
        fs.append(base if k is None else A.Pow(base, k))
    d = fs[0]
    for f in fs[1:]:
        d = A.Mul(d, f)
    arriba = q.left
    if menos and isinstance(arriba, (A.Add, A.Sub)) and not P.atoms_of(p := P.as_poly(arriba)):
        r = P.ordenado(P.scale(p, -1))
        if not mvexpr_presentacion.text(r).startswith("-"):
            arriba, menos = r, False
    if menos and (isinstance(arriba, A.Neg) or isinstance(arriba, A.Num) and arriba.value < 0):
        arriba, menos = arriba.arg if isinstance(arriba, A.Neg) else A.Num(-arriba.value), False
    return A.Neg(A.Div(arriba, d)) if menos else A.Div(arriba, d)


def _destapa(e: A.Expr, raiz: A.Root) -> A.Expr:
    if isinstance(e, A.Pow) and e.base == A.Sym(_S) and isinstance(e.exponent, A.Num):
        k, sobra = divmod(int(e.exponent.value), 2)
        x = raiz.radicand if k == 1 else A.Pow(raiz.radicand, A.Num(Fraction(k)))
        return A.Mul(x, raiz) if sobra else x
    if e == A.Sym(_S):
        return raiz
    if isinstance(e, A.Neg):
        return A.Neg(_destapa(e.arg, raiz))
    if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)):
        return type(e)(_destapa(e.left, raiz), _destapa(e.right, raiz))
    return A.Pow(_destapa(e.base, raiz), e.exponent) if isinstance(e, A.Pow) else e


def _sin_suma_de_raiz(e: A.Expr) -> list[A.Expr]:
    """(x + √r)/(r + x·√r) es 1/√r: con una sola raíz cuadrada, se multiplica por el conjugado."""
    raices = {n for n in mvexpr_walk._walk(e) if isinstance(n, A.Root)}
    if len(raices) != 1 or (raiz := next(iter(raices))).degree != 2 or P.atoms_of(r := P.as_poly(raiz.radicand)):
        return []

    def tapa(n: A.Expr) -> A.Expr:
        if n == raiz:
            return A.Sym(_S)
        if isinstance(n, A.Neg):
            return A.Neg(tapa(n.arg))
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
            return type(n)(tapa(n.left), tapa(n.right))
        return A.Pow(tapa(n.base), n.exponent) if isinstance(n, A.Pow) else n

    def partes(p: P.Polynomial) -> tuple[P.Polynomial, P.Polynomial]:
        """p = u + v·√r."""
        out: list[P.Polynomial] = [{}, {}]
        for m, c in p.items():
            k = P.mono_exp(m, _S)
            t: P.Polynomial = {tuple(x for x in m if x[0] != _S): c}
            for _ in range(int(k) // 2):
                t = P.mul(t, r)
            out[int(k) % 2] = P.add(out[int(k) % 2], t, 1)
        return out[0], out[1]
    if isinstance(raiz.radicand, A.Sym):                    # con √x sola, x es (√x)²: −1/(2·√x·(√x + 1)²)
        x = raiz.radicand
        en_s = reducida(mvexpr_walk.substitute(tapa(e), x.name, A.Pow(A.Sym(_S), A.Num(Fraction(2)))))
        return [_destapa(en_s, raiz)]
    (a, b), (c, d) = (partes(p) for p in _lee(tapa(e), []))
    if P.is_zero(d) and P.is_zero(b):
        return []
    abajo = P.add(P.mul(c, c), P.mul(P.mul(d, d), r), -1)
    u = P.add(P.mul(a, c), P.mul(P.mul(b, d), r), -1)
    v = P.add(P.mul(b, c), P.mul(a, d), -1)
    if P.is_zero(abajo):
        return []
    if not P.is_zero(u):
        return [reducida(A.Div(A.Add(P.to_expr(u), A.Mul(P.to_expr(v), raiz)), P.to_expr(abajo)), 1)] if not P.is_zero(d) else []
    entero = reducida(A.Div(P.to_expr(v), P.to_expr(abajo)))
    if not _abajo(entero) and mvexpr_walk.variables(raiz):  # (2 − 2x²)/√(1 − x²) es 2·√(1 − x²)
        return [A.Mul(entero, raiz)]
    x = reducida(A.Div(P.to_expr(P.mul(v, r)), P.to_expr(abajo)))
    menos, x = (True, x.arg) if isinstance(x, A.Neg) else (False, x)
    x = A.Div(x.left, A.Mul(x.right, raiz)) if isinstance(x, A.Div) else A.Div(x, raiz)
    return [A.Neg(x) if menos else x]


def en_clase(derivada: A.Expr, var: str) -> A.Expr:
    """``derivada`` en una fracción y con el denominador en factores; igual que estaba si no mejora o no se comprueba."""
    from academic_core.domain.circuits.mathlab import exponentes_con_letras

    if exponentes_con_letras.hay(derivada):                 # n·xⁿ⁻¹·ln x + xⁿ/x
        return exponentes_con_letras.saca_factor(derivada)
    if not mvexpr_walk.variables(derivada) or len(mvexpr_presentacion.text(derivada)) > LARGA:
        return derivada
    try:
        try:
            racionales = _sin_suma_de_raiz(derivada)
        except _NoEs:                                       # hay algo más que polinomios y esa raíz
            racionales = []
        nueva = min((_delante(e, var) for e in (reducida(derivada), reducida(derivada, 1), *racionales)), key=lambda t: len(mvexpr_presentacion.text(t)))
        nueva = nueva if isinstance(nueva, (A.Add, A.Sub)) else _sin_menos(nueva)
        antes, ahora = len(mvexpr_presentacion.text(derivada)), len(mvexpr_presentacion.text(nueva))
        if _abajo(derivada):
            mejora = ahora <= antes + 6
        elif isinstance(derivada, (A.Add, A.Sub)):          # 3x² − 6x se queda; lo que en factores es bastante más corto, no
            mejora = ahora <= antes if P.atoms_of(P.as_poly(derivada)) else ahora < antes - 5
        else:
            mejora = ahora < antes or ahora == antes and not isinstance(nueva, A.Div)       # 3/2·√x se queda
        if not mejora or nueva == derivada:
            return derivada
        return nueva if V.numeric_agreement(nueva, derivada)[0] else derivada
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
        return derivada


__all__ = ["en_clase"]
