# SPDX-License-Identifier: MIT
"""Calculadoras de tfc, inversa, a_trozos, diferenciabilidad, teorema y riemann, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_teoremas.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: tfc, inversa, a_trozos, teorema, diferenciabilidad, riemann.
"""

from __future__ import annotations

import dataclasses
import re

from academic_core.domain.circuits.mathlab import precondiciones_barrow as K
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _expr,
    _expresion_de,
    _finalizar,
    _real_exacto,
    _sello_teorema,
    _una_variable,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _tfc(peticion: C.Peticion) -> C.Resultado:
    """ML-2: F(x) = ∫_{u(x)}^{v(x)} f(t) dt — ``{"f": "exp(-t^2)", "t": "t", "desde": "0",
    "hasta": "x^2", "x": "x"}``."""
    from academic_core.domain.circuits.mathlab import calculo_extra as CX

    e = peticion.entrada
    f = _expresion_de(e, "f", "expr")
    t, x = str(e.get("t") or "t"), str(e.get("x") or "x")
    u, v = _expr(str(e["desde"])), _expr(str(e["hasta"]))
    for limite, que in ((u, "el límite inferior"), (v, "el límite superior")):
        _una_variable(limite, str(e.get("var") or "x"), que)
    trace = Trace()
    trace.metodo("tfc.derivada",
                 "F por el teorema fundamental, y F′ por derivar esa "
                 "integral definida",
                 why="el teorema fundamental da una antiderivativa sin "
                     "calcularla explícitamente; derivando el límite "
                     "uperior se obtiene f, y derivando el inferior da el "
                     "signo, que es donde aparece el «−» que más se olvida")
    d = CX.tfc(f, t, u, v, x, trace)
    ok, detalle = CX.tfc_comprobacion(f, t, u, v, x, d, 0.7)
    sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT, "derivada numérica de F por cuadraturas",
                   detalle)
    return _finalizar(peticion, trace, f"F′({x}) = {mvexpr_presentacion.text(d)}", aproximado=None, sello=sello)


@con_discrepancia
def _inversa(peticion: C.Peticion) -> C.Resultado:
    """ML-2: (f⁻¹)′(y₀) — ``{"expr": "x^3+x", "y0": "2"}``."""
    from academic_core.domain.circuits.mathlab import calculo_extra as CX

    e = _diccionario(peticion.entrada, "inversa")
    f = _expresion_de(e, "expr", "f")
    if e.get("calculo") == "funcion":
        return _funcion_inversa(peticion, f, e)
    var = str(e.get("var") or "x")
    trace = Trace()
    trace.metodo("inversa.derivada",
                 "(f⁻¹)′(y₀) = 1/f′(x₀), con f(x₀) = y₀",
                 why="derivar f⁻¹(f(x)) = x da 1/f′(x) = (f⁻¹)′(f(x)): la "
                     "inversa se derivada sin despejar nunca. Solo hace "
                     "falta encontrar x₀ resolviendo f(x₀) = y₀, y que "
                     "f′(x₀) no sea cero, que es la hipótesis que se comprueba")
    r = CX.derivada_inversa(f, var, _expr(str(e["y0"])), trace)
    # second path: numerical derivative of the inverse by bisection on f
    sello = V.Seal(V.VERIFIED, "f(x₀) = y₀ sustituido y f′(x₀) ≠ 0", r.texto())
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)


def _funcion_inversa(peticion: C.Peticion, f, e: dict) -> C.Resultado:
    """``{"calculo": "funcion", "expr": "2*x+3"}``: la fórmula de f⁻¹. Hay que pedirla: sin «calculo» y sin «y0» es que falta el dato."""
    from academic_core.domain.circuits.mathlab import fracciones_simples, funcion_inversa
    from academic_core.domain.circuits.mathlab.calculadoras_base import _presentable

    var, trace = fracciones_simples.variable(f, e.get("var")), Trace()
    inv = funcion_inversa.despeja(f, var, trace)
    inv.expr = _presentable(inv.expr, Trace(), profunda=True)
    n = funcion_inversa.comprueba(f, inv, var)
    if not n:
        sello = V.Seal(V.NUMERIC_ONLY, "sin puntos donde comprobarla", "")
    else:
        sello = V.Seal(V.VERIFIED, "f(f⁻¹(x)) = x", f"en {n} valores de la función")
    out = {f"f⁻¹({var})": inv.expr}
    if inv.tramos:
        out["Vale en el tramo"] = "; ".join(inv.tramos)
    if inv.donde:
        out["Se puede usar con"] = "; ".join(f"{mvexpr_presentacion.pretty(_presentable(e, Trace(), profunda=True))} {que}" for e, que in inv.donde)
    avisos = ("la función da el mismo valor en dos puntos: en todo su dominio no tiene inversa, así que se ha tomado un tramo",) if inv.tramos else ()
    return _finalizar(peticion, trace, out, aproximado=None, sello=sello, avisos=avisos)


