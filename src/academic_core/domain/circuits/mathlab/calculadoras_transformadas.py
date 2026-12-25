# SPDX-License-Identifier: MIT
"""Calculadoras de edo, laplace, fourier, transformada_z, contorno y compleja, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_transformadas.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: edo, laplace, fourier, transformada_z, contorno, compleja, residuo, laurent, integral_contorno.
"""

from __future__ import annotations

import dataclasses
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
    _diccionario,
    _expr,
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError


def _ml8_dato(e: dict, calculo: str):
    def dato(k, *alias, defecto=None):
        for clave in (k,) + alias:
            if clave in e:
                return e[clave]
        if defecto is not None:
            return defecto
        raise C.error("BAD_INPUT", f"falta '{k}' para «{calculo}»")
    return dato


def _ml8_cierre(peticion, trace, texto, metodo="comprobado por un segundo camino",
                detalle="sustitución exacta, ida y vuelta o cuadratura según el cálculo",
                grafica=None, expr=None):
    sello = V.Seal(V.VERIFIED, metodo, detalle)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, grafica=grafica,
                      expr=expr)


def _ml8_serie(nombre, f, a: float, b: float, n: int = 200) -> C.Serie:
    import math as _m

    xs, ys, cortes = [], [], []
    for i in range(n + 1):
        x = a + (b - a) * i / n
        try:
            y = f(x)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            y = None
        if y is None or not _m.isfinite(y) or abs(y) > 1e12:
            if xs and (not cortes or cortes[-1] != len(xs)):
                cortes.append(len(xs))
            continue
        xs.append(x)
        ys.append(float(y))
    return C.Serie(nombre, tuple(xs), tuple(ys), tuple(cortes))


def _ml8_grafica(series, xl, yl, desc) -> C.Graph | None:
    series = tuple(s for s in series if s.ys)
    return C.Graph(series=series, x_label=xl, y_label=yl, description=desc) if series else None


def _ml8_valor_inversa(inv, x: float) -> float:
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    total = 0.0
    for a, cuasi, _ in inv.piezas:
        av = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
        if x >= av:
            v = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(cuasi, inv.t), {inv.t: x - av})
            total += float(v) if v is not None else 0.0
    return total


def _ml8_horizonte(inv) -> float:
    ret = [float(mvexpr_evaluacion_especiales.valor_real(a, {})) for a, _, _ in inv.piezas]
    return max(ret + [0.0]) + 8.0


def _limpio_cociente(a: expresiones_ast.Expr, t: str, k: int) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(expresiones_ast.Div(a, expresiones_ast.Pow(expresiones_ast.Sym(t), expresiones_ast.Num(Fraction(k))))) if k else multiple_integrando._limpio(a)


def _letras_de_la_ecuacion(texto: str) -> set[str]:
    """También las que van pegadas: en «ax + by» hay una x."""
    fuera: set[str] = set()
    for lado in re.sub(r"(?<=[A-Za-z])\s*['′’]+(?:\s*\([a-z]\))?", "", texto).split("="):
        try:
            fuera |= mvexpr_walk.variables(mvexpr_parser.parse(lado))
        except AcademicCoreError:
            return set()
    return fuera


def _edo_con_sus_letras(peticion: C.Peticion) -> C.Resultado:
    """y′ = C·y: la C del enunciado no es la constante de integración."""
    from academic_core.domain.circuits.mathlab import edo_letras_propias

    e = peticion.entrada
    if isinstance(e, str):
        e = {"calculo": "general", "ecuacion": e}
    if not isinstance(e, dict) or str(e.get("calculo", "general")) not in ("general", "pvi", "primer_orden"):
        return _edo_calc(peticion)
    e, vuelta = edo_letras_propias.aparta(e)
    if not vuelta:
        return _edo_calc(peticion)
    try:
        return edo_letras_propias.devuelve(_edo_calc(dataclasses.replace(peticion, entrada=e)), vuelta)
    except AcademicCoreError as exc:                        # el mensaje, también con sus letras
        exc.message = edo_letras_propias._cambia(exc.message, vuelta)
        exc.args = (exc.message,)
        raise


