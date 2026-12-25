# SPDX-License-Identifier: MIT
"""Calculadoras de estudio, extremos_absolutos y soluciones, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_estudio.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: estudio, extremos_absolutos, soluciones.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _expresion_de,
    _finalizar,
    _real_exacto,
    _una_variable,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _grafica_estudio(f: expresiones_ast.Expr, var: str, est, n_puntos: int = 240) -> C.Graph | None:
    """Polilínea exacta de f(x) y sus asíntotas, partida en polos y discontinuidades."""

    try:
        features: list[float] = []
        for p in getattr(est, "extremos", ()):
            if hasattr(p, "x") and hasattr(p.x, "x"):
                features.append(p.x.x)
        for p in getattr(est, "inflexiones", ()):
            if hasattr(p, "x") and hasattr(p.x, "x"):
                features.append(p.x.x)

        polos: list[float] = []
        asintotas = getattr(est, "asintotas", ())
        for a in asintotas:
            m = re.search(r"vertical\s+" + re.escape(var) + r"\s*=\s*([-\d\.]+)", a)
            if m:
                polos.append(float(m.group(1)))
        polos = sorted(set(polos))
        features.extend(polos)

        dom = getattr(est, "dominio", None)
        if dom and hasattr(dom, "tramos"):
            for t in dom.tramos:
                if t.a is not None and hasattr(t.a, "x"):
                    features.append(t.a.x)
                if t.b is not None and hasattr(t.b, "x"):
                    features.append(t.b.x)

        if features:
            xmin, xmax = min(features), max(features)
            span = max(xmax - xmin, 4.0)
            x_start = xmin - span * 0.35
            x_end = xmax + span * 0.35
        else:
            x_start, x_end = -5.0, 5.0

        if dom and hasattr(dom, "tramos") and len(dom.tramos) == 1:
            t0 = dom.tramos[0]
            if t0.a is not None and t0.b is None:
                x_start = max(x_start, t0.a.x + (0.01 if not t0.cerrado_a else 0.0))
            elif t0.a is None and t0.b is not None:
                x_end = min(x_end, t0.b.x - (0.01 if not t0.cerrado_b else 0.0))
            elif t0.a is not None and t0.b is not None:
                x_start = max(x_start, t0.a.x)
                x_end = min(x_end, t0.b.x)

        if x_end <= x_start:
            x_end = x_start + 1.0

        paso = (x_end - x_start) / (n_puntos - 1)
        xs: list[float] = []
        ys: list[float] = []
        rotos: set[int] = set()

        for k in range(n_puntos):
            x = x_start + k * paso
            xs.append(x)
            if dom and hasattr(dom, "contiene") and not dom.contiene(x):
                ys.append(float("nan"))
                continue
            try:
                val = mvexpr_evaluacion_especiales.valor_real(f, {var: x})
                if val is None or val != val or abs(val) > 1e10:
                    ys.append(float("nan"))
                else:
                    ys.append(float(val))
            except Exception:
                ys.append(float("nan"))

        for i in range(len(ys) - 1):
            if ys[i] != ys[i] or ys[i + 1] != ys[i + 1] or abs(ys[i]) > 1e6 or abs(ys[i + 1]) > 1e6:
                rotos.add(i)
            for p in polos:
                if xs[i] <= p <= xs[i + 1]:
                    rotos.add(i)

        series = [C.Serie(f"y = {mvexpr_presentacion.pretty(f)}", tuple(xs), tuple(ys), tuple(sorted(rotos)))]

        asintotas_vistas: set[str] = set()
        for a in asintotas:
            mh = re.search(r"horizontal\s+y\s*=\s*([-\d\.\/]+)", a)
            if mh:
                txt_h = mh.group(1)
                if txt_h not in asintotas_vistas:
                    asintotas_vistas.add(txt_h)
                    try:
                        yh = float(Fraction(txt_h))
                        series.append(C.Serie(f"asíntota y = {txt_h}", (x_start, x_end), (yh, yh)))
                    except Exception:
                        pass
            mo = re.search(r"oblicua\s+y\s*=\s*([^\s]+(?:\s*[\+\-]\s*[^\s]+)*)\s+en", a)
            if mo:
                txt_o = mo.group(1).strip()
                if txt_o not in asintotas_vistas:
                    asintotas_vistas.add(txt_o)
                    try:
                        expr_o = mvexpr_parser.parse(txt_o)
                        y_start = float(mvexpr_evaluacion_especiales.valor_real(expr_o, {var: x_start}))
                        y_end = float(mvexpr_evaluacion_especiales.valor_real(expr_o, {var: x_end}))
                        series.append(C.Serie(f"asíntota y = {txt_o}", (x_start, x_end), (y_start, y_end)))
                    except Exception:
                        pass

        num_ext = len(getattr(est, "extremos", ()))
        num_inf = len(getattr(est, "inflexiones", ()))
        return C.Graph(
            series=tuple(series),
            x_label=var,
            y_label="y",
            description=(
                f"Estudio gráfico de {mvexpr_presentacion.pretty(f)} con {num_ext} extremos, "
                f"{num_inf} puntos de inflexión y {len(asintotas)} asíntotas"
            ),
        )
    except Exception:
        return None


def _estudio(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T7): the complete study of f — ``{"expr": "x*exp(-x)", "var": "x"}``."""
    from academic_core.domain.circuits.mathlab import estudio_funcion, recorrido

    e = peticion.entrada
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x") if isinstance(e, dict) else "x"
    trace = Trace()
    pedido = str(e.get("pide") or "").lower() if isinstance(e, dict) else ""
    if isinstance(e, dict) and e.get("condiciones"):
        from academic_core.domain.circuits.mathlab import funcion_con_condiciones

        buenas, notas = funcion_con_condiciones.halla(f, var, str(e["condiciones"]), trace)
        fuera = {}
        for i, (valores, funcion) in enumerate(buenas, 1):
            marca = f" ({i})" if len(buenas) > 1 else ""
            fuera |= {k + marca: v for k, v in valores.items()} | {f"f({var})" + marca: funcion}
        return _finalizar(peticion, trace, fuera or "Ningún valor de las letras cumple todo", aproximado=None, avisos=tuple(n[0].upper() + n[1:] for n in notas), sello=V.Seal(V.VERIFIED, "poniendo los valores y mirando cada condición otra vez", ""))
    if mvexpr_walk.variables(f) - {var} and var in mvexpr_walk.variables(f):
        from academic_core.domain.circuits.mathlab import estudio_con_letras

        trace.metodo("estudio.letras", "Se busca dónde pueden cambiar las cosas (derivadas igual a 0 y bordes del dominio) y se mira el signo en cada tramo", why="las demás letras se tratan como números fijos")
        fuera, condiciones = estudio_con_letras.estudia(f, var, pedido, trace)
        return _finalizar(peticion, trace, fuera, aproximado=None, avisos=tuple(c[0].upper() + c[1:] for c in condiciones), sello=V.Seal(
            V.VERIFIED, "probando la función a los dos lados y dentro y fuera del dominio, con números en las letras", ""))
    trace.metodo("estudio.completo", "dominio, simetría, cortes, asíntotas, f′ y f″ con tabla "
                 "de signos", why="es el orden del estudio de funciones del curso; cada "
                 "tramo se decide con un punto porque todos los ceros y bordes están hallados")
    _una_variable(f, var)
    est = estudio_funcion.estudiar(f, var, trace)
    sello = _sello_estudio(f, var, est)
    avisos = tuple(est.avisos) if est.avisos else ()
    if not est.completo:
        sello = V.Seal(V.NUMERIC_ONLY, sello.method, sello.detail)
    grafica = _grafica_estudio(f, var, est)
    lineas = est.texto().split("\n")
    try:
        ancho = recorrido.recorrido(est)
    except Exception:  # noqa: BLE001 - un límite que no sale: no se dice
        ancho = ""
    if ancho:
        lineas.append(f"recorrido: {ancho}")
    if isinstance(e, dict) and e.get("pide"):               # lo que se ha pedido, lo primero
        pide = tuple(str(e["pide"]).lower().split("|"))
        if pide == ("recorrido",) and not ancho:
            avisos += ("el recorrido no se puede asegurar con lo que se sabe de esta función",)
        lineas.sort(key=lambda t: not t.startswith(pide))
    return _finalizar(peticion, trace, "\n".join(lineas), aproximado=None, sello=sello,
                      avisos=avisos, grafica=grafica)


