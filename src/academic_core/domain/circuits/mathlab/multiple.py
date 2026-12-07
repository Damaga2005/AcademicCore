# SPDX-License-Identifier: MIT
"""ML-6: integración múltiple exacta con segundo camino numérico.

- ``iterada``: ∫…∫ f con límites que dependen de las variables exteriores
  (Fubini), de dentro hacia fuera: primitiva exacta en la variable interior
  (motor E0.1, o la sustitución trigonométrica de ML-2), comprobada derivando, y
  Barrow con límites simbólicos. Segundo camino independiente: cuadratura de
  Gauss-Legendre anidada sobre la misma región.
- ``coordenadas``: polares (r, t), cilíndricas (r, t, z) y esféricas
  (rho, phi, theta) con su jacobiano |J| = r, r, rho²·sen(phi) declarado y con
  la validez del cambio (inyectivo salvo en un conjunto de medida nula).
- ``cambio_orden``: región de tipo I {a ≤ x ≤ b, g₁(x) ≤ y ≤ g₂(x)} reescrita
  como unión de franjas de tipo II, con las inversas de g₁ y g₂; las dos
  integrales iteradas se calculan y tienen que coincidir.
- ``masa`` y ``centro_masas`` como integrales de la densidad.

Si alguna primitiva no sale exacta el resultado es numérico y se dice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

NOMBRES = frozenset({"rho", "phi", "theta"})
GL_PUNTOS = 24
MAX_DIM = 3



def _tex_barrow(F, v: str, lo, hi, arriba, abajo, exacto) -> str:
    """``[F]_{v=lo}^{v=hi} = (F(hi)) − (F(lo)) = valor`` (todo o nada)."""
    t = [LX.latex_o_vacio(x) for x in (F, lo, hi, arriba, abajo, exacto)]
    if not all(t):
        return ""
    var = LX.latex_o_vacio(mx.Sym(v))
    return LX.une(rf"\left[{t[0]}\right]_{{{var}={t[1]}}}^{{{var}={t[2]}}}",
                  rf"\left({t[3]}\right) - \left({t[4]}\right)", t[5])


def _tex_trozos(trozos) -> str:
    """``[a, b]: g;  [b, c]: h`` de la partición por el valor absoluto (todo o nada)."""
    partes = []
    for g, a_, b_ in trozos:
        t = [LX.latex_o_vacio(x) for x in (a_, b_, g)]
        if not all(t):
            return ""
        partes.append(rf"\left[{t[0]}, {t[1]}\right]:\ {t[2]}")
    return r";\quad ".join(partes)

def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def leer(texto) -> mx.Expr:
    if isinstance(texto, mx.Expr):
        return texto
    if isinstance(texto, (int, Fraction)):
        return mx.Num(Fraction(texto)) if texto >= 0 else mx.Neg(mx.Num(-Fraction(texto)))
    return mx.parse(str(texto), nombres=NOMBRES)


def _limpio(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import limite as LM
    from academic_core.domain.circuits.mathlab import trig as T

    e = _pitagoras(_logexp(e))
    if len(mx.text(e)) <= 260:
        # la simplificación trigonométrica general explora muchas reescrituras: en
        # expresiones grandes (pasos intermedios) se omite; la forma normal de abajo
        # sigue siendo exacta
        try:
            e = LM._limpio(T.simplify(e))
        except Exception:  # noqa: BLE001 - se queda sin simplificar, sigue siendo exacta
            pass
    e = _canon(_canon_profundo(_raiz_cte(_logexp(e))))
    e2 = _canon(_raiz_cte(e))          # (√u)⁴ aparece a menudo solo tras la forma normal
    if mx.text(e2) != mx.text(e):
        e = e2
    for cand in (_racional(e), _racional(_angulo_doble(e))):
        if cand is not None and len(mx.text(cand)) <= len(mx.text(e)):
            e = cand
    return _bonito(e)


def _angulo_notable(nombre: str, a: mx.Expr) -> mx.Expr | None:
    """arcsen/arccos/arctan de un valor notable = q·π (q con denominador ≤ 12),
    aceptado solo si la función directa de q·π devuelve exactamente a."""
    from academic_core.domain.circuits.mathlab import trig as T

    v = mx.valor_real(a, {})
    if v is None:
        return None
    try:
        ang = {"asin": math.asin, "acos": math.acos, "atan": math.atan}[nombre](float(v))
    except ValueError:
        return None
    q = Fraction(ang / math.pi).limit_denominator(12)
    if abs(float(q) * math.pi - ang) > 1e-12:
        return None
    cand = mx.Mul(leer(q), mx.Const("pi")) if q != 0 else mx.Num(Fraction(0))
    directa = {"asin": "sin", "acos": "cos", "atan": "tan"}[nombre]
    try:
        dif = T.simplify(mx.Sub(mx.Call(directa, (cand,)), a))
    except Exception:  # noqa: BLE001
        return None
    if mx.exact_value(dif) == 0 and not mx.variables(dif):
        return cand
    try:
        from academic_core.domain.circuits.mathlab import verify as V

        if V.check_equivalence(T.simplify(mx.Call(directa, (cand,))), T.simplify(a))[0]:
            return cand
    except Exception:  # noqa: BLE001
        pass
    return None


def _log_racional(a: mx.Expr, b: mx.Expr) -> Fraction | None:
    """log_b(a) racional exacto cuando a y b son racionales positivos con a = b^k:
    a^den = b^num en enteros (sin coma flotante)."""
    av, bv = mx.exact_value(a), mx.exact_value(b)
    if av is None or bv is None or mx.variables(a) or mx.variables(b):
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


def _raiz_cte(e: mx.Expr) -> mx.Expr:
    """√(c·u) con c cuadrado perfecto racional → √c·√u (√(4y) = 2√y)."""
    if isinstance(e, mx.Root) and e.degree % 2 == 1:
        q = mx.exact_value(e.radicand)
        if q is not None and q < 0:          # ∛(−2) = −∛2
            return mx.Neg(mx.Root(e.degree, leer(-Fraction(q))))
    if isinstance(e, mx.Root) and e.degree == 2:
        r = _raiz_cte(e.radicand)
        # contenido cuadrado de un polinomio: √(16 − 4y) = 2·√(4 − y)
        try:
            from academic_core.domain.circuits.mathlab import poly as P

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
                    return mx.Mul(leer(k), mx.Root(2, _bonito(P.to_expr(P.scale(p, 1 / (k * k))))))
        except Exception:  # noqa: BLE001
            pass
        if isinstance(r, mx.Mul):
            c = mx.exact_value(r.left)
            if c is not None and c > 0 and not mx.variables(r.left):
                c = Fraction(c)
                rn, rd = math.isqrt(c.numerator), math.isqrt(c.denominator)
                if rn * rn == c.numerator and rd * rd == c.denominator:
                    return mx.Mul(leer(Fraction(rn, rd)), mx.Root(2, r.right))
        return mx.Root(2, r)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_raiz_cte(e.left), _raiz_cte(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_raiz_cte(e.arg))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_raiz_cte(a) for a in e.args))
    if isinstance(e, mx.Pow):
        k = mx.exact_integer(e.exponent)
        if isinstance(e.base, mx.Root) and k is not None and k >= e.base.degree:
            q, resto = divmod(k, e.base.degree)
            r = _raiz_cte(e.base.radicand)
            entero = r if q == 1 else mx.Pow(r, mx.Num(Fraction(q)))
            if resto == 0:
                return entero
            raiz = mx.Root(e.base.degree, r)
            return mx.Mul(entero, raiz if resto == 1 else mx.Pow(raiz, mx.Num(Fraction(resto))))
        return mx.Pow(_raiz_cte(e.base), e.exponent)
    return e


def _angulo_doble(e: mx.Expr) -> mx.Expr:
    """sen(2u) = 2·sen u·cos u y cos(2u) = 1 − 2·sen²u (para que se cancelen con
    los factores sen u, cos u de un denominador)."""
    if isinstance(e, mx.Call) and e.name in ("sin", "cos") and len(e.args) == 1:
        a = e.args[0]
        if isinstance(a, mx.Mul) and mx.exact_value(a.left) == 2 and not mx.variables(a.left):
            u = _angulo_doble(a.right)
            if e.name == "sin":
                return mx.Mul(mx.Num(Fraction(2)), mx.Mul(mx.Call("sin", (u,)),
                                                          mx.Call("cos", (u,))))
            return mx.Sub(mx.Num(Fraction(1)), mx.Mul(mx.Num(Fraction(2)),
                                                      mx.Pow(mx.Call("sin", (u,)), mx.Num(2))))
        return mx.Call(e.name, (_angulo_doble(a),))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_angulo_doble(e.left), _angulo_doble(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_angulo_doble(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_angulo_doble(e.base), e.exponent)
    return e


def _racional(e: mx.Expr) -> mx.Expr | None:
    """e como N/D (polinomios sobre átomos: sen θ, eˣ… cuentan como variables) con el
    factor monomio común cancelado y, si D divide a N, el cociente exacto. None si no
    se puede (forma demasiado grande o algo no racional)."""
    from academic_core.domain.circuits.mathlab import poly as P

    largos = sorted(v for v in mx.variables(e) if len(v) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mx.variables(e)]
    ida = dict(zip(largos, libres))
    f = e
    for v, c in ida.items():
        f = mx.substitute(f, v, mx.Sym(c))
    try:
        N, D = _nd(f)
        if not D:
            return None
        if not N:
            return mx.Num(Fraction(0))
        N, D = _cancela(N, D)
        if D[max(D, key=lambda m: (P.mono_degree(m), m))] < 0:
            N, D = P.scale(N, -1), P.scale(D, -1)
        num = P.to_expr(N)
        if len(D) == 1 and () in D:
            out = P.to_expr(P.scale(N, 1 / D[()]))
        else:
            out = mx.Div(num, P.to_expr(D))
    except Exception:  # noqa: BLE001 - tamaño, atomos raros: se deja como estaba
        return None
    for v, c in ida.items():
        out = mx.substitute(out, c, mx.Sym(v))
    return out


def _nd(e: mx.Expr):
    from academic_core.domain.circuits.mathlab import poly as P

    uno = {(): Fraction(1)}
    if isinstance(e, (mx.Add, mx.Sub)):
        n1, d1 = _nd(e.left)
        n2, d2 = _nd(e.right)
        if d1 == d2:
            return P.add(n1, n2, 1 if isinstance(e, mx.Add) else -1), d1
        return (P.add(P.mul(n1, d2), P.mul(n2, d1), 1 if isinstance(e, mx.Add) else -1),
                P.mul(d1, d2))
    if isinstance(e, mx.Mul):
        n1, d1 = _nd(e.left)
        n2, d2 = _nd(e.right)
        return P.mul(n1, n2), P.mul(d1, d2)
    if isinstance(e, mx.Div):
        n1, d1 = _nd(e.left)
        n2, d2 = _nd(e.right)
        return P.mul(n1, d2), P.mul(d1, n2)
    if isinstance(e, mx.Neg):
        n, d = _nd(e.arg)
        return P.scale(n, -1), d
    if isinstance(e, mx.Pow):
        k = mx.exact_integer(e.exponent)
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
    from academic_core.domain.circuits.mathlab import poly as P

    out = {}
    for m, c in p.items():
        term = {(): c}
        resto = []
        for v, k in m:
            texto = P.atom_text(v) if P.is_atom(v) else ""
            if P.es_llamada(texto, "sqrt") and k >= 2:
                u = P.as_poly(mx.parse(texto[5:-1]))
                for _ in range(k // 2):
                    term = P.mul(term, u)
                if k % 2:
                    resto.append((v, 1))
                continue
            if P.is_atom(v) and P.atom_text(v).startswith("abs(") and k >= 2:
                u = P.as_poly(mx.parse(P.atom_text(v)[4:-1]))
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
    from academic_core.domain.circuits.mathlab import poly as P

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
    from academic_core.domain.circuits.mathlab import poly as P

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


def _neg_de(e: mx.Expr) -> mx.Expr | None:
    """u si e = −u (Neg, número negativo o producto con coeficiente negativo)."""
    if isinstance(e, mx.Neg):
        return e.arg
    if isinstance(e, mx.Num) and e.value < 0:
        return mx.Num(-e.value)
    if isinstance(e, mx.Mul):
        u = _neg_de(e.left)
        if u is not None:
            # (−1)·v es −v: se devuelve v (antes devolvía el 1 y «a + (−1)·√D» se
            # imprimía «a − 1», perdiendo la raíz; auditoría 2026-10-12)
            return e.right if mx.exact_value(u) == 1 and not mx.variables(u) else mx.Mul(u, e.right)
    if isinstance(e, mx.Div):
        u = _neg_de(e.left)
        if u is not None:
            return mx.Div(u, e.right)
    return None


def _bonito(e: mx.Expr) -> mx.Expr:
    """a + −b → a − b, a − −b → a + b, 1·u → u (solo presentación)."""
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        a, b = _bonito(e.left), _bonito(e.right)
        if isinstance(e, mx.Mul):
            if mx.exact_value(a) == 1 and not mx.variables(a) and isinstance(a, mx.Num):
                return b
            if mx.exact_value(b) == 1 and isinstance(b, mx.Num):
                return a
            return mx.Mul(a, b)
        if isinstance(e, mx.Div):
            return mx.Div(a, b)
        u = _neg_de(b)
        if u is not None:
            return mx.Sub(a, u) if isinstance(e, mx.Add) else mx.Add(a, u)
        return type(e)(a, b)
    if isinstance(e, mx.Neg):
        return mx.Neg(_bonito(e.arg))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _bonito(e.radicand))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_bonito(x) for x in e.args))
    if isinstance(e, mx.Pow):
        return mx.Pow(_bonito(e.base), e.exponent)
    return e


def _canon_profundo(e: mx.Expr) -> mx.Expr:
    """Forma normal también dentro de raíces y funciones (√(4 − x²) y √(−x² + 4)
    pasan a ser el mismo átomo)."""
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _forma_fija(_canon_profundo(e.radicand)))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_forma_fija(_canon_profundo(a)) for a in e.args))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_canon_profundo(e.left), _canon_profundo(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_canon_profundo(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_canon_profundo(e.base), _canon_profundo(e.exponent))
    return e


def _forma_fija(e: mx.Expr) -> mx.Expr:
    """Forma normal polinómica SIEMPRE (no la más corta): dos escrituras del mismo
    radicando dan el mismo texto y por tanto el mismo átomo."""
    from academic_core.domain.circuits.mathlab import poly as P

    largos = sorted(v for v in mx.variables(e) if len(v) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mx.variables(e)]
    ida = dict(zip(largos, libres))
    f = e
    for v, c in ida.items():
        f = mx.substitute(f, v, mx.Sym(c))
    try:
        g = _bonito(P.to_expr(P.as_poly(f)))
    except Exception:  # noqa: BLE001
        return e
    for v, c in ida.items():
        g = mx.substitute(g, c, mx.Sym(v))
    return g


def _canon(e: mx.Expr) -> mx.Expr:
    """Forma normal polinómica sobre átomos (agrupa «a − −b», términos repetidos);
    se queda la más corta. Los nombres largos se protegen del re-parseo."""
    from academic_core.domain.circuits.mathlab import poly as P

    largos = sorted(v for v in mx.variables(e) if len(v) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mx.variables(e)]
    ida = dict(zip(largos, libres))
    f = e
    for v, c in ida.items():
        f = mx.substitute(f, v, mx.Sym(c))
    try:
        g = P.to_expr(P.as_poly(f))
    except Exception:  # noqa: BLE001
        return e
    for v, c in ida.items():
        g = mx.substitute(g, c, mx.Sym(v))
    return g if len(mx.text(g)) <= 1.25 * len(mx.text(e)) else e


def _logexp(e: mx.Expr) -> mx.Expr:
    """ln(e) = 1, ln(exp(u)) = u, exp(ln(u)) = u (u > 0 donde se usa), x − 0 = x."""
    if isinstance(e, mx.Call) and e.name in ("csc", "sec", "cot") and len(e.args) == 1:
        u = _logexp(e.args[0])
        if e.name == "cot":
            return mx.Div(mx.Call("cos", (u,)), mx.Call("sin", (u,)))
        return mx.Div(mx.Num(Fraction(1)), mx.Call("sin" if e.name == "csc" else "cos", (u,)))
    if isinstance(e, mx.Call) and e.name == "log" and len(e.args) == 2:
        b, a = _logexp(e.args[0]), _logexp(e.args[1])
        k = _log_racional(a, b)
        if k is not None:
            return leer(k)
        return mx.Div(mx.Call("ln", (a,)), mx.Call("ln", (b,)))
    if isinstance(e, mx.Div) and isinstance(e.left, mx.Call) and isinstance(e.right, mx.Call) \
            and e.left.name == "ln" and e.right.name == "ln":
        k = _log_racional(_logexp(e.left.args[0]), _logexp(e.right.args[0]))
        if k is not None:
            return leer(k)
    if isinstance(e, mx.Call):
        args = tuple(_logexp(a) for a in e.args)
        if len(args) == 1 and isinstance(args[0], mx.Call) and len(args[0].args) == 1:
            z = args[0].args[0]
            uno = mx.Num(Fraction(1))
            dos = mx.Num(Fraction(2))
            comp = {
                ("sin", "asin"): lambda: z, ("cos", "acos"): lambda: z, ("tan", "atan"): lambda: z,
                ("cos", "asin"): lambda: mx.Root(2, mx.Sub(uno, mx.Pow(z, dos))),
                ("sin", "acos"): lambda: mx.Root(2, mx.Sub(uno, mx.Pow(z, dos))),
                ("tan", "asin"): lambda: mx.Div(z, mx.Root(2, mx.Sub(uno, mx.Pow(z, dos)))),
                ("sin", "atan"): lambda: mx.Div(z, mx.Root(2, mx.Add(uno, mx.Pow(z, dos)))),
                ("cos", "atan"): lambda: mx.Div(uno, mx.Root(2, mx.Add(uno, mx.Pow(z, dos)))),
                ("sec", "atan"): lambda: mx.Root(2, mx.Add(uno, mx.Pow(z, dos))),
                ("sinh", "asinh"): lambda: z, ("cosh", "acosh"): lambda: z,
                ("cosh", "asinh"): lambda: mx.Root(2, mx.Add(uno, mx.Pow(z, dos))),
                ("exp", "ln"): lambda: z,
            }.get((e.name, args[0].name))
            if comp is not None:
                return _logexp(comp())
        if e.name in ("asin", "acos", "atan") and not mx.variables(args[0]) and len(args) == 1:
            k = _angulo_notable(e.name, args[0])
            if k is not None:
                return k
        if e.name == "exp" and isinstance(args[0], mx.Call) and args[0].name in ("W", "Wm1"):
            u = args[0].args[0]                       # W·e^W = u ⇒ e^W = u/W
            return mx.Div(u, args[0])
        if e.name == "abs" and isinstance(args[0], mx.Call) and args[0].name == "exp":
            return args[0]                                  # eᵘ > 0
        if e.name == "abs" and isinstance(args[0], mx.Root) and args[0].degree % 2 == 0:
            return args[0]                                  # raíz par ≥ 0
        if e.name in ("erf", "erfi", "Si", "FresnelS", "FresnelC", "W", "sin", "tan", "asin",
                      "atan", "sinh", "tanh") and mx.exact_value(args[0]) == 0 \
                and not mx.variables(args[0]):
            return mx.Num(Fraction(0))
        if e.name == "ln" and args[0] == mx.Const("e"):
            return mx.Num(Fraction(1))
        if e.name == "ln" and isinstance(args[0], mx.Call) and args[0].name == "exp":
            return args[0].args[0]
        if e.name == "exp" and isinstance(args[0], mx.Call) and args[0].name == "ln":
            return args[0].args[0]
        if e.name == "exp":
            a0 = args[0]
            neg = isinstance(a0, mx.Neg)
            a1 = a0.arg if neg else a0
            if isinstance(a1, mx.Mul) and isinstance(a1.right, mx.Call) and a1.right.name == "ln" \
                    and mx.exact_value(a1.left) is not None and not mx.variables(a1.left):
                k = Fraction(mx.exact_value(a1.left)) * (-1 if neg else 1)
                return mx.Pow(a1.right.args[0], leer(k))
            if neg and isinstance(a1, mx.Call) and a1.name == "ln":
                return mx.Div(mx.Num(Fraction(1)), a1.args[0])
        return mx.Call(e.name, args)
    if isinstance(e, mx.Sub) and mx.exact_value(e.right) == 0:
        return _logexp(e.left)
    if isinstance(e, mx.Div) and mx.exact_value(e.right) == 1:
        return _logexp(e.left)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_logexp(e.left), _logexp(e.right))
    if isinstance(e, mx.Pow):
        if e.base == mx.Const("e"):
            return _logexp(mx.Call("exp", (e.exponent,)))
        if mx.exact_value(e.exponent) == 1 and not mx.variables(e.exponent):
            return _logexp(e.base)                       # u¹ = u
        return mx.Pow(_logexp(e.base), _logexp(e.exponent))
    if isinstance(e, mx.Neg):
        return mx.Neg(_logexp(e.arg))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _logexp(e.radicand))
    return e


def _pitagoras(e: mx.Expr) -> mx.Expr:
    """Forma polinómica con cos²(u) = 1 − sen²(u), también dentro de las funciones.
    Solo se aplica si de verdad acorta (si no, se deja como estaba)."""
    from academic_core.domain.circuits.mathlab import poly as P

    if isinstance(e, mx.Call):
        e = mx.Call(e.name, tuple(_pitagoras(a) for a in e.args))
    elif isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        e = type(e)(_pitagoras(e.left), _pitagoras(e.right))
    elif isinstance(e, mx.Neg):
        e = mx.Neg(_pitagoras(e.arg))
    elif isinstance(e, mx.Pow):
        e = mx.Pow(_pitagoras(e.base), e.exponent)
    elif isinstance(e, mx.Root):
        e = mx.Root(e.degree, _pitagoras(e.radicand))
    if not any(isinstance(n, mx.Call) and n.name in ("sin", "cos") for n in _nodos(e)):
        return e
    largos = sorted(v for v in mx.variables(e) if len(v) > 1)
    if largos:
        libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mx.variables(e)]
        ida = dict(zip(largos, libres))
        f = e
        for v, c in ida.items():
            f = mx.substitute(f, v, mx.Sym(c))
        g = _pitagoras(f)
        for v, c in ida.items():
            g = mx.substitute(g, c, mx.Sym(v))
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
    return nuevo if len(mx.text(nuevo)) < len(mx.text(e)) else e


def _nodos(e: mx.Expr):
    yield e
    for campo in ("left", "right", "arg", "base", "exponent", "radicand"):
        h = getattr(e, campo, None)
        if isinstance(h, mx.Expr):
            yield from _nodos(h)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, mx.Expr):
            yield from _nodos(a)


# ---------------------------------------------------------------------------
# primitiva en una variable (las demás son constantes)
# ---------------------------------------------------------------------------


def primitiva(f: mx.Expr, var: str, trace: Trace) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import primitivas as PR

    F = _e01(f, var)
    if F is None:
        # sumas: término a término sobre la forma expandida
        from academic_core.domain.circuits.mathlab import poly as P

        try:
            p = P.as_poly(f)
        except Exception:  # noqa: BLE001
            p = {}
        if len(p) > 1:
            partes = []
            for m, c in p.items():
                Fi = _e01(P.to_expr({m: c}), var)
                if Fi is None:
                    partes = None
                    break
                partes.append(Fi)
            if partes:
                F = partes[0]
                for Fi in partes[1:]:
                    F = mx.Add(F, Fi)
    if F is None:
        lin = _linealiza_trig(f)
        for _ in range(3):                       # cos²(2x) aparece en la segunda vuelta
            if lin is f:
                break
            F = _por_terminos(lin, var)
            if F is not None:
                break
            otra = _linealiza_trig(_canon(lin))
            if mx.text(otra) == mx.text(lin):
                break
            lin = otra
        if F is not None:
            trace.regla("multiple.linealiza", f"{mx.text(f)} = {mx.text(_limpio(lin))}",
                        why="potencias de sen y cos (y senh, cosh) a ángulo doble: "
                            "sen²u = (1 − cos 2u)/2, cos²u = (1 + cos 2u)/2, "
                            "sen u·cos u = sen 2u/2")
    if F is None:
        try:
            F = PR.sustitucion_trigonometrica(f, var, Trace())
        except Exception:  # noqa: BLE001
            F = None
    if F is None:
        raise _no(f"sin primitiva exacta de {mx.text(f)} en d{var}")
    try:
        bien = _deriva_bien(DM.differentiate(F, var), f, var)
    except Exception:  # noqa: BLE001 - el derivador no acepta algún nodo: diferencias
        bien = _deriva_bien_numerica(F, f, var)
    if not bien:
        raise _no(f"la primitiva de {mx.text(f)} en d{var} no se verifica derivando")
    F = _limpio(F)
    trace.regla("multiple.primitiva", f"∫ {mx.text(f)} d{var} = {mx.text(F)}",
                why="las demás variables son constantes en esta integración (Fubini)",
                latex=LX.integral_igual(f, var, F))
    return F


def _linealiza_trig(e: mx.Expr) -> mx.Expr:
    """Reescribe sen²u, cos²u y sen u·cos u (también dentro de potencias pares
    mayores) con el ángulo doble; devuelve el mismo objeto si no hay nada que hacer."""
    def dos(u):
        return mx.Mul(mx.Num(Fraction(2)), u)

    def lin(n):
        if isinstance(n, mx.Pow) and isinstance(n.base, mx.Call) and \
                n.base.name in ("sinh", "cosh"):
            k = mx.exact_integer(n.exponent)
            if k is not None and k >= 2:
                u = n.base.args[0]
                ch2 = mx.Call("cosh", (dos(u),))
                cuadrado = mx.Div(mx.Sub(ch2, mx.Num(Fraction(1))) if n.base.name == "sinh"
                                  else mx.Add(ch2, mx.Num(Fraction(1))), mx.Num(Fraction(2)))
                resto = (mx.Num(Fraction(1)) if k == 2 else
                         lin(mx.Pow(n.base, mx.Num(Fraction(k - 2)))))
                return mx.Mul(cuadrado, resto)
        if isinstance(n, mx.Pow) and isinstance(n.base, mx.Call) and n.base.name in ("sin", "cos"):
            k = mx.exact_integer(n.exponent)
            if k is not None and k >= 2:
                u = n.base.args[0]
                signo = mx.Sub if n.base.name == "sin" else mx.Add
                cuadrado = mx.Div(signo(mx.Num(Fraction(1)), mx.Call("cos", (dos(u),))),
                                  mx.Num(Fraction(2)))
                resto = (mx.Num(Fraction(1)) if k == 2 else
                         lin(mx.Pow(n.base, mx.Num(Fraction(k - 2)))))
                return mx.Mul(cuadrado, resto)
        if isinstance(n, mx.Mul):
            a, b = n.left, n.right
            if (isinstance(a, mx.Call) and isinstance(b, mx.Call) and {a.name, b.name} ==
                    {"sin", "cos"} and a.args == b.args):
                return mx.Div(mx.Call("sin", (dos(a.args[0]),)), mx.Num(Fraction(2)))
            if (isinstance(a, mx.Call) and isinstance(b, mx.Call) and {a.name, b.name} ==
                    {"sinh", "cosh"} and a.args == b.args):
                return mx.Div(mx.Call("sinh", (dos(a.args[0]),)), mx.Num(Fraction(2)))
            return mx.Mul(lin(a), lin(b))
        if isinstance(n, (mx.Add, mx.Sub, mx.Div)):
            return type(n)(lin(n.left), lin(n.right))
        if isinstance(n, mx.Neg):
            return mx.Neg(lin(n.arg))
        return n
    out = lin(e)
    return e if mx.text(out) == mx.text(e) else out


def _por_terminos(e: mx.Expr, var: str) -> mx.Expr | None:
    """Primitiva término a término de la forma expandida."""
    from academic_core.domain.circuits.mathlab import poly as P

    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001
        return None
    partes = []
    for m, c in p.items():
        Fi = _e01(P.to_expr({m: c}), var)
        if Fi is None:
            return None
        partes.append(Fi)
    if not partes:
        return mx.Num(Fraction(0))
    F = partes[0]
    for Fi in partes[1:]:
        F = mx.Add(F, Fi)
    return F


def _e01(f: mx.Expr, var: str) -> mx.Expr | None:
    from academic_core.domain.circuits.symbolic import integrate as I
    from academic_core.domain.circuits.symbolic import steps as S

    if var not in mx.variables(f):
        return mx.Mul(f, mx.Sym(var))
    # factores constantes (π, e, otras variables), arriba o abajo, fuera
    from academic_core.domain.circuits.mathlab import limite as LM

    nums, dens = LM._factores(f)
    cn = [g for g in nums if var not in mx.variables(g) and mx.exact_value(g) != 1]
    cd = [g for g in dens if var not in mx.variables(g) and mx.exact_value(g) != 1]
    nums = [g for g in nums if not (var not in mx.variables(g) and mx.exact_value(g) == 1)]
    if (cn or cd) and (len(cn) < len(nums) or len(cd) < len(dens)):
        rn = [g for g in nums if var in mx.variables(g)]
        rd = [g for g in dens if var in mx.variables(g)]
        G = LM._reconstruye(rn, rd)
        Fg = _e01(G, var)
        if Fg is None:
            return None
        return mx.Mul(LM._reconstruye(cn, cd), Fg)
    if isinstance(f, mx.Neg):
        Fg = _e01(f.arg, var)
        return None if Fg is None else mx.Neg(Fg)
    try:
        _, G, _ = I.antiderivative(mx.to_symbolic(f), var, S.StepLog())
        return mx.from_symbolic(G)
    except Exception:  # noqa: BLE001
        return None


def _concuerdan(pares, rel: float) -> bool:
    """Tolerancia RELATIVA a la escala de la funcion (|a-b| <= rel*max|b| de la muestra); el suelo absoluto max(1.0, |b|) aceptaba cualquier
    primitiva de una funcion de orden < 1e-9 (x/1e13 -> x^2/1e13)."""
    escala = max((abs(b) for _, b in pares), default=0.0)
    return all(abs(a - b) <= rel * escala for a, b in pares) if escala > 0 else all(a == b for a, b in pares)


def _deriva_bien_numerica(F: mx.Expr, f: mx.Expr, var: str) -> bool:
    """F′ = f por diferencias centrales de orden 4 en varios puntos."""
    nombres = sorted(mx.variables(f) | mx.variables(F) | {var})
    pares = []
    for k in range(16):
        env = {n: 0.11 + 0.093 * k + 0.031 * i for i, n in enumerate(nombres)}
        h = 1e-3
        try:
            vals = []
            for d in (-2, -1, 1, 2):
                vals.append(mx.valor_real(F, {**env, var: env[var] + d * h}))
            b = mx.valor_real(f, env)
        except (ValueError, OverflowError, ZeroDivisionError):
            continue
        if b is None or any(v is None for v in vals):
            continue
        d = (vals[0] - 8 * vals[1] + 8 * vals[2] - vals[3]) / (12 * h)
        pares.append((d, b))
    return len(pares) >= 3 and _concuerdan(pares, 1e-7)


def _factores(e: mx.Expr):
    if isinstance(e, mx.Mul):
        yield from _factores(e.left)
        yield from _factores(e.right)
    else:
        yield e


def _deriva_bien(dF: mx.Expr, f: mx.Expr, var: str) -> bool:
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        iguales, _, _ = V.check_equivalence(dF, f)
        if iguales:
            return True
    except Exception:  # noqa: BLE001
        pass
    nombres = sorted(mx.variables(f) | mx.variables(dF))
    pares = []
    for k in range(16):
        env = {n: 0.11 + 0.093 * k + 0.031 * i for i, n in enumerate(nombres)}
        try:
            a, b = mx.valor_real(dF, env), mx.valor_real(f, env)
        except (ValueError, OverflowError, ZeroDivisionError):
            continue
        if a is None or b is None:
            continue                      # fuera del dominio de f: no cuenta
        pares.append((a, b))
    return len(pares) >= 3 and _concuerdan(pares, 1e-9)


# ---------------------------------------------------------------------------
# integral iterada
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Resultado:
    exacto: mx.Expr | None
    numerico: float
    coincide: bool
    #: solo numérico: diferencia relativa entre dos truncaciones de la cuadratura,
    #: que acota de forma orientativa (no rigurosa) el error del método
    error_rel: float | None = None

    def __post_init__(self) -> None:
        # con valor exacto (ya contrastado con la cuadratura) el decimal sale de él:
        # la cuadratura cerca de una singularidad integrable pierde cifras
        if self.exacto is not None:
            v = mx.valor_real(self.exacto, {})
            if v is not None and math.isfinite(float(v)):
                object.__setattr__(self, "numerico", float(v))

    def texto(self) -> str:
        if self.exacto is None:
            return f"≈ {self.numerico:.12g}"
        if not math.isfinite(self.numerico):        # resultado con parámetros
            return mx.text(self.exacto)
        return f"{mx.text(self.exacto)} ≈ {self.numerico:.12g}"


INFINITO = mx.Const("oo")
_MAS_INF = {"oo", "+oo", "inf", "+inf", "∞", "+∞", "infinito", "+infinito"}
_MENOS_INF = {"-oo", "-inf", "-∞", "-infinito", "−oo", "−inf", "−∞"}


def leer_limite(x) -> mx.Expr:
    """Un extremo de integración: número, expresión o ±∞ (``oo``, ``inf``, ``∞``)."""
    if isinstance(x, str):
        t = x.strip().replace(" ", "").lower()
        if t in _MAS_INF:
            return INFINITO
        if t in _MENOS_INF:
            return mx.Neg(INFINITO)
    return leer(x)


def es_infinito(e: mx.Expr) -> int:
    """+1 si e es +∞, −1 si es −∞, 0 si no."""
    if e == INFINITO:
        return 1
    if isinstance(e, mx.Neg) and e.arg == INFINITO:
        return -1
    return 0


def _orden_valido(out) -> bool:
    for i, (v, lo, hi) in enumerate(out):
        interiores = {w for w, _, _ in out[:i + 1]}
        if (mx.variables(lo) | mx.variables(hi)) & interiores:
            return False
    return True


def _norm_limites(limites) -> list[tuple[str, mx.Expr, mx.Expr]]:
    out = []
    for item in limites:
        if len(item) == 3:
            out.append((str(item[0]), leer(item[1]), leer(item[2])))
    # escritos de fuera hacia dentro ([x, 0, 1], [y, 0, x]), como en la pizarra: si
    # ese orden no vale y el inverso sí, se entiende así (auditoría 2026-10-12)
    if len(out) == len(limites) and not _orden_valido(out) and _orden_valido(out[::-1]):
        limites = list(limites)[::-1]
    out = []
    for item in limites:
        if len(item) != 3:
            raise _error("BAD_INPUT", "cada límite es [variable, desde, hasta]")
        out.append((str(item[0]), leer_limite(item[1]), leer_limite(item[2])))
    if not 1 <= len(out) <= MAX_DIM:
        raise _error("BAD_INPUT", f"entre 1 y {MAX_DIM} integrales")
    vistos = []
    for v, lo, hi in out:
        if v in vistos:
            raise _error("BAD_INPUT", f"{v} aparece dos veces")
        # un límite solo puede depender de variables más exteriores (Fubini)
        interiores = {w for w, _, _ in out[:out.index((v, lo, hi)) + 1]}
        malas = (mx.variables(lo) | mx.variables(hi)) & interiores
        if malas:
            raise _error("BAD_INPUT", f"los límites de {v} dependen de {', '.join(sorted(malas))}, "
                                      "que se integra antes: el orden no es válido")
        vistos.append(v)
    return out


def _texto_extremo(e: mx.Expr) -> str:
    inf = es_infinito(e)
    return "oo" if inf > 0 else "-oo" if inf < 0 else mx.text(e)


def _muestras_exteriores(L, k: int) -> list[dict[str, mx.Expr]]:
    """Puntos racionales interiores de las variables exteriores al nivel k (dos por
    variable), elegidos de fuera hacia dentro porque los límites dependen de ellas."""
    exteriores = list(L[k + 1:])
    combos: list[dict[str, mx.Expr]] = [{}]
    for v, lo, hi in reversed(exteriores):
        nuevos = []
        for env in combos:
            lo_s, hi_s = lo, hi
            for w, val in env.items():
                lo_s, hi_s = mx.substitute(lo_s, w, val), mx.substitute(hi_s, w, val)
            ia, ib = es_infinito(lo_s), es_infinito(hi_s)
            fa = None if ia else mx.valor_real(lo_s, {})
            fb = None if ib else mx.valor_real(hi_s, {})
            if (not ia and fa is None) or (not ib and fb is None):
                continue
            if ia and ib:
                xs = [Fraction(-1, 2), Fraction(3, 2)]
            elif ia:
                xs = [Fraction(fb).limit_denominator(1000) - 1, Fraction(fb).limit_denominator(1000) - 3]
            elif ib:
                xs = [Fraction(fa).limit_denominator(1000) + 1, Fraction(fa).limit_denominator(1000) + 3]
            else:
                lo_f, hi_f = sorted((float(fa), float(fb)))
                xs = []
                for t in (Fraction(1, 3), Fraction(2, 3)):
                    x = Fraction(lo_f + (hi_f - lo_f) * float(t)).limit_denominator(1000)
                    if lo_f < float(x) < hi_f:
                        xs.append(x)
            for x in xs:
                nuevos.append({**env, v: mx.Num(x) if x >= 0 else mx.Neg(mx.Num(-x))})
        combos = nuevos
    return combos


def _sustituye_env(e: mx.Expr, env: dict[str, mx.Expr]) -> mx.Expr:
    for w, val in env.items():
        e = mx.substitute(e, w, val)
    return e


@dataclass(frozen=True)
class _Nivel:
    estado: str                         # «propia», «impropia», «indecidible»
    cortes: tuple[str, ...] = ()        # singularidades interiores comunes a las muestras


def _estudia_nivel(g: mx.Expr, v: str, lo: mx.Expr, hi: mx.Expr, L, k: int,
                   trace: Trace) -> _Nivel:
    """¿Es impropia la integral en v? ¿Converge? Por cortes: las variables
    exteriores se fijan en puntos racionales interiores y la integral en v se
    estudia con el criterio de comparación exacto de :mod:`impropia`. Un corte
    divergente basta para que la múltiple no exista (se lanza DIVERGES)."""
    from academic_core.domain.circuits.mathlab import estudio as ES
    from academic_core.domain.circuits.mathlab import impropia as IP

    estados, cortes = set(), set()
    infinito = bool(es_infinito(lo) or es_infinito(hi))
    if not infinito and not any(v in mx.variables(h) for h, _ in ES._fronteras_con_tipo(g)):
        # sin denominadores, logaritmos ni raíces que dependan de v y con extremos
        # finitos: el integrando es continuo en v en todo el intervalo cerrado
        return _Nivel("propia")
    for env in _muestras_exteriores(L, k) or [{}]:
        corte = _limpio(_sustituye_env(g, env))
        a, b = _sustituye_env(lo, env), _sustituye_env(hi, env)
        if mx.variables(a) | mx.variables(b) or (mx.variables(corte) - {v}):
            estados.add("indecidible")
            continue
        ta, tb = _texto_extremo(a), _texto_extremo(b)
        try:
            fa = -math.inf if ta == "-oo" else math.inf if ta == "oo" else float(mx.valor_real(a, {}))
            fb = -math.inf if tb == "-oo" else math.inf if tb == "oo" else float(mx.valor_real(b, {}))
        except (TypeError, ValueError):
            estados.add("indecidible")
            continue
        if fa > fb:
            ta, tb = tb, ta
        donde = ", ".join(f"{w} = {mx.text(x)}" for w, x in env.items())
        try:
            conv = IP.convergencia(corte, v, ta, tb, Trace(), con_valor=False)
        except ValidationError as exc:
            if "NOT_IMPROPER" in str(exc):
                estados.add("propia")
            else:
                estados.add("indecidible")
            continue
        except (UnsupportedError, ArithmeticError, TypeError, ValueError):
            estados.add("indecidible")
            continue
        if not conv.converge:
            trace.regla("multiple.diverge", f"∫ {mx.text(corte)} d{v} de {ta} a {tb}"
                        + (f" (con {donde})" if donde else "") + f": {conv.texto()}",
                        why="criterio de comparación en el límite (exacto)")
            raise _error("DIVERGES", f"la integral diverge: en {v} ∈ [{ta}, {tb}]"
                         + (f" con {donde}" if donde else "") + f", {conv.texto()}. "
                         "Si el integrando tiene signo constante, la múltiple diverge "
                         "(Tonelli); si cambia de signo, no es absolutamente convergente y "
                         "la integral impropia múltiple no está definida")
        estados.add("impropia")
        for local in conv.locales:
            if local.punto not in (ta, tb) and local.lado:
                cortes.add(local.punto)
        trace.regla("multiple.converge", f"∫ d{v} de {ta} a {tb}"
                    + (f" (con {donde})" if donde else "") + ": impropia y " + conv.texto(),
                    why="criterio de comparación en el límite (exacto) antes de Barrow")
    if infinito:
        estados.add("impropia")
    if "impropia" in estados:
        return _Nivel("impropia", tuple(sorted(cortes)))
    if "indecidible" in estados:
        return _Nivel("indecidible")
    return _Nivel("propia")


def _valor_extremo(F: mx.Expr, v: str, punto: mx.Expr, lado: str, env_muestras) -> mx.Expr | None:
    """F en un extremo de una integral impropia: sustitución si F es finita ahí
    (en todas las muestras), si no su límite lateral exacto."""
    from academic_core.domain.circuits.mathlab import limite as LM

    if not es_infinito(punto):
        sust = _limpio(mx.substitute(F, v, punto))
        ok = True
        for env in env_muestras or [{}]:
            w = mx.valor_real(_sustituye_env(sust, env), {})
            if w is None or not math.isfinite(float(w)):
                ok = False
                break
        if ok:
            return sust
    if mx.variables(punto):
        return None
    try:
        lim = LM.limite(F, v, _texto_extremo(punto), "" if es_infinito(punto) else lado)
    except Exception:  # noqa: BLE001 — el motor de límites no decide: sin exacto
        return None
    expr = getattr(lim, "expr", None)
    if expr is None or getattr(lim, "valor", "") in ("+∞", "−∞", "-∞"):
        return None
    return _limpio(expr)


def _barrow_impropio(F: mx.Expr, v: str, lo: mx.Expr, hi: mx.Expr, nivel: _Nivel, L, k: int,
                     trace: Trace) -> mx.Expr | None:
    """∫ = Σ [lím F(q⁻) − lím F(p⁺)] en los trozos entre singularidades."""
    muestras = _muestras_exteriores(L, k)
    puntos = [lo] + [leer(c) for c in nivel.cortes] + [hi]
    total: mx.Expr | None = None
    for p, q in zip(puntos, puntos[1:]):
        arriba = _valor_extremo(F, v, q, "-", muestras)
        abajo = _valor_extremo(F, v, p, "+", muestras)
        if arriba is None or abajo is None:
            return None
        trozo = _limpio(mx.Sub(arriba, abajo))
        trace.regla("multiple.barrow_impropio",
                    f"[{mx.text(F)}] de {v} → {_texto_extremo(p)}⁺ a {v} → {_texto_extremo(q)}⁻: "
                    f"({mx.text(arriba)}) − ({mx.text(abajo)}) = {mx.text(trozo)}",
                    why="integral impropia convergente: Barrow con límites laterales en los "
                        "extremos impropios, partiendo en cada singularidad interior")
        total = trozo if total is None else _limpio(mx.Add(total, trozo))
    return total


def iterada(f, limites, trace: Trace | None = None,
            parametros: tuple[str, ...] | list[str] | None = None) -> Resultado:
    """``limites`` de dentro hacia fuera: [[x, a(y,z), b(y,z)], [y, c(z), d(z)], [z, e, f]].

    Los extremos pueden ser ±∞ (``oo``, ``inf``, ``∞``). Si en algún nivel la
    integral es impropia, antes de Barrow se decide su convergencia con el
    criterio de comparación exacto (por cortes); una divergencia es un error
    DIVERGES, nunca un número. Un valor solo numérico se publica únicamente si la
    cuadratura se ha estabilizado."""
    trace = trace if trace is not None else Trace()
    f = leer(f)
    L = _norm_limites(limites)
    libres = mx.variables(f) - {v for v, _, _ in L}
    for _, lo, hi in L:
        libres |= (mx.variables(lo) | mx.variables(hi)) - {v for v, _, _ in L}
    if libres and parametros and libres <= set(parametros):
        return _con_parametros(f, L, sorted(libres), trace)
    if libres:
        raise _error("BAD_INPUT", f"variables sin integrar: {', '.join(sorted(libres))}"
                     + ("; si son constantes positivas del enunciado (semiejes, radios…), "
                        "decláralas en 'parametros'" if not parametros else ""))
    if len(L) == 1:
        trace.metodo("multiple.fubini", "integral definida en una variable",
                     why="regla de Barrow con primitiva comprobada; si el integrando no "
                         "está acotado o un extremo es infinito, antes se decide la "
                         "convergencia con el criterio de comparación")
    else:
        trace.metodo("multiple.fubini", "integral iterada de dentro hacia fuera",
                     why="Fubini (Tonelli si es impropia): se integra nivel a nivel; la "
                         "continuidad y la convergencia de cada nivel se comprueban "
                         "en los pasos siguientes, no se suponen")
    try:
        num = numerica(f, L)
    except UnsupportedError:
        num = None

    def inestable() -> float:
        """Dos estimaciones: cambiar la truncación de tanh-sinh y partir cada
        intervalo por la mitad. La segunda detecta puntos no suaves interiores
        (√(x²+y²) en el origen), donde dos truncaciones coinciden entre sí y las
        dos se equivocan: en 2023-P2 la primera daba 1.7e-9 y el error real era
        9e-7 (auditoría 2026-12-07)."""
        if num is None:
            return math.inf
        try:
            d1 = abs(num - numerica(f, L, _NODOS_CORTOS)) / max(1.0, abs(num))
            d2 = abs(num - numerica(f, L, _NODOS_CORTOS, partir=True)) / max(1.0, abs(num))
        except UnsupportedError:
            return math.inf
        return max(d1, d2)
    exacto: mx.Expr | None = f
    impropia = any(es_infinito(lo) or es_infinito(hi) for _, lo, hi in L)
    from academic_core.domain.circuits.mathlab import integracion as IN

    if len(L) == 1 and not impropia:
        trozos = _trocea_abs(f, L[0][0], L[0][1], L[0][2], trace)
        if trozos is not None:
            partes = [iterada(g, [[L[0][0], a, b]], trace) for g, a, b in trozos]
            num_t = sum(p.numerico for p in partes)
            if all(p.exacto is not None for p in partes):
                tot = partes[0].exacto
                for p in partes[1:]:
                    tot = mx.Add(tot, p.exacto)
                return Resultado(_limpio(tot), num_t, True)
            return Resultado(None, num_t, False)
    try:
        for k, (v, lo, hi) in enumerate(L):
            nivel = _estudia_nivel(exacto, v, lo, hi, L, k, trace)
            if nivel.estado != "propia":
                impropia = True
            F = IN.primitiva(exacto, v, trace)
            if nivel.estado == "propia":
                arriba = _limpio(mx.substitute(F, v, hi))
                abajo = _limpio(mx.substitute(F, v, lo))
                exacto = _limpio(mx.Sub(arriba, abajo))
                trace.regla("multiple.barrow",
                            f"[{mx.text(F)}] de {v} = {mx.text(lo)} a {v} = {mx.text(hi)}: "
                            f"({mx.text(arriba)}) − ({mx.text(abajo)}) = {mx.text(exacto)}",
                            why="regla de Barrow: F(límite superior) − F(límite inferior)",
                            latex=_tex_barrow(F, v, lo, hi, arriba, abajo, exacto))
            else:
                exacto = _barrow_impropio(F, v, lo, hi, nivel, L, k, trace)
                if exacto is None:
                    raise _no(f"sin límite lateral exacto de la primitiva en {v}")
    except UnsupportedError as exc:
        exacto = None if impropia else _otro_orden(f, L, trace)
        if exacto is None and not impropia:
            polar = _a_polares(f, L, trace)
            if polar is not None:
                return polar
        if exacto is None:
            trace.aviso("multiple.sin_exacta", f"sin forma exacta: {exc}")
    if exacto is None:
        return _solo_numerico(num, inestable, impropia, trace)
    try:
        val = float(mx.valor_real(exacto, {}))
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        val = math.nan
    if impropia and math.isfinite(val):
        if num is not None and abs(val - num) <= 1e-7 * max(1.0, abs(num)):
            trace.verificacion("multiple.gauss", f"cuadratura tanh-sinh da {num:.12g}: coincide",
                               why="segundo camino independiente de las primitivas")
        else:
            trace.aviso("multiple.cuadratura_impropia",
                        "la cuadratura no alcanza la precisión cerca del extremo impropio "
                        f"({'sin valor' if num is None else f'{num:.12g}'}); el valor exacto se "
                        "apoya en el criterio de comparación y en los límites laterales")
        return Resultado(exacto, val, True)
    coincide = num is not None and abs(val - num) <= 1e-7 * max(1.0, abs(num))
    if not coincide and not impropia:
        # p. ej. una primitiva con 1/v que Barrow no puede evaluar en v = 0: con
        # límites constantes se prueba el otro orden
        otro = _otro_orden(f, L, trace)
        if otro is not None and num is not None:
            try:
                vo = float(mx.valor_real(otro, {}))
            except (TypeError, ValueError, OverflowError, ZeroDivisionError):
                vo = math.nan
            if abs(vo - num) <= 1e-7 * max(1.0, abs(num)):
                exacto, val, coincide = otro, vo, True
    if coincide:
        trace.verificacion("multiple.gauss", f"cuadratura tanh-sinh anidada da {num:.12g}: coincide",
                           why="segundo camino independiente de las primitivas")
        return Resultado(exacto, num, True)
    trace.aviso("multiple.discrepa", f"exacto {val:.12g} frente a numérico "
                f"{'sin valor' if num is None else f'{num:.12g}'}: "
                "¿discontinuidad o singularidad en la región?")
    return _solo_numerico(num, inestable, impropia, trace)


def _a_polares(f: mx.Expr, L, trace: Trace) -> Resultado | None:
    """Dos niveles consecutivos (v_i dentro de v_o) que describen un disco, medio
    disco o cuadrante centrado en el origen (v_i entre ±√(R² − v_o²) o 0, v_o entre
    ±R o 0, R constante) pasan a polares v_o = r·cos t, v_i = r·sen t, |J| = r.

    El patrón se reconoce comprobando la identidad del límite en varios puntos;
    el resultado polar se acepta solo si su propia cuadratura coincide con el
    exacto (dentro de ``iterada``) y si además coincide con la cuadratura
    cartesiana original dentro de su error estimado. Si algo no encaja, None."""
    for k in range(len(L) - 1):
        vi, ilo, ihi = L[k]
        vo, olo, ohi = L[k + 1]
        ro, ra = mx.exact_value(ohi), mx.exact_value(olo)
        if ro is None or ra is None:
            continue
        R_ = max(abs(Fraction(ro)), abs(Fraction(ra)))
        if R_ <= 0 or {Fraction(ra), Fraction(ro)} - {-R_, Fraction(0), R_} or ra >= ro:
            continue

        def es_raiz(e, signo) -> bool:
            for t in (0.0, 0.3, -0.55, 0.8, -0.95):
                x = t * float(R_)
                try:
                    val = mx.valor_real(e, {vo: x})
                except (TypeError, ValueError, ZeroDivisionError):
                    return False
                if val is None or abs(float(val) - signo * math.sqrt(float(R_) ** 2 - x * x)) > 1e-12:
                    return False
            return not (mx.variables(e) - {vo})

        def es_cero(e) -> bool:
            return mx.exact_value(e) == 0 and not mx.variables(e)

        i_neg = es_raiz(ilo, -1)
        i_pos = es_raiz(ihi, 1)
        if not ((i_neg or es_cero(ilo)) and (i_pos or es_cero(ihi))) or (es_cero(ilo) and es_cero(ihi)):
            continue
        o_neg, o_pos = Fraction(ra) < 0, Fraction(ro) > 0
        # el ángulo de cada combinación (v_o = r cos t, v_i = r sen t)
        pi = mx.Const("pi")
        if i_neg and i_pos:
            t0, t1 = ((mx.Num(Fraction(0)), mx.Mul(mx.Num(Fraction(2)), pi)) if o_neg and o_pos
                      else (mx.Neg(mx.Div(pi, mx.Num(Fraction(2)))), mx.Div(pi, mx.Num(Fraction(2))))
                      if o_pos else (mx.Div(pi, mx.Num(Fraction(2))),
                                     mx.Mul(mx.Num(Fraction(3, 2)), pi)))
        elif i_pos:
            t0, t1 = ((mx.Num(Fraction(0)), pi) if o_neg and o_pos else
                      (mx.Num(Fraction(0)), mx.Div(pi, mx.Num(Fraction(2)))) if o_pos else
                      (mx.Div(pi, mx.Num(Fraction(2))), pi))
        else:
            t0, t1 = ((mx.Neg(pi), mx.Num(Fraction(0))) if o_neg and o_pos else
                      (mx.Neg(mx.Div(pi, mx.Num(Fraction(2)))), mx.Num(Fraction(0))) if o_pos
                      else (mx.Neg(pi), mx.Neg(mx.Div(pi, mx.Num(Fraction(2))))))
        r_, t_ = "_r", "_t"
        cambio = {vo: mx.Mul(mx.Sym(r_), mx.Call("cos", (mx.Sym(t_),))),
                  vi: mx.Mul(mx.Sym(r_), mx.Call("sin", (mx.Sym(t_),)))}

        def sust(e):
            for v, x in cambio.items():
                e = mx.substitute(e, v, x)
            return _limpio(e)
        interiores = [(v, sust(lo), sust(hi)) for v, lo, hi in L[:k]]
        exteriores = list(L[k + 2:])
        if any(mx.depends(lo, vi) or mx.depends(lo, vo) or mx.depends(hi, vi)
               or mx.depends(hi, vo) for _, lo, hi in exteriores):
            continue
        g = _limpio(mx.Mul(sust(f), mx.Sym(r_)))
        nuevos = interiores + [(r_, mx.Num(Fraction(0)), mx.Num(R_)), (t_, t0, t1)] + exteriores
        t2 = Trace()
        try:
            res = iterada(g, [[v, lo, hi] for v, lo, hi in nuevos], t2)
        except (UnsupportedError, ValidationError):
            continue
        if res.exacto is None or not res.coincide:
            continue
        try:
            cart = numerica(f, L)
            cart2 = numerica(f, L, _NODOS_CORTOS, partir=True)
        except UnsupportedError:
            continue
        tol = max(1e-7, 10 * abs(cart - cart2) / max(1.0, abs(cart)))
        if abs(res.numerico - cart) > tol * max(1.0, abs(cart)):
            continue
        trace.regla("multiple.polares_automatico",
                    f"{vi} entre {mx.text(ilo)} y {mx.text(ihi)}, {vo} entre {mx.text(olo)} y "
                    f"{mx.text(ohi)}: región circular de radio {R_} centrada en el origen; "
                    f"{vo} = r·cos t, {vi} = r·sen t, |J| = r, r ∈ [0, {R_}], "
                    f"t ∈ [{mx.text(t0)}, {mx.text(t1)}]",
                    why="en cartesianas la primitiva de √(x² + y²) no se cierra; la región "
                        "es un disco (o sector) y en polares la integral es elemental. El "
                        "cambio lo deduce el motor de los límites dados, no el enunciado")
        trace.extend(t2)
        trace.verificacion("multiple.polares_cartesiana",
                           f"cuadratura cartesiana original ≈ {cart:.12g}: coincide con el "
                           f"exacto {res.numerico:.12g} (tolerancia {tol:.1e}, la de su "
                           "error estimado)", why="segundo camino sin cambio de variable")
        return Resultado(res.exacto, res.numerico, True)
    return None


def _factores_producto(e: mx.Expr):
    """Factores de un producto/cociente, con signo del exponente."""
    if isinstance(e, mx.Mul):
        yield from _factores_producto(e.left)
        yield from _factores_producto(e.right)
    elif isinstance(e, mx.Div):
        yield from _factores_producto(e.left)
        for b, k in _factores_producto(e.right):
            yield b, -k
    elif isinstance(e, mx.Neg):
        yield mx.Num(Fraction(-1)), 1
        yield from _factores_producto(e.arg)
    else:
        yield e, 1


class _Weyl:
    """Sucesión de Weyl {k·α + 0.137} con α = √2 − 1: puntos de prueba
    deterministas y bien repartidos; sustituye a ``random`` en el dominio."""

    def __init__(self) -> None:
        self.k = 0

    def uniform(self, a: float, b: float) -> float:
        self.k += 1
        return a + (b - a) * ((self.k * 0.41421356237309515 + 0.137) % 1.0)


def _con_parametros(f: mx.Expr, L, params: list[str], trace: Trace) -> Resultado:
    """∫ con constantes simbólicas positivas (semiejes a, b, c…).

    Cada variable se escala por la parte de parámetros de su límite superior
    (x = a·u si x ∈ [−a, a]; y = b·v si y ∈ ±b√(1 − x²/a²)…), con |J| = Π escalas,
    hasta que los límites no dependen de los parámetros; el integrando escalado
    tiene que separarse en (monomio en los parámetros)·g(u, v, …). La integral de g
    la hace ``iterada`` (exacta y contrastada), y el resultado final se contrasta
    con la cuadratura de la integral **original** para dos juegos de valores de
    los parámetros. Si algo no encaja, se falla cerrado."""
    trace.hipotesis("multiple.parametros", f"{', '.join(params)} > 0",
                    "constantes positivas declaradas (semiejes, radios…)")
    rnd = _Weyl()        # puntos de prueba deterministas (el dominio no usa random)
    juegos = [{p: rnd.uniform(0.6, 2.4) for p in params} for _ in range(3)]
    uno = {p: mx.Num(Fraction(1)) for p in params}

    def sin_params(e: mx.Expr, libres: list[str]) -> mx.Expr | None:
        """e no depende de los parámetros (comprobado en puntos): e con params = 1."""
        for _ in range(4):
            punto = {v: rnd.uniform(-0.7, 0.7) for v in libres}
            vals = []
            for j in juegos:
                try:
                    vals.append(mx.valor_real(e, {**punto, **j}))
                except (TypeError, ValueError, ZeroDivisionError):
                    return None
            if any(v is None for v in vals):
                continue
            if max(abs(float(v) - float(vals[0])) for v in vals) > 1e-10 * max(1.0, abs(float(vals[0]))):
                return None
        g = e
        for p, q in uno.items():
            g = mx.substitute(g, p, q)
        return _limpio(g)

    nuevas: dict[str, str] = {}
    sub: dict[str, mx.Expr] = {}
    escalas: list[mx.Expr] = []
    nuevos_L: list[tuple[str, mx.Expr, mx.Expr]] = []
    for v, lo, hi in reversed(L):
        u = f"_{v}"
        nuevas[v] = u
        lo_s, hi_s = lo, hi
        for w, x in sub.items():
            lo_s, hi_s = mx.substitute(lo_s, w, x), mx.substitute(hi_s, w, x)
        escala = mx.Num(Fraction(1))
        for b, k in _factores_producto(hi_s):
            if mx.variables(b) and mx.variables(b) <= set(params):
                escala = mx.Mul(escala, mx.Pow(b, mx.Num(Fraction(k))) if k != 1 else b)
        escala = _limpio(escala)
        libres_aqui = [nuevas[w] for w in sub]
        lo_n = sin_params(mx.Div(lo_s, escala), libres_aqui)
        hi_n = sin_params(mx.Div(hi_s, escala), libres_aqui)
        if lo_n is None or hi_n is None:
            raise _no(f"los límites de {v} no se reducen a una región fija escalando por "
                      "los parámetros")
        sub[v] = mx.Mul(escala, mx.Sym(u))
        escalas.append(escala)
        nuevos_L.append((u, lo_n, hi_n))
        trace.regla("multiple.escala", f"{v} = {mx.text(escala)}·{u}: {u} entre "
                    f"{mx.text(lo_n)} y {mx.text(hi_n)}",
                    why="escalar por la constante del límite lleva la región a una fija "
                        "que no depende de los parámetros")
    nuevos_L.reverse()
    g = f
    for w, x in sub.items():
        g = mx.substitute(g, w, x)
    jac = escalas[0]
    for e_ in escalas[1:]:
        jac = mx.Mul(jac, e_)
    g = mx.Mul(g, jac)
    variables_n = [u for u, _, _ in nuevos_L]
    # separar: g(u; P) = K(P)·g(u; 1)
    base = _limpio(_sustituye_env(g, uno))
    exponentes = {}
    punto = {u: 0.31 + 0.07 * i for i, u in enumerate(variables_n)}
    try:
        b0 = float(mx.valor_real(base, punto))
        for p in params:
            dos = float(mx.valor_real(g, {**punto, **{q: (2.0 if q == p else 1.0) for q in params}}))
            e_p = Fraction(math.log2(dos / b0)).limit_denominator(12)
            exponentes[p] = e_p
    except (TypeError, ValueError, ZeroDivisionError):
        raise _no("el integrando escalado no se separa en parámetros × variables") from None
    K: mx.Expr = mx.Num(Fraction(1))
    for p, e_p in exponentes.items():
        if e_p:
            K = mx.Mul(K, mx.Pow(mx.Sym(p), mx.Num(e_p)) if e_p != 1 else mx.Sym(p))
    K = _limpio(K)
    for j in juegos:
        for _ in range(3):
            pt = {u: rnd.uniform(-0.6, 0.6) for u in variables_n}
            try:
                izq = float(mx.valor_real(g, {**pt, **j}))
                der = float(mx.valor_real(K, j)) * float(mx.valor_real(base, pt))
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if abs(izq - der) > 1e-9 * max(1.0, abs(izq)):
                raise _no("el integrando escalado no se separa en (monomio en los "
                          "parámetros)·g(variables)")
    trace.regla("multiple.jacobiano_escala", f"|J| = {mx.text(_limpio(jac))}; integrando = "
                f"{mx.text(K)}·{mx.text(base)}", why="producto de las escalas (todas > 0)")
    t2 = Trace()
    res = iterada(base, [[u, lo, hi] for u, lo, hi in nuevos_L], t2)
    trace.extend(t2)
    if res.exacto is None:
        raise _no("la integral reducida no tiene forma exacta")
    total = _limpio(mx.Mul(K, res.exacto))
    for j in juegos[:2]:
        Lj = [(v, _sustituye_env(lo, {p: mx.num(Fraction(x).limit_denominator(10**6))
                                      for p, x in j.items()}),
               _sustituye_env(hi, {p: mx.num(Fraction(x).limit_denominator(10**6))
                                   for p, x in j.items()})) for v, lo, hi in L]
        jj = {p: float(Fraction(x).limit_denominator(10**6)) for p, x in j.items()}
        fj = _sustituye_env(f, {p: mx.num(Fraction(x)) for p, x in jj.items()})
        try:
            cuad = numerica(fj, Lj)
        except UnsupportedError:
            raise _no("no se puede contrastar el resultado con la cuadratura") from None
        val = float(mx.valor_real(total, jj))
        if abs(cuad - val) > 1e-6 * max(1.0, abs(val)):
            raise _no(f"el resultado con parámetros no coincide con la cuadratura en "
                      f"{jj}: {val:.10g} frente a {cuad:.10g}")
        trace.verificacion("multiple.parametros_cuadratura",
                           f"con {', '.join(f'{p} = {x:.4g}' for p, x in jj.items())}: "
                           f"{mx.text(total)} ≈ {val:.10g}, cuadratura de la integral "
                           f"original ≈ {cuad:.10g}", why="segundo camino sin escalar")
    return Resultado(total, math.nan, True)


def _solo_numerico(num, inestable, impropia: bool, trace: Trace) -> Resultado:
    """Publicar solo la cuadratura exige que se haya estabilizado."""
    if num is None:
        raise _no("ni primitiva exacta ni cuadratura evaluable")
    inestable = inestable() if callable(inestable) else inestable
    if inestable > TOL_ESTABLE:
        trace.aviso("multiple.no_estable", f"la cuadratura cambia un {inestable:.1e} relativo "
                    "al cambiar la truncación: no se publica el número")
        raise _no("la integral no se puede certificar: el integrando no está acotado o el "
                  "dominio no es acotado, la convergencia no se ha podido decidir de forma exacta y la "
                  f"cuadratura no se estabiliza (cambia un {inestable:.1e} relativo al "
                  "truncar distinto, típico de una integral divergente o de una singularidad "
                  "fuerte). No se da un número")
    if impropia:
        trace.aviso("multiple.impropia_numerica", "integral impropia: valor solo numérico "
                    "(la cuadratura se ha estabilizado)")
    err = max(10 * inestable, 1e-15)
    trace.aviso("multiple.error_estimado", f"error relativo estimado ≈ {err:.1e} (10 veces la "
                "mayor diferencia entre la cuadratura, otra truncación y la misma regla con "
                "cada intervalo partido por la mitad; orientativo, no una cota demostrada)")
    return Resultado(None, num, False, err)


def _trocea_abs(f: mx.Expr, var: str, lo: mx.Expr, hi: mx.Expr, trace: Trace):
    """|u(x)| en el integrando: se parte [a, b] en los ceros de u y en cada trozo
    |u| = ±u. None si no hay valor absoluto o sus ceros no salen exactos."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    abss = [n for n in _nodos(f) if isinstance(n, mx.Call) and n.name == "abs"
            and var in mx.variables(n.args[0])]
    if not abss:
        return None
    try:
        a, b = float(mx.valor_real(lo, {})), float(mx.valor_real(hi, {}))
    except (TypeError, ValueError):
        return None
    cortes = []
    for n in abss:
        try:
            c = RZ.ceros(n.args[0], var, (min(a, b), max(a, b)))
        except Exception:  # noqa: BLE001
            return None
        for r in c.raices:
            if min(a, b) < r.x < max(a, b):
                if not r.exacta:
                    return None
                cortes.append((r.x, r.valor))
    puntos = [(a, lo)] + sorted({round(x, 12): (x, e) for x, e in cortes}.values()) + [(b, hi)]
    trozos = []
    for (x0, e0), (x1, e1) in zip(puntos, puntos[1:]):
        medio = (x0 + x1) / 2

        def quita(n):
            if isinstance(n, mx.Call) and n.name == "abs" and var in mx.variables(n.args[0]):
                arg = quita(n.args[0])
                v = mx.valor_real(arg, {var: medio})
                return arg if v is None or v >= 0 else mx.Neg(arg)
            if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
                return type(n)(quita(n.left), quita(n.right))
            if isinstance(n, mx.Neg):
                return mx.Neg(quita(n.arg))
            if isinstance(n, mx.Pow):
                return mx.Pow(quita(n.base), quita(n.exponent))
            if isinstance(n, mx.Root):
                return mx.Root(n.degree, quita(n.radicand))
            if isinstance(n, mx.Call):
                return mx.Call(n.name, tuple(quita(x) for x in n.args))
            return n
        trozos.append((_limpio(quita(f)), e0, e1))
    trace.regla("multiple.trozos_abs", "se parte en " + ", ".join(mx.text(e) for _, e in cortes) +
                ": " + "; ".join(f"[{mx.text(a_)}, {mx.text(b_)}]: {mx.text(g)}"
                                 for g, a_, b_ in trozos),
                why="|u| = u donde u ≥ 0 y −u donde u < 0",
                latex=_tex_trozos(trozos))
    return trozos


