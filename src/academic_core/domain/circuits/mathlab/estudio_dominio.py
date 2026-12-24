# SPDX-License-Identifier: MIT
"""Dominio, ceros y singularidades, en el bloque escindido de ``estudio.py``.

Spec: MATH_LAB ML-2 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``estudio_dominio.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Dominio, dominio, TramoSigno, base_exactas, DM_differentiate.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_valor_exacto,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.estudio_base import (
    Tramo,
    _fronteras,
    _fronteras_con_tipo,
    _hijos,
    _limpio,
    _texto_punto,
    _une_raices,
    _valor,
)
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class Dominio:
    tramos: tuple[Tramo, ...]
    puntos_aislados: tuple[RZ.Raiz, ...]
    completo: bool
    avisos: tuple[str, ...]

    def texto(self) -> str:
        if not self.tramos and not self.puntos_aislados:
            return "∅"
        partes = [t.texto() for t in self.tramos]
        partes += ["{" + _texto_punto(p) + "}" for p in self.puntos_aislados]
        texto = " ∪ ".join(partes)
        if len(texto) > 2500:                               # tan(3x + 1): noventa y seis trozos no caben en un paso
            cerca = sorted(range(len(self.tramos)), key=lambda i: abs(self.tramos[i].medio()))[:12]
            texto = f"… ∪ {' ∪ '.join(self.tramos[i].texto() for i in sorted(cerca))} ∪ …"
        return "ℝ" if texto == "(−∞, +∞)" else texto

    def contiene(self, x: float) -> bool:
        for t in self.tramos:
            izq = t.a is None or t.a.x < x or (t.cerrado_a and abs(t.a.x - x) < 1e-12)
            der = t.b is None or x < t.b.x or (t.cerrado_b and abs(t.b.x - x) < 1e-12)
            if izq and der:
                return True
        return any(abs(p.x - x) < 1e-12 for p in self.puntos_aislados)


def dominio(e: expresiones_ast.Expr, var: str, trace: Trace | None = None) -> Dominio:
    trace = trace if trace is not None else Trace()
    ceros = []
    excluidos: set[float] = set()
    for g, excluye in _fronteras_con_tipo(e):
        if mvexpr_walk.depends(g, var):
            c = RZ.ceros(g, var)
            ceros.append(c)
            if excluye:
                excluidos.update(round(r.x, 9) for r in c.raices)
    puntos, completo, avisos = _une_raices(ceros)
    bordes: list[RZ.Raiz | None] = [None] + puntos + [None]
    tramos: list[Tramo] = []
    aislados: list[RZ.Raiz] = []
    for a, b in zip(bordes, bordes[1:]):
        t = Tramo(a, b)
        if _valor(e, var, t.medio()) is not None:
            tramos.append(t)
    # the boundary points themselves (√(4 − x²) is defined at ±2)
    for p in puntos:
        if round(p.x, 9) in excluidos or _valor(e, var, p.x) is None:
            continue
        izq = next((i for i, t in enumerate(tramos) if t.b is not None and t.b.x == p.x), None)
        der = next((i for i, t in enumerate(tramos) if t.a is not None and t.a.x == p.x), None)
        if izq is not None and der is not None:
            fusion = Tramo(tramos[izq].a, tramos[der].b, tramos[izq].cerrado_a,
                           tramos[der].cerrado_b)
            tramos[izq] = fusion
            del tramos[der]
        elif izq is not None:
            t = tramos[izq]
            tramos[izq] = Tramo(t.a, t.b, t.cerrado_a, True)
        elif der is not None:
            t = tramos[der]
            tramos[der] = Tramo(t.a, t.b, True, t.cerrado_b)
        else:
            aislados.append(p)
    d = Dominio(tuple(tramos), tuple(aislados), completo, tuple(avisos))
    trace.regla("estudio.dominio", f"dominio = {d.texto()}",
                why="se anulan denominadores, argumentos de ln y radicandos pares en un "
                    "número finito de puntos; entre ellos, un punto de prueba decide el tramo")
    return d


# ---------------------------------------------------------------------------
# sign charts
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TramoSigno:
    tramo: Tramo
    signo: int


def _con_pi(g: expresiones_ast.Expr, var: str, c: RZ.Ceros) -> RZ.Ceros:
    """0,7853981634 es π/4: se dice solo si al sustituirlo g sale 0 exacto."""
    from academic_core.domain.circuits.mathlab import valores_exactos

    if not _con_trig(g) or len(c.raices) > 200:
        return c

    def una(r: RZ.Raiz) -> RZ.Raiz:
        if r.exacta:
            return r
        k = Fraction(r.x / math.pi).limit_denominator(24)
        if not k or abs(float(k) * math.pi - r.x) > 1e-9 * max(1.0, abs(r.x)):
            return r
        x = expresiones_ast.Mul(expresiones_ast.Num(abs(k)), expresiones_ast.Const("pi"))
        x = expresiones_ast.Neg(x) if k < 0 else x
        v = valores_exactos.en_corto(mvexpr_walk.substitute(g, var, x))
        return RZ.Raiz(x, float(k) * math.pi, r.multiplicidad, True) if isinstance(v, expresiones_ast.Num) and v.value == 0 else r
    return RZ.Ceros(tuple(una(r) for r in c.raices), c.completo, c.avisos)


def _con_trig(g: expresiones_ast.Expr) -> bool:
    return any(f"{n}(" in mvexpr_presentacion.text(g) for n in ("sin", "cos", "tan"))


def _ceros_exactos(g: expresiones_ast.Expr, var: str, rolle: bool = True):
    return _con_pi(g, var, _ceros_sin_pi(g, var, rolle))


def _ceros_sin_pi(g: expresiones_ast.Expr, var: str, rolle: bool = True):
    """Ceros de g: primero el resolvedor general (exacto y completo con
    exponenciales, logaritmos, radicales y Lambert); si no da la lista completa y
    exacta, la búsqueda de siempre."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    base = RZ.ceros(g, var)
    if base.completo and all(r.exacta for r in base.raices):
        return base
    if not base.completo:
        from academic_core.domain.circuits.mathlab import multiple_integrando

        try:
            g2 = multiple_integrando._limpio(g)
            if mvexpr_presentacion.text(g2) != mvexpr_presentacion.text(g):
                otra = RZ.ceros(g2, var)
                if otra.completo:
                    base = RZ.Ceros(tuple(r for r in otra.raices
                                          if _valor(g, var, r.x) is not None), True, otra.avisos)
        except Exception:  # noqa: BLE001
            pass
    if not base.completo:
        por_radical = _ceros_por_radical(g, var)
        if por_radical is not None:
            base = por_radical
    if not base.completo:
        por_comun = _ceros_por_factor_comun(g, var)
        if por_comun is not None:
            base = por_comun
    if not base.completo and rolle:
        por_rolle = _ceros_por_rolle(g, var)
        if por_rolle is not None:
            base = por_rolle
    if base.completo and not all(r.exacta for r in base.raices):
        base = RZ.Ceros(tuple(_exactifica(g, var, r) for r in base.raices), True, base.avisos)
        if all(r.exacta for r in base.raices):
            return base
    try:
        r = EG.resolver(g, var)
    except Exception:  # noqa: BLE001
        return base
    if not r.completo or any(s.exacta is None for s in r.soluciones):
        return base
    from academic_core.domain.circuits.mathlab.numericos_raices import (
        _multiplicidad_num,
    )

    def _mult(f, v, x):
        try:
            return _multiplicidad_num(f, v, x)
        except Exception:  # noqa: BLE001
            return 1

    raices = tuple(RZ.Raiz(s.exacta, s.valor, _mult(g, var, s.valor))
                   for s in r.soluciones)
    return RZ.Ceros(raices, True)


