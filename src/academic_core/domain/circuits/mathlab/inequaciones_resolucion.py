# SPDX-License-Identifier: MIT
"""Dominios y restricciones, en el bloque escindido de ``inequaciones.py``.

Procedencia: escisión por tema de ``inequaciones.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``inequaciones_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-13, inecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ceros, puntos_inexistentes, removibles, singularidades, resolver_inequidad, dominio, ceros_en_puntos.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import ecuaciones as E
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.inequaciones_base import (
    MUESTRAS_POR_HUECO,
    Solucion,
    _a_punto,
    _cambia_de_signo,
    _coeficiente_pi,
    _cumple,
    _dentro_del_periodo,
    _fn,
    _metodo,
    _parse,
    _separa,
    sin_refuso,
)
from academic_core.domain.circuits.mathlab.inequaciones_plegado import (
    _dentro_del_periodo_exacto,
    _en_un_periodo,
    _posicion,
    _punto_limpio,
)
from academic_core.errors import UnsupportedError


def ceros(e: mx.Expr, var: str = "x") -> list[mx.Expr] | None:
    """Where ``e`` vanishes, or ``None`` when this engine cannot say.

    ``None`` is the answer that matters: it is «no lo sé», not «no hay ceros»,
    and the caller must not go on to draw a sign chart as if it knew.

    The order of the cases is deliberate: reciprocals become quotients *first*,
    then the harmless ``- 0`` is taken off, and only then are products and
    quotients decomposed structurally. That order is sound and the equation
    solver cannot do it on its own — the zeros of ``a*b`` are the zeros of ``a``
    together with those of ``b``, and the zeros of ``a/b`` are those of ``a``
    alone, so ``1/tan(x)`` has none and that is a fact, not a case to refuse.
    """
    if not mx.depends(e, var):
        return [] if mx.evaluate(e) != 0 else None
    # Kept, because the existence filter asks the DOMAIN of the expression AS IT
    # WAS WRITTEN. Rewriting `sen(x)/tg(x)` to `cos(x)` does not make the quotient
    # exist where `tg` does not, and a filter that asked `cos(x)` would believe
    # it does — which is how a hole becomes a published zero.
    original = e
    e = _a_cocientes(e)
    if isinstance(e, mx.Sub) and e.right == mx.ZERO:
        return ceros(e.left, var)
    if isinstance(e, mx.Add):
        if isinstance(e.right, mx.Num) and e.right.value == 0:
            return ceros(e.left, var)
        if isinstance(e.left, mx.Num) and e.left.value == 0:
            return ceros(e.right, var)
    if isinstance(e, mx.Div):
        numerador = ceros(e.left, var)
        if numerador is None:
            return None
        return _donde_existe(numerador, original, var)
    if isinstance(e, mx.Mul):
        izquierda, derecha = ceros(e.left, var), ceros(e.right, var)
        if izquierda is None or derecha is None:
            return None
        # A product is zero where EITHER factor is, but only where the product
        # EXISTS. `tg(x)·cos(x)` used to publish `pi/2` and `3pi/2` as zeros, and
        # `tg` does not exist there: two zeros that are not zeros. The filter the
        # quotient branch has always had belongs here too — not because the
        # algebra is different, but because a shared factor is where it bites.
        # The END of the product's period, and only that. Each factor is folded
        # into its OWN period before the union, so for a product less periodic
        # than its parts the last zero is never generated: `tg(x)·cos(x)` is
        # `sen(x)`, of period 2·pi, and `pi` — a real zero — was simply missing,
        # which is also why the sign chart then refused, saying the sign changed
        # inside a gap without a critical point to explain it. That is the engine
        # telling the truth, and the reason this line is here.
        #
        # Spreading the zeros over the WHOLE product period was tried first and
        # over-generates: it moved eight tests in three files. The rule the rest
        # of this module already follows is narrower and does not: `0` and the
        # end of the period are the same point, and nothing else moves.
        # Each factor is folded into its OWN period, and a product can be less
        # periodic than its parts: `tg(x)·cos(x)` is `sen(x)`, of period 2·pi,
        # while `tg` folds at pi — so `pi`, a real zero, was never generated and
        # the sign chart then refused, saying the sign changed inside a gap with
        # no critical point to explain it. That is the engine telling the truth.
        #
        # So each factor is asked again over the PRODUCT's period: its own zeros
        # plus as many whole turns of ITS OWN period as it takes to reach. Only
        # multiples of the factor's period, and only up to the product's — which
        # is what makes this different from spreading the union over the whole
        # product period, which over-generates and cost eight tests.
        per_producto = D.periodo_minimo(e, var)
        juntos: list[mx.Expr] = []
        for factor, sus_ceros in ((e.left, izquierda), (e.right, derecha)):
            juntos = _une(juntos, _ceros_del_factor(factor, sus_ceros,
                                                   per_producto, var))
        return _donde_existe(juntos, original, var)
    if isinstance(e, mx.Pow):
        n = mx.exact_integer(e.exponent)
        if n is not None and n > 1:
            # f^n = 0 exactly where f = 0, for every positive integer n. Treating
            # an even power differently would be the error of thinking that
            # squaring moves the zeros; it does not, it only makes them double.
            return ceros(e.base, var)
    try:
        resolucion = E.resolver(f"{mx.text(e)} = 0", var)
    except UnsupportedError:
        return None
    if resolucion.sin_respuesta:
        return None
    # A solution set that is empty AND carries refusals is «I did not find them»,
    # not «there are none». `cot(x)^3 > 4` published «no hay soluciones» over an
    # expression full of them, because its zeros need `tan(x) = 4^(-1/3)`, which is
    # not a rational multiple of pi, and the equation solver said so in `refusos`
    # while reporting an empty family list. Reading only the families turns «no lo
    # sé» into «no hay», which is the one conversion this module never makes — and
    # «no hay soluciones» over an expression that has them is the worst answer
    # there is.
    if resolucion.vacia:
        if getattr(resolucion, "refusos", ()):
            return None
        # «No families» is not «no zeros» until something independent says so. A
        # continuous function with no pole and no zero cannot change sign, so a
        # sign change ANYWHERE is proof that a zero exists and that the equation
        # solver missed it — by a shape it does not handle, silently. That is how
        # `cot(x)^3 > 4` published «no hay soluciones» over an expression full of
        # them: its zeros need `tan(x) = 4^(-1/3)`, which is not a rational
        # multiple of pi, and nothing said so. `cos(x)^3 > 1` passes the same test
        # — and there «no hay soluciones» is the truth.
        return None if _cambia_de_signo(e, var) else []
    vistos: list[mx.Expr] = []
    periodica = D.periodo_minimo(e, var) is not None
    for familia in resolucion.familias:
        if not familia.en_x:
            # The solutions are in the substitution variable, not in x. Reading
            # their base as a value of x is how «5·sen(x + pi/3)» published a
            # zero at 0, where the expression is 4.33 and the real zero is 2pi/3.
            continue
        # una solución suelta no se dobla: el cero de x − 7π es 7π, y no π
        base = None if familia.es_punto_unico and not periodica else _dentro_del_periodo(familia.base)
        if base is not None and all(mx.text(base) != mx.text(v) for v in vistos):
            vistos.append(base)
        elif not mx.depends(familia.base, var):
            # Not a multiple of pi, but an EXACT value and already inside one
            # period — the equation solver wrote it down and there is no reason to
            # drop it. Used to return None here, which is the same false answer as
            # «no zeros» one level down, over an engine that had the zeros.
            limpio = _punto_limpio(familia.base)
            if all(mx.text(limpio) != mx.text(v) for v in vistos):
                vistos.append(limpio)
    if not vistos and resolucion.familias:
        # there ARE zeros, and they are values this engine cannot even write as an
        # expression — an unresolved root of a quartic, say. Saying «no zeros» here
        # would be the exact same false answer as «no solutions», one level down.
        return None
    return vistos


def puntos_inexistentes(e: mx.Expr, var: str = "x") -> tuple[D.Punto, ...]:
    """Where the expression does not exist.

    The OPEN ends of the domain's intervals, and only those: a closed end is a
    point where the expression is defined, and calling it a discontinuity
    invents one wherever a function happens to stop at a finite bound — which is
    the whole domain of ``arcsen(2·sen x)``.

    One implementation for the two jobs that need it. T-13 needs it to keep an
    inexistent point out of the list of zeros, and T-23 needs it to list the
    discontinuities; a second copy is a second thing to get wrong.
    """
    if not mx.depends(e, var):
        return ()
    try:
        conjunto = dominio(e, var)
    except UnsupportedError:
        return ()
    puntos = [p for intervalo in conjunto.intervalos
              for p, abierto in ((intervalo.izq, intervalo.abierto_izq),
                                 (intervalo.der, intervalo.abierto_der))
              if p is not None and abierto]
    return tuple(sorted(set(puntos), key=lambda p: p.coeficiente))


def _donde_existe(valores: list[mx.Expr], e: mx.Expr, var: str) -> list[mx.Expr]:
    """Drop from ``valores`` the ones where ``e`` does not exist.

    The zeros of a quotient are those of its numerator ALONE, which is why
    ``1/tan(x)`` has none and that is a fact. But a point where the denominator
    vanishes is a pole, and there the expression does not exist at all: ``0/0``
    is not a zero of ``sen(x)/x``, it is a point where nothing is defined, and
    publishing it as a zero put 0 on the sign chart.

    The holes are asked of the DOMAIN rather than by solving ``denominator = 0``
    again: the equation solver declines ``x = 0`` as outside its cases —honestly,
    which is why this filter has to exist— and a domain that does not know where
    an expression stops existing is not a domain.
    """
    huecos = {p.texto() for p in puntos_inexistentes(e, var)}
    if not huecos:
        return list(valores)
    return [v for v in valores
            if not ((p := _a_punto(v)) is not None and p.texto() in huecos)]


def removibles(e: mx.Expr, var: str = "x") -> tuple[tuple[D.Punto, float], ...]:
    """The inexistence points where the value has a limit, and what the limit is.

    A domain says where an expression stops existing. It does not say whether
    that was a pole or a hole, and the difference is the whole question behind
    ``1/tan(x)`` at ``pi/2``: the expression does not exist there, and the limit
    is 0. Announcing it as a pole says the function blows up, which is the one
    thing it does not do.

    Decided by STRUCTURE, not by sampling a limit. ``trig.simplify`` writes the
    reciprocal as ``cot(x)``, and the domain of ``cot`` includes ``pi/2``: the
    point stopped being singular in the simplification, so it was a hole. A pole
    stays singular there, because cancelling it is exactly what cannot be done.

    A hole the simplifier does not recognise used to be reported as a pole, on the
    theory that it was «the safe direction». It is not: ``sin(x)/x`` at 0 has limit
    1, and calling it a pole is as false as inventing a limit. So when the
    structure says nothing, the TWO one-sided limits are measured at shrinking
    distances; the point is a hole only when both sequences converge and agree.
    An oscillating expression (``sin(1/x)`` at 0) converges to nothing and stays
    out of this list, which then means «not established», not «pole».

    The value returned is the value of the CONTINUATION at the hole, which is
    what a limit is, computed in floating point and carrying its own residue:
    ``1/tan(x)`` at ``pi/2`` comes out as 6·10⁻¹⁷ where the answer is exactly 0.
    """
    from academic_core.domain.circuits.mathlab import trig

    holes = puntos_inexistentes(e, var)
    if not holes:
        return ()
    try:
        canonica = trig.simplify(e)
    except Exception:
        return ()
    siguen_existiendo = {p.texto() for p in puntos_inexistentes(canonica, var)}
    salida: list[tuple[D.Punto, float]] = []
    for punto in holes:
        centro = _coordenada_de(punto)
        if punto.texto() in siguen_existiendo:
            limite = _limite_bilateral(e, var, centro)
            if limite is not None:
                salida.append((punto, limite))
            continue
        valor = mx.evaluate(canonica, {var: centro})
        if valor is None or valor.imag != 0 or abs(valor.real) >= 1e12:
            continue
        salida.append((punto, _sin_residuo(valor.real)))
    return tuple(salida)


def _sin_residuo(v: float) -> float:
    """6·10⁻¹⁷ is 0 and 0.9999999999999998 is 1: the residue of the float, removed."""
    if abs(v) < 1e-12:
        return 0.0
    if abs(v - round(v)) < 1e-10:
        return float(round(v))
    return v


def _limite_bilateral(e: mx.Expr, var: str, c: float) -> float | None:
    """The common limit of ``e`` from both sides of ``c``, or ``None``.

    Measured at distances 1e-1 … 1e-4 — not smaller, because ``(1 - cos x)/x²``
    loses its digits to cancellation below that. Each one-sided sequence must
    CONVERGE: every step at least halves the one before. Its last step then bounds
    what is left, and that bound is the precision of the answer: a limit within it
    of 0 or of an integer is that number (``x·sin(1/x)`` at 0 is 0, not 3·10⁻⁷).
    Both sides must agree within the same bound; an oscillating expression
    (``sin(1/x)``) fails the convergence and gets no claim at all.
    """
    lados, errores = [], []
    for signo in (-1, 1):
        valores = []
        for k in range(1, 5):
            v = mx.evaluate(e, {var: c + signo * 10.0 ** (-k)})
            if v is None or abs(v.imag) > 1e-9 or not math.isfinite(v.real):
                return None
            valores.append(v.real)
        pasos = [abs(b - a) for a, b in zip(valores, valores[1:])]
        if any(b > 0.5 * a + 1e-13 for a, b in zip(pasos, pasos[1:])):
            return None
        lados.append(valores[-1])
        errores.append(pasos[-1] + 1e-12 * max(1.0, abs(valores[-1])))
    error = max(errores)
    if abs(lados[0] - lados[1]) > 2 * error:
        return None
    limite = (lados[0] + lados[1]) / 2
    if abs(limite) <= error:
        return 0.0
    if abs(limite - round(limite)) <= error:
        return float(round(limite))
    return limite


def _coordenada_de(punto: D.Punto) -> float:
    """The real number a ``Punto`` names: ``1/4·pi`` is stored as ``1/4``.

    A point can also BE an expression (``arcsen(1/3)``, or the ``1`` of
    ``(x² - 1)/(x - 1)``), and then its coefficient is 0. Reading only the
    coefficient evaluated that hole at x = 0 and reported the limit 1 where it is 2
    (found 2026-10-05).
    """
    if punto.es_expresion:
        valor = mx.valor_real(punto.expresion, {})
        if valor is not None:
            return valor
    return float(punto.coeficiente) * (math.pi if punto.es_pi else 1.0)


def _llamadas(e: mx.Expr) -> list[mx.Call]:
    salida: list[mx.Call] = []
    pila = [e]
    while pila:
        actual = pila.pop()
        if isinstance(actual, mx.Call):
            salida.append(actual)
            pila.extend(actual.args)
        elif isinstance(actual, mx.Root):
            # an even root needs its radicand >= 0, and it is reached as «sqrt»
            salida.append(mx.Call("sqrt", (actual.radicand,)))
            pila.append(actual.radicand)
        elif isinstance(actual, mx.Neg):
            pila.append(actual.arg)
        elif isinstance(actual, mx.Pow):
            pila.extend((actual.base, actual.exponent))
        elif isinstance(actual, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            pila.extend((actual.left, actual.right))
    return salida


def singularidades(e: mx.Expr, var: str = "x") -> list[mx.Expr] | None:
    """Where ``e`` does not exist, apart from its quotients.

    T-13 asks for «ceros, singularidades y denominadores», and the third one is
    not the whole story: ``tan(x)`` has a pole at ``pi/2`` with no denominator
    anywhere in the expression. Missing that pole is what makes ``tan(x) < 1``
    come out as one interval when it is two.

    The poles of ``tan`` are the zeros of ``cos``, and those of ``cot`` the zeros
    of ``sin``, so this reuses the equation solver rather than inventing a table.
    """
    salida: list[mx.Expr] = []
    for llamada in _llamadas(e):
        denominador = {"tan": "cos", "cot": "sin",
                       "sec": "cos", "csc": "sin"}.get(llamada.name)
        if denominador is None:
            continue
        ceros_del = ceros(_fn(denominador, llamada.args[0]), var)
        if ceros_del is None:
            return None
        salida = _une(salida, ceros_del)
    return salida



def _ceros_del_factor(factor: mx.Expr, ceros: list[mx.Expr],
                      per_producto: Fraction | None, var: str) -> list[mx.Expr]:
    """``ceros`` plus whole turns of the factor's own period, up to the product's.

    ``tg`` folds its zeros at ``pi`` and reports only ``0``, so a product of period
    ``2·pi`` never sees ``pi``. The turns are multiples of the FACTOR's period and
    stop at the product's, which is the difference between filling a real gap and
    inventing points: only the zeros of ``tg`` move, and only as far as ``sen``
    needs them.
    """
    if per_producto is None:
        return ceros
    propio = D.periodo_minimo(factor, var)
    if propio is None or propio >= per_producto or per_producto % propio != 0:
        return ceros
    vueltas = int(per_producto / propio) - 1
    base = {c for c in (_coeficiente_pi(v) for v in ceros) if c is not None}
    extra = [mx.Mul(mx.Num(c + k * propio), mx.PI)
             for c in sorted(base) for k in range(1, vueltas + 1)]
    return _une(ceros, extra)


def _une(a: list[mx.Expr], b: list[mx.Expr]) -> list[mx.Expr]:
    salida = list(a)
    for v in b:
        if all(mx.text(v) != mx.text(u) for u in salida):
            salida.append(v)
    return salida


def _a_cookies_base(e: mx.Expr) -> mx.Expr:
    """The base of a power, with the reciprocals unwrapped.

    Split out so that ``_a_cocientes`` can read the quotient apart before deciding
    what to do with the exponent; calling ``_a_cocientes`` again here would push
    the exponent down before the quotient has been recognised, which is the order
    that matters.
    """
    if isinstance(e, mx.Call) and len(e.args) == 1:
        for fuente, (num, den) in (("sec", ("1", "cos")), ("csc", ("1", "sin")),
                                   ("cot", ("cos", "sin"))):
            if e.name == fuente:
                return mx.Div(mx.Num(Fraction(1)) if num == "1" else _fn(num, e.args[0]),
                              _fn(den, e.args[0]))
        return mx.Call(e.name, tuple(_a_cookies_base(a) for a in e.args))
    if isinstance(e, mx.Neg):
        return mx.Neg(_a_cookies_base(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_a_cookies_base(e.base), _a_cookies_base(e.exponent))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        # The reduction is tried on the children AS WRITTEN, before the reciprocal
        # rewrite: after it, `sen(x)/tg(x)` is `sen(x)/(cos(x)/sen(x))` and the pair
        # `sen`, `tg` is no longer there to recognise.
        return type(e)(_a_cookies_base(e.left), _a_cookies_base(e.right))
    return e


def _a_cocientes(e: mx.Expr) -> mx.Expr:
    """``sec(u) → 1/cos(u)`` and friends, so the solver sees through them.

    The power goes INSIDE the quotient, which is the whole difficulty. Rewriting
    ``sec(u)^n`` as ``(1/cos(u))^n`` is the same number in a different shape, and
    it is a shape nothing downstream recognises: ``sec(x)^2 = 4`` came out refused
    while ``1/cos(x)^2 = 4`` was solved, and the student who writes the reciprocal
    spelling is the one who gets refused. So the exponent is pushed down and the
    tree comes out the way it would have been written — ``1/cos(u)^n``.

    Only for a positive integer exponent, where ``(a/b)^n = a^n/b^n`` is exact.
    A fractional power is a different question: on the reals ``(-1)^(1/2)`` does
    not exist, and folding a sign through a root to make two trees match is the
    kind of convenience that turns into a wrong answer.
    """
    if isinstance(e, mx.Call) and len(e.args) == 1:
        for fuente, (num, den) in (("sec", ("1", "cos")), ("csc", ("1", "sin")),
                                   ("cot", ("cos", "sin"))):
            if e.name == fuente:
                return mx.Div(mx.Num(Fraction(1)) if num == "1" else _fn(num, e.args[0]),
                              _fn(den, e.args[0]))
        return mx.Call(e.name, tuple(_a_cocientes(a) for a in e.args))
    if isinstance(e, mx.Neg):
        return mx.Neg(_a_cocientes(e.arg))
    if isinstance(e, mx.Pow):
        # `cot(u)^n` is `1/tan(u)^n` and NOT `(cos/sin)^n`. Both are the reciprocal
        # rewrite of the same thing, but only the first is a shape the solvers
        # recognise — which is why `cot(x)^2 > 1` came out refused while
        # `1/tan(x)^2 > 1` was solved, and why `sec` needed the same treatment.
        # The quotient form is kept for n = 1, where `tg` and `1/tg` are the same
        # question and the reciprocal spelling is the one that reads better.
        if (n_pre := mx.exact_integer(_a_cocientes(e.exponent))) is not None \
                and n_pre > 1 and isinstance(e.base, mx.Call) and e.base.name == "cot":
            return mx.Div(mx.ONE, mx.Pow(_fn("tan", e.base.args[0]),
                                         mx.Num(Fraction(n_pre))))
        base = _a_cookies_base(e.base)
        exponente = _a_cocientes(e.exponent)
        n = mx.exact_integer(exponente)
        if isinstance(base, mx.Div) and n is not None and n > 1:
            # `1^n` is `1`, and writing `1^2` above a quotient is noise that every
            # comparison downstream then has to strip
            arriba = (base.left if mx.exact_integer(base.left) == 1
                      else mx.Pow(base.left, exponente))
            return mx.Div(arriba, mx.Pow(base.right, exponente))
        return mx.Pow(base, exponente)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_a_cocientes(e.left), _a_cocientes(e.right))
    return e


def resolver_inequidad(texto_inequidad: str, var: str = "x") -> Solucion:
    """Solve ``f(x) REL 0`` and describe the answer as a periodic set."""
    operador, izquierda, derecha = _separa(texto_inequidad)
    a = _parse(izquierda, var)
    b = _parse(derecha, var)
    f = mx.Sub(a, b)
    periodo = D.periodo_minimo(f, var)
    hipotesis = list(_metodo())

    # Periodicity is checked first: an aperiodic expression cannot be answered by
    # a repeating pattern at all, and saying that is more useful than reporting
    # that its zeros are unknown — which is a different problem entirely.
    if periodo is None:
        raise sin_refuso(
            "esta expresión no es periódica, así que la solución no se puede dar "
            "como un patrón que se repite; se puede calcular por intervalos, pero "
            "eso todavía no está hecho (§5.4)")

    ceros_f = ceros(f, var)
    if ceros_f is None:
        raise sin_refuso(
            "no se saben los ceros de esta expresión, y sin ellos no hay carta de "
            "signos que sea fiable. Eso NO es «no hay soluciones»: es que este "
            "motor todavía no lo resuelve (§5.4)")

    singulares: list[mx.Expr] = []
    for denominador in D.denominadores(f):
        ceros_d = ceros(denominador, var)
        if ceros_d is None:
            raise sin_refuso(
                f"no se saben los ceros de «{mx.text(denominador)}», que es un "
                "denominador: sin ellos no se sabe dónde deja de existir la "
                "expresión (§5.4)")
        singulares = _une(singulares, ceros_d)
    # and the poles the functions bring with them, which have no denominator at all
    de_funciones = singularidades(f, var)
    if de_funciones is None:
        raise sin_refuso(
            "no se sabe dónde están los polos de las funciones que aparecen "
            "(tan y cot se anulan en ciertos puntos), así que la carta de signos "
            "no sería fiable (§5.4)")
    singulares = _une(singulares, de_funciones)
    if singulares:
        hipotesis.append(
            "los denominadores también cuentan como puntos críticos: son puntos "
            "donde la expresión no existe, y el signo puede cambiar ahí sin que "
            "haya un cero de por medio")

    period_pi = periodo  # dominio.periodo_minimo ya devuelve la razón en pi
    criticos = sorted({c for c in (_a_punto(v) for v in ceros_f + singulares)
                       if c is not None},
                      key=lambda p: _en_un_periodo(p, period_pi))
    if len(criticos) < len([v for v in ceros_f if _a_punto(v)]) + \
            len([v for v in singulares if _a_punto(v)]):
        raise sin_refuso(
            "algún cero no se puede escribir como número exacto, así que el "
            "patrón periódico no se puede expresar de forma exacta (§5.4)")


    if operador == "=":
        # An equation has no interior. The sign chart describes the gaps between
        # critical points, and for "=" the answer is the critical points
        # themselves — the zeros, and not the poles, which is the one place where
        # the two are not interchangeable.
        puntos = tuple(sorted({p for p in (_a_punto(v) for v in ceros_f)
                               if p is not None},
                              key=lambda p: p.coeficiente % period_pi))
        if not puntos and ceros_f:
            raise sin_refuso(
                "los ceros existen pero no se pueden escribir como múltiplos "
                "exactos de pi, así que el conjunto de soluciones no es exacto "
                "(§5.4)")
        hipotesis.append(
            "con «=» la solución son los ceros, no los intervalos: una ecuación no "
            "tiene interior, y los polos quedan fuera porque allí la expresión no "
            "existe")
        return Solucion(D.Conjunto(), periodo, operador,
                        hipotesis=tuple(hipotesis), puntos=puntos)

    ceros_p = {p for p in (_a_punto(v) for v in ceros_f) if p is not None}
    polos_p = {p for p in (_a_punto(v) for v in singulares) if p is not None}
    piezas = _carta_de_signos(f, var, periodo, ceros_p, polos_p, operador)
    return Solucion(piezas, periodo, operador, hipotesis=tuple(hipotesis))


def _carta_de_signos(f: mx.Expr, var: str, periodo: Fraction,
                     ceros_p: set[D.Punto], polos_p: set[D.Punto],
                     operador: str) -> D.Conjunto:
    """One interval per gap, kept when the sign matches ``operador``.

    Every endpoint is decided on its own, because the three kinds of point are not
    interchangeable:

    - a **zero** is in the set for ``>=`` and out for ``>``, which is the ordinary
      business;
    - a **pole** is never in the set, for any operator, because the expression does
      not exist there — closing it would put a point in the solution at which the
      inequality cannot even be evaluated;
    - the **point where the period starts** is neither, and it has to be read off
      the the value of the function. Leaving it always open silently drops a real
      solution: ``cos(x)^2 > 1/2`` holds at 0, and 0 is where the chart begins.

    The points are ``Punto``s and not fractions of pi, because a critical point is
    not always on that grid: the zeros of ``cosec(x)^2 > 9`` are ``arcsen(1/3)``
    and ``pi - arcsen(1/3)``, and the engine knows both exactly.

    The grid keeps the POSITION and the POINT together instead of throwing one away.
    The position is what the gaps are measured in, and it has to be a float
    because two spellings of one point only agree to about fifteen digits; the
    point is what gets published, and for a multiple of pi that means the exact
    rational rather than its fifteen-digit image — rounding the grid and rebuilding
    published ``1/6·pi`` as ``83333336/500000015·pi``, which is the same number to
    a thousandth of a percent and useless to anyone checking the answer.
    """
    criticos: list[tuple[float, D.Punto]] = []

    def anota(posicion: float, punto: D.Punto) -> None:
        for i, (otra, guardada) in enumerate(criticos):
            if abs(otra - posicion) < 1e-9:
                # an exact expression is a better spelling than a rational
                # approximation of it, so it takes the slot
                if guardada.expresion is None and punto.expresion is not None:
                    criticos[i] = (otra, punto)
                return
        criticos.append((posicion, punto))

    for pto in ceros_p | polos_p:
        plegado = _dentro_del_periodo_exacto(pto, periodo)
        canonico = (plegado if plegado.expresion is not None
                    else D.punto_pi(plegado.coeficiente % periodo))
        anota(_posicion(plegado, periodo), canonico)
    anota(0.0, D.Punto(Fraction(0)))
    anota(float(periodo), D.punto_pi(periodo))
    criticos.sort(key=lambda par: par[0])

    piezas: list[D.Intervalo] = []
    for (izq, punto_izq), (der, punto_der) in zip(criticos, criticos[1:]):
        if der - izq <= 0:
            continue
        signo = _signo_del_hueco(f, var, izq, der)
        if not _cumple(signo, operador):
            continue
        abierta_izq = not _extremo_entra(f, var, izq, periodo,
                                         ceros_p, polos_p, operador)
        abierta_der = not _extremo_entra(f, var, der, periodo,
                                         ceros_p, polos_p, operador)
        piezas.append(D.Intervalo(punto_izq, punto_der, abierta_izq, abierta_der))

    # A solution can have no interior at all, and a chart of GAPS never sees it:
    # `sen(x) >= 1` holds only at the two tangencies, no gap has positive sign,
    # and the answer came out empty — a false «no hay soluciones» over an
    # expression full of them. The critical points that satisfy the inequality on
    # their own are added here, and skipped when a kept interval covers them.
    for posicion, punto in criticos:
        if abs(posicion - float(periodo)) < 1e-9:
            continue                     # the end of the period is the start of it
        if any(abs(posicion - _posicion(q, periodo)) < 1e-9 for q in polos_p):
            continue                     # a pole is never in the solution set
        if not _extremo_entra(f, var, posicion, periodo, ceros_p, polos_p,
                              operador):
            continue
        if any(intervalo.contiene(punto) for intervalo in piezas):
            continue
        piezas.append(D.Intervalo(punto, punto, False, False))
    return D.desde_intervalos(piezas, mergir_tocados=False)


def _punto_de_valor(v: float) -> D.Punto:
    """A grid coordinate, which is in units of ``pi``, as a point.

    ALWAYS a multiple of ``pi``, never a plain rational: the grid coordinate is a
    count of halves of pi, and handing it over as the rational ``1`` publishes an
    interval ``(0, 1)`` where the answer is ``(0, pi)``. That mistake made six
    inequalities come out with their endpoints moved, and the function name is the
    only warning it will ever give.
    """
    c = Fraction(v).limit_denominator(10 ** 9)
    if abs(float(c) - v) < 1e-12:
        return D.punto_pi(c)
    return D.Punto(expresion=mx.Mul(mx.Num(c), mx.PI))


def _signo_del_hueco(f: mx.Expr, var: str, izquierda: float,
                      derecha: float) -> float:
    """The sign on one gap, sampled — and refused rather than guessed.

    The gap arrives in units of ``pi``, and that is what the error message says,
    because a gap with an ``arcsen`` at one end is the normal case now and its
    bound is still a number the reader can place on the circle.
    """
    paso = (derecha - izquierda) / (MUESTRAS_POR_HUECO + 1)
    signos = set()
    for i in range(MUESTRAS_POR_HUECO):
        p = izquierda + paso * (i + 1)
        valor = mx.evaluate(f, {var: float(p) * 3.141592653589793})
        if valor is None or abs(valor.imag) > 1e-9:
            continue
        # the SIGN, not the value: two different magnitudes are the same sign,
        # and comparing them is what made every chart look inconsistent
        signos.add(0 if abs(valor.real) < 1e-9 else (1 if valor.real > 0 else -1))
    if len(signos) != 1:
        raise sin_refuso(
            f"el signo cambia dentro de ({izquierda}*pi, {derecha}*pi) sin que haya "
            "ningún cero ni singularidad: eso no debería pasar, y no se va a adivinar "
            f"(el valor «{mx.text(f)}» no es continuo, o el motor no ha visto todos "
            "sus ceros)")
    return next(iter(signos))


def _extremo_entra(f: mx.Expr, var: str, coeficiente: float, periodo: Fraction,
                   ceros_p: set[D.Punto], polos_p: set[D.Punto],
                   operador: str) -> bool:
    """Whether the endpoint at ``coeficiente * pi`` belongs to the solution.

    The endpoint arrives already folded, and it is compared against the critical
    points BY VALUE: the sets hold points that may be ``arcsen(1/3)``, and a
    membership test that went by coefficient would never match one. ``0`` and the
    end of the period are the same point, which is the rule this whole function is
    built on.
    """
    # The endpoint folds BEFORE the comparison. `_modulo` already folded the sets,
    # so comparing an unfolded endpoint against them misses the zero at the end of
    # the period — and then the value decides, and at `pi` tan(x) is 1e-16, which
    # passes `< 0`. That is how `tg(x) < 0` came out with `pi` inside it.
    # The endpoint folds FIRST: `periodo` and `0` are the same point, and that is
    # the rule this function is built on. Without the fold, `2·pi` is compared
    # against a grid of `[0, periodo)` and never matches, so the decision falls to
    # the sampled value — where `sen(2·pi)` is -1.2e-16 and passes any `< 0`, which
    # is how `tg(x) < 0` came out with `pi` inside it.
    v = float(coeficiente) % float(periodo)
    for p in polos_p:
        if abs(_en_un_periodo(p, periodo) - v) < 1e-9:
            return False        # a pole is never in the solution set
    for p in ceros_p:
        if abs(_en_un_periodo(p, periodo) - v) < 1e-9:
            return operador.endswith("=")
    valor = mx.evaluate(f, {var: float(coeficiente) * 3.141592653589793})
    if valor is None or abs(valor.imag) > 1e-9 or abs(valor.real) > 1e12:
        return False
    return _cumple(valor.real, operador)


def _modulo(puntos: set[D.Punto], periodo: Fraction) -> set[D.Punto]:
    """The same points, folded into ``[0, periodo)``: 0 and the period are one."""
    return {D.punto_pi(p.coeficiente % periodo) for p in puntos}


RESTRICCIONES: dict[str, tuple[tuple[str, object], ...]] = {
    "ln": ((">", 0),),
    "log10": ((">", 0),),
    "log": ((">", 0), (">", 1)),
    "asin": ((">=", -1), ("<=", 1)),
    "acos": ((">=", -1), ("<=", 1)),
    "atanh": ((">", -1), ("<", 1)),
    "acosh": ((">=", 1),),
    "sqrt": ((">=", 0),),
}

#: where these live nowhere but on the whole real line
SIN_RESTRICCION = frozenset({"sin", "cos", "tan", "cot", "sec", "csc",
                             "asin", "acos", "atan", "sinh", "cosh", "tanh",
                             "coth", "sech", "csch", "asinh", "atan", "abs"})


def dominio(e: mx.Expr, var: str = "x") -> D.Conjunto:
    """Where ``e`` exists, as an exact set of intervals (T-13).

    Three things have to be taken out, and taking out only one of them is the
    usual mistake:

    1. the zeros of its denominators;
    2. the poles the functions bring with them — ``tan(x)`` has one at ``pi/2``
       with no denominator anywhere in the expression;
    3. what each function needs of its argument — ``ln(u)`` needs ``u > 0``,
       ``asin(u)`` needs ``|u| <= 1``, ``atanh(u)`` needs ``|u| < 1`` and ``acosh(u)``
       needs ``u >= 1``.

    The third group is resolved with the very same sign chart that solves an
    inequality, which is not an economy: the condition ``u > 0`` *is* an inequality,
    and answering it with a different method would be answering it twice.
    """
    if not mx.depends(e, var):
        return D.Conjunto() if mx.evaluate(e) is None else D.REALES
    # TRIED AND REVERTED: normalising the reciprocals here, so that `csc(x)` and
    # `1/sin(x)` take the same branch, broke ten tests in three files. It is the
    # right idea and the wrong place — the poles branch and the denominators
    # branch need to AGREE, not one of them to disappear. The inconsistency is
    # real (`csc(x)` publishes fewer holes than `1/sin(x)` for one function) and
    # it stays declared rather than half-fixed.
    resultado = D.REALES
    # El periodo del DOMINIO, que es el periodo de la expresion: si
    # `f(x + p) = f(x)` entonces `f` existe en `x + p` exactamente cuando
    # existe en `x`. Se declara para que `contiene` doble y `texto` lo diga,
    # porque los huecos de mas abajo son los de UN periodo, y quitarlos de
    # toda la recta solo es correcto si se le dice a la recta que se repite.
    dominio_periodo = D.periodo_minimo(e, var)
    if dominio_periodo is None and D.periodo(e) is not None:
        # 2·sen x·cos x/sen 2x vale 1 donde existe: sin periodo mínimo como función,
        # pero sus huecos (kπ/2) sí se repiten. Sin declararlo, el texto publicaba
        # los de un periodo como si fueran todos (auditoría 2026-10-12): se toma el
        # periodo de los denominadores
        from math import gcd

        for den in D.denominadores(e):
            per = D.periodo_minimo(den, var) if mx.depends(den, var) else None
            if per:
                dominio_periodo = per if dominio_periodo is None else Fraction(
                    dominio_periodo.numerator * per.numerator
                    // gcd(dominio_periodo.numerator, per.numerator),
                    gcd(dominio_periodo.denominator, per.denominator))
        if dominio_periodo is None:
            dominio_periodo = D.periodo(e)


    for denominador in D.denominadores(e):
        ceros_del = ceros(denominador, var)
        if ceros_del is not None:
            puntos = [p for p in (_a_punto(c) for c in ceros_del) if p is not None]
        else:
            # «1/(x^2 - 1)» is a denominator with no pi in it, so it is a finite
            # set of ordinary points and not a chart of multiples of pi
            puntos = ceros_en_puntos(denominador, var) or []
        if ceros_del is None and puntos == []:
            raise sin_refuso(
                f"no se saben los ceros de «{mx.text(denominador)}», que es "
                "denominador: sin ellos no se sabe dónde deja de existir la "
                "expresión (§5.4)")
        if puntos:
            # `ceros` returns ONE period, and the period's own end is the same
            # point as its start — the rule the sign chart already follows. Here
            # that omission leaked: the denominator `tg(x)` reports its zero at 0
            # and not at `pi`, so `sen(x)/tg(x)` kept `pi` in its domain and
            # published it as a zero where the expression is `0/0`. The domain
            # reports over all of R with a finite list of holes, so the holes
            # have to include the turn the period closes on.
            per = D.periodo_minimo(denominador, var)
            if per:
                extra = [D.punto_pi(per) for c in puntos
                         if c.coeficiente == 0 or c.coeficiente % per == 0]
                puntos = puntos + [q for q in extra
                                   if all(q.coeficiente != r.coeficiente
                                          for r in puntos)]
            resultado = D.quita_puntos(resultado, tuple(puntos))
            if resultado.vacio:
                return D.Conjunto(resultado.intervalos, dominio_periodo)

    for llamada in _llamadas(e):
        nombre, argumentos = llamada.name, llamada.args
        if not argumentos:
            continue
        if nombre in ("tan", "sec"):
            resultado = _sin_polos(resultado, _fn("cos", argumentos[0]), var)
        elif nombre in ("cot", "csc"):
            resultado = _sin_polos(resultado, _fn("sin", argumentos[0]), var)
        for operador, cota in RESTRICCIONES.get(nombre, ()):
            if nombre == "log" and operador == ">" and cota == 1:
                continue          # the second argument is the base, not an input
            resultado = _con_condicion(resultado, argumentos[0], operador, cota,
                                       var)
        if resultado.vacio:
            return D.Conjunto(resultado.intervalos, dominio_periodo)
    return D.Conjunto(resultado.intervalos, dominio_periodo)


def _sin_polos(conjunto: D.Conjunto, funcion: mx.Expr, var: str) -> D.Conjunto:
    """The set with the zeros of ``funcion`` taken out."""
    ceros_del = ceros(funcion, var)
    if ceros_del is None:
        raise sin_refuso(
            f"no se sabe dónde se anula «{mx.text(funcion)}», así que el dominio "
            "no se puede acotar (§5.4)")
    puntos = [p for p in (_a_punto(c) for c in ceros_del) if p is not None]
    return D.quita_puntos(conjunto, tuple(puntos)) if puntos else conjunto


def _con_condicion(conjunto: D.Conjunto, argumento: mx.Expr, operador: str,
                   cota: object, var: str) -> D.Conjunto:
    """Intersect with ``argumento REL cota``.

    Two paths, and which one applies is not a detail: a condition on a periodic
    argument is a sign chart, and a condition on a non-periodic one is not a sign
    chart at all — there is no period to repeat and no lattice of multiples of
    ``pi`` to lay the answer on. ``asin(x)`` needs ``x >= -1``, whose answer is
    ``[-1, inf)`` and has nothing to do with quadrants.
    """
    cota_texto = "0" if cota == 0 else str(cota)
    texto_condicion = f"{mx.text(argumento)} {operador} {cota_texto}"
    if var not in mx.variables(argumento):
        # A constant condition is true or false, not a set to solve for: sqrt(3)
        # asks «3 >= 0», and sending that to the inequality solver made every
        # expression with a constant radical refuse its domain (found 2026-10-05:
        # «3*cos(x) - sqrt(3)/2» had no characteristics at all).
        valor = mx.valor_real(argumento, {})
        if valor is None:
            raise sin_refuso(f"no se puede evaluar «{mx.text(argumento)}»")
        limite = float(cota)
        cumple = {">=": valor >= limite, ">": valor > limite,
                  "<=": valor <= limite, "<": valor < limite,
                  "!=": valor != limite}.get(operador)
        if cumple is None:
            raise sin_refuso(f"operador desconocido «{operador}»")
        return conjunto if cumple else D.Conjunto((), conjunto.periodo)
    diferencia = mx.Sub(argumento, mx.Num(cota) if cota != 0 else mx.ZERO)
    # Which chart applies is decided by periodicity itself, not by whether the
    # zeros happen to be known: «no lo sé» is not «no es periódica», and reading
    # it as such sent every aperiodic condition down the periodic path to be
    # refused there.
    periodica = D.periodo_minimo(diferencia, var) is not None
    try:
        if periodica:
            solucion = resolver_inequidad(texto_condicion, var)
            return conjunto.interseccion(solucion.conjunto)
        carta = _carta_aperiodica(diferencia, var, operador)
        if carta is None:
            raise sin_refuso(
                f"los ceros de «{mx.text(diferencia)}» no son un conjunto finito "
                "de puntos exactos, así que la condición no se puede acotar (§5.4)")
        return conjunto.interseccion(carta)
    except UnsupportedError as exc:
        raise sin_refuso(
            f"el dominio necesita resolver «{texto_condicion}», que es lo que "
            f"pide «{operador} {cota_texto}» sobre el argumento, y no se sabe: "
            f"{exc}") from exc


def ceros_en_puntos(e: mx.Expr, var: str = "x") -> list[D.Punto] | None:
    """Zeros of ``e`` as exact points on the line, when they are finitely many.

    Only polynomials in the variable itself qualify. A trigonometric zero is a
    multiple of ``pi`` and there are infinitely many of those, so they cannot be
    sorted into a line of intervals the way a single root can — that is the whole
    difference between the aperiodic chart and the periodic one.

    ``None`` means «not a finite exact set»: not because the expression has no
    zeros, but because this engine cannot name all of them.
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if not mx.depends(e, var):
        return None
    trig = {"sin", "cos", "tan", "cot", "sec", "csc"}
    if any(llamada.name in trig for llamada in _llamadas(e)):
        return None                      # a trig function: infinitely many zeros
    q = P.as_poly(e)
    if q is None or P.atoms_of(q) or P.real_variables(q) - {var}:
        # exponenciales, logaritmos, raíces, Lambert…: el resolvedor general, y solo
        # si da TODOS los ceros y todos exactos
        return _ceros_generales(e, var)
    from academic_core.domain.circuits.mathlab import ecuaciones as E

    # `completar=True`: a sign chart built from HALF the critical points is not an
    # unfinished answer, it is a wrong one. `x**3 - 2x > 0` has three zeros and two
    # of them are not rational, and the chart would draw two boundaries where there
    # are three.
    raices, _ = E._raices_reales(q, mx.Sym(var), completar=True)
    puntos: list[D.Punto] = []
    for raiz in raices:
        valor = mx.exact_value(raiz)
        if valor is not None:
            puntos.append(D.punto(valor))
            continue
        if mx.depends(raiz, var) or any(llamada.name != "sqrt"
                                        for llamada in _llamadas(raiz)):
            return None      # not a number this engine can place on the line
        # `sqrt(2)` is not a rational and it is not a multiple of `pi`, and it IS a
        # point on the line. `Punto` has a third form for exactly that, whose own
        # docstring gives the reason: the chart used to place a critical point ONLY
        # on the grid of multiples of `pi`.
        puntos.append(D.Punto(expresion=raiz))
    # Ordered BY VALUE and not by coefficient. An expression point has coefficient
    # zero, so sorting by it would put every radical at the origin and build the
    # intervals in the wrong order — a chart with its ends swapped.
    return sorted(puntos, key=lambda punto: punto.valor())


