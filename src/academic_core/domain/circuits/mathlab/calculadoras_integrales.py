# SPDX-License-Identifier: MIT
"""Calculadoras de integrar, impropia y multiple, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0, contrato §5.9 (`docs/labs/MATH_LAB.md`).
Procedencia: módulo único (fusionado de nuevo: despacho, Barrow e impropias son recursión mutua).

Incluye: Operaciones registradas en el contrato: integrar, impropia, multiple.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv as D
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import latex_pasos_symbolic as E01
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import precondiciones_barrow as K
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _expresion_de,
    _finalizar,
    _objetivo_declarado,
    _primitiva_por_metodo,
    _real_exacto,
    _una_variable,
    pliega_constante,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.symbolic import integrate as _e01_integrate
from academic_core.domain.circuits.symbolic import steps as _e01_steps
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError


_A_CAMINO_GENERAL = object()


def _integral_de(entrada: object) -> mx.Integral:
    """Read the request as an integral, in any of the accepted shapes.

    ``"x^2"``, ``"integral(x^2, x)"``, ``{"integrando": "x^2"}``,
    ``{"expr": "x^2", "var": "x"}`` and a ready-made :class:`mvexpr.Integral`
    all mean the same thing to the caller.
    """
    if isinstance(entrada, mx.Integral):
        return entrada
    if isinstance(entrada, str):
        head = entrada.strip().lower()
        if head.startswith(("integral", "int ", "int(", "∫")):
            return _integral_de(mx.parse_calculus(entrada))
        entrada = _expr(entrada)  # a bare integrand, variable inferred
    if isinstance(entrada, mx.Expr):
        names = sorted(mx.variables(entrada))
        if not names:
            raise C.error("BAD_INPUT", "un integrando necesita al menos una variable")
        return mx.Integral(entrada, names[0])
    if isinstance(entrada, dict):
        integrando = _expresion_de(entrada, "integrando", "expr", "f")
        var = entrada.get("var") or (sorted(mx.variables(integrando))[0]
                                     if mx.variables(integrando) else None)
        if var is None:
            raise C.error("BAD_INPUT", "no hay variable de integración")
        low = _limite(entrada, "desde", "desde", "a", "in inferior")
        high = _limite(entrada, "hasta", "hasta", "b", "superior")
        return mx.Integral(integrando, str(var), low, high)
    raise C.error("BAD_INPUT", "se esperaba una integral o su descripción")


def _limite(entrada: dict, *claves: str) -> mx.Expr | None:
    for clave in claves:
        if entrada.get(clave) is not None:
            return _expr(entrada[clave])
    return None


_INFINITOS = ("oo", "+oo", "-oo", "inf", "+inf", "-inf", "∞", "+∞", "-∞", "−∞")


def _argumentos_integral(texto: str) -> list[str] | None:
    """``"int(f, x, a, b)"`` → ``["f", "x", "a", "b"]`` (comas de primer nivel)."""
    t = texto.strip()
    abre = t.find("(")
    if abre < 0 or not t.endswith(")") or not t[:abre].strip().lower() in (
            "int", "integral", "∫"):
        return None
    partes, nivel, actual = [], 0, ""
    for c in t[abre + 1:-1]:
        if c in "([{":
            nivel += 1
        elif c in ")]}":
            nivel -= 1
        if c == "," and nivel == 0:
            partes.append(actual.strip())
            actual = ""
        else:
            actual += c
    partes.append(actual.strip())
    return partes


def _es_infinito(x: str) -> bool:
    t = x.strip().replace("−", "-").replace(" ", "").lower()
    return t.lstrip("+-") in ("oo", "inf", "∞", "infinito", "infinity")


def _trocea_escalones(f: mx.Expr, var: str, bounds):
    """⌊u⌋, ⌈u⌉, sgn(u) con u lineal y extremos racionales: los saltos (u entero, o
    u = 0 para sgn) parten [a, b] en trozos donde cada uno es constante."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    a, b = (mx.exact_value(x) if x is not None else None for x in bounds)
    if not isinstance(a, Fraction) or not isinstance(b, Fraction) or a >= b:
        return None
    escalones = []

    def rec(n):
        if isinstance(n, mx.Call) and n.name in ("floor", "ceil", "sign") and \
                mx.depends(n, var):
            escalones.append(n)
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, mx.Expr):
                rec(c)
        for x in getattr(n, "args", ()) or ():
            if isinstance(x, mx.Expr):
                rec(x)
    rec(f)
    if not escalones:
        return None
    cortes = {a, b}
    for n in escalones:
        lin = Q._lineal(n.args[0], var)
        if lin is None:
            return None
        k, c = mx.exact_value(lin[0]), mx.exact_value(lin[1])
        if not isinstance(k, Fraction) or not isinstance(c, Fraction) or k == 0:
            return None
        ua, ub = sorted((k * a + c, k * b + c))
        enteros = [Fraction(0)] if n.name == "sign" else [
            Fraction(m) for m in range(math.ceil(ua), math.floor(ub) + 1)]
        if len(enteros) > 200:
            return None
        cortes.update(x for x in ((m - c) / k for m in enteros) if a < x < b)
    cortes = sorted(cortes)
    trozos = []
    for lo, hi in zip(cortes, cortes[1:]):
        medio = (lo + hi) / 2

        def fija(n):
            if isinstance(n, mx.Call) and n in escalones:
                v = mx.valor_real(n, {var: float(medio)})
                return mx.Num(Fraction(round(v)))
            if isinstance(n, mx.Call):
                return mx.Call(n.name, tuple(fija(x) for x in n.args))
            if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
                return type(n)(fija(n.left), fija(n.right))
            if isinstance(n, mx.Pow):
                return mx.Pow(fija(n.base), fija(n.exponent))
            if isinstance(n, mx.Neg):
                return mx.Neg(fija(n.arg))
            if isinstance(n, mx.Root):
                return mx.Root(n.degree, fija(n.radicand))
            return n
        trozos.append((fija(f), lo, hi))
    return trozos


def _integral_por_trozos(peticion, f, var, bounds, trozos, trace) -> C.Resultado:
    trace.metodo("integral.trozos", "partir el intervalo en los saltos de ⌊·⌋, ⌈·⌉ o sgn",
                 why="en cada trozo la función escalón es una constante; la integral es la "
                     "suma de las integrales de los trozos (auditoría 2026-10-12: "
                     "∫₀³⌊x⌋ salía 2,999… sin valor exacto)")
    total: mx.Expr = mx.Num(Fraction(0))
    sellos = []
    for g, lo, hi in trozos:
        sub = C.calcular(C.Peticion("integrar", mx.Integral(g, var, mx.Num(lo), mx.Num(hi)),
                                    peticion.convenciones, peticion.nivel, peticion.semilla,
                                    peticion.limites, peticion.cifras))
        expr = sub.exacto_expr if isinstance(sub.exacto_expr, mx.Expr) else None
        if expr is None:
            return _finalizar(peticion, trace, None, aproximado=None, sello=V.Seal(
                V.NUMERIC_ONLY, "trozos", "un trozo sin valor exacto"), avisos=(C.NO_EXACT,))
        trace.regla("integral.trozo", f"∫ de {lo} a {hi} de {mx.text(g)} = {mx.text(expr)}")
        total = mx.Add(total, expr)
        sellos.append(sub.sello.verdict)
    from academic_core.domain.circuits.mathlab import multiple_integrando

    total = multiple_integrando._limpio(total)
    sello = V.Seal(V.VERIFIED if all(s_ == V.VERIFIED for s_ in sellos) else V.NUMERIC_ONLY,
                   "suma de trozos, cada uno verificado", mx.text(total))
    return _finalizar(peticion, trace, total, aproximado=mx.evaluate(total), sello=sello)


