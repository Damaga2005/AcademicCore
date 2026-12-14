# SPDX-License-Identifier: MIT
"""Convergencia, valor y comprobacion, en el bloque escindido de ``impropia.py``.

Procedencia: escisión por tema de ``impropia.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``impropia_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-2 (T10), integrales impropias (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: puntos_singulares, convergencia, comprobacion_numerica.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.impropia_base import (
    Convergencia,
    _error,
    _es_inf,
    _factores_mul_div,
    _local,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def puntos_singulares(f: mx.Expr, var: str, a: str, b: str) -> list[tuple[str, str]]:
    """(point, side) pairs where the integral is improper, ordered."""
    from academic_core.domain.circuits.mathlab import estudio as ES
    from academic_core.domain.circuits.mathlab import raices as RZ

    salida: list[tuple[str, str]] = []
    ia, ib = _es_inf(a), _es_inf(b)
    xa = None if ia else float(mx.valor_real(mx.parse(a), {}))
    xb = None if ib else float(mx.valor_real(mx.parse(b), {}))
    if ia:
        salida.append((a, ""))
    candidatos: dict[float, str] = {}
    for g in ES._fronteras(f):
        if not mx.depends(g, var):
            continue
        for r in RZ.ceros(g, var).raices:
            if (xa is None or r.x >= xa - 1e-12) and (xb is None or r.x <= xb + 1e-12):
                candidatos[round(r.x, 12)] = mx.text(r.valor) if r.exacta else repr(r.x)
    if xa is not None:
        candidatos.setdefault(round(xa, 12), a)
    if xb is not None:
        candidatos.setdefault(round(xb, 12), b)
    for x in sorted(candidatos):
        texto = candidatos[x]
        for lado in ("+", "-"):
            if lado == "+" and xb is not None and x >= xb - 1e-12:
                continue
            if lado == "-" and xa is not None and x <= xa + 1e-12:
                continue
            if _singular(f, var, texto, lado):
                salida.append((texto, lado))
    if ib:
        salida.append((b, ""))
    return salida


def _singular(f: mx.Expr, var: str, punto: str, lado: str) -> bool:
    """Improper at this side: f undefined at the point or unbounded next to it."""
    x = float(mx.valor_real(mx.parse(punto), {}))
    if mx.valor_real(f, {var: x}) is None:
        return True
    try:
        lim = LM.limite(f, var, punto, lado)
    except Exception:  # noqa: BLE001
        return False
    return lim.valor in ("+∞", "−∞")


def convergencia(f: mx.Expr, var: str, a: str, b: str, trace: Trace | None = None,
                 con_valor: bool = True) -> Convergencia:
    trace = trace if trace is not None else Trace()
    singulares = puntos_singulares(f, var, a, b)
    if not singulares:
        raise _error("NOT_IMPROPER", "la integral no es impropia: f es continua y acotada en "
                                     "el intervalo cerrado y finito")
    trace.regla("impropia.puntos", "impropia en " + ", ".join(
        p + ("⁺" if l == "+" else "⁻" if l == "-" else "") for p, l in singulares),
        why="un extremo infinito o un punto donde f no está acotada")
    locales = []
    for punto, lado in singulares:
        loc = _local(f, var, punto, lado)
        trace.regla("impropia.comparacion", loc.razon,
                    why="criterio de comparación en el límite con w^p, e^(qw) o w^(−1)·ln(w)^r")
        locales.append(loc)
    converge = all(l.converge for l in locales)
    valor = None
    if converge and con_valor:
        valor = _valor(f, var, a, b, singulares, trace)
        if valor is None:
            valor = _intenta_gamma(f, var, a, b, trace)
    return Convergencia(converge, tuple(locales), valor)


def _intenta_gamma(f: mx.Expr, var: str, a: str, b: str, trace: Trace) -> mx.Expr | None:
    """∫₀^∞ K·x^c·e^(−x) dx = K·Γ(c+1): el caso de la función gamma (T10).

    Solo la forma exacta con c racional > −1 y K constante; si no encaja,
    None (la primitiva ya lo intentó antes). El valor se verifica por
    cuadratura en la calculadora como los demás.
    """
    from academic_core.domain.circuits.mathlab import gamma as G
    from academic_core.domain.circuits.mathlab import raices as RZ

    if a.strip() != "0" or _es_inf(b) != 1:
        return None
    nums, dens = _factores_mul_div(f)
    if dens:
        return None
    exp_ok, pot_c, resto = False, None, []
    for factor in nums:
        if isinstance(factor, mx.Call) and factor.name == "exp" and len(factor.args) == 1:
            p = RZ._polinomio_de(factor.args[0], var)
            if p is not None and RZ._recorta(p) == [Fraction(0), Fraction(-1)]:
                if exp_ok:
                    return None
                exp_ok = True
                continue
        resto.append(factor)
    if not exp_ok:
        return None
    K = mx.Num(Fraction(1))
    for factor in resto:
        if isinstance(factor, mx.Pow) and mx.text(factor.base) == var and \
                not mx.depends(factor.exponent, var):
            if pot_c is not None:
                return None
            c = mx.exact_value(factor.exponent)
            if c is None:
                return None
            pot_c = Fraction(c)
            continue
        if mx.text(factor) == var:
            if pot_c is not None:
                return None
            pot_c = Fraction(1)
            continue
        if mx.depends(factor, var):
            return None
        v = mx.exact_value(factor)
        if v is None:
            return None
        K = mx.Mul(K, factor)
    c = Fraction(0) if pot_c is None else pot_c
    if c <= -1:
        return None
    try:
        g = G.gamma(mx.Num(c + 1), trace)
    except Exception:  # noqa: BLE001 - sin forma exacta: la cuadratura lo dirá
        return None
    valor = LM._limpio(mx.Mul(K, g))
    trace.regla("impropia.gamma", f"∫₀^∞ x^{c}·e^(−x) dx = Γ({c + 1}): {mx.text(valor)}",
                why="definición de la función gamma para c > −1")
    return valor


def _primitiva_ampliada(f: mx.Expr, var: str, trace: Trace) -> mx.Expr | None:
    """The ML-2 integrator (parts, change of variable, special forms) when E0.1 has
    no rule — e.g. x³·e^(−x/2). Only accepted if differentiating it gives f back."""
    from academic_core.domain.circuits.mathlab import derive_mv as D
    from academic_core.domain.circuits.mathlab import integracion as IN
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        F = IN.primitiva(f, var, Trace())
    except Exception:  # noqa: BLE001
        return None
    if V.verify_by_derivative(F, f, var, D.differentiate).verdict != V.VERIFIED:
        return None
    trace.metodo("impropia.primitiva_ampliada", "primitiva por el integrador de ML-2",
                 why="el motor E0.1 no tiene regla; se integra por partes o cambio de "
                     "variable y se comprueba derivando")
    return F


def _valor(f: mx.Expr, var: str, a: str, b: str, singulares, trace: Trace) -> mx.Expr | None:
    """Barrow with exact limits of the primitive at every singular point."""
    from academic_core.domain.circuits.mathlab import calculators as K
    from academic_core.domain.circuits.symbolic import integrate as I_
    from academic_core.domain.circuits.symbolic import steps as St

    try:
        _c, resultado, _i = I_.antiderivative(mx.to_symbolic(f), var, St.StepLog())
        F = K._raiz_real(mx.from_symbolic(resultado))
    except Exception:  # noqa: BLE001
        F = _primitiva_ampliada(f, var, trace)
    if F is None:
        trace.aviso("impropia.sin_primitiva", "converge, pero no hay primitiva elemental "
                                              "con la que calcular su valor exacto")
        return None
    trace.regla("impropia.primitiva", f"F({var}) = {mx.text(F)}",
                latex=LX.une(rf"F\left({LX.latex_o_vacio(mx.Sym(var))}\right)",
                             LX.latex_o_vacio(F)))
    # cut [a, b] at the interior singular points; each piece is lim F(right) − lim F(left)
    cortes = [a] + [p for p, l in singulares if l == "+" and p not in (a,)] + [b]
    cortes = list(dict.fromkeys(cortes))
    total: mx.Expr = mx.Num(Fraction(0))
    trozos_tex: list[str] = []
    for izq, der in zip(cortes, cortes[1:]):
        try:
            Fd = _extremo(F, var, der, "-")
            Fi = _extremo(F, var, izq, "+")
        except Exception:  # noqa: BLE001
            return None
        if Fd is None or Fi is None:
            return None
        total = mx.Add(total, mx.Sub(Fd, Fi))
        trozos_tex.append(_lim_tex(var, der, "-") + " - " + _lim_tex(var, izq, "+"))
    valor = LM._limpio(_ceros_especiales(total))
    trace.regla("impropia.valor", f"lím F − lím F = {mx.text(valor)}",
                why="Barrow con límites en los puntos donde la integral es impropia",
                latex=LX.une(" + ".join(f"\\left({t}\\right)" if len(trozos_tex) > 1 else t
                                        for t in trozos_tex) if all(trozos_tex) else "",
                             LX.latex_o_vacio(valor)))
    return valor


_IMPARES_EN_0 = ("Si", "FresnelS", "FresnelC", "erf", "erfi", "sin", "tan", "asin", "atan",
                 "sinh", "tanh", "asinh", "atanh")


def _ceros_especiales(e: mx.Expr) -> mx.Expr:
    """Si(0) = FresnelS(0) = FresnelC(0) = erf(0) = … = 0."""
    if isinstance(e, mx.Call):
        args = tuple(_ceros_especiales(a) for a in e.args)
        if e.name in _IMPARES_EN_0 and len(args) == 1 and mx.exact_value(args[0]) == 0 \
                and not mx.variables(args[0]):
            return mx.Num(Fraction(0))
        return mx.Call(e.name, args)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_ceros_especiales(e.left), _ceros_especiales(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_ceros_especiales(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_ceros_especiales(e.base), _ceros_especiales(e.exponent))
    return e


def _lim_tex(var: str, punto: str, lado: str) -> str:
    """``\\lim_{x \\to p^{±}} F(x)`` para el LaTeX de Barrow impropio; ``""`` si no se escribe."""
    v = LX.latex_o_vacio(mx.Sym(var))
    if _es_inf(punto):
        p, lado = (r"-\infty" if punto.strip().startswith("-") else r"\infty"), ""
    else:
        p = LX.de_texto(punto)
    if not p or not v:
        return ""
    sup = {"+": "^{+}", "-": "^{-}"}.get(lado, "")
    return rf"\lim_{{{v} \to {p}{sup}}} F\left({v}\right)"


def _extremo(F: mx.Expr, var: str, punto: str, lado: str) -> mx.Expr | None:
    inf = _es_inf(punto)
    if not inf:
        directo = mx.substitute(F, var, mx.parse(punto))
        if mx.valor_real(directo, {}) is not None:
            try:
                lim = LM.limite(F, var, punto, lado)
                if lim.expr is not None:
                    return lim.expr
            except Exception:  # noqa: BLE001
                return LM._limpio(directo)
    lim = LM.limite(F, var, punto, lado if not inf else "")
    return lim.expr


def comprobacion_numerica(f: mx.Expr, var: str, a: str, b: str, valor: mx.Expr
                          ) -> tuple[bool | None, str]:
    """Midpoint rule on a geometric grid towards each improper end (no quadrature
    point lands on a singularity), compared with the exact value."""
    import math

    objetivo = float(mx.valor_real(valor, {}))
    ia, ib = _es_inf(a), _es_inf(b)

    def F(x):
        try:
            v = mx.valor_real(f, {var: x})
        except (OverflowError, ValueError, ZeroDivisionError):
            return 0.0
        return 0.0 if v is None or not math.isfinite(v) else float(v)

    # map to t ∈ (0, 1): x = a + t/(1−t) for [a, ∞), tanh-like for (−∞, ∞), linear for finite
    if ia and ib:
        x_de = lambda t: math.tan(math.pi * (t - 0.5))                 # noqa: E731
        dx = lambda t: math.pi / math.cos(math.pi * (t - 0.5)) ** 2     # noqa: E731
    elif ib:
        xa = float(mx.valor_real(mx.parse(a), {}))
        x_de = lambda t: xa + t / (1 - t)                              # noqa: E731
        dx = lambda t: 1 / (1 - t) ** 2                                # noqa: E731
    elif ia:
        xb = float(mx.valor_real(mx.parse(b), {}))
        x_de = lambda t: xb - (1 - t) / t                              # noqa: E731
        dx = lambda t: 1 / t ** 2                                      # noqa: E731
    else:
        xa = float(mx.valor_real(mx.parse(a), {}))
        xb = float(mx.valor_real(mx.parse(b), {}))
        x_de = lambda t: xa + (xb - xa) * t                            # noqa: E731
        dx = lambda t: xb - xa                                         # noqa: E731
    # tanh-sinh: t = (1 + tanh(π/2·sinh(s)))/2 clusters nodes at both ends, so no node
    # lands on a singularity; two ranges of s tell whether the sum has settled
    def suma(kmax: int) -> float:
        total, h = 0.0, 1 / 64
        for k in range(-kmax, kmax + 1):
            s = k * h
            u = math.pi / 2 * math.sinh(s)
            t = (1 + math.tanh(u)) / 2
            if not 0 < t < 1:
                continue
            peso = math.pi / 4 * math.cosh(s) / math.cosh(u) ** 2
            total += F(x_de(t)) * dx(t) * peso * h
        return total

    corta, larga = suma(200), suma(300)
    tol = 1e-6 * max(1.0, abs(objetivo))
    if abs(corta - larga) > tol:
        return None, (f"cuadratura no concluyente (cola lenta: {corta:.8g} con s ≤ 3,1 y "
                      f"{larga:.8g} con s ≤ 4,7)")
    return abs(larga - objetivo) < tol, f"cuadratura tanh-sinh ≈ {larga:.10g}"
