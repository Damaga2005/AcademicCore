# SPDX-License-Identifier: MIT
"""Cambio del orden de integracion, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Franja, cambio_orden.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.multiple_base import (
    Resultado,
    _error,
    _no,
    leer,
)
from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio
from academic_core.domain.circuits.mathlab.multiple_iterada_coordenadas import iterada
from academic_core.domain.circuits.mathlab.trace import Trace


def _invierte(g: expresiones_ast.Expr, x: str, Y: expresiones_ast.Expr) -> list[expresiones_ast.Expr]:
    """Candidatas a x = g⁻¹(Y) para las formas de examen: c·h(x) + d con h lineal,
    potencia, raíz, exp o ln. Se devuelven todas las ramas; elige el llamador."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    cand: list[expresiones_ast.Expr] = []
    if isinstance(g, expresiones_ast.Div) and g.right == expresiones_ast.Sym(x) and mvexpr_valor_exacto.exact_value(g.left) is not None \
            and not mvexpr_walk.variables(g.left):
        cand.append(expresiones_ast.Div(g.left, Y))                     # u = c/x ⇒ x = c/u
    pol = RZ._polinomio_de(g, x)
    if pol is not None and len(RZ._recorta(pol)) in (2, 3):
        p = RZ._recorta(pol)
        if len(p) == 2:
            cand.append(expresiones_ast.Div(expresiones_ast.Sub(Y, leer(p[0])), leer(p[1])))
        else:
            c, b, a = p
            k0 = b * b - 4 * a * c
            disc = expresiones_ast.Mul(leer(4 * a), Y) if k0 == 0 else expresiones_ast.Add(leer(k0), expresiones_ast.Mul(leer(4 * a), Y))
            for s in (1, -1):
                raiz = expresiones_ast.Root(2, disc)
                r2 = raiz if s > 0 else expresiones_ast.Neg(raiz)
                cand.append(expresiones_ast.Div(r2 if b == 0 else expresiones_ast.Add(leer(-b), r2), leer(2 * a)))
        return cand
    # sen y cos: todas las ramas de la inversa en unas cuantas vueltas
    for h, ramas in (("sin", ((1, "asin", 0), (-1, "asin", 1))),
                     ("cos", ((1, "acos", 0), (-1, "acos", 0)))):
        lin = _lineal_en(g, expresiones_ast.Call(h, (expresiones_ast.Sym(x),)), x)
        if lin is None:
            continue
        c, d = lin
        u = Y if d == 0 else expresiones_ast.Sub(Y, leer(d))
        u = u if c == 1 else expresiones_ast.Div(u, leer(c))
        for signo, inv, pi_extra in ramas:
            base = expresiones_ast.Call(inv, (u,))
            base = base if signo > 0 else expresiones_ast.Neg(base)
            for k in range(-3, 4):
                desplaz = 2 * k + pi_extra          # múltiplo de π que se suma
                cand.append(base if desplaz == 0 else
                            expresiones_ast.Add(expresiones_ast.Mul(leer(desplaz), expresiones_ast.Const("pi")), base))
        return cand
    # forma c·h(x) + d: se aísla numéricamente c y d con dos evaluaciones de h
    for h, inv in (("sqrt", lambda u: expresiones_ast.Pow(u, leer(2))), ("exp", lambda u: expresiones_ast.Call("ln", (u,))),
                   ("ln", lambda u: expresiones_ast.Call("exp", (u,)))):
        hx = expresiones_ast.Call(h, (expresiones_ast.Sym(x),)) if h != "sqrt" else expresiones_ast.Root(2, expresiones_ast.Sym(x))
        lin = _lineal_en(g, hx, x)
        if lin is not None:
            c, d = lin
            u = Y if d == 0 else expresiones_ast.Sub(Y, leer(d))
            cand.append(inv(u if c == 1 else expresiones_ast.Div(u, leer(c))))
    return cand


