# SPDX-License-Identifier: MIT
"""Calculadoras de operadores y numericos, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_operadores_numericos.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: operadores, numericos.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _expresion_de, _finalizar, _presentable
from academic_core.domain.circuits.mathlab.trace import Trace


def _en_un_punto(exprs: list, punto: object, nombres: tuple[str, ...] | list[str], trace: Trace) -> list[str]:
    """Cada expresión con las coordenadas del punto puestas."""
    if isinstance(punto, (list, tuple)) and len(punto) <= len(nombres):
        punto = dict(zip(nombres, punto, strict=False))
    if not isinstance(punto, dict):
        raise C.error("BAD_INPUT", "el punto se da con un valor para cada coordenada")
    valores = {str(k): _expresion_de({"v": str(v)}, "v") for k, v in punto.items()}
    if any(mvexpr_walk.variables(v) for v in valores.values()):
        raise C.error("BAD_INPUT", "las coordenadas del punto tienen que ser números")
    fuera = []
    for e in exprs:
        for k, v in valores.items():
            e = mvexpr_walk.substitute(e, k, v)
        e = _presentable(e, Trace(), profunda=True)
        if not mvexpr_walk.variables(e) and mvexpr_evaluacion_especiales.evaluate(e) is None:
            raise C.error("BAD_INPUT", "en ese punto no existe")
        fuera.append(mvexpr_presentacion.pretty(e))
    donde = ", ".join(f"{k} = {mvexpr_presentacion.pretty(v)}" for k, v in valores.items())
    trace.regla("operadores.punto", f"Con {donde}: {', '.join(fuera)}", why="primero se deriva y al final se sustituye: al revés, todas las derivadas de un número saldrían 0")
    return fuera


def _operadores_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-13: ∇ en cilíndricas y esféricas, Poisson, cambio de base, V dado y
    cinemática intrínseca.

    ``{"calculo": "gradiente"|"divergencia"|"rotacional"|"laplaciano"|"poisson"|
    "cambio_base"|"electrostatica"|"intrinseca"|"controles", "sistema", "V", "campo",
    "de", "a", "punto", "caja", "r", "t", "t0"}``.
    """
    from academic_core.domain.circuits.mathlab import operadores as OP

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: gradiente, "
                      "divergencia, rotacional, laplaciano, poisson, cambio_base, "
                      "electrostatica, intrinseca, controles")
    calculo = str(e["calculo"])
    sistema = str(e.get("sistema", "cartesianas"))
    trace = Trace()
    trace.metodo(f"operadores.{calculo}",
                 f"el operador se escribe en el sistema pedido ({sistema}), "
                 "con sus factores de escala",
                 why="∇ no es lo mismo en cartesianas, cilíndricas y "
                     "esféricas: cambia la base y con ella los factores que "
                     "multiplican a cada derivada. Calcular siempre en "
                     "cartesianas y transformar el resultado al final es más "
                     "fiable que aplicar la fórmula de memoria, y por eso "
                     "aquí se hace lo segundo y se contrasta con lo primero")

    def dato(k):
        if k not in e:
            raise C.error("BAD_INPUT", f"falta '{k}' para «{calculo}»")
        return e[k]

    def vec(v):
        return "(" + ", ".join(mvexpr_presentacion.pretty(c) for c in v) + ")"
    if calculo in ("gradiente", "divergencia", "rotacional", "laplaciano"):
        nombre = {"gradiente": "∇V", "divergencia": "∇·F", "rotacional": "∇×F", "laplaciano": "∇²V"}[calculo]
        sale = getattr(OP, calculo)(dato("V" if calculo in ("gradiente", "laplaciano") else "campo"), sistema, trace)
        lista = list(sale) if calculo in ("gradiente", "rotacional") else [sale]
        texto = f"{nombre} = " + (vec(lista) if len(lista) > 1 else mvexpr_presentacion.pretty(sale))
        if e.get("punto") is not None:
            coordenadas = {"cartesianas": ("x", "y", "z"), "cilindricas": ("r", "phi", "z"), "esfericas": ("r", "theta", "phi")}.get(sistema, ("x", "y", "z"))
            en = _en_un_punto(lista, e["punto"], coordenadas, trace)
            filas = {"En el punto": f"({', '.join(en)})" if len(en) > 1 else en[0], nombre: texto.split(" = ", 1)[1]}
            return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED, "derivadas exactas; segundo camino en cartesianas o identidad comprobada", texto))
    elif calculo == "poisson":
        texto = "ρ = " + mvexpr_presentacion.text(OP.poisson(dato("V"), sistema, trace))
    elif calculo == "cambio_base":
        texto = "F = " + vec(OP.cambio_base(dato("campo"), str(dato("de")), str(dato("a")),
                                            e.get("punto"), trace))
    elif calculo == "electrostatica":
        texto = OP.electrostatica(dato("V"), sistema, e.get("caja"), trace).texto()
    elif calculo == "intrinseca":
        texto = OP.intrinseca(dato("r"), str(e.get("t", "t")), e.get("t0"), trace).texto()
    elif calculo == "controles":
        OP.controles(dato("campo"), e.get("V"), sistema, trace)
        texto = "∇·(∇×F) = 0" + (" y ∇×(∇V) = 0" if e.get("V") is not None else "")
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    sello = V.Seal(V.VERIFIED, "derivadas exactas; segundo camino en cartesianas o "
                   "identidad comprobada", texto)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