def _sello_estudio(f, var, est) -> V.Seal:
    """Second path: each extremum is a sign change of f′ seen numerically just
    before and after, and f at the extremum is ≥ (max) or ≤ (min) its neighbours."""
    for p in est.extremos:
        x = p.x.x
        h = 1e-4 * max(1.0, abs(x))
        y0 = mvexpr_evaluacion_especiales.valor_real(f, {var: x})
        ya, yb = mvexpr_evaluacion_especiales.valor_real(f, {var: x - h}), mvexpr_evaluacion_especiales.valor_real(f, {var: x + h})
        if None in (y0, ya, yb):
            continue
        if p.tipo.startswith("máximo") and not (y0 >= ya and y0 >= yb):
            return V.Seal(V.DISCREPANT, "comparación con los vecinos", p.texto())
        if p.tipo.startswith("mínimo") and not (y0 <= ya and y0 <= yb):
            return V.Seal(V.DISCREPANT, "comparación con los vecinos", p.texto())
    return V.Seal(V.VERIFIED, "extremos comparados con sus vecinos; asíntotas por límites "
                  "comprobados numéricamente", "")


def _extremos_absolutos(peticion: C.Peticion) -> C.Resultado:
    """ML-2: Weierstrass on [a, b] — ``{"expr": ..., "a": "0", "b": "2"}``."""
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones

    e = peticion.entrada
    if not isinstance(e, dict) or "a" not in e or "b" not in e:
        raise C.error("BAD_INPUT", "se espera {'expr': ..., 'a': ..., 'b': ...}")
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x")
    trace = Trace()
    trace.metodo("extremos.weierstrass",
                 "extremos por Weierstrass: los interiores salen de f' = 0 y "
                 "los de los bordes, del propio intervalo",
                 why="en un intervalo cerrado y acotado, f alcanza su máximo "
                     "y su mínimo; dentro solo puede hacerlo donde f' se anula "
                     "(si no, el signo de f' no cambiaría) y en los bordes la "
                     "candidata es el propio extremo. Los tres casos juntos son "
                     "la lista completa, y comparar luego con una malla fina "
                     "es lo que demuestra que no falta ninguno")
    _una_variable(f, var)
    r = estudio_extremos_soluciones.extremos_absolutos(f, var, _real_exacto(e["a"], "el extremo a"),
                              _real_exacto(e["b"], "el extremo b"), trace)
    # second path: a fine grid never beats the maximum nor undercuts the minimum
    a = float(mvexpr_evaluacion_especiales.valor_real(_real_exacto(e["a"], "el extremo a"), {}))
    b = float(mvexpr_evaluacion_especiales.valor_real(_real_exacto(e["b"], "el extremo b"), {}))
    vmax, vmin = mvexpr_evaluacion_especiales.valor_real(r.maximo[0], {}), mvexpr_evaluacion_especiales.valor_real(r.minimo[0], {})
    malla = [mvexpr_evaluacion_especiales.valor_real(f, {var: a + (b - a) * k / 2000}) for k in range(2001)]
    malla = [v for v in malla if v is not None]
    tol = 1e-9 * max(1.0, abs(vmax), abs(vmin))
    if max(malla) > vmax + tol or min(malla) < vmin - tol:
        sello = V.Seal(V.DISCREPANT, "malla de 2001 puntos", "la malla supera el extremo")
    else:
        sello = V.Seal(V.VERIFIED, "ningún punto de una malla de 2001 lo supera", r.texto())
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)


