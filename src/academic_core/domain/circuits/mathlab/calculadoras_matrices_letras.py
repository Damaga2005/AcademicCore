# SPDX-License-Identifier: MIT
"""La salida de las cuentas de matrices con letras (la usan «lineal» y «algebra»)."""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresion_matricial as EM
from academic_core.domain.circuits.mathlab import matrices_con_letras as ML
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace

CON_NOMBRE = ("cuenta", "ecuacion", "para_que")
CALCULOS = ("multiplicar", "producto", "potencia", "autovalores", "autovectores", "diagonalizar")


def calcula(peticion: C.Peticion, e: dict, calculo: str) -> C.Resultado | None:
    """None si no hay letras o no es una de estas cuentas."""
    una, otra = next((e[k] for k in ("matriz", "A", "matriz_a") if k in e), None), next((e[k] for k in ("B", "matriz_b", "matriz_B") if k in e), None)
    if calculo not in CALCULOS or una is None or not (ML.con_letras(una) or otra is not None and ML.con_letras(otra)):
        return None
    return _cuentas(peticion, calculo, ML.lee(una), otra, e.get("k", e.get("n"))) if calculo in CALCULOS[:3] else _valores(peticion, calculo, ML.lee(una))


def con_nombre(peticion: C.Peticion, e: dict, calculo: str) -> C.Resultado:
    """2A − B·Aᵗ, «AX + X = B» y «¿para qué a es A·Aᵗ diagonal?», con A, B… dichas en «matrices»."""
    trace, matrices, expr = Trace(), EM.lee_matrices(e.get("matrices", "")), str(e.get("expr") or e.get("ecuacion") or "")
    if not expr.strip():
        raise C.error("BAD_INPUT", "falta la cuenta, por ejemplo «2A - B*A^t»")
    if calculo == "cuenta":
        trace.metodo("matrices.nombre", "Se cambia cada letra mayúscula por su matriz", "AB no es lo mismo que BA: se respeta el orden")
        v, donde = EM.calcula(expr, matrices, trace)
        bien = EM.comprueba(expr, matrices, v)
        return _finalizar(peticion, trace, EM.texto(v), aproximado=None, avisos=tuple(donde), sello=V.Seal(V.VERIFIED, "la misma cuenta con decimales, hecha aparte, da lo mismo", "") if bien else V.Seal(V.NUMERIC_ONLY, "cuenta exacta sin comprobar por otro camino", ""))
    if calculo == "ecuacion":
        trace.metodo("matrices.ecuacion", "Las casillas de X son las incógnitas de un sistema", "vale también cuando no se puede despejar con una inversa")
        x, libres, donde = EM.despeja(expr, matrices, trace)
        if x is None:
            return _finalizar(peticion, trace, "No hay ninguna matriz X que lo cumpla", aproximado=None, avisos=tuple(donde), sello=V.Seal(V.VERIFIED, "el sistema de las casillas es incompatible", ""))
        avisos = tuple(donde) + ((f"{', '.join(libres)} puede{'n' if len(libres) > 1 else ''} valer cualquier número",) if libres else ())
        return _finalizar(peticion, trace, {"X": ML.texto(x)}, aproximado=None, avisos=avisos, sello=V.Seal(V.VERIFIED, "puesta en la ecuación, los dos lados dan la misma matriz", ""))
    letra, propiedad = str(e.get("letra") or "a"), str(e.get("propiedad") or "")
    if not any(mvexpr_walk.variables(x) for m in matrices.values() for f in m for x in f):
        trace.metodo("matrices.cumple", "Se hace la cuenta y se mira si lo cumple", "sin letras, la respuesta es sí o no")
        return _finalizar(peticion, trace, EM.cumple(expr, propiedad, matrices, trace), aproximado=None, sello=V.Seal(V.VERIFIED, "casilla a casilla, en exacto", ""))
    trace.metodo("matrices.para_que", f"Se iguala casilla a casilla y se buscan los valores de {letra} que valen en todas", "dos matrices son iguales si lo son todas sus casillas")
    vals, menos = EM.valores(expr, propiedad, matrices, letra, trace)
    pone = [mvexpr_presentacion.pretty(x) for x in vals or ()]
    sale = f"Cualquier valor de {letra}" if vals is None else f"Ningún valor de {letra}" if not vals else " y ".join(f"{letra} ≠ {x}" for x in pone) if menos else " o ".join(f"{letra} = {x}" for x in pone)
    return _finalizar(peticion, trace, sale, aproximado=None, sello=V.Seal(V.VERIFIED, "cada valor, puesto en las matrices, lo cumple" if vals else "se han mirado todas las casillas", ""))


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
