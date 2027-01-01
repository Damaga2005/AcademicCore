# SPDX-License-Identifier: MIT
"""Series truncadas, termino principal, cambio a infinito, logaritmo, puiseux y parametro, en el bloque escindido de ``limites_termino_principal.py``.

Spec: MATH_LAB ML-2 (T3), límites (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``limites_termino_principal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: principal, Limite, limite, comprobacion_numerica, Caso, limite_con_parametro.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.limites_base import (
    _FIN,
    _PARAMETROS,
    _SUPUESTOS,
    ACOTADA,
    OSCILA,
    SEGUNDOS,
    TERMINOS,
    Acotada,
    NecesitaSigno,
    NoSe,
    Oscila,
    Termino,
    U,
    W,
    _error,
    _no,
)
from academic_core.domain.circuits.mathlab.limites_pliega_tasas import (
    _CERO_ACOTADO,
    _cero,
    _cero_acotado,
    _cero_sin_suponer,
    _CeroAcotado,
    _combina_exp,
    _envolvente,
    _identico_cero,
    _inv,
    _limpio,
    _mul,
    _num,
    _reagrupa_potencias,
    _registra_tasa,
    _tasa,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


@dataclass(frozen=True)
class _Serie:
    m: int
    c: tuple[expresiones_ast.Expr, ...]


_CERO_AST = expresiones_ast.Num(Fraction(0))
_Q_ZERO = Fraction(0)
_Q_ONE = Fraction(1)
_Q_NEG_ONE = Fraction(-1)


def _exact_q(e: expresiones_ast.Expr) -> Fraction | None:
    """Devuelve el ``Fraction`` exacto si ``e`` es ``Num(q)`` o ``Neg(Num(q))``."""
    t = type(e)
    if t is expresiones_ast.Num:
        return e.value
    if t is expresiones_ast.Neg and type(e.arg) is expresiones_ast.Num:
        return -e.arg.value
    return None


def _s(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    return _limpio(e)


def _sm(a, b):
    qa, qb = _exact_q(a), _exact_q(b)
    if qa is not None:
        if qb is not None:
            return _num(qa * qb)
        if not qa:
            return _CERO_AST
        if qa == _Q_ONE:
            return b
        if qa == _Q_NEG_ONE:
            return _s(expresiones_ast.Neg(b))
    elif qb is not None:
        if not qb:
            return _CERO_AST
        if qb == _Q_ONE:
            return a
        if qb == _Q_NEG_ONE:
            return _s(expresiones_ast.Neg(a))
    return _s(expresiones_ast.Mul(a, b))


def _sa(a, b):
    qa, qb = _exact_q(a), _exact_q(b)
    if qa is not None:
        if qb is not None:
            return _num(qa + qb)
        if not qa:
            return b
    elif qb is not None and not qb:
        return a
    return _s(expresiones_ast.Add(a, b))


def _constante(k: expresiones_ast.Expr, n: int) -> _Serie:
    return _Serie(0, (k,) + (_CERO_AST,) * (n - 1))


def _normaliza(m: int, c: list) -> _Serie | None:
    j = 0
    while j < len(c) and _cero(c[j]):
        j += 1
    if j == len(c):
        # all known coefficients vanish: that is not a proof of 0, ask for more terms
        raise _no("hace falta más precisión en la serie (cancelación profunda)")
    return _Serie(m + j, tuple(c[j:]))


def _s_mul(a: _Serie, b: _Serie) -> _Serie:
    n = min(len(a.c), len(b.c))
    ac, bc = a.c, b.c
    qa = [_exact_q(ac[i]) for i in range(n)]
    qb = [_exact_q(bc[i]) for i in range(n)]
    c = []
    for k in range(n):
        acc_q = _Q_ZERO
        sym = None
        for i in range(k + 1):
            qi = qa[i]
            if qi is not None and not qi._numerator:
                continue
            j = k - i
            qj = qb[j]
            if qj is not None and not qj._numerator:
                continue
            if qi is not None and qj is not None:
                acc_q += qi * qj
                continue
            if qi is not None and qi._denominator == 1 and qi._numerator == 1:
                term = bc[j]
            elif qj is not None and qj._denominator == 1 and qj._numerator == 1:
                term = ac[i]
            elif qi is not None and qi._denominator == 1 and qi._numerator == -1:
                term = expresiones_ast.Neg(bc[j])
            elif qj is not None and qj._denominator == 1 and qj._numerator == -1:
                term = expresiones_ast.Neg(ac[i])
            else:
                term = expresiones_ast.Mul(ac[i], bc[j])
            sym = term if sym is None else expresiones_ast.Add(sym, term)
        if sym is None:
            c.append(_CERO_AST if not acc_q._numerator else _num(acc_q))
        else:
            t = sym if not acc_q._numerator else expresiones_ast.Add(_num(acc_q), sym)
            c.append(_s(t))
    return _Serie(a.m + b.m, tuple(c))


def _s_inv(a: _Serie) -> _Serie:
    ac = a.c
    n = len(ac)
    qa = [_exact_q(ac[i]) for i in range(n)]
    qa0 = qa[0]
    if qa0 is not None and qa0:
        qb0: Fraction | None = _Q_ONE / qa0
        b0 = _num(qb0)
    else:
        qb0 = None
        b0 = _s(expresiones_ast.Div(expresiones_ast.Num(_Q_ONE), ac[0]))
    b = [b0]
    qb: list[Fraction | None] = [qb0]
    for k in range(1, n):
        acc_q = _Q_ZERO
        sym = None
        for i in range(1, k + 1):
            qi = qa[i]
            if qi is not None and not qi:
                continue
            j = k - i
            qj = qb[j]
            if qj is not None and not qj:
                continue
            if qi is not None and qj is not None:
                acc_q += qi * qj
                continue
            if qi == _Q_ONE:
                term = b[j]
            elif qj == _Q_ONE:
                term = ac[i]
            elif qi == _Q_NEG_ONE:
                term = expresiones_ast.Neg(b[j])
            elif qj == _Q_NEG_ONE:
                term = expresiones_ast.Neg(ac[i])
            else:
                term = expresiones_ast.Mul(ac[i], b[j])
            sym = term if sym is None else expresiones_ast.Add(sym, term)
        if sym is None:
            if not acc_q:
                b.append(_CERO_AST)
                qb.append(_Q_ZERO)
            elif qb0 is not None:
                qbk = -qb0 * acc_q
                b.append(_num(qbk))
                qb.append(qbk)
            else:
                bk = _s(expresiones_ast.Neg(expresiones_ast.Mul(b0, _num(acc_q))))
                b.append(bk)
                qb.append(_exact_q(bk))
        else:
            t = sym if not acc_q else expresiones_ast.Add(_num(acc_q), sym)
            bk = _s(expresiones_ast.Neg(expresiones_ast.Mul(b0, t)))
            b.append(bk)
            qb.append(_exact_q(bk))
    return _Serie(-a.m, tuple(b))


def _s_add(a: _Serie | None, b: _Serie | None) -> _Serie | None:
    if a is None:
        return b
    if b is None:
        return a
    m = min(a.m, b.m)
    la, lb = len(a.c) + a.m - m, len(b.c) + b.m - m
    n = min(la, lb)
    A = [_CERO_AST] * (a.m - m) + list(a.c)
    B = [_CERO_AST] * (b.m - m) + list(b.c)
    return _normaliza(m, [_sa(A[k], B[k]) for k in range(n)])


def _s_neg(a: _Serie | None) -> _Serie | None:
    if a is None:
        return None
    out = []
    for x in a.c:
        qx = _exact_q(x)
        out.append(_num(-qx) if qx is not None else _s(expresiones_ast.Neg(x)))
    return _Serie(a.m, tuple(out))


def _binomial(q: Fraction, k: int) -> Fraction:
    r = Fraction(1)
    for i in range(k):
        r = r * (q - i) / (i + 1)
    return r


def _s_compone(coefs_f: list[expresiones_ast.Expr], t: _Serie | None, n: int) -> _Serie | None:
    """Σ fₖ·tᵏ with t = O(u) (t.m ≥ 1)."""
    total = _constante(coefs_f[0], n) if not _cero(coefs_f[0]) else None
    if t is None:
        return total if total is not None else None
    potencia = None
    # Precisión absoluta: los términos omitidos de f (k ≥ len(coefs_f)) son
    # O(t^k) = O(u^(k·t.m)). Antes el resultado conservaba coeficientes más allá de
    # esa potencia, rellenos con 0: sen(u) con n = 3 daba u + 0·u² + 0·u³, y
    # sen(u)/u⁴ perdía su −1/6·u⁻¹ (auditoría 2026-12-07).
    limite = min(n, len(coefs_f)) * t.m
    for k in range(1, min(n, len(coefs_f))):
        potencia = t if potencia is None else _s_mul(potencia, t)
        if potencia.m >= n + (total.m if total else 0) + 2:
            limite = min(limite, potencia.m)
            break
        if _cero(coefs_f[k]):
            continue
        termino = _Serie(potencia.m, tuple(_sm(coefs_f[k], x) for x in potencia.c))
        total = _s_add(total, termino) if total is not None else _normaliza(termino.m,
                                                                           list(termino.c))
    if total is None:
        return None
    conocidos = limite - total.m
    if conocidos <= 0:
        raise _no("hace falta más precisión en la serie (composición)")
    return _Serie(total.m, total.c[:conocidos]) if conocidos < len(total.c) else total


def _s_pot(a: _Serie, q: Fraction, n: int) -> _Serie:
    """(c₀u^m(1 + t))^q, with c₀ > 0 unless q is an integer."""
    if (a.m * q).denominator != 1:
        # Señal de delegación, no un «no implementado»: el envoltorio _laurent
        # rehace la serie con U = s^d (la misma sustitución de _puiseux).
        raise _no(f"Puiseux: orden {a.m}·{q} no entero; rehacer con U = s^d")
    c0 = a.c[0]
    negativo = q.denominator != 1 and (mvexpr_evaluacion_especiales.valor_real(c0, {}) or 0) < 0
    if q.denominator != 1 and (mvexpr_evaluacion_especiales.valor_real(c0, {}) or 0) == 0:
        raise _error("UNDEFINED", "raíz de una cantidad nula cerca del punto")
    if negativo and q.denominator % 2 == 0:
        raise _error("UNDEFINED", "raíz de una cantidad negativa cerca del punto")
    t = _Serie(1, tuple(_s(expresiones_ast.Div(x, c0)) for x in a.c[1:])) if len(a.c) > 1 else None
    coefs = [expresiones_ast.Num(_binomial(q, k)) for k in range(n)]
    uno_mas_t = _s_compone(coefs, t, min(n, len(a.c)))
    if negativo:
        # raíz impar: (c₀)^q = (−1)^p·|c₀|^q
        absoluto = _s(expresiones_ast.Neg(c0))
        c0q = expresiones_ast.Num(Fraction(1)) if mvexpr_valor_exacto.exact_value(absoluto) == 1 else \
            _s(expresiones_ast.Pow(absoluto, _num(q)))
        if q.numerator % 2:
            c0q = _s(expresiones_ast.Neg(c0q))
    else:
        c0q = _s(expresiones_ast.Pow(c0, _num(q)))
    return _Serie(int(a.m * q) + uno_mas_t.m, tuple(_sm(c0q, x) for x in uno_mas_t.c))


_REESCRITURAS = {
    "tan": lambda z: expresiones_ast.Div(expresiones_ast.Call("sin", (z,)), expresiones_ast.Call("cos", (z,))),
    "cot": lambda z: expresiones_ast.Div(expresiones_ast.Call("cos", (z,)), expresiones_ast.Call("sin", (z,))),
    "sec": lambda z: expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expresiones_ast.Call("cos", (z,))),
    "csc": lambda z: expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expresiones_ast.Call("sin", (z,))),
    "tanh": lambda z: expresiones_ast.Div(expresiones_ast.Call("sinh", (z,)), expresiones_ast.Call("cosh", (z,))),
    # acosh no tenía regla: ln(z + √(z² − 1)) vale en todo su dominio (z ≥ 1)
    "acosh": lambda z: expresiones_ast.Call("ln", (expresiones_ast.Add(z, expresiones_ast.Root(2, expresiones_ast.Sub(
        expresiones_ast.Pow(z, expresiones_ast.Num(Fraction(2))), expresiones_ast.Num(Fraction(1))))),)),
}


def _taylor_conocido(nombre: str, a0: expresiones_ast.Expr, n: int) -> list[expresiones_ast.Expr] | None:
    """Coeficientes de tabla (sin derivar n veces, que hace crecer las expresiones):
    sen, cos, exp, senh, cosh en cualquier a₀; atan, asen, atanh, asenh y tan en 0;
    ln en 1."""
    cero = mvexpr_valor_exacto.exact_value(a0) == 0 and not mvexpr_walk.variables(a0)
    fact = [1]
    for k in range(1, n + 1):
        fact.append(fact[-1] * k)
    out: list[expresiones_ast.Expr] = []
    if nombre in ("sin", "cos"):
        s_, c_ = _s(expresiones_ast.Call("sin", (a0,))), _s(expresiones_ast.Call("cos", (a0,)))
        ciclo = [s_, c_, _s(expresiones_ast.Neg(s_)), _s(expresiones_ast.Neg(c_))] if nombre == "sin" else \
            [c_, _s(expresiones_ast.Neg(s_)), _s(expresiones_ast.Neg(c_)), s_]
        return [_s(expresiones_ast.Div(ciclo[k % 4], expresiones_ast.Num(Fraction(fact[k])))) for k in range(n)]
    if nombre == "exp":
        ea = _s(expresiones_ast.Call("exp", (a0,)))
        return [_s(expresiones_ast.Div(ea, expresiones_ast.Num(Fraction(fact[k])))) for k in range(n)]
    if nombre in ("sinh", "cosh"):
        sh, ch = _s(expresiones_ast.Call("sinh", (a0,))), _s(expresiones_ast.Call("cosh", (a0,)))
        par = [sh, ch] if nombre == "sinh" else [ch, sh]
        return [_s(expresiones_ast.Div(par[k % 2], expresiones_ast.Num(Fraction(fact[k])))) for k in range(n)]
    if nombre in ("ln", "log") and mvexpr_valor_exacto.exact_value(a0) == 1 and not mvexpr_walk.variables(a0):
        return [expresiones_ast.Num(Fraction(0))] + [expresiones_ast.Num(Fraction((-1) ** (k + 1), k))
                                        for k in range(1, n)]
    if not cero:
        return None
    if nombre in ("atan", "atanh"):
        for k in range(n):
            j = (k - 1) // 2
            out.append(expresiones_ast.Num(Fraction(0) if k % 2 == 0 else
                              Fraction((-1) ** j if nombre == "atan" else 1, k)))
        return out
    if nombre in ("asin", "asinh"):
        for k in range(n):
            if k % 2 == 0:
                out.append(expresiones_ast.Num(Fraction(0)))
                continue
            j = (k - 1) // 2
            c = Fraction(fact[2 * j] if 2 * j <= n else math.factorial(2 * j),
                         4 ** j * math.factorial(j) ** 2 * (2 * j + 1))
            out.append(expresiones_ast.Num(c * ((-1) ** j if nombre == "asinh" else 1)))
        return out
    if nombre == "tan":
        tabla = [Fraction(0), Fraction(1), Fraction(0), Fraction(1, 3), Fraction(0),
                 Fraction(2, 15), Fraction(0), Fraction(17, 315), Fraction(0),
                 Fraction(62, 2835), Fraction(0), Fraction(1382, 155925), Fraction(0),
                 Fraction(21844, 6081075), Fraction(0), Fraction(929569, 638512875)]
        if n <= len(tabla):
            return [expresiones_ast.Num(c) for c in tabla[:n]]
    return None


def _taylor_funcion(nombre: str, a0: expresiones_ast.Expr, n: int) -> list[expresiones_ast.Expr]:
    """fₖ = f⁽ᵏ⁾(a₀)/k!, each one checked to exist."""
    conocido = _taylor_conocido(nombre, a0, n)
    if conocido is not None:
        return conocido
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    z = "_z"
    f: expresiones_ast.Expr = expresiones_ast.Call(nombre, (expresiones_ast.Sym(z),))
    salida = []
    factorial = 1
    for k in range(n):
        if k:
            f = _s(DM.differentiate(f, z))
            factorial *= k
        valor = _s(expresiones_ast.Div(mvexpr_walk.substitute(f, z, a0), expresiones_ast.Num(Fraction(factorial))))
        v = mvexpr_evaluacion_especiales.evaluate(valor)
        if v is None or not math.isfinite(abs(v)) or abs(v) > 1e12:
            raise _no(f"{nombre} no es analítica en {mvexpr_presentacion.text(a0)}: sin serie de Laurent")
        salida.append(valor)
    return salida


def _laurent_rec(e: expresiones_ast.Expr, n: int = TERMINOS, var: str = U) -> _Serie | None:
    """Serie de Laurent truncada de ``e`` alrededor de 0 en ``var`` (U por omisión).
    Los coeficientes son exactos: v^m·(c₀+…+c_{n−1}v^{n−1}). Un orden no
    entero levanta la señal «Puiseux» que atiende el envoltorio ``_laurent``."""
    if not mvexpr_walk.depends(e, var):
        return None if _cero(e) else _constante(_s(e), n)
    if isinstance(e, expresiones_ast.Sym):
        return _Serie(1, (expresiones_ast.Num(Fraction(1)),) + (expresiones_ast.Num(Fraction(0)),) * (n - 1))
    if isinstance(e, expresiones_ast.Neg):
        return _s_neg(_laurent_rec(e.arg, n, var))
    if isinstance(e, expresiones_ast.Mul):
        a, b = _laurent_rec(e.left, n, var), _laurent_rec(e.right, n, var)
        return None if a is None or b is None else _s_mul(a, b)
    if isinstance(e, expresiones_ast.Div):
        a, b = _laurent_rec(e.left, n, var), _laurent_rec(e.right, n, var)
        if b is None:
            raise _error("UNDEFINED", "división por algo idénticamente 0")
        return None if a is None else _s_mul(a, _s_inv(b))
    if isinstance(e, expresiones_ast.Add):
        return _s_add(_laurent_rec(e.left, n, var), _laurent_rec(e.right, n, var))
    if isinstance(e, expresiones_ast.Sub):
        return _s_add(_laurent_rec(e.left, n, var), _s_neg(_laurent_rec(e.right, n, var)))
    if isinstance(e, (expresiones_ast.Pow, expresiones_ast.Root)) or (isinstance(e, expresiones_ast.Call) and
                                            e.name in ("sqrt", "raiz", "raiz2")):
        if isinstance(e, expresiones_ast.Pow):
            base, expo = e.base, e.exponent
        elif isinstance(e, expresiones_ast.Root):
            base, expo = e.radicand, expresiones_ast.Num(Fraction(1, e.degree))
        else:
            base, expo = e.args[0], expresiones_ast.Num(Fraction(1, 2))
        if mvexpr_walk.depends(expo, var):
            return _laurent_rec(expresiones_ast.Call("exp", (expresiones_ast.Mul(expo, expresiones_ast.Call("ln", (base,))),)), n, var)
        q = mvexpr_valor_exacto.exact_value(expo)
        a = _laurent_rec(base, n, var)
        if q is None:
            raise _no(f"exponente no racional en {mvexpr_presentacion.text(e)}")
        if a is None:
            if q > 0:
                return None
            raise _error("UNDEFINED", f"{mvexpr_presentacion.text(e)}: 0 elevado a un exponente ≤ 0")
        return _s_pot(a, Fraction(q), n)
    if isinstance(e, expresiones_ast.Call):
        if e.name in _REESCRITURAS:
            return _laurent_rec(_REESCRITURAS[e.name](e.args[0]), n, var)
        if e.name in ("log",) or len(e.args) != 1:
            raise _no(f"no sé desarrollar {mvexpr_presentacion.text(e)}")
        a = _laurent_rec(e.args[0], n, var)
        if a is not None and a.m < 0:
            raise _no(f"{e.name} de algo que tiende a infinito: fuera de las series")
        if a is None or a.m > 0:
            a0, t = expresiones_ast.Num(Fraction(0)), a
        else:
            a0 = a.c[0]
            t = _normaliza(1, list(a.c[1:])) if len(a.c) > 1 else None
        if e.name in ("abs", "valor_abs"):
            v = mvexpr_evaluacion_especiales.valor_real(a0, {}) if a is not None and a.m == 0 else None
            if v is None or v == 0:
                raise _no("|·| en un cero de su argumento")
            return a if v > 0 else _s_neg(a)
        coefs = _taylor_funcion(e.name, a0, min(n, len(a.c) if a else n))
        return _s_compone(coefs, t, min(n, len(a.c) if a else n))
    raise _no(f"no sé desarrollar {mvexpr_presentacion.text(e)}")


def _indices_puiseux(e: expresiones_ast.Expr) -> set[int]:
    """Denominadores de las potencias fraccionarias de ``e`` en U."""
    indices: set[int] = set()

    def busca(n):
        if isinstance(n, expresiones_ast.Pow):
            q = mvexpr_valor_exacto.exact_value(n.exponent)
            if q is not None and mvexpr_walk.depends(n.base, U):
                qf = Fraction(q)
                if qf.denominator > 1:
                    indices.add(qf.denominator)
        if isinstance(n, expresiones_ast.Root) and mvexpr_walk.depends(n.radicand, U):
            indices.add(n.degree)
        if isinstance(n, expresiones_ast.Call) and n.name in ("sqrt", "raiz", "raiz2") \
                and len(n.args) == 1 and mvexpr_walk.depends(n.args[0], U):
            indices.add(2)
        for h in _hijos_l(n):
            busca(h)

    busca(e)
    return indices


def _laurent(e: expresiones_ast.Expr, n: int = TERMINOS, var: str = U,
             minimo: int | None = None) -> _Serie | None:
    """Serie de ``e`` con ``n`` coeficientes **todos exactos** desde el orden.

    Las composiciones recortan los coeficientes que no conocen (ver
    ``_s_compone``); aquí se piden más términos internos hasta tener ``n``, y si no
    se llega se falla cerrado en vez de rellenar con ceros. Con ``minimo`` basta
    con esa cantidad de coeficientes exactos (el término principal solo usa el
    primero): se calcula con ``n`` términos internos y solo se reintenta si no se
    llega al mínimo."""
    return _laurent_una(e, n, var, n if minimo is None else minimo)


def _laurent_entero(e: expresiones_ast.Expr, n: int, var: str, minimo: int | None = None) -> _Serie | None:
    """``_laurent_rec`` con reintentos hasta tener ``minimo`` (por omisión ``n``)
    coeficientes exactos; devuelve como mucho ``n``."""
    minimo = n if minimo is None else minimo
    ultimo = None
    for extra in (0, 2, 4, n + 4):
        try:
            s = _laurent_rec(e, n + extra, var)
        except NoSe as exc:
            if "precisión" not in str(exc):
                raise
            ultimo = exc
            continue
        if s is None:
            return None
        if len(s.c) >= minimo:
            return s if len(s.c) <= n else _Serie(s.m, s.c[:n])
    raise ultimo if ultimo is not None else _no(
        "hace falta más precisión en la serie (no se alcanzan los términos pedidos)")


def _laurent_una(e: expresiones_ast.Expr, n: int = TERMINOS, var: str = U,
                 minimo: int | None = None) -> _Serie | None:
    """Envoltorio de ``_laurent_rec``: si una potencia fraccionaria produce un
    orden no entero, rehace la serie con la misma sustitución v = s^d de
    ``_puiseux`` (v = U^(1/d), d = mcm de los denominadores). El orden y el
    coeficiente principal de la serie devuelta son exactos; solo se garantizan
    los coeficientes alineados con la rejilla de U, que es lo que consume
    ``_principal_laurent``. Ante una rama ambigua o un exponente no
    simplificable, ``_laurent_rec`` vuelve a levantar la señal y se falla
    cerrado."""
    try:
        return _laurent_entero(e, n, var, minimo)
    except NoSe as exc:
        if "Puiseux" not in str(exc) or "precisión" in str(exc):
            raise
        from academic_core.domain.circuits.mathlab import multiple as MI

        try:
            limpio = MI._limpio(e)     # p. ej. √(1+1/u−1) → √u, 1/(1/u) → u
        except Exception:  # noqa: BLE001 - ante la duda, la forma original
            limpio = e
        indices = _indices_puiseux(limpio)
        d = 1
        for k in indices:
            d = d * k // math.gcd(d, k)
        if d == 1:
            # la simplificación eliminó las potencias fraccionarias
            # (p. ej. √u·√u → u): reintentar con la forma limpia
            return _laurent_entero(limpio, n, var, minimo)
        s = "_s"
        nueva0 = mvexpr_walk.substitute(limpio, U, expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(Fraction(d))))
        try:
            nueva0 = MI._limpio(nueva0)
        except Exception:  # noqa: BLE001
            pass
        nueva = _potencia_entera(nueva0, s, d)
        serie_s, ultimo = None, None
        for extra in (0, 4, n * d):
            try:
                serie_s = _laurent_rec(nueva, n * d + extra, var=s)
                break
            except NoSe as exc2:
                if "precisión" not in str(exc2):
                    raise
                ultimo = exc2
        else:
            raise ultimo
        if serie_s is None:
            return None
        M = Fraction(serie_s.m)
        if M.denominator != 1:
            raise _no("Puiseux: orden no entero tras la sustitución (fail closed)")
        m = M / d
        coefs = tuple(serie_s.c[k * d] for k in range(n) if k * d < len(serie_s.c))
        if not coefs:
            raise _no("Puiseux: precisión insuficiente al volver a U (fail closed)")
        # solo se devuelven los coeficientes conocidos (antes se exigían n y los
        # últimos podían ser relleno); el consumidor usa el principal
        return _Serie(m, coefs)


def _principal_laurent(e: expresiones_ast.Expr) -> Termino | None:
    ultimo = None
    for n in (TERMINOS, 2 * TERMINOS):
        try:
            serie = _laurent(e, n, minimo=1)
        except NoSe as exc:
            ultimo = exc
            if "precisión" not in str(exc):
                raise
            continue
        if serie is None:
            return None
        return Termino(_limpio(serie.c[0]), Fraction(-serie.m))     # u^m = w^(−m)
    raise ultimo


def _en_u(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    return mvexpr_walk.substitute(e, W, expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expresiones_ast.Sym(U)))


# ---------------------------------------------------------------------------
# the principal term, recursively
# ---------------------------------------------------------------------------


_ANALITICAS = {"sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
               "asinh", "atanh", "exp", "cot", "sec", "csc"}


def principal(e: expresiones_ast.Expr, trace=None) -> Termino | Acotada | None:
    """Principal term of ``e(w)`` as w → +∞; None means identically 0 near ∞.

    ``trace`` is optional: it is only used by :func:`_ln_suma_principal` to
    record the one new rule (ln of a finite sum with a dominant term); every
    other caller keeps the previous behaviour.
    """
    if not mvexpr_walk.depends(e, W):
        if _cero(e):
            return None
        return Termino(_limpio(e))
    if isinstance(e, expresiones_ast.Sym):
        return Termino(expresiones_ast.Num(Fraction(1)), Fraction(1))
    if isinstance(e, expresiones_ast.Neg):
        a = principal(e.arg, trace)
        if a is None or isinstance(a, (Acotada, _CeroAcotado)):
            return a
        return Termino(_limpio(expresiones_ast.Neg(a.c)), a.p, a.q, a.r, a.sup, a.s)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        return _suma(e, trace)
    if isinstance(e, expresiones_ast.Mul):
        combinada = _combina_exp(e)
        if combinada is not e:
            return principal(combinada, trace)
        a, b = principal(e.left, trace), principal(e.right, trace)
        return _producto(a, b, e)
    if isinstance(e, expresiones_ast.Div):
        combinada = _combina_exp(e)
        if combinada is not e:
            return principal(combinada, trace)
        a, b = principal(e.left, trace), principal(e.right, trace)
        if b is None:
            raise _error("UNDEFINED", f"el denominador {mvexpr_presentacion.text(e.right)} es idénticamente 0")
        if isinstance(b, (Acotada, _CeroAcotado)):
            raise _no(f"dividir por una función oscilante ({mvexpr_presentacion.text(e.right)})")
        return _producto(a, _inv(b), e)
    if isinstance(e, (expresiones_ast.Pow, expresiones_ast.Root)):
        base, expo = (e.base, e.exponent) if isinstance(e, expresiones_ast.Pow) else \
            (e.radicand, expresiones_ast.Num(Fraction(1, e.degree)))
        if mvexpr_walk.depends(expo, W):
            # f^g = e^(g·ln f)
            return principal(expresiones_ast.Call("exp", (expresiones_ast.Mul(expo, expresiones_ast.Call("ln", (base,))),)), trace)
        q = mvexpr_valor_exacto.exact_value(expo)
        a = principal(base, trace)
        if a is None:
            if q is not None and q > 0:
                return None
            raise _error("UNDEFINED", f"{mvexpr_presentacion.text(e)}: 0 elevado a un exponente ≤ 0")
        if isinstance(a, Acotada):
            raise _no(f"potencia de una función oscilante ({mvexpr_presentacion.text(e)})")
        if isinstance(a, _CeroAcotado):
            if q is not None and q > 0 and Fraction(q).denominator == 1:
                env = _envolvente(a)
                return _cero_acotado(Termino(env.c, env.p * q, env.q * q, env.r * q, 0, env.s * q))
            raise _no(f"potencia no entera de una función oscilante amortiguada ({mvexpr_presentacion.text(e)})")
        if q is None:
            # constant but not rational exponent: c^k with c > 0
            if a.escala != (0, 0, 0, 0):
                raise _no(f"exponente irracional sobre una magnitud que crece ({mvexpr_presentacion.text(e)})")
            return Termino(_limpio(expresiones_ast.Pow(a.c, expo)))
        q = Fraction(q)
        if q.denominator % 2 == 0 and a.valor_c < 0:
            raise _error("UNDEFINED", f"{mvexpr_presentacion.text(e)}: raíz par de un número negativo")
        if q.denominator != 1 and a.valor_c < 0:
            # odd root of a negative leading term: (−|c|)^(m/n) = (−1)^m·|c|^(m/n)
            absoluto = _limpio(expresiones_ast.Neg(a.c))
            c = expresiones_ast.Num(Fraction(1)) if mvexpr_valor_exacto.exact_value(absoluto) == 1 else \
                _limpio(expresiones_ast.Pow(absoluto, _num(q)))
            if q.numerator % 2:
                c = _limpio(expresiones_ast.Neg(c))
        else:
            c = _limpio(expresiones_ast.Pow(a.c, _num(q)))
        if a.escala == (0, 0, 0, 0) and q.denominator != 1:
            return Termino(c)
        _registra_tasa(a.q * q, _tasa(a.q, lambda t: expresiones_ast.Mul(t, _num(q))))
        return Termino(c, a.p * q, a.q * q, a.r * q, (a.sup if q > 0 else -a.sup) if a.sup else 0,
                       a.s * q)
    if isinstance(e, expresiones_ast.Call):
        return _funcion(e, trace)
    raise _no(f"no sé el comportamiento de {mvexpr_presentacion.text(e)}")


def _producto(a, b, e) -> Termino | Acotada | None:
    if a is None or b is None:
        if isinstance(a, Acotada) or isinstance(b, Acotada):
            return None   # 0 · bounded is 0 (but a «None» factor is an identical zero)
        return None
    if isinstance(a, Acotada) and isinstance(b, Acotada):
        if isinstance(a, Oscila) or isinstance(b, Oscila):
            return OSCILA
        return ACOTADA
    if isinstance(a, Acotada) or isinstance(b, Acotada):
        acot, otro = (a, b) if isinstance(a, Acotada) else (b, a)
        # acotada · envolvente: solo la envolvente decide (y una _CeroAcotado
        # ya es «acotada · envolvente»)
        otro = _envolvente(otro)
        if isinstance(acot, Oscila):
            if acot.env is None:
                raise _no("producto de una oscilación de amplitud desconocida")
            otro = _mul(acot.env, otro)
        if otro.escala < (0, 0, 0, 0):
            return _cero_acotado(otro)
        if otro.escala == (0, 0, 0, 0) and not otro.sup:
            return ACOTADA
        return Oscila(otro)    # c·sin w or w·cos w: no limit
    if isinstance(a, _CeroAcotado) or isinstance(b, _CeroAcotado):
        # (acotada · envolvente) · otro: lo que decide es envolvente · otro
        m = _mul(_envolvente(a), _envolvente(b))
        if m.escala < (0, 0, 0, 0):
            return _cero_acotado(m)
        if m.escala == (0, 0, 0, 0) and not m.sup:
            return ACOTADA   # sin(1/t)·(t/t): acotada sin límite
        return Oscila(m)
    return _mul(a, b)










def _suma(e: expresiones_ast.Expr, trace=None) -> Termino | Acotada | None:
    a = principal(e.left, trace)
    b = principal(e.right, trace)
    if isinstance(e, expresiones_ast.Sub) and isinstance(b, Termino) and not isinstance(b, _CeroAcotado):
        b = Termino(_limpio(expresiones_ast.Neg(b.c)), b.p, b.q, b.r, b.sup, b.s)
    if a is None:
        return b
    if b is None:
        return a
    if isinstance(a, Termino) and isinstance(b, Termino) and a.escala == b.escala \
            and _identico_cero(e):
        return None      # an exact identical zero (w − 1·w), not a cancellation to expand
    if isinstance(a, Oscila) or isinstance(b, Oscila):
        raise _no(f"{mvexpr_presentacion.text(e)}: un sumando oscila sin acotar; no sé si otro lo domina")
    if isinstance(a, Acotada) or isinstance(b, Acotada):
        otro = b if isinstance(a, Acotada) else a
        if isinstance(otro, Acotada) or otro.escala <= (0, 0, 0, 0):
            return ACOTADA
        return otro
    if isinstance(a, _CeroAcotado) or isinstance(b, _CeroAcotado):
        otro = b if isinstance(a, _CeroAcotado) else a
        if otro.escala >= (0, 0, 0, 0) and not isinstance(otro, _CeroAcotado):
            return otro
        # los dos tienden a 0: la suma también, acotada por la mayor envolvente
        ea, eb = _envolvente(a), _envolvente(b)
        return _cero_acotado(ea if ea.escala >= eb.escala else eb)
    if a.escala != b.escala:
        return a if a.escala > b.escala else b
    if a.sup or b.sup:
        raise _no(f"{mvexpr_presentacion.text(e)}: dos términos superexponenciales del mismo signo")
    c = _limpio(expresiones_ast.Add(a.c, b.c))
    if not _cero(c):
        return Termino(c, a.p, a.q, a.r, a.sup, a.s)
    # the principal terms cancel: first the sum simplified (eˣ + 1 − 1 → eˣ), then
    # the series of the whole sum
    simple = _limpio(e)
    if simple != e and not isinstance(simple, (expresiones_ast.Add, expresiones_ast.Sub)):
        return principal(simple, trace)
    lineal = _f_menos_valor(e)
    if lineal is not None:
        return lineal
    if a.q != 0 or a.r != 0:
        raise _no(f"{mvexpr_presentacion.text(e)}: los términos principales se cancelan y hay exponenciales "
                  "o logaritmos en juego")
    return _principal_laurent(_en_u(e))


def _f_menos_valor(e: expresiones_ast.Expr) -> Termino | None:
    """f(g) − c con g → L y f(L) = c: f(g) − f(L) ~ f′(L)·(g − L) si f′(L) ≠ 0.
    e^(x·ln x) − 1 cerca de 0⁺: la serie de Laurent no existe (ln en 0), pero
    e^g − 1 ~ g sí (auditoría 2026-10-12)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    izq, der = e.left, e.right
    signo = 1 if isinstance(e, expresiones_ast.Add) else -1
    for f, c, sf in ((izq, der, 1), (der, izq, signo)):
        if not (isinstance(f, expresiones_ast.Call) and len(f.args) == 1 and f.name in _ANALITICAS) \
                or mvexpr_walk.depends(c, W):
            continue
        g = f.args[0]
        try:
            a = principal(g)
        except (NoSe, UnsupportedError, ValidationError):
            continue
        if isinstance(a, Acotada) or (a is not None and a.escala > (0, 0, 0, 0)):
            continue
        L = expresiones_ast.Num(Fraction(0)) if a is None or a.escala < (0, 0, 0, 0) else a.c
        fL = _limpio(expresiones_ast.Call(f.name, (L,)))
        otro = c if f is izq else c
        total = _limpio(expresiones_ast.Add(fL, otro) if (signo > 0) else (
            expresiones_ast.Sub(fL, otro) if f is izq else expresiones_ast.Sub(otro, fL)))
        if not _cero(total):
            continue
        Lv = mvexpr_valor_exacto.exact_value(L)
        if f.name in ("asin", "acos") and Lv in (1, -1):
            # punto de rama: f(g) − f(L) ~ ±√(2(1 ∓ g)), no ~ f′(L)·(g − L)
            uno = expresiones_ast.Num(Fraction(1))
            dentro = expresiones_ast.Sub(uno, g) if Lv == 1 else expresiones_ast.Add(uno, g)
            signo_rama = {("acos", 1): 1, ("acos", -1): -1,
                          ("asin", 1): -1, ("asin", -1): 1}[(f.name, int(Lv))]
            return principal(expresiones_ast.Mul(_num(sf * signo_rama),
                                    expresiones_ast.Root(2, expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), dentro))))
        z = expresiones_ast.Sym("_z")
        df = _limpio(mvexpr_walk.substitute(DM.differentiate(expresiones_ast.Call(f.name, (z,)), "_z"), "_z", L))
        dfv = mvexpr_evaluacion_especiales.evaluate(df)
        if _cero(df) or dfv is None or not cmath.isfinite(dfv):
            continue          # f′(L) = 0 o infinita (asin en 1): no es el caso lineal
        resto = principal(expresiones_ast.Sub(g, L))
        if resto is None or isinstance(resto, Acotada):
            continue
        return _producto(Termino(_limpio(expresiones_ast.Mul(_num(sf), df))), resto, e)
    return None


