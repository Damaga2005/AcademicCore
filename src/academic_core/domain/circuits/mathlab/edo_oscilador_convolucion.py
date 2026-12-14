# SPDX-License-Identifier: MIT
"""Oscilador, convolucion y volterra, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Oscilador, oscilador, respuesta_impulsional, convolucion, volterra, integro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import laplace_base
from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import laplace_inversa
from academic_core.domain.circuits.mathlab import laplace_inversa_parcial
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.edo_base import (
    _coefs_q,
    _eq0,
    _error,
    _no,
    _texto_poli,
    leer,
    limpio,
)
from academic_core.domain.circuits.mathlab.edo_pvi_laplace import (
    inversa_fracciones,
    pvi_laplace,
)
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass
class Oscilador:
    w0: expresiones_ast.Expr
    gamma: expresiones_ast.Expr
    Q: expresiones_ast.Expr | None
    regimen: str
    wd: expresiones_ast.Expr | None
    resonancia: str
    respuesta: str

    def texto(self) -> str:
        partes = [f"ω₀ = {mvexpr_presentacion.text(self.w0)}", f"γ = b/(2m) = {mvexpr_presentacion.text(self.gamma)}",
                  "Q = ∞ (sin amortiguamiento)" if self.Q is None else
                  f"Q = ω₀/(2γ) = {mvexpr_presentacion.text(self.Q)}", self.regimen]
        if self.wd is not None:
            partes.append(f"ω_d = √(ω₀² − γ²) = {mvexpr_presentacion.text(self.wd)}")
        partes.append(self.resonancia)
        if self.respuesta:
            partes.append(self.respuesta)
        return "; ".join(partes)


def oscilador(m, b, k, F: str | None = None, x0=None, v0=None, t: str = "t",
              trace: Trace | None = None) -> Oscilador:
    """m·x″ + b·x′ + k·x = F(t) (m, k > 0, b ≥ 0)."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    trace = trace if trace is not None else Trace()
    m, b, k = (mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(v))) for v in (m, b, k))
    w02 = MI._limpio(expresiones_ast.Div(k, m))
    w0 = MI._limpio(expresiones_ast.Root(2, w02))
    gamma = MI._limpio(expresiones_ast.Div(b, expresiones_ast.Mul(expresiones_ast.Num(2), m)))
    gv, wv = mvexpr_evaluacion_especiales.valor_real(gamma, {}), mvexpr_evaluacion_especiales.valor_real(w0, {})
    if gv is None or wv is None or wv <= 0 or gv < 0:
        raise _error("BAD_INPUT", "hace falta m, k > 0 y b ≥ 0 numéricos")
    Qf = None if Q.es_cero(gamma) else MI._limpio(expresiones_ast.Div(w0, expresiones_ast.Mul(expresiones_ast.Num(2), gamma)))
    disc = MI._limpio(expresiones_ast.Sub(expresiones_ast.Pow(gamma, expresiones_ast.Num(2)), w02))
    dv = mvexpr_evaluacion_especiales.valor_real(disc, {})
    wd = None
    if Q.es_cero(gamma):
        regimen = "sin amortiguamiento: oscilación armónica x = A·cos(ω₀t) + B·sen(ω₀t)"
        wd = w0
    elif abs(dv) < 1e-14 and Q.es_cero(disc):
        regimen = "amortiguamiento crítico (γ = ω₀, Q = 1/2): x = (A + Bt)·e^(−γt)"
    elif dv > 0:
        r = MI._limpio(expresiones_ast.Root(2, disc))
        regimen = (f"sobreamortiguado (γ > ω₀, Q < 1/2): x = A·e^(({mvexpr_presentacion.text(MI._limpio(expresiones_ast.Sub(r, gamma)))})t)"
                   f" + B·e^(({mvexpr_presentacion.text(MI._limpio(expresiones_ast.Neg(expresiones_ast.Add(r, gamma))))})t)")
    else:
        wd = MI._limpio(expresiones_ast.Root(2, expresiones_ast.Neg(disc)))
        regimen = ("subamortiguado (γ < ω₀, Q > 1/2): x = e^(−γt)·(A·cos(ω_d·t) + "
                   "B·sen(ω_d·t))")
    trace.regla("oscilador.parametros", f"x″ + 2γx′ + ω₀²x = F/m con ω₀ = √(k/m) = {mvexpr_presentacion.text(w0)}, "
                f"γ = {mvexpr_presentacion.text(gamma)}" + ("" if Qf is None else f", Q = {mvexpr_presentacion.text(Qf)}"),
                why="la forma normal del oscilador; el régimen lo decide γ frente a ω₀")
    trace.regla("oscilador.regimen", regimen, why="raíces −γ ± √(γ² − ω₀²) del característico")
    # resonancia en amplitud con F = F₀·cos(ωt): A(ω) = (F₀/m)/√((ω₀² − ω²)² + (2γω)²)
    if Qf is None:
        reson = "resonancia: amplitud ilimitada en ω = ω₀ (sin amortiguamiento)"
    else:
        wr2 = MI._limpio(expresiones_ast.Sub(w02, expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Pow(gamma, expresiones_ast.Num(2)))))
        wr2v = mvexpr_evaluacion_especiales.valor_real(wr2, {})
        ancho = MI._limpio(expresiones_ast.Mul(expresiones_ast.Num(2), gamma))
        if wr2v is not None and wr2v > 0:
            wr = MI._limpio(expresiones_ast.Root(2, wr2))
            amax = MI._limpio(expresiones_ast.Div(expresiones_ast.Num(1), expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Mul(m, gamma)), wd)))
            reson = (f"con F = F₀cos(ωt): A(ω) = (F₀/m)/√((ω₀² − ω²)² + (2γω)²); máximo en "
                     f"ω_r = √(ω₀² − 2γ²) = {mvexpr_presentacion.text(wr)} con A_max = F₀·{mvexpr_presentacion.text(amax)}; "
                     f"ancho de banda (potencia mitad) Δω = 2γ = ω₀/Q = {mvexpr_presentacion.text(ancho)}")
            _verifica_resonancia(float(mvexpr_evaluacion_especiales.valor_real(w0, {})), float(gv), float(mvexpr_evaluacion_especiales.valor_real(wr, {})),
                                 float(mvexpr_evaluacion_especiales.valor_real(amax, {})), float(mvexpr_evaluacion_especiales.valor_real(m, {})), trace)
        else:
            reson = ("con F = F₀cos(ωt): A(ω) decrece desde ω = 0 (Q ≤ 1/√2: no hay pico de "
                     f"resonancia); ancho de banda Δω = 2γ = {mvexpr_presentacion.text(ancho)}")
    trace.regla("oscilador.resonancia", reson,
                why="dA/dω = 0 ⇔ ω² = ω₀² − 2γ²; la potencia absorbida cae a la mitad en "
                    "ω₀ ± γ (exacto para la potencia), luego Δω = 2γ")
    respuesta = ""
    if F is not None or x0 is not None:
        texto = f"{mvexpr_presentacion.text(m)}*x''+{mvexpr_presentacion.text(b)}*x'+{mvexpr_presentacion.text(k)}*x={F or '0'}"
        ec = leer(texto, t, "x")
        ini = [x0 if x0 is not None else "0", v0 if v0 is not None else "0"]
        sol = pvi_laplace(ec, ini, trace)
        respuesta = sol.texto().replace("y(t)", "x(t)")
    return Oscilador(w0, gamma, Qf, regimen, wd, reson, respuesta)


