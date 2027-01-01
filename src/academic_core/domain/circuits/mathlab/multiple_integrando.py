# SPDX-License-Identifier: MIT
"""Forma canonica del integrando, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _angulo_notable, _log_racional, _raiz_cte, _angulo_doble, _racional, _nd, _sin_abs_pares, _cancela, _division_exacta, _neg_de, _bonito, _canon_profundo, _forma_fija, _canon, _logexp, _pitagoras, _nodos, _limpio.
"""

from __future__ import annotations

import math
from fractions import Fraction
from functools import lru_cache

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.multiple_base import leer


def _angulo_notable(nombre: str, a: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """arcsen/arccos/arctan de un valor notable = q·π (q con denominador ≤ 12),
    aceptado solo si la función directa de q·π devuelve exactamente a."""
    from academic_core.domain.circuits.mathlab import trig as T

    v = mvexpr_evaluacion_especiales.valor_real(a, {})
    if v is None:
        return None
    try:
        ang = {"asin": math.asin, "acos": math.acos, "atan": math.atan}[nombre](float(v))
    except ValueError:
        return None
    q = Fraction(ang / math.pi).limit_denominator(12)
    if abs(float(q) * math.pi - ang) > 1e-12:
        return None
    cand = expresiones_ast.Mul(leer(q), expresiones_ast.Const("pi")) if q != 0 else expresiones_ast.Num(Fraction(0))
    directa = {"asin": "sin", "acos": "cos", "atan": "tan"}[nombre]
    try:
        dif = T.simplify(expresiones_ast.Sub(expresiones_ast.Call(directa, (cand,)), a))
    except Exception:  # noqa: BLE001
        return None
    if mvexpr_valor_exacto.exact_value(dif) == 0 and not mvexpr_walk.variables(dif):
        return cand
    try:
        from academic_core.domain.circuits.mathlab import verify as V

        if V.check_equivalence(T.simplify(expresiones_ast.Call(directa, (cand,))), T.simplify(a))[0]:
            return cand
    except Exception:  # noqa: BLE001
        pass
    return None


def _log_racional(a: expresiones_ast.Expr, b: expresiones_ast.Expr) -> Fraction | None:
    """log_b(a) racional exacto cuando a y b son racionales positivos con a = b^k:
    a^den = b^num en enteros (sin coma flotante)."""
    av, bv = mvexpr_valor_exacto.exact_value(a), mvexpr_valor_exacto.exact_value(b)
    if av is None or bv is None or mvexpr_walk.variables(a) or mvexpr_walk.variables(b):
        return None
    av, bv = Fraction(av), Fraction(bv)
    if av <= 0 or bv <= 0 or bv == 1:
        return None
    if av == 1:
        return Fraction(0)
    try:
        k = Fraction(math.log(av) / math.log(bv)).limit_denominator(24)
    except (ValueError, ZeroDivisionError):
        return None
    if k.numerator == 0 or abs(k.numerator) > 64:
        return None
    izq = av ** k.denominator
    der = bv ** k.numerator
    return k if izq == der else None


def _raiz_cte(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """√(c·u) con c cuadrado perfecto racional → √c·√u (√(4y) = 2√y)."""
    if isinstance(e, expresiones_ast.Root) and e.degree % 2 == 1:
        q = mvexpr_valor_exacto.exact_value(e.radicand)
        if q is not None and q < 0:          # ∛(−2) = −∛2
            return expresiones_ast.Neg(expresiones_ast.Root(e.degree, leer(-Fraction(q))))
    if isinstance(e, expresiones_ast.Root) and e.degree == 2:
        r = _raiz_cte(e.radicand)
        # contenido cuadrado de un polinomio: √(16 − 4y) = 2·√(4 − y)
        try:
            from academic_core.domain.circuits.mathlab import (
                polinomios_multivariables as P,
            )

            p = P.as_poly(r)
            if len(p) > 1 and not P.atoms_of(p) and all(len(n) == 1 for m in p for n, _ in m):
                # contenido racional c = g/l (mcd de numeradores / mcm de denominadores);
                # se saca la mayor parte cuadrada: √(c·q) = √c·√q
                g, l = 0, 1
                for c in p.values():
                    g = math.gcd(g, abs(c.numerator))
                    l = l * c.denominator // math.gcd(l, c.denominator)
                kn = 1
                for q in range(int(math.isqrt(g)), 1, -1):
                    if g % (q * q) == 0:
                        kn = q
                        break
                kd = 1
                for q in range(int(math.isqrt(l)), 1, -1):
                    if l % (q * q) == 0:
                        kd = q
                        break
                if l != 1 and kd * kd != l:
                    kd = 1          # solo si el denominador es cuadrado entero
                k = Fraction(kn, kd)
                if k != 1:
                    return expresiones_ast.Mul(leer(k), expresiones_ast.Root(2, _bonito(P.to_expr(P.scale(p, 1 / (k * k))))))
        except Exception:  # noqa: BLE001
            pass
        if isinstance(r, expresiones_ast.Mul):
            c = mvexpr_valor_exacto.exact_value(r.left)
            if c is not None and c > 0 and not mvexpr_walk.variables(r.left):
                c = Fraction(c)
                rn, rd = math.isqrt(c.numerator), math.isqrt(c.denominator)
                if rn * rn == c.numerator and rd * rd == c.denominator:
                    return expresiones_ast.Mul(leer(Fraction(rn, rd)), expresiones_ast.Root(2, r.right))
        return expresiones_ast.Root(2, r)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_raiz_cte(e.left), _raiz_cte(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_raiz_cte(e.arg))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_raiz_cte(a) for a in e.args))
    if isinstance(e, expresiones_ast.Pow):
        k = mvexpr_valor_exacto.exact_integer(e.exponent)
        if isinstance(e.base, expresiones_ast.Root) and k is not None and k >= e.base.degree:
            q, resto = divmod(k, e.base.degree)
            r = _raiz_cte(e.base.radicand)
            entero = r if q == 1 else expresiones_ast.Pow(r, expresiones_ast.Num(Fraction(q)))
            if resto == 0:
                return entero
            raiz = expresiones_ast.Root(e.base.degree, r)
            return expresiones_ast.Mul(entero, raiz if resto == 1 else expresiones_ast.Pow(raiz, expresiones_ast.Num(Fraction(resto))))
        return expresiones_ast.Pow(_raiz_cte(e.base), e.exponent)
    return e


