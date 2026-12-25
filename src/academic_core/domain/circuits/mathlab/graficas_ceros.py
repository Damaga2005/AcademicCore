# SPDX-License-Identifier: MIT
"""Ceros exactos, en el bloque escindido de ``graficas.py``.

Procedencia: escisión por tema de ``graficas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``graficas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ceros_exactos_en_la_rejilla.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import (
    inequaciones_base,
    inequaciones_resolucion,
)
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.graficas_asintotas import _es_cero_exacto


def _argumento_de(nombre: str, expresion: mx.Expr, var: str) -> mx.Expr:
    """The argument of the one trigonometric call, taken from the tree.

    Walked with ``_walk`` rather than through ``trig._reconstruir``. That
    function maps the CHILDREN of every node and not the node itself, so a bare
    ``sen(x)`` — where the call IS the whole expression — never reaches the
    visitor, and the phase came back as a placeholder symbol instead of ``x``.
    """
    for nodo in mx._walk(expresion):
        if isinstance(nodo, mx.Call) and nodo.name == nombre and len(nodo.args) == 1:
            return nodo.args[0]
    return mx.Sym(var)


# ---------------------------------------------------------------------------
# zeros, discontinuities, asymptotes
# ---------------------------------------------------------------------------


def _ceros(expresion: mx.Expr, var: str) -> tuple[D.Punto, ...]:
    return _ceros_y_si_se_saben(expresion, var)[0]


def _ceros_y_si_se_saben(expresion: mx.Expr, var: str
                         ) -> tuple[tuple[D.Punto, ...], bool]:
    """The exact zeros, and whether the engine could compute them at all."""
    c = inequaciones_resolucion.ceros(expresion, var)
    if c is None:
        algebraicos = _ceros_algebraicos(expresion, var)
        if algebraicos is None:
            return (), False
        return algebraicos, True
    puntos = [p for p in (inequaciones_base._a_punto(v) for v in c) if p is not None]
    return tuple(sorted(set(puntos), key=lambda p: p.coeficiente)), True


def _ceros_algebraicos(expresion: mx.Expr, var: str) -> tuple[D.Punto, ...] | None:
    """Exact zeros of a rational function whose numerator factors down to degree 2.

    ``x² - 2`` used to show its zeros only as ±1.41421: the rational roots come
    from the rational root theorem, and what is left of degree 2 from the
    quadratic formula, as ``A ± B·sqrt(r)``. Zeros of the denominator are not zeros.
    ``None`` when the numerator does not reduce that far (or is not rational).
    """
    from academic_core.domain.circuits.mathlab import ecuaciones_raices
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import polinomios_una_variable as PL

    try:
        razon = P.as_ratio(expresion, var)
    except Exception:  # noqa: BLE001
        return None
    if razon is None:
        return None

    def coeficientes(q):
        grados: dict[int, Fraction] = {}
        for monomio, c in q.items():
            if any(nombre != var for nombre, _ in monomio):
                return None
            g = sum(e for _, e in monomio)
            grados[g] = grados.get(g, Fraction(0)) + Fraction(c)
        n = max(grados) if grados else 0
        return [grados.get(i, Fraction(0)) for i in range(n + 1)]

    numerador, denominador = coeficientes(razon.numerator), coeficientes(razon.denominator)
    if numerador is None or denominador is None or len(numerador) < 2:
        return None
    resto = PL.normalizar(numerador)
    raices: list[mx.Expr] = []
    for r in PL.raices_racionales(resto):
        while len(resto) > 1 and PL.evaluar(resto, r) == 0:
            resto = PL.dividir_por_lineal(resto, r).cociente
        raices.append(mx.Num(r))
    if len(resto) >= 3:
        # what is left goes to the equation solver's root finder: quadratic
        # formula, Cardano, Viète for three real roots, biquadratics
        u = mx.Sym("u")
        polinomio = {(((u.name, i),) if i else ()): c for i, c in enumerate(resto) if c}
        resto_raices, motivo = ecuaciones_raices._raices_reales(polinomio, u)
        if motivo:
            return None
        raices += resto_raices
    validas = []
    for r in raices:
        v = mx.valor_real(r, {})
        if v is None:
            continue
        d = sum(float(c) * v ** i for i, c in enumerate(denominador))
        if abs(d) > 1e-12:
            validas.append(D.punto_pi(Fraction(0)) if mx.exact_value(r) == 0
                           else D.Punto(expresion=r))
    return tuple(sorted(validas, key=lambda p: inequaciones_resolucion._coordenada_de(p)))


def _ceros_no_listados(expresion: mx.Expr, var: str, ceros, periodo,
                       inexistentes=()) -> tuple[tuple[float, float], list[float]]:
    """Zeros a numeric scan finds that no exact zero accounts for.

    One period when there is one, compared modulo the period; ``[-10, 10)``
    otherwise, compared directly.
    """
    from academic_core.domain.circuits.mathlab import precondiciones_barrow as K

    if periodo is not None:
        intervalo = (0.0, float(periodo) * math.pi)
        paso = intervalo[1]
    else:
        intervalo, paso = (-10.0, 10.0), 0.0
    exactos = [(inequaciones_resolucion._coordenada_de(p), paso) for p in ceros]
    try:
        numericos = K.ceros_numericos(expresion, var, *intervalo)
    except Exception:  # noqa: BLE001 - no scan, no claim
        return intervalo, []
    # a point outside the domain is not a zero, even where the float evaluation
    # of the expression happens to give 6e-17 (1/tan(x) at pi/2)
    fuera = [(inequaciones_resolucion._coordenada_de(p), paso) for p in inexistentes]
    numericos = [r for r in numericos if K.no_cubiertos([r], fuera, 1e-6)]
    return intervalo, K.no_cubiertos(numericos, exactos)


def en_un_agujero(expresion: mx.Expr, var: str, r: float) -> bool:
    """Si ``r`` es un múltiplo de π donde la expresión no existe: 1/tan(x)·sin(x) tiende a 0 en π/2, pero ahí no hay tangente."""
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    k = Fraction(r / math.pi).limit_denominator(24)
    if abs(float(k) * math.pi - r) > 1e-6:
        return False
    try:
        return not inequaciones_resolucion.dominio(expresion, var).contiene(D.punto_pi(k))
    except Exception:  # noqa: BLE001 - sin dominio no se afirma nada
        return False


def ceros_exactos_en_la_rejilla(expresion: mx.Expr, var: str,
                                aproximados: list[float]) -> list[D.Punto]:
    """Approximate zeros that are EXACTLY ``k·pi/q``, proved by substitution.

    A numeric zero near ``-pi`` is not called ``-pi`` because it is near: the
    multiple is substituted exactly and the result has to simplify to 0. Only
    then is it an exact zero; otherwise it stays an approximation.
    """

    from academic_core.domain.circuits.mathlab import ecuacion_general as EG
    from academic_core.domain.circuits.mathlab import ecuaciones_verificacion as VE
    from academic_core.domain.circuits.mathlab.ecuaciones_base import Familia

    def existe(punto: D.Punto) -> bool:                      # si no se sabe, es que no se ha demostrado
        return VE._publica_si_el_punto_existe([Familia(punto.expr(), mx.ZERO)], expresion, var) is not None

    salida = []
    for r in aproximados:
        for q in (1, 2, 3, 4, 6, 8, 12):
            k = round(r * q / math.pi)
            if abs(r - k * math.pi / q) > 1e-6:              # una raíz doble solo se ve con la mitad de decimales; quien decide es la sustitución
                continue
            punto = D.punto_pi(Fraction(k, q))
            try:
                from academic_core.domain.circuits.mathlab.calculadoras_base import (
                    pliega_constante,
                )

                # the argument is folded first: tan(3·pi - pi/4) only shows its
                # notable value once 3·pi - pi/4 has become 11/4·pi
                valor = pliega_constante(mx.substitute(expresion, var, punto.expr()))
            except Exception:  # noqa: BLE001 - no proof, no claim
                continue
            # al simplificar se pierden los agujeros: 1/tan(x)·sin(x) no existe en π/2, y el segundo además sabe que √3·√3 = 3
            if _es_cero_exacto(valor) and not en_un_agujero(expresion, var, r) or EG._es_cero_exacto(valor) and existe(punto):
                salida.append(punto)
            break
    return salida
