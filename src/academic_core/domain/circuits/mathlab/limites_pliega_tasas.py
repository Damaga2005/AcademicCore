# SPDX-License-Identifier: MIT
"""Plegado de raices, tasas y combinacion de exponentes, en el bloque escindido de ``limites_termino_principal.py``.

Spec: MATH_LAB ML-2 (T3), límites (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``limites_termino_principal.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _en_q_raiz, _pliega, _limpio, _raices_impares, _cero_sin_suponer, _num, _cero, _identico_cero, _mul, _combina_exp, _arg_exp, _inv, _registra_tasa, _tasa, _reagrupa_potencias, _un_paso_potencias, _parte_exponente, _opuesto, _factores, _es_potencia, _fusiona_base_constante, _fusiona_mismo_exponente, _reconstruye, _CeroAcotado, _envolvente, _cero_acotado.
"""

from __future__ import annotations

from fractions import Fraction
from functools import lru_cache

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.limites_base import (
    _FIN,
    _NOTABLES,
    _PARAMETROS,
    _SUPUESTOS,
    NoSe,
    Termino,
    U,
    W,
    _no,
    _NoCuadratico,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _en_q_raiz(e: expresiones_ast.Expr, r: list) -> tuple[Fraction, Fraction]:
    """e = a + b·√r exactly, for ONE square-free r (shared through the list ``r``)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    if isinstance(e, expresiones_ast.Num):
        return Fraction(e.value), Fraction(0)
    if isinstance(e, expresiones_ast.Neg):
        a, b = _en_q_raiz(e.arg, r)
        return -a, -b
    raiz = None
    if isinstance(e, expresiones_ast.Root) and e.degree == 2:
        raiz = e.radicand
    elif isinstance(e, expresiones_ast.Call) and e.name in ("sqrt", "raiz", "raiz2"):
        raiz = e.args[0]
    elif isinstance(e, expresiones_ast.Pow) and mvexpr_valor_exacto.exact_value(e.exponent) == Fraction(1, 2):
        raiz = e.base
    if raiz is not None:
        q = mvexpr_valor_exacto.exact_value(raiz)
        if q is None or q < 0:
            raise _NoCuadratico
        k, libre = RZ._raiz_simplificada(Fraction(q))
        if libre == 1:
            return k, Fraction(0)
        if r and r[0] != libre:
            raise _NoCuadratico
        r[:] = [libre]
        return Fraction(0), k
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        a1, b1 = _en_q_raiz(e.left, r)
        a2, b2 = _en_q_raiz(e.right, r)
        s = 1 if isinstance(e, expresiones_ast.Add) else -1
        return a1 + s * a2, b1 + s * b2
    if isinstance(e, expresiones_ast.Mul):
        a1, b1 = _en_q_raiz(e.left, r)
        a2, b2 = _en_q_raiz(e.right, r)
        rr = r[0] if r else Fraction(0)
        return a1 * a2 + b1 * b2 * rr, a1 * b2 + a2 * b1
    if isinstance(e, expresiones_ast.Div):
        a1, b1 = _en_q_raiz(e.left, r)
        a2, b2 = _en_q_raiz(e.right, r)
        rr = r[0] if r else Fraction(0)
        n = a2 * a2 - b2 * b2 * rr
        if n == 0:
            raise _NoCuadratico
        # (a1 + b1√r)(a2 − b2√r)/n
        return (a1 * a2 - b1 * b2 * rr) / n, (b1 * a2 - a1 * b2) / n
    if isinstance(e, expresiones_ast.Pow):
        k = mvexpr_valor_exacto.exact_value(e.exponent)
        if k is None or Fraction(k).denominator != 1 or abs(k) > 32:
            raise _NoCuadratico
        a, b = _en_q_raiz(e.base, r)
        ra, rb = Fraction(1), Fraction(0)
        rr = r[0] if r else Fraction(0)
        for _ in range(abs(int(k))):
            ra, rb = ra * a + rb * b * rr, ra * b + rb * a
        if k < 0:
            n = ra * ra - rb * rb * rr
            if n == 0:
                raise _NoCuadratico
            ra, rb = ra / n, -rb / n
        return ra, rb
    raise _NoCuadratico


def _pliega(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Fold exact constants: sqrt(1) → 1, 2·(1/ln 2)·(1/1) → 2/ln 2,
    1/(2·√2)² → 1/8, and anything in ℚ(√r) to a + b·√r."""
    if isinstance(e, (expresiones_ast.Num, expresiones_ast.Sym, expresiones_ast.Const)):
        return e
    if not mvexpr_walk.variables(e):
        v = mvexpr_valor_exacto.exact_value(e)
        if v is not None:
            return _num(v)
        r: list = []
        try:
            a, b = _en_q_raiz(e, r)
        except (_NoCuadratico, ZeroDivisionError):
            pass
        else:
            from academic_core.domain.circuits.mathlab import raices as RZ

            return RZ._mas_raiz(a, b, r[0] if r else Fraction(1))
    if isinstance(e, expresiones_ast.Neg):
        a = _pliega(e.arg)
        v = mvexpr_valor_exacto.exact_value(a) if not mvexpr_walk.variables(a) else None
        return _num(-v) if v is not None else (a.arg if isinstance(a, expresiones_ast.Neg) else expresiones_ast.Neg(a))
    if isinstance(e, (expresiones_ast.Mul, expresiones_ast.Div)):
        a, b = _pliega(e.left), _pliega(e.right)
        va = mvexpr_valor_exacto.exact_value(a) if not mvexpr_walk.variables(a) else None
        vb = mvexpr_valor_exacto.exact_value(b) if not mvexpr_walk.variables(b) else None
        if isinstance(e, expresiones_ast.Mul):
            if va == 1:
                return b
            if vb == 1:
                return a
            if isinstance(b, expresiones_ast.Div) and mvexpr_valor_exacto.exact_value(b.left) == 1:
                return _pliega(expresiones_ast.Div(a, b.right))
            if isinstance(a, expresiones_ast.Div) and mvexpr_valor_exacto.exact_value(a.left) == 1:
                return _pliega(expresiones_ast.Div(b, a.right))
            if isinstance(a, expresiones_ast.Div) and isinstance(b, expresiones_ast.Div):
                return expresiones_ast.Div(_pliega(expresiones_ast.Mul(a.left, b.left)), _pliega(expresiones_ast.Mul(a.right, b.right)))
            if isinstance(a, expresiones_ast.Div):
                return expresiones_ast.Div(_pliega(expresiones_ast.Mul(a.left, b)), a.right)
            if isinstance(b, expresiones_ast.Div):
                return expresiones_ast.Div(_pliega(expresiones_ast.Mul(a, b.left)), b.right)
            return expresiones_ast.Mul(a, b)
        if vb == 1:
            return a
        if isinstance(a, expresiones_ast.Div):
            return expresiones_ast.Div(a.left, _pliega(expresiones_ast.Mul(a.right, b)))
        return expresiones_ast.Div(a, b)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        return type(e)(_pliega(e.left), _pliega(e.right))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_pliega(e.base), _pliega(e.exponent))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _pliega(e.radicand))
    if isinstance(e, expresiones_ast.Call):
        args = tuple(_pliega(x) for x in e.args)
        if e.name in _NOTABLES and not mvexpr_walk.variables(args[0]):
            v = mvexpr_valor_exacto.exact_value(args[0])
            if v is not None and v in _NOTABLES[e.name]:
                return _NOTABLES[e.name][v]
        if e.name in ("abs", "valor_abs") and not mvexpr_walk.variables(args[0]):
            v = mvexpr_valor_exacto.exact_value(args[0])
            if v is not None:
                return _num(abs(v))
            r: list = []
            try:
                a, b = _en_q_raiz(args[0], r)
                valor = mvexpr_evaluacion_especiales.valor_real(args[0], {})
                if valor is not None:
                    return _pliega(args[0] if valor >= 0 else expresiones_ast.Neg(args[0]))
            except (_NoCuadratico, ZeroDivisionError):
                pass
            valor = mvexpr_evaluacion_especiales.valor_real(args[0], {})
            if valor is not None and abs(valor) > 1e-12:
                return args[0] if valor > 0 else _pliega(expresiones_ast.Neg(args[0]))
        # ln(e^k) = k, e^(ln k) = k (k > 0)
        if e.name in ("ln", "log") and len(args) == 1 and isinstance(args[0], expresiones_ast.Call) \
                and args[0].name == "exp":
            return args[0].args[0]
        if e.name == "exp" and isinstance(args[0], expresiones_ast.Call) and args[0].name in ("ln", "log"):
            v = mvexpr_evaluacion_especiales.valor_real(args[0].args[0], {}) if not mvexpr_walk.variables(args[0]) else None
            if v is not None and v > 0:
                return args[0].args[0]
        return expresiones_ast.Call(e.name, args)
    return e


