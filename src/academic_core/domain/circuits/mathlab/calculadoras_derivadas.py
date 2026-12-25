# SPDX-License-Identifier: MIT
"""Calculadoras de derivar, gradiente, simplificar, transformar y modular, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_derivadas.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: derivar, gradiente, simplificar, transformar, modular, racional.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expresion_de,
    _finalizar,
    _objetivo_declarado,
    _presentable,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.derivada_presentada import en_clase
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _de_orden_n(peticion: C.Peticion, expr: mx.Expr, var: str) -> C.Resultado:
    """``{"expr": "exp(2*x)", "orden": "n"}``: la fórmula de la derivada de orden n."""
    from academic_core.domain.circuits.mathlab import derivada_enesima

    trace = Trace()
    r = derivada_enesima.deriva(expr, var, trace)
    out = {"Derivada de orden n": r.expr} | ({"Vale para": f"n ≥ {r.desde}"} if r.desde else {})
    sello = V.Seal(V.VERIFIED, "derivando de verdad seis veces seguidas", f"la fórmula coincide en {r.puntos} valores") if r.puntos else V.Seal(V.NUMERIC_ONLY, "sin puntos donde comprobarla", "")
    return _finalizar(peticion, trace, out, aproximado=None, sello=sello)


@con_discrepancia
def _derivar(peticion: C.Peticion) -> C.Resultado:
    if isinstance(peticion.entrada, dict) and peticion.entrada.get("calculo") == "ritmos":
        from academic_core.domain.circuits.mathlab import ritmos_relacionados

        trace = Trace()
        filas = ritmos_relacionados.calcula(peticion.entrada, trace)
        return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED, "moviendo la letra un poco a cada lado, sin derivar", ""))
    expr = _expresion_de(peticion.entrada, "expr", "expresion", "f")
    entrada = peticion.entrada
    variables = entrada.get("var") if isinstance(entrada, dict) else None
    trace = Trace()
    names = sorted(mx.variables(expr))
    if variables is None and not names:
        # una constante («9^9^9^9», «π»): su derivada es 0 respecto de cualquier variable
        variables = "x"
    if variables is None:
        if len(names) != 1:
            raise C.error(
                "AMBIGUOUS",
                f"«{mx.pretty(expr)}» depende de {', '.join(names)}: "
                "indica con «var» de qué variable es la derivada",
            )
        variables = names[0]
    if isinstance(entrada, dict) and entrada.get("condicion"):
        from academic_core.domain.circuits.mathlab import derivada_en_un_punto

        letra = str(entrada.get("letra") or next((v for v in names if v != variables), ""))
        orden = int(str(entrada.get("orden") or 1)) if str(entrada.get("orden") or 1).isdigit() else 0
        vale, filas = derivada_en_un_punto.para_que(expr, str(variables), _expresion_de(str(entrada.get("punto", "0")), "expr"), orden, str(entrada["condicion"]), letra, trace)
        return _finalizar(peticion, trace, filas | {f"f{'′' * orden}({entrada.get('punto', '0')})": mx.pretty(vale)}, aproximado=None, sello=V.Seal(V.VERIFIED, "la derivada medida con números en la letra", ""))
    if isinstance(entrada, dict) and entrada.get("tangente"):
        from academic_core.domain.circuits.mathlab import valores_de_una_letra

        letra = str(entrada.get("letra") or next((v for v in names if v != variables), "b"))
        sale = valores_de_una_letra.tangente(expr, _expresion_de(re.sub(r"^\s*y\s*=", "", str(entrada["tangente"])), "expr"), str(variables), letra, trace)
        return _finalizar(peticion, trace, {f"{letra} = {v}": f"se tocan en ({x}, {y})" for v, x, y in sale} or f"Ningún valor de {letra}", aproximado=None, sello=V.Seal(V.VERIFIED, "valor y pendiente en cada punto" if sale else "el sistema no tiene solución", ""))
    if isinstance(entrada, dict) and (recta := entrada.get("paralela") or entrada.get("perpendicular")):
        k = D.differentiate(_expresion_de(re.sub(r"^\s*y\s*=", "", str(recta)), "expr"), str(variables))
        if str(variables) in mx.variables(k):
            raise C.error("BAD_INPUT", f"«{recta}» no es una recta")
        if entrada.get("perpendicular"):
            if mx.exact_value(k) == 0:
                raise C.unsupported("la recta es horizontal: la tangente tendría que ser vertical")
            k = mx.Neg(mx.Div(mx.Num(Fraction(1)), k))
        k = mx.Num(v) if isinstance(v := mx.exact_value(k), Fraction) else k
        trace.regla("puntos.recta", f"La tangente tiene que llevar pendiente {mx.pretty(k)}")
        entrada = {**entrada, "pendiente": mx.text(k)}
    if isinstance(entrada, dict) and entrada.get("pendiente") not in (None, ""):
        from academic_core.domain.circuits.mathlab import valores_de_una_letra

        k = mx.parse(str(entrada["pendiente"]))
        if (mx.variables(expr) | mx.variables(k)) - {str(variables)}:
            filas, _avisos = valores_de_una_letra.con_pendiente_y_letras(expr, str(variables), k, trace)
            return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED, "la derivada en cada punto, con números en las letras", ""))
        puntos = valores_de_una_letra.con_pendiente(expr, str(variables), mx.parse(str(entrada["pendiente"])), trace)
        return _finalizar(peticion, trace, {f"({x}, {y})": f"tangente {recta}" for x, y, recta in puntos} or "Ningún punto", aproximado=None, sello=V.Seal(V.VERIFIED, "la derivada en cada punto" if puntos else "la derivada no llega a ese valor", ""))
    if isinstance(entrada, dict) and str(entrada.get("orden") or "").strip() in ("n", "N", "m", "k"):
        return _de_orden_n(peticion, expr, str(variables))
    if isinstance(variables, (list, tuple)) or (isinstance(entrada, dict) and entrada.get("orden")):
        # ∂²f/∂x∂y con "var": ["x", "y"], o f⁽ⁿ⁾ con "orden": n (auditoría 2026-10-13)
        lista = list(variables) if isinstance(variables, (list, tuple)) else \
            [variables] * int(entrada.get("orden"))
        if not lista or len(lista) > 12:
            raise C.error("BAD_INPUT", "entre 1 y 12 derivaciones")
        actual = expr
        for i, v in enumerate(lista):
            previa = actual
            actual = en_clase(_presentable(D.differentiate(actual, str(v), trace), trace, profunda=True), str(v))
            sello = D.verify_derivative(previa, actual, str(v))
            if sello.verdict == V.DISCREPANT:
                break
        _objetivo_declarado(trace, "derivar")
        if not isinstance(variables, (list, tuple)) and entrada.get("punto") is not None:
            return _finalizar(peticion, trace, _de_orden_en_un_punto(expr, actual, str(variables), len(lista), str(entrada["punto"]), trace), aproximado=None, sello=sello)
        return _finalizar(peticion, trace, actual, aproximado=mx.evaluate(actual), sello=sello)
    derivada = D.differentiate(expr, variables, trace)
    sello = D.verify_derivative(expr, derivada, variables)
    _objetivo_declarado(trace, "derivar")
    derivada = _iguales_fuera(en_clase(_presentable(derivada, trace, profunda=True), str(variables)))
    grafica = _grafica_derivada(expr, derivada, variables)
    if isinstance(entrada, dict) and entrada.get("punto") is not None and set(names) <= {variables} and not _con_letras(str(entrada["punto"])):
        filas = _en_un_punto(expr, derivada, str(variables), str(entrada["punto"]), trace)
        if (pide := str(entrada.get("pide") or "")) in filas:
            filas = {pide: filas[pide]} | filas
        return _finalizar(peticion, trace, filas, aproximado=None, sello=sello, grafica=grafica)
    if isinstance(entrada, dict) and entrada.get("punto") is not None:
        return _finalizar(peticion, trace, _en_un_punto_con_letras(expr, derivada, str(variables), str(entrada["punto"]), trace), aproximado=None, sello=sello)
    return _finalizar(peticion, trace, derivada, aproximado=mx.evaluate(derivada),
                      sello=sello, grafica=grafica)




def _con_letras(texto: str) -> bool:
    try:
        return bool(mx.variables(mx.parse(texto)))
    except (UnsupportedError, ValidationError):
        return False


def _en_un_punto_con_letras(f: mx.Expr, df: mx.Expr, var: str, punto: str, trace: Trace) -> dict:
    """La tangente a a·x² en x = b: y = 2ab·x − ab²."""
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable

    a = mx.parse(punto)
    if var in mx.variables(a):
        raise C.error("BAD_INPUT", f"el punto no puede llevar la variable {var}")
    alto, m = (presentable(limpio(mvexpr_walk.substitute(g, var, a))) for g in (f, df))
    donde = mx.pretty(a)
    trace.regla("derivar.en_un_punto", f"Se pone {var} = {donde} en la función y en su derivada", after=f"f({donde}) = {mx.pretty(alto)}, f'({donde}) = {mx.pretty(m)}", why="la derivada en el punto es la pendiente de la recta tangente")

    def recta(k: mx.Expr) -> str:
        n = presentable(limpio(mx.Sub(alto, presentable(limpio(mx.Mul(k, a))))))
        if mx.exact_value(k) == 0:
            return f"y = {mx.pretty(n)}"
        subida = mx.Neg(mx.Mul(k.arg, mx.Sym(var))) if isinstance(k, mx.Neg) else mx.Mul(k, mx.Sym(var))
        if mx.exact_value(n) == 0:
            return f"y = {mx.pretty(subida)}"
        return f"y = {mx.pretty(mx.Sub(subida, n.arg) if isinstance(n, mx.Neg) else mx.Add(subida, n))}".replace("+ -", "- ")

    fuera = {"Derivada": mx.pretty(df), f"Derivada en {var} = {donde}": mx.pretty(m), "Recta tangente": recta(m)}
    trace.regla("derivar.tangente", "Recta tangente: y = f(a) + f'(a)·(x − a)", after=fuera["Recta tangente"], why="pasa por el punto y tiene su misma pendiente")
    if mx.exact_value(m) == 0:
        return {**fuera, "Recta normal": f"{var} = {donde}"}
    return {**fuera, "Recta normal": recta(presentable(limpio(mx.Neg(mx.Div(mx.ONE, m)))))}


def _de_orden_en_un_punto(f: mx.Expr, dn: mx.Expr, var: str, orden: int, punto: str, trace: Trace) -> dict:
    """f″(2): la derivada de ese orden y lo que vale ahí; medida además con números hasta el orden 4."""
    from academic_core.domain.circuits.mathlab import derivada_en_un_punto as DP
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
    from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio

    a = mx.parse(punto)
    if var in mx.variables(a):
        raise C.error("BAD_INPUT", f"el punto no puede llevar la variable {var}")
    donde, raya = mx.pretty(a), "'" * orden if orden < 4 else f"⁽{str(orden).translate(str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹'))}⁾"
    exacta = mvexpr_walk.substitute(dn, var, a)
    if mx.variables(exacta) or mx.variables(f) - {var}:
        vale = presentable(limpio(exacta))
    else:
        x = mx.valor_real(a, {})
        if x is None or mx.valor_real(f, {var: x}) is None:
            raise C.error("BAD_INPUT", f"en {var} = {donde} la función no existe")
        v = mx.valor_real(dn, {var: x})
        if v is None:
            raise C.unsupported(f"en {var} = {donde} la derivada no existe o es infinita")
        medida, fina = (DP._medida(f, var, x, {}, orden, k) if orden <= DP.MAX_ORDEN else None for k in (1.0, 0.5))
        if medida is not None and fina is not None and abs(medida - fina) < 1e-3 * max(1.0, abs(fina)) and abs(fina - v) > 1e-2 * max(1.0, abs(v)):      # si las dos medidas no se parecen, no dicen nada
            raise C.error("DISCREPANT", f"la derivada en el punto da {v}, y medida con diferencias, {medida}")
        vale = _limpio(exacta)
    trace.regla("derivar.en_un_punto", f"Se pone {var} = {donde} en la derivada", after=f"f{raya}({donde}) = {mx.pretty(vale)}", why="la derivada en el punto es el valor de la derivada ahí")
    return {f"f{raya}({donde})": mx.pretty(vale), f"f{raya}({var})": mx.pretty(dn)}


def _en_un_punto(f: mx.Expr, df: mx.Expr, var: str, punto: str, trace: Trace) -> dict:
    """La derivada en un punto, y las rectas tangente y normal ahí."""
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    from academic_core.domain.circuits.mathlab.calculadoras_base import _real_exacto
    from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio

    a = _real_exacto(punto, "el punto")
    x = mx.valor_real(a, {})
    y0, m = (mx.valor_real(g, {var: x}) for g in (f, df))
    donde = mx.pretty(a)
    if y0 is None:
        raise C.error("BAD_INPUT", f"en {var} = {donde} la función no existe: no hay recta tangente")
    if m is None:
        raise C.unsupported(f"en {var} = {donde} la derivada no existe o es infinita")
    alto, pendiente = (_limpio(mvexpr_walk.substitute(g, var, a)) for g in (f, df))
    trace.regla("derivar.en_un_punto", f"Se pone {var} = {donde} en la función y en su derivada", after=f"f({donde}) = {mx.pretty(alto)}, f'({donde}) = {mx.pretty(pendiente)}", why="la derivada en el punto es la pendiente de la recta tangente")

    def recta(k: mx.Expr, menos: bool = False) -> str:
        """y = ±k·x + n, por (a, f(a))."""
        subida = mx.Mul(k, a)
        n = _limpio((mx.Add if menos else mx.Sub)(alto, subida))
        if mx.exact_value(k) == 0:
            return f"y = {mx.pretty(n)}"
        inclinada = mx.pretty(_limpio(mx.Mul(mx.Neg(k) if menos else k, mx.Sym(var))))
        if mx.exact_value(n) == 0:
            return f"y = {inclinada}"
        if (mx.valor_real(n, {}) or 0) >= 0:
            return f"y = {inclinada} + {mx.pretty(n)}"
        resta = _limpio(mx.Neg(n))
        t = mx.pretty(resta)
        return f"y = {inclinada} - " + (f"({t})" if isinstance(resta, (mx.Add, mx.Sub)) else t)

    trace.regla("derivar.tangente", "Recta tangente: y = f(a) + f'(a)·(x − a)", after=recta(pendiente), why="pasa por el punto y tiene su misma pendiente")
    cero = abs(m) < 1e-12
    return {"Derivada": mx.pretty(df), f"Derivada en {var} = {donde}": mx.pretty(pendiente), "Recta tangente": recta(pendiente),
            "Recta normal": f"{var} = {donde}" if cero else recta(_limpio(mx.Div(mx.ONE, pendiente)), menos=True)}


def _grafica_derivada(f: mx.Expr, df: mx.Expr, var: str) -> C.Graph:
    """Function and derivative on the same axes (§6: «función y derivada»)."""
    from academic_core.domain.circuits.mathlab import muestreo_curva as MC

    return C.Graph(
        series=(
            MC.serie(f"y = {mx.pretty(f)}", f, var, *MC.ALCANCE),
            MC.serie(f"y' = {mx.pretty(df)}", df, var, *MC.ALCANCE),
        ),
        x_label=var,
        y_label="y",
        description=(
            f"la función {mx.pretty(f)} y su derivada {mx.pretty(df)} "
            f"respecto a {var}, en el mismo sistema de ejes"
        ),
    )




# ---------------------------------------------------------------------------
# gradiente
# ---------------------------------------------------------------------------


def _gradiente(peticion: C.Peticion) -> C.Resultado:
    expr = _expresion_de(peticion.entrada, "expr", "expresion", "f")
    if not mx.variables(expr):
        raise C.error("BAD_INPUT", f"«{mx.text(expr)}» no tiene variables: su gradiente no "
                                   "está definido respecto de nada (es el vector nulo en "
                                   "cualquier espacio que se elija)")
    trace = Trace()
    pedidas = peticion.entrada.get("vars") if isinstance(peticion.entrada, dict) else None
    if pedidas and not set(map(str, pedidas)) & mx.variables(expr):
        raise C.error("BAD_INPUT", f"la función no depende de {', '.join(map(str, pedidas))}")
    grad = D.gradient(expr, trace, [str(v) for v in pedidas] if pedidas else None)
    sellos = {k: D.verify_derivative(expr, v, k) for k, v in grad.items()}
    peor = max(sellos.values(), key=lambda s: {"discrepa": 2, "solo_numerico": 1,
                                                "verificado": 0}[s.verdict])
    if len(mx.variables(expr)) > 1:
        # A partial derivative of a several-variable expression has no
        # single-variable exact path here, so each component is *substituted*
        # to reduce it to one variable and then checked exactly. This is the
        # §5.3 rule "verificar por un camino independiente", done properly
        # instead of settling for a weaker numeric seal.
        exactos = {}
        for name, partial in grad.items():
            uno = _reduce_to_one_variable(expr, partial, name)
            if uno is None:
                exactos[name] = sellos[name]
                continue
            exactos[name] = D.verify_derivative(uno[0], uno[1], name)
        peor_exacto = max(exactos.values(), key=lambda s: {"discrepa": 2, "solo_numerico": 1,
                                                           "verificado": 0}[s.verdict])
        if peor_exacto.verdict == V.VERIFIED or peor.verdict != V.VERIFIED:
            peor = peor_exacto
    grad = {k: en_clase(_presentable(v, trace), k) for k, v in grad.items()}
    punto = peticion.entrada.get("punto") if isinstance(peticion.entrada, dict) else None
    if punto:
        filas = _gradiente_en(expr, grad, punto, trace)
        if isinstance(peticion.entrada, dict) and (pide := str(peticion.entrada.get("pide") or "")) in filas:      # lo que se pide, lo primero
            filas = {pide: filas[pide]} | filas
        return _finalizar(peticion, trace, filas, sello=peor)
    return _finalizar(peticion, trace, grad, sello=peor)


def _gradiente_en(expr: mx.Expr, grad: dict[str, mx.Expr], punto: object, trace: Trace) -> dict[str, str]:
    """El gradiente en un punto, con lo que más crece la función ahí; y con dos variables, el plano tangente."""
    nombres = list(grad)
    if isinstance(punto, (list, tuple)) and len(punto) == len(nombres):
        punto = dict(zip(nombres, punto))
    if not isinstance(punto, dict) or set(nombres) - set(punto):
        raise C.error("BAD_INPUT", f"el punto necesita un valor para cada variable: {', '.join(nombres)}")

    def en(e: mx.Expr) -> mx.Expr:
        for n in nombres:
            e = mx.substitute(e, n, mx.parse(str(punto[n])))
        e = _presentable(e, Trace(), profunda=True)
        if mx.variables(e) or mx.evaluate(e) is None:
            raise C.error("BAD_INPUT", "la función o su gradiente no existen en ese punto")
        return e
    valores = [en(g) for g in grad.values()]
    escritos = ", ".join(mx.pretty(v) for v in valores)
    trace.regla("gradiente.punto", f"Se sustituye el punto: ({escritos})")
    norma = _presentable(mx.Root(2, _suma_de([mx.Mul(v, v) for v in valores])), Trace(), profunda=True)
    out = {k: g for k, g in grad.items()} | {"Gradiente en el punto": f"({escritos})", "Derivada direccional máxima": norma}
    if len(nombres) == 2 and "z" not in nombres:
        z0 = en(expr)
        plano = _suma_de([z0, *(mx.Mul(v, mx.Sub(mx.Sym(n), mx.parse(str(punto[n])))) for n, v in zip(nombres, valores))])
        trace.regla("gradiente.plano", "Plano tangente: z = f(a, b) + f_x·(x − a) + f_y·(y − b)")
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

        out["Plano tangente"] = f"z = {mx.pretty(P.ordenado(P.as_poly(plano)))}"
    return out


def _suma_de(xs: list[mx.Expr]) -> mx.Expr:
    total = xs[0]
    for x in xs[1:]:
        total = mx.Add(total, x)
    return total


def _reduce_to_one_variable(f: mx.Expr, df: mx.Expr, var: str
                            ) -> tuple[mx.Expr, mx.Expr] | None:
    """Freeze the other variables at distinct exact values.

    The identity ``d/dx f = df/dx`` holds at any point, so substituting the
    remaining variables for exact rationals turns a several-variable check into
    a one-variable one — and ``differentiate`` then has an exact path. Returns
    ``None`` if the substitution is not possible.
    """
    others = sorted(mx.variables(f) - {var})
    reduced_f, reduced_df = f, df
    for i, name in enumerate(others):
        value = mx.num(Fraction(3 + i, 2))  # 3/2, 5/2, ...: distinct and exact
        reduced_f = mx.substitute(reduced_f, name, value)
        reduced_df = mx.substitute(reduced_df, name, value)
    if mx.variables(reduced_f) != {var}:
        return None
    return reduced_f, reduced_df


# ---------------------------------------------------------------------------
# simplificar
# ---------------------------------------------------------------------------


def _simplificar(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import sin_valor

    expr = sin_valor.comprueba(_expresion_de(peticion.entrada, "expr", "expresion"))
    trace = Trace()
    # the exact simplification the engine can prove: the difference of the
    # expression and its rational normal form is zero
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    names = sorted(mx.variables(expr))
    var = names[0] if names else None
    ratio = P.as_ratio(expr, var) if var else None
    trigonometria = trig_motor_reglas.simplify_ex(expr)
    exacto = trigonometria.expresion
    metodo = "normalización trigonométrica exacta + forma normal algebraica" if exacto != expr else "no hace falta simplificar: ya está en forma canónica"
    if ratio is not None and not ratio.is_constant_ratio():
        # The rational form is a *normalisation*, not a rewrite: the displayed
        # value stays the student's expression and the equality is what the
        # seal attests, so no new (possibly uglier) form is shown.
        metodo = "se mira como un cociente de polinomios"
    if len(names) > 1:
        metodo = "comparación multivariable: una forma normal por variable"
    trace.metodo(
        "simplificar.forma_normal",
        metodo,
        why=("se juntan los términos iguales, se hacen las cuentas con números y se quita lo "
             "que sobra; al final se comprueba que el resultado vale lo mismo que la expresión de partida"),
        alternatives=(
            ("simplificar numéricamente", "perdería la forma exacta (§5.1)"),
            ("usar la librería externa como resultado",
             "§5.8: una librería puede comprobar, nunca dar los pasos"),
        ),
        before=mx.text(expr),
    )
    # §5.2 and T-22: a reduction that leaves no trace cannot be explained to a
    # student, so each family that actually fired gets its own step, with the
    # «por qué este método» the engine carries for it (§5.5b).
    for familia in trigonometria.familias:
        trace.cambio(
            f"trig.{familia}",
            f"regla trigonométrica: {familia}",
            why=trig_motor_reglas.descripcion(familia),
            before=mx.text(expr),
            after=mx.text(exacto),
        )
    exacto, condiciones = _simplificacion_extra(expr, exacto, trace)
    from academic_core.domain.circuits.mathlab import valores_exactos

    hecha, antes = valores_exactos.aplica(exacto, trace), exacto
    if hecha != exacto:
        exacto = min((hecha, _presentable(hecha, Trace(), profunda=True)), key=lambda x: len(mx.text(x)))
    exacto = valores_exactos.sin_fraccion_abajo(exacto)
    from academic_core.domain.circuits.mathlab import fraccion_de_pi

    exacto = fraccion_de_pi.sin_pisos(exacto)
    if (hecho := _complejo_hecho(exacto)) is not None:
        trace.regla("simplificar.complejo", "se opera con i² = −1 y, si hay un cociente, se multiplica arriba y abajo por el conjugado de abajo")
        exacto = hecho
    from academic_core.domain.circuits.mathlab import calculadoras_evaluacion

    if not names and "*1/sqrt(" in mx.text(exacto).replace(" ", "") and (junto := calculadoras_evaluacion._evaluacion_exacta(exacto)) not in (None, exacto) and "/sqrt(" not in mx.text(junto).replace(" ", ""):      # 50·1/√3
        trace.regla("simplificar.racionaliza", "se quita la raíz de abajo multiplicando arriba y abajo por ella", before=mx.text(exacto), after=mx.text(junto))
        exacto = junto
    exacto, mas = _con_varias_letras(expr, exacto, trace)
    condiciones += mas
    exacto, mas = _sin_factores_comunes(expr, exacto, trace)
    condiciones += [c for c in mas if c not in condiciones]
    sello = V.verify_against(exacto, expr)
    if sello.verdict != V.VERIFIED and any(c.endswith("> 0") for c in condiciones):       # la igualdad solo vale con letras positivas: con ellas se mira
        from academic_core.domain.circuits.mathlab import limite_con_letras as L

        pares = [(L._valor(exacto, env), L._valor(expr, env)) for env in L._entornos(sorted(mx.variables(expr)))]
        pares = [(a, b) for a, b in pares if a is not None and b is not None]
        bien = len(pares) >= 4 and all(abs(a - b) <= 1e-9 * (1 + abs(b)) for a, b in pares)
        sello = V.Seal(V.VERIFIED if bien else V.DISCREPANT, "regla exacta y valores con las letras positivas", f"{len(pares)} valores")
    if exacto != antes and sello.verdict == V.NUMERIC_ONLY and V.verify_against(antes, expr).verdict == V.VERIFIED and _mismo_numero(exacto, expr):
        sello = V.Seal(V.VERIFIED, "valor exacto y valor con decimales", "el cambio es una igualdad exacta conocida, y los dos valores coinciden en 12 cifras")
    if sello.verdict == V.NUMERIC_ONLY and not mx.variables(expr):
        from academic_core.domain.circuits.mathlab import numeros_con_raices

        a, b = numeros_con_raices.leer(exacto), numeros_con_raices.leer(expr)
        if a is not None and a == b:                        # √6·√10 = 2·√15: los dos, sumas de fracciones por raíces, iguales término a término
            sello = V.Seal(V.VERIFIED, "suma de fracciones por raíces", "las dos escrituras dan los mismos coeficientes exactos")
    return _finalizar(peticion, trace, exacto, aproximado=mx.evaluate(exacto),
                      sello=sello, avisos=tuple(condiciones))


def _sin_factores_comunes(original: mx.Expr, e: mx.Expr, trace: Trace) -> tuple[mx.Expr, list[str]]:
    """(x² − 4)/(x² − 4x + 4) → (x + 2)/(x − 2); 1/x + 1/(x + 1) → (2x + 1)/(x·(x + 1))."""
    from academic_core.domain.circuits.mathlab import fracciones_con_letras as F

    letras = mx.variables(e)
    if not letras:
        return e, []
    if len(letras) == 1 and isinstance(e, mx.Add | mx.Sub) and not F._divisiones(e) and (p := F.ordenado(e)) is not None and "^" in mx.text(p):
        return p, []                                        # 2x + x² + 1 es x² + 2x + 1
    varias = F._divisiones(e) >= 2 or F.fracciones_abajo(e)
    partes = F.comunes(e)
    if not varias and partes is None or (r := F.en_una(e)) is None or r == e or varias and F._divisiones(r) > 1:
        return e, []
    if varias:
        trace.regla("simplificar.una_fraccion", "se pone todo en una fracción y se quitan los factores comunes", why="se multiplica cada una arriba y abajo por lo que le falta para tener el mismo denominador", before=mx.text(e), after=mx.text(r))
    else:
        arriba, abajo, juntos = partes                      # type: ignore[misc]
        trace.regla("simplificar.factores", "se ponen en factores el numerador y el denominador", before=mx.text(e), after=mx.text(mx.Div(arriba, abajo)))
        trace.regla("simplificar.se_van", "se quitan los factores que están arriba y abajo", why="dividir arriba y abajo por lo mismo no cambia la fracción: " + ", ".join(mx.pretty(f) for f in juntos), before=mx.text(mx.Div(arriba, abajo)), after=mx.text(r))
    if len(letras) == 1:
        perdido = _dominio_perdido(original, r)
        return r, [perdido] if perdido else []
    return r, [f"Donde {mx.pretty(f)} ≠ 0" for f in (partes[2] if partes else [])]


def _con_varias_letras(expr: mx.Expr, e: mx.Expr, trace: Trace) -> tuple[mx.Expr, list[str]]:
    """1/(1/R₁ + 1/R₂) → R₁·R₂/(R₁ + R₂); aᵐ·aⁿ → aᵐ⁺ⁿ; ln(ab) − ln b → ln a."""
    from academic_core.domain.circuits.mathlab import fracciones_con_letras as F
    from academic_core.errors import AcademicCoreError

    if len(mx.variables(e)) < 2:
        return e, []
    condiciones: list[str] = []
    try:
        r = F.una_sola(expr)
        if r is None or F._divisiones(e) < 2 and len(mx.text(r[0])) > len(mx.text(e)):
            r = F.una_sola(e)
        if r is not None and r[0] != e:
            trace.regla("simplificar.una_fraccion", "se pone todo en una fracción y se quitan los factores comunes", why="se multiplica arriba y abajo por los denominadores que hay dentro")
            return r
        for f, dicho in ((F.potencias, "se suman los exponentes de la misma base"), (F.logaritmos, "la resta de logaritmos es el logaritmo del cociente")):
            if (h := f(e, condiciones)) != e:
                trace.regla("simplificar.letras", dicho)
                return h, condiciones
        return F.signo_arriba(e), []
    except (AcademicCoreError, RecursionError):
        pass
    return e, []


def _complejo_hecho(e: mx.Expr) -> mx.Expr | None:
    """(3 + 4i)/(1 − 2i) → −1 + 2i, si las dos partes salen fracciones."""
    from academic_core.domain.circuits.mathlab import mvexpr_walk, numeros_complejos_base
    from academic_core.errors import AcademicCoreError

    if mx.variables(e) or not "i" in mvexpr_walk.constants(e):
        return None
    try:
        z = numeros_complejos_base.Complejo.de_texto(mx.text(e))
        partes = [mx.exact_value(p) for p in (z.real, z.imag)]
    except (AcademicCoreError, ValueError, TypeError):
        return None
    if None in partes:
        return None
    a, b = partes
    if not b:
        return mx.num(a)
    i = mx.Const("i") if abs(b) == 1 else mx.Mul(mx.num(abs(b)), mx.Const("i"))
    if not a:
        return mx.Neg(i) if b < 0 else i
    return mx.Sub(mx.num(a), i) if b < 0 else mx.Add(mx.num(a), i)


def _sin_raices_abajo(peticion: C.Peticion, expr: mx.Expr) -> C.Resultado:
    """``{"expr": "1/(sqrt(3)-1)", "objetivo": "racionalizar"}``."""
    from academic_core.domain.circuits.mathlab import numeros_con_raices

    trace = Trace()
    hecho, condiciones = numeros_con_raices.racionaliza(expr, trace)
    sello = V.verify_against(hecho, expr)
    if sello.verdict == V.NUMERIC_ONLY and not mx.variables(expr) and _mismo_numero(hecho, expr):
        sello = V.Seal(V.VERIFIED, "cuenta exacta con raíces y valor con decimales", "los dos valores coinciden en 12 cifras")
    return _finalizar(peticion, trace, hecho, aproximado=mx.evaluate(hecho), sello=sello, avisos=tuple(condiciones))


def _mismo_numero(a: mx.Expr, b: mx.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as VAL

    if mx.variables(a) or mx.variables(b):
        return True                                         # con letras ya lo ha mirado verify_against en varios puntos
    x, y = VAL.evaluate(a), VAL.evaluate(b)
    return x is not None and y is not None and abs(complex(x) - complex(y)) <= 1e-12 * (1 + abs(complex(x)))


def _inversas(e: mx.Expr, condiciones: list[str]) -> mx.Expr:
    """ln(e^u) = u; e^(ln u) = u (u > 0); √(u²) = |u|; con su condición escrita."""
    if isinstance(e, mx.Call) and len(e.args) == 1:
        u = _inversas(e.args[0], condiciones)
        if e.name == "ln" and isinstance(u, mx.Call) and u.name == "exp":
            return u.args[0]
        if e.name == "ln" and isinstance(u, mx.Pow) and u.base == mx.Const("e"):
            return u.exponent
        if e.name == "exp" and isinstance(u, mx.Call) and u.name == "ln":
            if mx.variables(u.args[0]):
                condiciones.append(f"válido donde {mx.text(u.args[0])} > 0")
            return u.args[0]
        return mx.Call(e.name, (u,))
    if isinstance(e, mx.Root) and e.degree % 2 == 0:
        r = _inversas(e.radicand, condiciones)
        if isinstance(r, mx.Pow) and r.exponent == mx.Num(Fraction(e.degree)):
            return mx.Call("abs", (r.base,))
        return mx.Root(e.degree, r)
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _inversas(e.radicand, condiciones))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_inversas(e.left, condiciones), _inversas(e.right, condiciones))
    if isinstance(e, mx.Pow):
        return mx.Pow(_inversas(e.base, condiciones), _inversas(e.exponent, condiciones))
    if isinstance(e, mx.Neg):
        return mx.Neg(_inversas(e.arg, condiciones))
    return e


def _iguales_fuera(e: mx.Expr) -> mx.Expr:
    """x/x es 1 si en la fórmula hay un ln(x): entonces x ya es positivo y no se pierde ninguna condición."""
    logaritmos = {n.args[0] for n in mx._walk(e) if isinstance(n, mx.Call) and n.name == "ln"}

    def rec(n: mx.Expr) -> mx.Expr:
        if isinstance(n, mx.Div) and n.left == n.right and n.left in logaritmos:
            return mx.ONE
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, mx.Pow):
            return mx.Pow(rec(n.base), rec(n.exponent))
        return mx.Neg(rec(n.arg)) if isinstance(n, mx.Neg) else n
    return rec(e) if logaritmos else e


def _simplificacion_extra(original: mx.Expr, actual: mx.Expr, trace: Trace
                          ) -> tuple[mx.Expr, list[str]]:
    """Formas candidatas (limpieza algebraica, cociente cancelado, funciones
    inversas, tan·cos = sen…) y se queda la más corta que sea igual a la
    original; las condiciones de dominio que pierde se dicen (auditoría
    2026-10-12: «x − x + 3», «ln(e²)», «(x² − 1)/(x − 1)» y «√(x²)» salían intactas)."""
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    condiciones: list[str] = []
    candidatos: list[tuple[mx.Expr, list[str]]] = [(actual, [])]

    def prueba(f):
        conds: list[str] = []
        try:
            c = f(conds)
        except Exception:  # noqa: BLE001 - un candidato que no sale no cuenta
            return
        if c is not None:
            candidatos.append((c, conds))

    base = actual
    nombres = sorted(mx.variables(base))
    if len(nombres) == 1:
        def cociente(c):
            r = P.as_ratio(base, nombres[0])
            if r is None:
                return None
            num, den = P.to_expr(r.numerator), P.to_expr(r.denominator)
            return num if den == mx.ONE else multiple_integrando._limpio(mx.Div(num, den))
        prueba(cociente)

    def en_seno_coseno(c):
        uno = mx.Num(Fraction(1))
        tabla = {"tan": lambda u: mx.Div(mx.Call("sin", (u,)), mx.Call("cos", (u,))),
                 "cot": lambda u: mx.Div(mx.Call("cos", (u,)), mx.Call("sin", (u,))),
                 "sec": lambda u: mx.Div(uno, mx.Call("cos", (u,))),
                 "csc": lambda u: mx.Div(uno, mx.Call("sin", (u,)))}

        def rec(n):
            if isinstance(n, mx.Call) and len(n.args) == 1:
                u = rec(n.args[0])
                return tabla[n.name](u) if n.name in tabla else mx.Call(n.name, (u,))
            if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
                return type(n)(rec(n.left), rec(n.right))
            if isinstance(n, mx.Pow):
                return mx.Pow(rec(n.base), rec(n.exponent))
            if isinstance(n, mx.Neg):
                return mx.Neg(rec(n.arg))
            return n
        return trig_motor_reglas.simplify(multiple_integrando._limpio(rec(base)))
    prueba(en_seno_coseno)
    prueba(lambda c: multiple_integrando._limpio(base))
    prueba(lambda c: _presentable(multiple_integrando._limpio(base), Trace(), profunda=True))
    prueba(lambda c: multiple_integrando._limpio(_inversas(base, c)))
    prueba(lambda c: trig_motor_reglas.simplify(multiple_integrando._limpio(_inversas(base, c))))
    prueba(lambda c: multiple_integrando._limpio(trig_motor_reglas.razones(trig_motor_reglas.simplify(base)).expresion))

    def igual(c: mx.Expr) -> bool:
        if c == original:
            return True
        ok, _, _ = V.check_equivalence(c, original)
        if ok:
            return True
        bien, _, _ = V.numeric_agreement(c, original)
        return bien

    def coste(c: mx.Expr) -> int:
        return len(mx.text(c))

    elegido, conds = actual, []
    for c, cs in candidatos[1:]:
        if coste(c) < coste(elegido) and igual(c):
            elegido, conds = c, cs
    if elegido is not actual:
        trace.cambio("simplificar.forma_corta", f"forma más simple: {mx.text(elegido)}",
                     why="se prueban limpieza algebraica, cancelación del cociente, "
                         "funciones inversas (ln∘exp, exp∘ln, √(u²) = |u|) y razones "
                         "trigonométricas, y se queda la más corta igual a la original",
                     before=mx.text(actual), after=mx.text(elegido))
        perdido = _dominio_perdido(original, elegido)
        if perdido:
            conds = [perdido]
        condiciones.extend(conds)
        for cnd in conds:
            trace.hipotesis("simplificar.dominio", cnd, "aplica")
    return elegido, condiciones


def _dominio_perdido(original: mx.Expr, simple: mx.Expr) -> str | None:
    """Si la forma simple existe donde la original no (x/x = 1 en x = 0), se dice
    dónde vale la igualdad: el dominio de la original."""
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    nombres = sorted(mx.variables(original))
    if len(nombres) != 1:
        return None
    v = nombres[0]
    try:
        d0 = inequaciones_resolucion.dominio(original, v)
    except Exception:  # noqa: BLE001
        return None
    try:
        d1 = inequaciones_resolucion.dominio(simple, v) if v in mx.variables(simple) else None
        t1 = d1.texto() if d1 is not None else "ℝ"
    except Exception:  # noqa: BLE001
        t1 = None
    if t1 is not None and d0.texto() == t1:
        return None
    return f"la igualdad vale donde la original existe: {v} ∈ {d0.texto()}"


def _expande(e: mx.Expr) -> mx.Expr:
    """The exact ring normal form: products of sums multiplied out, terms collected."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        return _sin_unos(P.to_expr(P.as_poly(e)))
    except Exception:  # noqa: BLE001
        return e