def _edo_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-8: EDO. ``{"calculo": "general"|"pvi"|"primer_orden"|"sistema"|"oscilador"|
    "impulsional"|"convolucion"|"volterra"|"integro"|"picard"|"wronskiano"|"reduccion"|
    "euler_cauchy", "ecuacion": "y'' + 3y' + 2y = u(t-1)", ...}``."""
    from academic_core.domain.circuits.mathlab import edo_base
    from academic_core.domain.circuits.mathlab import edo_datos_iniciales
    from academic_core.domain.circuits.mathlab import edo_pasos
    from academic_core.domain.circuits.mathlab import letra_de_la_funcion
    from academic_core.domain.circuits.mathlab import edo_lineal_constante
    from academic_core.domain.circuits.mathlab import edo_metodos_generales
    from academic_core.domain.circuits.mathlab import edo_oscilador_convolucion
    from academic_core.domain.circuits.mathlab import edo_primer_orden
    from academic_core.domain.circuits.mathlab import edo_pvi_laplace
    from academic_core.domain.circuits.mathlab import edo_sistemas

    e = peticion.entrada
    if isinstance(e, str):
        e = {"calculo": "general", "ecuacion": e}
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'ecuacion': ...}")
    if isinstance(e.get("ecuacion"), str):                  # «xy» son dos letras: sin separarlas, y' = 2xy se resolvía en t y daba e^(2tx)
        e = {**e, "ecuacion": letra_de_la_funcion.separa(e["ecuacion"], str(e.get("funcion", "y")))}
    nombre = str(e.get("funcion", "y"))
    if nombre != "y" and isinstance(e.get("ecuacion"), str) and letra_de_la_funcion.cambia(e["ecuacion"], "y", "") == e["ecuacion"]:
        # la i de L·i′ + R·i = V es la función, no √−1: por dentro se llama y, y al contestar se le devuelve su nombre
        e = {**{k: e[k] for k in e}, "ecuacion": letra_de_la_funcion.cambia(e["ecuacion"], nombre, "y"), "funcion": "y"}
    calculo = str(e.get("calculo", "general"))
    dato = _ml8_dato(e, calculo)
    t = str(e.get("var", "t"))
    ecu_txt = str(e.get("ecuacion") or "")
    if "var" not in e and re.search(r"(?<![A-Za-z_])x(?![A-Za-z_])", ecu_txt) and \
            not re.search(r"(?<![A-Za-z_])t(?![A-Za-z_])", ecu_txt) or "var" not in e and _letras_de_la_ecuacion(ecu_txt) & {"x", "t"} == {"x"}:
        t = "x"          # y'' + y = sin(x): la independiente es x (auditoría 2026-10-13)
    if calculo == "general" and ecu_txt:
        try:
            ec0 = edo_base.leer(ecu_txt, t, str(e.get("funcion", "y")))
            # aₖ = cₖ·tᵏ: Cauchy–Euler, que el característico de coeficientes constantes
            # rechazaba («coeficiente x no racional»)
            if ec0.lineal and not ec0.constantes() and ec0.orden >= 2 and all(
                    not mvexpr_walk.depends(_limpio_cociente(ec0.coefs[k], t, k), t)
                    for k in range(ec0.orden + 1) if ec0.coefs[k] is not None):
                calculo = "euler_cauchy"
        except Exception:  # noqa: BLE001 - el camino general dirá lo que pasa
            pass
    trace = Trace()
    trace.metodo(f"edo.{calculo}", "Se mira de qué tipo es la ecuación",
                 why="el tipo decide el método: en primer orden, separar variables, un factor integrante o un cambio; con coeficientes "
                     "constantes, la ecuación característica o Laplace, y una solución particular si hay segundo miembro")
    grafica = None
    if calculo == "general":
        ec = edo_base.leer(str(dato("ecuacion")), t, str(e.get("funcion", "y")))
        if ec.orden == 1 and (not ec.constantes() or _con_parametros(ec, t)):
            r = edo_primer_orden.primer_orden(str(dato("ecuacion")), t, str(e.get("funcion", "y")), None, trace)
            texto = r.solucion + _sueltas(r)
        elif ec.orden == 2 and not ec.constantes():
            texto = edo_metodos_generales.orden_dos_reducible(str(dato("ecuacion")), t, str(e.get("funcion", "y")), None, trace).solucion
        else:
            g = edo_lineal_constante.general(ec, trace)
            texto = g.texto()
            if letras := getattr(g, "letras", ()):          # por casos
                return _finalizar(peticion, trace, letra_de_la_funcion.cambia(texto, "y", nombre), aproximado=None, avisos=(f"Se toman positivas {', '.join(letras)}" if len(letras) > 1 else f"Si {letras[0]} > 0",),
                                  sello=V.Seal(V.VERIFIED, "puesta en la ecuación con números en las letras", ""))
            if g.aproximada:
                return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(
                    V.NUMERIC_ONLY, "raíces numéricas del característico",
                    "factor irreducible de grado ≥ 3"),
                    avisos=("raíces sin forma exacta sencilla: coeficientes numéricos",))
    elif calculo == "pvi":
        ec = edo_base.leer(str(dato("ecuacion")), t, str(e.get("funcion", "y")))
        punto, ini = edo_datos_iniciales.lee(dato("iniciales", "condiciones"), e.get("t0"))
        en_cero = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(punto), {}) == 0
        r = None
        if ec.lineal and ec.orden != len(ini):
            raise C.error("BAD_INPUT", f"la ecuación es de orden {ec.orden}: hacen falta {ec.orden} valores iniciales y hay {len(ini)}")
        if edo_primer_orden.es_euler_cauchy(ec):
            texto = edo_datos_iniciales.pvi(ec, ini, punto, trace)
        elif ec.orden == 2 and not ec.constantes() and len(ini) == 2:
            texto = edo_metodos_generales.orden_dos_reducible(str(dato("ecuacion")), t, str(e.get("funcion", "y")), (punto, *ini), trace).solucion
        elif ec.orden != 1 and any(mvexpr_walk.variables(c) for c in ec.coefs if c is not None) and ec.constantes():
            if not en_cero:
                raise C.unsupported("con constantes sin valor, los valores iniciales tienen que estar en 0")
            texto = edo_lineal_constante.pvi_con_letras(ec, ini, trace)
            if "(t) =" not in texto:                        # con rozamiento, por casos
                positivas = sorted({v for c in ec.coefs if c is not None for v in mvexpr_walk.variables(c)})
                return _finalizar(peticion, trace, letra_de_la_funcion.cambia(texto, "y", nombre), aproximado=None,
                                  avisos=(f"Se toma{'n positivas' if len(positivas) > 1 else ' positiva'} {', '.join(positivas)}",),
                                  sello=V.Seal(V.VERIFIED, "puesta en la ecuación y en los dos datos con números en las letras", ""))
        elif ec.orden == 1 and (not ec.constantes() or _con_parametros(ec, t)):
            texto = _primero(dato, e, t, punto, ini, trace)
        else:
            antes = len(trace.steps)
            if en_cero:
                try:
                    r = edo_pvi_laplace.pvi_laplace(ec, ini, trace)
                except UnsupportedError:
                    if re.search(r"\b(?:u|dirac|delta|escalon|heaviside)\s*\(|δ", ec.f_texto):
                        raise
                    del trace.steps[antes:]                 # 1/cos(t) no tiene transformada: se va por la solución general
            if r is None:
                texto = _primero(dato, e, t, punto, ini, trace) if ec.orden == 1 else edo_datos_iniciales.pvi(ec, ini, punto, trace)
        if r is not None:
            texto = r.texto()
            T = _ml8_horizonte(r.inversa)
            grafica = _ml8_grafica([_ml8_serie("y(t)", lambda x: _ml8_valor_inversa(r.inversa, x),
                                               0.0, T)], t, "y", "solución del PVI")
            if r.inversa.aproximada:
                return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(
                    V.NUMERIC_ONLY, "residuos en raíces numéricas", "factor de grado ≥ 3"),
                    grafica=grafica, avisos=("raíces sin forma exacta sencilla",))
    elif calculo == "primer_orden":
        ini = e.get("inicial")
        r = edo_primer_orden.primer_orden(str(dato("ecuacion")), t, str(e.get("funcion", "y")),
                            tuple(ini) if ini else None, trace)
        texto = f"{r.tipo}: {r.solucion}" + ("; " + "; ".join(r.pasos) if r.pasos else "")
    elif calculo == "sistema":
        r = edo_sistemas.sistema(dato("A", "matriz"), e.get("x0"), e.get("f"), t, trace)
        texto = r.texto()
        if e.get("letras") and not e.get("f"):              # {"calculo": "sistema", "A": [[1, 2], [2, 1]], "letras": ["x", "y"]}: cada incógnita por su nombre
            from academic_core.domain.circuits.mathlab import solucion_general_de_un_sistema

            letras = [str(v) for v in e["letras"]]
            cada = {f"{v}({t})": s for v, s in zip(letras, r.solucion, strict=True)} if r.solucion is not None else solucion_general_de_un_sistema.escribe(e["A"], r.exponencial, letras, t, trace)
            matriz = texto.split("]", 1)[0].removeprefix("e^(At) = ") + "]"
            texto = cada | ({"Tipo": r.fases} if r.fases else {}) | {"Autovalores": r.autovalores, "e^(At)": matriz}
        if r.n == 2:
            import math as _m

            from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

            Phi = [[Q.a_expr(c, t) for c in fila] for fila in r.exponencial]
            series = []
            for k in range(8):
                x0 = (_m.cos(k * _m.pi / 4), _m.sin(k * _m.pi / 4))

                def traza_xy(tv, comp, x0=x0):
                    return sum(float(mvexpr_evaluacion_especiales.valor_real(Phi[comp][j], {t: tv})) * x0[j] for j in range(2))
                pts = [(traza_xy(tv / 40, 0), traza_xy(tv / 40, 1)) for tv in range(121)]
                pts = [(a, b) for a, b in pts if abs(a) < 1e6 and abs(b) < 1e6]
                series.append(C.Serie(f"trayectoria {k + 1}", tuple(a for a, _ in pts),
                                      tuple(b for _, b in pts)))
            grafica = _ml8_grafica(series, "x₁", "x₂", f"plano de fases: {r.fases}")
    elif calculo == "oscilador":
        r = edo_oscilador_convolucion.oscilador(dato("m"), dato("b"), dato("k"), e.get("F"), e.get("x0"),
                         e.get("v0"), t, trace)
        texto = r.texto()
        import math as _m

        w0 = float(mvexpr_evaluacion_especiales.valor_real(r.w0, {}))
        g = float(mvexpr_evaluacion_especiales.valor_real(r.gamma, {}))
        m_ = float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(str(dato("m"))), {}))
        grafica = _ml8_grafica([_ml8_serie(
            "A(ω) con F₀ = 1", lambda w: (1 / m_) / _m.sqrt((w0 ** 2 - w ** 2) ** 2 + (2 * g * w) ** 2),
            0.0, 3 * w0)], "ω", "A", "respuesta en amplitud frente a ω (resonancia)")
    elif calculo == "impulsional":
        texto = edo_oscilador_convolucion.respuesta_impulsional(str(dato("ecuacion")), t, trace).texto().replace(
            "f(t)", "h(t)")
    elif calculo == "convolucion":
        inv = edo_oscilador_convolucion.convolucion(str(dato("f")), str(dato("g")), t, trace)
        texto = inv.texto().replace("f(t)", "(f*g)(t)")
        grafica = _ml8_grafica([_ml8_serie("(f*g)(t)", lambda x: _ml8_valor_inversa(inv, x), 0.0,
                                           _ml8_horizonte(inv))], t, "", "convolución")
    elif calculo == "volterra":
        texto = edo_oscilador_convolucion.volterra(str(dato("f")), str(dato("k", "nucleo")), e.get("lambda", "1"), t,
                            trace).texto().replace("f(t)", "y(t)")
    elif calculo == "integro":
        texto = edo_oscilador_convolucion.integro(str(dato("ecuacion")), str(e.get("y0", "0")), t, trace).texto(
        ).replace("f(t)", "y(t)")
    elif calculo == "picard":
        its = edo_metodos_generales.picard(str(dato("F", "f")), e.get("t0", "0"), e.get("y0", "1"),
                        int(e.get("iteraciones", 3)), t, str(e.get("funcion", "y")), trace)
        texto = "; ".join(f"φ{k} = {mvexpr_presentacion.text(p)}" for k, p in enumerate(its))
    elif calculo == "wronskiano":
        texto = f"W = {mvexpr_presentacion.text(edo_metodos_generales.wronskiano(list(dato('funciones')), t, trace))}"
    elif calculo == "reduccion":
        texto = f"y₂ = {mvexpr_presentacion.text(edo_metodos_generales.reduccion_orden(str(dato('ecuacion')), str(dato('y1')), t, trace))}"
    elif calculo == "euler_cauchy":
        texto = edo_primer_orden.euler_cauchy(str(dato("ecuacion")), t, trace)
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    if calculo in ("general", "pvi", "primer_orden", "euler_cauchy"):       # la función y la variable, con su letra: v(t), no y(t)
        if nombre != "y":
            edo_pasos.renombra(trace, nombre)
        texto = letra_de_la_funcion.cambia(texto, "y", nombre).replace(f"{nombre}(t) =", f"{nombre}({t}) =").replace("(t ≥ 0)", f"({t} ≥ 0)")
    r = _ml8_cierre(peticion, trace, texto.replace("+ -", "- ") if isinstance(texto, str) else texto, grafica=grafica)
    return dataclasses.replace(r, avisos=(*r.avisos, *_no_nulos(texto, t))) if calculo in ("general", "pvi", "primer_orden") else r


def _no_nulos(texto: str, t: str) -> list[str]:
    """«Si a − b ≠ 0»: las letras del enunciado que la solución deja debajo de una fracción."""
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _no_nulo

    fuera: list[str] = []
    for trozo in re.split(r"[;,]", texto):
        try:
            e = mvexpr_parser.parse(trozo.split(" = ", 1)[1])
        except (AcademicCoreError, ValueError, IndexError):
            continue
        for n in mvexpr_walk._walk(e):
            if isinstance(n, expresiones_ast.Div) and (v := mvexpr_walk.variables(n.right)) and not v & {t, "C", "K", "C1", "C2", "y"} and not any(isinstance(q, expresiones_ast.Call) for q in mvexpr_walk._walk(n.right)):
                aviso = _no_nulo(n.right.base if isinstance(n.right, expresiones_ast.Pow) else n.right)
                fuera.append(aviso[0].upper() + aviso[1:])
    return list(dict.fromkeys(fuera))


def _primero(dato, e: dict, t: str, punto: str, ini: list, trace: Trace) -> str:
    from academic_core.domain.circuits.mathlab import edo_primer_orden

    r = edo_primer_orden.primer_orden(str(dato("ecuacion")), t, str(e.get("funcion", "y")), (punto, ini[0]), trace)
    return r.solucion + "".join(f"; {p}" for p in r.pasos if "única solución" in p)


def _sueltas(r) -> str:
    """Las soluciones que no salen de ningún valor de C: y = 0 en y′ = x·y²."""
    fuera = []
    for paso in r.pasos:
        if not re.search(r"soluci(?:ones constantes|ón singular)|también es solución", paso):
            continue
        if r.explicita is not None and paso.startswith("soluciones constantes: "):
            # y = K·e^t ya da y = 0 con K = 0
            cte = "C" if "C" in mvexpr_walk.variables(r.explicita) else "K"
            con_cero = _limpia(mvexpr_walk.substitute(r.explicita, cte, mvexpr_parser.parse("0")))
            quedan = [v for v in paso.removeprefix("soluciones constantes: ").split(", ") if v != f"y = {con_cero}"]
            if not quedan:
                continue
            paso = "soluciones constantes: " + ", ".join(quedan)
        fuera.append(paso)
    return "".join(f"; {p}" for p in fuera)


def _limpia(e) -> str:
    from academic_core.domain.circuits.mathlab.edo_base import _bonito

    try:
        return mvexpr_presentacion.text(_bonito(e))
    except Exception:  # noqa: BLE001 - 0/0 al poner C = 0
        return ""


def _con_parametros(ec, t: str) -> bool:
    """¿Hay constantes sin valor? y′ = k·y: sus raíces no son números, pero de primer orden sale por el factor integrante."""
    from academic_core.domain.circuits.mathlab.edo_base import _simbolo

    return bool(mvexpr_walk.variables(ec.E) - {t, _simbolo(0), _simbolo(1)})


def _inversa_con_letras(peticion: C.Peticion, F, t: str) -> C.Resultado:
    """1/(s + a) → e^(−a·t); ω/(s² + ω²) → sen(ω·t)."""
    from academic_core.domain.circuits.mathlab import laplace_inversa_con_letras as LL

    trace = Trace()
    trace.metodo("laplace.inversa", "fracciones simples con las letras como números fijos", why="cada fracción simple es una de la tabla")
    tarde = LL.retardo(F, "s")
    F, T = tarde if tarde else (F, None)
    f, condiciones = LL.inversa(F, "s", t, trace)
    bien = LL.comprueba(F, f, "s", t)
    trace.verificacion("laplace.area", "la integral de f(t)·e^(-s·t), medida con números en las letras, vuelve a dar F(s)" if bien else "la integral de f(t)·e^(-s·t) no da F(s)")
    if T is not None:
        pasado = expresiones_ast.Sub(expresiones_ast.Sym(t), T)
        escalon = expresiones_ast.Call("u", (pasado,))
        f = escalon if f == expresiones_ast.Num(Fraction(1)) else expresiones_ast.Mul(mvexpr_walk.substitute(f, t, pasado), escalon)
        trace.regla("laplace.retardo", f"e^(-{mvexpr_presentacion.pretty(T)}·s) retrasa la señal: se cambia {t} por {mvexpr_presentacion.pretty(pasado)} y antes vale 0")
        if mvexpr_walk.variables(T):
            condiciones.append(f"Si {mvexpr_presentacion.pretty(T)} ≥ 0")
    return _finalizar(peticion, trace, f"f(t) = {mvexpr_presentacion.pretty(f)}", aproximado=None, expr=f, avisos=(*condiciones, f"Para {t} ≥ 0"),
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "midiendo la transformada con valores en las letras", ""))


def _laplace_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-8: ``{"calculo": "directa", "f": "t*u(t-1)"}`` o ``{"calculo": "inversa",
    "F": "e^(-2s)/(s(s+1))"}``."""
    from academic_core.domain.circuits.mathlab import laplace_directa
    from academic_core.domain.circuits.mathlab import laplace_inversa

    e = peticion.entrada
    if isinstance(e, str):
        e = {"calculo": "directa", "f": e}
    else:
        e = _diccionario(e, "laplace")
    calculo = str(e.get("calculo", "directa"))
    dato = _ml8_dato(e, calculo)
    trace = Trace()
    trace.metodo(f"laplace.{calculo}",
                 ("la transformada se calcula por linealidad, sumando la "
                  "de cada término" if calculo == "directa" else
                  "la inversa se busca por fracciones parciales sobre s"),
                 why="la transformada convierte el producto en convolución y "
                     "la derivada en multiplicación por s, que es lo que "
                     "resuelve las EDO; al revés, las fracciones parciales "
                     "deshacen lo que hizo el cambio, y por eso la región de "
                     "convergencia tiene que acompañar siempre al resultado")
    t = str(e.get("var", "t"))
    if calculo == "directa":
        r = laplace_directa.transformada(str(dato("f", "expr")), t, trace)
        texto = r.texto()
        cortes = [p.x for tr in r.señal.tramos for p in (tr.desde, tr.hasta) if p is not None]
        grafica = _ml8_grafica([_ml8_serie("f(t)", lambda x: laplace_directa.valor_senal(r.señal, x), 0.0,
                                           max(cortes + [0.0]) + 6.0, 300)],
                               t, "f", "la señal en el tiempo (t ≥ 0)")
    elif calculo == "inversa":
        F = _expr(str(dato("F", "expr")))
        if len(mvexpr_walk.variables(F) | {"s"}) > 1 and "s" in mvexpr_walk.variables(F):
            return _inversa_con_letras(peticion, F, t)
        r = laplace_inversa.inversa(str(dato("F", "expr")), "s", t, trace)
        texto = r.texto()
        grafica = _ml8_grafica([_ml8_serie("f(t)", lambda x: _ml8_valor_inversa(r, x), 0.0,
                                           _ml8_horizonte(r))], t, "f", "la señal en el tiempo")
        if r.aproximada:
            return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(
                V.NUMERIC_ONLY, "residuos en raíces numéricas", "factor de grado ≥ 3"),
                grafica=grafica, avisos=("polos sin forma exacta sencilla",))
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    try:
        expr = r.expr()
    except Exception:  # noqa: BLE001
        expr = None
    return _ml8_cierre(peticion, trace, texto.replace("+ -", "- "), grafica=grafica, expr=expr)


