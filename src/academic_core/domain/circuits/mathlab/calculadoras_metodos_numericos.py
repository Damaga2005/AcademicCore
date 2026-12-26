# SPDX-License-Identifier: MIT
"""Calculadoras de metodo_numerico, primitiva y aplicacion_integral, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_metodos_numericos.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: primitiva, metodo_numerico, aplicacion_integral.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _expr,
    _expresion_de,
    _finalizar,
    _primitiva_por_metodo,
    _real_exacto,
    _una_variable,
)
from academic_core.domain.circuits.mathlab.calculadoras_integrales import (
    _grafica_primitiva,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def _metodo_numerico(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T12): ``{"metodo": "biseccion"|"newton"|"punto_fijo"|"trapecios"|"simpson"|
    "interpolacion", ...}``."""
    from academic_core.domain.circuits.mathlab import calculo_extra as CX

    e = _diccionario(peticion.entrada, "metodo_numerico")
    metodo = str(e.get("metodo"))
    trace = Trace()
    if metodo == "interpolacion":
        trace.metodo("metodo_numerico.interpolacion",
                     "Lagrange: el polinomio que pasa por todos los puntos",
                     why="con n+1 puntos hay un único polinomio de grado n "
                         "que pasa por ellos, y la forma de Lagrange lo da sin "
                         "resolver un sistema; por eso se prefiere a la "
                         "forma de Vandermonde, que sí hay que resolver")
        p = CX.lagrange(e["puntos"])
        ok = all(abs(mvexpr_evaluacion_especiales.valor_real(p, {"x": float(Fraction(str(x)))}) - float(Fraction(str(y))))
                 < 1e-12 for x, y in e["puntos"])
        sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT, "pasa por todos los puntos", "")
        return _finalizar(peticion, trace, f"P(x) = {mvexpr_presentacion.text(p)}", aproximado=None, sello=sello)
    f = _expresion_de(e, "expr", "f", "g")
    var = str(e.get("var") or "x")
    if metodo == "biseccion":
        trace.metodo("metodo_numerico.biseccion",
                     "bisección: se parte el intervalo por la mitad",
                     why="solo necesita que el signo cambie en los extremos, "
                         "así que funciona con cualquier continua y no exige "
                         "derivada; además acota el error a la mitad en cada "
                         "paso, garantía que Newton no da")
        r = CX.biseccion(f, var, float(e["a"]), float(e["b"]), float(e.get("tol", 1e-8)))
    elif metodo == "newton":
        trace.metodo("metodo_numerico.newton",
                     "Newton-Raphson: x − f(x)/f'(x)",
                     why="es cuadráticamente convergente cuando f' no se "
                         "anula cerca de la raíz, así que llega antes que la "
                         "bisección; a cambio exige derivada y un inicio "
                         "razonable, y si f' se anula el paso no está "
                         "definido: por eso se avisa en vez de continuar")
        r = CX.newton(f, var, float(e["x0"]))
    elif metodo == "punto_fijo":
        trace.metodo("metodo_numerico.punto_fijo",
                     "punto fijo: x ← g(x), con |g'(x)| < 1 en la raíz",
                     why="solo converge si la derivada de g tiene módulo "
                         "menor que uno; esa condición se comprueba y se avisa "
                         "porque fuera de ella el método diverge en lugar de "
                         "fallar despacio")
        r = CX.punto_fijo(f, var, float(e["x0"]), float(e["a"]), float(e["b"]))
    elif metodo in ("trapecios", "simpson"):
        trace.metodo(
            f"metodo_numerico.{metodo}",
            ("trapecios: regla del trapecio" if metodo == "trapecios"
             else "Simpson: pesos 1, 4, 2, 4, …, 1"),
            why=("se integra f linearizando cada tramo, con error de orden "
                 "h²; simple y siempre aplicable, que es lo que se busca "
                 "cuando f no tiene primitiva conocida"
                 if metodo == "trapecios" else
                 "se ajusta una parábola por cada par de tramos, lo que sube "
                 "el error a h⁴ con los mismos datos: por eso se elige antes "
                 "que trapecios si f es suave"))
        r = CX.cuadratura(f, var, _expr(str(e["a"])), _expr(str(e["b"])), int(e.get("n", 10)),
                          metodo)
    else:
        raise C.error("BAD_INPUT", "metodo = biseccion | newton | punto_fijo | trapecios | "
                                   "simpson | interpolacion")
    for fila in r.filas[:60]:
        trace.regla(f"{metodo}.paso", " | ".join(f"{v:.10g}" if isinstance(v, float) else str(v)
                                                  for v in fila))
    sello = V.Seal(V.NUMERIC_ONLY, f"método numérico ({r.metodo})", r.nota)
    return _finalizar(peticion, trace, r.texto(), aproximado=r.resultado, sello=sello)