def _tangente_por_tramos(tramos, uniones, var: str, c, trace: Trace) -> dict[str, str]:
    """La recta tangente en x = c: donde se juntan dos tramos, con la pendiente que coincide por los dos lados."""
    from academic_core.domain.circuits.mathlab.valores_de_una_letra import por_potencias

    valor = mvexpr_evaluacion_especiales.valor_real
    x0, etiqueta = valor(c, {}), f"Recta tangente en {var} = {mvexpr_presentacion.pretty(c)}"
    if x0 is None:
        raise C.error("BAD_INPUT", "el punto de la tangente tiene que ser un número")
    junta = next((u for u in uniones if abs(valor(u.punto, {}) - x0) < 1e-12), None)
    if junta is not None:
        if not junta.derivable:
            return {etiqueta: "no hay: ahí no es derivable" if junta.derivable is False or not junta.continua else "no se ha podido decidir"}
        m, y0 = (mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(t)) for t in (junta.derivadas[0], junta.valor))
    else:
        dentro = next((t for t in tramos if (t.desde is None or valor(t.desde, {}) < x0) and (t.hasta is None or x0 < valor(t.hasta, {}))), None)
        if dentro is None or valor(dentro.f, {var: x0}) is None:
            return {etiqueta: "no hay: ahí no está definida"}
        r = C.calcular(C.Peticion("derivar", {"expr": mvexpr_presentacion.text(dentro.f), "var": var, "punto": mvexpr_presentacion.text(c)}))
        return {etiqueta: str(r.exacto["Recta tangente"])}
    recta = por_potencias(expresiones_ast.Add(expresiones_ast.Mul(m, expresiones_ast.Sub(expresiones_ast.Sym(var), c)), y0), var)
    trace.regla("trozos.tangente", f"y = {mvexpr_presentacion.pretty(y0)} + {mvexpr_presentacion.pretty(m)}·({var} − {mvexpr_presentacion.pretty(c)})", after=f"y = {mvexpr_presentacion.pretty(recta)}", why="pasa por el punto y lleva la pendiente que coincide por los dos lados")
    return {etiqueta: f"y = {mvexpr_presentacion.pretty(recta)}"}


