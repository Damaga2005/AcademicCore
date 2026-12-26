# SPDX-License-Identifier: MIT
"""Identidades de pitagoras y tangente, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: separar, resolver.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.ecuaciones_base import (
    MOTIVO_SIN_CASO,
    Familia,
    Resolucion,
    _afine,
    _divide_por_constante,
    _numericas,
    _simplifica_base,
    sin_refuso,
)
from academic_core.domain.circuits.mathlab.ecuaciones_directas import (
    _caso_directo,
    _desarrolla_angulos_multiples,
    _valor_exacto,
)
from academic_core.domain.circuits.mathlab.ecuaciones_fase import _caso_fase
from academic_core.domain.circuits.mathlab.ecuaciones_raices import _deduplica
from academic_core.domain.circuits.mathlab.ecuaciones_sustitucion import (
    _caso_polinomio,
    _caso_sustitucion_universal,
    _cuadrado_elimina_una_funcion,
)
from academic_core.domain.circuits.mathlab.ecuaciones_verificacion import (
    _comprobar,
    _publica_si_el_punto_existe,
)


def separar(ecuacion: str) -> tuple[str, str]:
    """``"sin(x) = 1/2"`` → ``("sin(x)", "1/2")``."""
    if "=" not in ecuacion:
        raise sin_refuso(
            "falta el signo «=»: la ecuación tiene que venir con los dos lados, "
            "por ejemplo «sin(x) = 1/2»")
    izquierda, _, derecha = ecuacion.partition("=")
    if not izquierda.strip() or not derecha.strip():
        raise sin_refuso("uno de los dos lados de la ecuación está vacío")
    return izquierda.strip(), derecha.strip()


def resolver(ecuacion: str, var: str = "x") -> Resolucion:
    """Solve a trigonometric equation and return every solution family."""
    izquierda, derecha = separar(ecuacion)
    try:
        a, b = mx.parse(izquierda), mx.parse(derecha)
    except Exception as exc:  # a parse error already says where, in Spanish
        raise sin_refuso(f"no se pudo interpretar la ecuación: {exc}") from exc
    if sorted(mx.variables(a) | mx.variables(b)) not in ([], [var]):
        otras = sorted((mx.variables(a) | mx.variables(b)) - {var})
        raise sin_refuso(
            f"la ecuación tiene más de una incógnita ({', '.join(otras)}): "
            f"ahora mismo solo se resuelve con una, la «{var}»")
    original = mx.Sub(a, b)
    familias, hipotesis, espurias = _casos(original, var)
    if not familias:
        # The expansion PRESERVES THE VALUE, so it cannot answer a different
        # equation — and that is why the ORIGINAL goes first and its answer is the
        # one published. `cos(2x) = 0` already had a clean answer of two families,
        # and expanding first would replace it with four that describe the same set
        # less clearly. The expansion is for the equations with no answer at all,
        # which is where it was missing.
        diferencia = _desarrolla_angulos_multiples(original, var)
        if diferencia != original:
            familias, hipotesis, espurias = _casos(diferencia, var)
    # A family that fails the ORIGINAL equation is not a solution, whatever case
    # produced it. Each case reported such families in `espurias` and published
    # them anyway, so `cos(x - pi/4)**2 = 1` printed two families that do not
    # satisfy it next to a note saying so. They are removed here, once, for every
    # case — and if nothing is left the answer is «not solved», never «no
    # solutions», because a wrong case is not evidence that there are none.
    validas, descartadas = [], []
    for familia in familias:
        if _comprobar([familia], original, var):
            descartadas.append(familia)
        else:
            validas.append(familia)
    if descartadas:
        espurias = list(espurias) + [
            f"{familia.texto(var)} no satisface la ecuación original y se descarta"
            for familia in descartadas]
        hipotesis = list(hipotesis) + [
            "se descartaron familias que no cumplen la ecuación original; las que "
            "quedan sí la cumplen, pero la lista puede estar incompleta"]
        if not validas:
            hipotesis.append(MOTIVO_SIN_CASO)
    familias = validas
    aproximadas, periodo, sin_reales, exactas_nuevas = _numericas(original, familias, var)
    familias = list(familias) + exactas_nuevas
    if aproximadas:
        hipotesis = list(hipotesis) + [
            f"{len(aproximadas)} solución(es) por periodo no tienen forma exacta "
            "aquí: se dan encerradas por bisección en un intervalo donde la función "
            "cambia de signo (teorema de Bolzano), con su cota de error, y se "
            "repiten con el periodo"]
    if sin_reales:
        hipotesis = [h for h in hipotesis if MOTIVO_SIN_CASO not in h] + [
            "no hay soluciones reales: en un periodo completo |f| se mantiene por "
            "encima de lo que su derivada le permite bajar entre dos nodos de la "
            "malla, así que no llega a anularse"]
    refusos = tuple(h for h in hipotesis if MOTIVO_SIN_CASO in h)
    return Resolucion(tuple(familias), hipotesis=tuple(h for h in hipotesis
                                                       if h not in refusos),
                      espurias=tuple(espurias), refusos=refusos,
                      aproximadas=tuple(aproximadas), periodo=periodo,
                      sin_soluciones_reales=sin_reales)


def _casos(f: mx.Expr, var: str):
    """The case analysis, in the order that avoids dividing by something."""
    # «f(x) = 0» arrives as «f(x) - 0», and that trailing zero hides the single
    # subtraction the cases rest on. Taken off HERE rather than inside the first
    # case: every case needs it, and a case that does not know about it refuses
    # an equation it could solve — which is how «x = 0» ended up unresolved.
    while isinstance(f, mx.Sub) and f.right == mx.ZERO and isinstance(f.left, mx.Sub):
        f = f.left
    directo = _caso_directo(f, var)
    if directo is not None:
        return directo
    fase = _caso_fase(f, var)
    if fase is not None:
        return fase
    racional = _caso_racional(f, var)
    if racional is not None:
        return racional
    polinomio = _caso_polinomio(f, var)
    if polinomio is not None:
        return polinomio
    lineal = _caso_lineal(f, var)
    if lineal is not None:
        return lineal
    producto = _caso_producto(f, var)
    if producto is not None:
        return producto
    tangente = _caso_tangente(f, var)
    if tangente is not None:
        return tangente
    # sen(x) + sen(2x) = 0 es sen(x)·(1 + 2cos(x)) = 0: con t = tg(x/2) salía con arcotangentes
    desarrollada = _desarrolla_angulos_multiples(f, var)
    if desarrollada != f and (producto := _caso_producto(desarrollada, var)) is not None:
        return producto
    universal = _caso_sustitucion_universal(
        _desarrolla_angulos_multiples(f, var), var)
    if universal is not None:
        return universal
    cuadrado = _cuadrado_elimina_una_funcion(
        _desarrolla_angulos_multiples(f, var), var)
    if cuadrado is not None:
        return cuadrado
    # No case matched. That is *not* the same as «there is no solution»: it is
    # «this engine does not solve this», and the difference is the whole point of
    # §5.4. Saying «no solutions» here would be a false answer presented with
    # the same confidence as a solved one.
    return [], [MOTIVO_SIN_CASO], []


# --- case 5: a·x + b = c ------------------------------------------------------


def _caso_lineal(f: mx.Expr, var: str):
    """``a·var + b = c``, and the two constant cases around it.

    The most elementary equation there is, and it was missing. That is not a
    cosmetic gap: ``ceros`` asks the solver for the zeros of a denominator, gets
    «I don't solve this one», and then has to keep a point that does not exist —
    ``sen(x)/x`` published a zero at 0 because ``x = 0`` was out of reach. The
    quotient filter asks the DOMAIN now, which is the right dependency, and this
    case closes the equation for its own sake.

    Three outcomes and they are not interchangeable:

    * ``a ≠ 0``: one solution, ``x = (c - b)/a``, as a family of step 0;
    * ``a = 0`` and ``b = c``: every ``x``, which is not a family and is refused;
    * ``a = 0`` and ``b ≠ c``: NO solution, and that one is said as such —
      a contradiction is the one case where «no hay soluciones» is the answer.
    """
    if not isinstance(f, mx.Sub):
        return None
    izquierda, derecha = f.left, f.right
    cte = _valor_exacto(derecha)
    if cte is None:
        izquierda, derecha = derecha, izquierda
        cte = _valor_exacto(izquierda)
    if cte is None:
        return None
    a, b = _afine(izquierda, var)
    if a is None or a == 0:
        # The left side is not a constant, it is something this case cannot
        # handle — x^2, sin(x), 1/x. Calling that «una constante» produced
        # «x^2 = 0 no tiene soluciones», which is a false answer with the same
        # confidence as a solved one: x = 0 IS a solution.
        if mx.variables(izquierda):
            return None
        if mx.exact_value(izquierda) == mx.exact_value(derecha):
            return None              # every x solves it: not a family, refused
        return ([], ["una constante distinta de otra no tiene soluciones: el "
                     "miembro izquierdo no depende de x y no puede igualar al "
                     "derecho"], [])
    base = _simplifica_base(_divide_por_constante(
        _simplifica_base(mx.Sub(derecha, b)) if b != mx.ZERO
        else _simplifica_base(derecha), a))
    if mx.exact_value(base) is not None:
        base = mx.Num(Fraction(mx.exact_value(base)))        # 1, y no −(−1)
    metodo = (f"a·{var} + b = c con a = {_frac(a)} y b = {mx.text(b)}: "
              f"la ecuación lineal se deshace en una sola solución, "
              f"x = (c - b)/a")
    familia = Familia(base, mx.ZERO, metodo,
                      "una solución aislada, no una familia: el paso es 0 y no "
                      "hay ningún k que la mueva")
    espurias = _comprobar([familia], f, var)
    return [familia], ["la ecuación es lineal y tiene una única solución"], espurias


def _frac(a: Fraction) -> str:
    return str(a)


def _caso_racional(f: mx.Expr, var: str):
    """``N/D = 0`` reduces to ``N = 0``, and that is the whole strategy (T-20).

    This is the case that makes a reciprocal equation solvable at all:
    ``sec(x) = 1`` is ``1/cos(x) - 1 = 0``, whose rational normal form is
    ``(1 - cos(x)) / cos(x)``. Its zeros are the zeros of the **numerator**, never
    the denominator's — the points where the denominator dies are poles, and a
    pole is not a solution to anything.

    The pre-pass that turns ``sec`` into ``1/cos`` lives in :func:`_a_cocientes`
    rather than here, because a rule that expands and another that shrinks cannot
    share a fixed point.
    """
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    f = inequaciones_resolucion._a_cocientes(f)
    if not mx.depends(f, var):
        return None
    ratio = P.as_ratio(f, var)
    if ratio is None or ratio.is_constant_ratio():
        return None
    # to_expr rebuilds the expression faithfully but not canonically: it comes back
    # as «1*cos(x) + (-1)*sin(x)», and no case below recognises that shape. One pass
    # of the normaliser turns it into «cos(x) - sin(x)», which they all do.
    from academic_core.domain.circuits.mathlab import trig as T

    numerador = T.simplify(P.to_expr(ratio.numerator))
    if mx.text(numerador) == mx.text(f):
        return None                     # nothing was actually divided out
    if mx.exact_value(numerador) == 0:
        return [], ["el numerador se anula en todas partes, así que la ecuación "
                    "se cumple siempre que el denominador no se anule"], []
    hipotesis = [f"el lado izquierdo se lleva a un cociente: se multiplica por el "
                 f"denominador y queda «{mx.text(numerador)} = 0». Los puntos donde "
                 f"el denominador se anula son polos, no soluciones"]
    familias, h, espurias = _casos(numerador, var)
    # Multiplying by the denominator ADDS candidates: every zero of that denominator
    # now satisfies `N/D = 0`, and none of them satisfies the equation, because the
    # equation is not posed there. `1/tg(x)*sen(x) = 0` becomes `sen(x) = 0` over
    # `tg(x)`, and `x = 0` solves THAT \u2014 where the original is `1/0`.
    #
    # The hypothesis said the poles were not solutions; this makes it true. Asked of
    # the DOMAIN and never of the evaluator, which at `x = pi/2` sees `tg = 1.6*10^16`
    # and calls a pole a large ordinary number.
    if familias:
        publicables = _publica_si_el_punto_existe(familias, f, var)
        if publicables is None:
            return [], hipotesis + list(h), []
        familias = publicables
        espurias = _comprobar(familias, f, var)
    hipotesis = hipotesis + list(h)
    return familias, hipotesis, espurias


def _factores_planos(e: mx.Expr) -> list[mx.Expr]:
    """``e`` as the factors of a product, with a non-negative power folded in.

    ``Mul`` takes only two children, so a product is a nest of two-child nodes and
    has to be flattened. ``sen(x)^2·cos(x)`` counts as two factors, because
    ``a^k = 0`` exactly when ``a = 0`` for a non-negative ``k`` — and a NEGATIVE
    power is left alone, since ``1/sen(x)`` has no zeros to contribute and putting
    it in the list would be claiming that the product has a root where it has none.
    """
    if isinstance(e, mx.Mul):
        return _factores_planos(e.left) + _factores_planos(e.right)
    if isinstance(e, mx.Pow) and isinstance(e.exponent, mx.Num) \
            and e.exponent.value.denominator == 1 and e.exponent.value >= 0:
        return _factores_planos(e.base)
    return [e]


def _saca_nombre(factorizado: mx.Expr) -> str:
    """The common factor of a factored expression, written for the trace."""
    factores = [g for g in _factores_planos(factorizado)
                if not isinstance(g, mx.Num)]
    comun = [g for g in factores
             if sum(1 for h in factores if mx.text(h) == mx.text(g)) > 1]
    return "·".join(mx.text(g) for g in comun) or mx.text(factorizado)


def _factores_de_un_termino(e: mx.Expr) -> list[mx.Expr]:
    """A term as a flat list of factors, its numeric coefficient last."""
    if isinstance(e, mx.Mul):
        salida: list[mx.Expr] = []
        for hijo in (e.left, e.right):
            salida.extend(_factores_de_un_termino(hijo))
        return salida
    return [e]


def _saca_factor_comun(f: mx.Expr, var: str):
    """``sen(x) + 2·sen(x)·cos(x)`` as ``sen(x)·(1 + 2·cos(x))``, or ``None``.

    This is the step that was missing between the multiple angle and the product
    rule. ``sen(x) + sen(2x) = 0`` develops to ``sen x + 2sen x cos x``, and the
    product rule cannot see a product in that: it is written as a SUM, with the
    factor repeated in each term instead of pulled out in front. Factoring it gives
    ``sen x·(1 + 2cos x) = 0``, which asks the two questions the engine can already
    answer on its own — ``sen x = 0`` and ``cos x = -1/2``.

    **The result is checked by SAMPLING before it is used.** A factorisation that is
    not one is a different equation, and the cheapest way to be wrong here is to be
    wrong quietly: the guard is the value at seven points, and if they disagree by
    anything the answer is ``None``. Asking the DOMAIN would not do — both forms
    exist wherever either does — and asking the algebra would mean trusting the
    algebra that is being checked.
    """
    from academic_core.domain.circuits.mathlab.trig import _terminos

    if not isinstance(f, (mx.Add, mx.Sub)):
        return None
    terminos = [termino for _, termino in _terminos(f) if termino is not None]
    if len(terminos) < 2:
        return None

    listas = []
    for coeficiente, termino in _terminos(f):
        if termino is None:
            continue
        # The coefficient is PART of the term. Leaving it out is how
        # `cos x - 2cos x sin x` came out as `cos x(cos x - sin x)` — a different
        # function — and the sampling below caught it, which is what it is for.
        factores = _factores_de_un_termino(termino)
        if coeficiente is not None and coeficiente != 1:
            factores = [mx.Num(coeficiente)] + factores
        if not any(not isinstance(g, mx.Num) for g in factores):
            return None               # a constant term: nothing common to pull out
        listas.append(factores)
    if len(listas) < 2:
        return None

    comun: list[mx.Expr] = []
    for factor in listas[0]:
        if isinstance(factor, mx.Num):
            continue
        clave = mx.text(factor)
        if all(any(mx.text(g) == clave for g in otros) for otros in listas[1:]):
            comun.append(factor)
    if not comun:
        return None

    comas_claves = {mx.text(g) for g in comun}

    def cociente(factores: list[mx.Expr]) -> mx.Expr | None:
        quedan = list(factores)
        for clave in comas_claves:
            for i, g in enumerate(quedan):
                if mx.text(g) == clave:
                    quedan.pop(i)
                    break
            else:
                return None
        if not quedan:
            # The term IS the common factor. Its quotient is one, not nothing:
            # `sen x + 2 sen x cos x` has a term that is exactly `sen x`, and
            # returning None here is what made this refuse every equation it was
            # written for.
            return mx.Num(1)
        salida = quedan[0]
        for g in quedan[1:]:
            salida = mx.Mul(salida, g)
        return salida

    cocientes = []
    for factores in listas:
        c = cociente(factores)
        if c is None:
            return None
        cocientes.append(c)
    if len(cocientes) < 2:
        return None                   # factoring it out would gain nothing

    fuera = cocientes[0]
    for c in cocientes[1:]:
        fuera = mx.Add(fuera, c)
    comun_expr = comun[0]
    for g in comun[1:]:
        comun_expr = mx.Mul(comun_expr, g)
    factorizado = mx.Mul(comun_expr, fuera)

    # The same function, asked of the two forms at seven points.
    comparados = 0
    for k in range(1, 15, 2):
        x = k * 0.37
        antes = mx.valor_real(f, {var: x})
        despues = mx.valor_real(factorizado, {var: x})
        if antes is None or despues is None:
            continue
        comparados += 1
        escala = max(1.0, abs(antes))
        if abs(antes - despues) > 1e-9 * escala:
            return None                # no es la misma función: no se usa
    return factorizado if comparados >= 3 else None


def _puntos_de_un_factor(factor: mx.Expr, var: str) -> list[Familia] | None:
    """Las soluciones de un factor sin funciones trigonométricas (``x² − 1``), si se saben todas y exactas."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    try:
        ceros = RZ.ceros(factor, var)
    except Exception:  # noqa: BLE001 - no se sabe: no se responde
        return None
    if not ceros.completo or not all(r.exacta for r in ceros.raices):
        return None
    return [Familia(r.valor, mx.ZERO, f"{mx.text(factor)} = 0", "una solución aislada") for r in ceros.raices]