def _integrar(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if isinstance(e, str):
        args = _argumentos_integral(e)
        if args and len(args) == 4 and any(_es_infinito(x) for x in args[2:]):
            # «int(f, x, 0, oo)»: «oo» se leía como o·o y salía «verificado» (auditoría 2026-10-12)
            def _norma(x):
                return (("-" if x.strip().replace("−", "-").startswith("-") else "") + "oo"
                        ) if _es_infinito(x) else x
            e = {"integrando": args[0], "var": args[1], "a": _norma(args[2]), "b": _norma(args[3])}
            peticion = C.Peticion(peticion.operacion, e, peticion.convenciones, peticion.nivel,
                                  peticion.semilla, peticion.limites, peticion.cifras)
    if isinstance(e, dict):
        extremos = [str(e.get(k, "")).strip() for k in ("desde", "a", "hasta", "b")]
        if any(x in _INFINITOS or _es_infinito(x) for x in extremos if x):
            # «oo» se leía como o·o y la integral volvía vacía sin aviso (2026-10-07):
            # un extremo infinito es una impropia, y la resuelve ML-2
            integrando = _expresion_de(e, "integrando", "expr", "f")
            var = str(e.get("var") or sorted(mx.variables(integrando))[0])
            a = str(e.get("desde", e.get("a"))).replace("−", "-")
            b = str(e.get("hasta", e.get("b"))).replace("−", "-")
            a, b = (("-oo" if x.startswith("-") else "oo") if _es_infinito(x) else x for x in (a, b))
            return _calc_impropia(C.Peticion(
                "impropia", {"expr": integrando, "var": var, "a": a, "b": b},
                peticion.convenciones, peticion.nivel, peticion.semilla, peticion.limites,
                peticion.cifras))
    integral = _integral_de(peticion.entrada)
    libres = (mx.variables(integral.integrand) - {integral.var}) | (
        mx.variables(integral.lower) if integral.lower is not None else set()) | (
        mx.variables(integral.upper) if integral.upper is not None else set())
    if integral.lower is not None and integral.upper is not None and libres:
        resultado = _integral_parametrica(peticion, integral, sorted(libres))
        if resultado is not None:
            return resultado
    trace = Trace()
    integrando, var = integral.integrand, integral.var
    bounds = (integral.lower, integral.upper)
    if bounds[0] is None and bounds[1] is None:
        exacto, verificado = _primitiva(integrando, var, trace, peticion)
        if exacto is None:
            # el motor E0.1 no tiene regla: partes, cambio de variable, sustitución
            # trigonométrica y funciones especiales, cada uno comprobado derivando
            from academic_core.domain.circuits.mathlab import (
                integracion_base,
                integracion_metodos,
            )

            try:
                exacto = integracion_metodos.primitiva(integrando, var, trace)
                serie = integracion_metodos.serie_exponencial(integracion_base._limpio(integrando), var)
                if serie is not None and serie[0] == exacto:
                    # una serie de Ei no se deriva con el motor: se deriva numéricamente
                    ok, detalle = integracion_metodos.comprueba_serie(exacto, integracion_base._limpio(integrando), var,
                                                     serie[2])
                    verificado = V.Seal(V.VERIFIED if ok else V.DISCREPANT,
                                        "derivada numérica de la serie frente a f", detalle)
                else:
                    verificado = V.verify_by_derivative(exacto, integrando, var,
                                                        D.differentiate)
            except Exception:  # noqa: BLE001 - keep the original refusal
                exacto = None
        _objetivo_declarado(trace, "integrar")
        sello = verificado
        grafica = _grafica_primitiva(integrando, exacto, var) if exacto is not None else None
        return _finalizar(peticion, trace, exacto, aproximado=mx.evaluate(exacto),
                          sello=sello, grafica=grafica,
                          avisos=() if exacto is not None else (C.NO_EXACT,))
    if (bounds[0] is None) != (bounds[1] is None):
        raise C.error("BAD_INPUT",
                         "una integral definida necesita los dos límites, o ninguno")
    trozos = _trocea_escalones(integrando, var, bounds)
    if trozos is not None:
        return _integral_por_trozos(peticion, integrando, var, bounds, trozos, trace)
    valor, numerico, sello, grafica, error = _integral_definida(
        integrando, var, bounds, trace, peticion)
    _objetivo_declarado(trace, "integrar")
    return _finalizar(peticion, trace, valor, aproximado=numerico,
                      error=error, sello=sello, grafica=grafica,
                      avisos=() if error is None else (C.NO_EXACT,))


def _integral_parametrica(peticion: C.Peticion, integral: mx.Integral,
                          parametros: list[str]) -> C.Resultado | None:
    """∫ₐᵇ f con parámetros (``k·x·(1−x)``, ``∫₀^a x²``): Barrow simbólico.

    Antes se tomaba el parámetro por una singularidad («no está acotado en x ≈ 0»)
    y no se daba nada. Se integra con la primitiva comprobada derivando, se resta
    en los extremos y el resultado se contrasta con cuadratura para varios valores
    de los parámetros. Si una prueba no es concluyente, se devuelve None y sigue el
    camino de siempre."""
    import math as _m

    from academic_core.domain.circuits.mathlab import (
        impropia_con_letras,
        integracion_metodos,
        limites_pliega_tasas,
        primitivas_con_letras,
        primitivas_sustitucion,
    )

    f, var = integral.integrand, integral.var
    a, b = integral.lower, integral.upper
    trace = Trace()
    condiciones: list[str] = []
    tabla = primitivas_con_letras.directa(f, var, trace)
    if tabla is not None and primitivas_sustitucion.comprueba(tabla[0], f, var)[0]:
        F, condiciones = tabla[0], list(tabla[1])
    else:
        F, _ = _primitiva(f, var, trace, peticion)
    if F is None:
        try:
            F = integracion_metodos.primitiva(f, var, trace)
        except Exception:  # noqa: BLE001
            F = None
        # si no hay prueba exacta de F′ = f vale con números: después se compara además el área con Simpson
        if F is None or V.verify_by_derivative(F, f, var, D.differentiate).verdict != V.VERIFIED and not primitivas_sustitucion.comprueba(F, f, var)[0]:
            F, condiciones = _primitiva_de_letras(f, var, trace)
            if F is None:
                return None
    arriba, abajo = (_en_extremo(F, var, p, condiciones) for p in (b, a))
    valor = mx.Sub(arriba, abajo)
    try:
        valor = pliega_constante(valor)
    except Exception:  # noqa: BLE001
        pass
    valor = _corto_con_letras(limites_pliega_tasas._limpio(valor))
    trace.regla("integral.parametrica",
                f"∫[{mx.text(a)}, {mx.text(b)}] {mx.text(f)} d{var} = F({mx.text(b)}) − "
                f"F({mx.text(a)}) = {mx.text(valor)}",
                why=f"{', '.join(parametros)} no depende de {var}: es una constante para la "
                    "integral y la regla de Barrow se aplica igual",
                latex=LX.une(LX.latex_o_vacio(mx.Integral(f, var, a, b)),
                             r"F\left(" + LX.latex_o_vacio(b) + r"\right) - F\left("
                             + LX.latex_o_vacio(a) + r"\right)", LX.latex_o_vacio(valor)))
    pruebas = (Fraction(7, 10), Fraction(13, 10), Fraction(23, 10))
    comprobadas = 0
    for q in pruebas:
        val = {p: float(q) + 0.37 * i for i, p in enumerate(parametros)}
        try:
            av = mx.valor_real(a, val)
            bv = mx.valor_real(b, val)
            exacto = mx.valor_real(valor, val)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if av is None or bv is None or exacto is None:
            continue
        av, bv = float(av), float(bv)
        if K.puntos_singulares(_sustituye_todo(f, val), var, min(av, bv), max(av, bv)):
            continue
        n = 400
        h = (bv - av) / n
        g = lambda x: float(mx.valor_real(f, {**val, var: x}) or 0.0)
        try:
            simpson = h / 3 * (g(av) + g(bv) + sum((4 if i % 2 else 2) * g(av + i * h)
                                                    for i in range(1, n)))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            continue
        if not _m.isfinite(simpson) or abs(simpson - float(exacto)) > 1e-7 * max(1.0, abs(simpson)):
            medida = impropia_con_letras.area_entre(f, var, av, bv, val)
            simpson = simpson if medida is None else medida
        if not _m.isfinite(simpson) or abs(simpson - float(exacto)) > 1e-7 * max(1.0, abs(simpson)):
            return None
        comprobadas += 1
    if comprobadas < 2:
        return None
    trace.verificacion("integral.parametrica.cuadratura",
                       f"Simpson (n = 400) coincide con el valor exacto en {comprobadas} "
                       f"valores de {', '.join(parametros)}",
                       why="segundo camino: no usa la primitiva")
    _objetivo_declarado(trace, "integrar")
    return _finalizar(peticion, trace, valor, aproximado=None, sello=V.Seal(
        V.VERIFIED, "primitiva comprobada derivando y cuadratura en valores de prueba",
        f"{mx.text(valor)}"),
        avisos=(*dict.fromkeys(condiciones), f"válido para los valores de {', '.join(parametros)} con los que el "
                "integrando es continuo en el intervalo",))


def _primitiva_de_letras(f: mx.Expr, var: str, trace: Trace) -> tuple[mx.Expr | None, list[str]]:
    """La de la tabla con letras, comprobada derivando con números."""
    from academic_core.domain.circuits.mathlab import primitivas_con_letras, primitivas_sustitucion

    r = primitivas_con_letras.directa(f, var, trace) or primitivas_con_letras.primitiva(f, var, trace)
    if r is None or not primitivas_sustitucion.comprueba(r[0], f, var)[0]:
        return None, []
    return r[0], list(r[1])


def _en_extremo(F: mx.Expr, var: str, p: mx.Expr, condiciones: list[str]) -> mx.Expr:
    """F en un extremo; 0^(n + 1) es 0 si n + 1 > 0, y se dice."""
    def rec(e: mx.Expr) -> mx.Expr:
        if isinstance(e, mx.Pow) and e.base == mx.Sym(var) and mx.variables(e.exponent):
            condiciones[:] = [c for c in condiciones if not c.startswith(f"Si {mx.pretty(e.exponent)} ≠ 0")]
            condiciones.append(f"Si {mx.pretty(e.exponent)} > 0")
            return mx.Num(Fraction(0))
        if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(e)(rec(e.left), rec(e.right))
        return mx.Neg(rec(e.arg)) if isinstance(e, mx.Neg) else e
    return mx.substitute(rec(F) if mx.exact_value(p) == 0 else F, var, p)


def _corto_con_letras(e: mx.Expr) -> mx.Expr:
    """arctan(a/a) es π/4 y cos(πL/L), −1: primero se arregla lo de dentro de cada función."""
    from academic_core.domain.circuits.mathlab import calculo_hessiano, limites_pliega_tasas, valores_exactos

    def dentro(n: mx.Expr) -> mx.Expr:
        if isinstance(n, mx.Call):
            return mx.Call(n.name, tuple(calculo_hessiano._reducida(limites_pliega_tasas._limpio(dentro(h))) for h in n.args))
        if isinstance(n, mx.Root):
            return mx.Root(n.degree, calculo_hessiano._reducida(dentro(n.radicand)))
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(n)(dentro(n.left), dentro(n.right))
        return mx.Neg(dentro(n.arg)) if isinstance(n, mx.Neg) else n
    def sin_ceros(n: mx.Expr) -> mx.Expr:                   # sen(0·x)/(m + n) deja 0/(m + n)
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            u, v = sin_ceros(n.left), sin_ceros(n.right)
            nulo = [mx.exact_value(h) == 0 if not mx.variables(h) else False for h in (u, v)]
            if isinstance(n, (mx.Mul, mx.Div)) and nulo[0] or isinstance(n, mx.Mul) and nulo[1]:
                return mx.Num(Fraction(0))
            if isinstance(n, (mx.Add, mx.Sub)) and any(nulo):
                return u if nulo[1] else v if isinstance(n, mx.Add) else mx.Neg(v)
            return type(n)(u, v)
        return mx.Neg(sin_ceros(n.arg)) if isinstance(n, mx.Neg) else n
    e = sin_ceros(valores_exactos.en_corto(dentro(e)))
    r = calculo_hessiano._reducida(valores_exactos.en_corto(limites_pliega_tasas._limpio(e)))
    q = mx.exact_value(r.left) if isinstance(r, mx.Div) and mx.variables(r) and not mx.variables(r.left) else None
    if isinstance(q, Fraction) and q.denominator > 1:       # 1/2/a es 1/(2·a)
        r = mx.Div(mx.Num(Fraction(q.numerator)), mx.Mul(mx.Num(Fraction(q.denominator)), r.right))

    def cuadrado(n: mx.Expr) -> mx.Expr:
        if isinstance(n, (mx.Mul, mx.Div)):
            return type(n)(cuadrado(n.left), cuadrado(n.right))
        return n.radicand if isinstance(n, mx.Root) and n.degree == 2 else mx.Mul(n, n)
    if any(isinstance(n, mx.Root) for n in mvexpr_walk._walk(r)) and isinstance(s := calculo_hessiano._reducida(cuadrado(r)), mx.Num) and s.value > 0:      # √2·√π/√(2π) es 1
        v = mx.valor_real(r, dict.fromkeys(mx.variables(r), 1.3))
        if v is not None and abs(v * v - float(s.value)) < 1e-9 * (1 + v * v):
            r = valores_exactos.en_corto(mx.Root(2, s) if v > 0 else mx.Neg(mx.Root(2, s)))
    return r


def _impropia_con_letras(peticion: C.Peticion, f: mx.Expr, var: str, a: str, b: str) -> C.Resultado | None:
    """∫₀^∞ e^(−ax) dx = 1/a si a > 0; None si no sale así."""
    import math as _m

    from academic_core.domain.circuits.mathlab import impropia_con_letras as I
    from academic_core.domain.circuits.mathlab import integracion_metodos

    letras = sorted((mx.variables(f) | {v for p in (a, b) if not _es_infinito(p) for v in mx.variables(mx.parse(p))}) - {var})
    trace = Trace()
    F, condiciones = _primitiva_de_letras(f, var, trace)
    if F is None:
        try:
            F = integracion_metodos.primitiva(f, var, trace)
        except (UnsupportedError, ValidationError):
            return None
    distintas = [c for c in condiciones if re.fullmatch(r"Si \w ≠ 0", c)]
    condiciones = [c for c in condiciones if not c.endswith("≠ 0")]
    condiciones += [f"Si {v} > 0" for p in (a, b) if not _es_infinito(p) for v in sorted(mx.variables(mx.parse(p)))]
    try:
        lados = [I.limite(F, var, p.strip().replace("−", "-").startswith("-"), condiciones) if _es_infinito(p) else mx.substitute(F, var, mx.parse(p)) for p in (a, b)]
        valor = _corto_con_letras(mx.Sub(lados[1], lados[0]))
    except (UnsupportedError, ValidationError):
        return None
    condiciones += [c for c in distintas if c.replace("≠", ">") not in condiciones]
    trace.regla("impropia.letras", f"En el infinito la primitiva vale {mx.pretty(_corto_con_letras(lados[1] if _es_infinito(b) else lados[0]))}, y el resultado es {mx.pretty(valor)}",
                why="una exponencial que decae va a 0 más deprisa de lo que crece cualquier potencia")
    buenas = 0
    for q in (0.7, 1.3, 2.3, 1.9):
        env = {p: q + 0.37 * i for i, p in enumerate(letras)}
        try:
            v = mx.valor_real(valor, env)
            extremos = [None if _es_infinito(p) else float(mx.valor_real(mx.parse(p), env)) for p in (a, b)]
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            continue
        medido = I.area(f, var, extremos[0], extremos[1], env)
        if v is None or medido is None:
            continue
        if not _m.isclose(float(v), medido, rel_tol=1e-5, abs_tol=1e-6):
            return None
        buenas += 1
    if buenas < 2:
        return None
    detalle = f"el área medida con números coincide en {buenas} valores de {', '.join(letras)}"
    trace.verificacion("impropia.letras.area", detalle, why="segundo camino: no usa la primitiva")
    return _finalizar(peticion, trace, valor, aproximado=None, sello=V.Seal(V.VERIFIED, "cuadratura con valores en las letras", detalle), avisos=tuple(dict.fromkeys(condiciones)))


def _sustituye_todo(e: mx.Expr, valores: dict) -> mx.Expr:
    for nombre, v in valores.items():
        e = mx.substitute(e, nombre, mx.num(Fraction(v).limit_denominator(10**6)))
    return e


def _primitiva_racional(integrando: mx.Expr, var: str, trace: Trace):
    """Último recurso de ∫ para funciones racionales: el camino de fracciones
    simples de ``primitivas`` (Cardano, factores mixtos, suma sobre raíces), que
    el motor E0.1 no conoce. Solo se acepta si su derivada es el integrando."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import primitivas_sustitucion

    if mx.variables(integrando) != {var} or P.as_ratio(integrando, var) is None:
        return None
    t2 = Trace()
    try:
        F = _primitiva_por_metodo(integrando, var, "fracciones_simples", t2)
        ok, detalle = primitivas_sustitucion.comprueba(F, integrando, var)
    except Exception:  # noqa: BLE001 - el camino no aplica: sigue el rechazo
        return None
    if not ok:
        return None
    trace.metodo("integral.fracciones_simples",
                 "fracciones simples sobre ℚ con los factores irreducibles del denominador",
                 why="el integrando es racional: toda función racional tiene primitiva "
                     "elemental, y los factores cúbicos se integran con su raíz de Cardano")
    trace.extend(t2)
    trace.verificacion("integral.por_derivacion", detalle,
                       latex=LX.paso(mx.Derivative(F, var), integrando, relacion=LX.IGUAL))
    return F, V.Seal(V.VERIFIED, "derivando la primitiva", detalle)


def _primitiva(integrando: mx.Expr, var: str, trace: Trace,
               peticion: C.Peticion) -> tuple[mx.Expr | None, V.Seal]:
    """Indefinite integral through E0.1, verified by differentiating it."""
    trace.metodo(
        "integral.metodo",
        "se busca una primitiva con las reglas del motor E0.1",
        why=("se prueban por orden sustitución, partes y fracciones simples; la que "
             "funciona es la que se muestra, y si ninguna sirve se dice (§5.4)"),
        alternatives=(
            ("una tabla de primitivas fija",
             "no cubre estas funciones y no explicaría por qué se elige cada regla"),
            ("integración numérica como resultado",
             "daría un número sin la expresión que se enseña"),
        ),
        before=mx.text(integrando),
        latex=LX.latex_o_vacio(mx.Integral(integrando, var)),
    )
    try:
        log = _e01_steps.StepLog()
        _crudo, resultado, _idx = _e01_integrate.antiderivative(
            mx.to_symbolic(integrando), var, log)
    except UnsupportedError as exc:
        racional = _primitiva_racional(integrando, var, trace)
        if racional is not None:
            return racional
        trace.aviso("integral.sin_exacta", f"{C.NO_EXACT}: {exc}")
        return None, V.Seal(V.NUMERIC_ONLY, "sin primitiva exacta", str(exc))
    for step in log.steps:
        trace.regla(f"e01.{step.rule}", step.explanation or step.rule,
                    before=step.before, after=step.after, piece=step.substitution,
                    uses=step.uses, latex=E01.paso(step))
    from academic_core.domain.circuits.mathlab import primitivas_sustitucion

    primitiva = primitivas_sustitucion.sin_raiz_del_cuadrado(mx.from_symbolic(resultado), integrando, var)
    sello = V.verify_by_derivative(primitiva, integrando, var, D.differentiate)
    if sello.verdict != V.VERIFIED:
        ok, detalle = primitivas_sustitucion.comprueba(primitiva, integrando, var)
        if ok:
            sello = V.Seal(V.VERIFIED, "derivando la primitiva", detalle)
    if sello.verdict == V.DISCREPANT:
        # Its derivative is not the integrand: it is not a primitive, and showing
        # it as the exact answer with a «discrepa» seal next to it still shows it.
        trace.aviso("integral.primitiva_rechazada",
                    f"{C.NO_EXACT}: la expresión obtenida, {mx.text(primitiva)}, no "
                    f"deriva en el integrando ({sello.detail}); se descarta")
        return None, sello
    trace.verificacion(
        "integral.por_derivacion",
        "se verifica derivando la primitiva y comprobando que da el integrando",
        before=mx.text(primitiva), after=mx.text(integrando),
        why=("es el segundo camino independiente de §5.3: derivar lo resuelto y "
             "recuperar el integrando no puede salir bien por casualidad"),
        latex=LX.paso(mx.Derivative(primitiva, var), integrando, relacion=LX.IGUAL),
    )
    trace.metodo(
        "integral.verificacion.metodo",
        "la comprobación se hace derivando, no comparando textos",
        why=("el resultado de la integral no tiene forma normal comparable con el "
             "integrando; la igualdad se decide sobre las funciones, que es lo que "
             "afirma el teorema fundamental"),
        after=sello.detail,
    )
    return primitiva, sello


def _integral_definida(integrando: mx.Expr, var: str, bounds, trace: Trace,
                       peticion: C.Peticion
                       ) -> tuple[mx.Expr | None, complex | None, V.Seal,
                                  C.Graph | None, float | None]:
    """``(exacto, aproximado, sello, gráfica, error)`` of a definite integral.

    Which of the two is filled decides the seal: an exact value with no error
    bound, or an approximation with one. Never both, and never a fraction
    rounded out of a float.
    """
    low, high = bounds
    if (rechazo := _fuera_del_dominio(integrando, var, low, high, trace)) is not None:
        return rechazo
    if (periodo := _con_angulo_medio(integrando, var, low, high, trace, peticion)) is not None:
        return periodo
    # camino general primero: primitiva (E0.1 ampliado: partes, cambio, especiales,
    # |u| a trozos) + Barrow simbólico, contrastado con cuadratura independiente
    # traza aparte: los pasos del camino general solo entran si ese camino decide
    # (antes un intento fallido dejaba en la traza un «Fubini: f continua» falso)
    t_general = Trace()
    try:
        from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas

        try:
            res = multiple_iterada_coordenadas.iterada(integrando, [[var, low, high]], t_general)
        except ValidationError as exc:
            if not str(exc).startswith("DIVERGES"):
                raise
            # divergencia decidida por el criterio de comparación exacto: ES el
            # resultado (auditoría 2026-12-07: antes quedaba exacto = None)
            trace.extend(t_general)
            motivo = str(exc).split(": ", 1)[-1]
            trace.aviso("integral.diverge", motivo)
            corto = (motivo.split(". ")[0].removeprefix("la integral diverge: ")
                     .replace(", diverge: ", ": "))
            return (f"diverge ({corto})", None,
                    V.Seal(V.VERIFIED, "integral impropia divergente (comparación en el "
                           "límite, exacta)", f"DIVERGE: {motivo}"), None, None)
        if res.exacto is not None and res.coincide:
            trace.extend(t_general)
            valor = mx.valor_real(res.exacto, {})
            trace.verificacion("integral.cuadratura",
                               f"cuadratura tanh-sinh independiente: {res.numerico:.12g}",
                               why="segundo camino: no usa la primitiva")
            sello = V.Seal(V.VERIFIED, "primitiva comprobada derivando y cuadratura "
                           "tanh-sinh independiente", f"{mx.text(res.exacto)} ≈ "
                           f"{res.numerico:.12g}")
            grafica = _grafica_area(integrando, var, low, high, float(res.numerico), 0.0)
            return (res.exacto, complex(valor if valor is not None else res.numerico), sello,
                    grafica, None)
    except Exception:  # noqa: BLE001 - el camino de siempre sigue debajo
        pass
    lo_exacto = mx.exact_value(low)
    hi_exacto = mx.exact_value(high)
    if lo_exacto is not None and hi_exacto is not None:
        resultado = _barrow(integrando, var, lo_exacto, hi_exacto, trace, peticion)
        if resultado is not _A_CAMINO_GENERAL:
            return resultado
    trace.metodo(
        "integral.definida.metodo",
        "integral definida: se evalúa el resultado exacto en los límites",
        why=("con una primitiva exacta, el teorema fundamental da el valor como "
             "diferencia; es el camino más corto y el exacto"),
        alternatives=(
            ("Simpson adaptativo", "es el segundo camino: sirve para comprobar, "
             "no para dar el resultado exacto"),
        ),
        before=f"∫[{mx.text(low)}, {mx.text(high)}] {mx.text(integrando)} d{var}",
    )
    lim_a, lim_b = mx.evaluate(low), mx.evaluate(high)
    if lim_a is None or lim_b is None or lim_a.imag or lim_b.imag:
        return (None, None,
                V.Seal(V.NUMERIC_ONLY, "límites no evaluables",
                       "los límites de integración no son números reales"), None, None)
    rechazo = _singularidad_en(integrando, var, lim_a.real, lim_b.real, trace)
    if rechazo is not None:
        return rechazo
    primitiva, sello = _primitiva(integrando, var, trace, peticion)
    if primitiva is None:
        # no antiderivative: the same numeric fallback the rational-limit path has.
        # Without it ∫_0^pi e^(x²) returned nothing at all (found 2026-10-06).
        aproximacion = _simpson(integrando, var, lim_a.real, lim_b.real, trace)
        if aproximacion is None:
            return None, None, sello, None, None
        valor, error = aproximacion
        sello = V.Seal(V.NUMERIC_ONLY, "cuadratura de Gauss–Kronrod con error estimado",
                       f"{valor:.12g} con error {error:.3g}")
        grafica = _grafica_area(integrando, var, low, high, valor, error)
        return None, complex(valor), sello, grafica, error
    arriba = mx.evaluate(mx.substitute(primitiva, var, high))
    abajo = mx.evaluate(mx.substitute(primitiva, var, low))
    if arriba is None or abajo is None:
        return (None, None,
                V.Seal(V.NUMERIC_ONLY, "límites no evaluables", "la primitiva no está "
                     "definida en los límites"), None, None)
    # Non-rational limits: the engine evaluates the endpoints in floating point,
    # so there is no exact value to show. The result is an *approximation* with
    # its own error bound — rounding it to a tidy fraction with
    # ``limit_denominator`` would invent an exactness the engine never had.
    valor_num = arriba.real - abajo.real
    error = abs(arriba.imag) + abs(abajo.imag) + _error_de_redondeo(arriba.real) \
        + _error_de_redondeo(abajo.real)
    valor_num, corregido, discrepa = _barrow_comprobado(
        integrando, primitiva, var, lim_a.real, lim_b.real, valor_num, trace)
    if discrepa is not None:
        sello = discrepa
    else:
        sello = V.Seal(
            V.NUMERIC_ONLY,
            ("Barrow por tramos, descontando los saltos de la primitiva"
             if corregido else
             "diferencia en los límites de una primitiva exacta, en aritmética decimal"),
            f"error de redondeo acumulado {error:.3g}; contrastado con cuadratura",
        )
    trace.verificacion("integral.definida.verificacion", sello.method,
                       after=f"valor {valor_num:.12g}, error {error:.3g}")
    grafica = _grafica_area(integrando, var, low, high, valor_num, error)
    if discrepa is None and not corregido:
        exacto = _diferencia_exacta(primitiva, var, low, high, valor_num)
        if exacto is not None:
            # ∫_0^pi sen x is 2, not «2 con error 4e-16»: F(pi) - F(0) simplifies
            # exactly, and the decimal value already checked against the
            # quadrature is what licenses showing it
            trace.verificacion(
                "integral.definida.exacta",
                "F(b) − F(a) se simplifica a un valor exacto",
                before=f"F({mx.text(high)}) − F({mx.text(low)})", after=mx.text(exacto),
                why=("los límites no son racionales, pero los valores notables de F "
                     "en ellos sí son exactos; el valor coincide con el decimal ya "
                     "contrastado con la cuadratura"))
            sello = V.Seal(V.VERIFIED, "Barrow con valores exactos en los límites",
                           mx.text(exacto))
            racional = mx.exact_value(exacto)
            return (mx.num(racional) if racional is not None else exacto,
                    complex(valor_num), sello, grafica, None)
    return None, complex(valor_num), sello, grafica, error


def _con_angulo_medio(integrando: mx.Expr, var: str, low: mx.Expr, high: mx.Expr, trace: Trace, peticion: C.Peticion):
    """∫₀^{2π} dx/(2 + cos x): la primitiva lleva tan(x/2) y en π hay que tomar el límite; None si no es el caso."""
    from academic_core.domain.circuits.mathlab import integral_con_angulo_medio

    if not any(isinstance(n, mx.Call) and n.name in ("sin", "cos", "tan", "sec", "csc", "cot") for n in mx._walk(integrando)):
        return None
    a, b = mx.valor_real(low, {}), mx.valor_real(high, {})
    if a is None or b is None or b - a < 1e-9 or _singularidad_en(integrando, var, a, b, Trace()) is not None:
        return None
    intento = Trace()
    try:
        F, sello = _primitiva(integrando, var, intento, peticion)
    except (UnsupportedError, ValidationError):                         # demasiado grande para comprobarla: que siga por donde iba
        return None
    if F is None:
        from academic_core.domain.circuits.mathlab import primitiva_con_tangente
        from academic_core.domain.circuits.mathlab.integracion_base import comprueba

        try:
            F = primitiva_con_tangente.primitiva(integrando, var, intento)
        except (UnsupportedError, ValidationError, ArithmeticError, ValueError):
            return None
        if not comprueba(F, integrando, var):
            return None
    elif sello.verdict == V.DISCREPANT:
        return None
    if not any(isinstance(n, mx.Call) and n.name == "tan" for n in mx._walk(F)):
        return None
    sale = integral_con_angulo_medio.valor(integrando, F, var, low, high, intento)
    if sale is None:
        return None
    trace.extend(intento)
    exacto, v = sale
    return (exacto, complex(v), V.Seal(V.VERIFIED, "límites de la primitiva por los dos lados y cuadratura independiente", f"{mx.text(exacto)} ≈ {v:.12g}"),
            _grafica_area(integrando, var, low, high, v, 0.0), None)


def _diferencia_exacta(primitiva: mx.Expr, var: str, a: mx.Expr, b: mx.Expr,
                       decimal: float) -> mx.Expr | None:
    """``F(b) - F(a)`` simplified to a closed exact value, or ``None``.

    Accepted only when nothing transcendental is left except ``pi`` and radicals,
    and when it agrees with the decimal value to 1e-12.
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    try:
        diferencia = mx.Sub(mx.substitute(primitiva, var, b),
                            mx.substitute(primitiva, var, a))
        simple = trig_motor_reglas.simplify(P.to_expr(P.as_poly(pliega_constante(diferencia))))
    except Exception:  # noqa: BLE001
        return None
    if not _cerrado(simple):
        return None
    valor = mx.valor_real(simple, {})
    if valor is None or abs(valor - decimal) > 1e-12 * max(1.0, abs(decimal)):
        return None
    return simple






def _cerrado(e: mx.Expr) -> bool:
    """A closed exact constant: rationals, pi, radicals, and functions of those."""
    if isinstance(e, mx.Call):
        return all(_cerrado(a) for a in e.args)
    if isinstance(e, mx.Num):
        return True
    if isinstance(e, mx.Const):
        return e.name == "pi"
    if isinstance(e, mx.Root):
        return _cerrado(e.radicand)
    if isinstance(e, mx.Neg):
        return _cerrado(e.arg)
    if isinstance(e, mx.Pow):
        return _cerrado(e.base) and mx.exact_value(e.exponent) is not None
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return _cerrado(e.left) and _cerrado(e.right)
    return False


def _rechazo_sin_valor(integrando: mx.Expr, var: str, lo: float, hi: float, trace: Trace):
    """La negativa si el integrando no existe en ℝ en una parte de [lo, hi]; si existe, None."""
    hueco = _sin_valor(integrando, var, lo, hi)
    if hueco is None:
        return None
    mensaje = (f"el integrando no tiene valor real en una parte del intervalo (por ejemplo, en {var} = {hueco:.4g}): "
               "la integral no existe con números reales")
    trace.aviso("integral.dominio", mensaje)
    return (None, None, V.Seal(V.NUMERIC_ONLY, "no se puede calcular", mensaje), None, None)


def _fuera_del_dominio(integrando: mx.Expr, var: str, low: mx.Expr, high: mx.Expr, trace: Trace):
    """La negativa si el dominio deja fuera un trozo del intervalo.

    Va antes que la primitiva: √x·√x se simplifica a x y ln(x) − ln(2x) a −ln 2, y con x < 0 salía un número «verificado» de una función que ahí no existe."""
    from academic_core.domain.circuits.mathlab import dominio, inequaciones_resolucion

    a, b = mx.valor_real(low, {}), mx.valor_real(high, {})
    if a is None or b is None or (hueco := _sin_valor(integrando, var, min(a, b), max(a, b))) is None:
        return None
    try:
        dentro = inequaciones_resolucion.dominio(integrando, var).contiene(dominio.Punto(expresion=mx.Num(Fraction(hueco).limit_denominator(10**6))))
    except Exception:  # noqa: BLE001 - sin dominio no se niega nada: deciden los caminos de siempre
        return None
    return None if dentro else _rechazo_sin_valor(integrando, var, min(a, b), max(a, b), trace)


def _singularidad_en(integrando: mx.Expr, var: str, a: float, b: float,
                     trace: Trace):
    """A refusal when the integrand is unbounded somewhere on ``[a, b]``, else None.

    The old check probed 17 equally spaced points and missed every pole off that
    grid: ``∫_0^1 dx/(x - 1/10)`` came out 2.197 and ``∫_0^2 tan x`` 0.877, both
    divergent. The zeros of each denominator, of each ``cos`` inside a ``tan``, of
    each argument of ``ln``… are located instead (``continuidad``).
    """
    lo, hi = min(a, b), max(a, b)
    malos = K.puntos_singulares(integrando, var, lo, hi)
    if not malos:
        return None
    impropia = _impropia(integrando, var, a, b, malos, trace)
    if impropia is not None:
        return impropia
    punto = f"{malos[0]:.10g}"
    if (rechazo := _rechazo_sin_valor(integrando, var, lo, hi, trace)) is not None:
        return rechazo
    mensaje = (f"el integrando no está acotado (o no está definido) en {var} ≈ {punto}, "
               f"dentro de [{lo:.10g}, {hi:.10g}]: la integral es impropia y la regla "
               "de Barrow no se aplica, porque exige un integrando continuo en todo "
               "el intervalo")
    trace.aviso("integral.dominio", mensaje)
    return (None, None, V.Seal(V.NUMERIC_ONLY, "dominio", mensaje), None, None)


def _sin_valor(f: mx.Expr, var: str, lo: float, hi: float) -> float | None:
    """Un punto en medio de un trozo donde el integrando no es un número real, o None. Un solo punto suelto no cuenta."""
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return None
    vacios: list[float] = []
    for k in range(1, 200):
        x = lo + (hi - lo) * k / 200
        try:
            v = mx.valor_real(f, {var: x})
        except (ArithmeticError, ValueError):
            v = None
        if v is None:
            vacios.append(x)
        elif len(vacios) > 2:
            break
        else:
            vacios = []
    return vacios[len(vacios) // 2] if len(vacios) > 2 else None


def _suma_exacta_por_tramos(F: mx.Expr, var: str, puntos, decimal: float):
    """``Σ F(x1) - F(x0)`` exactly when every cut is a small rational, else None."""
    exactos = []
    for p in puntos:
        q = Fraction(p).limit_denominator(1000)
        if abs(float(q) - p) > 1e-12:
            return None
        exactos.append(mx.Num(q))
    total = None
    for a, b in zip(exactos, exactos[1:]):
        termino = mx.Sub(mx.substitute(F, var, b), mx.substitute(F, var, a))
        total = termino if total is None else mx.Add(total, termino)
    return _diferencia_exacta(mx.Sym("_t"), "_t", mx.ZERO, total, decimal)


def _raiz_real(e: mx.Expr) -> mx.Expr:
    """``u^(p/n)`` with ``n`` odd written as ``(n-th root of u)^p``, which is real.

    The integrand ``x^(1/3)`` is read as the real cube root, but the primitive
    that comes back from E0.1 keeps the power, and a power of a negative base
    evaluates on the complex principal branch: ∫_{-1}^{1} x^(-2/3) could not be
    evaluated at -1 (found 2026-10-06). The primitive is read like its integrand.
    """
    if isinstance(e, mx.Pow):
        base, exponente = _raiz_real(e.base), _raiz_real(e.exponent)
        r = mx.exact_value(exponente)
        if r is not None and Fraction(r).denominator % 2 == 1 and Fraction(r).denominator > 1:
            r = Fraction(r)
            return mx.Pow(mx.Root(r.denominator, base), mx.Num(Fraction(r.numerator)))
        return mx.Pow(base, exponente)
    if isinstance(e, mx.Neg):
        return mx.Neg(_raiz_real(e.arg))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_raiz_real(e.left), _raiz_real(e.right))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_raiz_real(a) for a in e.args))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _raiz_real(e.radicand))
    return e


