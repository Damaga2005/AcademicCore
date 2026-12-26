# SPDX-License-Identifier: MIT
"""|x − a| = x, |x + a| = 2x + b (la incógnita también fuera de la barra) y |x² − a| = b, con letras y con los casos escritos.

Cada signo de la barra da un candidato; vale si lo de la derecha no es negativo en él. Se comprueba con números en las letras.
"""

from __future__ import annotations

from fractions import Fraction
from math import gcd, lcm

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace

_NADA = "no hay ninguna solución"


def _partes(p: P.Polynomial, x: str) -> dict[int, P.Polynomial] | None:
    if any(P.is_atom(n) for m in p for n, _e in m):
        return None
    out: dict[int, P.Polynomial] = {}
    for m, c in p.items():
        out.setdefault(P.mono_exp(m, x), {})[tuple(f for f in m if f[0] != x)] = c
    return out


def _numero(p: P.Polynomial | None) -> Fraction | None:
    return Fraction(0) if not p else p[()] if set(p) == {()} else None


def _limpio(p: P.Polynomial) -> P.Polynomial:
    """El mismo signo, con coeficientes enteros sin factor común."""
    if not p:
        return p
    return P.scale(p, Fraction(lcm(*[c.denominator for c in p.values()]), gcd(*[c.numerator for c in p.values()])))


def _t(p: P.Polynomial) -> str:
    return pres.pretty(P.ordenado(p)) if p else "0"


def _dice(p: P.Polynomial, signo: str) -> str:
    """«a ≤ 6» en vez de «−a + 6 ≥ 0», y «a ≥ b» en vez de «a − b ≥ 0»."""
    vuelta = {"≥": "≤", ">": "<", "<": ">"}
    p = _limpio(p)
    letras = [(m[0][0], c) for m, c in p.items() if len(m) == 1 and m[0][1] == 1]
    n = p.get((), Fraction(0))
    if len(letras) == 1 and len(p) - (() in p) == 1:
        v, c = letras[0]
        return f"{v} {signo if c > 0 else vuelta[signo]} {pres.pretty(A.Num(-n / c))}"
    if len(p) == 2 and len(letras) == 2 and {c for _v, c in letras} == {Fraction(1), Fraction(-1)}:
        (v, c), (w, _d) = sorted(letras)
        return f"{v} {signo if c > 0 else vuelta[signo]} {w}"
    return f"{_t(p)} {signo} 0"


def _expr(p: P.Polynomial) -> A.Expr:
    k = lcm(*[c.denominator for c in p.values()]) if p else 1
    entero = P.ordenado(P.scale(p, Fraction(k))) if p else A.Num(Fraction(0))
    return A.Num(p[()]) if set(p) == {()} else entero if k == 1 else A.Div(entero, A.Num(Fraction(k)))


def _vale(p: P.Polynomial, en: dict[str, float]) -> float:
    return float(valor_real(P.to_expr(p), en) or 0.0) if p else 0.0


def _condicion(ps: list[P.Polynomial]) -> list[P.Polynomial] | None:
    """Lo que tiene que ser ≥ 0, sin lo que se cumple siempre; None si alguna no se cumple nunca."""
    quedan: list[P.Polynomial] = []
    for p in map(_limpio, ps):
        n = _numero(p)
        if n is not None:
            if n < 0:
                return None
        elif not (all(c > 0 for c in p.values()) and all(e % 2 == 0 for m in p for _n, e in m)) and p not in quedan:
            quedan.append(p)
    suma: P.Polynomial = {}
    for p in quedan:
        suma = {m: c for m, c in P.add(suma, p).items() if c}
    if len(quedan) > 1 and suma and () not in suma and all(c < 0 for c in suma.values()) and all(e % 2 == 0 for m in suma for _n, e in m):
        return None                                          # b ≥ 0 y −a² − b ≥ 0 solo con a = b = 0, que ya sale con el otro signo
    # con q ≥ 0, q·k + número positivo ya es ≥ 0
    return [p for p in quedan if not any(q != p and (d := _numero(P.add(p, q, -1))) is not None and d > 0 for q in quedan)]