def _angulo_doble(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """sen(2u) = 2·sen u·cos u y cos(2u) = 1 − 2·sen²u (para que se cancelen con
    los factores sen u, cos u de un denominador)."""
    if isinstance(e, expresiones_ast.Call) and e.name in ("sin", "cos") and len(e.args) == 1:
        a = e.args[0]
        if isinstance(a, expresiones_ast.Mul) and mvexpr_valor_exacto.exact_value(a.left) == 2 and not mvexpr_walk.variables(a.left):
            u = _angulo_doble(a.right)
            if e.name == "sin":
                return expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), expresiones_ast.Mul(expresiones_ast.Call("sin", (u,)),
                                                          expresiones_ast.Call("cos", (u,))))
            return expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)),
                                                      expresiones_ast.Pow(expresiones_ast.Call("sin", (u,)), expresiones_ast.Num(2))))
        return expresiones_ast.Call(e.name, (_angulo_doble(a),))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_angulo_doble(e.left), _angulo_doble(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_angulo_doble(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_angulo_doble(e.base), e.exponent)
    return e


def _racional(e: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """e como N/D (polinomios sobre átomos: sen θ, eˣ… cuentan como variables) con el
    factor monomio común cancelado y, si D divide a N, el cociente exacto. None si no
    se puede (forma demasiado grande o algo no racional)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    largos = sorted(v for v in mvexpr_walk.variables(e) if len(v) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mvexpr_walk.variables(e)]
    ida = dict(zip(largos, libres))
    f = e
    for v, c in ida.items():
        f = mvexpr_walk.substitute(f, v, expresiones_ast.Sym(c))
    try:
        N, D = _nd(f)
        if not D:
            return None
        if not N:
            return expresiones_ast.Num(Fraction(0))
        N, D = _cancela(N, D)
        if D[max(D, key=lambda m: (P.mono_degree(m), m))] < 0:
            N, D = P.scale(N, -1), P.scale(D, -1)
        num = P.to_expr(N)
        if len(D) == 1 and () in D:
            out = P.to_expr(P.scale(N, 1 / D[()]))
        else:
            out = expresiones_ast.Div(num, P.to_expr(D))
    except Exception:  # noqa: BLE001 - tamaño, atomos raros: se deja como estaba
        return None
    for v, c in ida.items():
        out = mvexpr_walk.substitute(out, c, expresiones_ast.Sym(v))
    return out


def _nd(e: expresiones_ast.Expr):
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    uno = {(): Fraction(1)}
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        n1, d1 = _nd(e.left)
        n2, d2 = _nd(e.right)
        if d1 == d2:
            return P.add(n1, n2, 1 if isinstance(e, expresiones_ast.Add) else -1), d1
        return (P.add(P.mul(n1, d2), P.mul(n2, d1), 1 if isinstance(e, expresiones_ast.Add) else -1),
                P.mul(d1, d2))
    if isinstance(e, expresiones_ast.Mul):
        n1, d1 = _nd(e.left)
        n2, d2 = _nd(e.right)
        return P.mul(n1, n2), P.mul(d1, d2)
    if isinstance(e, expresiones_ast.Div):
        n1, d1 = _nd(e.left)
        n2, d2 = _nd(e.right)
        return P.mul(n1, d2), P.mul(d1, n2)
    if isinstance(e, expresiones_ast.Neg):
        n, d = _nd(e.arg)
        return P.scale(n, -1), d
    if isinstance(e, expresiones_ast.Pow):
        k = mvexpr_valor_exacto.exact_integer(e.exponent)
        if k is not None and abs(k) <= 12:
            n, d = _nd(e.base)
            pn, pd = uno, uno
            for _ in range(abs(k)):
                pn, pd = P.mul(pn, n), P.mul(pd, d)
            return (pn, pd) if k >= 0 else (pd, pn)
    return P.as_poly(e), uno


def _sin_abs_pares(p):
    """|u|^(2k) = u^(2k) y (√u)^k = u^(k//2)·(√u)^(k mod 2) dentro de un polinomio
    sobre átomos."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    out = {}
    for m, c in p.items():
        term = {(): c}
        resto = []
        for v, k in m:
            texto = P.atom_text(v) if P.is_atom(v) else ""
            if P.es_llamada(texto, "sqrt") and k >= 2:
                u = P.as_poly(mvexpr_parser.parse(texto[5:-1]))
                for _ in range(k // 2):
                    term = P.mul(term, u)
                if k % 2:
                    resto.append((v, 1))
                continue
            if P.is_atom(v) and P.atom_text(v).startswith("abs(") and k >= 2:
                u = P.as_poly(mvexpr_parser.parse(P.atom_text(v)[4:-1]))
                for _ in range(k // 2):
                    term = P.mul(term, P.mul(u, u))
                if k % 2:
                    resto.append((v, 1))
            else:
                resto.append((v, k))
        term = P.mul(term, {tuple(sorted(resto)): Fraction(1)})
        out = P.add(out, term)
    return out


def _cancela(N, D):
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    N, D = _sin_abs_pares(N), _sin_abs_pares(D)

    # factor monomio común
    nombres = {v for m in list(N) + list(D) for v, _ in m}
    comun = []
    for v in sorted(nombres):
        k = min(P.mono_exp(m, v) for m in list(N) + list(D))
        if k > 0:
            comun.append((v, k))
    if comun:
        c = tuple(comun)
        N = {P.mono_div(m, c): x for m, x in N.items()}
        D = {P.mono_div(m, c): x for m, x in D.items()}
    # D divide a N
    q = _division_exacta(N, D)
    if q is not None:
        return q, {(): Fraction(1)}
    # N divide a D (resultado 1/q)
    q = _division_exacta(D, N)
    if q is not None:
        return {(): Fraction(1)}, q
    # coeficiente principal de D a 1
    lc = D[max(D)]
    return P.scale(N, 1 / lc), P.scale(D, 1 / lc)


def _division_exacta(N, D):
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if len(D) == 1 and () in D:
        return P.scale(N, 1 / D[()])
    nombres = sorted({v for m in list(N) + list(D) for v, _ in m})

    def clave(m):
        return tuple(P.mono_exp(m, v) for v in nombres)
    q = {}
    r = dict(N)
    ld = max(D, key=clave)
    pasos = 0
    while r:
        pasos += 1
        if pasos > 200:
            return None
        lr = max(r, key=clave)
        t = P.mono_div(lr, ld)
        if t is None:
            return None
        c = r[lr] / D[ld]
        q[t] = q.get(t, Fraction(0)) + c
        r = P.add(r, P.mul({t: c}, D), -1)
    return q


def _neg_de(e: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """u si e = −u (Neg, número negativo o producto con coeficiente negativo)."""
    if isinstance(e, expresiones_ast.Neg):
        return e.arg
    if isinstance(e, expresiones_ast.Num) and e.value < 0:
        return expresiones_ast.Num(-e.value)
    if isinstance(e, expresiones_ast.Mul):
        u = _neg_de(e.left)
        if u is not None:
            # (−1)·v es −v: se devuelve v (antes devolvía el 1 y «a + (−1)·√D» se
            # imprimía «a − 1», perdiendo la raíz; auditoría 2026-10-12)
            return e.right if mvexpr_valor_exacto.exact_value(u) == 1 and not mvexpr_walk.variables(u) else expresiones_ast.Mul(u, e.right)
    if isinstance(e, expresiones_ast.Div):
        u = _neg_de(e.left)
        if u is not None:
            return expresiones_ast.Div(u, e.right)
    return None


def _bonito(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """a + −b → a − b, a − −b → a + b, 1·u → u (solo presentación)."""
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        a, b = _bonito(e.left), _bonito(e.right)
        if isinstance(e, expresiones_ast.Mul):
            if mvexpr_valor_exacto.exact_value(a) == 1 and not mvexpr_walk.variables(a) and isinstance(a, expresiones_ast.Num):
                return b
            if mvexpr_valor_exacto.exact_value(b) == 1 and isinstance(b, expresiones_ast.Num):
                return a
            return expresiones_ast.Mul(a, b)
        if isinstance(e, expresiones_ast.Div):
            return expresiones_ast.Div(a, b)
        u = _neg_de(b)
        if u is not None:
            return expresiones_ast.Sub(a, u) if isinstance(e, expresiones_ast.Add) else expresiones_ast.Add(a, u)
        return type(e)(a, b)
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_bonito(e.arg))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _bonito(e.radicand))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_bonito(x) for x in e.args))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_bonito(e.base), e.exponent)
    return e


def _canon_profundo(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Forma normal también dentro de raíces y funciones (√(4 − x²) y √(−x² + 4)
    pasan a ser el mismo átomo)."""
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _forma_fija(_canon_profundo(e.radicand)))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_forma_fija(_canon_profundo(a)) for a in e.args))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_canon_profundo(e.left), _canon_profundo(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_canon_profundo(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_canon_profundo(e.base), _canon_profundo(e.exponent))
    return e


def _forma_fija(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Forma normal polinómica SIEMPRE (no la más corta): dos escrituras del mismo
    radicando dan el mismo texto y por tanto el mismo átomo."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    largos = sorted(v for v in mvexpr_walk.variables(e) if len(v) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mvexpr_walk.variables(e)]
    ida = dict(zip(largos, libres))
    f = e
    for v, c in ida.items():
        f = mvexpr_walk.substitute(f, v, expresiones_ast.Sym(c))
    try:
        g = _bonito(P.to_expr(P.as_poly(f)))
    except Exception:  # noqa: BLE001
        return e
    for v, c in ida.items():
        g = mvexpr_walk.substitute(g, c, expresiones_ast.Sym(v))
    return g


def _canon(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Forma normal polinómica sobre átomos (agrupa «a − −b», términos repetidos);
    se queda la más corta. Los nombres largos se protegen del re-parseo."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    largos = sorted(v for v in mvexpr_walk.variables(e) if len(v) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mvexpr_walk.variables(e)]
    ida = dict(zip(largos, libres))
    f = e
    for v, c in ida.items():
        f = mvexpr_walk.substitute(f, v, expresiones_ast.Sym(c))
    try:
        g = P.to_expr(P.as_poly(f))
    except Exception:  # noqa: BLE001
        return e
    for v, c in ida.items():
        g = mvexpr_walk.substitute(g, c, expresiones_ast.Sym(v))
    return g if len(mvexpr_presentacion.text(g)) <= 1.25 * len(mvexpr_presentacion.text(e)) else e


def _logexp(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """ln(e) = 1, ln(exp(u)) = u, exp(ln(u)) = u (u > 0 donde se usa), x − 0 = x."""
    if isinstance(e, expresiones_ast.Call) and e.name in ("csc", "sec", "cot") and len(e.args) == 1:
        u = _logexp(e.args[0])
        if e.name == "cot":
            return expresiones_ast.Div(expresiones_ast.Call("cos", (u,)), expresiones_ast.Call("sin", (u,)))
        return expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expresiones_ast.Call("sin" if e.name == "csc" else "cos", (u,)))
    if isinstance(e, expresiones_ast.Call) and e.name == "log" and len(e.args) == 2:
        b, a = _logexp(e.args[0]), _logexp(e.args[1])
        k = _log_racional(a, b)
        if k is not None:
            return leer(k)
        return expresiones_ast.Div(expresiones_ast.Call("ln", (a,)), expresiones_ast.Call("ln", (b,)))
    if isinstance(e, expresiones_ast.Div) and isinstance(e.left, expresiones_ast.Call) and isinstance(e.right, expresiones_ast.Call) \
            and e.left.name == "ln" and e.right.name == "ln":
        k = _log_racional(_logexp(e.left.args[0]), _logexp(e.right.args[0]))
        if k is not None:
            return leer(k)
    if isinstance(e, expresiones_ast.Call):
        args = tuple(_logexp(a) for a in e.args)
        if len(args) == 1 and isinstance(args[0], expresiones_ast.Call) and len(args[0].args) == 1:
            z = args[0].args[0]
            uno = expresiones_ast.Num(Fraction(1))
            dos = expresiones_ast.Num(Fraction(2))
            comp = {
                ("sin", "asin"): lambda: z, ("cos", "acos"): lambda: z, ("tan", "atan"): lambda: z,
                ("cos", "asin"): lambda: expresiones_ast.Root(2, expresiones_ast.Sub(uno, expresiones_ast.Pow(z, dos))),
                ("sin", "acos"): lambda: expresiones_ast.Root(2, expresiones_ast.Sub(uno, expresiones_ast.Pow(z, dos))),
                ("tan", "asin"): lambda: expresiones_ast.Div(z, expresiones_ast.Root(2, expresiones_ast.Sub(uno, expresiones_ast.Pow(z, dos)))),
                ("sin", "atan"): lambda: expresiones_ast.Div(z, expresiones_ast.Root(2, expresiones_ast.Add(uno, expresiones_ast.Pow(z, dos)))),
                ("cos", "atan"): lambda: expresiones_ast.Div(uno, expresiones_ast.Root(2, expresiones_ast.Add(uno, expresiones_ast.Pow(z, dos)))),
                ("sec", "atan"): lambda: expresiones_ast.Root(2, expresiones_ast.Add(uno, expresiones_ast.Pow(z, dos))),
                ("sinh", "asinh"): lambda: z, ("cosh", "acosh"): lambda: z,
                ("cosh", "asinh"): lambda: expresiones_ast.Root(2, expresiones_ast.Add(uno, expresiones_ast.Pow(z, dos))),
                ("exp", "ln"): lambda: z,
            }.get((e.name, args[0].name))
            if comp is not None:
                return _logexp(comp())
        if e.name in ("asin", "acos", "atan") and not mvexpr_walk.variables(args[0]) and len(args) == 1:
            k = _angulo_notable(e.name, args[0])
            if k is not None:
                return k
        if e.name == "exp" and isinstance(args[0], expresiones_ast.Call) and args[0].name in ("W", "Wm1"):
            u = args[0].args[0]                       # W·e^W = u ⇒ e^W = u/W
            return expresiones_ast.Div(u, args[0])
        if e.name == "abs" and isinstance(args[0], expresiones_ast.Call) and args[0].name == "exp":
            return args[0]                                  # eᵘ > 0
        if e.name == "abs" and isinstance(args[0], expresiones_ast.Root) and args[0].degree % 2 == 0:
            return args[0]                                  # raíz par ≥ 0
        if e.name in ("erf", "erfi", "Si", "FresnelS", "FresnelC", "W", "sin", "tan", "asin",
                      "atan", "sinh", "tanh") and mvexpr_valor_exacto.exact_value(args[0]) == 0 \
                and not mvexpr_walk.variables(args[0]):
            return expresiones_ast.Num(Fraction(0))
        if e.name == "ln" and args[0] == expresiones_ast.Const("e"):
            return expresiones_ast.Num(Fraction(1))
        if e.name == "ln" and isinstance(args[0], expresiones_ast.Call) and args[0].name == "exp":
            return args[0].args[0]
        if e.name == "exp" and isinstance(args[0], expresiones_ast.Call) and args[0].name == "ln":
            return args[0].args[0]
        if e.name == "exp":
            a0 = args[0]
            neg = isinstance(a0, expresiones_ast.Neg)
            a1 = a0.arg if neg else a0
            if isinstance(a1, expresiones_ast.Mul) and isinstance(a1.right, expresiones_ast.Call) and a1.right.name == "ln" \
                    and mvexpr_valor_exacto.exact_value(a1.left) is not None and not mvexpr_walk.variables(a1.left):
                k = Fraction(mvexpr_valor_exacto.exact_value(a1.left)) * (-1 if neg else 1)
                return expresiones_ast.Pow(a1.right.args[0], leer(k))
            if neg and isinstance(a1, expresiones_ast.Call) and a1.name == "ln":
                return expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), a1.args[0])
        return expresiones_ast.Call(e.name, args)
    if isinstance(e, expresiones_ast.Sub) and mvexpr_valor_exacto.exact_value(e.right) == 0:
        return _logexp(e.left)
    if isinstance(e, expresiones_ast.Div) and mvexpr_valor_exacto.exact_value(e.right) == 1:
        return _logexp(e.left)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_logexp(e.left), _logexp(e.right))
    if isinstance(e, expresiones_ast.Pow):
        if e.base == expresiones_ast.Const("e"):
            return _logexp(expresiones_ast.Call("exp", (e.exponent,)))
        if mvexpr_valor_exacto.exact_value(e.exponent) == 1 and not mvexpr_walk.variables(e.exponent):
            return _logexp(e.base)                       # u¹ = u
        return expresiones_ast.Pow(_logexp(e.base), _logexp(e.exponent))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_logexp(e.arg))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _logexp(e.radicand))
    return e


def _pitagoras(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Forma polinómica con cos²(u) = 1 − sen²(u), también dentro de las funciones.
    Solo se aplica si de verdad acorta (si no, se deja como estaba)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if isinstance(e, expresiones_ast.Call):
        e = expresiones_ast.Call(e.name, tuple(_pitagoras(a) for a in e.args))
    elif isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        e = type(e)(_pitagoras(e.left), _pitagoras(e.right))
    elif isinstance(e, expresiones_ast.Neg):
        e = expresiones_ast.Neg(_pitagoras(e.arg))
    elif isinstance(e, expresiones_ast.Pow):
        e = expresiones_ast.Pow(_pitagoras(e.base), e.exponent)
    elif isinstance(e, expresiones_ast.Root):
        e = expresiones_ast.Root(e.degree, _pitagoras(e.radicand))
    if type(e) is expresiones_ast.Call and e.name in ("sin", "cos"):
        return e
    if not any(type(n) is expresiones_ast.Call and n.name in ("sin", "cos") for n in _nodos(e)):
        return e
    largos = sorted(v for v in mvexpr_walk.variables(e) if len(v) > 1)
    if largos:
        libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mvexpr_walk.variables(e)]
        ida = dict(zip(largos, libres))
        f = e
        for v, c in ida.items():
            f = mvexpr_walk.substitute(f, v, expresiones_ast.Sym(c))
        g = _pitagoras(f)
        for v, c in ida.items():
            g = mvexpr_walk.substitute(g, c, expresiones_ast.Sym(v))
        return g if g is not f else e
    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001
        return e
    cambio = True
    while cambio:
        cambio = False
        for m, c in list(p.items()):
            for v, k in m:
                if P.is_atom(v) and P.es_llamada(v, "cos") and k >= 2:
                    seno = "@sin(" + P.atom_text(v)[4:]
                    resto = P.mono_div(m, ((v, 2),))
                    p = P.add(p, {m: c}, -1)
                    p = P.add(p, P.mul({resto: c}, P.add({(): Fraction(1)},
                                                         {((seno, 2),): Fraction(1)}, -1)))
                    cambio = True
                    break
            if cambio:
                break
    nuevo = P.to_expr(p)
    return nuevo if len(mvexpr_presentacion.text(nuevo)) < len(mvexpr_presentacion.text(e)) else e


def _nodos(e: expresiones_ast.Expr):
    yield e
    t = type(e)
    if t is expresiones_ast.Num or t is expresiones_ast.Sym or t is expresiones_ast.Const:
        return
    if t is expresiones_ast.Add or t is expresiones_ast.Sub or t is expresiones_ast.Mul or t is expresiones_ast.Div:
        yield from _nodos(e.left)
        yield from _nodos(e.right)
    elif t is expresiones_ast.Neg:
        yield from _nodos(e.arg)
    elif t is expresiones_ast.Pow:
        yield from _nodos(e.base)
        yield from _nodos(e.exponent)
    elif t is expresiones_ast.Call:
        for a in e.args:
            yield from _nodos(a)
    elif t is expresiones_ast.Root:
        yield from _nodos(e.radicand)
    else:
        for campo in ("left", "right", "arg", "base", "exponent", "radicand"):
            h = getattr(e, campo, None)
            if isinstance(h, expresiones_ast.Expr):
                yield from _nodos(h)
        for a in getattr(e, "args", ()) or ():
            if isinstance(a, expresiones_ast.Expr):
                yield from _nodos(a)


# ---------------------------------------------------------------------------


_ATOMICOS_MI = (expresiones_ast.Num, expresiones_ast.Sym, expresiones_ast.Const)


@lru_cache(maxsize=4096)
def _limpio_puro(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import trig as T

    e = _pitagoras(_logexp(e))
    txt_e = mvexpr_presentacion.text(e)
    if len(txt_e) <= 260:
        # la simplificación trigonométrica general explora muchas reescrituras: en
        # expresiones grandes (pasos intermedios) se omite; la forma normal de abajo
        # sigue siendo exacta
        try:
            e = LM._limpio(T.simplify(e))
        except Exception:  # noqa: BLE001 - se queda sin simplificar, sigue siendo exacta
            pass
    e = _canon(_canon_profundo(_raiz_cte(_logexp(e))))
    txt_e = mvexpr_presentacion.text(e)
    e2 = _canon(_raiz_cte(e))          # (√u)⁴ aparece a menudo solo tras la forma normal
    txt_e2 = mvexpr_presentacion.text(e2)
    if txt_e2 != txt_e:
        e, txt_e = e2, txt_e2
    cand1 = _racional(e)
    if cand1 is not None:
        txt_c1 = mvexpr_presentacion.text(cand1)
        if len(txt_c1) <= len(txt_e):
            e, txt_e = cand1, txt_c1
    ad = _angulo_doble(e)
    if ad != e:
        cand2 = _racional(ad)
        if cand2 is not None and len(mvexpr_presentacion.text(cand2)) <= len(txt_e):
            e = cand2
    return _bonito(e)


def _limpio(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    if type(e) in _ATOMICOS_MI:
        return e
    return _limpio_puro(e)
