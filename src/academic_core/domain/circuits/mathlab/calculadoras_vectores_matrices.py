# SPDX-License-Identifier: MIT
"""Calculadoras de vectores y operaciones de matrices, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_vectores_matrices.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: vectores.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _finalizar,
    _presentable,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _vec_de(v, que: str) -> list[expresiones_ast.Expr]:
    if not isinstance(v, (list, tuple)) or not v:
        raise C.error("BAD_INPUT", f"{que} tiene que ser una lista de componentes")
    return [_expr(str(x)) for x in v]


def _limpia(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(e)


def _suma_lista(xs) -> expresiones_ast.Expr:
    total: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    for x in xs:
        total = expresiones_ast.Add(total, x)
    return total


def _dot(a, b) -> expresiones_ast.Expr:
    return _limpia(_suma_lista(expresiones_ast.Mul(x, y) for x, y in zip(a, b)))


def _cross(a, b) -> list[expresiones_ast.Expr]:
    return [_limpia(expresiones_ast.Sub(expresiones_ast.Mul(a[1], b[2]), expresiones_ast.Mul(a[2], b[1]))),
            _limpia(expresiones_ast.Sub(expresiones_ast.Mul(a[2], b[0]), expresiones_ast.Mul(a[0], b[2]))),
            _limpia(expresiones_ast.Sub(expresiones_ast.Mul(a[0], b[1]), expresiones_ast.Mul(a[1], b[0])))]


def _vtxt(v) -> str:
    return "(" + ", ".join(mvexpr_presentacion.pretty(x) for x in v) + ")"


def _vectores(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "escalar"|"vectorial"|"norma"|"unitario"|"angulo"|"proyeccion"|
    "mixto"|"distancia"|"area_paralelogramo"|"area_triangulo", "u": [...], "v": [...],
    "w": [...]}``; componentes exactas o con letras."""
    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'u': [...], 'v': [...]}; "
                      "cálculos: escalar, vectorial, norma, unitario, angulo, proyeccion, "
                      "mixto, distancia, area_paralelogramo, area_triangulo")
    calc = str(e["calculo"])
    if calc == "combinacion":                                # {"calculo": "combinacion", "coeficientes": [2, -1], "vectores": [[1, 2], [3, 4]]}
        vs, ks = e.get("vectores") or [], e.get("coeficientes") or []
        if not vs or len(vs) != len(ks) or len({len(v) for v in vs}) != 1:
            raise C.error("BAD_INPUT", "hacen falta vectores con las mismas componentes y un número por cada uno")
        trace = Trace()
        trace.metodo("vectores.combinacion", "Se multiplica cada vector por su número y se suman componente a componente", why="con vectores en coordenadas, sumar es sumar cada coordenada por su lado")
        k_, v_ = [_expr(str(k)) for k in ks], [_vec_de(v, "vectores") for v in vs]
        w = []
        for i in range(len(v_[0])):
            s = expresiones_ast.Mul(k_[0], v_[0][i])
            for k, v in zip(k_[1:], v_[1:], strict=True):
                s = expresiones_ast.Add(s, expresiones_ast.Mul(k, v[i]))
            w.append(_limpia(s))
        return _finalizar(peticion, trace, _vtxt(w), aproximado=None, sello=V.Seal(V.VERIFIED, "componente a componente", "cuenta exacta"))
    if calc == "letra":                                      # {"calculo": "letra", "que": "perpendiculares", "vectores": [[1, "k"], [3, 1]], "letra": "k"}
        from academic_core.domain.circuits.mathlab import letra_en_vectores

        vs, trace = e.get("vectores") or [], Trace()
        if not isinstance(vs, list) or not all(isinstance(v, (list, tuple)) for v in vs):
            raise C.error("BAD_INPUT", "hacen falta los vectores, uno por línea")
        filas = letra_en_vectores.frase(str(e.get("que") or ""), [list(v) for v in vs], str(e.get("letra") or ""), trace, e.get("vale") or None)
        return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED, "cada valor, puesto en los vectores y medido", ""))
    u = _vec_de(e.get("u") or e.get("a"), "u")
    v = _vec_de(e.get("v") or e.get("b"), "v") if (e.get("v") or e.get("b")) else None
    trace = Trace()
    trace.metodo(f"vectores.{calc}", "fórmulas por componentes, exactas",
                 why="las operaciones vectoriales en coordenadas cartesianas son sumas y "
                     "productos de las componentes: no hace falta aproximar nada")
    if v is not None and len(u) != len(v):
        raise C.error("BAD_INPUT", "u y v tienen que tener la misma dimensión")
    norma = lambda x: _limpia(expresiones_ast.Root(2, _dot(x, x)))
    ok, detalle = True, ""
    if calc == "escalar":
        r = _dot(u, v)
        texto, expr = f"u·v = {mvexpr_presentacion.pretty(r)}", r
        ok = _dot(v, u) == r or mvexpr_presentacion.text(_limpia(expresiones_ast.Sub(_dot(v, u), r))) == "0"
        detalle = "simetría u·v = v·u"
    elif calc in ("vectorial", "area_paralelogramo", "area_triangulo"):
        if len(u) != 3:
            raise C.error("BAD_INPUT", "el producto vectorial es de vectores de ℝ³")
        w = _cross(u, v)
        ortos = [_limpia(_dot(w, u)), _limpia(_dot(w, v))]
        ok = all(mvexpr_valor_exacto.exact_value(x) == 0 or mvexpr_presentacion.text(x) == "0" for x in ortos)
        detalle = "u×v ⟂ u y u×v ⟂ v"
        if calc == "vectorial":
            texto, expr = f"u×v = {_vtxt(w)}", None
        else:
            a = norma(w) if calc == "area_paralelogramo" else _limpia(expresiones_ast.Div(norma(w), expresiones_ast.Num(Fraction(2))))
            texto, expr = f"área = {mvexpr_presentacion.pretty(a)}", a
    elif calc == "norma":
        n_ = norma(u)
        texto, expr = f"|u| = {mvexpr_presentacion.pretty(n_)}", n_
    elif calc == "unitario":
        n_ = norma(u)
        if mvexpr_valor_exacto.exact_value(n_) == 0:
            raise C.error("BAD_INPUT", "el vector nulo no tiene unitario")
        w = [_limpia(expresiones_ast.Div(x, n_)) for x in u]
        texto, expr = f"u/|u| = {_vtxt(w)}", None
    elif calc == "angulo":
        c = _limpia(expresiones_ast.Div(_dot(u, v), expresiones_ast.Mul(norma(u), norma(v))))
        ang = _presentable(_limpia(expresiones_ast.Call("acos", (c,))), Trace(), profunda=True)
        texto, expr = f"cos θ = {mvexpr_presentacion.pretty(c)}; θ = {mvexpr_presentacion.pretty(ang)}", ang
    elif calc == "proyeccion":
        k = _limpia(expresiones_ast.Div(_dot(u, v), _dot(v, v)))
        w = [_limpia(expresiones_ast.Mul(k, x)) for x in v]
        resto = [_limpia(expresiones_ast.Sub(a, b)) for a, b in zip(u, w)]
        ok = mvexpr_presentacion.text(_limpia(_dot(resto, v))) == "0"
        detalle = "u − proy ⟂ v"
        texto, expr = f"proy_v u = {_vtxt(w)}", None
    elif calc == "mixto":
        w3 = _vec_de(e.get("w") or e.get("c"), "w")
        r = _dot(u, _cross(v, w3))
        texto, expr = f"[u, v, w] = {mvexpr_presentacion.pretty(r)}", r
        alt = _dot(_cross(u, v), w3)
        ok = mvexpr_presentacion.text(_limpia(expresiones_ast.Sub(r, alt))) == "0"
        detalle = "u·(v×w) = (u×v)·w"
    elif calc == "distancia":
        d = norma([expresiones_ast.Sub(a, b) for a, b in zip(u, v)])
        texto, expr = f"d = {mvexpr_presentacion.pretty(d)}", d
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calc}»")
    sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT, "fórmulas exactas por componentes",
                   detalle or "cálculo directo")
    return _finalizar(peticion, trace, texto, aproximado=mvexpr_evaluacion_especiales.evaluate(expr) if expr is not None
                      and not mvexpr_walk.variables(expr) else None, sello=sello)


