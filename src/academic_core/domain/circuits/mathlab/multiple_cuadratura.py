# SPDX-License-Identifier: MIT
"""Cuadratura numerica anidada, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: compilar, numerica.
"""

from __future__ import annotations

import math
import operator

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.multiple_base import (
    Resultado,
    _no,
    _tanh_sinh,
    _tex_barrow,
    _tex_trozos,
    es_infinito,
)
from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio, _nodos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def _solo_numerico(num, inestable, impropia: bool, trace: Trace) -> Resultado:
    """Publicar solo la cuadratura exige que se haya estabilizado."""
    if num is None:
        raise _no("ni primitiva exacta ni cuadratura evaluable")
    inestable = inestable() if callable(inestable) else inestable
    if inestable > TOL_ESTABLE:
        trace.aviso("multiple.no_estable", f"la cuadratura cambia un {inestable:.1e} relativo "
                    "al cambiar la truncación: no se publica el número")
        raise _no("la integral no se puede certificar: el integrando no está acotado o el "
                  "dominio no es acotado, la convergencia no se ha podido decidir de forma exacta y la "
                  f"cuadratura no se estabiliza (cambia un {inestable:.1e} relativo al "
                  "truncar distinto, típico de una integral divergente o de una singularidad "
                  "fuerte). No se da un número")
    if impropia:
        trace.aviso("multiple.impropia_numerica", "integral impropia: valor solo numérico "
                    "(la cuadratura se ha estabilizado)")
    err = max(10 * inestable, 1e-15)
    trace.aviso("multiple.error_estimado", f"error relativo estimado ≈ {err:.1e} (10 veces la "
                "mayor diferencia entre la cuadratura, otra truncación y la misma regla con "
                "cada intervalo partido por la mitad; orientativo, no una cota demostrada)")
    return Resultado(None, num, False, err)