def _ceros_por_radical(g: expresiones_ast.Expr, var: str):
    """x^(p/q) and ⁿ√x only: x = tⁿ (n = lcm of the indices, odd) turns g into a
    rational function of t, whose zeros are complete and exact; x = tⁿ is a
    bijection of ℝ for odd n."""
    indices: set[int] = set()

    def busca(n):
        if isinstance(n, expresiones_ast.Root) and n.radicand == expresiones_ast.Sym(var):
            indices.add(n.degree)
        elif isinstance(n, expresiones_ast.Pow) and n.base == expresiones_ast.Sym(var):
            k = mvexpr_valor_exacto.exact_value(n.exponent)
            if k is None:
                raise ValueError
            indices.add(Fraction(k).denominator)
        elif isinstance(n, expresiones_ast.Call) and n.name in ("raiz", "sqrt") and n.args[0] == expresiones_ast.Sym(var):
            indices.add(2 if n.name == "sqrt" else int(mvexpr_valor_exacto.exact_value(n.args[1]) or 0))
        elif isinstance(n, (expresiones_ast.Root, expresiones_ast.Pow, expresiones_ast.Call)) or not isinstance(
                n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div, expresiones_ast.Neg, expresiones_ast.Num, expresiones_ast.Sym, expresiones_ast.Const)):
            for h in _hijos(n):
                busca(h)
            if isinstance(n, expresiones_ast.Call) and n.name not in ("raiz", "sqrt"):
                raise ValueError
        else:
            for h in _hijos(n):
                busca(h)

    try:
        busca(g)
    except (ValueError, TypeError):
        return None
    n = 1
    for k in indices:
        if k <= 0:
            return None
        n = n * k // math.gcd(n, k)
    if n == 1 or n % 2 == 0:
        return None
    t = expresiones_ast.Sym("_t" if var != "_t" else "_u")

    def cambia(e):
        if e == expresiones_ast.Sym(var):
            return expresiones_ast.Pow(t, expresiones_ast.Num(Fraction(n)))
        if isinstance(e, expresiones_ast.Root) and e.radicand == expresiones_ast.Sym(var):
            return expresiones_ast.Pow(t, expresiones_ast.Num(Fraction(n, e.degree)))
        if isinstance(e, expresiones_ast.Call) and e.name in ("raiz", "sqrt") and e.args[0] == expresiones_ast.Sym(var):
            k = 2 if e.name == "sqrt" else int(mvexpr_valor_exacto.exact_value(e.args[1]))
            return expresiones_ast.Pow(t, expresiones_ast.Num(Fraction(n, k)))
        if isinstance(e, expresiones_ast.Pow) and e.base == expresiones_ast.Sym(var):
            return expresiones_ast.Pow(t, expresiones_ast.Num(Fraction(mvexpr_valor_exacto.exact_value(e.exponent)) * n))
        if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(e)(cambia(e.left), cambia(e.right))
        if isinstance(e, expresiones_ast.Neg):
            return expresiones_ast.Neg(cambia(e.arg))
        if isinstance(e, expresiones_ast.Pow):
            return expresiones_ast.Pow(cambia(e.base), cambia(e.exponent))
        if isinstance(e, expresiones_ast.Root):
            return expresiones_ast.Root(e.degree, cambia(e.radicand))
        if isinstance(e, expresiones_ast.Call):
            return expresiones_ast.Call(e.name, tuple(cambia(a) for a in e.args))
        return e

    from academic_core.domain.circuits.mathlab import multiple_integrando

    try:
        c = RZ.ceros(multiple_integrando._racional(cambia(g)), t.name)
    except Exception:  # noqa: BLE001
        return None
    if not c.completo:
        return None
    raices = []
    for r in c.raices:
        x = r.x ** n
        if _valor(g, var, x) is None:
            continue
        if r.exacta:
            raices.append(RZ.Raiz(_limpio(expresiones_ast.Pow(r.valor, expresiones_ast.Num(Fraction(n)))), x,
                                  r.multiplicidad, True))
        else:   # t = ∛2 is not exact but x = t³ = 2 may be
            raices.append(_exactifica(g, var, RZ.Raiz(expresiones_ast.Num(Fraction(x)), x,
                                                      r.multiplicidad, False)))
    return RZ.Ceros(tuple(raices), True)