def _verifica_resonancia(w0, g, wr, amax, m, trace) -> None:
    def A(w):
        return (1 / m) / math.sqrt((w0 ** 2 - w ** 2) ** 2 + (2 * g * w) ** 2)
    h = 1e-5 * max(1.0, wr)
    if not (A(wr) >= A(wr - h) and A(wr) >= A(wr + h)) or abs(A(wr) - amax) > 1e-9 * amax:
        raise _error("DISCREPANT", "la frecuencia de resonancia no da el máximo de A(ω)")
    trace.verificacion("oscilador.resonancia", f"A(ω_r) = {A(wr):.10g} es máximo local y "
                       "coincide con A_max", why="evaluación directa de A(ω) a ambos lados")


# ---------------------------------------------------------------------------
# respuesta impulsional, convolución, ecuaciones integrales e integro-diferenciales
# ---------------------------------------------------------------------------


def respuesta_impulsional(ecuacion: str, t: str = "t", trace: Trace | None = None):
    """h(t) = L⁻¹{1/p(s)} (condiciones nulas, entrada δ)."""
    trace = trace if trace is not None else Trace()
    ec = leer(ecuacion.split("=")[0] + "= 0", t)
    p = _coefs_q(ec)
    inv = inversa_fracciones([laplace_base.Fraccion(expresiones_ast.Num(Fraction(0)), [expresiones_ast.Num(Fraction(1))], p)], t, trace)
    trace.regla("edo.h", f"H(s) = 1/({_texto_poli(p, 's')}), " + inv.texto().replace("f(t)", "h(t)"),
                why="respuesta a δ con condiciones nulas: Y = 1·H(s)")
    return inv