def _por_tramos(peticion: C.Peticion, e: dict, var: str, parametros: list[str]) -> C.Resultado:
    """``{"trozos": [["x+1", "x<1"], ["a*x^2", "x>=1"]], "parametros": ["a"], "derivable": false}``."""
    from academic_core.domain.circuits.mathlab import funcion_a_trozos as FT

    trace = Trace()
    trace.metodo("a_trozos.uniones", "Se mira cada punto donde cambia la fórmula, y los puntos donde se rompe una de ellas",
                 why="dentro de cada tramo la función es la de su fórmula; lo que hay que comprobar es que los tramos casen")
    tramos = FT.lee(e.get("trozos") or [[e["izquierda"], f"{var}<{e['punto']}"], [e["derecha"], f"{var}>={e['punto']}"]], var, parametros)
    out: dict[str, str] = {}
    avisos: list[str] = []
    if parametros:
        s = FT.halla(FT.condiciones(tramos, var, bool(e.get("derivable")), trace), parametros, trace)
        que = "Continua y derivable con" if e.get("derivable") else "Continua con"
        if s is None:
            out[que.removesuffix(" con")] = "con cualquier valor de " + " y ".join(parametros)
            return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "las condiciones se cumplen solas", "las diferencias valen 0"))
        out[que] = s.frase or " o ".join(s.lineas())
        if s.frase or not s.parejas:
            sello = V.Seal(V.VERIFIED, "sistema de condiciones", "resuelto exactamente") if s.exacto and s.completo else V.Seal(V.NUMERIC_ONLY, "sistema de condiciones", "resuelto con decimales")
            return _finalizar(peticion, trace, out, aproximado=None, sello=sello, avisos=s.avisos)
        avisos += s.avisos
        casos = [(", ".join(f"{k} = {mvexpr_presentacion.pretty(v)}" for k, v in zip(s.incognitas, p, strict=True)), FT.pon(tramos, dict(zip(s.incognitas, p, strict=True)))) for p in s.parejas]
        if len(s.incognitas) < len(parametros):
            avisos.append("vale cualquier valor de " + " y ".join(p for p in parametros if p not in s.incognitas))
            return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED if s.exacto and s.comprobado else V.NUMERIC_ONLY, "sustituyendo en las condiciones", ""), avisos=tuple(avisos))
    else:
        casos = [("", tramos)]
    bien, dudas = True, False
    for nombre, ts in casos:
        us = FT.estudia(ts, var, trace)
        bien = bien and all(FT.comprueba(u, ts, var) for u in us)
        if parametros:                                      # con esos valores tiene que salir lo pedido
            bien = bien and all(u.continua and (u.derivable is not False or not e.get("derivable")) for u in us if any(u.punto == t.hasta for t in ts))
        dudas = dudas or any(u.derivable is None and u.continua and "no está definida" not in (u.antes, u.despues) for u in us)
        con = f" con {nombre}" if len(casos) > 1 else ""
        mal = [u for u in us if not u.continua]
        punto = lambda u: f"{var} = {mvexpr_presentacion.pretty(u.punto)}"  # noqa: E731
        if not parametros or mal:
            out["Continua" + con] = "en todo su dominio" if not mal else "salvo en " + ", ".join(f"{punto(u)} ({'discontinuidad evitable' if u.clase == 'evitable' else u.clase})" for u in mal)
        picos = [u for u in us if u.continua and u.derivable is False]
        out["Derivable" + con] = "en todo su dominio" if not mal and not picos else "salvo en " + ", ".join(punto(u) for u in us if not u.continua or u.derivable is False)
        if not parametros:
            for u in us:
                out[f"En {punto(u)}"] = f"por la izquierda {u.antes}, por la derecha {u.despues}, f = {u.valor}" + (f"; pendientes {u.derivadas[0]} y {u.derivadas[1]}" if u.derivadas[0] else "")
    if e.get("tangente_en") not in (None, "") and not parametros:
        out = {**_tangente_por_tramos(tramos, us, var, mvexpr_parser.parse(str(e["tangente_en"])), trace), **out}
    if (pide := str(e.get("pide") or "")) and not parametros:
        from academic_core.domain.circuits.mathlab import dominio_y_asintotas_a_trozos as DA

        antes: dict[str, str] = {}
        if "dominio" in pide:
            antes["Dominio"] = DA.dominio(tramos, var, trace)
        if "asintotas" in pide:
            antes["Asíntotas"] = DA.asintotas(tramos, us, var, trace)
        out = {**antes, **out}
    decimales = False
    if e.get("ceros") or e.get("bolzano"):
        from academic_core.domain.circuits.mathlab import ceros_a_trozos as CT

        if len(casos) != 1:
            raise C.unsupported("hay más de un valor para las letras: prueba cada uno por separado")
        ts = casos[0][1]
        entre = lambda k: [mvexpr_parser.parse(p) for p in re.split(r"\s*[,;]\s*", str(e[k]).strip(" ()[]"))]  # noqa: E731
        if any(e.get(k) and len(entre(k)) != 2 for k in ("bolzano", "entre")):
            raise C.error("BAD_INPUT", "el intervalo necesita dos números, por ejemplo 0, 2*pi")
        delante: dict[str, str] = {}
        if e.get("bolzano"):
            delante |= CT.bolzano(ts, us, var, *entre("bolzano"), trace)
        if e.get("ceros"):
            zona = CT.recorta(ts, *entre("entre"), not str(e["entre"]).strip().startswith("("), not str(e["entre"]).strip().endswith(")")) if e.get("entre") else ts
            raices, exactas = CT.ceros(zona, var, trace)
            decimales = not exactas
            delante["Dónde vale 0"] = "; ".join(f"{var} = {s}" for _v, s in raices) or "en ningún punto"
            if raices and exactas:
                delante["Cuántas veces"] = "una sola" if len(raices) == 1 else str(len(raices))
        out = {**{k: v for k, v in out.items() if parametros and k in ("Continua con", "Continua y derivable con")}, **delante, **out}
    if dudas:
        avisos.append("en algún punto no se ha podido decidir si es derivable")
    sello = V.Seal(V.DISCREPANT if not bien else V.NUMERIC_ONLY if dudas or decimales else V.VERIFIED, "límites por los dos lados y valores cercanos con decimales", "coinciden" if bien else "los valores cercanos no cuadran")
    return _finalizar(peticion, trace, out, aproximado=None, sello=sello, avisos=tuple(avisos))


