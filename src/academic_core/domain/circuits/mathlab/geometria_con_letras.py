# SPDX-License-Identifier: MIT
"""Distancias, puntos medios, proyecciones y rectas cuando las coordenadas llevan letras: de (a, b) a 3x + 4y = 5, la recta por (0, a) y (b, 0).

Cada resultado se comprueba dando números a las letras y pasando el mismo problema por la geometría con números exactos.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import fracciones_con_letras as F
from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_EJES = ("x", "y", "z")
_NUMEROS = (Fraction(2), Fraction(-3), Fraction(5, 2), Fraction(-7, 3), Fraction(4), Fraction(-1, 2), Fraction(7))


def _coordenadas(valor: object) -> list[P.Polynomial]:
    if isinstance(valor, str):
        valor = [p for p in re.split(r"[,;]", valor.strip(" ()[]")) if p.strip()]
    if not isinstance(valor, (list, tuple)) or len(valor) not in (2, 3):
        raise G._mal("hacen falta dos o tres coordenadas, por ejemplo a, 2")
    ps = [P.as_poly(mvexpr_parser.parse(str(v))) for v in valor]
    if any(P.is_atom(n) or n in _EJES for p in ps for m in p for n, _e in m):
        raise G._mal("en las coordenadas solo valen números y letras que no sean x, y, z")
    return ps


def con_letras(*valores: object) -> bool:
    """Si alguna coordenada o ecuación lleva una letra que no es x, y, z."""
    for v in valores:
        for t in v if isinstance(v, (list, tuple)) else re.split(r"[,;=]", str(v).strip(" ()[]")):
            try:
                if mvexpr_walk.variables(mvexpr_parser.parse(str(t))) - set(_EJES):
                    return True
            except (AcademicCoreError, ValueError):
                return False
    return False


def _pinta(p: P.Polynomial) -> str:
    return pres.pretty(P.ordenado(p)) if p else "0"


def _cociente(arriba: P.Polynomial, abajo: P.Polynomial) -> A.Expr:
    if set(abajo) == {()}:
        arriba = P.scale(arriba, 1 / abajo[()])
        k = math.lcm(*[c.denominator for c in arriba.values()]) if arriba else 1
        return P.ordenado(arriba) if k == 1 else A.Div(P.ordenado(P.scale(arriba, k)), A.Num(Fraction(k)))
    return F.presentable(A.Div(P.to_expr(arriba), P.to_expr(abajo))) if arriba else A.Num(Fraction(0))


def _no_nulo(e: A.Expr) -> str:
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _no_nulo as escrito

    return escrito(e)


def _punto(cs: list[A.Expr]) -> str:
    return f"({', '.join(pres.pretty(c) for c in cs)})"


def _raiz(p: P.Polynomial) -> A.Expr:
    """√p, sacando lo que sea un cuadrado: √(4a²) = 2|a|."""
    if set(p) == {()}:
        r = G.raiz(p[()])
        if not r.b:
            return A.Num(r.a)
        solo = A.Root(2, A.Num(Fraction(r.r)))
        return solo if r.b == 1 else A.Mul(A.Num(r.b), solo)
    if len(p) == 1:
        (m, c), = p.items()
        if G.raiz(c).b == 0 and all(e == 2 for _n, e in m):
            dentro: A.Expr = A.Call("abs", (P.to_expr({tuple((n, 1) for n, _e in m): Fraction(1)}),))
            return dentro if G.raiz(c).a == 1 else A.Mul(A.Num(G.raiz(c).a), dentro)
    return A.Root(2, P.ordenado(p))


def _recta(n: list[P.Polynomial], c: P.Polynomial) -> str:
    """n·(x, y) + c = 0, sin el factor que tengan todos los coeficientes."""
    todos = [p for p in (*n, c) if p]
    comun = {v: min(P.mono_exp(m, v) for p in todos for m in p) for v in {v for p in todos for m in p for v, _e in m}}
    monomio = tuple(sorted((v, e) for v, e in comun.items() if e))
    k = Fraction(math.gcd(*[q.numerator for p in todos for q in p.values()]), math.lcm(*[q.denominator for p in todos for q in p.values()]))
    if next(v for p in todos for v in [p[max(p, key=lambda m: (P.mono_degree(m), [-ord(f[0][0]) for f in m]))]]) < 0:
        k = -k                                               # que empiece por algo positivo
    partes = []
    for eje, p in zip((*_EJES[:len(n)], None), (*n, c), strict=True):
        q = {P.mono_div(m, monomio): v / k for m, v in p.items()}
        if not q:
            continue
        if eje is None:
            t = _pinta(q)
        elif len(q) > 1:
            t = f"({_pinta(q)})·{eje}"
        else:
            t = _pinta(P.mul(q, P.variable(eje)))
        partes.append(t)
    texto = " + ".join(partes).replace("+ -", "- ")
    return f"{texto} = 0"


def _suma(ps) -> P.Polynomial:
    fuera: P.Polynomial = {}
    for p in ps:
        fuera = P.add(fuera, p)
    return fuera


def _letras(*ps: P.Polynomial) -> list[str]:
    return sorted({v for p in ps for v in P.all_vars(p)})


def _prueba(letras: list[str], comprueba) -> int:
    """Cuántas veces sale lo mismo con números en las letras; ``comprueba`` devuelve False si no coincide y None si ahí no vale."""
    bien = 0
    for i in range(14):
        en = {v: _NUMEROS[(i * (j + 1) + j) % len(_NUMEROS)] + Fraction(i // 7, 5) for j, v in enumerate(letras)}
        r = comprueba(lambda e, en=en: _vale(e, en))
        if r is False:
            raise G.discrepa("con números en las letras no sale lo mismo")
        bien += bool(r)
    if bien < 4:
        raise G.discrepa("no se ha podido comprobar con números")
    return bien


def _vale(e: A.Expr | P.Polynomial, en: dict[str, Fraction]) -> Fraction | float:
    e = P.to_expr(e) if isinstance(e, dict) else e
    for v, k in en.items():
        e = mvexpr_walk.substitute(e, v, A.Num(k))
    if set(getattr(e, "__dict__", {})) and not mvexpr_walk.variables(e):
        try:
            p = P.as_poly(e)
            if set(p) <= {()}:
                return p.get((), Fraction(0))
        except AcademicCoreError:
            pass
    return valor_real(e, {})


def dos_puntos(a_: object, b_: object, trace: Trace) -> dict[str, str]:
    a, b = _coordenadas(a_), _coordenadas(b_)
    if len(a) != len(b):
        raise G._mal("los dos puntos tienen que tener las mismas coordenadas")
    v = [P.add(q, p, -1) for p, q in zip(a, b, strict=True)]
    if not any(v):
        raise G._mal("los dos puntos son el mismo")
    d2 = _suma(P.mul(c, c) for c in v)
    largo = _raiz(d2)
    medio = [_cociente(P.add(p, q), P.const(2)) for p, q in zip(a, b, strict=True)]
    trace.regla("geometria.director", f"Vector de A a B: ({', '.join(map(_pinta, v))})", why="se restan las coordenadas: B − A")
    fuera: dict[str, str] = {}
    n: list[P.Polynomial] = []
    if len(a) == 2:
        n = [v[1], P.scale(v[0], -1)]
        c = P.add(P.mul(v[0], a[1]), P.mul(v[1], a[0]), -1)
        fuera["Ecuación general"] = _recta(n, c)
        if v[0]:
            m, corte = _cociente(v[1], v[0]), _cociente(P.add(P.mul(a[1], v[0]), P.mul(a[0], v[1]), -1), v[0])
            fuera["Pendiente"] = pres.pretty(m) + (f", {_no_nulo(P.to_expr(v[0]))}" if set(v[0]) != {()} else "")
            fuera["Corte con el eje Y"] = f"(0, {pres.pretty(corte)})"
            trace.regla("geometria.pendiente", f"Pendiente: m = {pres.pretty(m)}", why="lo que sube dividido entre lo que avanza")
        trace.regla("geometria.general", "La recta, con el vector perpendicular al de A a B", after=fuera["Ecuación general"])
    else:
        fuera["Paramétricas"] = ", ".join(f"{e} = {_pinta(P.add(p, P.mul(w, P.variable('t'))))}" for e, p, w in zip(_EJES, a, v, strict=True))
    trace.regla("geometria.distancia", "Distancia: la longitud del vector", after=pres.pretty(largo))

    def comprueba(vale) -> bool | None:
        x, y = [tuple(Fraction(vale(p)) for p in q) for q in (a, b)]
        if x == y:
            return None
        lejos = math.dist([float(t) for t in x], [float(t) for t in y])
        bien = abs(float(vale(largo)) - lejos) < 1e-9 * (1 + lejos) and all(Fraction(vale(m)) == (p + q) / 2 for m, p, q in zip(medio, x, y, strict=True))
        return bien and (not n or all(vale(n[0]) * p[0] + vale(n[1]) * p[1] + vale(c) == 0 for p in (x, y)))

    _prueba(_letras(*a, *b), comprueba)
    return fuera | {"Distancia": pres.pretty(largo), "Punto medio": _punto(medio)}


def punto_y_objeto(p_: object, ecuacion: str, trace: Trace) -> dict[str, str]:
    p = _coordenadas(p_)
    lados = ecuacion.split("=")
    if len(lados) != 2:
        raise G._mal("la ecuación necesita un solo signo =")
    q = P.add(P.as_poly(mvexpr_parser.parse(lados[0])), P.as_poly(mvexpr_parser.parse(lados[1])), -1)
    ejes = _EJES[:len(p)]
    if any(sum(e for n, e in m if n in _EJES) > 1 or any(n in _EJES and n not in ejes or P.is_atom(n) for n, _e in m) for m in q):
        raise G._mal("tiene que ser la ecuación de una recta en x, y o de un plano en x, y, z")
    n = [{tuple(f for f in m if f[0] != e): c for m, c in q.items() if P.mono_exp(m, e)} for e in ejes]
    c = {m: v for m, v in q.items() if not any(f in ejes for f, _e in m)}
    if not any(n):
        raise G._mal("la ecuación no lleva x ni y")
    que = "la recta" if len(p) == 2 else "el plano"
    valor = P.add(_suma(P.mul(a, b) for a, b in zip(n, p, strict=True)), c)
    nn = _suma(P.mul(a, a) for a in n)
    if not valor:
        return {"": f"El punto está en {que}, valgan lo que valgan las letras"}
    arriba = A.Call("abs", (P.ordenado(valor),))
    abajo = _raiz(nn)
    distancia = arriba if abajo == A.Num(Fraction(1)) else A.Div(arriba, abajo)
    pie = [_cociente(P.add(P.mul(a, nn), P.mul(valor, b), -1), nn) for a, b in zip(p, n, strict=True)]
    trace.regla("geometria.normal", f"Vector perpendicular a {que}: ({', '.join(map(_pinta, n))})", why="son los coeficientes de " + ", ".join(ejes))
    trace.regla("geometria.distancia_punto", "Distancia: lo que vale la ecuación en P, sin signo, entre la longitud de ese vector", after=pres.pretty(distancia))
    trace.regla("geometria.proyeccion", f"Proyección: desde P se avanza en perpendicular hasta tocar {que}", after=_punto(pie))

    def comprueba(vale) -> bool | None:
        a, normal = tuple(Fraction(vale(t)) for t in p), tuple(Fraction(vale(t)) for t in n)
        if not any(normal):
            return None
        o = G.lineal(normal, Fraction(vale(c)))
        filas = G.punto_y_objeto(a, o, Trace())
        k = o.en(a) / G.escalar(o.n, o.n)
        cerca = tuple(x - k * y for x, y in zip(a, o.n, strict=True))
        return abs(float(vale(distancia)) - math.dist([float(x) for x in a], [float(x) for x in cerca])) < 1e-9 * (1 + float(vale(distancia))) and [Fraction(vale(t)) for t in pie] == list(cerca) and filas["Proyección"] == G.escrito(cerca)

    _prueba(_letras(*p, *n, c), comprueba)
    return {"Distancia": pres.pretty(distancia), "Proyección": _punto(pie)}


__all__ = ["con_letras", "dos_puntos", "punto_y_objeto"]