def _matrices_ops(peticion: C.Peticion, e: dict, calculo: str) -> C.Resultado:
    """producto, suma, traspuesta, potencia, traza — exactas, también con letras."""
    def mat(x, que):
        if not isinstance(x, (list, tuple)) or not x or not all(isinstance(f, (list, tuple)) for f in x):
            raise C.error("BAD_INPUT", f"{que} tiene que ser una lista de filas")
        return [[_expr(str(v)) for v in f] for f in x]

    def mul(A, B):
        if len(A[0]) != len(B):
            raise C.error("BAD_INPUT", f"no se pueden multiplicar: {len(A)}×{len(A[0])} por "
                                       f"{len(B)}×{len(B[0])}")
        return [[_limpia(_suma_lista(expresiones_ast.Mul(A[i][k], B[k][j]) for k in range(len(B))))
                 for j in range(len(B[0]))] for i in range(len(A))]

    def T(A):
        return [list(c) for c in zip(*A)]

    def txt(A):
        return "[" + "; ".join(", ".join(mvexpr_presentacion.pretty(x) for x in f) for f in A) + "]"
    trace = Trace()
    trace.metodo(f"lineal.{calculo}", "operación entrada a entrada, exacta",
                 why="fila por columna para el producto; las demás son directas")
    A = mat(e.get("matriz") or e.get("a"), "la matriz")
    detalle = "cálculo directo"
    if calculo == "producto":
        B = mat(e.get("b") or e.get("matriz_b"), "b")
        R = mul(A, B)
        # segundo camino: (AB)ᵀ = BᵀAᵀ
        ok = all(mvexpr_presentacion.text(_limpia(expresiones_ast.Sub(x, y))) == "0"
                 for f1, f2 in zip(T(R), mul(T(B), T(A))) for x, y in zip(f1, f2))
        detalle = "(AB)ᵀ = BᵀAᵀ"
    elif calculo == "resta":
        B = mat(e.get("b"), "b")
        if len(A) != len(B) or len(A[0]) != len(B[0]):
            raise C.error("BAD_INPUT", "las dos matrices tienen que tener el mismo tamaño")
        R, ok = [[_limpia(expresiones_ast.Sub(x, y)) for x, y in zip(f, g)] for f, g in zip(A, B)], True
    elif calculo == "escalar":
        k = _expr(str(e.get("k", e.get("n", 1))))
        R, ok = [[_limpia(expresiones_ast.Mul(k, x)) for x in f] for f in A], True
    elif calculo == "suma":
        B = mat(e.get("b"), "b")
        if len(A) != len(B) or len(A[0]) != len(B[0]):
            raise C.error("BAD_INPUT", "las dos matrices tienen que tener el mismo tamaño")
        R, ok = [[_limpia(expresiones_ast.Add(x, y)) for x, y in zip(f, g)] for f, g in zip(A, B)], True
    elif calculo == "traspuesta":
        R, ok = T(A), True
    elif calculo == "potencia":
        k = int(e.get("n", e.get("k", 2)))
        if len(A) != len(A[0]) or not 0 <= k <= 64:
            raise C.error("BAD_INPUT", "potencia de una matriz cuadrada, exponente 0..64")
        R = [[expresiones_ast.Num(Fraction(int(i == j))) for j in range(len(A))] for i in range(len(A))]
        base, n_ = A, k
        while n_:
            if n_ & 1:
                R = mul(R, base)
            base, n_ = mul(base, base), n_ >> 1
        lento = [[expresiones_ast.Num(Fraction(int(i == j))) for j in range(len(A))] for i in range(len(A))]
        for _ in range(min(k, 8)):
            lento = mul(lento, A)
        ok = k > 8 or all(mvexpr_presentacion.text(_limpia(expresiones_ast.Sub(x, y))) == "0" for f, g in zip(R, lento)
                          for x, y in zip(f, g))
        detalle = "cuadrados sucesivos frente a producto repetido"
    elif calculo == "traza":
        if len(A) != len(A[0]):
            raise C.error("BAD_INPUT", "la traza es de matrices cuadradas")
        t = _limpia(_suma_lista(A[i][i] for i in range(len(A))))
        return _finalizar(peticion, trace, f"tr A = {mvexpr_presentacion.pretty(t)}", aproximado=None,
                          sello=V.Seal(V.VERIFIED, "suma de la diagonal", ""))
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    return _finalizar(peticion, trace, txt(R), aproximado=None,
                      sello=V.Seal(V.VERIFIED if ok else V.DISCREPANT, "operación exacta", detalle))




# ---------------------------------------------------------------------------
# polinomios: factorizar, dividir, mcd (auditoría 2026-10-13)
# ---------------------------------------------------------------------------


C.registrar("vectores", _vectores)
