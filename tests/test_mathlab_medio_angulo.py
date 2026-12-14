# SPDX-License-Identifier: MIT
"""La familia del medio ángulo, entera: ocho de las diez formas no estaban."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.mathlab import inequaciones_resolucion
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import trig_motor_reglas

#: ``(expresion, lo que queda, objetivo, conserva el dominio)``.
#
#: The ``conserva`` column is the whole point of this file. It is ``True`` for two
#: of the eight and was measured, not assumed: the domains were computed with
#: ``dominio()`` for both sides and compared as sets. The six that change the
#: domain are not in ``simplify`` — which the solvers read — because an expression
#: that GAINS a point in its domain hands the inequality solver a solution at a
#: point where the original cannot be evaluated.
FAMILIA = [
    ("sin(x)/(1 + cos(x))", "tan(x/2)", "simplify", True),
    ("sin(x)/(1 - cos(x))", "cot(x/2)", "simplify", True),
    ("(1 - cos(x))/sin(x)", "tan(x/2)", "medio_angulo", False),
    ("(1 + cos(x))/sin(x)", "cot(x/2)", "medio_angulo", False),
    ("cos(x)/(1 + sin(x))", "(1 - tan(x/2))/(1 + tan(x/2))", "racional", False),
    ("(1 - sin(x))/cos(x)", "(1 - tan(x/2))/(1 + tan(x/2))", "racional", False),
    ("1/(1 + sin(x))", "(1 - sin(x))/cos(x)^2", "racional", False),
    ("1/(1 - sin(x))", "(1 + sin(x))/cos(x)^2", "racional", False),
]


def _aplica(texto: str, objetivo: str) -> mx.Expr:
    e = mx.parse(texto)
    if objetivo == "simplify":
        return trig_motor_reglas.simplify(e)
    if objetivo == "medio_angulo":
        return trig_motor_reglas.medio_angulo(e).expresion
    return trig_motor_reglas.medio_angulo_racional(e).expresion


def _dominio(texto: str) -> str:
    return inequaciones_resolucion.dominio(mx.parse(texto)).texto() or "(todo)"


@pytest.mark.parametrize("expresion,esperado,objetivo,conserva", FAMILIA)
def test_cada_forma_del_medio_angulo_se_escribe_como_el_libro(
        expresion, esperado, objetivo, conserva):
    assert mx.text(_aplica(expresion, objetivo)) == esperado


@pytest.mark.parametrize("expresion,esperado,objetivo,conserva", FAMILIA)
def test_el_valor_coincide_donde_los_dominios_se_solapan(
        expresion, esperado, objetivo, conserva):
    """Same number wherever both are defined — sampled, and saying where it is not.

    The sampling has to skip the documented holes. A pole seen by a float is a
    very large number rather than an absence, and one of them (``x = 3·pi/2``)
    evaluates to a plain ``0`` instead, so the skip is on the DOMAIN and not on a
    magnitude threshold. Sampling ``1/(1-sin x)`` without that skip reports one
    false discrepancy out of 499 points, and it is the hole the docstring names.
    """
    e, s = mx.parse(expresion), _aplica(expresion, objetivo)
    fuera = _agujeros(expresion, mx.text(s))
    distintos = 0
    # inside one period, where `dominio()` is right; both forms have period 2·pi
    for j in range(1, 500):
        x = j * 2 * math.pi / 500
        # a sample that lands on a hole is a sample of the hole, not of the
        # identity: the two forms disagree THERE by construction, which is what
        # `conserva=False` is saying
        if round(x / math.pi * 2) in fuera:
            continue
        antes, despues = mx.evaluate(e, {"x": x}), mx.evaluate(s, {"x": x})
        if antes is None or despues is None:
            continue
        if abs(antes) > 1e11 or abs(despues) > 1e11:
            continue
        if abs(antes - despues) > 1e-9 * max(1.0, abs(antes)):
            distintos += 1
    assert distintos == 0, f"{expresion}: {distintos} puntos con valores distintos"


def _agujeros(antes: str, despues: str) -> set[int]:
    """Half-multiples of ``pi``, in ONE period, excluded by the new domain only.

    Returned as ``k`` for the point ``k·pi/2``. The two forms disagree exactly at
    those points — that is what ``conserva=False`` means — and nowhere else.

    **Scoped to one period on purpose.** ``dominio()`` answers for the expression
    and publishes the holes it found, which are the holes of one period; asked
    about ``5·pi/2`` it says ``1/(1−sen x)`` exists there, and the evaluator says
    ``None``. That is a real and separate defect, it is not this test's business,
    and leaning on it would make this file wrong in a second way. Everything here
    stays inside ``[0, 2·pi]``, where ``dominio()`` is right.
    """
    dentro_antes = inequaciones_resolucion.dominio(mx.parse(antes))
    dentro_despues = inequaciones_resolucion.dominio(mx.parse(despues))
    from fractions import Fraction
    from academic_core.domain.circuits.mathlab import dominio as D
    return {k for k in range(0, 5)
            if dentro_antes.contiene(D.punto_pi(Fraction(k, 2)))
            and not dentro_despues.contiene(D.punto_pi(Fraction(k, 2)))}


def _difiere(antes: str, despues: str) -> bool:
    r"""Whether the two domains hold different points, in EITHER direction.

    Both arguments are EXPRESSIONS, not the printed domains: `dominio()` writes a
    domain with the character for infinity, which no parser reads back, so the
    printed form is for the reader and the `Conjunto` is for the comparison.

    Compared by membership and not by printed text, because the same set has more
    than one spelling: ``sen(x)/(1 + cos(x)) - tg(x/2)`` has domain
    ``R \ {pi + 2k·pi}``, and ``dominio()`` writes that once as
    ``(-inf, pi) ∪ (pi, inf)`` with period ``2·pi`` and another time as
    ``(-inf, -pi) ∪ (-pi, pi) ∪ (pi, inf)`` with the same period, because ``-pi``
    and ``pi`` are the same point of a ``2·pi`` period and only one of them is a
    representative. The two spellings are the same set, and a test that compares
    them as strings fails a claim that is still true.

    Both directions, because ``_agujeros`` only sees holes GAINED: a rewrite that
    silently dropped one would pass it, and dropping a hole is the worse of the two
    mistakes. Scoped to one period for the reason ``_agujeros`` gives.
    """
    from fractions import Fraction
    from academic_core.domain.circuits.mathlab import dominio as D

    dentro_antes = inequaciones_resolucion.dominio(mx.parse(antes))
    dentro_despues = inequaciones_resolucion.dominio(mx.parse(despues))
    return any(dentro_antes.contiene(D.punto_pi(Fraction(k, 2)))
               != dentro_despues.contiene(D.punto_pi(Fraction(k, 2)))
               for k in range(0, 5))


@pytest.mark.parametrize("expresion,esperado,objetivo,conserva", FAMILIA)
def test_el_dominio_se_conserva_o_no_segun_medido(
        expresion, esperado, objetivo, conserva):
    """The claim in the table above, checked against ``dominio()`` and nothing else."""
    despues_texto = mx.text(_aplica(expresion, objetivo))
    antes, despues = _dominio(expresion), _dominio(despues_texto)
    assert (not _difiere(expresion, despues_texto)) is conserva, (
        f"{expresion}: el dominio pasa de {antes} a {despues} y la tabla dice "
        f"{'igual' if conserva else 'distinto'}")


# ---------------------------------------------------------------------------
# por que seis de las ocho no estan en simplify


@pytest.mark.parametrize("expresion", [
    "(1 - cos(x))/sin(x)", "(1 + cos(x))/sin(x)", "cos(x)/(1 + sin(x))",
    "(1 - sin(x))/cos(x)", "1/(1 + sin(x))", "1/(1 - sin(x))"])
def test_simplify_no_toca_lo_que_cambia_el_dominio(expresion):
    assert mx.text(trig_motor_reglas.simplify(mx.parse(expresion))) == expresion


def test_el_hueco_que_se_tapa_es_en_los_multiplos_de_pi():
    """Named, because §5.7 wants the hypothesis written and this is all of it.

    ``(1−cos x)/sen x`` is undefined at EVERY multiple of ``pi`` because the
    denominator vanishes; ``tg(x/2)`` only at the odd ones. The rewrite therefore
    invents a value at ``x = 0`` and at ``x = 2·pi``, where the original is 0/0.
    A domain that gains points is what turns into a false solution in an
    inequality, which is why this is not in ``simplify``.
    """
    assert _dominio("(1 - cos(x))/sin(x)") != _dominio("tan(x/2)")
    assert trig_motor_reglas.medio_angulo(mx.parse("(1 - cos(x))/sin(x)")).familias == (
        "medio_angulo_tapa_un_hueco",)


def test_el_paso_dice_que_tapa_un_hueco():
    paso = trig_motor_reglas.medio_angulo(mx.parse("(1 + cos(x))/sin(x)")).familias[0]
    descripcion = " ".join(
        d for nombre, d, _ in trig_motor_reglas._REGLAS_MEDIO_ANGULO if nombre == paso)
    assert "NO conservan el dominio" in descripcion, descripcion


def test_las_cuatro_caras_no_van_en_simplify_porque_cuestan_mas():
    """§5.5b: a family only moves in one direction, or the loop has no floor."""
    for expresion, _, objetivo, _ in FAMILIA:
        if objetivo != "racional":
            continue
        antes = trig_motor_reglas._coste(mx.parse(expresion))
        despues = trig_motor_reglas._coste(trig_motor_reglas.medio_angulo_racional(mx.parse(expresion)).expresion)
        assert despues > antes, (expresion, antes, despues)


# ---------------------------------------------------------------------------
# el reductor de radicales


@pytest.mark.parametrize("antes,despues", [
    ("sqrt(8)", "2*sqrt(2)"),
    ("sqrt(1/8)", "1/4*sqrt(2)"),
    ("sqrt(4)", "2"),
    ("sqrt(1/2)", "1/2*sqrt(2)"),
    ("(0 + sqrt(8))/2", "sqrt(2)"),
    ("0 - sqrt(2)", "-sqrt(2)"),
    ("(2*sqrt(2))/2", "sqrt(2)"),
    ("(1 - sqrt(5))/2", "1/2 - sqrt(5)/2"),
    ("sqrt(19/1728)", "1/72*sqrt(57)"),
    ("-0", "0"),
])
def test_el_radical_se_reduce_y_cambia_de_forma_sin_cambiar_de_valor(
        antes, despues):
    """Readable is not the same as correct, and this only claims readable.

    Every radical the engine publishes comes out of a quadratic or a cubic formula in
    the shape ``(-0 - sqrt(8))/2``, which is exactly ``-sqrt(2)``. Both are exact; one
    of them can be read. The reducer is a DISPLAY step and it is checked as one: the
    text has to come out as written, and the value has to be identical.

    It is an objective apart because it usually makes the expression LONGER —
    ``sqrt(8)`` is five characters and ``2*sqrt(2)`` is eight — while making it
    shorter to read. ``simplificar`` is not allowed to do that: its rules may only be
    strictly cheaper or strictly dearer (§5.5b).
    """
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    original = mx.parse(antes)
    resultado = trig_motor_reglas.reducir_radicales(original).expresion
    assert mx.text(resultado) == despues, (mx.text(resultado), despues)
    valor_antes = mx.valor_real(original, {})
    valor_despues = mx.valor_real(resultado, {})
    if valor_antes is not None:
        assert abs(valor_antes - valor_despues) < 1e-12 * max(1.0, abs(valor_antes))


@pytest.mark.parametrize("intacta", ["sqrt(x)", "x/2", "sin(x)", "1/(1 + cos(x))"])
def test_lo_que_no_es_un_radical_racional_no_se_toca(intacta):
    """A radical of a variable is not a number and is left exactly as it was."""
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    assert mx.text(trig_motor_reglas.reducir_radicales(mx.parse(intacta)).expresion) == intacta
