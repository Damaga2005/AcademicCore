# SPDX-License-Identifier: MIT
"""Dónde existe una expresión, cuando sus condiciones se repiten: ``cos(2x) + 1/cos(2x)``, ``√(sen x)/cos(3x)``, ``x/sen(x)``.

Cada condición (un denominador que no puede ser 0, un polo de la tangente, lo que va dentro de una raíz o de un logaritmo) se repite
con su propio periodo. Aquí se copian todas hasta el primer periodo común y se cruzan. El periodo que se declara es el de la función
si las condiciones también lo cumplen, y si no, el común: ``(1 + sen x)/(1 + sen x) + cos 2x`` se repite cada π, pero su hueco, cada 2π.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import NamedTuple

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.inequaciones_base import _a_punto, _fn, sin_refuso

CIRCULARES = ("sin", "cos", "tan", "cot", "sec", "csc")
CERCA = 1e-9
VUELTAS = 60                                                 # más copias que estas no se leen


class Huecos(NamedTuple):
    """Puntos que se quitan. ``cada`` es None si no se repiten."""

    puntos: tuple[D.Punto, ...]
    cada: Fraction | None
    cierra: bool                                             # se enseña también el del final del periodo


class Banda(NamedTuple):
    """Donde se cumple una condición."""

    conjunto: D.Conjunto
    cada: Fraction | None


def _sitio(p: D.Punto) -> float:
    """Dónde está, en unidades de π."""
    return float(p.coeficiente) if p.expresion is None and p.es_pi else p.valor() / math.pi


def _mueve(p: D.Punto, cuanto: Fraction) -> D.Punto:
    if not cuanto:
        return p
    if p.expresion is None and p.es_pi:
        return D.punto_pi(p.coeficiente + cuanto)
    giro = D.punto_pi(abs(cuanto)).expr()
    return D.Punto(expresion=mx.Add(p.expr(), giro) if cuanto > 0 else mx.Sub(p.expr(), giro))


def _al_principio(p: D.Punto, cada: Fraction) -> D.Punto:
    return _mueve(p, -cada * math.floor(_sitio(p) / float(cada) + CERCA))


def comun(periodos) -> Fraction | None:
    """El primer múltiplo de todos."""
    out = None
    for p in periodos:
        out = p if out is None else Fraction(math.lcm(out.numerator, p.numerator), math.gcd(out.denominator, p.denominator))
    return out


def _factores(e: mx.Expr) -> list[mx.Expr]:
    if isinstance(e, mx.Mul):
        return _factores(e.left) + _factores(e.right)
    if isinstance(e, mx.Neg):
        return _factores(e.arg)
    if isinstance(e, mx.Pow) and (n := mx.exact_integer(e.exponent)) is not None and n > 0:
        return _factores(e.base)
    return [e]


def _ceros_de(g: mx.Expr, var: str, cierra: bool) -> list[Huecos]:
    """Dónde vale 0 algo que no puede valer 0."""
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion as IR

    cada = D.periodo_minimo(g, var)
    circular = any(n.name in CIRCULARES and mx.depends(n, var) for n in IR._llamadas(g))
    if cada is None and circular and (partes := _factores(g)) != [g]:       # x·sen(x): cada factor, por su lado
        return [h for parte in partes if mx.depends(parte, var) for h in _ceros_de(parte, var, cierra)]
    ceros = IR.ceros(g, var)
    if ceros is None:
        puntos = IR.ceros_en_puntos(g, var)
        if not puntos:
            raise sin_refuso(f"no se saben los ceros de «{mx.text(g)}», que es denominador: sin ellos no se sabe dónde deja de existir la expresión (§5.4)")
        return [Huecos(tuple(puntos), None, cierra)]
    puntos = [p for p in (_a_punto(c) for c in ceros) if p is not None]
    if not puntos:
        return []
    if cada is None and circular:
        raise sin_refuso(f"los ceros de «{mx.text(g)}» se repiten, pero no cada un múltiplo de π: el dominio no se puede escribir así (§5.4)")
    return [Huecos(tuple(puntos), cada, cierra)]


def _condiciones(e: mx.Expr, var: str) -> list[Huecos | Banda]:
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion as IR

    out: list[Huecos | Banda] = []
    for denominador in D.denominadores(e):
        if mx.depends(denominador, var):
            out += _ceros_de(denominador, var, True)
        elif mx.evaluate(denominador) in (None, 0):
            out.append(Banda(D.Conjunto(), None))
    for llamada in IR._llamadas(e):
        if not llamada.args:
            continue
        dentro = llamada.args[0]
        polo = "cos" if llamada.name in ("tan", "sec") else "sin" if llamada.name in ("cot", "csc") else ""
        if polo and mx.depends(dentro, var):
            out += _ceros_de(_fn(polo, dentro), var, False)
        for operador, cota in IR.RESTRICCIONES.get(llamada.name, ()):
            if llamada.name == "log" and operador == ">" and cota == 1:
                continue                                     # el segundo argumento es la base
            diferencia = mx.Sub(dentro, mx.Num(cota) if cota != 0 else mx.ZERO)
            cada = D.periodo_minimo(diferencia, var) if mx.depends(dentro, var) else None
            out.append(Banda(IR._con_condicion(D.REALES, dentro, operador, cota, var), cada))
    return out


def _copias(puntos, cada: Fraction, hasta: Fraction, cierra: bool, siempre: bool) -> list[D.Punto]:
    veces = hasta / cada
    unicos: list[D.Punto] = []
    for p in sorted((_al_principio(p, cada) for p in puntos), key=_sitio):
        if not unicos or _sitio(p) - _sitio(unicos[-1]) > CERCA:
            unicos.append(p)
    out = [_mueve(p, cada * k) for k in range(int(veces)) for p in unicos]
    if (siempre or cierra and veces == 1) and out and abs(_sitio(out[0])) < CERCA:
        out.append(D.punto_pi(hasta))
    return out


def _alarga(c: D.Conjunto, cada: Fraction, hasta: Fraction) -> D.Conjunto:
    """El conjunto, dado en [0, cada], hasta ``hasta``."""
    veces = int(hasta / cada)
    if veces == 1:
        return c
    piezas = []
    for k in range(veces):
        for i in c.intervalos:
            a, b = i.izq or D.punto_pi(Fraction(0)), i.der or D.punto_pi(cada)
            piezas.append(D.Intervalo(_mueve(a, cada * k), _mueve(b, cada * k), i.izq is not None and i.abierto_izq, i.der is not None and i.abierto_der))
    return D.desde_intervalos(piezas)


def _esta(c: D.Conjunto, donde: float) -> bool:
    """Si un número (en unidades de π) está dentro, con el margen de los decimales."""
    for i in c.intervalos:
        a = -math.inf if i.izq is None else _sitio(i.izq)
        b = math.inf if i.der is None else _sitio(i.der)
        if a + CERCA < donde < b - CERCA or abs(donde - a) <= CERCA and not i.abierto_izq or abs(donde - b) <= CERCA and not i.abierto_der:
            return True
    return False


def _se_repite(c: D.Conjunto, cada: Fraction, total: Fraction) -> bool:
    """Si el conjunto, conocido en [0, total), no cambia al correrlo ``cada``."""
    if (total / cada).denominator != 1:
        return False
    fin, paso = float(total), float(cada)
    bordes = sorted({0.0, fin, *(_sitio(p) for p in c.puntos() if -CERCA <= _sitio(p) <= fin + CERCA)})
    bordes = sorted({round((b + k * paso) % fin, 12) for b in bordes for k in range(int(total / cada))} | {fin})
    miradas = bordes[:-1] + [(a + b) / 2 for a, b in zip(bordes, bordes[1:], strict=False) if b - a > 10 * CERCA]
    return all(_esta(c, x) == _esta(c, _doblado(x + paso, fin)) for x in miradas)


def _doblado(x: float, fin: float) -> float:
    x %= fin
    return 0.0 if fin - x < CERCA else x


def dominio(e: mx.Expr, var: str = "x") -> D.Conjunto:
    """Donde existe ``e``. Si hay condiciones que se repiten y otras que no (``ln(x)/cos(x)``), las que se repiten van en ``ademas``."""
    if not mx.depends(e, var):
        return D.Conjunto() if mx.evaluate(e) is None else D.REALES
    todas = _condiciones(e, var)
    repetidas = [c for c in todas if c.cada is not None]
    sueltas = [c for c in todas if c.cada is None]
    propio = D.periodo_minimo(e, var)
    if any(isinstance(c, Banda) and c.conjunto.vacio for c in todas):
        return D.Conjunto((), propio)
    if not repetidas:
        return D.Conjunto(_cruza(sueltas).intervalos, propio)
    total = comun([c.cada for c in repetidas] + ([propio] if propio else []))
    if sum(int(total / c.cada) for c in repetidas) > VUELTAS:
        raise sin_refuso("las condiciones tardan demasiadas vueltas en coincidir: el dominio no cabe escrito (§5.4)")
    bandas = any(isinstance(c, Banda) for c in todas)       # [0, 2π] tiene los dos bordes escritos: el hueco va en los dos
    largas = [Huecos(tuple(_copias(c.puntos, c.cada, total, c.cierra, bandas)), total, c.cierra) if isinstance(c, Huecos)
              else Banda(_alarga(c.conjunto, c.cada, total), total) for c in repetidas]
    vuelta = _cruza(largas)
    cada = propio if propio and _se_repite(vuelta, propio, total) else total
    vuelta = D.Conjunto(vuelta.intervalos, cada)
    quedan = [c for c in sueltas if not (isinstance(c, Huecos) and all(not _esta(vuelta, _doblado(_sitio(p), float(cada))) for p in c.puntos))]
    if not quedan:                                           # 1/x + 1/sen(x): el 0 ya lo quita el seno
        return vuelta
    fijo = _cruza(quedan)
    return D.Conjunto(fijo.interseccion(vuelta).intervalos, None, (fijo, vuelta))


def _cruza(condiciones) -> D.Conjunto:
    out = D.REALES
    for c in condiciones:
        if isinstance(c, Huecos):
            out = D.quita_puntos(out, c.puntos)
        else:
            out = c.conjunto if out == D.REALES else out.interseccion(c.conjunto)
    return out


__all__ = ["dominio"]
