# SPDX-License-Identifier: MIT
"""Calculadoras de gamma y distribucion, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_gamma_distribuciones.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: gamma, distribucion.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _expresion_de,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _gamma_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T10): Γ exacta en enteros y semienteros; numérica si no, polo si es."""
    from academic_core.domain.circuits.mathlab import gamma as G

    e = peticion.entrada
    z = _expresion_de(e, "expr", "z")
    trace = Trace()
    trace.metodo("gamma.ligada",
                 "Γ por la relación Γ(z + 1) = z·Γ(z), llevando el argumento "
                 "a un entero o a un medio entero",
                 why="enteros y semienteros tienen forma cerrada exacta "
                     "(factorial y √π), y el salto de uno en uno es lo que "
                     "los alcanza; cuando el argumento no llega a ese caso se "
                     "dice y se da el valor numérico en vez de fingir una "
                     "forma cerrada")
    try:
        valor = G.gamma(z, trace)
    except ValidationError:
        raise
    except Exception:
        num = G.valor_numerico(z)
        trace.aviso("gamma.numerica", "sin forma cerrada exacta: valor numérico")
        sello = V.Seal(V.NUMERIC_ONLY, "math.gamma como comprobadora",
                       f"Γ ≈ {num:.10g}")
        return _finalizar(peticion, trace, f"Γ ≈ {num:.10g}", aproximado=num,
                          sello=sello, avisos=("sin forma cerrada exacta",))
    sello = V.Seal(V.VERIFIED, "recurrencia exacta Γ(z+1) = z·Γ(z)", mvexpr_presentacion.text(valor))
    return _finalizar(peticion, trace, mvexpr_presentacion.text(valor),
                      aproximado=mvexpr_evaluacion_especiales.valor_real(valor, {}), sello=sello)


def _distribucion(peticion: C.Peticion) -> C.Resultado:
    """ML-12: distributions with area (§5.1).

    ``{"expr": "t*u(t)-t*u(t-1)", "var": "t", "calculo": "leer"|"derivada"|"integral"|
    "convolucion"|"tren", "desde", "hasta", "extremo", "f", "periodo", "area"}``.
    """
    from academic_core.domain.circuits.mathlab import distribuciones_base
    from academic_core.domain.circuits.mathlab import distribuciones_convolucion
    from academic_core.domain.circuits.mathlab import distribuciones_criba_abstracta
    from academic_core.domain.circuits.mathlab import distribuciones_derivada_integral
    from academic_core.domain.circuits.mathlab import distribuciones_lectura

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': leer|derivada|integral|convolucion|"
                      "tren, 'expr': ...}")
    calculo, var = str(e["calculo"]), str(e.get("var") or "t")
    trace = Trace()
    trace.metodo(f"distribucion.{calculo}",
                 "la señal se lee como suma de impulsos ponderados y las "
                 "operaciones se hacen sobre esa suma",
                 why="escribir t·u(t) − t·u(t−1) como δ evita integrar por "
                     "partes una función que es idéntica a 0 casi siempre; "
                     "derivar o integrar un impulso da δ′ o u, que es la "
                     "regla que hace el cálculo rápido y exacto")
    if calculo == "tren":
        frecuencia = peticion.convenciones.get("frecuencia", "f")
        tren = distribuciones_convolucion.Tren(_fraccion(e, "periodo"), _fraccion(e, "area", "1"),
                       "f" if frecuencia == "f" else "omega", trace)
        texto = f"Σₖ δ({var} − k·{tren.periodo}) ⟷ {tren.transformada()}"
        sello = V.Seal(V.VERIFIED, "par de transformadas de tabla",
                       "coeficientes de Fourier de un tren: cₖ = A/T para todo k")
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
    if "expr" not in e:
        raise C.error("BAD_INPUT", "falta 'expr'")
    if calculo == "convolucion" and distribuciones_criba_abstracta.tiene_convoluciones(str(e["expr"])) and "f" not in e:
        # suma de convoluciones escrita con «∗» (2026-12-07)
        S = distribuciones_criba_abstracta.convolucion_combinada(str(e["expr"]), var, trace)
        sello = V.Seal(V.VERIFIED, "suma de convoluciones de distribuciones",
                       "cada término por convolucion_distribuciones; suma comprobada en puntos")
        return _finalizar(peticion, trace, S.texto(), aproximado=None, sello=sello)
    if calculo == "convolucion" and distribuciones_criba_abstracta.necesita_criba_simbolica(
            str(e["expr"]), distribuciones_base.normaliza_escalon(str(e.get("f", ""))), var):
        f_txt = distribuciones_base.normaliza_escalon(str(e.get("f", "")))
        try:
            r = distribuciones_criba_abstracta.criba_simbolica(str(e["expr"]), f_txt, var, trace)
            metodo = "criba simbólica f * δ(t − τ) = f(t − τ)"
        except UnsupportedError:
            if distribuciones_criba_abstracta.funcion_abstracta(f_txt, var) is None:
                raise
            # entrada abstracta y núcleo con tramos: integrales en s (2026-12-07)
            r = distribuciones_criba_abstracta.convolucion_abstracta(str(e["expr"]), f_txt, var, trace)
            metodo = "x ∗ h por tramos: ∫_{t−b}^{t−a} h(t − s)·x(s) ds"
        avisos = (f"hipótesis: {r['hipotesis']}",)
        if r.get("aproximado"):
            # posiciones solo numéricas (2026-12-07): el resultado lleva decimales
            sello = V.Seal(V.NUMERIC_ONLY, metodo,
                           "posiciones conocidas solo numéricamente (12 cifras)")
            avisos += ("hay posiciones sin forma cerrada: límites y áreas con 12 cifras",)
        else:
            sello = V.Seal(V.VERIFIED, metodo, "contrastada con instancias concretas")
        return _finalizar(peticion, trace, r["resultado"], aproximado=None, sello=sello,
                          avisos=avisos)
    u0 = _fraccion(e, "u0") if e.get("u0") is not None else None
    D = distribuciones_lectura.leer(str(e["expr"]), var, trace, u0=u0)
    if calculo == "leer":
        texto = D.texto()
        sello = V.Seal(V.VERIFIED, "cribado y escala de δ", "áreas evaluadas en t₀")
    elif calculo == "derivada":
        dD = distribuciones_derivada_integral.derivada(D, trace)
        texto = dD.texto()
        sello = _sello_derivada_distribucion(D, dD, trace)
    elif calculo == "integral":
        a, b = _fraccion(e, "desde"), _fraccion(e, "hasta")
        valor = distribuciones_derivada_integral.integral(D, a, b, extremo=e.get("extremo"), trace=trace)
        texto = mvexpr_presentacion.text(valor)
        sello = V.Seal(V.VERIFIED, "integral de cada tramo (Barrow) + áreas de las deltas",
                       texto)
    elif calculo == "convolucion":
        # el escalón se escribe igual que en expr: u(t) es el escalón de Heaviside
        f = _expresion_de({**e, "f": distribuciones_base.normaliza_escalon(str(e.get("f", "")))}, "f")
        valor = distribuciones_convolucion.convolucion_con_impulsos(f, D, trace)
        texto = mvexpr_presentacion.text(valor)
        sello = V.Seal(V.VERIFIED, "f * δ(t − t₀) = f(t − t₀)", texto)
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    if D.aproximada and sello.verdict == V.VERIFIED:
        aviso = ("hay posiciones que solo se conocen numéricamente: raíces sin forma exacta, "
                 "aisladas por el teorema de Sturm (su número es exacto, su valor no)")
        trace.aviso("distribucion.aproximada", aviso)
        sello = V.Seal(V.NUMERIC_ONLY, sello.method, sello.detail)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, avisos=(aviso,))
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


