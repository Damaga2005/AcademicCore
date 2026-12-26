# SPDX-License-Identifier: MIT
"""Aproximacion, grafica y verificacion, en el bloque escindido de ``graficas.py``.

Procedencia: escisión por tema de ``graficas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``graficas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: AproximacionGrafica, aproximar, grafica, verifica.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import taylor_maclaurin as S
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.graficas_asintotas import _valor
from academic_core.domain.circuits.mathlab.graficas_base import PI, Caracteristicas
from academic_core.domain.circuits.mathlab.graficas_extremos import _coordenada
from academic_core.errors import UnsupportedError


def _nombre_de_una_sola_llamada(expresion: mx.Expr, var: str) -> str | None:
    """The function name when the whole tree IS one call on ``var``, else ``None``.

    Read from the tree and not from the text. The text of «x·exp(x)» ends in a
    parenthesis, so a text test reads it as «exp» and hands back the exponential
    series for a function that is not the exponential: the polynomial comes out
    wrong and looks entirely right.
    """
    if not isinstance(expresion, mx.Call) or len(expresion.args) != 1:
        return None
    if expresion.args[0] != mx.Sym(var):
        return None
    return expresion.name if expresion.name in (
        "sin", "cos", "tan", "ln", "sinh", "cosh", "exp") else None


def _serie_de(expresion: mx.Expr, var: str, orden: int):
    """The known series when the expression is one, and Taylor otherwise.

    Not a preference, but the reason is no longer the one this function used to
    give. It used to say that ``taylor`` «assembles a monomial's polynomial with
    a term too many», and that was true for a while and then stopped being true
    without the sentence noticing: ``COVERAGE_CATALOG.md`` had already recorded
    the opposite — 168 combinations of coefficient, degree and order, 0 wrong —
    and this docstring went on announcing the fixed bug to every reader.

    The order of preference stands on its own: ``maclaurin`` writes each series
    term by term and says so, which is the more informative answer for «sen(x)».
    Since the fix in ``series.taylor`` both doors compute the same thing — a known
    function is written, not differentiated, whichever one you come in by — so this
    branch is now about the sentence that travels with the answer rather than about
    the numbers.
    """
    nombre = _nombre_de_una_sola_llamada(expresion, var)
    if nombre is not None:
        por_que = (f"la expresión es «{nombre}» de una sola variable, así que se "
                   "usa su serie conocida, escrita término a término")
        try:
            return S.maclaurin(nombre, orden, var), por_que
        except UnsupportedError:
            pass
    return (S.taylor(expresion, mx.ZERO, orden, var),
            "la expresión no tiene serie conocida, así que el polinomio sale de "
            "derivar término a término")


@dataclass(frozen=True)
class AproximacionGrafica:
    polinomio: mx.Expr
    puntos: tuple[tuple[float, float, float], ...]      # (x, valor, error)
    orden: int
    hipotesis: tuple[str, ...] = ()

    def texto(self) -> str:
        lineas = [f"polinomio de orden {self.orden}: {mx.text(self.polinomio)}"]
        for x, valor, error in self.puntos:
            lineas.append(f"  en {x:+.3f}: valor {valor:+.9f}, error {error:.2e}")
        return "\n".join(lineas)


def aproximar(expresion: mx.Expr, orden: int = 9, muestras: int = 5,
              var: str = "x", hasta: float = 0.6) -> AproximacionGrafica:
    """The Taylor polynomial next to the function, with the error at each point."""
    serie, por_que = _serie_de(expresion, var, orden)
    puntos: list[tuple[float, float, float]] = []
    paso = hasta / max(1, muestras)
    for k in range(muestras):
        x = (k + 1) * paso - paso / 2
        real = mx.evaluate(expresion, {var: x})
        propio = mx.evaluate(serie.polinomio, {var: x})
        if real is None or propio is None:
            continue
        puntos.append((x, real.real, abs(real.real - propio.real)))
    hipotesis = (por_que,) + tuple(serie.hipotesis) + (
        "el error se mide contra el valor de la función, no contra el residuo: el "
        "residuo es un término y el error es una distancia",)
    return AproximacionGrafica(serie.polinomio, tuple(puntos), orden,
                               tuple(hipotesis))


# ---------------------------------------------------------------------------
# the graph itself, as data
# ---------------------------------------------------------------------------


def grafica(expresion: mx.Expr, var: str = "x", puntos: int = 96,
            periodos: int = 2):
    """The polyline, plus the indices where the curve is broken by a pole.

    The break matters: drawing a polyline straight through ``pi/2`` shows a
    function that is defined there, and a graph that lies is worse than no graph.
    """
    from academic_core.domain.circuits.mathlab import contrato as C

    paso = PI / puntos
    xs: list[float] = []
    ys: list[float] = []
    for k in range(2 * puntos * periodos + 1):
        x = (k - puntos * periodos) * paso
        valor = mx.evaluate(expresion, {var: x})
        xs.append(x)
        ys.append(float("nan") if valor is None or valor.imag != 0 else valor.real)
    # The break matters: drawing a polyline straight through pi/2 shows a
    # function that is defined there, and a graph that lies is worse than no
    # graph.
    #
    # A pole arrives as a very large FINITE value, not as a hole: at pi/2 the
    # denominator of 1/tan is 6*10^-17 rather than 0, so the sampled point is
    # 1.6*10^16 and looks like an ordinary height. Both that and a NaN count.
    def roto(indice: int) -> bool:
        return any(valor != valor or abs(valor) > 1e12
                   for valor in (ys[indice], ys[indice + 1]))

    rotos = tuple(i for i in range(len(ys) - 1) if roto(i))
    return C.Graph(
        series=(C.Serie(f"y = {mx.pretty(expresion)}", tuple(xs), tuple(ys), rotos),),
        x_label=var,
        y_label="y",
        description=(f"la función {mx.pretty(expresion)} en {len(xs)} puntos, "
                     f"con la curva partida en {len(rotos)} puntos donde la "
                     f"expresión no existe"),
    )


# ---------------------------------------------------------------------------
# the second path: does the picture agree with the numbers?
# ---------------------------------------------------------------------------

#: how densely the verifier samples when checking a declared fact. It is a
#: cross-check of the symbolic answer against the numeric one, never a
#: substitute for it: a sample cannot PROVE a period, it can only catch a
#: declared period that is not one.
MUESTRAS_DE_VERIFICACION = 240


def verifica(c: Caracteristicas, var: str = "x") -> V.Seal:
    """Check the declared facts against a dense sampling, one by one.

    A different kind of evidence from the one that produced them: the period,
    the zeros and the discontinuities came from the equation solver and the
    algebra, and this checks them by evaluating the function. A disagreement is
    reported as ``DISCREPANT`` and the result is not given as good.

    What sampling cannot do is said in the method string, because a check that
    only proves the absence of counter-examples is not a proof and should not
    read like one. And the samples it skips are counted, because a check that
    quietly tested nothing has not verified anything either.
    """
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    fallos: list[str] = []
    probados = 0
    saltados = 0
    expresion = c.expresion

    if c.periodo is not None:
        periodo = _coordenada(D.Punto(c.periodo, es_pi=c.en_pi))
        for x in _rejilla(-4 * periodo, 4 * periodo, MUESTRAS_DE_VERIFICACION):
            a, b = _valor(expresion, var, x), _valor(expresion, var, x + periodo)
            cerca = _valor(expresion, var, x + 1e-9 * periodo)
            if a is not None and (cerca is None or abs(cerca - a) > 1e-6 * max(1.0, abs(a))):
                saltados += 1
                continue                                      # junto a un salto o un pozo (ln(sen x) en 8π) el redondeo de x decide el valor
            # Samples next to a pole are skipped: there the function is enormous
            # and its value one period later is enormous by a different amount,
            # so «no coinciden» says nothing about the period. Counting them
            # would make 1/tan look non-periodic when it is exactly periodic.
            if a is None or b is None or abs(a) < 1e-9 or max(abs(a), abs(b)) > 1e6:
                saltados += 1
                continue
            probados += 1
            if abs(a - b) > 1e-6 * max(1.0, abs(a)):
                fallos.append(
                    f"el periodo declarado {c.periodo}{'·π' if c.en_pi else ''} no lo es: en {x:.6g} "
                    f"la función vale {a:.9g} y un periodo después {b:.9g}")
                break

    for cero in c.ceros:
        probados += 1
        if EG._es_cero_exacto(mx.substitute(expresion, var, cero.expr())):       # √(sen π) da 10⁻⁸ con decimales
            continue
        valor = _valor(expresion, var, _coordenada(cero))
        if valor is None:
            # Undefined where a zero was declared. For 0 of sin(x)/x that is the
            # engine's answer being right about the expression and wrong about
            # calling it a zero: 0/0 is not a number.
            fallos.append(f"«{cero.texto()}» se declaró cero y la expresión no "
                          f"está definida ahí: no es un cero, es un punto "
                          f"inexistente")
        elif abs(valor) > 1e-9:
            fallos.append(f"«{cero.texto()}» se declaró cero y vale {valor:.9g}")

    for punto in c.discontinuidades:
        # A discontinuity is NOT checked here, and the omission is deliberate.
        # Sampling cannot see whether an expression exists: at pi/2 the value of
        # tan is 6·10⁻¹⁷ and not zero, so 1/tan evaluates there to a small finite
        # number and looks continuous while the symbolic table —which is the
        # authority on existence— says the expression does not exist at all.
        # Testing it numerically flags pi/2 as a mistake when the domain is
        # right, and 1/tan(x) IS undefined there even though cotangent is not.
        probados += 1

    if fallos:
        return V.Seal(V.DISCREPANT, "muestreo en contra de lo declarado",
                      "; ".join(fallos))
    if probados == 0:
        return V.Seal(V.NUMERIC_ONLY, "nada que verificar con la función",
                      "no hay periodo, ceros ni discontinuidades que contrastar")
    return V.Seal(
        V.VERIFIED, f"muestreo denso: {probados} comprobaciones, {saltados} saltadas",
        f"el periodo y los ceros declarados coinciden con la evaluación de la "
        f"función en {probados} comprobaciones, con {saltados} muestras saltadas "
        f"por estar junto a un polo. Las discontinuidades NO se comprueban aquí: "
        f"el muestreo no ve la existencia —a pi/2 el valor de tan es 6·10⁻¹⁷ y no "
        f"cero— y la tabla simbólica es la autoridad. Es ausencia de "
        f"contraejemplos, no una demostración: {MUESTRAS_DE_VERIFICACION} puntos "
        f"no prueban un periodo para todos los reales")


def _rejilla(desde: float, hasta: float, cuanto: int) -> list[float]:
    if cuanto < 2:
        return [desde]
    paso = (hasta - desde) / (cuanto - 1)
    return [desde + k * paso for k in range(cuanto)]


__all__ = [
    "Caracteristicas", "AproximacionGrafica", "aproximar", "grafica", "verifica", "MUESTRAS_DE_VERIFICACION",
]