def _caso_producto(f: mx.Expr, var: str):
    """``A·B = 0`` is ``A = 0`` or ``B = 0``: one factor at a time.

    The engine already solves ``sen(x) = 0`` and ``cos(x) = 0``; what it could not
    do was notice that a product of them asks both questions at once. ``sen(x)·cos(x)
    = 0`` was refused, and it is the simplest equation in this family — so the
    refusal was not a limitation to declare but a gap that made the whole family
    invisible.

    Every factor has to be answered, and the answers are checked back against the
    ORIGINAL product rather than against each factor: ``A·B = 0`` with a root of
    ``A`` is a root of the product whatever ``B`` does there, and _comprobar is
    what proves it rather than this function.
    """
    if isinstance(f, mx.Sub) and f.right == mx.ZERO:
        f = f.left                      # «A·B - 0» es «A·B», no otra cosa
    if isinstance(f, (mx.Add, mx.Sub)):
        # A sum with a common factor is a product written the long way round. The
        # factors go in front and the rule below asks each of them, so the only
        # thing missing was pulling them out.
        factorizado = _saca_factor_comun(f, var)
        if factorizado is None:
            return None
        parcial = _caso_producto(factorizado, var)
        if parcial is None:
            return None
        familias, hipotesis, espurias = parcial
        comas = "el lado izquierdo se escribe como producto sacando el factor "
        comun = _saca_nombre(factorizado)
        hipotesis = [f"{comas}común «{comun}» y se pregunta cada factor por separado"] \
            + list(hipotesis)
        # checked against the ORIGINAL sum, not against the factored form
        return _deduplica(familias), hipotesis, _comprobar(familias, f, var)
    if not isinstance(f, mx.Mul):
        return None
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    factores = [g for g in _factores_planos(f) if var in mx.variables(g)]
    if len(factores) < 2:
        return None
    familias: list[Familia] = []
    hipotesis = ["un producto se anula si y solo si se anula alguno de sus "
                 "factores, así que la ecuación se parte en una por factor y "
                 "se responden todas"]
    for factor in factores:
        parcial = _casos(mx.Sub(factor, mx.ZERO), var) or ([], [MOTIVO_SIN_CASO], [])
        nuevas, pasos, _ = parcial
        if not nuevas and any(MOTIVO_SIN_CASO in h for h in pasos):
            sueltas = _puntos_de_un_factor(factor, var)
            if sueltas is None:
                return None             # un factor que no se sabe: no se responde
            nuevas, pasos = sueltas, [f"«{mx.text(factor)} = 0» no lleva senos ni cosenos: sus soluciones son puntos sueltos"]
        familias.extend(nuevas)
        hipotesis.extend(pasos)
    if not familias:
        return None
    # ``A·B = 0`` is ``A = 0`` or ``B = 0`` only where the WHOLE PRODUCT exists, and
    # the question is asked of the product, NOT of the factors against each other.
    #
    # Comparing the factors' domains was too strong, and it refused two equations it
    # could answer. ``tg(x)·sen(x) = 0`` has ``tg`` undefined at ``pi/2 + k·pi`` and
    # ``sen`` defined there, so their domains differ and the check said no. But the
    # solutions are ``x = k·pi``, and not one of those is ``pi/2 + k·pi``: the
    # solution set has **no holes at all** and the refusal was an admission of a gap
    # that was not there. The same for ``sen(x)·cos(x)·tg(x) = 0``.
    #
    # So: ask the domain of the PRODUCT and check every published point against it.
    # That is the exact condition — a point solves ``A·B = 0`` when it is a zero of
    # some factor AND the product exists there — and it is neither too strong nor
    # too weak. A point that lands in a hole refuses the whole product, because a
    # family cannot be published with holes in it.
    #
    # Asked of the DOMAIN and never of the evaluator, which at `x = pi/2` sees
    # `cos = 6·10⁻¹⁷` and `tg = 1.6·10¹⁶` and calls the product a large ordinary
    # number where there is nothing at all. Asking «does this exist here?» of a
    # float gets an answer, and that answer is a lie.
    try:
        dominio_producto = inequaciones_resolucion.dominio(f, var)
    except Exception:                       # noqa: BLE001 «no lo sé» es respuesta
        return None
    for familia in familias:
        for k in (-2, -1, 0, 1, 2):
            valor = mx.valor_real(familia.miembro(k, var), {})
            if valor is None:
                return None
            punto = D.Punto(
                expresion=mx.Num(Fraction(valor).limit_denominator(10 ** 9)))
            if not dominio_producto.contiene(punto):
                return None
    espurias = _comprobar(familias, f, var)
    return _deduplica(familias), hipotesis, espurias