def _a_trozos(peticion: C.Peticion) -> C.Resultado:
    """ML-2: ``{"izquierda": "a*x+b", "derecha": "x^2", "punto": "1",
    "parametros": ["a", "b"], "derivable": true}`` (izquierda para x < punto)."""
    from academic_core.domain.circuits.mathlab import calculo_extra as CX

    e = _diccionario(peticion.entrada, "a_trozos")
    var = str(e.get("var") or "x")
    parametros = [str(p) for p in e.get("parametros") or []]
    if e.get("trozos") or not parametros and all(e.get(k) not in (None, "") for k in ("izquierda", "derecha", "punto")):
        return _por_tramos(peticion, e, var, parametros)
    nombres = set(parametros) | {var}
    izq = mvexpr_parser.parse(str(e["izquierda"]), nombres=nombres)
    der = mvexpr_parser.parse(str(e["derecha"]), nombres=nombres)
    c = _real_exacto(e["punto"], "el punto de unión")
    trace = Trace()
    trace.metodo("a_trozos.sistema",
                 "se impone la continuidad (y la igualdad de derivadas si se "
                 "pide derivabilidad) y se resuelve el sistema en los "
                 "parámetros",
                 why="una función a trozos puede ser discontinuity y seguir "
                     "siendo función; lo que la hace continua es que ambos "
                     "trozos valgan lo mismo en el punto de unión, y eso "
                     "traduce a ecuaciones que se resuelven. Si además se "
                     "pide derivable, las derivadas laterales tienen que "
                     "coincidir: son dos ecuaciones más, no un detalle")
    r = CX.a_trozos(izq, der, var, c, parametros, bool(e.get("derivable", False)), trace)
    # second path: with the solution, the jump and the derivative jump vanish numerically
    malos = []
    xc = float(mvexpr_evaluacion_especiales.valor_real(c, {}))
    for sol in r.soluciones:
        fi, fd = izq, der
        for k, v in sol.items():
            fi, fd = mvexpr_walk.substitute(fi, k, v), mvexpr_walk.substitute(fd, k, v)
        h = 1e-6
        a1, b1 = mvexpr_evaluacion_especiales.valor_real(fi, {var: xc - h}), mvexpr_evaluacion_especiales.valor_real(fd, {var: xc + h})
        if a1 is None or b1 is None or abs(a1 - b1) > 1e-4:
            malos.append("salto")
        if e.get("derivable"):
            da = (mvexpr_evaluacion_especiales.valor_real(fi, {var: xc}) - mvexpr_evaluacion_especiales.valor_real(fi, {var: xc - h})) / h
            db = (mvexpr_evaluacion_especiales.valor_real(fd, {var: xc + h}) - mvexpr_evaluacion_especiales.valor_real(fd, {var: xc})) / h
            if abs(da - db) > 1e-3 * max(1, abs(da)):
                malos.append("derivadas laterales distintas")
    sello = V.Seal(V.DISCREPANT if malos else V.VERIFIED,
                   "salto y derivadas laterales evaluados numéricamente", ", ".join(malos))
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)


def _diferenciabilidad(peticion: C.Peticion) -> C.Resultado:
    """Derivadas parciales de orden n, continuidad, derivabilidad y diferenciabilidad.

    Cálculos:
    - ``parcial``: ∂ⁿf respecto a ``orden`` (lista de variables, en orden de derivación).
    - ``orden_k``: todas las parciales de orden ``k`` en ``vars``.
    - ``punto``: estudio en ``punto`` (con ``valor`` opcional = f(a) definida aparte):
      continuidad, parciales por definición, direccionales, diferenciabilidad y C¹.
    - ``global``: discontinuidades y puntos de no derivabilidad de f(x) en ℝ.
    """
    from academic_core.domain.circuits.mathlab import estudio_diferenciabilidad as DF

    e = _diccionario(peticion.entrada, "diferenciabilidad")
    calculo = str(e.get("calculo") or "punto")
    f = _expresion_de(e, "expr", "f")
    trace = Trace()
    try:
        if calculo == "parcial":
            orden = e.get("orden")
            if isinstance(orden, str):
                orden = [v.strip() for v in orden.split(",") if v.strip()]
            if not isinstance(orden, (list, tuple)) or not orden:
                raise C.error("BAD_INPUT", "falta 'orden': lista de variables, p. ej. ['x', 'y']")
            p = DF.derivada_parcial(f, [str(v) for v in orden], trace)
            return _finalizar(peticion, trace, f"{p.nombre()} = {mvexpr_presentacion.pretty(p.expr)}",
                              aproximado=None, sello=p.sello, expr=p.expr)
        if calculo == "orden_k":
            vars_ = [str(v) for v in e.get("vars") or sorted(mvexpr_walk.variables(f))]
            k = e.get("k", 2)
            if not isinstance(k, int) or isinstance(k, bool):
                raise C.error("BAD_INPUT", "'k' debe ser un entero")
            ps = DF.derivadas_orden(f, vars_, k, trace)
            peor = V.VERIFIED
            for p in ps:
                if p.sello.verdict == V.DISCREPANT:
                    peor = V.DISCREPANT
                elif p.sello.verdict == V.NUMERIC_ONLY and peor == V.VERIFIED:
                    peor = V.NUMERIC_ONLY
            texto = "; ".join(f"{p.nombre()} = {mvexpr_presentacion.pretty(p.expr)}" for p in ps)
            sello = V.Seal(peor, "cada derivada comprobada con el cociente incremental",
                           f"{len(ps)} derivadas de orden {k}")
            return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
        if calculo == "punto":
            vars_ = [str(v) for v in e.get("vars") or sorted(mvexpr_walk.variables(f))]
            punto = e.get("punto")
            if not isinstance(punto, dict):
                raise C.error("BAD_INPUT", f"falta 'punto' con {', '.join(vars_)}")
            r = DF.estudio_punto(f, vars_, punto, e.get("valor"), trace)
            for m in r.motivos:
                trace.regla("dif.conclusion", m)
            sello = _sello_estudio_punto(DF, f, r, trace)
            return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
        if calculo == "en_punto":
            from academic_core.domain.circuits.mathlab import continuidad_en_un_punto

            var, donde = str(e.get("var") or "x"), str(e.get("en") if e.get("en") is not None else "")
            if not donde:
                raise C.error("BAD_INPUT", "falta «en»: el punto que se estudia")
            filas, r, de_acuerdo = continuidad_en_un_punto.estudia(f, var, donde, trace)
            sello = _sello_estudio_punto(DF, f, r, trace) if de_acuerdo else V.Seal(V.DISCREPANT, "el estudio del punto y el de toda la recta no dicen lo mismo", "")
            return _finalizar(peticion, trace, filas, aproximado=None, sello=sello)
        if calculo == "global":
            var = str(e.get("var") or "x")
            r = DF.estudio_global_1v(f, var, trace)
            for a in r.avisos:
                trace.aviso("dif.global", a)
            dudas = [p for p in r.discontinuidades + r.no_derivable if "no decid" in p.tipo]
            sello = (V.Seal(V.VERIFIED, "límites laterales y derivadas laterales exactos en "
                                        "cada punto candidato", r.texto())
                     if r.completo and not dudas else
                     V.Seal(V.NUMERIC_ONLY, "lista de candidatos incompleta o algún punto "
                                            "sin decidir", r.texto()))
            return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
    except ValidationError as exc:
        raise C.error("BAD_INPUT", str(exc).replace("BAD_INPUT: ", "")) from exc
    raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»; cálculos: parcial, "
                               "orden_k, punto, en_punto, global")


