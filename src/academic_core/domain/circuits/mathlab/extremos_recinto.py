# SPDX-License-Identifier: MIT
"""Extremos en recintos compactos, en el bloque escindido de ``varias.py``.

Spec: MATH_LAB ML-5 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``extremos_recinto.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Recinto, extremos_recinto.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.calculo_hessiano import (
    _coord,
    _float,
    puntos_criticos,
    texto_coord,
)
from academic_core.domain.circuits.mathlab.criticos_taylor_lagrange import (
    _constante_en_ligadura,
    _valor_f,
    lagrange,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.varias_base import (
    _a_frac,
    _a_num,
    _acotada,
    _d,
    _direcciones,
    _error,
    _es_cero_racional,
    _eval_exacta,
    _no,
    _num,
)
from academic_core.errors import UnsupportedError


@dataclass(frozen=True)
class Recinto:
    minimo: tuple[str, object]
    maximo: tuple[str, object]

    def texto(self) -> str:
        return (f"mínimo {texto_coord(self.minimo[1])} en {self.minimo[0]}; "
                f"máximo {texto_coord(self.maximo[1])} en {self.maximo[0]}")


def extremos_recinto(f: mx.Expr, vars: list[str], recinto: tuple,
                      trace: Trace | None = None) -> Recinto:
    """Weierstrass en un rectángulo: interior (críticos) + 4 lados 1V + esquinas."""
    trace = trace if trace is not None else Trace()
    if isinstance(recinto, (tuple, list)) and len(recinto) == 2 and recinto[0] == "region":
        return _extremos_region(f, vars, recinto[1], trace)
    if (not isinstance(recinto, (tuple, list)) or len(recinto) != 5
            or recinto[0] != "rectangulo"):
        raise _no("recintos: ['rectangulo', a, b, c, d] o ['region', g] con g ≤ 0 "
                  "compacto (disco, elipse…)")
    if len(vars) != 2:
        raise _no(f"el rectángulo es 2D: llegaron {len(vars)} variables")
    _, sa, sb, sc, sd = recinto
    for nombre, lo, hi in (("x", sa, sb), ("y", sc, sd)):
        try:
            flo, fhi = float(mx.valor_real(mx.parse(str(lo)), {})), float(
                mx.valor_real(mx.parse(str(hi)), {}))
        except (OverflowError, ValueError, ZeroDivisionError):
            flo = fhi = None
        if flo is None or fhi is None or not flo < fhi:
            raise _error("BAD_INPUT", f"el intervalo de {nombre} tiene que cumplir a < b "
                                      f"con extremos numéricos (llegó {lo}, {hi})")
    x, y = vars
    trace.hipotesis("weierstrass_mv", "f continua en el rectángulo cerrado",
                    "se comprueba lado a lado (cada lado 1V exige su tramo) y en el "
                    "interior f es diferenciable donde existe el gradiente")
    candidatos: list[tuple[str, Fraction | mx.Expr, float]] = []
    caja = [(float(mx.valor_real(mx.parse(str(sa)), {})), float(mx.valor_real(mx.parse(str(sb)), {}))),
            (float(mx.valor_real(mx.parse(str(sc)), {})), float(mx.valor_real(mx.parse(str(sd)), {})))]

    def dentro_rect(p):
        return _dentro(p[0], sa, sb) and _dentro(p[1], sc, sd)
    candidatos.extend(_criticos_interiores(f, vars, dentro_rect, caja, trace))
    lados = [(x, sa, sb, sc), (x, sa, sb, sd)]
    for var, ia, ib, val in lados:
        g = mx.substitute(f, y, mx.parse(str(val)))
        edge = _extremos_lado(g, var, ia, ib, trace)
        for t, vy in edge.candidatos:
            vf = float(mx.valor_real(vy, {}))
            desc = f"lado {y} = {val}, {var} = {t}"
            q = mx.exact_value(vy)
            candidatos.append((desc, Fraction(q) if q is not None else vy, vf))
    lados_v = [(y, sc, sd, sa), (y, sc, sd, sb)]
    for var, ia, ib, val in lados_v:
        g = mx.substitute(f, x, mx.parse(str(val)))
        edge = _extremos_lado(g, var, ia, ib, trace)
        for t, vy in edge.candidatos:
            vf = float(mx.valor_real(vy, {}))
            desc = f"lado {x} = {val}, {var} = {t}"
            q = mx.exact_value(vy)
            candidatos.append((desc, Fraction(q) if q is not None else vy, vf))
    esquinas_exactas = 0
    for cx in (sa, sb):
        for cy in (sc, sd):
            v = _eval_exacta(f, {x: mx.parse(str(cx)), y: mx.parse(str(cy))})
            if v is not None:
                esquinas_exactas += 1
                candidatos.append((f"esquina ({cx}, {cy})", Fraction(v), float(Fraction(v))))
    if not candidatos:
        raise _no("f no es exacta en ninguna esquina del rectángulo: con parámetros "
                  "u otra no exactitud no hay candidatos que comparar")
    if esquinas_exactas < 4:
        trace.aviso("mv.recinto_esquinas", "alguna esquina no es exacta y no entra "
                                           "en la comparación")
    minimo = min(candidatos, key=lambda c: c[2])
    maximo = max(candidatos, key=lambda c: c[2])
    trace.regla("mv.weierstrass", f"mínimo {minimo[1]} en {minimo[0]}; "
                                  f"máximo {maximo[1]} en {maximo[0]}",
                why="cerrado y acotado: el extremo está entre los candidatos")
    return Recinto((minimo[0], minimo[1]), (maximo[0], maximo[1]))


def _extremos_region(f: mx.Expr, vars: list[str], g, trace: Trace) -> Recinto:
    """Weierstrass en {g ≤ 0}: críticos con g < 0, Lagrange en g = 0 y los puntos
    singulares de la frontera (∇g = 0), que Lagrange no ve."""
    from academic_core.domain.circuits.mathlab import sistemas as S

    g = g if isinstance(g, mx.Expr) else mx.parse(str(g))
    _acotada(g, vars, trace)
    candidatos: list[tuple[str, object, float]] = []

    def entra(desc, punto):
        v = _valor_f(f, vars, punto)
        candidatos.append((f"{desc} ({', '.join(texto_coord(c) for c in punto)})", v,
                           _float(v)))
    caja = _caja_region(g, vars)

    def dentro_reg(p):
        return float(mx.valor_real(g, {v: _float(c) for v, c in zip(vars, p)})) < -1e-12
    candidatos.extend(_criticos_interiores(f, vars, dentro_reg, caja, trace))
    try:
        for punto, _ in lagrange(f, g, vars, trace):
            entra("frontera", punto)
    except UnsupportedError as exc:
        c = _constante_en_ligadura(f, [g], vars)
        if c is not None:
            candidatos.append(("toda la frontera (f constante en ella)", c, _float(c)))
        else:
            from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

            lam = "lam"
            ecs = [LM._limpio(mx.Sub(_d(f, v), mx.Mul(mx.Sym(lam), _d(g, v)))) for v in vars]
            vals = _valores_no_aislados(ecs + [g], list(vars) + [lam], f, vars,
                                        lambda p: True, caja, trace)
            if not vals:
                raise exc
            candidatos.extend((d.replace("punto crítico", "frontera"), v, _float(v))
                              for d, v in vals)
    try:
        sing = S.resolver([g] + [_d(g, v) for v in vars], list(vars), Trace())
    except UnsupportedError:
        sing = []
    for s in sing:
        entra("frontera singular", tuple(_coord(s[v]) for v in vars))
    if not candidatos:
        raise _no("sin candidatos: ¿el recinto {g ≤ 0} es vacío?")
    minimo = min(candidatos, key=lambda c: c[2])
    maximo = max(candidatos, key=lambda c: c[2])
    trace.regla("mv.weierstrass", f"mínimo {texto_coord(minimo[1])} en {minimo[0]}; "
                                  f"máximo {texto_coord(maximo[1])} en {maximo[0]}",
                why="compacto y f continua: los extremos están entre los candidatos "
                    "(interior + Lagrange en la frontera + puntos singulares)")
    return Recinto((minimo[0], minimo[1]), (maximo[0], maximo[1]))






def _extremos_lado(g, var, ia, ib, trace):
    """Extremos de f en un lado; si f es constante en él, sus dos extremos."""
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones

    a, b = mx.parse(str(ia)), mx.parse(str(ib))
    if var not in mx.variables(g) or _es_cero_racional(_d(g, var)):
        v = _valor_f(g, [var], (_a_frac(a, "lado"),)) if mx.exact_value(a) is not None else g
        trace.regla("mv.lado_constante", f"f es constante en este lado: {texto_coord(v)}")

        @dataclass(frozen=True)
        class _Lado:
            candidatos: tuple

        return _Lado(((mx.text(a), _a_num(v) if isinstance(v, Fraction) else v),))
    return estudio_extremos_soluciones.extremos_absolutos(g, var, a, b, trace)


def _caja_region(g: mx.Expr, vars: list[str]) -> list[tuple[float, float]]:
    """Caja que contiene {g ≤ 0} (acotado): en cada dirección, el radio más lejano con
    g ≤ 0 (barrido logarítmico y bisección)."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    n = len(vars)
    gc = MI.compilar(g, list(vars))
    if gc is None:
        return [(-10.0, 10.0)] * n

    def val(p):
        try:
            return gc(list(p))
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
    puntos = [tuple(0.0 for _ in range(n))]
    dirs = _direcciones(n)[:: (4 if n == 2 else 5)]
    for u in dirs:
        radios = [0.01 * 1.15 ** j for j in range(80)]
        dentro = [r for r in radios if (v := val([r * c for c in u])) is not None and v <= 0]
        if not dentro:
            continue
        lo, hi = max(dentro), max(dentro) * 1.15
        for _ in range(40):
            m = (lo + hi) / 2
            v = val([m * c for c in u])
            if v is not None and v <= 0:
                lo = m
            else:
                hi = m
        puntos.append(tuple(lo * c for c in u))
    return [(min(p[k] for p in puntos) - 1e-6, max(p[k] for p in puntos) + 1e-6)
            for k in range(n)]


