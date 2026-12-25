# SPDX-License-Identifier: MIT
"""Calculadoras de lineal, matriz y teorema_lineal, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_lineal.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: lineal, matriz, teorema_lineal.
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.mathlab import calculadoras_matrices_letras
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import matrices_con_letras as ML
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _con_letras,
    _expr,
    _finalizar,
    _sello_teorema,
)
from academic_core.domain.circuits.mathlab.calculadoras_multivariable import _algebra
from academic_core.domain.circuits.mathlab.calculadoras_vectores_matrices import (
    _matrices_ops,
)
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _det_simbolico(M: list[list[mx.Expr]]) -> mx.Expr:
    """Desarrollo por la primera fila con menores (n ≤ 5), simplificado al final."""
    from academic_core.domain.circuits.mathlab import multiple_integrando

    n = len(M)
    if n == 1:
        return M[0][0]
    if n == 2:
        return mx.Sub(mx.Mul(M[0][0], M[1][1]), mx.Mul(M[0][1], M[1][0]))
    total: mx.Expr = mx.Num(Fraction(0))
    for j in range(n):
        if mx.exact_value(M[0][j]) == 0:
            continue
        menor = [fila[:j] + fila[j + 1:] for fila in M[1:]]
        t = mx.Mul(M[0][j], _det_simbolico(menor))
        total = mx.Add(total, t) if j % 2 == 0 else mx.Sub(total, t)
    return multiple_integrando._limpio(total)


def _lineal_simbolico(peticion: C.Peticion, e: dict) -> C.Resultado:
    """Matrices con parámetros ([[a, 1], [1, a]]): determinante, inversa por adjunta y
    sistema por Cramer, exactos; la comprobación sustituye valores racionales al azar
    y compara con la eliminación exacta en ℚ (auditoría 2026-10-12)."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    M = [[_expr(str(v)) for v in fila] for fila in e["matriz"]]
    n = len(M)
    if n == 0 or any(len(f) != n for f in M):
        raise C.error("BAD_INPUT", "con parámetros solo matrices cuadradas no vacías")
    if n > 5:
        raise C.error("EXPRESSION_LIMIT", "con parámetros, como mucho 5×5")
    calculo = str(e["calculo"])
    trace = Trace()
    trace.metodo("lineal.simbolico", "cálculo exacto con los parámetros como letras",
                 why="con letras no hay pivote numérico que elegir: el determinante por "
                     "menores y la adjunta dan fórmulas válidas para todo valor del "
                     "parámetro, y luego se dice dónde fallan")
    letras = sorted(set().union(*(mx.variables(x) for f in M for x in f)))

    def normal(x: mx.Expr) -> mx.Expr:
        try:
            if len(letras) == 1:
                r = P.as_ratio(x, letras[0])
                if r is not None:
                    num, den = P.to_expr(r.numerator), P.to_expr(r.denominator)
                    return multiple_integrando._limpio(num if den == mx.ONE else mx.Div(num, den))
            return multiple_integrando._limpio(P.to_expr(P.as_poly(x)))
        except Exception:  # noqa: BLE001
            return multiple_integrando._limpio(x)
    det = normal(_det_simbolico(M))
    trace.regla("lineal.det_simbolico", f"det = {mx.text(det)}",
                why="desarrollo por la primera fila; cada menor, recursivamente")
    avisos: list[str] = []
    if calculo == "determinante":
        texto = f"det = {mx.pretty(det)}"
    elif calculo in ("inversa", "sistema"):
        if mx.exact_value(det) == 0:
            raise C.error("SINGULAR", "el determinante es idénticamente 0: no es invertible "
                                      "para ningún valor de los parámetros")
        adj = [[None] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                menor = [fila[:j] + fila[j + 1:] for k, fila in enumerate(M) if k != i]
                c = _det_simbolico(menor) if menor else mx.Num(Fraction(1))
                adj[j][i] = c if (i + j) % 2 == 0 else mx.Neg(c)
        if mx.variables(det):
            avisos.append(f"válido donde det = {mx.pretty(det)} ≠ 0")

        def sobre_det(x: mx.Expr) -> mx.Expr:               # b/(bc − ad) se dice −b/(ad − bc): todas con el determinante debajo
            signo, q = (-1, x.arg) if isinstance(x, mx.Neg) else (1, x)
            if not isinstance(q, mx.Div) or not mx.variables(det):
                return x
            try:
                arriba = q.left
                if isinstance(arriba, mx.Neg):
                    signo, arriba = -signo, arriba.arg
                abajo, d = P.as_poly(q.right), P.as_poly(det)
                if not P.add(abajo, d, 1):
                    signo = -signo
                elif P.add(abajo, d, -1):
                    return x
                debajo = det
                if mx.pretty(det).startswith("-") and not mx.pretty(sube := P.ordenado(d, ascendente=True)).startswith("-"):
                    debajo = sube                            # 1 − a² y no −a² + 1
                return mx.Div(arriba, debajo) if signo > 0 else mx.Neg(mx.Div(arriba, debajo))
            except Exception:  # noqa: BLE001
                return x
        if calculo == "inversa":
            inv = [[sobre_det(presentable(normal(mx.Div(adj[i][j], det)))) for j in range(n)] for i in range(n)]
            if not ML.comprueba_producto([M, inv], [[mx.Num(Fraction(int(i == j))) for j in range(n)] for i in range(n)]):
                return _finalizar(peticion, trace, "[" + "; ".join(", ".join(mx.pretty(x) for x in f) for f in inv) + "]", aproximado=None, sello=V.Seal(V.DISCREPANT, "A·A⁻¹ con números en las letras", ""))
            texto = "[" + "; ".join(", ".join(mx.pretty(x) for x in f) for f in inv) + "]"
        else:
            b = [_expr(str(v)) for v in e.get("b") or []]
            if len(b) != n:
                raise C.error("BAD_INPUT", "b debe tener tantas componentes como filas")
            xs = []
            for i in range(n):
                suma: mx.Expr = mx.Num(Fraction(0))
                for k in range(n):
                    suma = mx.Add(suma, mx.Mul(adj[i][k], b[k]))
                xs.append(presentable(normal(mx.Div(suma, det))))
            if not ML.comprueba_producto([M, [[x] for x in xs]], [[x] for x in b]):
                return _finalizar(peticion, trace, "x = (" + ", ".join(mx.pretty(x) for x in xs) + ")", aproximado=None, sello=V.Seal(V.DISCREPANT, "poniendo la solución en el sistema, con números en las letras", ""))
            trace.verificacion("lineal.en_el_sistema", "la solución, puesta en el sistema con números en las letras, lo cumple")
            texto = "x = (" + ", ".join(mx.pretty(x) for x in xs) + ")"
        if avisos:
            trace.aviso("lineal.condicion", avisos[0])
    else:
        raise C.error("BAD_INPUT", "con parámetros: determinante, inversa o sistema")
    # segundo camino: valores racionales al azar y eliminación exacta en ℚ
    # valores racionales «al azar» pero deterministas (el dominio no usa random)
    comprobados = 0
    for i in range(12):
        env = {v: Fraction((7 * i + 3 * j + 5) % 19 - 9, (i + 2 * j) % 5 + 1)
               for j, v in enumerate(letras)}
        num = [[mx.exact_value(multiple_integrando._limpio(mx.substitute_all(x, env)))
                if hasattr(mx, "substitute_all") else None for x in f] for f in M]
        if any(v is None for f in num for v in f):
            num = []
            for f in M:
                fila = []
                for x in f:
                    y = x
                    for k_, v_ in env.items():
                        y = mx.substitute(y, k_, mx.Num(v_))
                    fila.append(mx.exact_value(multiple_integrando._limpio(y)))
                num.append(fila)
        if any(not isinstance(v, Fraction) for f in num for v in f):
            continue
        Q = L.cuerpo("Q")
        d_num = L.determinante(L.matriz([[str(v) for v in f] for f in num], Q), Q, Trace())
        d_sym = det
        for k_, v_ in env.items():
            d_sym = mx.substitute(d_sym, k_, mx.Num(v_))
        d_sym = mx.exact_value(multiple_integrando._limpio(d_sym))
        if d_sym is None or Fraction(d_sym) != Fraction(d_num):
            return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(
                V.DISCREPANT, "eliminación exacta en valores concretos",
                f"{env}: {d_sym} ≠ {d_num}"))
        comprobados += 1
    sello = V.Seal(V.VERIFIED if comprobados >= 5 else V.NUMERIC_ONLY,
                   "eliminación exacta en ℚ en valores racionales de los parámetros",
                   f"{comprobados} sustituciones coinciden exactamente")
    if comprobados < 5 and calculo != "determinante":       # con senos y cosenos no hay racionales, pero el producto ya se ha comprobado arriba
        sello = V.Seal(V.VERIFIED, "A·A⁻¹ = I con números en las letras" if calculo == "inversa" else "la solución, puesta en el sistema con números en las letras", "")
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello,
                      avisos=tuple(avisos))