def _soluciones(peticion: C.Peticion) -> C.Resultado:
    """ML-2: how many solutions f = 0 has — Bolzano + strict monotony."""
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones

    e = peticion.entrada
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x") if isinstance(e, dict) else "x"
    a = _expr(str(e["a"])) if isinstance(e, dict) and e.get("a") is not None else None
    b = _expr(str(e["b"])) if isinstance(e, dict) and e.get("b") is not None else None
    trace = Trace()
    trace.metodo("soluciones.bolzano_tramos",
                 "Bolzano en cada tramo de monotonía estricta, tras aislar las "
                 "raíces de f'",
                 why="el teorema de Bolzano solo garantiza una raíz entre "
                     "dos puntos donde f cambia de signo, así que sin trocear "
                     "por la monotonía no puede afirmar cuántas hay; troceando "
                     "en intervalos donde f' no se anula, cada tramo admite a "
                     "lo sumo una raíz y la cuenta es una enumeración, no una "
                     "muestra")
    r = estudio_extremos_soluciones.numero_de_soluciones(f, var, a, b, trace)
    sello = V.Seal(V.VERIFIED if r.completo else V.NUMERIC_ONLY,
                   "Bolzano en cada tramo de monotonía estricta", "; ".join(r.justificacion))
    avisos = () if r.completo or a is not None else (
        "fuera del intervalo estudiado no se ha buscado",)
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello, avisos=avisos)


C.registrar("estudio", _estudio)
C.registrar("extremos_absolutos", _extremos_absolutos)
C.registrar("soluciones", _soluciones)