def _tiende_a(F: mx.Expr, var: str, c: float, lado: int, objetivo: float) -> bool:
    """Whether F(c + lado·h) approaches ``objetivo`` monotonically as h → 0."""
    distancias = []
    for k in range(2, 16):
        x = c + lado * 10.0 ** (-k)
        if x == c:
            break
        v = mx.valor_real(F, {var: x})
        if v is None:
            return False
        distancias.append(abs(v - objetivo))
    if len(distancias) < 3:
        return False
    decrece = all(b <= a + 1e-15 for a, b in zip(distancias, distancias[1:]))
    return decrece and distancias[-1] < 1e-4 * max(1.0, abs(objetivo))


def _limite_lateral(F: mx.Expr, var: str, c: float, lado: int):
    """``("converge", valor, error)`` / ``("diverge", None, None)`` / ``None``.

    F at c + lado·10^-k, k = 2..9. Converging means every step at most 0.6 of the
    previous one; the last step bounds the rest. Diverging means |F| grows
    without the steps shrinking (ln|x| at 0 grows by ln 10 each time).
    """
    valores = []
    for k in range(2, 16):
        v = mx.valor_real(F, {var: c + lado * 10.0 ** (-k)})
        if v is None:
            return None
        valores.append(v)
    pasos = [abs(y - x) for x, y in zip(valores, valores[1:])]
    if all(b <= 0.6 * a + 1e-15 for a, b in zip(pasos, pasos[1:])):
        return "converge", valores[-1], pasos[-1] / 0.4 + 1e-15
    if abs(valores[-1]) > abs(valores[0]) and min(pasos[-3:]) > 1e-3 * max(1.0, abs(valores[0])):
        return "diverge", None, None
    return None