def _lineal_en(g: expresiones_ast.Expr, h: expresiones_ast.Expr, x: str):
    """g = c·h + d con c, d racionales (se comprueba en varios puntos)."""
    pts = [0.37, 0.81, 1.3, 2.2]
    try:
        vals = [(float(mvexpr_evaluacion_especiales.valor_real(h, {x: t})), float(mvexpr_evaluacion_especiales.valor_real(g, {x: t}))) for t in pts]
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return None
    (h0, g0), (h1, g1) = vals[0], vals[1]
    if abs(h1 - h0) < 1e-12:
        return None
    c = Fraction(g1 - g0) / Fraction(h1 - h0)
    c = c.limit_denominator(1000)
    d = Fraction(g0 - float(c) * h0).limit_denominator(1000)
    if c == 0 or any(abs(float(c) * hv + float(d) - gv) > 1e-9 for hv, gv in vals):
        return None
    return c, d


@dataclass(frozen=True)
class Franja:
    y_lo: expresiones_ast.Expr
    y_hi: expresiones_ast.Expr
    x_lo: expresiones_ast.Expr
    x_hi: expresiones_ast.Expr

    def texto(self, x: str, y: str) -> str:
        return (f"{mvexpr_presentacion.text(self.y_lo)} ≤ {y} ≤ {mvexpr_presentacion.text(self.y_hi)}, "
                f"{mvexpr_presentacion.text(self.x_lo)} ≤ {x} ≤ {mvexpr_presentacion.text(self.x_hi)}")


def cambio_orden(f, x: str, a, b, y: str, g1, g2,
                 trace: Trace | None = None) -> tuple[list[Franja], Resultado, Resultado]:
    """{a ≤ x ≤ b, g₁(x) ≤ y ≤ g₂(x)} → franjas {c ≤ y ≤ d, h₁(y) ≤ x ≤ h₂(y)}."""
    trace = trace if trace is not None else Trace()
    f, a, b, g1, g2 = leer(f), leer(a), leer(b), leer(g1), leer(g2)
    fa, fb = float(mvexpr_evaluacion_especiales.valor_real(a, {})), float(mvexpr_evaluacion_especiales.valor_real(b, {}))
    if not fa < fb:
        raise _error("BAD_INPUT", "hace falta a < b")
    Y = expresiones_ast.Sym(y)

    def ev(g, t):
        return float(mvexpr_evaluacion_especiales.valor_real(g, {x: t}))
    muestras = [fa + (fb - fa) * k / 400 for k in range(401)]
    cortes_x = _cortes_monotonia((g1, g2), x, a, b, fa, fb)
    if cortes_x:
        trace.regla("multiple.partir", f"g₁ o g₂ cambian de monotonía en {x} = " +
                    ", ".join(mvexpr_presentacion.text(c) for c in cortes_x) + ": se parte la región ahí",
                    why="en cada trozo las curvas son monótonas y tienen inversa")
        puntos = [a] + cortes_x + [b]
        todas, origs, nuevos = [], [], []
        for lo, hi in zip(puntos, puntos[1:]):
            fr, o, nv = cambio_orden(f, x, lo, hi, y, g1, g2, trace)
            todas.extend(fr)
            origs.append(o)
            nuevos.append(nv)
        def junta(rs):
            num = sum(r.numerico for r in rs)
            if all(r.exacto is not None for r in rs):
                tot = rs[0].exacto
                for r in rs[1:]:
                    tot = expresiones_ast.Add(tot, r.exacto)
                return Resultado(_limpio(tot), num, all(r.coincide for r in rs))
            return Resultado(None, num, False)
        return todas, junta(origs), junta(nuevos)
    for g in (g1, g2):
        d = [ev(g, t2) - ev(g, t1) for t1, t2 in zip(muestras, muestras[1:])]
        if any(u > 1e-12 for u in d) and any(u < -1e-12 for u in d):
            raise _no(f"{mvexpr_presentacion.text(g)} no es monótona en [{mvexpr_presentacion.text(a)}, {mvexpr_presentacion.text(b)}] y sus "
                      "extremos no se localizan exactos")
    if any(ev(g1, t) > ev(g2, t) + 1e-12 for t in muestras):
        raise _error("BAD_INPUT", "g₁ ≤ g₂ no se cumple en todo el intervalo")
    # cortes en y: valores de g₁ y g₂ en los extremos
    cortes_e = []
    for g in (g1, g2):
        for t in (a, b):
            e = _limpio(mvexpr_walk.substitute(g, x, t))
            cortes_e.append((float(mvexpr_evaluacion_especiales.valor_real(e, {})), e))
    cortes_e.sort(key=lambda c: c[0])
    cortes: list[tuple[float, expresiones_ast.Expr]] = []
    for v, e in cortes_e:
        if not cortes or abs(v - cortes[-1][0]) > 1e-12:
            cortes.append((v, e))
    inversas = {id(g): [c for c in _invierte(g, x, Y)] for g in (g1, g2)}
    franjas: list[Franja] = []
    for (c, ce), (d, de) in zip(cortes, cortes[1:]):
        ym = (c + d) / 2
        dentro = [t for t in muestras if ev(g1, t) - 1e-12 <= ym <= ev(g2, t) + 1e-12]
        if not dentro:
            continue
        xl, xr = min(dentro), max(dentro)
        lo = _borde(xl, fa, fb, a, b, ym, inversas, (g1, g2), x, y)
        hi = _borde(xr, fa, fb, a, b, ym, inversas, (g1, g2), x, y)
        franjas.append(Franja(ce, de, _limpio(lo), _limpio(hi)))
    if not franjas:
        raise _error("BAD_INPUT", "la región es vacía")
    trace.regla("multiple.orden", "región en el otro orden: " + " ∪ ".join(
        "{" + fr.texto(x, y) + "}" for fr in franjas),
        why="se cortan las franjas horizontales donde cambia la curva que hace de borde; "
            "cada borde es la inversa de g₁ o g₂ (o una recta vertical x = a, x = b)")
    original = iterada(f, [[y, g1, g2], [x, a, b]], trace)
    partes = [iterada(f, [[x, fr.x_lo, fr.x_hi], [y, fr.y_lo, fr.y_hi]], Trace())
              for fr in franjas]
    num = sum(p.numerico for p in partes)
    exactos = [p.exacto for p in partes]
    total = None
    if all(e is not None for e in exactos):
        total = exactos[0]
        for e in exactos[1:]:
            total = expresiones_ast.Add(total, e)
        total = _limpio(total)
    nuevo = Resultado(total, num, all(p.coincide for p in partes))
    if abs(original.numerico - nuevo.numerico) > 1e-7 * max(1.0, abs(num)):
        raise _error("INTERNAL", "los dos órdenes no coinciden: región mal reescrita")
    trace.verificacion("multiple.dos_ordenes", f"los dos órdenes dan {num:.12g}",
                       why="Fubini: el valor no depende del orden de integración")
    return franjas, original, nuevo