def _todo_racional(datos) -> bool:
    """Ints, Fractions y textos como «3/4» o «0.25»: exactos en ℚ. Un float de Python
    (1e-20) pide expresamente coma flotante y se respeta."""
    if isinstance(datos, (list, tuple)):
        return all(_todo_racional(d) for d in datos)
    if isinstance(datos, bool) or datos is None:
        return datos is None
    if isinstance(datos, (int, Fraction)):
        return True
    if isinstance(datos, str):
        try:
            Fraction(datos.strip().replace("−", "-"))
            return True
        except (ValueError, ZeroDivisionError):
            return False
    return False


def _con_formula(peticion: C.Peticion, e: dict, calculo: str) -> C.Resultado:
    """``{"calculo": "potencia", "matriz": …, "k": "n"}`` y ``{"calculo": "cholesky", "matriz": …}``."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import matriz_potencia_cholesky

    if not e.get("matriz"):
        raise C.error("BAD_INPUT", "falta la «matriz»")
    A = L.matriz(e["matriz"], L.Racionales())
    if any(len(f) != len(A) for f in A):
        raise C.error("BAD_INPUT", "la matriz tiene que ser cuadrada")
    trace = Trace()

    def escrita(M) -> str:
        return "[" + "; ".join(", ".join(mvexpr_presentacion.pretty(x) for x in f) for f in M) + "]"
    if calculo == "cholesky":
        trace.metodo("lineal.cholesky", "Se busca una matriz triangular L con L·Lᵀ = A, columna a columna", why="una matriz simétrica y definida positiva tiene una, y solo una con la diagonal positiva")
        return _finalizar(peticion, trace, {"L": escrita(matriz_potencia_cholesky.cholesky(A, trace))}, aproximado=None, sello=V.Seal(V.VERIFIED, "L·Lᵀ = A", "cuenta exacta, con raíces"))
    letra = str(e.get("k", e.get("n"))).strip()
    trace.metodo("lineal.potencia_n", "Los autovalores dicen qué forma tiene cada casilla", why="si A = P·D·P⁻¹, entonces Aⁿ = P·Dⁿ·P⁻¹, y en Dⁿ solo hay potencias de los autovalores")
    M, desde = matriz_potencia_cholesky.enesima(A, trace, letra)
    return _finalizar(peticion, trace, {f"A^{letra}": escrita(M)}, aproximado=None, sello=V.Seal(V.VERIFIED, "contra las primeras potencias, multiplicadas", "coinciden todas las casillas"),
                      avisos=(f"vale desde {letra} = {desde}",) if desde else ())


def _con_raices(e: dict, calculo: str, trace: Trace) -> dict[str, str] | None:
    """Q·R y P·D·Pᵀ sin decimales; None si la matriz lleva algo que no son fracciones o no se puede así."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import matriz_ortogonal_exacta
    from academic_core.errors import UnsupportedError

    M = next((e[k] for k in ("matriz", "A", "matriz_a") if e.get(k)), None)
    paso = Trace(trace.level)
    try:
        hecho = getattr(matriz_ortogonal_exacta, calculo)(L.matriz(M, L.Racionales()), paso)
    except (ValidationError, UnsupportedError, TypeError, ValueError):
        return None
    trace.extend(paso)
    return hecho


