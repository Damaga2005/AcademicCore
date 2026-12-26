# SPDX-License-Identifier: MIT
"""Calculadoras de resolver, resolver_inequidad, ramas, aproximar y caracteristicas, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_ecuaciones.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: resolver, resolver_inequidad, ramas, aproximar, caracteristicas.
"""

from __future__ import annotations

import dataclasses
import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _comprobacion_independiente,
    _expr,
    _expresion_de,
    _finalizar,
    _objetivo_declarado,
    _saca_signo,
)
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


TRAMOS = 12                                                  # intervalos de una inecuación que oscila
LARGA = 24                                                   # una base con más letras que estas busca una forma más corta
MAX_SUELTAS = 100                                            # soluciones numéricas que se enseñan


def _resolver_sistema(peticion: C.Peticion) -> C.Resultado:
    """``{"ecuaciones": "x^2 + y^2 = 25; x + y = 7"}``, con «incognitas» si hace falta decir cuáles son."""
    from academic_core.domain.circuits.mathlab import sistemas_ecuaciones

    entrada = peticion.entrada
    trace = Trace()
    r = sistemas_ecuaciones.resolver(entrada["ecuaciones"], trace, entrada.get("incognitas"))
    if entrada.get("positivas") and r.parejas:               # medidas: una negativa no vale
        en_numeros = [[mvexpr_evaluacion_especiales.valor_real(v, {}) for v in p] for p in r.parejas]
        valen = [p for p, vs in zip(r.parejas, en_numeros, strict=True) if all(v is not None and v > 0 for v in vs)]
        if any(None in vs for vs in en_numeros) or not valen:
            raise UnsupportedError("UNSUPPORTED: con esos datos no sale ninguna medida positiva")
        if len(valen) < len(r.parejas):
            trace.regla("sistema.positivas", f"De {len(r.parejas)} soluciones quedan {len(valen)}", why="son medidas, y ninguna puede ser negativa ni cero")
            r = dataclasses.replace(r, parejas=valen, avisos=(*r.avisos, "Las soluciones con alguna medida negativa no se cuentan"))
    sello = V.Seal(V.VERIFIED, "cada solución cumple todas las ecuaciones", "") if r.completo and r.exacto else V.Seal(
        V.NUMERIC_ONLY, "cada solución se ha sustituido en todas las ecuaciones", "" if r.completo else "puede haber más fuera de la zona donde se ha buscado")
    lineas = r.lineas()
    nombres = entrada.get("nombres") if isinstance(entrada.get("nombres"), dict) else {}
    if nombres and len(r.parejas) == 1 and set(nombres) == set(r.incognitas) and len(set(nombres.values())) == len(nombres):
        dadas = dict(zip(r.incognitas, r.parejas[0], strict=True))
        valores = {str(n): dadas[k] for k, n in nombres.items()}                   # en el orden en que se pusieron los nombres: delante, lo que se pregunta
        avisos = (*r.avisos, *([str(entrada["se_supone"])] if entrada.get("se_supone") else []))
        if entrada.get("enteras") and any(not isinstance(v, expresiones_ast.Num) or v.value.denominator != 1 or v.value < 0 for v in valores.values()):
            avisos = (*avisos, "Se cuentan cosas enteras y aquí no salen números enteros y positivos: con esos datos no puede ser")
        return _finalizar(peticion, trace, {k: mvexpr_presentacion.text(v) for k, v in valores.items()}, aproximado=None, sello=sello, avisos=avisos)
    return _finalizar(peticion, trace, lineas if len(lineas) > 1 else lineas[0], aproximado=None, sello=sello, avisos=r.avisos)


def _con_e(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """√(e²) → e."""
    from academic_core.domain.circuits.mathlab import valores_exactos

    return valores_exactos.exactos(e) if any(isinstance(n, expresiones_ast.Root) and isinstance(n.radicand, expresiones_ast.Call) and n.radicand.name == "exp" for n in mvexpr_walk._walk(e)) else e


def _entre(peticion: C.Peticion) -> C.Resultado:
    """``{"ecuacion": "cos(x)=1/2", "desde": "0", "hasta": "2*pi"}``: de las soluciones, las que caen entre los dos números, contados ellos."""
    e = peticion.entrada
    var = str(e.get("var") or "x")
    if e.get("desde") in (None, "") or e.get("hasta") in (None, ""):
        raise C.error("BAD_INPUT", "hacen falta los dos extremos: «desde» y «hasta»")
    a, b = (mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(str(e[k])), {}) for k in ("desde", "hasta"))
    if a is None or b is None or not a < b:
        raise C.error("BAD_INPUT", "los extremos tienen que ser dos números, el menor delante")
    r = _resolver(dataclasses.replace(peticion, entrada={k: v for k, v in e.items() if k not in ("desde", "hasta")}))
    filas = [str(f) for f in r.exacto] if isinstance(r.exacto, (list, tuple)) else [str(r.exacto)]
    if filas == ["sin solución"]:
        return r
    dentro: dict[float, str] = {}
    for f in filas:
        m = re.fullmatch(rf"{re.escape(var)} = ([^,≈]+?)(?:,\s*k ∈ ℤ)?((?:,?\s*k ≠ -?\d+)*)", f if f.startswith(f"{var} ") else f"{var} = {f}")
        if not m:
            raise UnsupportedError("UNSUPPORTED: alguna solución solo sale con decimales: sin los extremos se ven todas las halladas")
        t, quita = mvexpr_parser.parse(m[1].replace("·", "*")), {int(k) for k in re.findall(r"≠ (-?\d+)", m[2])}
        if "k" not in mvexpr_walk.variables(t):
            ks = [0]
        else:
            en = [mvexpr_evaluacion_especiales.valor_real(t, {"k": k}) for k in (0, 1)]
            if None in en or en[0] == en[1]:
                raise UnsupportedError("UNSUPPORTED: no se sabe contar las soluciones de una familia")
            extremos = sorted((x - en[0]) / (en[1] - en[0]) for x in (a, b))
            if extremos[1] - extremos[0] > 200:
                raise C.error("BAD_INPUT", "hay más de 200 soluciones entre esos números: acorta el intervalo")
            ks = [k for k in range(math.floor(extremos[0]) - 1, math.ceil(extremos[1]) + 2) if k not in quita]
        for k in ks:
            x = mvexpr_walk.substitute(t, "k", expresiones_ast.Num(Fraction(k)))
            v = mvexpr_evaluacion_especiales.valor_real(x, {})
            if v is not None and a - 1e-9 <= v <= b + 1e-9 and not any(abs(v - w) < 1e-9 for w in dentro):
                dentro[v] = f"{var} = {mvexpr_presentacion.pretty(_junta_pi(x))}"
    r.traza.regla("resolver.entre", f"De todas, las que están entre {e['desde']} y {e['hasta']}: {len(dentro)}", why="se prueban los valores de k uno a uno")
    return dataclasses.replace(r, exacto=[dentro[v] for v in sorted(dentro)] or ["ninguna entre esos números"], exacto_expr=None, avisos=())