def _trocea_abs(f: expresiones_ast.Expr, var: str, lo: expresiones_ast.Expr, hi: expresiones_ast.Expr, trace: Trace):
    """|u(x)| en el integrando: se parte [a, b] en los ceros de u y en cada trozo
    |u| = ±u. None si no hay valor absoluto o sus ceros no salen exactos."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    abss = [n for n in _nodos(f) if isinstance(n, expresiones_ast.Call) and n.name == "abs"
            and var in mvexpr_walk.variables(n.args[0])]
    if not abss:
        return None
    try:
        a, b = float(mvexpr_evaluacion_especiales.valor_real(lo, {})), float(mvexpr_evaluacion_especiales.valor_real(hi, {}))
    except (TypeError, ValueError):
        return None
    cortes = []
    for n in abss:
        try:
            c = RZ.ceros(n.args[0], var, (min(a, b), max(a, b)))
        except Exception:  # noqa: BLE001
            return None
        for r in c.raices:
            if min(a, b) < r.x < max(a, b):
                if not r.exacta:
                    return None
                cortes.append((r.x, r.valor))
    puntos = [(a, lo)] + sorted({round(x, 12): (x, e) for x, e in cortes}.values()) + [(b, hi)]
    trozos = []
    for (x0, e0), (x1, e1) in zip(puntos, puntos[1:]):
        medio = (x0 + x1) / 2

        def quita(n):
            if isinstance(n, expresiones_ast.Call) and n.name == "abs" and var in mvexpr_walk.variables(n.args[0]):
                arg = quita(n.args[0])
                v = mvexpr_evaluacion_especiales.valor_real(arg, {var: medio})
                return arg if v is None or v >= 0 else expresiones_ast.Neg(arg)
            if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
                return type(n)(quita(n.left), quita(n.right))
            if isinstance(n, expresiones_ast.Neg):
                return expresiones_ast.Neg(quita(n.arg))
            if isinstance(n, expresiones_ast.Pow):
                return expresiones_ast.Pow(quita(n.base), quita(n.exponent))
            if isinstance(n, expresiones_ast.Root):
                return expresiones_ast.Root(n.degree, quita(n.radicand))
            if isinstance(n, expresiones_ast.Call):
                return expresiones_ast.Call(n.name, tuple(quita(x) for x in n.args))
            return n
        trozos.append((_limpio(quita(f)), e0, e1))
    trace.regla("multiple.trozos_abs", "se parte en " + ", ".join(mvexpr_presentacion.text(e) for _, e in cortes) +
                ": " + "; ".join(f"[{mvexpr_presentacion.text(a_)}, {mvexpr_presentacion.text(b_)}]: {mvexpr_presentacion.text(g)}"
                                 for g, a_, b_ in trozos),
                why="|u| = u donde u ≥ 0 y −u donde u < 0",
                latex=_tex_trozos(trozos))
    return trozos


def _otro_orden(f: expresiones_ast.Expr, L, trace: Trace) -> expresiones_ast.Expr | None:
    """Con todos los límites constantes (rectángulo o caja) el orden es libre
    (Fubini): si uno no tiene primitiva exacta se prueban los demás."""
    import itertools

    from academic_core.domain.circuits.mathlab import integracion_metodos

    if len(L) < 2 or any(mvexpr_walk.variables(lo) | mvexpr_walk.variables(hi) for _, lo, hi in L):
        return None
    for orden in itertools.permutations(L):
        if list(orden) == list(L):
            continue
        t = Trace()
        exacto = f
        try:
            for v, lo, hi in orden:
                F = integracion_metodos.primitiva(exacto, v, t)
                exacto = _limpio(expresiones_ast.Sub(_limpio(mvexpr_walk.substitute(F, v, hi)),
                                        _limpio(mvexpr_walk.substitute(F, v, lo))))
        except UnsupportedError:
            continue
        trace.regla("multiple.otro_orden", "se cambia al orden " + " ".join(
            f"d{v}" for v, _, _ in orden) + ", donde sí hay primitivas exactas",
            why="límites constantes: Fubini permite integrar en cualquier orden")
        exacto = f
        for v, lo, hi in orden:                      # se repite con la traza buena
            F = integracion_metodos.primitiva(exacto, v, trace)
            arriba = _limpio(mvexpr_walk.substitute(F, v, hi))
            abajo = _limpio(mvexpr_walk.substitute(F, v, lo))
            exacto = _limpio(expresiones_ast.Sub(arriba, abajo))
            trace.regla("multiple.barrow",
                        f"[{mvexpr_presentacion.text(F)}] de {v} = {mvexpr_presentacion.text(lo)} a {v} = {mvexpr_presentacion.text(hi)}: "
                        f"({mvexpr_presentacion.text(arriba)}) − ({mvexpr_presentacion.text(abajo)}) = {mvexpr_presentacion.text(exacto)}",
                        why="regla de Barrow: F(límite superior) − F(límite inferior)",
                        latex=_tex_barrow(F, v, lo, hi, arriba, abajo, exacto))
        return exacto
    return None


_FUNCIONES = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "exp": math.exp,
              "ln": math.log, "log": math.log, "sqrt": math.sqrt, "asin": math.asin,
              "acos": math.acos, "atan": math.atan, "arcsin": math.asin,
              "arccos": math.acos, "arctan": math.atan, "sinh": math.sinh,
              "cosh": math.cosh, "tanh": math.tanh, "abs": abs}


def compilar(e: expresiones_ast.Expr, nombres: list[str]):
    """Expr → función de Python (float); None si hay un nodo que no se traduce.

    Se compila a clausuras anidadas, no a texto con ``eval`` (prohibido por la
    prueba de seguridad F15-017; antes fallaba el CI)."""
    binarias = (
        (expresiones_ast.Add, operator.add), (expresiones_ast.Sub, operator.sub),
        (expresiones_ast.Mul, operator.mul), (expresiones_ast.Div, operator.truediv),
    )

    def c(n):
        if isinstance(n, expresiones_ast.Num):
            k = float(n.value)
            return lambda v: k
        if isinstance(n, expresiones_ast.Sym):
            i = nombres.index(n.name)
            return lambda v: v[i]
        if isinstance(n, expresiones_ast.Const):
            k = {"pi": math.pi, "e": math.e}[n.name]
            return lambda v: k
        for clase, op in binarias:
            if isinstance(n, clase):
                return _binaria(op, n.left, n.right)
        if isinstance(n, expresiones_ast.Pow):
            a, b = c(n.base), c(n.exponent)
            return lambda v: _pot(a(v), b(v))
        if isinstance(n, expresiones_ast.Neg):
            a = c(n.arg)
            return lambda v: -a(v)
        if isinstance(n, expresiones_ast.Root):
            a, g = c(n.radicand), int(n.degree)
            return lambda v: _raiz(a(v), g)
        if isinstance(n, expresiones_ast.Call) and n.name in _FUNCIONES and len(n.args) == 1:
            f, a = _FUNCIONES[n.name], c(n.args[0])
            return lambda v: f(a(v))
        raise KeyError(type(n).__name__)

    def _binaria(op, izquierda, derecha):
        # un operando constante o una variable suelta se leen sin otra llamada:
        # el integrando se evalúa cientos de miles de veces por integral.
        a, b = c(izquierda), c(derecha)
        if isinstance(izquierda, expresiones_ast.Num):
            k = float(izquierda.value)
            return lambda v: op(k, b(v))
        if isinstance(derecha, expresiones_ast.Num):
            q = float(derecha.value)
            return lambda v: op(a(v), q)
        if isinstance(izquierda, expresiones_ast.Sym) and isinstance(derecha, expresiones_ast.Sym):
            i, j = nombres.index(izquierda.name), nombres.index(derecha.name)
            return lambda v: op(v[i], v[j])
        return lambda v: op(a(v), b(v))

    try:
        return c(e)
    except (KeyError, ValueError, AttributeError):
        return None


def _pot(a: float, b: float) -> float:
    if a < 0 and float(b).is_integer():
        return a ** int(b)
    return a ** b


def _raiz(a: float, n: int) -> float:
    if a < 0 and n % 2:
        return -((-a) ** (1 / n))
    return a ** (1 / n)




_NODOS = _tanh_sinh()




def _extremo(e: expresiones_ast.Expr, nombres: list[str]):
    """Extremo compilado: una función de las variables, o ±∞ como float."""
    inf = es_infinito(e)
    if inf:
        k = math.inf * inf
        return lambda v: k
    return compilar(e, nombres)


def numerica(f: expresiones_ast.Expr, L, nodos=None, partir: bool = False) -> float:
    """Cuadratura tanh-sinh anidada: la variable exterior manda en los límites de las
    interiores; los extremos nunca se evalúan. Un extremo infinito se lleva a
    (−1, 1) con y = a + (1+u)/(1−u), y = b − (1−u)/(1+u) o y = u/(1−u²)."""
    nodos = _NODOS if nodos is None else nodos
    L = list(L)
    nombres = [v for v, _, _ in L]
    fc = compilar(f, nombres)
    lims = [(_extremo(lo, nombres), _extremo(hi, nombres)) for _, lo, hi in L]
    if fc is None or any(a is None or b is None for a, b in lims):
        raise _no("el integrando o un límite no se pueden evaluar numéricamente")
    v = [0.0] * len(L)
    # Si ni el integrando ni los límites de los niveles 0..k usan variables exteriores a k,
    # la integral interior vale lo mismo en todos los nodos exteriores: se calcula una vez.
    usadas: set[str] = set(mvexpr_walk.variables(f))
    constante = []
    for k, (_, lo, hi) in enumerate(L):
        usadas |= set(mvexpr_walk.variables(lo)) | set(mvexpr_walk.variables(hi))
        constante.append(not usadas.intersection(nombres[k + 1:]))
    hechas: dict[int, float] = {}
    # en el nivel más interior, si el integrando no usa su variable, se evalúa una vez por tramo
    fijo_en_0 = nombres[0] not in mvexpr_walk.variables(f)

    def interior(k: int) -> float:
        if not constante[k]:
            return rec(k)
        if k not in hechas:
            hechas[k] = rec(k)
        return hechas[k]

    def rec(k: int) -> float:
        a, b = lims[k][0](v), lims[k][1](v)
        signo = 1.0
        if a > b:
            a, b, signo = b, a, -1.0
        total = 0.0
        if math.isfinite(a) and math.isfinite(b):
            tramos = ((a, (a + b) / 2), ((a + b) / 2, b)) if partir else ((a, b),)
            for a_, b_ in tramos:
                m, h = (a_ + b_) / 2, (b_ - a_) / 2
                parcial = 0.0
                if k:
                    for x, w in nodos:
                        v[k] = m + h * x
                        if v[k] == a_ or v[k] == b_:
                            continue    # el nodo se redondea al extremo: no se evalúa nunca
                        parcial += w * interior(k - 1)
                else:                   # nivel interior: el integrando, sin recursión
                    valor = None
                    for x, w in nodos:
                        t = m + h * x
                        if t == a_ or t == b_:
                            continue
                        v[0] = t
                        if valor is None or not fijo_en_0:
                            valor = fc(v)
                        parcial += w * valor
                total += parcial * h
            return signo * total
        for x, w in nodos:
            if math.isfinite(a):
                if 1 - x <= 0:
                    continue
                y, dy = a + (1 + x) / (1 - x), 2 / (1 - x) ** 2
            elif math.isfinite(b):
                if 1 + x <= 0:
                    continue
                y, dy = b - (1 - x) / (1 + x), 2 / (1 + x) ** 2
            else:
                if 1 - x * x <= 0:
                    continue
                y, dy = x / (1 - x * x), (1 + x * x) / (1 - x * x) ** 2
            if not math.isfinite(y) or y == a or y == b:
                continue
            v[k] = y
            total += w * dy * (interior(k - 1) if k else fc(v))
        return signo * total
    try:
        r = rec(len(L) - 1)
    except (ValueError, OverflowError, ZeroDivisionError, TypeError):
        raise _no("la cuadratura numérica no se puede evaluar (singularidad)") from None
    if isinstance(r, complex) or not math.isfinite(r):
        raise _no("la cuadratura numérica no da un valor real finito")
    return r


TOL_ESTABLE = 1e-3
