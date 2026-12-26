"""Ecuaciones que mezclan la incógnita con su exponencial o su logaritmo: ``eˣ + x = 3``, ``2ˣ = x²``, ``ln x = x − 2``, ``x·ln x = 3``.

Todas se llevan a ``y·e^y = z``, que resuelve la función W de Lambert. Cuántas soluciones hay lo dice z, sin buscarlas: ninguna si
z < −1/e, una si z = −1/e, dos si −1/e < z < 0 y una si z ≥ 0. En qué caso se está se decide con 60 cifras, y la igualdad se demuestra.

Formas, con K, m, n, s, c números cualesquiera: ``K·e^(sx) + m·x + n``, ``K·ln x + m·x + n``, ``xᵖ·e^(sx) = c`` y ``xᵖ·ln x = c``.
"""

from __future__ import annotations

import decimal
from fractions import Fraction as F
from typing import NamedTuple

from academic_core.domain.circuits.mathlab import ecuacion_coeficientes as EC
from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace

REGLA = "ecuacion.lambertw."
UNO, CERO = E.Num(F(1)), E.Num(F(0))
MOST = 12                                                    # términos al multiplicar


class Termino(NamedTuple):
    """c · xⁿ · e^(s·x) · (ln x)ˡ"""

    c: E.Expr
    n: int = 0
    s: E.Expr = CERO
    l: int = 0  # noqa: E741


def _es(e: E.Expr, v: int) -> bool:
    return isinstance(e, E.Num) and e.value == v


def _mas(a: E.Expr, b: E.Expr) -> E.Expr:
    return b if _es(a, 0) else a if _es(b, 0) else EC._limpio(E.Add(a, b))


def _por(a: E.Expr, b: E.Expr) -> E.Expr:
    return CERO if _es(a, 0) or _es(b, 0) else b if _es(a, 1) else a if _es(b, 1) else EC._limpio(E.Mul(a, b))


def _entre(a: E.Expr, b: E.Expr) -> E.Expr:
    return a if _es(b, 1) else CERO if _es(a, 0) else EC._limpio(E.Div(a, b))


def _exp(u: E.Expr) -> E.Expr:
    return UNO if _es(u, 0) else EC._limpio(E.Call("exp", (u,)))


def _producto(a: list[Termino], b: list[Termino]) -> list[Termino]:
    if len(a) * len(b) > MOST:
        raise EC.Fuera
    return [Termino(_por(t.c, u.c), t.n + u.n, _mas(t.s, u.s), t.l + u.l) for t in a for u in b]


def _lineal(e: E.Expr, var: str) -> tuple[E.Expr, E.Expr]:
    """e = s·x + r."""
    partes = _junta(_terminos(e, var))
    if any(t.l or not _es(t.s, 0) or t.n not in (0, 1) for t in partes):
        raise EC.Fuera
    por = {t.n: t.c for t in partes}
    return por.get(1, CERO), por.get(0, CERO)