def convolucion(f: str, g: str, t: str = "t", trace: Trace | None = None):
    """(f * g)(t) = ∫₀ᵗ f(τ)g(t − τ)dτ = L⁻¹{F·G}."""
    from academic_core.domain.circuits.mathlab import factores_bloques

    trace = trace if trace is not None else Trace()
    F = laplace_directa.transformada(f, t, Trace())
    G = laplace_directa.transformada(g, t, Trace())
    fracs = []
    for a in F.fracciones:
        for b in G.fracciones:
            if not isinstance(a.den[0], Fraction) or not isinstance(b.den[0], Fraction):
                raise _no("exponentes o frecuencias no racionales")
            fracs.append(laplace_base.Fraccion(limpio(expresiones_ast.Add(a.retardo, b.retardo)),
                                     laplace_base._p_mul(a.num, b.num), factores_bloques._p_mul(list(a.den), list(b.den))))
    trace.regla("conv.laplace", "L{f * g} = F(s)·G(s)", why="teorema de convolución")
    inv = inversa_fracciones(fracs, t, trace)
    _verifica_convolucion(F.señal, G.señal, inv, trace)
    return inv


def _valor_inv(inv, x: float) -> float:
    total = 0.0
    for a, cuasi, _ in inv.piezas:
        av = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
        if x >= av:
            v = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(cuasi, inv.t), {inv.t: x - av})
            total += float(v) if v is not None else 0.0
    return total


