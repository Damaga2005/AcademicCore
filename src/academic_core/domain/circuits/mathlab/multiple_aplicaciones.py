# SPDX-License-Identifier: MIT
"""Masa, centro de masas y leibniz, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: masa, centro_masas, Leibniz, leibniz.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.multiple_base import (
    Resultado,
    _error,
    _no,
    es_infinito,
    leer,
)
from academic_core.domain.circuits.mathlab.multiple_cuadratura import compilar, numerica
from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio
from academic_core.domain.circuits.mathlab.multiple_iterada_coordenadas import (
    _con_alias,
    en_coordenadas,
    iterada,
)
from academic_core.domain.circuits.mathlab.multiple_primitiva import primitiva
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def masa(densidad, limites, sistema: str = "cartesianas",
         trace: Trace | None = None) -> Resultado:
    trace = trace if trace is not None else Trace()
    trace.regla("multiple.masa", "M = ∫ densidad dV")
    if sistema == "cartesianas":
        return iterada(densidad, limites, trace)
    return en_coordenadas(densidad, sistema, limites, trace)


def centro_masas(densidad, limites, sistema: str = "cartesianas",
                 trace: Trace | None = None) -> tuple[Resultado, list[Resultado]]:
    """(M, [x̄, ȳ, (z̄)]) con x̄ = ∫x·ρ dV / M."""
    trace = trace if trace is not None else Trace()
    dim = len(limites)
    coords = ["x", "y", "z"][:dim]
    # Los alias (θ, φ, ρ) se resuelven sobre el TEXTO, antes de construir la
    # expresión: en cuanto la densidad es un Expr ya no queda texto al que
    # sustituir y _con_alias se queda sin hacer nada. Aplicarlos aquí es
    # idempotente, así que masa() puede volver a pasarlos sin efecto.
    densidad_txt = _con_alias(densidad, sistema)
    limites = [[_con_alias(x, sistema) for x in item] for item in limites]
    M = masa(densidad_txt, limites, sistema, trace)
    if abs(M.numerico) < 1e-300:
        raise _error("BAD_INPUT", "masa nula: no hay centro de masas")
    out = []
    for c in coords:
        mom = masa(expresiones_ast.Mul(leer(c), leer(densidad_txt)), limites, sistema, Trace())
        ex = None
        if mom.exacto is not None and M.exacto is not None:
            ex = _limpio(expresiones_ast.Div(mom.exacto, M.exacto))
        out.append(Resultado(ex, mom.numerico / M.numerico, mom.coincide and M.coincide))
        trace.regla("multiple.centro", f"{c}̄ = ∫{c}·ρ / M = " +
                    (mvexpr_presentacion.text(ex) if ex is not None else f"≈ {out[-1].numerico:.10g}"))
    return M, out


# ---------------------------------------------------------------------------
# derivación bajo el signo integral (Leibniz)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Leibniz:
    derivada: expresiones_ast.Expr | None       # F′(t) simbólica (None si solo numérica)
    valor: float | None            # F′(t₀) si se pidió t₀
    verificado: bool
    terminos: tuple[str, str, str]

    def texto(self) -> str:
        t = ("F′(t) = " + mvexpr_presentacion.text(self.derivada)) if self.derivada is not None else "F′(t₀)"
        if self.valor is not None:
            t += f"; F′(t₀) ≈ {self.valor:.12g}"
        return t


def _sust_simple(e: expresiones_ast.Expr, var: str, val: expresiones_ast.Expr) -> expresiones_ast.Expr:
    return _limpio(mvexpr_walk.substitute(e, var, val))


def _d1(e: expresiones_ast.Expr, v: str) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return _limpio(DM.differentiate(e, v))


def _comprueba_continuidad_region(exprs, x: str, t: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr,
                                  t0: float, trace: Trace) -> None:
    """f y ∂f/∂t continuas en {a(t) ≤ x ≤ b(t), |t − t₀| ≤ 0.1}: muestreo cerrado."""
    from academic_core.domain.circuits.mathlab import estudio_base

    if not any(mvexpr_walk.variables(g) & {x, t} for e in exprs for g, _ in estudio_base._fronteras_con_tipo(e)):
        trace.hipotesis("multiple.leibniz_c", "f y ∂f/∂t continuas", "sin denominadores, "
                        "logaritmos ni raíces: continuas en todo el plano")
        return
    fa, fb = compilar(a, [t]), compilar(b, [t])
    cs = [compilar(e, [x, t]) for e in exprs]
    if fa is None or fb is None or any(c is None for c in cs):
        trace.aviso("multiple.leibniz_sin_comprobar", "no se ha podido muestrear la región: "
                    "la continuidad de f y ∂f/∂t es una hipótesis no comprobada")
        return
    for i in range(21):
        tt = t0 - 0.1 + 0.2 * i / 20
        try:
            lo, hi = fa([tt]), fb([tt])
        except (ValueError, ZeroDivisionError, OverflowError):
            raise _error("HYPOTHESIS", f"los límites no están definidos en t = {tt:.6g}") from None
        for j in range(21):
            xx = lo + (hi - lo) * j / 20
            for e, c in zip(exprs, cs):
                try:
                    v = c([xx, tt])
                    ok = isinstance(v, float) and math.isfinite(v)
                except (ValueError, ZeroDivisionError, OverflowError, TypeError):
                    ok = False
                if not ok:
                    raise _error("HYPOTHESIS", f"{mvexpr_presentacion.text(e)} no es continua (no está definida "
                                 f"o es infinita) en ({x}, {t}) ≈ ({xx:.6g}, {tt:.6g}), dentro "
                                 "de la región: la regla de Leibniz no se aplica tal cual")
    trace.hipotesis("multiple.leibniz_c", "f y ∂f/∂t continuas en la región",
                    "comprobado en una rejilla cerrada alrededor de t₀ (numérico)")


def leibniz(f, x: str, t: str, a, b, t0=None, trace: Trace | None = None) -> Leibniz:
    """d/dt ∫_{a(t)}^{b(t)} f(x, t) dx = f(b(t), t)·b′(t) − f(a(t), t)·a′(t) + ∫ ∂f/∂t dx.

    Hipótesis: f y ∂f/∂t continuas en la región, a y b de clase C¹. Segundo camino:
    calcular G(t) = ∫ f dx con Barrow y derivarla."""
    from academic_core.domain.circuits.mathlab import verify as V

    trace = trace if trace is not None else Trace()
    f, a, b = leer(f), leer(a), leer(b)
    libres = (mvexpr_walk.variables(f) | mvexpr_walk.variables(a) | mvexpr_walk.variables(b)) - {x, t}
    if libres:
        raise _error("BAD_INPUT", f"variables desconocidas: {', '.join(sorted(libres))}")
    if x in mvexpr_walk.variables(a) | mvexpr_walk.variables(b):
        raise _error("BAD_INPUT", f"los límites no pueden depender de {x}")
    if es_infinito(a) or es_infinito(b):
        raise _no("límites infinitos: la derivación bajo el signo integral necesita "
                  "convergencia uniforme, que aquí no se comprueba")
    trace.metodo("multiple.leibniz", "regla de Leibniz con términos de frontera",
                 why="derivar F(t) = ∫_{a(t)}^{b(t)} f(x, t) dx: lo que cambia es el "
                     "integrando y también los extremos")
    ft = _d1(f, t)
    da, db = _d1(a, t), _d1(b, t)
    for nombre, e in (("a", a), ("b", b)):
        ok_c1 = not any(mvexpr_walk.variables(g) & {t}
                        for g, _ in __import__(
                            "academic_core.domain.circuits.mathlab.estudio",
                            fromlist=["_fronteras_con_tipo"])._fronteras_con_tipo(e))
        if not ok_c1:
            trace.aviso("multiple.leibniz_c1", f"{nombre}(t) = {mvexpr_presentacion.text(e)} puede no ser C¹ en "
                        "todo t: la fórmula vale donde lo sea")
    t0e = None if t0 is None else leer(t0)
    t0f = None if t0e is None else float(mvexpr_evaluacion_especiales.valor_real(t0e, {}))
    if t0f is not None:
        _comprueba_continuidad_region([f, ft], x, t, a, b, t0f, trace)
    else:
        trace.hipotesis("multiple.leibniz_c", "f y ∂f/∂t continuas en la región",
                        "sin t₀ no se muestrea: es hipótesis del enunciado")
    borde_b = _limpio(expresiones_ast.Mul(_sust_simple(f, x, b), db))
    borde_a = _limpio(expresiones_ast.Mul(_sust_simple(f, x, a), da))
    trace.regla("multiple.leibniz_bordes", f"f(b, t)·b′ = {mvexpr_presentacion.text(borde_b)}; "
                f"f(a, t)·a′ = {mvexpr_presentacion.text(borde_a)}", why="términos de frontera")
    try:
        P = primitiva(ft, x, trace)
        interior = _limpio(expresiones_ast.Sub(_sust_simple(P, x, b), _sust_simple(P, x, a)))
        trace.regla("multiple.leibniz_interior", f"∫ ∂f/∂t dx = {mvexpr_presentacion.text(interior)}",
                    why="∂f/∂t integrada en x con Barrow (t constante)")
        derivada = _limpio(expresiones_ast.Add(expresiones_ast.Sub(borde_b, borde_a), interior))
    except UnsupportedError:
        derivada = None
        trace.aviso("multiple.leibniz_numerico", "∂f/∂t sin primitiva exacta en x")
    verificado = False
    # segundo camino: G(t) exacta y derivada
    try:
        Pf = primitiva(f, x, Trace())
        G = _limpio(expresiones_ast.Sub(_sust_simple(Pf, x, b), _sust_simple(Pf, x, a)))
        dG = _d1(G, t)
        if derivada is not None:
            iguales, metodo, _ = V.check_equivalence(dG, derivada)
            if not iguales:
                malos = 0
                for s in (Fraction(3, 10), Fraction(7, 10), Fraction(13, 10)):
                    va = mvexpr_evaluacion_especiales.valor_real(derivada, {t: float(s)})
                    vb = mvexpr_evaluacion_especiales.valor_real(dG, {t: float(s)})
                    if va is None or vb is None or abs(va - vb) > 1e-9 * max(1.0, abs(va)):
                        malos += 1
                iguales = malos == 0
                metodo = "evaluación en t = 0.3, 0.7, 1.3"
            if iguales:
                verificado = True
                trace.verificacion("multiple.leibniz_G", f"d/dt de G(t) = {mvexpr_presentacion.text(G)} coincide "
                                   f"({metodo})", why="segundo camino: integrar primero y "
                                                      "derivar después")
            else:
                trace.aviso("multiple.leibniz_discrepa", f"d/dt G(t) = {mvexpr_presentacion.text(dG)} no coincide")
                raise _error("DISCREPANT", "la regla de Leibniz y la derivada de G(t) no "
                             "coinciden: revisa las hipótesis")
        else:
            derivada = dG
            verificado = False
            trace.regla("multiple.leibniz_G", f"F(t) = {mvexpr_presentacion.text(G)}; F′(t) = {mvexpr_presentacion.text(dG)}",
                        why="sin primitiva de ∂f/∂t: se integra f y se deriva (un solo camino)")
    except UnsupportedError:
        pass
    valor = None
    if t0f is not None:
        if derivada is not None:
            v = mvexpr_evaluacion_especiales.valor_real(_sust_simple(derivada, t, t0e), {})
            valor = None if v is None else float(v)
        if valor is None:
            # F′(t₀) numérica: bordes exactos + cuadratura de ∂f/∂t
            bb = mvexpr_evaluacion_especiales.valor_real(_sust_simple(borde_b, t, t0e), {})
            ba = mvexpr_evaluacion_especiales.valor_real(_sust_simple(borde_a, t, t0e), {})
            integ = numerica(_sust_simple(ft, t, t0e),
                             [(x, _sust_simple(a, t, t0e), _sust_simple(b, t, t0e))])
            if bb is None or ba is None:
                raise _error("DOMAIN", "los términos de frontera no están definidos en t₀")
            valor = float(bb) - float(ba) + integ
            h = 1e-4
            gm = numerica(_sust_simple(f, t, leer(Fraction(t0f - h).limit_denominator(10**9))),
                          [(x, _sust_simple(a, t, leer(Fraction(t0f - h).limit_denominator(10**9))),
                            _sust_simple(b, t, leer(Fraction(t0f - h).limit_denominator(10**9))))])
            gp = numerica(_sust_simple(f, t, leer(Fraction(t0f + h).limit_denominator(10**9))),
                          [(x, _sust_simple(a, t, leer(Fraction(t0f + h).limit_denominator(10**9))),
                            _sust_simple(b, t, leer(Fraction(t0f + h).limit_denominator(10**9))))])
            fd = (gp - gm) / (2 * h)
            if abs(fd - valor) <= 1e-5 * max(1.0, abs(valor)):
                trace.verificacion("multiple.leibniz_fd", f"diferencia centrada de G: {fd:.10g}")
            else:
                trace.aviso("multiple.leibniz_fd_discrepa", f"diferencia centrada {fd:.10g} "
                            f"frente a {valor:.10g}")
    return Leibniz(derivada, valor, verificado,
                   (mvexpr_presentacion.text(borde_b), mvexpr_presentacion.text(borde_a), "∫ ∂f/∂t dx"))
