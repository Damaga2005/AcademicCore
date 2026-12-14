# SPDX-License-Identifier: MIT
"""Picard, wronskiano y orden dos, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: picard, wronskiano, SolucionOrden2, orden_dos_reducible, reduccion_orden.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.edo_base import (
    Ecuacion,
    _a_sec,
    _bonito,
    _d,
    _det,
    _eq0,
    _error,
    _no,
    _prim,
    _simbolo,
    _sin_abs,
    leer,
    limpio,
)
from academic_core.domain.circuits.mathlab.edo_lineal_constante import (
    _verifica_simbolica,
)
from academic_core.domain.circuits.mathlab.edo_primer_orden import (
    _despeja,
    primer_orden,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def picard(F: str, t0="0", y0="1", iteraciones: int = 3, t: str = "t", y: str = "y",
           trace: Trace | None = None) -> list:
    """φ₀ = y₀, φₖ₊₁(t) = y₀ + ∫_{t₀}^t F(s, φₖ(s)) ds."""
    trace = trace if trace is not None else Trace()
    Fe = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(F))
    t0e, y0e = mvexpr_parser.parse(str(t0)), mvexpr_parser.parse(str(y0))
    phi = y0e
    salida = [phi]
    for k in range(iteraciones):
        integrando = _bonito(mvexpr_walk.substitute(Fe, y, phi))
        P = _prim(integrando, t)
        phi = _bonito(expresiones_ast.Add(y0e, expresiones_ast.Sub(P, mvexpr_walk.substitute(P, t, t0e))))
        # comprobación: φ′ = F(t, φ anterior)
        if not _eq0(expresiones_ast.Sub(_d(phi, t), integrando)):
            raise _error("DISCREPANT", "la iteración no deriva al integrando")
        salida.append(phi)
        trace.regla("picard.iteracion", f"φ{k + 1}({t}) = {mvexpr_presentacion.text(phi)}",
                    why="φₖ₊₁ = y₀ + ∫F(s, φₖ(s))ds; comprobada derivando")
    return salida


def wronskiano(funciones: list[str], t: str = "t", trace: Trace | None = None) -> expresiones_ast.Expr:
    trace = trace if trace is not None else Trace()
    fs = [mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(f)) for f in funciones]
    filas = []
    actual = fs
    for _ in range(len(fs)):
        filas.append(actual)
        actual = [_d(f, t) for f in actual]
    W = _bonito(_det(filas))
    trace.regla("wronskiano", f"W = {mvexpr_presentacion.text(W)}" + (
        " ≢ 0: las funciones son linealmente independientes" if not _eq0(W) else
        " ≡ 0 (no basta para concluir dependencia si no son soluciones de una misma EDO)"),
        why="determinante de las funciones y sus derivadas")
    return W


@dataclass
class SolucionOrden2:
    tipo: str               # "autonoma" o "semi_autonoma"
    solucion: str           # texto legible de la solución
    explicita: expresiones_ast.Expr | None
    implicita: expresiones_ast.Expr | None
    solucion_p: str         # solución intermedia de p


def _verifica_orden_dos(ec: Ecuacion, y_sol: expresiones_ast.Expr, trace: Trace) -> None:
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    y1 = limpio(DM.differentiate(y_sol, ec.t))
    y2 = limpio(DM.differentiate(y1, ec.t))
    subst_E = mvexpr_walk.substitute(ec.E, _simbolo(0), y_sol)
    subst_E = mvexpr_walk.substitute(subst_E, _simbolo(1), y1)
    subst_E = mvexpr_walk.substitute(subst_E, _simbolo(2), y2)
    subst_E = limpio(subst_E)
    if _eq0(subst_E):
        trace.verificacion("edo2.verificacion_simbolica", "E(t, y, y′, y″) ≡ 0 exactamente",
                           why="sustitución de la solución en la ecuación diferencial")
        return

    vars_E = mvexpr_walk.variables(subst_E)
    params = sorted(vars_E - {ec.t, "C", "C1", "C2", "K"})
    env_base = {"C": 0.7, "C1": 1.2, "C2": -0.5, "K": 1.4}
    for i, p_name in enumerate(params):
        env_base[p_name] = 1.7 + 0.6 * i

    probados = malos = 0
    for tv in (0.2, 0.4, 0.7, 1.1, 1.5):
        env = dict(env_base)
        env[ec.t] = tv
        v = mvexpr_evaluacion_especiales.valor_real(subst_E, env)
        if v is None:
            continue
        probados += 1
        if abs(v) > 1e-6:
            malos += 1
    if malos or probados < 2:
        raise _error("DISCREPANT", "la solución no verifica la ecuación (desviación residual)")
    trace.verificacion("edo2.verificacion_puntos",
                       f"E(t, y, y′, y″) = 0 verificado en {probados} puntos numéricos",
                       why="evaluación numérica en el dominio")


def orden_dos_reducible(texto: str, t: str = "t", y: str = "y", inicial: tuple | None = None,
                        trace: Trace | None = None) -> SolucionOrden2:
    """Resuelve ecuaciones de orden 2 reducibles:
    1. Autónomas F(y, y′, y″) = 0 (falta t): cambio y′ = p(y), y″ = p·dp/dy.
    2. Sin variable dependiente F(t, y′, y″) = 0 (falta y): cambio y′ = p(t), y″ = p′(t).
    """
    trace = trace if trace is not None else Trace()
    ec = leer(texto, t, y)
    if ec.orden != 2:
        raise _error("BAD_INPUT", "la reducción de orden autónoma/semi-autónoma es para orden 2")

    falta_t = t not in mvexpr_walk.variables(ec.E)
    falta_y = _simbolo(0) not in mvexpr_walk.variables(ec.E)

    if not falta_t and not falta_y:
        raise _no("la ecuación depende explícitamente tanto de la variable independiente como de y; "
                  "no es reducible por ausencia de t o y")

    if falta_t:
        # F(y, y', y'') = 0: autónoma
        trace.regla("edo2.autonoma", f"Ecuación autónoma (falta {t}): cambio y′ = p({y}), y″ = p·dp/d{y}",
                    why=f"reduce el orden a 1 tomando {y} como variable independiente")
        E_p = mvexpr_walk.substitute(ec.E, _simbolo(2), expresiones_ast.Mul(expresiones_ast.Sym("p"), expresiones_ast.Sym("p_prime")))
        E_p = mvexpr_walk.substitute(E_p, _simbolo(1), expresiones_ast.Sym("p"))
        E_p = mvexpr_walk.substitute(E_p, _simbolo(0), expresiones_ast.Sym(y))

        raw_txt = mvexpr_presentacion.text(limpio(E_p)).replace("p_prime", "p'")
        texto_p = f"{raw_txt} = 0"
        init_p = None
        if inicial is not None:
            init_p = (str(inicial[1]), str(inicial[2]))

        r_p = primer_orden(texto_p, t=y, y="p", inicial=init_p, trace=trace)

        p_expr = r_p.explicita
        if p_expr is None and r_p.implicita is not None:
            p_expr = _despeja(r_p.implicita, expresiones_ast.Num(Fraction(0)), "p")
        if p_expr is None:
            raise _no(f"no se puede despejar explícitamente p({y}) a partir de {r_p.solucion}")

        trace.regla("edo2.separacion", f"Segunda etapa: d{y}/d{t} = {mvexpr_presentacion.text(p_expr)} (separable)",
                    why="resolución de la ecuación en cuadraturas para y")
        if inicial is None and "C" in mvexpr_walk.variables(p_expr):
            p_expr = mvexpr_walk.substitute(p_expr, "C", expresiones_ast.Sym("C1"))
        eq_y_txt = f"{y}' = {mvexpr_presentacion.text(p_expr)}"
        init_y = (str(inicial[0]), str(inicial[1])) if inicial is not None else None
        r_y = primer_orden(eq_y_txt, t=t, y=y, inicial=init_y, trace=trace)

        y_sol_expr = r_y.explicita if r_y.explicita is not None else r_y.implicita
        _verifica_orden_dos(ec, y_sol_expr, trace)
        return SolucionOrden2("autonoma", r_y.solucion, r_y.explicita, r_y.implicita, r_p.solucion)

    else:
        # F(t, y', y'') = 0: semi-autónoma (falta y)
        trace.regla("edo2.sin_y", f"Falta {y}: cambio y′ = p({t}), y″ = p′({t})",
                    why=f"reduce el orden a 1 en la variable p = {y}′")
        E_p = mvexpr_walk.substitute(ec.E, _simbolo(2), expresiones_ast.Sym("p_prime"))
        E_p = mvexpr_walk.substitute(E_p, _simbolo(1), expresiones_ast.Sym("p"))
        raw_txt = mvexpr_presentacion.text(limpio(E_p)).replace("p_prime", "p'")
        texto_p = f"{raw_txt} = 0"
        init_p = None
        if inicial is not None:
            init_p = (str(inicial[0]), str(inicial[2]))

        r_p = primer_orden(texto_p, t=t, y="p", inicial=init_p, trace=trace)
        p_expr = r_p.explicita
        if p_expr is None and r_p.implicita is not None:
            p_expr = _despeja(r_p.implicita, expresiones_ast.Num(Fraction(0)), "p")
        if p_expr is None:
            raise _no(f"no se puede despejar explícitamente p({t}) a partir de {r_p.solucion}")

        trace.regla("edo2.integracion", f"Segunda etapa: {y}({t}) = ∫ {mvexpr_presentacion.text(p_expr)} d{t} + C₂",
                    why=f"integración directa de la derivada p = {y}′")
        p_simpl = _sin_abs(_a_sec(p_expr))
        prim_p = _prim(p_simpl, t)

        C2 = expresiones_ast.Sym("C2")
        if inicial is not None:
            t0e, y0e = mvexpr_parser.parse(str(inicial[0])), mvexpr_parser.parse(str(inicial[1]))
            prim_t0 = mvexpr_walk.substitute(prim_p, t, t0e)
            c2_val = _bonito(expresiones_ast.Sub(y0e, prim_t0))
            y_sol_expr = _bonito(expresiones_ast.Add(prim_p, c2_val))
        else:
            y_sol_expr = _bonito(expresiones_ast.Add(prim_p, C2))

        _verifica_orden_dos(ec, y_sol_expr, trace)
        sol_txt = f"{y} = {mvexpr_presentacion.text(y_sol_expr)}"
        return SolucionOrden2("semi_autonoma", sol_txt, y_sol_expr, None, r_p.solucion)


def reduccion_orden(ecuacion: str, y1: str | None = None, t: str = "t", trace: Trace | None = None):
    """y″ + p(t)y′ + q(t)y = 0 con y₁ conocida o reducción autónoma/sin y."""
    trace = trace if trace is not None else Trace()
    if y1 is None:
        return orden_dos_reducible(ecuacion, t=t, trace=trace)
    ec = leer(ecuacion, t)
    if ec.orden != 2:
        raise _error("BAD_INPUT", "la reducción de orden es para orden 2")
    a2 = ec.coefs[2]
    p = _bonito(expresiones_ast.Div(ec.coefs[1], a2))
    y1e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(y1))
    if not _eq0(expresiones_ast.Add(expresiones_ast.Add(expresiones_ast.Mul(ec.coefs[2], _d(_d(y1e, t), t)),
                              expresiones_ast.Mul(ec.coefs[1], _d(y1e, t))), expresiones_ast.Mul(ec.coefs[0], y1e))):
        raise _error("BAD_INPUT", f"{y1} no es solución de la homogénea")
    mu = _sin_abs(_bonito(expresiones_ast.Call("exp", (expresiones_ast.Neg(_sin_abs(_prim(p, t))),))))
    v = _prim(expresiones_ast.Div(mu, expresiones_ast.Pow(y1e, expresiones_ast.Num(2))), t)
    y2 = _bonito(expresiones_ast.Mul(y1e, v))
    trace.regla("reduccion.orden", f"y₂ = y₁∫e^(−∫p)/y₁² dt = {mvexpr_presentacion.text(y2)}",
                why="y = v·y₁ reduce la ecuación a primer orden en v′")
    homog = Ecuacion(t, "y", 2, ec.coefs, expresiones_ast.Num(Fraction(0)), "", True, ec.E)
    _verifica_simbolica(homog, y2, trace)
    return y2