def _criticos_interiores(f, vars, dentro, caja, trace) -> list[tuple[str, object, float]]:
    """Candidatos interiores: puntos críticos aislados dentro, o, si forman curvas,
    los valores críticos (finitos) que se alcanzan dentro."""
    out = []
    try:
        pts = puntos_criticos(f, vars, trace)
    except UnsupportedError as exc:
        if "no están aisladas" not in str(exc):
            raise
        trace.aviso("mv.criticos_curva", "los puntos críticos forman curvas: f es constante "
                    "en cada una, así que bastan sus valores")
        grad = [_d(f, v) for v in vars]
        for desc, v in _valores_no_aislados(grad, list(vars), f, vars, dentro, caja, trace):
            out.append((desc, v, _float(v)))
        return out
    for punto, _clase in pts:
        if dentro(punto):
            v = _valor_f(f, vars, punto)
            out.append((f"interior ({', '.join(texto_coord(c) for c in punto)})", v, _float(v)))
    return out


def _valores_no_aislados(ecs, incognitas, f, vars, dentro, caja, trace) -> list[tuple[str, object]]:
    """Candidatos de un conjunto crítico no aislado (curvas más, quizá, puntos
    sueltos). Eliminando todo menos w en (ecs, f − w) queda un polinomio cuyas raíces
    son TODOS los valores críticos (Sard). Para cada factor racional m de ese
    polinomio se resuelve (ecs, m(f) = 0): si sus puntos están aislados se toman los
    que caen dentro; si forman una curva (f es constante en ella) se corta con
    x = c, y = c… para ver si pasa por dentro."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm
    from academic_core.domain.circuits.mathlab import sistemas as S

    w = "w__"
    polis = [S.a_polinomio(e, incognitas, Trace()) for e in ecs]
    polis.append(S.a_polinomio(mx.Sub(f, mx.Sym(w)), incognitas + [w], Trace()))
    orden = list(incognitas) + [w]
    G = S.grobner([S._a_exp(p, orden) for p in polis if p])
    solo_w = [g for g in G if all(e == 0 for e in S._lider(g)[:-1])]
    if not solo_w:
        raise _no("conjunto crítico con infinitos valores: no se puede comparar")
    gw = solo_w[0]
    uni = [Fraction(0)] * (S._lider(gw)[-1] + 1)
    for e, c in gw.items():
        uni[e[-1]] = c
    grupos = S.factores(uni)
    trace.regla("mv.valores_criticos", "valores críticos posibles: " + ", ".join(
        mx.text(z.expr) if z.exacto else f"≈ {z.x:.10g}" for _, vs in grupos for z in vs),
        why="eliminando las variables de (sistema, f = w) queda un polinomio en w")
    out = []
    fp = Pm.as_poly(f)
    for m, valores in grupos:
        # m(f) como expresión con coeficientes racionales
        mf: Pm.Polynomial = {}
        pot: Pm.Polynomial = {(): Fraction(1)}
        for c in m:
            mf = Pm.add(mf, Pm.scale(pot, c))
            pot = Pm.mul(pot, fp)
        base = list(ecs) + [Pm.to_expr(mf)]
        puntos = []
        try:
            for s_ in S.resolver(base, list(incognitas), Trace()):
                puntos.append(tuple(_coord(s_[u]) for u in vars))
        except UnsupportedError:
            for k, v in enumerate(vars):
                lo, hi = caja[k]
                for i in range(41):
                    c = Fraction(lo + (hi - lo) * i / 40).limit_denominator(1000)
                    try:
                        sols = S.resolver(base + [mx.Sub(mx.Sym(v), _num(c))],
                                          list(incognitas), Trace())
                    except UnsupportedError:
                        continue
                    puntos.extend(tuple(_coord(s_[u]) for u in vars) for s_ in sols)
        for z in valores:
            for p in puntos:
                if dentro(p) and abs(_float(_valor_f(f, vars, p)) - z.x) <= 1e-9 * max(1.0, abs(z.x)):
                    valor = z.fraccion if z.fraccion is not None else (z.expr if z.exacto else z.x)
                    out.append((f"punto crítico ({', '.join(texto_coord(c) for c in p)})", valor))
                    break
    return out


def _dentro(v, a, b) -> bool:
    fa = mx.valor_real(mx.parse(str(a)), {})
    fb = mx.valor_real(mx.parse(str(b)), {})
    if fa is None or fb is None:
        return False
    return fa < _float(v) < fb