def _terminos(e: E.Expr, var: str) -> list[Termino]:
    if var not in mvexpr_walk.variables(e):
        return [Termino(e)]
    if isinstance(e, E.Sym):
        return [Termino(UNO, 1)]
    if isinstance(e, E.Neg):
        return [t._replace(c=EC._menos(t.c)) for t in _terminos(e.arg, var)]
    if isinstance(e, E.Add):
        return _terminos(e.left, var) + _terminos(e.right, var)
    if isinstance(e, E.Sub):
        return _terminos(e.left, var) + _terminos(E.Neg(e.right), var)
    if isinstance(e, E.Mul):
        return _producto(_terminos(e.left, var), _terminos(e.right, var))
    if isinstance(e, E.Div):
        return _producto(_terminos(e.left, var), [_inverso(e.right, var)])
    if isinstance(e, E.Pow):
        if var in mvexpr_walk.variables(e.exponent):
            if var in mvexpr_walk.variables(e.base) or EC._signo(e.base) <= 0:
                raise EC.Fuera
            base = CERO if e.base == E.Const("e") else E.Call("ln", (e.base,))
            s, r = _lineal(e.exponent, var)
            return [Termino(EC._limpio(E.Pow(e.base, r)) if not _es(r, 0) else UNO, 0, s if _es(base, 0) else _por(s, base))]
        k = mvexpr_valor_exacto.exact_integer(e.exponent)
        if k is None or not k or abs(k) > 6:
            raise EC.Fuera
        partes = _terminos(e.base, var) if k > 0 else [_inverso(e.base, var)]
        fuera = partes
        for _ in range(abs(k) - 1):
            fuera = _producto(fuera, partes)
        return fuera
    if isinstance(e, E.Call) and len(e.args) == 1 and e.name in ("exp", "ln", "log10"):
        s, r = _lineal(e.args[0], var)
        if e.name == "exp":
            return [Termino(_exp(r), 0, s)]
        if not _es(r, 0) or EC._signo(s) <= 0:
            raise EC.Fuera                                   # ln(x + 1): habría que cambiar de incógnita
        k = UNO if e.name == "ln" else E.Div(UNO, E.Call("ln", (E.Num(F(10)),)))
        return [Termino(k, 0, CERO, 1), *([] if _es(s, 1) else [Termino(_por(k, E.Call("ln", (s,))))])]
    raise EC.Fuera


def _inverso(e: E.Expr, var: str) -> Termino:
    partes = _junta(_terminos(e, var))
    if len(partes) != 1 or partes[0].l:
        raise EC.Fuera
    t = partes[0]
    return Termino(_entre(UNO, t.c), -t.n, EC._menos(t.s) if not _es(t.s, 0) else CERO)


def _junta(partes: list[Termino]) -> list[Termino]:
    """Suma los que solo se diferencian en el número, y quita los que se van."""
    out: list[Termino] = []
    for t in partes:
        for i, u in enumerate(out):
            if u.n == t.n and u.l == t.l and (u.s == t.s or EC._signo(E.Sub(u.s, t.s)) == 0):
                out[i] = u._replace(c=_mas(u.c, t.c))
                break
        else:
            out.append(t)
    return [t for t in out if EC._signo(t.c)]


def _con_el_minimo(z: E.Expr) -> int:
    """El signo de z + 1/e. Si es 0 hay que demostrarlo, y según cómo esté escrita la e sale por un camino o por otro."""
    for formas in (E.Add(z, E.Call("exp", (E.Num(F(-1)),))), E.Add(z, E.Div(UNO, E.Const("e"))), E.Add(E.Mul(E.Const("e"), z), UNO)):
        try:
            return EC._signo(formas)
        except EC.Fuera:
            continue
    raise EC.Fuera


def _ramas(z: E.Expr) -> list[E.Expr]:
    """Las w reales con w·e^w = z."""
    if EC._signo(z) > 0:
        return [E.Call("W", (z,))]
    signo = _con_el_minimo(z)
    return [] if signo < 0 else [E.Num(F(-1))] if not signo else [E.Call("Wm1", (z,)), E.Call("W", (z,))]


_CUANTAS = {0: r"z < -\frac{1}{e}: \text{ninguna solución}", 1: r"z > 0: \text{una solución}, \quad y = \operatorname{W}(z)", 2: r"-\frac{1}{e} < z < 0: \text{dos soluciones, una por cada rama de W}"}


def _w(z: E.Expr, y: str, trace: Trace) -> list[E.Expr]:
    ws = _ramas(z)
    trace.regla(REGLA + "forma", "Se lleva a y·e^y = z", latex=rf"y = {y}, \quad y \cdot e^{{y}} = {EC._tex(z)}", why="es la forma que resuelve la función W de Lambert, que se define justo así: W(z)·e^(W(z)) = z")
    trace.regla(REGLA + "ramas", "Cuántas hay", latex=r"z = -\frac{1}{e} \;\Rightarrow\; y = -1" if len(ws) == 1 and _es(ws[0], -1) else _CUANTAS[len(ws)], why="y·e^y baja hasta −1/e, en y = −1, y luego sube sin parar; con y negativo se queda por debajo de 0")
    return ws