def _terminos(e: expresiones_ast.Expr, var: str):
    """g as Σ c·∏ bᵢ^qᵢ with rational qᵢ; bases are kept whole (by text)."""
    if isinstance(e, expresiones_ast.Add):
        return _terminos(e.left, var) + _terminos(e.right, var)
    if isinstance(e, expresiones_ast.Sub):
        return _terminos(e.left, var) + [(-c, m) for c, m in _terminos(e.right, var)]
    if isinstance(e, expresiones_ast.Neg):
        return [(-c, m) for c, m in _terminos(e.arg, var)]
    if isinstance(e, expresiones_ast.Mul):
        a, b = _terminos(e.left, var), _terminos(e.right, var)
        if len(a) * len(b) > 64:
            raise ValueError
        salida = []
        for ca, ma in a:
            for cb, mb in b:
                m = dict(ma)
                for k, (base, q) in mb.items():
                    m[k] = (base, m[k][1] + q) if k in m else (base, q)
                salida.append((ca * cb, m))
        return salida
    if isinstance(e, expresiones_ast.Div):
        d = _terminos(e.right, var)
        if len(d) != 1:
            return [(c, m) for c, m in _terminos(expresiones_ast.Mul(e.left, expresiones_ast.Pow(e.right, expresiones_ast.Num(Fraction(-1)))),
                                                    var)] if mvexpr_walk.depends(e.right, var) else _escala(
                _terminos(e.left, var), e.right)
        cd, md = d[0]
        inv = {k: (b, -q) for k, (b, q) in md.items()}
        return [(c / cd, {**m, **{k: (inv[k][0], (m[k][1] if k in m else 0) + inv[k][1])
                                  for k in inv}}) for c, m in _terminos(e.left, var)]
    if not mvexpr_walk.depends(e, var):
        v = mvexpr_valor_exacto.exact_value(e)
        if v is None:
            raise ValueError
        return [(Fraction(v), {})]
    if isinstance(e, expresiones_ast.Pow):
        q = mvexpr_valor_exacto.exact_value(e.exponent)
        if q is None:
            raise ValueError
        q = Fraction(q)
        if isinstance(e.base, (expresiones_ast.Pow, expresiones_ast.Root)):
            interior = _terminos(e.base, var)
            if len(interior) == 1 and interior[0][0] == 1:
                return [(Fraction(1), {k: (b, r * q) for k, (b, r) in interior[0][1].items()})]
        if q.denominator == 1 and q > 0 and isinstance(e.base, (expresiones_ast.Add, expresiones_ast.Sub)):
            pass
        return [(Fraction(1), {mvexpr_presentacion.text(e.base): (e.base, q)})]
    if isinstance(e, expresiones_ast.Root):
        return [(Fraction(1), {mvexpr_presentacion.text(e.radicand): (e.radicand, Fraction(1, e.degree))})]
    if isinstance(e, expresiones_ast.Call) and e.name in ("sqrt",):
        return [(Fraction(1), {mvexpr_presentacion.text(e.args[0]): (e.args[0], Fraction(1, 2))})]
    if isinstance(e, expresiones_ast.Call):
        raise ValueError
    return [(Fraction(1), {mvexpr_presentacion.text(e): (e, Fraction(1))})]