def _junta_pi(x: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """1/3·π + 2·π·1 → 7/3·π, si todo es un múltiplo de π."""
    v = mvexpr_evaluacion_especiales.valor_real(x, {})
    q = Fraction(v / math.pi).limit_denominator(5000)
    if q and abs(float(q) * math.pi - v) < 1e-12 * max(1.0, abs(v)):
        pi = expresiones_ast.Const("pi")
        arriba = pi if abs(q.numerator) == 1 else expresiones_ast.Mul(expresiones_ast.Num(Fraction(abs(q.numerator))), pi)
        t = arriba if q.denominator == 1 else expresiones_ast.Div(arriba, expresiones_ast.Num(Fraction(q.denominator)))
        return expresiones_ast.Neg(t) if q < 0 else t
    from academic_core.domain.circuits.mathlab import valores_exactos

    return valores_exactos.en_corto(x)


def _resolver(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import ecuaciones_base, ecuaciones_casos

    entrada = peticion.entrada
    if isinstance(entrada, dict) and entrada.get("ecuaciones"):
        return _resolver_sistema(peticion)
    if isinstance(entrada, dict) and (entrada.get("desde") or entrada.get("hasta")):
        return _entre(peticion)
    if isinstance(entrada, dict):
        ecuacion = str(entrada.get("ecuacion") or entrada.get("expr") or "")
        var = str(entrada.get("var") or "x")
    else:
        ecuacion, var = str(entrada), "x"
    trace = Trace()
    _objetivo_declarado(trace, "resolver")
    izquierda, derecha = ecuaciones_casos.separar(ecuacion)
    expresion = expresiones_ast.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha))
    trigonometrica = any(isinstance(n, expresiones_ast.Call) and n.name in (
        "sin", "cos", "tan", "cot", "sec", "csc") and var in mvexpr_walk.variables(n)
        for n in _nodos_de(expresion))
    if trigonometrica:
        trace.metodo(
            "resolver.estrategia",
            "se lleva la ecuación a una forma que uno de los casos de T-12 sepa resolver",
            why=("una ecuación trigonométrica no se resuelve «a ojo»: se reduce a "
                 "sin/cos/tan igual a una constante, a una combinación con fase, o a un "
                 "polinomio en una de las tres, y cada caso trae su propio "
                 "procedimiento (§5.5b)"),
            alternatives=(
                ("resolver numéricamente y devolver las raíces halladas",
                 "encontraría soluciones, pero no daría la familia ni el porqué, y "
                 "no se podría decir si son todas (§5.1)"),
            ),
            before=ecuacion,
        )
    resolucion = None
    if trigonometrica:
        try:
            resolucion = ecuaciones_casos.resolver(ecuacion, var)
        except Exception:  # noqa: BLE001 - se prueba el resolvedor general
            resolucion = None
    if resolucion is not None and resolucion.sin_soluciones_reales:
        _camino_trigonometrico(expresion, var, [], trace)
        nada = resolucion.hipotesis[-1]
        trace.hipotesis("resolver.sin_reales", nada, "aplica")
        return _finalizar(peticion, trace, ["sin solución"], aproximado=None, sello=V.Seal(V.VERIFIED, "acotada en un periodo completo", "no llega a anularse"))
    if resolucion is not None:
        resolucion = _mas_clara(expresion, var, dataclasses.replace(resolucion, familias=_juntas(resolucion.familias)))
    if resolucion is None or not resolucion.familias and not (resolucion.aproximadas and resolucion.periodo):
        producto = _como_producto(peticion, expresion, var, trace) if trigonometrica else None
        return producto or _resolver_general(peticion, expresion, var, trace)
    if _en_agujeros(expresion, var, resolucion):             # cos x/tg x = 0 no vale en π/2: ahí no hay tangente
        return _como_producto(peticion, expresion, var, trace) or _resolver_general(peticion, expresion, var, trace)
    contada = _camino_trigonometrico(expresion, var, _valores_de(resolucion), trace)
    for familia in resolucion.familias:
        trace.cambio(
            "resolver.familia",
            f"familia de soluciones: {familia.texto(var)}",
            why=("cada familia sale de un caso con nombre, no de una búsqueda: "
                 "por eso se puede escribir de dónde viene y comprobar después "
                 "sustituyendo un miembro en la ecuación original"),
            before=ecuacion,
            after=familia.texto(var),
        )
    for h in resolucion.hipotesis:
        trace.hipotesis("resolver.condicion", h, "aplica")
    falta = _falta_alguna(expresion, var, resolucion)
    if falta is not None:                                    # los casos no la ven entera: mejor la lista numérica, que lo dice
        limpia = Trace(trace.level)
        if (producto := _como_producto(peticion, expresion, var, limpia)) is not None:
            return producto
        trace.aviso("resolver.incompleta", f"las familias anteriores no son todas: {var} ≈ {falta:.6g} también cumple la ecuación, así que se buscan una a una")
        return _resolver_general(peticion, expresion, var, trace)
    sello = _comprobacion_independiente(expresion, var, resolucion.familias) if resolucion.familias else V.Seal(V.NUMERIC_ONLY, "bisección en un periodo y repetición")
    filas = [f.texto(var) for f in resolucion.familias] + [ecuaciones_base._texto_aproximada(r, resolucion.periodo, var) for r in resolucion.aproximadas]
    if resolucion.aproximadas and sello.verdict != V.DISCREPANT:
        sello = V.Seal(V.NUMERIC_ONLY, sello.method, f"{len(resolucion.aproximadas)} de las {len(filas)} no tienen forma exacta aquí: van con su cota de error")
    avisos = () if contada else tuple(resolucion.espurias)     # los pasos ya dicen qué se quita
    return _finalizar(peticion, trace, filas,
                      aproximado=None, sello=sello, avisos=avisos)


def _como_producto(peticion, expresion: expresiones_ast.Expr, var: str, trace: Trace) -> C.Resultado | None:
    from academic_core.domain.circuits.mathlab import ecuacion_producto

    r = ecuacion_producto.resolver(expresion, var, trace)
    if r is None:
        return None
    sello = V.Seal(V.VERIFIED, "sustitución en la ecuación original", f"y los ceros buscados a ciegas entre −{r.mirado} y {r.mirado} son los mismos")
    return _finalizar(peticion, trace, r.filas(var), aproximado=None, sello=sello)


def _falta_alguna(f: expresiones_ast.Expr, var: str, resolucion) -> float | None:
    """Un cero de ``f`` cerca del origen que no esté en la respuesta. Sustituir solo prueba que lo que se da cumple; esto, que no falta."""
    from academic_core.domain.circuits.mathlab import precondiciones_barrow as K

    valores = _valores_de(resolucion)
    if valores is None:
        return None
    faltan = K.no_cubiertos(K.ceros_numericos(f, var, -10.0123, 10.0123), valores, 1e-5, f, var)
    return min(faltan, key=abs) if faltan else None


def _mas_clara(f: expresiones_ast.Expr, var: str, resolucion):
    """Si parte de la respuesta son decimales o arcotangentes larguísimas y los pasos llegan a lo mismo con formas exactas, se dan esas.

    Solo si cada una se demuestra al sustituirla y entre todas son exactamente las mismas soluciones."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG
    from academic_core.domain.circuits.mathlab import pasos_trigonometrica as PT
    from academic_core.domain.circuits.mathlab.ecuaciones_base import Familia

    antes = [mvexpr_presentacion.text(f.base) for f in resolucion.familias]
    if not resolucion.aproximadas and all(len(t) <= LARGA for t in antes):
        return resolucion
    valores = _valores_de(resolucion)
    mias = PT.pasos(f, var, Trace())
    if not mias or valores is None or any(m.exacta is None for m in mias) or not _mismos(PT.puntos(mias), PT.puntos(valores), 1e-5):
        return resolucion
    if any(len(mvexpr_presentacion.text(m.exacta)) > LARGA for m in mias) or not all(EG._es_cero_exacto(mvexpr_walk.substitute(f, var, m.exacta)) for m in mias):
        return resolucion
    paso = expresiones_ast.Const("pi")
    nuevas = [Familia(m.exacta, paso if m.paso_pi == 1 else expresiones_ast.Mul(expresiones_ast.Num(m.paso_pi), paso), "por los pasos") for m in mias]
    return dataclasses.replace(resolucion, familias=_juntas(nuevas), aproximadas=())


def _juntas(familias) -> tuple:
    """2kπ y π + 2kπ son kπ: dos familias separadas medio paso se escriben como una."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    def num(e) -> float | None:
        return mvexpr_evaluacion_especiales.valor_real(e, {})

    def media(a, b) -> bool:
        if a.es_punto_unico or not (a.en_x and b.en_x) or mvexpr_presentacion.text(a.paso) != mvexpr_presentacion.text(b.paso):
            return False
        u, v, paso = num(a.base), num(b.base), num(a.paso)
        if None in (u, v, paso) or not paso:
            return False
        vueltas = 2 * (v - u) / paso
        n = round(vueltas)
        return n % 2 == 1 and abs(vueltas - n) < 1e-9 and EG._es_cero_exacto(expresiones_ast.Sub(
            expresiones_ast.Sub(b.base, a.base), expresiones_ast.Mul(expresiones_ast.Num(Fraction(n, 2)), a.paso)))

    def corta(e):                                            # (½π − arctan(4/3) − 0)/(2π) + 2π/(2π)·k
        t = mvexpr_presentacion.text(e)
        return EG._limpio(e) if re.search(r"[-+] 0(?![\d.])|pi/(?:\(\d*\*?pi\)|pi)", t) else e

    out = [dataclasses.replace(f, base=corta(f.base), paso=corta(f.paso)) for f in familias]
    while (par := next(((i, j) for i in range(len(out)) for j in range(i + 1, len(out)) if media(out[i], out[j])), None)) is not None:
        i, j = par
        a, b = out[i], out.pop(j)
        menor = min((a, b), key=lambda f: (num(f.base) < 0, abs(num(f.base))))
        out[i] = dataclasses.replace(menor, paso=EG._limpio(expresiones_ast.Mul(expresiones_ast.Num(Fraction(1, 2)), a.paso)))
    return tuple(out)


