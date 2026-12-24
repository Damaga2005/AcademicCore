# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``inequaciones.py``.

Procedencia: escisión por tema de ``inequaciones.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``inequaciones_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-13, inecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: sin_refuso, Solucion.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import trig
from academic_core.errors import UnsupportedError

MUESTRAS_POR_HUECO = 3

def _cambia_de_signo(e: mx.Expr, var: str) -> bool:
    """Whether ``e`` changes sign anywhere in a period, poles aside.

    A continuous function with no zero cannot change sign, so a change is PROOF
    that a zero exists. That is all it claims: it cannot say where. It is the one
    independent check available before writing «no hay ceros», and without it an
    empty family list from the equation solver reads as a fact about the FUNCTION
    when it is a fact about the SOLVER.

    `cos(x)^3 > 1` passes the same test — and there «no hay soluciones» is the
    truth — so this does not turn every unknown into a refusal. It only stops the
    opposite mistake.
    """
    periodo = D.periodo_minimo(e, var)
    if periodo is None:
        return False
    paso = float(periodo) * math.pi / 96
    anterior = 0
    hubo = False
    for i in range(1, 97):
        valor = mx.evaluate(e, {var: i * paso})
        if valor is None or abs(valor.imag) > 1e-9 or abs(valor.real) > 1e12:
            continue                     # a pole says nothing about the sign
        signo = 0 if abs(valor.real) < 1e-12 else (1 if valor.real > 0 else -1)
        if hubo and signo and signo != anterior:
            return True
        if signo:
            hubo = True
            anterior = signo
    return False


def sin_refuso(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"NO_RULE: {mensaje}")


# ---------------------------------------------------------------------------
# the answer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Solucion:
    """A periodic solution set: one period, plus how it repeats.

    ``puntos`` is only ever filled for ``=``, where the answer is a set of isolated
    points rather than intervals. It exists because an equation has no interior:
    a sign chart describes the gaps *between* critical points, and for ``=`` there
    are no gaps to describe, only the points themselves.
    """

    conjunto: D.Conjunto
    periodo: Fraction | None
    operador: str
    hipotesis: tuple[str, ...] = ()
    avisos: tuple[str, ...] = ()
    puntos: tuple[D.Punto, ...] = ()

    def texto(self) -> str:
        if self.puntos:
            base = ", ".join(f"{p.texto()}" for p in self.puntos)
            base = f"x = {base}"
        elif self.conjunto.vacio:
            return "no hay soluciones"
        else:
            base = self.conjunto.texto()
        if self.periodo is None:
            return base
        return f"{base}   y se repite cada {self.periodo}·pi"

    @property
    def vacia(self) -> bool:
        return not self.puntos and self.conjunto.vacio

    def contiene(self, coeficiente_pi: Fraction) -> bool:
        """Whether ``coeficiente_pi * pi`` is in the solution, inside one period.

        Reduced modulo the period, because the answer SAYS it repeats every
        ``periodo·pi``: ``0·pi`` and ``periodo·pi`` are the same point, and a set
        that puts one inside and the other outside is not a solution of anything.
        The chart works on ``[0, periodo]``, so the closure of the right end is
        read as well — one point, two spellings, one answer.
        """
        punto = D.punto_pi(coeficiente_pi)
        if self.periodo is not None and self.periodo != 0:
            punto = D.punto_pi(punto.coeficiente % self.periodo)
        if punto in self.puntos or self.conjunto.contiene(punto):
            return True
        if punto.coeficiente == 0 and self.periodo is not None and self.periodo != 0:
            cierre = D.punto_pi(self.periodo)
            return cierre in self.puntos or self.conjunto.contiene(cierre)
        return False


def _fn(nombre: str, arg: mx.Expr) -> mx.Expr:
    return mx.Call(nombre, (arg,))


def _coeficiente_pi(e: mx.Expr) -> Fraction | None:
    """The coefficient of ``pi`` in ``e``, or ``None`` when it is not one.

    A single reader for both jobs the module has: placing a solution value inside
    the period, and turning it into a point of the chart. Having one reader is not
    tidiness — it is the reason ``0`` cannot be understood in one place and
    forgotten in the other, which is how ``tan(x) >= 0`` lost the endpoint where it
    equals zero.

    The sign is read through ``trig._terminos`` rather than ``trig._factores``,
    because ``_factores`` does not look inside a ``Neg``: a value written ``-pi/2``
    would come back as ``None`` and the chart would lose one of the two zeros of
    ``cos(x)``.
    """
    return trig._multiplo_de_pi(e)


def _dentro_del_periodo(base: mx.Expr, periodo=2) -> mx.Expr | None:
    """Reduce a solution value into ``[0, 2pi)``, or into one ``periodo`` (in units of ``pi``) when it is longer: ``sin(x/2)`` takes ``4pi``.

    ``None`` when the value is not a multiple of ``pi``: an ``asin(c)`` cannot be
    shifted by ``2k*pi`` without evaluating it, and the caller has to know that
    rather than assume it.
    """
    coeficiente = _coeficiente_pi(base)
    return mx.Mul(mx.Num(coeficiente % max(2, periodo)), mx.PI) if coeficiente is not None else None


def _a_punto(e: mx.Expr) -> D.Punto | None:
    """A solution value as a point: a multiple of pi, or an exact expression.

    The second form is what a value like ``arcsen(1/3)`` is. It used to come back
    as ``None`` and take the whole answer down with it — ``cosec(x)^2 > 9`` was
    refused with «no se saben los ceros» by an engine whose own equation solver had
    already written ``arcsen(1/3)`` down. Refusing to PLACE a point is not the
    same as not knowing it, and only the second one is a real gap.
    """
    coeficiente = _coeficiente_pi(e)
    if coeficiente is not None:
        return D.punto_pi(coeficiente)
    if not mx.depends(e, "x"):
        return D.Punto(expresion=e)
    return None


def _cumple(signo: float, operador: str) -> bool:
    if operador in (">", ">="):
        return signo > 0
    if operador in ("<", "<="):
        return signo < 0
    return abs(signo) < 1e-9


def _separa(texto: str) -> tuple[str, str, str]:
    """Split on the comparison operator, longest match first."""
    for operador in (">=", "<=", "=", ">", "<"):
        if operador in texto:
            izquierda, _, derecha = texto.partition(operador)
            if not izquierda.strip() or not derecha.strip():
                raise sin_refuso(f"uno de los dos lados de «{operador}» está vacío")
            return operador, izquierda.strip(), derecha.strip()
    raise sin_refuso(
        "falta el signo de comparación: la desigualdad tiene que venir como "
        "«sen(x) > 1/2» (admitidos >, <, >=, <= y =)")


def _parse(texto: str, var: str) -> mx.Expr:
    try:
        return mx.parse(texto)
    except Exception as exc:
        raise sin_refuso(f"no se pudo interpretar «{texto}»: {exc}") from exc


def _metodo() -> tuple[str, ...]:
    return (
        "se recorre un solo periodo y se repite: la solución es periódica y "
        "enumerarla sería infinito (§5.5b)",
        "el signo en cada hueco se decide numéricamente, lo cual es una prueba y "
        "no una aproximación: una función continua sin ceros ni polos en un hueco "
        "no puede cambiar de signo dentro de él",
    )
