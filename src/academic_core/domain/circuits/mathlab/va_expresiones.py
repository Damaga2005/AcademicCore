# SPDX-License-Identifier: MIT
"""Simplificacion e integracion de expresiones de densidad, en el bloque escindido de ``va_continua.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``va_expresiones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: combina_exp, normaliza, simplifica, integra.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad_especiales
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab.va_continua_base import _no


def combina_exp(e: mx.Expr) -> mx.Expr:
    """``exp(a)·exp(b)·c`` → ``c·exp(a + b)`` con el exponente en forma normal; el
    integrador de ML-2 no junta exponenciales, y una convolución las multiplica."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PO

    factores: list[mx.Expr] = []
    exponentes: list[mx.Expr] = []

    def recorre(x: mx.Expr, signo: list[int]):
        if isinstance(x, mx.Mul):
            recorre(x.left, signo)
            recorre(x.right, signo)
        elif isinstance(x, mx.Neg):
            signo[0] = -signo[0]
            recorre(x.arg, signo)
        elif isinstance(x, mx.Call) and x.name == "exp":
            exponentes.append(x.args[0])
        elif isinstance(x, mx.Pow) and x.base == mx.E:
            exponentes.append(x.exponent)
        else:
            factores.append(combina_exp(x) if isinstance(x, (mx.Add, mx.Sub, mx.Div)) else x)

    if isinstance(e, (mx.Add, mx.Sub)):
        return type(e)(combina_exp(e.left), combina_exp(e.right))
    if isinstance(e, mx.Div):
        return mx.Div(combina_exp(e.left), e.right)
    signo = [1]
    recorre(e, signo)
    if len(exponentes) < 2:
        return e
    arg = exponentes[0]
    for x in exponentes[1:]:
        arg = mx.Add(arg, x)
    try:
        arg = PO.to_expr(PO.as_poly(arg))
    except Exception:  # noqa: BLE001
        pass
    r: mx.Expr = mx.Call("exp", (arg,))
    for f in factores:
        r = mx.Mul(f, r)
    return mx.Neg(r) if signo[0] < 0 else r


def _exp_ln(e: mx.Expr) -> mx.Expr:
    """``exp(c·ln u) → u^c`` y ``ln(exp u) → u`` (lo que deja la inversa de exp)."""
    if isinstance(e, mx.Call):
        args = tuple(_exp_ln(a) for a in e.args)
        if e.name == "exp" and len(args) == 1:
            a = args[0]
            c, u = None, None
            if isinstance(a, mx.Call) and a.name == "ln":
                c, u = mx.ONE, a.args[0]
            elif isinstance(a, mx.Mul) and isinstance(a.right, mx.Call) and a.right.name == "ln" \
                    and not mx.variables(a.left):
                c, u = a.left, a.right.args[0]
            elif isinstance(a, mx.Neg) and isinstance(a.arg, mx.Call) and a.arg.name == "ln":
                c, u = mx.num(Fraction(-1)), a.arg.args[0]
            if u is None:
                c, u = _coef_ln(a)
            if u is not None:
                return mx.Pow(u, c) if c != mx.ONE else u
        if e.name == "ln" and len(args) == 1 and isinstance(args[0], mx.Call) \
                and args[0].name == "exp":
            return args[0].args[0]
        return mx.Call(e.name, args)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_exp_ln(e.left), _exp_ln(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_exp_ln(e.arg))
    if isinstance(e, mx.Pow):
        base, exp_ = _exp_ln(e.base), _exp_ln(e.exponent)
        m = mx.exact_value(exp_)
        if isinstance(base, mx.Neg) and m is not None and Fraction(m).denominator == 1 \
                and Fraction(m).numerator % 2 == 0:
            base = base.arg
        if isinstance(base, mx.Root) and m is not None and Fraction(m) % base.degree == 0:
            k = Fraction(m) / base.degree
            return base.radicand if k == 1 else mx.Pow(base.radicand, mx.num(k))
        return mx.Pow(base, exp_)
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _exp_ln(e.radicand))
    return e