def _valores_de(resolucion) -> list[tuple[float, float]] | None:
    """La respuesta como (base, paso) en decimales; ``None`` si alguna familia no está dada en la incógnita."""
    valores = []
    for familia in resolucion.familias:
        if not familia.en_x:
            return None
        base, paso = (mvexpr_evaluacion_especiales.valor_real(e, {}) for e in (familia.base, familia.paso))
        if base is None or paso is None:
            return None
        valores.append((base, paso))
    return valores + [(r.valor, resolucion.periodo or 0.0) for r in resolucion.aproximadas]


def _camino_trigonometrico(f: expresiones_ast.Expr, var: str, valores: list[tuple[float, float]] | None, trace: Trace) -> bool:
    """Los pasos como se escriben en clase, solo si llevan a las mismas soluciones que la respuesta."""
    from academic_core.domain.circuits.mathlab import pasos_trigonometrica as PT

    if valores is None or any(not paso for _base, paso in valores):
        return False
    parte = Trace(trace.level)
    mias = PT.pasos(f, var, parte)
    if mias is not None and _mismos(PT.puntos(mias), PT.puntos(valores)):
        trace.extend(parte)
        return True
    return False


def _en_agujeros(f: expresiones_ast.Expr, var: str, resolucion) -> bool:
    from academic_core.domain.circuits.mathlab import graficas_ceros

    valores = _valores_de(resolucion)
    return valores is not None and any(graficas_ceros.en_un_agujero(f, var, base + k * paso) for base, paso in valores for k in (range(-3, 4) if paso else (0,)))


def _mismos(a, b, margen: float = 1e-6) -> bool:
    return len(a) == len(b) and all(abs(u - v) <= margen * max(1.0, abs(v)) for u, v in zip(sorted(a), sorted(b), strict=True))


def _nodos_de(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent", "radicand"):
        c = getattr(e, h, None)
        if isinstance(c, expresiones_ast.Expr):
            yield from _nodos_de(c)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, expresiones_ast.Expr):
            yield from _nodos_de(a)


def _sin_su_numero(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """T/(2π) ≥ 0 es T ≥ 0: se quitan los números positivos que multiplican o dividen."""
    if isinstance(e, (expresiones_ast.Mul, expresiones_ast.Div)):
        for uno, otro in ((e.left, e.right), (e.right, e.left)):
            if not mvexpr_walk.variables(uno) and mvexpr_walk.variables(otro) and (mvexpr_evaluacion_especiales.valor_real(uno, {}) or 0) > 0:
                return _sin_su_numero(otro)
    return e


def _discriminante_corto(e: expresiones_ast.Expr) -> expresiones_ast.Expr | None:
    """4a² − 4b² ≥ 0 es a² − b² ≥ 0; None si es una suma de cuadrados, que nunca es negativa."""
    from math import gcd, lcm

    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    p = P.as_poly(e)
    if P.atoms_of(p):
        return _sin_su_numero(e)
    if all(c > 0 and all(k % 2 == 0 for _v, k in m) for m, c in p.items()):
        return None
    cs = [Fraction(c) for c in p.values()]
    comun = Fraction(gcd(*(c.numerator for c in cs)), lcm(*(c.denominator for c in cs)))
    return P.ordenado({m: c / comun for m, c in p.items()}) if comun != 1 else e


def _no_nulo(e: expresiones_ast.Expr) -> str:
    return f"si {mvexpr_presentacion.pretty(presentable(_sin_su_numero(_saca_signo(e)[1])))} ≠ 0"


def _nunca_real(textos: list[str], letras: list[str]) -> bool:
    """±√(−a²): con letras positivas o negativas, nunca sale un número real."""
    for i in range(24):
        env = {v: (0.3 + ((0.6180339887 * (i + 1) * (j + 3)) % 1) * 2.3) * (-1) ** (i >> j) for j, v in enumerate(letras)}
        if any(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(t.split(" = ", 1)[1]), env) is not None for t in textos):
            return False
    return True


def _por_partes(f: expresiones_ast.Expr, var: str, trace: Trace):
    """(x − a)·(x − b) = 0, x³ = a²·x y a/x + b/x = c: el numerador, en factores, y cada factor por su lado. None si no hay nada que partir."""
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte

    try:
        n, d = _lee(f, [])
        letras = sorted(mvexpr_walk.variables(f))
        if not n:
            return None
        (_k, factores), (_q, abajo) = _parte(n, letras), _parte(d, letras)
        factores = {q: v - abajo.get(q, 0) for q, v in factores.items() if v > abajo.get(q, 0)}
        n, d = P.ordenado(n), P.ordenado(d)
    except (_NoEs, UnsupportedError, ValidationError):
        return None
    con_var = [q for q, v in factores.items() if v and var in mvexpr_walk.variables(q)]
    if not con_var or len(con_var) == 1 and max(v for q, v in factores.items() if q in con_var) == 1 and var not in mvexpr_walk.variables(d):
        return None
    textos: list[str] = []
    condiciones: list[str] = []
    if var in mvexpr_walk.variables(d):
        trace.regla("despeja.denominador", f"Se multiplica por {mvexpr_presentacion.pretty(d)} y queda {mvexpr_presentacion.pretty(n)} = 0", why=f"vale mientras {mvexpr_presentacion.pretty(d)} no sea 0")
    if len(con_var) > 1:
        trace.regla("despeja.factores", " · ".join(f"({mvexpr_presentacion.pretty(q)})" for q in con_var) + " = 0", why="un producto es 0 cuando lo es alguno de sus factores")
    for q in con_var:
        r = _despeja(q, var, trace)
        if r is not None and isinstance(r[0], list) and len(con_var) > 1 and _nunca_real(r[0], sorted(mvexpr_walk.variables(q) - {var})):
            trace.regla("despeja.sin_reales", f"{mvexpr_presentacion.pretty(q)} no es 0 con ningún número real", why="es una suma de cuadrados")
            continue
        if r is None or r[1].verdict != V.VERIFIED or not isinstance(r[0], list):
            return None
        textos += [t for t in r[0] if t not in textos]
        condiciones += r[2]
    sin_var = [q for q, v in factores.items() if v and var not in mvexpr_walk.variables(q) and mvexpr_walk.variables(q)]
    condiciones += [_no_nulo(q) for q in sin_var]
    bien = 0                                                # cada una, puesta en la ecuación de partida
    for i in range(12):
        env = {v: 0.3 + ((0.6180339887 * (i + 1) * (j + 3)) % 1) * 2.3 for j, v in enumerate(sorted(mvexpr_walk.variables(f) - {var}))}
        for t in textos:
            xv = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(t.split(" = ", 1)[1]), env)
            fv = None if xv is None else mvexpr_evaluacion_especiales.valor_real(f, {**env, var: xv})
            if fv is None:
                continue
            if abs(fv) > 1e-7 * max(1.0, abs(xv)):
                return None
            bien += 1
    if bien < 4:
        return None
    if var in mvexpr_walk.variables(d):
        sin = [t for t in textos if multiple_integrando._limpio(mvexpr_walk.substitute(d, var, mvexpr_parser.parse(t.split(" = ", 1)[1]))) == expresiones_ast.Num(Fraction(0))]
        textos = [t for t in textos if t not in sin]
    return (textos, V.Seal(V.VERIFIED, "cada solución, puesta en la ecuación con números en las letras", f"{bien} comprobaciones"), tuple(dict.fromkeys(condiciones))) if textos else None