_ATOMICOS_LIMPIO = (expresiones_ast.Num, expresiones_ast.Sym, expresiones_ast.Const)


@lru_cache(maxsize=8192)
def _limpio_puro(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import calculators as K

    e = _raices_impares(_pliega(e))
    try:
        r = K._presentable(e, Trace())
    except Exception:  # noqa: BLE001
        return e
    return r if len(mvexpr_presentacion.text(r)) <= len(mvexpr_presentacion.text(e)) else e


def _limpio(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    if _FIN[0] is not None:
        import time

        if time.monotonic() > _FIN[0]:
            raise NoSe("el cálculo del límite excede el tiempo máximo: no sé darlo exacto")

    if type(e) in _ATOMICOS_LIMPIO:
        return e
    return _limpio_puro(e)


def _raices_impares(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """1^q = 1 and c^(p/n) with c < 0, n odd (real root): (−1)^p·|c|^(p/n),
    exact when |c| is a perfect n-th power (∛(−8) = −2)."""
    if isinstance(e, expresiones_ast.Pow):
        b, x = _raices_impares(e.base), _raices_impares(e.exponent)
        c, q = mvexpr_valor_exacto.exact_value(b), mvexpr_valor_exacto.exact_value(x)
        if c is not None and Fraction(c) == 1:
            return expresiones_ast.Num(Fraction(1))
        if c is not None and q is not None and Fraction(c) < 0 and Fraction(q).denominator % 2:
            c, q = Fraction(c), Fraction(q)
            m = expresiones_ast.Pow(expresiones_ast.Num(-c), expresiones_ast.Num(q)) if q > 0 else expresiones_ast.Pow(expresiones_ast.Num(-c), _num(q))
            raiz = (mvexpr_valor_exacto._exact_root(-c, q.denominator) if q > 0 else None)
            if raiz is not None:
                m = expresiones_ast.Num(raiz ** q.numerator)
            return expresiones_ast.Neg(m) if q.numerator % 2 else m
        return expresiones_ast.Pow(b, x)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_raices_impares(e.left), _raices_impares(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_raices_impares(e.arg))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_raices_impares(a) for a in e.args))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _raices_impares(e.radicand))
    return e