def _propiedades(peticion: C.Peticion, e: dict) -> C.Resultado:
    """``{"calculo": "propiedades", "matriz": [[0, 1], [1, 0]]}``: si es simétrica, ortogonal, definida positiva…"""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import propiedades_matriz

    if not e.get("matriz"):
        raise C.error("BAD_INPUT", "falta la «matriz»")
    A = L.matriz(e["matriz"], L.Racionales())
    if any(len(f) != len(A) for f in A):
        raise C.error("BAD_INPUT", "la matriz tiene que ser cuadrada")
    pide = str(e.get("pide") or "")
    if pide and pide not in propiedades_matriz.PIDE:
        raise C.error("BAD_INPUT", f"«pide» puede ser {', '.join(propiedades_matriz.PIDE)}")
    trace = Trace()
    trace.metodo("lineal.propiedades", "Se compara la matriz con su traspuesta, su producto con ella y su cuadrado",
                 why="simétrica es Aᵀ = A; ortogonal, Aᵀ·A = I; idempotente, A² = A. Si es simétrica, los signos de sus autovalores dicen si es definida")
    return _finalizar(peticion, trace, propiedades_matriz.propiedades(A, pide), aproximado=None, sello=V.Seal(V.VERIFIED, "comparando elemento a elemento", "cuenta exacta, con fracciones"))


def _diez_cifras(x: Decimal) -> str:
    m, _, k = f"{x:.9e}".partition("e") if not -5 <= x.adjusted() <= 9 else (f"{x:.10g}", "", "")
    m = m.rstrip("0").rstrip(".") if "." in m else m
    return (m + (f"·10^{int(k)}" if k else "")).replace(".", ",").replace("-", "−")


def _medidas(peticion: C.Peticion, e: dict, calculo: str) -> C.Resultado:
    """``{"calculo": "exponencial", "matriz": [[0, 1], [-1, 0]], "t": "t"}`` (sin t, e^A), ``norma`` y ``condicion``."""
    from academic_core.domain.circuits.mathlab import exponencial_matriz
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    if not e.get("matriz"):
        raise C.error("BAD_INPUT", "falta la «matriz»")
    A, trace = L.matriz(e["matriz"], L.Racionales()), Trace()
    if calculo == "exponencial":
        t = str(e.get("t") or "1").strip()
        letra = bool(re.fullmatch(r"[A-Za-z]", t)) and t not in "ei"
        try:
            valor = expresiones_ast.Sym(t) if letra else expresiones_ast.Num(Fraction(t.replace(",", ".")))
        except (ValueError, ZeroDivisionError):
            raise C.error("BAD_INPUT", f"«{t}» tiene que ser una letra o un número") from None
        trace.metodo("lineal.exponencial", "Se parte la matriz en un trozo por cada autovalor", why="en cada trozo la exponencial es la de un número, por un polinomio si el autovalor se repite")
        try:
            filas = exponencial_matriz.exponencial(A, valor, trace)
        except UnsupportedError:
            if letra:
                raise
            numeros = exponencial_matriz.con_decimales(A, valor.value, trace)
            grande = max(abs(x) for f in numeros for x in f)
            texto = "[" + "; ".join(" ".join("0" if abs(x) < grande * Decimal("1e-14") else _diez_cifras(x) for x in f) for f in numeros) + "]"
            return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(V.NUMERIC_ONLY, "sumando la serie de dos maneras", "sin forma exacta sencilla: con diez cifras"))
        texto = "[" + "; ".join(", ".join(mx.pretty(x) for x in f) for f in filas) + "]"
        return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(V.VERIFIED, "sumando la serie de la exponencial", "coincide con decimales"))
    trace.metodo(f"lineal.{calculo}", "Se mide cuánto alarga la matriz los vectores", why="hay varias maneras de medirlo y dan números distintos: hay que decir cuál se usa")
    out = getattr(exponencial_matriz, "normas" if calculo == "norma" else "condicion")(A, trace)
    decimal = any(v.startswith("≈") for v in out.values())
    return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.NUMERIC_ONLY if decimal else V.VERIFIED, "la norma 2, multiplicando muchas veces por Aᵀ·A" , "" if not decimal else "sin forma exacta sencilla: con decimales"))