def _escalonada(e: expresiones_ast.Call) -> Termino | None:
    """⌊u⌋, ⌈u⌉ y sgn(u): constantes a trozos; en un entero el lado lo decide el
    signo del término principal de u − c (auditoría 2026-10-12)."""
    nombre, arg = e.name, e.args[0]
    a = principal(arg)
    if isinstance(a, Acotada):
        if nombre == "sign":
            return ACOTADA                # |sgn| ≤ 1: acotada, como sin
        raise _no(f"{nombre} de una función oscilante")
    if a is None:
        return None                       # u ≡ 0: ⌊0⌋ = ⌈0⌉ = sgn 0 = 0
    if a.escala > (0, 0, 0, 0):           # u → ±∞
        if nombre == "sign":
            return Termino(_num(1 if a.valor_c > 0 else -1))
        return a                          # ⌊u⌋ = u + O(1) ~ u
    if nombre == "sign":
        return Termino(_num(1 if a.valor_c > 0 else -1))
    if a.escala < (0, 0, 0, 0):           # u → 0 con el signo de su término principal
        c, lado = Fraction(0), (1 if a.valor_c > 0 else -1)
    else:
        cv = mvexpr_valor_exacto.exact_value(a.c)
        if cv is None:
            v = mvexpr_evaluacion_especiales.valor_real(a.c, {})
            if v is None:
                raise _no(f"{nombre}: límite del argumento no real")
            if v != math.floor(v):
                val = math.floor(v) if nombre == "floor" else math.ceil(v)
                return Termino(_num(Fraction(val))) if val else None
            cv = Fraction(int(v))
        cv = Fraction(cv)
        if cv.denominator != 1:
            val = math.floor(cv) if nombre == "floor" else math.ceil(cv)
            return Termino(_num(Fraction(val))) if val else None
        b = principal(expresiones_ast.Sub(arg, _num(cv)))
        if b is None:
            return Termino(_num(cv)) if cv else None
        if isinstance(b, Acotada):
            raise _no(f"{nombre}: el argumento oscila alrededor del entero {cv}")
        c, lado = cv, (1 if b.valor_c > 0 else -1)
    if nombre == "floor":
        val = c if lado > 0 else c - 1
    else:
        val = c + 1 if lado > 0 else c
    return Termino(_num(Fraction(val))) if val else None