def _otro_orden(f: mx.Expr, L, trace: Trace) -> mx.Expr | None:
    """Con todos los límites constantes (rectángulo o caja) el orden es libre
    (Fubini): si uno no tiene primitiva exacta se prueban los demás."""
    import itertools

    from academic_core.domain.circuits.mathlab import integracion as IN

    if len(L) < 2 or any(mx.variables(lo) | mx.variables(hi) for _, lo, hi in L):
        return None
    for orden in itertools.permutations(L):
        if list(orden) == list(L):
            continue
        t = Trace()
        exacto = f
        try:
            for v, lo, hi in orden:
                F = IN.primitiva(exacto, v, t)
                exacto = _limpio(mx.Sub(_limpio(mx.substitute(F, v, hi)),
                                        _limpio(mx.substitute(F, v, lo))))
        except UnsupportedError:
            continue
        trace.regla("multiple.otro_orden", "se cambia al orden " + " ".join(
            f"d{v}" for v, _, _ in orden) + ", donde sí hay primitivas exactas",
            why="límites constantes: Fubini permite integrar en cualquier orden")
        exacto = f
        for v, lo, hi in orden:                      # se repite con la traza buena
            F = IN.primitiva(exacto, v, trace)
            arriba = _limpio(mx.substitute(F, v, hi))
            abajo = _limpio(mx.substitute(F, v, lo))
            exacto = _limpio(mx.Sub(arriba, abajo))
            trace.regla("multiple.barrow",
                        f"[{mx.text(F)}] de {v} = {mx.text(lo)} a {v} = {mx.text(hi)}: "
                        f"({mx.text(arriba)}) − ({mx.text(abajo)}) = {mx.text(exacto)}",
                        why="regla de Barrow: F(límite superior) − F(límite inferior)",
                        latex=_tex_barrow(F, v, lo, hi, arriba, abajo, exacto))
        return exacto
    return None


