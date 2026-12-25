"""Solución particular de a·y″ + b·y′ + c·y = f con letras: f suma de cosenos y senos, exponenciales y potencias de t.

Coeficientes indeterminados con las letras como números fijos. Si la frecuencia de f es justo la propia (sin rozamiento), sale la
resonancia, t·sen(wt); si no lo es, se dice la condición para que no lo sea.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, reducida
from academic_core.errors import UnsupportedError

_CERO, _1, _2 = (A.Num(Fraction(k)) for k in (0, 1, 2))
_p = mvexpr_presentacion.pretty


def _nulo(e: A.Expr) -> bool:
    return isinstance(e, A.Num) and e.value == 0


def _sumandos(f: A.Expr, signo: int = 1) -> list[tuple[int, A.Expr]]:
    if isinstance(f, (A.Add, A.Sub)):
        return _sumandos(f.left, signo) + _sumandos(f.right, signo if isinstance(f, A.Add) else -signo)
    return _sumandos(f.arg, -signo) if isinstance(f, A.Neg) else [(signo, f)]


def _no_cero(d: A.Expr) -> str:
    """aw² − c ≠ 0 dicho por factores."""
    n = _lee(d, [])[0]
    fs = [q for q, v in _parte(n, sorted(mvexpr_walk.variables(d)))[1].items() if v]
    # con letras positivas, una suma de términos positivos no se anula
    fs = [q for q in fs if len({c > 0 for c in P.as_poly(q).values()}) == 2]
    return " y ".join(f"{_p(q)} ≠ 0" for q in fs)


def _exponente(g: A.Expr) -> A.Expr | None:
    if isinstance(g, A.Call) and g.name == "exp":
        return g.args[0]
    return g.exponent if isinstance(g, A.Pow) and isinstance(g.base, A.Const) and g.base.name == "e" else None


def particular(a: A.Expr, b: A.Expr, c: A.Expr, f: A.Expr, t: str) -> tuple[A.Expr, list[str]]:
    """(y_p, condiciones para que valga)."""
    from academic_core.domain.circuits.mathlab.primitivas_con_letras import _coeficientes, _constante

    no = UnsupportedError("con letras, el segundo miembro puede ser una suma de cosenos, senos, exponenciales y potencias de la variable")
    X = A.Sym(t)
    out: A.Expr | None = None
    donde: list[str] = []

    def suma(k: A.Expr, g: A.Expr | None) -> None:
        nonlocal out
        k = reducida(k)
        if _nulo(k):
            return
        menos = mvexpr_presentacion.text(k).startswith("-")
        k = reducida(A.Neg(k)) if menos else k
        if isinstance(g, A.Div):
            de, bajo = (k.left, k.right) if isinstance(k, A.Div) else (k, _1)
            g, k = A.Div(g.left if de == _1 else A.Mul(de, g.left), g.right if bajo == _1 else A.Mul(bajo, g.right)), _1
        s = k if g is None else g if k == _1 else A.Div(g if k.left == _1 else A.Mul(k.left, g), k.right) if isinstance(k, A.Div) else A.Mul(k, g)
        out = (A.Neg(s) if menos else s) if out is None else A.Sub(out, s) if menos else A.Add(out, s)

    def no_cero(d: A.Expr) -> None:
        if texto := _no_cero(d):
            donde.append(texto)

    if (fc := _coeficientes(f, t)) is not None:
        if max(fc, default=0) > 6:
            raise no
        # de la potencia más alta a la más baja: c·p_k = f_k − b·(k+1)·p_(k+1) − a·(k+2)(k+1)·p_(k+2)
        g = max(fc, default=0)
        p: dict[int, A.Expr] = {}
        for k in range(g, -1, -1):
            v: A.Expr = P.ordenado(fc[k]) if fc.get(k) else _CERO
            for otro, salto in ((b, 1), (a, 2)):
                if k + salto in p:
                    veces = Fraction((k + 1) if salto == 1 else (k + 2) * (k + 1))
                    v = A.Sub(v, A.Mul(A.Mul(A.Num(veces), otro), p[k + salto]))
            p[k] = reducida(A.Div(v, c))
        for k in sorted(p, reverse=True):
            suma(p[k], None if k == 0 else X if k == 1 else A.Pow(X, A.Num(Fraction(k))))
        return out or _CERO, donde
    for signo, termino in _sumandos(f):
        k, g = _constante(termino, t)
        k = A.Neg(k) if signo < 0 else k
        if g == _1 or _coeficientes(g, t) is not None:
            y, _d = particular(a, b, c, termino, t)
            suma(A.Num(Fraction(signo)), y) if not _nulo(y) else None
            continue
        if isinstance(g, A.Call) and g.name in ("sin", "cos"):
            arg = _coeficientes(g.args[0], t)
            if arg is None or set(arg) - {0, 1} or not arg.get(1):
                raise no
            w = P.ordenado(arg[1])
            d = reducida(A.Sub(c, A.Mul(a, A.Mul(w, w))))
            bw = reducida(A.Mul(b, w))
            otra = A.Call("sin" if g.name == "cos" else "cos", g.args)
            s = _1 if g.name == "cos" else A.Num(Fraction(-1))
            if _nulo(bw):
                if _nulo(d):                                # resonancia
                    suma(A.Div(A.Mul(s, k), A.Mul(_2, A.Mul(a, w))), A.Mul(X, otra))
                else:
                    no_cero(d)
                    suma(A.Div(k, d), g)
                continue
            if _nulo(d):                                    # justo en su frecuencia, solo queda el término con rozamiento
                suma(A.Div(A.Mul(s, k), bw), otra)
                continue
            (A_, d2) = (A.Num(Fraction(-1)), reducida(A.Neg(d))) if mvexpr_presentacion.text(d).startswith("-") else (_1, d)
            dentro = (A.Add if (s == _1) == (A_ == _1) else A.Sub)(A.Mul(d2, g) if d2 != _1 else g, A.Mul(bw, otra) if bw != _1 else otra)
            abajo = A.Add(A.Pow(d2, _2), A.Pow(P.ordenado(P.as_poly(bw)), _2) if not isinstance(bw, A.Div) else A.Pow(bw, _2))
            suma(A.Mul(A_, k), A.Div(dentro, abajo))
            continue
        if (u := _exponente(g)) is not None:
            arg = _coeficientes(u, t)
            if arg is None or set(arg) - {0, 1} or not arg.get(1):
                raise no
            r = P.ordenado(arg[1])
            car = reducida(A.Add(A.Add(A.Mul(a, A.Mul(r, r)), A.Mul(b, r)), c))
            if not _nulo(car):
                no_cero(car)
                suma(A.Div(k, car), g)
                continue
            dos = reducida(A.Add(A.Mul(_2, A.Mul(a, r)), b))
            if _nulo(dos):
                suma(A.Div(k, A.Mul(_2, a)), A.Mul(A.Pow(X, _2), g))
            else:
                no_cero(dos)
                suma(A.Div(k, dos), A.Mul(X, g))
            continue
        raise no
    return out or _CERO, list(dict.fromkeys(donde))


def pliega(e: A.Expr) -> A.Expr:
    """Reducida; y si es demasiado larga para eso, al menos sin sumar ceros ni multiplicar por 0 o por 1."""
    if isinstance(e, (A.Num, A.Sym, A.Const)):
        return e
    r = reducida(e)
    if r != e:
        return r
    if isinstance(e, A.Neg):
        a = pliega(e.arg)
        return a.arg if isinstance(a, A.Neg) else _CERO if a == _CERO else A.Neg(a)
    if not isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)):
        return e
    a, b = pliega(e.left), pliega(e.right)
    if isinstance(e, A.Mul):
        if _CERO in (a, b):
            return _CERO
        if isinstance(a, A.Neg) or isinstance(b, A.Neg):
            sa, sb = isinstance(a, A.Neg), isinstance(b, A.Neg)
            v = pliega(A.Mul(a.arg if sa else a, b.arg if sb else b))
            return v if sa and sb else A.Neg(v)
        return b if a == _1 else a if b == _1 else A.Mul(a, b)
    if isinstance(e, A.Div):
        if a == _CERO or b == _1:
            return a
        return A.Neg(A.Div(a.arg, b)) if isinstance(a, A.Neg) else A.Div(a, b)
    if isinstance(e, A.Sub):
        return a if b == _CERO else pliega(A.Neg(b)) if a == _CERO else A.Add(a, b.arg) if isinstance(b, A.Neg) else A.Sub(a, b)
    return b if a == _CERO else a if b == _CERO else A.Sub(a, b.arg) if isinstance(b, A.Neg) else A.Add(a, b)


def en_cero(e: A.Expr, t: str) -> A.Expr:
    """e(0), con sen(w·0) = 0 y e^(a·0) = 1."""
    def baja(n: A.Expr) -> A.Expr:
        if n == A.Sym(t):
            return _CERO
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
            return type(n)(baja(n.left), baja(n.right))
        if isinstance(n, A.Neg):
            return A.Neg(baja(n.arg))
        if isinstance(n, A.Pow):
            return A.Pow(baja(n.base), Q.limpio(reducida(baja(n.exponent))))
        if isinstance(n, A.Call):
            return Q.limpio(A.Call(n.name, tuple(reducida(baja(u)) for u in n.args)))
        return n

    return pliega(Q.limpio(baja(e)))


def particular_o_no(a: A.Expr, b: A.Expr, c: A.Expr, f: A.Expr, t: str) -> tuple[A.Expr, list[str]]:
    if Q.es_cero(f):
        return _CERO, []
    try:
        return particular(a, b, c, f, t)
    except _NoEs:
        raise UnsupportedError("los coeficientes tienen que ser cuentas de sumar, restar, multiplicar y dividir") from None


__all__ = ["en_cero", "particular", "particular_o_no", "pliega"]
