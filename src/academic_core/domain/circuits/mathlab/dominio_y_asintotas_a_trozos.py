# SPDX-License-Identifier: MIT
"""El dominio y las asíntotas de una función a trozos.

El dominio es la unión de lo que cada fórmula admite dentro de su tramo. Hacia +∞ solo manda el último tramo y hacia −∞ el primero, así
que ahí se buscan las horizontales y las oblicuas; las verticales salen de los límites por los lados en las uniones y en las roturas.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import estudio_dominio, funcion_a_trozos, limites_motor, mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab.estudio_funcion import _limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_p = mvexpr_presentacion.pretty
_valor = mvexpr_evaluacion_especiales.valor_real


def _punto(e: A.Expr | None) -> D.Punto | None:
    if e is None:
        return None
    v = mvexpr_valor_exacto.exact_value(e)
    return D.punto(v) if v is not None and not isinstance(v, complex) and hasattr(v, "denominator") else D.Punto(expresion=e)


def dominio(tramos: list[funcion_a_trozos.Tramo], var: str, trace: Trace) -> str:
    piezas: list[D.Intervalo] = []
    for t in tramos:
        d = estudio_dominio.dominio(t.f, var)
        if not d.completo:
            raise UnsupportedError(f"no se sabe entero el dominio de {_p(t.f)}")
        propio = D.desde_intervalos([D.Intervalo(_punto(s.a and s.a.valor), _punto(s.b and s.b.valor), not s.cerrado_a, not s.cerrado_b) for s in d.tramos]
                                    + [D.Intervalo(_punto(r.valor), _punto(r.valor), False, False) for r in d.puntos_aislados], mergir_tocados=False)
        donde = D.Conjunto((D.Intervalo(_punto(t.desde), _punto(t.hasta), not t.con_desde, not t.con_hasta),))
        vale = propio.interseccion(donde)
        trace.regla("trozos.dominio", f"{_p(t.f)} existe en {vale.texto()} dentro de su tramo, {donde.texto()}")
        piezas += vale.intervalos
    junto = D.desde_intervalos(piezas)
    for i in range(-60, 61):                                 # se mira con números: existe donde el dominio dice, y solo ahí
        z = i * 0.25
        f = funcion_en(tramos, z)
        hay = f is not None and (v := _valor(f, {var: z})) is not None and math.isfinite(v)
        if hay != junto.contiene(D.punto(Fraction(i, 4))):
            raise UnsupportedError("el dominio que sale no concuerda con los valores")
    return junto.texto().replace("-∞", "−∞").replace(", ∞", ", +∞")


def funcion_en(tramos: list[funcion_a_trozos.Tramo], z: float) -> A.Expr | None:
    for t in tramos:
        a, b = (None if e is None else _valor(e, {}) for e in (t.desde, t.hasta))
        if (a is None or a < z or t.con_desde and a == z) and (b is None or z < b or t.con_hasta and z == b):
            return t.f
    return None


def asintotas(tramos: list[funcion_a_trozos.Tramo], uniones: list[funcion_a_trozos.Union], var: str, trace: Trace) -> str:
    out = []
    for u in uniones:
        lados = [f"por la {n} → {v}" for n, v in (("izquierda", u.antes), ("derecha", u.despues)) if "∞" in v]
        if lados:
            out.append(f"vertical {var} = {_p(u.punto)} ({', '.join(lados)})")
    vistos = {round(_valor(u.punto, {}) or 0.0, 9) for u in uniones}
    for t in tramos:                                         # ln(x) en 0: dentro del tramo, donde la fórmula deja de existir
        a, b = (None if e is None else _valor(e, {}) for e in (t.desde, t.hasta))
        for s in estudio_dominio.dominio(t.f, var).tramos:
            for r, lado, dice in ((s.a, "+", "derecha"), (s.b, "-", "izquierda")):
                if r is None or round(r.x, 9) in vistos or a is not None and r.x <= a or b is not None and r.x >= b:
                    continue
                L = limites_motor.limite(t.f, var, mvexpr_presentacion.text(r.valor), lado)
                if L.valor in ("+∞", "−∞"):
                    out.append(f"vertical {var} = {_p(r.valor)} (por la {dice} → {L.valor})")
    for hacia, nombre, f in (("-oo", "−∞", next((t.f for t in tramos if t.desde is None), None)), ("oo", "+∞", next((t.f for t in tramos if t.hasta is None), None))):
        if f is None or _valor(f, {var: 1e6 if hacia == "oo" else -1e6}) is None:       # por ahí no hay función
            continue
        x = A.Sym(var)
        L = limites_motor.limite(f, var, hacia)
        if L.expr is not None:
            if var in mvexpr_presentacion.text(f):
                out.append(f"horizontal y = {L.valor} en {nombre}")
        elif L.valor in ("+∞", "−∞"):
            m = limites_motor.limite(A.Div(f, x), var, hacia)
            if m.expr is not None and mvexpr_valor_exacto.exact_value(m.expr) != 0:
                n = limites_motor.limite(A.Sub(f, A.Mul(m.expr, x)), var, hacia)
                recta = _limpio(A.Add(A.Mul(m.expr, x), n.expr)) if n.expr is not None else None
                if recta is not None and _p(recta) != _p(_limpio(f)):
                    lejos = 1e6 if hacia == "oo" else -1e6
                    a, b = _valor(f, {var: lejos}), _valor(recta, {var: lejos})
                    if a is None or b is None or abs(a - b) > 1e-2:
                        raise UnsupportedError("lejos, la función no se acerca a la recta que sale")
                    trace.regla("trozos.oblicua", f"En {nombre}: m = lím f/{var} = {_p(m.expr)}, n = lím (f − m·{var}) = {_p(n.expr)}")
                    out.append(f"oblicua y = {_p(recta)} en {nombre}")
    return "; ".join(out) or "ninguna"


__all__ = ["asintotas", "dominio", "funcion_en"]