def _numericos_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-4: radio de convergencia, raíces, Lambert W, sistemas, ajustes y EDO.

    ``{"calculo": "radio"|"secante"|"regula_falsi"|"raices"|"lambert"|"x_exp"|"lu"|
    "jacobi"|"gauss_seidel"|"newton_dd"|"spline"|"ajuste_polinomico"|"ajuste_linealizado"|
    "gauss_newton"|"minimax"|"edo", ...}``.
    """
    from academic_core.domain.circuits.mathlab import numericos_ajustes
    from academic_core.domain.circuits.mathlab import numericos_base
    from academic_core.domain.circuits.mathlab import numericos_edo
    from academic_core.domain.circuits.mathlab import numericos_interpolacion
    from academic_core.domain.circuits.mathlab import numericos_lambert_lu
    from academic_core.domain.circuits.mathlab import numericos_raices

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: radio, "
                      "secante, regula_falsi, raices, lambert, x_exp, lu, jacobi, "
                      "gauss_seidel, newton_dd, spline, ajuste_polinomico, ajuste_linealizado, "
                      "gauss_newton, minimax, edo")
    calculo = str(e["calculo"])
    trace = Trace()
    trace.metodo(f"numericos.{calculo}",
                 "el método numérico que toca, con su orden de convergencia "
                 "y su hipótesis",
                 why="cada método numérico vale bajo una hipótesis distinta "
                     "(signo en los extremos para la bisección, ρ(B) < 1 para "
                     "los iterativos, derivada no nula para Newton) y fuera "
                     "de ella no da la respuesta: por eso el método se nombra "
                     "y se comprueba su hipótesis en vez de aplicarlo a ciegas")
    var = str(e.get("var", "x"))

    def dato(k):
        if k not in e:
            raise C.error("BAD_INPUT", f"falta '{k}' para «{calculo}»")
        return e[k]

    def tabla(t):
        for fila in t.filas[:80]:
            trace.regla(f"{calculo}.paso", " | ".join(
                f"{v:.12g}" if isinstance(v, float) else str(v) for v in fila))
    exacto_ok = True
    if calculo == "radio":
        r = numericos_base.radio_convergencia(str(dato("coef")), var, e.get("centro", "0"),
                                  int(e.get("k", 1)), str(e.get("n", "n")), trace)
        texto = r.texto()
    elif calculo in ("secante", "regula_falsi"):
        fn_ = numericos_raices.secante if calculo == "secante" else numericos_raices.regula_falsi
        a, b = (float(Fraction(str(dato("x0")))), float(Fraction(str(dato("x1"))))) \
            if calculo == "secante" else (float(Fraction(str(dato("a")))),
                                         float(Fraction(str(dato("b")))))
        t = fn_(dato("expr"), var, a, b)
        tabla(t)
        texto, exacto_ok = t.texto(), False
    elif calculo == "raices":
        r = numericos_raices.todas_las_raices(dato("expr"), var, dato("a"), dato("b"), trace)
        texto = r.texto()
        exacto_ok = all(ex is not None for ex, _, _ in r.raices)
    elif calculo == "lambert":
        ex, w = numericos_lambert_lu.lambert_w(dato("a"), int(e.get("rama", 0)), trace)
        texto = f"W = {mvexpr_presentacion.text(ex)}" if ex is not None else f"W ≈ {w:.15g}"
        exacto_ok = ex is not None
    elif calculo == "x_exp":
        sols = numericos_lambert_lu.resolver_x_exp(dato("a"), dato("b"), dato("c"), trace)
        texto = "; ".join(f"x = {mvexpr_presentacion.text(xe)}" if xe is not None else f"x ≈ {x:.15g}"
                          for xe, x in sols) or "sin solución real"
        exacto_ok = all(xe is not None for xe, _ in sols)
    elif calculo == "lu":
        L, U, perm, x = numericos_lambert_lu.lu(dato("matriz"), e.get("b"), trace)
        texto = ("L = [" + "; ".join(", ".join(map(str, f)) for f in L) + "], U = [" +
                 "; ".join(", ".join(map(str, f)) for f in U) + "], P = [" + "; ".join(", ".join(str(int(j == p)) for j in range(len(perm))) for p in perm) + "]")
        if x is not None:
            texto += ", x = (" + ", ".join(map(str, x)) + ")"
    elif calculo in ("jacobi", "gauss_seidel"):
        t = numericos_lambert_lu.iterativo(dato("matriz"), dato("b"), calculo, e.get("x0"),
                         float(e.get("tol", 1e-10)), trace=trace)
        tabla(t)
        texto, exacto_ok = t.texto(), False
    elif calculo == "newton_dd":
        texto = "P(x) = " + mvexpr_presentacion.pretty(numericos_interpolacion.newton_divididas(dato("puntos"), var, trace))
    elif calculo == "spline":
        texto = numericos_interpolacion.spline_cubico(dato("puntos"), str(e.get("tipo", "natural")),
                                 e.get("d0"), e.get("dn"), trace).texto(var)
    elif calculo == "ajuste_polinomico":
        texto = numericos_ajustes.ajuste_polinomico(dato("puntos"), int(dato("grado")), trace).texto()
    elif calculo == "ajuste_linealizado":
        texto = numericos_ajustes.ajuste_linealizado(dato("puntos"), str(dato("modelo")), trace).texto()
        exacto_ok = False
    elif calculo == "gauss_newton":
        texto = numericos_ajustes.gauss_newton(dato("modelo"), list(dato("parametros")), dato("puntos"),
                                list(dato("inicial")), var, trace=trace).texto()
        exacto_ok = False
    elif calculo == "minimax":
        texto = numericos_ajustes.minimax_recta(dato("puntos"), trace).texto()
    elif calculo == "edo":
        r = numericos_edo.edo(dato("f"), e.get("t0", "0"), dato("y0"), dato("h"), int(dato("n")),
                   str(e.get("metodo", "rk4")), e.get("exacta"), trace=trace)
        texto = r.texto() + ("; " + "; ".join(r.notas) if r.notas else "")
        exacto_ok = False
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    if exacto_ok:
        sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino", texto)
    else:
        sello = V.Seal(V.NUMERIC_ONLY, "método numérico con su error y comprobación", texto)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


# ---------------------------------------------------------------------------
# registration
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# ML-8: ecuaciones diferenciales y transformadas
# ---------------------------------------------------------------------------


C.registrar("operadores", _operadores_calc)
C.registrar("numericos", _numericos_calc)
