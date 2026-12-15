# SPDX-License-Identifier: MIT
"""Cambio a coordenadas, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: iterada, en_coordenadas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.multiple_base import (
    _NODOS_CORTOS,
    Resultado,
    _error,
    _no,
    _norm_limites,
    _tex_barrow,
    es_infinito,
    leer,
)
from academic_core.domain.circuits.mathlab.multiple_cuadratura import (
    _otro_orden,
    _solo_numerico,
    _trocea_abs,
    numerica,
)
from academic_core.domain.circuits.mathlab.multiple_integrando import _limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _texto_extremo(e: expresiones_ast.Expr) -> str:
    inf = es_infinito(e)
    return "oo" if inf > 0 else "-oo" if inf < 0 else mvexpr_presentacion.text(e)


def _muestras_exteriores(L, k: int) -> list[dict[str, expresiones_ast.Expr]]:
    """Puntos racionales interiores de las variables exteriores al nivel k (dos por
    variable), elegidos de fuera hacia dentro porque los límites dependen de ellas."""
    exteriores = list(L[k + 1:])
    combos: list[dict[str, expresiones_ast.Expr]] = [{}]
    for v, lo, hi in reversed(exteriores):
        nuevos = []
        for env in combos:
            lo_s, hi_s = lo, hi
            for w, val in env.items():
                lo_s, hi_s = mvexpr_walk.substitute(lo_s, w, val), mvexpr_walk.substitute(hi_s, w, val)
            ia, ib = es_infinito(lo_s), es_infinito(hi_s)
            fa = None if ia else mvexpr_evaluacion_especiales.valor_real(lo_s, {})
            fb = None if ib else mvexpr_evaluacion_especiales.valor_real(hi_s, {})
            if (not ia and fa is None) or (not ib and fb is None):
                continue
            if ia and ib:
                xs = [Fraction(-1, 2), Fraction(3, 2)]
            elif ia:
                xs = [Fraction(fb).limit_denominator(1000) - 1, Fraction(fb).limit_denominator(1000) - 3]
            elif ib:
                xs = [Fraction(fa).limit_denominator(1000) + 1, Fraction(fa).limit_denominator(1000) + 3]
            else:
                lo_f, hi_f = sorted((float(fa), float(fb)))
                xs = []
                for t in (Fraction(1, 3), Fraction(2, 3)):
                    x = Fraction(lo_f + (hi_f - lo_f) * float(t)).limit_denominator(1000)
                    if lo_f < float(x) < hi_f:
                        xs.append(x)
            for x in xs:
                nuevos.append({**env, v: expresiones_ast.Num(x) if x >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-x))})
        combos = nuevos
    return combos


def _sustituye_env(e: expresiones_ast.Expr, env: dict[str, expresiones_ast.Expr]) -> expresiones_ast.Expr:
    for w, val in env.items():
        e = mvexpr_walk.substitute(e, w, val)
    return e


@dataclass(frozen=True)
class _Nivel:
    estado: str                         # «propia», «impropia», «indecidible»
    cortes: tuple[str, ...] = ()        # singularidades interiores comunes a las muestras


def _estudia_nivel(g: expresiones_ast.Expr, v: str, lo: expresiones_ast.Expr, hi: expresiones_ast.Expr, L, k: int,
                   trace: Trace) -> _Nivel:
    """¿Es impropia la integral en v? ¿Converge? Por cortes: las variables
    exteriores se fijan en puntos racionales interiores y la integral en v se
    estudia con el criterio de comparación exacto de :mod:`impropia`. Un corte
    divergente basta para que la múltiple no exista (se lanza DIVERGES)."""
    from academic_core.domain.circuits.mathlab import estudio_base
    from academic_core.domain.circuits.mathlab import impropia_convergencia_valor

    estados, cortes = set(), set()
    infinito = bool(es_infinito(lo) or es_infinito(hi))
    if not infinito and not any(v in mvexpr_walk.variables(h) for h, _ in estudio_base._fronteras_con_tipo(g)):
        # sin denominadores, logaritmos ni raíces que dependan de v y con extremos
        # finitos: el integrando es continuo en v en todo el intervalo cerrado
        return _Nivel("propia")
    for env in _muestras_exteriores(L, k) or [{}]:
        corte = _limpio(_sustituye_env(g, env))
        a, b = _sustituye_env(lo, env), _sustituye_env(hi, env)
        if mvexpr_walk.variables(a) | mvexpr_walk.variables(b) or (mvexpr_walk.variables(corte) - {v}):
            estados.add("indecidible")
            continue
        ta, tb = _texto_extremo(a), _texto_extremo(b)
        try:
            fa = -math.inf if ta == "-oo" else math.inf if ta == "oo" else float(mvexpr_evaluacion_especiales.valor_real(a, {}))
            fb = -math.inf if tb == "-oo" else math.inf if tb == "oo" else float(mvexpr_evaluacion_especiales.valor_real(b, {}))
        except (TypeError, ValueError):
            estados.add("indecidible")
            continue
        if fa > fb:
            ta, tb = tb, ta
        donde = ", ".join(f"{w} = {mvexpr_presentacion.text(x)}" for w, x in env.items())
        try:
            conv = impropia_convergencia_valor.convergencia(corte, v, ta, tb, Trace(), con_valor=False)
        except ValidationError as exc:
            if "NOT_IMPROPER" in str(exc):
                estados.add("propia")
            else:
                estados.add("indecidible")
            continue
        except (UnsupportedError, ArithmeticError, TypeError, ValueError):
            estados.add("indecidible")
            continue
        if not conv.converge:
            trace.regla("multiple.diverge", f"∫ {mvexpr_presentacion.text(corte)} d{v} de {ta} a {tb}"
                        + (f" (con {donde})" if donde else "") + f": {conv.texto()}",
                        why="criterio de comparación en el límite (exacto)")
            raise _error("DIVERGES", f"la integral diverge: en {v} ∈ [{ta}, {tb}]"
                         + (f" con {donde}" if donde else "") + f", {conv.texto()}. "
                         "Si el integrando tiene signo constante, la múltiple diverge "
                         "(Tonelli); si cambia de signo, no es absolutamente convergente y "
                         "la integral impropia múltiple no está definida")
        estados.add("impropia")
        for local in conv.locales:
            if local.punto not in (ta, tb) and local.lado:
                cortes.add(local.punto)
        trace.regla("multiple.converge", f"∫ d{v} de {ta} a {tb}"
                    + (f" (con {donde})" if donde else "") + ": impropia y " + conv.texto(),
                    why="criterio de comparación en el límite (exacto) antes de Barrow")
    if infinito:
        estados.add("impropia")
    if "impropia" in estados:
        return _Nivel("impropia", tuple(sorted(cortes)))
    if "indecidible" in estados:
        return _Nivel("indecidible")
    return _Nivel("propia")


def _valor_extremo(F: expresiones_ast.Expr, v: str, punto: expresiones_ast.Expr, lado: str, env_muestras) -> expresiones_ast.Expr | None:
    """F en un extremo de una integral impropia: sustitución si F es finita ahí
    (en todas las muestras), si no su límite lateral exacto."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    if not es_infinito(punto):
        sust = _limpio(mvexpr_walk.substitute(F, v, punto))
        ok = True
        for env in env_muestras or [{}]:
            w = mvexpr_evaluacion_especiales.valor_real(_sustituye_env(sust, env), {})
            if w is None or not math.isfinite(float(w)):
                ok = False
                break
        if ok:
            return sust
    if mvexpr_walk.variables(punto):
        return None
    try:
        lim = LM.limite(F, v, _texto_extremo(punto), "" if es_infinito(punto) else lado)
    except Exception:  # noqa: BLE001 — el motor de límites no decide: sin exacto
        return None
    expr = getattr(lim, "expr", None)
    if expr is None or getattr(lim, "valor", "") in ("+∞", "−∞", "-∞"):
        return None
    return _limpio(expr)


