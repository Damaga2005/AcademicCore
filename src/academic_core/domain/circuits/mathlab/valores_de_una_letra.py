# SPDX-License-Identifier: MIT
"""«Halla a para que…»: que una integral o un límite valga lo que se dice, o que una recta sea tangente a una curva. También los
puntos con una pendiente dada y la función que tiene una derivada y pasa por un punto.

Se plantea la ecuación con la letra dentro, se resuelve con la calculadora de ecuaciones y cada valor se vuelve a poner en el
problema: la integral se mide con una cuadratura y la tangencia con la función y su pendiente medida.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv, laplace_inversa_parcial, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

_p, _t = mvexpr_presentacion.pretty, mvexpr_presentacion.text
_valor = mvexpr_evaluacion_especiales.valor_real


def _escrito(texto: str) -> str:
    """−π/6 y no −1/6·π, cuando se puede."""
    e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto))
    try:
        return _p(presentable(e))
    except (UnsupportedError, ValueError):
        return _p(e)


def por_potencias(e: A.Expr, x: str) -> A.Expr:
    """x³ − 3x² + 4 y no 4 − 3·x² + x³; si no es un polinomio, sin los 1· y los +0."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio

    try:
        p = P.as_poly(e)
        if not P.atoms_of(p) and P.real_variables(p) <= {x}:
            return P.ordenado(p)
    except (UnsupportedError, ValidationError):
        pass
    try:
        return presentable(limpio(e))
    except (UnsupportedError, ValueError):
        return e


def _soluciones(entrada: dict) -> list[str]:
    r = C.calcular(C.Peticion("resolver", entrada))
    if r.sello.verdict != V.VERIFIED or r.exacto is None:
        raise UnsupportedError("la ecuación que queda para la letra no me sale exacta")
    out = [str(x) for x in (r.exacto if isinstance(r.exacto, (list, tuple)) else [r.exacto])]
    if len(out) == 1 and out[0].startswith("sin solución"):
        return []
    if any("ℤ" in x for x in out):
        raise UnsupportedError("hay infinitos valores: hace falta decir entre qué números se buscan")
    return out


def _uno_solo(letra: str, *es: A.Expr) -> None:
    sobran = sorted(set().union(*(mvexpr_walk.variables(e) for e in es)) - {letra})
    if sobran:
        raise C.error("BAD_INPUT", f"además de {letra} aparece{'n' if len(sobran) > 1 else ''} {', '.join(sobran)}: hace falta un número")
    if letra not in set().union(*(mvexpr_walk.variables(e) for e in es)):
        raise C.error("BAD_INPUT", f"«{letra}» no aparece")


def integral(f: A.Expr, x: str, a: A.Expr, b: A.Expr, valor: A.Expr, letra: str, trace: Trace) -> list[tuple[str, float]]:
    """Los valores de ``letra`` con los que ∫ₐᵇ f = valor."""
    trace.metodo("letra.integral", f"Se calcula la integral con {letra} dentro y se iguala a lo que tiene que valer", why=f"al integrar, {letra} es un número fijo")
    _uno_solo(letra, *(e for e in (a, b, valor)), A.Sym(letra))
    r = C.calcular(C.Peticion("integrar", {"integrando": _t(f), "var": x, "desde": _t(a), "hasta": _t(b)}))
    if r.exacto_expr is None or r.sello.verdict != V.VERIFIED:
        raise UnsupportedError("la integral no sale exacta con la letra dentro")
    trace.regla("letra.sale", f"∫ de {_p(a)} a {_p(b)} de {_p(f)} d{x} = {_p(r.exacto_expr)}")
    if letra not in mvexpr_walk.variables(r.exacto_expr):
        raise UnsupportedError(f"la integral vale {_p(r.exacto_expr)}, sin que importe {letra}")
    trace.regla("letra.iguala", f"{_p(r.exacto_expr)} = {_p(valor)}")
    out = []
    for s in _soluciones({"ecuacion": f"{_t(r.exacto_expr)} = {_t(valor)}", "var": letra}):
        texto = s.split(" = ")[-1]
        v = _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto)), {})
        env = {letra: v}
        medida = laplace_inversa_parcial._cuadratura(lambda u, env=env: float(_valor(f, {**env, x: u})), _valor(a, env), _valor(b, env))
        quiere = _valor(valor, env)
        if abs(medida - quiere) > 1e-7 * max(1.0, abs(quiere)):
            raise UnsupportedError("al medir la integral con el valor que sale no da lo que se pide")
        out.append((_escrito(texto), v))
    return out