def _cortes_monotonia(gs, x, a, b, fa, fb) -> list[expresiones_ast.Expr]:
    """Ceros de g′ estrictamente dentro de (a, b) donde g cambia de sentido (exactos)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import raices as RZ

    cortes: list[tuple[float, expresiones_ast.Expr]] = []
    for g in gs:
        if x not in mvexpr_walk.variables(g):
            continue
        dg = _limpio(DM.differentiate(g, x))
        if x not in mvexpr_walk.variables(dg):
            continue
        try:
            ceros = RZ.ceros(dg, x, (fa, fb))
        except Exception:  # noqa: BLE001
            continue
        for r in ceros.raices:
            if fa + 1e-9 < r.x < fb - 1e-9 and r.exacta:
                izq = float(mvexpr_evaluacion_especiales.valor_real(dg, {x: r.x - 1e-6}))
                der = float(mvexpr_evaluacion_especiales.valor_real(dg, {x: r.x + 1e-6}))
                if izq * der < 0 and all(abs(r.x - c) > 1e-9 for c, _ in cortes):
                    cortes.append((r.x, r.valor))
    return [e for _, e in sorted(cortes, key=lambda c: c[0])]


def _borde(xb: float, fa: float, fb: float, a, b, ym: float, inversas, gs, x, y):
    if abs(xb - fa) < 1e-9 * max(1.0, abs(fa)) + (fb - fa) / 400:
        if abs(xb - fa) < (fb - fa) / 800:
            return a
    if abs(xb - fb) < (fb - fa) / 800:
        return b
    for g in gs:
        for inv in inversas[id(g)]:
            try:
                v = float(mvexpr_evaluacion_especiales.valor_real(inv, {y: ym}))
            except (TypeError, ValueError, OverflowError, ZeroDivisionError):
                continue
            if abs(v - xb) <= (fb - fa) / 200 + 1e-9:
                return inv
    raise _no(f"no sé invertir el borde que pasa por {x} ≈ {xb:.4g}")
