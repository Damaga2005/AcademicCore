# SPDX-License-Identifier: MIT
"""Sustitucion universal y polinomio trigonometrico, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _a_racional_en_u, _cuadrado_elimina_una_funcion, _caso_sustitucion_universal, _valor_de_la_raiz, _caso_polinomio.
"""

from __future__ import annotations


from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import trig
from academic_core.domain.circuits.mathlab.ecuaciones_base import (
    Familia,
    _arccoseno_exacto,
    _simplifica_base,
    _soluciones_coseno,
    _soluciones_seno,
    _soluciones_tangente,
    _trasladar,
)
from academic_core.domain.circuits.mathlab.ecuaciones_raices import (
    _como_polinomio,
    _deduplica,
    _raices_reales,
)
from academic_core.domain.circuits.mathlab.ecuaciones_verificacion import (
    _comprobar,
    _evaluar,
    _pitagoras_para,
    _publica_si_el_punto_existe,
)


def _a_racional_en_u(e: mx.Expr, var: str):
    """``e`` as a rational function of ``u = tg(x/2)``, or ``None``.

    The substitution that makes every trigonometric expression rational, written
    down here rather than taken from :mod:`trig` because the solver needs the
    DIRECTION \u2014 from ``x`` to ``u`` \u2014 and the module only had the way back.

    **The argument has to BE the unknown.** ``sen(2x)`` is not ``2u/(1+u^2)``: that
    table entry is ``sen(v)`` for ``v = x``, and reading ``2x`` as an affine ``v`` is
    the same mistake :func:`_como_polinomio` used to make \u2014 substituting a function by
    its name without looking at what is inside. It answered
    ``cos(x) + cos(2x) = 0`` with ``2*arctg(1)``, and at ``x = pi/2`` the left side is
    ``-1``.

    A multiple angle is handled BEFORE this, by writing it in powers of the same
    function, so ``cos(2x)`` is never still a ``cos(2x)`` by the time the substitution
    looks at it.
    """
    from academic_core.domain.circuits.mathlab import expresiones_ast

    u = expresiones_ast.Sym("u")
    u2 = expresiones_ast.Pow(u, expresiones_ast.Num(2))
    uno_mas = expresiones_ast.Add(expresiones_ast.Num(1), u2)
    tabla = {
        "sin": expresiones_ast.Div(expresiones_ast.Mul(expresiones_ast.Num(2), u), uno_mas),
        "cos": expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Num(1), u2), uno_mas),
        "tan": expresiones_ast.Div(expresiones_ast.Mul(expresiones_ast.Num(2), u), expresiones_ast.Sub(expresiones_ast.Num(1), u2)),
    }

    def baja(nodo: mx.Expr) -> mx.Expr:
        if isinstance(nodo, mx.Call) and len(nodo.args) == 1 \
                and nodo.name in tabla:
            if not (isinstance(nodo.args[0], mx.Sym)
                    and nodo.args[0].name == var):
                return nodo
            return tabla[nodo.name]
        if isinstance(nodo, mx.Call):
            return expresiones_ast.Call(nodo.name, tuple(baja(a) for a in nodo.args))
        if isinstance(nodo, mx.Neg):
            return expresiones_ast.Neg(baja(nodo.arg))
        if isinstance(nodo, mx.Pow):
            return expresiones_ast.Pow(baja(nodo.base), baja(nodo.exponent))
        if isinstance(nodo, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(nodo)(baja(nodo.left), baja(nodo.right))
        return nodo

    ratio = P.as_ratio(baja(e), "u")
    if ratio is None or ratio.is_constant_ratio():
        return None
    # `u` has to be the only variable left. `sen(x) = x` becomes `2u/(1+u^2) = x`,
    # and a rational function of `u` AND `x` is not a polynomial in `u`, so without
    # this the case would claim to solve it and then answer with the roots of a
    # polynomial in the wrong variable.
    if P.real_variables(ratio.numerator) - {"u"} \
            or P.real_variables(ratio.denominator) - {"u"}:
        return None
    if P.atoms_of(ratio.numerator) or P.atoms_of(ratio.denominator):
        # A division that is not by a constant becomes an ATOM, and an atom is a
        # variable this case cannot see the value of. `degree_in` then counts the
        # exponent of the `u^2` buried inside the atom and reports «degree 2», the
        # quadratic formula runs on a fraction, and the roots come out as `0/0`.
        return None
    return ratio


def _cuadrado_elimina_una_funcion(f: mx.Expr, var: str):
    """``sen(x) + sen(2x) = 1`` as a CUBIC, by squaring once.

    The universal substitution makes this equation a quintic in ``t = tg(x/2)``, and a
    quintic has no solution by radicals. **That is an artefact of the SUBSTITUTION,
    not of the equation**: ``t = tg(x/2)`` sends a point to infinity and the degree
    that comes with it is not the equation's degree.

    The other way round it is a cubic. ``sen x + 2sen x cos x = 1`` is
    ``sen x (1 + 2cos x) = 1``, so ``sen x = 1/(1 + 2cos x)``, and squaring once with
    ``sen²x = 1 - cos²x`` gives

    ``1 = (1 - c²)(1 + 2c)²``  ->  ``c * (4c³ + 4c² - 3c - 4) = 0``

    a cubic, which Cardano closes. So the equation that looked unsolvable is
    solvable, and the way to see it is that the quintic was never the problem.

    **Squaring ADDS solutions**, and that is not a detail: every root of the squared
    equation is a candidate and only some of them satisfy the original. So each one
    is checked against ``f`` at the angles that give that cosine, and only the ones
    that annul it are published. The check is numerical on purpose — it answers «does
    this candidate actually work?», which is not another piece of algebra.
    """
    polinomio = P.as_poly(f)
    if not polinomio:
        return None
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    texto_sen = mvexpr_presentacion.text(expresiones_ast.Call("sin", (expresiones_ast.Sym(var),)))
    texto_cos = mvexpr_presentacion.text(expresiones_ast.Call("cos", (expresiones_ast.Sym(var),)))
    # `atoms_of` gives the atom NAMES \u2014 with the `@` prefix the monomial keys carry \u2014
    # so both are read from there rather than rebuilt, and rebuilding them is how the
    # comparison below failed on the first try with an empty set.
    nombres = P.atoms_of(polinomio)
    if len(nombres) != 2:
        return None
    texto_sen = next((a for a in nombres if a.endswith("sin(x)")), None)
    texto_cos = next((a for a in nombres if a.endswith("cos(x)")), None)
    if texto_sen is None or texto_cos is None:
        return None                    # not one sine and one cosine of the unknown
    # `atoms_of` gives the names WITHOUT the `@` that the monomial keys carry, so the
    # two have to be in the same shape before anything is compared. Rebuilding the
    # names from scratch failed on the first try for exactly that reason: an empty
    # match reads exactly like a refusal.
    if not texto_sen.startswith("@"):
        texto_sen = "@" + texto_sen
    if not texto_cos.startswith("@"):
        texto_cos = "@" + texto_cos

    def desglose(monomio):
        """``(exponent of sen, [exponents of cos])``, or ``None`` for a third atom."""
        exponente_sen, del_cos = 0, []
        for nombre_atomo, exponente in monomio:
            if nombre_atomo == texto_sen:
                exponente_sen += exponente
            elif nombre_atomo == texto_cos:
                del_cos.append(exponente)
            else:
                return None
        return exponente_sen, del_cos

    def en_c(del_cos: list[int]):
        producto = expresiones_ast.Num(1)
        for exponente in del_cos:
            producto = expresiones_ast.Mul(producto, expresiones_ast.Pow(expresiones_ast.Sym("c"), expresiones_ast.Num(exponente)))
        return producto

    coeficiente_sen, coeficiente_resto = expresiones_ast.Num(0), expresiones_ast.Num(0)
    for monomio, coeficiente in polinomio.items():
        partes = desglose(monomio)
        if partes is None:
            return None
        exponente_sen, del_cos = partes
        if exponente_sen > 1:
            return None                # `sen` is not linear: it cannot be isolated
        # A term with no `cos` factor contributes its coefficient ALONE, and that is
        # an ADD and not a multiplication: `1*sen` is the `1` of `(1 + 2cos u)`.
        # Losing it dropped `(1 + 2c)²` out of the square, and what came out was a
        # quartic with no real roots where a cubic with one was sitting all along.
        if exponente_sen == 1 and not del_cos:
            termino = expresiones_ast.Num(coeficiente)
        else:
            termino = expresiones_ast.Mul(expresiones_ast.Num(coeficiente), en_c(del_cos))
        if exponente_sen == 1:
            coeficiente_sen = expresiones_ast.Add(coeficiente_sen, termino)
        else:
            coeficiente_resto = expresiones_ast.Add(coeficiente_resto, termino)
    if mx.text(coeficiente_sen) == "0":
        return None                    # there is no `sen` term to isolate

    c = expresiones_ast.Sym("c")
    uno_menos_c2 = expresiones_ast.Sub(expresiones_ast.Num(1), expresiones_ast.Pow(c, expresiones_ast.Num(2)))
    cuadrado_sen = P.as_poly(expresiones_ast.Pow(coeficiente_sen, expresiones_ast.Num(2)))
    cuadrado_resto = P.as_poly(expresiones_ast.Pow(coeficiente_resto, expresiones_ast.Num(2)))
    final = P.add(P.mul(cuadrado_sen, P.as_poly(uno_menos_c2)),
                  cuadrado_resto, -1)
    if not final:
        return None
    raices, _motivo = _raices_reales(final, c)
    if not raices:
        return None

    hipotesis = [
        "se despeja el seno, se eleva al cuadrado y se usa sen²u + cos²u = 1: en "
        "vez de un grado alto en t = tg(x/2) queda un polinomio en cos(u). Elevar "
        "al cuadrado AÑADE soluciones, así que cada candidata se comprueba contra la "
        "ecuación original y solo se publica la que la anula"]
    paso = mx.Mul(mx.Num(2), mx.PI)
    validas: list[Familia] = []
    for raiz in raices:
        coseno = mx.valor_real(trig.reducir_radicales(raiz).expresion, {})
        if coseno is None or abs(coseno) > 1.0 + 1e-12:
            continue                    # no cosine is out there
        # The angle carries the EXACT root, not a decimal of it. The first version
        # published `arccos(193072653/205929908)` — a rational approximation of a
        # cubic root, off in the tenth decimal — and a solution that is off in the
        # tenth decimal is not a solution, it is a plausible-looking lie (§5.4).
        angulo, _multiplo = _arccoseno_exacto(raiz)
        if mx.valor_real(angulo, {}) is None:
            continue                    # the angle is exact but not numeric
        for signo in (1, -1):
            base = mx.Neg(angulo) if signo < 0 else angulo
            valor_f = _evaluar(mx.substitute(f, var, base))
            if valor_f is not None and abs(valor_f) < 1e-9:
                validas.append(Familia(
                    base, paso, "cos(u) = la raíz del polinomio al cuadrado"))
    if not validas:
        return None
    espurias = _comprobar(validas, f, var)
    return _deduplica(validas), hipotesis, espurias

def _caso_sustitucion_universal(f: mx.Expr, var: str):
    """``t = tg(x/2)``: every trigonometric expression becomes rational.

    What it buys: two trigonometric terms with DIFFERENT arguments become a
    polynomial, and the product rule already knows how to solve the factors. This is
    the last path for the equations that survive every other one.

    Three things are checked rather than assumed, because each one is a way of
    answering a different question:

    - a root where the DENOMINATOR vanishes is SPURIOUS \u2014 it came from clearing
      denominators, not from the equation, and ``tg``'s denominator is dead at
      ``u = \u00b11``;
    - ``x = pi`` is where the substitution is not defined (``tg(pi/2)``), so it is
      asked separately instead of being silently absent;
    - every published family goes back through :func:`_comprobar` against the
      ORIGINAL expression.
    """
    from academic_core.domain.circuits.mathlab.calculadoras_base import pliega_constante

    ratio = _a_racional_en_u(f, var)
    if ratio is None:
        return None
    raices, motivo = _raices_reales(ratio.numerator, mx.Sym("u"))
    if not raices:
        return None
    if motivo:
        # The roots are PARTIAL and this case must refuse rather than publish half.
        # `sen(x) + sen(2x) = 1` is `u^6 - 4u^5 + 2u^4 + 3u^3 + 3u^2 - 6u + 1` in
        # `t = tg(x/2)`, and its only rational root is `u = 1`: what is left over is a
        # quintic. Publishing the one root that was found is publishing `pi/2` and
        # saying nothing about the other solution, which is the failure §5.4 is about
        # in the exact place that demands exactness.
        return None
    paso = mx.Mul(mx.Num(2), mx.PI)
    hipotesis = ["con t = tg(x/2) el lado izquierdo se vuelve racional en t y su "
                 f"numerador es de grado {P.degree_in(ratio.numerator, 'u')}: se "
                 "buscan sus raíces exactas y luego se deshace el cambio de variable"]
    validas: list[Familia] = []
    for raiz in raices:
        valor_den = _valor_de_la_raiz(ratio.denominator, raiz)
        if valor_den is not None and abs(valor_den) < 1e-9:
            hipotesis.append(
                f"la raíz t = {mx.text(raiz)} se descarta: ahí el denominador se "
                "anula y la ecuación ni siquiera está planteada")
            continue
        limpia = trig.reducir_radicales(raiz).expresion
        base = _simplifica_base(mx.Mul(mx.Num(2), pliega_constante(mx.Call("atan", (limpia,)))))
        validas.append(Familia(base, paso, "u = t y x = 2·arctg(t) + 2k·pi"))
    hipotesis.append(
        "t = tg(x/2) no está definida en x = pi, que es el punto que el cambio de "
        "variable no alcanza: se pregunta aparte")
    en_pi = _evaluar(mx.substitute(f, var, mx.PI))
    if en_pi is not None and abs(en_pi) < 1e-9:
        validas.append(Familia(mx.PI, paso, "x = pi + 2k·pi"))
        hipotesis.append("x = pi sí anula la ecuación: el cambio de variable no la "
                         "alcanza porque tg(pi/2) no existe")
    if not validas:
        return None
    # Every published point has to be a point where the ORIGINAL expression exists.
    # `1/tg(x)*sen(x) = 0` reduces to `(1 - u^2)/(1 + u^2) = 0`, whose roots `u = ±1`
    # are perfectly good zeros of that rational function \u2014 and at `x = 0` the original
    # is `1/0`, which is not a number. The substitution cannot see that: it made a
    # quotient of two quotients and lost the inner pole. So the domain of what was
    # ASKED is the last word, and it is asked per point.
    publicables = _publica_si_el_punto_existe(validas, f, var)
    if publicables is None:
        return None
    espurias = _comprobar(publicables, f, var)
    return _deduplica(publicables), hipotesis, espurias


def _valor_de_la_raiz(polinomio, raiz: mx.Expr):
    """A polynomial at a root that may be a radical, as a float, or ``None``.

    The root is evaluated FIRST and handed over as a number: it arrives as an
    expression \u2014 ``sqrt(2)/2`` is a ``Div`` of a ``Root`` \u2014 and the evaluator takes
    numbers in its environment, not trees.
    """
    valor_raiz = mx.valor_real(raiz, {})
    if valor_raiz is None:
        return None
    return mx.valor_real(P.to_expr(polinomio), {"u": valor_raiz})


def _caso_polinomio(f: mx.Expr, var: str):
    """``P(sin(u)) = 0`` and its sisters: exact roots first, then back up."""
    from academic_core.domain.circuits.mathlab.trig import _terminos

    if not isinstance(f, (mx.Add, mx.Sub)):
        return None
    terminos = _terminos(f)
    if len(terminos) < 2:
        return None
    primer_rechazo: list[str] | None = None
    for nombre in ("sin", "cos", "tan"):
        sub = mx.Sym("u")
        # Pythagoras is a SECOND TRY, not the first one. `1/cos(x)**4 = 16` read as
        # `cos` is a quadratic; read as `sen` through Pythagoras it is a quartic with
        # no rational roots. So the plain reading is asked first, per candidate, and
        # the rewrite only happens when that candidate failed.
        encontrado = _como_polinomio(f, nombre, sub, var)
        if encontrado is None:
            reescrito = _pitagoras_para(f, nombre, var)
            if reescrito is None:
                continue
            encontrado = _como_polinomio(reescrito, nombre, sub, var)
            if encontrado is None:
                continue
        polinomio, angulo = encontrado
        raices, motivo = _raices_reales(polinomio, sub)
        grado = P.degree_in(polinomio, sub.name)
        if not raices:
            if primer_rechazo is None:
                primer_rechazo = [motivo]
            continue
        familias: list[Familia] = []
        hipotesis = [f"el lado izquierdo es un polinomio de grado {grado} en "
                     f"{nombre}(u): se buscan sus raíces exactas y luego se "
                     "deshace el cambio"]
        if motivo:
            # The sentence that says the answer above is PARTIAL. It was dropped
            # here — computed on the line before and never read — and that is why
            # `sen(x)³ - sen(x)/2 = 0` could publish `{0, pi}` without a word.
            #
            # What happened there: the polynomial in `sen(u)` is `-u³ + u/2`, and
            # the rational root theorem finds `u = 0` and stops, because the other
            # two roots are `±1/√2` and no theorem that only looks for rational
            # numbers is going to find them. Four of the eight solutions were
            # missing and the engine said nothing about it.
            #
            # So this does not FIX the answer, and it is not claiming to. It stops
            # the answer from pretending to be complete, which is the difference
            # between a gap the user can see and one they cannot.
            hipotesis.append(motivo)
        for raiz in raices:
            # The polynomial gave the value of ``cos(angulo)``, so the next equation
            # is ``cos(u) = raiz`` in ``u``, and then ``u = angulo`` has to be undone.
            # Passing ``x`` as ``u`` skips that step, and it is not a no-op:
            # ``tg(x/2) = -1`` came out as ``x = -pi/4 + k·pi`` when the answer is
            # ``x = -pi/2 + 2k·pi``. The scale inside the argument is the whole
            # difference between those two, and it was being thrown away.
            if nombre == "sin":
                nuevas, h = _soluciones_seno(raiz, mx.Sym("u"), "u")
            elif nombre == "cos":
                nuevas, h = _soluciones_coseno(raiz, mx.Sym("u"), "u")
            else:
                nuevas, h = _soluciones_tangente(raiz, mx.Sym("u"), "u")
            nuevas = _trasladar(nuevas, angulo, var)
            familias.extend(nuevas)
            hipotesis.extend(h)
        espurias = _comprobar(familias, f, var)
        return _deduplica(familias), hipotesis, espurias
    # Nobody answered. The first refusal is reported, so the reason the student sees
    # is a real one and not the leftover of a candidate that was the wrong shape.
    return ([], primer_rechazo, []) if primer_rechazo else None