def _gamma_principal(e: expresiones_ast.Call) -> Termino:
    """Γ(u): polos simples en 0, −1, −2… con residuo (−1)ⁿ/n!; crecimiento
    superexponencial hacia +∞; Γ(c) en el resto."""
    arg = e.args[0]
    a = principal(arg)
    if isinstance(a, Acotada):
        raise _no("Γ de una función oscilante")
    if a is not None and a.escala > (0, 0, 0, 0):
        if a.valor_c > 0:
            return Termino(expresiones_ast.Num(Fraction(1)), sup=1)
        raise _no("Γ(u) con u → −∞: pasa por un polo en cada entero negativo, no hay límite")
    c = expresiones_ast.Num(Fraction(0)) if a is None or a.escala < (0, 0, 0, 0) else a.c
    cv = mvexpr_valor_exacto.exact_value(c)
    if isinstance(cv, Fraction) and cv.denominator == 1 and cv <= 0:
        n = int(-cv)
        b = principal(expresiones_ast.Sub(arg, c))
        if b is None or isinstance(b, Acotada):
            raise _error("UNDEFINED", f"Γ({mvexpr_presentacion.text(c)}): polo")
        return _producto(Termino(_num(Fraction((-1) ** n, math.factorial(n)))), _inv(b), e)
    if isinstance(cv, Fraction) and cv.denominator == 1 and cv <= 170:
        return Termino(_num(Fraction(math.factorial(int(cv) - 1))))
    return Termino(_limpio(expresiones_ast.Call("gamma", (c,))))


def _punto_de_rama(nombre: str, u: expresiones_ast.Expr, L: expresiones_ast.Expr):
    """Las inversas en ±1 no son analíticas (auditoría 2026-10-12: acos(x)/√(1 − x) en
    1⁻ daba 0 en vez de √2): acos u ~ √(2(1 − u)) en 1, acosh u ~ √(2(u − 1)) en 1,
    asin u = ±π/2 ∓ acos(±u) y atanh u = ½·ln((1 + u)/(1 − u))."""
    v = mvexpr_valor_exacto.exact_value(L)
    if v not in (1, -1):
        return None
    dos = expresiones_ast.Num(Fraction(2))
    if nombre == "acos" and v == 1:
        return principal(expresiones_ast.Root(2, expresiones_ast.Mul(dos, expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), u))))
    if nombre == "atanh":
        return principal(expresiones_ast.Div(expresiones_ast.Call("ln", (expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Num(Fraction(1)), u),
                                                       expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), u)),)), dos))
    return None


def _ln_suma_principal(arg: expresiones_ast.Expr, e: expresiones_ast.Call, trace) -> "Termino | None":
    """Término principal de ``ln(f)`` cuando ``f`` es una suma finita con un
    exponencial de crecimiento intermedio (p. ej. ``exp(√w)``), que no tiene
    término principal en la escala de cuatro dimensiones.

    Argumento acotado y exacto: se elige un sumando dominante ``g`` y se escribe
    ``ln(f) = ln(g) + ln(1 + h/g)``. Para cada otro sumando se comprueba, por la
    comparación exacta de escalas ya existente, que ``ln|hᵢ| − ln|g| → −∞``, es
    decir ``hᵢ/g → 0``; entonces ``ln(1 + h/g) → 0`` y no altera el término
    principal de ``ln(f)``. Sin dominante único, con signo no fijo o sin prueba
    exacta de despreciabilidad, devuelve ``None`` (fail cerrado).
    """
    # ln|−u| = ln|u|: se quitan los signos y los abs antes de buscar la suma.
    raiz = arg
    while isinstance(raiz, expresiones_ast.Neg) or (isinstance(raiz, expresiones_ast.Call) and
                                       raiz.name in ("abs", "valor_abs") and
                                       len(raiz.args) == 1):
        raiz = raiz.arg if isinstance(raiz, expresiones_ast.Neg) else raiz.args[0]
    if not isinstance(raiz, (expresiones_ast.Add, expresiones_ast.Sub)):
        return None
    terminos: list[tuple[expresiones_ast.Expr, int]] = []

    def aplana(t, signo):
        if isinstance(t, expresiones_ast.Add):
            aplana(t.left, signo)
            aplana(t.right, signo)
        elif isinstance(t, expresiones_ast.Sub):
            aplana(t.left, signo)
            aplana(t.right, -signo)
        else:
            terminos.append((t, signo))

    aplana(raiz, 1)
    if len(terminos) < 2:
        return None

    def signo_de(n):
        """Signo de un factor constante; +1 para exp(…) y potencias positivas."""
        if isinstance(n, expresiones_ast.Neg):
            return -signo_de(n.arg)
        if isinstance(n, expresiones_ast.Mul):
            return signo_de(n.left) * signo_de(n.right)
        if isinstance(n, expresiones_ast.Div):
            return signo_de(n.left) * signo_de(n.right)
        if not mvexpr_walk.depends(n, W):
            v = mvexpr_evaluacion_especiales.valor_real(n, {})
            return 1 if v is not None and v > 0 else -1 if v is not None and v < 0 else 0
        return 1

    def ritmo_de(t, signo):
        base = t.arg if isinstance(t, expresiones_ast.Neg) else t
        sgn = signo * (-1 if isinstance(t, expresiones_ast.Neg) else 1)
        if sgn * signo_de(base) <= 0:
            return None              # ln de algo negativo: fail cerrado
        return _ln_suma(base)        # ln del módulo del sumando, como expresión

    def decae(rj, rg):
        """True si ln|tⱼ| − ln|g| → −∞ (tⱼ/g → 0); False si no se decide."""
        try:
            d = principal(expresiones_ast.Sub(rj, rg), trace)
            return isinstance(d, Termino) and d.tiende() == "-inf"
        except (NoSe, UnsupportedError, ValidationError, RecursionError, NecesitaSigno):
            return False

    try:
        ritmos = []
        for t, signo in terminos:
            r = ritmo_de(t, signo)
            if r is None:
                return None
            ritmos.append(r)
        dominante = next((k for k in range(len(ritmos))
                          if all(j == k or decae(ritmos[j], ritmos[k])
                                 for j in range(len(ritmos)))), None)
        if dominante is None:
            return None
        ln_g = _limpio(ritmos[dominante])
        t_principal = principal(ln_g, trace)
        if not isinstance(t_principal, Termino):
            return None
        if trace is not None:
            resto = None
            for j, (t, signo) in enumerate(terminos):
                if j == dominante:
                    continue
                tj = t if signo > 0 else expresiones_ast.Neg(t)
                resto = tj if resto is None else expresiones_ast.Add(resto, tj)
            trace.regla(
                "limite.ln_suma_dominante",
                f"ln de una suma: término dominante {mvexpr_presentacion.text(terminos[dominante][0])} "
                f"(ln = {mvexpr_presentacion.text(ln_g)}); resto "
                f"{mvexpr_presentacion.text(resto) if resto is not None else '0'} despreciable",
                before=mvexpr_presentacion.text(e),
                after=_texto_termino(t_principal, "x", "oo", 1),
                why="se extrae el término dominante y se demuestra que el resto es "
                    "despreciable por comparación exacta de escalas: ln(f) = ln(g) + "
                    "ln(1 + h/g) con h/g → 0, luego ln(1 + h/g) → 0 y no cambia el "
                    "término principal de ln(f)",
            )
        return t_principal
    except (NoSe, UnsupportedError, ValidationError, RecursionError, NecesitaSigno):
        return None