def _escala(terminos, d):
    v = mvexpr_valor_exacto.exact_value(d)
    if v is None or v == 0:
        raise ValueError
    return [(c / Fraction(v), m) for c, m in terminos]


def _ceros_por_factor_comun(g: expresiones_ast.Expr, var: str):
    """Σ c·∏ bᵢ^qᵢ: sacando ∏ bᵢ^(min qᵢ) queda un polinomio en las bases (exponentes
    enteros ≥ 0). Ceros de g = ceros de ese resto ∪ ceros de las bases con
    exponente común > 0, siempre donde g está definida."""
    try:
        terminos = _terminos(g, var)
    except (ValueError, ZeroDivisionError, TypeError):
        return None
    if len(terminos) < 2:
        return None
    claves = {k for _, m in terminos for k in m}
    bases = {k: next(m[k][0] for _, m in terminos if k in m) for k in claves}
    minimo = {k: min((m[k][1] if k in m else Fraction(0)) for _, m in terminos) for k in claves}
    if all(q == 0 for q in minimo.values()):
        return None
    resto = None
    for c, m in terminos:
        t: expresiones_ast.Expr = expresiones_ast.Num(c)
        for k in claves:
            q = (m[k][1] if k in m else Fraction(0)) - minimo[k]
            if q.denominator != 1:
                return None
            if q:
                t = expresiones_ast.Mul(t, expresiones_ast.Pow(bases[k], expresiones_ast.Num(q)))
        resto = t if resto is None else expresiones_ast.Add(resto, t)
    try:
        partes = [RZ.ceros(_limpio(resto), var)]
        for k, q in minimo.items():
            if q > 0 and mvexpr_walk.depends(bases[k], var):
                partes.append(RZ.ceros(bases[k], var))
    except Exception:  # noqa: BLE001
        return None
    puntos, completo, avisos = _une_raices(partes)
    if not completo:
        return None
    raices = tuple(r for r in puntos
                   if (v := _valor(g, var, r.x)) is not None and abs(v) < 1e-9)
    return RZ.Ceros(raices, True)


