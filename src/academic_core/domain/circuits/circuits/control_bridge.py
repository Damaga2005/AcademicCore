# SPDX-License-Identifier: MIT
"""Circuit -> control transfer function bridge (F8-P1, section 13.3.1).

Builds ``H(s)`` as a :class:`TransferFunctionTF` from a circuit schematic
using the symbolic MNA engine.  Exact arithmetic only (``Fraction`` /
``Decimal``); no ``float``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.simbolico import (
    Valor as _VALOR,
    Neg as _NEG,
    Serie as _SERIE,
    Suma as _SUMA,
    Producto as _PRODUCTO,
    Cociente as _COCIENTE,
    Paralelo as _PARALELO,
    funcion_transferencia as _FUNCION_TRANSFERENCIA,
    _valores_reales as _VALORES_REALES,
    simbolos_de as _SIMODOS_DE,
)
from academic_core.domain.engineering.control.tf import (
    TransferFunctionTF, make_tf, tf_to_zpk,
)

@dataclass(frozen=True)
class ControlBridgeReport:
    """Result of :func:`circuito_a_transferencia`."""

    estado: str
    loop: TransferFunctionTF | None
    h_texto: str
    pasos: tuple
    comprobacion: str
    polos: tuple
    ceros: tuple
    detail: str = ""


def _trim_asc(p: list) -> list:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    if not p:
        p = [Fraction(0)]
    return p


def _mul_poly(a: list, b: list) -> list:
    if not a or not b:
        return [Fraction(0)]
    res = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        for j, cb in enumerate(b):
            res[i + j] += ca * cb
    return res


def _add_poly(a: list, b: list) -> list:
    n = max(len(a), len(b))
    a = list(a) + [Fraction(0)] * (n - len(a))
    b = list(b) + [Fraction(0)] * (n - len(b))
    return [a[i] + b[i] for i in range(n)]


def _expr_a_fraccion(expr: Any, reales: dict) -> tuple:
    if isinstance(expr, _VALOR):
        if expr.numero is not None:
            return ([Fraction(expr.numero)], [Fraction(1)])
        if expr.texto == "s":
            return ([Fraction(0), Fraction(1)], [Fraction(1)])
        if expr.texto in reales:
            return ([Fraction(reales[expr.texto])], [Fraction(1)])
        raise ValueError("unsupported symbol: " + str(expr.texto))
    if isinstance(expr, _NEG):
        n, d = _expr_a_fraccion(expr.x, reales)
        return ([-x for x in n], list(d))
    if isinstance(expr, (_SERIE, _SUMA)):
        an, ad = _expr_a_fraccion(expr.izq, reales)
        bn, bd = _expr_a_fraccion(expr.der, reales)
        num = _add_poly(_mul_poly(an, bd), _mul_poly(bn, ad))
        den = _mul_poly(ad, bd)
        return (_trim_asc(num), _trim_asc(den))
    if isinstance(expr, _PRODUCTO):
        an, ad = _expr_a_fraccion(expr.izq, reales)
        bn, bd = _expr_a_fraccion(expr.der, reales)
        num = _mul_poly(an, bn)
        den = _mul_poly(ad, bd)
        return (_trim_asc(num), _trim_asc(den))
    if isinstance(expr, _COCIENTE):
        an, ad = _expr_a_fraccion(expr.num, reales)
        bn, bd = _expr_a_fraccion(expr.den, reales)
        num = _mul_poly(an, bd)
        den = _mul_poly(ad, bn)
        return (_trim_asc(num), _trim_asc(den))
    if isinstance(expr, _PARALELO):
        an, ad = _expr_a_fraccion(expr.izq, reales)
        bn, bd = _expr_a_fraccion(expr.der, reales)
        num = _mul_poly(an, bn)
        den = _add_poly(_mul_poly(an, bd), _mul_poly(bn, ad))
        return (_trim_asc(num), _trim_asc(den))
    raise ValueError("unsupported expression node: " + type(expr).__name__)


def _trim_desc(p: list) -> list:
    p = list(p)
    while len(p) > 1 and p[0] == 0:
        p.pop(0)
    if not p:
        p = [Fraction(0)]
    return p


def _divmod_desc(a: list, b: list) -> tuple:
    a = _trim_desc(list(a))
    b = _trim_desc(list(b))
    if len(b) == 1 and b[0] == 0:
        raise ZeroDivisionError("division by zero polynomial")
    if len(a) < len(b):
        return ([Fraction(0)], list(a))
    quo = [Fraction(0)] * (len(a) - len(b) + 1)
    rem = list(a)
    for i in range(len(a) - len(b) + 1):
        if i >= len(rem):
            break
        coeff = rem[i] / b[0]
        quo[i] = coeff
        for j in range(len(b)):
            if i + j < len(rem):
                rem[i + j] -= coeff * b[j]
    while len(rem) > 1 and rem[0] == 0:
        rem.pop(0)
    if not rem:
        rem = [Fraction(0)]
    while len(quo) > 1 and quo[0] == 0:
        quo.pop(0)
    if not quo:
        quo = [Fraction(0)]
    return quo, rem


def _gcd_desc(a: list, b: list) -> list:
    a = _trim_desc([Fraction(x) for x in a])
    b = _trim_desc([Fraction(x) for x in b])
    if all(v == 0 for v in a):
        g = b
    elif all(v == 0 for v in b):
        g = a
    else:
        while not (len(b) == 1 and b[0] == 0):
            _, r = _divmod_desc(a, b)
            a, b = b, _trim_desc(r)
        g = a
    if all(v == 0 for v in g):
        return [Fraction(1)]
    if g and g[0] != 0:
        lc = g[0]
        g = [c / lc for c in g]
    return _trim_desc(g)


def _reduce_asc(num: list, den: list) -> tuple:
    num = _trim_asc(num)
    den = _trim_asc(den)
    if all(v == 0 for v in den):
        return num, den
    num_desc = list(reversed(num))
    den_desc = list(reversed(den))
    g_desc = _gcd_desc(num_desc, den_desc)
    g_asc = list(reversed(g_desc))
    qn, _ = _divmod_desc(num_desc, g_desc)
    qd, _ = _divmod_desc(den_desc, g_desc)
    new_num_asc = _trim_asc(list(reversed(qn)))
    new_den_asc = _trim_asc(list(reversed(qd)))
    if len(new_den_asc) < 2:
        return num, den
    return new_num_asc, new_den_asc


def circuito_a_transferencia(circuito, entrada, salida, comun, simodos=None):
    # 1. Validate input.
    if not isinstance(circuito, Circuit):
        return ControlBridgeReport(
            estado="INVALID_INPUT",
            loop=None,
            h_texto="",
            pasos=(),
            comprobacion="circuito no es Circuit",
            polos=(),
            ceros=(),
            detail="circuito no es Circuit",
        )
    if not isinstance(entrada, str) or not isinstance(salida, str) or not isinstance(comun, str):
        return ControlBridgeReport(
            estado="INVALID_INPUT",
            loop=None,
            h_texto="",
            pasos=(),
            comprobacion="redes no son cadenas",
            polos=(),
            ceros=(),
            detail="redes no son cadenas",
        )
    if len({entrada, salida, comun}) != 3:
        return ControlBridgeReport(
            estado="INVALID_INPUT",
            loop=None,
            h_texto="",
            pasos=(),
            comprobacion="redes no son distintas",
            polos=(),
            ceros=(),
            detail="redes no son distintas",
        )
    nets = set(circuito.nets) if isinstance(circuito.nets, (set, list, tuple)) else set()
    if not ({entrada, salida, comun} <= nets):
        return ControlBridgeReport(
            estado="INVALID_INPUT",
            loop=None,
            h_texto="",
            pasos=(),
            comprobacion="red ausente en circuito.nets",
            polos=(),
            ceros=(),
            detail="red ausente en circuito.nets",
        )

    # 2. simodos default.
    if simodos is None:
        simodos = {
            c.ref: c.ref
            for c in circuito.components
            if c.type.upper() in ("R", "L", "C", "E", "G", "H", "F")
            and c.value is not None
        }

    # 3. reales.
    try:
        reales = _VALORES_REALES(circuito, simodos)
    except Exception as exc:  # noqa: BLE001
        return ControlBridgeReport(
            estado="UNSUPPORTED",
            loop=None,
            h_texto="",
            pasos=(),
            comprobacion=str(exc),
            polos=(),
            ceros=(),
            detail=str(exc),
        )

    # 4. informe.
    try:
        informe = _FUNCION_TRANSFERENCIA(circuito, entrada, salida, comun, simodos)
    except Exception as exc:  # noqa: BLE001
        return ControlBridgeReport(
            estado="UNSUPPORTED",
            loop=None,
            h_texto="",
            pasos=(),
            comprobacion=str(exc),
            polos=(),
            ceros=(),
            detail=str(exc),
        )

    pasos = tuple(f"{p.regla}: {p.detalle}" for p in informe.pasos)

    # 5. Propagate non-SOLVED.
    if informe.estado != "SOLVED":
        return ControlBridgeReport(
            estado=informe.estado,
            loop=None,
            h_texto=informe.texto,
            pasos=pasos,
            comprobacion=informe.comprobacion,
            polos=(),
            ceros=(),
            detail=informe.comprobacion or informe.texto,
        )

    expr = informe.expresion

    # 6. Symbol check.
    try:
        syms = _SIMODOS_DE(expr)
    except Exception as exc:  # noqa: BLE001
        return ControlBridgeReport(
            estado="UNSUPPORTED",
            loop=None,
            h_texto=informe.texto,
            pasos=pasos,
            comprobacion=str(exc),
            polos=(),
            ceros=(),
            detail=str(exc),
        )
    if not (syms - {"s"} <= set(reales.keys())):
        return ControlBridgeReport(
            estado="UNSUPPORTED",
            loop=None,
            h_texto=informe.texto,
            pasos=pasos,
            comprobacion="symbolic values not numeric",
            polos=(),
            ceros=(),
            detail="symbolic values not numeric",
        )

    # 7-9. Conversion + normalization + make_tf.
    loop = None
    try:
        num_asc, den_asc = _expr_a_fraccion(expr, reales)
        num_asc = _trim_asc(num_asc)
        den_asc = _trim_asc(den_asc)
        if all(v == 0 for v in den_asc):
            raise ValueError("zero denominator")
        try:
            num_asc, den_asc = _reduce_asc(num_asc, den_asc)
        except Exception:  # noqa: BLE001
            pass
        num_asc = _trim_asc(num_asc)
        den_asc = _trim_asc(den_asc)
        if all(v == 0 for v in den_asc):
            raise ValueError("zero denominator")
        num_desc = list(reversed(num_asc))
        den_desc = list(reversed(den_asc))
        loop = make_tf(num_desc, den_desc)
    except Exception as exc:  # noqa: BLE001
        return ControlBridgeReport(
            estado="UNSUPPORTED",
            loop=None,
            h_texto=informe.texto,
            pasos=pasos,
            comprobacion=str(exc),
            polos=(),
            ceros=(),
            detail=str(exc),
        )

    # 10. polos, ceros.
    polos = ()
    ceros = ()
    try:
        zpk = tf_to_zpk(loop)
        polos = tuple(str(p) for p in zpk.poles)
        ceros = tuple(str(z) for z in zpk.zeros)
    except Exception:  # noqa: BLE001
        polos = ()
        ceros = ()

    # 11. SOLVED.
    return ControlBridgeReport(
        estado="SOLVED",
        loop=loop,
        h_texto=informe.texto,
        pasos=pasos,
        comprobacion=informe.comprobacion,
        polos=polos,
        ceros=ceros,
        detail="",
    )