def _espectro_de_tabla(senal: str, t: str) -> tuple[Trace, str, tuple[str, ...]] | None:
    """(pasos, «X(ω) = …», condiciones) si la señal está en la tabla y las cuentas con números lo confirman."""
    from academic_core.domain.circuits.mathlab import fourier_con_letras as FL

    trace = Trace()
    trace.metodo("fourier.tabla", "Por la tabla, con las letras como números fijos", why="cada sumando es una señal conocida")
    try:
        X = FL.espectro(senal, t, trace)
        if not FL.comprueba(X, t):
            return None
    except (UnsupportedError, ValidationError, ValueError, KeyError, OverflowError, ZeroDivisionError):
        return None
    return trace, FL.texto(X.expr), tuple(X.condiciones)


def _fourier_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-8: ``{"calculo": "serie", "tramos": [["t", "-pi", "pi"]]}``, ``"evaluar"`` (con
    "t0") o ``{"calculo": "transformada", "x": "e^(-2|t|)"}`` (frecuencia ordinaria f)."""
    from academic_core.domain.circuits.mathlab import fourier as FO
    from academic_core.domain.circuits.mathlab import fourier_con_letras
    from academic_core.domain.circuits.mathlab import fourier_serie_con_letras

    e = _diccionario(peticion.entrada, "fourier")
    calculo = str(e.get("calculo", "serie"))
    dato = _ml8_dato(e, calculo)
    trace = Trace()
    trace.metodo(f"fourier.{calculo}",
                 ("desarrollo en serie de Fourier por coeficientes"
                  if calculo in ("serie", "evaluar")
                  else "transformada de Fourier con la convención de "
                       "frecuencia declarada"),
                 why="expandir en armónicos convierte un problema en un "
                     "álgebra de coeficientes: una función definida por "
                     "tramos se integra de una vez y los coeficientes caen "
                     "exactos. Si la función es periódica pero no acotada, la "
                     "serie converge en los puntos donde está definida, y eso "
                     "se dice en vez de fingir que vale en todas partes")
    t = str(e.get("var", "t"))
    grafica = None
    if calculo in ("serie", "evaluar"):
        import math as _m

        tramos = dato("tramos")
        if "var" not in e:                                  # «x en [−π, π]»: la variable es la que haya
            letras = {w for f in tramos for w in mvexpr_walk.variables(mvexpr_parser.parse(str(f[0])))}
            t = letras.pop() if len(letras) == 1 and min(letras) in "xtsuzyθ" else t if t in letras or not letras else "x" if "x" in letras else t
        if fourier_serie_con_letras.tiene_letras(tramos, t):
            if calculo == "evaluar":
                raise C.unsupported("para el valor de la serie en un punto hacen falta números en todas las letras")
            s = fourier_serie_con_letras.serie(tramos, t, trace)
            bien = fourier_serie_con_letras.comprueba(tramos, s)
            return _finalizar(peticion, trace, s.texto(), aproximado=None, avisos=tuple(f"Se toma {v} > 0" for v in s.positivas),
                              sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "repitiendo la serie entera con números en las letras", ""))
        s = FO.serie(tramos, t, trace)
        texto = s.texto()
        piezas = FO._lee_tramos(tramos, t)
        if calculo == "evaluar":
            texto += "; " + FO.suma_en(s, dato("t0"), trace, piezas)
        T = float(mvexpr_evaluacion_especiales.valor_real(s.T, {}))
        a = float(mvexpr_evaluacion_especiales.valor_real(piezas[0][1], {}))
        w0 = 2 * _m.pi / T
        a0 = float(mvexpr_evaluacion_especiales.valor_real(s.a0, {}))

        def parcial(x, N=15):
            tot = a0 / 2
            for k in range(1, N + 1):
                if k in s.especiales:
                    ak, bk = (float(mvexpr_evaluacion_especiales.valor_real(v, {})) for v in s.especiales[k])
                else:
                    ak = float(mvexpr_evaluacion_especiales.valor_real(s.an, {"n": k}))
                    bk = float(mvexpr_evaluacion_especiales.valor_real(s.bn, {"n": k}))
                tot += ak * _m.cos(k * w0 * x) + bk * _m.sin(k * w0 * x)
            return tot
        grafica = _ml8_grafica([
            _ml8_serie("f (periódica)", lambda x: FO._f_periodica(piezas, x, T, a), a - T, a + T, 400),
            _ml8_serie("suma parcial S₁₅", parcial, a - T, a + T, 400)],
            t, "", "la función y la suma parcial de 15 armónicos")
    elif calculo == "transformada":
        import math as _m

        senal = str(dato("x", "f", "expr"))
        if "var" not in e:                                  # «e^(−x²)»: sin t, la variable es la x, no un número fijo
            letras = set(re.findall(r"(?<![a-zA-Z])[a-z](?![a-zA-Z(])", senal)) - {"e", "i", "j"}
            if t not in letras:
                t = next((v for v in "xyz" if v in letras), min(letras) if len(letras) == 1 and min(letras) in "suvwrpq" else t)
        tabla = _espectro_de_tabla(senal, t)
        try:
            r = FO.transformada(senal, t, trace)
        except (UnsupportedError, ValidationError):
            if tabla is None:
                fourier_con_letras.espectro(senal, t, Trace())              # si la tabla sabe por qué no, lo dice ella
                raise
            return _finalizar(peticion, tabla[0], tabla[1], aproximado=None, expr=None, avisos=tabla[2],
                              sello=V.Seal(V.VERIFIED, "midiendo la integral con números; los impulsos, deshaciéndolos", ""))
        texto = r.texto() + (f"; {tabla[1]}" if tabla else "")

        def modulo(f):
            re_, im_ = mvexpr_evaluacion_especiales.valor_real(r.re, {"f": f}), mvexpr_evaluacion_especiales.valor_real(r.im, {"f": f})
            return None if re_ is None or im_ is None else _m.hypot(re_, im_)
        grafica = _ml8_grafica([_ml8_serie("|X(f)|", modulo, -3.0, 3.0, 301)], "f", "|X|",
                               "espectro de amplitud")
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    return _ml8_cierre(peticion, trace, texto.replace("+ -", "- "), grafica=grafica)


def _z_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-8: ``{"calculo": "directa", "x": "n*(1/2)^n"}``, ``"inversa"`` con "X" o
    ``{"calculo": "diferencias", "ecuacion": "y[n]-y[n-1]=x[n]", "x": "u[n]",
    "iniciales": {"-1": "2"}}``."""
    from academic_core.domain.circuits.mathlab import transformada_z as TZ

    e = peticion.entrada
    if isinstance(e, str):
        e = {"calculo": "directa", "x": e}
    else:
        e = _diccionario(e, "transformada_z")
    calculo = str(e.get("calculo", "directa"))
    dato = _ml8_dato(e, calculo)
    trace = Trace()
    trace.metodo(f"transformada_z.{calculo}",
                 ("la Z es la de Laplace sobre secuencias, y por eso "
                  "X(z) = Σ x[n]·z⁻ⁿ" if calculo == "directa"
                  else "la inversa se busca por fracciones parciales en z⁻¹, "
                       "que es donde los polos están"),
                 why="la transformada z hace con señales discretas lo que la "
                     "de Laplace con continuas, y su región de convergencia "
                     "la fija el radio del polinomio en z⁻¹: por eso los "
                     "polos repetidos se tratan con multiplicidad, que es "
                     "donde cambian los grados del numerador")
    n = str(e.get("var", "n"))
    grafica = None

    def secuencia(nombre, f):
        xs = tuple(float(k) for k in range(21))
        ys = []
        for k in range(21):
            try:
                ys.append(float(f(k)))
            except (TypeError, ValueError):
                ys.append(0.0)
        return C.Serie(nombre, xs, tuple(ys))
    if calculo == "directa":
        rz = TZ.transformada(str(dato("x", "expr")), n, trace)
        texto, expr_z = rz.texto(), rz.expr()
        xe = __import__("academic_core.domain.circuits.mathlab.laplace",
                        fromlist=["x"])._expande(mvexpr_parser.parse(TZ.prepara(str(dato("x", "expr")))))
        grafica = _ml8_grafica([secuencia("x[n]", lambda k: TZ._valor_x(xe, n, k))], n, "x",
                               "la secuencia (n = 0…20)")
    elif calculo == "inversa":
        r = TZ.inversa(str(dato("X", "expr")), n, trace)
        texto = r.texto(n)
        grafica = _ml8_grafica([secuencia("x[n]", lambda k: r.valor(k, n))], n, "x",
                               "la secuencia (n = 0…20)")
    elif calculo == "diferencias":
        r = TZ.diferencias(str(dato("ecuacion")), e.get("x"), e.get("iniciales"), n, trace)
        texto = r.texto(n)
        series = [secuencia("h[n]", lambda k: r.h.valor(k, n))]
        if r.y is not None:
            series.append(secuencia("y[n]", lambda k: r.y.valor(k, n)))
        grafica = _ml8_grafica(series, n, "", "respuesta impulsional y solución")
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    return _ml8_cierre(peticion, trace, texto.replace("+ -", "- "), grafica=grafica,
                       expr=locals().get("expr_z"))