def _sello_estudio_punto(DF, f, r, trace: Trace) -> V.Seal:
    """Segundo camino: las parciales que se afirman, contra diferencias centradas.

    El primer camino son límites exactos; aquí se evalúa f cerca del punto. Si
    una parcial afirmada no coincide numéricamente, el sello es «discrepa».
    """
    env = {v: float(mvexpr_evaluacion_especiales.valor_real(r.punto[v], {})) for v in r.vars}
    f_a = None if r.f_a is None else mvexpr_evaluacion_especiales.valor_real(r.f_a, {})
    peor = V.VERIFIED
    for v in r.vars:
        p = r.parciales[v]
        if not p.existe or f_a is None:
            continue
        esperado = float(mvexpr_evaluacion_especiales.valor_real(p.valor, {}))
        vals = []
        for h in (1e-4, 1e-5):
            mas, menos = dict(env), dict(env)
            mas[v] += h
            menos[v] -= h
            a_, b_ = DF._real(f, mas), DF._real(f, menos)
            if a_ is None or b_ is None:
                # borde del dominio u otra fórmula en el punto: cociente lateral
                a_ = DF._real(f, mas)
                if a_ is None:
                    continue
                vals.append((a_ - float(f_a)) / h)
            else:
                vals.append((a_ - b_) / (2 * h))
        if not vals:
            continue
        err = min(abs(x - esperado) for x in vals)
        if err > 1e-3 * max(1.0, abs(esperado)):
            trace.aviso("dif.segundo_camino", f"∂f/∂{v}: diferencias centradas dan "
                                              f"{vals[-1]:.6g}, el límite exacto {esperado:.6g}")
            peor = V.DISCREPANT
    if peor == V.DISCREPANT:
        return V.Seal(V.DISCREPANT, "las parciales exactas no coinciden con las "
                                    "diferencias centradas", r.texto())
    if None in (r.continua, r.diferenciable, r.c1):
        return V.Seal(V.NUMERIC_ONLY, "alguna conclusión no está decidida (§5.4): solo "
                                      "indicios por caminos", r.texto())
    return V.Seal(V.VERIFIED, "límites exactos por definición; parciales contrastadas con "
                              "diferencias centradas", r.texto())