def _impropia(integrando: mx.Expr, var: str, a: float, b: float, singulares,
              trace: Trace):
    """An integral with singular points: its value if it converges, «diverge» if not.

    ∫_0^1 dx/sqrt(x) is 2 and ∫_0^1 ln x is -1; they used to be refused as
    «impropia». The interval is cut at each singular point, the primitive's
    one-sided limits are taken there, and the sum is checked against the
    quadrature. ``None`` when nothing can be established (no primitive, a limit
    that neither converges nor diverges): the caller then refuses as before.
    """
    from academic_core.domain.circuits.symbolic import integrate as I_
    from academic_core.domain.circuits.symbolic import steps as St

    try:
        _c, resultado, _i = I_.antiderivative(mx.to_symbolic(integrando), var, St.StepLog())
        F = _raiz_real(mx.from_symbolic(resultado))
    except Exception:  # noqa: BLE001
        return None
    signo = 1.0 if b >= a else -1.0
    lo, hi = min(a, b), max(a, b)
    puntos = sorted({lo, hi, *[c for c in singulares if lo <= c <= hi]})
    total, error = 0.0, 0.0
    todos_evaluables = True
    for x0, x1 in zip(puntos, puntos[1:]):
        extremos = []
        for c, lado in ((x0, 1), (x1, -1)):
            directo = mx.valor_real(F, {var: c})
            if directo is not None and _tiende_a(F, var, c, lado, directo):
                # F defined AT the point (2·sqrt(x) at 0) and approached from the
                # side: its value is the limit, exactly
                extremos.append(directo)
                continue
            todos_evaluables = False
            limite = _limite_lateral(F, var, c, lado)
            if limite is None:
                return None
            if limite[0] == "diverge":
                mensaje = (f"la integral es impropia en {var} ≈ {c:.10g} y DIVERGE: la "
                           "primitiva no tiene límite finito al acercarse a ese punto")
                trace.aviso("integral.diverge", mensaje)
                # el veredicto ES el resultado: «verificado» sin valor violaba el
                # contrato (validar_forma: «sin valor exacto ni aproximado»)
                return (f"diverge (impropia en {var} ≈ {c:.10g})", None,
                        V.Seal(V.VERIFIED, "integral impropia divergente", mensaje),
                        None, None)
            extremos.append(limite[1])
            error += limite[2]
        total += extremos[1] - extremos[0]
    total *= signo
    cuadratura, error_cuadratura = None, 0.0
    try:
        # piece by piece, cut at the singular points, so no piece has one inside
        piezas = [K.cuadratura(integrando, var, x0, x1, tolerancia=1e-12)
                  for x0, x1 in zip(puntos, puntos[1:])]
        if all(p is not None for p in piezas):
            cuadratura = signo * sum(p[0] for p in piezas)
            error_cuadratura = sum(p[1] for p in piezas)
    except Exception:  # noqa: BLE001
        pass
    # an endpoint singularity costs the quadrature digits; its own error estimate
    # is part of the comparison, or a right answer is called discrepant
    if cuadratura is not None and abs(cuadratura - total) > max(
            1e-6 * max(1, abs(total)), 10 * error, 100 * error_cuadratura):
        detalle = (f"límites de la primitiva: {total:.12g}; cuadratura: {cuadratura:.12g}; "
                   "no coinciden")
        trace.aviso("integral.discrepancia", detalle)
        return (None, complex(total), V.Seal(V.DISCREPANT, "integral impropia", detalle),
                None, error)
    if todos_evaluables:
        exacto = _suma_exacta_por_tramos(F, var, puntos, total * signo)
        if exacto is not None:
            exacto = exacto if signo > 0 else mx.Neg(exacto)
            racional = mx.exact_value(exacto)
            return (mx.num(racional) if racional is not None else exacto, complex(total),
                    V.Seal(V.VERIFIED, "integral impropia convergente, valor exacto",
                           mx.text(exacto)), None, None)
    trace.metodo(
        "integral.impropia",
        "integral impropia: límites laterales de la primitiva en los puntos singulares",
        why=("el integrando no está acotado en algún punto del intervalo; la integral "
             "existe si la primitiva tiene límite finito al acercarse a cada uno, y "
             "su valor es la suma por tramos de esos límites"),
        after=f"{total:.12g} con error {error:.2g}")
    grafica = None
    return (None, complex(total),
            V.Seal(V.NUMERIC_ONLY, "integral impropia convergente",
                   f"{total:.12g} con error {error:.2g}; contrastada con cuadratura"),
            grafica, max(error, 1e-12))


