# SPDX-License-Identifier: MIT
"""Un subespacio por sus generadores, la matriz de paso entre dos bases y una aplicación lineal dada por su fórmula, f(x, y) = (x + y, 2x − y)."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import espacios_cambio_base as EC
from academic_core.domain.circuits.mathlab import espacios_ecuaciones, mvexpr_parser, mvexpr_presentacion
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.espacios_bases import base_de
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

Matriz = list[list[Fraction]]


def _v(u) -> str:
    return "(" + ", ".join(str(x) for x in u) + ")"


def _m(m: Matriz) -> str:
    return "[" + "; ".join(", ".join(str(x) for x in f) for f in m) + "]"


def _gen(us) -> str:
    return "⟨" + ", ".join(_v(u) for u in us) + "⟩" if us else "{0}"


def subespacio(generadores: list, trace: Trace) -> dict[str, str]:
    base, dim = base_de(generadores, trace)
    n = len(generadores[0])
    letras = list("xyzt")[:n] if n <= 4 else [f"x{i + 1}" for i in range(n)]
    out = {"Dimensión": str(dim), "Base": _gen(base)}
    if dim == n:
        return out | {"Ecuaciones": "ninguna: es todo el espacio"}
    if base:
        ecs = espacios_ecuaciones.generadores_a_ecuaciones(base, letras, trace)
        out["Ecuaciones"] = "; ".join(mvexpr_presentacion.pretty(ec) + " = 0" for ec in ecs)
    return out


def matriz_de_paso(b1: list, b2: list, trace: Trace) -> tuple[Matriz, str]:
    """La matriz que da las coordenadas en B2 sabiendo las de B1: en la columna j, el vector j de B1 escrito en B2."""
    n = len(b1)
    trace.metodo("espacios.matriz_de_paso", "cada vector de la primera base se escribe en la segunda, y se pone en columna", why="multiplicar por la columna de coordenadas junta esos vectores con sus coeficientes")
    columnas = [EC.cambio_base_coords([int(i == j) for i in range(n)], b1, b2, Trace()) for j in range(n)]
    vuelta = [EC.cambio_base_coords([int(i == j) for i in range(n)], b2, b1, Trace()) for j in range(n)]
    for j, c in enumerate(columnas):
        trace.regla("espacios.columna", f"Vector {j + 1} de la primera base, en la segunda: {_v(c)}")
        junto = [sum(c[k] * vuelta[k][i] for k in range(n)) for i in range(n)]       # segundo camino: la de vuelta la deshace
        if junto != [Fraction(int(i == j)) for i in range(n)]:
            raise error("DISCREPANT", "la matriz de vuelta no deshace la de ida")
    trace.verificacion("espacios.ida_y_vuelta", "La matriz de paso de vuelta, multiplicada por esta, da la identidad")
    return [[columnas[j][i] for j in range(n)] for i in range(n)], "la matriz de vuelta la deshace"


def _lee(formula: list[str], variables: list[str]) -> Matriz:
    filas = []
    for texto in formula:
        try:
            p = P.as_poly(mvexpr_parser.parse(texto))
        except (UnsupportedError, ValidationError):
            raise error("BAD_INPUT", f"«{texto}» no es una suma de números por las variables") from None
        fila = [p.pop(((v, 1),), Fraction(0)) for v in variables]
        if any(p.values()):
            raise error("BAD_INPUT", f"«{texto}» no es lineal en {', '.join(variables)}: una aplicación lineal lleva cada variable por un número, sin términos sueltos")
        filas.append(fila)
    return filas


def aplicacion(formula: list[str], variables: list[str], trace: Trace) -> dict[str, str]:
    if not formula or not variables or len(set(variables)) != len(variables) or not all(re.fullmatch(r"[a-zA-Z]\w*", v) for v in variables):
        raise error("BAD_INPUT", "faltan las variables o las componentes de la aplicación")
    m = _lee(formula, variables)
    trace.regla("espacios.matriz_formula", f"Matriz, con los coeficientes de cada componente en una fila: {_m(m)}")
    ker, ima, rango = EC.nucleo_imagen(m, trace)
    n = len(variables)
    out = {"Matriz": _m(m), "Núcleo": _gen(ker), "Dimensión del núcleo": str(len(ker)), "Imagen": _gen(ima), "Dimensión de la imagen": str(rango),
           "Inyectiva": "sí" if not ker else "no: el núcleo no es solo el 0", "Suprayectiva": "sí" if rango == len(m) else f"no: la imagen tiene dimensión {rango} y el espacio de llegada {len(m)}"}
    if rango == n == len(m):
        out["Inversa"] = "existe: es biyectiva"
    return out


__all__ = ["aplicacion", "matriz_de_paso", "subespacio"]