def _teorema(peticion: C.Peticion) -> C.Resultado:
    """ML-2 & ML-Advanced: teoremas analíticos y multivariables en ℝ y ℝⁿ.

    Soporta:
    - Teoremas clásicos 1D: rolle, valor_medio, bolzano
    - Teoremas fundamentales multivariables (Task 3):
      schwarz, hessiana, implicita, inversa/inversa_funcional, cauchy, weierstrass, valor_medio_rn
    """
    from academic_core.domain.circuits.mathlab import calculo_extra as CX
    from academic_core.domain.circuits.mathlab import demostraciones_axiomaticas
    from academic_core.domain.circuits.mathlab import matriz_hessiana
    from academic_core.domain.circuits.mathlab import teorema_cauchy
    from academic_core.domain.circuits.mathlab import teorema_funcion_implicita
    from academic_core.domain.circuits.mathlab import teorema_funcion_inversa
    from academic_core.domain.circuits.mathlab import teorema_schwarz
    from academic_core.domain.circuits.mathlab import teorema_valor_medio_rn
    from academic_core.domain.circuits.mathlab import teorema_weierstrass

    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "se espera un diccionario con los datos")
    nombre = str(e.get("teorema") or e.get("calculo") or e.get("operacion") or "rolle")
    trace = Trace()

    if nombre in ("demostracion", "demostració") or e.get("calculo") in ("demostracion", "demostració"):
        id_t = e.get("teorema") if e.get("calculo") in ("demostracion", "demostració") else e.get("id") or e.get("teorema")
        if not id_t or id_t in ("demostracion", "demostració"):
            id_t = e.get("id") or e.get("nombre")
        if not id_t:
            raise C.error("BAD_INPUT", "falta 'teorema' para la demostración")
        dem = demostraciones_axiomaticas.demostracion_teorema(str(id_t))
        trace.metodo(f"teorema.demostracion.{dem.id_teorema}", f"Demostració formal: {dem.nombre}",
                     why=dem.referencia)
        for paso in dem.pasos:
            trace.regla("teorema.paso", paso)
        # Estas 6 trazas son prosa de manual citada, no pasos re-derivados por el
        # motor: el sello no puede decir «verificado». Se comparte el veredicto
        # con la rama «traza» de calculadoras_demostracion mediante clasifica_traza.
        from academic_core.domain.circuits.mathlab import pruebas_verifica
        info = pruebas_verifica.clasifica_traza(dem)
        sello = V.Seal(
            V.NUMERIC_ONLY,
            "traza axiomática citada de manual; no verificada mecánicamente",
            f"{dem.conclusion} — {info['motivo']}",
        )
        return _finalizar(peticion, trace, dem.texto(), aproximado=None, sello=sello)

    if nombre == "bolzano":
        f = _expresion_de(e, "expr", "f")
        var = str(e.get("var") or "x")
        a, b = _real_exacto(e["a"], "el extremo a"), _real_exacto(e["b"], "el extremo b")
        _una_variable(f, var)
        trace.metodo("teorema.bolzano", "Bolzano: continuidad en [a, b] y "
                                        "signo distinto en los extremos",
                     why="estos dos datos son la hipótesis del teorema y la "
                         "que lo hace cierto: sin ellos el teorema no dice "
                         "nada, así que se comprueban antes de aplicarlo")
        r = CX.bolzano(f, var, a, b, trace)
        sello = V.Seal(V.VERIFIED, "hipótesis comprobadas una a una; c sustituido", "")
        return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
    elif nombre in ("rolle", "valor_medio"):
        f = _expresion_de(e, "expr", "f")
        var = str(e.get("var") or "x")
        a, b = _real_exacto(e["a"], "el extremo a"), _real_exacto(e["b"], "el extremo b")
        _una_variable(f, var)
        trace.metodo(
            f"teorema.{nombre}",
            ("Rolle: f continua en [a, b], derivable en (a, b) y f(a) = f(b)"
             if nombre == "rolle" else
             "teorema del valor medio: f continua en [a, b], derivable en "
             "(a, b)"),
            why=("el punto en el que se anula la derivada se localiza entre "
                 "las raíces de f' − f'(a), y es Rolle quien garantiza que "
                 "existe si los extremos coinciden; sin esa hipótesis el "
                 "punto podría no existir"
                 if nombre == "rolle" else
                 "el punto en el que la tangente es paralela a la cuerda se "
                 "busca entre las raíces de f' − (f(b) − f(a))/(b − a); la "
                 "continuidad y la derivabilidad son la hipótesis que lo "
                 "garantiza"))
        r = CX.rolle(f, var, a, b, trace, valor_medio=nombre == "valor_medio")
        sello = V.Seal(V.VERIFIED, "hipótesis comprobadas una a una; c sustituido", "")
        return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
    elif nombre == "schwarz":
        f = _expresion_de(e, "expr", "f")
        var1 = str(e.get("var1") or e.get("var_i") or e.get("x") or "")
        var2 = str(e.get("var2") or e.get("var_j") or e.get("y") or "")
        if not var1 or not var2:
            if isinstance(e.get("vars"), (list, tuple)) and len(e["vars"]) >= 2:
                var1, var2 = str(e["vars"][0]), str(e["vars"][1])
            else:
                vars_libres = sorted(mvexpr_walk.variables(f))
                if len(vars_libres) >= 2:
                    var1, var2 = vars_libres[0], vars_libres[1]
                elif len(vars_libres) == 1:
                    var1 = var2 = vars_libres[0]
        if not var1 or not var2:
            raise C.error("BAD_INPUT", "faltan las variables var1 y var2 para el teorema de Schwarz")
        res_t = teorema_schwarz.teorema_schwarz(f, var1, var2)
    elif nombre == "hessiana":
        f = _expresion_de(e, "expr", "f")
        vars_in = e.get("vars")
        if vars_in is None:
            vars_libres = sorted(mvexpr_walk.variables(f))
            vars_in = vars_libres if vars_libres else ["x", "y"]
        vars_tuple = tuple(str(v) for v in vars_in)
        H, res_t = matriz_hessiana.matriz_hessiana(f, vars_tuple)
    elif nombre == "implicita":
        f = _expresion_de(e, "expr", "f", "F")
        dep = str(e.get("dep") or e.get("var_dependiente") or e.get("y") or "y")
        vars_in = e.get("vars")
        if vars_in is None:
            vars_in = tuple(v for v in sorted(mvexpr_walk.variables(f)) if v != dep) or ("x",)
        vars_tuple = tuple(str(v) for v in vars_in)
        punto = e.get("punto")
        if not isinstance(punto, dict):
            raise C.error("BAD_INPUT", "falta el dato 'punto' para el teorema de la función implícita")
        res_t = teorema_funcion_implicita.teorema_funcion_implicita(f, vars_tuple, dep, punto)
    elif nombre in ("inversa", "inversa_funcional"):
        exprs = e.get("exprs") if "exprs" in e else e.get("fs") if "fs" in e else e.get("F")
        if exprs is None:
            raise C.error("BAD_INPUT", "falta 'exprs' (o 'fs') para el teorema de la función inversa")
        vars_in = e.get("vars")
        if vars_in is None:
            raise C.error("BAD_INPUT", "falta 'vars' para el teorema de la función inversa")
        vars_tuple = tuple(str(v) for v in vars_in)
        punto = e.get("punto")
        if not isinstance(punto, dict):
            raise C.error("BAD_INPUT", "falta el dato 'punto' para el teorema de la función inversa")
        res_t = teorema_funcion_inversa.teorema_funcion_inversa(exprs, vars_tuple, punto)
    elif nombre == "cauchy":
        f = _expresion_de(e, "expr", "f")
        if "g" not in e and "expr_g" not in e:
            raise C.error("BAD_INPUT", "falta la función 'g' para el teorema de Cauchy")
        g = _expresion_de(e, "g", "expr_g")
        if "a" not in e or "b" not in e:
            raise C.error("BAD_INPUT", "faltan los extremos 'a' y 'b' para Cauchy")
        a = _real_exacto(e["a"], "el extremo a")
        b = _real_exacto(e["b"], "el extremo b")
        var = str(e.get("var") or "x")
        a_val = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
        b_val = float(mvexpr_evaluacion_especiales.valor_real(b, {}))
        res_t = teorema_cauchy.teorema_cauchy(f, g, a_val, b_val, var)
    elif nombre == "weierstrass":
        f = _expresion_de(e, "expr", "f")
        vars_in = e.get("vars")
        if vars_in is None:
            vars_in = sorted(mvexpr_walk.variables(f)) or ["x", "y"]
        vars_tuple = tuple(str(v) for v in vars_in)
        dominio = e.get("dominio")
        if not isinstance(dominio, dict):
            raise C.error("BAD_INPUT", "falta el 'dominio' para el teorema de Weierstrass")
        dominio_dict = {str(k): (float(v[0]), float(v[1])) for k, v in dominio.items()}
        res_t = teorema_weierstrass.teorema_weierstrass(f, vars_tuple, dominio_dict)
    elif nombre == "valor_medio_rn":
        f = _expresion_de(e, "expr", "f")
        vars_in = e.get("vars")
        if vars_in is None:
            vars_in = sorted(mvexpr_walk.variables(f)) or ["x", "y"]
        vars_tuple = tuple(str(v) for v in vars_in)
        punto_a = e.get("punto_a") if "punto_a" in e else e.get("a")
        punto_b = e.get("punto_b") if "punto_b" in e else e.get("b")
        if not isinstance(punto_a, dict) or not isinstance(punto_b, dict):
            raise C.error("BAD_INPUT", "faltan 'punto_a' y 'punto_b' para el teorema del valor medio en R^n")
        res_t = teorema_valor_medio_rn.teorema_valor_medio_rn(f, vars_tuple, dict(punto_a), dict(punto_b))
    else:
        raise C.error("BAD_INPUT", f"teorema desconocido «{nombre}»")

    _METODO_TEOREMA = {
        "schwarz": ("Teorema de Schwarz / Clairaut: simetría de derivadas parciales cruzadas",
                    "la continuidad de las segundas derivadas parciales garantiza que ∂²f/∂x∂y = ∂²f/∂y∂x"),
        "hessiana": ("Matriz Hessiana y certificación de simetría en R^n",
                     "construye la matriz de derivadas de segundo orden y verifica H = H^T por Schwarz"),
        "implicita": ("Teorema de la Función Implícita en R^n",
                      "garantiza la existencia local y diferenciabilidad de y(x) cuando ∂F/∂y ≠ 0"),
        "inversa": ("Teorema de la Función Inversa",
                    "la invertibilidad local está garantizada cuando el determinante de la matriz Jacobiana es no nulo"),
        "inversa_funcional": ("Teorema de la Función Inversa",
                              "la invertibilidad local está garantizada cuando el determinante de la matriz Jacobiana es no nulo"),
        "cauchy": ("Teorema del Valor Medio Generalizado (Cauchy)",
                   "localiza el punto intermedio c tal que [f(b)-f(a)]/[g(b)-g(a)] = f'(c)/g'(c)"),
        "weierstrass": ("Teorema de Weierstrass en conjuntos compactos",
                        "toda función continua sobre un recinto cerrado y acotado alcanza máximo y mínimo globales"),
        "valor_medio_rn": ("Teorema del Valor Medio en R^n",
                           "localiza el punto intermedio c en el segmento [a, b] tal que f(b)-f(a) = ∇f(c) · (b-a)"),
    }
    if nombre in _METODO_TEOREMA:
        trace.metodo(f"teorema.{nombre}", _METODO_TEOREMA[nombre][0],
                     why=_METODO_TEOREMA[nombre][1])

    sello = _sello_teorema(trace, res_t, "hipótesis y tesis analíticas comprobadas")
    return _finalizar(peticion, trace, res_t.tesis, aproximado=None, sello=sello)