def _cociente_de_tangente(f: mx.Expr, var: str):
    """``tg`` and ``cotg`` written as the quotient they are, or ``None``.

    ``as_ratio`` cannot help with ``tg(x) + cos(x) = 0`` because it treats
    ``tg(x)`` as an ATOM: there is no division in ``cos(x) + tg(x)``, so the
    quotient never appears and the rational case never fires. The ratio only exists
    after this rewrite.

    ``tg(u) = sen(u)/cos(u)`` and ``cotg(u) = cos(u)/sen(u)`` are equal wherever
    BOTH sides exist, and they do not exist at the same points: the quotient is dead
    at ``cos(u) = 0`` and the tangent is alive there, and vice versa. So this is not
    something to put in ``trig.simplificar`` \u2014 the solvers read that one, and it would
    change the domain of ``1/tg(x)`` without saying so (\u00a75.7). It is applied HERE,
    once, and every published point is then checked against the domain of the
    ORIGINAL expression, which is where the poles get excluded.
    """
    if not _tiene_tangente_o_cotangente(f):
        return None
    reemplazos = {"tan": ("sin", "cos"), "cot": ("cos", "sin")}

    def reescribe(e: mx.Expr) -> mx.Expr:
        if isinstance(e, mx.Call) and e.name in reemplazos and len(e.args) == 1:
            numerador, denominador = reemplazos[e.name]
            u = e.args[0]
            return mx.Div(mx.Call(numerador, (u,)), mx.Call(denominador, (u,)))
        if isinstance(e, mx.Call):
            return mx.Call(e.name, tuple(reescribe(a) for a in e.args))
        if isinstance(e, mx.Neg):
            return mx.Neg(reescribe(e.arg))
        if isinstance(e, mx.Pow):
            return mx.Pow(reescribe(e.base), e.exponent)
        if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            izquierda, derecha = reescribe(e.left), reescribe(e.right)
            if isinstance(e, mx.Add):
                return mx.Add(izquierda, derecha)
            if isinstance(e, mx.Sub):
                return mx.Sub(izquierda, derecha)
            if isinstance(e, mx.Mul):
                return mx.Mul(izquierda, derecha)
            return mx.Div(izquierda, derecha)
        return e

    cociente = reescribe(f)
    return None if cociente == f else cociente


