"""MATH_LAB §8.2 A–D (auditoría 2026-10-17): lo elemental que faltaba.

- ``triangulo``: resolución por los teoremas del seno y del coseno (LLL, LAL,
  ALA/AAL y el caso ambiguo LLA, que puede dar 0, 1 o 2 triángulos);
- ``porcentajes``: regla de tres directa e inversa, variación porcentual y
  variaciones encadenadas, exactas en ℚ;
- ``impuestos``: cuota por tramos **marginales** (cada tramo grava solo su parte),
  con tipo medio y marginal, frente al error de aplicar el tipo del último tramo
  a toda la base;
- ``transformacion_grafica``: g(x) = a·f(b·(x − c)) + d paso a paso (desplazar,
  escalar, reflejar), con las dos gráficas.

Cada resultado se comprueba por un segundo camino, como pide §5.3.

Spec: MATH_LAB §8.2 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: triangulo, regla_de_tres, variacion_porcentual, encadenadas, impuestos, transformacion_grafica.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _Q(x, que: str = "el dato") -> Fraction:
    try:
        return Fraction(str(x).replace(",", "."))
    except (ValueError, ZeroDivisionError) as exc:
        raise _error("BAD_INPUT", f"{que} no es un número exacto: «{x}»") from exc


# ---------------------------------------------------------------------------
# triángulos
# ---------------------------------------------------------------------------


def _rad(g: float) -> float:
    return math.radians(g)


def _grad(r: float) -> float:
    return math.degrees(r)


def _comprueba(t: dict) -> None:
    """Segundo camino: ángulos que suman 180° y el teorema del seno en los tres pares."""
    a, b, c, A, B, C = (t[k] for k in ("a", "b", "c", "A", "B", "C"))
    if abs(A + B + C - 180.0) > 1e-9:
        raise _error("INTERNAL", "los ángulos no suman 180°")
    ra, rb, rc = a / math.sin(_rad(A)), b / math.sin(_rad(B)), c / math.sin(_rad(C))
    if max(ra, rb, rc) - min(ra, rb, rc) > 1e-9 * max(ra, 1.0):
        raise _error("INTERNAL", "no se cumple el teorema del seno")
    if abs(c * c - (a * a + b * b - 2 * a * b * math.cos(_rad(C)))) > 1e-9 * max(c * c, 1.0):
        raise _error("INTERNAL", "no se cumple el teorema del coseno")


def triangulo(datos: dict, trace: Trace | None = None) -> list[dict]:
    """Resuelve un triángulo con lados a, b, c y ángulos A, B, C (en grados; A
    opuesto a a). Devuelve una lista: vacía no ocurre (se lanza error), dos
    elementos en el caso ambiguo.
    """
    trace = trace if trace is not None else Trace()
    d = {k: float(_Q(v, k)) for k, v in datos.items() if k in ("a", "b", "c", "A", "B", "C")
         and v is not None}
    lados = [k for k in ("a", "b", "c") if k in d]
    angs = [k for k in ("A", "B", "C") if k in d]
    if any(d[k] <= 0 for k in d) or any(d[k] >= 180 for k in angs):
        raise _error("BAD_INPUT", "lados > 0 y ángulos en (0°, 180°)")
    if len(lados) + len(angs) != 3 or not lados:
        raise _error("BAD_INPUT", "tres datos con al menos un lado (con tres ángulos no hay "
                     "tamaño)")
    opuesto = {"a": "A", "b": "B", "c": "C", "A": "a", "B": "b", "C": "c"}
    sols: list[dict] = []
    if len(lados) == 3:
        a, b, c = d["a"], d["b"], d["c"]
        if not (a + b > c and a + c > b and b + c > a):
            raise _error("BAD_INPUT", "desigualdad triangular: ningún lado puede ser ≥ que "
                         "la suma de los otros dos")
        trace.metodo("triangulo.lll", "tres lados: teorema del coseno para dos ángulos",
                     why="con los tres lados el coseno da cada ángulo sin ambigüedad")
        A = _grad(math.acos((b * b + c * c - a * a) / (2 * b * c)))
        B = _grad(math.acos((a * a + c * c - b * b) / (2 * a * c)))
        sols.append({"a": a, "b": b, "c": c, "A": A, "B": B, "C": 180.0 - A - B})
    elif len(lados) == 2 and opuesto[angs[0]] not in lados:
        # LAL: el ángulo es el comprendido entre los dos lados
        X = angs[0]
        x = opuesto[X]
        p, q = lados
        trace.metodo("triangulo.lal", f"dos lados y el ángulo comprendido: coseno para {x}",
                     why="el ángulo entre los dos lados fija el tercero sin ambigüedad")
        v = math.sqrt(d[p] ** 2 + d[q] ** 2 - 2 * d[p] * d[q] * math.cos(_rad(d[X])))
        t = dict(d)
        t[x] = v
        # el menor de los otros dos ángulos por el seno (nunca obtuso: sin ambigüedad)
        menor = min((p, q), key=lambda k: d[k])
        t[opuesto[menor]] = _grad(math.asin(d[menor] * math.sin(_rad(d[X])) / v))
        otro = opuesto[p if menor == q else q]
        t[otro] = 180.0 - t[X] - t[opuesto[menor]]
        sols.append(t)
    elif len(lados) == 2:
        # LLA: ángulo opuesto a uno de los lados → caso ambiguo
        X = angs[0]
        x = opuesto[X]
        y = lados[0] if lados[1] == x else lados[1]
        Y = opuesto[y]
        z = ({"a", "b", "c"} - {x, y}).pop()
        Z = opuesto[z]
        trace.metodo("triangulo.lla", "dos lados y un ángulo no comprendido: seno, caso ambiguo",
                     why=f"sen {Y} = {y}·sen {X}/{x} puede tener 0, 1 o 2 soluciones en (0°, 180°)")
        s = d[y] * math.sin(_rad(d[X])) / d[x]
        if s > 1 + 1e-12:
            raise _error("BAD_INPUT", f"sen {Y} = {s:.6g} > 1: no existe ningún triángulo")
        s = min(s, 1.0)
        for ang in sorted({round(_grad(math.asin(s)), 12), round(180 - _grad(math.asin(s)), 12)}):
            if ang + d[X] < 180 - 1e-9:
                t = dict(d)
                t[Y] = ang
                t[Z] = 180.0 - ang - d[X]
                t[z] = d[x] * math.sin(_rad(t[Z])) / math.sin(_rad(d[X]))
                sols.append(t)
        trace.regla("triangulo.ambiguo", f"{len(sols)} triángulo(s) posible(s)")
    else:
        # ALA o AAL: el tercer ángulo y el seno
        if sum(d[k] for k in angs) >= 180:
            raise _error("BAD_INPUT", "los ángulos dados ya suman 180° o más")
        trace.metodo("triangulo.ala", "dos ángulos y un lado: el tercer ángulo y el teorema del seno",
                     why="con los tres ángulos, cada lado es proporcional al seno de su opuesto")
        falta = ({"A", "B", "C"} - set(angs)).pop()
        t = dict(d)
        t[falta] = 180.0 - sum(d[k] for k in angs)
        L = lados[0]
        k = d[L] / math.sin(_rad(t[opuesto[L]]))
        for lado in ("a", "b", "c"):
            t.setdefault(lado, k * math.sin(_rad(t[opuesto[lado]])))
        sols.append(t)
    for t in sols:
        _comprueba(t)
        s_ = (t["a"] + t["b"] + t["c"]) / 2
        t["area"] = math.sqrt(max(s_ * (s_ - t["a"]) * (s_ - t["b"]) * (s_ - t["c"]), 0.0))
        if abs(t["area"] - 0.5 * t["a"] * t["b"] * math.sin(_rad(t["C"]))) > 1e-9 * max(t["area"], 1):
            raise _error("INTERNAL", "Herón y ½ab·sen C no coinciden")
    trace.verificacion("triangulo.comprobacion",
                       "A + B + C = 180°, seno y coseno en los tres lados, área por Herón = ½ab·sen C")
    return sols


# ---------------------------------------------------------------------------
# porcentajes
# ---------------------------------------------------------------------------


def reparto(total, partes: list, inverso: bool, trace: Trace) -> list[Fraction]:
    """``total`` en trozos proporcionales (o inversamente proporcionales) a ``partes``."""
    t, ps = _Q(total, "el total"), [_Q(p, "una parte") for p in partes]
    if len(ps) < 2 or any(p <= 0 for p in ps):
        raise _error("BAD_INPUT", "hacen falta dos o más partes, todas mayores que 0")
    pesos = [1 / p for p in ps] if inverso else ps
    k = t / sum(pesos)
    if inverso:
        trace.regla("reparto.inverso", "se reparte según los inversos: " + ", ".join(str(p) for p in pesos), why="a quien tiene el doble le toca la mitad")
    trace.regla("reparto.unidad", f"{t}/({' + '.join(str(p) for p in pesos)}) = {k}", why="lo que toca por cada unidad")
    trozos = [k * p for p in pesos]
    for p, q in zip(pesos, trozos, strict=True):
        trace.regla("reparto.trozo", f"{k}·{p} = {q}")
    if sum(trozos) != t or any(q * (p if inverso else 1 / p) != trozos[0] * (ps[0] if inverso else 1 / ps[0]) for p, q in zip(ps, trozos, strict=True)):
        raise _error("DISCREPANT", "los trozos no suman el total o no guardan la proporción")
    trace.verificacion("reparto.suma", " + ".join(str(q) for q in trozos) + f" = {t}")
    return trozos


def regla_de_tres(a, b, c, tipo: str = "directa", trace: Trace | None = None) -> Fraction:
    """a → b como c → x. Directa: x = b·c/a; inversa: x = a·b/c."""
    trace = trace if trace is not None else Trace()
    trace.metodo("tres.proporcion", f"regla de tres {tipo}",
                 why="si las magnitudes son proporcionales el cociente se conserva; si son "
                     "inversamente proporcionales, el producto")
    a, b, c = _Q(a, "a"), _Q(b, "b"), _Q(c, "c")
    if 0 in (a, c):
        raise _error("BAD_INPUT", "a y c no pueden ser 0")
    if tipo == "directa":
        x = b * c / a
        ok = x / c == b / a
        trace.regla("tres.directa", f"x = {b}·{c}/{a} = {x}", why="magnitudes proporcionales: cociente constante")
    elif tipo == "inversa":
        x = a * b / c
        ok = x * c == a * b
        trace.regla("tres.inversa", f"x = {a}·{b}/{c} = {x}", why="inversamente proporcionales: producto constante")
    else:
        raise _error("BAD_INPUT", "tipo «directa» o «inversa»")
    if not ok:
        raise _error("INTERNAL", "la proporción no se conserva")
    trace.verificacion("tres.proporcion", "la razón (o el producto) es la misma en los dos pares")
    return x


def variacion_porcentual(inicial, final, trace: Trace | None = None) -> Fraction:
    """(final − inicial)/inicial·100; segundo camino: inicial·(1 + p/100) = final."""
    trace = trace if trace is not None else Trace()
    trace.metodo("porcentaje.variacion", "(final − inicial)/inicial · 100",
                 why="el porcentaje se mide siempre sobre el valor de partida")
    i, f = _Q(inicial, "inicial"), _Q(final, "final")
    if i == 0:
        raise _error("BAD_INPUT", "con valor inicial 0 la variación porcentual no está definida")
    p = (f - i) / i * 100
    if i * (1 + p / 100) != f:
        raise _error("INTERNAL", "la variación no reconstruye el valor final")
    trace.verificacion("porcentaje.variacion", f"{i}·(1 + {p}/100) = {f}")
    return p


def encadenadas(porcentajes: list, trace: Trace | None = None) -> Fraction:
    """Variaciones sucesivas p₁, p₂, …: factor Π(1 + pᵢ/100); NO se suman."""
    trace = trace if trace is not None else Trace()
    trace.metodo("porcentaje.encadenado", "producto de los factores 1 + p/100",
                 why="cada variación actúa sobre el valor ya cambiado, así que se multiplican")
    ps = [_Q(p, "porcentaje") for p in porcentajes]
    factor = Fraction(1)
    for p in ps:
        factor *= 1 + p / 100
    total = (factor - 1) * 100
    v = Fraction(100)
    for p in ps:
        v = v + v * p / 100
    if v != 100 * factor:
        raise _error("INTERNAL", "las variaciones paso a paso no dan el factor")
    trace.regla("porcentaje.encadenado", f"factor = {factor}; variación total = {total} % "
                f"(sumarlos daría {sum(ps)} %)", why="cada porcentaje se aplica sobre el valor ya cambiado")
    trace.verificacion("porcentaje.paso_a_paso", "aplicarlos uno a uno sobre 100 da el mismo factor")
    return total


# ---------------------------------------------------------------------------
# impuestos por tramos marginales
# ---------------------------------------------------------------------------


def impuestos(base, tramos: list, trace: Trace | None = None) -> dict:
    """Cuota con tramos marginales: ``tramos = [[hasta, tipo%], …, [None, tipo%]]``.

    Cada tramo grava solo la parte de la base que cae dentro. Segundo camino: la
    cuota como función a trozos acumulada (cuota hasta el límite anterior + tipo
    del tramo de la base por el exceso).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("impuestos.marginal", "cada tramo grava solo la parte de la base que cae en él",
                 why="así subir de tramo nunca reduce el neto; aplicar el tipo del último "
                     "tramo a toda la base es el error típico")
    B = _Q(base, "la base")
    if B < 0:
        raise _error("BAD_INPUT", "base ≥ 0")
    ts = []
    for t in tramos:
        hasta = None if t[0] is None else _Q(t[0], "el límite")
        ts.append((hasta, _Q(t[1], "el tipo")))
    if ts[-1][0] is not None:
        ts.append((None, ts[-1][1]))
    limites = [h for h, _ in ts if h is not None]
    if limites != sorted(limites) or len(set(limites)) != len(limites):
        raise _error("BAD_INPUT", "límites de tramo crecientes")
    cuota = Fraction(0)
    desde = Fraction(0)
    desglose = []
    marginal = ts[0][1]
    for hasta, tipo in ts:
        tope = B if hasta is None else min(B, hasta)
        if tope > desde:
            parte = (tope - desde) * tipo / 100
            cuota += parte
            desglose.append((desde, tope, tipo, parte))
            marginal = tipo
            trace.regla("impuestos.tramo", f"({desde}, {tope}] al {tipo} % = {parte}")
        if hasta is None or B <= hasta:
            break
        desde = hasta
    # segundo camino: acumulada hasta el límite anterior + exceso al tipo del tramo
    acum, prev = Fraction(0), Fraction(0)
    for hasta, tipo in ts:
        if hasta is None or B <= hasta:
            cuota2 = acum + (B - prev) * tipo / 100
            break
        acum += (hasta - prev) * tipo / 100
        prev = hasta
    if cuota2 != cuota:
        raise _error("INTERNAL", "la cuota por tramos y la acumulada no coinciden")
    medio = cuota / B * 100 if B else Fraction(0)
    unico = B * marginal / 100
    trace.verificacion("impuestos.acumulada",
                       f"cuota = {cuota}; tipo medio {float(medio):.4g} % < marginal {marginal} %; "
                       f"aplicar el {marginal} % a todo daría {unico} (error)")
    return {"cuota": cuota, "tipo_medio": medio, "tipo_marginal": marginal,
            "tipo_unico_erroneo": unico, "desglose": desglose}