_FUNCIONES = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "exp": math.exp,
              "ln": math.log, "log": math.log, "sqrt": math.sqrt, "asin": math.asin,
              "acos": math.acos, "atan": math.atan, "arcsin": math.asin,
              "arccos": math.acos, "arctan": math.atan, "sinh": math.sinh,
              "cosh": math.cosh, "tanh": math.tanh, "abs": abs}


def compilar(e: mx.Expr, nombres: list[str]):
    """Expr → función de Python (float); None si hay un nodo que no se traduce.

    Se compila a clausuras anidadas, no a texto con ``eval`` (prohibido por la
    prueba de seguridad F15-017; antes fallaba el CI)."""
    def c(n):
        if isinstance(n, mx.Num):
            k = float(n.value)
            return lambda v: k
        if isinstance(n, mx.Sym):
            i = nombres.index(n.name)
            return lambda v: v[i]
        if isinstance(n, mx.Const):
            k = {"pi": math.pi, "e": math.e}[n.name]
            return lambda v: k
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            a, b = c(n.left), c(n.right)
            if isinstance(n, mx.Add):
                return lambda v: a(v) + b(v)
            if isinstance(n, mx.Sub):
                return lambda v: a(v) - b(v)
            if isinstance(n, mx.Mul):
                return lambda v: a(v) * b(v)
            return lambda v: a(v) / b(v)
        if isinstance(n, mx.Pow):
            a, b = c(n.base), c(n.exponent)
            return lambda v: _pot(a(v), b(v))
        if isinstance(n, mx.Neg):
            a = c(n.arg)
            return lambda v: -a(v)
        if isinstance(n, mx.Root):
            a, g = c(n.radicand), int(n.degree)
            return lambda v: _raiz(a(v), g)
        if isinstance(n, mx.Call) and n.name in _FUNCIONES and len(n.args) == 1:
            f, a = _FUNCIONES[n.name], c(n.args[0])
            return lambda v: f(a(v))
        raise KeyError(type(n).__name__)

    try:
        return c(e)
    except (KeyError, ValueError, AttributeError):
        return None


