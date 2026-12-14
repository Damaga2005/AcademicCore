# SPDX-License-Identifier: MIT
"""Derivada e integral de distribuciones, en el bloque escindido de ``distribuciones.py``.

Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``distribuciones_derivada_integral.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: derivada, integral.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.distribuciones_base import (
    MAX_ORDEN,
    Distribucion,
    Impulso,
    Punto,
    Tramo,
    _error,
    _es_cero,
    _fusionar,
    _limpio,
    _no,
    _normalizar,
    _primas,
    _suma,
)
from academic_core.domain.circuits.mathlab.trace import Trace

# ---------------------------------------------------------------------------
# operations
# ---------------------------------------------------------------------------


def _lado(tramo: Tramo, var: str, t0: Punto) -> mx.Expr:
    valor = mx.substitute(tramo.expr, var, t0.expr)
    if mx.evaluate(valor) is None:
        raise _no(f"la función no tiene límite finito en {var} = {t0}: el salto no es un "
                  "número y la derivada no es una delta con área")
    return valor


def derivada(D: Distribucion, trace: Trace | None = None) -> Distribucion:
    """Ordinary derivative on each piece, a delta of area «jump» at each break, and
    each δ⁽ᵏ⁾ becomes δ⁽ᵏ⁺¹⁾."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    trace = trace if trace is not None else Trace()
    tramos = tuple(Tramo(t.desde, t.hasta, _limpio(DM.differentiate(t.expr, D.var)))
                   for t in D.tramos)
    impulsos = []
    for izq, der in zip(D.tramos, D.tramos[1:]):
        t0 = izq.hasta
        salto = _limpio(mx.Sub(_lado(der, D.var, t0), _lado(izq, D.var, t0)))
        trace.regla("distribucion.salto",
                    f"salto en {D.var} = {t0}: f({t0}⁺) − f({t0}⁻) = {mx.text(salto)}",
                    why="la derivada de un salto de altura h es h·δ: el área de la delta "
                        "es el salto")
        if not _es_cero(salto):
            impulsos.append(Impulso(t0, salto, 0))
    for imp in D.impulsos:
        if imp.orden + 1 > MAX_ORDEN:
            raise _no(f"δ de orden {imp.orden + 1} > {MAX_ORDEN}")
        impulsos.append(Impulso(imp.posicion, imp.area, imp.orden + 1))
        trace.regla("delta.deriva", f"(δ{_primas(imp.orden)})′ = δ{_primas(imp.orden + 1)} en "
                                    f"{D.var} = {imp.posicion}",
                    why="la derivada distribucional de δ⁽ᵏ⁾ es δ⁽ᵏ⁺¹⁾")
    return _normalizar(D.var, [t for t in tramos], impulsos) if D.impulsos else \
        Distribucion(D.var, _fusionar(tramos), tuple(impulsos))


def integral(D: Distribucion, a, b, *, extremo: str | None = None,
             trace: Trace | None = None) -> mx.Expr:
    """∫ₐᵇ D. An impulse ON a limit is ambiguous (½ or 1 or 0 depending on the
    book); a delta there is refused unless ``extremo`` declares the convention:
    «incluye», «excluye» or «mitad». δ⁽ᵏ⁾ with k ≥ 1 integrates to 0 strictly inside,
    and on a limit no convention makes it meaningful: refused."""
    trace = trace if trace is not None else Trace()
    a, b = Punto(a), Punto(b)
    if a > b:
        return _limpio(mx.Neg(integral(D, b, a, extremo=extremo, trace=trace)))
    total: mx.Expr = mx.num(0)
    for t in D.tramos:
        lo = a if t.desde is None or t.desde < a else t.desde
        hi = b if t.hasta is None or t.hasta > b else t.hasta
        if lo >= hi or _es_cero(t.expr):
            continue
        valor = _integral_ordinaria(t.expr, D.var, lo, hi)
        trace.regla("distribucion.tramo", f"∫ de {lo} a {hi} de {mx.text(t.expr)} = "
                                          f"{mx.text(valor)}", why="parte ordinaria")
        total = _suma(total, valor)
    for imp in D.impulsos:
        t0, area = imp.posicion, imp.area
        dentro = a < t0 < b
        en_limite = t0 == a or t0 == b
        if imp.orden:
            if en_limite:
                raise _error("AMBIGUOUS", f"hay una δ{_primas(imp.orden)} justo en el límite "
                                          f"{t0}: su integral no está definida allí")
            if dentro:
                trace.regla("distribucion.doblete", f"∫ δ{_primas(imp.orden)} = 0 en {t0}",
                            why="∫ δ⁽ᵏ⁾ = δ⁽ᵏ⁻¹⁾ evaluada en los límites, que es 0 fuera de t₀")
            continue
        if dentro:
            trace.regla("distribucion.area", f"δ en {t0} dentro de ({a}, {b}): suma su área "
                                             f"{mx.text(area)}",
                        why="∫ A·δ(t − t₀) dt = A si t₀ está dentro del intervalo")
            total = _suma(total, area)
        elif en_limite:
            if extremo is None:
                raise _error("AMBIGUOUS", f"hay una delta justo en el límite {t0}: declara si "
                                          "se incluye, se excluye o cuenta la mitad "
                                          "(extremo = incluye | excluye | mitad)")
            factor = {"incluye": Fraction(1), "excluye": Fraction(0),
                      "mitad": Fraction(1, 2)}.get(extremo)
            if factor is None:
                raise _error("BAD_INPUT", f"extremo «{extremo}» desconocido")
            trace.convencion("distribucion.extremo",
                             f"delta en el límite {t0}: «{extremo}» (factor {factor})")
            total = _suma(total, _limpio(mx.Mul(mx.num(factor), area)))
    return total


def _integral_ordinaria(f: mx.Expr, var: str, a: Punto, b: Punto) -> mx.Expr:
    import academic_core.domain.circuits.mathlab as ML

    if not mx.depends(f, var):
        return _limpio(mx.Mul(f, mx.Sub(b.expr, a.expr)))
    r = ML.calcular(ML.Peticion("integrar", {"integrando": f, "var": var,
                                             "desde": mx.text(a.expr),
                                             "hasta": mx.text(b.expr)}))
    valor = r.exacto_expr if isinstance(r.exacto_expr, mx.Expr) else None
    if valor is None and isinstance(r.exacto, (int, Fraction)):
        valor = mx.num(r.exacto)
    if valor is None and isinstance(r.exacto, str):
        valor = mx.parse(r.exacto)
    if valor is None:
        raise _no(f"no sé integrar exactamente {mx.text(f)} entre {a} y {b}")
    if r.sello.verdict == "discrepa":
        raise _error("INTERNAL", "la integral de un tramo no pasa su verificación")
    return valor
