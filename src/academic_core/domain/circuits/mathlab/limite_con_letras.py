# SPDX-License-Identifier: MIT
"""Límites en un punto cuando sobran letras: (x² − a²)/(x − a) en x = a, ((x + h)² − x²)/h en h = 0.

Se deriva numerador y denominador (L'Hôpital) hasta que uno de los dos no se anula en el punto, con las letras puestas.
La comprobación da números a las letras y se acerca al punto: no usa derivadas.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import calculo_hessiano, multiple_integrando, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk, valores_exactos
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError

MAX_ORDEN = 6
#: valores para las letras: sin repetir y sin coincidir con los puntos corrientes
_VALORES = (0.7, 1.9, 0.43, 2.6, 1.37, 3.1, 0.29, 2.2, 1.63)


@dataclass(frozen=True)
class Hallado:
    texto: str
    expr: A.Expr | None
    condiciones: tuple[str, ...]
    exacto: bool                                            # si todos los ceros están demostrados


def _no(m: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {m}")


def _valor(e: A.Expr, env: dict[str, float]) -> float | None:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(e, env)
    except (ValueError, ZeroDivisionError, OverflowError, AcademicCoreError):
        return None
    return None if v is None or not math.isfinite(v) else float(v)


def _entornos(letras: list[str]) -> list[dict[str, float]]:
    return [{n: _VALORES[(3 * k + 2 * i) % len(_VALORES)] + 0.011 * i for i, n in enumerate(letras)} for k in range(6)]


def _fraccion(e: A.Expr) -> tuple[A.Expr, A.Expr]:
    uno = A.Num(Fraction(1))
    if isinstance(e, A.Neg):
        n, d = _fraccion(e.arg)
        return A.Neg(n), d
    if isinstance(e, A.Mul):
        (n1, d1), (n2, d2) = _fraccion(e.left), _fraccion(e.right)
        return A.Mul(n1, n2), d2 if d1 == uno else d1 if d2 == uno else A.Mul(d1, d2)
    if isinstance(e, A.Div):
        (n1, d1), (n2, d2) = _fraccion(e.left), _fraccion(e.right)
        return n1 if d2 == uno else A.Mul(n1, d2), n2 if d1 == uno else A.Mul(d1, n2)
    return e, uno


def _cero(e: A.Expr, letras: list[str]) -> tuple[bool, bool]:
    """(si es 0 valgan lo que valgan las letras, si está demostrado)."""
    if isinstance(e, A.Num):
        return e.value == 0, True
    vs = [v for env in _entornos(letras) if (v := _valor(e, env)) is not None]
    if not vs:
        raise _no("la función no se puede evaluar en el punto")
    if any(abs(v) > 1e-9 for v in vs):
        return False, True
    return True, V.check_equivalence(e, A.Num(Fraction(0)))[0]


def _limpio(e: A.Expr) -> A.Expr:
    e = calculo_hessiano._reducida(e)
    return valores_exactos.en_corto(e)


def limite(f: A.Expr, x: str, punto: A.Expr, trace: Trace) -> Hallado:
    letras = sorted((mvexpr_walk.variables(f) | mvexpr_walk.variables(punto)) - {x})
    en = lambda e: valores_exactos.en_corto(multiple_integrando._limpio(mvexpr_walk.substitute(e, x, punto)))  # noqa: E731
    n, d = _fraccion(f)
    donde = f"{x} = {mvexpr_presentacion.pretty(punto)}"
    trace.metodo("limite.letras", "Se sustituye el punto y, si sale 0/0, se derivan numerador y denominador", why="las demás letras son números fijos: solo se mueve la variable")
    exacto = True
    for orden in range(MAX_ORDEN + 1):
        n0, d0 = en(n), en(d)
        (nz, ne), (dz, de) = _cero(n0, letras), _cero(d0, letras)
        exacto = exacto and ne and de
        if not dz:
            r = _limpio(A.Div(n0, d0)) if d0 != A.Num(Fraction(1)) else _limpio(n0)
            trace.regla("limite.letras.valor", f"En {donde}: {mvexpr_presentacion.pretty(r)}")
            return Hallado(mvexpr_presentacion.pretty(r), r, (f"Si {mvexpr_presentacion.pretty(d0)} ≠ 0",) if mvexpr_walk.variables(d0) else (), exacto)
        if not nz:
            if orden:
                raise _no("la función se va a infinito y el signo no se ha estudiado")
            return _infinito(n0, d, x, en, letras, exacto, trace)
        trace.regla("limite.letras.lhopital", f"En {donde} sale 0/0: se derivan los dos respecto a {x}")
        n, d = calculo_hessiano._d(n, x, trace), calculo_hessiano._d(d, x, trace)
        if any(len(mvexpr_presentacion.text(k)) > 1500 for k in (n, d)):
            break
    raise _no("sigue saliendo 0/0 después de derivar varias veces")


def _infinito(n0: A.Expr, d: A.Expr, x: str, en, letras: list[str], exacto: bool, trace: Trace) -> Hallado:
    """Número entre 0: el signo sale de la primera derivada del denominador que no se anula."""
    for orden in range(1, MAX_ORDEN + 1):
        d = calculo_hessiano._d(d, x, trace)
        dk = en(d)
        z, e = _cero(dk, letras)
        exacto = exacto and e
        if z:
            continue
        q = _limpio(A.Div(n0, dk))
        if mvexpr_walk.variables(q):
            raise _no("la función se va a infinito, y el signo depende de las letras")
        mas = (_valor(q, {}) or 0.0) > 0
        s = ("+∞", "-∞") if mas else ("-∞", "+∞")
        texto = s[0] if orden % 2 == 0 else f"no existe: por la izquierda {s[1]}, por la derecha {s[0]}"
        trace.regla("limite.letras.infinito", f"El denominador se anula y el numerador no: {texto}")
        return Hallado(texto, None, (), exacto)
    raise _no("el denominador se anula demasiadas veces")


def comprueba(f: A.Expr, x: str, punto: A.Expr | str, hallado: str | A.Expr, letras: list[str], lado: str = "", vale=None) -> bool | None:
    """Con números en las letras, si f se acerca a lo hallado; None si no se puede decidir. ``vale(env)`` filtra los valores de las letras."""
    buenos = 0
    for env in _entornos(letras) + [{k: -v for k, v in env.items()} for env in _entornos(letras)[:3]]:
        if vale is not None and not vale(env):
            continue
        if isinstance(punto, str):
            signo = -1 if punto.startswith("-") else 1
            caminos = [[signo * 10.0 ** k for k in (2, 3, 4, 5)]]
        else:
            p = _valor(punto, env)
            if p is None:
                continue
            caminos = [[p + s * 10.0 ** -k for k in (2, 3, 4)] for s in ((1,) if lado == "+" else (-1,) if lado == "-" else (1, -1))]
        for i, camino in enumerate(caminos):
            vs = [_valor(f, env | {x: t}) for t in camino]
            if None in vs:
                continue
            if isinstance(hallado, str):
                quiere = {"+∞": 1, "-∞": -1}.get(hallado) if not hallado.startswith("no existe") else (1 if ("derecha +∞" in hallado) == (i == 0) else -1)
                if quiere is None:
                    return None
                if any(v * quiere <= 0 for v in vs[-2:]) or abs(vs[-1]) <= abs(vs[-2]):
                    return False
                if abs(vs[-1]) < 2 * abs(vs[-2]) and abs(vs[-1]) - abs(vs[-2]) < 0.99 * (abs(vs[-2]) - abs(vs[-3])):       # x^0,3 crece despacio, pero cada vez más; hacia una asíntota, cada vez menos
                    return False
            else:
                L = _valor(hallado, env)
                if L is None:
                    continue
                lejos = [abs(v - L) for v in vs]
                if lejos[-1] > 1e-6 * (1 + abs(L)) and not (lejos[-1] < 0.7 * lejos[-2] < 0.5 * lejos[-3]):
                    return False
            buenos += 1
    return True if buenos >= 3 else None


def caso_vale(condicion: str, letra: str):
    """De «a ≠ 0, a ≠ 1», «0 < a < 2» o «para todo a», la función que dice si un valor lo cumple; None si no se entiende."""
    if condicion.startswith("para todo"):
        return lambda env: True
    trozos = []
    for t in condicion.split(","):
        partes = [p.strip() for p in re.split(r"([<>≤≥≠=])", t)]
        for i in range(1, len(partes) - 1, 2):
            try:
                a, b = (None if p == letra else mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(p), {}) for p in (partes[i - 1], partes[i + 1]))
            except AcademicCoreError:
                return None
            trozos.append((a, partes[i], b))
    if not trozos:
        return None
    cmp = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "≤": lambda a, b: a <= b, "≥": lambda a, b: a >= b, "≠": lambda a, b: abs(a - b) > 1e-3, "=": lambda a, b: abs(a - b) < 1e-12}
    return lambda env: all(cmp[s](env[letra] if a is None else a, env[letra] if b is None else b) for a, s, b in trozos)


__all__ = ["Hallado", "caso_vale", "comprueba", "limite"]