def _pot(a: float, b: float) -> float:
    if a < 0 and float(b).is_integer():
        return a ** int(b)
    return a ** b


def _raiz(a: float, n: int) -> float:
    if a < 0 and n % 2:
        return -((-a) ** (1 / n))
    return a ** (1 / n)


def _tanh_sinh(h: float = 1 / 12, tmax: float = 3.2) -> list[tuple[float, float]]:
    """Nodos y pesos de tanh-sinh en (−1, 1): tolera singularidades integrables en
    los extremos (√(1 − x²), 1/√x…), que es lo que rompe a Gauss."""
    out = []
    k = -int(tmax / h)
    while k * h <= tmax:
        t = k * h
        u = math.pi / 2 * math.sinh(t)
        x = math.tanh(u)
        w = h * math.pi / 2 * math.cosh(t) / math.cosh(u) ** 2
        if abs(x) < 1 and w > 1e-300:
            out.append((x, w))
        k += 1
    return out


_NODOS = _tanh_sinh()


_NODOS_CORTOS = _tanh_sinh(1 / 12, 2.6)


def _extremo(e: mx.Expr, nombres: list[str]):
    """Extremo compilado: una función de las variables, o ±∞ como float."""
    inf = es_infinito(e)
    if inf:
        k = math.inf * inf
        return lambda v: k
    return compilar(e, nombres)