def _sin_unos(e: mx.Expr) -> mx.Expr:
    """``c·1`` is ``c``: the ring writes a constant term as a product with 1."""
    if isinstance(e, mx.Mul):
        a, b = _sin_unos(e.left), _sin_unos(e.right)
        if mx.exact_value(b) == 1:
            return a
        if mx.exact_value(a) == 1:
            return b
        return mx.Mul(a, b)
    if isinstance(e, (mx.Add, mx.Sub, mx.Div)):
        return type(e)(_sin_unos(e.left), _sin_unos(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_sin_unos(e.arg))
    return e


def _pliega_argumentos(e: mx.Expr) -> mx.Expr:
    """Each trigonometric argument folded, and its sign taken out by parity.

    The identities write their arguments as they come — sen(x + 3x), sen(x - 3x)
    — which is correct and is not what anyone writes: sen(4x) and -sen(2x).
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if isinstance(e, mx.Call) and len(e.args) == 1:
        try:
            arg = P.to_expr(P.as_poly(_pliega_argumentos(e.args[0])))
        except Exception:  # noqa: BLE001
            arg = _pliega_argumentos(e.args[0])
        negativo = isinstance(arg, mx.Neg) or (
            isinstance(arg, mx.Mul) and mx.exact_value(arg.left) is not None
            and mx.exact_value(arg.left) < 0)
        if negativo and e.name in ("sin", "tan", "sinh", "tanh", "cos", "cosh"):
            opuesto = arg.arg if isinstance(arg, mx.Neg) else mx.Mul(
                mx.Num(-mx.exact_value(arg.left)), arg.right)
            if mx.exact_value(getattr(opuesto, "left", mx.ZERO)) == 1:
                opuesto = opuesto.right
            llamada = mx.Call(e.name, (opuesto,))
            return llamada if e.name in ("cos", "cosh") else mx.Neg(llamada)
        return mx.Call(e.name, (arg,))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_pliega_argumentos(a) for a in e.args))
    if isinstance(e, mx.Neg):
        return mx.Neg(_pliega_argumentos(e.arg))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_pliega_argumentos(e.left), _pliega_argumentos(e.right))
    if isinstance(e, mx.Pow):
        return mx.Pow(_pliega_argumentos(e.base), e.exponent)
    return e


def _multiplicado(e: mx.Expr, trace: Trace) -> mx.Expr:
    """(x + 1)³ → x³ + 3x² + 3x + 1: sin senos ni logaritmos que abrir, «expandir» es multiplicar los paréntesis."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001 - demasiados términos
        return e
    trace.regla("expandir.producto", "Se multiplican los paréntesis término a término y se juntan los del mismo grado", why="(a + b)·c = a·c + b·c, tantas veces como haga falta")
    return P.ordenado(p)


@con_discrepancia
def _transformar(peticion: C.Peticion) -> C.Resultado:
    """T-20 through the calculator: one rewrite objective, chosen by name.

    The eight rewrite objectives existed in ``trig.OBJETIVOS`` and only
    ``simplificar`` reached the calculator, so «expand sin(x+y)» or «write
    sin(x)cos(3x) as a sum» could not be asked at all — which is what T-24 calls
    «integración con calculators.py» (found 2026-10-06).
    """
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    entrada = peticion.entrada
    if isinstance(entrada, str):
        entrada = {"expr": entrada}
    if isinstance(entrada, dict) and "objetivo" not in entrada and entrada.get("expr"):
        # sin objetivo: bajar potencias (sin⁴x → cosenos de múltiplos), lo más pedido
        entrada = dict(entrada, objetivo="potencias")
    if not isinstance(entrada, dict) or "objetivo" not in entrada:
        raise C.error("BAD_INPUT", "se espera {'expr': ..., 'objetivo': ...}; objetivos: "
                      + ", ".join(n for n, o in trig_motor_reglas.OBJETIVOS.items() if o.es_reescritura))
    expr = _expresion_de(entrada, "expr", "expresion")
    nombre = str(entrada["objetivo"])
    if nombre == "racionalizar":
        return _sin_raices_abajo(peticion, expr)
    if nombre in ("fracciones_simples", "completar_cuadrado"):
        return _con_forma(peticion, expr, nombre, entrada.get("var"))
    objetivo = trig_motor_reglas.OBJETIVOS.get(nombre)
    if objetivo is None or not objetivo.es_reescritura:
        raise C.error("BAD_INPUT", f"«{nombre}» no es un objetivo de reescritura; hay: fracciones_simples, completar_cuadrado, racionalizar, "
                      + ", ".join(n for n, o in trig_motor_reglas.OBJETIVOS.items() if o.es_reescritura))
    trace = Trace()
    trace.metodo(
        f"objetivo.{nombre}", f"objetivo «{nombre}»",
        why=objetivo.porque,
        alternatives=(("«simplificar»", "reduce; este objetivo puede alargar a propósito "
                       "porque busca una FORMA concreta (§5.5b)"),),
        before=mx.text(expr))
    resultado = objetivo.metodo(expr)
    resultado = getattr(resultado, "expresion", resultado)
    if nombre == "potencias":
        # cos(x)^4 first becomes ((1 + cos 2x)/2)^2, which still has a square:
        # expand and lower again until every power is the first
        # and a product of first powers is not a first power either:
        # sen x·cos 2x goes to a sum, which is what makes sen³x = (3 sen x - sen 3x)/4
        for _ in range(8):
            siguiente = objetivo.metodo(_expande(resultado))
            siguiente = getattr(siguiente, "expresion", siguiente)
            siguiente = _expande(_pliega_argumentos(trig_motor_reglas.product_to_sum(siguiente)))
            if mx.text(siguiente) == mx.text(resultado):
                break
            resultado = siguiente
    if nombre == "expandir" and mx.text(resultado) == mx.text(expr):
        resultado = _multiplicado(expr, trace)
    plegado = _expande(_pliega_argumentos(resultado)) if nombre in (
        "producto_a_suma", "potencias") else _pliega_argumentos(resultado)
    if V.numeric_agreement(plegado, resultado)[0]:
        resultado = plegado
    for familia in objetivo.familias:
        trace.hipotesis(f"trig.{familia}", trig_motor_reglas.descripcion(familia), "regla disponible")
    trace.cambio(f"objetivo.{nombre}.resultado", f"forma «{nombre}»",
                 why=objetivo.porque, before=mx.text(expr), after=mx.text(resultado))
    trace.verificacion(f"objetivo.{nombre}.verifica", objetivo.verifica)
    sello = V.verify_against(resultado, expr)
    return _finalizar(peticion, trace, resultado, aproximado=None, sello=sello)


def _con_forma(peticion: C.Peticion, expr: mx.Expr, nombre: str, pedida: object) -> C.Resultado:
    """Fracciones simples y completar el cuadrado: la misma expresión, escrita de otra forma."""
    from academic_core.domain.circuits.mathlab import fracciones_simples as FS

    var, trace = FS.variable(expr, pedida), Trace()
    if nombre != "fracciones_simples" and len(mx.variables(expr)) > 1:
        from academic_core.domain.circuits.mathlab import polinomios_con_letras

        r, condiciones = polinomios_con_letras.completa_cuadrado(expr, var, trace)
        return _finalizar(peticion, trace, r, aproximado=None, sello=V.verify_against(r, expr), avisos=tuple(condiciones))
    r = (FS.descompone if nombre == "fracciones_simples" else FS.completa_cuadrado)(expr, var, trace)
    return _finalizar(peticion, trace, r, aproximado=None, sello=V.verify_against(r, expr))


def _racional(peticion: C.Peticion) -> C.Resultado:
    """ML-12: a rational function of several variables in lowest terms, with its
    gain, zeros and poles in ``var`` and the case discussion of the parameters."""
    from academic_core.domain.circuits.mathlab import racional as R

    entrada = peticion.entrada
    expr = _expresion_de(entrada, "expr", "expresion", "H")
    var = str(entrada.get("var") or "s") if isinstance(entrada, dict) else "s"
    if var not in mx.variables(expr):
        nombres = sorted(mx.variables(expr))
        if len(nombres) != 1:
            raise C.error("AMBIGUOUS", f"indica con «var» la variable de la función ({', '.join(nombres)})")
        var = nombres[0]
    trace = Trace()
    trace.metodo("racional.metodo", "mcd en todas las variables y raíces del numerador y "
                 "del denominador",
                 why=("una función racional solo está en forma normal cuando numerador y "
                      "denominador no comparten factor; con parámetros eso exige el mcd "
                      "de polinomios en varias variables, no solo en la de la función"),
                 before=mx.text(expr))
    forma = R.forma_normal(expr, var, trace)
    sello = V.Seal(V.VERIFIED if forma.completo else V.NUMERIC_ONLY,
                   "forma normal comprobada en puntos sembrados; raíces sustituidas",
                   forma.factorizada())
    return _finalizar(peticion, trace, forma.factorizada(), aproximado=None, sello=sello,
                      avisos=() if forma.completo else ("factorización incompleta",))


def _modular(peticion: C.Peticion) -> C.Resultado:
    """ML-12: integer arithmetic in ℤₙ with every step written (§5.1).

    ``{"calculo": "euclides", "a": 240, "b": 46}``, ``inverso`` (a, n), ``potencia``
    (a, e, n), ``congruencia`` (a, b, n), ``chino`` (restos, modulos), ``phi`` (n),
    ``orden`` (a, n), ``raiz_primitiva`` (n), ``cuerpo`` (n), ``base`` (n, desde, base).
    """
    from academic_core.domain.circuits.mathlab import enteros as Z

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: euclides, "
                      "inverso, potencia, congruencia, chino, phi, orden, raiz_primitiva, cuerpo, base, divisores, primos, division")
    trace = Trace()
    calculo = str(e["calculo"])
    try:
        if calculo == "euclides":
            r = Z.euclides_extendido(e["a"], e["b"], trace)
            valor, texto = r.d, r.texto()
            if e.get("mcm"):                                    # mcd · mcm = a · b
                m = abs(int(e["a"]) * int(e["b"])) // r.d
                trace.regla("enteros.mcm", f"mcd · mcm = {e['a']}·{e['b']}", after=f"mcm = {e['a']}·{e['b']}/{r.d} = {m}")
                texto += f"; mcm({e['a']}, {e['b']}) = {m}"
        elif calculo == "inverso":
            valor = Z.inverso_modular(e["a"], e["n"], trace)
            texto = f"{e['a']}⁻¹ ≡ {valor} (mod {e['n']})"
        elif calculo == "potencia":
            valor = Z.potencia_modular(e["a"], e["e"], e["n"], trace)
            texto = f"{e['a']}^{e['e']} ≡ {valor} (mod {e['n']})" if int(e["e"]) != 1 else f"{e['a']} ≡ {valor} (mod {e['n']})"
        elif calculo == "congruencia":
            r = Z.congruencia_lineal(e["a"], e["b"], e["n"], trace)
            valor, texto = list(r.soluciones), r.texto()
        elif calculo == "chino":
            r = Z.teorema_chino(e["restos"], e["modulos"], trace)
            valor, texto = r.resto, r.texto()
        elif calculo == "cuenta":
            # {"calculo": "cuenta", "a": "1011", "signo": "+", "b": "110", "base": 2}
            from academic_core.domain.circuits.mathlab import cuentas_en_otra_base

            texto = cuentas_en_otra_base.cuenta(str(e["a"]), str(e["signo"]), str(e["b"]), int(e.get("base", 2)), trace)
        elif calculo == "diofantica":
            from academic_core.domain.circuits.mathlab import diofantica

            texto = diofantica.resuelve(int(e["a"]), int(e["b"]), int(e["c"]), trace)
        elif calculo == "phi":
            valor = Z.phi(e["n"], trace)
            texto = f"φ({e['n']}) = {valor}"
        elif calculo == "orden":
            valor = Z.orden(e["a"], e["n"], trace)
            texto = f"ord_{e['n']}({e['a']}) = {valor}"
        elif calculo == "raiz_primitiva":
            valor = Z.raiz_primitiva(e["n"], trace)
            texto = (f"{valor} es raíz primitiva módulo {e['n']}" if valor is not None
                     else f"ℤ_{e['n']}* no tiene raíces primitivas")
        elif calculo == "base":
            desde, base = int(e.get("desde") or 10), int(e["base"])
            valor = Z.a_base(Z.de_base(e["n"], desde, trace), base, trace)
            texto = f"{e['n']} en base {desde} es {valor} en base {base}" if desde != 10 else f"{e['n']} en base {base} es {valor}"
        elif calculo in ("divisores", "primos"):
            from academic_core.domain.circuits.mathlab import divisores_primos

            valor = divisores_primos.divisores(e["n"], trace) if calculo == "divisores" else divisores_primos.primos(e["n"], trace, e.get("desde"))
            texto = ({f"Divisores de {e['n']}": ", ".join(map(str, valor)), "Cuántos": str(len(valor)), "Suman": str(sum(valor))} if calculo == "divisores"
                     else {(f"Primos entre {e['desde']} y {e['n']}" if e.get("desde") else f"Primos hasta {e['n']}"): ", ".join(map(str, valor)) or "ninguno", "Cuántos": str(len(valor))})
        elif calculo == "division":
            a, b = int(str(e["a"])), int(str(e["b"]))
            if b == 0:
                raise C.error("BAD_INPUT", "no se puede dividir entre 0")
            resto = a % abs(b)                                  # el resto va siempre de 0 a |b| − 1
            q = (a - resto) // b
            trace.regla("enteros.division", f"{a} = {b if b > 0 else f'({b})'}·{q if q >= 0 else f'({q})'} + {resto}", why=f"el resto va de 0 a {abs(b) - 1}")
            texto = {"Cociente": str(q), "Resto": str(resto)}
        elif calculo == "cuerpo":
            valor = Z.es_cuerpo(e["n"], trace)
            texto = f"ℤ_{e['n']} {'es' if valor else 'no es'} un cuerpo"
        else:
            raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    except KeyError as falta:
        raise C.error("BAD_INPUT", f"falta el dato {falta} para «{calculo}»") from None
    sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino",
                   "Bézout, a·a⁻¹ ≡ 1, vuelta a la base de partida, pow(), sustitución o recuento según el cálculo")
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


C.registrar("derivar", _derivar)
C.registrar("gradiente", _gradiente)
C.registrar("simplificar", _simplificar)
C.registrar("transformar", _transformar)
C.registrar("modular", _modular)
C.registrar("racional", _racional)