def _barrow_comprobado(integrando: mx.Expr, primitiva: mx.Expr, var: str,
                       a: float, b: float, valor: float, trace: Trace
                       ) -> tuple[float, bool, V.Seal | None]:
    """Barrow's value with the antiderivative's jumps removed, then checked.

    Returns ``(valor, corregido, sello_si_discrepa)``. Two things are done that
    Barrow's rule does not do by itself:

    * **the jumps of F.** The universal substitution yields ``atan(tan(x/2))``,
      an antiderivative on each interval between odd multiples of π and
      discontinuous at them; ``∫_0^{2π} sin(x)·sin(x)`` came out 0 instead of π.
      Each jump inside the interval is measured and subtracted.
    * **an independent second path.** An adaptive Gauss–Kronrod quadrature, which
      shares nothing with the symbolic route, has to agree; if it does not, the
      value is not shown as a result.
    """
    lo, hi = min(a, b), max(a, b)
    signo = 1.0 if b >= a else -1.0
    saltos = K.saltos(primitiva, integrando, var, lo, hi)
    corregido = bool(saltos)
    if saltos:
        total = sum(s.tamano for s in saltos)
        valor = valor - signo * total
        lista = ", ".join(f"{var} ≈ {s.punto:.10g} (salto {s.tamano:.10g})" for s in saltos)
        trace.aviso(
            "integral.saltos_de_la_primitiva",
            f"la primitiva es discontinua dentro del intervalo, en {lista}: es una "
            "primitiva en cada tramo, pero no en todo el intervalo, así que F(b) − F(a) "
            "no es la integral. Se aplica Barrow por tramos, descontando cada salto")
    cuadratura = K.cuadratura(integrando, var, lo, hi)
    if cuadratura is None:
        trace.aviso("integral.sin_contraste",
                    "la cuadratura independiente no convergió; el valor de Barrow no "
                    "se ha podido contrastar")
        return valor, corregido, None
    q, err = cuadratura
    q *= signo
    tolerancia = max(1e-8 * max(1.0, abs(q)), 100 * err)
    if abs(valor - q) > tolerancia:
        detalle = (f"Barrow da {valor:.12g} y la cuadratura de Gauss–Kronrod "
                   f"{q:.12g} (error estimado {err:.2g}); no coinciden, así que no se "
                   "da por bueno ninguno de los dos como resultado exacto")
        trace.aviso("integral.discrepancia", detalle)
        return q, corregido, V.Seal(V.DISCREPANT, "Barrow frente a cuadratura", detalle)
    trace.verificacion(
        "integral.cuadratura",
        "contraste con una cuadratura adaptativa de Gauss–Kronrod",
        before=f"Barrow: {valor:.12g}", after=f"cuadratura: {q:.12g} ± {err:.2g}",
        why=("la cuadratura no usa la primitiva ni ninguna simplificación, así que "
             "coincidir con ella no puede salir de un error compartido (§5.3)"))
    return valor, corregido, None