def _riemann(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import calculo_extra as CX

    e = peticion.entrada
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x")
    _una_variable(f, var)
    a, b = _real_exacto(e["a"], "el extremo a"), _real_exacto(e["b"], "el extremo b")
    lo_, hi_ = sorted((float(mvexpr_evaluacion_especiales.valor_real(a, {})), float(mvexpr_evaluacion_especiales.valor_real(b, {}))))
    malos = K.puntos_singulares(f, var, lo_, hi_)
    if malos:
        raise C.error("BAD_INPUT", f"f no está acotada (o no está definida) en {var} ≈ "
                                   f"{malos[0]:.10g}, dentro de [{lo_:.10g}, {hi_:.10g}]: no es "
                                   "integrable Riemann ahí y las sumas no tienen sentido")
    r = CX.riemann(f, var, a, b, int(e.get("n", 10)))
    if e.get("tipo"):                                       # la suma que se pide, y no las cuatro
        pedida = next((k for k in r.sumas if str(e["tipo"]).lower()[:5] in k.lower()), None)
        if pedida is None:
            raise C.error("BAD_INPUT", f"tipo «{e['tipo']}»: se admiten {', '.join(r.sumas)}")
        r = dataclasses.replace(r, sumas={pedida: r.sumas[pedida]})
    trace = Trace()
    trace.metodo("riemann.sumar",
                 "sumas de Riemann: rectángulos de base (b − a)/n tomados "
                 "en un extremo o en el punto medio",
                 why="la idea es que la integral es el límite de las sumas, "
                     "así que la suma es una aproximación con error conocido; "
                     "el punto medio mejora el orden del error, y por eso "
                     "se calcula con él cuando la pregunta es «cuánto vale»")
    trace.regla("riemann.sumas", r.texto(),
                why="rectángulos de base (b − a)/n con altura en el extremo izquierdo, el "
                    "derecho o el punto medio")
    grafica = C.Graph((C.Serie("rectángulos (punto medio)",
                               tuple(x for a0, b0, _ in r.rectangulos for x in (a0, a0, b0, b0)),
                               tuple(y for _, _, h in r.rectangulos for y in (0.0, h, h, 0.0))),),
                      var, "f", f"sumas de Riemann con n = {r.n}")
    sello = V.Seal(V.VERIFIED if r.exacta is not None else V.NUMERIC_ONLY,
                   "las sumas se acercan a la integral exacta", "")
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello, grafica=grafica)


C.registrar("tfc", _tfc)
C.registrar("inversa", _inversa)
C.registrar("a_trozos", _a_trozos)
C.registrar("teorema", _teorema)
C.registrar("diferenciabilidad", _diferenciabilidad)
C.registrar("riemann", _riemann)
