# SPDX-License-Identifier: MIT
"""Plegado al periodo, en el bloque escindido de ``inequaciones.py``.

Procedencia: escisión por tema de ``inequaciones.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``inequaciones_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-13, inecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Incluye: Helpers compartidos: _en_un_periodo, _punto_limpio, _plegar, _rehacer, _racional_valor, _lineal, _de_lineal, _plegar_lineal, _plegar_mezcla, _hojas, _plegar_suma, _solo_numeros, _racional, _dentro_del_periodo_exacto, _valor_de, _posicion, _punto.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx


def _en_un_periodo(p: D.Punto, periodo: Fraction) -> float:
    """Where a point sits inside one period, as a plain number.

    A multiple of ``pi`` folds exactly, by arithmetic. An expression point folds by
    subtracting whole turns until it is inside, and that is a FLOAT comparison on
    purpose: the alternative is refusing every point the grid cannot hold
    exactly, which is where this started.
    """
    if p.expresion is None:
        return float(p.coeficiente % periodo)
    v = p.valor() / 3.141592653589793
    return v % float(periodo)


def _punto_limpio(e: mx.Expr) -> mx.Expr:
    """A critical point written the way a textbook writes it.

    Two things happen here, and both are about what the READER sees rather than
    about the truth of the answer.

    - Arithmetic over numbers is folded, bottom up. The equation solver reaches
      ``1/3`` through the rational-root theorem and hands it over as
      ``(-0 + 6)/(-18)``, which is true and unreadable; a critical point printed
      that way is a point the reader has to re-derive before they can check it.
      Folding is done with exact rationals, so it cannot change the value.
    - a negative argument is pulled out to a negation, using the identity that
      does not move the point: ``arcsen(-t) = -arcsen(t)`` and
      ``acos(-t) = pi - acos(t)``.

      There is a third spelling here, ``arcsen(-t) = pi - arcsen(t)``, and it is
      WRONG to use: it differs from ``-arcsen(t)`` by exactly ``pi``, so it is a
      different point on the circle unless the expression happens to have period
      ``pi``. It was in this function for one measurement and produced a correct
      answer for ``cosec(x)^2 > 9`` — whose expression does have period pi — which
      is the most dangerous way to be wrong: right for the case you measured and
      wrong for every other.

    None of this changes which point it is. That is the whole requirement.
    """
    if isinstance(e, mx.Call) and e.name in ("asin", "acos", "atan") \
            and len(e.args) == 1:
        v = _racional(_plegar_mezcla(e.args[0]))
        if v is None:
            return e
        if v > 0:
            return mx.Call(e.name, (mx.Num(v),))
        positivo = mx.Call(e.name, (mx.Num(-v),))
        # arcsen and arctan are ODD: arcsen(-t) = -arcsen(t), and the point moves
        # to its mirror through the origin — which is NOT where pi - arcsen(t) is,
        # because that differs from -arcsen(t) by exactly pi, so it is a different
        # place on the circle unless the expression happens to have period pi. That
        # third spelling was in this function for one measurement and got
        # `cosec(x)^2 > 9` right, whose expression does have period pi: right for
        # the case you measured and wrong for every other.
        #
        # arccos is the even one, and even does not mean symmetric: arccos(-t) is
        # the MIRROR point, pi - arccos(t), which is where it actually is.
        return mx.Sub(mx.PI, positivo) if e.name == "acos" else mx.Neg(positivo)
    return _plegar_mezcla(e)


def _plegar(e: mx.Expr) -> mx.Expr:
    """Rebuild ``e`` with the arithmetic over numbers done exactly, bottom up."""
    if isinstance(e, mx.Num):
        return e
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        izquierda, derecha = _plegar(e.left), _plegar(e.right)
        if _solo_numeros(izquierda) and _solo_numeros(derecha):
            try:
                r = _racional_valor(mx.evaluate(_rehacer(e, izquierda, derecha), {}))
            except Exception:              # noqa: BLE001 — «no se» es respuesta
                r = None
            if r is not None:
                return mx.Num(r)
        return _rehacer(e, izquierda, derecha)
    if isinstance(e, mx.Neg):
        interior = _plegar(e.arg)
        if _solo_numeros(interior):
            r = _racional(interior)
            if r is not None:
                return mx.Num(-r)
        return mx.Neg(interior)
    if isinstance(e, mx.Call):
        # into the arguments, because that is where `pi - arcsen((-0 + 6)/(-18))`
        # hides: the arcsine is nested one level down and a rewrite that only looks
        # at the outside leaves it exactly as it was
        limpio = tuple(_punto_limpio(a) for a in e.args)
        return e if limpio == e.args else mx.Call(e.name, limpio)
    return e


def _rehacer(e: mx.Expr, izquierda: mx.Expr, derecha: mx.Expr) -> mx.Expr:
    """``e`` with its two children replaced."""
    if isinstance(e, mx.Add):
        return mx.Add(izquierda, derecha)
    if isinstance(e, mx.Sub):
        return mx.Sub(izquierda, derecha)
    if isinstance(e, mx.Mul):
        return mx.Mul(izquierda, derecha)
    return mx.Div(izquierda, derecha)


def _racional_valor(valor) -> Fraction | None:
    if abs(getattr(valor, "imag", 0.0)) > 1e-12:
        return None
    real = getattr(valor, "real", valor)
    r = Fraction(real).limit_denominator(10 ** 9)
    return r if abs(float(r) - real) < 1e-12 else None


def _lineal(e: mx.Expr) -> tuple[Fraction, Fraction] | None:
    """``e`` as ``racional + racional·pi``, or ``None`` when it is not linear.

    Needed because the canonical form of a point inside one period is a sum with a
    whole number of periods, and folding has to be able to CANCEL those again:
    ``pi - arcsen(-1/3) - pi`` is ``arcsen(1/3)``, and printed unsimplified it is a
    second spelling of a point the answer already had, which the chart then read
    as a different critical point.
    """
    if isinstance(e, mx.Num):
        return Fraction(e.value), Fraction(0)
    if isinstance(e, mx.Const) and e.name == "pi":
        return Fraction(0), Fraction(1)
    if isinstance(e, mx.Neg):
        interior = _lineal(e.arg)
        return None if interior is None else (-interior[0], -interior[1])
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul)):
        izquierda = _lineal(e.left)
        derecha = _lineal(e.right)
        if izquierda is None or derecha is None:
            return None
        if isinstance(e, mx.Mul):
            a, b = izquierda
            c, d = derecha
            if b == 0 and d == 0:
                return a * c, Fraction(0)
            if b == 0 and c == 0:
                return Fraction(0), a * d
            if b == 0:
                return a * c, a * d          # (a)·(c + d·pi)
            if d == 0:
                return c * a, c * b          # (a + b·pi)·(c)
            return None                      # pi² is not linear
        if isinstance(e, mx.Add):
            return izquierda[0] + derecha[0], izquierda[1] + derecha[1]
        return izquierda[0] - derecha[0], izquierda[1] - derecha[1]
    return None


def _de_lineal(r: Fraction, p: Fraction) -> mx.Expr | None:
    """Back to an expression, or ``None`` when it would have to be ``0``."""
    if p == 0:
        return mx.Num(r)
    if r == 0:
        return mx.PI if p == 1 else mx.Mul(mx.Num(p), mx.PI)
    return mx.Add(mx.Num(r), mx.PI if p == 1 else mx.Mul(mx.Num(p), mx.PI))


def _plegar_lineal(e: mx.Expr) -> mx.Expr | None:
    """``e`` folded exactly when it is ``r + p·pi``, else ``None``."""
    lineal = _lineal(e)
    return None if lineal is None else _de_lineal(*lineal)


def _plegar_mezcla(e: mx.Expr) -> mx.Expr:
    """Fold every linear part of the tree exactly, leave the rest alone.

    A point inside one period is usually ``pi - arcsen(-1/3) - pi``: a linear part
    that cancels completely and one function call that does not. Folding the whole
    expression as linear leaves the ``pi`` in it, and then the chart holds two
    spellings of one point — ``asin(1/3)`` and ``pi - asin(-1/3) - pi`` — finds it
    cannot establish their order, and refuses an inequality it can otherwise
    answer.

    So the linear leaves are gathered, folded among themselves, and put back once.
    Anything that is not linear is returned untouched, which is not a failure: a
    function call is a value nobody here can expand, and its presence is exactly
    why the point is not a multiple of pi.
    """
    if isinstance(e, mx.Num):
        return e
    if isinstance(e, mx.Const):
        return e
    if isinstance(e, mx.Neg):
        interior = _plegar_mezcla(e.arg)
        lineal = _lineal(interior)
        return mx.Neg(interior) if lineal is None else _de_lineal(-lineal[0],
                                                                  -lineal[1])
    if isinstance(e, mx.Call):
        if e.name in ("asin", "acos", "atan") and len(e.args) == 1:
            return _punto_limpio(e)
        args = tuple(_plegar_mezcla(a) for a in e.args)
        return e if args == e.args else mx.Call(e.name, args)
    if isinstance(e, mx.Mul):
        izquierda, derecha = _plegar_mezcla(e.left), _plegar_mezcla(e.right)
        producto = None
        if _lineal(izquierda) and _lineal(derecha):
            producto = _lineal(_rehacer(e, izquierda, derecha))
        return _de_lineal(*producto) if producto is not None \
            else _rehacer(e, izquierda, derecha)
    if isinstance(e, (mx.Add, mx.Sub)):
        return _plegar_suma(_hojas(e))
    return e


def _hojas(e: mx.Expr, signo: int = 1) -> list[tuple[int, mx.Expr]]:
    """The terms of a sum with their signs, stopping at anything not a sum."""
    if isinstance(e, mx.Add):
        return _hojas(e.left, signo) + _hojas(e.right, signo)
    if isinstance(e, mx.Sub):
        return _hojas(e.left, signo) + _hojas(e.right, -signo)
    if isinstance(e, mx.Neg):
        return _hojas(e.arg, -signo)
    return [(signo, e)]


def _plegar_suma(hojas: list[tuple[int, mx.Expr]]) -> mx.Expr:
    """Sum: the linear terms folded into one, the others left in place.

    Folding only when BOTH sides are linear is not enough, and the case that needs
    it is the ordinary one: ``pi - arcsen(-1/3) - pi`` has a ``pi`` on each side of
    a function call, so the two never meet. Gathered, they cancel, and what is left
    is the point itself.

    The subtraction is a real ``Sub`` and not ``Add`` with a negated child, because
    ``text`` promises that reading back what it wrote gives the same expression —
    and ``pi - arcsen(1/3)`` reads back as a ``Sub``, while ``pi + -arcsen(1/3)``
    reads back as the ``Add`` it was printed from. A printer fix would have been the
    wrong place to solve this.
    """
    racional, por_pi = Fraction(0), Fraction(0)
    partes: list[tuple[int, mx.Expr]] = []
    for signo, hoja in hojas:
        # the leaves are folded too, or `pi - arcsen(-1/3)` keeps the negative
        # argument that the identity two lines above exists to remove
        hoja = _plegar_mezcla(hoja)
        if isinstance(hoja, mx.Neg):
            hoja, signo = hoja.arg, -signo
        lineal = _lineal(hoja)
        if lineal is None:
            partes.append((signo, hoja))
        else:
            racional += signo * lineal[0]
            por_pi += signo * lineal[1]
    if racional or por_pi:
        partes.insert(0, (1, _de_lineal(racional, por_pi)))
    if not partes:
        return mx.Num(0)
    salida = partes[0][1] if partes[0][0] > 0 else mx.Neg(partes[0][1])
    for signo, hoja in partes[1:]:
        salida = mx.Add(salida, hoja) if signo > 0 else mx.Sub(salida, hoja)
    return salida


def _solo_numeros(e: mx.Expr) -> bool:
    """Whether the tree is arithmetic over numbers and nothing else.

    The discipline that keeps ``pi - arcsen(1/3)`` from being read as a number:
    evaluating an expression with no free variable in it gives a value for almost
    any constant, so «no unknowns left» is NOT enough to decide that a number can
    be written down. It has to be built only out of numbers.
    """
    if isinstance(e, mx.Num):
        return True
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return _solo_numeros(e.left) and _solo_numeros(e.right)
    if isinstance(e, mx.Neg):
        return _solo_numeros(e.arg)
    return False


def _racional(e: mx.Expr) -> Fraction | None:
    """The exact rational ``e`` is, or ``None`` when it is not one."""
    if isinstance(e, mx.Num):
        return Fraction(e.value)
    if not _solo_numeros(e):
        return None
    try:
        valor = mx.evaluate(e, {})
    except Exception:                      # noqa: BLE001 — any failure is «no»
        return None
    if valor is None or abs(valor.imag) > 1e-12:
        return None
    racional = Fraction(valor.real).limit_denominator(10 ** 9)
    return racional if abs(float(racional) - valor.real) < 1e-12 else None


def _dentro_del_periodo_exacto(punto: D.Punto, periodo: Fraction) -> D.Punto:
    """A point moved into ``[0, periodo·pi]`` as an EXPRESSION, exactly.

    The same point has several exact spellings — ``-arcsen(1/3)`` and
    ``pi - arcsen(1/3)`` are one place on the circle — and which one a chart keeps
    used to be decided by which came off the list first. So the answer to
    ``cosec(x)^2 <= 9`` ended at ``-arcsen(1/3)`` with a duplicate of the other end
    as a separate piece: two intervals, one point, and a set whose shape no
    textbook uses.

    Adding whole periods is arithmetic on the expression, so nothing is rounded. The
    move is repeated because folding the linear terms can push the value back out:
    ``-2·pi - arcsen(1/3)`` comes out of the first fold, and it needs three more
    periods before it is inside.
    """
    if punto.expresion is None:
        return punto
    largo = float(periodo) * 3.141592653589793
    expresion = _plegar_mezcla(punto.expresion)
    for _ in range(6):
        valor = _valor_de(expresion)
        if valor is None:
            break
        # NEGATIVE of the floor, because the periods are ADDED: a point at -0.34
        # with a period of pi is at 2.80, one period up, not one period down.
        vueltas = -math.floor(valor / largo)
        if vueltas == 0:
            break
        cuantos = Fraction(vueltas * periodo)
        expresion = _plegar_mezcla(
            mx.Add(expresion, mx.PI if cuantos == 1
                   else mx.Mul(mx.Num(cuantos), mx.PI)) if cuantos > 0
            else mx.Sub(expresion, mx.PI if cuantos == -1
                        else mx.Mul(mx.Num(-cuantos), mx.PI)))
    return punto if expresion == punto.expresion else D.Punto(expresion=expresion)


def _valor_de(expresion: mx.Expr) -> float | None:
    try:
        valor = mx.evaluate(expresion, {})
    except Exception:                      # noqa: BLE001 — «no se» es respuesta
        return None
    if valor is None or abs(getattr(valor, "imag", 0.0)) > 1e-12:
        return None
    return float(valor.real)


def _posicion(punto: D.Punto, periodo: Fraction) -> float:
    """Where a point sits in one period, in units of ``pi``, to nine decimals.

    Nine decimals is the tolerance for calling two spellings the same point.
    Without it the grid carried ``0.108173247`` twice — once for ``arcsen(1/3)``
    and once for ``pi + arcsen(1/3)`` — and two spellings of one point became two
    critical points, which produced zero-width gaps and endpoints that a reader
    cannot match up.
    """
    return _en_un_periodo(punto, periodo)


def _punto(valor: Fraction) -> D.Punto:
    return D.punto_pi(valor)