def _primitiva_metodo_op(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T8): ``{"expr": "(x+3)/(x^2-3*x+2)", "metodo": "fracciones_simples"|"sustitucion"}``."""
    from academic_core.domain.circuits.mathlab import primitivas_sustitucion

    e = peticion.entrada
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x")
    trace = Trace()
    if e.get("datos"):
        return _desde_la_derivada(peticion, f, var, str(e["datos"]), trace)
    from academic_core.domain.circuits.mathlab import primitivas_con_letras

    metodo = str(e.get("metodo") or "auto")
    tabla = primitivas_con_letras.directa(f, var, trace) if metodo == "auto" else None
    if tabla is None:
        try:
            F = _primitiva_por_metodo(f, var, metodo, trace)
            tabla = F, primitivas_con_letras.divisores(F, var)
            if metodo == "auto" and mvexpr_walk.variables(f) - {var}:
                from academic_core.domain.circuits.mathlab import racionales_con_letras

                otra = racionales_con_letras.integra(f, var)
                if otra is not None and len(mvexpr_presentacion.pretty(otra[0])) < len(mvexpr_presentacion.pretty(F)):
                    trace.regla("primitiva.simples", "Escrita en fracciones simples", after=mvexpr_presentacion.pretty(otra[0]), why="es la misma, salvo una constante, y más corta")
                    tabla = otra[0], tuple(otra[1])
        except UnsupportedError:
            tabla = primitivas_con_letras.primitiva(f, var, trace) if metodo == "auto" else None
            if tabla is None:
                raise
    F, avisos = tabla
    F = primitivas_sustitucion.sin_constante(primitivas_sustitucion.sin_raiz_del_cuadrado(F, f, var), var)
    ok, detalle = primitivas_sustitucion.comprueba(F, f, var)
    trace.verificacion("primitiva.derivada", detalle)
    sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT if "falla" in detalle else V.NUMERIC_ONLY, "derivando la primitiva", detalle)
    grafica = _grafica_primitiva(f, F, var) if F is not None else None
    return _finalizar(peticion, trace, F, aproximado=None, sello=sello, grafica=grafica, avisos=avisos)


def _desde_la_derivada(peticion: C.Peticion, f: expresiones_ast.Expr, var: str, datos: str, trace: Trace) -> C.Resultado:
    """``{"expr": "6x", "datos": "f(0) = 1; f'(0) = 2", "orden": 2}``: la función que tiene esa derivada y cumple los datos."""
    from academic_core.domain.circuits.mathlab import valores_de_una_letra

    leidos = []
    for d in (q.strip() for q in datos.replace("′", "'").replace("″", "''").split(";")):
        m = re.fullmatch(r"[a-zA-Z]('{0,3})\(([^()]+)\)\s*=\s*(.+)", d)
        if not m:
            raise C.error("BAD_INPUT", f"no se entiende el dato «{d}»: vale «f(0) = 2» o «f'(1) = 3»")
        leidos.append((len(m[1]), _expr(m[2]), _expr(m[3])))
    F = valores_de_una_letra.desde_la_derivada(f, var, int(e_orden) if str(e_orden := peticion.entrada.get("orden") or 1).isdigit() else 1, leidos, trace)
    casos = C.calcular(C.Peticion("primitiva", {"expr": mvexpr_presentacion.text(f), "var": var})).avisos if mvexpr_walk.variables(f) - {var} else ()      # «si λ ≠ 0»
    return _finalizar(peticion, trace, {f"f({var})": mvexpr_presentacion.pretty(F)}, aproximado=None, avisos=casos, sello=V.Seal(V.VERIFIED, "derivando la función y poniendo los datos", ""), grafica=_grafica_primitiva(f, F, var) if str(e_orden) == "1" else None)


def _recinto(f: expresiones_ast.Expr, g: expresiones_ast.Expr, var: str, a: float, b: float, n: int) -> tuple[C.Serie, ...]:
    """El contorno de lo que queda entre las dos curvas, de extremo a extremo; con un hueco dentro, nada."""
    xs = [a + (b - a) * k / n for k in range(n + 1)]
    ida, vuelta = ([mvexpr_evaluacion_especiales.valor_real(h, {var: x}) for x in xs] for h in (f, g))
    if any(v is None or not math.isfinite(v) for v in ida + vuelta):
        return ()
    return (C.Serie("Área", (*xs, *reversed(xs)), (*map(float, ida), *map(float, reversed(vuelta)))),)


def _grafica_area_entre(f: expresiones_ast.Expr, g: expresiones_ast.Expr, var: str, a, b, n_puntos: int = 120) -> C.Graph | None:
    try:
        xa, xb = float(mvexpr_evaluacion_especiales.valor_real(a, {})), float(mvexpr_evaluacion_especiales.valor_real(b, {}))
        x_min, x_max = min(xa, xb), max(xa, xb)
        margin = max((x_max - x_min) * 0.15, 0.5)
        x_start, x_end = x_min - margin, x_max + margin
        paso = (x_end - x_start) / (n_puntos - 1)
        xs, ys_f, ys_g = [], [], []
        for k in range(n_puntos):
            x = x_start + k * paso
            xs.append(x)
            vf = mvexpr_evaluacion_especiales.valor_real(f, {var: x})
            vg = mvexpr_evaluacion_especiales.valor_real(g, {var: x})
            ys_f.append(float("nan") if vf is None or vf != vf else float(vf))
            ys_g.append(float("nan") if vg is None or vg != vg else float(vg))
        return C.Graph(
            series=(
                C.Serie(f"f({var}) = {mvexpr_presentacion.pretty(f)}", tuple(xs), tuple(ys_f)),
                C.Serie(f"g({var}) = {mvexpr_presentacion.pretty(g)}", tuple(xs), tuple(ys_g)),
            ),
            zonas=_recinto(f, g, var, x_min, x_max, n_puntos),
            x_label=var,
            y_label="y",
            description=f"Área entre {mvexpr_presentacion.pretty(f)} y {mvexpr_presentacion.pretty(g)} en el intervalo [{mvexpr_presentacion.text(a)}, {mvexpr_presentacion.text(b)}]",
        )
    except Exception:
        return None


def _cortes(f, g, var: str, trace: Trace):
    """Entre qué puntos encierran área dos curvas: el primero y el último donde se cortan."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    r = RZ.ceros(expresiones_ast.Sub(f, g), var)
    if not r.completo or len(r.raices) < 2:
        raise C.error("BAD_INPUT", "las dos curvas no se cortan en dos puntos que se puedan hallar: di entre qué valores va el área")
    puntos = [mvexpr_presentacion.pretty(p.valor) for p in r.raices]
    trace.regla("aplicacion_integral.cortes", f"Se cortan en {var} = {', '.join(puntos)}: el área va del primero al último")
    return r.raices[0].valor, r.raices[-1].valor


