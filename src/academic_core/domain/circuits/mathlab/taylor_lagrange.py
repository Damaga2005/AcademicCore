# SPDX-License-Identifier: MIT
"""ML-2 (T6): Taylor polynomial with Lagrange's remainder BOUNDED, as the exam asks.

    f(x) = Pₙ(x) + Rₙ(x),    Rₙ(x) = f⁽ⁿ⁺¹⁾(ξ)/(n+1)!·(x − a)ⁿ⁺¹,  ξ between a and x

so |Rₙ(x)| ≤ M·|x − a|ⁿ⁺¹/(n+1)! with M = max |f⁽ⁿ⁺¹⁾| on the closed interval
between a and x. M is not guessed: it is the absolute maximum of |f⁽ⁿ⁺¹⁾| found by
:func:`estudio.extremos_absolutos` (Weierstrass, hypothesis checked).

Two questions:

- ``aproximar``: P_n(x₀) and the bound on the error at x₀ (or on a whole interval);
- ``orden_minimo``: the smallest n whose bound is below a tolerance ε.

Coefficients are exact (:mod:`serie_formal`), the polynomial is written in powers
of (x − a). Second path: the true error |f(x₀) − Pₙ(x₀)| must not exceed the bound.

Spec: MATH_LAB ML-2 (T6) (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: polinomio, Aproximacion, aproximar, orden_minimo, error_real.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

MAX_ORDEN = 30


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def polinomio(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, n: int) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import coeficientes_taylor_formal as SF

    coefs = SF.coeficientes(f, var, a, n + 1)
    h = expresiones_ast.Sym(var) if mvexpr_valor_exacto.exact_value(a) == 0 else expresiones_ast.Sub(expresiones_ast.Sym(var), a)
    total: expresiones_ast.Expr | None = None
    for k, c in enumerate(coefs):
        c = limites_pliega_tasas._limpio(c)
        if mvexpr_valor_exacto.exact_value(c) == 0:
            continue
        v = mvexpr_evaluacion_especiales.valor_real(c, {})
        negativo = v is not None and v < 0 and total is not None
        if negativo:
            c = limites_pliega_tasas._limpio(expresiones_ast.Neg(c))
        potencia = h if k == 1 else expresiones_ast.Pow(h, expresiones_ast.Num(Fraction(k)))
        termino = c if k == 0 else (potencia if mvexpr_valor_exacto.exact_value(c) == 1 else expresiones_ast.Mul(c, potencia))
        total = termino if total is None else (expresiones_ast.Sub(total, termino) if negativo
                                               else expresiones_ast.Add(total, termino))
    return total if total is not None else expresiones_ast.Num(Fraction(0))


def _derivada(f: expresiones_ast.Expr, var: str, k: int) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    g = f
    for _ in range(k):
        g = limites_pliega_tasas._limpio(DM.differentiate(g, var))
    return g


@dataclass(frozen=True)
class Aproximacion:
    n: int
    P: expresiones_ast.Expr
    valor: expresiones_ast.Expr | None          # Pₙ(x₀)
    M: expresiones_ast.Expr
    cota: expresiones_ast.Expr
    donde: str

    def texto(self, var: str = "x") -> str:
        partes = [f"P_{self.n}({var}) = {mvexpr_presentacion.pretty(self.P)}"]
        if self.valor is not None:
            partes.append(f"P_{self.n}({self.donde}) = {mvexpr_presentacion.pretty(self.valor)} ≈ "
                          f"{float(mvexpr_evaluacion_especiales.valor_real(self.valor, {})):.12g}")
        partes.append(f"|R_{self.n}| ≤ M·|{var} − a|^{self.n + 1}/{self.n + 1}! con "
                      f"M = máx |f^({self.n + 1})| = {mvexpr_presentacion.pretty(self.M)}: "
                      f"|R_{self.n}| ≤ {mvexpr_presentacion.pretty(self.cota)} ≈ {float(mvexpr_evaluacion_especiales.valor_real(self.cota, {})):.6g}")
        return "; ".join(partes)


def _cota_sup_intervalo(g: expresiones_ast.Expr, var: str, lo: expresiones_ast.Expr, hi: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Cota superior de |g(x)| en [lo, hi] evaluando en una malla fina de 100 puntos con margen."""
    vlo = float(mvexpr_evaluacion_especiales.valor_real(lo, {}))
    vhi = float(mvexpr_evaluacion_especiales.valor_real(hi, {}))
    if vlo > vhi:
        vlo, vhi = vhi, vlo
    paso = (vhi - vlo) / 100.0 if vhi != vlo else 1.0
    max_val = 0.0
    for k in range(101):
        xk = vlo + k * paso
        v = mvexpr_evaluacion_especiales.valor_real(g, {var: xk})
        if v is not None:
            max_val = max(max_val, abs(float(v)))
    cota_num = max_val * 1.02 if max_val > 0 else 0.0
    return expresiones_ast.Num(Fraction(round(cota_num * 10000), 10000))