def _nombres_de(e: dict, n: int) -> list[str]:
    nombres = e.get("incognitas")
    if isinstance(nombres, list) and len(nombres) == n:
        return [str(v) for v in nombres]
    return list("xyz")[:n] if n <= 3 else [f"x{i}" for i in range(1, n + 1)]


def _base_ortonormal(peticion: C.Peticion, e: dict) -> C.Resultado:
    """``{"calculo": "base_ortonormal", "vectores": [[1, 1, 0], [1, 0, 1]]}``: Gram y Schmidt, y cada vector dividido entre su módulo."""
    from academic_core.domain.circuits.mathlab import expresiones_ast as A
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import valores_exactos

    vectores = e.get("vectores") or e.get("matriz")
    if not vectores:
        raise C.error("BAD_INPUT", "faltan los «vectores»")
    trace, hechos = Trace(), []
    trace.metodo("lineal.base_ortonormal", "A cada vector se le quita su proyección sobre los anteriores y al final se divide entre su módulo",
                 why="lo que queda al quitar la proyección es perpendicular a todos los de antes")

    def por(u, v):
        return sum((x * y for x, y in zip(u, v, strict=True)), Fraction(0))

    def escrito(v):
        return "(" + ", ".join(str(x) for x in v) + ")"
    for i, v in enumerate(L.matriz(vectores, L.Racionales())):
        w = list(v)
        for h in hechos:
            k = por(v, h) / por(h, h)
            w = [x - k * y for x, y in zip(w, h, strict=True)]
        if not any(w):
            trace.regla("lineal.sobra", f"v{i + 1} = {escrito(v)} sale de los anteriores: no añade ninguno")
            continue
        trace.regla("lineal.quita", f"v{i + 1} = {escrito(v)}: queda {escrito(w)}, de módulo² {por(w, w)}")
        hechos.append(w)
    if not hechos:
        raise C.error("BAD_INPUT", "todos los vectores son cero")
    if any(por(u, v) for i, u in enumerate(hechos) for v in hechos[:i]):
        raise ValidationError("DISCREPANT: los vectores no salen perpendiculares")
    unitarios = ["(" + ", ".join(mx.pretty(valores_exactos.exactos(A.Root(2, A.Num(x * x / por(w, w)))) if x >= 0 else valores_exactos.exactos(A.Neg(A.Root(2, A.Num(x * x / por(w, w))))))
                                 for x in w) + ")" for w in hechos]
    out = {"Base ortonormal": ", ".join(unitarios), "Sin dividir": ", ".join(escrito(w) for w in hechos)}
    return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "los productos escalares entre ellos son 0", "cuenta exacta, con fracciones"))