def numerica(f: mx.Expr, L, nodos=None, partir: bool = False) -> float:
    """Cuadratura tanh-sinh anidada: la variable exterior manda en los límites de las
    interiores; los extremos nunca se evalúan. Un extremo infinito se lleva a
    (−1, 1) con y = a + (1+u)/(1−u), y = b − (1−u)/(1+u) o y = u/(1−u²)."""
    nodos = _NODOS if nodos is None else nodos
    L = list(L)
    nombres = [v for v, _, _ in L]
    fc = compilar(f, nombres)
    lims = [(_extremo(lo, nombres), _extremo(hi, nombres)) for _, lo, hi in L]
    if fc is None or any(a is None or b is None for a, b in lims):
        raise _no("el integrando o un límite no se pueden evaluar numéricamente")
    v = [0.0] * len(L)

    def rec(k: int) -> float:
        if k < 0:
            return fc(v)
        a, b = lims[k][0](v), lims[k][1](v)
        signo = 1.0
        if a > b:
            a, b, signo = b, a, -1.0
        total = 0.0
        if math.isfinite(a) and math.isfinite(b):
            tramos = ((a, (a + b) / 2), ((a + b) / 2, b)) if partir else ((a, b),)
            for a_, b_ in tramos:
                m, h = (a_ + b_) / 2, (b_ - a_) / 2
                parcial = 0.0
                for x, w in nodos:
                    v[k] = m + h * x
                    if v[k] == a_ or v[k] == b_:
                        continue    # el nodo se redondea al extremo: no se evalúa nunca
                    parcial += w * rec(k - 1)
                total += parcial * h
            return signo * total
        for x, w in nodos:
            if math.isfinite(a):
                if 1 - x <= 0:
                    continue
                y, dy = a + (1 + x) / (1 - x), 2 / (1 - x) ** 2
            elif math.isfinite(b):
                if 1 + x <= 0:
                    continue
                y, dy = b - (1 - x) / (1 + x), 2 / (1 + x) ** 2
            else:
                if 1 - x * x <= 0:
                    continue
                y, dy = x / (1 - x * x), (1 + x * x) / (1 - x * x) ** 2
            if not math.isfinite(y) or y == a or y == b:
                continue
            v[k] = y
            total += w * dy * rec(k - 1)
        return signo * total
    try:
        r = rec(len(L) - 1)
    except (ValueError, OverflowError, ZeroDivisionError, TypeError):
        raise _no("la cuadratura numérica no se puede evaluar (singularidad)") from None
    if isinstance(r, complex) or not math.isfinite(r):
        raise _no("la cuadratura numérica no da un valor real finito")
    return r


