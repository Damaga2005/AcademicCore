# SPDX-License-Identifier: MIT
"""Estadística de dos variables: las dos rectas de regresión, estimar un valor y otros ajustes.

Tres puntos de partida (``desde``):

* ``datos``: parejas (x, y), con frecuencias si las hay;
* ``resumen``: medias, desviaciones (o varianzas) y correlación (o covarianza), sin los datos;
* ``rectas``: la de Y sobre X y la de X sobre Y; se cortan en (x̄, ȳ) y el producto de sus pendientes es r².

Las cuentas van en fracciones. Las varianzas y la covarianza son las de dividir entre n, que es lo que se usa en
bachillerato; las rectas salen iguales dividiendo entre n − 1.

``modelo``: ``recta``, ``parabola``, ``exponencial`` (y = a·e^(bx)), ``potencial`` (y = a·x^b) y ``logaritmica``
(y = a + b·ln x). Los tres últimos se ajustan como se hace a mano: tomando logaritmos y pasando una recta. Eso no es
lo mismo que minimizar los errores de y, y se dice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab.probabilidad_base import _error, fraccion
from academic_core.domain.circuits.mathlab.trace import Trace

CERO = Fraction(0)
MODELOS = {"recta": "recta", "parabola": "parábola", "exponencial": "exponencial", "potencial": "potencial", "logaritmica": "logarítmica"}


@dataclass(frozen=True)
class Resumen:
    """Lo que hace falta para las rectas; las desviaciones entran al cuadrado."""

    mx: Fraction
    my: Fraction
    vx: Fraction
    vy: Fraction
    cov: Fraction | None                       # None: solo se sabe r y las desviaciones no son racionales
    r: float
    n: int = 0


@dataclass
class DosVariables:
    exacto: dict = field(default_factory=dict)
    curva: object = None                       # x → y, para dibujar
    otra: object = None                        # la de X sobre Y, vista como y(x)
    puntos: tuple = ()
    centro: tuple | None = None
    aproximado: float | None = None
    como: str = ""


def _n(v) -> str:
    """En decimal si cabe exacto (0,6), una fracción pequeña tal cual (2/3) y si no en decimal con «≈»."""
    if isinstance(v, Fraction):
        dec = f"{float(v):.6g}"
        if v.denominator == 1 and abs(v) < 10 ** 9:
            return str(v).replace("-", "−")
        if Fraction(dec) == v:
            return dec.replace("-", "−")
        return str(v).replace("-", "−") if v.denominator <= 20 and abs(v.numerator) < 1000 else f"≈ {dec}".replace("-", "−") if "e" not in dec else f"≈ {dec}"
    return f"{v:.6g}"


def _es(v) -> str:
    """«= 0,6» o «≈ 0,333333»."""
    dicho = _n(v)
    return dicho if dicho.startswith("≈") else f"= {dicho}"


def _entre(a, b) -> str:
    """«a/b» con los paréntesis que hagan falta, sin «≈» dentro de la cuenta."""
    uno, otro = _suelto(a), _suelto(b)
    return f"{f'({uno})' if '/' in uno else uno}/{f'({otro})' if '/' in otro or b < 0 else otro}"


def _igual(cuenta: str, v) -> str:
    """«26/6 = 13/3», y «13/3» a secas si la cuenta ya es el resultado."""
    fin = _n(v)
    return cuenta if fin == cuenta else f"{cuenta} {fin}" if fin.startswith("≈") else f"{cuenta} = {fin}"


def _suelto(v) -> str:
    return _n(v).removeprefix("≈ ")


def _recta(a, b, x: str = "x", y: str = "y") -> str:
    """«y = 11/5 + 3/5·x», sin sumandos nulos."""
    if not b:
        return f"{y} = {_suelto(a)}"
    por = "" if abs(b) == 1 else f"{_suelto(abs(b))}·"
    if not a:
        return f"{y} = {'−' if b < 0 else ''}{por}{x}"
    return f"{y} = {_suelto(a)} {'−' if b < 0 else '+'} {por}{x}".replace("= -", "= −")


def _raiz(v: Fraction):
    """√v exacta si es racional."""
    a, b = math.isqrt(v.numerator), math.isqrt(v.denominator)
    return Fraction(a, b) if a * a == v.numerator and b * b == v.denominator else math.sqrt(v)


def _pesos(e: dict, n: int) -> list[Fraction]:
    f = [fraccion(v, "una frecuencia") for v in e.get("frecuencias") or [1] * n]
    if len(f) != n or any(v < 0 for v in f) or sum(f) <= 0:
        raise _error("BAD_INPUT", "hace falta una frecuencia, positiva, para cada pareja")
    return f


def _de_datos(e: dict, trace: Trace, rectas: bool = True) -> tuple[Resumen, list, list, list]:
    X, Y = [fraccion(v, "un dato") for v in e["x"]], [fraccion(v, "un dato") for v in e["y"]]
    if len(X) != len(Y):
        raise _error("BAD_INPUT", f"hay {len(X)} valores de x y {len(Y)} de y: tienen que ir por parejas")
    if len(X) < 2:
        raise _error("BAD_INPUT", "hacen falta al menos dos parejas (x, y)")
    f = _pesos(e, len(X))
    N = sum(f)
    sx, sy, sxx, syy, sxy = (sum((w * u for w, u in zip(f, us, strict=True)), CERO) for us in (
        X, Y, [x * x for x in X], [y * y for y in Y], [x * y for x, y in zip(X, Y, strict=True)]))
    mx, my = sx / N, sy / N
    vx, vy, cov = sxx / N - mx * mx, syy / N - my * my, sxy / N - mx * my
    r = float(cov) / math.sqrt(vx * vy) if vx and vy else 0.0
    s = Resumen(mx, my, vx, vy, cov, r, int(N) if N.denominator == 1 else 0)
    if not rectas:                                           # para una curva hacen falta otras sumas
        return s, X, Y, f
    trace.regla("dos_variables.sumas", f"n {_es(N)}, Σx {_es(sx)}, Σy {_es(sy)}, Σx² {_es(sxx)}, Σy² {_es(syy)}, Σxy {_es(sxy)}",
                why="con estas seis sumas sale todo lo demás" + (" (cada pareja cuenta tantas veces como dice su frecuencia)" if e.get("frecuencias") else ""))
    trace.regla("dos_variables.medias", f"x̄ = Σx/n = {_igual(_entre(sx, N), mx)}; ȳ = Σy/n = {_igual(_entre(sy, N), my)}")
    trace.regla("dos_variables.varianzas", f"σx² = Σx²/n − x̄² {_es(vx)}; σy² = Σy²/n − ȳ² {_es(vy)}; σxy = Σxy/n − x̄·ȳ {_es(cov)}")
    return s, X, Y, f


def _de_resumen(e: dict, trace: Trace) -> Resumen:
    mx, my = fraccion(e["media_x"], "x̄"), fraccion(e["media_y"], "ȳ")

    def varianza(eje: str) -> Fraction:
        if e.get(f"varianza_{eje}") is not None:
            v = fraccion(e[f"varianza_{eje}"], f"la varianza de {eje}")
        elif e.get(f"desviacion_{eje}") is not None:
            v = fraccion(e[f"desviacion_{eje}"], f"la desviación de {eje}")
            if v < 0:
                raise _error("BAD_INPUT", "una desviación típica no puede ser negativa")
            v = v * v
        else:
            raise _error("BAD_INPUT", f"falta la desviación típica (o la varianza) de {eje.upper()}")
        if v <= 0:
            raise _error("BAD_INPUT", f"la desviación de {eje.upper()} tiene que ser mayor que 0")
        return v
    vx, vy = varianza("x"), varianza("y")
    sx, sy = _raiz(vx), _raiz(vy)
    if e.get("covarianza") is not None:
        cov = fraccion(e["covarianza"], "la covarianza")
        r = float(cov) / math.sqrt(vx * vy)
        trace.regla("dos_variables.r", f"r = σxy/(σx·σy) = {_suelto(cov)}/({_suelto(sx)}·{_suelto(sy)}) = {r:.6g}")
    elif e.get("r") is not None:
        exacta = fraccion(e["r"], "r")
        r = float(exacta)
        cov = exacta * sx * sy if isinstance(sx, Fraction) and isinstance(sy, Fraction) else None
        if abs(exacta) <= 1:
            trace.regla("dos_variables.covarianza", f"σxy = r·σx·σy {_es(exacta)}·{_n(sx)}·{_n(sy)} {_es(cov if cov is not None else r * float(sx) * float(sy))}")
    else:
        raise _error("BAD_INPUT", "falta el coeficiente de correlación o la covarianza")
    if abs(r) > 1 + 1e-12:
        raise _error("BAD_INPUT", f"sale r = {r:.6g}, y el coeficiente de correlación va de −1 a 1: revisa los datos")
    return Resumen(mx, my, vx, vy, cov, r, int(e.get("n") or 0))


def _coeficientes(s: Resumen, trace: Trace, cual: str) -> tuple:
    """(a, b) de la recta pedida, con el paso escrito."""
    (de, a_, v, m1, m2, d1, d2) = ("Y sobre X", "a", s.vx, s.my, s.mx, "ȳ", "x̄") if cual == "yx" else ("X sobre Y", "a′", s.vy, s.mx, s.my, "x̄", "ȳ")
    if not v:
        raise _error("BAD_INPUT", f"todos los valores de {'x' if cual == 'yx' else 'y'} son iguales: la recta de {de} no está determinada")
    cov = s.cov if s.cov is not None else s.r * math.sqrt(s.vx) * math.sqrt(s.vy)
    b = cov / v if s.cov is not None else float(cov) / float(v)
    a = m1 - b * m2 if s.cov is not None else float(m1) - b * float(m2)
    quien = "σx²" if cual == "yx" else "σy²"
    trace.regla(f"dos_variables.recta_{cual}", f"recta de {de}: pendiente σxy/{quien} = {_igual(_entre(cov, v), b)}; pasa por (x̄, ȳ): {a_} = {d1} − {_suelto(b) if b >= 0 else f'({_suelto(b)})'}·{d2} {_es(a)}",
                why="mínimos cuadrados: la que hace mínima la suma de los cuadrados de los errores en vertical" if cual == "yx" else
                    "para estimar x a partir de y los errores se miden en horizontal: es otra recta, no la de antes despejada")
    return a, b


def _de_rectas(e: dict, trace: Trace) -> tuple[Resumen | None, tuple, tuple, DosVariables]:
    """``yx``: [a, b] de y = a + b·x; ``xy``: [c, d] de x = c + d·y."""
    (a, b), (c, d) = ([fraccion(v, "un coeficiente") for v in e[k]] for k in ("yx", "xy"))
    r2 = b * d
    if not 0 <= r2 <= 1 or (b == 0) != (d == 0):
        cambio = b and d and 0 <= 1 / (b * d) <= 1
        raise _error("BAD_INPUT", f"el producto de las pendientes, {_n(b)}·{_n(d)} {_es(r2)}, tendría que ser r², entre 0 y 1"
                     + (": con las dos rectas cambiadas de papel sí sale" if cambio else ": esas dos no pueden ser las rectas de regresión de unos mismos datos"))
    if r2 == 1:
        raise _error("BAD_INPUT", "las dos rectas son la misma (r² = 1): los datos están en una recta y las medias no se pueden saber")
    mx = (c + d * a) / (1 - r2)
    my = a + b * mx
    trace.regla("dos_variables.corte", f"las dos rectas se cortan en (x̄, ȳ): {_recta(a, b)} y {_recta(c, d, 'y', 'x')} dan x̄ {_es(mx)}, ȳ {_es(my)}",
                why="las dos rectas de regresión pasan siempre por el punto de las medias")
    raiz = _raiz(r2)
    r = -raiz if b < 0 else raiz
    trace.regla("dos_variables.r_de_pendientes", f"r² = producto de las pendientes = {_igual(f"{_suelto(b)}·{_suelto(d)}", r2)}; r = {'−' if b < 0 else ''}√({_suelto(r2)}) = {_suelto(r)}",
                why="σxy/σx² por σxy/σy² es r²; r tiene el signo de las pendientes")
    if c + d * my != mx:
        raise _error("DISCREPANT", "el punto de corte no está en la segunda recta")
    trace.verificacion("dos_variables.corte_comprobado", "el punto (x̄, ȳ) cumple las dos ecuaciones")
    out = DosVariables(centro=(float(mx), float(my)), aproximado=float(r), como="el punto de corte cumple las dos ecuaciones")
    out.exacto = {"x̄": _n(mx), "ȳ": _n(my), "r": _n(r), "r²": _n(r2)}
    if e.get("varianza_x") is not None or e.get("varianza_y") is not None:
        vx = fraccion(e["varianza_x"], "σx²") if e.get("varianza_x") is not None else fraccion(e["varianza_y"], "σy²") * d / b
        out.exacto |= {"σx²": _n(vx), "σy²": _n(vx * b / d), "Covarianza": _n(b * vx)}
        trace.regla("dos_variables.varianza_que_falta", f"σxy = pendiente·σx² {_es(b * vx)}; σy² = σxy/{_n(d)} {_es(vx * b / d)}")
    return None, (a, b), (c, d), out


def _estima(e: dict, trace: Trace, out: DosVariables, yx, xy) -> None:
    for quien, recta, otra in (("x", yx, "y"), ("y", xy, "x")):
        if e.get(f"en_{quien}") is None:
            continue
        v = fraccion(e[f"en_{quien}"], quien)
        a, b = recta()
        w = a + b * v if isinstance(b, Fraction) else a + b * float(v)
        nombre = "Y sobre X" if quien == "x" else "X sobre Y"
        trace.regla("dos_variables.estima", f"con {quien} {_es(v)}, la recta de {nombre} da {otra} = {_suelto(a)} {'−' if b < 0 else '+'} {_suelto(abs(b))}·{_suelto(v)} = {_suelto(w)}")
        out.exacto = {f"{otra} para {quien} {_es(v)}": _n(w)} | out.exacto
        out.aproximado = float(w)


def _fuera(e: dict, X: list, Y: list, trace: Trace) -> str:
    for quien, datos in (("x", X), ("y", Y)):
        if datos and e.get(f"en_{quien}") is not None and not min(datos) <= (v := fraccion(e[f"en_{quien}"])) <= max(datos):
            trace.hipotesis("dos_variables.extrapola", f"{quien} {_es(v)} está fuera de los datos ({_n(min(datos))} a {_n(max(datos))}): la estimación supone que la tendencia sigue igual", "se asume")
            return f"{quien} {_es(v)} queda fuera de los datos: es una extrapolación, y se fía de que la tendencia siga"
    return ""


def _resuelve(m: list, v: list) -> list:
    """Gauss con fracciones para las ecuaciones normales."""
    n = len(v)
    f = [[*fila, w] for fila, w in zip(m, v, strict=True)]
    for i in range(n):
        p = next((k for k in range(i, n) if f[k][i]), None)
        if p is None:
            raise _error("BAD_INPUT", "con esos valores de x no hay una sola curva: hacen falta al menos tres x distintas")
        f[i], f[p] = f[p], f[i]
        f[i] = [w / f[i][i] for w in f[i]]
        for k in range(n):
            if k != i and f[k][i]:
                f[k] = [u - f[k][i] * w for u, w in zip(f[k], f[i], strict=True)]
    return [fila[-1] for fila in f]


def _parabola(X, Y, f, trace: Trace) -> DosVariables:
    s = [sum((w * x ** k for w, x in zip(f, X, strict=True)), CERO) for k in range(5)]
    t = [sum((w * y * x ** k for w, x, y in zip(f, X, Y, strict=True)), CERO) for k in range(3)]
    a, b, c = _resuelve([[s[i + j] for j in range(3)] for i in range(3)], t)
    trace.regla("dos_variables.normales", "; ".join(f"{_n(s[i])}·a + {_n(s[i + 1])}·b + {_n(s[i + 2])}·c {_es(t[i])}" for i in range(3)),
                why="ecuaciones normales de y = a + b·x + c·x²: las sumas de 1, x y x² por el error valen cero")
    res = [y - a - b * x - c * x * x for x, y in zip(X, Y, strict=True)]
    if any(sum((w * r * x ** k for w, r, x in zip(f, res, X, strict=True)), CERO) for k in range(3)):
        raise _error("DISCREPANT", "los errores no son ortogonales a 1, x, x²")
    trace.verificacion("dos_variables.ortogonal", "la suma de los errores, y la de los errores por x y por x², salen 0 exactas")
    N = sum(f)
    my = t[0] / N
    syy = sum((w * (y - my) ** 2 for w, y in zip(f, Y, strict=True)), CERO)
    r2 = 1 - sum((w * r * r for w, r in zip(f, res, strict=True)), CERO) / syy if syy else Fraction(1)
    cola = f" {'−' if c < 0 else '+'} {'' if abs(c) == 1 else _suelto(abs(c)) + '·'}x²" if c else ""
    curva = "y = " + (_recta(a, b)[4:] + cola if a or b else (cola[3:] if c >= 0 else "−" + cola[3:]) or "0")
    trace.regla("dos_variables.parabola", curva)
    return DosVariables({"Curva": curva, "R²": _n(r2)}, lambda x: float(a) + float(b) * x + float(c) * x * x, None, como="los errores son ortogonales a 1, x y x² (exacto)")


def _con_logaritmos(modelo: str, X, Y, f, trace: Trace) -> DosVariables:
    log_x, log_y = modelo in ("potencial", "logaritmica"), modelo in ("potencial", "exponencial")
    for usa, datos, letra in ((log_x, X, "x"), (log_y, Y, "y")):
        if usa and min(datos) <= 0:
            raise _error("BAD_INPUT", f"para este ajuste hace falta ln {letra}, y hay valores de {letra} que no son positivos")
    U = [math.log(x) if log_x else float(x) for x in X]
    V = [math.log(y) if log_y else float(y) for y in Y]
    w = [float(v) for v in f]
    N = math.fsum(w)
    mu, mv = math.fsum(a * b for a, b in zip(w, U, strict=True)) / N, math.fsum(a * b for a, b in zip(w, V, strict=True)) / N
    suu = math.fsum(a * (u - mu) ** 2 for a, u in zip(w, U, strict=True))
    svv = math.fsum(a * (v - mv) ** 2 for a, v in zip(w, V, strict=True))
    suv = math.fsum(a * (u - mu) * (v - mv) for a, u, v in zip(w, U, V, strict=True))
    if suu <= 1e-24:
        raise _error("BAD_INPUT", "todas las x son iguales: la curva no está determinada")
    b = suv / suu
    a0 = mv - b * mu
    res = [v - a0 - b * u for u, v in zip(U, V, strict=True)]
    escala = max(map(abs, V)) or 1.0
    if max(abs(math.fsum(p * r for p, r in zip(w, res, strict=True))), abs(math.fsum(p * r * u for p, r, u in zip(w, res, U, strict=True)))) > 1e-9 * N * escala * max(1.0, max(map(abs, U))):
        raise _error("DISCREPANT", "los errores no son ortogonales")
    r2 = suv * suv / (suu * svv) if svv > 1e-24 else 1.0
    nombres = ("ln x" if log_x else "x", "ln y" if log_y else "y")
    dentro = {"exponencial": "ln y = ln a + b·x", "potencial": "ln y = ln a + b·ln x", "logaritmica": "y = a + b·ln x"}[modelo]
    trace.regla("dos_variables.linealiza", f"{dentro}: es una recta con {nombres[0]} en horizontal y {nombres[1]} en vertical")
    trace.regla("dos_variables.recta_en_logaritmos", f"pendiente b = {b:.6g}; ordenada en el origen {a0:.6g}" + (f", así que a = e^{a0:.6g} = {math.exp(a0):.6g}" if log_y else ""))
    if log_y:
        trace.convencion("dos_variables.logaritmos", "se hacen mínimos los errores de ln y, no los de y (lo que se hace a mano y en las hojas de cálculo); con los de y saldría una curva algo distinta")
    a = math.exp(a0) if log_y else a0
    texto = {"exponencial": f"y = {a:.6g}·e^({b:.6g}·x)", "potencial": f"y = {a:.6g}·x^({b:.6g})", "logaritmica": f"y = {a:.6g} {'−' if b < 0 else '+'} {abs(b):.6g}·ln x"}[modelo]
    fn = {"exponencial": lambda x: a * math.exp(b * x), "potencial": lambda x: a * x ** b if x > 0 else math.nan, "logaritmica": lambda x: a + b * math.log(x) if x > 0 else math.nan}[modelo]
    trace.verificacion("dos_variables.ortogonal_log", "la suma de los errores de la recta, y la de los errores por su abscisa, salen 0")
    return DosVariables({"Curva": texto, "R²" if not log_y else "R² (en logaritmos)": f"{r2:.6g}"}, fn, None, como="los errores de la recta en logaritmos son ortogonales")


def dos_variables(e: dict, trace: Trace) -> DosVariables:
    """Ver el módulo. ``pide``: ``yx``, ``xy``, ``ambas``, ``r``, ``r2`` o ``covarianza``: lo que va lo primero."""
    desde, modelo, pide = str(e.get("desde") or "datos"), str(e.get("modelo") or "recta"), str(e.get("pide") or "yx")
    if modelo not in MODELOS:
        raise _error("BAD_INPUT", f"modelo «{modelo}» desconocido: {', '.join(MODELOS.values())}")
    X, Y, f = [], [], []
    if desde == "rectas":
        _s, yx, xy, out = _de_rectas(e, trace)
        _estima(e, trace, out, lambda: yx, lambda: xy)
        out.curva = lambda x: float(yx[0]) + float(yx[1]) * x
        out.otra = (lambda x: (x - float(xy[0])) / float(xy[1])) if xy[1] else None
        return out
    if desde == "resumen":
        s = _de_resumen(e, trace)
    else:
        s, X, Y, f = _de_datos(e, trace, modelo == "recta")
    if modelo != "recta":
        if not X:
            raise _error("BAD_INPUT", "para ajustar una curva hacen falta los datos")
        out = _parabola(X, Y, f, trace) if modelo == "parabola" else _con_logaritmos(modelo, X, Y, f, trace)
        if e.get("en_x") is not None:
            v = fraccion(e["en_x"], "x")
            w = out.curva(float(v))
            if not math.isfinite(w):
                raise _error("BAD_INPUT", "la curva no existe en ese valor de x")
            trace.regla("dos_variables.estima", f"con x {_es(v)}, la curva da y = {w:.6g}")
            out.exacto, out.aproximado = {f"y para x {_es(v)}": f"{w:.6g}"} | out.exacto, w
            if nota := _fuera(e, X, Y, trace):
                out.exacto["Ojo"] = nota
        out.puntos = tuple(zip(map(float, X), map(float, Y), strict=True))
        return out
    if e.get("en_y") is not None and pide == "yx":
        pide = "xy"
    hechas: dict = {}

    def recta(cual: str) -> tuple:
        if cual not in hechas:
            hechas[cual] = _coeficientes(s, trace, cual)
        return hechas[cual]
    out = DosVariables(centro=(float(s.mx), float(s.my)))
    primero: dict = {}
    if pide in ("yx", "ambas") or s.vx and pide != "xy":
        primero["Recta de Y sobre X"] = _recta(*recta("yx"))
    if pide in ("xy", "ambas"):
        primero["Recta de X sobre Y"] = _recta(*recta("xy"), "y", "x")
    if s.vx and s.vy:
        r2 = s.cov * s.cov / (s.vx * s.vy) if s.cov is not None else s.r * s.r
        if desde == "datos":
            trace.regla("dos_variables.r", f"r = σxy/(σx·σy) = {_entre(s.cov, 1)[:-2]}/√({_suelto(s.vx)}·{_suelto(s.vy)}) = {s.r:.6g}")
        fuerte = "no hay relación lineal" if abs(s.r) < 1e-12 else ("directa" if s.r > 0 else "inversa") + (", exacta" if abs(s.r) > 1 - 1e-12 else ", fuerte" if abs(s.r) >= 0.8 else ", débil" if abs(s.r) < 0.5 else ", moderada")
        medida = {"r": f"{s.r:.10g}", "r²": _n(r2) if isinstance(r2, Fraction) else f"{r2:.6g}", "Relación": fuerte}
        # las dos rectas por separado y r tienen que encajar
        by, bx = recta("yx")[1], (s.cov if s.cov is not None else s.r * math.sqrt(s.vx * s.vy)) / s.vy
        if abs(float(by) * float(bx) - s.r * s.r) > 1e-9:
            raise _error("DISCREPANT", "el producto de las pendientes no es r²")
        trace.verificacion("dos_variables.producto", f"las pendientes de las dos rectas multiplicadas dan r²: {_igual(f"{_suelto(by)}·{_suelto(bx)}", r2)}")
    else:
        medida = {"Relación": "una de las dos variables no cambia: r no está definido"}
    if X:
        a, b = recta("yx") if s.vx else (None, None)
        if s.vx:
            res = [y - a - b * x for x, y in zip(X, Y, strict=True)]
            if sum((w * r for w, r in zip(f, res, strict=True)), CERO) or sum((w * r * x for w, r, x in zip(f, res, X, strict=True)), CERO):
                raise _error("DISCREPANT", "los errores no son ortogonales")
            trace.verificacion("dos_variables.ortogonal", "la suma de los errores, y la de los errores por x, salen 0 exactas")
    cov = {"Covarianza": _n(s.cov) if s.cov is not None else f"{s.r * math.sqrt(s.vx * s.vy):.6g}"}
    if s.n > 1 and X and s.cov is not None:
        cov["Covarianza (n − 1)"] = _n(s.cov * s.n / (s.n - 1))
    medias = {"x̄": _n(s.mx), "ȳ": _n(s.my), "σx": _n(_raiz(s.vx)), "σy": _n(_raiz(s.vy))}
    out.exacto = {"r": {k: medida[k] for k in medida} | primero | cov, "r2": ({"r²": medida["r²"]} if "r²" in medida else {}) | medida | primero | cov,
                  "covarianza": cov | medida | primero}.get(pide, primero | medida | cov) | medias
    out.aproximado = {"r": s.r, "r2": s.r * s.r, "covarianza": float(s.cov) if s.cov is not None else None}.get(pide)
    _estima(e, trace, out, lambda: recta("yx"), lambda: recta("xy"))
    if nota := _fuera(e, X, Y, trace):
        out.exacto["Ojo"] = nota
    if s.vx:
        a, b = (float(v) for v in recta("yx"))
        out.curva = lambda x: a + b * x
    if "xy" in hechas and hechas["xy"][1]:
        c, d = (float(v) for v in hechas["xy"])
        out.otra = lambda x: (x - c) / d
    out.puntos = tuple(zip(map(float, X), map(float, Y), strict=True))
    out.como = "los errores son ortogonales a 1 y a x (exacto) y el producto de las pendientes es r²" if X else "el producto de las pendientes de las dos rectas es r²"
    return out


__all__ = ["MODELOS", "DosVariables", "Resumen", "dos_variables"]