def _cero_sin_suponer(e: expresiones_ast.Expr) -> bool:
    """``_cero`` para una comprobación auxiliar (una etiqueta, una comparación).

    Con un parámetro, ``_cero`` anota «e ≠ 0» como supuesto del resultado, y
    ``limite_con_parametro`` lo convierte en un caso aparte. Eso solo vale para los
    coeficientes de los que depende el límite: preguntar si la base vale 1 para
    nombrar la indeterminación no hace que (aˣ − 1)/x cambie en a = e.
    """
    n = len(_SUPUESTOS)
    try:
        return _cero(e)
    finally:
        del _SUPUESTOS[n:]


_NUM_ZERO = expresiones_ast.Num(Fraction(0))


def _num(q) -> expresiones_ast.Expr:
    if type(q) is not Fraction:
        q = Fraction(q)
    n = q._numerator
    if not n:
        return _NUM_ZERO
    if n > 0:
        return expresiones_ast.Num(q)
    return expresiones_ast.Neg(expresiones_ast.Num(-q))


def _cero(e: expresiones_ast.Expr) -> bool:
    if _PARAMETROS and (mvexpr_walk.variables(e) & _PARAMETROS) and not (mvexpr_walk.variables(e) & {W, U}):
        _SUPUESTOS.append(e)
        return False
    v = mvexpr_valor_exacto.exact_value(e)
    if v is not None:
        return v == 0
    if mvexpr_walk.variables(e):
        return False
    z = mvexpr_evaluacion_especiales.evaluate(e)
    return z is not None and abs(z) < 1e-13