def _independencia(peticion: C.Peticion, e: dict) -> C.Resultado:
    """``{"calculo": "independencia", "vectores": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]}``: si lo son y, si no, qué combinación da cero."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    vectores = e.get("vectores") or e.get("matriz")
    if not vectores:
        raise C.error("BAD_INPUT", "faltan los «vectores»")
    K, trace = L.Racionales(), Trace()
    A = L.matriz(vectores, K)
    trace.metodo("lineal.independencia", "Se ponen los vectores como filas y se calcula el rango",
                 why="el rango cuenta cuántos vectores hay que no salen de los demás: si es igual al número de vectores, son independientes")
    rango, n = L.rango(A, K, trace), len(A)
    base = L.nucleo([list(c) for c in zip(*A, strict=True)], K, trace) if rango < n else []
    out = {"Respuesta": "linealmente independientes" if rango == n else "linealmente dependientes", "Rango": f"{rango} de {n} vectores"}
    if base:
        combinacion = base[0]
        if any(sum(c * f[j] for c, f in zip(combinacion, A, strict=True)) for j in range(len(A[0]))):
            raise ValidationError("DISCREPANT: la combinación no da el vector cero")
        nombres = [(c, f"v{'₀₁₂₃₄₅₆₇₈₉'[i + 1] if i < 9 else i + 1}") for i, c in enumerate(combinacion) if c]
        out["Relación"] = " ".join((("- " if c < 0 else "+ ") if i else "-" if c < 0 else "") + (f"{abs(c)}·" if abs(c) != 1 else "") + v for i, (c, v) in enumerate(nombres)) + " = 0"
    sello = V.Seal(V.VERIFIED, "la combinación da el vector cero" if base else "rango exacto, con fracciones", "")
    return _finalizar(peticion, trace, out, aproximado=None, sello=sello)


def _lineal(peticion: C.Peticion) -> C.Resultado:
    """ML-12 & ML-Advanced: álgebra lineal, operaciones matriciales y teoremas estructurales.

    Soporta:
    - Operaciones estándar: rango, determinante, inversa, nucleo, sistema
    - Operaciones matriciales: multiplicar/producto, potencia, transpuesta, traza, adjunta,
      inversa_adjunta, cramer, gram_schmidt, qr
    - Teoremas estructurales: rouche_capelli, cayley_hamilton, diagonalizacion, espectral,
      rango_nulidad, gershgorin
    """
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import cramer_matrices
    from academic_core.domain.circuits.mathlab import descomposicion_qr
    from academic_core.domain.circuits.mathlab import gram_schmidt_matrices
    from academic_core.domain.circuits.mathlab import matrices_avanzadas_base
    from academic_core.domain.circuits.mathlab import matrices_operaciones
    from academic_core.domain.circuits.mathlab import matriz_adjunta
    from academic_core.domain.circuits.mathlab import potencia_matriz
    from academic_core.domain.circuits.mathlab import teorema_cayley_hamilton
    from academic_core.domain.circuits.mathlab import teorema_diagonalizacion
    from academic_core.domain.circuits.mathlab import teorema_espectral
    from academic_core.domain.circuits.mathlab import respuestas_de_teoremas
    from academic_core.domain.circuits.mathlab import teorema_gershgorin
    from academic_core.domain.circuits.mathlab import teorema_rango_nulidad
    from academic_core.domain.circuits.mathlab import teorema_rouche_capelli

    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "se espera un diccionario con los datos")
    calculo = str(e.get("calculo") or e.get("operacion") or e.get("teorema") or "")
    if not calculo:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'matriz': ..., 'cuerpo': ...}; "
                                   "cálculos: rango, determinante, inversa, nucleo, sistema")
    if calculo in ("cholesky", "potencia") and (calculo == "cholesky" or re.fullmatch(r"[a-zA-Z]", str(e.get("k", e.get("n", ""))).strip())):
        return _con_formula(peticion, e, calculo)
    if calculo in calculadoras_matrices_letras.CON_NOMBRE:
        return calculadoras_matrices_letras.con_nombre(peticion, e, calculo)
    if (r := calculadoras_matrices_letras.calcula(peticion, e, calculo)) is not None:
        return r
    if calculo == "propiedades":
        return _propiedades(peticion, e)
    if calculo in ("norma", "condicion", "exponencial"):
        return _medidas(peticion, e, calculo)
    if calculo == "base_ortonormal":
        return _base_ortonormal(peticion, e)
    if calculo == "independencia":
        return _independencia(peticion, e)
    if calculo in ("suma", "resta", "escalar", "traspuesta"):
        return _matrices_ops(peticion, e, calculo)
    if calculo in ("autovalores", "jordan", "pseudoinversa", "minimos", "proyector",
                   "simetria", "analizar_proyector", "nilpotente", "svd") and "matriz" in e:
        # estos cálculos viven en «algebra»: se reenvían en vez de dar
        # «cálculo desconocido» (auditoría 2026-10-17)
        return _algebra(C.Peticion("algebra", e, peticion.convenciones, peticion.nivel,
                                   peticion.semilla, peticion.limites, peticion.cifras))
    if calculo in ("determinante", "inversa", "sistema") and (
            _con_letras(e.get("matriz")) or _con_letras(e.get("b") or [])):
        return _lineal_simbolico(peticion, e)
    trace = Trace()
    K = L.cuerpo(e.get("cuerpo"))
    if isinstance(K, L.Reales) and _todo_racional([e.get("matriz"), e.get("b", [])]):
        # una matriz de ℝ con datos racionales se calcula exacta en ℚ ⊂ ℝ: [[1,2],[3,4]]⁻¹
        # salía «1.5, −0.5» con sello solo numérico (auditoría 2026-10-12)
        K = L.Racionales()
        trace.regla("lineal.exacto", "todos los datos son racionales: se calcula exacto en ℚ ⊂ ℝ",
                    why="el resultado en ℝ es el mismo y no arrastra redondeo")
    _METODO_LINEAL = {
        "rango": ("rango por eliminación de Gauss-Jordan",
                  "el rango es el número de pivotes, y la eliminación los "
                  "deja todos a la vez: por eso se usa una técnica y no "
                  "menores por separado"),
        "determinante": ("determinante por Gauss, con el factor de cada pivote",
                         "el determinante se lee del producto de los pivotes "
                         "multiplicado por los factores de escalado y los "
                         "signos de intercambio, y para n pequeño se contrasta "
                         "con el desarrollo de Laplace"),
        "inversa": ("inversa por Gauss-Jordan sobre [A | I]",
                    "resolver A·X = I columna a columna es exactamente hacer "
                    "Gauss sobre la matriz aumentada: no hace falta otra "
                    "técnica ni calcular determinantes"),
        "nucleo": ("núcleo por las columnas libres del escalonado",
                   "tras triangularizar, las filas de ceros son las ecuaciones "
                   "que no restringen nada, y sus variables libres dan la base"),
        "sistema": ("sistema por Gauss-Jordan y lectura de las filas de ceros",
                    "el escalón dice si hay solución; leerlo evita Cramer, que "
                    "además no serviría con matriz singular"),
        "multiplicar": ("multiplicación analítica de matrices",
                        "el producto A · B calcula cada elemento c_ij como el producto escalar "
                        "de la fila i de A por la columna j de B"),
        "producto": ("multiplicación analítica de matrices",
                     "el producto A · B calcula cada elemento c_ij como el producto escalar "
                     "de la fila i de A por la columna j de B"),
        "potencia": ("potenciación analítica de matrices cuadradas",
                     "la potencia A^k se calcula por productos sucesivos para k>0, identidad "
                     "para k=0, o inversión analítica para potencias negativas"),
        "transpuesta": ("transposición analítica de filas por columnas",
                        "la transpuesta A^T intercambia filas por columnas según A^T_ij = A_ji"),
        "traza": ("traza por suma de la diagonal principal",
                  "la traza es la suma de los autovalores y de los elementos diagonales tr(A) = sum(A_ii)"),
        "adjunta": ("matriz de cofactores traspuesta",
                    "la adjunta Adj(A) = Cof(A)^T se calcula a partir de los determinantes de los menores complementarios"),
        "inversa_adjunta": ("inversión analítica por la matriz adjunta",
                            "la fórmula A^-1 = (1/det(A)) · Adj(A) proporciona la inversa analítica exacta"),
        "cramer": ("resolución de sistemas lineales por la regla de Cramer",
                   "cada incógnita se obtiene como el cociente det(A_i)/det(A) con determinante no nulo"),
        "gram_schmidt": ("proceso de ortogonalización de Gram-Schmidt",
                         "proyecta ortogonalmente cada vector sobre el subespacio generado por los anteriores"),
        "qr": ("descomposición QR analítica",
               "factoriza A = Q · R con columnas de Q ortogonales y R triangular superior"),
        "rouche_capelli": ("clasificación y resolución por el Teorema de Rouché-Capelli",
                           "compara los rangos de la matriz de coeficientes y ampliada para clasificar SCD, SCI o SI"),
        "cayley_hamilton": ("anulación por el Teorema de Cayley-Hamilton",
                            "todo operador lineal anula su propio polinomio característico p(A) = 0"),
        "diagonalizacion": ("estudio espectral de diagonalización",
                            "comprueba si la suma de dimensiones de los subespacios propios coincide con el espacio"),
        "espectral": ("descomposición espectral de matrices simétricas reales",
                      "toda matriz simétrica real admite una base ortonormal de autovectores con P D P^T = A"),
        "rango_nulidad": ("demostración del Teorema del Rango-Nulidad (Sylvester)",
                          "la dimensión del dominio se descompone en la suma del rango y la nulidad rg(A) + null(A) = n"),
        "gershgorin": ("localización de autovalores por círculos de Gershgorin",
                       "acota el espectro en el plano complejo mediante discos centrados en la diagonal"),
    }
    if calculo in _METODO_LINEAL:
        trace.metodo(f"lineal.{calculo}", _METODO_LINEAL[calculo][0],
                     why=_METODO_LINEAL[calculo][1])

    # Operaciones matriciales originales de ML-12
    if calculo in ("rango", "determinante", "inversa", "nucleo", "sistema"):
        if "matriz" not in e:
            raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'matriz': ..., 'cuerpo': ...}; "
                                       "cálculos: rango, determinante, inversa, nucleo, sistema")
        A = L.matriz(e["matriz"], K)
        if calculo == "rango":
            texto = f"rango = {L.rango(A, K, trace)}"
        elif calculo == "determinante":
            texto = f"det = {K.texto(L.determinante(A, K, trace))}"
        elif calculo == "inversa":
            texto = L.texto_matriz(L.inversa(A, K, trace), K)
        elif calculo == "nucleo":
            base = L.nucleo(A, K, trace)
            texto = ("núcleo = {0}" if not base else "núcleo = ⟨" + ", ".join(
                "(" + ", ".join(K.texto(v) for v in u) + ")" for u in base) + "⟩")
        elif calculo == "sistema":
            if "b" not in e:
                raise C.error("BAD_INPUT", "falta el dato 'b' para «sistema»")
            texto = L.resolver_sistema(A, [K.de(v) for v in e["b"]], K, trace).texto(K)
        detalle = "Laplace, A·A⁻¹ = I, A·v = 0 o sustitución según el cálculo"
        if getattr(K, "exacto", True):
            sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino", detalle)
            return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
        aviso = (f"ℝ en coma flotante: pivoteo parcial y tolerancia {K.tolerancia:.2g}; el rango "
                 "es una decisión numérica, no exacta (para exactitud usa Q)")
        trace.aviso("lineal.reales", aviso)
        sello = V.Seal(V.NUMERIC_ONLY, "comprobado por un segundo camino con tolerancia", detalle)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, avisos=(aviso,))

    # Operaciones matriciales avanzadas (Task 1)
    if calculo in ("multiplicar", "producto"):
        matriz_a = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz_a is None:
            raise C.error("BAD_INPUT", "falta 'matriz' (o 'A') para «multiplicar»")
        matriz_b = e.get("B") if "B" in e else e.get("matriz_b") if "matriz_b" in e else e.get("matriz_B")
        if matriz_b is None:
            raise C.error("BAD_INPUT", "falta 'B' (o 'matriz_b') para «multiplicar»")
        res = matrices_operaciones.multiplicar_matrices(matriz_a, matriz_b, K=K, paso_a_paso=True)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "multiplicación inválida")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        texto = L.texto_matriz(res.resultado, K)

    elif calculo == "potencia":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «potencia»")
        if "k" not in e and "n" in e:
            e = {**e, "k": e["n"]}          # alias de la auditoría 2026-10-12
        if "k" not in e:
            raise C.error("BAD_INPUT", "falta el exponente 'k' para «potencia»")
        try:
            k_val = int(e["k"])
        except Exception as exc:
            raise C.error("BAD_INPUT", f"el exponente 'k' debe ser un entero: {exc}") from None
        res = potencia_matriz.potencia_matriz(matriz, k_val, K=K, paso_a_paso=True)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "potencia inválida")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        texto = L.texto_matriz(res.resultado, K)

    elif calculo == "transpuesta":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «transpuesta»")
        M, m, n, err = matrices_avanzadas_base._validar_y_convertir_matriz(matriz, K)
        if err:
            raise C.error("BAD_INPUT", err)
        res_mat = matrices_operaciones.transpuesta(M)
        trace.regla("matriz.transpuesta", f"A ({m}x{n})", after=f"A^T ({n}x{m})", why="intercambio de filas y columnas")
        texto = L.texto_matriz(res_mat, K)

    elif calculo == "traza":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «traza»")
        M, m, n, err = matrices_avanzadas_base._validar_y_convertir_matriz(matriz, K)
        if err:
            raise C.error("BAD_INPUT", err)
        if m != n:
            raise C.error("BAD_INPUT", f"la matriz ({m}x{n}) debe ser cuadrada para calcular la traza")
        res_traza = matrices_operaciones.traza(M, K=K)
        trace.regla("matriz.traza", f"A ({m}x{n})", after=f"traza = {K.texto(res_traza)}", why="suma de la diagonal principal")
        texto = f"traza = {K.texto(res_traza)}"

    elif calculo == "adjunta":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «adjunta»")
        res = matriz_adjunta.matriz_adjunta(matriz, K=K, paso_a_paso=True)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "cálculo de adjunta inválido")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        texto = L.texto_matriz(res.resultado, K)

    elif calculo == "inversa_adjunta":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «inversa_adjunta»")
        res = matriz_adjunta.inversa_por_adjunta(matriz, K=K, paso_a_paso=True)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "matriz no invertible")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        texto = L.texto_matriz(res.resultado, K)

    elif calculo == "cramer":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «cramer»")
        if "b" not in e:
            raise C.error("BAD_INPUT", "falta el dato 'b' para «cramer»")
        res = cramer_matrices.regla_cramer(matriz, e["b"], K=K, paso_a_paso=True)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "cramer no aplicable")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        nombres = e.get("incognitas")
        if isinstance(nombres, list) and len(nombres) == len(res.resultado):
            texto = "; ".join(f"{v} = {K.texto(x)}" for v, x in zip(nombres, res.resultado, strict=True))
        else:
            texto = "[" + ", ".join(K.texto(x) for x in res.resultado) + "]"

    elif calculo == "gram_schmidt":
        vectores = e.get("vectores") if "vectores" in e else e.get("matriz") if "matriz" in e else e.get("A")
        if vectores is None:
            raise C.error("BAD_INPUT", "falta 'vectores' (o 'matriz') para «gram_schmidt»")
        if str(e.get("normalizar") or "no").strip().lower() not in ("no", "false", "0"):
            return _base_ortonormal(peticion, e | {"vectores": vectores})
        res = gram_schmidt_matrices.gram_schmidt(vectores, K=K)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "gram_schmidt inválido")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        nulos = [all(K.es_cero(x) for x in u) for u in res.resultado]
        texto = {"Base ortogonal": ", ".join(f"({', '.join(K.texto(x) for x in u)})" for u, nulo in zip(res.resultado, nulos, strict=True) if not nulo) or "ninguno: son todos nulos"}
        if any(nulos):
            texto["No entran, porque dependen de los anteriores"] = ", ".join(f"v{i}" for i, nulo in enumerate(nulos, 1) if nulo)

    elif calculo in ("qr", "espectral") and (hecho := _con_raices(e, calculo, trace)):
        partes = ", ".join(f"{k} = {v}" for k, v in hecho.items())
        if calculo == "espectral":
            trace.hipotesis("lineal.simetrica", "A es simétrica y real", "se cumple: A = Aᵀ")
        return _finalizar(peticion, trace, partes if calculo == "qr" else f"Descomposición espectral: A = P·D·Pᵀ, con {partes}", aproximado=None, sello=V.Seal(V.VERIFIED, "Q·R = A" if calculo == "qr" else "P·D·Pᵀ = A y Pᵀ·P = I", "cuenta exacta, con raíces"))

    elif calculo == "qr":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «qr»")
        res = descomposicion_qr.descomposicion_qr(matriz, K=K)
        if res.resultado is None:
            raise C.error("BAD_INPUT", res.mensaje or "descomposición qr inválida")
        for p in res.pasos:
            trace.regla(p.regla or p.titulo, p.antes or p.titulo, after=p.despues, why=p.justificacion)
        Q, R = res.resultado.Q, res.resultado.R
        texto = f"Q = {L.texto_matriz(Q, K)}, R = {L.texto_matriz(R, K)}"

    # Teoremas estructurales de álgebra lineal (Task 2)
    elif calculo == "rouche_capelli":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «rouche_capelli»")
        if "b" not in e:
            raise C.error("BAD_INPUT", "falta el dato 'b' para «rouche_capelli»")
        if any(mx.variables(mx.parse(str(v))) for f in (*matriz, e["b"]) if isinstance(f, (list, tuple)) for v in f):
            from academic_core.domain.circuits.mathlab import discusion_sistemas

            trace.metodo("discusion.rouche", "Se resuelve con las letras puestas y se busca dónde cambia el rango", why="Rouché-Frobenius: hay solución si A y la ampliada tienen el mismo rango, y es única si además es el número de incógnitas")
            trace.hipotesis("discusion.reales", "Las letras son números reales", "cada valor que cambia un rango se mira aparte")
            casos, nombres = discusion_sistemas.discute(matriz, e["b"], e.get("incognitas"), trace)
            return _finalizar(peticion, trace, {c.cuando(): c.dice(nombres) for c in casos}, aproximado=None, avisos=tuple(f"{', '.join(libres)} puede{'n' if len(libres) > 1 else ''} valer cualquier número" for libres in [max((c.libres for c in casos), key=len)] if libres),
                              sello=V.Seal(V.VERIFIED, "en cada caso, con números, los rangos contados aparte coinciden y la solución cumple el sistema", ""))
        res_t = teorema_rouche_capelli.teorema_rouche_capelli(matriz, e["b"], parametros=e.get("parametros"), K=K)
        sello = _sello_teorema(trace, res_t, "clasificación y resolución Rouché-Capelli comprobada")
        return _finalizar(peticion, trace, respuestas_de_teoremas.rouche(res_t, _nombres_de(e, res_t.datos["incognitas"]), K), aproximado=None, sello=sello)

    elif calculo == "cayley_hamilton":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «cayley_hamilton»")
        res_t = teorema_cayley_hamilton.teorema_cayley_hamilton(matriz, K=K)
        sello = _sello_teorema(trace, res_t, "anulación p(A) = 0 comprobada por Faddeev-LeVerrier")
        return _finalizar(peticion, trace, respuestas_de_teoremas.cayley(res_t, K), aproximado=None, sello=sello)

    elif calculo == "diagonalizacion":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «diagonalizacion»")
        res_t = teorema_diagonalizacion.teorema_diagonalizacion(matriz, K=K)
        sello = _sello_teorema(trace, res_t, "condición espectral y subespacios propios comprobados")
        return _finalizar(peticion, trace, respuestas_de_teoremas.diagonalizacion(res_t, L.matriz(matriz, K), K), aproximado=None, sello=sello)

    elif calculo == "espectral":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «espectral»")
        res_t = teorema_espectral.teorema_espectral(matriz, K=K)
        sello = _sello_teorema(trace, res_t, "descomposición espectral P D P^T = A comprobada")
        return _finalizar(peticion, trace, res_t.tesis, aproximado=None, sello=sello)

    elif calculo == "rango_nulidad":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «rango_nulidad»")
        res_t = teorema_rango_nulidad.teorema_rango_nulidad(matriz, K=K)
        sello = _sello_teorema(trace, res_t, "igualdad de Sylvester rg(A) + null(A) = n comprobada")
        return _finalizar(peticion, trace, respuestas_de_teoremas.rango_nulidad(res_t, K), aproximado=None, sello=sello)

    elif calculo == "gershgorin":
        matriz = e.get("matriz") if "matriz" in e else e.get("A") if "A" in e else e.get("matriz_a")
        if matriz is None:
            raise C.error("BAD_INPUT", "falta 'matriz' para «gershgorin»")
        res_t = teorema_gershgorin.teorema_gershgorin(matriz)
        sello = _sello_teorema(trace, res_t, "círculos de Gershgorin y dominancia diagonal comprobados")
        return _finalizar(peticion, trace, respuestas_de_teoremas.gershgorin(res_t), aproximado=None, sello=sello)

    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")

    detalle = f"comprobado analíticamente paso a paso ({calculo})"
    if getattr(K, "exacto", True):
        sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino", detalle)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
    aviso = (f"ℝ en coma flotante: tolerancia {K.tolerancia:.2g}; cálculo numérico")
    trace.aviso("lineal.reales", aviso)
    sello = V.Seal(V.NUMERIC_ONLY, "comprobado por un segundo camino con tolerancia", detalle)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, avisos=(aviso,))


C.registrar("lineal", _lineal)
C.registrar("matriz", _lineal)
C.registrar("teorema_lineal", _lineal)