#: por encima de esto la cuadratura no se ha estabilizado y no se publica sola
TOL_ESTABLE = 1e-3


# ---------------------------------------------------------------------------
# cambios de coordenadas
# ---------------------------------------------------------------------------

_CAMBIOS = {
    "polares": ({"x": "r*cos(t)", "y": "r*sin(t)"}, "r", ("r", "t")),
    "cilindricas": ({"x": "r*cos(t)", "y": "r*sin(t)", "z": "z"}, "r", ("r", "t", "z")),
    "esfericas": ({"x": "rho*sin(phi)*cos(theta)", "y": "rho*sin(phi)*sin(theta)",
                   "z": "rho*cos(phi)"}, "rho^2*sin(phi)", ("rho", "phi", "theta")),
}


# cómo lo escribe el alumno → el nombre interno de cada sistema
_ALIAS = {
    "polares": {"θ": "t", "theta": "t"},
    "cilindricas": {"θ": "t", "theta": "t"},
    "esfericas": {"θ": "theta", "φ": "phi", "ρ": "rho"},
}


def _con_alias(x, sistema: str):
    import re

    if not isinstance(x, str):
        return x
    for a, b in _ALIAS.get(sistema, {}).items():
        x = re.sub(rf"(?<![A-Za-z_]){a}(?![A-Za-z_0-9])", b, x)
    return x


def en_coordenadas(f, sistema: str, limites, trace: Trace | None = None) -> Resultado:
    """f en cartesianas; los límites ya en el sistema nuevo (θ, φ, ρ valen)."""
    trace = trace if trace is not None else Trace()
    if sistema not in _CAMBIOS:
        raise _error("BAD_INPUT", f"coordenadas: {', '.join(_CAMBIOS)}")
    f = _con_alias(f, sistema)
    limites = [[_con_alias(x, sistema) for x in item] for item in limites]
    cambio, jac, nuevas = _CAMBIOS[sistema]
    f = leer(f)
    g = f
    for v, e in cambio.items():
        g = mx.substitute(g, v, leer(e))
    g = _limpio(mx.Mul(g, leer(jac)))
    usadas = {str(item[0]) for item in limites}
    if not usadas <= set(nuevas):
        raise _error("BAD_INPUT", f"en {sistema} las variables son {', '.join(nuevas)}")
    trace.regla("multiple.cambio", ", ".join(f"{v} = {e}" for v, e in cambio.items()) +
                f"; |J| = {jac}", why=f"{sistema}: la simetría de la región lo aconseja; el "
                "jacobiano es el factor de escala del elemento de volumen")
    donde = {"polares": "el origen (r = 0)", "cilindricas": "el eje z (r = 0)",
             "esfericas": "el eje z (rho = 0 o sen phi = 0)"}[sistema]
    trace.hipotesis("multiple.cambio_valido", "cambio inyectivo y J ≠ 0 salvo medida nula",
                    f"solo falla en {donde}, de medida nula: no cambia la integral")
    trace.regla("multiple.integrando", f"f·|J| = {mx.text(g)}")
    return iterada(g, limites, trace)


# ---------------------------------------------------------------------------
# cambio del orden de integración (dobles)
# ---------------------------------------------------------------------------