def _funcion(e: expresiones_ast.Call, trace=None) -> Termino | Acotada | None:
    nombre = e.name
    if nombre == "acosh":
        # en 1, acosh u ~ √(2(u − 1)): punto de rama, sin serie de Laurent
        a = principal(e.args[0], trace)
        if isinstance(a, Termino) and a.escala == (0, 0, 0, 0) and mvexpr_valor_exacto.exact_value(a.c) == 1:
            return principal(expresiones_ast.Root(2, expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)),
                                               expresiones_ast.Sub(e.args[0], expresiones_ast.Num(Fraction(1))))), trace)
    if nombre in _REESCRITURAS:
        # tan = sin/cos: its poles become zeros of a denominator, which the
        # quotient handles; tan(π/2) is never «evaluated» to a huge float
        return principal(_REESCRITURAS[nombre](e.args[0]), trace)
    if nombre in ("ln", "log") and len(e.args) == 1:
        try:
            a = principal(e.args[0], trace)
        except NoSe:
            # Suma con un exponencial de crecimiento intermedio (exp(√w)): el
            # término principal de la suma no existe en la escala, pero ln de la
            # suma sí se decide extrayendo el sumando dominante. Si no hay un
            # dominante único o el resto no es despreciable, se propaga el NoSe.
            suma = _ln_suma_principal(e.args[0], e, trace)
            if suma is not None:
                return suma
            raise
        if a is None:
            raise _error("UNDEFINED", "ln de algo idénticamente 0")
        if isinstance(a, Acotada):
            raise _no("ln de una función oscilante")
        if a.valor_c <= 0:
            raise _error("UNDEFINED", f"{mvexpr_presentacion.text(e)}: logaritmo de algo negativo")
        if a.escala == (0, 0, 0, 0):
            if _cero(_limpio(expresiones_ast.Sub(a.c, expresiones_ast.Num(Fraction(1))))):
                # ln(1 + v) ~ v
                return principal(expresiones_ast.Sub(e.args[0], expresiones_ast.Num(Fraction(1))), trace)
            return Termino(_limpio(expresiones_ast.Call("ln", (a.c,))))
        if a.q != 0:
            exacta = _tasa(a.q)
            if exacta is None:
                raise _no(f"ln({mvexpr_presentacion.text(e.args[0])}): ritmo exponencial irracional sin "
                          "forma exacta conocida")
            return Termino(exacta, Fraction(1))
        if a.p != 0:
            return Termino(_num(a.p), Fraction(0), Fraction(0), Fraction(1))
        if a.r != 0:
            # ln(c·(ln w)^r) ~ r·ln ln w: la escala ln ln, más lenta que
            # cualquier potencia de ln w
            return Termino(_num(a.r), Fraction(0), Fraction(0), Fraction(0), 0, Fraction(1))
        if a.s != 0:
            # ln((ln ln w)^s) ~ s·ln ln ln w: fuera de la escala, se rechaza
            raise _no("ln(ln(ln)) no está implementado")
        if a.sup != 0:
            # Escala superexponencial: ln(e^g) = g. Hay argumentos (p. ej.
            # ln(exp(−w²))) que no se pliegan antes de llegar aquí y antes se
            # rechazaban como «ln(ln)»; extraer el exponente con _ln_suma los
            # devuelve a la escala de potencias, donde sí tienen término
            # principal. Si la extracción no da una forma distinta del ln
            # original (p. ej. ln(Γ(w))), se sigue rechazando: fail closed.
            g = _ln_suma(e.args[0])
            if g is not None and not (isinstance(g, expresiones_ast.Call) and g.name == "ln"
                                      and len(g.args) == 1 and g.args[0] == e.args[0]):
                return principal(g, trace)
        raise _no("ln(ln) no está implementado")
    if nombre == "exp":
        arg = e.args[0]
        a = principal(arg, trace)
        if a is None:
            return Termino(expresiones_ast.Num(Fraction(1)))
        if isinstance(a, Acotada):
            raise _no("exp de una función oscilante")
        if a.escala < (0, 0, 0, 0) or a.escala == (0, 0, 0, 0):
            if a.escala == (0, 0, 0, 0):
                return Termino(_limpio(expresiones_ast.Call("exp", (a.c,))))
            return Termino(expresiones_ast.Num(Fraction(1)))
        if a.escala == (0, 1, 0, 0):
            resto = expresiones_ast.Sub(arg, expresiones_ast.Mul(a.c, expresiones_ast.Sym(W)))
            k = mvexpr_valor_exacto.exact_value(a.c)
            if k is None:
                # 2^x = e^(x·ln 2): an irrational rate, compared by its value
                k = Fraction(a.valor_c)
                _registra_tasa(k, a.c)
            b = principal(resto, trace)
            if b is None or b.escala < (0, 0, 0, 0):
                return Termino(expresiones_ast.Num(Fraction(1)), Fraction(0), Fraction(k))
            if b.escala == (0, 0, 0, 0):
                return Termino(_limpio(expresiones_ast.Call("exp", (b.c,))), Fraction(0), Fraction(k))
            raise _no(f"exp({mvexpr_presentacion.text(arg)}): el resto tras la parte lineal no tiende a un número")
        if a.escala == (0, 0, 1, 0):
            # exp(k·ln w + resto) = w^k·e^resto
            resto = expresiones_ast.Sub(arg, expresiones_ast.Mul(a.c, expresiones_ast.Call("ln", (expresiones_ast.Sym(W),))))
            k = mvexpr_valor_exacto.exact_value(a.c)
            b = principal(resto, trace)
            if k is not None and (b is None or b.escala <= (0, 0, 0, 0)):
                c = expresiones_ast.Num(Fraction(1)) if b is None or b.escala < (0, 0, 0, 0) else \
                    _limpio(expresiones_ast.Call("exp", (b.c,)))
                return Termino(c, Fraction(k))
            # exp(r·ln ln w) = (ln w)^r con r exacto: la escala ln ln entra
            # en la escala de potencias de ln w
            if k is not None and b is not None and b.escala == (0, 0, 0, 1):
                kr = mvexpr_valor_exacto.exact_value(b.c)
                if kr is not None:
                    return Termino(_limpio(expresiones_ast.Call("exp", (b.c,))), Fraction(0),
                                   Fraction(0), Fraction(kr))
        if a.escala < (0, 0, 1, 0) and a.escala > (0, 0, 0, 0):
            raise _no(f"exp({mvexpr_presentacion.text(arg)}) crece más lento que una potencia: no implementado")
        if a.escala < (0, 1, 0, 0):
            # e^(√w), e^(ln²w), e^(w/ln w): más rápido que toda potencia y más lento
            # que toda e^(qw). Tomarlo por «más allá de las exponenciales» daba
            # w^(ln w)/e^w → +∞ cuando es 0 (auditoría 2026-10-12): fuera de la escala,
            # lo decide lím ln f
            raise _no(f"exp({mvexpr_presentacion.text(arg)}) está entre las potencias y las exponenciales: "
                      "fuera de la escala")
        # e^(g) with g ~ c·w^p, p > 1 (or faster): beyond every exponential of the scale.
        # Only its sign of growth matters for what it multiplies or is added to.
        return Termino(expresiones_ast.Num(Fraction(1)), sup=1 if a.valor_c > 0 else -1)
    if nombre in ("sqrt", "raiz", "raiz2"):
        return principal(expresiones_ast.Pow(e.args[0], expresiones_ast.Num(Fraction(1, 2))), trace)
    if nombre in ("abs", "valor_abs"):
        a = principal(e.args[0], trace)
        if a is None or isinstance(a, (Acotada, _CeroAcotado)):
            return a
        return Termino(_limpio(expresiones_ast.Call("abs", (a.c,))), a.p, a.q, a.r, a.sup, a.s)
    if nombre in ("floor", "ceil", "sign"):
        return _escalonada(e)
    if nombre == "gamma":
        return _gamma_principal(e)
    if nombre in ("erf", "Si", "FresnelS", "FresnelC", "Ci", "Ei") and len(e.args) == 1:
        a = principal(e.args[0], trace)
        if a is not None and not isinstance(a, Acotada) and a.escala > (0, 0, 0, 0):
            signo = 1 if a.valor_c > 0 else -1
            if nombre == "erf":
                return Termino(_num(signo))
            if nombre == "Si":
                return Termino(_limpio(expresiones_ast.Mul(_num(signo), expresiones_ast.Div(expresiones_ast.Const("pi"), expresiones_ast.Num(Fraction(2))))))
            if nombre in ("FresnelS", "FresnelC"):   # ∫₀^∞ sin t² = ∫₀^∞ cos t² = √(π/8)
                return Termino(_limpio(expresiones_ast.Mul(_num(signo), expresiones_ast.Root(2, expresiones_ast.Div(
                    expresiones_ast.Const("pi"), expresiones_ast.Num(Fraction(8)))))))
            if nombre == "Ci" and signo > 0:
                return _CERO_ACOTADO          # Ci x ~ sin x/x → 0
            if nombre == "Ei":
                # Ei x ~ eˣ/x hacia +∞; hacia −∞, Ei x ~ eˣ/x → 0
                return principal(expresiones_ast.Div(expresiones_ast.Call("exp", (e.args[0],)), e.args[0]), trace)
    if nombre in _ANALITICAS or nombre in ("erf", "Si"):
        arg = e.args[0]
        a = principal(arg, trace)
        if isinstance(a, Acotada):
            raise _no(f"{nombre} de una función oscilante")
        if isinstance(a, _CeroAcotado):
            valor0 = _limpio(expresiones_ast.Call(nombre, (expresiones_ast.Num(Fraction(0)),)))
            if mvexpr_evaluacion_especiales.evaluate(valor0) is not None and not _cero(valor0):
                return Termino(valor0)
            raise _no(f"{nombre} de una función oscilante que tiende a 0")
        if a is not None and a.escala > (0, 0, 0, 0):
            if nombre in ("sin", "cos"):
                return ACOTADA
            if nombre == "atan":
                return Termino(_limpio(expresiones_ast.Mul(_num(1 if a.valor_c > 0 else -1),
                                              expresiones_ast.Div(expresiones_ast.Const("pi"), expresiones_ast.Num(Fraction(2))))))
            if nombre in ("sinh", "cosh"):
                return principal(expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Call("exp", (arg,)),
                                               expresiones_ast.Mul(_num(-1 if nombre == "sinh" else 1),
                                                      expresiones_ast.Call("exp", (expresiones_ast.Neg(arg),)))),
                                        expresiones_ast.Num(Fraction(2))))
            if nombre == "tanh":
                return Termino(_num(1 if a.valor_c > 0 else -1))
            raise _no(f"{nombre} de algo que crece: sin límite o fuera del dominio")
        limite = expresiones_ast.Num(Fraction(0)) if a is None or a.escala < (0, 0, 0, 0) else a.c
        rama = _punto_de_rama(nombre, arg, limite)
        if rama is not None:
            return rama
        valor = _limpio(expresiones_ast.Call(nombre, (limite,)))
        if mvexpr_evaluacion_especiales.evaluate(valor) is None:
            raise _error("UNDEFINED", f"{nombre}({mvexpr_presentacion.text(limite)}) no existe")
        if not _cero(valor):
            return Termino(valor)
        # f(L) = 0: f(arg) ~ f′(L)·(arg − L)
        from academic_core.domain.circuits.mathlab import derive_mv as DM

        z = expresiones_ast.Sym("_z")
        derivada = _limpio(mvexpr_walk.substitute(DM.differentiate(expresiones_ast.Call(nombre, (z,)), "_z"),
                                         "_z", limite))
        if _cero(derivada):
            return _principal_laurent(_en_u(e))
        dv = mvexpr_evaluacion_especiales.evaluate(derivada)
        if dv is None or not cmath.isfinite(dv):
            # f′(L) infinita: un punto de rama, no un cero simple (acos en 1 daba 0)
            raise _no(f"{nombre} tiene derivada infinita en {mvexpr_presentacion.text(limite)}")
        return _producto(Termino(derivada), principal(expresiones_ast.Sub(arg, limite)), e)
    raise _no(f"no sé el comportamiento de {nombre}(…)")


# ---------------------------------------------------------------------------
# the limit
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Limite:
    valor: str                    # exact text, «+∞», «−∞», or «no existe»
    expr: expresiones_ast.Expr | None
    laterales: tuple[tuple[str, str], ...] = ()
    indeterminacion: str = ""
    procedimiento: tuple[str, ...] = ()
    metodo: str = ""

    def texto(self) -> str:
        if self.laterales and self.valor == "no existe":
            return "no existe: " + ", ".join(f"por {lado} {v}" for lado, v in self.laterales)
        return self.valor


def _a_w(e: expresiones_ast.Expr, var: str, punto: str, lado: int) -> expresiones_ast.Expr:
    w = expresiones_ast.Sym(W)
    if punto in ("oo", "+oo", "inf", "+inf", "∞", "+∞"):
        return mvexpr_walk.substitute(e, var, w)
    if punto in ("-oo", "-inf", "-∞"):
        return mvexpr_walk.substitute(e, var, expresiones_ast.Neg(w))
    a = mvexpr_parser.parse(punto)
    paso = expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), w)
    return mvexpr_walk.substitute(e, var, expresiones_ast.Add(a, paso) if lado > 0 else expresiones_ast.Sub(a, paso))


def _normaliza_antes(e: expresiones_ast.Expr, trace: Trace) -> expresiones_ast.Expr:
    """Reagrupación exacta de potencias antes de comparar órdenes.

    Solo se usa si coincide numéricamente con la original en puntos grandes:
    una reescritura que no se comprueba es una hipótesis disfrazada de álgebra.
    """
    try:
        reescrita = _reagrupa_potencias(e)
    except Exception:  # noqa: BLE001 - ante la duda, la forma original
        return e
    if mvexpr_presentacion.text(reescrita) == mvexpr_presentacion.text(e):
        return e
    for w0 in (50.0, 200.0, 1000.0):
        try:
            a = mvexpr_evaluacion_especiales.valor_real(e, {W: w0})
            b = mvexpr_evaluacion_especiales.valor_real(reescrita, {W: w0})
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
        if a is None or b is None:
            continue
        if abs(a - b) > 1e-9 * max(1.0, abs(a), abs(b)):
            return e
    trace.regla("limite.potencias", f"reagrupado: {mvexpr_presentacion.text(reescrita)[:120]}",
                why="a^(E+k) = a^E·a^k y P^E/Q^E = (P/Q)^E: el cociente de dos "
                    "crecimientos superexponenciales se lee como 1^∞")
    return reescrita


def _valor(t: Termino | Acotada | None) -> tuple[str, expresiones_ast.Expr | None]:
    if t is None or isinstance(t, _CeroAcotado):
        return "0", expresiones_ast.Num(Fraction(0))
    if isinstance(t, Acotada):
        return "no existe (oscila)", None
    tendencia = t.tiende()
    if tendencia == "inf":
        return "+∞", None
    if tendencia == "-inf":
        return "−∞", None
    if tendencia == "0":
        return "0", expresiones_ast.Num(Fraction(0))
    return mvexpr_presentacion.text(t.c), t.c