def _coef_ln(a: mx.Expr):
    """``a = c·ln(u)`` con c constante → ``(c, u)``; si no, ``(None, None)``."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PO

    lns = [n for n in _nodos(a) if isinstance(n, mx.Call) and n.name == "ln"]
    for n in lns:
        marca = mx.Sym("ʟ")
        b = _reemplaza(a, n, marca)
        if mx.depends(b, "ʟ") and not (mx.variables(b) - {"ʟ"}):
            try:
                pol = PO.as_poly(b)
                c = mx.exact_value(PO.to_expr(pol).__class__ and mx.substitute(b, "ʟ", mx.ONE))
                if c is not None and mx.exact_value(mx.substitute(b, "ʟ", mx.ZERO)) == 0 and \
                        mx.exact_value(mx.substitute(b, "ʟ", mx.num(Fraction(2)))) == 2 * c:
                    return mx.num(Fraction(c)), n.args[0]
            except Exception:  # noqa: BLE001
                continue
    return None, None


def _nodos(e: mx.Expr):
    yield e
    for campo in ("left", "right", "arg", "base", "exponent", "radicand"):
        h = getattr(e, campo, None)
        if isinstance(h, mx.Expr):
            yield from _nodos(h)
    for h in getattr(e, "args", ()) or ():
        if isinstance(h, mx.Expr):
            yield from _nodos(h)


def _reemplaza(e: mx.Expr, viejo: mx.Expr, nuevo: mx.Expr) -> mx.Expr:
    if e == viejo:
        return nuevo
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_reemplaza(e.left, viejo, nuevo), _reemplaza(e.right, viejo, nuevo))
    if isinstance(e, mx.Neg):
        return mx.Neg(_reemplaza(e.arg, viejo, nuevo))
    if isinstance(e, mx.Pow):
        return mx.Pow(_reemplaza(e.base, viejo, nuevo), _reemplaza(e.exponent, viejo, nuevo))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_reemplaza(a, viejo, nuevo) for a in e.args))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _reemplaza(e.radicand, viejo, nuevo))
    return e


def _arg_normal(a: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PO

    try:
        return PO.to_expr(PO.as_poly(a))
    except Exception:  # noqa: BLE001
        return a


def _reduce_periodo(e: mx.Expr) -> mx.Expr:
    """``sin(2kπ + u) → sin u``, ``cos((2k+1)π + u) → −cos u``, argumentos en forma normal."""
    if isinstance(e, mx.Call):
        args = tuple(_reduce_periodo(a) for a in e.args)
        nombre = "sin" if e.name == "sen" else e.name
        if nombre in ("sin", "cos") and len(args) == 1:
            a = _arg_normal(args[0])
            vars_ = mx.variables(a)
            c = a
            for v in vars_:
                c = mx.substitute(c, v, mx.ZERO)
            cv = mx.valor_real(c, {})
            if cv is not None and cv != 0:
                k = Fraction(cv / math.pi).limit_denominator(64)
                if abs(float(k) * math.pi - cv) < 1e-12 and k.denominator == 1:
                    resto = _arg_normal(mx.Sub(a, mx.Mul(mx.num(k), mx.PI)))
                    r = mx.Call(nombre, (resto,))
                    if k.numerator % 2:
                        r = mx.Neg(r)
                    return r
            return mx.Call(nombre, (a,))
        return mx.Call(e.name, args)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_reduce_periodo(e.left), _reduce_periodo(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_reduce_periodo(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_reduce_periodo(e.base), e.exponent)
    return e


def _monomios(e: mx.Expr):
    """Suma de monomios ``{(π^k, (átomo, potencia)…): coef}``; None si no cabe."""
    if isinstance(e, mx.Num):
        return {(0, ()): Fraction(e.value)}
    if e == mx.PI:
        return {(1, ()): Fraction(1)}
    if isinstance(e, mx.Neg):
        m = _monomios(e.arg)
        return None if m is None else {k: -v for k, v in m.items()}
    if isinstance(e, (mx.Add, mx.Sub)):
        a, b = _monomios(e.left), _monomios(e.right)
        if a is None or b is None:
            return None
        r = dict(a)
        for k, v in b.items():
            r[k] = r.get(k, Fraction(0)) + (v if isinstance(e, mx.Add) else -v)
        return {k: v for k, v in r.items() if v != 0}
    if isinstance(e, mx.Mul):
        a, b = _monomios(e.left), _monomios(e.right)
        if a is None or b is None:
            return None
        r: dict = {}
        for (pa, fa), va in a.items():
            for (pb, fb), vb in b.items():
                fs: dict = {}
                for t, n in fa + fb:
                    fs[t] = fs.get(t, 0) + n
                k = (pa + pb, tuple(sorted((t, n) for t, n in fs.items() if n)))
                r[k] = r.get(k, Fraction(0)) + va * vb
        return {k: v for k, v in r.items() if v != 0}
    if isinstance(e, mx.Div):
        a, b = _monomios(e.left), _monomios(e.right)
        if a is None or b is None or len(b) != 1:
            return None
        (pb, fb), vb = next(iter(b.items()))
        inv = {(-pb, tuple((t, -n) for t, n in fb)): 1 / vb}
        return _monomios_mul(a, inv)
    if isinstance(e, mx.Pow):
        n = mx.exact_value(e.exponent)
        if n is not None and Fraction(n).denominator == 1 and -8 <= n <= 8:
            base = _monomios(e.base)
            if base is not None and len(base) == 1:
                (pb, fb), vb = next(iter(base.items()))
                n = int(n)
                return {(pb * n, tuple((t, m * n) for t, m in fb)): vb ** n}
            return {(0, ((mx.text(e.base), int(n)),)): Fraction(1)} if not isinstance(
                e.base, (mx.Num,)) else None
    _ATOMOS[mx.text(e)] = e
    return {(0, ((mx.text(e), 1),)): Fraction(1)}


_ATOMOS: dict[str, mx.Expr] = {}


def _monomios_mul(a, b):
    r: dict = {}
    for (pa, fa), va in a.items():
        for (pb, fb), vb in b.items():
            fs: dict = {}
            for t, n in fa + fb:
                fs[t] = fs.get(t, 0) + n
            k = (pa + pb, tuple(sorted((t, n) for t, n in fs.items() if n)))
            r[k] = r.get(k, Fraction(0)) + va * vb
    return {k: v for k, v in r.items() if v != 0}


def _de_monomios(m: dict) -> mx.Expr:
    if not m:
        return mx.ZERO
    terminos = []
    for (pk, fs), c in sorted(m.items(), key=lambda kv: (len(kv[0][1]), str(kv[0]))):
        num: list[mx.Expr] = []
        den: list[mx.Expr] = []
        for t, n in fs:
            atomo = _ATOMOS.get(t) or mx.parse(t)
            (num if n > 0 else den).append(atomo if abs(n) == 1 else mx.Pow(atomo, mx.num(Fraction(abs(n)))))
        if pk:
            (num if pk > 0 else den).append(mx.PI if abs(pk) == 1 else mx.Pow(mx.PI, mx.num(Fraction(abs(pk)))))
        signo = c < 0
        c = abs(c)
        cuerpo: mx.Expr | None = None
        for f in num:
            cuerpo = f if cuerpo is None else mx.Mul(cuerpo, f)
        if c.numerator != 1 or cuerpo is None:
            cn = mx.num(Fraction(c.numerator))
            cuerpo = cn if cuerpo is None else mx.Mul(cn, cuerpo)
        divisor: mx.Expr | None = mx.num(Fraction(c.denominator)) if c.denominator != 1 else None
        for f in den:
            divisor = f if divisor is None else mx.Mul(divisor, f)
        t = cuerpo if divisor is None else mx.Div(cuerpo, divisor)
        terminos.append((signo, t))
    r: mx.Expr | None = None
    for signo, t in terminos:
        if r is None:
            r = mx.Neg(t) if signo else t
        else:
            r = mx.Sub(r, t) if signo else mx.Add(r, t)
    return r


def normaliza(e: mx.Expr) -> mx.Expr:
    """Reducción periódica de sen/cos y suma de monomios (π y átomos con potencias)."""
    try:
        e = _reduce_periodo(e)
        m = _monomios(e)
    except Exception:  # noqa: BLE001
        return e
    return e if m is None else _de_monomios(m)


def simplifica(e: mx.Expr) -> mx.Expr:
    e = _exp_ln(e)
    try:
        from academic_core.domain.circuits.mathlab import calculadoras_base as K

        e = K.pliega_constante(e)
    except Exception:  # noqa: BLE001
        pass
    n = normaliza(e)
    if n is not e and len(mx.text(n)) <= len(mx.text(e)):
        e = n
    r = probabilidad_intervalos.simplifica(e)
    try:
        from academic_core.domain.circuits.mathlab import (
            polinomios_multivariables as PO,
        )

        n = PO.to_expr(PO.as_poly(r))
        if len(mx.text(n)) <= len(mx.text(r)):
            return n
    except Exception:  # noqa: BLE001
        pass
    return r


# ---------------------------------------------------------------------------
# integración exacta con su comprobación
# ---------------------------------------------------------------------------


def integra(f: mx.Expr, var: str, a, b) -> mx.Expr:
    """``∫ₐᵇ f`` exacto (extremos racionales, ±oo o expresiones en otra variable).
    Lanza ``UnsupportedError`` si el motor no da forma exacta."""
    from academic_core.domain.circuits.mathlab import contrato as C

    f = combina_exp(f)
    if mx.exact_value(f) == 0:
        return mx.ZERO
    if a in ("-oo", None) and b in ("oo", None):
        g = _gaussiana(f, var)
        if g is not None:
            return g
    peticion = C.Peticion("integrar", {"integrando": f, "var": var, "desde": a, "hasta": b})
    r = C.calcular(peticion)
    if r.exacto_expr is not None and r.sello.verdict == "verificado":
        return simplifica(r.exacto_expr)
    if r.operacion == "impropia" or (isinstance(r.exacto, str) and "vale" in r.exacto):
        if r.aproximado is not None and r.sello.verdict == "verificado":
            texto = str(r.exacto).split("vale", 1)[1].strip()
            return simplifica(mx.parse(texto.replace("·", "*").replace("π", "pi")
                                       .replace("√", "sqrt")))
    raise _no(f"no sé dar ∫ {mx.text(f)} d{var} en forma exacta")


def _factores(e: mx.Expr, out: list) -> None:
    if isinstance(e, mx.Mul):
        _factores(e.left, out)
        _factores(e.right, out)
    elif isinstance(e, mx.Neg):
        out.append(mx.num(Fraction(-1)))
        _factores(e.arg, out)
    elif isinstance(e, mx.Div):
        _factores(e.left, out)
        out.append(mx.Pow(e.right, mx.num(Fraction(-1))))
    else:
        out.append(e)


def _gaussiana(f: mx.Expr, var: str) -> mx.Expr | None:
    """``∫_ℝ C·exp(−α x² + β x + γ) dx = C·√(π/α)·exp(β²/(4α) + γ)`` (2026-12-07).

    f se descompone en factores; exactamente uno puede depender de x y tiene que
    ser ``exp(Q)`` con Q polinomio de grado 2 en x (coeficientes en otras
    letras) y α = −Q''/2 constante racional positiva. Q se reconstruye con
    Q(0), Q'(0) y Q''/2 y se compara con Q en una malla de puntos; si algo no
    encaja se devuelve None y sigue el camino general (que falla cerrado).
    """
    from academic_core.domain.circuits.mathlab import euler as EU

    fs: list[mx.Expr] = []
    _factores(f, fs)
    con_x = [g for g in fs if mx.depends(g, var)]
    if not con_x:
        return None
    Q: mx.Expr | None = None
    for ex in con_x:                     # todos los factores con x tienen que ser exp(·)
        if isinstance(ex, mx.Call) and ex.name == "exp":
            q = ex.args[0]
        elif isinstance(ex, mx.Pow) and ex.base == mx.E:
            q = ex.exponent
        else:
            return None
        Q = q if Q is None else mx.Add(Q, q)
    try:
        d1 = EU._deriva(Q, var)
        d2 = EU._deriva(d1, var)
        d3 = EU._deriva(d2, var)
    except Exception:  # noqa: BLE001
        return None
    cero = mx.num(Fraction(0))
    alfa = mx.exact_value(simplifica(mx.Div(mx.substitute(d2, var, cero), mx.num(Fraction(-2)))))
    if alfa is None or alfa <= 0:
        return None
    beta = simplifica(mx.substitute(d1, var, cero))
    gamma = simplifica(mx.substitute(Q, var, cero))
    otras = sorted(mx.variables(Q) - {var})
    reconstruida = mx.Add(mx.Add(mx.Mul(mx.num(-alfa), mx.Pow(mx.Sym(var), mx.num(Fraction(2)))),
                                 mx.Mul(beta, mx.Sym(var))), gamma)
    for k, xv in enumerate((-1.3, 0.4, 2.2, 3.7)):
        env = {var: xv, **{o: 0.3 + 0.9 * (k + j) for j, o in enumerate(otras)}}
        q1, q2 = mx.valor_real(Q, env), mx.valor_real(reconstruida, env)
        t3 = mx.valor_real(d3, env)
        if q1 is None or q2 is None or t3 is None or abs(q1 - q2) > 1e-9 * max(1, abs(q1)) \
                or abs(t3) > 1e-12:
            return None
    constante: mx.Expr = mx.ONE
    for g in fs:
        if not any(g is c for c in con_x):
            constante = mx.Mul(constante, g)
    exponente = mx.Add(mx.Div(mx.Pow(beta, mx.num(Fraction(2))), mx.num(4 * alfa)), gamma)
    return simplifica(mx.Mul(mx.Mul(constante, mx.Root(2, mx.Div(mx.Const("pi"), mx.num(alfa)))),
                             mx.Call("exp", (simplifica(exponente),))))


def _num_integral(fun, a: float | None, b: float | None) -> float:
    if a is None and b is None:
        return probabilidad_especiales.integral_a_infinito(fun, 0.0) + probabilidad_especiales.integral_a_infinito(lambda t: fun(-t), 0.0)
    if b is None:
        return probabilidad_especiales.integral_a_infinito(fun, a)
    if a is None:
        return probabilidad_especiales.integral_a_infinito(lambda t: fun(-t), -b)
    return probabilidad_especiales.tanh_sinh(fun, a, b)


def _f_num(expr: mx.Expr, var: str):
    def f(x: float) -> float:
        try:
            v = mx.valor_real(expr, {var: x})
        except (ValueError, ZeroDivisionError, OverflowError):
            return 0.0
        return 0.0 if v is None or not math.isfinite(v) else float(v)
    return f