def _barrow_impropio(F: expresiones_ast.Expr, v: str, lo: expresiones_ast.Expr, hi: expresiones_ast.Expr, nivel: _Nivel, L, k: int,
                     trace: Trace) -> expresiones_ast.Expr | None:
    """∫ = Σ [lím F(q⁻) − lím F(p⁺)] en los trozos entre singularidades."""
    muestras = _muestras_exteriores(L, k)
    puntos = [lo] + [leer(c) for c in nivel.cortes] + [hi]
    total: expresiones_ast.Expr | None = None
    for p, q in zip(puntos, puntos[1:]):
        arriba = _valor_extremo(F, v, q, "-", muestras)
        abajo = _valor_extremo(F, v, p, "+", muestras)
        if arriba is None or abajo is None:
            return None
        trozo = _limpio(expresiones_ast.Sub(arriba, abajo))
        trace.regla("multiple.barrow_impropio",
                    f"[{mvexpr_presentacion.text(F)}] de {v} → {_texto_extremo(p)}⁺ a {v} → {_texto_extremo(q)}⁻: "
                    f"({mvexpr_presentacion.text(arriba)}) − ({mvexpr_presentacion.text(abajo)}) = {mvexpr_presentacion.text(trozo)}",
                    why="integral impropia convergente: Barrow con límites laterales en los "
                        "extremos impropios, partiendo en cada singularidad interior")
        total = trozo if total is None else _limpio(expresiones_ast.Add(total, trozo))
    return total