def _tipo(e: expresiones_ast.Expr, var: str, punto: str, lado: int) -> str:
    """Name the indetermination, the first thing a student must see."""
    def clase(x):
        try:
            t = principal(_a_w(x, var, punto, lado))
            if isinstance(t, Termino):
                t.tiende()
        except (Exception, NecesitaSigno):  # noqa: BLE001 - only a label
            return "?"
        if t is None or isinstance(t, _CeroAcotado):
            return "0"
        if isinstance(t, Acotada):
            return "acotada"
        tend = t.tiende()
        if tend in ("inf", "-inf"):
            return "∞"
        if tend == "0":
            return "0"
        return "1" if _cero_sin_suponer(_limpio(expresiones_ast.Sub(t.c, expresiones_ast.Num(Fraction(1))))) else "k"

    if isinstance(e, expresiones_ast.Div):
        n, d = clase(e.left), clase(e.right)
        if (n, d) in (("0", "0"), ("∞", "∞")):
            return f"{n}/{d}"
    if isinstance(e, expresiones_ast.Mul):
        a, b = clase(e.left), clase(e.right)
        if {a, b} == {"0", "∞"}:
            return "0·∞"
    if isinstance(e, expresiones_ast.Sub) or isinstance(e, expresiones_ast.Add):
        a, b = clase(e.left), clase(e.right)
        if a == b == "∞":
            return "∞ − ∞ (posible)"
    if isinstance(e, expresiones_ast.Pow) and mvexpr_walk.depends(e.exponent, var):
        b, x = clase(e.base), clase(e.exponent)
        if (b, x) in (("1", "∞"), ("0", "0"), ("∞", "0")):
            return {"1": "1^∞", "0": "0⁰", "∞": "∞⁰"}[b]
    return ""


def _ln_desarrolla(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    if isinstance(e, expresiones_ast.Mul):
        return expresiones_ast.Add(_ln_desarrolla(e.left), _ln_desarrolla(e.right))
    if isinstance(e, expresiones_ast.Div):
        return expresiones_ast.Sub(_ln_desarrolla(e.left), _ln_desarrolla(e.right))
    if isinstance(e, expresiones_ast.Pow):
        if e.base == expresiones_ast.Const("e"):
            return e.exponent
        return expresiones_ast.Mul(e.exponent, _ln_desarrolla(e.base))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Div(_ln_desarrolla(e.radicand), expresiones_ast.Num(Fraction(e.degree)))
    if isinstance(e, expresiones_ast.Call) and e.name == "exp":
        return e.args[0]
    if e == expresiones_ast.Const("e"):
        return expresiones_ast.Num(Fraction(1))
    return expresiones_ast.Call("ln", (e,))


def _exp_separa(arg: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr:
    """e^(Σ) = Π: q·ln u (q racional) → u^q y las constantes salen como e^c."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    factores, resto = [], []

    def terminos(t, sg):
        if isinstance(t, expresiones_ast.Add):
            terminos(t.left, sg)
            terminos(t.right, sg)
        elif isinstance(t, expresiones_ast.Sub):
            terminos(t.left, sg)
            terminos(t.right, -sg)
        elif isinstance(t, expresiones_ast.Neg):
            terminos(t.arg, -sg)
        else:
            q, u = _coef_ln(t)
            if u is not None:
                factores.append(expresiones_ast.Pow(u, expresiones_ast.Num(q * sg)))
            elif var not in mvexpr_walk.variables(t):
                factores.append(expresiones_ast.Call("exp", (t if sg > 0 else expresiones_ast.Neg(t),)))
            else:
                resto.append(t if sg > 0 else expresiones_ast.Neg(t))
    terminos(arg, 1)
    out = None
    for f in factores:
        out = f if out is None else expresiones_ast.Mul(out, f)
    if resto:
        r = resto[0]
        for t in resto[1:]:
            r = expresiones_ast.Add(r, t)
        ex = expresiones_ast.Call("exp", (r,))
        out = ex if out is None else expresiones_ast.Mul(out, ex)
    return MI._limpio(out) if out is not None else expresiones_ast.Num(Fraction(1))


def _separa_cociente(q: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """N/D con D monomio: Σ (términos de N)/D, para que cada sumando del exponente se
    simplifique solo (x·ln x/x = ln x)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if not isinstance(q, expresiones_ast.Div):
        return q
    try:
        N, D = P.as_poly(q.left), P.as_poly(q.right)
    except Exception:  # noqa: BLE001
        return q
    if len(D) != 1:
        return q
    (md, cd), = D.items()
    out = None
    for m, c in N.items():
        nm = P.mono_div(m, md)
        if nm is not None:
            t = P.to_expr({nm: c / cd})
        else:
            t = expresiones_ast.Div(P.to_expr({m: c}), P.to_expr(D))
        out = t if out is None else expresiones_ast.Add(out, t)
    return out if out is not None else q


def _coef_ln(t):
    if isinstance(t, expresiones_ast.Call) and t.name == "ln":
        return Fraction(1), t.args[0]
    if isinstance(t, expresiones_ast.Mul):
        for a, b in ((t.left, t.right), (t.right, t.left)):
            q = mvexpr_valor_exacto.exact_value(a)
            if q is not None and not mvexpr_walk.variables(a) and isinstance(b, expresiones_ast.Call) and b.name == "ln":
                return Fraction(q), b.args[0]
    return None, None


def _potencias_variables(e: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr:
    """Cada f^g con f y g dependientes de la variable pasa a e^(g·ln f) desarrollado."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    cambio = [False]

    def rec(n):
        if isinstance(n, expresiones_ast.Pow) and var in mvexpr_walk.variables(n.exponent) and \
                var in mvexpr_walk.variables(n.base):
            cambio[0] = True
            g = MI._canon(expresiones_ast.Mul(rec(n.exponent), _ln_desarrolla(rec(n.base))))
            gr = MI._racional(g)
            if gr is not None:
                g = _separa_cociente(gr)
            return _exp_separa(g, var)
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(rec(n.arg))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(rec(n.base), rec(n.exponent))
        if isinstance(n, expresiones_ast.Root):
            return expresiones_ast.Root(n.degree, rec(n.radicand))
        if isinstance(n, expresiones_ast.Call):
            return expresiones_ast.Call(n.name, tuple(rec(a) for a in n.args))
        return n
    try:
        out = rec(e)
    except Exception:  # noqa: BLE001
        return e
    return out if cambio[0] else e




def _raiz_de_par(e: expresiones_ast.Expr, var: str, punto: str) -> expresiones_ast.Expr:
    """En ±∞, √(x²) es x o −x: con la raíz, √(x²) − x son dos series que se anulan enteras."""
    if punto.lstrip("+-") not in ("oo", "∞", "inf"):
        return e
    x = expresiones_ast.Sym(var)

    def rec(n: expresiones_ast.Expr) -> expresiones_ast.Expr:
        if isinstance(n, expresiones_ast.Root) and n.degree == 2 and _s(n.radicand) == expresiones_ast.Pow(x, expresiones_ast.Num(Fraction(2))) or isinstance(n, expresiones_ast.Call) and n.name == "abs" and n.args == (x,):
            return expresiones_ast.Neg(x) if punto.startswith("-") else x
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(rec(n.left), rec(n.right))
        return expresiones_ast.Neg(rec(n.arg)) if isinstance(n, expresiones_ast.Neg) else n
    return rec(e)


def _limite_valor(expresion: expresiones_ast.Expr, var: str, punto: str,
                  lado: str = "") -> Limite:
    """Versión interna de `limite` solo para sondas de `limite_con_parametro`
    (no construye traza pedagógica ni ejecuta `limites_completo`)."""
    import time

    expresion = _raiz_de_par(expresion, var, str(punto).replace(" ", ""))
    if _FIN[0] is not None:
        return _limite_externo(expresion, var, punto, lado, None, _solo_valor=True)
    _FIN[0] = time.monotonic() + SEGUNDOS
    try:
        return _limite_externo(expresion, var, punto, lado, None, _solo_valor=True)
    finally:
        _FIN[0] = None


def limite(expresion: expresiones_ast.Expr, var: str, punto: str, lado: str = "",
           trace: Trace | None = None) -> Limite:
    """``lado`` = «+», «-» or «» (both sides when the point is finite)."""
    import time

    expresion = _raiz_de_par(expresion, var, str(punto).replace(" ", ""))
    if _FIN[0] is not None:
        return _limite_externo(expresion, var, punto, lado, trace)
    _FIN[0] = time.monotonic() + SEGUNDOS
    try:
        return _limite_externo(expresion, var, punto, lado, trace)
    finally:
        _FIN[0] = None


def _ln_de(e: expresiones_ast.Expr):
    """(signo·k, u) si e = ±k·ln(u) con k racional; None si no."""
    signo = Fraction(1)
    if isinstance(e, expresiones_ast.Neg):
        signo, e = -signo, e.arg
    k = Fraction(1)
    if isinstance(e, expresiones_ast.Neg):
        signo, e = -signo, e.arg
    if isinstance(e, expresiones_ast.Div):            # ln(u)/2
        kv = mvexpr_valor_exacto.exact_value(e.right)
        if isinstance(kv, Fraction) and kv:
            k, e = 1 / kv, e.left
            if isinstance(e, expresiones_ast.Neg):
                signo, e = -signo, e.arg
    if isinstance(e, expresiones_ast.Mul):
        kv = mvexpr_valor_exacto.exact_value(e.left)
        if isinstance(kv, Fraction):
            k, e = k * kv, e.right
    if isinstance(e, expresiones_ast.Call) and e.name == "ln" and len(e.args) == 1:
        return signo * k, e.args[0]
    return None


def _junta_logaritmos(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Suma/resta de k·ln(u) → un solo ln(∏ u^k), en todo el árbol."""
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        izq, der = _junta_logaritmos(e.left), _junta_logaritmos(e.right)
        a, b = _ln_de(izq), _ln_de(der)
        if a is not None and b is not None:
            kb = b[0] if isinstance(e, expresiones_ast.Add) else -b[0]

            def pot(u, k):
                return u if k == 1 else expresiones_ast.Pow(u, _num(k))
            # k·ln(a·b^(kb/k)) con k = el coeficiente de a: ln(u)/2 − ln(v)/2 = ½·ln(u/v),
            # sin potencias fraccionarias que no tendrían serie de Laurent
            r = kb / a[0]
            interior = expresiones_ast.Div(a[1], pot(b[1], -r)) if r < 0 else expresiones_ast.Mul(a[1], pot(b[1], r))
            ln_ = expresiones_ast.Call("ln", (interior,))
            return ln_ if a[0] == 1 else expresiones_ast.Mul(_num(a[0]), ln_)
        return type(e)(izq, der)
    if isinstance(e, (expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_junta_logaritmos(e.left), _junta_logaritmos(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_junta_logaritmos(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_junta_logaritmos(e.base), _junta_logaritmos(e.exponent))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_junta_logaritmos(x) for x in e.args))
    return e


def _ln_suma(e: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """ln de un producto/cociente/potencia/exponencial positivo, como suma."""
    if isinstance(e, expresiones_ast.Mul):
        a, b = _ln_suma(e.left), _ln_suma(e.right)
        return None if a is None or b is None else expresiones_ast.Add(a, b)
    if isinstance(e, expresiones_ast.Div):
        a, b = _ln_suma(e.left), _ln_suma(e.right)
        return None if a is None or b is None else expresiones_ast.Sub(a, b)
    if isinstance(e, expresiones_ast.Pow):
        b = _ln_suma(e.base)
        return None if b is None else expresiones_ast.Mul(e.exponent, b)
    if isinstance(e, expresiones_ast.Call) and e.name == "exp":
        return e.args[0]
    if isinstance(e, expresiones_ast.Root):
        b = _ln_suma(e.radicand)
        return None if b is None else expresiones_ast.Div(b, expresiones_ast.Num(Fraction(e.degree)))
    return expresiones_ast.Call("ln", (e,))


def _ln_magnitud(e: expresiones_ast.Expr, var: str, punto: str, lado: str) -> expresiones_ast.Expr | None:
    """ln|e| salvo los términos O(1) de los factores acotados sin límite
    (sin x, cos x, 2+sin x, …). Esos factores no cambian si ln|e| tiende a −∞
    (|e| → 0) o a +∞ (|e| → ∞); es la comparación asintótica exacta que decide
    el caso de signo oscilante. Devuelve None si la estructura no se descompone."""
    signo = -1 if punto.strip().startswith("-") else 1

    def acotado(n):
        if not mvexpr_walk.depends(n, var):
            return False                       # una constante: su ln sí importa
        try:
            p = principal(_a_w(n, var, punto, signo))
            return isinstance(p, Acotada)
        except (NoSe, UnsupportedError, ValidationError, RecursionError, NecesitaSigno):
            return False

    def rec(n):
        if isinstance(n, expresiones_ast.Mul):
            a, b = rec(n.left), rec(n.right)
            return None if a is None or b is None else expresiones_ast.Add(a, b)
        if isinstance(n, expresiones_ast.Div):
            a, b = rec(n.left), rec(n.right)
            return None if a is None or b is None else expresiones_ast.Sub(a, b)
        if isinstance(n, expresiones_ast.Pow):
            base = rec(n.base)
            return None if base is None else expresiones_ast.Mul(n.exponent, base)
        if isinstance(n, expresiones_ast.Root):
            base = rec(n.radicand)
            return None if base is None else expresiones_ast.Div(base, expresiones_ast.Num(Fraction(n.degree)))
        if isinstance(n, expresiones_ast.Call) and n.name == "exp" and len(n.args) == 1:
            return n.args[0]                   # ln(exp g) = g
        if isinstance(n, expresiones_ast.Neg):
            return rec(n.arg)                  # ln|−u| = ln|u|
        if acotado(n):
            return expresiones_ast.Num(Fraction(0))         # ln|factor acotado| = O(1)
        return expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (n,)),))
    return rec(e)


def _por_logaritmo(expresion, var, punto, lado, trace) -> "Limite | None":
    """lím f = exp(lím ln f) para f > 0 cerca del punto (e^√x/x¹⁰⁰, x^(ln x)/eˣ): la
    escala de órdenes no tiene sitio para e^g con ln w ≪ g ≪ w, pero ln f sí.
    Si f cambia de signo se trabaja con |f|: solo se acepta el límite cuando
    |f| → 0 (entonces f → 0 con cualquier signo); si |f| no tiende a 0 y el
    signo no está fijado, se falla cerrado."""
    infinito = punto.strip().lstrip("+-") in ("oo", "inf", "∞")
    if not infinito and not lado:
        return None
    signo_inf = -1 if punto.strip().startswith("-") else 1
    try:
        c = None if infinito else float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(punto), {}))
        muestras = [mvexpr_evaluacion_especiales.valor_real(expresion, {var: signo_inf * 2.0 ** k if infinito else
                                              c + (1 if lado == "+" else -1) * 2.0 ** -k})
                    for k in (3, 5, 8)]
    except Exception:  # noqa: BLE001
        return None
    if any(v is None for v in muestras):
        return None
    positivo = all(v > 0 for v in muestras)
    negativo = all(v < 0 for v in muestras)
    mixto = not (positivo or negativo)

    def resuelve(L, magnitud):
        if L is None:
            return None
        L = _limpio(L)
        try:
            t2 = Trace()
            r = _limite(L, var, punto, lado, t2)
        except (NoSe, UnsupportedError, ValidationError):
            return None
        if magnitud:
            # |f|: el signo oscila, así que solo 0 es límite inequívoco.
            if r.valor != "−∞":
                return None
            valor, expr = "0", expresiones_ast.Num(Fraction(0))
            why = ("f cambia de signo, pero ln|f| → −∞: |f| → 0 y por tanto f → 0 "
                   "cualquiera que sea su signo")
        else:
            if r.valor == "+∞":
                valor, expr = ("−∞", None) if negativo else ("+∞", None)
            elif r.valor == "−∞":
                valor, expr = "0", expresiones_ast.Num(Fraction(0))
            elif r.expr is not None:
                expr = _limpio(expresiones_ast.Call("exp", (r.expr,)))
                if negativo:
                    expr = _limpio(expresiones_ast.Neg(expr))
                valor = mvexpr_presentacion.text(expr)
            else:
                return None
            why = ("f > 0 cerca del punto: lím f = exp(lím ln f), y ln f convierte "
                   "productos y potencias en sumas comparables")
        trace.regla("limite.por_ln",
                    f"ln{'|f|' if magnitud else 'f'} = {mvexpr_presentacion.text(L)} → {r.valor}", why=why)
        trace.extend(t2)               # reindexa: extend() de lista dejaría índices duplicados
        return Limite(valor, expr, (), "")

    if not mixto:
        # camino exacto preferente: ln f (o ln(−f)) con el signo fijado por muestreo
        f = expresiones_ast.Neg(expresion) if negativo else expresion
        r = resuelve(_ln_suma(f), magnitud=False)
        if r is not None:
            return r
    # signo oscilante, o ln f no construible (p. ej. ln de un factor acotado
    # oscilante): si la magnitud todavía → 0, el límite es 0 sin ambigüedad.
    return resuelve(_ln_magnitud(expresion, var, punto, lado), magnitud=True)