def _ceros_generales(e: mx.Expr, var: str) -> list[D.Punto] | None:
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    try:
        r = EG.resolver(e, var)
    except Exception:  # noqa: BLE001
        return None
    if not r.completo or any(s.exacta is None for s in r.soluciones):
        return None
    puntos = []
    for s in r.soluciones:
        v = mx.exact_value(s.exacta)
        puntos.append(D.punto(v) if v is not None else D.Punto(expresion=s.exacta))
    return sorted(puntos, key=lambda punto: punto.valor())


def _carta_aperiodica(e: mx.Expr, var: str, operador: str) -> D.Conjunto | None:
    """``e REL 0`` when ``e`` has finitely many zeros, as intervals on the line.

    The same argument as the periodic chart: between two consecutive zeros a
    continuous function cannot change sign, so one sample per gap settles it. What
    is different is the ends — there is no period to fold them onto, so the outer
    intervals reach to infinity and are signed by a sample of their own.

    Each gap is sampled *inside itself*. Sampling the leftmost gap at the right
    one's midpoint was wrong in a way that only showed on the unbounded gaps,
    where the midpoint does not exist: the sample landed in the neighbouring gap
    and the answer came out empty.
    """
    puntos = ceros_en_puntos(e, var)
    if puntos is None or not puntos:
        return None
    if D.denominadores(e):
        raise sin_refuso(
            "una expresión con denominador no se acota por carta aperiodica: "
            "habría que quitar antes sus polos (§5.4)")
    cierra = operador.endswith("=")
    # The gaps are cut by the POINTS, not by their coefficients. A point that is an
    # expression has coefficient zero, so reading the coefficients turned every
    # radical into the origin: `x**2 - 2 > 0` had two critical points at `0` and the
    # chart drew one gap, sampled the single region it knew, and published the empty
    # set. `x**3 - 2x > 0` published `(-inf, 0)`. Three answers, all wrong, none of
    # them flagged as uncertain.
    #
    # So the endpoint is the `Punto` itself, and its POSITION is `valor()`. The two
    # are different questions and mixing them is what dropped the points: `Punto`
    # carries the exact expression for printing and `valor()` the number for sampling.
    piezas: list[D.Intervalo] = []
    for indice, izquierda in enumerate([None] + puntos):
        derecha = puntos[indice] if indice < len(puntos) else None
        if izquierda is not None and derecha is not None and izquierda == derecha:
            continue
        if izquierda is None:
            muestra = derecha.valor() - 1
        elif derecha is None:
            muestra = izquierda.valor() + 1
        else:
            muestra = (izquierda.valor() + derecha.valor()) / 2
        valor = mx.evaluate(e, {var: float(muestra)})
        if valor is None or abs(valor.imag) > 1e-9:
            continue
        if not _cumple(valor.real, operador):
            continue
        # an unbounded end is open: printing «(0, ∞]» claims a point at infinity
        piezas.append(D.Intervalo(izquierda, derecha,
                                  izquierda is None or not cierra,
                                  derecha is None or not cierra))
    if not piezas:
        return D.Conjunto()
    return D.desde_intervalos(piezas)