def _exponencial(K: E.Expr, s: E.Expr, m: E.Expr, n: E.Expr, x: str, trace: Trace) -> list[E.Expr]:
    """K·e^(sx) + m·x + n = 0."""
    corre = _entre(n, m)
    z = _por(_entre(_por(s, K), m), _exp(EC._menos(_por(s, corre))))
    y = EC._tex(EC._limpio(E.Neg(E.Mul(s, E.Add(E.Sym(x), corre) if not _es(corre, 0) else E.Sym(x)))))
    return [_mas(EC._menos(corre), EC._menos(_entre(w, s))) for w in _w(z, y, trace)]


def _logaritmo(K: E.Expr, m: E.Expr, n: E.Expr, x: str, trace: Trace) -> list[E.Expr]:
    """K·ln x + m·x + n = 0."""
    k = _entre(m, K)
    z = _por(k, _exp(EC._menos(_entre(n, K))))
    return [_entre(w, k) for w in _w(z, EC._tex(_por(k, E.Sym(x))), trace)]


def _potencia(p: int, s: E.Expr, c: E.Expr, x: str, trace: Trace) -> list[E.Expr]:
    """xᵖ·e^(sx) = c, con c ≠ 0."""
    signo = EC._signo(c)
    if signo < 0 and not p % 2:
        trace.regla(REGLA + "par", "Una potencia par no puede ser negativa", latex=rf"{EC._tex(E.Sym(x))}^{{{p}}} e^{{\ldots}} = {EC._tex(c)} < 0")
        return []
    r = c if p == 1 else EC._limpio(E.Root(p, c)) if signo > 0 else EC._menos(E.Root(p, EC._menos(c)))
    k = _entre(s, E.Num(F(p)))
    if p > 1:
        trace.regla(REGLA + "raiz", {2: "Se hace la raíz cuadrada", 3: "Se hace la raíz cúbica"}.get(p, f"Se hace la raíz de índice {p}"), latex=rf"{EC._tex(E.Mul(E.Sym(x), E.Call('exp', (_por(k, E.Sym(x)),))))} = {'' if p % 2 else chr(92) + 'pm '}{EC._tex(r)}")
    out = []
    for valor in ([r] if p % 2 else [EC._menos(r), r]):
        out += [_entre(w, k) for w in _w(_por(k, valor), EC._tex(_por(k, E.Sym(x))), trace)]
    return out


def _por_logaritmo(p: int, K: E.Expr, m: E.Expr, c: E.Expr, x: str, trace: Trace) -> list[E.Expr]:
    """K·xᵖ·ln x + m·xᵖ + c = 0: con y = p·(ln x + m/K), y·e^y = −(p·c/K)·e^(p·m/K)."""
    P_ = E.Num(F(p))
    corre = _entre(m, K)
    z = _por(EC._menos(_entre(_por(P_, c), K)), _exp(_por(P_, corre)))
    ln = E.Call("ln", (E.Sym(x),))
    y = EC._tex(_por(P_, _mas(ln, corre) if not _es(corre, 0) else ln))
    return [_exp(_mas(_entre(w, P_), EC._menos(corre))) for w in _w(z, y, trace)]