def _invierte(g: mx.Expr, x: str, Y: mx.Expr) -> list[mx.Expr]:
    """Candidatas a x = g⁻¹(Y) para las formas de examen: c·h(x) + d con h lineal,
    potencia, raíz, exp o ln. Se devuelven todas las ramas; elige el llamador."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    cand: list[mx.Expr] = []
    if isinstance(g, mx.Div) and g.right == mx.Sym(x) and mx.exact_value(g.left) is not None \
            and not mx.variables(g.left):
        cand.append(mx.Div(g.left, Y))                     # u = c/x ⇒ x = c/u
    pol = RZ._polinomio_de(g, x)
    if pol is not None and len(RZ._recorta(pol)) in (2, 3):
        p = RZ._recorta(pol)
        if len(p) == 2:
            cand.append(mx.Div(mx.Sub(Y, leer(p[0])), leer(p[1])))
        else:
            c, b, a = p
            k0 = b * b - 4 * a * c
            disc = mx.Mul(leer(4 * a), Y) if k0 == 0 else mx.Add(leer(k0), mx.Mul(leer(4 * a), Y))
            for s in (1, -1):
                raiz = mx.Root(2, disc)
                r2 = raiz if s > 0 else mx.Neg(raiz)
                cand.append(mx.Div(r2 if b == 0 else mx.Add(leer(-b), r2), leer(2 * a)))
        return cand
    # sen y cos: todas las ramas de la inversa en unas cuantas vueltas
    for h, ramas in (("sin", ((1, "asin", 0), (-1, "asin", 1))),
                     ("cos", ((1, "acos", 0), (-1, "acos", 0)))):
        lin = _lineal_en(g, mx.Call(h, (mx.Sym(x),)), x)
        if lin is None:
            continue
        c, d = lin
        u = Y if d == 0 else mx.Sub(Y, leer(d))
        u = u if c == 1 else mx.Div(u, leer(c))
        for signo, inv, pi_extra in ramas:
            base = mx.Call(inv, (u,))
            base = base if signo > 0 else mx.Neg(base)
            for k in range(-3, 4):
                desplaz = 2 * k + pi_extra          # múltiplo de π que se suma
                cand.append(base if desplaz == 0 else
                            mx.Add(mx.Mul(leer(desplaz), mx.Const("pi")), base))
        return cand
    # forma c·h(x) + d: se aísla numéricamente c y d con dos evaluaciones de h
    for h, inv in (("sqrt", lambda u: mx.Pow(u, leer(2))), ("exp", lambda u: mx.Call("ln", (u,))),
                   ("ln", lambda u: mx.Call("exp", (u,)))):
        hx = mx.Call(h, (mx.Sym(x),)) if h != "sqrt" else mx.Root(2, mx.Sym(x))
        lin = _lineal_en(g, hx, x)
        if lin is not None:
            c, d = lin
            u = Y if d == 0 else mx.Sub(Y, leer(d))
            cand.append(inv(u if c == 1 else mx.Div(u, leer(c))))
    return cand


def _lineal_en(g: mx.Expr, h: mx.Expr, x: str):
    """g = c·h + d con c, d racionales (se comprueba en varios puntos)."""
    pts = [0.37, 0.81, 1.3, 2.2]
    try:
        vals = [(float(mx.valor_real(h, {x: t})), float(mx.valor_real(g, {x: t}))) for t in pts]
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return None
    (h0, g0), (h1, g1) = vals[0], vals[1]
    if abs(h1 - h0) < 1e-12:
        return None
    c = Fraction(g1 - g0) / Fraction(h1 - h0)
    c = c.limit_denominator(1000)
    d = Fraction(g0 - float(c) * h0).limit_denominator(1000)
    if c == 0 or any(abs(float(c) * hv + float(d) - gv) > 1e-9 for hv, gv in vals):
        return None
    return c, d


@dataclass(frozen=True)
class Franja:
    y_lo: mx.Expr
    y_hi: mx.Expr
    x_lo: mx.Expr
    x_hi: mx.Expr

    def texto(self, x: str, y: str) -> str:
        return (f"{mx.text(self.y_lo)} ≤ {y} ≤ {mx.text(self.y_hi)}, "
                f"{mx.text(self.x_lo)} ≤ {x} ≤ {mx.text(self.x_hi)}")


def cambio_orden(f, x: str, a, b, y: str, g1, g2,
                 trace: Trace | None = None) -> tuple[list[Franja], Resultado, Resultado]:
    """{a ≤ x ≤ b, g₁(x) ≤ y ≤ g₂(x)} → franjas {c ≤ y ≤ d, h₁(y) ≤ x ≤ h₂(y)}."""
    trace = trace if trace is not None else Trace()
    f, a, b, g1, g2 = leer(f), leer(a), leer(b), leer(g1), leer(g2)
    fa, fb = float(mx.valor_real(a, {})), float(mx.valor_real(b, {}))
    if not fa < fb:
        raise _error("BAD_INPUT", "hace falta a < b")
    Y = mx.Sym(y)

    def ev(g, t):
        return float(mx.valor_real(g, {x: t}))
    muestras = [fa + (fb - fa) * k / 400 for k in range(401)]
    cortes_x = _cortes_monotonia((g1, g2), x, a, b, fa, fb)
    if cortes_x:
        trace.regla("multiple.partir", f"g₁ o g₂ cambian de monotonía en {x} = " +
                    ", ".join(mx.text(c) for c in cortes_x) + ": se parte la región ahí",
                    why="en cada trozo las curvas son monótonas y tienen inversa")
        puntos = [a] + cortes_x + [b]
        todas, origs, nuevos = [], [], []
        for lo, hi in zip(puntos, puntos[1:]):
            fr, o, nv = cambio_orden(f, x, lo, hi, y, g1, g2, trace)
            todas.extend(fr)
            origs.append(o)
            nuevos.append(nv)
        def junta(rs):
            num = sum(r.numerico for r in rs)
            if all(r.exacto is not None for r in rs):
                tot = rs[0].exacto
                for r in rs[1:]:
                    tot = mx.Add(tot, r.exacto)
                return Resultado(_limpio(tot), num, all(r.coincide for r in rs))
            return Resultado(None, num, False)
        return todas, junta(origs), junta(nuevos)
    for g in (g1, g2):
        d = [ev(g, t2) - ev(g, t1) for t1, t2 in zip(muestras, muestras[1:])]
        if any(u > 1e-12 for u in d) and any(u < -1e-12 for u in d):
            raise _no(f"{mx.text(g)} no es monótona en [{mx.text(a)}, {mx.text(b)}] y sus "
                      "extremos no se localizan exactos")
    if any(ev(g1, t) > ev(g2, t) + 1e-12 for t in muestras):
        raise _error("BAD_INPUT", "g₁ ≤ g₂ no se cumple en todo el intervalo")
    # cortes en y: valores de g₁ y g₂ en los extremos
    cortes_e = []
    for g in (g1, g2):
        for t in (a, b):
            e = _limpio(mx.substitute(g, x, t))
            cortes_e.append((float(mx.valor_real(e, {})), e))
    cortes_e.sort(key=lambda c: c[0])
    cortes: list[tuple[float, mx.Expr]] = []
    for v, e in cortes_e:
        if not cortes or abs(v - cortes[-1][0]) > 1e-12:
            cortes.append((v, e))
    inversas = {id(g): [c for c in _invierte(g, x, Y)] for g in (g1, g2)}
    franjas: list[Franja] = []
    for (c, ce), (d, de) in zip(cortes, cortes[1:]):
        ym = (c + d) / 2
        dentro = [t for t in muestras if ev(g1, t) - 1e-12 <= ym <= ev(g2, t) + 1e-12]
        if not dentro:
            continue
        xl, xr = min(dentro), max(dentro)
        lo = _borde(xl, fa, fb, a, b, ym, inversas, (g1, g2), x, y)
        hi = _borde(xr, fa, fb, a, b, ym, inversas, (g1, g2), x, y)
        franjas.append(Franja(ce, de, _limpio(lo), _limpio(hi)))
    if not franjas:
        raise _error("BAD_INPUT", "la región es vacía")
    trace.regla("multiple.orden", "región en el otro orden: " + " ∪ ".join(
        "{" + fr.texto(x, y) + "}" for fr in franjas),
        why="se cortan las franjas horizontales donde cambia la curva que hace de borde; "
            "cada borde es la inversa de g₁ o g₂ (o una recta vertical x = a, x = b)")
    original = iterada(f, [[y, g1, g2], [x, a, b]], trace)
    partes = [iterada(f, [[x, fr.x_lo, fr.x_hi], [y, fr.y_lo, fr.y_hi]], Trace())
              for fr in franjas]
    num = sum(p.numerico for p in partes)
    exactos = [p.exacto for p in partes]
    total = None
    if all(e is not None for e in exactos):
        total = exactos[0]
        for e in exactos[1:]:
            total = mx.Add(total, e)
        total = _limpio(total)
    nuevo = Resultado(total, num, all(p.coincide for p in partes))
    if abs(original.numerico - nuevo.numerico) > 1e-7 * max(1.0, abs(num)):
        raise _error("INTERNAL", "los dos órdenes no coinciden: región mal reescrita")
    trace.verificacion("multiple.dos_ordenes", f"los dos órdenes dan {num:.12g}",
                       why="Fubini: el valor no depende del orden de integración")
    return franjas, original, nuevo


def _cortes_monotonia(gs, x, a, b, fa, fb) -> list[mx.Expr]:
    """Ceros de g′ estrictamente dentro de (a, b) donde g cambia de sentido (exactos)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import raices as RZ

    cortes: list[tuple[float, mx.Expr]] = []
    for g in gs:
        if x not in mx.variables(g):
            continue
        dg = _limpio(DM.differentiate(g, x))
        if x not in mx.variables(dg):
            continue
        try:
            ceros = RZ.ceros(dg, x, (fa, fb))
        except Exception:  # noqa: BLE001
            continue
        for r in ceros.raices:
            if fa + 1e-9 < r.x < fb - 1e-9 and r.exacta:
                izq = float(mx.valor_real(dg, {x: r.x - 1e-6}))
                der = float(mx.valor_real(dg, {x: r.x + 1e-6}))
                if izq * der < 0 and all(abs(r.x - c) > 1e-9 for c, _ in cortes):
                    cortes.append((r.x, r.valor))
    return [e for _, e in sorted(cortes, key=lambda c: c[0])]


def _borde(xb: float, fa: float, fb: float, a, b, ym: float, inversas, gs, x, y):
    if abs(xb - fa) < 1e-9 * max(1.0, abs(fa)) + (fb - fa) / 400:
        if abs(xb - fa) < (fb - fa) / 800:
            return a
    if abs(xb - fb) < (fb - fa) / 800:
        return b
    for g in gs:
        for inv in inversas[id(g)]:
            try:
                v = float(mx.valor_real(inv, {y: ym}))
            except (TypeError, ValueError, OverflowError, ZeroDivisionError):
                continue
            if abs(v - xb) <= (fb - fa) / 200 + 1e-9:
                return inv
    raise _no(f"no sé invertir el borde que pasa por {x} ≈ {xb:.4g}")


# ---------------------------------------------------------------------------
# aplicaciones
# ---------------------------------------------------------------------------


def masa(densidad, limites, sistema: str = "cartesianas",
         trace: Trace | None = None) -> Resultado:
    trace = trace if trace is not None else Trace()
    trace.regla("multiple.masa", "M = ∫ densidad dV")
    if sistema == "cartesianas":
        return iterada(densidad, limites, trace)
    return en_coordenadas(densidad, sistema, limites, trace)


def centro_masas(densidad, limites, sistema: str = "cartesianas",
                 trace: Trace | None = None) -> tuple[Resultado, list[Resultado]]:
    """(M, [x̄, ȳ, (z̄)]) con x̄ = ∫x·ρ dV / M."""
    trace = trace if trace is not None else Trace()
    dim = len(limites)
    coords = ["x", "y", "z"][:dim]
    # Los alias (θ, φ, ρ) se resuelven sobre el TEXTO, antes de construir la
    # expresión: en cuanto la densidad es un Expr ya no queda texto al que
    # sustituir y _con_alias se queda sin hacer nada. Aplicarlos aquí es
    # idempotente, así que masa() puede volver a pasarlos sin efecto.
    densidad_txt = _con_alias(densidad, sistema)
    limites = [[_con_alias(x, sistema) for x in item] for item in limites]
    M = masa(densidad_txt, limites, sistema, trace)
    if abs(M.numerico) < 1e-300:
        raise _error("BAD_INPUT", "masa nula: no hay centro de masas")
    out = []
    for c in coords:
        mom = masa(mx.Mul(leer(c), leer(densidad_txt)), limites, sistema, Trace())
        ex = None
        if mom.exacto is not None and M.exacto is not None:
            ex = _limpio(mx.Div(mom.exacto, M.exacto))
        out.append(Resultado(ex, mom.numerico / M.numerico, mom.coincide and M.coincide))
        trace.regla("multiple.centro", f"{c}̄ = ∫{c}·ρ / M = " +
                    (mx.text(ex) if ex is not None else f"≈ {out[-1].numerico:.10g}"))
    return M, out


# ---------------------------------------------------------------------------
# derivación bajo el signo integral (Leibniz)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Leibniz:
    derivada: mx.Expr | None       # F′(t) simbólica (None si solo numérica)
    valor: float | None            # F′(t₀) si se pidió t₀
    verificado: bool
    terminos: tuple[str, str, str]

    def texto(self) -> str:
        t = ("F′(t) = " + mx.text(self.derivada)) if self.derivada is not None else "F′(t₀)"
        if self.valor is not None:
            t += f"; F′(t₀) ≈ {self.valor:.12g}"
        return t


def _sust_simple(e: mx.Expr, var: str, val: mx.Expr) -> mx.Expr:
    return _limpio(mx.substitute(e, var, val))


def _d1(e: mx.Expr, v: str) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return _limpio(DM.differentiate(e, v))


def _comprueba_continuidad_region(exprs, x: str, t: str, a: mx.Expr, b: mx.Expr,
                                  t0: float, trace: Trace) -> None:
    """f y ∂f/∂t continuas en {a(t) ≤ x ≤ b(t), |t − t₀| ≤ 0.1}: muestreo cerrado."""
    from academic_core.domain.circuits.mathlab import estudio as ES

    if not any(mx.variables(g) & {x, t} for e in exprs for g, _ in ES._fronteras_con_tipo(e)):
        trace.hipotesis("multiple.leibniz_c", "f y ∂f/∂t continuas", "sin denominadores, "
                        "logaritmos ni raíces: continuas en todo el plano")
        return
    fa, fb = compilar(a, [t]), compilar(b, [t])
    cs = [compilar(e, [x, t]) for e in exprs]
    if fa is None or fb is None or any(c is None for c in cs):
        trace.aviso("multiple.leibniz_sin_comprobar", "no se ha podido muestrear la región: "
                    "la continuidad de f y ∂f/∂t es una hipótesis no comprobada")
        return
    for i in range(21):
        tt = t0 - 0.1 + 0.2 * i / 20
        try:
            lo, hi = fa([tt]), fb([tt])
        except (ValueError, ZeroDivisionError, OverflowError):
            raise _error("HYPOTHESIS", f"los límites no están definidos en t = {tt:.6g}") from None
        for j in range(21):
            xx = lo + (hi - lo) * j / 20
            for e, c in zip(exprs, cs):
                try:
                    v = c([xx, tt])
                    ok = isinstance(v, float) and math.isfinite(v)
                except (ValueError, ZeroDivisionError, OverflowError, TypeError):
                    ok = False
                if not ok:
                    raise _error("HYPOTHESIS", f"{mx.text(e)} no es continua (no está definida "
                                 f"o es infinita) en ({x}, {t}) ≈ ({xx:.6g}, {tt:.6g}), dentro "
                                 "de la región: la regla de Leibniz no se aplica tal cual")
    trace.hipotesis("multiple.leibniz_c", "f y ∂f/∂t continuas en la región",
                    "comprobado en una rejilla cerrada alrededor de t₀ (numérico)")