def _identico_cero(e: expresiones_ast.Expr) -> bool:
    """Exactly 0 as an element of the polynomial ring over its atoms (w − 1·w,
    ln w − ln w); a sampled «looks like 0» never counts."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        if P.is_zero(P.as_poly(e)):
            return True
    except Exception:  # noqa: BLE001
        pass
    for var in mvexpr_walk.variables(e):
        try:
            razon = P.as_ratio(e, var)
        except Exception:  # noqa: BLE001
            razon = None
        if razon is not None:
            return P.is_zero(razon.numerator)
    return _cero(_limpio(e))


def _mul(a: Termino, b: Termino) -> Termino:
    if a.sup and b.sup:
        raise _no("producto de dos exponenciales de crecimiento superlineal con "
                  "distinto exponente: sus ritmos no se comparan en la escala "
                  "(q, p, r, s). Si los exponentes se compensan, la combinación "
                  "exp(g1)·exp(g2) = exp(g1+g2) ya la hizo _combina_exp antes")
    _registra_tasa(a.q + b.q, _tasa(a.q, expresiones_ast.Add, b.q))
    return Termino(_limpio(expresiones_ast.Mul(a.c, b.c)), a.p + b.p, a.q + b.q, a.r + b.r,
                   a.sup or b.sup, a.s + b.s)


def _combina_exp(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """exp(g1)·exp(g2) → exp(g1+g2), exp(g1)/exp(g2) → exp(g1−g2), recursivo.

    Es lo que permite que e^(x²)·e^(−x²) se lea como exp(0) = 1 en vez de
    como «dos superexponenciales que no se comparan»: la compensación se hace
    en la expresión exacta, antes de comparar órdenes.
    """
    if isinstance(e, expresiones_ast.Mul):
        izq, der = _combina_exp(e.left), _combina_exp(e.right)
        g1 = _arg_exp(izq)
        g2 = _arg_exp(der)
        if g1 is not None and g2 is not None:
            return expresiones_ast.Call("exp", (_limpio(expresiones_ast.Add(g1, g2)),))
        return expresiones_ast.Mul(izq, der) if (izq is not e.left or der is not e.right) else e
    if isinstance(e, expresiones_ast.Div):
        izq, der = _combina_exp(e.left), _combina_exp(e.right)
        g1 = _arg_exp(izq)
        g2 = _arg_exp(der)
        if g1 is not None and g2 is not None:
            return expresiones_ast.Call("exp", (_limpio(expresiones_ast.Sub(g1, g2)),))
        return expresiones_ast.Div(izq, der) if (izq is not e.left or der is not e.right) else e
    if isinstance(e, expresiones_ast.Neg):
        arg = _combina_exp(e.arg)
        return expresiones_ast.Neg(arg) if arg is not e.arg else e
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        izq, der = _combina_exp(e.left), _combina_exp(e.right)
        return type(e)(izq, der) if (izq is not e.left or der is not e.right) else e
    if isinstance(e, expresiones_ast.Pow):
        base, expo = _combina_exp(e.base), _combina_exp(e.exponent)
        return expresiones_ast.Pow(base, expo) if (base is not e.base or expo is not e.exponent) else e
    if isinstance(e, expresiones_ast.Call):
        args = tuple(_combina_exp(x) for x in e.args)
        return expresiones_ast.Call(e.name, args) if any(x is not y for x, y in zip(args, e.args)) else e
    return e


def _arg_exp(e: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    if isinstance(e, expresiones_ast.Call) and e.name == "exp" and len(e.args) == 1:
        return e.args[0]
    return None


def _inv(a: Termino) -> Termino:
    if isinstance(a, _CeroAcotado):
        raise _no("inverso de un término oscilante que tiende a 0: puede no tener límite")
    _registra_tasa(-a.q, _tasa(a.q, expresiones_ast.Neg))
    return Termino(_limpio(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), a.c)), -a.p, -a.q, -a.r, -a.sup,
                   -a.s)


#: e^(q·w) con q irracional (2^w: q = ln 2) se compara por una Fraction cercana, pero
#: su valor exacto vive aquí; sin él, ln(3^w)/w daba «4947709893870347/4503599627370496»
#: como si fuera exacto (auditoría 2026-10-12)
_TASAS: dict[Fraction, expresiones_ast.Expr] = {}


def _registra_tasa(q: Fraction, exacta: expresiones_ast.Expr | None) -> None:
    if exacta is not None and q.denominator >= 10 ** 6:
        _TASAS[q] = exacta


def _tasa(q: Fraction, op=None, otra: Fraction | None = None) -> expresiones_ast.Expr | None:
    """Exact expression of the rate q (None if only the float approximation is known)."""
    def una(v: Fraction):
        if v.denominator < 10 ** 6:
            return _num(v)
        return _TASAS.get(v)
    a = una(q)
    if a is None:
        return None
    if op is None:
        return a
    if otra is None:
        return _limpio(op(a))
    b = una(otra)
    return None if b is None else _limpio(op(a, b))


def _reagrupa_potencias(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """a^(E+k)/a^E → a^k y P^E/Q^E → (P/Q)^E, a punto fijo y verificado.

    Es lo que deja que n^n/(n+1)^(n+1) se lea como 1/((n+1)·(1+1/n)^n)
    en vez de como un cociente de dos superexponenciales: la comparación
    de e^g1 frente a e^g2 con g1 − g2 ~ ln n no cabe en la escala
    (q, p, r, s), pero la forma (1+1/n)^n sí, porque es 1^∞ con
    g·ln f exacto. Cada reescritura es una identidad algebraica exacta
    (a^(b+c) = a^b·a^c para a > 0, que aquí vale eventualmente) y se
    comprueba numéricamente antes de usarse.
    """
    for _ in range(10):
        nuevo = _un_paso_potencias(e)
        if mvexpr_presentacion.text(nuevo) == mvexpr_presentacion.text(e):
            return e
        e = nuevo
    return e


def _un_paso_potencias(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    e = _parte_exponente(e)
    nums, dens = _factores(e)
    nums = _fusiona_base_constante(nums, 1)
    dens = _fusiona_base_constante(dens, -1)
    nums, dens = _fusiona_mismo_exponente(nums, dens)
    return _reconstruye(nums, dens)


def _parte_exponente(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """P^(E+k) → P^E·P^k con k constante (misma forma para E−k)."""
    if isinstance(e, expresiones_ast.Pow) and not mvexpr_walk.depends(e.exponent, W):
        return e
    if isinstance(e, expresiones_ast.Pow) and mvexpr_walk.depends(e.exponent, W):
        base, expo = e.base, e.exponent
        if isinstance(expo, (expresiones_ast.Add, expresiones_ast.Sub)):
            const = expo.right if not mvexpr_walk.depends(expo.right, W) else None
            resto = expo.left if const is not None else None
            if const is not None and resto is not None and not _cero(const):
                extra = expresiones_ast.Pow(base, const)
                if isinstance(expo, expresiones_ast.Sub):
                    return expresiones_ast.Div(expresiones_ast.Pow(base, resto), expresiones_ast.Pow(base, _opuesto(const)))
                return expresiones_ast.Mul(expresiones_ast.Pow(base, resto), extra)
        return e
    if isinstance(e, expresiones_ast.Mul):
        return expresiones_ast.Mul(_parte_exponente(e.left), _parte_exponente(e.right))
    if isinstance(e, expresiones_ast.Div):
        return expresiones_ast.Div(_parte_exponente(e.left), _parte_exponente(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_parte_exponente(e.arg))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        return type(e)(_parte_exponente(e.left), _parte_exponente(e.right))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_parte_exponente(x) for x in e.args))
    return e


def _opuesto(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    return expresiones_ast.Neg(e)


def _factores(e: expresiones_ast.Expr) -> tuple[list, list]:
    if isinstance(e, expresiones_ast.Mul):
        a1, b1 = _factores(e.left)
        a2, b2 = _factores(e.right)
        return a1 + a2, b1 + b2
    if isinstance(e, expresiones_ast.Div):
        a1, b1 = _factores(e.left)
        a2, b2 = _factores(e.right)
        return a1 + b2, b1 + a2
    return [e], []


def _es_potencia(f) -> tuple | None:
    if isinstance(f, expresiones_ast.Pow):
        return f.base, f.exponent
    return None


def _fusiona_base_constante(factores: list, _lado: int) -> list:
    """C^E1·C^E2 → C^(E1+E2) con C constante (mismo texto)."""
    grupos: dict[str, list] = {}
    resto = []
    for f in factores:
        p = _es_potencia(f)
        if p is not None and not mvexpr_walk.depends(p[0], W):
            grupos.setdefault(mvexpr_presentacion.text(_limpio(p[0])), []).append(p)
        else:
            resto.append(f)
    salida = list(resto)
    for _, pares in grupos.items():
        if len(pares) == 1:
            salida.append(expresiones_ast.Pow(pares[0][0], pares[0][1]))
            continue
        base = pares[0][0]
        expo = pares[0][1]
        for _, e2 in pares[1:]:
            expo = _limpio(expresiones_ast.Add(expo, e2))
        salida.append(expresiones_ast.Pow(base, expo))
    return salida


def _fusiona_mismo_exponente(nums: list, dens: list) -> tuple[list, list]:
    """P^E/Q^E → (P/Q)^E con E idéntico (mismo texto); el resto se conserva."""
    def clave_exp(f) -> str | None:
        p = _es_potencia(f)
        if p is not None and mvexpr_walk.depends(p[1], W):
            return mvexpr_presentacion.text(_limpio(p[1]))
        return None

    usados_num, usados_den = set(), set()
    nuevos_num: list = []
    por_exp_den: dict[str, list] = {}
    for j, f in enumerate(dens):
        c = clave_exp(f)
        if c is not None:
            por_exp_den.setdefault(c, []).append(j)
    for i, f in enumerate(nums):
        c = clave_exp(f)
        if c is None or c not in por_exp_den or not por_exp_den[c]:
            continue
        j = por_exp_den[c].pop(0)
        usados_num.add(i)
        usados_den.add(j)
        pn, pd = _es_potencia(f), _es_potencia(dens[j])
        nuevos_num.append(expresiones_ast.Pow(_limpio(expresiones_ast.Div(pn[0], pd[0])), pn[1]))
    nuevos_den = []
    for i, f in enumerate(nums):
        if i not in usados_num and clave_exp(f) is None:
            nuevos_num.append(f)
    for i, f in enumerate(nums):
        if i not in usados_num and clave_exp(f) is not None:
            nuevos_num.append(f)
    for j, f in enumerate(dens):
        if j not in usados_den:
            nuevos_den.append(f)
    return nuevos_num, nuevos_den


def _reconstruye(nums: list, dens: list) -> expresiones_ast.Expr:
    total = None
    for f in nums:
        total = f if total is None else expresiones_ast.Mul(total, f)
    for f in dens:
        if total is None:
            total = expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), f)
        else:
            total = expresiones_ast.Div(total, f)
    return total if total is not None else expresiones_ast.Num(Fraction(1))


class _CeroAcotado(Termino):
    """bounded × vanishing: its limit is 0 but it has no principal term.

    Guarda la ENVOLVENTE (el término que tiende a 0 y multiplica a lo
    acotado): t²·sin(1/t) es «acotada · t²», y dividir entre t deja
    «acotada · t», que sigue tendiendo a 0. Una envolvente fija (1/w) hacía
    que t²·sin(1/t)/t diese 1.
    """


def _envolvente(t: Termino) -> Termino:
    if isinstance(t, _CeroAcotado):
        return Termino(t.c, t.p, t.q, t.r, t.sup, t.s)
    return t


def _cero_acotado(t: Termino) -> "_CeroAcotado":
    return _CeroAcotado(t.c, t.p, t.q, t.r, t.sup, t.s)


_CERO_ACOTADO = _CeroAcotado(expresiones_ast.Num(Fraction(1)), Fraction(-1), Fraction(0), Fraction(0))