def _simpson(integrando: mx.Expr, var: str, a, b, trace: Trace) -> tuple[float, float] | None:
    """The numeric value of a definite integral without an exact antiderivative.

    Named for what it replaced. Composite Simpson with a Richardson estimate used
    to live here, and the «error acotado» it declared was an estimate that could
    be smaller than the real error — measured 2026-10-05 against mpmath at 30
    digits: ``∫_{-1}^{11} ln(3x²)`` declared 0.0046 for an error of 0.069, and
    ``∫_3^{12} e^(x²-1/2)`` half the real error. A bound that is sometimes smaller
    than the error is not a bound.

    Now: adaptive Gauss–Kronrod (7-15), with the interval cut at every point where
    a denominator, a logarithm's argument or a root's radicand vanishes — even an
    integrable singularity is a place where a fixed grid loses digits — and the
    declared error is the larger of the method's own estimate (×10) and the
    difference between two runs at independent tolerances.
    """
    lo, hi = float(a), float(b)
    if hi == lo:
        return 0.0, 0.0
    signo = 1.0 if hi > lo else -1.0
    lo, hi = min(lo, hi), max(lo, hi)
    cortes = sorted({c for g in K.peligros(integrando, var)
                     for c in K.ceros(g, var, lo, hi) if lo < c < hi})
    puntos = [lo, *cortes, hi]
    fina = gruesa = estimado = 0.0
    for x0, x1 in zip(puntos, puntos[1:]):
        uno = K.cuadratura(integrando, var, x0, x1, tolerancia=1e-13)
        dos = K.cuadratura(integrando, var, x0, x1, tolerancia=1e-8)
        if uno is None or dos is None:
            return None
        fina += uno[0]
        gruesa += dos[0]
        estimado += uno[1]
    error = max(10 * estimado, abs(fina - gruesa)) + 4e-16 * abs(fina)
    valor = signo * fina
    trace.metodo(
        "integral.simpson",
        "sin primitiva exacta, la integral se calcula con cuadratura adaptativa "
        "de Gauss–Kronrod",
        why=("no hay primitiva exacta que derivar, así que el teorema fundamental no "
             "aplica; la cuadratura adaptativa da el valor y una estimación de su "
             "error, que es lo que §5.4 pide en este caso. El intervalo se corta en "
             "cada punto donde se anula un denominador o el argumento de un "
             "logaritmo, porque ahí una malla fija pierde cifras"),
        alternatives=(
            ("Simpson compuesto con extrapolación de Richardson",
             "su estimación de error resultó menor que el error real en integrandos "
             "que crecen deprisa o tienen una singularidad integrable dentro"),
            ("trapecios", "el mismo problema, con más puntos para el mismo coste"),
        ),
        before=f"∫[{lo}, {hi}] {mx.text(integrando)} d{var}",
        after=f"{valor:.12g} con error {error:.3g}",
        latex=LX.une(
            (rf"\int_{{{lo:g}}}^{{{hi:g}}} {LX.latex_o_vacio(integrando)}\,\mathrm{{d}}"
             rf"{LX.latex_o_vacio(mx.Sym(var))}") if LX.latex_o_vacio(integrando) else "",
            rf"{valor:.12g} \pm {error:.3g}", sep=r"\;\approx\;"),
    )
    trace.hipotesis("simpson.continuidad",
                    "el integrando es continuo en el intervalo de integración, salvo "
                    "singularidades integrables en los puntos de corte",
                    "se comprueba antes buscando los ceros de cada denominador y "
                    "argumento peligroso")
    return valor, error