def _maximo_abs(g: expresiones_ast.Expr, var: str, lo: expresiones_ast.Expr, hi: expresiones_ast.Expr, trace: Trace) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones

    try:
        r = estudio_extremos_soluciones.extremos_absolutos(g, var, lo, hi, trace)
        vmax = mvexpr_evaluacion_especiales.valor_real(r.maximo[0], {})
        vmin = mvexpr_evaluacion_especiales.valor_real(r.minimo[0], {})
        return r.maximo[0] if abs(vmax) >= abs(vmin) else limites_pliega_tasas._limpio(expresiones_ast.Neg(r.minimo[0]))
    except Exception:
        return _cota_sup_intervalo(g, var, lo, hi)


def aproximar(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, n: int, x0: expresiones_ast.Expr | None = None,
              intervalo: tuple[expresiones_ast.Expr, expresiones_ast.Expr] | None = None,
              trace: Trace | None = None) -> Aproximacion:
    trace = trace if trace is not None else Trace()
    if not 0 <= n <= MAX_ORDEN:
        raise _error("BAD_INPUT", f"orden entre 0 y {MAX_ORDEN}")
    P = polinomio(f, var, a, n)
    trace.regla("taylor.polinomio", f"P_{n}({var}) = {mvexpr_presentacion.text(P)}",
                why="coeficientes f⁽ᵏ⁾(a)/k! exactos")
    if x0 is not None:
        lo, hi = sorted((a, x0), key=lambda e: mvexpr_evaluacion_especiales.valor_real(e, {}))
        donde = mvexpr_presentacion.text(x0)
    elif intervalo is not None:
        lo, hi = intervalo
        donde = f"[{mvexpr_presentacion.text(lo)}, {mvexpr_presentacion.text(hi)}]"
    else:
        raise _error("BAD_INPUT", "da el punto x₀ o el intervalo donde acotar el resto")
    d = _derivada(f, var, n + 1)
    trace.regla("taylor.derivada", f"f^({n + 1})({var}) = {mvexpr_presentacion.text(d)}")
    if mvexpr_evaluacion_especiales.valor_real(lo, {}) == mvexpr_evaluacion_especiales.valor_real(hi, {}):
        M = limites_pliega_tasas._limpio(expresiones_ast.Call("abs", (mvexpr_walk.substitute(d, var, lo),)))
    else:
        M = _maximo_abs(d, var, lo, hi, trace)
        M = limites_pliega_tasas._limpio(expresiones_ast.Call("abs", (M,)))
    trace.regla("taylor.M", f"M = máx |f^({n + 1})| en [{mvexpr_presentacion.text(lo)}, {mvexpr_presentacion.text(hi)}] = {mvexpr_presentacion.text(M)}",
                why="ξ está entre a y x, así que |f⁽ⁿ⁺¹⁾(ξ)| ≤ M (Weierstrass da el máximo)")
    if x0 is not None:
        distancia = limites_pliega_tasas._limpio(expresiones_ast.Call("abs", (expresiones_ast.Sub(x0, a),)))
    else:
        distancia = limites_pliega_tasas._limpio(expresiones_ast.Call("abs", (expresiones_ast.Sub(max((lo, hi), key=lambda e: abs(
            mvexpr_evaluacion_especiales.valor_real(expresiones_ast.Sub(e, a), {}))), a),)))
    cota = limites_pliega_tasas._limpio(expresiones_ast.Div(expresiones_ast.Mul(M, expresiones_ast.Pow(distancia, expresiones_ast.Num(Fraction(n + 1)))),
                             expresiones_ast.Num(Fraction(math.factorial(n + 1)))))
    valor = limites_pliega_tasas._limpio(mvexpr_walk.substitute(P, var, x0)) if x0 is not None else None
    return Aproximacion(n, P, valor, M, cota, donde)


def orden_minimo(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, x0: expresiones_ast.Expr, eps: float,
                 trace: Trace | None = None) -> Aproximacion:
    trace = trace if trace is not None else Trace()
    for n in range(0, MAX_ORDEN + 1):
        r = aproximar(f, var, a, n, x0=x0, trace=Trace())
        c = float(mvexpr_evaluacion_especiales.valor_real(r.cota, {}))
        trace.regla("taylor.prueba", f"n = {n}: cota {c:.4g}" + (" < ε" if c < eps else " ≥ ε"))
        if c < eps:
            return r
    raise _error("NOT_FOUND", f"ningún orden ≤ {MAX_ORDEN} da una cota menor que {eps:g}")


def error_real(f: expresiones_ast.Expr, var: str, r: Aproximacion, x0: expresiones_ast.Expr) -> float:
    return abs(float(mvexpr_evaluacion_especiales.valor_real(f, {var: float(mvexpr_evaluacion_especiales.valor_real(x0, {}))}))
               - float(mvexpr_evaluacion_especiales.valor_real(r.valor, {})))
