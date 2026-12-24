# SPDX-License-Identifier: MIT
"""Desigualdades con letras, por casos según el signo: a·x + b > 0, x² < a, |x − a| < b. Y la igualdad |x − a| = b.

De grado 1, o de grado 2 si el coeficiente de x² es un número. Se comprueba dando números a las letras.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields, is_dataclass, replace
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _sin_menos, presentable
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

Tramo = tuple[A.Expr | None, A.Expr | None]                 # de dónde a dónde; None, sin fin
_REVES = {">": "<", "<": ">", ">=": "<=", "<=": ">=", "≠": "≠", "=": "="}
_CERO = A.Num(Fraction(0))
_SIGNO = {">=": "≥", "<=": "≤"}


@dataclass(frozen=True)
class Caso:
    si: tuple[tuple[A.Expr, str, A.Expr], ...]              # condiciones: (izquierda, signo, derecha)
    tramos: tuple[Tramo, ...]
    cerrado: bool
    menos: A.Expr | None = None                             # todos menos este

    def dice(self, var: str) -> str:
        cuando = " y ".join(f"{_b(a)} {_SIGNO.get(s, s)} {_b(b)}" for a, s, b in self.si)
        return (f"Si {cuando}: " if cuando else "") + self._solucion(var)

    def _solucion(self, var: str) -> str:
        if self.menos is not None:
            return f"{var} ≠ {_b(self.menos)}"
        if not self.tramos:
            return "no hay ninguna solución"
        lt, gt = ("≤", "≥") if self.cerrado else ("<", ">")
        out = []
        for lo, hi in self.tramos:
            if lo is None and hi is None:
                return f"vale cualquier {var}"
            out.append(f"{var} {lt} {_b(hi)}" if lo is None else f"{var} {gt} {_b(lo)}" if hi is None else f"{var} = {_b(lo)}" if lo == hi else f"{_b(lo)} {lt} {var} {lt} {_b(hi)}")
        return " o ".join(out)


def _b(e: A.Expr) -> str:
    return mvexpr_presentacion.pretty(e)


def _vale(e: A.Expr, env: dict[str, float]) -> float:
    v = mvexpr_evaluacion_especiales.valor_real(e, env)
    return math.nan if v is None else float(v)


def _cumple(x: float, signo: str, y: float) -> bool:
    return {"<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y, "=": x == y, "≠": x != y}[signo]


def _contenido(p: P.Polynomial) -> Fraction:
    cs = list(p.values())
    return Fraction(math.gcd(*(c.numerator for c in cs)), math.lcm(*(c.denominator for c in cs)))


def _condicion(p: P.Polynomial, signo: str) -> tuple[A.Expr, str, A.Expr]:
    """−2a > 0 se dice a < 0; a − b > 0, a > b."""
    p = P.scale(p, 1 / _contenido(p))
    if mvexpr_presentacion.text(P.ordenado(p)).startswith("-"):
        p, signo = P.scale(p, -1), _REVES[signo]
    letra = next((m for m, c in p.items() if c == 1 and len(m) == 1 and m[0][1] == 1), None)
    resto = {m: c for m, c in p.items() if m != letra}
    if letra and len(resto) <= 1 and all(m == () or c < 0 for m, c in resto.items()):
        return P.to_expr({letra: Fraction(1)}), signo, P.ordenado(P.scale(resto, -1)) if resto else _CERO
    return P.ordenado(p), signo, _CERO


def _cuadrado(p: P.Polynomial) -> A.Expr | None:
    """c si p = c² con c un monomio: ahí √p = |c| y p nunca es negativo."""
    if len(p) != 1:
        return None
    (m, c), = p.items()
    if any(k % 2 for _n, k in m) or c < 0:
        return None
    n, d = math.isqrt(c.numerator), math.isqrt(c.denominator)
    return P.to_expr({tuple((v, k // 2) for v, k in m): Fraction(n, d)}) if n * n == c.numerator and d * d == c.denominator else None


def _raiz(p: P.Polynomial) -> tuple[Fraction, A.Expr | None]:
    """√p = k·r: el número que sale de la raíz y lo que queda (nada, si p es un cuadrado perfecto de números)."""
    if (c := _cuadrado(p)) is not None:
        return (c.value, None) if isinstance(c, A.Num) else (Fraction(1), A.Call("abs", (c,)))
    k = _contenido(p)
    n, d = math.isqrt(k.numerator), math.isqrt(k.denominator)
    if n * n == k.numerator and d * d == k.denominator:
        return Fraction(n, d), A.Root(2, presentable(P.ordenado(P.scale(p, 1 / k))))
    return Fraction(1), A.Root(2, presentable(P.ordenado(p)))


def _junto(p: P.Polynomial, k: Fraction = Fraction(0), r: A.Expr | None = None) -> A.Expr:
    """p + k·r en una fracción: (−b + √D)/2."""
    if r is None and k:
        p, k = P.add(p, P.const(k), 1), Fraction(0)
    if not p and not k:
        return _CERO
    d = math.lcm(k.denominator, *(c.denominator for c in p.values()))
    e = P.ordenado(P.scale(p, d)) if p else None
    if k:
        t = r if abs(k * d) == 1 else A.Mul(A.Num(abs(k * d)), r)
        e = (A.Neg(t) if k < 0 else t) if e is None else A.Sub(e, t) if k < 0 else A.Add(e, t)
    e = _sin_menos(e) if r is None else e                   # 2 − a, y no −a + 2
    return e if d == 1 else A.Neg(A.Div(e.arg, A.Num(Fraction(d)))) if isinstance(e, A.Neg) else A.Div(e, A.Num(Fraction(d)))


def _grado_uno(k: P.Polynomial, m: P.Polynomial, signo: str, trace: Trace) -> list[Caso]:
    corte = presentable(A.Div(P.to_expr(P.scale(m, -1)), P.to_expr(k)))
    cerrado = "=" in signo

    def lado(s: str) -> tuple[Tramo, ...]:
        return ((corte, None),) if s[0] == ">" else ((None, corte),)
    trace.regla("desigualdad.despeja", f"Se pasa {_b(P.ordenado(m)) if m else '0'} al otro lado y se divide entre {_b(P.ordenado(k))}", why="al dividir entre algo negativo, la desigualdad se da la vuelta")
    if set(k) == {()}:
        return [Caso((), lado(signo if k[()] > 0 else _REVES[signo]), cerrado)]
    trace.regla("desigualdad.casos", f"No se sabe el signo de {_b(P.ordenado(k))}: se mira cada caso")
    casos = [Caso((_condicion(dentro_raiz(k), "≠"),), lado(signo), cerrado)] if _cuadrado(k) is not None else \
        [Caso((_condicion(k, ">"),), lado(signo), cerrado), Caso((_condicion(k, "<"),), lado(_REVES[signo]), cerrado)]
    nulo = _condicion(dentro_raiz(k) if _cuadrado(k) is not None else k, "=")
    if not m or set(m) == {()}:                             # con a = 0 queda un número: o siempre o nunca
        return [*casos, Caso((nulo,), ((None, None),) if _cumple(float(m.get((), 0)), signo, 0.0) else (), cerrado)]
    contra = {">": "<=", "<": ">=", ">=": "<", "<=": ">"}[signo]
    return [*casos, Caso((nulo, _condicion(m, signo)), ((None, None),), cerrado), Caso((nulo, _condicion(m, contra)), (), cerrado)]


def _grado_dos(k: Fraction, m: P.Polynomial, n: P.Polynomial, signo: str, trace: Trace) -> list[Caso]:
    if k < 0:
        k, m, n, signo = -k, P.scale(m, -1), P.scale(n, -1), _REVES[signo]
    medio = P.scale(m, -1 / (2 * k))
    dentro = P.add(P.mul(medio, medio), P.scale(n, 1 / k), -1)          # (x − medio)² = dentro
    centro = _junto(medio)
    trace.regla("desigualdad.cuadrado", f"(x - ({_b(centro)}))² {_SIGNO.get(signo, signo)} {_b(P.ordenado(dentro)) if dentro else '0'}" if medio else f"x² {_SIGNO.get(signo, signo)} {_b(P.ordenado(dentro)) if dentro else '0'}",
                why="se completa el cuadrado: lo de la derecha dice si hay dos cortes, uno o ninguno")
    cerrado, fuera = "=" in signo, signo[0] == ">"

    def con_cortes() -> tuple[Tramo, ...]:
        q, r = _raiz(dentro)
        r1, r2 = _junto(medio, -q, r), _junto(medio, q, r)
        return ((None, r1), (r2, None)) if fuera else ((r1, r2),)

    def con_uno(si: tuple) -> Caso:
        if fuera:
            return Caso(si, ((None, None),), True) if cerrado else Caso(si, ((None, None),), False, centro)
        return Caso(si, ((centro, centro),) if cerrado else (), cerrado)
    todos: tuple[Tramo, ...] = ((None, None),) if fuera else ()
    if not dentro:
        return [con_uno(())]
    if set(dentro) == {()}:
        return [Caso((), con_cortes() if dentro[()] > 0 else todos, cerrado)]
    if _cuadrado(dentro) is not None:
        return [Caso((_condicion(dentro_raiz(dentro), "≠"),), con_cortes(), cerrado), con_uno((_condicion(dentro_raiz(dentro), "="),))]
    casos = [Caso((_condicion(dentro, ">"),), con_cortes(), cerrado)]
    if fuera == cerrado:                                    # «>=» y «<»: el caso 0 es como el negativo
        return [*casos, Caso((_condicion(dentro, "<="),), todos, cerrado)]
    return [*casos, con_uno((_condicion(dentro, "="),)), Caso((_condicion(dentro, "<"),), todos, cerrado)]


def dentro_raiz(p: P.Polynomial) -> P.Polynomial:
    return P.as_poly(_cuadrado(p))


def _coeficientes(e: A.Expr, var: str) -> dict[int, P.Polynomial]:
    p = P.as_poly(e)
    if P.atoms_of(p):
        raise _no()
    out: dict[int, P.Polynomial] = {}
    for m, c in p.items():
        if c:
            out.setdefault(P.mono_exp(m, var), {})[tuple(x for x in m if x[0] != var)] = c
    return out


def _no() -> UnsupportedError:
    return UnsupportedError("no sé separar los casos: con letras, solo de grado 1, de grado 2 con un número en el cuadrado, o un valor absoluto de grado 1; dales un número")


def _cambia(e: A.Expr, que: A.Expr, por: A.Expr) -> A.Expr:
    if e == que:
        return por
    if not is_dataclass(e):
        return e
    otros = {f.name: _cambia(v, que, por) if isinstance(v, A.Expr) else tuple(_cambia(x, que, por) if isinstance(x, A.Expr) else x for x in v) if isinstance(v, tuple) else v
             for f in fields(e) for v in (getattr(e, f.name),)}
    return replace(e, **otros)


def _absoluto(izq: A.Expr, der: A.Expr, signo: str, var: str, trace: Trace) -> list[Caso] | None:
    """|u| < c, |u| > c o |u| = c, con u = k·x + m y k un número; también 2·|u| + b < c."""
    todo = A.Sub(izq, der)
    barras = {e for e in mvexpr_walk._walk(todo) if isinstance(e, A.Call) and e.name == "abs" and var in mvexpr_walk.variables(e)}
    if len(barras) != 1:
        if barras:
            raise _no()
        return None
    izq = barras.pop()
    solo = _coeficientes(_cambia(todo, izq, A.Sym("B__")), "B__")
    if set(solo) - {0, 1} or set(solo.get(1, {})) != {()} or any(var == v for p in solo.values() for m in p for v, _k in m):
        raise _no()
    c1 = solo[1][()]
    der = P.to_expr(P.scale(solo.get(0, {}), -1 / c1)) if solo.get(0) else _CERO
    signo = signo if c1 > 0 else _REVES[signo]
    u, c = _coeficientes(izq.args[0], var), P.as_poly(der)
    if P.atoms_of(c) or set(u) - {0, 1} or 1 not in u or set(u[1]) != {()}:
        raise _no()
    k = u[1][()]
    centro, radio = P.scale(u.get(0, {}), -1 / k), P.scale(c, 1 / abs(k))
    a, b = (_junto(p) for p in (P.add(centro, radio, -1), P.add(centro, radio, 1)))
    dist = _b(P.ordenado(radio)) if radio else "0"
    trace.regla("desigualdad.distancia", f"La distancia de {var} a {_b(P.ordenado(centro)) if centro else '0'} es {'menor' if signo[0] == '<' else 'mayor' if signo[0] == '>' else 'igual'}{' o igual' if len(signo) == 2 else ''} que {dist}".replace("igual que", "igual a" if signo == "=" else "igual que"),
                why="un valor absoluto es una distancia, y nunca es negativo")
    cerrado = "=" in signo
    if signo == "=":
        dos: tuple[Tramo, ...] = ((a, a), (b, b))
        nada: tuple[Tramo, ...] = ()
    elif signo[0] == "<":
        dos, nada = ((a, b),), ()
    else:
        dos, nada = ((None, a), (b, None)), ((None, None),)
    vale, no = (">", "<=") if signo == "<" else (">=", "<")
    if set(radio) <= {()}:
        return [Caso((), dos if _cumple(float(radio.get((), 0)), vale, 0.0) else nada, cerrado)]
    return [Caso((_condicion(radio, vale),), dos, cerrado), Caso((_condicion(radio, no),), nada, cerrado)]


def casos(izq: A.Expr, der: A.Expr, signo: str, var: str, trace: Trace) -> list[Caso]:
    """Los casos de «izq signo der», con las demás letras fijas."""
    trace.metodo("desigualdad.letras", f"se despeja {var}, con las demás letras como números fijos", why="la respuesta depende del signo de esos números: cada caso se dice aparte")
    if (abs_ := _absoluto(izq, der, signo, var, trace)) is not None:
        return abs_
    c = _coeficientes(A.Sub(izq, der), var)
    grado = max(c, default=0)
    if signo == "=" or grado not in (1, 2) or grado == 2 and set(c[2]) != {()}:
        raise _no()
    return _grado_uno(c[1], c.get(0, {}), signo, trace) if grado == 1 else _grado_dos(c[2][()], c.get(1, {}), c.get(0, {}), signo, trace)


def cadena(partes: list[tuple[A.Expr, A.Expr, str]], var: str, trace: Trace) -> list[Caso]:
    """1 < x + a < 5: las dos a la vez, si la incógnita va con el mismo número y una la limita por cada lado."""
    todos = [casos(i, d, s, var, trace) for i, d, s in partes]
    if len(partes) != 2 or any(len(cs) != 1 or len(cs[0].tramos) != 1 or cs[0].si for cs in todos) or todos[0][0].cerrado != todos[1][0].cerrado:
        raise _no()
    abajo = [cs[0].tramos[0][0] for cs in todos if cs[0].tramos[0][1] is None]
    arriba = [cs[0].tramos[0][1] for cs in todos if cs[0].tramos[0][0] is None]
    if len(abajo) != 1 or len(arriba) != 1:
        raise _no()
    cerrado, hueco = todos[0][0].cerrado, P.add(P.as_poly(arriba[0]), P.as_poly(abajo[0]), -1)
    dentro = ((abajo[0], arriba[0]),)
    if set(hueco) <= {()}:
        return [Caso((), dentro if _cumple(float(hueco.get((), 0)), ">=" if cerrado else ">", 0.0) else (), cerrado)]
    si, no = (">=", "<") if cerrado else (">", "<=")
    return [Caso((_condicion(hueco, si),), dentro, cerrado), Caso((_condicion(hueco, no),), (), cerrado)]


def comprueba(cs: list[Caso], partes: list[tuple[A.Expr, A.Expr, str]], var: str) -> tuple[bool, str]:
    """Con números en las letras (y alguna a 0): un solo caso se da, y sus puntos cumplen la desigualdad y los demás no."""
    letras = sorted({v for i, d, _s in partes for v in mvexpr_walk.variables(i) | mvexpr_walk.variables(d)} - {var})
    igualdad = partes[0][2] == "="
    valores = [round(4 * v) / 4 for v in V.sample_values(count=12 * len(letras))]
    vistos = 0
    for i in range(12):
        base = dict(zip(letras, valores[i * len(letras):], strict=False))
        for env in (base, *({**base, x: 0.0} for x in letras)):
            suyos = [c for c in cs if all(_cumple(_vale(a, env), s, _vale(b, env)) for a, s, b in c.si)]
            if len(suyos) != 1:
                return False, f"con {env} se dan {len(suyos)} casos"
            c = suyos[0]
            bordes = [_vale(e, env) for t in c.tramos for e in t if e is not None]
            if any(math.isnan(b) for b in bordes):
                return False, f"con {env} un extremo no existe"
            for x in () if igualdad else (*(b + d for b in bordes for d in (-0.03, 0.03)), *(j / 3 + 0.011 for j in range(-30, 31))):
                gs = [_vale(i, {**env, var: x}) - _vale(d, {**env, var: x}) for i, d, _s in partes]
                if any(math.isnan(g) or abs(g) < 1e-9 for g in gs):
                    continue
                if any((lo is None or x > _vale(lo, env)) and (hi is None or x < _vale(hi, env)) for lo, hi in c.tramos) != all(_cumple(g, s, 0.0) for g, (_i, _d, s) in zip(gs, partes, strict=True)):
                    return False, f"con {env} falla en {var} = {x:g}"
                vistos += 1
            if igualdad:
                izq, der, _s = partes[0]
                if any(abs(_vale(izq, {**env, var: b}) - _vale(der, {**env, var: b})) > 1e-9 for b in bordes):
                    return False, f"con {env} no cumple la ecuación"
                vistos += len(bordes)
    return vistos > 0, f"coincide en {vistos} puntos, dando números a {', '.join(letras)}"


def escribe(cs: list[Caso], var: str) -> list[str]:
    return [c.dice(var) if not (len(c.tramos) == 2 and c.tramos[0][0] is not None) else c.dice(var).replace(f" o {var} = ", f", {var} = ") for c in cs]


__all__ = ["Caso", "cadena", "casos", "comprueba", "escribe"]