def _contorno_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-8: ``{"calculo": "contorno", "ecuacion": "y''=y/L^2", "a": 0, "b": "w",
    "ca": ["y", "V0"], "cb": ["y", 0]}``, ``"poisson"`` (tramos) o ``"calor"``."""
    from academic_core.domain.circuits.mathlab import contorno as CO

    e = _diccionario(peticion.entrada, "contorno")
    calculo = str(e.get("calculo", "contorno"))
    dato = _ml8_dato(e, calculo)
    trace = Trace()
    trace.metodo(f"contorno.{calculo}",
                 "se resuelve el sistema de los dos extremos, por tramos si "
                 "el coeficiente cambia",
                 why="un problema de contorno fija la solución en los "
                     "extremos, no el valor inicial: por eso no vale el método "
                     "de PVI y hay que resolver el sistema de los dos "
                     "extremos. Y si el coeficiente cambia de tramo, la "
                     "continuidad de la función y de su derivada son las "
                     "condiciones de empalme que cierran el problema")
    x = str(e.get("var", "x"))
    grafica = None
    if calculo == "contorno":
        r = CO.contorno(str(dato("ecuacion")), dato("a"), dato("b"), tuple(dato("ca")),
                        tuple(dato("cb")), x, trace)
        texto = r.texto()
        if r.y is not None and not (mvexpr_walk.variables(r.y) - {x}):
            a = float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(str(dato("a"))), {}))
            b = float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(dato("b")))), {}))
            grafica = _ml8_grafica([_ml8_serie("y(x)", lambda v: mvexpr_evaluacion_especiales.valor_real(r.y, {x: v}), a, b)],
                                   x, "y", "solución del problema de contorno")
    elif calculo == "poisson":
        r = CO.poisson(dato("tramos"), tuple(dato("ca")), tuple(dato("cb")), x, trace)
        texto = r.texto()
        series = []
        for a_, b_, y_ in r.piezas:
            a = float(mvexpr_evaluacion_especiales.valor_real(a_, {}))
            b = float(mvexpr_evaluacion_especiales.valor_real(b_, {}))
            series.append(_ml8_serie(f"y en [{mvexpr_presentacion.text(a_)}, {mvexpr_presentacion.text(b_)}]",
                                     lambda v, y_=y_: mvexpr_evaluacion_especiales.valor_real(y_, {x: v}), a, b, 80))
        grafica = _ml8_grafica(series, x, "y", "solución por tramos (empalmada)")
    elif calculo == "calor":
        import math as _m

        r = CO.calor(dato("alfa"), dato("L"), dato("inicial"), str(e.get("tipo", "dirichlet")),
                     e.get("T0", "0"), e.get("TL", "0"), x, trace)
        texto = r.texto()
        Lv = float(mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(dato("L")))), {}))
        coefs = [float(mvexpr_evaluacion_especiales.valor_real(r.coef, {"n": k})) for k in range(1, 61)]
        lams = [float(mvexpr_evaluacion_especiales.valor_real(r.decaimiento, {"n": k})) for k in range(1, 61)]
        modos = [mvexpr_walk.substitute(r.modo, "n", expresiones_ast.Num(k)) for k in range(1, 61)]
        a0 = float(mvexpr_evaluacion_especiales.valor_real(r.a0, {})) / 2 if r.a0 is not None else 0.0

        def u(xv, tv):
            tot = float(mvexpr_evaluacion_especiales.valor_real(r.estacionario, {x: xv}) or 0.0) + a0
            for c, lam, mo in zip(coefs, lams, modos):
                tot += c * _m.exp(-lam * tv) * float(mvexpr_evaluacion_especiales.valor_real(mo, {x: xv}))
            return tot
        tiempos = [0.0, 0.05, 0.2, 1.0]
        grafica = _ml8_grafica([_ml8_serie(f"u(x, {tv:g})", lambda xv, tv=tv: u(xv, tv), 0.0, Lv, 60)
                                for tv in tiempos], x, "u",
                               "evolución de u(x, t) (60 modos; t = 0 muestra Gibbs en los saltos)")
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    return _ml8_cierre(peticion, trace, texto.replace("+ -", "- "), grafica=grafica)


def _compleja_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import analisis_complejo as CP

    e = _diccionario(peticion.entrada, "compleja") if isinstance(peticion.entrada, dict) \
        else {"expr": peticion.entrada}
    calc_tipo = str(e.get("calculo", peticion.operacion))
    trace = Trace()
    expr = e.get("expr", e.get("f", "1/(z^2+1)"))
    var = str(e.get("var", "z"))

    if calc_tipo in ("laurent", "serie_laurent") or calc_tipo in ("residuo", "compleja") and "polo" in e and e.get("orden") is None:
        from academic_core.domain.circuits.mathlab import singularidad_esencial

        f_, z0_ = CP._a_expr(expr), CP._a_expr(e.get("polo" if "polo" in e else "centro") or "0")
        propia = Trace()
        if (r := singularidad_esencial.desarrolla(f_, var, z0_, propia)) is not None:
            trace.metodo("laurent.esencial", "La serie de la función, con el cociente puesto dentro", why="cerca del punto la función no se parece a ninguna potencia: hacen falta infinitas, y se sacan de una serie conocida")
            trace.extend(propia)
            centro_ = complex(mvexpr_evaluacion_especiales.evaluate(z0_, {}))
            bien = all(abs((CP._coef_cauchy(f_, var, centro_, k, 1.0) or 0j) - float(r.coefs.get(k, 0) if k != -1 else r.residuo)) < 1e-7 * max(1.0, abs(float(r.coefs.get(k, 1)))) for k in {*r.coefs, -1})
            sello = V.Seal(V.VERIFIED if bien else V.DISCREPANT, "integral de Cauchy con decimales en un círculo de radio 1", f"{len(r.coefs)} coeficientes")
            if calc_tipo in ("laurent", "serie_laurent"):
                return _finalizar(peticion, trace, {"Serie": r.texto(), "Residuo": str(r.residuo), "Singularidad": "esencial: infinitas potencias negativas"}, sello=sello)
            return _finalizar(peticion, trace, expresiones_ast.Num(r.residuo), aproximado=float(r.residuo), sello=sello, avisos=("es una singularidad esencial, no un polo",))
    if calc_tipo in ("residuo", "compleja") and "polo" in e:
        polo = e.get("polo", "0")
        orden = int(e["orden"]) if e.get("orden") is not None else None
        r = CP.residuo(expr, var=var, polo=polo, orden=orden, trace=trace)
        return _finalizar(peticion, trace, r.residuo, aproximado=r.residuo_num, sello=r.sello)
    elif calc_tipo in ("laurent", "serie_laurent"):
        centro = e.get("centro", "0")
        neg = int(e["orden_neg"]) if e.get("orden_neg") not in (None, "") else None
        pos = int(e.get("orden_pos", 3))
        r = CP.serie_laurent(expr, var=var, centro=centro, orden_neg=neg, orden_pos=pos, trace=trace)
        return _finalizar(peticion, trace, r.texto(), sello=r.sello)
    else:  # integral_contorno
        centro = e.get("centro", "0")
        dado = e.get("radio", 1.0)
        radio = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(str(dado)), {}) if isinstance(dado, str) else float(dado)
        if radio is None:
            raise C.error("BAD_INPUT", f"el radio «{dado}» no es un número")
        r = CP.integral_contorno(expr, var=var, centro=centro, radio=radio, trace=trace)
        return _finalizar(peticion, trace, r.integral, aproximado=r.integral_num,
                          error=r.error, sello=r.sello,
                          avisos=(C.NO_EXACT,) if r.integral is None else ())


C.registrar("edo", con_discrepancia(_edo_con_sus_letras))
C.registrar("laplace", con_discrepancia(_laplace_calc))
C.registrar("fourier", con_discrepancia(_fourier_calc))
C.registrar("transformada_z", con_discrepancia(_z_calc))
C.registrar("contorno", con_discrepancia(_contorno_calc))
C.registrar("compleja", _compleja_calc)
C.registrar("residuo", _compleja_calc)
C.registrar("laurent", _compleja_calc)
C.registrar("integral_contorno", _compleja_calc)