def iterada(f, limites, trace: Trace | None = None,
            parametros: tuple[str, ...] | list[str] | None = None) -> Resultado:
    """``limites`` de dentro hacia fuera: [[x, a(y,z), b(y,z)], [y, c(z), d(z)], [z, e, f]].

    Los extremos pueden ser ±∞ (``oo``, ``inf``, ``∞``). Si en algún nivel la
    integral es impropia, antes de Barrow se decide su convergencia con el
    criterio de comparación exacto (por cortes); una divergencia es un error
    DIVERGES, nunca un número. Un valor solo numérico se publica únicamente si la
    cuadratura se ha estabilizado."""
    trace = trace if trace is not None else Trace()
    f = leer(f)
    L = _norm_limites(limites)
    libres = mvexpr_walk.variables(f) - {v for v, _, _ in L}
    for _, lo, hi in L:
        libres |= (mvexpr_walk.variables(lo) | mvexpr_walk.variables(hi)) - {v for v, _, _ in L}
    if libres and parametros and libres <= set(parametros):
        return _con_parametros(f, L, sorted(libres), trace)
    if libres:
        raise _error("BAD_INPUT", f"variables sin integrar: {', '.join(sorted(libres))}"
                     + ("; si son constantes positivas del enunciado (semiejes, radios…), "
                        "decláralas en 'parametros'" if not parametros else ""))
    if len(L) == 1:
        trace.metodo("multiple.fubini", "integral definida en una variable",
                     why="regla de Barrow con primitiva comprobada; si el integrando no "
                         "está acotado o un extremo es infinito, antes se decide la "
                         "convergencia con el criterio de comparación")
    else:
        trace.metodo("multiple.fubini", "integral iterada de dentro hacia fuera",
                     why="Fubini (Tonelli si es impropia): se integra nivel a nivel; la "
                         "continuidad y la convergencia de cada nivel se comprueban "
                         "en los pasos siguientes, no se suponen")
    try:
        num = numerica(f, L)
    except UnsupportedError:
        num = None

    def inestable() -> float:
        """Dos estimaciones: cambiar la truncación de tanh-sinh y partir cada
        intervalo por la mitad. La segunda detecta puntos no suaves interiores
        (√(x²+y²) en el origen), donde dos truncaciones coinciden entre sí y las
        dos se equivocan: en 2023-P2 la primera daba 1.7e-9 y el error real era
        9e-7 (auditoría 2026-12-07)."""
        if num is None:
            return math.inf
        try:
            d1 = abs(num - numerica(f, L, _NODOS_CORTOS)) / max(1.0, abs(num))
            d2 = abs(num - numerica(f, L, _NODOS_CORTOS, partir=True)) / max(1.0, abs(num))
        except UnsupportedError:
            return math.inf
        return max(d1, d2)
    exacto: expresiones_ast.Expr | None = f
    impropia = any(es_infinito(lo) or es_infinito(hi) for _, lo, hi in L)
    from academic_core.domain.circuits.mathlab import integracion_metodos

    if len(L) == 1 and not impropia:
        trozos = _trocea_abs(f, L[0][0], L[0][1], L[0][2], trace)
        if trozos is not None:
            partes = [iterada(g, [[L[0][0], a, b]], trace) for g, a, b in trozos]
            num_t = sum(p.numerico for p in partes)
            if all(p.exacto is not None for p in partes):
                tot = partes[0].exacto
                for p in partes[1:]:
                    tot = expresiones_ast.Add(tot, p.exacto)
                return Resultado(_limpio(tot), num_t, True)
            return Resultado(None, num_t, False)
    try:
        for k, (v, lo, hi) in enumerate(L):
            nivel = _estudia_nivel(exacto, v, lo, hi, L, k, trace)
            if nivel.estado != "propia":
                impropia = True
            F = integracion_metodos.primitiva(exacto, v, trace)
            if nivel.estado == "propia":
                arriba = _limpio(mvexpr_walk.substitute(F, v, hi))
                abajo = _limpio(mvexpr_walk.substitute(F, v, lo))
                exacto = _limpio(expresiones_ast.Sub(arriba, abajo))
                trace.regla("multiple.barrow",
                            f"[{mvexpr_presentacion.text(F)}] de {v} = {mvexpr_presentacion.text(lo)} a {v} = {mvexpr_presentacion.text(hi)}: "
                            f"({mvexpr_presentacion.text(arriba)}) − ({mvexpr_presentacion.text(abajo)}) = {mvexpr_presentacion.text(exacto)}",
                            why="regla de Barrow: F(límite superior) − F(límite inferior)",
                            latex=_tex_barrow(F, v, lo, hi, arriba, abajo, exacto))
            else:
                exacto = _barrow_impropio(F, v, lo, hi, nivel, L, k, trace)
                if exacto is None:
                    raise _no(f"sin límite lateral exacto de la primitiva en {v}")
    except UnsupportedError as exc:
        exacto = None if impropia else _otro_orden(f, L, trace)
        if exacto is None and not impropia:
            polar = _a_polares(f, L, trace)
            if polar is not None:
                return polar
        if exacto is None:
            trace.aviso("multiple.sin_exacta", f"sin forma exacta: {exc}")
    if exacto is None:
        return _solo_numerico(num, inestable, impropia, trace)
    try:
        val = float(mvexpr_evaluacion_especiales.valor_real(exacto, {}))
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        val = math.nan
    if impropia and math.isfinite(val):
        if num is not None and abs(val - num) <= 1e-7 * max(1.0, abs(num)):
            trace.verificacion("multiple.gauss", f"cuadratura tanh-sinh da {num:.12g}: coincide",
                               why="segundo camino independiente de las primitivas")
        else:
            trace.aviso("multiple.cuadratura_impropia",
                        "la cuadratura no alcanza la precisión cerca del extremo impropio "
                        f"({'sin valor' if num is None else f'{num:.12g}'}); el valor exacto se "
                        "apoya en el criterio de comparación y en los límites laterales")
        return Resultado(exacto, val, True)
    coincide = num is not None and abs(val - num) <= 1e-7 * max(1.0, abs(num))
    if not coincide and not impropia:
        # p. ej. una primitiva con 1/v que Barrow no puede evaluar en v = 0: con
        # límites constantes se prueba el otro orden
        otro = _otro_orden(f, L, trace)
        if otro is not None and num is not None:
            try:
                vo = float(mvexpr_evaluacion_especiales.valor_real(otro, {}))
            except (TypeError, ValueError, OverflowError, ZeroDivisionError):
                vo = math.nan
            if abs(vo - num) <= 1e-7 * max(1.0, abs(num)):
                exacto, val, coincide = otro, vo, True
    if coincide:
        trace.verificacion("multiple.gauss", f"cuadratura tanh-sinh anidada da {num:.12g}: coincide",
                           why="segundo camino independiente de las primitivas")
        return Resultado(exacto, num, True)
    trace.aviso("multiple.discrepa", f"exacto {val:.12g} frente a numérico "
                f"{'sin valor' if num is None else f'{num:.12g}'}: "
                "¿discontinuidad o singularidad en la región?")
    return _solo_numerico(num, inestable, impropia, trace)


