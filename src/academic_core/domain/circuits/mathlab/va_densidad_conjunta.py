# SPDX-License-Identifier: MIT
"""Un vector (X, Y) con la densidad que se escriba, sobre un triángulo, un rectángulo, un círculo o unos límites propios.

La densidad puede venir sin normalizar («x+y», «c*(x+y)»): se halla la constante. Todas las integrales son dobles y exactas
(``multiple_iterada_coordenadas.iterada``, que contrasta cada una con su cuadratura).
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas as MI
from academic_core.domain.circuits.mathlab import probabilidad_base as P
from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.va_continua_base import _error
from academic_core.errors import UnsupportedError, ValidationError

X, Y = mx.Sym("x"), mx.Sym("y")
_REJILLA = 24


def _positivo(v: object, nombre: str):
    q = P.fraccion(v, nombre)
    if q <= 0:
        raise _error("BAD_INPUT", f"{nombre} tiene que ser mayor que 0")
    return q


def _region(e: dict) -> tuple[str, list[list[str]]]:
    """El nombre de la región y sus límites, primero los de y (que pueden depender de x)."""
    if e.get("limites"):
        limites = [[str(w) for w in fila] for fila in e["limites"]]
        if len(limites) != 2 or {f[0] for f in limites} != {"x", "y"} or any(len(f) != 3 for f in limites):
            raise _error("BAD_INPUT", "los límites son dos filas, de dentro hacia fuera: [variable, desde, hasta], con x e y")
        return "límites dados", limites
    region = str(e.get("region", "triangulo")).lower()
    if "triang" in region:
        a = _positivo(e.get("a", 1), "a")
        return f"triángulo x ≥ 0, y ≥ 0, x + y ≤ {a}", [["y", "0", f"{a}-x"], ["x", "0", str(a)]]
    if "rect" in region or "cuadr" in region:
        x0, x1, y0, y1 = (P.fraccion(e.get(k, v), k) for k, v in (("x0", 0), ("x1", 1), ("y0", 0), ("y1", 1)))
        if x0 >= x1 or y0 >= y1:
            raise _error("BAD_INPUT", "en el rectángulo, x0 < x1 e y0 < y1")
        return f"rectángulo {x0} ≤ x ≤ {x1}, {y0} ≤ y ≤ {y1}", [["y", str(y0), str(y1)], ["x", str(x0), str(x1)]]
    if "circ" in region or "disco" in region:
        r = _positivo(e.get("R", e.get("r", 1)), "R")
        return f"círculo x² + y² ≤ {r * r}", [["y", f"-sqrt({r * r}-x^2)", f"sqrt({r * r}-x^2)"], ["x", f"-{r}", str(r)]]
    raise _error("BAD_INPUT", f"región «{region}»: se admiten triángulo, rectángulo y círculo, o los límites")


def _densidad(texto: str) -> mx.Expr:
    """La densidad sin su constante por determinar, si la lleva."""
    f = mx.parse(texto)
    for letra in sorted(mx.variables(f) - {"x", "y"}):
        if letra not in ("c", "k", "K", "C", "A"):
            raise _error("BAD_INPUT", f"la densidad es una función de x e y; «{letra}» sobra")
        sin = mx.substitute(f, letra, mx.ONE)
        # solo si multiplica: f(2c) = 2·f(c)
        doble = mx.substitute(f, letra, mx.num(2))
        for x, y in ((0.31, 0.17), (0.12, 0.44), (0.71, 0.23)):
            u, v = (mx.valor_real(g, {"x": x, "y": y, **{w: 1.0 for w in mx.variables(g) - {"x", "y"}}}) for g in (sin, doble))
            if u is None or v is None or abs(v - 2 * u) > 1e-9 * max(1.0, abs(u)):
                raise _error("BAD_INPUT", f"la constante {letra} tiene que multiplicar a toda la densidad")
        f = sin
    return f


def _no_negativa(f: mx.Expr, limites: list[list[str]]) -> None:
    """Rechaza una densidad que baja de 0 en algún punto de una rejilla de la región."""
    (dentro, d0, d1), (fuera, f0, f1) = limites

    def en(texto: str, env: dict) -> float:
        texto = str(texto).replace("+oo", "oo")
        if texto in ("oo", "inf", "∞", "-oo", "-inf", "-∞"):
            return -20.0 if texto.startswith("-") else 20.0
        v = mx.valor_real(mx.parse(texto), env)
        return 0.0 if v is None else float(v)
    a, b = en(f0, {}), en(f1, {})
    for i in range(1, _REJILLA):
        u = a + (b - a) * i / _REJILLA
        lo, hi = en(d0, {fuera: u}), en(d1, {fuera: u})
        if hi < lo:
            raise _error("BAD_INPUT", f"los límites de {dentro} están al revés en {fuera} = {u:.4g}")
        for j in range(1, _REJILLA):
            w = lo + (hi - lo) * j / _REJILLA
            v = mx.valor_real(f, {fuera: u, dentro: w})
            if v is not None and v < -1e-12:
                p = {fuera: u, dentro: w}
                raise _error("BAD_INPUT", f"no es una densidad: es negativa en (x, y) = ({p['x']:.4g}, {p['y']:.4g})")


def _marginal(f: mx.Expr, var: str, desde: str, hasta: str) -> mx.Expr | None:
    """∫ f d var, si sale con primitiva; si no, el resultado se da sin ella."""
    try:
        r = C.calcular(C.Peticion("integrar", {"expr": mx.text(f), "var": var, "desde": desde, "hasta": hasta}))
    except (UnsupportedError, ValidationError, ArithmeticError):
        return None
    if isinstance(r.exacto_expr, mx.Expr):
        return _limpio(r.exacto_expr)
    try:
        return _limpio(mx.parse(str(r.exacto)))
    except (UnsupportedError, ValidationError):
        return None


def _es_marginal(m: mx.Expr | None, var: str, desde: str, hasta: str) -> bool:
    """La marginal integra 1: un segundo camino para no publicar una mal hallada."""
    if m is None:
        return False
    try:
        r = MI.iterada(m, [[var, desde, hasta]])
    except (UnsupportedError, ValidationError, ArithmeticError):
        return False
    return abs(r.numerico - 1) < 1e-9


def _numericos(r: dict) -> dict[str, float]:
    m, x, y, xx, yy, xy = (r[k].numerico for k in ("1", "x", "y", "x²", "y²", "x·y"))
    ex, ey = x / m, y / m
    vx, vy, cov = xx / m - ex * ex, yy / m - ey * ey, xy / m - ex * ey
    cov = 0.0 if abs(cov) < 1e-12 * math.sqrt(vx * vy) else cov
    return {"constante": 1 / m, "E[X]": ex, "E[Y]": ey, "Var X": vx, "Var Y": vy, "Cov(X, Y)": cov, "ρ": cov / math.sqrt(vx * vy)}


def _inversa(m: mx.Expr) -> mx.Expr:
    """1/m sin fracciones dentro del denominador: 1/(½·π) es 2/π."""
    if isinstance(m, mx.Mul) and isinstance(m.left, mx.Num) and m.left.value:
        q = 1 / m.left.value
        resto = m.right if q.denominator == 1 else mx.Mul(mx.num(q.denominator), m.right)
        return mx.Div(mx.num(q.numerator), resto)
    return _limpio(mx.Div(mx.ONE, m))


def _exactos(r: dict) -> dict[str, mx.Expr]:
    m, x, y, xx, yy, xy = (r[k].exacto for k in ("1", "x", "y", "x²", "y²", "x·y"))

    def entre(a: mx.Expr) -> mx.Expr:
        return _limpio(mx.Div(a, m))

    def menos(a: mx.Expr, b: mx.Expr, c: mx.Expr) -> mx.Expr:
        return _limpio(mx.Sub(a, mx.Mul(b, c)))
    ex, ey = entre(x), entre(y)
    vx, vy, cov = menos(entre(xx), ex, ex), menos(entre(yy), ey, ey), menos(entre(xy), ex, ey)
    return {"constante": _inversa(m), "E[X]": ex, "E[Y]": ey, "Var X": vx, "Var Y": vy, "Cov(X, Y)": cov, "ρ": _limpio(mx.Div(cov, mx.Root(2, _limpio(mx.Mul(vx, vy)))))}


def _dicho(v: mx.Expr | float) -> str:
    return f"{v:.10g}" if isinstance(v, float) else mx.text(v)


def _curva(fila: list[str]) -> bool:
    """Los límites de la variable de dentro dependen de la otra."""
    return any(mx.variables(mx.parse(t.replace("oo", "0").replace("∞", "0"))) for t in fila[1:])


def densidad_conjunta(e: dict, trace: Trace | None = None) -> dict:
    """Constante, medias, varianzas, covarianza, correlación, marginales e independencia de una densidad f(x, y)."""
    trace = trace if trace is not None else Trace()
    nombre, limites = _region(e)
    f = _densidad(str(e["densidad"]))
    _no_negativa(f, limites)

    dos = mx.num(2)
    sobre, jacobiano = limites, lambda g: g
    if nombre.startswith("círculo"):                       # en polares sale antes y exacta más veces
        radio, angulo = mx.Sym("r"), mx.Sym("t")
        sobre = [["t", "0", "2*pi"], ["r", "0", limites[1][2]]]

        def jacobiano(g: mx.Expr) -> mx.Expr:
            g = mx.substitute(mx.substitute(g, "x", mx.Mul(radio, mx.Call("cos", (angulo,)))), "y", mx.Mul(radio, mx.Call("sin", (angulo,))))
            return mx.Mul(g, radio)
    integrales = {de: MI.iterada(_limpio(jacobiano(mx.Mul(g, f))), sobre) for de, g in (("1", mx.ONE), ("x", X), ("y", Y), ("x²", mx.Pow(X, dos)), ("y²", mx.Pow(Y, dos)), ("x·y", mx.Mul(X, Y)))}
    if not integrales["1"].numerico > 0:
        raise _error("BAD_INPUT", "la densidad integra 0 en esa región: no se puede normalizar")
    momentos = _numericos(integrales)
    if all(r.exacto is not None for r in integrales.values()):
        try:
            exactos = _exactos(integrales)
        except (UnsupportedError, ValidationError):            # expresiones que no caben: se queda en decimales
            exactos = None
        if exactos and all(abs((mx.valor_real(v, {}) or 0.0) - momentos[k]) <= 1e-9 * max(1.0, abs(momentos[k])) for k, v in exactos.items()):
            momentos = exactos
    if abs(momentos["ρ"] if isinstance(momentos["ρ"], float) else mx.valor_real(momentos["ρ"], {}) or 0.0) > 1 + 1e-9:
        raise _error("DISCREPANT", "la correlación sale mayor que 1")
    m = {k: _dicho(v) for k, v in momentos.items()}
    trace.metodo("conjunta.constante", "La integral de la densidad en toda la región tiene que ser 1", after=f"c·∬ {mx.text(f)} dx dy = 1, así que c = {m['constante']}", why=f"la región es {nombre}")
    trace.regla("conjunta.medias", "Las medias: E[g] = c·∬ g·f dx dy", after=f"E[X] = {m['E[X]']}; E[Y] = {m['E[Y]']}")
    trace.regla("conjunta.varianzas", "Var = E[·²] − E[·]²", after=f"Var X = {m['Var X']}; Var Y = {m['Var Y']}")
    trace.regla("conjunta.covarianza", "Cov(X, Y) = E[XY] − E[X]·E[Y]; ρ = Cov/√(Var X·Var Y)", after=f"Cov = {m['Cov(X, Y)']}; ρ = {m['ρ']}")
    out: dict = {"región": nombre, **momentos}
    if isinstance(momentos["constante"], float):
        return out | ({"independientes": False} if _curva(limites[0]) else {})

    cte = momentos["constante"]
    (dentro, d0, d1), (fuera, f0, f1) = limites
    densidad = _limpio(mx.Mul(cte, f))
    de_fuera = _marginal(densidad, dentro, d0, d1)
    if _es_marginal(de_fuera, fuera, f0, f1):
        out[f"f_{fuera.upper()}({fuera})"] = de_fuera
        trace.regla("conjunta.marginal", f"La marginal de {fuera.upper()}: se integra en {dentro}", after=f"f_{fuera.upper()}({fuera}) = {mx.text(de_fuera)}")
    if _curva(limites[0]):
        out["independientes"] = False
        trace.regla("conjunta.independencia", "No son independientes", why=f"el recorrido de {dentro} depende de {fuera}: saber {fuera} dice algo de {dentro}")
        return out
    de_dentro = _marginal(densidad, fuera, f0, f1)
    if _es_marginal(de_dentro, dentro, d0, d1):
        out[f"f_{dentro.upper()}({dentro})"] = de_dentro
        trace.regla("conjunta.marginal", f"La marginal de {dentro.upper()}: se integra en {fuera}", after=f"f_{dentro.upper()}({dentro}) = {mx.text(de_dentro)}")
        if f"f_{fuera.upper()}({fuera})" in out:
            distinta = _limpio(mx.Sub(densidad, mx.Mul(de_fuera, de_dentro)))
            puntos = [mx.valor_real(distinta, {"x": x, "y": y}) for x, y in ((0.137, 0.291), (0.613, 0.177), (0.419, 0.823), (0.881, 0.547))]
            iguales = all(p is not None and abs(p) < 1e-10 for p in puntos)
            out["independientes"] = iguales
            trace.regla("conjunta.independencia", "Son independientes" if iguales else "No son independientes", why="la densidad conjunta " + ("es" if iguales else "no es") + " el producto de las dos marginales")
    return out


__all__ = ["densidad_conjunta"]
