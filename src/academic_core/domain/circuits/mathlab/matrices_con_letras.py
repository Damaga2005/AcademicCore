# SPDX-License-Identifier: MIT
"""Matrices con letras: producto, potencia, autovalores y autovectores. [a b; b a] → λ = a + b, a − b.

Los autovalores salen de partir en factores el polinomio característico, con λ
como una letra más: valen los factores de grado 1 y 2. Los autovectores se dan
si todos los factores son de grado 1.
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab.contrato import error, unsupported
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, no_cero, reducida
from academic_core.domain.circuits.mathlab.laplace_inversa_con_letras import _coeficientes, _raiz
from academic_core.domain.circuits.mathlab.trace import Trace

Matriz = list[list[A.Expr]]
_CERO, _UNO = A.Num(Fraction(0)), A.Num(Fraction(1))
_LANDA = "λ"
MAYOR = 4


def lee(filas: object) -> Matriz:
    if not isinstance(filas, (list, tuple)) or not filas:
        raise error("BAD_INPUT", "falta la matriz")
    m = [[mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(v))) for v in (f if isinstance(f, (list, tuple)) else [f])] for f in filas]
    if len({len(f) for f in m}) != 1:
        raise error("BAD_INPUT", "todas las filas tienen que tener los mismos números")
    if len(m) > 6 or len(m[0]) > 6:
        raise unsupported("con letras, las matrices llegan a 6 × 6")
    return m


def con_letras(*matrices: object) -> bool:
    try:
        return any(mvexpr_walk.variables(x) for m in matrices for f in lee(m) for x in f)
    except Exception:  # noqa: BLE001 - lo que no se lee sigue por el camino de los números, que dice qué falla
        return False


def texto(m: Matriz) -> str:
    return "[" + "; ".join(", ".join(mvexpr_presentacion.pretty(x) for x in f) for f in m) + "]"


def _suma(ts: list[A.Expr]) -> A.Expr:
    out = _CERO
    for t in ts:
        out = t if out == _CERO else A.Add(out, t)
    return out if out == _CERO else reducida(out)


def _por(a: A.Expr, b: A.Expr) -> A.Expr:
    return _CERO if _CERO in (a, b) else b if a == _UNO else a if b == _UNO else A.Mul(a, b)


def producto(a: Matriz, b: Matriz) -> Matriz:
    if len(a[0]) != len(b):
        raise error("BAD_INPUT", f"no se pueden multiplicar en ese orden: la primera tiene {len(a[0])} columna{'s' if len(a[0]) > 1 else ''} y la segunda, {len(b)} fila{'s' if len(b) > 1 else ''}")
    return [[_suma([t for k in range(len(b)) if (t := _por(f[k], b[k][j])) != _CERO]) for j in range(len(b[0]))] for f in a]


def potencia(a: Matriz, n: int) -> Matriz:
    if len(a) != len(a[0]):
        raise error("BAD_INPUT", "solo se puede elevar una matriz cuadrada")
    if not 0 <= n <= 8:
        raise unsupported("con letras, la potencia llega de 0 a 8")
    out = [[_UNO if i == j else _CERO for j in range(len(a))] for i in range(len(a))]
    for _ in range(n):
        out = producto(out, a)
    return out


def _numeros(m: Matriz, env: dict[str, float]) -> list[list[float]] | None:
    out = [[L._valor(x, env) for x in f] for f in m]
    return None if any(x is None for f in out for x in f) else out


def comprueba_producto(factores: list[Matriz], sale: Matriz) -> bool:
    letras = sorted({v for m in factores for f in m for x in f for v in mvexpr_walk.variables(x)})
    vistos = 0
    for env in L._entornos(letras):
        ms, r = [_numeros(m, env) for m in factores], _numeros(sale, env)
        if r is None or None in ms:
            continue
        p = ms[0]
        for m in ms[1:]:
            p = [[math.fsum(f[k] * m[k][j] for k in range(len(m))) for j in range(len(m[0]))] for f in p]
        if any(abs(x - y) > 1e-9 * (1 + abs(x)) for f, g in zip(p, r) for x, y in zip(f, g)):
            return False
        vistos += 1
    return vistos >= 3


def _det(m: list[list[complex]]) -> complex:
    n, total = len(m), 0
    for p in itertools.permutations(range(n)):
        signo = -1 if sum(p[i] > p[j] for i in range(n) for j in range(i + 1, n)) % 2 else 1
        total += signo * math.prod(m[i][p[i]] for i in range(n))
    return total


def _factores(a: Matriz) -> dict[A.Expr, int]:
    """det(A − λ·I) partido en factores que llevan λ (Leverrier)."""
    n = len(a)
    if n != len(a[0]):
        raise error("BAD_INPUT", "la matriz tiene que ser cuadrada")
    if n > MAYOR:
        raise unsupported(f"con letras, los autovalores se buscan hasta {MAYOR} × {MAYOR}")
    m = [[_CERO] * n for _ in range(n)]
    coefs = [_UNO]
    for k in range(1, n + 1):
        m = producto(a, m)
        m = [[_suma([x, coefs[-1]] if i == j and coefs[-1] != _CERO else [x]) for j, x in enumerate(f)] for i, f in enumerate(m)]
        traza = _suma([producto(a, m)[i][i] for i in range(n)])
        coefs.append(_CERO if traza == _CERO else reducida(A.Neg(A.Div(traza, A.Num(Fraction(k))))))
    p: A.Expr = _CERO
    for k, c in enumerate(coefs):
        p = A.Add(p, A.Mul(c, A.Pow(A.Sym(_LANDA), A.Num(Fraction(n - k))) if n > k else _UNO))
    try:
        arriba, _abajo = _lee(p, [])
    except _NoEs:
        raise unsupported("con letras, la matriz solo puede llevar cuentas de sumar, restar, multiplicar y dividir") from None
    return {f: v for f, v in _parte(arriba, sorted(mvexpr_walk.variables(p)))[1].items() if _LANDA in mvexpr_walk.variables(f)}


def _con_i(e: A.Expr) -> A.Expr:
    """w·√(−3) → w·(√3·i)."""
    if isinstance(e, A.Root) and isinstance(k := mvexpr_valor_exacto.exact_value(e.radicand), Fraction | int) and k < 0:
        k = Fraction(-k)
        return A.Const("i") if k == 1 else A.Mul(A.Root(2, A.Num(k)), A.Const("i"))
    if isinstance(e, (A.Mul, A.Div)):
        return type(e)(_con_i(e.left), _con_i(e.right))
    return e


def _complejo(e: A.Expr, env: dict[str, float]) -> complex | None:
    """El valor; la i sale siempre multiplicando, así que basta mirar en i = 0 y en i = 1."""
    if "i" not in mvexpr_walk.constants(e):
        return L._valor(e, env)

    def cambia(n: A.Expr) -> A.Expr:
        if n == A.Const("i"):
            return A.Sym("zi")
        if isinstance(n, A.Neg):
            return A.Neg(cambia(n.arg))
        return type(n)(cambia(n.left), cambia(n.right)) if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)) else n
    e = cambia(e)
    a, b = L._valor(e, {**env, "zi": 0.0}), L._valor(e, {**env, "zi": 1.0})
    return None if a is None or b is None else complex(a, b - a)


def autovalores(a: Matriz, trace: Trace) -> tuple[list[tuple[A.Expr, int]], list[str]]:
    if any(_LANDA in mvexpr_walk.variables(x) for f in a for x in f):
        raise unsupported("la matriz ya lleva la letra λ: usa otra")
    fs = _factores(a)
    trace.regla("lineal.caracteristico", "det(A - λ·I) = 0: " + "·".join(f"({mvexpr_presentacion.pretty(f)})" + (f"^{v}" if v > 1 else "") for f, v in fs.items()) + " = 0", why="un autovalor es un λ para el que A - λ·I no tiene inversa")
    out: list[tuple[A.Expr, int]] = []
    condiciones: list[str] = []
    for f, v in fs.items():
        cs = _coeficientes(f, _LANDA)
        if len(cs) == 2:
            out.append((_CERO if cs[0] == _CERO else reducida(A.Neg(A.Div(cs[0], cs[1]))), v))
        elif len(cs) == 3:
            doble = A.Mul(A.Num(Fraction(2)), cs[2])
            centro = _CERO if cs[1] == _CERO else reducida(A.Neg(A.Div(cs[1], doble)))
            resto = A.Neg(A.Div(cs[0], cs[2])) if centro == _CERO else A.Sub(A.Mul(centro, centro), A.Div(cs[0], cs[2]))
            r, condicion = _raiz(reducida(resto))
            r = _con_i(r)
            if condicion:
                condiciones.append("Reales " + condicion[0].lower() + condicion[1:].replace("> 0", "≥ 0"))
            out += [(r if centro == _CERO else A.Add(centro, r), v), (A.Neg(r) if centro == _CERO else A.Sub(centro, r), v)]
        else:
            raise unsupported("un factor del polinomio característico es de grado 3 o más y no se parte: no hay una fórmula manejable")
    return out, condiciones


def comprueba_autovalores(a: Matriz, vals: list[tuple[A.Expr, int]]) -> bool:
    """det(A − λ·I) = 0 en cada uno, y la suma es la traza; con números en las letras y el determinante por permutaciones."""
    n = len(a)
    if sum(k for _v, k in vals) != n:
        return False
    vistos = 0
    for env in L._entornos(sorted({v for f in a for x in f for v in mvexpr_walk.variables(x)})):
        m, ls = _numeros(a, env), [_complejo(v, env) for v, _k in vals]
        if m is None or None in ls:
            continue
        talla = 1 + max(abs(x) for f in m for x in f)
        if abs(sum(l * k for l, (_v, k) in zip(ls, vals)) - sum(m[i][i] for i in range(n))) > 1e-8 * talla:
            return False
        if any(abs(_det([[m[i][j] - (l if i == j else 0) for j in range(n)] for i in range(n)])) > 1e-7 * talla**n for l in ls):
            return False
        vistos += 1
    return vistos >= 2


def autovectores(a: Matriz, landa: A.Expr) -> tuple[list[list[A.Expr]], list[str]]:
    """Una base del núcleo de A − λ·I, y qué se ha supuesto distinto de 0."""
    n = len(a)
    m = [[x if i != j or landa == _CERO else reducida(A.Sub(x, landa)) for j, x in enumerate(f)] for i, f in enumerate(a)]
    pivotes: list[int] = []
    condiciones: list[str] = []
    fila = 0
    for c in range(n):
        donde = [i for i in range(fila, n) if m[i][c] != _CERO]
        if not donde:
            continue
        i = min(donde, key=lambda k: len(mvexpr_presentacion.text(m[k][c])))
        m[fila], m[i] = m[i], m[fila]
        p = m[fila][c]
        if mvexpr_walk.variables(p):
            condiciones += no_cero(p)
        m[fila] = [x if x == _CERO else reducida(A.Div(x, p)) for x in m[fila]]
        for k in range(n):
            if k != fila and (q := m[k][c]) != _CERO:
                m[k] = [x if y == _CERO else reducida(A.Sub(x, A.Mul(q, y))) for x, y in zip(m[k], m[fila])]
        pivotes.append(c)
        fila += 1
    base = []
    for libre in (c for c in range(n) if c not in pivotes):
        v = [_CERO] * n
        v[libre] = _UNO
        for k, c in enumerate(pivotes):
            v[c] = _CERO if m[k][libre] == _CERO else reducida(A.Neg(m[k][libre]))
        base.append(v)
    return base, list(dict.fromkeys(condiciones))


def comprueba_autovectores(a: Matriz, pares: list[tuple[A.Expr, list[A.Expr]]]) -> bool:
    letras = sorted({v for f in a for x in f for v in mvexpr_walk.variables(x)})
    vistos = 0
    for env in L._entornos(letras):
        m = _numeros(a, env)
        for landa, v in pares:
            l, xs = L._valor(landa, env), [L._valor(x, env) for x in v]
            if m is None or l is None or None in xs:
                continue
            if any(abs(math.fsum(p * q for p, q in zip(f, xs)) - l * x) > 1e-8 * (1 + abs(l)) * (1 + max(map(abs, xs))) for f, x in zip(m, xs)):
                return False
            vistos += 1
    return vistos >= 2 * len(pares)


__all__ = ["autovalores", "autovectores", "comprueba_autovalores", "comprueba_autovectores", "comprueba_producto", "con_letras", "lee", "potencia", "producto", "texto"]