def leibniz(f, x: str, t: str, a, b, t0=None, trace: Trace | None = None) -> Leibniz:
    """d/dt ∫_{a(t)}^{b(t)} f(x, t) dx = f(b(t), t)·b′(t) − f(a(t), t)·a′(t) + ∫ ∂f/∂t dx.

    Hipótesis: f y ∂f/∂t continuas en la región, a y b de clase C¹. Segundo camino:
    calcular G(t) = ∫ f dx con Barrow y derivarla."""
    from academic_core.domain.circuits.mathlab import verify as V

    trace = trace if trace is not None else Trace()
    f, a, b = leer(f), leer(a), leer(b)
    libres = (mx.variables(f) | mx.variables(a) | mx.variables(b)) - {x, t}
    if libres:
        raise _error("BAD_INPUT", f"variables desconocidas: {', '.join(sorted(libres))}")
    if x in mx.variables(a) | mx.variables(b):
        raise _error("BAD_INPUT", f"los límites no pueden depender de {x}")
    if es_infinito(a) or es_infinito(b):
        raise _no("límites infinitos: la derivación bajo el signo integral necesita "
                  "convergencia uniforme, que aquí no se comprueba")
    trace.metodo("multiple.leibniz", "regla de Leibniz con términos de frontera",
                 why="derivar F(t) = ∫_{a(t)}^{b(t)} f(x, t) dx: lo que cambia es el "
                     "integrando y también los extremos")
    ft = _d1(f, t)
    da, db = _d1(a, t), _d1(b, t)
    for nombre, e in (("a", a), ("b", b)):
        ok_c1 = not any(mx.variables(g) & {t}
                        for g, _ in __import__(
                            "academic_core.domain.circuits.mathlab.estudio",
                            fromlist=["_fronteras_con_tipo"])._fronteras_con_tipo(e))
        if not ok_c1:
            trace.aviso("multiple.leibniz_c1", f"{nombre}(t) = {mx.text(e)} puede no ser C¹ en "
                        "todo t: la fórmula vale donde lo sea")
    t0e = None if t0 is None else leer(t0)
    t0f = None if t0e is None else float(mx.valor_real(t0e, {}))
    if t0f is not None:
        _comprueba_continuidad_region([f, ft], x, t, a, b, t0f, trace)
    else:
        trace.hipotesis("multiple.leibniz_c", "f y ∂f/∂t continuas en la región",
                        "sin t₀ no se muestrea: es hipótesis del enunciado")
    borde_b = _limpio(mx.Mul(_sust_simple(f, x, b), db))
    borde_a = _limpio(mx.Mul(_sust_simple(f, x, a), da))
    trace.regla("multiple.leibniz_bordes", f"f(b, t)·b′ = {mx.text(borde_b)}; "
                f"f(a, t)·a′ = {mx.text(borde_a)}", why="términos de frontera")
    try:
        P = primitiva(ft, x, trace)
        interior = _limpio(mx.Sub(_sust_simple(P, x, b), _sust_simple(P, x, a)))
        trace.regla("multiple.leibniz_interior", f"∫ ∂f/∂t dx = {mx.text(interior)}",
                    why="∂f/∂t integrada en x con Barrow (t constante)")
        derivada = _limpio(mx.Add(mx.Sub(borde_b, borde_a), interior))
    except UnsupportedError:
        derivada = None
        trace.aviso("multiple.leibniz_numerico", "∂f/∂t sin primitiva exacta en x")
    verificado = False
    # segundo camino: G(t) exacta y derivada
    try:
        Pf = primitiva(f, x, Trace())
        G = _limpio(mx.Sub(_sust_simple(Pf, x, b), _sust_simple(Pf, x, a)))
        dG = _d1(G, t)
        if derivada is not None:
            iguales, metodo, _ = V.check_equivalence(dG, derivada)
            if not iguales:
                malos = 0
                for s in (Fraction(3, 10), Fraction(7, 10), Fraction(13, 10)):
                    va = mx.valor_real(derivada, {t: float(s)})
                    vb = mx.valor_real(dG, {t: float(s)})
                    if va is None or vb is None or abs(va - vb) > 1e-9 * max(1.0, abs(va)):
                        malos += 1
                iguales = malos == 0
                metodo = "evaluación en t = 0.3, 0.7, 1.3"
            if iguales:
                verificado = True
                trace.verificacion("multiple.leibniz_G", f"d/dt de G(t) = {mx.text(G)} coincide "
                                   f"({metodo})", why="segundo camino: integrar primero y "
                                                      "derivar después")
            else:
                trace.aviso("multiple.leibniz_discrepa", f"d/dt G(t) = {mx.text(dG)} no coincide")
                raise _error("DISCREPANT", "la regla de Leibniz y la derivada de G(t) no "
                             "coinciden: revisa las hipótesis")
        else:
            derivada = dG
            verificado = False
            trace.regla("multiple.leibniz_G", f"F(t) = {mx.text(G)}; F′(t) = {mx.text(dG)}",
                        why="sin primitiva de ∂f/∂t: se integra f y se deriva (un solo camino)")
    except UnsupportedError:
        pass
    valor = None
    if t0f is not None:
        if derivada is not None:
            v = mx.valor_real(_sust_simple(derivada, t, t0e), {})
            valor = None if v is None else float(v)
        if valor is None:
            # F′(t₀) numérica: bordes exactos + cuadratura de ∂f/∂t
            bb = mx.valor_real(_sust_simple(borde_b, t, t0e), {})
            ba = mx.valor_real(_sust_simple(borde_a, t, t0e), {})
            integ = numerica(_sust_simple(ft, t, t0e),
                             [(x, _sust_simple(a, t, t0e), _sust_simple(b, t, t0e))])
            if bb is None or ba is None:
                raise _error("DOMAIN", "los términos de frontera no están definidos en t₀")
            valor = float(bb) - float(ba) + integ
            h = 1e-4
            gm = numerica(_sust_simple(f, t, leer(Fraction(t0f - h).limit_denominator(10**9))),
                          [(x, _sust_simple(a, t, leer(Fraction(t0f - h).limit_denominator(10**9))),
                            _sust_simple(b, t, leer(Fraction(t0f - h).limit_denominator(10**9))))])
            gp = numerica(_sust_simple(f, t, leer(Fraction(t0f + h).limit_denominator(10**9))),
                          [(x, _sust_simple(a, t, leer(Fraction(t0f + h).limit_denominator(10**9))),
                            _sust_simple(b, t, leer(Fraction(t0f + h).limit_denominator(10**9))))])
            fd = (gp - gm) / (2 * h)
            if abs(fd - valor) <= 1e-5 * max(1.0, abs(valor)):
                trace.verificacion("multiple.leibniz_fd", f"diferencia centrada de G: {fd:.10g}")
            else:
                trace.aviso("multiple.leibniz_fd_discrepa", f"diferencia centrada {fd:.10g} "
                            f"frente a {valor:.10g}")
    return Leibniz(derivada, valor, verificado,
                   (mx.text(borde_b), mx.text(borde_a), "∫ ∂f/∂t dx"))


# ---------------------------------------------------------------------------
# cambio de variables general
# ---------------------------------------------------------------------------


def _det(M: list[list[mx.Expr]]) -> mx.Expr:
    if len(M) == 2:
        return _limpio(mx.Sub(mx.Mul(M[0][0], M[1][1]), mx.Mul(M[0][1], M[1][0])))
    a = M
    t1 = mx.Mul(a[0][0], mx.Sub(mx.Mul(a[1][1], a[2][2]), mx.Mul(a[1][2], a[2][1])))
    t2 = mx.Mul(a[0][1], mx.Sub(mx.Mul(a[1][0], a[2][2]), mx.Mul(a[1][2], a[2][0])))
    t3 = mx.Mul(a[0][2], mx.Sub(mx.Mul(a[1][0], a[2][1]), mx.Mul(a[1][1], a[2][0])))
    return _limpio(mx.Add(mx.Sub(t1, t2), t3))


def _signos_region(g: mx.Expr, L) -> set[int]:
    """Signos de g en el INTERIOR de la región (rejilla sin los extremos)."""
    nombres = [v for v, _, _ in L]
    gc = compilar(g, nombres)
    lims = [(compilar(lo, nombres), compilar(hi, nombres)) for _, lo, hi in L]
    if gc is None or any(a is None or b is None for a, b in lims):
        raise _no("el jacobiano o la región no se pueden evaluar numéricamente")
    out: set[int] = set()
    v = [0.0] * len(L)

    def rec(k: int):
        if k < 0:
            try:
                x = gc(v)
            except (ValueError, ZeroDivisionError, OverflowError):
                out.add(2)          # no definido
                return
            out.add(0 if abs(x) < 1e-12 else (1 if x > 0 else -1))
            return
        a, b = lims[k][0](v), lims[k][1](v)
        for i in range(1, 16):
            v[k] = a + (b - a) * i / 16
            rec(k - 1)
    rec(len(L) - 1)
    return out


def _inyectiva_muestreo(mapa: list[mx.Expr], L) -> tuple[bool, str]:
    nombres = [v for v, _, _ in L]
    comp = [compilar(m, nombres) for m in mapa]
    lims = [(compilar(lo, nombres), compilar(hi, nombres)) for _, lo, hi in L]
    if any(c is None for c in comp) or any(a is None or b is None for a, b in lims):
        return True, "no muestreable"
    vistos: dict[tuple, tuple] = {}
    v = [0.0] * len(L)
    malo: list = []

    def rec(k: int):
        if malo:
            return
        if k < 0:
            try:
                img = tuple(c(v) for c in comp)
            except (ValueError, ZeroDivisionError, OverflowError):
                return
            clave = tuple(round(z, 7) for z in img)
            if clave in vistos and max(abs(a - b) for a, b in zip(vistos[clave], v)) > 1e-6:
                malo.append((vistos[clave], tuple(v), img))
            vistos.setdefault(clave, tuple(v))
            return
        a, b = lims[k][0](v), lims[k][1](v)
        for i in range(1, 12):
            v[k] = a + (b - a) * i / 12
            rec(k - 1)
    rec(len(L) - 1)
    if malo:
        p, q, img = malo[0]
        return False, (f"({', '.join(f'{z:.4g}' for z in p)}) y ({', '.join(f'{z:.4g}' for z in q)}) "
                       f"van al mismo punto ({', '.join(f'{z:.4g}' for z in img)})")
    return True, "sin coincidencias en una rejilla interior"


def cambio_variables(f, transformacion: dict, limites, trace: Trace | None = None) -> Resultado:
    """∫_D f(x) dx = ∫_{D′} f(T(u))·|det DT(u)| du con T dada por ``transformacion``
    ({"x": X(u, v), "y": Y(u, v)[, "z": Z]}) y D′ por ``limites`` en (u, v[, w]).

    Se comprueba: det DT de signo constante en el interior de D′ (si cambia de
    signo, T no es inyectiva o invierte la orientación en parte: se pide partir la
    región), no idénticamente nulo, y la inyectividad en una rejilla interior (un
    contraejemplo la refuta; su ausencia no la prueba)."""
    trace = trace if trace is not None else Trace()
    if not isinstance(transformacion, dict) or len(transformacion) not in (2, 3):
        raise _error("BAD_INPUT", "la transformación es {'x': X(u, v), 'y': Y(u, v)[, 'z': ...]}")
    f = leer(f)
    viejas = list(transformacion)
    T = [leer(transformacion[k]) for k in viejas]
    L = _norm_limites(limites)
    nuevas = [v for v, _, _ in L]
    if len(nuevas) != len(viejas):
        raise _error("BAD_INPUT", f"{len(viejas)} variables viejas y {len(nuevas)} nuevas")
    libres = set().union(*(mx.variables(e) for e in T)) - set(nuevas)
    if libres:
        raise _error("BAD_INPUT", f"la transformación usa {', '.join(sorted(libres))}, que no "
                     "son las variables nuevas")
    if mx.variables(f) - set(viejas):
        raise _error("BAD_INPUT", "el integrando tiene variables que no son las viejas")
    J = [[_d1(Ti, u) for u in nuevas] for Ti in T]
    det = _det(J)
    trace.metodo("multiple.cambio_variables", "∫ f(T(u))·|det DT(u)| du",
                 why="T difeomorfismo (C¹, inyectiva, det DT ≠ 0) del interior de D′ en el de D")
    trace.regla("multiple.jacobiano", f"det ∂({', '.join(viejas)})/∂({', '.join(nuevas)}) = "
                f"{mx.text(det)}", why="jacobiano de la transformación")
    signos = _signos_region(det, L)
    if 2 in signos:
        raise _error("HYPOTHESIS", "el jacobiano no está definido en puntos interiores de la "
                     "región: T no es C¹ en ella")
    if signos <= {0}:
        raise _error("HYPOTHESIS", "det DT ≡ 0 en la región: T no es un cambio de variables "
                     "(colapsa la región en un conjunto de medida nula)")
    if {1, -1} <= signos:
        raise _error("HYPOTHESIS", "det DT cambia de signo en el interior de la región: T no es "
                     "inyectiva o invierte la orientación en una parte; parte la región donde "
                     "det DT = 0 y aplica el cambio en cada trozo")
    if 0 in signos:
        trace.aviso("multiple.jacobiano_cero", "det DT se anula en algunos puntos interiores "
                    "muestreados: si es un conjunto de medida nula el cambio sigue valiendo")
    absj = det if 1 in signos else _limpio(mx.Neg(det))
    trace.regla("multiple.abs_jacobiano", f"|det DT| = {mx.text(absj)} (signo "
                f"{'positivo' if 1 in signos else 'negativo'} en el interior)",
                why="el teorema usa el valor ABSOLUTO del jacobiano")
    iny, razon = _inyectiva_muestreo(T, L)
    if not iny:
        raise _error("HYPOTHESIS", f"T no es inyectiva en el interior de la región: {razon}; "
                     "la integral contaría dos veces parte de D")
    trace.hipotesis("multiple.inyectiva", "T inyectiva en el interior de D′", razon +
                    " (muestreo: refuta, no prueba)")
    g = f
    tmp = {v: f"__{v}" for v in viejas}
    for v, s in tmp.items():
        g = mx.substitute(g, v, mx.Sym(s))
    for (v, s), Ti in zip(tmp.items(), T):
        g = mx.substitute(g, s, Ti)
    integrando = _limpio(mx.Mul(g, absj))
    trace.regla("multiple.integrando_nuevo", f"f(T)·|J| = {mx.text(integrando)}")
    return iterada(integrando, [[v, lo, hi] for v, lo, hi in L], trace)