def _quita_abs(e: expresiones_ast.Expr, var: str, punto: str, lado: str) -> expresiones_ast.Expr:
    """abs(u) → u o −u si u tiene signo fijo cerca del punto (límite ≠ 0 o ±∞)."""
    def signo(u):
        if not mvexpr_walk.depends(u, var):
            return 0
        try:
            r = _limite_externo(u, var, punto, lado, Trace())
        except (NoSe, UnsupportedError, ValidationError, RecursionError):
            return 0
        if r.valor == "+∞":
            return 1
        if r.valor == "−∞":
            return -1
        if r.expr is not None and not mvexpr_walk.variables(r.expr):
            v = mvexpr_evaluacion_especiales.valor_real(r.expr, {})
            if v:
                return 1 if v > 0 else -1
        return 0

    def rec(n):
        if isinstance(n, expresiones_ast.Call) and len(n.args) == 1:
            u = rec(n.args[0])
            if n.name == "abs":
                s_ = signo(u)
                if s_:
                    return u if s_ > 0 else expresiones_ast.Neg(u)
            return expresiones_ast.Call(n.name, (u,))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(rec(n.base), rec(n.exponent))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(rec(n.arg))
        return n
    if "abs" not in mvexpr_presentacion.text(e):
        return e
    return rec(e)


def _tiende_a_infinito(u: expresiones_ast.Expr, var: str, punto: str, lado: str) -> int:
    """+1 / −1 si u → ±∞ en el punto, 0 si no (o no se sabe)."""
    if not mvexpr_walk.depends(u, var):
        return 0
    try:
        r = _limite_externo(u, var, punto, lado, Trace())
    except (NoSe, UnsupportedError, ValidationError, RecursionError):
        return 0
    return 1 if r.valor == "+∞" else -1 if r.valor == "−∞" else 0


def _reescritura_asintotica(e: expresiones_ast.Expr, var: str, punto: str, lado: str) -> expresiones_ast.Expr:
    pi_2 = expresiones_ast.Div(expresiones_ast.Const("pi"), expresiones_ast.Num(Fraction(2)))
    uno = expresiones_ast.Num(Fraction(1))

    def rec(n):
        if isinstance(n, expresiones_ast.Call) and len(n.args) == 1:
            u = rec(n.args[0])
            if n.name == "asinh":
                base = expresiones_ast.Call("ln", (expresiones_ast.Add(u, expresiones_ast.Root(2, expresiones_ast.Add(expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2))), uno))),))
                return base if _tiende_a_infinito(u, var, punto, lado) >= 0 else \
                    expresiones_ast.Neg(expresiones_ast.Call("ln", (expresiones_ast.Add(expresiones_ast.Neg(u), expresiones_ast.Root(2, expresiones_ast.Add(expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2))), uno))),)))
            if n.name == "acosh":
                return expresiones_ast.Call("ln", (expresiones_ast.Add(u, expresiones_ast.Root(2, expresiones_ast.Sub(expresiones_ast.Pow(u, expresiones_ast.Num(Fraction(2))), uno))),))
            if n.name in ("asin", "acos") and mvexpr_walk.depends(u, var):
                # asin u = π/2 − acos u: en u → 1 el término que se cancela tiene la
                # forma √(2(1 − u)) que sí se sabe (y simétrico en −1)
                try:
                    lu = _limite_externo(u, var, punto, lado, Trace())
                    vu = mvexpr_valor_exacto.exact_value(lu.expr) if lu.expr is not None else None
                except (NoSe, UnsupportedError, ValidationError, RecursionError):
                    vu = None
                if n.name == "asin" and vu == 1:
                    return expresiones_ast.Sub(pi_2, expresiones_ast.Call("acos", (u,)))
                if n.name == "asin" and vu == -1:
                    return expresiones_ast.Sub(expresiones_ast.Call("acos", (expresiones_ast.Neg(u),)), pi_2)
                if n.name == "acos" and vu == -1:
                    return expresiones_ast.Sub(expresiones_ast.Const("pi"), expresiones_ast.Call("acos", (expresiones_ast.Neg(u),)))
            s_ = _tiende_a_infinito(u, var, punto, lado) if n.name in ("atan", "tanh", "ln") else 0
            if s_ and n.name == "atan":
                return expresiones_ast.Sub(expresiones_ast.Mul(expresiones_ast.Num(Fraction(s_)), pi_2), expresiones_ast.Call("atan", (expresiones_ast.Div(uno, u),)))
            if s_ and n.name == "tanh":
                ex = expresiones_ast.Call("exp", (expresiones_ast.Mul(expresiones_ast.Num(Fraction(2 * s_)), u),))
                return expresiones_ast.Mul(expresiones_ast.Num(Fraction(s_)),
                              expresiones_ast.Sub(uno, expresiones_ast.Div(expresiones_ast.Num(Fraction(2)), expresiones_ast.Add(ex, uno))))
            if s_ > 0 and n.name == "ln":
                # ln(eᵍ + resto) = g + ln(1 + resto·e^(−g)) con g → +∞
                terminos = []

                def aplana(t, signo):
                    if isinstance(t, expresiones_ast.Add):
                        aplana(t.left, signo)
                        aplana(t.right, signo)
                    elif isinstance(t, expresiones_ast.Sub):
                        aplana(t.left, signo)
                        aplana(t.right, -signo)
                    else:
                        terminos.append(t if signo > 0 else expresiones_ast.Neg(t))
                aplana(u, 1)
                for t in terminos:
                    if isinstance(t, expresiones_ast.Call) and t.name == "exp" and \
                            _tiende_a_infinito(t.args[0], var, punto, lado) > 0:
                        g = t.args[0]
                        resto = [x for x in terminos if x is not t]
                        if not resto:
                            return g
                        suma = resto[0]
                        for x in resto[1:]:
                            suma = expresiones_ast.Add(suma, x)
                        return expresiones_ast.Add(g, expresiones_ast.Call("ln", (expresiones_ast.Add(uno, expresiones_ast.Mul(
                            suma, expresiones_ast.Call("exp", (expresiones_ast.Neg(g),)))),)))
            return expresiones_ast.Call(n.name, (u,))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(rec(n.base), rec(n.exponent))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(rec(n.arg))
        return n
    try:
        nueva = rec(e)
    except (NoSe, UnsupportedError, ValidationError, RecursionError):
        return e
    if nueva == e:
        return e
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        return MI._limpio(nueva)   # 1 − (1 − 2/(e^(2x) + 1)) → 2/(e^(2x) + 1)
    except Exception:  # noqa: BLE001
        return nueva


def _limite_externo(expresion: expresiones_ast.Expr, var: str, punto: str, lado: str = "",
                    trace: Trace | None = None, *, _solo_valor: bool = False) -> Limite:
    trace = trace if trace is not None else Trace()
    nueva = _potencias_variables(expresion, var)
    if nueva is not expresion:
        try:
            t2 = Trace()
            r = _limite(nueva, var, punto, lado, t2, _solo_valor=_solo_valor)
            tipo0 = "" if _solo_valor else _tipo(expresion, var, punto, 1 if lado != "-" else -1)
            if not _solo_valor:
                trace.regla("limite.exp_ln", f"f^g = e^(g·ln f): {mvexpr_presentacion.text(nueva)}",
                            why="base y exponente variables: el exponente g·ln f se desarrolla "
                                "exacto (ln de productos y potencias) antes de buscar órdenes",
                            latex=LX.paso(expresion, nueva, relacion=LX.IGUAL))
                for paso in t2:
                    trace.steps.append(paso)
            return Limite(r.valor, r.expr, r.laterales, tipo0 or r.indeterminacion,
                          r.procedimiento, r.metodo)
        except (NoSe, UnsupportedError):
            pass
    try:
        return _limite(expresion, var, punto, lado, trace, _solo_valor=_solo_valor)
    except NoSe as fallo:
        sin_abs = _quita_abs(expresion, var, punto, lado)
        if sin_abs != expresion:
            # |x + 1| = x + 1 cerca de +∞: con el signo fijo, |u| es ±u
            try:
                t2 = Trace()
                r = _limite_externo(sin_abs, var, punto, lado, t2, _solo_valor=_solo_valor)
                if not _solo_valor:
                    trace.regla("limite.signo_fijo", f"|u| = ±u con el signo de u fijo cerca del "
                                                     f"punto: {mvexpr_presentacion.text(sin_abs)}")
                    trace.steps.extend(t2.steps)
                return r
            except (NoSe, UnsupportedError, ValidationError):
                pass
        junta = _junta_logaritmos(expresion)
        if junta != expresion:
            # ln(x + 1) − ln(x) → ln((x + 1)/x): los principales ya no se cancelan
            try:
                t2 = Trace()
                r = _limite(junta, var, punto, lado, t2, _solo_valor=_solo_valor)
                if not _solo_valor:
                    trace.regla("limite.junta_ln", f"ln a ± ln b = ln(a·b^±1): {mvexpr_presentacion.text(junta)}",
                                why="la diferencia de logaritmos cancela los términos "
                                    "principales; como un solo logaritmo, no")
                    trace.steps.extend(t2.steps)
                return r
            except (NoSe, UnsupportedError, ValidationError):
                pass
        reescrita = _reescritura_asintotica(expresion, var, punto, lado)
        if reescrita != expresion:
            try:
                t2 = Trace()
                r = _limite_externo(reescrita, var, punto, lado, t2, _solo_valor=_solo_valor)
                if not _solo_valor:
                    trace.regla("limite.reescritura", f"forma asintótica: {mvexpr_presentacion.text(reescrita)}",
                                why="atan u = ±π/2 − atan(1/u), tanh u = ±(1 − 2/(e^(±2u) + 1)), "
                                    "asinh/acosh como logaritmos y ln(eᵍ + …) = g + ln(1 + …·e^(−g)) "
                                    "cuando u → ∞: así los términos que se cancelan tienen serie")
                    trace.steps.extend(t2.steps)
                return r
            except (NoSe, UnsupportedError, ValidationError):
                pass
        por_ln = _por_logaritmo(expresion, var, punto, lado, trace)
        if por_ln is not None:
            return por_ln
        if "Puiseux" not in str(fallo):
            raise
        r = _puiseux(expresion, var, punto, lado, trace)
        if r is None:
            raise
        return r


def _puiseux(expresion: expresiones_ast.Expr, var: str, punto: str, lado: str, trace: Trace):
    """x = sᵈ (d = mcm de los índices de las raíces) en 0/±∞; x = p ± sᵈ en un
    punto finito p con lado elegido. Las potencias fraccionarias pasan a enteras y
    vuelven a valer Taylor/Laurent (series de Puiseux en x)."""
    indices: set[int] = set()

    def busca(n):
        if isinstance(n, expresiones_ast.Pow):
            q = mvexpr_valor_exacto.exact_value(n.exponent)
            if q is not None and mvexpr_walk.depends(n.base, var):
                indices.add(Fraction(q).denominator)
        if isinstance(n, expresiones_ast.Root) and mvexpr_walk.depends(n.radicand, var):
            indices.add(n.degree)
        for h in _hijos_l(n):
            busca(h)

    busca(expresion)
    d = 1
    for k in indices:
        d = d * k // math.gcd(d, k)
    p = punto.strip()
    if d == 1:
        return None
    if p in ("-oo", "-inf", "-∞") and d % 2 == 0:
        return None
    s = "_s" if var != "_s" else "_r"
    nueva0 = mvexpr_walk.substitute(expresion, var, expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(Fraction(d))))

    # Los caminos de 0 y ±∞ quedan exactamente como estaban (sin verificación
    # nueva): no se cambia el comportamiento ya cubierto.
    if p.lstrip("+") in ("oo", "inf", "∞", "-oo", "-inf", "-∞"):
        return _puiseux_calcula(_potencia_entera(nueva0, s, d), s, d, var, p, lado, trace,
                                f"{var} = {s}^{d}")
    if p in ("0", "0+") and lado in ("+", "") and p != "0-":
        return _puiseux_calcula(_potencia_entera(nueva0, s, d), s, d, var, "0", "+", trace,
                                f"{var} = {s}^{d}")
    if p == "0-":
        return None                      # comportamiento previo: sin rama para 0⁻

    # Punto finito: sustitución x = p ± sᵈ, con verificación fail-closed.
    q = mvexpr_valor_exacto.exact_value(mvexpr_parser.parse(p))
    if q is None or mvexpr_walk.variables(expresion) - {var}:
        return None                      # punto no exacto o parámetros: fail closed
    a = expresiones_ast.Num(Fraction(q))
    if lado in ("+", "-"):
        return _puiseux_finito(expresion, var, a, 1 if lado == "+" else -1, d, s, trace)
    if lado == "":
        t_plus, t_menos = Trace(), Trace()
        try:
            rp = _puiseux_finito(expresion, var, a, 1, d, s, t_plus)
            rm = _puiseux_finito(expresion, var, a, -1, d, s, t_menos)
        except (NoSe, UnsupportedError, ValidationError):
            return None
        if rp is None or rm is None or not _iguales(
                (0, rp.texto(), rp.expr), (0, rm.texto(), rm.expr)):
            return None                  # lados distintos o rama ambigua: fail closed
        trace.regla("limite.puiseux",
                    f"{var} = {mvexpr_presentacion.text(a)} ± {s}^{d}: ambos lados dan {rp.texto()}",
                    why="en el punto de rama se calculan las dos sustituciones x = p ± sᵈ; "
                        "solo se acepta el límite si coinciden")
        trace.extend(t_plus)
        trace.extend(t_menos)
        return rp
    return None


def _puiseux_calcula(nueva: expresiones_ast.Expr, s: str, d: int, var: str, nuevo_punto: str, lado: str,
                     trace: Trace, sust_txt: str):
    """Parte común: resolver el límite en la variable auxiliar y volcar la traza."""
    t2 = Trace()
    r = _limite(nueva, s, nuevo_punto, lado, t2)
    trace.regla("limite.puiseux", f"{sust_txt}: {mvexpr_presentacion.text(nueva)}",
                why="las potencias de exponente fraccionario se vuelven enteras y el "
                    "desarrollo en serie vuelve a ser de Taylor/Laurent")
    trace.extend(t2)
    return r


def _sustituye_finito(expresion: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, signo: int, d: int,
                      s: str) -> expresiones_ast.Expr:
    """x = a ± sᵈ: x − a = signo·sᵈ y a − x = −signo·sᵈ se reescriben como
    monomiales de s antes de aplicar _potencia_entera. Así ᵏ√(p − x) en p⁻ usa
    la rama positiva (radicando sᵈ > 0), mientras que ᵏ√(x − p) en p⁻ queda como
    raíz de −sᵈ y _potencia_entera la rechaza si la rama es ambigua."""
    sd = expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(Fraction(d)))
    x = expresiones_ast.Sym(var)
    x_sust = expresiones_ast.Add(a, sd) if signo > 0 else expresiones_ast.Sub(a, sd)
    x_menos_a = sd if signo > 0 else expresiones_ast.Neg(sd)
    a_menos_x = expresiones_ast.Neg(sd) if signo > 0 else sd

    def es_punto(n):
        v = mvexpr_valor_exacto.exact_value(n)
        return v is not None and Fraction(v) == Fraction(a.value)

    def rec(n):
        if isinstance(n, expresiones_ast.Sym) and n.name == var:
            return x_sust
        if isinstance(n, expresiones_ast.Sub) and n.left == x and es_punto(n.right):
            return x_menos_a
        if isinstance(n, expresiones_ast.Sub) and es_punto(n.left) and n.right == x:
            return a_menos_x
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(rec(n.arg))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(rec(n.base), rec(n.exponent))
        if isinstance(n, expresiones_ast.Root):
            return expresiones_ast.Root(n.degree, rec(n.radicand))
        if isinstance(n, expresiones_ast.Call):
            return expresiones_ast.Call(n.name, tuple(rec(z) for z in n.args))
        return n

    return _potencia_entera(rec(expresion), s, d)