def tangente(f: A.Expr, g: A.Expr, x: str, letra: str, trace: Trace) -> list[tuple[str, str, str]]:
    """(valor de la letra, x del punto, y del punto) donde las dos gráficas se tocan con la misma pendiente."""
    trace.metodo("letra.tangente", "Donde se tocan, valen lo mismo y tienen la misma pendiente", why="una recta es tangente si pasa por el punto y lleva la dirección de la curva")
    if mvexpr_walk.variables(f) | mvexpr_walk.variables(g) != {x, letra}:
        raise C.error("BAD_INPUT", f"tienen que aparecer {x} y {letra}, y ninguna letra más")
    df, dg = derive_mv.differentiate(f, x), derive_mv.differentiate(g, x)
    trace.regla("letra.sistema", f"{_p(f)} = {_p(g)}  y  {_p(df)} = {_p(dg)}")
    out = []
    for s in _soluciones({"ecuaciones": f"{_t(f)} = {_t(g)}; {_t(df)} = {_t(dg)}"}):
        datos = dict(re.findall(r"([^\W\d_]) = ([^,]+)", s))
        if set(datos) != {x, letra}:
            raise UnsupportedError("no salen valores sueltos de la letra")
        v = {k: _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(t)), {}) for k, t in datos.items()}
        h = 1e-5 * max(1.0, abs(v[x]))
        pendiente = [(_valor(e, {**v, x: v[x] + h}) - _valor(e, {**v, x: v[x] - h})) / (2 * h) for e in (f, g)]
        if abs(_valor(f, v) - _valor(g, v)) > 1e-8 * max(1.0, abs(_valor(f, v))) or abs(pendiente[0] - pendiente[1]) > 1e-5 * max(1.0, abs(pendiente[0])):
            raise UnsupportedError("con el valor que sale no se tocan con la misma pendiente")
        y = mvexpr_walk.substitute(mvexpr_walk.substitute(g, letra, mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(datos[letra]))), x, mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(datos[x])))
        r = C.calcular(C.Peticion("simplificar", _t(y)))
        out.append((_escrito(datos[letra]), _escrito(datos[x]), _p(r.exacto_expr) if r.exacto_expr is not None else str(r.exacto)))
    return out


def limite(f: A.Expr, x: str, punto: str, lado: str, valor: A.Expr, letra: str, trace: Trace) -> list[tuple[str, float]]:
    """Los valores de ``letra`` con los que el límite de f vale ``valor``. El límite se calcula por casos y cada caso da los suyos."""
    trace.metodo("letra.limite", f"Se calcula el límite con {letra} dentro y se iguala a lo que tiene que valer", why=f"para el límite, {letra} es un número fijo")
    _uno_solo(letra, valor, A.Sym(letra))
    if mvexpr_walk.variables(f) != {x, letra}:
        raise C.error("BAD_INPUT", f"en la función tienen que aparecer {x} y {letra}, y ninguna letra más")
    entrada = {"var": x, "punto": punto, "lado": lado}
    r = C.calcular(C.Peticion("limite", {"expr": _t(f), **entrada}))
    if r.exacto is None:
        raise UnsupportedError("el límite no sale exacto con la letra dentro")
    quiere = _valor(valor, {})
    out: dict[float, str] = {}
    for caso in str(r.exacto).split("; "):
        condicion, _, sale = caso.rpartition(": ") if re.match(rf"{letra} (?:=|≠|<|>|≤|≥)", caso) else ("", "", caso)
        if "no existe" in caso or "∞" in sale:
            continue
        if "no lo sé" in caso:
            raise UnsupportedError(f"el límite no se sabe cuando {condicion}")
        e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(sale))
        trace.regla("letra.caso", f"{condicion + ': ' if condicion else ''}{_p(e)} = {_p(valor)}")
        if m := re.fullmatch(rf"{letra} = (.+)", condicion):
            candidatos = [m[1]] if (v := _valor(e, {})) is not None and abs(v - quiere) < 1e-9 * max(1.0, abs(quiere)) else []
        elif letra in mvexpr_walk.variables(e):
            candidatos = [s.split(" = ")[-1] for s in _soluciones({"ecuacion": f"{_t(e)} = {_t(valor)}", "var": letra})]
        elif abs(_valor(e, {}) - quiere) < 1e-9 * max(1.0, abs(quiere)):
            raise UnsupportedError(f"el límite vale {_p(e)} con infinitos valores de {letra}" + (f" ({condicion})" if condicion else ""))
        else:
            candidatos = []
        for texto in candidatos:
            c = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto))
            if any(abs(_valor(c, {}) - v) < 1e-9 for v in out):
                continue
            dentro = C.calcular(C.Peticion("limite", {"expr": _t(mvexpr_walk.substitute(f, letra, c)), **entrada}))
            escrito = _escrito(texto)
            hay = None if dentro.exacto is None or re.search("existe|∞", str(dentro.exacto)) else _valor(dentro.exacto_expr if dentro.exacto_expr is not None else mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(dentro.exacto))), {})
            if hay is not None and abs(hay - quiere) < 1e-9 * max(1.0, abs(quiere)):
                out[_valor(c, {})] = escrito
            elif not condicion:                                  # con condición, ese valor puede quedar fuera del caso
                raise UnsupportedError(f"con {letra} = {escrito} el límite no se ha podido comprobar")
    return [(out[v], v) for v in sorted(out)]


