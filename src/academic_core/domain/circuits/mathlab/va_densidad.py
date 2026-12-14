# SPDX-License-Identifier: MIT
"""Densidad, momentos, probabilidad y muestreo, en el bloque escindido de ``va_continua.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``va_densidad.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Densidad, instancias_parametros, lee_densidad, Momentos, momentos, F_por_tramos, F_num, probabilidad, chebyshov, muestreador, invierte.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad_especiales
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.va_continua_base import (
    Tramo,
    _error,
    _extremo,
    _no,
    _txt_ext,
)
from academic_core.domain.circuits.mathlab.va_expresiones import (
    _f_num,
    _num_integral,
    integra,
    simplifica,
)
from academic_core.errors import UnsupportedError


@dataclass
class Densidad:
    tramos: list[Tramo]
    var: str
    constante: str | None = None
    valor_constante: mx.Expr | None = None
    parametros: tuple[str, ...] = ()        # letras declaradas > 0 (2026-12-07)

    def instancia(self, valores: dict) -> "Densidad":
        """La densidad con los parámetros sustituidos por valores concretos."""
        tr = [Tramo(simplifica(_sustituye(t.expr, valores)), t.a, t.b) for t in self.tramos]
        return Densidad(tr, self.var, self.constante, self.valor_constante)

    def f(self, x: float) -> float:
        for t in self.tramos:
            if t.contiene(x):
                return _f_num(t.expr, self.var)(x)
        return 0.0

    def soporte(self) -> tuple[float, float]:
        a = min((-math.inf if t.a is None else float(t.a)) for t in self.tramos)
        b = max((math.inf if t.b is None else float(t.b)) for t in self.tramos)
        return a, b

    def integral_exacta(self, peso: mx.Expr | None = None) -> mx.Expr:
        total: mx.Expr = mx.ZERO
        for t in self.tramos:
            g = t.expr if peso is None else mx.Mul(peso, t.expr)
            total = mx.Add(total, integra(g, self.var, _txt_ext(t.a, -1), _txt_ext(t.b, 1)))
        return simplifica(total)

    def integral_numerica(self, peso=None) -> float:
        total = 0.0
        for t in self.tramos:
            g = _f_num(t.expr, self.var)
            fun = g if peso is None else (lambda x, g=g: peso(x) * g(x))
            total += _num_integral(fun, None if t.a is None else float(t.a),
                                   None if t.b is None else float(t.b))
        return total


# Valores positivos con los que se contrasta numéricamente todo cálculo con
# parámetros simbólicos: una identidad que falle en uno de ellos se rechaza.
MUESTRAS_PARAMETRO = (Fraction(1, 2), Fraction(1), Fraction(7, 3))


def _sustituye(e: mx.Expr, valores: dict) -> mx.Expr:
    for k, v in valores.items():
        e = mx.substitute(e, k, mx.num(Fraction(v)))
    return e


def instancias_parametros(parametros) -> list[dict]:
    """Una asignación por muestra (todos los parámetros con el mismo valor y con
    valores distintos), o ``[{}]`` sin parámetros."""
    ps = sorted(parametros)
    if not ps:
        return [{}]
    out = [{p: v for p in ps} for v in MUESTRAS_PARAMETRO]
    if len(ps) > 1:
        out.append({p: MUESTRAS_PARAMETRO[i % len(MUESTRAS_PARAMETRO)] for i, p in enumerate(ps)})
    return out


def lee_densidad(tramos, var: str = "x", constante: str | None = None,
                 trace: Trace | None = None, parametros=None) -> Densidad:
    """``[["k*x^2", "0", "1"], ["k*(2-x)", "1", "2"]]``; la constante se despeja
    de ``∫f = 1`` si se nombra (o si hay una única letra libre). ``parametros``
    nombra letras simbólicas declaradas positivas (p. ej. la λ de una
    exponencial): no se despejan; las comprobaciones numéricas se repiten con
    cada valor de ``MUESTRAS_PARAMETRO``."""
    trace = trace if trace is not None else Trace()
    parametros = tuple(sorted(str(p) for p in (parametros or ())))
    lista = []
    libres: set[str] = set()
    for tr in tramos:
        if len(tr) != 3:
            raise _error("BAD_INPUT", "cada tramo es [expresión, desde, hasta]")
        e = mx.parse(str(tr[0])) if not isinstance(tr[0], mx.Expr) else tr[0]
        a, b = _extremo(tr[1]), _extremo(tr[2])
        if a is not None and b is not None and b <= a:
            raise _error("BAD_INPUT", f"tramo vacío [{a}, {b}]")
        lista.append(Tramo(e, a, b))
        libres |= mx.variables(e) - {var} - set(parametros)
    lista.sort(key=lambda t: -math.inf if t.a is None else float(t.a))
    for t1, t2 in zip(lista, lista[1:]):
        if t1.b is None or (t2.a is not None and t2.a < t1.b):
            raise _error("BAD_INPUT", "los tramos se solapan")
    if constante is None and len(libres) == 1:
        constante = next(iter(libres))
    elif libres - ({constante} if constante else set()):
        raise _error("BAD_INPUT", f"letras sin valor en la densidad: {', '.join(sorted(libres))}")
    if parametros and constante:
        raise _no("constante por despejar junto con parámetros simbólicos")
    d = Densidad(lista, var, constante, None, parametros)
    if parametros:
        trace.hipotesis("densidad.parametros", f"{', '.join(parametros)} > 0",
                        "parámetros simbólicos declarados positivos en la entrada")
    if constante:
        d = _despeja_constante(d, trace)
    _comprueba_densidad(d, trace)
    return d


def _con(d: Densidad, valor: mx.Expr) -> Densidad:
    tr = [Tramo(simplifica(mx.substitute(t.expr, d.constante, valor)), t.a, t.b)
          for t in d.tramos]
    return Densidad(tr, d.var, d.constante, valor)


def _despeja_constante(d: Densidad, trace: Trace) -> Densidad:
    k = d.constante
    t0 = _con(d, mx.ZERO).integral_exacta()
    t1 = _con(d, mx.ONE).integral_exacta()
    trace.regla("densidad.normaliza", f"∫ f = {mx.text(simplifica(mx.Add(t0, mx.Mul(mx.Sym(k), mx.Sub(t1, t0)))))} "
                                      f"(lineal en {k})",
                why="una densidad integra 1 en todo su soporte: es la ecuación que fija la "
                    "constante")
    pend = simplifica(mx.Sub(t1, t0))
    if mx.exact_value(pend) == 0:
        raise _error("BAD_INPUT", f"la integral no depende de {k}: no se puede despejar")
    valor = simplifica(mx.Div(mx.Sub(mx.ONE, t0), pend))
    # linealidad comprobada en un tercer punto
    t2 = _con(d, mx.num(Fraction(2))).integral_exacta()
    esperado = mx.valor_real(mx.Add(t0, mx.Mul(mx.num(Fraction(2)), pend)), {})
    if abs(float(mx.valor_real(t2, {})) - float(esperado)) > 1e-9:
        raise _no(f"∫f no es lineal en {k}: no sé despejarla")
    trace.regla("densidad.constante", f"{k} = {mx.text(valor)}",
                why=f"de ∫f = 1 despejando {k}")
    dk = _con(d, valor)
    vk = mx.valor_real(valor, {})
    for t in dk.tramos:
        fx = _f_num(t.expr, d.var)
        a = -50.0 if t.a is None else float(t.a)
        b = 50.0 if t.b is None else float(t.b)
        for i in range(1, 40):
            if fx(a + (b - a) * i / 40) < -1e-12:
                raise _error("BAD_INPUT", f"con {k} = {mx.text(valor)} ≈ {vk:.6g} la función "
                                          "toma valores negativos: no es una densidad")
    trace.hipotesis("densidad.no_negativa", f"f ≥ 0 en el soporte con {k} = {mx.text(valor)}",
                    "se cumple")
    return dk


def _comprueba_densidad(d: Densidad, trace: Trace) -> None:
    if d.parametros:
        for valores in instancias_parametros(d.parametros):
            _comprueba_densidad(d.instancia(valores), trace)
        return
    for t in d.tramos:
        if mx.variables(t.expr) - {d.var}:
            raise _error("BAD_INPUT", f"letras sin valor en {mx.text(t.expr)}")
    total = d.integral_numerica()
    if abs(total - 1) > 1e-7:
        raise _error("BAD_INPUT" if d.constante is None else "DISCREPANT",
                     f"∫f = {total:.10g} ≠ 1: no es una densidad"
                     + ("" if d.constante else " (¿falta una constante por determinar?)"))
    trace.verificacion("densidad.integral_uno", f"cuadratura tanh-sinh independiente: ∫f = "
                                                f"{total:.12g}")


# ---------------------------------------------------------------------------
# momentos, F, probabilidades, Chebyshov
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Momentos:
    media: mx.Expr
    m2: mx.Expr
    varianza: mx.Expr


def momentos(d: Densidad, trace: Trace) -> Momentos:
    x = mx.Sym(d.var)
    m1 = d.integral_exacta(x)
    m2 = d.integral_exacta(mx.Pow(x, mx.num(Fraction(2))))
    var = simplifica(mx.Sub(m2, mx.Pow(m1, mx.num(Fraction(2)))))
    trace.regla("va.momentos", f"E[X] = ∫x·f = {mx.text(m1)}; E[X²] = {mx.text(m2)}; "
                               f"Var X = E[X²] − E[X]² = {mx.text(var)}",
                why="definición de esperanza de una variable continua")
    for valores in instancias_parametros(d.parametros):
        di = d.instancia(valores) if valores else d
        n1 = di.integral_numerica(lambda t: t)
        n2 = di.integral_numerica(lambda t: t * t)
        for nombre, ex, nu in (("E[X]", m1, n1), ("E[X²]", m2, n2)):
            v = mx.valor_real(_sustituye(ex, valores), {})
            if v is None or abs(v - nu) > 1e-7 * max(1, abs(nu)):
                raise _error("DISCREPANT", f"{nombre} exacta {v} frente a cuadratura {nu}"
                             + (f" con {valores}" if valores else ""))
        trace.verificacion("va.momentos_cuadratura", f"E[X] ≈ {n1:.10g} y E[X²] ≈ {n2:.10g} "
                                                     "por cuadratura (coinciden)"
                           + (f" con {valores}" if valores else ""))
    return Momentos(m1, m2, var)


def F_por_tramos(d: Densidad, trace: Trace) -> list[tuple[Fraction | None, Fraction | None, mx.Expr]]:
    """``F(x)`` en cada tramo: ``F(aᵢ) + ∫_{aᵢ}^x f``."""
    piezas = []
    acumulado: mx.Expr = mx.ZERO
    a0 = d.tramos[0].a
    if a0 is not None:
        piezas.append((None, a0, mx.ZERO))
    t_var = "t" if d.var != "t" else "u"
    for t in d.tramos:
        g = mx.substitute(t.expr, d.var, mx.Sym(t_var))
        dentro = integra(g, t_var, _txt_ext(t.a, -1), d.var)
        Fi = simplifica(mx.Add(acumulado, dentro))
        piezas.append((t.a, t.b, Fi))
        if t.b is not None:
            acumulado = simplifica(mx.Add(acumulado, integra(t.expr, d.var, _txt_ext(t.a, -1),
                                                             str(t.b))))
    if d.tramos[-1].b is not None:
        piezas.append((d.tramos[-1].b, None, mx.ONE))
    trace.regla("va.F", "; ".join(f"F({d.var}) = {mx.text(F)} en "
                                  f"[{'−∞' if a is None else a}, {'+∞' if b is None else b}]"
                                  for a, b, F in piezas),
                why="F(x) = ∫_{−∞}^x f; en cada tramo, lo acumulado más la integral desde su "
                    "comienzo")
    for a, b, F in piezas:
        if a is not None and b is not None:
            xm = (float(a) + float(b)) / 2
            exacto = mx.valor_real(F, {d.var: xm})
            num = F_num(d, xm)
            if exacto is None or abs(exacto - num) > 1e-7:
                raise _error("DISCREPANT", f"F({xm}) exacta {exacto} frente a cuadratura {num}")
    trace.verificacion("va.F_cuadratura", "F en el punto medio de cada tramo frente a la "
                                          "cuadratura de f (coinciden)")
    return piezas


def F_num(d: Densidad, x: float) -> float:
    """F(x) por cuadratura tramo a tramo (los picos de f entre tramos no la estropean)."""
    total = 0.0
    for t in d.tramos:
        a = None if t.a is None else float(t.a)
        b = x if t.b is None else min(float(t.b), x)
        if a is not None and b <= a:
            continue
        total += _num_integral(_f_num(t.expr, d.var), a, b)
    return total


def probabilidad(d: Densidad, I: probabilidad_intervalos.Intervalo, trace: Trace) -> tuple[mx.Expr | None, float]:
    total: mx.Expr = mx.ZERO
    num = 0.0
    exacta = True
    for t in d.tramos:
        lo = t.a if I.lo is None else (I.lo if t.a is None else max(t.a, I.lo))
        hi = t.b if I.hi is None else (I.hi if t.b is None else min(t.b, I.hi))
        if lo is not None and hi is not None and hi <= lo:
            continue
        try:
            total = mx.Add(total, integra(t.expr, d.var, _txt_ext(lo, -1), _txt_ext(hi, 1)))
        except UnsupportedError:
            exacta = False
        num += _num_integral(_f_num(t.expr, d.var), None if lo is None else float(lo),
                             None if hi is None else float(hi))
    valor = simplifica(total) if exacta else None
    if valor is not None:
        v = mx.valor_real(valor, {})
        if v is None or abs(v - num) > 1e-8:
            raise _error("DISCREPANT", f"P exacta {v} frente a cuadratura {num}")
        trace.verificacion("va.prob_cuadratura", f"cuadratura: {num:.12g} (coincide)")
    return valor, num


def chebyshov(d: Densidad, m: Momentos, k: Fraction, trace: Trace) -> dict:
    mu = float(mx.valor_real(m.media, {}))
    sigma = math.sqrt(float(mx.valor_real(m.varianza, {})))
    lo, hi = mu - float(k) * sigma, mu + float(k) * sigma
    fuera = 1 - _num_integral(d.f, lo, hi) if sigma > 0 else 0.0
    cota = float(1 / (k * k))
    trace.regla("va.chebyshov", f"P(|X − μ| ≥ {k}σ) ≤ 1/{k}² = {1 / (k * k)}; exacta ≈ {fuera:.6g}",
                why="Chebyshov solo usa media y varianza: vale para cualquier ley, por eso "
                    "suele quedar lejos del valor exacto")
    if fuera > cota + 1e-9:
        raise _error("DISCREPANT", "la probabilidad exacta supera la cota de Chebyshov")
    trace.verificacion("va.chebyshov_cota", "la probabilidad exacta respeta la cota")
    return {"cota": 1 / (k * k), "exacta": fuera, "intervalo": (lo, hi)}


# ---------------------------------------------------------------------------
# simulación de X por su F numérica (contraste de transformaciones y sumas)
# ---------------------------------------------------------------------------


def muestreador(d: Densidad, puntos: int = 4000):
    """Inversión numérica de F sobre una malla (independiente de los resultados que
    se comprueban: solo usa f)."""
    a, b = d.soporte()
    if not math.isfinite(a) or not math.isfinite(b):
        # recorta a una cola despreciable
        lo = a if math.isfinite(a) else -1.0
        hi = b if math.isfinite(b) else 1.0
        while not math.isfinite(a) and _num_integral(d.f, None, lo) > 1e-10:
            lo *= 2
        while not math.isfinite(b) and _num_integral(d.f, hi, None) > 1e-10:
            hi *= 2
        a, b = lo, hi
    xs = [a + (b - a) * i / puntos for i in range(puntos + 1)]
    Fs = [0.0]
    for x0, x1 in zip(xs, xs[1:]):
        Fs.append(Fs[-1] + probabilidad_especiales.tanh_sinh(d.f, x0, x1, nivel=4))
    tot = Fs[-1]
    Fs = [v / tot for v in Fs]

    def muestra(g) -> float:
        u = g.uniforme()
        lo, hi = 0, puntos
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if Fs[mid] <= u:
                lo = mid
            else:
                hi = mid
        dF = Fs[hi] - Fs[lo]
        frac = (u - Fs[lo]) / dF if dF > 0 else 0.5
        return xs[lo] + frac * (xs[hi] - xs[lo])
    return muestra


# ---------------------------------------------------------------------------
# Y = g(X): inversión simbólica por tramos monótonos
# ---------------------------------------------------------------------------


def invierte(g: mx.Expr, var: str, y: str = "y") -> list[mx.Expr]:
    """Las ramas ``h(y)`` con ``g(h(y)) = y`` pelando ``g``. Lanza si no sabe."""
    objetivo: list[mx.Expr] = [mx.Sym(y)]
    expr = g
    for _ in range(40):
        if expr == mx.Sym(var):
            return objetivo
        dep_l = lambda e: mx.depends(e, var)  # noqa: E731
        if isinstance(expr, mx.Neg):
            objetivo = [mx.Neg(o) for o in objetivo]
            expr = expr.arg
        elif isinstance(expr, mx.Add):
            if dep_l(expr.left) and not dep_l(expr.right):
                objetivo = [mx.Sub(o, expr.right) for o in objetivo]
                expr = expr.left
            elif dep_l(expr.right) and not dep_l(expr.left):
                objetivo = [mx.Sub(o, expr.left) for o in objetivo]
                expr = expr.right
            else:
                break
        elif isinstance(expr, mx.Sub):
            if dep_l(expr.left) and not dep_l(expr.right):
                objetivo = [mx.Add(o, expr.right) for o in objetivo]
                expr = expr.left
            elif dep_l(expr.right) and not dep_l(expr.left):
                objetivo = [mx.Sub(expr.left, o) for o in objetivo]
                expr = expr.right
            else:
                break
        elif isinstance(expr, mx.Mul):
            if dep_l(expr.left) and not dep_l(expr.right):
                objetivo = [mx.Div(o, expr.right) for o in objetivo]
                expr = expr.left
            elif dep_l(expr.right) and not dep_l(expr.left):
                objetivo = [mx.Div(o, expr.left) for o in objetivo]
                expr = expr.right
            else:
                break
        elif isinstance(expr, mx.Div):
            if dep_l(expr.left) and not dep_l(expr.right):
                objetivo = [mx.Mul(o, expr.right) for o in objetivo]
                expr = expr.left
            elif dep_l(expr.right) and not dep_l(expr.left):
                objetivo = [mx.Div(expr.left, o) for o in objetivo]
                expr = expr.right
            else:
                break
        elif isinstance(expr, mx.Pow) and not mx.depends(expr.exponent, var):
            n = mx.exact_value(expr.exponent)
            if expr.base == mx.E:
                break
            if n is None or n == 0:
                break
            n = Fraction(n)
            inv = mx.num(1 / n)
            nuevas = []
            for o in objetivo:
                if n.denominator == 1 and n > 1:
                    r = mx.Root(int(n), o)       # raíz real (impar: también de negativos)
                elif n == -1:
                    r = mx.Div(mx.ONE, o)
                else:
                    r = mx.Pow(o, inv)
                nuevas.append(r)
                if n.numerator % 2 == 0:
                    nuevas.append(mx.Neg(r))
            objetivo = nuevas
            expr = expr.base
        elif isinstance(expr, mx.Pow) and expr.base == mx.E:
            objetivo = [mx.Call("ln", (o,)) for o in objetivo]
            expr = expr.exponent
        elif isinstance(expr, mx.Root):
            objetivo = [mx.Pow(o, mx.num(Fraction(expr.degree))) for o in objetivo]
            expr = expr.radicand
        elif isinstance(expr, mx.Call) and len(expr.args) == 1:
            inversa = {"exp": "ln", "ln": "exp", "sqrt": None}.get(expr.name)
            if expr.name == "sqrt":
                objetivo = [mx.Pow(o, mx.num(Fraction(2))) for o in objetivo]
            elif inversa:
                objetivo = [mx.Call(inversa, (o,)) for o in objetivo]
            else:
                break
            expr = expr.args[0]
        else:
            break
    raise _no(f"no sé invertir y = {mx.text(g)} en forma cerrada")