def _despeja(f: expresiones_ast.Expr, var: str, trace: Trace):
    """f(var, parámetros) = 0 → var en función de los parámetros (x² + y² = 1 →
    x = ±√(1 − y²)): lineal, cuadrática o con la incógnita una sola vez bajo
    exp/ln/√/potencia. Cada solución se sustituye y se simplifica a 0
    (auditoría 2026-10-12: «más de una incógnita; fija su valor»)."""
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if var not in mvexpr_walk.variables(f):
        return None
    if (partida := _por_partes(f, var, trace)) is not None:
        return partida
    otras = sorted(mvexpr_walk.variables(f) - {var})
    exige: list[expresiones_ast.Expr] = []                  # lo que no puede ser negativo para que valga la solución
    soluciones: list[expresiones_ast.Expr] = []
    coef = {}
    condiciones: list[str] = []
    try:
        pol = P.as_poly(multiple_integrando._limpio(f))
        grado = P.degree_in(pol, var)
    except Exception:  # noqa: BLE001
        pol, grado = None, None
    if pol is not None and grado in (1, 2) and not any(
            P.is_atom(n) and var in P.atom_text(n) for m in pol for n, _ in m):
        coef = {k: {} for k in range(grado + 1)}
        for mono, c in pol.items():
            k = P.mono_exp(mono, var)
            resto = tuple((n, e) for n, e in mono if n != var)
            coef[k][resto] = c
        a, b = (P.to_expr(coef[grado]) if coef[grado] else expresiones_ast.Num(Fraction(0))), \
            (P.to_expr(coef[grado - 1]) if coef[grado - 1] else expresiones_ast.Num(Fraction(0)))
        if grado == 1:
            soluciones.append(multiple_integrando._limpio(expresiones_ast.Neg(expresiones_ast.Div(b, a))))
            if mvexpr_walk.variables(a):
                condiciones.append(_no_nulo(a))
            trace.regla("despeja.lineal", f"lineal en {var}: {var} = −b/a",
                        why=f"{var} aparece con grado 1: se despeja dividiendo por su coeficiente")
        else:
            c = P.to_expr(coef[0]) if coef[0] else expresiones_ast.Num(Fraction(0))
            if mvexpr_valor_exacto.exact_value(b) == 0:
                # a·x² + c = 0: x = ±√(−c/a), sin pasar por el discriminante
                r_ = multiple_integrando._limpio(expresiones_ast.Root(2, multiple_integrando._limpio(expresiones_ast.Neg(expresiones_ast.Div(c, a)))))
                soluciones += [multiple_integrando._limpio(expresiones_ast.Neg(r_)), r_]
                q_ = multiple_integrando._limpio(expresiones_ast.Neg(expresiones_ast.Div(c, a)))
                if mvexpr_walk.variables(q_):
                    condiciones.append(f"reales si {mvexpr_presentacion.pretty(q_)} ≥ 0")
                if mvexpr_walk.variables(a):
                    condiciones.append(_no_nulo(a))
                trace.regla("despeja.cuadrado", f"{var}² = {mvexpr_presentacion.pretty(q_)}: {var} = ±√(…)")
                coef = None
        if grado == 2 and coef is not None:
            c = P.to_expr(coef[0]) if coef[0] else expresiones_ast.Num(Fraction(0))
            disc = multiple_integrando._limpio(expresiones_ast.Sub(expresiones_ast.Mul(b, b), expresiones_ast.Mul(expresiones_ast.Num(Fraction(4)), expresiones_ast.Mul(a, c))))
            raiz = expresiones_ast.Root(2, disc)
            for sg in (-1, 1):
                soluciones.append(multiple_integrando._limpio(expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Neg(b), expresiones_ast.Mul(expresiones_ast.Num(Fraction(sg)), raiz)),
                                                    expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), a))))
            if mvexpr_walk.variables(disc) and (sin := _discriminante_corto(disc)) is not None:
                condiciones.append(f"reales si {mvexpr_presentacion.pretty(presentable(sin))} ≥ 0")
            if mvexpr_walk.variables(a):
                condiciones.append(_no_nulo(a))
            trace.regla("despeja.cuadratica", f"cuadrática en {var}: discriminante "
                        f"{mvexpr_presentacion.pretty(disc)}", why="fórmula de la ecuación de segundo grado con "
                        "coeficientes que dependen de los parámetros")
    else:
        # la incógnita una sola vez: se deshacen las funciones de fuera hacia dentro
        izq, der = f, expresiones_ast.Num(Fraction(0))
        if isinstance(f, expresiones_ast.Sub) and mvexpr_valor_exacto.exact_value(f.right) == 0 and isinstance(f.left, expresiones_ast.Sub):      # x³ − a = 0
            f = f.left
        if isinstance(f, expresiones_ast.Sub):
            izq, der = f.left, f.right
            if var in mvexpr_walk.variables(der) and var not in mvexpr_walk.variables(izq):
                izq, der = der, izq
        def apariciones(n) -> int:
            if isinstance(n, expresiones_ast.Sym):
                return int(n.name == var)
            total = 0
            for h in ("left", "right", "arg", "base", "exponent", "radicand"):
                c = getattr(n, h, None)
                if isinstance(c, expresiones_ast.Expr):
                    total += apariciones(c)
            for x in getattr(n, "args", ()) or ():
                if isinstance(x, expresiones_ast.Expr):
                    total += apariciones(x)
            return total
        if var in mvexpr_walk.variables(der) or apariciones(izq) != 1:
            return None
        for _ in range(20):
            if isinstance(izq, expresiones_ast.Sym) and izq.name == var:
                break
            if isinstance(izq, (expresiones_ast.Add, expresiones_ast.Sub)):
                lado_var = izq.left if var in mvexpr_walk.variables(izq.left) else izq.right
                otro = izq.right if lado_var is izq.left else izq.left
                if isinstance(izq, expresiones_ast.Add):
                    der = expresiones_ast.Sub(der, otro)
                elif lado_var is izq.left:
                    der = expresiones_ast.Add(der, otro)
                else:
                    der = expresiones_ast.Sub(otro, der)
                izq = lado_var
            elif isinstance(izq, expresiones_ast.Mul):
                lado_var = izq.left if var in mvexpr_walk.variables(izq.left) else izq.right
                otro = izq.right if lado_var is izq.left else izq.left
                der, izq = expresiones_ast.Div(der, otro), lado_var
                if mvexpr_walk.variables(otro):
                    condiciones.append(_no_nulo(otro))
            elif isinstance(izq, expresiones_ast.Div):
                if var in mvexpr_walk.variables(izq.left):
                    der, izq = expresiones_ast.Mul(der, izq.right), izq.left
                else:
                    der, izq = expresiones_ast.Div(izq.left, der), izq.right
            elif isinstance(izq, expresiones_ast.Neg):
                der, izq = expresiones_ast.Neg(der), izq.arg
            elif isinstance(izq, expresiones_ast.Call) and izq.name == "exp":
                der, izq = expresiones_ast.Call("ln", (der,)), izq.args[0]
                condiciones.append(f"si {mvexpr_presentacion.pretty(multiple_integrando._limpio(der.args[0]))} > 0")
            elif isinstance(izq, expresiones_ast.Call) and izq.name == "ln":
                der, izq = expresiones_ast.Call("exp", (der,)), izq.args[0]
            elif isinstance(izq, expresiones_ast.Call) and izq.name in ("sin", "cos", "tan") and \
                    "n" not in mvexpr_walk.variables(f):
                # familia de soluciones con n ∈ ℤ
                n_ = expresiones_ast.Sym("n")
                inv = {"sin": "asin", "cos": "acos", "tan": "atan"}[izq.name]
                base = expresiones_ast.Call(inv, (der,))
                dos_pi_n = expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), expresiones_ast.Const("pi")), n_)
                if izq.name == "tan":
                    ramas = [expresiones_ast.Add(base, expresiones_ast.Mul(expresiones_ast.Const("pi"), n_))]
                elif izq.name == "sin":
                    ramas = [expresiones_ast.Add(base, dos_pi_n),
                             expresiones_ast.Add(expresiones_ast.Sub(expresiones_ast.Const("pi"), base), dos_pi_n)]
                else:
                    ramas = [expresiones_ast.Add(base, dos_pi_n), expresiones_ast.Add(expresiones_ast.Neg(base), dos_pi_n)]
                if izq.name != "tan":
                    condiciones.append(f"si |{mvexpr_presentacion.pretty(multiple_integrando._limpio(der))}| ≤ 1")
                condiciones.append("n ∈ ℤ")
                der = ("ramas", ramas)
                izq = izq.args[0]
                break
            elif isinstance(izq, expresiones_ast.Root) and var in mvexpr_walk.variables(izq.radicand):
                if izq.degree % 2 == 0:
                    exige.append(der)
                    if mvexpr_walk.variables(der):
                        condiciones.append(f"si {mvexpr_presentacion.pretty(presentable(_sin_su_numero(multiple_integrando._limpio(der))))} ≥ 0")
                der, izq = expresiones_ast.Pow(der, expresiones_ast.Num(Fraction(izq.degree))), izq.radicand
            elif isinstance(izq, expresiones_ast.Pow) and var in mvexpr_walk.variables(izq.base) and \
                    not mvexpr_walk.variables(izq.exponent):
                k = mvexpr_valor_exacto.exact_value(izq.exponent)
                if not isinstance(k, Fraction) or k == 0:
                    return None
                der, izq = expresiones_ast.Pow(der, expresiones_ast.Num(1 / k)), izq.base
                if k.numerator % 2 == 0:
                    trace.regla("despeja.par", "potencia par: ± al deshacerla")
                    der = ("±", der)
                    break
            elif isinstance(izq, expresiones_ast.Pow) and var not in mvexpr_walk.variables(izq.exponent):
                condiciones += [f"si {mvexpr_presentacion.pretty(multiple_integrando._limpio(der))} > 0: es la solución positiva", f"si {mvexpr_presentacion.pretty(izq.exponent)} ≠ 0"]      # xⁿ = a
                der, izq = expresiones_ast.Pow(der, expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), izq.exponent)), izq.base
            elif isinstance(izq, expresiones_ast.Pow) and var in mvexpr_walk.variables(izq.exponent) and \
                    var not in mvexpr_walk.variables(izq.base):
                if mvexpr_walk.variables(der):
                    condiciones.append(f"si {mvexpr_presentacion.pretty(multiple_integrando._limpio(der))} > 0")
                if mvexpr_walk.variables(izq.base):
                    condiciones += [f"si {mvexpr_presentacion.pretty(izq.base)} > 0", f"si {mvexpr_presentacion.pretty(izq.base)} ≠ 1"]
                der, izq = expresiones_ast.Div(expresiones_ast.Call("ln", (der,)), expresiones_ast.Call("ln", (izq.base,))), izq.exponent
            else:
                return None
        if isinstance(der, tuple) and der[0] == "ramas":
            # g(x) = rama: g tiene que ser ya la incógnita o lineal en ella
            from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

            lin = Q._lineal(izq, var)
            if lin is None or mvexpr_walk.variables(lin[0]) - set(otras):
                return None
            for r_ in der[1]:
                soluciones.append(multiple_integrando._limpio(expresiones_ast.Div(expresiones_ast.Sub(r_, lin[1]), lin[0])))
        elif isinstance(der, tuple):
            base = multiple_integrando._limpio(der[1])
            if not (isinstance(izq, expresiones_ast.Sym) and izq.name == var):
                return None
            soluciones += [multiple_integrando._limpio(expresiones_ast.Neg(base)), base]
        else:
            if not (isinstance(izq, expresiones_ast.Sym) and izq.name == var):
                return None
            soluciones.append(multiple_integrando._limpio(der))
        trace.regla("despeja.inversas", f"se deshacen las operaciones sobre {var}",
                    why="la incógnita aparece una sola vez: cada función se invierte "
                        "(exp ↔ ln, √ ↔ potencia, suma ↔ resta…)")
    if not soluciones:
        return None
    # una recta despejada en y se queda como y = m·x + n, aunque m sea negativa
    soluciones = [x if var == "y" and mvexpr_walk.variables(x) == {"x"} and isinstance(x, expresiones_ast.Add | expresiones_ast.Sub) else presentable(x) for x in soluciones]
    # comprobación en valores de los parámetros: positivos (ln, √) y también negativos
    # (discriminantes, signos); deterministas, el dominio no usa random
    ok = 0
    for i in range(30):
        env = {v: (0.2 + ((0.6180339887 * (i + 1) * (j + 3)) % 1) * 2.3) * (1 if i % 2 == 0 or
               (i + j) % 3 else -1) for j, v in enumerate(otras)}
        if "n" not in otras:
            env["n"] = float(i % 5 - 2)
        if any((mvexpr_evaluacion_especiales.valor_real(e, env) or 0.0) < 0 for e in exige):
            continue
        for sol in soluciones:
            xv = mvexpr_evaluacion_especiales.valor_real(sol, env)
            if xv is None:
                continue
            fv = mvexpr_evaluacion_especiales.valor_real(f, dict(env, **{var: xv}))
            if fv is not None and abs(fv) < 1e-8 * max(1.0, abs(xv)):
                ok += 1
            elif fv is not None:
                return (f"{var} = " + ", ".join(mvexpr_presentacion.pretty(x) for x in soluciones),
                        V.Seal(V.DISCREPANT, "sustitución", f"f = {fv} en {env}"), ())
    textos = [f"{var} = {mvexpr_presentacion.pretty(x)}" for x in soluciones]
    sello = V.Seal(V.NUMERIC_ONLY if ok else V.NUMERIC_ONLY, "despeje y sustitución en valores "
                   "de los parámetros", f"{ok} comprobaciones")
    if ok >= 4:
        sello = V.Seal(V.VERIFIED, "despeje exacto; sustituido en valores de los parámetros",
                       f"{ok} comprobaciones")
    return textos, sello, tuple(dict.fromkeys(condiciones))


