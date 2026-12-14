# SPDX-License-Identifier: MIT
"""Huecos, discontinuidades y asintotas, en el bloque escindido de ``graficas.py``.

Procedencia: escisión por tema de ``graficas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``graficas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Helpers compartidos: _es_cero_exacto, _a_un_periodo, _huecos, _discontinuidades, _asintotas, _crece_cerca, _valor.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import crecimiento_asintotas as L
from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import inequaciones_resolucion
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.graficas_extremos import _coordenada
from academic_core.errors import UnsupportedError


def _es_cero_exacto(valor: mx.Expr) -> bool:
    """0, or a quotient whose numerator is exactly 0 and whose denominator is not.

    ``sin(-3pi)/(-3pi)`` simplifies to ``0/((-3)*pi)``, which has no rational
    ``exact_value`` because of the pi, and is nevertheless exactly 0.
    """
    if mx.exact_value(valor) == 0:
        return True
    if isinstance(valor, mx.Neg):
        return _es_cero_exacto(valor.arg)
    if isinstance(valor, (mx.Div, mx.Mul)):
        izquierda, derecha = valor.left, valor.right
        if isinstance(valor, mx.Mul):
            return _es_cero_exacto(izquierda) or _es_cero_exacto(derecha)
        denominador = mx.valor_real(derecha, {})
        return mx.exact_value(izquierda) == 0 and denominador not in (None, 0.0)
    return False


def _a_un_periodo(puntos, periodo) -> tuple[D.Punto, ...]:
    """Each multiple of pi reduced into [0, periodo·pi), duplicates removed."""
    vistos, salida = set(), []
    for p in puntos:
        if p.es_pi and not p.es_expresion:
            p = D.punto_pi(p.coeficiente % periodo)
        elif not p.es_expresion and p.coeficiente == 0:
            p = D.punto_pi(Fraction(0))
        if p.texto() not in vistos:
            vistos.add(p.texto())
            salida.append(p)
    return tuple(sorted(salida, key=lambda p: inequaciones_resolucion._coordenada_de(p)))


def _huecos(expresion: mx.Expr, var: str) -> tuple[tuple[D.Punto, float], ...]:
    """Where the expression does not exist but its value has a limit."""
    try:
        return inequaciones_resolucion.removibles(expresion, var)
    except (UnsupportedError, Exception):
        return ()


def _discontinuidades(expresion: mx.Expr, var: str) -> tuple[D.Punto, ...]:
    """Every point of the domain where the expression does not exist.

    Read through ``inequaciones.puntos_inexistentes``, which is the same reader
    T-13 uses to keep an inexistent point out of the list of zeros. One reader for
    the two jobs that need it: the domain already knows about denominators, poles
    and what each function demands of its argument, and a second implementation
    of that is a second thing to get wrong.
    """
    return inequaciones_resolucion.puntos_inexistentes(expresion, var)


def _asintotas(expresion: mx.Expr, var: str, puntos=None) -> tuple[str, ...]:
    """Vertical, horizontal and oblique asymptotes.

    The vertical ones sit at the points where the function is not defined, and the
    candidates come from the domain, not from the denominators: ``tan(x)`` has no
    denominator at all — its poles live inside the function — and the domain
    already knows where the expression stops existing, which is exactly where a
    vertical asymptote can be. The growth test then confirms that the function
    actually blows up there.

    The horizontal and oblique ones need a limit as ``x`` runs to infinity, and a
    sample at a large ``x`` is not a limit: a sinusoid sampled at ten different
    large values gives ten different «limites», and declaring ``y = 0» because
    one of them was small would be inventing a line out of a coincidence. So those
    come from :mod:`limites`, which computes the ORDER OF GROWTH by arithmetic and
    never samples. ``3*sin(2x)/x`` has ``y = 0`` because its order is −1, and a
    function whose order cannot be established gets no asymptote, which is a real
    answer rather than a shrug.
    """
    vertical: list[str] = []
    for punto in (puntos if puntos is not None else _discontinuidades(expresion, var)):
        centro = _coordenada(punto)
        if _crece_cerca(expresion, var, centro):
            vertical.append(f"x = {punto.texto()}")
    return tuple(sorted(set(vertical) | set(
        L.asintotas_de_horizonte_y_oblicua(expresion, var))))


def _crece_cerca(expresion: mx.Expr, var: str, centro: float) -> bool:
    """Whether the function diverges at ``centro``, judged by how fast it grows.

    A threshold on «large» does not work: at a millionth of a unit the pole of
    ``1/tan`` is a million minus something, and ``> 1e6`` says no while the
    function is plainly unbounded there. The magnitude has no natural scale, so
    the test compares the growth instead — a thousandth of the distance must give
    about a thousand times the height. A function that merely passes near a large
    value gives a ratio of about one and passes nowhere: ``1/tan`` at π/2 is
    cotangent and tends to ZERO there, so it is not a pole at all.
    """
    for lado in (-1.0, 1.0):
        cerca = _valor(expresion, var, centro + lado * 1e-3)
        lejos = _valor(expresion, var, centro + lado * 1e-6)
        if cerca is None or lejos is None:
            return True                     # undefined on one side: a pole
        if abs(lejos) > 100.0 * max(abs(cerca), 1e-300):
            return True
    return False


def _valor(expresion: mx.Expr, var: str, x: float) -> float | None:
    valor = mx.evaluate(expresion, {var: x})
    if valor is None or valor.imag != 0:
        return None
    return valor.real