def _valor_medio(peticion: C.Peticion, f, var: str, a, b, eficaz: bool) -> C.Resultado | None:
    from academic_core.domain.circuits.mathlab import valor_medio as VM

    trace = Trace()
    trace.metodo("valor_medio.definicion", "valor eficaz: la raíz del valor medio del cuadrado" if eficaz else "valor medio: la integral partida por lo que mide el intervalo",
                 why="es la altura del rectángulo que tiene la misma área" if not eficaz else "es el valor continuo que daría la misma potencia en una resistencia")
    try:
        r = VM.calcula(f, var, a, b, eficaz, trace, peticion)
    except UnsupportedError:
        r = None
    if r is None:
        return None
    bien = VM.comprueba(f, var, a, b, eficaz, r[0])
    trace.verificacion("valor_medio.cuadratura", "midiendo el área con otro método sale lo mismo" if bien else "midiendo el área con otro método no sale lo mismo")
    return _finalizar(peticion, trace, r[0], aproximado=None if mvexpr_walk.variables(r[0]) else mvexpr_evaluacion_especiales.valor_real(r[0], {}), avisos=r[1],
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "midiendo el área con otra cuadratura", ""))


def _aplicacion_integral(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T9): ``{"tipo": "area"|"volumen"|"longitud", "f": ..., "g": ..., "a", "b",
    "eje": "x"|"y"}``."""
    from academic_core.domain.circuits.mathlab import calculo_extra as CX

    e = _diccionario(peticion.entrada, "aplicacion_integral")
    tipo = str(e.get("tipo", "area"))
    f = _expresion_de(e, "f", "expr")
    var = str(e.get("var") or "x")
    trace = Trace()
    if tipo == "valor_de_la_letra":
        from academic_core.domain.circuits.mathlab import valores_de_una_letra

        letra = str(e.get("letra") or "a")
        sale = valores_de_una_letra.integral(f, var, _expr(str(e["a"])), _expr(str(e["b"])), _expr(str(e["valor"])), letra, trace)
        return _finalizar(peticion, trace, [f"{letra} = {t}" for t, _v in sale] or f"Ningún valor de {letra}", aproximado=sale[0][1] if len(sale) == 1 else None, sello=V.Seal(V.VERIFIED, "la integral medida con cada valor" if sale else "la ecuación de la letra no tiene solución", ""))
    if tipo == "area_con_letra":                                # {"tipo": "area_con_letra", "f": "a*x^2", "g": "x", "valor": 6, "letra": "a"}
        from academic_core.domain.circuits.mathlab import area_con_letra

        letra = str(e.get("letra") or "a")
        sale = area_con_letra.halla(f, _expr(str(e.get("g") or "0")), var, _expr(str(e["valor"])), letra, trace, positiva=bool(e.get("positiva")))
        return _finalizar(peticion, trace, [f"{letra} = {t}" for t, _v in sale] or f"Ningún valor de {letra}", aproximado=sale[0][1] if len(sale) == 1 else None, sello=V.Seal(V.VERIFIED, "el área medida con cada valor" if sale else "la ecuación no tiene solución", ""))
    if tipo == "longitud_polar":
        from academic_core.domain.circuits.mathlab import area_en_polares

        a_, b_ = (None if e.get(k) in (None, "") else _expr(str(e[k])) for k in ("a", "b"))
        largo, v, avisos = area_en_polares.longitud(f, var, a_, b_, trace)
        sello = V.Seal(V.VERIFIED, "sumando trocitos de curva", "") if largo is not None else V.Seal(V.NUMERIC_ONLY, "Simpson con 2880 trozos", "sin forma exacta")
        return _finalizar(peticion, trace, {"Longitud": mvexpr_presentacion.pretty(largo) if largo is not None else f"≈ {v:.8g}".replace(".", ",")}, aproximado=v, avisos=avisos, sello=sello, grafica=area_en_polares.dibujo(f, var, a_, b_, False))
    if tipo in ("area_polar", "area_polar_cuadrado"):           # {"tipo": "area_polar", "f": "1+cos(t)", "var": "t"}: r, o r² en el segundo
        from academic_core.domain.circuits.mathlab import area_en_polares

        a_, b_ = (None if e.get(k) in (None, "") else _expr(str(e[k])) for k in ("a", "b"))
        area, v, avisos = area_en_polares.calcula(f, var, a_, b_, tipo.endswith("cuadrado"), trace)
        return _finalizar(peticion, trace, {"Área": mvexpr_presentacion.pretty(area)}, aproximado=v, avisos=avisos, sello=V.Seal(V.VERIFIED, "midiendo hasta dónde llega la curva en cada dirección", ""), grafica=area_en_polares.dibujo(f, var, a_, b_, tipo.endswith("cuadrado"), True))
    if tipo in ("valor_medio", "valor_eficaz"):
        if (r := _valor_medio(peticion, f, var, _expr(str(e["a"])), _expr(str(e["b"])), tipo == "valor_eficaz")) is not None:
            return r
        if tipo == "valor_eficaz":
            raise C.unsupported("la integral del cuadrado de esa función no me sale exacta")
    if tipo == "area" and (e.get("a") in (None, "")) != (e.get("b") in (None, "")):      # «y = ln x, y = 0 y x = e»: el otro extremo es el corte
        from academic_core.domain.circuits.mathlab import area_con_letra

        e = e | area_con_letra.otro_extremo(f, _expr(str(e.get("g") or "0")), var, str(e.get("a") or e.get("b")), trace)
    if tipo in ("area", "volumen", "longitud"):
        g_, (a_, b_) = _expr(str(e.get("g") or "0")), (None if e.get(k) in (None, "") else _expr(str(e[k])) for k in ("a", "b"))
        if set().union(*(mvexpr_walk.variables(v) for v in (f, g_, a_, b_) if v is not None)) - {var}:
            from academic_core.domain.circuits.mathlab import aplicacion_con_letras

            if tipo != "area" and (a_ is None or b_ is None):
                raise C.error("BAD_INPUT", "di entre qué valores va")
            texto, sello, avisos = aplicacion_con_letras.calcula(tipo, f, g_, var, a_, b_, str(e.get("eje", "x")), trace)
            return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, avisos=avisos)
    if tipo in ("area", "centroide") and e.get("a") in (None, "") and e.get("b") in (None, ""):
        a, b = _cortes(f, _expr(str(e.get("g", "0"))), var, trace)
    else:
        a, b = _real_exacto(e["a"], "el extremo a"), _real_exacto(e["b"], "el extremo b")
    _una_variable(f, var)
    trace.metodo(f"aplicacion_integral.{tipo}",
                 "el área, el volumen o la longitud se hacen integral",
                 why="en las tres la respuesta es un área: la del recorte entre "
                     "dos curvas, la del cuerpo de revolución (π·f²) o la de "
                     "la franja (√(1 + f′²)). Reducirlas a una integral es lo que "
                     "permite usar las técnicas anteriores en lugar de un "
                     "cálculo aparte para cada problema")
    grafica = None
    if tipo == "area":
        g = _expr(str(e.get("g", "0")))
        _una_variable(g, var, "g")
        r = CX.area_entre(f, g, var, a, b, trace)
        grafica = _grafica_area_entre(f, g, var, a, b)
    elif tipo == "volumen":
        r = CX.volumen_revolucion(f, var, a, b, str(e.get("eje", "x")), trace)
    elif tipo == "centroide":
        g = _expr(str(e.get("g") or "0"))
        _una_variable(g, var, "g")
        x_a, x_b = (float(mvexpr_evaluacion_especiales.valor_real(k, {})) for k in (a, b))
        en_medio = [mvexpr_evaluacion_especiales.valor_real(h, {var: x_a + 0.4142 * (x_b - x_a)}) for h in (f, g)]
        if None not in en_medio and en_medio[0] < en_medio[1]:           # da igual cuál se escriba primero: la placa es la misma
            f, g = g, f
        area, x, y = CX.centroide(f, g, var, a, b, trace)
        bien = all(v.exacto is None or abs(float(mvexpr_evaluacion_especiales.valor_real(v.exacto, {})) - v.aproximado) < 1e-7 * max(1.0, abs(v.aproximado)) for v in (area, x, y))
        exactas = all(v.exacto is not None for v in (area, x, y))
        out = {n: v.exacto if v.exacto is not None else f"≈ {v.aproximado:.10g}" for n, v in (("x del centro", x), ("y del centro", y), ("Área", area))}
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.DISCREPANT if not bien else V.VERIFIED if exactas else V.NUMERIC_ONLY, "Barrow frente a Simpson", ""), grafica=_grafica_area_entre(f, g, var, a, b))
    elif tipo == "valor_medio":
        r = CX.valor_medio(f, var, a, b, trace)
    elif tipo == "longitud":
        r = CX.longitud_arco(f, var, a, b, trace)
    elif tipo == "superficie":
        from academic_core.domain.circuits.mathlab import superficie_de_revolucion

        r = superficie_de_revolucion.area(f, var, a, b, str(e.get("eje", "x")), trace)
    else:
        raise C.error("BAD_INPUT", "tipo = area | volumen | longitud | superficie | valor_medio | valor_eficaz | centroide")
    if r.exacto is None:
        sello = V.Seal(V.NUMERIC_ONLY, "Simpson con 4000 subintervalos", r.texto())
    else:
        exacto = float(mvexpr_evaluacion_especiales.valor_real(r.exacto, {}))
        ok = abs(exacto - r.aproximado) < 1e-7 * max(1.0, abs(exacto))
        sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT, "Barrow frente a Simpson",
                       f"{exacto:.10g} / {r.aproximado:.10g}")
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello, grafica=grafica)

# ---------------------------------------------------------------------------
# T-11, T-12, T-13: ramas, ecuaciones e inecuaciones
# ---------------------------------------------------------------------------


C.registrar("primitiva", _primitiva_metodo_op)
C.registrar("metodo_numerico", _metodo_numerico)
C.registrar("aplicacion_integral", _aplicacion_integral)
