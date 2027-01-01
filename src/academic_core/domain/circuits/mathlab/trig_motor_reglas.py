# SPDX-License-Identifier: MIT
"""Objetivos, metodos y verificadores, en el bloque escindido de ``trig.py``.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``trig.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: reducir_radicales, razones, medio_angulo, medio_angulo_racional, Simplificacion, simplify_ex, simplify, expand, product_to_sum, sum_to_product, reduce_powers, rationalize, half_angle_substitution, sustitucion_domain, chebyshev, multiple_angle, multiple_angle_forms, double_angle_forms, sin_refuso, a_radianes, de_radianes, a_pulgadas, cuadrante, signos_en_cuadrantes, reduccion_por_cuadrantes, simplify_hyperbolic, to_exponential, Objetivo, identities, familias, objetivo, inventario, descripcion, regla.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trig_base import (
    _CON_NOTABLES,
    _IMPARES,
    _NOTABLES,
    _PARES,
    _PERIODO,
    _TWO,
    MAX_PASSES,
    MAX_REWRITE_DEPTH,
    _arg,
    _coef_de_pi,
    _doble,
    _dos_angles,
    _entero,
    _escalar,
    _factores,
    _fn,
    _medio_angulo,
    _num,
    _por_dos,
    _signo,
    _terminos,
    _uno_mas_f,
)
from academic_core.domain.circuits.mathlab.trig_directas import _en_potencias
from academic_core.domain.circuits.mathlab.trig_doble_triple_medio import (
    _r_doble_doblado,
    _r_medio_angulo_doblado,
    _r_medio_angulo_lineal,
    _r_suma_diferencia_inversa,
    _r_triple_doblado,
)
from academic_core.domain.circuits.mathlab.trig_expandir import (
    _REGLAS_EXPANDIR,
    _REGLAS_EXPONENCIAL,
    _REGLAS_HIPERBOLICAS,
)
from academic_core.domain.circuits.mathlab.trig_hiperbolicas import (
    _r_hiberbolicas_cero,
    _r_hiberbolicas_doble_doblado,
    _r_hiberbolicas_inversa,
    _r_hiberbolicas_relaciones,
    _r_inversa_directa,
    _r_invierte,
    _r_unidad,
)
from academic_core.domain.circuits.mathlab.trig_medio_radicales import (
    _REGLAS_RADICALES,
    _REGLAS_SUSTITUCION,
    _r_medio_angulo_racional,
)
from academic_core.domain.circuits.mathlab.trig_pitagoras_razones import (
    _r_pitagoras,
    _r_razones,
    _r_reciprocas,
)


def _valor_notable(nombre: str, k: Fraction) -> mx.Expr | None:
    """The exact value of ``nombre(k·pi)``, or ``None`` when it is not known.

    ``None`` also covers the angles where the function does not exist —
    ``tan(pi/2)``, ``sec(pi/2)``: the engine then leaves the expression alone
    instead of inventing a value, which is what §5.4 asks for.
    """
    valores = _NOTABLES.get(k)
    return None if valores is None else valores[nombre]


# ---------------------------------------------------------------------------
# canonicalisation (applied unconditionally, and not cost-governed)
# ---------------------------------------------------------------------------


def _r_paridad(e: mx.Expr) -> mx.Expr | None:
    """T-03: ``sin(-x) = -sin(x)`` and ``cos(-x) = cos(x)``.

    A negated argument hides the parity behind a quotient, so the sign is taken
    out of the call. This is a canonicalisation and not a reduction — it costs
    one character more — but it has no inverse, which is what makes it safe.
    """
    if not (isinstance(e, mx.Call) and len(e.args) == 1):
        return None
    if not isinstance(e.args[0], mx.Neg):
        return None
    if e.name in _IMPARES:
        return mx.Neg(mx.Call(e.name, (e.args[0].arg,)))
    if e.name in _PARES:
        return mx.Call(e.name, (e.args[0].arg,))
    return None


def _r_signo_fuera(e: mx.Expr) -> mx.Expr | None:
    """``(-u)^n`` → ``u^n`` or ``-(u^n)``: the sign belongs outside the power.

    Without this the Pythagorean and reciprocal rules below would never see a
    ``sin`` under a ``sin(-x)`` that arrived as ``(-sin(x))`` squared.
    """
    if not (isinstance(e, mx.Pow) and isinstance(e.base, mx.Neg)):
        return None
    n = _entero(e.exponent)
    if n is None:
        return None
    if n % 2 == 0:
        return mx.Pow(e.base.arg, e.exponent)
    return mx.Neg(mx.Pow(e.base.arg, e.exponent))


_NORMALIZACIONES: tuple[tuple[str, str, object], ...] = (
    ("paridad",
     "el signo se saca de la función: sin(-x) = -sin(x) y cos(-x) = cos(x), "
     "porque un argumento negativo esconde la paridad detrás de un cociente",
     _r_paridad),
    ("signo_fuera_potencia",
     "el signo de una potencia se escribe fuera: (-sin(x))² es sin(x)², y así "
     "las reglas pitagóricas ven un seno y no una negación de un seno",
     _r_signo_fuera),
)


def _reconstruir(e: mx.Expr, hijo) -> mx.Expr:
    """Rebuild ``e`` after mapping every child through ``hijo``.

    The two canonicalisations are applied here and nowhere else, so they hold for
    every node of the tree instead of only for the one being rewritten.
    """
    if isinstance(e, mx.Neg):
        arg = hijo(e.arg)
        # A negation in front of a negation cancels, so the inner one goes: that
        # is what lets a rule see through ``-(-f)``. Returning ``arg`` unchanged
        # kept only ONE of the two signs, which made ``-(-8)`` come back as ``-8``
        # and turned ``3 + -(-8)`` into ``3 - 8`` — the simplifier was changing the
        # value of the expression, which is the one thing it may never do.
        return arg.arg if isinstance(arg, mx.Neg) else mx.Neg(arg)
    if isinstance(e, mx.Pow):
        base, exponente = hijo(e.base), hijo(e.exponent)
        signo = _r_signo_fuera(mx.Pow(base, exponente))
        return mx.Pow(base, exponente) if signo is None else signo
    if isinstance(e, mx.Call):
        argumentos = tuple(hijo(a) for a in e.args)
        llamada = mx.Call(e.name, argumentos)
        paridad = _r_paridad(llamada)
        return llamada if paridad is None else paridad
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(hijo(e.left), hijo(e.right))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, hijo(e.radicand))
    if isinstance(e, mx.Integral):
        return mx.Integral(hijo(e.integrand), e.var, e.lower, e.upper)
    if isinstance(e, mx.Limit):
        return mx.Limit(hijo(e.expr), e.var, e.point, e.side)
    if isinstance(e, mx.Sum):
        return mx.Sum(hijo(e.body), e.var, e.lower, e.upper)
    if isinstance(e, mx.Derivative):
        return mx.Derivative(hijo(e.expr), e.var, e.order)
    return e


# ---------------------------------------------------------------------------
# T-03 and T-21: what the argument itself says
# ---------------------------------------------------------------------------


def _TABLA_ARGUMENTO() -> dict[tuple[str, Fraction], object]:
    """``(función, k·pi)`` → construction, for an argument written ``k·pi + s·u``.

    ``s`` is the sign of the summand that is not a multiple of ``pi`` and ``u``
    its body, so a single row per quadrant covers both signs: ``sin(pi - u)`` and
    ``sin(pi + u)`` are the same identity read with ``s = -1`` and ``s = 1``.
    Every identity here holds for an arbitrary real ``u``, never only for a
    principal value — the difference between a true identity and a false one.
    """
    return {
        ("sin", Fraction(0)): lambda s, u: _signo(s, _fn("sin", u)),
        ("sin", Fraction(1, 2)): lambda s, u: _fn("cos", u),
        ("sin", Fraction(1)): lambda s, u: _signo(-s, _fn("sin", u)),
        ("sin", Fraction(3, 2)): lambda s, u: _signo(-s, _fn("cos", u)),
        ("cos", Fraction(0)): lambda s, u: _fn("cos", u),
        ("cos", Fraction(1, 2)): lambda s, u: _signo(-s, _fn("sin", u)),
        ("cos", Fraction(1)): lambda s, u: mx.Neg(_fn("cos", u)),
        ("cos", Fraction(3, 2)): lambda s, u: _signo(s, _fn("sin", u)),
        ("tan", Fraction(0)): lambda s, u: _signo(s, _fn("tan", u)),
        ("tan", Fraction(1, 2)): lambda s, u: _signo(-s, _fn("cot", u)),
        ("cot", Fraction(0)): lambda s, u: _signo(s, _fn("cot", u)),
        ("cot", Fraction(1, 2)): lambda s, u: _signo(-s, _fn("tan", u)),
    }


_TABLA = _TABLA_ARGUMENTO()


def _r_reducir_argumento(e: mx.Expr) -> mx.Expr | None:
    """Periodicity, opposite, supplementary and complementary angles (T-03)."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1 and e.name in _PERIODO):
        return None
    k, resto = Fraction(0), []
    for signo, termino in _terminos(e.args[0]):
        coeficiente = _coef_de_pi(termino)
        if coeficiente is not None:
            k += signo * coeficiente
        elif isinstance(termino, mx.Neg):
            resto.append((-signo, termino.arg))
        else:
            resto.append((signo, termino))
    if len(resto) != 1:
        return None  # nothing to fold, or an argument that is not a sum of angles
    regla = _TABLA.get((e.name, k % _PERIODO[e.name]))
    return None if regla is None else regla(resto[0][0], resto[0][1])


