# SPDX-License-Identifier: MIT
"""Superficies, flujo y normal, en el bloque escindido de ``vectorial.py``.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``vectorial_superficies.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: flujo, superficie_escalar.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    multiple_base,
    multiple_integrando,
    multiple_iterada_coordenadas,
)
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.vectorial_base import (
    Valor,
    _d,
    _error,
    _norma,
    _producto_escalar,
    _suma_valores,
    _sustituye,
    _txt,
    _vec,
    _vectorial,
)


def _superficie(S) -> dict:
    if not isinstance(S, dict) or "r" not in S or "limites" not in S:
        raise _error("BAD_INPUT", "superficie: {'r': [x, y, z], 'u', 'v', 'limites', "
                                  "'orientacion'}")
    r = _vec(S["r"])
    if len(r) != 3:
        raise _error("BAD_INPUT", "una superficie vive en ℝ³: tres componentes")
    lim = S["limites"]
    u = str(S.get("u", lim[0][0]))
    v = str(S.get("v", lim[1][0]))
    o = int(S.get("orientacion", 1))
    if o not in (1, -1):
        raise _error("BAD_INPUT", "orientacion = 1 o −1")
    return {"r": r, "u": u, "v": v, "limites": lim, "o": o}


def _normal(S: dict, trace: Trace) -> list[mx.Expr]:
    ru = [_d(c, S["u"]) for c in S["r"]]
    rv = [_d(c, S["v"]) for c in S["r"]]
    N = [multiple_integrando._limpio(c if S["o"] > 0 else mx.Neg(c)) for c in _vectorial(ru, rv)]
    trace.regla("vect.normal", f"r_{S['u']} = {_txt(ru)}, r_{S['v']} = {_txt(rv)}, "
                f"N = {'' if S['o'] > 0 else '−'}r_{S['u']} × r_{S['v']} = {_txt(N)}",
                why="vector normal de la parametrización (con la orientación pedida)")
    return N


def flujo(F, S, trace: Trace | None = None) -> Valor:
    """∬_S F·dS = ∬ F(r(u,v))·N du dv."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    piezas = S if isinstance(S, list) else [S]
    vals = []
    for k, Sk in enumerate(piezas):
        Sk = _superficie(Sk)
        N = _normal(Sk, trace)
        integrando = multiple_integrando._limpio(_producto_escalar([_sustituye(c, Sk["r"]) for c in F], N))
        trace.regla("vect.flujo", f"superficie {k + 1}: F(r)·N = {mx.text(integrando)}",
                    why="dS = N du dv con N = r_u × r_v")
        vals.append(multiple_iterada_coordenadas.iterada(integrando, Sk["limites"], trace))
    v = _suma_valores(vals)
    trace.regla("vect.flujo_total", f"∬ F·dS = {v.texto()}")
    return v


def superficie_escalar(f, S, trace: Trace | None = None) -> Valor:
    """∬_S f dS = ∬ f(r)·|N| du dv (área con f = 1)."""
    trace = trace if trace is not None else Trace()
    f = multiple_base.leer(f)
    piezas = S if isinstance(S, list) else [S]
    vals = []
    for Sk in piezas:
        Sk = _superficie(Sk)
        N = _normal(Sk, trace)
        norma = _norma(N, Sk["limites"])
        integrando = multiple_integrando._limpio(mx.Mul(_sustituye(f, Sk["r"]), norma))
        trace.regla("vect.dS", f"|N| = {mx.text(norma)}, f·|N| = {mx.text(integrando)}",
                    why="dS = |r_u × r_v| du dv")
        vals.append(multiple_iterada_coordenadas.iterada(integrando, Sk["limites"], trace))
    return _suma_valores(vals)