def _barrow(integrando: mx.Expr, var: str, a, b, trace: Trace,
            peticion: C.Peticion
            ) -> tuple[mx.Expr | None, complex | None, V.Seal,
                       C.Graph | None, float | None]:
    """Definite integral with rational limits: the exact value of F(b) − F(a).

    With exact rational limits the E0.1 engine evaluates the endpoints in exact
    arithmetic (``Fraction``), so the answer is exact and the seal can be
    ``verificado`` — no error bound is needed because there is none.
    """
    rechazo = _singularidad_en(integrando, var, float(a), float(b), trace)
    if rechazo is not None:
        return rechazo
    log = _e01_steps.StepLog()
    try:
        _F, diferencia, _idx = _e01_integrate.definite(
            mx.to_symbolic(integrando), var, Fraction(a), Fraction(b), log)
    except UnsupportedError as exc:
        if _primitiva_racional(integrando, var, Trace()) is not None:
            # E0.1 no la conoce pero el camino de fracciones simples sí (cúbicos,
            # factores mixtos): el camino general la evalúa y la contrasta
            return _A_CAMINO_GENERAL
        # No exact antiderivative: the honest answer is Simpson with its error
        # bound (§5.3, §5.4), not a bare refusal and not an invented fraction.
        trace.aviso("integral.sin_exacta", f"{C.NO_EXACT}: {exc}")
        aproximacion = _simpson(integrando, var, a, b, trace)
        if aproximacion is None:
            return (None, None, V.Seal(V.NUMERIC_ONLY, "sin valor", str(exc)),
                    None, None)
        valor, error = aproximacion
        sello = V.Seal(V.NUMERIC_ONLY, "cuadratura de Gauss–Kronrod con error estimado",
                       f"{valor:.12g} con error {error:.3g}")
        grafica = _grafica_area(integrando, var, mx.num(a), mx.num(b), valor, error)
        return None, complex(valor), sello, grafica, error
    except ValidationError as exc:
        # E0.1 refused at an END point (its evaluator cannot do 0^(3/2)), but the
        # integrand was already checked bounded on [a, b]: ∫_0^4 sqrt(x) is 16/3 and
        # returned nothing (found 2026-10-06). The general path evaluates F with the
        # multivariate engine, measures jumps and checks against the quadrature.
        trace.aviso("integral.dominio_e01", f"{exc}; se usa el camino general")
        return _A_CAMINO_GENERAL
    for step in log.steps:
        trace.regla(f"e01.{step.rule}", step.explanation or step.rule,
                    before=step.before, after=step.after, piece=step.substitution,
                    uses=step.uses, latex=E01.paso(step))
    # `definite` returns a Fraction when both endpoints are exact and a Decimal
    # otherwise; the branch decides the seal, so it is read here and not
    # pretended to be an expression.
    if isinstance(diferencia, Fraction):
        valor = mx.num(diferencia)
        metodo = "regla de Barrow con aritmética exacta"
        detalle = str(diferencia)
    else:
        valor = None
        error = abs(float(diferencia)) * 1e-15
        metodo = "regla de Barrow con aritmética decimal"
        detalle = f"{float(diferencia):.12g} con error {error:.3g}"
        trace.aviso("integral.decimal",
                    "los valores en los límites no son racionales: el resultado "
                    f"es decimal y se acota su error en {error:.3g}")
    trace.verificacion(
        "integral.barrow",
        "regla de Barrow sobre una primitiva exacta",
        before=mx.text(integrando), after=detalle,
        why=("con límites racionales, F(b) y F(a) se evalúan sin aproximación y la "
             "resta es exacta; si algún valor no es racional, se dice y se acota el error"),
    )
    comprobado, corregido, discrepa = _barrow_comprobado(
        integrando, mx.from_symbolic(_F), var, float(a), float(b), float(diferencia),
        trace)
    if discrepa is not None:
        grafica = _grafica_area(integrando, var, mx.num(a), mx.num(b), comprobado, 0.0)
        return None, complex(comprobado), discrepa, grafica, abs(comprobado) * 1e-9
    if corregido:
        # F jumped inside the interval: the exact F(b) - F(a) is NOT the integral,
        # so it cannot be shown as an exact value; the corrected one is decimal
        error = max(abs(comprobado) * 1e-9, 1e-12)
        sello = V.Seal(V.NUMERIC_ONLY, "Barrow por tramos, descontando los saltos "
                       "de la primitiva", f"{comprobado:.12g} con error {error:.3g}")
        grafica = _grafica_area(integrando, var, mx.num(a), mx.num(b), comprobado, error)
        return None, complex(comprobado), sello, grafica, error
    if not isinstance(diferencia, Fraction):
        exacto = _diferencia_exacta(mx.from_symbolic(_F), var, mx.num(a), mx.num(b),
                                    comprobado)
        if exacto is not None:
            # atan(1) - atan(-1) is pi/2, not 1.5707963267948966
            trace.verificacion(
                "integral.definida.exacta", "F(b) − F(a) se simplifica a un valor exacto",
                before=detalle, after=mx.text(exacto),
                why="el valor coincide con el decimal ya contrastado con la cuadratura")
            grafica = _grafica_area(integrando, var, mx.num(a), mx.num(b), comprobado, 0.0)
            racional = mx.exact_value(exacto)
            return (mx.num(racional) if racional is not None else exacto,
                    complex(comprobado),
                    V.Seal(V.VERIFIED, "Barrow con valores exactos en los límites",
                           mx.text(exacto)), grafica, None)
    sello = V.Seal(V.VERIFIED if isinstance(diferencia, Fraction) else V.NUMERIC_ONLY,
                   metodo, detalle)
    grafica = _grafica_area(integrando, var, mx.num(a), mx.num(b),
                            float(diferencia), 0.0)
    if isinstance(diferencia, Fraction):
        return valor, complex(float(diferencia)), sello, grafica, None
    return None, complex(float(diferencia)), sello, grafica, error


def _error_de_redondeo(valor: float) -> float:
    """Machine-level uncertainty of one evaluation, propagated."""
    return abs(valor) * 2.3e-16


def _grafica_primitiva(integrando: mx.Expr, primitiva: mx.Expr,
                       var: str) -> C.Graph:
    from academic_core.domain.circuits.mathlab import muestreo_curva as MC

    return C.Graph(
        series=(
            MC.serie(f"f(x) = {mx.pretty(integrando)}", integrando, var, *MC.ALCANCE),
            MC.serie(f"F(x) = {mx.pretty(primitiva)}", primitiva, var, *MC.ALCANCE),
        ),
        x_label=var, y_label="y",
        description=f"el integrando {mx.pretty(integrando)} y su primitiva "
                    f"{mx.pretty(primitiva)}",
    )


def _grafica_area(integrando: mx.Expr, var: str, low, high,
                  valor: float, error: float) -> C.Graph:
    """The integrand, the region and its area (§6)."""
    from academic_core.domain.circuits.mathlab import muestreo_curva as MC

    lo, hi = mx.evaluate(low, {}), mx.evaluate(high, {})
    series: tuple[C.Serie, ...] = ()
    if lo is not None and hi is not None:
        left, right = min(lo.real, hi.real), max(lo.real, hi.real)
        if left < right and right - left < float("inf"):
            series = (MC.serie(f"y = {mx.pretty(integrando)}", integrando, var, left, right),)
    return C.Graph(
        series=series,
        x_label=var, y_label="y",
        description=(f"la región bajo {mx.pretty(integrando)} entre {mx.text(low)} y "
                     f"{mx.text(high)}; la integral definida vale {valor:.6g} "
                     f"con error {error:.3g}"),
    )


def _multiple(peticion: C.Peticion) -> C.Resultado:
    """ML-6: integración múltiple.

    ``{"calculo": "iterada"|"coordenadas"|"cambio_orden"|"masa"|"centro_masas"|
    "leibniz"|"cambio_variables",
    "expr", "limites": [[var, desde, hasta], ...] (de dentro hacia fuera; ±∞ con
    "oo"), "transformacion": {"x": X(u, v), ...}, "x", "t", "a", "b", "t0",
    "sistema": "polares"|"cilindricas"|"esfericas", y para cambio_orden
    "x", "a", "b", "y", "g1", "g2"}``.
    """
    from academic_core.domain.circuits.mathlab import (
        multiple_aplicaciones,
        multiple_cambio_orden,
        multiple_cambio_variables,
        multiple_iterada_coordenadas,
    )

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: iterada, "
                      "coordenadas, cambio_orden, masa, centro_masas, leibniz, "
                      "cambio_variables")
    calculo = str(e["calculo"])
    trace = Trace()
    sistema = str(e.get("sistema", "cartesianas"))
    expr = e.get("expr", e.get("densidad", "1"))

    def _lims():
        L = e.get("limites")
        if not isinstance(L, list) or not L:
            raise C.error("BAD_INPUT", f"falta 'limites' [[var, desde, hasta], ...] para «{calculo}»")
        return L
    resultados = []
    region = e.get("region")
    if isinstance(region, dict) and "desigualdades" in region and "limites" not in e:
        # región transcrita del enunciado: el motor deduce los límites (en
        # cilíndricas si es de revolución) y no el test (regla 11)
        from academic_core.domain.circuits.mathlab import vectorial_cuadricas

        R = vectorial_cuadricas.region_revolucion(region["desigualdades"], trace)
        e = {**e, "limites": R["limites"]}
        sistema = "cilindricas"
        if calculo == "iterada":
            calculo = "coordenadas"
    if calculo == "iterada":
        params = e.get("parametros")
        if params is not None and (not isinstance(params, (list, tuple))
                                   or not all(isinstance(p, str) for p in params)):
            raise C.error("BAD_INPUT", "'parametros' es una lista de nombres, p. ej. "
                          "[\"a\", \"b\", \"c\"] (constantes positivas)")
        r = multiple_iterada_coordenadas.iterada(expr, _lims(), trace, parametros=params)
        texto, resultados = r.texto(), [r]
    elif calculo == "triangulo":
        from academic_core.domain.circuits.mathlab import integral_triangulo

        r = integral_triangulo.integra(expr, e.get("vertices"), trace)
        texto, resultados = r.texto(), [r]
    elif calculo == "coordenadas":
        r = multiple_iterada_coordenadas.en_coordenadas(expr, sistema, _lims(), trace)
        texto, resultados = r.texto(), [r]
    elif calculo == "masa":
        r = multiple_aplicaciones.masa(expr, _lims(), sistema, trace)
        texto, resultados = "M = " + r.texto(), [r]
    elif calculo == "centro_masas":
        M, cs = multiple_aplicaciones.centro_masas(expr, _lims(), sistema, trace)
        texto = "M = " + M.texto() + "; centro = (" + ", ".join(c.texto() for c in cs) + ")"
        resultados = [M, *cs]
    elif calculo == "leibniz":
        faltan = [k for k in ("x", "t", "a", "b") if k not in e]
        if faltan:
            raise C.error("BAD_INPUT", f"faltan {', '.join(faltan)} para «leibniz»")
        r = multiple_aplicaciones.leibniz(expr, str(e["x"]), str(e["t"]), e["a"], e["b"], e.get("t0"), trace)
        if r.verificado:
            sello = V.Seal(V.VERIFIED, "regla de Leibniz y derivada de G(t) = ∫f dx "
                           "coinciden", r.texto())
        else:
            sello = V.Seal(V.NUMERIC_ONLY, "un solo camino exacto (o numérico con "
                           "diferencias centradas)", r.texto())
        return _finalizar(peticion, trace, r.texto(), aproximado=r.valor, sello=sello)
    elif calculo == "cambio_variables":
        if not isinstance(e.get("transformacion"), dict):
            raise C.error("BAD_INPUT", "falta 'transformacion' {'x': X(u, v), 'y': Y(u, v)}")
        r = multiple_cambio_variables.cambio_variables(expr, e["transformacion"], _lims(), trace)
        texto, resultados = r.texto(), [r]
    elif calculo == "cambio_orden":
        faltan = [k for k in ("x", "a", "b", "y", "g1", "g2") if k not in e]
        if faltan:
            raise C.error("BAD_INPUT", f"faltan {', '.join(faltan)} para «cambio_orden»")
        franjas, orig, nuevo = multiple_cambio_orden.cambio_orden(expr, str(e["x"]), e["a"], e["b"], str(e["y"]),
                                               e["g1"], e["g2"], trace)
        texto = (" ∪ ".join("{" + fr.texto(str(e["x"]), str(e["y"])) + "}" for fr in franjas)
                 + f"; valor = {nuevo.texto() if nuevo.exacto is not None else orig.texto()}")
        resultados = [orig if nuevo.exacto is None else nuevo]
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    if all(r.exacto is not None for r in resultados):
        sello = V.Seal(V.VERIFIED, "primitivas comprobadas derivando y cuadratura tanh-sinh "
                       "independiente", texto)
        aprox = resultados[0].numerico
        return _finalizar(peticion, trace, texto,
                          aproximado=aprox if math.isfinite(aprox) else None, sello=sello)
    sello = V.Seal(V.NUMERIC_ONLY, "cuadratura tanh-sinh anidada", texto)
    errores = [r.error_rel for r in resultados if getattr(r, "error_rel", None) is not None]
    avisos = ["sin primitiva exacta en algún paso: valor numérico"]
    if errores:
        avisos.append(f"error relativo estimado ≈ {max(errores):.1e} (orientativo)")
    return _finalizar(peticion, trace, texto, aproximado=resultados[0].numerico, sello=sello,
                      avisos=tuple(avisos))