def _a_polares(f: expresiones_ast.Expr, L, trace: Trace) -> Resultado | None:
    """Dos niveles consecutivos (v_i dentro de v_o) que describen un disco, medio
    disco o cuadrante centrado en el origen (v_i entre ±√(R² − v_o²) o 0, v_o entre
    ±R o 0, R constante) pasan a polares v_o = r·cos t, v_i = r·sen t, |J| = r.

    El patrón se reconoce comprobando la identidad del límite en varios puntos;
    el resultado polar se acepta solo si su propia cuadratura coincide con el
    exacto (dentro de ``iterada``) y si además coincide con la cuadratura
    cartesiana original dentro de su error estimado. Si algo no encaja, None."""
    for k in range(len(L) - 1):
        vi, ilo, ihi = L[k]
        vo, olo, ohi = L[k + 1]
        ro, ra = mvexpr_valor_exacto.exact_value(ohi), mvexpr_valor_exacto.exact_value(olo)
        if ro is None or ra is None:
            continue
        R_ = max(abs(Fraction(ro)), abs(Fraction(ra)))
        if R_ <= 0 or {Fraction(ra), Fraction(ro)} - {-R_, Fraction(0), R_} or ra >= ro:
            continue

        def es_raiz(e, signo) -> bool:
            for t in (0.0, 0.3, -0.55, 0.8, -0.95):
                x = t * float(R_)
                try:
                    val = mvexpr_evaluacion_especiales.valor_real(e, {vo: x})
                except (TypeError, ValueError, ZeroDivisionError):
                    return False
                if val is None or abs(float(val) - signo * math.sqrt(float(R_) ** 2 - x * x)) > 1e-12:
                    return False
            return not (mvexpr_walk.variables(e) - {vo})

        def es_cero(e) -> bool:
            return mvexpr_valor_exacto.exact_value(e) == 0 and not mvexpr_walk.variables(e)

        i_neg = es_raiz(ilo, -1)
        i_pos = es_raiz(ihi, 1)
        if not ((i_neg or es_cero(ilo)) and (i_pos or es_cero(ihi))) or (es_cero(ilo) and es_cero(ihi)):
            continue
        o_neg, o_pos = Fraction(ra) < 0, Fraction(ro) > 0
        # el ángulo de cada combinación (v_o = r cos t, v_i = r sen t)
        pi = expresiones_ast.Const("pi")
        if i_neg and i_pos:
            t0, t1 = ((expresiones_ast.Num(Fraction(0)), expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), pi)) if o_neg and o_pos
                      else (expresiones_ast.Neg(expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2)))), expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2))))
                      if o_pos else (expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2))),
                                     expresiones_ast.Mul(expresiones_ast.Num(Fraction(3, 2)), pi)))
        elif i_pos:
            t0, t1 = ((expresiones_ast.Num(Fraction(0)), pi) if o_neg and o_pos else
                      (expresiones_ast.Num(Fraction(0)), expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2)))) if o_pos else
                      (expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2))), pi))
        else:
            t0, t1 = ((expresiones_ast.Neg(pi), expresiones_ast.Num(Fraction(0))) if o_neg and o_pos else
                      (expresiones_ast.Neg(expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2)))), expresiones_ast.Num(Fraction(0))) if o_pos
                      else (expresiones_ast.Neg(pi), expresiones_ast.Neg(expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2))))))
        r_, t_ = "_r", "_t"
        cambio = {vo: expresiones_ast.Mul(expresiones_ast.Sym(r_), expresiones_ast.Call("cos", (expresiones_ast.Sym(t_),))),
                  vi: expresiones_ast.Mul(expresiones_ast.Sym(r_), expresiones_ast.Call("sin", (expresiones_ast.Sym(t_),)))}

        def sust(e):
            for v, x in cambio.items():
                e = mvexpr_walk.substitute(e, v, x)
            return _limpio(e)
        interiores = [(v, sust(lo), sust(hi)) for v, lo, hi in L[:k]]
        exteriores = list(L[k + 2:])
        if any(mvexpr_walk.depends(lo, vi) or mvexpr_walk.depends(lo, vo) or mvexpr_walk.depends(hi, vi)
               or mvexpr_walk.depends(hi, vo) for _, lo, hi in exteriores):
            continue
        g = _limpio(expresiones_ast.Mul(sust(f), expresiones_ast.Sym(r_)))
        nuevos = interiores + [(r_, expresiones_ast.Num(Fraction(0)), expresiones_ast.Num(R_)), (t_, t0, t1)] + exteriores
        t2 = Trace()
        try:
            res = iterada(g, [[v, lo, hi] for v, lo, hi in nuevos], t2)
        except (UnsupportedError, ValidationError):
            continue
        if res.exacto is None or not res.coincide:
            continue
        try:
            cart = numerica(f, L)
            cart2 = numerica(f, L, _NODOS_CORTOS, partir=True)
        except UnsupportedError:
            continue
        tol = max(1e-7, 10 * abs(cart - cart2) / max(1.0, abs(cart)))
        if abs(res.numerico - cart) > tol * max(1.0, abs(cart)):
            continue
        trace.regla("multiple.polares_automatico",
                    f"{vi} entre {mvexpr_presentacion.text(ilo)} y {mvexpr_presentacion.text(ihi)}, {vo} entre {mvexpr_presentacion.text(olo)} y "
                    f"{mvexpr_presentacion.text(ohi)}: región circular de radio {R_} centrada en el origen; "
                    f"{vo} = r·cos t, {vi} = r·sen t, |J| = r, r ∈ [0, {R_}], "
                    f"t ∈ [{mvexpr_presentacion.text(t0)}, {mvexpr_presentacion.text(t1)}]",
                    why="en cartesianas la primitiva de √(x² + y²) no se cierra; la región "
                        "es un disco (o sector) y en polares la integral es elemental. El "
                        "cambio lo deduce el motor de los límites dados, no el enunciado")
        trace.extend(t2)
        trace.verificacion("multiple.polares_cartesiana",
                           f"cuadratura cartesiana original ≈ {cart:.12g}: coincide con el "
                           f"exacto {res.numerico:.12g} (tolerancia {tol:.1e}, la de su "
                           "error estimado)", why="segundo camino sin cambio de variable")
        return Resultado(res.exacto, res.numerico, True)
    return None


