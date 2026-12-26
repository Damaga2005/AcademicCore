# SPDX-License-Identifier: MIT
"""Varias desigualdades a la vez: «1 < x + 2 < 5» o «x² > 4; x < 10». Se resuelve cada una y se corta lo que comparten."""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import dominio, estudio_extremos_soluciones, expresiones_ast, inequaciones_base, mvexpr_parser
from academic_core.domain.circuits.mathlab.estudio_base import Tramo
from academic_core.errors import UnsupportedError, ValidationError

_SIGNO = re.compile(r"(<=|>=|≤|≥|<|>)")
_LISO = {"≤": "<=", "≥": ">="}


def separa(texto: str) -> list[str]:
    """Las desigualdades sueltas; una sola si no hay más."""
    salida = []
    for trozo in (t.strip() for t in re.split(r"[;\n]", texto)):
        if not trozo:
            continue
        partes = _SIGNO.split(trozo)
        if len(partes) < 5:
            salida.append(trozo)
            continue
        signos = [_LISO.get(s, s) for s in partes[1::2]]
        if len({s[0] for s in signos}) != 1:
            raise ValidationError(f"BAD_INPUT: en «{trozo}» los signos tienen que mirar al mismo lado, como en «1 < x < 5»")
        salida += [f"{a.strip()} {s} {b.strip()}" for a, s, b in zip(partes[::2], signos, partes[2::2])]
    return salida


def _una(texto: str, var: str, trace) -> estudio_extremos_soluciones.Conjunto:
    operador, izquierda, derecha = inequaciones_base._separa(texto)
    if operador == "=":
        raise ValidationError(f"BAD_INPUT: «{texto}» es una ecuación, no una desigualdad")
    g = expresiones_ast.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha))
    if dominio.periodo_minimo(g, var) is not None:
        raise UnsupportedError(f"UNSUPPORTED: «{texto}» se repite sin fin: esa hay que resolverla sola")
    c = estudio_extremos_soluciones.desigualdad(g, var, operador, trace)
    trace.regla("inecuacion.una", f"{texto}: {c.texto()}", why="cada desigualdad se resuelve por su lado")
    return c


def resuelve(textos: list[str], var: str, trace) -> estudio_extremos_soluciones.Conjunto:
    trace.metodo("inecuacion.varias", "se resuelve cada desigualdad y se queda lo que cumplen todas", why="«a la vez» es la intersección de los conjuntos")
    todos = [_una(t, var, trace) for t in textos]
    bordes: list = []
    for c in todos:
        for p in [q for t in c.tramos for q in (t.a, t.b) if q is not None] + list(c.puntos):
            if all(abs(p.x - q.x) > 1e-12 * max(1.0, abs(p.x)) for q in bordes):
                bordes.append(p)
    bordes.sort(key=lambda p: p.x)
    vale = lambda x: all(c.contiene(x) for c in todos)  # noqa: E731
    tramos: list[Tramo] = []
    puntos = []
    for a, b in zip([None, *bordes], [*bordes, None]):
        if a is not None:
            dentro = vale(a.x)
            if tramos and tramos[-1].b is a:                 # el tramo que acaba aquí, cerrado o no
                tramos[-1] = Tramo(tramos[-1].a, a, tramos[-1].cerrado_a, dentro)
            elif dentro:
                puntos.append(a)
        pieza = Tramo(a, b, False, False)
        if not vale(pieza.medio()):
            continue
        cerrado = a is not None and vale(a.x)
        if cerrado and puntos and puntos[-1] is a:
            puntos.pop()
        if cerrado and tramos and tramos[-1].b is a:
            tramos[-1] = Tramo(tramos[-1].a, b, tramos[-1].cerrado_a, False)
        else:
            tramos.append(Tramo(a, b, cerrado, False))
    r = estudio_extremos_soluciones.Conjunto(tuple(tramos), tuple(puntos), all(c.completo for c in todos))
    trace.regla("inecuacion.interseccion", f"En común: {r.texto()}")
    return r


__all__ = ["resuelve", "separa"]