def con_pendiente(f: A.Expr, x: str, pendiente: A.Expr, trace: Trace) -> list[tuple[str, str, str]]:
    """(x, y, recta tangente) de los puntos de y = f(x) en los que la tangente tiene esa pendiente."""
    trace.metodo("puntos.pendiente", "La pendiente de la tangente es la derivada: se iguala a la que se pide", why="dos rectas son paralelas si tienen la misma pendiente")
    if mvexpr_walk.variables(f) != {x} or mvexpr_walk.variables(pendiente):
        raise C.error("BAD_INPUT", f"hace falta una función de {x} y una pendiente con número")
    df = derive_mv.differentiate(f, x)
    if x not in mvexpr_walk.variables(df):
        raise UnsupportedError(f"la pendiente es {_p(df)} en todos los puntos")
    trace.regla("puntos.ecuacion", f"{_p(df)} = {_p(pendiente)}")
    out = []
    for s in _soluciones({"ecuacion": f"{_t(df)} = {_t(pendiente)}", "var": x}):
        if _valor(f, {x: _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(s.split(" = ")[-1])), {})}) is None:
            trace.regla("puntos.fuera", f"{x} = {_escrito(s.split(' = ')[-1])} no vale: ahí la función no existe")
            continue
        r = C.calcular(C.Peticion("derivar", {"expr": _t(f), "var": x, "punto": s.split(" = ")[-1]}))
        medida = _valor(df, {x: _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(s.split(" = ")[-1])), {})})
        if r.sello.verdict != V.VERIFIED or abs(medida - _valor(pendiente, {})) > 1e-8 * max(1.0, abs(medida)):
            raise UnsupportedError("en alguno de los puntos la pendiente no se ha podido comprobar")
        donde = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(s.split(" = ")[-1]))
        alto = C.calcular(C.Peticion("simplificar", _t(mvexpr_walk.substitute(f, x, donde))))
        out.append((_escrito(s.split(" = ")[-1]), _p(alto.exacto_expr) if alto.exacto_expr is not None else str(alto.exacto), str(r.exacto["Recta tangente"])))
    return out


