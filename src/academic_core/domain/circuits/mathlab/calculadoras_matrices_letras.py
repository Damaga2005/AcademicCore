# SPDX-License-Identifier: MIT
"""La salida de las cuentas de matrices con letras (la usan «lineal» y «algebra»)."""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import matrices_con_letras as ML
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace

CALCULOS = ("multiplicar", "producto", "potencia", "autovalores", "autovectores", "diagonalizar")


def calcula(peticion: C.Peticion, e: dict, calculo: str) -> C.Resultado | None:
    """None si no hay letras o no es una de estas cuentas."""
    una, otra = next((e[k] for k in ("matriz", "A", "matriz_a") if k in e), None), next((e[k] for k in ("B", "matriz_b", "matriz_B") if k in e), None)
    if calculo not in CALCULOS or una is None or not (ML.con_letras(una) or otra is not None and ML.con_letras(otra)):
        return None
    return _cuentas(peticion, calculo, ML.lee(una), otra, e.get("k", e.get("n"))) if calculo in CALCULOS[:3] else _valores(peticion, calculo, ML.lee(una))


def _cuentas(peticion: C.Peticion, calculo: str, a: ML.Matriz, otra, exponente) -> C.Resultado:
    """[a b; c d]·[x; y] → [a·x + b·y; c·x + d·y]."""
    trace, n = Trace(), 1
    if calculo == "potencia":
        try:
            n = int(str(exponente))
        except ValueError:
            raise C.error("BAD_INPUT", "el exponente tiene que ser un número entero") from None
        factores, r = [a] * max(n, 1), ML.potencia(a, n)
    else:
        if otra is None:
            raise C.error("BAD_INPUT", "falta la segunda matriz")
        factores = [a, ML.lee(otra)]
        r = ML.producto(*factores)
    trace.metodo("lineal.producto", "cada número es una fila de la primera por una columna de la segunda", "así se define el producto; por eso el orden importa")
    bien = n == 0 or ML.comprueba_producto(factores, r)
    trace.verificacion("lineal.con_numeros", "con números en las letras sale lo mismo" if bien else "con números en las letras no sale lo mismo")
    return _finalizar(peticion, trace, ML.texto(r), aproximado=None, sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "la misma cuenta con números en las letras", ""))


def _valores(peticion: C.Peticion, calculo: str, a: ML.Matriz) -> C.Resultado:
    """[a b; b a] → λ = a + b, a − b."""
    trace, bonito = Trace(), mvexpr_presentacion.pretty
    trace.metodo("lineal.autovalores", "se busca λ con det(A - λ·I) = 0 y se parte en factores, con las letras como números fijos", "un autovalor es un λ para el que A·v = λ·v tiene un v que no es 0")
    vals, condiciones = ML.autovalores(a, trace)
    bien = ML.comprueba_autovalores(a, vals)
    dicho = ", ".join(bonito(v) + ({1: "", 2: " (doble)", 3: " (triple)"}.get(k, f" ({k} veces)")) for v, k in vals)
    if calculo == "autovalores":
        trace.verificacion("lineal.traza", "la suma de los autovalores es la traza, y det(A - λ·I) = 0 en cada uno, con números en las letras" if bien else "no cumplen det(A - λ·I) = 0")
        largos = any(isinstance(n, expresiones_ast.Root) for v, _k in vals for n in mvexpr_walk._walk(v))
        escrito = "; ".join(f"λ = {bonito(v)}" for v, _k in vals) if largos and all(k == 1 for _v, k in vals) else f"λ = {dicho}"      # con raíces, uno por línea
        return _finalizar(peticion, trace, escrito, aproximado=None, avisos=tuple(condiciones),
                          sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "la traza y el determinante con números en las letras", ""))
    if any(isinstance(n, expresiones_ast.Root) or n == expresiones_ast.Const("i") for v, _k in vals for n in mvexpr_walk._walk(v)):
        raise C.unsupported(f"los autovalores son {dicho}: con letras, los autovectores se dan si los autovalores salen sin raíces ni i")
    pares, faltan = [], []
    for v, k in vals:
        base, cs = ML.autovectores(a, v)
        condiciones += cs
        pares += [(v, x) for x in base]
        if len(base) < k:
            faltan.append(bonito(v))
    bien = bien and ML.comprueba_autovectores(a, pares)
    trace.verificacion("lineal.autovectores", "A·v = λ·v en cada uno, con números en las letras" if bien else "alguno no cumple A·v = λ·v")
    escrito = "; ".join(f"λ = {bonito(v)}: ({', '.join(bonito(y) for y in x)})" for v, x in pares)
    if faltan and calculo == "diagonalizar":
        escrito = f"No es diagonalizable, le faltan autovectores; {escrito}"
    return _finalizar(peticion, trace, escrito, aproximado=None, avisos=tuple(dict.fromkeys(condiciones)),
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "A·v = λ·v con números en las letras", ""))


__all__ = ["CALCULOS", "calcula"]