# ---------------------------------------------------------------------------
# transformaciones de gráficas
# ---------------------------------------------------------------------------


def _veces(e: expresiones_ast.Expr, var: str) -> int:
    """Cuántas veces sale ``var``."""
    if isinstance(e, expresiones_ast.Sym):
        return int(e.name == var)
    hijos = e.args if isinstance(e, expresiones_ast.Call) else [getattr(e, c, None) for c in ("left", "right", "base", "exponent", "arg", "radicand")]
    return sum(_veces(h, var) for h in hijos if isinstance(h, expresiones_ast.Expr))


def transformacion_grafica(f: str, a=1, b=1, c=0, d=0, var: str = "x",
                           trace: Trace | None = None) -> dict:
    """g(x) = a·f(b·(x − c)) + d, explicando cada paso sobre la gráfica de f.

    Segundo camino: un punto (x₀, y₀) de f va a (x₀/b + c, a·y₀ + d), que tiene
    que estar en g; se comprueba en varios x₀.
    """
    from academic_core.domain.circuits.mathlab import multiple_base
    from academic_core.domain.circuits.mathlab import multiple_integrando

    trace = trace if trace is not None else Trace()
    trace.metodo("grafica.transformacion", "g(x) = a·f(b·(x − c)) + d, de dentro afuera",
                 why="los cambios en x (c, b) actúan sobre el argumento y van al revés de "
                     "lo que parecen; los de y (a, d) actúan sobre el valor")
    a, b, c, d = (_Q(v, n) for v, n in ((a, "a"), (b, "b"), (c, "c"), (d, "d")))
    if a == 0 or b == 0:
        raise _error("BAD_INPUT", "a y b no pueden ser 0 (la gráfica se aplastaría)")
    fx = multiple_base.leer(str(f))
    X = expresiones_ast.Sym(var)
    interior = expresiones_ast.Sub(X, expresiones_ast.Num(c)) if c > 0 else expresiones_ast.Add(X, expresiones_ast.Num(-c)) if c else X
    if abs(b) != 1:
        interior = expresiones_ast.Mul(expresiones_ast.Num(abs(b)), interior)
    if b < 0:
        interior = expresiones_ast.Neg(interior)
    g = mvexpr_walk.substitute(fx, var, interior)
    g = expresiones_ast.Mul(expresiones_ast.Num(abs(a)), g) if abs(a) != 1 else g
    if a < 0:
        g = expresiones_ast.Neg(g)
    if d:
        g = expresiones_ast.Add(g, expresiones_ast.Num(d)) if d > 0 else expresiones_ast.Sub(g, expresiones_ast.Num(-d))
    if _veces(fx, var) > 1:                   # con la x una sola vez se deja como a·f(b·(x − c)) + d, que es donde se ve cada cambio
        g = multiple_integrando._limpio(g)
    pasos = []
    if c:
        pasos.append(f"desplazar {abs(c)} hacia la {'derecha' if c > 0 else 'izquierda'} (x → x − {c})")
    if abs(b) != 1:
        pasos.append(f"{'comprimir' if abs(b) > 1 else 'estirar'} horizontalmente por {1 / abs(b)}")
    if b < 0:
        pasos.append("reflejar respecto del eje vertical (x → −x)")
    if abs(a) != 1:
        pasos.append(f"{'estirar' if abs(a) > 1 else 'comprimir'} verticalmente por {abs(a)}")
    if a < 0:
        pasos.append("reflejar respecto del eje horizontal (y → −y)")
    if d:
        pasos.append(f"desplazar {abs(d)} hacia {'arriba' if d > 0 else 'abajo'}")
    for p in pasos:
        trace.regla("grafica.transformacion", p)
    probados = 0
    for x0 in (-1.3, -0.4, 0.2, 0.9, 1.7, 2.6):
        y0 = mvexpr_evaluacion_especiales.valor_real(fx, {var: x0})
        if y0 is None:
            continue
        x1 = x0 / float(b) + float(c)
        y1 = mvexpr_evaluacion_especiales.valor_real(g, {var: x1})
        if y1 is None or abs(y1 - (float(a) * y0 + float(d))) > 1e-9 * max(1.0, abs(y1)):
            raise _error("INTERNAL", "un punto transformado no cae en la gráfica de g")
        probados += 1
    if probados < 2:
        raise _error("BAD_INPUT", "f no está definida en los puntos de prueba")
    trace.verificacion("grafica.puntos", f"{probados} puntos (x₀, y₀) de f van a "
                       "(x₀/b + c, a·y₀ + d) sobre g")
    return {"g": mvexpr_presentacion.text(g), "pasos": pasos, "f_expr": fx, "g_expr": g}