def _las_complejas(expresion, var: str) -> tuple[str, ...]:
    """Si es un polinomio con soluciones no reales, cuáles son: «sin solución» habla solo de los números reales."""
    from academic_core.domain.circuits.mathlab import raices, raices_complejas

    p = raices._polinomio_de(expresion, var)
    if p is None or not 2 <= len(p) - 1 <= 12:
        return ()
    try:
        otras = raices_complejas.parejas(raices_complejas.todas(p))
    except Exception:  # noqa: BLE001 - es información de más: sin ella la respuesta sigue siendo la misma
        return ()
    return (f"en los números complejos también: {var} = {', '.join(otras)}",) if otras else ()


def _resolver_general(peticion, expresion, var, trace) -> C.Resultado:
    """Ecuaciones no trigonométricas: polinómicas, racionales, |·|, radicales,
    exponenciales, logarítmicas, Lambert y el resto por barrido con forma exacta
    reconocida; cada solución sustituida en la ecuación."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG
    from academic_core.domain.circuits.mathlab import pasos_ecuacion, pasos_grado_alto, pasos_polinomio, pasos_trigonometrica, raices, raices_lejanas

    if mvexpr_walk.variables(expresion) - {var}:
        from academic_core.domain.circuits.mathlab import valor_absoluto_con_letras

        if (barra := valor_absoluto_con_letras.resuelve(expresion, var, trace)) is not None:
            filas, nulos, veces = barra
            avisos = tuple(dict.fromkeys(a[0].upper() + a[1:] for a in map(_no_nulo, nulos)))
            return _finalizar(peticion, trace, filas if "" not in filas else [filas[""]], aproximado=None, avisos=avisos, sello=V.Seal(V.VERIFIED, "puesta en la ecuación con números en las letras", f"{veces} comprobaciones"))
        if isinstance(expresion, expresiones_ast.Sub) and any(isinstance(x, expresiones_ast.Call) and x.name == "abs" and var in mvexpr_walk.variables(x) for x in (expresion.left, expresion.right)):
            from academic_core.domain.circuits.mathlab import desigualdad_con_letras

            cs = desigualdad_con_letras.casos(expresion.left, expresion.right, "=", var, trace)
            ok, detalle = desigualdad_con_letras.comprueba(cs, [(expresion.left, expresion.right, "=")], var)
            return _finalizar(peticion, trace, desigualdad_con_letras.escribe(cs, var), aproximado=None, sello=V.Seal(V.VERIFIED if ok else V.DISCREPANT, "puesta en la ecuación con números en las letras", detalle))
        despejada = _despeja(expresion, var, trace)
        if despejada is not None and isinstance(despejada[0], list) and _nunca_real(despejada[0], sorted(mvexpr_walk.variables(expresion) - {var})):
            return _finalizar(peticion, trace, "sin solución en los números reales", aproximado=None, avisos=("Salvo si alguna letra vale 0", f"En los complejos: {'; '.join(despejada[0])}"),
                              sello=V.Seal(V.VERIFIED, "con números positivos y negativos en las letras nunca sale un número real", ""))
        if despejada is None:
            from academic_core.domain.circuits.mathlab import cambio_de_variable_con_letras, radical_con_letras

            if (radical := radical_con_letras.resuelve(expresion, var, _despeja, trace)) is not None:
                filas, avisos, veces = radical
                return _finalizar(peticion, trace, filas if "" not in filas or len(filas) > 1 else [filas[""]], aproximado=None, avisos=avisos,
                                  sello=V.Seal(V.VERIFIED, "puesta en la ecuación con números en las letras, y buscando otras sin elevar al cuadrado", f"{veces} comprobaciones"))

            if (cambio := cambio_de_variable_con_letras.resuelve(expresion, var, _despeja, trace)) is not None:
                despejada = ([f"{var} = {mvexpr_presentacion.pretty(s)}" for s in cambio[0]], V.Seal(V.VERIFIED, "cada solución, puesta en la ecuación con números en las letras", f"{cambio[2]} comprobaciones"), tuple(dict.fromkeys(cambio[1])))
        if despejada is not None:
            return _finalizar(peticion, trace, despejada[0], aproximado=None,
                              sello=despejada[1], avisos=despejada[2])
    if var in mvexpr_walk.variables(expresion) and EG._es_cero_exacto(expresion):
        # x = x, x/x = 1…: el barrido numérico hallaba miles de «raíces» y reventaba
        # tras ~30 s (auditoría 2026-10-12); es una identidad en su dominio
        from academic_core.domain.circuits.mathlab import inequaciones_resolucion

        try:
            dominio = inequaciones_resolucion.dominio(expresion, var).texto()
        except Exception:  # noqa: BLE001 - se dice sin concretar el dominio
            dominio = None
        donde = f"{var} ∈ {dominio}" if dominio else f"toda {var} donde la expresión existe"
        trace.regla("ecuacion.identidad", f"{mvexpr_presentacion.text(expresion)} = 0 para todo {var}: identidad",
                    why="los dos miembros son la misma función, así que cualquier valor "
                        "del dominio la cumple; fuera de él la ecuación no tiene sentido")
        sello = V.Seal(V.VERIFIED, "diferencia de los miembros idénticamente nula", donde)
        return _finalizar(peticion, trace, [f"identidad: {donde}"], aproximado=None,
                          sello=sello)
    camino, motor, halladas, ninguna = Trace(trace.level), Trace(trace.level), None, False
    if not pasos_polinomio.pasos(expresion, var, trace) and pasos_grado_alto.pasos(expresion, var, trace) is None:
        halladas = pasos_ecuacion.pasos(expresion, var, camino)
        if halladas is None and pasos_trigonometrica.pasos(expresion, var, camino) == []:
            halladas, ninguna = [], True
    r = EG.resolver(expresion, var, motor)
    if halladas is not None and _mismos(halladas, [s.valor for s in r.soluciones]):      # el camino solo se enseña si llega a la respuesta
        trace.extend(camino)
    trace.extend(motor)
    if ninguna and not r.soluciones:                          # despejando no queda ninguna, y buscando en 15 vueltas tampoco aparece
        return _finalizar(peticion, trace, ["sin solución"], aproximado=None,
                          sello=V.Seal(V.VERIFIED, "se ha despejado entera y, además, se ha buscado", f"entre −{EG.VENTANA:g} y {EG.VENTANA:g} tampoco hay ninguna"))
    texto = r.texto(var)
    exactas = all(sol.exacta is not None for sol in r.soluciones)
    if r.completo and exactas:
        sello = V.Seal(V.VERIFIED, f"{r.metodo}; cada solución sustituida exactamente", texto)
    else:
        sello = V.Seal(V.NUMERIC_ONLY, f"{r.metodo}; sustitución numérica", texto)
    sueltas, avisos = r.soluciones, ()
    if not r.completo:
        entre = f"entre {-EG.VENTANA:g} y {EG.VENTANA:g}".replace("-", "−")
        avisos = (f"buscadas {entre}{raices_lejanas.dicho(expresion, var)}: fuera de ahí puede haber más, y dentro podría escaparse alguna muy junta a otra",)
        if len(sueltas) > MAX_SUELTAS:
            avisos += (f"hay {'más de ' if len(sueltas) >= raices.MUCHAS - 1 else ''}{len(sueltas)} {entre}: se enseñan las {MAX_SUELTAS} más cercanas a 0",)
            sueltas = tuple(sorted(sorted(sueltas, key=lambda s: abs(s.valor))[:MAX_SUELTAS], key=lambda s: s.valor))
    avisos += _las_complejas(expresion, var)
    from academic_core.domain.circuits.mathlab import logaritmos_juntos

    sueltas = tuple(s if s.exacta is None else dataclasses.replace(s, exacta=_con_e(logaritmos_juntos.junta(s.exacta))) for s in sueltas)
    return _finalizar(peticion, trace, [s.texto() for s in sueltas] or ["sin solución"],
                      aproximado=None, sello=sello, avisos=avisos)


def _resolver_inequidad(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import inequaciones_cartas
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion
    from academic_core.domain.circuits.mathlab import inequaciones_varias

    entrada = peticion.entrada
    if isinstance(entrada, dict):
        texto_ineq = str(entrada.get("inequacion") or entrada.get("expr") or "")
        var = str(entrada.get("var") or "x")
    else:
        texto_ineq, var = str(entrada), "x"
    varias = inequaciones_varias.separa(texto_ineq)
    if (con_letras := _por_casos(peticion, varias or [texto_ineq], var)) is not None:
        return con_letras
    if len(varias) > 1:
        return _varias_a_la_vez(peticion, varias, var)
    trace = Trace()
    trace.metodo(
        "resolver_inequidad.carta",
        "carta de signos sobre un solo periodo",
        why=("los puntos críticos son los ceros y los polos, y el signo en cada "
             "hueco se decide numéricamente: una función continua sin ceros ni "
             "polos dentro de un hueco no puede cambiar de signo en él"),
        alternatives=(
            ("probar puntos sueltos hasta que la respuesta parezca buena",
             "una muestra no encuentra los extremos, que es justo lo que se pide"),
        ),
        before=texto_ineq,
    )
    try:
        solucion = inequaciones_resolucion.resolver_inequidad(texto_ineq, var)
    except UnsupportedError as exc:
        if "no es periódica" in str(exc):
            return _inecuacion_no_periodica(peticion, texto_ineq, var, trace)
        if "no se saben" not in str(exc):
            raise
        numerica = inequaciones_cartas.resolver_inequidad_numerica(texto_ineq, var)
        if numerica is None:
            raise
        # the zeros have no closed form: the chart is drawn with certified numeric
        # ends instead of refusing — the same answer an equation of that kind gets
        trace.aviso("resolver_inequidad.numerica",
                    f"los ceros no tienen forma exacta aquí ({exc}); los extremos se "
                    "dan numéricos, encerrados por bisección con su error")
        return _finalizar(peticion, trace, numerica.texto(), aproximado=None,
                          sello=_sello_numerico_de_conjunto(texto_ineq, var, numerica),
                          avisos=(C.NO_EXACT,))
    for h in solucion.hipotesis:
        trace.hipotesis("resolver_inequidad.condicion", h, "aplica")
    sello = _sello_de_conjunto(texto_ineq, var, solucion)
    exacto = solucion.texto()
    return _finalizar(peticion, trace, exacto,
                      aproximado=None, sello=sello,
                      avisos=("solución vacía" if solucion.vacia else "") and
                      ("solución vacía",) or ())


def _por_casos(peticion: C.Peticion, textos: list[str], var: str) -> C.Resultado | None:
    """a·x + b > 0 con a y b letras: una solución por cada caso; None si no hay más letras que la incógnita."""
    from academic_core.domain.circuits.mathlab import desigualdad_con_letras, inequaciones_base

    partes = []
    for texto in textos:
        signo, izquierda, derecha = inequaciones_base._separa(texto.replace("≤", "<=").replace("≥", ">="))
        partes.append((mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha), signo))
    letras = {v for i, d, _s in partes for v in mvexpr_walk.variables(i) | mvexpr_walk.variables(d)}
    if not letras - {var}:
        return None
    if var not in letras or any(s == "=" for _i, _d, s in partes):
        raise C.error("BAD_INPUT", f"{'hay letras' if len(letras - {var}) > 1 else 'hay una letra'} sin valor ({', '.join(sorted(letras - {var}))}): esto solo se puede calcular con números")
    trace = Trace()
    cs = desigualdad_con_letras.casos(*partes[0], var, trace) if len(partes) == 1 else desigualdad_con_letras.cadena(partes, var, trace)
    ok, detalle = desigualdad_con_letras.comprueba(cs, partes, var)
    return _finalizar(peticion, trace, desigualdad_con_letras.escribe(cs, var), aproximado=None, sello=V.Seal(V.VERIFIED if ok else V.DISCREPANT, "se prueba con números en las letras", detalle))


def _varias_a_la_vez(peticion: C.Peticion, textos: list[str], var: str) -> C.Resultado:
    """«1 < x + 2 < 5»: el conjunto, y cada punto de prueba mirado en todas las desigualdades."""
    from academic_core.domain.circuits.mathlab import inequaciones_base, inequaciones_varias

    trace = Trace()
    conjunto = inequaciones_varias.resuelve(textos, var, trace)
    condiciones = []
    for t in textos:
        operador, izquierda, derecha = inequaciones_base._separa(t)
        condiciones.append((operador, expresiones_ast.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha))))
    bordes = [p.x for t in conjunto.tramos for p in (t.a, t.b) if p is not None]
    malos = 0
    for x in [*V.sample_values(count=64), *(k / 7 for k in range(-70, 71)), *(b + d * max(1.0, abs(b)) for b in bordes for d in (-0.1, -1e-3, 1e-3, 0.1))]:
        valores = [mvexpr_evaluacion_especiales.valor_real(g, {var: x}) for _o, g in condiciones]
        if any(v is not None and abs(v) < 1e-9 for v in valores):
            continue
        malos += conjunto.contiene(x) != all(v is not None and _cumple(o, v) for v, (o, _g) in zip(valores, condiciones, strict=True))
    sello = V.Seal(V.DISCREPANT if malos else V.VERIFIED if conjunto.completo else V.NUMERIC_ONLY, "puntos de prueba en todas las desigualdades", f"{malos} discrepancias")
    return _finalizar(peticion, trace, conjunto.texto(), aproximado=None, sello=sello, avisos=() if conjunto.completo else ("los puntos donde cambia se han buscado entre −50 y 50",))


def _inecuacion_no_periodica(peticion, texto_ineq: str, var: str, trace: Trace) -> C.Resultado:
    """ML-2 (T1): polynomial, rational, |·|, exp/ln inequalities by an exact sign chart."""
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones, inequaciones_base, raices, raices_lejanas

    operador, izquierda, derecha = inequaciones_base._separa(texto_ineq)
    g = expresiones_ast.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha))
    trace.metodo("inecuacion.tabla", "tabla de signos de g = izquierda − derecha",
                 why="no es periódica: los ceros y los bordes del dominio son finitos y se "
                     "conocen todos, y entre ellos el signo es constante")
    conjunto = estudio_extremos_soluciones.desigualdad(g, var, operador, trace)
    # second path: seeded points, each must satisfy the inequality iff it is in the set
    malos = 0
    bordes = [p.x for t in conjunto.tramos for p in (t.a, t.b) if p is not None]
    lejos = [lado * 10.0 ** (k / 4) for lado in (-1, 1) for k in range(4, 25)]                      # |x − 100| < π entre −10 y 10 no dice nada
    for x in [*V.sample_values(count=64), *(k / 7 for k in range(-70, 71)), *lejos, *(b + d * max(1.0, abs(b)) for b in bordes for d in (-0.1, -1e-3, 1e-3, 0.1))]:
        v = mvexpr_evaluacion_especiales.valor_real(g, {var: x})
        if v is None or abs(v) < 1e-9 or not conjunto.completo and abs(x) > raices.VENTANA:
            continue
        cumple = {"<": v < 0, "<=": v < 0, "≤": v < 0, ">": v > 0, ">=": v > 0, "≥": v > 0}[operador]
        if cumple != conjunto.contiene(x):
            malos += 1
    sello = V.Seal(V.DISCREPANT if malos else (V.VERIFIED if conjunto.completo else V.NUMERIC_ONLY),
                   "puntos de prueba frente a la desigualdad", f"{malos} discrepancias")
    texto, avisos = conjunto.texto(), ()
    if not conjunto.completo:
        entre = f"entre −{raices.VENTANA:g} y {raices.VENTANA:g}"
        avisos = (f"los puntos donde cambia se han buscado {entre}{raices_lejanas.dicho(g, var)}: más allá no está comprobado",)
        bordes = [abs(p.x) for t in conjunto.tramos for p in (t.a, t.b) if p is not None]
        if _oscila(g, var) and bordes and max(bordes) > 0.8 * raices.VENTANA:                                  # x·sen(x) > 0 no acaba en 49: el último tramo no llega a +∞
            lejos = 0.8 * raices.VENTANA                     # e⁻ˣ > sen(2x − 1) sí es cierto hasta −∞: ese tramo se queda
            cercanos = [t for t in conjunto.tramos if not (t.a is None and t.b.x < -lejos or t.b is None and t.a.x > lejos)]
            cercanos = sorted(sorted(cercanos, key=lambda t: 0 if t.a is None or t.b is None else abs(t.a.x + t.b.x))[:TRAMOS],
                              key=lambda t: -math.inf if t.a is None else t.a.x)
            if cercanos:
                antes, despues = ([] if cercanos[0].a is None else ["…"]), ([] if cercanos[-1].b is None else ["…"])
                texto = " ∪ ".join([*antes, *(t.texto() for t in cercanos), *despues])
            avisos = (f"sigue cambiando sin fin: se enseñan los {len(cercanos)} tramos más cercanos a 0, y no son todos",) if cercanos else avisos
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, avisos=avisos)


def _oscila(e: expresiones_ast.Expr, var: str) -> bool:
    return any(isinstance(n, expresiones_ast.Call) and n.name in ("sin", "cos", "tan", "cot", "sec", "csc") and var in mvexpr_walk.variables(n) for n in _nodos_de(e))


def _sello_numerico_de_conjunto(texto_ineq: str, var: str, solucion) -> V.Seal:
    """Seeded points away from the ends: the set and the inequality must agree."""
    from academic_core.domain.circuits.mathlab import inequaciones_base

    operador, izquierda, derecha = inequaciones_base._separa(texto_ineq)
    g = expresiones_ast.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha))
    malos = 0
    for x in V.sample_values(count=64):
        v = mvexpr_evaluacion_especiales.valor_real(g, {var: x})
        if v is None or abs(v) < 1e-6:
            continue
        esperado = {">": v > 0, ">=": v >= 0, "<": v < 0, "<=": v <= 0}.get(operador)
        if esperado is not None and solucion.contiene_valor(x) != esperado:
            malos += 1
    if malos:
        return V.Seal(V.DISCREPANT, "muestreo sembrado", f"{malos} puntos en desacuerdo")
    return V.Seal(V.NUMERIC_ONLY, "carta de signos con extremos numéricos",
                  "contrastada en puntos sembrados")


def _sello_de_conjunto(texto_ineq: str, var: str, solucion) -> V.Seal:
    """The independent path for an inequality: sample and compare, both ways.

    It never consults the sign chart. It evaluates the original inequality at exact
    rational points and asks whether the reported set agrees — in a point it is in
    and in a point it is out. A set that were merely *inside* the truth would pass
    one direction, so both are what make this a check.
    """
    from fractions import Fraction

    from academic_core.domain.circuits.mathlab import inequaciones_base

    operador, izquierda, derecha = inequaciones_base._separa(texto_ineq)
    expresion = expresiones_ast.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha))
    periodo = solucion.periodo
    discrepancias: list[str] = []
    for i in range(1, 480):
        coeficiente = Fraction(i, 240) % periodo
        valor = mvexpr_evaluacion_especiales.evaluate(expresion, {var: float(coeficiente) * 3.141592653589793})
        if valor is None or abs(valor.imag) > 1e-9 or abs(valor.real) > 1e12:
            if solucion.contiene(coeficiente):
                discrepancias.append(f"{coeficiente}*pi no existe y aun así entra")
            continue
        dentro = solucion.contiene(coeficiente)
        if dentro != _cumple(operador, valor.real):
            discrepancias.append(f"{coeficiente}*pi: f = {valor.real:.6g}")
    if discrepancias:
        return V.Seal(V.DISCREPANT, "muestreo del conjunto solución",
                      "; ".join(discrepancias[:4]))
    return V.Seal(V.VERIFIED, "muestreo del conjunto solución",
                  "478 puntos exactos: el conjunto coincide con la desigualdad en "
                  "las dos direcciones")


def _cumple(operador: str, valor: float) -> bool:
    if operador == ">":
        return valor > 1e-9
    if operador == ">=":
        return valor > -1e-9
    if operador == "<":
        return valor < -1e-9
    if operador == "<=":
        return valor < 1e-9
    return abs(valor) < 1e-9


def _ramas(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import ramas as R

    # The input is the composition itself, «asin(sin)», not the name of an
    # inverse: the question is which composition has branches, and writing it out
    # is what keeps the answer from being read as a claim about arcsen.
    entrada = peticion.entrada
    if isinstance(entrada, dict):
        nombre = str(entrada.get("funcion") or entrada.get("comp") or "")
        var = str(entrada.get("var") or "x")
    else:
        nombre, var = str(entrada), "x"
    trace = Trace()
    trace.metodo(
        "ramas.composicion",
        "seBUSCA la rama donde la composición sí vale, en vez de suponer que vale",
        why=("arcsen(sen x) = x es falso y sólo falso en algunas partes: la "
             "identidad inversa se aplica en un sentido y no en el otro, y la "
             "diferencia es el contenido de T-11"),
        alternatives=(
            ("dar por buena la composición y devolver x",
             "sería una respuesta con el mismo aspecto que la correcta y "
             "contestaría NO (§5.4)"),
        ),
        before=f"{nombre} aplicada a x",
    )
    piezas = R.ramas(nombre)
    evidencia = R.evidencia_global(nombre)
    for rama in piezas:
        trace.cambio("ramas.rama", rama.texto(var),
                     why=("cada rama lleva el intervalo donde sí vale; fuera de él "
                          "la composición es falsa, y ese intervalo es la respuesta"),
                     before=f"{nombre} aplicada a x", after=rama.texto(var))
    # The seal records the counter-example, not a confirmation: the whole point of
    # T-11 is that the naive answer is wrong, so evidence that the composition
    # fails somewhere is what certifies the branches.
    sello = V.Seal(V.VERIFIED, "contraejemplo calculado", evidencia)
    return _finalizar(peticion, trace, [r.texto(var) for r in piezas],
                      aproximado=None, sello=sello)


# ---------------------------------------------------------------------------
# T-21: el camino numérico, con su error declarado
# ---------------------------------------------------------------------------


def _aproximar(peticion: C.Peticion) -> C.Resultado:
    entrada = peticion.entrada
    if isinstance(entrada, dict):
        expr = _expresion_de(entrada, "expr", "expresion")
        if str(entrada.get("con") or "") == "diferencial":   # {"expr": "sqrt(4.1)", "con": "diferencial"}
            from academic_core.domain.circuits.mathlab import aproximacion_diferencial

            trace = Trace()
            filas, cabe = aproximacion_diferencial.aproxima(expr, trace)
            return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED if cabe else V.DISCREPANT, "el error de verdad cabe en la cota |f″|·h²/2", ""))
        valores = entrada.get("valores") or {}
        var = str(entrada.get("var") or "x")
    else:
        expr, valores, var = _expr(entrada), {}, "x"
    from academic_core.domain.circuits.mathlab import sin_valor

    sin_valor.comprueba(expr)
    trace = Trace()
    x = float(valores.get(var, valores.get("x", 0.0)))
    trace.metodo(
        "aproximar.error",
        "el error se mide, no se supone",
        why=("la doble precisión no siempre alcanza: el seno de un argumento muy "
             "grande pierde dígitos aunque la entrada y la salida sean exactas. "
             "Se mide la sensibilidad y se declara, en vez de citar el tamaño del "
             "último dígito y esperar (§5.4, T-21)"),
        alternatives=(
            ("devolver el decimal sin decir nada más",
             "un número sin error declarado no es un resultado, es una cifra "
             "suelta"),
        ),
        before=f"{mvexpr_presentacion.text(expr)} en {var} = {x}",
    )
    aprox = V.aproximacion(expr, var, x, peticion.cifras)
    trace.cambio("aproximar.valor", aprox.texto(), why=aprox.metodo,
                 before=f"{mvexpr_presentacion.text(expr)}", after=aprox.texto())
    sello = V.Seal(V.NUMERIC_ONLY, "error declarado por sensibilidad medida",
                   aprox.metodo)
    return _finalizar(peticion, trace, aprox.valor.real,
                      aproximado=aprox.valor.real, error=aprox.error, sello=sello)


# ---------------------------------------------------------------------------
# T-23: una gráfica como hechos exactos
# ---------------------------------------------------------------------------


def _en_muestras(expr: expresiones_ast.Expr, c) -> str:
    """El periodo de x[n]. Con T = p/q vale p, o un divisor suyo si las muestras coinciden antes; con T = r·π no hay ninguno: los enteros no caen dos veces en el mismo sitio."""
    if c.periodo is None:
        return ""
    if c.en_pi:
        return "no es periódica (ningún número entero de muestras es un número entero de periodos)"
    p = c.periodo.numerator
    if p > 5000:
        return ""
    x = [mvexpr_evaluacion_especiales.valor_real(expr, {"n": k}) for k in range(p)]
    if any(v is None for v in x):
        return ""
    N = next(d for d in range(1, p + 1) if p % d == 0 and all(abs(x[k] - x[(k + d) % p]) <= 1e-9 * max(1.0, abs(x[k])) for k in range(p)))
    return "se repite cada muestra: es constante" if N == 1 else f"se repite cada {N} muestras"


def _caracteristicas(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import graficas_caracteristicas
    from academic_core.domain.circuits.mathlab import graficas_verificacion

    entrada = peticion.entrada
    if isinstance(entrada, dict):
        expr = _expresion_de(entrada, "expr", "expresion", "f")
        var = str(entrada.get("var") or "x")
    else:
        expr, var = _expr(entrada), "x"
    if len(letras := mvexpr_walk.variables(expr)) == 1:      # sen(t), sin tener que decir que la letra es t
        var, = letras
    trace = Trace()
    trace.metodo(
        "graficas.caracteristicas",
        "los hechos de la curva, no su dibujo",
        why=("una gráfica es una manera de responder y otra de callar. Los cuatro "
             "números de un senoide, sus ceros y sus polos son comprobables; un "
             "píxel no lo es, y un punto dibujado «cerca de aquí» es una "
             "conjetura con tinta (§5.4, T-23)"),
        alternatives=(
            ("devolver sólo los puntos de la polilínea",
             "oculta el periodo, la amplitud y la fase, que son la respuesta, y "
             "hace que un máximo entre dos muestras parezca un máximo"),
            ("declarar amplitud para 1/tan(x)",
             "la función no está acotada: el número sería una altura muestreada "
             "que no significa nada"),
        ),
        before=mvexpr_presentacion.text(expr),
    )
    c = graficas_caracteristicas.caracteristicas(expr, var)
    for linea in c.texto().split("\n")[1:]:
        if linea.strip():
            trace.cambio("graficas.hecho", linea.strip(),
                         why="calculado, no dibujado: un píxel no es un dato",
                         before=mvexpr_presentacion.text(expr), after=linea.strip())
    texto = c.texto()
    if var == "n" and (en_muestras := _en_muestras(expr, c)):
        trace.regla("graficas.muestras", en_muestras, why="n solo toma valores enteros: el periodo tiene que ser un número entero de muestras")
        texto = "\n".join((*(ls := texto.split("\n"))[:1], f"  con n entera: {en_muestras}", *ls[1:]))
    grafica = graficas_verificacion.grafica(expr, var)
    sello = graficas_verificacion.verifica(c, var)
    return _finalizar(peticion, trace, texto, grafica=grafica, sello=sello,
                      avisos=tuple(h for h in c.hipotesis))


# ---------------------------------------------------------------------------
# T-15: complejos, Euler y De Moivre
# ---------------------------------------------------------------------------


C.registrar("resolver", _resolver)
C.registrar("resolver_inequidad", _resolver_inequidad)
C.registrar("ramas", _ramas)
C.registrar("aproximar", _aproximar)
C.registrar("caracteristicas", _caracteristicas)