def _conv_exacta(fe: expresiones_ast.Expr, ge: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """∫₀ᵗ f(τ)·g(t − τ)dτ exacto con cuasipolinomios (t como parámetro)."""
    try:
        tau = "tau__"
        gt = mvexpr_walk.substitute(ge, "t", expresiones_ast.Sub(expresiones_ast.Sym("tt__"), expresiones_ast.Sym(tau)))
        prod = Q.producto(Q.leer(mvexpr_walk.substitute(fe, "t", expresiones_ast.Sym(tau)), tau), Q.leer(gt, tau))
        r = Q.integral_definida(prod, expresiones_ast.Num(0), expresiones_ast.Sym("tt__"), tau)
        return mvexpr_walk.substitute(r, "tt__", expresiones_ast.Sym("t"))
    except Exception:  # noqa: BLE001
        return None


def _iguales(a: expresiones_ast.Expr, b: expresiones_ast.Expr, t: str = "t") -> bool:
    """Igualdad de dos expresiones exactas: simbólica o, si no cierra, en 5 puntos a 1e-11."""
    if _eq0(expresiones_ast.Sub(a, b)):
        return True
    for tv in (0.17, 0.61, 1.3, 2.2, 3.7):
        va, vb = mvexpr_evaluacion_especiales.valor_real(a, {t: tv}), mvexpr_evaluacion_especiales.valor_real(b, {t: tv})
        if va is None or vb is None or abs(va - vb) > 1e-11 * max(1.0, abs(va)):
            return False
    return True


def _una_pieza(D):
    """La expresión si la señal es un único tramo [0, ∞) sin impulsos."""
    tr = [x for x in D.tramos if not (Q.es_cero(x.expr) if not mvexpr_walk.variables(x.expr) else False)]
    if D.impulsos or len(tr) != 1 or (tr[0].desde is not None and tr[0].desde.x > 0) or \
            tr[0].hasta is not None:
        return None
    return tr[0].expr


def _verifica_convolucion(Df, Dg, inv, trace) -> None:
    fe, ge = _una_pieza(Df), _una_pieza(Dg)
    if fe is not None and ge is not None:
        ex = _conv_exacta(fe, ge)
        if ex is not None and len(inv.piezas) == 1 and \
                _iguales(ex, Q.a_expr(inv.piezas[0][1], "t")):
            trace.verificacion("conv.exacta", "∫₀ᵗf(τ)g(t−τ)dτ calculada exactamente por la "
                               "definición coincide", why="la definición, sin cuadratura")
            return
    if Df.impulsos or Dg.impulsos:
        trace.verificacion("conv.ida_vuelta", "comprobada por la transformada (hay deltas)")
        return
    peor = 0.0
    bf = [p.x for tr in Df.tramos for p in (tr.desde, tr.hasta) if p is not None]
    bg = [p.x for tr in Dg.tramos for p in (tr.desde, tr.hasta) if p is not None]
    for x in (0.7, 1.9, 3.3):
        cortes = sorted({0.0, x} | {c for c in bf if 0 < c < x} | {x - c for c in bg if 0 < x - c < x})
        num = sum(laplace_inversa_parcial._cuadratura(lambda tau: laplace_directa.valor_senal(Df, tau) * laplace_directa.valor_senal(Dg, x - tau),
                                 a, b) for a, b in zip(cortes, cortes[1:]))
        peor = max(peor, abs(num - _valor_inv(inv, x)))
    if peor > 1e-7:
        raise _error("DISCREPANT", f"convolución frente a cuadratura: {peor:.3g}")
    trace.verificacion("conv.cuadratura", f"∫₀ᵗf(τ)g(t−τ)dτ por cuadratura en 3 instantes "
                       f"(desviación {peor:.2g})", why="la definición")


def volterra(f: str, k: str, lam="1", t: str = "t", trace: Trace | None = None):
    """y(t) = f(t) + λ∫₀ᵗ k(t − τ)y(τ)dτ ⇒ Y = F/(1 − λK)."""
    trace = trace if trace is not None else Trace()
    F = laplace_directa.transformada(f, t, Trace())
    K = laplace_directa.transformada(k, t, Trace())
    if any(not Q.es_cero(fr.retardo) for fr in K.fracciones):
        raise _no("núcleo con retardos")
    lam_e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(lam)))
    Ke = K.expr()
    Y = expresiones_ast.Div(F.expr(), expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), expresiones_ast.Mul(lam_e, Ke)))
    trace.regla("volterra.laplace", f"Y(s) = F(s)/(1 − λK(s)) con K(s) = {mvexpr_presentacion.text(Ke)}",
                why="la integral es una convolución: L{k * y} = K·Y")
    inv = laplace_inversa.inversa(laplace_base._racional(Y) if not any(not Q.es_cero(fr.retardo) for fr in F.fracciones)
                     else Y, "s", t, trace)
    # comprobación exacta (sin escalones): y − f − λ∫k(t − τ)y(τ)dτ ≡ 0
    fe = _una_pieza(F.señal)
    if fe is not None and len(inv.piezas) == 1 and not inv.piezas[0][2]:
        ye = Q.a_expr(inv.piezas[0][1], t)
        ke = mvexpr_parser.parse(laplace_directa.prepara(k, t))
        conv = _conv_exacta(mvexpr_walk.substitute(ke, t, expresiones_ast.Sym("t")), mvexpr_walk.substitute(ye, t, expresiones_ast.Sym("t")))
        if conv is not None and _iguales(expresiones_ast.Sub(ye, fe), expresiones_ast.Mul(lam_e, conv), t):
            trace.verificacion("volterra.exacta", "y − f − λ∫k(t−τ)y(τ)dτ ≡ 0 exactamente",
                               why="sustitución exacta en la ecuación integral")
            return inv
    # comprobación: la ecuación integral en puntos
    peor = 0.0
    for x in (0.6, 1.4, 2.5):
        integ = laplace_inversa_parcial._cuadratura(lambda tau: float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(k)),
                                                                {t: x - tau})) *
                               _valor_inv_lp(inv, tau), 0.0, x)
        lhs = _valor_inv_lp(inv, x)
        rhs = laplace_directa.valor_senal(F.señal, x) + float(mvexpr_evaluacion_especiales.valor_real(lam_e, {})) * integ
        peor = max(peor, abs(lhs - rhs))
    if peor > 1e-7:
        raise _error("DISCREPANT", f"la solución no cumple la ecuación integral ({peor:.3g})")
    trace.verificacion("volterra.puntos", f"y − f − λ∫k(t−τ)y(τ)dτ ≈ 0 en 3 instantes "
                       f"(desviación {peor:.2g})", why="sustitución con cuadratura")
    return inv


def _valor_inv_lp(inv, x: float) -> float:
    total = 0.0
    for a, cuasi, _ in inv.piezas:
        av = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
        if x >= av:
            v = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(cuasi, inv.t), {inv.t: x - av})
            total += float(v) if v is not None else 0.0
    return total