def resuelve(barra: A.Expr, k: P.Polynomial, resto: P.Polynomial, f: A.Expr, x: str, trace: Trace) -> tuple[dict[str, str], list[A.Expr], int] | None:
    """k·|u(x)| + resto(x) = 0, con k un número; None si no es de una de las dos formas."""
    nk = _numero(k)
    try:
        u = _partes(P.as_poly(barra.args[0]), x)
    except Exception:  # noqa: BLE001 - dentro de la barra hay algo que no es un polinomio
        return None
    g = _partes(P.scale(resto, -1 / nk), x) if nk else None
    if u is None or g is None:
        return None
    if set(g) <= {0, 1} and set(u) <= {0, 1} and g.get(1):
        casos = _rectas(u, g, x, trace)
    elif set(g) <= {0} and set(u) <= {0, 2} and _numero(u.get(2)):
        casos = _cuadrado(u, g, trace)
    else:
        return None
    if casos is None:
        return None
    soluciones, todos = casos
    letras = sorted(mvexpr_walk.variables(f) - {x})
    bien = 0
    for i in range(40):
        en = {v: float(Fraction((-1) ** ((i >> j) & 1) * (3 * i + 5 * j + 2), 4 + 3 * j)) for j, v in enumerate(letras)}
        if todos and abs(_vale(todos[0], en)) < 1e-9:
            continue
        for condicion, candidatos in soluciones:
            cumple = condicion is not None and all(_vale(p, en) >= 0 for p in condicion)
            for s in candidatos:
                xv = valor_real(s, en)
                r = None if xv is None else valor_real(f, en | {x: xv})
                if condicion is None and not any(abs(v) > 1e-9 for v in en.values()):
                    continue
                if (r is not None and abs(r) < 1e-8 * (1 + abs(xv or 0) ** 2 + sum(map(abs, en.values())))) != cumple:
                    return None
        bien += 1
    if bien < 8:
        return None
    filas: dict[str, str] = {}
    estricto = todos and any(c and len(c) == 1 and _limpio(c[0]) in (_limpio(todos[0]), _limpio(P.scale(todos[0], -1))) for c, _s in soluciones)
    if todos and not estricto:
        return None
    if todos:
        filas[f"Si {_t(todos[0])} = 0"] = f"todos los {x} con {_dice(todos[1], '≥')}"
    for condicion, candidatos in soluciones:
        if condicion is None:
            continue
        clave = "Si " + " y ".join(_dice(p, ">" if estricto else "≥") for p in condicion) if condicion else ""
        texto = ", ".join(dict.fromkeys(f"{x} = {pres.pretty(s)}" for s in candidatos))
        filas[clave] = f"{filas[clave]}, {texto}" if clave in filas else texto
    con = [c for c, _s in soluciones if c is not None]
    if not con:
        return {**filas, ("En los demás casos" if filas else ""): _NADA}, [], bien
    if all(con):
        una = len(con) == 1 and len(con[0]) == 1
        filas[f"Si {_dice(con[0][0], '<')}" if una else "En los demás casos"] = _NADA
    if "" in filas and len(filas) > 1:
        filas = {"Siempre" if q == "" else q: v for q, v in filas.items()}
    return filas, [], bien


def _rectas(u: dict, g: dict, x: str, trace: Trace):
    m, p = _numero(u.get(1)), _numero(g.get(1))
    if not m or not p:
        return None
    n, q = u.get(0, {}), g.get(0, {})
    derecha = P.add(P.scale(P.variable(x), p), q)
    trace.regla("absoluto.fuera", f"Lo de la derecha, {_t(derecha)}, no puede ser negativo", why="un valor absoluto nunca lo es")
    soluciones, todos = [], None
    for s in (1, -1):
        cero = {k: c for k, c in P.add(P.scale(q, Fraction(s)), n, -1).items() if c}
        if m == s * p:                                       # las dos rectas son paralelas: o coinciden o nunca se cortan
            if not cero:
                return None
            if _numero(cero) is None:
                todos = _limpio(cero), derecha
            continue
        en = {k: c for k, c in P.scale(cero, 1 / (m - s * p)).items() if c}
        lado = {k: c for k, c in P.add(P.scale(en, p), q).items() if c}
        trace.regla("absoluto.signo", f"Con el signo {'+' if s > 0 else '−'}: {x} = {pres.pretty(_expr(en))}", after=f"vale si {_dice(lado, '≥') if _numero(lado) is None else _t(lado) + ' ≥ 0'}")
        soluciones.append((_condicion([lado]), [_expr(en)]))
    return soluciones, todos


def _cuadrado(u: dict, g: dict, trace: Trace):
    m, n, q = _numero(u[2]), u.get(0, {}), g.get(0, {})
    if _numero(q) == 0:
        return None
    soluciones = []
    for s in (1, -1):
        dentro = {k: c for k, c in P.scale(P.add(P.scale(q, Fraction(s)), n, -1), 1 / m).items() if c}
        trace.regla("absoluto.cuadrado", f"Con el signo {'+' if s > 0 else '−'}: x² = {pres.pretty(_expr(dentro))}", why="hace falta que no sea negativo")
        if not dentro:
            soluciones.append((_condicion([q]), [A.Num(Fraction(0))]))
            continue
        r = A.Root(2, _expr(dentro))
        soluciones.append((_condicion([q, dentro]), [A.Neg(r), r]))
    return soluciones, None


__all__ = ["resuelve"]