def _r_valores_unitarios(e: mx.Expr) -> mx.Expr | None:
    """``exp(0) = 1`` and ``ln(1) = 0``: the two the arithmetic hides.

    Not the notable angles, and not a table: these are the values that make a
    coefficient collapse when a derivative is evaluated at the origin. Without
    them the Taylor series of ``exp(x)`` carries ``1/exp(0)`` in every coefficient,
    which is correct and unreadable, and ``1/exp(0)`` is not obviously 1 to anyone
    reading the polynomial.
    """
    if not isinstance(e, mx.Call) or len(e.args) != 1:
        return None
    valor = mx.exact_value(e.args[0])
    if valor is None:
        return None
    if e.name == "exp" and valor == 0:
        return mx.ONE
    if e.name in ("ln", "log") and valor == 1:
        return mx.ZERO
    if e.name == "exp":
        return e
    return None


def _r_valores_notables(e: mx.Expr) -> mx.Expr | None:
    """T-21: the exact value at a notable angle, or nothing at all."""
    if not (isinstance(e, mx.Call) and len(e.args) == 1 and e.name in _CON_NOTABLES):
        return None
    k = _coef_de_pi(e.args[0])
    if k is None and e.args[0] == mx.ZERO:
        # A bare 0 is 0*pi and the table has that entry. Without it sin(0),
        # cos(0) and tan(0) came back unevaluated while sin(pi) came back as 0,
        # which is the same table read two ways with two different answers.
        k = Fraction(0)
    if k is None:
        return None
    k, signo = _al_angulo_notable(k, e.name)
    valor = _valor_notable(e.name, k)
    if valor is None or signo > 0:
        return valor
    return _con_signo(valor)


def _con_signo(valor: mx.Expr) -> mx.Expr:
    """Negate by flipping the scalar, not by wrapping the whole expression.

    The objectives are monotone in node count, so returning ``Neg(v)`` for a value
    ``v`` of ``n`` nodes produces ``n + 1`` and is rejected as «not an
    improvement» — which silently discarded the sign and gave ``sin(7*pi/6)`` as
    ``+1/2``. Flipping the coefficient instead gives back the same number of nodes
    and the right value.
    """
    if isinstance(valor, mx.Num):
        return mx.Num(-valor.value)
    if isinstance(valor, mx.Mul) and isinstance(valor.left, mx.Num):
        return mx.Mul(mx.Num(-valor.left.value), valor.right)
    return mx.Neg(valor)


#: which functions change sign under the reflection ``f(2*pi - u) = -f(u)``.
#: Cosine is even about ``2*pi`` and sine is not, and reading one table for both is
#: how ``cos(3*pi/2)`` comes back as ``cos(3*pi/2)`` while ``sin(pi)`` comes back
#: as 0.
_REFLEJA_CON_SIGNO = frozenset({"sin", "tan", "cot"})


def _al_angulo_notable(k: Fraction, nombre: str) -> tuple[Fraction, int]:
    """Fold a multiple of ``pi`` into the range the table covers.

    Returns the folded coefficient and a sign to apply. The table holds 0 through
    ``pi``; the circle does not stop there, and ``cos(4*pi/3) = -1/2`` is as
    ordinary a value as ``cos(2*pi/3)``.

    The sign is the function's, not the angle's: ``sin(2*pi - u)`` is ``-sin u``
    while ``cos(2*pi - u)`` is ``cos u``. Asking the angle which functions reflect
    gives an answer about neither.
    """
    k = k % Fraction(2)
    if k <= 1:
        return k, 1
    return Fraction(2) - k, (-1 if nombre in _REFLEJA_CON_SIGNO else 1)


def reducir_radicales(expr: mx.Expr, *, max_passes: int = MAX_PASSES
                      ) -> Simplificacion:
    """Square roots of rationals reduced, and nothing else touched.

    An objective apart because it makes the expression LONGER while making it
    readable, and :func:`simplify` is not allowed to do that — its rules may only be
    strictly cheaper or strictly dearer (§5.5b). The solver calls this one, on the
    way to publishing a root; ``simplificar`` never does.
    """
    resultado, pasos = _bucle(expr, _REGLAS_RADICALES, reducir=False,
                             max_passes=max_passes)
    return Simplificacion(resultado, tuple(dict.fromkeys(pasos)))


_REGLAS_RAZONES: tuple[tuple[str, str, object], ...] = (
    ("razones_de_un_mismo_argumento",
     "sen/tg = cos, cos/sec = cos\u00b2, tg/sen = 1/cos, sec/cos = 1/cos\u00b2 y "
     "cos\u00b7cosec = cotg: la misma relaci\u00f3n de "
     "tg = sen/cos le\u00edda por los dos lados, en forma de cociente y de producto. "
     "Donde vale es dentro del dominio del cociente: en un polo de tg, cos(x) s\u00ed "
     "est\u00e1 definida y la igualdad no vale (§5.7)",
     _r_razones),
)


