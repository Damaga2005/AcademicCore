# SPDX-License-Identifier: MIT
"""Divisores racionales, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _misma_familia, _deduplica, _como_polinomio, _raices_reales, _raiz_cubica, _raices_vieta, _legible_producto, _raices_bicuadrada, _limpias, _divisores_racionales, _coeficiente_principal, _divisores, _valor_en.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import trig
from academic_core.domain.circuits.mathlab.ecuaciones_base import (
    Familia,
    _coeficiente_de_pi,
    _inversa,
    _raiz_cuadratica,
    _raiz_exacta,
)


def _misma_familia(a: Familia, b: Familia) -> bool:
    """Whether two families describe the same set of points.

    Comparing the printed base is not enough, and ``cos(x) - cos(x)³ = 0`` shows
    why: it publishes ``x = pi + 2k·pi`` AND ``x = -pi + 2k·pi``, which are one
    family — both are the odd multiples of pi — written two ways. The student counts
    solutions and finds five where there are four, and this function's own comment
    already said that duplicates are a bug worth reporting.

    So the bases are compared BY VALUE through the step: the two are the same when
    their difference is a whole number of steps. Asked of ``mx.valor_real`` and never
    of ``mx.evaluate``, which answers in complex numbers for everything — ``Num(0)``
    arrives as ``0j`` — so a bare ``isinstance(valor, complex)`` guard would reject
    every single comparison here, silently.
    """
    if a.en_x != b.en_x:
        return False
    if not a.en_x:
        return mx.text(a.base) == mx.text(b.base)
    if a.es_punto_unico != b.es_punto_unico:
        return False                        # un punto no es una familia, aunque esté en ella
    return _dentro(a, b) and _dentro(b, a)


def _dentro(a: Familia, b: Familia) -> bool:
    """Si todos los puntos de ``a`` son de ``b``: la diferencia de bases y el paso de ``a`` son pasos enteros de ``b``."""
    if a.en_x != b.en_x or not a.en_x:
        return a.en_x == b.en_x and mx.text(a.base) == mx.text(b.base) and mx.text(a.paso) == mx.text(b.paso)
    va, vb, pa, pb = (mx.valor_real(e, {}) for e in (a.base, b.base, a.paso, b.paso))
    if None in (va, vb, pa, pb):
        return False
    if abs(pb) < 1e-12:
        return abs(pa) < 1e-12 and abs(va - vb) < 1e-9 * max(1.0, abs(va))
    return all(abs(q - round(q)) < 1e-9 * max(1.0, abs(q)) for q in ((va - vb) / pb, pa / pb))


def _deduplica(familias: list[Familia]) -> list[Familia]:
    """The same family twice is a bug the student would report; drop it.

    ``sin(x)³ − sin(x) = 0`` has roots 0, 1 and −1, and the root 0 reaches the
    sine case by more than one route. Compared by value, so that ``pi`` and ``-pi``
    with the same step are recognised as the one family they are.
    """
    salida: list[Familia] = []
    for familia in familias:
        if any(_dentro(familia, visto) for visto in salida):
            continue
        # la que llega puede contener a las que había: x·sen(x) = 0 da antes el punto 0 que la familia 2k·pi
        dentro = [i for i, visto in enumerate(salida) if _dentro(visto, familia)]
        if dentro:
            salida[dentro[0]] = familia
            salida = [f for i, f in enumerate(salida) if i not in dentro[1:]]
        else:
            salida.append(familia)
    return salida


def _como_polinomio(f: mx.Expr, nombre: str, sub: mx.Expr, var: str = "x"):
    """``f`` seen as a polynomial in ``sub``, or ``None``.

    **The argument is checked, and not checking it invents solutions.** Replacing
    every ``cos(·)`` by ``u`` regardless of what is inside turns ``cos(x) + cos(2x)``
    into ``2u``, and the solver then answers ``cos(x) = 0`` — the solutions of a
    DIFFERENT equation — for the equation that was asked. That is the worst thing
    this engine can do: ``cos(x) + cos(2x) = 0`` published ``{pi/2, -pi/2}``, and the
    domain of ``1/(cos(x) + cos(2x))`` inherited two holes that are not holes while
    missing the three that are.

    The guard below could not catch it either: nothing is left over, because
    ``2x`` was deleted along with the ``cos``. A substitution has to be checked
    where it is made, and this is the place.
    """
    comun: list[mx.Expr] = []

    def sustituir(e: mx.Expr) -> mx.Expr:
        if isinstance(e, mx.Call) and e.name == nombre and len(e.args) == 1:
            comun.append(e.args[0])
            return sub
        if isinstance(e, mx.Neg):
            return mx.Neg(sustituir(e.arg))
        if isinstance(e, mx.Pow):
            return mx.Pow(sustituir(e.base), sustituir(e.exponent))
        if isinstance(e, mx.Call):
            return mx.Call(e.name, tuple(sustituir(a) for a in e.args))
        if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(e)(sustituir(e.left), sustituir(e.right))
        return e

    try:
        polinomio = P.as_poly(sustituir(f))
    except Exception:
        return None
    if not polinomio:
        return None
    # Anything left as an *atom* means the substitution never applied to it:
    # 2·cos(x) − 1 is not a polynomial in sin(u), and accepting it as one made
    # the solver report «no hay soluciones» for an equation with four of them.
    if P.atoms_of(polinomio):
        return None
    variables = P.real_variables(polinomio)
    if variables - {sub.name} or sub.name not in variables:
        return None
    # One argument for every call of this name, or there is no single substitution.
    # ``cos(x) + cos(2x)`` is not a polynomial in ``cos(.)``: replacing both by ``u``
    # turns it into ``2u``, and the solver then answers ``cos(x) = 0`` — the
    # solutions of a DIFFERENT equation — for the one that was asked. That is the
    # worst thing this engine can do, and the guard that was here could not see it
    # because nothing is left over: ``2x`` was deleted along with the ``cos``.
    distintos = {mx.text(a) for a in comun}
    if len(distintos) != 1:
        return None
    return polinomio, comun[0]


def _raices_reales(polinomio: P.Polynomial, sub: mx.Expr,
                   completar: bool = True):
    """Exact real roots, with a Spanish reason when there are none to give.

    ``completar`` exists for the caller that needs the roots as POINTS rather than
    as expressions: the inequality sign chart draws one point per zero and cannot
    name a radical, so completing the roots with a quadratic formula would only
    turn a chart it CAN draw into one it refuses. The equation solver wants the
    opposite — there a radical root is a solution, and leaving it out is a wrong
    answer — so it asks for the complete set.
    """
    grado = P.degree_in(polinomio, sub.name)
    if grado < 1:
        return [], "el polinomio es constante y no se anula: no hay solución"
    if grado == 1:
        c0 = polinomio.get((), Fraction(0))
        c1 = polinomio.get(((sub.name, 1),), Fraction(0))
        if c1 == 0:
            return [], "el coeficiente de u se anula: la ecuación es degenerada"
        return [mx.Num(-c0 / c1)], ""
    if grado == 2:
        c2 = polinomio.get(((sub.name, 2),), Fraction(0))
        c1 = polinomio.get(((sub.name, 1),), Fraction(0))
        c0 = polinomio.get((), Fraction(0))
        discriminante = c1 * c1 - 4 * c2 * c0
        if discriminante < 0:
            return [], (f"el discriminante es {discriminante} < 0: no hay raíces "
                        "reales, y por tanto no hay soluciones reales")
        # written as A ± B·sqrt(r) with r square-free: the formula's own shape is
        # «(-0 + sqrt(8/3))/4», and it reached the student as atan((-0 + …)/4)
        return [_raiz_cuadratica(c2, c1, discriminante, 1),
                _raiz_cuadratica(c2, c1, discriminante, -1)], ""
    # Degree three and up. The rational root theorem on its own gives a PARTIAL
    # set, and that partial set was published as if it were the answer:
    # `sen(x)**3 - sen(x)/2` is `-u**3 + u/2`, whose roots are `0`, `+/-1/√2`;
    # the theorem finds `u = 0` and stops, and the engine published `{0, pi}` —
    # four of the SIX solutions, `sen x = 0` gives two and `sen²x = 1/2` gives the
    # other four — saying only now, after 8c680ce, that it had left them out.
    #
    # So the rational roots are divided OUT and what is left is solved exactly.
    # `-4u**3 + 2u` is `-2u(2u**2 - 1)` and `2u**2 - 1` is a quadratic this engine
    # has always done. Not a trick and not numerical: factoring by the rational
    # root, then a closed form for the rest.
    #
    # What is left when a factor of degree three or more SURVIVES is stated, not
    # hidden — `u**5 - 1/32` is one, and proving that its other four roots are
    # complex is not something this engine can do.
    if not completar:
        exactas = [mx.Num(r) for r in _divisores_racionales(polinomio, sub.name)
                   if _valor_en(polinomio, r, sub.name) == 0]
        if exactas:
            return exactas, ("solo se dan las raíces racionales exactas: el resto "
                             "depende de una cúbica o de un grado mayor y se dice "
                             "(§5.4)")
        return [], (f"el polinomio es de grado {grado} y no tiene raíces racionales: "
                    "este motor no resuelve ese caso y no va a devolver un decimal "
                    "disfrazado de solución exacta (§5.4)")

    raices, resto = [], polinomio
    for _ in range(MAX_FACTORES_RACIONALES):
        candidatas = [r for r in _divisores_racionales(resto, sub.name)
                      if _valor_en(resto, r, sub.name) == 0]
        if not candidatas:
            break
        nuevo_resto = resto
        for r in candidatas:
            cociente, residuo = P._divide_linear(
                nuevo_resto, P.add(P.variable(sub.name), P.const(-r)), sub.name)
            if cociente and P.is_zero(residuo):
                nuevo_resto = cociente
                raices.append(mx.Num(r))
        if P.degree_in(nuevo_resto, sub.name) >= P.degree_in(resto, sub.name):
            break                       # no progress: stop rather than loop (§5.5)
        resto = nuevo_resto

    grado_resto = P.degree_in(resto, sub.name)
    if grado_resto == 0:
        return _limpias(raices), ""
    if grado_resto <= 2:
        c2 = resto.get(((sub.name, 2),), Fraction(0))
        c1 = resto.get(((sub.name, 1),), Fraction(0))
        c0 = resto.get((), Fraction(0))
        discriminante = c1 * c1 - 4 * c2 * c0
        if discriminante >= 0:
            raiz = _raiz_exacta(discriminante)
            raices.extend([
                mx.Div(mx.Add(mx.Neg(mx.Num(c1)), raiz), mx.Num(2 * c2)),
                mx.Div(mx.Sub(mx.Neg(mx.Num(c1)), raiz), mx.Num(2 * c2))])
        return _limpias(raices), ""
    if grado_resto == 3:
        # A cubic always has a real root, so refusing it as «irreducible» is refusing
        # arithmetic rather than the engine. Cardano reaches it exactly, and the
        # coefficients are all `Fraction`, so `p`, `q` and the discriminant are exact
        # and the cube roots nest. `cos(3x) + cos(x) = 1` develops to `4c^3 - 2c - 1`,
        # which is one of them.
        #
        # Only `Δ > 0`. `Δ < 0` is the casus irreducibilis: three real roots that
        # Cardano only reaches through COMPLEX cube roots, and writing those down is
        # a worse answer than not writing one (§5.4). `Δ == 0` never arrives, because
        # a cubic with a repeated root has a rational one and the branch above took
        # it.
        cubica = _raiz_cubica(resto, sub.name)
        if cubica is None:
            cubica = _raices_vieta(resto, sub.name)
        if cubica is not None:
            return _limpias(raices + cubica), ""
    if grado_resto == 4:
        bicuadrada = _raices_bicuadrada(resto, sub.name)
        if bicuadrada is not None:
            return _limpias(raices + bicuadrada), ""
    return _limpias(raices), (
        f"el polinomio es de grado {grado}; se han divididos sus factores lineales "
        "y "
        f"queda uno de grado {grado_resto}, que este motor no resuelve. Las raíces "
        "racionales que se han encontrado están todas; de las demás **no puede "
        "afirmar** que sean reales, y eso no es lo mismo que decir que no lo sean "
        "(§5.4)")


def _raiz_cubica(polinomio: P.Polynomial, var: str):
    """The real root of a cubic with ``Δ > 0`` by Cardano, or ``None``.

    The depressed form ``v³ + pv + q`` has the single real root
    ``∛(-q/2 + √Δ) + ∛(-q/2 - √Δ)`` with ``Δ = (q/2)² + (p/3)³``, and going back is
    ``u = v - b/(3a)``. Written with :class:`~mvexpr.Root` so the cube roots nest
    inside the square root rather than becoming decimals, which is the whole
    difference between an exact answer and a rounded one (§5.4).
    """
    c3 = polinomio.get(((var, 3),), Fraction(0))
    c2 = polinomio.get(((var, 2),), Fraction(0))
    c1 = polinomio.get(((var, 1),), Fraction(0))
    c0 = polinomio.get((), Fraction(0))
    if c3 == 0:
        return None
    p = (3 * c3 * c1 - c2 * c2) / (3 * c3 * c3)
    q = (2 * c2 ** 3 - 9 * c3 * c2 * c1 + 27 * c3 * c3 * c0) / (27 * c3 ** 3)
    if p == 0:
        # v³ + q = 0: the one real root is the real cube root of -q. It used to
        # be refused here as «a biquadratic wearing a cubic's coat», and x³ - 2
        # had no exact zero (found 2026-10-06).
        cubica = mx.Root(3, mx.Num(-q))
        b = c2 / (3 * c3)
        return [cubica if b == 0 else
                (mx.Add(cubica, mx.Num(-b)) if b < 0 else mx.Sub(cubica, mx.Num(b)))]
    delta = (q / 2) ** 2 + (p / 3) ** 3
    if delta <= 0:
        return None
    raiz_delta = _raiz_exacta(delta)
    medio = mx.Num(-q / 2)
    v = mx.Add(mx.Root(3, mx.Add(medio, raiz_delta)),
               mx.Root(3, mx.Sub(medio, raiz_delta)))
    return [mx.Sub(v, mx.Num(c2 / (3 * c3)))]


def _raices_vieta(polinomio: P.Polynomial, var: str):
    """The three real roots of a cubic with ``Δ < 0``, exactly, by Viète.

    Cardano reaches them only through complex cube roots (casus irreducibilis).
    The trigonometric form stays real: for ``v³ + pv + q`` with ``p < 0``,
    ``v_k = 2·sqrt(-p/3)·cos(acos((3q/(2p))·sqrt(-3/p))/3 − 2πk/3)``, ``k = 0, 1, 2``,
    and ``u = v − b/(3a)``. Each root is checked numerically against the cubic.
    """
    c3 = polinomio.get(((var, 3),), Fraction(0))
    c2 = polinomio.get(((var, 2),), Fraction(0))
    c1 = polinomio.get(((var, 1),), Fraction(0))
    c0 = polinomio.get((), Fraction(0))
    if c3 == 0:
        return None
    p = (3 * c3 * c1 - c2 * c2) / (3 * c3 * c3)
    q = (2 * c2 ** 3 - 9 * c3 * c2 * c1 + 27 * c3 * c3 * c0) / (27 * c3 ** 3)
    delta = (q / 2) ** 2 + (p / 3) ** 3
    if p >= 0 or delta >= 0:
        return None
    amplitud = _legible_producto(Fraction(2), -p / 3)
    argumento = _legible_producto(3 * q / (2 * p), Fraction(-3) / p)
    # the principal arccos, exactly when the value is notable: acos(-1/2) = 2pi/3
    alfa, multiplo, _nota = _inversa("cos", argumento)
    coeficiente_alfa = _coeficiente_de_pi(alfa) if multiplo else None
    angulo = mx.Div(alfa, mx.Num(Fraction(3)))
    desplazamiento = c2 / (3 * c3)
    salida = []
    for k in range(3):
        if coeficiente_alfa is not None:
            # a notable angle: (alfa - 2k·pi)/3 reduced into [0, 2pi) and written
            # as a multiple of pi, so the root reads 2·cos(2pi/9)
            fase = D.punto_pi((coeficiente_alfa / 3 - Fraction(2 * k, 3)) % 2).expr()
        else:
            fase = mx.Sub(angulo, mx.Mul(mx.Num(Fraction(2 * k, 3)), mx.PI)) if k else angulo
        termino = mx.Mul(amplitud, mx.Call("cos", (fase,)))
        if desplazamiento == 0:
            raiz = termino
        elif desplazamiento < 0:
            raiz = mx.Add(termino, mx.Num(-desplazamiento))
        else:
            raiz = mx.Sub(termino, mx.Num(desplazamiento))
        valor = mx.valor_real(raiz, {})
        if valor is None:
            return None
        residuo = float(c3) * valor ** 3 + float(c2) * valor ** 2 + float(c1) * valor + float(c0)
        if abs(residuo) > 1e-9 * max(1.0, abs(float(c0)), abs(float(c3))):
            return None
        salida.append(raiz)
    return salida


def _legible_producto(c: Fraction, r: Fraction) -> mx.Expr:
    """``c·sqrt(r)`` with the squares of ``r`` taken out: a rational when it is one."""
    n = r.numerator * r.denominator
    c = c / r.denominator
    fuera, d = 1, 2
    while d * d <= n:
        while n % (d * d) == 0:
            n //= d * d
            fuera *= d
        d += 1
    c *= fuera
    if n == 1:
        return mx.Num(c)
    raiz = mx.Root(2, mx.Num(Fraction(n)))
    return raiz if c == 1 else mx.Mul(mx.Num(c), raiz)


def _raices_bicuadrada(polinomio: P.Polynomial, var: str):
    """``a·u⁴ + b·u² + c``: a quadratic in ``u²``, and ``u = ±sqrt`` of each root ≥ 0."""
    if any(e % 2 for monomio in polinomio for _, e in monomio):
        return None
    c4 = polinomio.get(((var, 4),), Fraction(0))
    c2 = polinomio.get(((var, 2),), Fraction(0))
    c0 = polinomio.get((), Fraction(0))
    if c4 == 0:
        return None
    discriminante = c2 * c2 - 4 * c4 * c0
    if discriminante < 0:
        return []
    salida = []
    for signo in (1, -1):
        w = _raiz_cuadratica(c4, c2, discriminante, signo)
        valor = mx.valor_real(w, {})
        if valor is None or valor < 0:
            continue
        r = mx.Root(2, w)
        salida += [r, mx.Neg(r)] if valor > 0 else [mx.ZERO]
    return salida


MAX_FACTORES_RACIONALES = 8


def _limpias(raices: list[mx.Expr]) -> list[mx.Expr]:
    """Each root once, and written as plainly as it can be written.

    ``-4u**3 + 2u`` gives ``u = 0`` twice, and it is one root. The quadratic formula
    hands back ``(-0 + 0)/(-8)`` where the answer is ``1/2``, which is correct and
    unreadable, and a root that turns out to be a plain rational is rebuilt as a
    ``Num`` so that it reads as one.

    Deduplicated by EXACT value where there is one — `exact_value` knows a radical
    that is really a rational — and by the printed text otherwise, because two
    spellings of the same irrational are the same root and the student only has to
    read one of them.
    """
    vistos: dict[str, mx.Expr] = {}
    for raiz in raices:
        valor = mx.exact_value(raiz)
        if valor is not None:
            raiz = mx.Num(valor)
            clave = f"r:{valor}"
        else:
            # The quadratic and cubic formulas hand back `(-0 - sqrt(8))/2` where
            # the answer is `-sqrt(2)`, and `sqrt(19/1728)` where it is
            # `sqrt(57)/72`. Exact either way, and unreadable, which is a different
            # thing from wrong — but the student is owed the readable one.
            raiz = trig.reducir_radicales(raiz).expresion
            clave = "t:" + mx.text(raiz)
        vistos.setdefault(clave, raiz)
    return list(vistos.values())


def _divisores_racionales(polinomio: P.Polynomial, var: str) -> list[Fraction]:
    """Candidates of the rational root theorem, bounded (§5.5).

    When the constant term is zero, ``0`` is a root but the *others* are not
    found by dividing by it: ``u³ − u`` has roots 0, 1 and −1, and returning only
    ``0`` because the theorem degenerated is how half the solutions disappear.
    The polynomial is deflated by ``u`` and the theorem applied to the rest.
    """
    constante = polinomio.get((), Fraction(0))
    if constante == 0:
        desinflado: P.Polynomial = {}
        for monomio, coeficiente in polinomio.items():
            # the name must *disappear* at exponent zero, not stay as (u,0):
            # keeping it means the deflated polynomial still looks constant-free
            # and the recursion never terminates
            clave = tuple(sorted((n, g - 1) for n, g in monomio if g > 0))
            desinflado[clave] = desinflado.get(clave, Fraction(0)) + coeficiente
        if not desinflado:
            return [Fraction(0)]
        return [Fraction(0)] + _divisores_racionales(desinflado, var)
    numerador = abs(constante.numerator)
    denominador = constante.denominator
    principal = _coeficiente_principal(polinomio)
    divisores_n = _divisores(numerador)[:32]
    divisores_d = _divisores(denominador)[:32]
    # The rational root theorem says «divisor of the constant term OVER divisor of
    # the LEADING coefficient». Using only the constant gives ±1 for `1 − 8·u³`,
    # whose root is `1/2` — so `1/cos(x)^3 = 8` came back with no solutions while
    # `1/cos(x)^2 = 4` was solved, and the only difference was the degree.
    #
    # Both sets are generated: this only ADDS candidates, so it cannot lose a root
    # that was being found before, and the cap keeps the bound of §5.5.
    # `q` divides the LEADING coefficient, numerator and denominator both: for
    # `-16·u^4 + 1` that is 1, 2, 4, 8 and 16, which is where 1/2 comes from.
    denominadores_p = [1]
    if principal:
        denominadores_p = (_divisores(abs(principal.numerator))[:32]
                           + _divisores(principal.denominator)[:32]) or [1]
    salida: list[Fraction] = []
    for n in divisores_n:
        for d in divisores_d:
            for signo in (1, -1):
                valor = Fraction(signo * n, d)
                if valor not in salida:
                    salida.append(valor)
    for n in divisores_n:
        for d in denominadores_p:
            for signo in (1, -1):
                valor = Fraction(signo * n, d)
                if valor not in salida:
                    salida.append(valor)
    return salida[:256]


def _coeficiente_principal(polinomio: P.Polynomial) -> Fraction | None:
    """The coefficient of the highest total degree, or ``None`` when there is none.

    A monomial is a tuple of ``(variable, exponent)`` pairs, so the degree is the
    sum of the exponents and not the length of the tuple — which is how the first
    version of this asked for the length of a pair and got a `TypeError`.
    """
    if not polinomio:
        return None
    clave = max(polinomio, key=lambda m: (sum(g for _n, g in m), m))
    return polinomio[clave]


def _divisores(n: int) -> list[int]:
    if n == 0:
        return [1]
    salida = []
    i = 1
    while i * i <= n:
        if n % i == 0:
            salida.extend({i, n // i})
        i += 1
    return sorted(salida)


def _valor_en(polinomio: P.Polynomial, valor: Fraction, var: str) -> Fraction:
    total = Fraction(0)
    for monomio, coeficiente in polinomio.items():
        grado = dict(monomio).get(var, 0)
        total += coeficiente * valor ** grado
    return total
