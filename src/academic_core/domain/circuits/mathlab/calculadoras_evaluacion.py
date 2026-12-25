# SPDX-License-Identifier: MIT
"""Calculadoras de evaluar e igualdad, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_evaluacion.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: evaluar, igualdad.
"""

from __future__ import annotations

import re

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import sin_valor as sin_valor_
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _finalizar,
    _objetivo_declarado,
    pliega_constante,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _evaluar(peticion: C.Peticion) -> C.Resultado:
    entrada = peticion.entrada
    if isinstance(entrada, dict) and entrada.get("calculo") in ("fraccion", "cientifica"):
        # {"calculo": "fraccion", "numero": "0.1(6)"}
        from academic_core.domain.circuits.mathlab import decimales_escritura

        trace = Trace()
        fraccion = entrada["calculo"] == "fraccion"
        trace.metodo(f"decimal.{entrada['calculo']}", "Se escribe el mismo número de otra manera", why="un decimal que acaba o que se repite siempre es una fracción" if fraccion else "así se ve de un golpe el tamaño: el exponente dice cuántas cifras tiene")
        out = getattr(decimales_escritura, entrada["calculo"])(entrada.get("numero"), trace)
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "deshaciendo el cambio", "cuenta exacta, con fracciones"))
    if isinstance(entrada, dict) and entrada.get("calculo") == "redondeo":
        # {"calculo": "redondeo", "numero": "3.14159", "decimales": 2}, o "significativas": 3, o "truncar": true
        from academic_core.domain.circuits.mathlab import decimales_escritura

        trace = Trace()
        trace.metodo("decimal.redondeo", "Se mira solo la parte que se quita", why="si es la mitad o más, el número de arriba queda más cerca")
        out = decimales_escritura.redondeo(entrada.get("numero"), trace, entrada.get("decimales"), entrada.get("significativas"), bool(entrada.get("truncar")))
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "midiendo lo que se pierde", "cuenta exacta, con fracciones"))
    if isinstance(entrada, dict) and entrada.get("calculo") == "tiempo":
        # {"calculo": "tiempo", "segundos": [9900, 5400]}: se suman y se escriben en horas, minutos y segundos
        partes = entrada.get("segundos")
        if not isinstance(partes, (list, tuple)) or not partes or any(not re.fullmatch(r"-?\d{1,12}", str(v)) for v in partes):
            raise C.error("BAD_INPUT", "los tiempos van en segundos enteros")
        total = sum(int(str(v)) for v in partes)
        if total < 0:
            raise C.error("BAD_INPUT", "el tiempo que se quita es mayor")
        trace = Trace()
        trace.metodo("tiempo.sesenta", "Se pasa todo a segundos, se suma y se deshace", why="cada 60 segundos son un minuto y cada 60 minutos, una hora")
        h, m, s = total // 3600, total % 3600 // 60, total % 60
        if (h * 60 + m) * 60 + s != total:
            raise C.error("DISCREPANT", "al deshacer no sale lo mismo")
        trace.regla("tiempo.total", f"En total, {total} segundos")
        texto = " ".join(p for p in (f"{h} h" if h else "", f"{m} min" if m else "", f"{s} s" if s else "") if p) or "0 s"
        return _finalizar(peticion, trace, {"Tiempo": texto} | ({"En minutos": str(total // 60)} if total % 60 == 0 and h else {}), aproximado=None, sello=V.Seal(V.VERIFIED, "volviendo a pasar a segundos", ""))
    if isinstance(entrada, dict) and entrada.get("calculo") == "ordenar":
        from academic_core.domain.circuits.mathlab import orden_de_numeros

        trace = Trace()
        trace.metodo("orden", "Se comparan de dos en dos", why="las fracciones se comparan en exacto; las raíces y π, por su valor")
        return _finalizar(peticion, trace, orden_de_numeros.ordena(entrada.get("numeros"), bool(entrada.get("mayor_primero")), trace), aproximado=None, sello=V.Seal(V.VERIFIED, "comparados de dos en dos", "en exacto si son fracciones"))
    if isinstance(entrada, dict):
        env = dict(entrada.get("valores") or {})
        largos = {n for n in env if isinstance(n, str) and len(n) > 1 and n.isidentifier()}      # Vcc = 3: Vcc es una letra, no V·c·c
        expr = mvexpr_parser.parse(entrada["expr"], nombres=largos) if largos and isinstance(entrada.get("expr"), str) else _expr(entrada.get("expr"))
    else:
        expr, env = _expr(entrada), {}
    puesta = expr
    for nombre, valor in env.items():
        if isinstance(valor, str):
            puesta = mvexpr_walk.substitute(puesta, nombre, _expr(valor))
    sin_valor_.comprueba(puesta)
    for nombre, valor in list(env.items()):
        # «x = "1/2"» se pasaba tal cual y la evaluación devolvía un resultado vacío
        if isinstance(valor, str):
            ev = _expr(valor)
            q = mvexpr_valor_exacto.exact_value(ev)
            if q is None and mvexpr_walk.variables(ev):
                raise C.error("BAD_INPUT", f"el valor de {nombre} («{valor}») no es un número")
            env[nombre] = q if q is not None else mvexpr_evaluacion_especiales.evaluate(ev, {})
        elif valor is None or isinstance(valor, bool):
            raise C.error("BAD_INPUT", f"{nombre} no tiene un valor numérico")
    trace = Trace()
    exacto = mvexpr_valor_exacto.exact_value(expr)
    if exacto is not None:
        trace.metodo(
            "evaluar.exacto",
            "solo hay números: se hace la cuenta con fracciones, sin redondear",
            why="sumar, restar, multiplicar y dividir fracciones da otra fracción: no hace falta aproximar",
            before=mvexpr_presentacion.text(expr), after=str(exacto),
        )
        return _finalizar(peticion, trace, exacto,
                          aproximado=complex(float(exacto.numerator) /
                                            float(exacto.denominator)),
                          sello=V.Seal(V.VERIFIED, "valor exacto", str(exacto)))
    if not env and not mvexpr_walk.variables(expr):
        exacta = _evaluacion_exacta(expr)
        if exacta is not None:
            trace.metodo(
                "evaluar.exacto_simplificado",
                "la expresión tiene un valor exacto que se obtiene simplificando",
                why=("sen(π/6) es 1/2 y √8 es 2·√2: valores notables y radicales de "
                     "racionales son exactos, y darlos como 0.49999999999999994 "
                     "sería presentar el redondeo como resultado"),
                before=mvexpr_presentacion.text(expr), after=mvexpr_presentacion.text(exacta),
            )
            racional = mvexpr_valor_exacto.exact_value(exacta)
            return _finalizar(
                peticion, trace, racional if racional is not None else exacta,
                aproximado=mvexpr_evaluacion_especiales.evaluate(exacta),
                sello=V.Seal(V.VERIFIED, "valor exacto", mvexpr_presentacion.text(exacta)))
    sin_valor = mvexpr_walk.variables(expr) - set(env)
    if sin_valor:
        return _evaluacion_parcial(peticion, expr, env, sin_valor, trace)
    if env and all(isinstance(v, (int, Fraction)) and not isinstance(v, bool)
                   for v in env.values()):
        # valores racionales: la sustitución es exacta (x = 1/2 en x² da 1/4, no 0.25)
        sustituida = expr
        for nombre, valor in env.items():
            sustituida = mvexpr_walk.substitute(sustituida, nombre, mvexpr_parser.num(Fraction(valor)))
        q = mvexpr_valor_exacto.exact_value(sustituida)
        if q is not None:
            trace.metodo("evaluar.sustitucion_exacta", "valores racionales: sustitución exacta",
                         why="con datos racionales y operaciones racionales no hay nada que "
                             "aproximar", before=mvexpr_presentacion.text(expr), after=str(q))
            return _finalizar(peticion, trace, q, aproximado=complex(float(q)),
                              sello=V.Seal(V.VERIFIED, "valor exacto", str(q)))
    valor = mvexpr_evaluacion_especiales.evaluate(expr, env)
    if valor is None:
        # antes: un Resultado sin valor exacto ni aproximado, contra el contrato
        raise C.error("UNDEFINED", "la expresión no está definida con esos valores")
    trace.metodo(
        "evaluar.numerico",
        "el valor no es una fracción: se da con decimales",
        why=("queda al menos una función o constante transcendental, que no tiene "
             "representación racional exacta; se da el valor numérico y se dice"),
        before=mvexpr_presentacion.text(expr),
        after=C._format_complex(valor, peticion.cifras),
    )
    return _finalizar(
        peticion, trace, None, aproximado=valor, error=None,
        sello=V.Seal(V.NUMERIC_ONLY, "evaluación numérica", "sin valor exacto"),
        avisos=(C.NO_EXACT,),
    )


def _evaluacion_parcial(peticion, expr, env, sin_valor, trace) -> C.Resultado:
    """Sustituir lo que tiene valor y dejar el resto: ``k·x`` con ``x = 3`` es ``3·k``.

    Antes se devolvía un resultado vacío (ni exacto ni aproximado, contra el contrato)
    sin decir por qué. Se comprueba evaluando ambas expresiones con valores de prueba
    para las letras que quedan."""
    parcial = expr
    for nombre, valor in env.items():
        if isinstance(valor, Fraction):
            sustituto = mvexpr_parser.num(valor)
        else:
            try:
                sustituto = mvexpr_parser.num(Fraction(str(valor).replace(",", ".")))
            except (ValueError, ZeroDivisionError):
                sustituto = _expr(str(valor))
        parcial = mvexpr_walk.substitute(parcial, str(nombre), sustituto)
    try:
        parcial = pliega_constante(parcial)
    except Exception:  # noqa: BLE001
        pass
    trace.metodo("evaluar.parcial", f"se sustituye {', '.join(f'{k} = {v}' for k, v in env.items())}"
                 f" y quedan sin valor {', '.join(sorted(sin_valor))}",
                 why="la expresión depende de letras a las que no se ha dado valor: el "
                     "resultado es otra expresión, no un número",
                 before=mvexpr_presentacion.text(expr), after=mvexpr_presentacion.text(parcial))
    prueba = {n: 0.37 + 0.29 * i for i, n in enumerate(sorted(sin_valor))}
    a = mvexpr_evaluacion_especiales.evaluate(expr, {**env, **prueba})
    b = mvexpr_evaluacion_especiales.evaluate(parcial, prueba)
    ok = a is not None and b is not None and abs(a - b) <= 1e-9 * max(1.0, abs(a))
    sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT, "evaluación con valores de prueba",
                   ", ".join(f"{k} = {v:.2f}" for k, v in prueba.items()))
    return _finalizar(peticion, trace, parcial, sello=sello,
                      avisos=(f"quedan letras sin valor: {', '.join(sorted(sin_valor))}",))


def _es_numero(v) -> bool:
    try:
        Fraction(str(v).replace(",", "."))
        return True
    except (ValueError, ZeroDivisionError):
        return False


def _evaluacion_exacta(expr: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """An exact value for a closed expression, or ``None``.

    A rational, or an algebraic number written with radicals of rationals only. It
    is accepted only if it agrees numerically with the original: simplifying may
    never change the value.
    """
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    try:
        simple = trig_motor_reglas.simplify(expr)
    except Exception:  # noqa: BLE001
        return None
    candidato = None
    if mvexpr_valor_exacto.exact_value(simple) is not None:
        candidato = expresiones_ast.Num(mvexpr_valor_exacto.exact_value(simple))
    elif _solo_radicales(simple):
        combinacion = _combinacion_de_raices(simple)
        if combinacion is not None:
            candidato = _escribe_combinacion(combinacion)
        else:
            try:
                candidato = trig_motor_reglas.reducir_radicales(simple).expresion
            except Exception:  # noqa: BLE001
                candidato = simple
    if candidato is None:
        return None
    a, b = mvexpr_evaluacion_especiales.valor_real(candidato, {}), mvexpr_evaluacion_especiales.valor_real(expr, {})
    if a is None or b is None or abs(a - b) > 1e-12 * max(1.0, abs(b)):
        return None
    return candidato


def _producto_de_raices(e: expresiones_ast.Expr) -> tuple[Fraction, Fraction] | None:
    """``(c, r)`` with ``e = c·sqrt(r)``, for products and quotients of square roots.

    ``sqrt(a)·sqrt(b) = sqrt(a·b)`` for ``a, b >= 0``, so a product of square roots
    of non-negative rationals collapses exactly; ``√2·√2`` is 2 and not «√2·√2».
    """
    if isinstance(e, expresiones_ast.Num):
        return Fraction(e.value), Fraction(1)
    if isinstance(e, expresiones_ast.Root) and e.degree == 2:
        r = mvexpr_valor_exacto.exact_value(e.radicand)
        return (Fraction(1), Fraction(r)) if r is not None and r >= 0 else None
    if isinstance(e, expresiones_ast.Neg):
        p = _producto_de_raices(e.arg)
        return None if p is None else (-p[0], p[1])
    if isinstance(e, (expresiones_ast.Mul, expresiones_ast.Div)):
        a, b = _producto_de_raices(e.left), _producto_de_raices(e.right)
        if a is None or b is None:
            return None
        if isinstance(e, expresiones_ast.Mul):
            return a[0] * b[0], a[1] * b[1]
        if b[0] == 0 or b[1] == 0:
            return None
        # c1·√r1 / (c2·√r2) = (c1/(c2·r2))·√(r1·r2)
        return a[0] / (b[0] * b[1]), a[1] * b[1]
    return None


def _libre_de_cuadrados(c: Fraction, r: Fraction) -> tuple[Fraction, int]:
    """``c·sqrt(r)`` as ``c'·sqrt(n)`` with ``n`` a square-free integer."""
    n = r.numerator * r.denominator
    c = c / r.denominator
    fuera, d = 1, 2
    while d * d <= n:
        while n % (d * d) == 0:
            n //= d * d
            fuera *= d
        d += 1
    return c * fuera, n


def _combinacion_de_raices(e: expresiones_ast.Expr) -> dict[int, Fraction] | None:
    """``{n: c}`` with ``e = Σ c·sqrt(n)``, ``n`` square-free; or ``None``.

    Sums of like radicals combine (``√2 + 2·√2 = 3·√2``), and a product goes
    through ``_producto_de_raices`` when both factors are single terms.
    """
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        a, b = _combinacion_de_raices(e.left), _combinacion_de_raices(e.right)
        if a is None or b is None:
            return None
        signo = 1 if isinstance(e, expresiones_ast.Add) else -1
        salida = dict(a)
        for n, c in b.items():
            salida[n] = salida.get(n, Fraction(0)) + signo * c
        return {n: c for n, c in salida.items() if c != 0}
    if isinstance(e, expresiones_ast.Neg):
        a = _combinacion_de_raices(e.arg)
        return None if a is None else {n: -c for n, c in a.items()}
    producto = _producto_de_raices(e)
    if producto is None:
        return None
    c, n = _libre_de_cuadrados(*producto)
    return {n: c} if c != 0 else {}


def _escribe_combinacion(terminos: dict[int, Fraction]) -> expresiones_ast.Expr:
    if not terminos:
        return expresiones_ast.Num(Fraction(0))
    total = None
    for n in sorted(terminos):
        termino = _c_raiz(terminos[n], Fraction(n))
        if total is None:
            total = termino
        elif terminos[n] < 0:
            total = expresiones_ast.Sub(total, _c_raiz(-terminos[n], Fraction(n)))
        else:
            total = expresiones_ast.Add(total, termino)
    return total


def _c_raiz(c: Fraction, r: Fraction) -> expresiones_ast.Expr:
    """``c·sqrt(r)`` with the squares taken out of ``r`` and ``r`` made an integer."""
    if c == 0 or r == 0:
        return expresiones_ast.Num(Fraction(0))
    n = r.numerator * r.denominator          # sqrt(p/q) = sqrt(p·q)/q
    c = c / r.denominator
    fuera, d = 1, 2
    while d * d <= n:
        while n % (d * d) == 0:
            n //= d * d
            fuera *= d
        d += 1
    c *= fuera
    if n == 1:
        return expresiones_ast.Num(c)
    raiz = expresiones_ast.Root(2, expresiones_ast.Num(Fraction(n)))
    if c == 1:
        return raiz
    if c == -1:
        return expresiones_ast.Neg(raiz)
    return expresiones_ast.Mul(expresiones_ast.Num(c), raiz)


def _solo_radicales(e: expresiones_ast.Expr) -> bool:
    """Numbers, roots and arithmetic: nothing transcendental anywhere."""
    if isinstance(e, expresiones_ast.Num):
        return True
    if isinstance(e, expresiones_ast.Root):
        return _solo_radicales(e.radicand)
    if isinstance(e, expresiones_ast.Neg):
        return _solo_radicales(e.arg)
    if isinstance(e, expresiones_ast.Pow):
        return _solo_radicales(e.base) and mvexpr_valor_exacto.exact_value(e.exponent) is not None
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return _solo_radicales(e.left) and _solo_radicales(e.right)
    return False


# ---------------------------------------------------------------------------
# igualdad  (the corrector, as a teachable operation)
# ---------------------------------------------------------------------------


def _igualdad(peticion: C.Peticion) -> C.Resultado:
    entrada = peticion.entrada
    if not isinstance(entrada, dict) or "a" not in entrada or "b" not in entrada:
        raise C.error("BAD_INPUT", "se espera {'a': ..., 'b': ...}")
    a, b = _expr(entrada["a"]), _expr(entrada["b"])
    trace = Trace()
    _objetivo_declarado(trace, "demostrar")
    iguales, metodo, detalle = V.check_equivalence(a, b)
    numerico = False
    if not iguales:
        # The numeric path is the honest second try, and it decides
        # *equivalence*, never exactness: a numeric agreement is reported as
        # `solo_numerico`, because samples cannot prove an identity (§5.3).
        ok, metodo_num, detalle_num = V.numeric_agreement(a, b)
        if ok:
            iguales = True
            numerico = True
            metodo = f"{metodo_num} (sin prueba exacta)"
            detalle = f"{metodo_num}: {detalle_num}"
        else:
            numerico = False
    trace.metodo(
        "igualdad.forma_normal",
        "se comparan las formas normales, no los textos",
        why=("dos expresiones son la misma si sus formas normales coinciden; comparar "
             "textos daría «2x+2x» distinto de «4x», que es justo lo que el corrector "
             "debe aceptar (§7)"),
        alternatives=(
            ("comparar el texto", "aceptaría distintas formas y rechazaría la misma"),
            ("comparar solo numéricamente",
             "no puede distinguir 1 de 1+10^-18; sirve como segundo camino, no como primero"),
        ),
        before=f"{mvexpr_presentacion.text(a)}  vs  {mvexpr_presentacion.text(b)}",
        after="iguales" if iguales else "distintas",
    )
    trace.verificacion("igualdad.metodo", f"método: {metodo}", after=detalle)
    if not iguales:
        # "No son iguales" is the requested answer, not a failed check: the seal
        # records *how* the answer was reached, and `ok` stays about the
        # equality, not about the correctness of the verdict.
        sello = V.Seal(V.VERIFIED, metodo or "sin forma normal común",
                       f"son distintas: {detalle}")
    elif numerico:
        sello = V.Seal(V.NUMERIC_ONLY, metodo, detalle)
    else:
        sello = V.Seal(V.VERIFIED, metodo, detalle)
    return _finalizar(peticion, trace, iguales, sello=sello)


# ---------------------------------------------------------------------------
# integrar
# ---------------------------------------------------------------------------


C.registrar("evaluar", _evaluar)
C.registrar("igualdad", _igualdad)