def _fraccion(e: dict, clave: str, defecto: str | None = None) -> Fraction:
    valor = e.get(clave, defecto)
    if valor is None:
        raise C.error("BAD_INPUT", f"falta '{clave}'")
    exacto = mvexpr_valor_exacto.exact_value(_expr(str(valor)))
    if exacto is None:
        raise C.error("BAD_INPUT", f"'{clave}' tiene que ser un número racional exacto")
    return Fraction(exacto)


def _sello_derivada_distribucion(D, dD, trace: Trace) -> V.Seal:
    """Second path: ∫ₐᵇ D′ = D(b) − D(a) between points off the breaks."""
    from academic_core.domain.circuits.mathlab import distribuciones_derivada_integral

    cortes = [t.hasta for t in D.tramos if t.hasta is not None]
    cortes += [i.posicion for i in D.impulsos]
    if not cortes:
        return V.Seal(V.VERIFIED, "sin saltos: derivada ordinaria", "")
    a = min(cortes, key=lambda p: p.x).mas(Fraction(-1, 3))
    b = max(cortes, key=lambda p: p.x).mas(Fraction(1, 3))
    # impulses of D become δ⁽ᵏ⁺¹⁾ in D′, whose integral is 0 strictly inside (a, b):
    # the identity ∫ D′ = D(b) − D(a) still holds with the ordinary values at a and b
    try:
        incremento = expresiones_ast.Sub(mvexpr_walk.substitute(D.ordinaria(b), D.var, b.expr),
                            mvexpr_walk.substitute(D.ordinaria(a), D.var, a.expr))
        integral = distribuciones_derivada_integral.integral(dD, a, b)
    except Exception as exc:  # noqa: BLE001 - no second path is a lower seal
        return V.Seal(V.NUMERIC_ONLY, "sin segundo camino", str(exc))
    x, y = mvexpr_evaluacion_especiales.evaluate(integral), mvexpr_evaluacion_especiales.evaluate(incremento)
    if x is None or y is None or abs(x - y) > 1e-9 * max(1.0, abs(y)):
        return V.Seal(V.DISCREPANT, "∫ D′ = incremento de D", f"{x} ≠ {y}")
    trace.verificacion("distribucion.barrow",
                       f"∫ de {a} a {b} de D′ = D({b}) − D({a}) contando las deltas")
    return V.Seal(V.VERIFIED, "∫ D′ = incremento de D, con las deltas", mvexpr_presentacion.text(integral))


C.registrar("gamma", _gamma_calc)
C.registrar("distribucion", _distribucion)