def razones(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> Simplificacion:
    """The reciprocal-of-one-argument identities, and only those.

    Separate from :func:`simplify` because they change where the expression exists.
    ``sen(x)/tg(x)`` and ``cos(x)`` agree wherever both are defined and disagree
    everywhere else, and a simplifier that quietly merged them would make the
    domain of an inequality wrong without saying anything.
    """
    resultado, pasos = _bucle(expr, _REGLAS_RAZONES, reducir=False,
                             max_passes=max_passes)
    return Simplificacion(resultado, tuple(dict.fromkeys(pasos)))


def _r_medio_angulo_lineal_perdiendo_dominio(e: mx.Expr) -> mx.Expr | None:
    """``(1∓cos x)/sen x = tg(x/2)``: más barato, y con un agujero que se tapa.

    These two are strictly cheaper (7 nodes and 19 characters become 4 and 8), so
    §5.5b would accept them in the default simplification — and did, on the first
    attempt. They are not there now, because they change the domain:

    - ``(1−cos x)/sen x`` is undefined wherever ``sen x = 0``, that is at every
      multiple of ``pi``. ``tg(x/2)`` is undefined only at the ODD ones. So the
      rewrite gains ``x = 0`` and ``x = 2·pi``, where the original does not exist.
    - ``(1+cos x)/sen x`` has the same holes at every multiple, and
      ``cotg(x/2)`` has them only at the EVEN ones, so it gains ``x = pi``.

    A domain that gains points is the dangerous direction and the one a solver
    feels: the answer comes out with a solution at a point where the expression
    cannot even be evaluated. So this is an objective of its own, and its step says
    so (§5.7).

    Direction ``reducir=True``, because these get cheaper. They are not in the same
    loop as :func:`_r_medio_angulo_racional`, which gets more expensive: mixing the
    two directions in one loop is what makes it non-terminating, and §5.5b exists
    precisely because that failure is easy to reach and hard to see.
    """
    if not isinstance(e, mx.Div):
        return None
    pareja = _uno_mas_f(e.left, "cos")
    if pareja is None:
        return None
    u = _arg(e.right, "sin")
    if u is None or u != pareja[0]:
        return None
    return _fn("tan" if pareja[1] < 0 else "cot", _medio_angulo(u))


#: Its own objective because it changes the domain, which is not a question of
#: cost. ``simplify`` is what the solvers read, and the solvers turn a domain into
#: a solution set.
_REGLAS_MEDIO_ANGULO: tuple[tuple[str, str, object], ...] = (
    ("medio_angulo_tapa_un_hueco",
     "(1\u2213cos x)/sen x es tg(x/2) y (1+cos x)/sen x es cotg(x/2): m\u00e1s barato "
     "(7 nodos y 19 caracteres por 4 y 8), pero NO conservan el dominio. El "
     "original no existe en todos los m\u00faltiplos de pi y el nuevo solo en los "
     "impares, as\u00ed que gana x=0 y x=2\u00b7pi. Un agujero que se tapa se "
     "convierte en una soluci\u00f3n falsa, y por eso no va en la simplificaci\u00f3n "
     "por defecto (T-07, \u00a75.7)",
     _r_medio_angulo_lineal_perdiendo_dominio),
)


def medio_angulo(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> Simplificacion:
    """``(1∓cos x)/sen x`` as a half-angle, which is cheaper and loses a hole.

    Separate from :func:`simplify` because of WHAT it changes, not because of what
    it costs: the result is defined at points where the original is not, and the
    step says which ones (§5.7).
    """
    resultado, pasos = _bucle(expr, _REGLAS_MEDIO_ANGULO, reducir=True,
                             max_passes=max_passes)
    return Simplificacion(resultado, tuple(dict.fromkeys(pasos)))


#: Its own objective because it is not cheaper, and §5.5b only lets the default
#: simplification go down. The direction of the loop is what guarantees that each
#: one ends, so a family that goes up needs a loop that goes up.
_REGLAS_MEDIO_ANGULO_RACIONAL: tuple[tuple[str, str, object], ...] = (
    ("medio_angulo_racional",
     "cos/(1+sen) y (1-sen)/cos son (1-tg(x/2))/(1+tg(x/2)), y 1/(1\u00b1sen) es "
     "(1\u2213sen)/cos\u00b2: racionalizar el denominador con el medio \u00e1ngulo. Son "
     "M\u00c1S caras (7 nodos y 19 caracteres por 13 y 29), as\u00ed que no van en la "
     "simplificaci\u00f3n por defecto. Conservan el dominio: donde 1/(1+sen) no existe, "
     "cos tampoco, y (1-sen)/cos\u00b2 tampoco (T-07)",
     _r_medio_angulo_racional),
)


def medio_angulo_racional(expr: mx.Expr, *,
                          max_passes: int = MAX_PASSES) -> Simplificacion:
    """The half-angle identities that rationalise a denominator, and only those.

    Separate from :func:`simplify` because they make the expression LONGER, and
    §5.5b asks that a family only ever move in one direction: that is what makes
    the loop terminate. These are asked for when the next step needs a rational
    function of ``t = tg(x/2)``, not by default.
    """
    resultado, pasos = _bucle(expr, _REGLAS_MEDIO_ANGULO_RACIONAL, reducir=False,
                             max_passes=max_passes)
    return Simplificacion(resultado, tuple(dict.fromkeys(pasos)))


# ---------------------------------------------------------------------------
# T-08 product to sum
# ---------------------------------------------------------------------------


def _r_producto_a_suma(e: mx.Expr) -> mx.Expr | None:
    if not isinstance(e, mx.Mul):
        return None
    coeficiente, factores = _factores(e)
    if coeficiente != 1 or len(factores) != 2:
        return None
    a, b = factores
    if not (isinstance(a, mx.Call) and isinstance(b, mx.Call)):
        return None
    if a.name not in {"sin", "cos"} or b.name not in {"sin", "cos"}:
        return None
    u, v = a.args[0], b.args[0]
    if (a.name, b.name) == ("sin", "sin"):
        # sin(u)·sin(v) = (cos(u-v) - cos(u+v)) / 2
        numerador = mx.Sub(_fn("cos", mx.Sub(u, v)), _fn("cos", mx.Add(u, v)))
    elif (a.name, b.name) == ("cos", "cos"):
        # cos(u)·cos(v) = (cos(u-v) + cos(u+v)) / 2
        numerador = mx.Add(_fn("cos", mx.Sub(u, v)), _fn("cos", mx.Add(u, v)))
    elif a.name == "sin":  # sin(u)·cos(v) = (sin(u+v) + sin(u-v)) / 2
        numerador = mx.Add(_fn("sin", mx.Add(u, v)), _fn("sin", mx.Sub(u, v)))
    else:  # cos(u)·sin(v) = (sin(u+v) - sin(u-v)) / 2
        numerador = mx.Sub(_fn("sin", mx.Add(u, v)), _fn("sin", mx.Sub(u, v)))
    return mx.Div(numerador, _TWO)


_REGLAS_PRODUCTO: tuple[tuple[str, str, object], ...] = (
    ("producto_a_suma",
     "sin·sin, cos·cos y sin·cos se escriben como suma o resta de senos o "
     "cosenos: es la forma que suma integrales y que deja cancelar (§5.5b)",
     _r_producto_a_suma),
)


# ---------------------------------------------------------------------------
# T-09 sum to product
# ---------------------------------------------------------------------------


def _r_suma_a_producto(e: mx.Expr) -> mx.Expr | None:
    if not isinstance(e, (mx.Add, mx.Sub)):
        return None
    izquierda, derecha = e.left, e.right
    suma = isinstance(e, mx.Add)
    a, b = _arg(izquierda, "sin"), _arg(derecha, "sin")
    if a is not None and b is not None:
        semisuma, semiresta = _dos_angles(a, b)
        if suma:  # sin(u)+sin(v) = 2·sin((u+v)/2)·cos((u-v)/2)
            return _por_dos(_fn("sin", semisuma), _fn("cos", semiresta))
        return _por_dos(_fn("cos", semisuma), _fn("sin", semiresta))
    a, b = _arg(izquierda, "cos"), _arg(derecha, "cos")
    if a is not None and b is not None:
        semisuma, semiresta = _dos_angles(a, b)
        if suma:  # cos(u)+cos(v) = 2·cos((u+v)/2)·cos((u-v)/2)
            return _por_dos(_fn("cos", semisuma), _fn("cos", semiresta))
        # cos(u)-cos(v) = -2·sin((u+v)/2)·sin((u-v)/2)
        return mx.Neg(_por_dos(_fn("sin", semisuma), _fn("sin", semiresta)))
    return None


_REGLAS_SUMA: tuple[tuple[str, str, object], ...] = (
    ("suma_a_producto",
     "sin±sin y cos±cos se factorizan en un producto de la semisuma y la "
     "semiresta, que es la forma en que una integral por partes avanza",
     _r_suma_a_producto),
)


# ---------------------------------------------------------------------------
# T-10 reduction of powers
# ---------------------------------------------------------------------------


def _medio_angulo_cuadrado(nombre: str, x: mx.Expr) -> mx.Expr:
    """``sin²x`` and ``cos²x`` in terms of ``cos(2x)``."""
    coseno = _fn("cos", _doble(x))
    if nombre == "sin":
        return mx.Div(mx.Sub(mx.ONE, coseno), _TWO)
    return mx.Div(mx.Add(mx.ONE, coseno), _TWO)


def _potencia_reducida(nombre: str, x: mx.Expr, n: int) -> mx.Expr:
    """``f(x)^n`` with every power of ``f`` below one, in factorised form."""
    if n == 1:
        return _fn(nombre, x)
    if n == 2:
        return _medio_angulo_cuadrado(nombre, x)
    if n % 2 == 1:
        return mx.Mul(_fn(nombre, x), _potencia_reducida(nombre, x, n - 1))
    return mx.Mul(_potencia_reducida(nombre, x, n // 2),
                  _potencia_reducida(nombre, x, n // 2))


def _r_reducir_potencias(e: mx.Expr) -> mx.Expr | None:
    if not isinstance(e, mx.Pow):
        return None
    n = _entero(e.exponent)
    if n is None or n < 2:
        return None
    u, nombre = _arg(e.base, "sin"), "sin"
    if u is None:
        u, nombre = _arg(e.base, "cos"), "cos"
    return None if u is None else _potencia_reducida(nombre, u, n)


_REGLAS_POTENCIAS: tuple[tuple[str, str, object], ...] = (
    ("reduccion_potencias",
     "sin², cos² y sus potencias superiores se bajan a cos(2x): es la única "
     "forma en que una potencia par se integra sin factorizar primero (§5.5b)",
     _r_reducir_potencias),
)


_REGLAS: tuple[tuple[str, str, object], ...] = (
    ("reduccion_argumento",
     "el argumento se baja a un cuadrante: periodicidad, ángulos opuestos, "
     "suplementarios y complementarios salen de una sola tabla en lugar de una "
     "regla por signo, y así ninguno de ellos depende de un ángulo principal",
     _r_reducir_argumento),
    ("valores_notables",
     "en un ángulo notable el valor exacto es un racional o una raíz, y una "
     "expresión exacta vale más que un decimal (§5.1)",
     _r_valores_notables),
    ("pitagoras",
     "sin²+cos² = 1 y sus formas despejadas se reconocen por la estructura de "
     "la suma o la resta, nunca por evaluación numérica",
     _r_pitagoras),
    ("reciprocas",
     "tan = sin/cos, y sec, csc y cot son recíprocas: una sola familia cubre "
     "las seis formas en que la misma relación puede escribirse",
     _r_reciprocas),
    ("doble_doblado",
     "1-2·sin², 2·cos²-1, cos²-sin² y 2·sin·cos son el ángulo doble escrito al "
     "revés, así que volver a cos(2x) o sin(2x) sí reduce",
     _r_doble_doblado),
    ("suma_diferencia_inversa",
     "sin·cos + cos·sin es un sin(a+b) disfrazado: reconocerlo quita dos "
     "productos, que es lo que T-04 pide en sentido inverso",
     _r_suma_diferencia_inversa),
    ("unidad",
     "el factor 1 se pliega: sin él el resultado se mostraría como «x·1», que "
     "es cierto y aun así está mal escrito (§5.1)",
     _r_unidad),
    ("triple_doblado",
     "3·sin − 4·sin³ y 4·cos³ − 3·cos son el ángulo triple escrito en potencias: "
     "reconocerlo lo reduce, al revés de lo que hace el desarrollo (T-06)",
     _r_triple_doblado),
    ("medio_angulo_doblado",
     "(1∓cos x)/2 y (1∓cos x)/(1±cos x) son el medio ángulo al cuadrado: al "
     "cuadrado no hay problema de signo, y sin cuadrado sí lo habría (T-07)",
     _r_medio_angulo_doblado),
    ("medio_angulo_lineal",
     "sen/(1+cos) y (1∓cos)/sen son tg(x/2), y con el signo cambiado cotg(x/2): "
     "son más baratas, 7 nodos y 19 caracteres por 4 y 8, así que van en la "
     "simplificación por defecto. Conservan el dominio: tg(x/2) tampoco existe "
     "en π (T-07)",
     _r_medio_angulo_lineal),
    ("hiperbolicas_relaciones",
     "cosh²−sinh²=1 y 1−tanh²=sech² son las de T-02 con un signo cambiado; las "
     "recíprocas y los cocientes se reconocen igual que en el caso circular",
     _r_hiberbolicas_relaciones),
    ("hiperbolicas_doble_doblado",
     "cosh²+sinh² y 2·sinh·cosh son el ángulo doble hiperbólico al revés: "
     "plegarlos vuelve a cosh(2x) y sinh(2x), que sí reduce (T-14)",
     _r_hiberbolicas_doble_doblado),
    ("hiperbolicas_inversa",
     "sinh(asinh(x)) = x sin condición de intervalo, porque las hiperbólicas son "
     "inyectivas en toda la recta: es justo lo que en el caso circular falla (T-11)",
     _r_hiberbolicas_inversa),
    ("hiperbolicas_cero",
     "en el origen el valor exacto se conoce: sinh(0)=0, cosh(0)=1, tanh(0)=0, "
     "y un decimal no mejora nada (T-21, §5.1)",
     _r_hiberbolicas_cero),
    ("valores_unitarios",
     "exp(0) = 1 y ln(1) = 0: los dos valores que el origen esconde, y sin los "
     "que un coeficiente de Taylor se queda escrito como 1/exp(0) (T-19)",
     _r_valores_unitarios),
    ("inversa_directa",
     "sin(arcsen(u)) = u es cierta allí donde está definida, sin condición de "
     "rama: al revés, arcsen(sen x) = x NO lo es, y ese caso se rehúsa (T-11)",
     _r_inversa_directa),
    ("invierte",
     "1/(1/u) se desenrolla a u: es la forma que aparece en cuanto una recíproca "
     "se escribe larga, y sin esto el solucionador no ve la estructura (T-12)",
     _r_invierte),
)


def _coste(e: mx.Expr) -> tuple[int, int]:
    """``(nodos, longitud del texto canónico)``: a well-founded size measure."""
    nodos, pila = 0, [e]
    while pila:
        actual = pila.pop()
        nodos += 1
        if isinstance(actual, mx.Neg):
            pila.append(actual.arg)
        elif isinstance(actual, mx.Pow):
            pila.extend((actual.base, actual.exponent))
        elif isinstance(actual, mx.Call):
            pila.extend(actual.args)
        elif isinstance(actual, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            pila.extend((actual.left, actual.right))
        elif isinstance(actual, mx.Root):
            pila.append(actual.radicand)
    return nodos, len(mx.text(e))


def _mejor_rewrite(e: mx.Expr, registro, reducir: bool
                   ) -> tuple[mx.Expr | None, str]:
    """The best rewrite ``e`` admits, strictly in ``registro``'s direction."""
    mejor, familia, coste = None, "", None
    for nombre, _por_que, aplicar in registro:
        candidato = aplicar(e)
        if candidato is None or candidato == e:
            continue
        nuevo = _coste(candidato)
        if coste is None or ((nuevo < coste) if reducir else (nuevo > coste)):
            mejor, familia, coste = candidato, nombre, nuevo
    return mejor, familia


def _visita(e: mx.Expr, registro, reducir: bool, pasos: list[str],
            profundidad: int = 0) -> mx.Expr:
    """Reduce bottom-up: the children are canonicalised and reduced first.

    Working upwards is what lets ``x·(sin(x)² + cos(x)²)`` reach ``x``: the
    Pythagorean rule matches at the inner sum, not at the outer product.
    """
    if isinstance(e, (mx.Num, mx.Sym, mx.Const)):
        return e
    if profundidad > MAX_REWRITE_DEPTH:
        raise mx.invalid(
            "EXPRESSION_LIMIT",
            f"expresión de más de {MAX_REWRITE_DEPTH} niveles: el motor no la "
            "recorre entera y no va a adivinar el resultado")

    def hijo(child: mx.Expr) -> mx.Expr:
        return _visita(child, registro, reducir, pasos, profundidad + 1)

    actual = _reconstruir(e, hijo)
    candidato, familia = _mejor_rewrite(actual, registro, reducir)
    if candidato is None:
        return actual
    pasos.append(familia)
    return candidato


def _bucle(e: mx.Expr, registro, *, reducir: bool,
           max_passes: int) -> tuple[mx.Expr, list[str]]:
    pasos: list[str] = []
    actual = e
    for _pase in range(max_passes):
        siguiente = _visita(actual, registro, reducir, pasos)
        if siguiente == actual:
            break
        actual = siguiente
    return actual, pasos


@dataclass(frozen=True)
class Simplificacion:
    """A reduced expression and the families that fired (T-22 trazabilidad)."""

    expresion: mx.Expr
    familias: tuple[str, ...]


_NOMBRES_TRIG_MOTOR = frozenset({
    "sin", "cos", "tan", "cot", "sec", "csc",
    "asin", "acos", "atan", "acot", "asec", "acsc",
    "sinh", "cosh", "tanh", "coth", "sech", "csch",
    "asinh", "acosh", "atanh", "acoth", "asech", "acsch",
    "exp", "ln", "log",
})


def _hay_que_visitar(e: mx.Expr) -> bool:
    """Sin trigonometría también importan dos cosas: un doble signo, ``-(-8)``, y un árbol más hondo de lo que el motor recorre."""
    pila = [(e, 0)]
    while pila:
        n, hondo = pila.pop()
        if hondo > MAX_REWRITE_DEPTH or isinstance(n, mx.Neg) and isinstance(n.arg, mx.Neg):
            return True
        hijos = n.args if isinstance(n, mx.Call) else [getattr(n, c) for c in ("left", "right", "base", "exponent", "arg", "radicand") if isinstance(getattr(n, c, None), mx.Expr)]
        pila.extend((h, hondo + 1) for h in hijos)
    return False


def _tiene_trig(e: mx.Expr) -> bool:
    """Devuelve True solo si ``e`` contiene alguna llamada trig/hiperbólica/exp/log."""
    pila = [e]
    while pila:
        n = pila.pop()
        t = type(n)
        if t is mx.Call:
            if n.name in _NOMBRES_TRIG_MOTOR:
                return True
            pila.extend(n.args)
        elif t is mx.Add or t is mx.Sub or t is mx.Mul or t is mx.Div:
            pila.append(n.left)
            pila.append(n.right)
        elif t is mx.Pow:
            pila.append(n.base)
            pila.append(n.exponent)
        elif t is mx.Neg:
            pila.append(n.arg)
        elif t is mx.Root:
            pila.append(n.radicand)
    return False


import functools


@functools.lru_cache(maxsize=4096)
def simplify_ex(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> Simplificacion:
    """:func:`simplify` plus the families it used, for the step log (§5.2)."""
    if not _tiene_trig(expr) and not _hay_que_visitar(expr):
        return Simplificacion(expr, ())
    resultado, pasos = _bucle(expr, _REGLAS, reducir=True, max_passes=max_passes)
    return Simplificacion(resultado, tuple(dict.fromkeys(pasos)))


def simplify(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """Reduce an expression using only the exact rules that make it cheaper."""
    return simplify_ex(expr, max_passes=max_passes).expresion


def expand(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """Write the sum/difference and double-angle identities out (T-04, T-05)."""
    return _bucle(expr, _REGLAS_EXPANDIR, reducir=False, max_passes=max_passes)[0]


def product_to_sum(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """``sin·sin``, ``cos·cos`` and ``sin·cos`` as sums (T-08)."""
    return _bucle(expr, _REGLAS_PRODUCTO, reducir=False, max_passes=max_passes)[0]


def sum_to_product(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """``sin±sin`` and ``cos±cos`` as products (T-09)."""
    return _bucle(expr, _REGLAS_SUMA, reducir=False, max_passes=max_passes)[0]


def reduce_powers(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """Reduce the powers of ``sin`` and ``cos`` to first powers (T-10)."""
    return _bucle(expr, _REGLAS_POTENCIAS, reducir=False, max_passes=max_passes)[0]


def rationalize(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """Write every angle through ``t = tan(x/2)``, turning the expression rational.

    A separate objective on purpose — see :data:`_REGLAS_SUSTITUCION`. The result
    is only equal to the original where ``cos(x/2) ≠ 0``, and :func:`sustitucion_domain`
    says so.
    """
    return _bucle(expr, _REGLAS_SUSTITUCION, reducir=False, max_passes=max_passes)[0]


def half_angle_substitution(x: mx.Expr) -> mx.Expr:
    """``t = sin(x)/(1+cos(x)) = (1−cos(x))/sin(x)``, the *inverse* of the change.

    T-07 asks for the substitution and its rationalisation. This is the way back:
    it is what turns a rational function of ``t`` into the original trigonometric
    expression, and it is valid where ``sin(x) ≠ 0``.
    """
    seno = _fn("sin", x)
    coseno = _fn("cos", x)
    return mx.Div(seno, mx.Add(mx.ONE, coseno))


def sustitucion_domain() -> str:
    """The hypothesis of ``t = tan(x/2)``, which T-07 and §5.7 both require."""
    return ("cos(x/2) ≠ 0, es decir x ≠ (2k+1)·pi; fuera de ese conjunto la "
            "sustitución no está definida aunque la expresión original sí lo esté")


def chebyshev(n: int, t: mx.Expr) -> mx.Expr:
    """``T_n(t)``, the Chebyshev polynomial of the first kind (T-06).

    ``cos(n·arccos(t)) = T_n(t)``. It is built with the three-term recurrence
    ``T_{n+1} = 2·t·T_n − T_{n−1}`` rather than from a closed formula, because
    the recurrence is the one that stays exact and cheap for large ``n``.
    """
    if n < 0:
        raise ValueError("el índice de Chebyshev no puede ser negativo")
    anterior, actual = mx.ONE, t
    for _k in range(1, n):
        anterior, actual = actual, mx.Sub(_escalar(mx.Mul(t, actual), 2), anterior)
    return actual


def multiple_angle(nombre: str, x: mx.Expr, n: int, *,
                   forma: str = "potencias") -> mx.Expr:
    """``sin(n·x)``, ``cos(n·x)`` or ``tan(n·x)`` in exact closed form (T-06).

    Three forms, because T-06 asks for them all and because the useful one is
    decided by the next step and not here (§5.5b):

    - ``"potencias"`` — the binomial expansion in ``sin(x)`` and ``cos(x)``,
      which is what ``expand`` applies for ``n = 3``;
    - ``"dobles"`` — the recursion ``2(n·x) = n·x + n·x``, the cheap way to any
      power of two;
    - ``"chebyshev"`` — only for the cosine, ``T_n(cos(x))``, which is the form
      that expands in *one* variable.
    """
    if n < 1:
        raise ValueError("el múltiplo tiene que ser un entero positivo")
    if nombre not in {"sin", "cos", "tan"}:
        raise ValueError(f"«{nombre}» no tiene ángulo múltiple")
    if forma == "potencias":
        return _fn(nombre, mx.Mul(_num(n), x)) if nombre == "tan" \
            else _en_potencias(nombre, x, n)
    if forma == "dobles":
        return _fn(nombre, mx.Mul(_num(n), x))
    if forma == "chebyshev":
        if nombre != "cos":
            raise ValueError("la forma de Chebyshev solo existe para el coseno")
        return chebyshev(n, _fn("cos", x))
    raise ValueError(f"forma de ángulo múltiple desconocida: {forma}")


def multiple_angle_forms(nombre: str, x: mx.Expr, n: int) -> tuple[mx.Expr, ...]:
    """Every exact form of the multiple angle, offered rather than chosen."""
    principal = _fn(nombre, mx.Mul(_num(n), x))
    if nombre == "cos":
        return (principal, _en_potencias("cos", x, n), chebyshev(n, _fn("cos", x)))
    if nombre == "sin":
        return (principal, _en_potencias("sin", x, n))
    return (principal,)


def double_angle_forms(nombre: str, x: mx.Expr) -> tuple[mx.Expr, ...]:
    """The main forms of the double angle of T-05, all of them exact.

    They are returned rather than chosen: which one helps depends on whether the
    next step is a derivative, an integral or a proof, and that is not the
    engine's decision to make (§5.5b).
    """
    if nombre not in {"sin", "cos", "tan"}:
        raise ValueError(f"«{nombre}» no tiene ángulo doble")
    if nombre == "sin":
        return (_fn("sin", _doble(x)), _por_dos(_fn("sin", x), _fn("cos", x)))
    if nombre == "tan":
        return (_fn("tan", _doble(x)),
                mx.Div(_escalar(_fn("tan", x), 2),
                       mx.Sub(mx.ONE, mx.Pow(_fn("tan", x), _num(2)))))
    return (
        _fn("cos", _doble(x)),
        mx.Sub(mx.Pow(_fn("cos", x), _num(2)), mx.Pow(_fn("sin", x), _num(2))),
        mx.Sub(mx.ONE, _escalar(mx.Pow(_fn("sin", x), _num(2)), 2)),
    )


# ---------------------------------------------------------------------------
# inventory (§5.5b: every family has to justify itself, in writing)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# T-01: units of angle, and the quadrant an angle lands in
# ---------------------------------------------------------------------------


#: how many radians one unit of each measure is worth. A quarter turn is pi/2
#: whatever you count it in, and every other conversion is that times a rational.
POR_RADIAN = {
    "rad": Fraction(1),
    "grad": Fraction(1, 200),       # a full turn is 400
    "turn": Fraction(1, 2),         # a full turn is 2
    "deg": Fraction(1, 180),        # a full turn is 360
}


def sin_refuso(mensaje: str):
    from academic_core.errors import UnsupportedError

    return UnsupportedError(f"NO_RULE: {mensaje}")


def a_radianes(valor: Fraction, unidad: str = "rad") -> Fraction:
    """``valor`` in ``unidad`` expressed in radians, exactly.

    Degrees are a *measure*, not a different function: ``sen(30°)`` is
    ``sen(pi/6)``. Keeping the conversion in the same rational arithmetic as the
    rest of the engine is what makes ``sen(30°)`` come out as ``1/2`` instead of
    ``0.49999999999999994``.
    """
    factor = POR_RADIAN.get(unidad)
    if factor is None:
        raise sin_refuso(
            f"unidad de ángulo desconocida: «{unidad}». Las que hay son "
            f"{', '.join(sorted(POR_RADIAN))} (§5.4)")
    return Fraction(valor) * factor


def de_radianes(valor: Fraction, unidad: str = "rad") -> Fraction:
    """The inverse of :func:`a_radianes`."""
    factor = POR_RADIAN.get(unidad)
    if factor is None:
        raise sin_refuso(
            f"unidad de ángulo desconocida: «{unidad}». Las que hay son "
            f"{', '.join(sorted(POR_RADIAN))} (§5.4)")
    return Fraction(valor) / factor


def a_pulgadas(valor: Fraction, unidad: str = "rad") -> Fraction:
    """A turn in the given unit, as the denominator of the fraction it produces.

    Written as a function because «cuadrantes» is a third way of saying it and a
    table per unit per name is a table that will be inconsistent somewhere.
    """
    return de_radianes(Fraction(2), unidad)


def cuadrante(k: Fraction) -> int:
    """Which quadrant ``k·pi`` falls in, ``1`` to ``4``, with the axes handled.

    The axes are the awkward part and they are not a corner case: ``0``, ``pi/2``,
    ``pi``, ``3·pi/2`` are the four angles a sign chart is full of, and a quadrant
    function that returns 4 for ``2·pi`` or 1 for ``0`` is worse than none.
    """
    resto = k % Fraction(2)
    if resto in (Fraction(0), Fraction(1, 2), Fraction(1), Fraction(3, 2)):
        raise sin_refuso(
            f"{_como_texto_pi(resto)} está en un eje, no en un cuadrante: los ejes "
            "no tienen cuadrante, y devolver uno en su lugar daría un signo "
            "falso (§5.4)")
    if resto < Fraction(1, 2):
        return 1
    if resto < 1:
        return 2
    if resto < Fraction(3, 2):
        return 3
    return 4


def signos_en_cuadrantes(k: Fraction) -> tuple[str, str]:
    """``(signo del seno, signo del coseno)`` for the quadrant ``k·pi`` is in.

    Returned as strings rather than as ``+1``/``-1`` because they are for reading
    next to a quadrant diagram, and ``«-»`` is what belongs there.
    """
    donde = cuadrante(k)
    seno = "+" if donde in (1, 2) else "-"
    coseno = "+" if donde in (1, 4) else "-"
    del k
    return seno, coseno


def _como_texto_pi(k: Fraction) -> str:
    return "0" if k == 0 else (
        "pi" if k == 1 else f"{k}·pi")


def reduccion_por_cuadrantes(expresion: mx.Expr, var: str = "x") -> mx.Expr:
    """Fold the argument of any trig call into a quadrant, keeping the sign.

    A reduction that drops the sign is the classic error: ``sen(200°)`` is
    ``-sen(20°)`` and not ``sen(20°)``. The sign is put where the term reader looks
    for it rather than wrapped around the whole expression, because the objectives
    are monotone in node count and a wrapper would be rejected as «not an
    improvement» — which is how the sign goes missing without any error.
    """
    def hijo(e: mx.Expr) -> mx.Expr:
        if isinstance(e, mx.Call) and len(e.args) == 1 and e.name in _CON_NOTABLES:
            k = _coef_de_pi(e.args[0])
            if k is None:
                return e
            plegado, signo = _al_angulo_notable(k, e.name)
            # The offset is added and then *re-read*: when the whole argument is a
            # multiple of pi the result is emitted as that multiple, rather than
            # as «200*pi/180 + (-2/9)*pi», which is the same angle written so that
            # nobody can see it.
            # The argument is normalised FIRST: inside a sum, the rational normal
            # form turns «200*pi/180» into an atom, so adding the offset to the
            # raw text leaves «200*pi/180 + (-2/9)*pi» — the right angle, written
            # so that nobody can see it.
            arg = _simplifica_argumento(e.args[0], var)
            sumado = mx.Add(arg, _medio_pi(2 * (plegado - k)))
            base = (_medio_pi(2 * plegado) if _coef_de_pi(sumado) is not None
                    else _simplifica_argumento(sumado, var))
            if signo < 0:
                return mx.Neg(mx.Call(e.name, (base,)))
            return mx.Call(e.name, (base,))
        return e

    # The root is a call too, and _reconstruir only visits children — so the top
    # node is passed through the same handler first. Without that the function
    # did nothing at all on a bare «sin(200°)», which is the case it exists for.
    raiz = hijo(expresion)
    return _reconstruir(raiz, hijo)


def _simplifica_argumento(e: mx.Expr, var: str) -> mx.Expr:
    """``200°`` → ``20°``: the subtraction is exact, not numerical.

    The rational normal form is what folds ``3·pi/2 + pi/2`` into ``2·pi``; the
    trigonometry has nothing to say about it and must not be asked.
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    del var
    try:
        q = P.as_poly(e)
    except Exception:
        return e
    return P.to_expr(q) if q is not None else e


def _medio_pi(n: Fraction) -> mx.Expr:
    """``n/2 · pi``, reduced to the plain multiple when n is even."""
    if n.denominator == 1 and n % 2 == 0:
        coeficiente = Fraction(n // 2)
        return mx.Mul(mx.Num(coeficiente), mx.PI)
    return mx.Mul(mx.Num(Fraction(n, 2)), mx.PI)


def simplify_hyperbolic(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """The sum, difference and double angle of the hyperbolic functions (T-14)."""
    return _bucle(expr, _REGLAS_HIPERBOLICAS, reducir=False,
                  max_passes=max_passes)[0]


def to_exponential(expr: mx.Expr, *, max_passes: int = MAX_PASSES) -> mx.Expr:
    """``sinh`` and ``cosh`` written with ``e`` (T-14, conexión exponencial)."""
    return _bucle(expr, _REGLAS_EXPONENCIAL, reducir=False, max_passes=max_passes)[0]


#: the «por qué este método» of every objective (§5.5b), written once so the
#: inventory, the trajectory and the docs read the same sentence.
METODO_SIMPLIFICAR = (
    "sólo se aceptan reescrituras estrictamente más baratas por (nodos, texto "
    "canónico). Esa medida está bien fundada, así que cada objetivo termina y su "
    "resultado es punto fijo por construcción: mezclar las dos direcciones en un "
    "mismo bucle no puede, porque sen(2x) se desarrolla a 2·sen(x)·cos(x) y vuelve "
    "a colapsarse")
METODO_EXPANDIR = (
    "las tres formas de cos(2x) se OFRECEN y no se eligen. Elegir la que produce "
    "menos nodos es correcto en un contrato de coste y falso en una respuesta a "
    "un estudiante, que tiene tres respuestas posibles y necesita verlas")
METODO_PRODUCTO = (
    "sen·sen, cos·cos y sen·cos se escriben como sumas, que es lo que hace "
    "integrables y sumables los productos de igual argumento")
METODO_SUMA = (
    "sen±sen y cos±cos se escriben como productos, que es lo que revela el "
    "argumento medio y el factor doble que las originaron")
METODO_POTENCIAS = (
    "las potencias de seno y coseno se bajan a primera, porque un polinomio en "
    "coseno es integrable y sen(x)^10 no lo es sin reducirlo antes")
METODO_SUSTITUCION = (
    "todo ángulo pasa por t = tg(x/2) y la expresión se vuelve racional. Es un "
    "objetivo aparte y no una simplificación porque el resultado sólo vale donde "
    "cos(x/2) != 0, y sustituccion_domain() lo dice")
METODO_HIPERBOLICAS = (
    "suma, diferencia y ángulo doble de las hiperbólicas: no salen de las "
    "circulares por un cambio de signo, sino porque e^x crece y eso es otra cosa")
METODO_EXPONENCIAL = (
    "senh y cosh se escriben con e. Es la conexión que las dos familias "
    "comparten y la que hace que la suma de senh sea un producto de exponenciales")
METODO_DERIVAR = (
    "se derivan las funciones de la familia con su cadena y su regla de "
    "cuociente, y cada una lleva su dominio declarado. Un ejemplo sin dominio no "
    "es un ejemplo: se aplica donde la derivada no existe")
METODO_INTEGRAR = (
    "se busca una primitiva término a término por la técnica que corresponde a "
    "cada integrando, y se comprueba DESPUÉS derivando la respuesta. La "
    "comprobación no es opcional: es lo único que distingue una integral de un "
    "integrando")
METODO_COMPLEJOS = (
    "el número complejo se guarda como SUS DOS PARTES REALES y la ley de pareo "
    "(a+bi)(c+di) = (ac-bd) + (ad+bc)i es donde vive el -1. La unidad imaginaria "
    "es un token de escritura y no una expresión, y por eso i·i = -1 no es la "
    "ley del anillo aplicada a i")
METODO_FASORES = (
    "una senoide se resume en amplitud, frecuencia y fase, que es la forma con la "
    "que el circuito trabaja. La convención de fase se declara y se comprueba "
    "contra el contrato de CIRCUITS_LAB, porque dos laboratorios que usan la "
    "misma palabra pueden no usar la misma convención")

METODO_DEMOSTRAR = (
    "una identidad se demuestra por forma normal exacta (texto, polinomio, función "
    "racional) y, si eso no basta, se lleva AL MISMO objetivo cada miembro con "
    "reescrituras acotadas. Los puntos numéricos nunca demuestran: sólo "
    "refutan o dejan la igualdad como «sin prueba exacta»")
METODO_RESOLVER = (
    "una ecuación trigonométrica se reduce a la forma elemental que el resolvedor "
    "de T-12 sabe invertir (seno, coseno o tangente de un argumento afín), y cada "
    "solución se devuelve como familia con su periodo, no como una lista finita")

VERIFICA_REESCRITURA = (
    "cada reescritura se vuelve a comprobar por camino numérico con puntos "
    "sembrados, más un control negativo: sin él la comprobación pasaría "
    "igual si el verificador no comparase nada")
VERIFICA_SIMPLIFICAR = (
    "por camino numérico con puntos sembrados, y además contra la propiedad "
    "de que simplificar nunca agranda: un objetivo que sólo acepta reescrituras "
    "más baratas no puede devolver algo peor")
VERIFICA_DERIVAR = (
    "se vuelve a derivar la respuesta y se compara con la original; y el camino "
    "numérico mide la sensibilidad, porque el seno de un argumento grande ya no "
    "tiene dígitos fiables aunque la entrada sea exacta")
VERIFICA_INTEGRAR = (
    "se deriva la primitiva devuelta y se compara con el integrando. Es el mismo "
    "criterio de T-22, y la única comprobación que de verdad importa aquí")
VERIFICA_COMPLEJOS = (
    "Euler y De Moivre se comprueban por su propia definición en números "
    "complejos, y la búsqueda de ramas se compara con el logaritmo complejo")
VERIFICA_FASORES = (
    "el contrato de fase se comprueba contra el de CIRCUITS_LAB, y la suma de "
    "fasores contra la suma de las senoidales que los originaron")

VERIFICA_DEMOSTRAR = (
    "la demostración exacta se contrasta con un camino numérico independiente de "
    "puntos sembrados, más un control negativo: una igualdad falsa tiene que ser "
    "rechazada, o la comprobación no compara nada")
VERIFICA_RESOLVER = (
    "cada familia se sustituye en la ecuación original (no en la reducida), y las "
    "soluciones espurias se descartan por esa sustitución")

#: the three complex counterparts, which is what this objective actually maps.
COMPLEJOS_POR_FUNCION = ("sin", "cos", "tan")


def _metodo_derivar(expresion: mx.Expr, var: str = "x") -> mx.Expr:
    """The objective the calculator calls; the method lives in ``derive_mv``."""
    from academic_core.domain.circuits.mathlab import derive_mv

    return derive_mv.differentiate(expresion, var)


def _metodo_integrar(expresion: mx.Expr, var: str = "x"):
    """The primitive; the method itself lives in ``symbolic.integrate``.

    The expression travels through ``mvexpr`` ↔ ``symbolic.expr`` because the
    integrator was written against the other tree, and a conversion hidden here
    is a conversion nobody will look at twice.
    """
    from academic_core.domain.circuits.symbolic import integrate as simbolico

    primitiva, _fuera = simbolico.integrate(mx.to_symbolic(expresion), var,
                                            simbolico.StepLog())
    return mx.from_symbolic(primitiva)


def _metodo_complejos(nombre: str, z):
    """``sen``, ``cos`` or ``tan`` as complex functions of a ``Complejo``.

    Not «the complex version of an arbitrary expression»: the objective is the
    correspondence itself, and extending it to a general real expression is a
    separate and much larger problem that this does not pretend to solve.
    """
    from academic_core.domain.circuits.mathlab import numeros_complejos_base

    tabla = {"sin": numeros_complejos_base.seno, "cos": numeros_complejos_base.coseno, "tan": numeros_complejos_base.tangente}
    if nombre not in tabla:
        raise sin_refuso(
            f"«{nombre}» no tiene contrapartida en el plano complejo por aquí; "
            f"sí la tienen {', '.join(COMPLEJOS_POR_FUNCION)}")
    return tabla[nombre](z)


def _metodo_fasores(amplitud, fase=0, frecuencia=None):
    """The ``fasores`` objective on its own natural arguments."""
    from academic_core.domain.circuits.mathlab import fasores as F

    return F.de_senoidal(amplitud, fase, frecuencia)


def _metodo_demostrar(a: mx.Expr, b: mx.Expr):
    """``(demostrada, método, detalle)`` for ``a = b``; ``demostrada`` only if exact.

    Exact normal forms first; failing that, both sides go through the bounded
    simplifier and the normal forms are compared again. A numeric agreement is
    deliberately NOT a proof and is reported as such by the caller.
    """
    from academic_core.domain.circuits.mathlab import verify as V

    igual, metodo, detalle = V.check_equivalence(a, b)
    if igual:
        return True, metodo, detalle
    sa, sb = simplify(a), simplify(b)
    igual, metodo, detalle = V.check_equivalence(sa, sb)
    if igual:
        return True, f"{metodo} tras simplificar", detalle
    return False, "", "ninguna forma normal común, ni tras simplificar"


def _metodo_resolver(ecuacion: str, var: str = "x"):
    """The families of solutions; the solver itself lives in ``ecuaciones``."""
    from academic_core.domain.circuits.mathlab import ecuaciones as E

    return E.resolver(ecuacion, var)


@dataclass(frozen=True)
class Objetivo:
    """One thing the engine is asked to do, with its method written down.

    Two kinds, and the difference is not cosmetic:

    * a **REWRITE** objective (``simplificar``, ``expandir`` …) fires rules on
      subexpressions and its answer is another expression, so it carries a
      non-empty ``registro`` of families.
    * a **TRANSFORMATION** objective (``derivar``, ``integrar``, ``complejos``,
      ``fasores``) maps an expression to something of a different KIND — a
      derivative, a primitive, a complex number, a phasor. It has no families
      because it rewrites nothing, and what it owes instead is a written
      ``porque`` and a ``verifica`` naming the second path.

    The first kind was alone in the registry for a while and the other four lived
    in the modules that need them, which meant the engine could not say what it
    could do: an objective you cannot enumerate is one you cannot promise. They
    are declared here now, with the discipline the first eight already had.
    """

    nombre: str
    metodo: object
    porque: str
    verifica: str
    #: the raw ``(familia, por_que, aplicar)`` rules, empty for a transformation.
    #: Held rather than reduced to names so the inventory cannot drift from the
    #: registry: a family is advertised exactly when a rule is here.
    registro: tuple = ()
    #: where the method itself lives. Written down so that «the engine can do
    #: it» and «the engine knows how it does it» are the same claim.
    procede_de: str = "trig.py"

    @property
    def familias(self) -> tuple[str, ...]:
        return tuple(nombre for nombre, _, _ in self.registro)

    @property
    def es_reescritura(self) -> bool:
        return bool(self.registro)


#: objective name → its declaration. ``simplificar`` is what the calculator calls.
OBJETIVOS: dict[str, Objetivo] = {
    "simplificar": Objetivo("simplificar", simplify_ex, METODO_SIMPLIFICAR,
                            VERIFICA_SIMPLIFICAR, _REGLAS),
    "expandir": Objetivo("expandir", expand, METODO_EXPANDIR,
                         VERIFICA_REESCRITURA, _REGLAS_EXPANDIR),
    "producto_a_suma": Objetivo("producto_a_suma", product_to_sum,
                                METODO_PRODUCTO, VERIFICA_REESCRITURA,
                                _REGLAS_PRODUCTO),
    "suma_a_producto": Objetivo("suma_a_producto", sum_to_product, METODO_SUMA,
                                VERIFICA_REESCRITURA, _REGLAS_SUMA),
    "potencias": Objetivo("potencias", reduce_powers, METODO_POTENCIAS,
                          VERIFICA_REESCRITURA, _REGLAS_POTENCIAS),
    "sustitucion_universal": Objetivo("sustitucion_universal", rationalize,
                                      METODO_SUSTITUCION, VERIFICA_REESCRITURA,
                                      _REGLAS_SUSTITUCION),
    "hiperbolicas": Objetivo("hiperbolicas", simplify_hyperbolic,
                             METODO_HIPERBOLICAS, VERIFICA_REESCRITURA,
                             _REGLAS_HIPERBOLICAS),
    "exponencial": Objetivo("exponencial", to_exponential, METODO_EXPONENCIAL,
                            VERIFICA_REESCRITURA, _REGLAS_EXPONENCIAL),
    # --- the four that used to live in the modules that need them (T-20) -----
    "derivar": Objetivo("derivar", _metodo_derivar, METODO_DERIVAR,
                        VERIFICA_DERIVAR, (), "mathlab/derive_mv.py"),
    "integrar": Objetivo("integrar", _metodo_integrar, METODO_INTEGRAR,
                         VERIFICA_INTEGRAR, (), "symbolic/integrate.py"),
    "complejos": Objetivo("complejos", _metodo_complejos, METODO_COMPLEJOS,
                          VERIFICA_COMPLEJOS, (), "mathlab/complejos.py"),
    "fasores": Objetivo("fasores", _metodo_fasores, METODO_FASORES,
                        VERIFICA_FASORES, (), "mathlab/fasores.py"),
    # --- the two the spec names and the registry lacked (T-20) ---------------
    "demostrar": Objetivo("demostrar", _metodo_demostrar, METODO_DEMOSTRAR,
                          VERIFICA_DEMOSTRAR, (), "mathlab/verify.py"),
    "resolver": Objetivo("resolver", _metodo_resolver, METODO_RESOLVER,
                         VERIFICA_RESOLVER, (), "mathlab/ecuaciones.py"),
}


def identities() -> tuple[str, ...]:
    """Every trigonometric family that really has a rule behind it.

    It is derived from the registries, never written by hand, so a family cannot
    be advertised here while its rules are missing.
    """
    return tuple(nombre for nombre, _, _ in _NORMALIZACIONES) + tuple(
        familia for objetivo in OBJETIVOS.values()
        for familia in objetivo.familias)


def _registros():
    """The canonicalisations plus every objective's registry, in order."""
    return (_NORMALIZACIONES,
            *(o.registro for o in OBJETIVOS.values() if o.registro))


def familias(objetivo: str) -> tuple[str, ...]:
    """The families one objective uses, for the step log.

    Empty for the four transformation objectives, which rewrite nothing. That is
    the honest answer and not a hole in the inventory: what those owe instead is
    their ``verifica``, and it is declared just as the families are.
    """
    return OBJETIVOS[objetivo].familias


def objetivo(nombre: str) -> Objetivo:
    """The declaration of one objective, with its method and its second path."""
    return OBJETIVOS[nombre]


def inventario() -> tuple[tuple[str, str, str, str, bool], ...]:
    """``(nombre, porque, verifica, procede_de, es_reescritura)`` for each.

    What the calculator writes into the trajectory when an operation runs, so the
    student is told which method produced the answer and how it was checked,
    instead of being shown a formula and nothing else (§5.2, §5.5b).
    """
    return tuple((o.nombre, o.porque, o.verifica, o.procede_de, o.es_reescritura)
                 for o in OBJETIVOS.values())


def descripcion(nombre: str) -> str:
    """The «por qué este método» of a family, as §5.5b requires it written down."""
    for registro in _registros():
        for familia, por_que, _ in registro:
            if familia == nombre:
                return por_que
    raise KeyError(f"familia trigonométrica desconocida: {nombre}")


def regla(nombre: str):
    """The callable behind a family, so an inventory entry can be audited."""
    for registro in _registros():
        for familia, _por_que, aplicar in registro:
            if familia == nombre:
                return aplicar
    raise KeyError(f"familia trigonométrica desconocida: {nombre}")