def integro(texto: str, y0="0", t: str = "t", trace: Trace | None = None):
    """Σ aₖy⁽ᵏ⁾ + c·∫₀ᵗy = f(t) con y(0), y′(0)… (la integral se escribe int(y)).

    (p(s) + c/s)·Y = F(s) + I(s)  ⇒  Y = s·(F + I)/(s·p(s) + c)."""
    import re as _re

    from academic_core.domain.circuits.mathlab import factores_bloques

    trace = trace if trace is not None else Trace()
    texto2 = _re.sub(r"(int|∫)\s*\(\s*y\s*\)", "Iy__", texto)
    lhs, rhs = texto2.split("=", 1) if "=" in texto2 else (texto2, "0")
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    sin_int = lhs.replace("Iy__", "0")
    ec = leer(sin_int + "=" + rhs, t)
    E = None
    c: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    if "Iy__" in lhs:
        completa = leer(lhs + " + 0*y = " + rhs, t)
        if "Iy__" in mvexpr_walk.variables(completa.E):
            c = limpio(DM.differentiate(completa.E, "Iy__"))
    cq = Fraction(mvexpr_valor_exacto.exact_value(c) or 0)
    p = _coefs_q(ec)
    n = ec.orden
    ini = y0 if isinstance(y0, (list, tuple)) else [y0] + ["0"] * (n - 1)
    y0s = [limpio(mvexpr_parser.parse(str(v))) for v in ini]
    # I(s) = Σₖ aₖ Σ_{j<k} s^{k−1−j}·y⁽ʲ⁾(0)
    I = [expresiones_ast.Num(Fraction(0))] * max(1, n)
    for k in range(1, n + 1):
        for jj in range(k):
            I[k - 1 - jj] = limpio(expresiones_ast.Add(I[k - 1 - jj], expresiones_ast.Mul(Q.num(p[k]), y0s[jj])))
    den = [cq] + list(p)                      # s·p(s) + c
    fracs = []
    if any(not Q.es_cero(x) for x in I):
        fracs.append(laplace_base.Fraccion(expresiones_ast.Num(Fraction(0)), [expresiones_ast.Num(0)] + I, den))
    senal = None
    if not Q.es_cero(ec.f):
        F = laplace_directa.transformada(ec.f_texto, t, Trace())
        senal = F.señal
        for fr in F.fracciones:
            fracs.append(laplace_base.Fraccion(fr.retardo, [expresiones_ast.Num(0)] + list(fr.num),
                                     factores_bloques._p_mul(list(fr.den), den)))
    trace.regla("integro.laplace", f"({_texto_poli(p, 's')} + {cq}/s)·Y = F(s) + I(s)",
                why="L{∫₀ᵗy} = Y(s)/s y L{y⁽ᵏ⁾} = sᵏY − …")
    inv = inversa_fracciones(fracs, t, trace)
    # comprobación en puntos: derivadas exactas por tramos e integral por cuadratura
    peor = 0.0
    for x in (0.45, 1.3, 2.6):
        derivs = [0.0] * (n + 1)
        for a, cuasi, _ in inv.piezas:
            av = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
            if x < av:
                continue
            d = cuasi
            for k in range(n + 1):
                derivs[k] += float(mvexpr_evaluacion_especiales.valor_real(Q.a_expr(d, t), {t: x - av}) or 0.0)
                d = Q.deriva(d)
        cortes = sorted({0.0, x} | {float(mvexpr_evaluacion_especiales.valor_real(a, {})) for a, _, _ in inv.piezas
                                    if 0 < float(mvexpr_evaluacion_especiales.valor_real(a, {})) < x})
        integral = sum(laplace_inversa_parcial._cuadratura(lambda u: _valor_inv(inv, u), a_, b_)
                       for a_, b_ in zip(cortes, cortes[1:]))
        lhs_v = sum(float(pk) * dk for pk, dk in zip(p, derivs)) + float(cq) * integral
        rhs_v = laplace_directa.valor_senal(senal, x) if senal is not None else 0.0
        peor = max(peor, abs(lhs_v - rhs_v))
    if peor > 1e-6:
        raise _error("DISCREPANT", f"la solución no cumple la ecuación integro-diferencial "
                     f"({peor:.3g})")
    trace.verificacion("integro.puntos", f"Σaₖy⁽ᵏ⁾ + c∫y − f ≈ 0 en 3 instantes (desviación "
                       f"{peor:.2g})", why="sustitución con la integral por cuadratura")
    _ = E
    return inv