def _exactifica(g, var, r):
    """A decimal zero that is really 0, a rational, a + b√r, q·π, ln q or e^q,
    accepted only when substituting it annuls g exactly."""
    if r.exacta:
        return r
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    x = r.x
    try:
        e = EG.exactifica(g, var, x)
    except Exception:  # noqa: BLE001
        e = None
    if e is None:
        # un cero doble sale de una búsqueda de mínimo y queda a ~1e-8: se pule con
        # Newton sobre g′ (que ahí tiene un cero simple) y se vuelve a intentar
        from academic_core.domain.circuits.mathlab import derive_mv as DM
        try:
            d1 = DM.differentiate(g, var)
            d2 = DM.differentiate(d1, var)
            for _ in range(8):
                v1, v2 = mvexpr_evaluacion_especiales.valor_real(d1, {var: x}), mvexpr_evaluacion_especiales.valor_real(d2, {var: x})
                if v1 is None or not v2:
                    break
                paso = v1 / v2
                x -= paso
                if abs(paso) < 1e-15 * max(1.0, abs(x)):
                    break
            if abs(x - r.x) < 1e-6 * max(1.0, abs(r.x)):
                e = EG.exactifica(g, var, x)
        except Exception:  # noqa: BLE001
            e = None
    return r if e is None else RZ.Raiz(e, x, r.multiplicidad, True)


def _ceros_por_rolle(g: expresiones_ast.Expr, var: str):
    """Rolle: between consecutive zeros of g′ (all of them, exact) g is strictly
    monotone, so each piece holds at most one zero, present iff g changes sign
    between its ends (limits at ±∞). Gives the COMPLETE list for g defined and
    differentiable on all of ℝ, e.g. atan(x) − x/2."""
    from academic_core.domain.circuits.mathlab import limites_motor

    if any(mvexpr_walk.depends(h, var) for h in _fronteras(g)) or RZ._troceables(g, var):
        return None                              # |x − 100| − π tiene un pico: su derivada cambia de signo sin anularse
    try:
        dg = _limpio(DM_differentiate(g, var))
        cd = RZ.ceros(dg, var)
        if not cd.completo:
            cd = _ceros_exactos(dg, var, rolle=False)
    except Exception:  # noqa: BLE001
        return None
    if not cd.completo or any(_valor(dg, var, r.x) is None for r in cd.raices):
        return None
    picos: list[RZ.Raiz] = []                    # ∛x: la derivada no existe en 0, y ahí también puede dar la vuelta
    try:
        for h in _fronteras(dg):
            if mvexpr_walk.depends(h, var):
                ch = RZ.ceros(h, var)
                if not ch.completo:
                    return None
                picos.extend(r for r in ch.raices if _valor(dg, var, r.x) is None)
    except Exception:  # noqa: BLE001
        return None

    def extremo(signo):
        try:
            r = limites_motor.limite(g, var, "oo" if signo > 0 else "-oo")
            if r.valor == "+∞":
                return math.inf
            if r.valor == "−∞":
                return -math.inf
            v = None if r.expr is None else mvexpr_evaluacion_especiales.valor_real(r.expr, {})
            return None if v is None else float(v)
        except Exception:  # noqa: BLE001
            return None

    puntos = sorted(_sin_repetir([*cd.raices, *picos]), key=lambda r: r.x)
    xs = [None] + [r.x for r in puntos] + [None]
    raices: list[RZ.Raiz] = []
    for r in puntos:
        v = _valor(g, var, r.x)
        if v is not None and abs(v) < 1e-13:
            raices.append(RZ.Raiz(r.valor, r.x, 1 if r in picos else 2, r.exacta))
    for a, b in zip(xs, xs[1:]):
        ga = extremo(-1) if a is None else _valor(g, var, a)
        gb = extremo(1) if b is None else _valor(g, var, b)
        if ga is None or gb is None:
            return None
        if ga == 0 or gb == 0 or (ga > 0) == (gb > 0):
            continue
        lo = a if a is not None else (b if b is not None else 0.0) - 1.0
        while a is None and (_valor(g, var, lo) or 0) * gb > 0:
            lo = lo * 2 - 1 if lo < 0 else -1.0
        hi = b if b is not None else (lo + 1.0)
        while b is None and (_valor(g, var, hi) or 0) * (ga) > 0:
            hi = hi * 2 + 1 if hi > 0 else 1.0
        flo = _valor(g, var, lo)
        for _ in range(200):
            m = (lo + hi) / 2
            fm = _valor(g, var, m)
            if fm is None:
                return None
            if fm == 0:
                lo = hi = m
                break
            if (fm > 0) == (flo > 0):
                lo, flo = m, fm
            else:
                hi = m
        x = (lo + hi) / 2
        cerca = next((r for r in base_exactas(g, var) if abs(r.x - x) < 1e-9), None)
        raices.append(cerca or RZ.Raiz(expresiones_ast.Num(Fraction(x)), x, 1, False))
    return RZ.Ceros(tuple(sorted(raices, key=lambda r: r.x)), True)