def _tiene_tangente_o_cotangente(e: mx.Expr) -> bool:
    if isinstance(e, mx.Call):
        return e.name in ("tan", "cot") or any(
            _tiene_tangente_o_cotangente(a) for a in e.args)
    if isinstance(e, mx.Neg):
        return _tiene_tangente_o_cotangente(e.arg)
    if isinstance(e, mx.Pow):
        return _tiene_tangente_o_cotangente(e.base)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return (_tiene_tangente_o_cotangente(e.left)
                or _tiene_tangente_o_cotangente(e.right))
    return False




def _caso_tangente(f: mx.Expr, var: str):
    """``tg(x) + cos(x) = 0``, which is a polynomial in ``sen`` once divided.

    ``tg(x) + cos(x) = 0`` is ``sen(x)/cos(x) + cos(x) = 0``, the rational case
    multiplies by the denominator and gets ``sen(x) + cos²(x) = 0``, and Pythagoras
    turns that into ``sen²(x) - sen(x) - 1 = 0``. Its roots are ``(1 ± √5)/2``, and
    only one of the two is a value of the sine.
    """
    cociente = _cociente_de_tangente(f, var)
    if cociente is None:
        return None
    familias, hipotesis, espurias = _casos(cociente, var)
    if not familias:
        return None
    publicables = _publica_si_el_punto_existe(familias, f, var)
    if publicables is None:
        return None
    hipotesis = [
        "la tangente se escribe como su cociente, que es donde aparece el "
        "denominador; los puntos donde ese denominador se anula quedan fuera, y "
        "no son soluciones de la ecuación original"] + list(hipotesis)
    return publicables, hipotesis, _comprobar(publicables, f, var)