def con_pendiente_y_letras(f: A.Expr, x: str, pendiente: A.Expr, trace: Trace) -> tuple[dict[str, str], tuple[str, ...]]:
    """(las filas, lo que tienen que cumplir las letras) de los puntos de y = f(x) con esa pendiente cuando f lleva letras.

    La última fila dice si hay alguno valgan lo que valgan las letras: solo «Sí» si no queda ninguna condición.
    """
    from academic_core.domain.circuits.mathlab import cuasipolinomios
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable

    trace.metodo("puntos.pendiente", "La pendiente de la tangente es la derivada: se iguala a la que se pide", why="dos rectas son paralelas si tienen la misma pendiente")
    letras = sorted((mvexpr_walk.variables(f) | mvexpr_walk.variables(pendiente)) - {x})
    df = derive_mv.differentiate(f, x)
    if x not in mvexpr_walk.variables(df):
        raise UnsupportedError(f"la pendiente es {_p(df)} en todos los puntos")
    trace.regla("puntos.ecuacion", f"{_p(df)} = {_p(pendiente)}")
    r = C.calcular(C.Peticion("resolver", {"ecuacion": f"{_t(df)} = {_t(pendiente)}", "var": x}))
    if r.sello.verdict != V.VERIFIED or not isinstance(r.exacto, (list, tuple)):
        raise UnsupportedError("con esas letras no sé despejar el punto")
    filas: dict[str, str] = {}
    for s in r.exacto:
        donde = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(s).split(" = ")[-1]))
        alto = presentable(cuasipolinomios.limpio(mvexpr_walk.substitute(f, x, donde)))
        corte = presentable(cuasipolinomios.limpio(A.Sub(mvexpr_walk.substitute(f, x, donde), A.Mul(pendiente, donde))))
        sube = cuasipolinomios.limpio(A.Mul(pendiente, A.Sym(x)))
        recta = corte if not mvexpr_walk.variables(pendiente) and _valor(pendiente, {}) == 0 else sube if corte == A.Num(0) else A.Add(sube, corte)
        bien = 0
        for i in range(12):
            en = {v: 0.7 + 0.9 * i * (j + 1) - 4.0 * (i % 3) for j, v in enumerate(letras)}
            xv = _valor(donde, en)
            if xv is None:
                continue
            medidas = [(_valor(df, en | {x: xv}), _valor(pendiente, en)), (_valor(f, en | {x: xv}), _valor(recta, en | {x: xv})), (_valor(f, en | {x: xv}), _valor(alto, en))]
            if any(a is None or b is None or abs(a - b) > 1e-8 * max(1.0, abs(a)) for a, b in medidas):
                raise UnsupportedError("en alguno de los puntos la pendiente no se ha podido comprobar")
            bien += 1
        if bien < 4:
            raise UnsupportedError("no se ha podido comprobar con números en las letras")
        filas[f"{x} = {_p(donde)}"] = f"y = {_p(alto)}, tangente y = {_p(recta)}"
    avisos = tuple(re.sub(r"^(?:reales )?si ", "solo si ", str(a)) for a in r.avisos)
    cual = " y ".join(letras)
    trace.regla("puntos.siempre", f"El punto existe para cualquier valor de {cual}" if not avisos else f"No vale para cualquier valor de {cual}: {'; '.join(avisos)}")
    return filas | {f"¿Hay siempre, para cualquier valor de {cual}?": "Sí" if not avisos else f"No: {'; '.join(avisos)}"}, avisos


def _con_constante(derivada: A.Expr, x: str, p: A.Expr, v: A.Expr, letras: list[str], trace: Trace) -> A.Expr:
    """La primitiva que pasa por (p, v) cuando la función lleva letras: a la que salga se le suma v − F(p)."""
    trace.metodo("primitiva.con_datos", "Se integra y se suma una constante; el dato dice cuánto vale", why="todas las funciones con la misma derivada se diferencian en una constante")
    r = C.calcular(C.Peticion("primitiva", {"expr": _t(derivada), "var": x}))
    if r.exacto_expr is None or r.sello.verdict != V.VERIFIED:
        raise UnsupportedError("la primitiva no sale con una fórmula")
    trace.regla("primitiva.integra", f"F({x}) = {_p(r.exacto_expr)} + C")
    s = C.calcular(C.Peticion("simplificar", _t(A.Sub(v, mvexpr_walk.substitute(r.exacto_expr, x, p)))))
    if s.exacto_expr is None:
        raise UnsupportedError("no sale lo que vale la constante")
    trace.regla("primitiva.dato", f"F({_p(p)}) = {_p(v)}, así que C = {_p(s.exacto_expr)}")
    f = A.Add(r.exacto_expr, s.exacto_expr)
    df, bien = derive_mv.differentiate(f, x), 0
    for i in range(8):
        en = {k: 0.6 + 0.35 * i + 0.8 * j for j, k in enumerate(letras)}
        par = [(_valor(f, en | {x: _valor(p, en)}), _valor(v, en)), (_valor(df, en | {x: 0.4 + 0.2 * i}), _valor(derivada, en | {x: 0.4 + 0.2 * i}))]
        if any(a is None or b is None for a, b in par):
            continue
        if any(abs(a - b) > 1e-7 * max(1.0, abs(b)) for a, b in par):
            raise UnsupportedError("la función que sale no cumple los datos")
        bien += 1
    if bien < 4:
        raise UnsupportedError("no se ha podido comprobar con números en las letras")
    return f