def _puiseux_finito(expresion, var, a, signo, d, s, trace):
    nueva = _sustituye_finito(expresion, var, a, signo, d, s)
    r = _puiseux_calcula(nueva, s, d, var, "0", "+", trace,
                         f"{var} = {mvexpr_presentacion.text(a)} {'+' if signo > 0 else '−'} {s}^{d}")
    ident = _identidad_raices(expresion, var, a, signo, d, s, r)
    if ident is False:
        raise _no("Puiseux: la identidad exacta (√A−√B) contradice el límite calculado")
    if _verifica_puiseux_finito(expresion, var, a, signo, r) is not True:
        raise _no("Puiseux: verificación numérica de alta precisión no concluyente "
                  "(fail closed)")
    return r


def _identidad_raices(expresion, var, a, signo, d, s, resultado):
    """(√A − √B) = (A − B)/(√A + √B): forma algebraica independiente de la serie.
    None si el patrón no aplica; True si coincide con el límite; False si lo contradice."""
    if not (isinstance(expresion, expresiones_ast.Sub)
            and isinstance(expresion.left, expresiones_ast.Root) and expresion.left.degree == 2
            and isinstance(expresion.right, expresiones_ast.Root) and expresion.right.degree == 2):
        return None
    A, B = expresion.left.radicand, expresion.right.radicand
    racional = expresiones_ast.Div(expresiones_ast.Sub(A, B), expresiones_ast.Add(expresiones_ast.Root(2, A), expresiones_ast.Root(2, B)))
    nueva = _sustituye_finito(racional, var, a, signo, d, s)
    t = Trace()
    try:
        r2 = _limite(nueva, s, "0", "+", t)
    except (NoSe, UnsupportedError, ValidationError):
        return None
    return _iguales((0, r2.texto(), r2.expr), (0, resultado.texto(), resultado.expr))


def _eval_dec(e: expresiones_ast.Expr, env: dict, ctx):
    """Evaluación con ``decimal`` de alta precisión del subconjunto de expresiones
    que aparecen en los límites con radicales; lo demás se rechaza como no
    concluyente. Es un oráculo independiente del motor de series."""
    if isinstance(e, expresiones_ast.Num):
        return ctx.create_decimal(e.value.numerator) / ctx.create_decimal(e.value.denominator)
    if isinstance(e, expresiones_ast.Sym):
        return env[e.name]
    if isinstance(e, expresiones_ast.Const):
        if e.name == "pi":
            return ctx.create_decimal("3.14159265358979323846264338327950288419716939937510")
        if e.name == "e":
            return ctx.create_decimal("2.71828182845904523536028747135266249775724709369995")
        raise ValueError("constante no evaluable en alta precisión")
    if isinstance(e, expresiones_ast.Neg):
        return -_eval_dec(e.arg, env, ctx)
    if isinstance(e, expresiones_ast.Add):
        return _eval_dec(e.left, env, ctx) + _eval_dec(e.right, env, ctx)
    if isinstance(e, expresiones_ast.Sub):
        return _eval_dec(e.left, env, ctx) - _eval_dec(e.right, env, ctx)
    if isinstance(e, expresiones_ast.Mul):
        return _eval_dec(e.left, env, ctx) * _eval_dec(e.right, env, ctx)
    if isinstance(e, expresiones_ast.Div):
        return _eval_dec(e.left, env, ctx) / _eval_dec(e.right, env, ctx)
    if isinstance(e, expresiones_ast.Pow):
        base = _eval_dec(e.base, env, ctx)
        q = mvexpr_valor_exacto.exact_value(e.exponent)
        if q is not None:
            q = Fraction(q)
            valor = ctx.power(abs(base),
                              ctx.create_decimal(q.numerator) / ctx.create_decimal(q.denominator))
            if base < 0:
                if q.denominator % 2 == 0:
                    raise ValueError("potencia par de un negativo")
                return -valor if q.numerator % 2 else valor
            return valor
        return ctx.power(base, _eval_dec(e.exponent, env, ctx))
    if isinstance(e, expresiones_ast.Root):
        rad = _eval_dec(e.radicand, env, ctx)
        if rad < 0:
            if e.degree % 2 == 0:
                raise ValueError("raíz par de un negativo")
            return -(ctx.power(abs(rad), ctx.create_decimal(1) / ctx.create_decimal(e.degree)))
        return ctx.power(rad, ctx.create_decimal(1) / ctx.create_decimal(e.degree))
    if isinstance(e, expresiones_ast.Call):
        args = tuple(_eval_dec(z, env, ctx) for z in e.args)
        if e.name == "ln":
            return args[0].ln()
        if e.name == "exp":
            return args[0].exp()
        if e.name == "sqrt":
            return args[0].sqrt()
        if e.name == "abs":
            return args[0].copy_abs()
        raise ValueError(f"función no evaluable en alta precisión: {e.name}")
    raise ValueError(f"nodo no evaluable en alta precisión: {type(e).__name__}")


def _verifica_puiseux_finito(expresion, var, a, signo, resultado):
    """Oráculo independiente: evalúa la expresión ORIGINAL con ``decimal`` a 60
    cifras acercándose a p por el lado pedido. True si confirma, False si
    contradice, None si no concluye (en cuyo caso el llamador falla cerrado)."""
    try:
        with localcontext() as ctx:
            ctx.prec = 60
            punto = ctx.create_decimal(a.value.numerator) / ctx.create_decimal(a.value.denominator)
            inf_signo = 0
            if resultado.expr is not None and not mvexpr_walk.variables(resultado.expr):
                objetivo = _eval_dec(resultado.expr, {}, ctx)
            elif resultado.valor == "+∞":
                objetivo, inf_signo = None, 1
            elif resultado.valor == "−∞":
                objetivo, inf_signo = None, -1
            else:
                return None
            muestras = []
            for k in (4, 8, 12, 20, 32, 48):
                h = ctx.power(ctx.create_decimal(10), -k)
                muestras.append(_eval_dec(expresion, {var: punto + signo * h}, ctx))
            if inf_signo:
                finitos = [v for v in muestras if v.is_finite()]
                if len(finitos) < 4:
                    return None
                positivo = inf_signo > 0
                crece = abs(finitos[-1]) > abs(finitos[0]) and \
                    all((v > 0) == positivo for v in finitos[-3:])
                return True if crece else False
            if any(not v.is_finite() for v in muestras):
                return None
            errores = [abs(v - objetivo) for v in muestras]
            tol = ctx.create_decimal("1e-12") * max(Decimal(1), abs(objetivo))
            if errores[-1] >= tol:
                return None
            return True if all(b <= a for a, b in zip(errores, errores[1:])) else None
    except Exception:  # noqa: BLE001 - cualquier duda es no concluyente
        return None