def _soluciones(partes: list[Termino], x: str, trace: Trace) -> tuple[list[E.Expr], bool]:
    """Las que no son 0, y si hay que probar también x = 0."""
    menor = min(t.n for t in partes)
    con = [t for t in partes if t.l]
    partes = [t._replace(n=t.n - menor) for t in partes]
    comun = partes[0].s if all(not _es(t.s, 0) for t in partes) else CERO
    if not _es(comun, 0):
        partes = _junta([t._replace(s=_mas(t.s, EC._menos(comun))) for t in partes])
    if menor > 0 and not con:
        trace.regla(REGLA + "comun", "Se saca factor común", latex=rf"{EC._tex(E.Sym(x))}{f'^{{{menor}}}' if menor > 1 else ''} = 0", why="un producto es cero solo si lo es alguno de sus factores")
    e = [t for t in partes if not _es(t.s, 0)]
    ln = [t for t in partes if t.l]
    resto = {t.n: t.c for t in partes if _es(t.s, 0) and not t.l}
    cero = menor > 0 and not con
    if len(e) == 1 and not ln:
        K, a, s, _ = e[0]
        if a == 0 and 1 in resto and set(resto) <= {0, 1}:
            return _exponencial(K, s, resto[1], resto.get(0, CERO), x, trace), cero
        if len(resto) == 1:
            (b, c), = resto.items()
            if a and not b:
                return _potencia(a, s, EC._menos(_entre(c, K)), x, trace), cero
            if b and not a:
                return _potencia(b, EC._menos(s), EC._menos(_entre(K, c)), x, trace), cero
    if len(ln) == 1 and not e and ln[0].l == 1:
        K, p, _, _ = ln[0]
        if p == 0 and 1 in resto and set(resto) <= {0, 1}:
            return _logaritmo(K, resto[1], resto.get(0, CERO), x, trace), cero
        if p and 0 in resto and set(resto) <= {0, p}:
            return _por_logaritmo(p, K, resto.get(p, CERO), resto[0], x, trace), cero
    raise EC.Fuera


def _numero(e: E.Expr, f: E.Expr, var: str) -> float:
    """Cuánto vale, afinado sobre la propia ecuación: la forma exacta puede restar dos números casi iguales."""
    from academic_core.domain.circuits.mathlab import precondiciones_barrow

    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is None:
        raise EC.Fuera
    fina = precondiciones_barrow.raiz_certificada(f, var, float(v), 1e-6 * max(1.0, abs(v)))
    return fina.valor if fina.certificada else float(v)


def resolver(f: E.Expr, var: str, trace: Trace):
    """``Resultado`` completo, o None si no es de estas."""
    from academic_core.domain.circuits.mathlab.ecuacion_general import Resultado, Solucion, exactifica

    if mvexpr_walk.variables(f) != {var}:
        return None
    parte = Trace(trace.level)
    try:
        with decimal.localcontext() as c:
            c.prec = 60
            partes = _junta(_terminos(f, var))
            if len(partes) < 2:
                return None
            formas, cero = _soluciones(partes, var, parte)
        out = []
        for e in formas:
            v = _numero(e, f, var)
            corta = exactifica(f, var, v)
            if corta is not None and len(mvexpr_presentacion.text(corta)) < len(mvexpr_presentacion.text(e)):
                e = corta
            residuo = mvexpr_evaluacion_especiales.valor_real(mvexpr_walk.substitute(f, var, e), {})
            if residuo is None or abs(residuo) > 1e-10:
                return None
            out.append(Solucion(e, v))
        if cero and mvexpr_evaluacion_especiales.valor_real(f, {var: 0.0}) == 0:
            out.append(Solucion(CERO, 0.0))
    except (EC.Fuera, decimal.DecimalException, OverflowError):
        return None
    out.sort(key=lambda s: s.valor)
    letra = EC._tex(E.Sym(var))
    if out:
        parte.regla(REGLA + "deshace", "Se deshace el cambio", latex=r",\quad ".join(rf"{letra} = {EC._tex(s.exacta)} \approx {s.valor:.7g}" for s in out))
    trace.extend(parte)
    return Resultado(tuple(out), True, "función W de Lambert")


__all__ = ["resolver"]