def _calc_impropia(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T10): ``{"expr": "x^a/(1+x^2)", "a": "0", "b": "oo", "parametro": "a"}``."""
    from academic_core.domain.circuits.mathlab import impropia_convergencia_valor
    from academic_core.domain.circuits.mathlab import impropia_numerica
    from academic_core.domain.circuits.mathlab import impropia_parametro

    e = peticion.entrada
    if not isinstance(e, dict) or "a" not in e or "b" not in e:
        raise C.error("BAD_INPUT", "se espera {'expr': ..., 'a': ..., 'b': ...}")
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x")
    a, b = str(e["a"]), str(e["b"])
    if not e.get("parametro") and (_es_infinito(a) or _es_infinito(b)) and (mx.variables(f) - {var} or any(mx.variables(mx.parse(p)) for p in (a, b) if not _es_infinito(p))):
        if any(var in mx.variables(mx.parse(p)) for p in (a, b) if not _es_infinito(p)):
            raise C.error("BAD_INPUT", f"un extremo lleva {var}, la variable de la integral: no es un número")
        hecho = _impropia_con_letras(peticion, f, var, a, b)
        if hecho is not None:
            return hecho
        if not mx.variables(f) - {var}:
            raise C.unsupported(f"{C.NO_EXACT}: con una letra en el extremo solo salen las que tienen una primitiva que se queda en un valor en el infinito")
        raise C.unsupported(f"{C.NO_EXACT}: con letras solo salen las que tienen una primitiva que se queda en un valor en el infinito, con las letras positivas; dales un número para saber si converge")
    def _ext(x, que):
        if x.strip().replace("−", "-").lstrip("+-") in ("oo", "inf", "∞"):
            return x
        return mx.text(_real_exacto(x, que))
    a, b = _ext(a, "el extremo a"), _ext(b, "el extremo b")
    trace = Trace()
    alfa = e.get("parametro")
    _una_variable(f, var, "el integrando") if not alfa else _una_variable(
        mx.substitute(f, str(alfa), mx.ONE), var, "el integrando")
    if alfa:
        r = impropia_parametro.con_parametro(f, var, a, b, str(alfa), trace)
        sello = V.Seal(V.NUMERIC_ONLY, "criterio de comparación exacto en cada valor del barrido",
                       "fronteras comprobadas exactamente en el valor y a ambos lados")
        return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello,
                          avisos=(f"barrido de {alfa} en [{r.rango[0]}, {r.rango[1]}]",))
    trace.metodo("impropia.comparacion", "criterio de comparación en el límite",
                 why="el término principal cerca de cada punto impropio decide: e^(qw), w^p "
                     "y las integrales de Bertrand son las referencias")
    # cos x/(1 + x²), sen x/x, x³/(eˣ − 1): valor exacto por residuos o por series, contrastado con la cuadratura
    from academic_core.domain.circuits.mathlab import impropias_exactas

    intento = Trace()
    exacta = impropias_exactas.valor(f, var, a, b, intento)
    if exacta is not None:
        numero = None
        try:
            if impropia_convergencia_valor.convergencia(f, var, a, b, trace, con_valor=False).converge:
                numero = impropia_numerica.valor_numerico(f, var, a, b)
        except UnsupportedError:                                       # sen²x/x², (1 − cos x)/x²: el criterio de comparación no basta, y converge por oscilar
            periodo = impropias_exactas.periodo(f, var)
            numero = impropias_exactas.por_periodos(f, var, a.strip() == "0", periodo) if periodo else None
        except (AcademicCoreError, ArithmeticError, ValueError):
            pass
        v = mx.valor_real(exacta, {}) if numero is not None else None
        if v is not None and numero[1] <= 1e-6 and abs(v - numero[0]) <= 1e-7 * max(1.0, abs(v)):
            trace.steps.extend(intento.steps)
            detalle = f"cuadratura {numero[0]:.10g} frente a {float(v):.10g}"
            trace.verificacion("impropia.cuadratura", detalle)
            return _finalizar(peticion, trace, f"converge y vale {mx.pretty(exacta)}", aproximado=float(v),
                              sello=V.Seal(V.VERIFIED, "valor exacto contrastado con una cuadratura independiente", detalle))
        trace = Trace()
    r = impropia_convergencia_valor.convergencia(f, var, a, b, trace)
    if r.valor is None:
        texto = r.texto()
        aprox = cota = None
        if r.converge:
            # converge sin primitiva elemental (x/(eˣ − 1), sin x/x²): el número, con su
            # error estimado, en lugar de solo «converge» (auditoría 2026-10-12)
            try:
                num = impropia_numerica.valor_numerico(f, var, a, b)
            except Exception:  # noqa: BLE001 - sin número se dice solo que converge
                num = None
            if num is not None and math.isfinite(num[0]) and \
                    num[1] <= 1e-6 * max(1.0, abs(num[0])):
                aprox, cota = num
                texto = f"converge y vale ≈ {aprox:.12g} (error estimado ≤ {cota:.1g})"
                trace.regla("impropia.numerica", texto,
                            why="sin primitiva elemental: cuadratura doble exponencial "
                                "(o semiperiodos con ε de Wynn si oscila), y el cambio al "
                                "refinar estima el error")
        sello = V.Seal(V.VERIFIED, "comparación en el límite (exacta)", r.texto()) \
            if aprox is None else V.Seal(V.NUMERIC_ONLY, "convergencia exacta; valor por "
                                         "cuadratura", texto)
        return _finalizar(peticion, trace, texto, aproximado=aprox, error=cota, sello=sello)
    ok, detalle = impropia_convergencia_valor.comprobacion_numerica(f, var, a, b, r.valor)
    trace.verificacion("impropia.cuadratura", detalle)
    if ok is None:
        sello = V.Seal(V.NUMERIC_ONLY, "valor por Barrow con límites exactos", detalle)
    elif ok:
        sello = V.Seal(V.VERIFIED, "Barrow con límites exactos y cuadratura tanh-sinh", detalle)
    else:
        sello = V.Seal(V.DISCREPANT, "cuadratura tanh-sinh", detalle)
    return _finalizar(peticion, trace, _vale_en_corto(r), aproximado=mx.evaluate(r.valor), sello=sello)


def _vale_en_corto(r) -> str:
    """«converge y vale …» con el número recogido, si recogido vale lo mismo."""
    from academic_core.domain.circuits.mathlab import integral_con_angulo_medio

    try:
        corto = integral_con_angulo_medio._corto(r.valor)
        iguales = abs(float(mx.valor_real(corto, {})) - float(mx.valor_real(r.valor, {}))) <= 1e-12 * max(1.0, abs(float(mx.valor_real(corto, {}))))
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
        return r.texto()
    return f"converge y vale {mx.pretty(corto)}" if iguales else r.texto()


C.registrar("integrar", _integrar)
C.registrar("impropia", _calc_impropia)
C.registrar("multiple", _multiple)