def _factores_producto(e: expresiones_ast.Expr):
    """Factores de un producto/cociente, con signo del exponente."""
    if isinstance(e, expresiones_ast.Mul):
        yield from _factores_producto(e.left)
        yield from _factores_producto(e.right)
    elif isinstance(e, expresiones_ast.Div):
        yield from _factores_producto(e.left)
        for b, k in _factores_producto(e.right):
            yield b, -k
    elif isinstance(e, expresiones_ast.Neg):
        yield expresiones_ast.Num(Fraction(-1)), 1
        yield from _factores_producto(e.arg)
    else:
        yield e, 1


class _Weyl:
    """Sucesión de Weyl {k·α + 0.137} con α = √2 − 1: puntos de prueba
    deterministas y bien repartidos; sustituye a ``random`` en el dominio."""

    def __init__(self) -> None:
        self.k = 0

    def uniform(self, a: float, b: float) -> float:
        self.k += 1
        return a + (b - a) * ((self.k * 0.41421356237309515 + 0.137) % 1.0)


def _con_parametros(f: expresiones_ast.Expr, L, params: list[str], trace: Trace) -> Resultado:
    """∫ con constantes simbólicas positivas (semiejes a, b, c…).

    Cada variable se escala por la parte de parámetros de su límite superior
    (x = a·u si x ∈ [−a, a]; y = b·v si y ∈ ±b√(1 − x²/a²)…), con |J| = Π escalas,
    hasta que los límites no dependen de los parámetros; el integrando escalado
    tiene que separarse en (monomio en los parámetros)·g(u, v, …). La integral de g
    la hace ``iterada`` (exacta y contrastada), y el resultado final se contrasta
    con la cuadratura de la integral **original** para dos juegos de valores de
    los parámetros. Si algo no encaja, se falla cerrado."""
    trace.hipotesis("multiple.parametros", f"{', '.join(params)} > 0",
                    "constantes positivas declaradas (semiejes, radios…)")
    rnd = _Weyl()        # puntos de prueba deterministas (el dominio no usa random)
    juegos = [{p: rnd.uniform(0.6, 2.4) for p in params} for _ in range(3)]
    uno = {p: expresiones_ast.Num(Fraction(1)) for p in params}

    def sin_params(e: expresiones_ast.Expr, libres: list[str]) -> expresiones_ast.Expr | None:
        """e no depende de los parámetros (comprobado en puntos): e con params = 1."""
        for _ in range(4):
            punto = {v: rnd.uniform(-0.7, 0.7) for v in libres}
            vals = []
            for j in juegos:
                try:
                    vals.append(mvexpr_evaluacion_especiales.valor_real(e, {**punto, **j}))
                except (TypeError, ValueError, ZeroDivisionError):
                    return None
            if any(v is None for v in vals):
                continue
            if max(abs(float(v) - float(vals[0])) for v in vals) > 1e-10 * max(1.0, abs(float(vals[0]))):
                return None
        g = e
        for p, q in uno.items():
            g = mvexpr_walk.substitute(g, p, q)
        return _limpio(g)

    nuevas: dict[str, str] = {}
    sub: dict[str, expresiones_ast.Expr] = {}
    escalas: list[expresiones_ast.Expr] = []
    nuevos_L: list[tuple[str, expresiones_ast.Expr, expresiones_ast.Expr]] = []
    for v, lo, hi in reversed(L):
        u = f"_{v}"
        nuevas[v] = u
        lo_s, hi_s = lo, hi
        for w, x in sub.items():
            lo_s, hi_s = mvexpr_walk.substitute(lo_s, w, x), mvexpr_walk.substitute(hi_s, w, x)
        escala = expresiones_ast.Num(Fraction(1))
        for b, k in _factores_producto(hi_s):
            if mvexpr_walk.variables(b) and mvexpr_walk.variables(b) <= set(params):
                escala = expresiones_ast.Mul(escala, expresiones_ast.Pow(b, expresiones_ast.Num(Fraction(k))) if k != 1 else b)
        escala = _limpio(escala)
        libres_aqui = [nuevas[w] for w in sub]
        lo_n = sin_params(expresiones_ast.Div(lo_s, escala), libres_aqui)
        hi_n = sin_params(expresiones_ast.Div(hi_s, escala), libres_aqui)
        if lo_n is None or hi_n is None:
            raise _no(f"los límites de {v} no se reducen a una región fija escalando por "
                      "los parámetros")
        sub[v] = expresiones_ast.Mul(escala, expresiones_ast.Sym(u))
        escalas.append(escala)
        nuevos_L.append((u, lo_n, hi_n))
        trace.regla("multiple.escala", f"{v} = {mvexpr_presentacion.text(escala)}·{u}: {u} entre "
                    f"{mvexpr_presentacion.text(lo_n)} y {mvexpr_presentacion.text(hi_n)}",
                    why="escalar por la constante del límite lleva la región a una fija "
                        "que no depende de los parámetros")
    nuevos_L.reverse()
    g = f
    for w, x in sub.items():
        g = mvexpr_walk.substitute(g, w, x)
    jac = escalas[0]
    for e_ in escalas[1:]:
        jac = expresiones_ast.Mul(jac, e_)
    g = expresiones_ast.Mul(g, jac)
    variables_n = [u for u, _, _ in nuevos_L]
    # separar: g(u; P) = K(P)·g(u; 1)
    base = _limpio(_sustituye_env(g, uno))
    exponentes = {}
    punto = {u: 0.31 + 0.07 * i for i, u in enumerate(variables_n)}
    try:
        b0 = float(mvexpr_evaluacion_especiales.valor_real(base, punto))
        for p in params:
            dos = float(mvexpr_evaluacion_especiales.valor_real(g, {**punto, **{q: (2.0 if q == p else 1.0) for q in params}}))
            e_p = Fraction(math.log2(dos / b0)).limit_denominator(12)
            exponentes[p] = e_p
    except (TypeError, ValueError, ZeroDivisionError):
        raise _no("el integrando escalado no se separa en parámetros × variables") from None
    K: expresiones_ast.Expr = expresiones_ast.Num(Fraction(1))
    for p, e_p in exponentes.items():
        if e_p:
            K = expresiones_ast.Mul(K, expresiones_ast.Pow(expresiones_ast.Sym(p), expresiones_ast.Num(e_p)) if e_p != 1 else expresiones_ast.Sym(p))
    K = _limpio(K)
    for j in juegos:
        for _ in range(3):
            pt = {u: rnd.uniform(-0.6, 0.6) for u in variables_n}
            try:
                izq = float(mvexpr_evaluacion_especiales.valor_real(g, {**pt, **j}))
                der = float(mvexpr_evaluacion_especiales.valor_real(K, j)) * float(mvexpr_evaluacion_especiales.valor_real(base, pt))
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if abs(izq - der) > 1e-9 * max(1.0, abs(izq)):
                raise _no("el integrando escalado no se separa en (monomio en los "
                          "parámetros)·g(variables)")
    trace.regla("multiple.jacobiano_escala", f"|J| = {mvexpr_presentacion.text(_limpio(jac))}; integrando = "
                f"{mvexpr_presentacion.text(K)}·{mvexpr_presentacion.text(base)}", why="producto de las escalas (todas > 0)")
    t2 = Trace()
    res = iterada(base, [[u, lo, hi] for u, lo, hi in nuevos_L], t2)
    trace.extend(t2)
    if res.exacto is None:
        raise _no("la integral reducida no tiene forma exacta")
    total = _limpio(expresiones_ast.Mul(K, res.exacto))
    for j in juegos[:2]:
        Lj = [(v, _sustituye_env(lo, {p: mvexpr_parser.num(Fraction(x).limit_denominator(10**6))
                                      for p, x in j.items()}),
               _sustituye_env(hi, {p: mvexpr_parser.num(Fraction(x).limit_denominator(10**6))
                                   for p, x in j.items()})) for v, lo, hi in L]
        jj = {p: float(Fraction(x).limit_denominator(10**6)) for p, x in j.items()}
        fj = _sustituye_env(f, {p: mvexpr_parser.num(Fraction(x)) for p, x in jj.items()})
        try:
            cuad = numerica(fj, Lj)
        except UnsupportedError:
            raise _no("no se puede contrastar el resultado con la cuadratura") from None
        val = float(mvexpr_evaluacion_especiales.valor_real(total, jj))
        if abs(cuad - val) > 1e-6 * max(1.0, abs(val)):
            raise _no(f"el resultado con parámetros no coincide con la cuadratura en "
                      f"{jj}: {val:.10g} frente a {cuad:.10g}")
        trace.verificacion("multiple.parametros_cuadratura",
                           f"con {', '.join(f'{p} = {x:.4g}' for p, x in jj.items())}: "
                           f"{mvexpr_presentacion.text(total)} ≈ {val:.10g}, cuadratura de la integral "
                           f"original ≈ {cuad:.10g}", why="segundo camino sin escalar")
    return Resultado(total, math.nan, True)