def base_exactas(g, var):
    try:
        return [r for r in RZ.ceros(g, var).raices if r.exacta]
    except Exception:  # noqa: BLE001
        return []


def DM_differentiate(g, var):
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return DM.differentiate(g, var)


def _sin_repetir(raices) -> list[RZ.Raiz]:
    vistos: dict[float, RZ.Raiz] = {}
    for r in raices:
        vistos.setdefault(round(r.x, 9), r)
    return list(vistos.values())


def _singulares(g: expresiones_ast.Expr, var: str, dom: Dominio) -> list[RZ.Raiz]:
    """Points of the domain of f where g (f′ or f″) is not defined: the sign
    chart of g must also be cut there (x^(2/3) at 0)."""
    salida = []
    for h in _fronteras(g):
        if not mvexpr_walk.depends(h, var):
            continue
        try:
            c = RZ.ceros(h, var)
        except Exception:  # noqa: BLE001
            continue
        for r in c.raices:
            if dom.contiene(r.x) and _valor(g, var, r.x) is None:
                salida.append(r)
    return salida


def _vale_cero(g: expresiones_ast.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import ecuacion_general

    return ecuacion_general._es_cero_exacto(g)


def _nula(g: expresiones_ast.Expr, var: str) -> bool:
    """Un cociente de polinomios cuyo numerador se va del todo: la segunda derivada de (x² − 1)/(x − 1)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        n = P.to_expr(P.as_ratio(g, var).numerator)
    except Exception:  # noqa: BLE001 - no es un cociente de polinomios
        return False
    return isinstance(n, expresiones_ast.Num) and n.value == 0


def _tabla(g: expresiones_ast.Expr, var: str, dom: Dominio) -> tuple[list[TramoSigno], list[RZ.Raiz], bool,
                                                         list[str]]:
    """Sign of g on the pieces of the domain cut at the zeros of g."""
    if var not in mvexpr_walk.variables(g):                  # la derivada de una recta: el mismo signo en todas partes
        v = 0.0 if _vale_cero(g) else _valor(g, var, 0.0) or 0.0
        return [TramoSigno(t, (v > 0) - (v < 0)) for t in dom.tramos], [], True, []
    if (RZ._troceables(g, var) or _nula(g, var)) and _vale_cero(g):             # la segunda derivada de |x − π|: sus signos serían ruido de redondeo
        return [TramoSigno(t, 0) for t in dom.tramos], [], True, []
    ceros = _ceros_exactos(g, var)
    corte, completo, avisos = _une_raices([ceros])
    singulares = _singulares(g, var, dom)
    salida = []
    for t in dom.tramos:
        dentro = [r for r in sorted(list(corte) + [q for q in singulares if all(
            abs(q.x - c.x) > 1e-12 for c in corte)], key=lambda r: r.x) if (t.a is None or r.x > t.a.x) and (t.b is None or r.x < t.b.x)]
        bordes = [t.a] + dentro + [t.b]
        for i, (a, b) in enumerate(zip(bordes, bordes[1:])):
            pieza = Tramo(a, b, t.cerrado_a and i == 0, t.cerrado_b and i == len(bordes) - 2)
            v = _valor(g, var, pieza.medio())
            if v is None:
                continue
            salida.append(TramoSigno(pieza, (v > 0) - (v < 0)))
    return salida, corte, completo, avisos