def _potencia_entera(e: expresiones_ast.Expr, s: str, d: int) -> expresiones_ast.Expr:
    """(sᵈ)^q → s^(d·q) and ᵏ√(sᵈ) → s^(d/k) when the result is an integer power.
    En el camino finito por la izquierda aparece −sᵈ: una raíz par o una potencia
    de denominador par cambiaría de rama y se rechaza (fail closed); la raíz impar
    de −sᵈ sí es real y se escribe con su signo."""
    base = expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(Fraction(d)))
    base_neg = expresiones_ast.Neg(base)

    def r(n):
        if isinstance(n, expresiones_ast.Pow):
            q = mvexpr_valor_exacto.exact_value(n.exponent)
            if q is not None:
                q = Fraction(q)
                if n.base == base and (q * d).denominator == 1:
                    return expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(q * d))
                if n.base == base_neg:
                    if q.denominator % 2 == 0:
                        raise _no(f"Puiseux: potencia de signo ambiguo ({mvexpr_presentacion.text(n)})")
                    if (q * d).denominator == 1:
                        pot = expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(q * d))
                        return expresiones_ast.Neg(pot) if q.numerator % 2 else pot
        if isinstance(n, expresiones_ast.Root):
            if n.radicand == base and d % n.degree == 0:
                return expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(Fraction(d // n.degree)))
            if n.radicand == base_neg:
                if n.degree % 2 == 0:
                    raise _no(f"Puiseux: raíz par de −{s}^{d} (signo ambiguo)")
                if d % n.degree == 0:
                    return expresiones_ast.Neg(expresiones_ast.Pow(expresiones_ast.Sym(s), expresiones_ast.Num(Fraction(d // n.degree))))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(r(n.left), r(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(r(n.arg))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(r(n.base), r(n.exponent))
        if isinstance(n, expresiones_ast.Root):
            return expresiones_ast.Root(n.degree, r(n.radicand))
        if isinstance(n, expresiones_ast.Call):
            return expresiones_ast.Call(n.name, tuple(r(a) for a in n.args))
        return n

    return r(e)


def _hijos_l(n):
    if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return (n.left, n.right)
    if isinstance(n, expresiones_ast.Neg):
        return (n.arg,)
    if isinstance(n, expresiones_ast.Pow):
        return (n.base, n.exponent)
    if isinstance(n, expresiones_ast.Root):
        return (n.radicand,)
    if isinstance(n, expresiones_ast.Call):
        return n.args
    return ()


def _limite(expresion: expresiones_ast.Expr, var: str, punto: str, lado: str, trace: Trace,
            *, _solo_valor: bool = False) -> Limite:
    infinito = punto.strip().lstrip("+-") in ("oo", "inf", "∞")
    lados = [1] if infinito else ([1] if lado == "+" else [-1] if lado == "-" else [1, -1])
    tipo = "" if _solo_valor else _tipo(expresion, var, punto, lados[0])
    if not _solo_valor:
        if tipo:
            trace.regla("limite.indeterminacion", f"indeterminación {tipo}",
                        why="sustituir directamente no decide: hay que comparar órdenes")
        trace.metodo("limite.ordenes", "término principal en la escala potencia · exponencial · "
                     "logaritmo, con series de Taylor/Laurent cuando los principales se cancelan",
                     why="es el método de los infinitésimos equivalentes y de Taylor hecho "
                         "exacto: no depende de muestrear cerca del punto",
                     alternatives=(("L'Hôpital", "derivar arriba y abajo da lo mismo en 0/0 y "
                                    "∞/∞, pero puede no terminar (e^x/e^x) y no sirve para ∞−∞ "
                                    "sin reescribir"),))
    resultados = []
    for s in lados:
        w = _a_w(expresion, var, punto, s)
        w = _normaliza_antes(w, trace)
        t = principal(w, trace)
        texto, valor = _valor(t)
        if not _solo_valor and isinstance(t, Termino) and not isinstance(t, _CeroAcotado):
            trace.regla("limite.principal",
                        f"{'x → ' + punto + ('⁺' if s > 0 else '⁻') if not infinito else ''}"
                        f" término principal: {_texto_termino(t, var, punto, s)}",
                        after=texto)
        resultados.append((s, texto, valor))
    if len(resultados) == 2 and not _iguales(resultados[0], resultados[1]):
        laterales = tuple(("la derecha" if s > 0 else "la izquierda", v) for s, v, _ in resultados)
        pasos_lat = (
            f"Límite por la derecha: {resultados[0][1]}",
            f"Límite por la izquierda: {resultados[1][1]}",
            "Los límites laterales no coinciden, por lo que el límite bilateral no existe.",
        )
        return Limite("no existe", None, laterales, tipo, pasos_lat, "laterales")
    _, texto, valor = resultados[0]
    proc_pasos: tuple[str, ...] = ()
    proc_metodo: str = ""
    if not _solo_valor:
        try:
            from academic_core.domain.circuits.mathlab import limites_completo
            if not limites_completo._RESOLVIENDO:
                p_res = limites_completo.resolver_limite_completo(expresion, var, punto, lado)
                if p_res and p_res.pasos and _iguales(
                        (0, p_res.valor, p_res.expr), (0, texto, valor)):
                    proc_pasos = tuple(p_res.como_lineas())
                    proc_metodo = p_res.metodo
                    for paso in p_res.pasos:
                        trace.regla(paso.regla or f"limite.{proc_metodo}", paso.titulo,
                                    before=paso.antes, after=paso.despues, why=paso.justificacion,
                                    latex=paso.latex)
        except Exception:
            pass
    return Limite(texto, valor, (), tipo, proc_pasos, proc_metodo)


def _iguales(a, b) -> bool:
    """Two one-sided results agree by VALUE (their texts may be written differently)."""
    if a[2] is None or b[2] is None:
        return a[1] == b[1]
    if mvexpr_walk.variables(a[2]) or mvexpr_walk.variables(b[2]):
        # con parámetros (ln(a) por ambos lados) no hay valor numérico: se compara la
        # diferencia simplificada, y si no se anula, en unos cuantos valores
        if _cero_sin_suponer(_limpio(expresiones_ast.Sub(a[2], b[2]))) or a[1] == b[1]:
            return True
        libres = sorted(mvexpr_walk.variables(a[2]) | mvexpr_walk.variables(b[2]))
        for prueba in (Fraction(7, 3), Fraction(13, 5), Fraction(1, 7)):
            env = {v: prueba for v in libres}
            x, y = mvexpr_evaluacion_especiales.evaluate(a[2], env), mvexpr_evaluacion_especiales.evaluate(b[2], env)
            if x is None or y is None or abs(x - y) > 1e-12 * max(1.0, abs(x)):
                return False
        return True
    x, y = mvexpr_evaluacion_especiales.evaluate(a[2]), mvexpr_evaluacion_especiales.evaluate(b[2])
    return x is not None and y is not None and abs(x - y) <= 1e-12 * max(1.0, abs(x))


def _texto_termino(t: Termino, var: str, punto: str, lado: int) -> str:
    """The principal term in the student's variable."""
    infinito = punto.strip().lstrip("+-") in ("oo", "inf", "∞")
    if infinito:
        base = var if not punto.strip().startswith("-") else f"(−{var})"
    else:
        a = punto.strip()
        base = f"({var} − {a})" if lado > 0 else f"({a} − {var})"
        base = f"1/{base}"
    partes = [mvexpr_presentacion.text(t.c)]
    if t.p:
        partes.append(_potencia(base, t.p))
    if t.q:
        q = t.q if t.q.denominator < 10 ** 4 else f"{float(t.q):.6g}"
        partes.append(f"e^({_menos(q)}·{base})")
    if t.r:
        partes.append(f"ln({base})" + ("" if t.r == 1 else mvexpr_presentacion.superindice(t.r)))
    if t.s:
        partes.append(f"ln(ln({base}))" + ("" if t.s == 1 else mvexpr_presentacion.superindice(t.s)))
    return "·".join(partes)


def _potencia(base: str, e) -> str:
    """base^e en superíndice cuando la base es un símbolo solo (n⁻²).

    Con una base compuesta (1/(x − a)) se deja la potencia explícita: un
    superíndice sobre un cociente se lee mal.
    """
    if e == 1:
        return base
    if base.strip("()").replace("−", "").isalpha():
        alto = mvexpr_presentacion.superindice(e)
        return f"{base}{alto}" if alto != str(e) else f"{base}^({e})" if "/" in alto or alto.startswith("-") else f"{base}^{e}"
    return f"{base}^({e})"


def _menos(valor) -> str:
    """El signo menos del Unicode («−»), que no es el guion del teclado («-»)."""
    return str(valor).replace("-", "−")


# ---------------------------------------------------------------------------
# second path
# ---------------------------------------------------------------------------


def comprobacion_numerica(expresion: expresiones_ast.Expr, var: str, punto: str, lado: int,
                          resultado: Limite) -> tuple[bool, str]:
    ok, detalle = _comprobacion_directa(expresion, var, punto, lado, resultado)
    if ok:
        return ok, detalle
    inconcluso = ok is None
    # en escala logarítmica: e^√x/x¹⁰⁰ solo crece pasado x ≈ 10⁷ y e^(−x²)·x¹⁰⁰⁰ desborda
    # antes de bajar; ln f se evalúa sin desbordar (auditoría 2026-10-12)
    if resultado.valor == "+∞":
        objetivo = Limite("+∞", None)
    elif resultado.valor == "0":
        objetivo = Limite("−∞", None)
    elif resultado.expr is not None and not mvexpr_walk.variables(resultado.expr):
        v = mvexpr_evaluacion_especiales.valor_real(resultado.expr, {})
        if v is None or v <= 0:
            return ok, detalle
        objetivo = Limite("", _limpio(expresiones_ast.Call("ln", (resultado.expr,))))
    else:
        return ok, detalle
    L = _ln_suma(expresion)
    if L is None or isinstance(L, expresiones_ast.Call) and L.name == "ln" and L.args[0] == expresion:
        return ok, detalle
    ok2, detalle2 = _comprobacion_directa(_limpio(L), var, punto, lado, objetivo)
    if ok2:
        return True, f"en escala logarítmica: ln f {detalle2}"
    return (None, detalle) if inconcluso or ok2 is None else (False, detalle)


def _comprobacion_directa(expresion: expresiones_ast.Expr, var: str, punto: str, lado: int,
                          resultado: Limite) -> tuple[bool, str]:
    """Evaluate approaching the point and compare with the claimed limit.

    Auditoría 2026-10-12: con solo las dos muestras más finas, la cancelación en
    coma flotante ((eˣ − 1 − x − x²/2)/x³), el desbordamiento (e^(1/x)) y los
    crecimientos lentos (ln x → −∞, ln⁵x/x^0.1 → 0 pasado x = e⁵⁰) daban
    «discrepa» a límites correctos. Ahora: muestras desde h = ½ hasta h = 2⁻⁴⁰
    (o x hasta 2¹⁰⁰⁰), un desbordamiento cuenta como ±∞, y un valor finito se
    acepta si las muestras se acercan a él (error decreciente) hasta quedar
    dentro de la tolerancia antes de que el redondeo las estropee."""
    infinito = punto.strip().lstrip("+-") in ("oo", "inf", "∞")
    signo_inf = -1 if punto.strip().startswith("-") else 1
    centro = None if infinito else float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(punto), {}))
    pasos = (list(range(2, 31)) + [32, 40, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1000]
             if infinito else list(range(1, 41)))
    valores: list[tuple[float, float]] = []
    for k in pasos:
        x = signo_inf * 2.0 ** k if infinito else centro + lado * 2.0 ** -k
        if not infinito and x == centro:
            break
        try:
            v = mvexpr_evaluacion_especiales.valor_real(expresion, {var: x})
        except OverflowError:
            v = math.inf if resultado.valor == "+∞" else -math.inf if resultado.valor == "−∞" \
                else None
        except (ValueError, ZeroDivisionError):
            v = None
        if v is not None and not math.isnan(v):
            valores.append((float(k), float(v)))
    if len(valores) < 3:
        return False, "no se puede evaluar cerca del punto"
    ultimo = valores[-1][1]
    if resultado.valor in ("+∞", "−∞"):
        positivo = resultado.valor == "+∞"
        # hasta el mayor |f|: después el redondeo puede hundirlo ((1 + 2⁻⁶⁴)^… = 1)
        tope = max(range(len(valores)), key=lambda i: abs(valores[i][1]))
        cola = valores[max(0, tope - 3):tope + 1]
        ultimo = valores[tope][1]
        if len(cola) < 2:
            return False, f"último valor {ultimo:.4g}"
        signo = all((v > 0) == positivo for _, v in cola)
        crece = all(abs(b) >= abs(a) * 0.999 for (_, a), (_, b) in zip(cola, cola[1:]))
        if math.isinf(ultimo) or abs(ultimo) > 1e6:
            return signo and crece, f"último valor {ultimo:.4g}"
        # crecimiento lento (logarítmico): los incrementos no se apagan geométricamente
        inc = [abs(b - a) for (_, a), (_, b) in zip(cola, cola[1:])]
        sigue = tope >= len(valores) - 2 and inc[0] > 0 and inc[-1] >= 0.5 * inc[0]
        return signo and crece and sigue, f"último valor {ultimo:.4g} (crece sin cota)"
    if resultado.expr is None:
        return True, "sin valor que comparar"
    objetivo = float(mvexpr_evaluacion_especiales.valor_real(resultado.expr, {}))
    tol = 1e-6 * max(1.0, abs(objetivo))
    errores = [abs(v - objetivo) if math.isfinite(v) else math.inf for _, v in valores]
    mejor = min(range(len(errores)), key=errores.__getitem__)
    if errores[mejor] < tol:
        # se acerca: el error baja en los pasos que llevan al mejor
        tramo = errores[max(0, mejor - 2):mejor + 1]
        acerca = (errores[0] < tol or errores[mejor] < 1e-3 * errores[0]
                  or all(b <= a * 1.0001 + 1e-15 for a, b in zip(tramo, tramo[1:])))
        return acerca, f"f cerca del punto ≈ {valores[mejor][1]:.10g} (error {errores[mejor]:.2g})"
    # Aitken Δ² en ternas consecutivas donde el error aún baja: acelera las
    # convergencias tipo h^m antes de que la cancelación estropee las muestras
    vs = [v for _, v in valores]
    for i in range(len(vs) - 2):
        a, b, c = vs[i:i + 3]
        if not all(map(math.isfinite, (a, b, c))):
            continue
        den = (c - b) - (b - a)
        if den == 0 or not (errores[i] > errores[i + 1] > errores[i + 2]):
            continue
        aitken = c - (c - b) ** 2 / den
        if abs(aitken - objetivo) < 1e-5 * max(1.0, abs(objetivo)) and errores[i + 2] < 0.1:
            return True, (f"f cerca del punto ≈ {c:.10g}; extrapolado (Aitken) "
                          f"{aitken:.10g}")
    # convergencia lenta (√x·ln x → 0): el error baja de forma sostenida y ya es pequeño
    finitos = [e for e in errores if math.isfinite(e)]
    cola = finitos[-6:]
    baja = len(cola) >= 4 and all(b < a for a, b in zip(cola, cola[1:])) and cola[-1] < 0.5 * cola[0]
    if baja and cola[-1] < 1e-2 * max(1.0, abs(objetivo)):
        return True, f"f cerca del punto ≈ {ultimo:.8g}, el error baja de {cola[0]:.2g} a {cola[-1]:.2g}"
    if len(finitos) >= 8 and all(b < a for a, b in zip(finitos[-8:], finitos[-7:])):
        # se acerca sin parar pero despacio (logarítmicamente): ni confirma ni contradice
        return None, (f"no concluyente: el error baja sin parar ({finitos[-8]:.2g} → "
                      f"{finitos[-1]:.2g}) pero muy despacio para la coma flotante")
    return False, f"f cerca del punto ≈ {ultimo:.8g}"


# ---------------------------------------------------------------------------
# limits with parameters (exam type 8)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Caso:
    condicion: str
    valor: str


def limite_con_parametro(expresion: expresiones_ast.Expr, var: str, punto: str, parametro: str,
                         lado: str = "", trace: Trace | None = None) -> tuple[Caso, ...]:
    """The limit as a function of the parameter: generic case, the values of the
    parameter that annul an assumed coefficient, and sign intervals when the sign of
    a parametric coefficient decides ±∞."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    _PARAMETROS.clear()
    _PARAMETROS.add(parametro)
    _SUPUESTOS.clear()
    signo_de = None
    generico = None
    simbolico = True
    try:
        generico = limite(expresion, var, punto, lado, Trace())
    except NecesitaSigno as exc:
        signo_de = exc.coeficiente
    except NoSe:
        simbolico = False
    finally:
        supuestos = list(_SUPUESTOS)
        _PARAMETROS.clear()
        _SUPUESTOS.clear()

    _en_cache: dict[expresiones_ast.Expr, str] = {}

    def en(v: expresiones_ast.Expr) -> str:
        hit = _en_cache.get(v)
        if hit is not None:
            return hit
        try:
            # 1^x, 0·x…: se simplifica antes, o (1^x − 1)/x no se sabría
            res = _limite_valor(_limpio(mvexpr_walk.substitute(expresion, parametro, v)), var, punto,
                                lado).texto()
        except Exception as exc:  # noqa: BLE001
            res = f"no lo sé ({str(exc)[:60]})"
        _en_cache[v] = res
        return res

    def num(q: Fraction) -> expresiones_ast.Expr:
        return expresiones_ast.Num(q) if q >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-q))

    if not simbolico:
        casos = _barrido(expresion, var, punto, lado, parametro, en, num)
    else:
        especiales: dict[float, expresiones_ast.Expr] = {}
        for c in supuestos + ([signo_de] if signo_de is not None else []):
            try:
                for r in RZ.ceros(c, parametro).raices:
                    especiales[round(r.x, 10)] = r.valor if r.exacta else expresiones_ast.Num(Fraction(r.x))
            except Exception:  # noqa: BLE001
                continue
        puntos = sorted(especiales.items())
        casos = []
        if generico is not None:
            excepto = ", ".join(f"{parametro} ≠ {mvexpr_presentacion.text(v)}" for _, v in puntos)
            casos.append(Caso(excepto or "para todo " + parametro, generico.texto()))
            for _, v in puntos:
                casos.append(Caso(f"{parametro} = {mvexpr_presentacion.text(v)}", en(v)))
        else:
            bordes = [None] + [x for x, _ in puntos] + [None]
            exprs = [None] + [v for _, v in puntos] + [None]
            for i in range(len(bordes) - 1):
                a, b = bordes[i], bordes[i + 1]
                pruebas = ([b - 1, b - 2] if a is None and b is not None else
                           [a + 1, a + 2] if b is None and a is not None else
                           [0.0, 1.0] if a is None else [a + (b - a) / 3, a + 2 * (b - a) / 3])
                valores = [en(num(Fraction(t).limit_denominator(1000))) for t in pruebas]
                cond = ("para todo " + parametro if a is None and b is None else
                        f"{parametro} < {mvexpr_presentacion.text(exprs[i + 1])}" if a is None else
                        f"{parametro} > {mvexpr_presentacion.text(exprs[i])}" if b is None else
                        f"{mvexpr_presentacion.text(exprs[i])} < {parametro} < {mvexpr_presentacion.text(exprs[i + 1])}")
                if valores[0] != valores[1]:
                    valores[0] = (f"un valor finito que depende de {parametro} "
                                  f"(p. ej. {valores[0]} y {valores[1]})")
                casos.append(Caso(cond, valores[0]))
                if b is not None:
                    casos.append(Caso(f"{parametro} = {mvexpr_presentacion.text(exprs[i + 1])}", en(exprs[i + 1])))
            casos = _fusiona(casos, parametro)
    for c in casos:
        trace.regla("limite.caso", f"{c.condicion}: {c.valor}",
                    why="un coeficiente que depende del parámetro decide el orden o el signo")
    return tuple(casos)


def _fusiona(casos: list[Caso], parametro: str) -> list[Caso]:
    """Intervals and points in order: merge neighbours with the same value."""
    salida: list[Caso] = []
    for c in casos:
        if salida and salida[-1].valor == c.valor:
            prev = salida.pop()
            izq = prev.condicion.split(" < ")[0] if " < " in prev.condicion and \
                not prev.condicion.startswith(parametro) else None
            der = c.condicion.split(" < ")[-1] if " < " in c.condicion else None
            if c.condicion.startswith(f"{parametro} > "):
                der = None
            texto = (f"{izq} < {parametro}" if izq else parametro) + (f" < {der}" if der else "")
            if not izq and not der:
                texto = (prev.condicion if prev.condicion.startswith(f"{parametro} <") and
                         not c.condicion.startswith(f"{parametro} >") else
                         f"para todo {parametro}")
                if c.condicion.startswith(f"{parametro} > ") and not prev.condicion.startswith(
                        f"{parametro} <"):
                    texto = f"{prev.condicion.split(' < ')[0]} < {parametro}" if " < " in \
                        prev.condicion else c.condicion
            salida.append(Caso(texto if texto != parametro else f"para todo {parametro}", c.valor))
        else:
            salida.append(c)
    return salida


def _barrido(expresion, var, punto, lado, parametro, en, num) -> list[Caso]:
    """A parameter the symbolic engine cannot carry (an exponent): exact limits on a
    scan of rational values, each change of result bisected to a simple rational.

    Malla densa con paso 1/4 en [−10, 10] más malla geométrica (±20, ±40, …
    hasta ±10⁶) a ambos lados: lo que antes se suponía fuera de [−10, 10] ahora
    se muestrea; las sondas no decididas se ignoran y el método declara el
    alcance real.
    """
    muestras = [Fraction(k, 4) for k in range(-40, 41)]
    alcance = _extiende_muestras(muestras, en, num)
    valores = [en(num(m)) for m in muestras]
    # groups of equal results, and the boundary between each pair bisected
    grupos = [[muestras[0], valores[0]]]
    for m, v in zip(muestras[1:], valores[1:]):
        if v != grupos[-1][1]:
            grupos.append([m, v])
    casos: list[Caso] = []
    izquierda = None                      # text of the left end of the current piece
    for g, (inicio, valor) in enumerate(grupos):
        if g + 1 < len(grupos):
            lo = muestras[muestras.index(grupos[g + 1][0]) - 1]
            hi = grupos[g + 1][0]
            for _ in range(30):
                medio = (lo + hi) / 2
                if en(num(medio)) == valor:
                    lo = medio
                else:
                    hi = medio
            c = None
            for den in range(1, 64):
                k = -(-lo.numerator * den // lo.denominator)
                if Fraction(k, den) <= hi:
                    c = Fraction(k, den)
                    break
            c = c if c is not None else hi
            en_c = en(num(c))
            if izquierda == str(c):
                # a one-point group: its value lives only at c
                casos.append(Caso(f"{parametro} = {c}", valor))
                continue
            cond = (f"{izquierda} < {parametro} < {c}" if izquierda is not None
                    else f"{parametro} < {c}")
            casos.append(Caso(cond, valor))
            if en_c != valor and en_c != grupos[g + 1][1]:
                casos.append(Caso(f"{parametro} = {c}", en_c))
                izquierda = str(c)
            elif en_c == valor:
                casos[-1] = Caso(cond.replace(f" < {c}", f" ≤ {c}"), valor)
                izquierda = str(c)
            else:
                izquierda = str(c)
                casos.append(Caso(f"{parametro} = {c}", en_c))
        else:
            casos.append(Caso(f"{parametro} > {izquierda}" if izquierda is not None
                              else f"para todo {parametro}", valor))
    casos = list(dict.fromkeys(casos))
    casos.append(Caso("método", "barrido exacto en el parámetro con paso 1/4 en [−10, 10]"
                               f" y malla geométrica hasta ±{alcance:g}"))
    return casos


def _extiende_muestras(muestras: list, en, num) -> float:
    """Sondas geométricas ±10·2^k (k = 1..17, hasta ±10⁶) decididas que se añaden
    a la malla; devuelve el alcance máximo con sonda decidida (10 si ninguna)."""
    alcance = 10.0
    for signo in (-1, 1):
        for k in range(1, 18):
            m = Fraction(signo * 10 * 2 ** k)
            if abs(m) > 10 ** 6:
                break
            try:
                v = en(num(m))
            except Exception:  # noqa: BLE001 - la sonda no decide: se ignora
                continue
            if isinstance(v, str) and v.startswith("no lo sé"):
                continue
            if m not in muestras:
                muestras.append(m)
            alcance = max(alcance, float(abs(m)))
    muestras.sort()
    return alcance