_CAMBIOS = {
    "polares": ({"x": "r*cos(t)", "y": "r*sin(t)"}, "r", ("r", "t")),
    "cilindricas": ({"x": "r*cos(t)", "y": "r*sin(t)", "z": "z"}, "r", ("r", "t", "z")),
    "esfericas": ({"x": "rho*sin(phi)*cos(theta)", "y": "rho*sin(phi)*sin(theta)",
                   "z": "rho*cos(phi)"}, "rho^2*sin(phi)", ("rho", "phi", "theta")),
}


# cómo lo escribe el alumno → el nombre interno de cada sistema
_ALIAS = {
    "polares": {"θ": "t", "theta": "t"},
    "cilindricas": {"θ": "t", "theta": "t"},
    "esfericas": {"θ": "theta", "φ": "phi", "ρ": "rho"},
}


def _con_alias(x, sistema: str):
    import re

    if not isinstance(x, str):
        return x
    for a, b in _ALIAS.get(sistema, {}).items():
        x = re.sub(rf"(?<![A-Za-z_]){a}(?![A-Za-z_0-9])", b, x)
    return x


def en_coordenadas(f, sistema: str, limites, trace: Trace | None = None) -> Resultado:
    """f en cartesianas; los límites ya en el sistema nuevo (θ, φ, ρ valen)."""
    trace = trace if trace is not None else Trace()
    if sistema not in _CAMBIOS:
        raise _error("BAD_INPUT", f"coordenadas: {', '.join(_CAMBIOS)}")
    f = _con_alias(f, sistema)
    limites = [[_con_alias(x, sistema) for x in item] for item in limites]
    cambio, jac, nuevas = _CAMBIOS[sistema]
    f = leer(f)
    g = f
    for v, e in cambio.items():
        g = mvexpr_walk.substitute(g, v, leer(e))
    g = _limpio(expresiones_ast.Mul(g, leer(jac)))
    usadas = {str(item[0]) for item in limites}
    if not usadas <= set(nuevas):
        raise _error("BAD_INPUT", f"en {sistema} las variables son {', '.join(nuevas)}")
    trace.regla("multiple.cambio", ", ".join(f"{v} = {e}" for v, e in cambio.items()) +
                f"; |J| = {jac}", why=f"{sistema}: la simetría de la región lo aconseja; el "
                "jacobiano es el factor de escala del elemento de volumen")
    donde = {"polares": "el origen (r = 0)", "cilindricas": "el eje z (r = 0)",
             "esfericas": "el eje z (rho = 0 o sen phi = 0)"}[sistema]
    trace.hipotesis("multiple.cambio_valido", "cambio inyectivo y J ≠ 0 salvo medida nula",
                    f"solo falla en {donde}, de medida nula: no cambia la integral")
    trace.regla("multiple.integrando", f"f·|J| = {mvexpr_presentacion.text(g)}")
    return iterada(g, limites, trace)