def desde_la_derivada(derivada: A.Expr, x: str, orden: int, datos: list[tuple[int, A.Expr, A.Expr]], trace: Trace) -> A.Expr:
    """f a partir de f′ (o f″, f‴) y de tantos datos «f⁽ᵏ⁾(x₀) = y₀» como veces hay que integrar."""
    letras_sueltas = mvexpr_walk.variables(derivada).union(*(mvexpr_walk.variables(p) | mvexpr_walk.variables(v) for _k, p, v in datos)) - {x}
    if any(x in mvexpr_walk.variables(p) | mvexpr_walk.variables(v) for _k, p, v in datos) or letras_sueltas and orden != 1:
        raise C.error("BAD_INPUT", f"solo puede aparecer {x}, y los datos con números")
    if letras_sueltas and len(datos) == 1 and datos[0][0] == 0:
        return _con_constante(derivada, x, datos[0][1], datos[0][2], sorted(letras_sueltas), trace)
    if len(datos) != orden or any(not 0 <= k < orden for k, _p0, _v0 in datos):
        raise C.error("BAD_INPUT", f"hay que integrar {orden} {'vez' if orden == 1 else 'veces'}: {'hace falta 1 dato' if orden == 1 else f'hacen falta {orden} datos'} de f" + (" o de sus derivadas anteriores" if orden > 1 else ""))
    trace.metodo("primitiva.con_datos", "Se integra, se suma una constante cada vez y los datos dicen cuánto vale", why="todas las funciones con la misma derivada se diferencian en una constante")
    letras = [v for v in "CKHMN" if v != x][:orden]
    sin, hechas = derivada, {orden: derivada}                    # «sin»: lo ya integrado, sin las constantes
    for i in range(orden):
        r = C.calcular(C.Peticion("primitiva", {"expr": _t(sin), "var": x}))
        if r.exacto_expr is None or r.sello.verdict != V.VERIFIED:
            raise UnsupportedError("la primitiva no sale con una fórmula")
        e = sin = r.exacto_expr
        for j in range(i + 1):                                   # C₁·xⁱ⁻ʲ/(i−j)!
            veces, fact = i - j, 1
            for q in range(2, veces + 1):
                fact *= q
            monomio = A.Sym(letras[j]) if veces == 0 else A.Div(A.Mul(A.Sym(letras[j]), A.Pow(A.Sym(x), A.Num(veces))), A.Num(fact))
            e = A.Add(e, monomio)
        hechas[orden - 1 - i] = e
        trace.regla("primitiva.integra", f"f{'′' * (orden - 1 - i)}({x}) = {_p(e)}")
    ecs = []
    for k, p, v in datos:
        lado = mvexpr_walk.substitute(hechas[k], x, p)
        trace.regla("primitiva.dato", f"f{'′' * k}({_p(p)}) = {_p(v)}", after=f"{_p(lado)} = {_p(v)}")
        ecs.append(f"{_t(lado)} = {_t(v)}")
    sale = _soluciones({"ecuaciones": "; ".join(ecs)} if orden > 1 else {"ecuacion": ecs[0], "var": letras[0]})
    if len(sale) != 1:
        raise UnsupportedError("los datos no fijan las constantes")
    valores = dict(re.findall(r"([^\W\d_]) = ((?:[^,()]|\([^()]*\))+)", sale[0])) or {letras[0]: sale[0]}
    f = hechas[0]
    for k, v in valores.items():
        f = mvexpr_walk.substitute(f, k, mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(v)))
    f = por_potencias(f, x)
    ds = [f]
    for _ in range(orden):
        ds.append(derive_mv.differentiate(ds[-1], x))
    for k, p, v in datos:
        if abs(_valor(ds[k], {x: _valor(p, {})}) - _valor(v, {})) > 1e-8 * max(1.0, abs(_valor(v, {}))):
            raise UnsupportedError("la función que sale no cumple los datos")
    vistos = [(_valor(ds[orden], {x: u}), _valor(derivada, {x: u})) for u in (0.37, 1.41, 2.73, -0.61, -1.9)]
    vistos = [(a, b) for a, b in vistos if a is not None and b is not None]
    if not vistos or any(abs(a - b) > 1e-7 * max(1.0, abs(b)) for a, b in vistos):
        raise UnsupportedError("al derivar la función que sale no vuelve la derivada")
    return f


__all__ = ["con_pendiente", "desde_la_derivada", "integral", "limite", "tangente"]
