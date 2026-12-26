# SPDX-License-Identifier: MIT
"""ML-9: las calculadoras de probabilidad y estadística (§8.2 G), registradas en el
contrato §5.9.

Cada una devuelve pasos, hipótesis, convenciones declaradas, una gráfica como datos
y un sello. Si el segundo camino del dominio no coincide (``DISCREPANT``), el
resultado **no se lanza como error**: se devuelve con el sello «discrepa» y el
motivo, para que el consumidor no pueda presentarlo como correcto (§5.3).

Operaciones: ``probabilidad``, ``variable_aleatoria``, ``vector_aleatorio``,
``aproximacion_normal``, ``estadistica``, ``intervalo_confianza``, ``contraste``,
``regresion``, ``estimador``, ``proceso``, ``tabla_estadistica``,
``comunicaciones`` y ``montecarlo``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: probabilidad, variable_aleatoria, vector_aleatorio, aproximacion_normal, estadistica, intervalo_confianza, contraste, regresion, estimador, proceso, tabla_estadistica, comunicaciones, montecarlo.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _dict(peticion: C.Peticion, que: str) -> dict:
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", f"se espera un diccionario para «{que}»")
    return e


def _ok(peticion, trace, exacto, metodo, detalle="", aproximado=None, grafica=None, avisos=()):
    return _finalizar(peticion, trace, exacto, aproximado=aproximado,
                      sello=V.Seal(V.VERIFIED, metodo, detalle), grafica=grafica,
                      avisos=tuple(avisos))


def _numerico(peticion, trace, exacto, metodo, detalle="", aproximado=None, grafica=None,
              avisos=()):
    return _finalizar(peticion, trace, exacto, aproximado=aproximado,
                      sello=V.Seal(V.NUMERIC_ONLY, metodo, detalle), grafica=grafica,
                      avisos=tuple(avisos))


_con_discrepancia = con_discrepancia


def _serie(nombre, f, a, b, n=240) -> C.Serie:
    xs, ys, cortes = [], [], []
    for i in range(n + 1):
        x = a + (b - a) * i / n
        try:
            y = f(x)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            y = None
        if y is None or not math.isfinite(y) or abs(y) > 1e12:
            if xs and (not cortes or cortes[-1] != len(xs)):
                cortes.append(len(xs))
            continue
        xs.append(x)
        ys.append(float(y))
    return C.Serie(nombre, tuple(xs), tuple(ys), tuple(cortes))


def _grafica(series, xl, yl, desc):
    series = tuple(s for s in series if s.ys)
    return C.Graph(series=series, x_label=xl, y_label=yl, description=desc) if series else None


def _ventana(d: probabilidad_distribuciones.Distribucion) -> tuple[float, float]:
    lo, hi = d.soporte
    a = lo if math.isfinite(lo) else d.cuantil(0.0005)
    b = hi if math.isfinite(hi) else d.cuantil(d.extra.get("hasta", 0.9995))
    if d.discreta:
        b = min(b, a + 80)
    return a, b


# ---------------------------------------------------------------------------
# probabilidad básica
# ---------------------------------------------------------------------------


@_con_discrepancia
def _probabilidad(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "bayes", "previas": {...}, "verosimilitudes": {...}, "evidencia": "D"}``,
    ``{"calculo": "combinatoria", "tipo": "combinaciones", "n": 5, "k": 2}`` o
    ``{"calculo": "inclusion_exclusion", "datos": {"A": ..., "AB": ...}}`` o
    ``{"calculo": "generatriz", "pmf": {...}}`` / ``{"calculo": "generatriz", "ley": ..., "parametros": {...}}``."""
    from academic_core.domain.circuits.mathlab import prob_basica as B

    e = _dict(peticion, "probabilidad")
    calculo = str(e.get("calculo", "bayes"))
    trace = Trace()
    if calculo == "bayes":
        r = B.bayes(e["previas"], e["verosimilitudes"],
                    str(e["evidencia"]) if e.get("evidencia") is not None else None, trace,
                    peticion.semilla)
        arbol = r.arbol()
        trace.regla("bayes.arbol", "árbol: " + "; ".join(
            f"{n['padre']} → {n['etiqueta']} ({n['p']})" for n in arbol if n["padre"]))
        exacto = {"P(" + r.evidencia + ")": str(r.total),
                  **{f"P({h} | {r.evidencia})": str(q) for h, q in zip(r.hipotesis, r.posteriores)}}
        valor, pide = r.total, re.sub(r"\s+", "", str(e.get("pide") or ""))
        if pide:                                             # lo que se pregunta, delante
            todo = {**{k: Fraction(v) for k, v in exacto.items()}, **{f"P({r.evidencia} | {h})": q for h, q in zip(r.hipotesis, r.verosimilitudes)},
                    **{f"P({h} ∩ {r.evidencia})": q for h, q in zip(r.hipotesis, r.conjuntas)}}
            cual = next((k for k in todo if re.sub(r"\s+", "", k) == pide), None)
            if cual is None:
                raise C.error("BAD_INPUT", f"no sé qué es «{e['pide']}»: se puede pedir " + ", ".join(todo))
            valor, exacto = todo[cual], {cual: str(todo[cual])} | {k: v for k, v in exacto.items() if k != cual}
        return _ok(peticion, trace, exacto, "probabilidad total exacta, complementario y "
                   "simulación sembrada del árbol", r.texto(), aproximado=float(valor))
    if calculo == "coincidencias":                             # {"calculo": "coincidencias", "n": 23, "dias": 365}
        from academic_core.domain.circuits.mathlab import coincidencias

        return _finalizar(peticion, trace, coincidencias.calcula(e.get("n"), e.get("dias"), trace), sello=V.Seal(V.VERIFIED, "contando las listas posibles", "suponiendo todos los días igual de probables"))
    if calculo == "combinatoria":
        k = e.get("k")
        r = B.combinatoria(str(e["tipo"]), int(e["n"]), None if k is None else int(k), trace,
                           grupos=e.get("grupos"))
        metodo = "fórmula y enumeración directa" if r.enumerado is not None else "fórmula, y contando los elementos de uno en uno" if r.recurrente is not None else "fórmula"
        sello = V.VERIFIED if r.enumerado is not None or r.recurrente is not None else V.NUMERIC_ONLY
        return _finalizar(peticion, trace, str(r.valor), sello=V.Seal(sello, metodo, r.formula),
                          avisos=() if sello == V.VERIFIED else
                          ("sin segundo camino: espacio demasiado grande para enumerar",))
    if calculo == "numeros":
        # {"calculo": "numeros", "cifras": [1, 2, 3, 4, 5], "largo": 3, "repite": false, "condicion_final": "pares"}
        n, _cuenta = B.numeros([int(c) for c in e.get("cifras") or []], int(e.get("largo", 3)), bool(e.get("repite")), str(e.get("condicion_final") or ""), trace)
        return _finalizar(peticion, trace, {"Cuántos hay": str(n)}, sello=V.Seal(V.VERIFIED, "contando por la última cifra y, aparte, escribiéndolos todos", ""))
    if calculo == "condicionada":
        # {"calculo": "condicionada", "datos": {"A": "0.3", "B": "0.5", "A∩B": "0.1"}}
        from academic_core.domain.circuits.mathlab import dos_sucesos

        if not isinstance(e.get("datos"), dict):
            raise C.error("BAD_INPUT", "faltan los «datos»: P(A), P(B), P(A∩B)…")
        return _ok(peticion, trace, dos_sucesos.delante(dos_sucesos.calcula(e["datos"], trace, str(e.get("pide") or ""), bool(e.get("independientes"))), str(e.get("pide") or "")), "cada dato que sobra se compara con el que sale de los otros", "cuenta exacta, con fracciones")
    if calculo == "sucesos":
        # {"calculo": "sucesos", "datos": ["P(A) = 0,4", "P(A∩B|C) = P(A|C)·P(B|C)"], "pide": "C|A∩B; independientes A, B"}
        from academic_core.domain.circuits.mathlab import sucesos_por_atomos

        datos, pide = (([str(x) for x in v] if isinstance(v, (list, tuple)) else [x.strip() for x in str(v or "").split(";") if x.strip()]) for v in (e.get("datos"), e.get("pide")))
        if not datos or not pide:
            raise C.error("BAD_INPUT", "hacen falta los datos y lo que se pide, separados por «;»")
        return _ok(peticion, trace, sucesos_por_atomos.resuelve(datos, pide, trace), "los datos como ecuaciones sobre los casos que no se pisan; hay un reparto posible que las cumple todas")
    if calculo == "suma_dados":
        # {"calculo": "suma_dados", "dados": 2, "suma": 7, "caras": 6}
        r = B.suma_dados(int(e.get("dados", 2)), int(e["suma"]), int(e.get("caras", 6)), trace)
        return _ok(peticion, trace, {"Probabilidad": str(r[0]), "Casos favorables": f"{r[1]} de {r[2]}"}, "contando las tiradas de dos maneras: sumando dado a dado y con números combinatorios", str(r[0]), aproximado=float(r[0]))
    if calculo in ("mas_probable", "espacio_muestral"):
        # {"calculo": "mas_probable", "dados": 3, "que": "suma", "valores": [9, 10]} · {"calculo": "espacio_muestral", "cosa": "monedas", "n": 3}
        from academic_core.domain.circuits.mathlab import casos_favorables as K

        filas = K.mas_probable(int(e.get("dados", 2)), str(e.get("que", "suma")), list(e.get("valores") or []), trace) if calculo == "mas_probable" else K.espacio_muestral(str(e.get("cosa")), int(e.get("n", 1)), trace)
        return _finalizar(peticion, trace, filas, sello=V.Seal(V.VERIFIED, "escribiendo todos los resultados uno a uno", "suponiéndolos igual de probables"))
    if calculo in ("urna", "dados", "carta"):
        from academic_core.domain.circuits.mathlab import casos_favorables as K

        if calculo == "urna":
            # {"calculo": "urna", "bolas": {"rojas": 3, "negras": 5}, "n": 2, "reemplazo": false, "suceso": {"tipo": "mismo"}}
            if not isinstance(e.get("bolas"), dict) or not isinstance(e.get("suceso"), dict):
                raise C.error("BAD_INPUT", "faltan las «bolas» de cada color o el «suceso»")
            sale, como = K.urna(e["bolas"], int(e.get("n", 1)), bool(e.get("reemplazo")), e["suceso"], trace, e.get("sabiendo")), "contando los casos y, aparte, bola a bola como en un árbol"
        elif calculo == "dados":
            sale, como = K.dados(int(e.get("dados", 1)), str(e.get("que", "suma")), str(e.get("signo", "=")), e.get("valor"), trace), "contando todos los resultados uno a uno"
        else:
            sale, como = K.carta(int(e.get("baraja", 40)), [str(r) for r in e.get("rasgos") or []], str(e.get("junta") or "y"), trace, [str(r) for r in e.get("sabiendo") or []]), "contando todas las cartas una a una"
        p = next(iter(sale.values()))
        return _ok(peticion, trace, {k: str(v) for k, v in sale.items()}, como, str(p), aproximado=float(p))
    if calculo == "inclusion_exclusion":
        r = B.inclusion_exclusion(e["datos"], trace)
        exacto = {"P(unión)": str(r["union"]), "P(ninguno)": str(r["ninguno"]),
                  **{f"solo {k}": str(v) for k, v in r["regiones"].items()}}
        for k, (si, prod) in r["independencia"].items():
            trace.regla("ie.independencia", f"{'∩'.join(k)}: P = {e['datos'][k]} "
                                            f"{'=' if si else '≠'} producto {prod}")
        return _ok(peticion, trace, exacto, "regiones de Venn exactas", str(r["union"]))
    if calculo == "competicion_exponencial":
        # {"calculo": "competicion_exponencial", "tasas": [1, 2]}
        r = B.competicion_exponencial(e["tasas"], trace)
        exacto = {"min ~ Exp": str(r["tasa_min"]), "E[min]": str(r["media_min"]),
                  **{f"P(gana {i + 1})": str(g) for i, g in enumerate(r["gana"])}}
        return _ok(peticion, trace, exacto, "fórmula exacta e integral numérica",
                   f"min ~ Exp({r['tasa_min']})", aproximado=float(r["media_min"]))
    if calculo == "lmmse":
        # {"calculo": "lmmse", "media_x": 0, "media_y": [0], "cov_xy": [1],
        #  "cov_yy": [[2]], "var_x": 1}
        r = B.lmmse(e["media_x"], e["media_y"], e["cov_xy"], e["cov_yy"], e["var_x"], trace)
        terminos = " + ".join(f"{h}·(Y{j + 1})" for j, h in enumerate(r["h"]))
        exacto = {"X̂": f"{r['constante']} + {terminos}", "h": ", ".join(map(str, r["h"])),
                  "ECM": str(r["ecm"])}
        return _ok(peticion, trace, exacto, "principio de ortogonalidad exacto",
                   f"ECM = {r['ecm']}", aproximado=float(r["ecm"]))
    if calculo == "esperanza_condicional":
        # {"calculo": "esperanza_condicional", "densidad": "x+y", "desde": "0", "hasta": "1"}
        r = B.esperanza_condicional(e["densidad"], e.get("desde", "0"), e.get("hasta", "1"),
                                    e.get("y"), trace)
        exacto = {"E[X|Y=y]": r["E"], "f_Y(y)": r["f_Y"]}
        if r["valor"] is not None:
            exacto[f"E[X|Y={e.get('y')}]"] = r["valor"]
        return _ok(peticion, trace, exacto, "integrales exactas y cuadratura numérica", r["E"])
    if calculo == "generatriz":
        # {"calculo": "generatriz", "pmf": {"0": "1/4", "1": "1/2", "2": "1/4"}}
        # o {"calculo": "generatriz", "ley": "poisson", "parametros": {"lambda": 3}}
        r = B.generatriz(e.get("ley"), e.get("parametros"), e.get("pmf"), trace)
        exacto = {"G(z)": r.G, "M(t)": r.M, "E[X]": str(r.media), "Var X": str(r.varianza)}
        return _ok(peticion, trace, exacto, "G′(1) y G″(1) frente a los momentos directos",
                   r.texto(), aproximado=float(r.media))
    if calculo in ("decision_bayes", "umbral_optimo", "bayes_continuo"):
        r = B.decision_bayes_umbral(e, trace)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "umbral óptimo de Bayes por MAP y búsqueda por sección áurea", "")
    if calculo in _LEYES:
        # {"calculo": "binomial", "n": 10, "p": "1/2", "k": 3} → P(X = 3) (auditoría
        # 2026-10-13: la ley estaba en «variable_aleatoria» y aquí no se encontraba)
        params = {k_: v for k_, v in e.items() if k_ not in ("calculo", "k", "x", "suceso")}
        if "parametros" in e:
            params = dict(e["parametros"])
        suceso = e.get("suceso") or (f"P(X={e['k']})" if e.get("k") is not None else
                                     (f"P(X<={e['x']})" if e.get("x") is not None else None))
        datos = {"dist": calculo, "parametros": params}
        if suceso:
            datos["suceso"] = suceso
        return C.calcular(C.Peticion("variable_aleatoria", datos, peticion.convenciones,
                                     peticion.nivel, peticion.semilla, peticion.limites,
                                     peticion.cifras))
    raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")


_LEYES = ("binomial", "poisson", "geometrica", "hipergeometrica", "normal", "exponencial",
          "uniforme", "binomial_negativa", "gamma", "beta", "t", "chi2", "pascal")


# ---------------------------------------------------------------------------
# variable aleatoria: leyes con nombre y densidades por tramos
# ---------------------------------------------------------------------------


def _uno_menos(ex):
    if isinstance(ex, Fraction):
        return 1 - ex
    from academic_core.domain.circuits.mathlab import expresiones_ast

    return expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), ex) if isinstance(ex, expresiones_ast.Expr) else None


def _valor_que_deja(d, busca: str, letra: str, trace: Trace) -> tuple[str, float]:
    """«P(X>k)=0.05» o «P(70-k<X<70+k)=0.95»: el k que lo cumple, comprobado midiendo el área."""
    import re

    if d.discreta:
        raise C.unsupported("buscar el valor solo vale con leyes continuas")
    m = re.fullmatch(r"P\((.+)\)=(.+)", busca.replace(" ", "").replace("≤", "<=").replace("≥", ">="))
    if not m:
        raise C.error("BAD_INPUT", "se espera «P(X<k)=0.9», «P(X>k)=0.05» o «P(70-k<X<70+k)=0.95»")
    p = probabilidad_base.fraccion(m[2], "la probabilidad")
    if not 0 < p < 1:
        raise C.error("BAD_INPUT", "la probabilidad tiene que estar entre 0 y 1, sin llegar")
    suceso = m[1].replace("<=", "<").replace(">=", ">")          # en una ley continua un punto no pesa nada
    if suceso in (f"|X|<{letra}", f"-{letra}<X<{letra}"):     # lo mismo a los dos lados del 0
        suceso = f"-{letra}<X<+{letra}"
    if (lado := re.fullmatch(rf"X([<>]){letra}|{letra}([<>])X", suceso)):
        izquierda = lado[1] == "<" or lado[2] == ">"
        nivel = p if izquierda else 1 - p
        k = d.cuantil(float(nivel))
        trace.regla("dist.busca", f"P(X < {letra}) = {nivel}" + ("" if izquierda else f", porque a la derecha queda {p}"), why="el valor que deja esa probabilidad por debajo")
        a, b = (None, k) if izquierda else (k, None)
    elif (dentro := re.fullmatch(rf"(.*?)-{letra}<X<(.*?)\+{letra}", suceso)) and dentro[1] == dentro[2]:
        centro = probabilidad_base.fraccion(dentro[1] or "0", "el centro")
        mu = d.media_f()
        if d.titulo().split("(")[0].strip() not in ("normal", "t", "t de Student") or mu is None or abs(float(mu) - float(centro)) > 1e-12:
            raise C.unsupported("el intervalo tiene que estar centrado en la media de una normal")
        k = d.cuantil(float((1 + p) / 2)) - float(centro)
        trace.regla("dist.busca", f"P(X < {centro} + {letra}) = {(1 + p) / 2}", why=f"fuera queda {1 - p}, la mitad a cada lado")
        a, b = float(centro) - k, float(centro) + k
    else:
        raise C.error("BAD_INPUT", f"no se entiende el suceso «{m[1]}» con la letra {letra}")
    F = [0.0 if a is None else probabilidad_intervalos.F_por_cuadratura(d, a), 1.0 if b is None else probabilidad_intervalos.F_por_cuadratura(d, b)]
    if abs(F[1] - F[0] - float(p)) > 1e-7:
        raise C.error("DISCREPANT", f"con {letra} = {k:.10g} el área da {F[1] - F[0]:.8g} y no {float(p):.8g}")
    trace.verificacion("dist.busca_area", f"con {letra} = {k:.8g} el área medida es {F[1] - F[0]:.10f}")
    return letra, k


@_con_discrepancia
def _variable_aleatoria(peticion: C.Peticion) -> C.Resultado:
    """``{"dist": "binomial", "parametros": {"n": 10, "p": "0.3"}, "suceso": "P(X<=3)"}``
    (también ``"cuantil": 0.95`` o solo los momentos) o ``{"densidad": [["k*x^2", "0",
    "1"]], "calculo": "momentos"|"F"|"probabilidad"|"chebyshov"|"transformacion"|
    "maximo"|"convolucion", ...}``."""
    e = _dict(peticion, "variable_aleatoria")
    if "densidad" in e:
        return _densidad(peticion, e)
    if "valores" in e:                                      # {"valores": [1, 2, 3], "probabilidades": ["0.2", "k", "0.3"], "suceso": "P(X>=2)"}
        from academic_core.domain.circuits.mathlab import variable_discreta

        trace = Trace()
        return _ok(peticion, trace, variable_discreta.calcula(list(e["valores"]), list(e.get("probabilidades") or []), str(e.get("suceso") or ""), trace), "las probabilidades suman 1 y la varianza sale igual por las dos fórmulas", "cuenta exacta")
    trace = Trace()
    _dist = str(e["dist"])
    trace.metodo("variable_aleatoria.ley",
                 f"se construye la {_dist} y se calcula sobre su función de "
                 "distribución",
                 why="todo lo que se pide (sucesos, cuantiles, momentos) sale "
                     "de la ley: la probabilidad es un área bajo f o una suma "
                     "de la tabla, y el cuantil es donde esa área acumulada "
                     "llega al nivel pedido; fijar la ley primero es lo que "
                     "permite además contrastarla por simulación")
    d = probabilidad_distribuciones.distribucion(_dist, dict(e.get("parametros", {})), trace)
    trace.regla("dist.ley", f"X ~ {d.titulo()}: {d.formula}")
    mu, var = d.media_f(), d.varianza_f()
    num = probabilidad_intervalos.momentos_numericos(d)
    if mu is not None and var is not None:
        muf, varf = probabilidad_intervalos.valor_de(mu), probabilidad_intervalos.valor_de(var)
        if abs(muf - num[0]) > 1e-6 * max(1, abs(num[0])) or \
                abs(varf - num[1]) > 1e-6 * max(1, abs(num[1])):
            raise C.error("DISCREPANT", f"momentos {mu}, {var} frente a {num}")
        trace.regla("dist.momentos", f"E[X] = {_t(mu)}, Var X = {_t(var)}")
        trace.verificacion("dist.momentos_num", f"sumando/integrando la "
                                                f"{'probabilidad' if d.discreta else 'densidad'}"
                                                f": E[X] ≈ {num[0]:.10g}, Var X ≈ {num[1]:.10g}")
    a, b = _ventana(d)
    exacto: dict = {"ley": d.titulo()}
    if mu is not None:
        exacto["E[X]"] = _t(mu)
    if var is not None:
        exacto["Var X"] = _t(var)
    aproximado = None
    sombra = None
    if e.get("suceso"):
        fuera = re.fullmatch(r"P\(\|X\|(>=?|≥)([^|<>=]+)\)", re.sub(r"\s", "", str(e["suceso"])))      # |X| > a: lo contrario de quedarse dentro
        A, Bc = probabilidad_intervalos.lee_suceso(f"P(|X|{'<=' if fuera[1] == '>' else '<'}{fuera[2]})" if fuera else str(e["suceso"]))
        I = A if Bc is None else A.interseca(Bc)
        valor, ex = probabilidad_intervalos.probabilidad_intervalo(d, I)
        if Bc is not None:
            vb, eb = probabilidad_intervalos.probabilidad_intervalo(d, Bc)
            if vb == 0:
                raise C.error("BAD_INPUT", "se condiciona a un suceso de probabilidad 0")
            valor = valor / vb
            ex = _cociente(ex, eb)
            trace.regla("dist.condicionada", f"P({A.texto()} | {Bc.texto()}) = "
                                             f"P({I.texto()})/P({Bc.texto()})",
                        why="definición de probabilidad condicionada")
        cuenta, con = _con_la_F(d, I)
        trace.regla("dist.suceso", f"P({I.texto()}) = {cuenta}"
                    + (f" = {probabilidad_intervalos.texto_exacto(ex)}" if ex is not None else "") + f" ≈ {valor:.10g}" + con)
        _segundo_camino_suceso(d, I, Bc, valor, trace, peticion.semilla)
        if fuera:
            trace.regla("dist.fuera", f"P(|X| {fuera[1]} {fuera[2]}) = 1 − {valor:.10g} = {1 - valor:.10g}", why="quedar fuera es lo contrario de quedar dentro")
            valor, ex = 1 - valor, None if ex is None else _uno_menos(ex)
        texto = probabilidad_intervalos.texto_exacto(ex) if ex is not None and len(probabilidad_intervalos.texto_exacto(ex)) < 90 else None
        if texto and len(texto) > 34 and re.fullmatch(r"\d+/\d+", texto):         # una fracción de veinte cifras no dice nada: con decimales, y la exacta en los pasos
            texto = None
        if texto is None and not fuera and d.tabla and Bc is None and _forma_tabla(d, I):
            texto = f"{_forma_tabla(d, I)} ≈ {valor:.10g}"
        exacto[e["suceso"]] = texto or f"{valor:.10g}"
        aproximado = valor
        if not d.discreta and not fuera:
            lo_s = a if I.lo is None else max(a, float(I.lo))
            hi_s = b if I.hi is None else min(b, float(I.hi))
            sombra = _serie("área sombreada", d.densidad, lo_s, hi_s, 120)
    if e.get("busca"):
        letra, k = _valor_que_deja(d, str(e["busca"]), str(e.get("letra") or "k"), trace)
        exacto = {letra: f"{k:.10g}", **exacto}
        aproximado = k
    if e.get("cuantil") is not None:
        p = probabilidad_base.fraccion(e["cuantil"], "p")
        q = d.cuantil(float(p))
        exacto[f"x_{p}"] = f"{q:.10g}"
        if d.discreta:
            qe = d.cuantil_exacto(p)
            if qe is not None and qe != q:
                raise C.error("DISCREPANT", f"cuantil {q} frente al exacto {qe}")
            trace.regla("dist.cuantil", f"el menor k con F(k) ≥ {p} es {int(q)}")
        else:
            Fq = probabilidad_intervalos.F_por_cuadratura(d, q)
            if abs(Fq - float(p)) > 1e-7:
                raise C.error("DISCREPANT", f"F(cuantil) = {Fq}")
            trace.regla("dist.cuantil", f"F(x) = {p} ⇒ x = {q:.10g}"
                        + (f" (tabla: {probabilidad_intervalos.redondeo_tabla(q, 3)})" if d.tabla else ""))
            trace.verificacion("dist.cuantil_cuadratura", f"F({q:.8g}) = {Fq:.10f} por "
                                                          "cuadratura de la densidad")
        aproximado = q if aproximado is None else aproximado
    pedido = [k for k in exacto if k == e.get("suceso") or k.startswith("x_")]
    exacto = {k: exacto[k] for k in pedido} | exacto          # lo que se pregunta, lo primero
    series = [_serie("P(X = k)" if d.discreta else "f(x)", d.densidad, a, b,
                     int(b - a) if d.discreta else 240),
              _serie("F(x)", d.F, a, b, 240)]
    if sombra is not None:
        series.append(sombra)
    grafica = _grafica(series, "x", "f, F", f"{'probabilidad' if d.discreta else 'densidad'} y "
                       f"distribución acumulada de {d.titulo()}"
                       + ("; el área sombreada es la probabilidad pedida" if sombra else ""))
    return _ok(peticion, trace, exacto, "F cerrada frente a la cuadratura de la densidad (o la "
               "suma término a término) y simulación sembrada constructiva", d.titulo(),
               aproximado=aproximado, grafica=grafica)


def _con_la_F(d, I) -> tuple[str, str]:
    """La probabilidad del intervalo escrita con F (por la derecha, 1 − F(a); entre dos valores, F(b) − F(a)) y cuál es esa F."""
    if not d.formula_F or (I.lo is None and I.hi is None):
        return d.formula_F or d.formula, ""
    if d.discreta:
        if I.lo is not None and I.lo == I.hi:                # un solo valor: su probabilidad, sin restar
            return d.formula, ""
        bajo = None if I.lo is None else math.ceil(I.lo) - 1 if I.lo_cerrado else math.floor(I.lo)
        alto = None if I.hi is None else math.floor(I.hi) if I.hi_cerrado else math.ceil(I.hi) - 1
        I = probabilidad_intervalos.Intervalo(None if bajo is None or bajo < d.soporte[0] else Fraction(bajo), False, None if alto is None else Fraction(alto), True)
        if I.lo is None and I.hi is None:
            return "1", ""
    a, b = ("" if x is None else f"F({_t(x)})" for x in (I.lo, I.hi))
    return b if not a else f"1 − {a}" if not b else f"{b} − {a}", f", con {d.formula_F}"


def _t(v) -> str:
    if isinstance(v, Fraction):
        return str(v)
    if isinstance(v, float):
        return f"{v:.10g}"
    return probabilidad_intervalos.texto_exacto(v) if isinstance(v, expresiones_ast.Expr) else str(v)


def _cociente(a, b):
    if isinstance(a, Fraction) and isinstance(b, Fraction) and b:
        return a / b
    if a is None or b is None:
        return None
    ea = mvexpr_parser.num(a) if isinstance(a, Fraction) else a
    eb = mvexpr_parser.num(b) if isinstance(b, Fraction) else b
    from academic_core.domain.circuits.mathlab import va_expresiones

    if isinstance(eb, expresiones_ast.Call) and eb.name == "exp":
        # e^a/e^b = e^(a − b): la falta de memoria de la exponencial queda a la vista
        return va_expresiones.simplifica(va_expresiones.combina_exp(expresiones_ast.Mul(ea, expresiones_ast.Call("exp", (expresiones_ast.Neg(eb.args[0]),)))))
    return va_expresiones.simplifica(expresiones_ast.Div(ea, eb))


def _forma_tabla(d: probabilidad_distribuciones.Distribucion, I: probabilidad_intervalos.Intervalo) -> str:
    if d.nombre == "lognormal":
        z = d.extra["en_tabla"]
        arriba = f"Φ({z(float(I.hi)):.6g})" if I.hi is not None else "1"
        return f"{arriba} − Φ({z(float(I.lo)):.6g})" if I.lo is not None and float(I.lo) > 0 else arriba
    if d.nombre != "normal":
        return ""
    mu, s = float(d.parametros["μ"]), math.sqrt(float(d.parametros["σ²"]))
    partes = []
    if I.hi is not None:
        partes.append(f"Φ({(float(I.hi) - mu) / s:.6g})")
    else:
        partes.append("1")
    if I.lo is not None:
        partes.append(f"Φ({(float(I.lo) - mu) / s:.6g})")
    return " − ".join(partes)


def _segundo_camino_suceso(d, I, B, valor, trace, semilla):
    if d.discreta:
        lo = int(max(d.soporte[0], -1e9))
        total = 0.0
        k = lo
        en_b = 0.0
        while k <= d.soporte[1] and k < lo + 400000:
            p = d.densidad(k)
            if probabilidad_intervalos.en_intervalo(I, k):
                total += p
            if B is not None and probabilidad_intervalos.en_intervalo(B, k):
                en_b += p
            if k > lo + 50 and p < 1e-18 and k > (float(d.media_f() or 0) + 50):
                break
            k += 1
        directo = total / en_b if B is not None else total
        if abs(directo - valor) > 1e-9:
            raise C.error("DISCREPANT", f"suma término a término {directo} frente a {valor}")
        trace.verificacion("dist.suma", f"sumando P(X = k) término a término: {directo:.12g}")
    else:
        a = None if I.lo is None else float(I.lo)
        b = None if I.hi is None else float(I.hi)
        Fb = 1.0 if b is None else probabilidad_intervalos.F_por_cuadratura(d, b)
        Fa = 0.0 if a is None else probabilidad_intervalos.F_por_cuadratura(d, a)
        directo = Fb - Fa
        if B is not None:
            Bb = 1.0 if B.hi is None else probabilidad_intervalos.F_por_cuadratura(d, float(B.hi))
            Ba = 0.0 if B.lo is None else probabilidad_intervalos.F_por_cuadratura(d, float(B.lo))
            directo /= (Bb - Ba)
        if abs(directo - valor) > 1e-7:
            raise C.error("DISCREPANT", f"cuadratura {directo} frente a {valor}")
        trace.verificacion("dist.cuadratura", f"cuadratura tanh-sinh de la densidad: "
                                              f"{directo:.12g}")

    def ind(g):
        if B is None:
            return 1.0 if probabilidad_intervalos.en_intervalo(I, d.muestra(g)) else 0.0
        for _ in range(100000):
            x = d.muestra(g)
            if probabilidad_intervalos.en_intervalo(B, x):
                return 1.0 if probabilidad_intervalos.en_intervalo(I, x) else 0.0
        raise C.error("BAD_INPUT", "el suceso condicionante casi nunca ocurre al simular")
    muestras = d.muestras_asequibles(20000)
    if B is not None:
        pb = probabilidad_intervalos.probabilidad_intervalo(d, B)[0]
        if pb < 0.05:
            muestras = int(muestras * pb * 20)
    if muestras < 1000:
        trace.aviso("dist.sin_simulacion", "la simulación sería demasiado larga con estos "
                                           "parámetros: solo el segundo camino determinista")
        return
    sim = probabilidad_intervalos.simula(ind, muestras, semilla)
    if not sim.dentro(valor, 5):
        raise C.error("DISCREPANT", f"simulación {sim.texto()} frente a {valor}")
    trace.verificacion("dist.simulacion", f"simulación sembrada (mecanismo constructivo de la "
                                          f"ley): {sim.texto()}")


def _densidad(peticion: C.Peticion, e: dict) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import va_convolucion
    from academic_core.domain.circuits.mathlab import va_densidad
    from academic_core.domain.circuits.mathlab import va_expresiones
    from academic_core.domain.circuits.mathlab import va_transformadas

    trace = Trace()
    var = str(e.get("var", "x"))
    _calc = str(e.get("calculo", "momentos"))
    trace.metodo("variable_aleatoria.densidad",
                 f"se lee la densidad por {var} tramos y se calcula «{_calc}» "
                 "integrando sobre ella",
                 why="con la densidad a mano, cualquier probabilidad es un "
                     "área y cualquier momento un integral contra xⁿ: por eso "
                     "todas las preguntas salen del mismo sitio, y por eso "
                     "los tramos se integran de forma exacta cuando el "
                     "polinomio lo permite")
    parametros = e.get("parametros") or ()
    if isinstance(parametros, str):
        parametros = [parametros]
    if parametros and _calc != "convolucion":
        raise C.unsupported("parámetros simbólicos solo en «convolucion» (2026-12-07)")
    d = va_densidad.lee_densidad(e["densidad"], var, e.get("constante"), trace, parametros)
    calculo = _calc
    exacto: dict = {}
    if d.constante:
        exacto[d.constante] = mvexpr_presentacion.text(d.valor_constante)
    a, b = d.soporte()
    va = a if math.isfinite(a) else -6.0
    vb = b if math.isfinite(b) else va + 8.0
    # con parámetros, la gráfica es la de una muestra declarada (todos = 1)
    dibujo = {p: 1 for p in parametros}
    sufijo = f" ({', '.join(f'{p} = 1' for p in sorted(dibujo))})" if dibujo else ""
    series = [_serie(f"f({var}){sufijo}", d.instancia(dibujo).f if dibujo else d.f,
                     va - 0.5, vb + 0.5)]
    aproximado = None
    if calculo in ("momentos", "chebyshov"):
        m = va_densidad.momentos(d, trace)
        exacto.update({"E[X]": mvexpr_presentacion.text(m.media), "E[X²]": mvexpr_presentacion.text(m.m2),
                       "Var X": mvexpr_presentacion.text(m.varianza)})
        aproximado = float(mvexpr_evaluacion_especiales.valor_real(m.media, {}))
        if calculo == "chebyshov":
            k = probabilidad_base.fraccion(e.get("k", 2), "k")
            c = va_densidad.chebyshov(d, m, k, trace)
            exacto["cota de Chebyshov"] = str(c["cota"])
            exacto["P(|X − μ| ≥ kσ)"] = f"{c['exacta']:.10g}"
    elif calculo == "F":
        piezas = va_densidad.F_por_tramos(d, trace)
        exacto["F"] = "; ".join(f"{mvexpr_presentacion.text(F)} en [{'−∞' if lo is None else lo}, "
                                f"{'+∞' if hi is None else hi}]" for lo, hi, F in piezas)
        series.append(_serie(f"F({var})", lambda x: va_densidad.F_num(d, x), va - 0.5, vb + 0.5, 120))
    elif calculo == "probabilidad":
        A, Bc = probabilidad_intervalos.lee_suceso(str(e["suceso"]))
        I = A if Bc is None else A.interseca(Bc)
        valor, num = va_densidad.probabilidad(d, I, trace)
        if Bc is not None:
            vb_, nb = va_densidad.probabilidad(d, Bc, trace)
            valor = None if valor is None or vb_ is None else va_expresiones.simplifica(expresiones_ast.Div(valor, vb_))
            num = num / nb
        exacto[str(e["suceso"])] = mvexpr_presentacion.text(valor) if valor is not None else f"{num:.10g}"
        aproximado = num
    elif calculo == "transformacion":
        g = mvexpr_parser.parse(str(e["g"]))
        T = va_transformadas.transforma(d, g, trace, peticion.semilla)
        exacto["f_Y"] = "; ".join(f"{mvexpr_presentacion.text(f)} en [{va_transformadas._fy(lo)}, {va_transformadas._fy(hi)}]"
                                  for lo, hi, f in T.tramos)
        ya = T.tramos[0][0] if math.isfinite(T.tramos[0][0]) else -6.0
        yb = T.tramos[-1][1] if math.isfinite(T.tramos[-1][1]) else ya + 8.0
        series = [_serie("f_Y(y)", T.f, ya, yb)]
    elif calculo in ("maximo", "minimo"):
        n = int(e.get("n", 2))
        r = va_convolucion.maximo_minimo(d, n, trace)
        clave = "max" if calculo == "maximo" else "min"
        exacto[f"F_{clave}"] = "; ".join(f"{mvexpr_presentacion.text(F)} en [{'−∞' if lo is None else lo}, "
                                         f"{'+∞' if hi is None else hi}]" for lo, hi, F in r[clave])
    elif calculo == "convolucion":
        d2 = va_densidad.lee_densidad(e["densidad2"], str(e.get("var2", var)), e.get("constante2"), trace,
                             parametros)
        r = va_convolucion.convolucion(d, d2, trace)
        exacto["f_Z"] = "; ".join(f"{mvexpr_presentacion.text(f)} en [{'−∞' if lo is None else lo}, "
                                  f"{'+∞' if hi is None else hi}]" for lo, hi, f in r)
        try:
            mz = va_densidad.momentos(va_convolucion.densidad_de_tramos(r, "z", parametros), trace)
        except (UnsupportedError, ValidationError) as exc:
            # sin momentos exactos (colas, primitiva no elemental): se dice, no se inventa
            exacto["E[Z]"] = exacto["Var(Z)"] = f"no calculado ({exc})"
        else:
            exacto["E[Z]"] = mvexpr_presentacion.text(mz.media)
            exacto["Var(Z)"] = mvexpr_presentacion.text(mz.varianza)

        def fz(zv):
            for lo, hi, f in r:
                if (lo is None or zv >= lo) and (hi is None or zv <= hi):
                    v = mvexpr_evaluacion_especiales.valor_real(va_densidad._sustituye(f, dibujo), {"z": zv})
                    return 0.0 if v is None else float(v)
            return 0.0
        lo0 = r[0][0] if r[0][0] is not None else -6
        hi0 = r[-1][1] if r[-1][1] is not None else float(lo0) + 8
        series = [_serie(f"f_Z(z){sufijo}", fz, float(lo0) - 0.5, float(hi0) + 0.5)]
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    grafica = _grafica(series, var, "densidad", "la densidad (y lo que se pide) por tramos")
    return _ok(peticion, trace, exacto, "integración exacta (primitiva comprobada derivando) y "
               "cuadratura independiente", "", aproximado=aproximado, grafica=grafica)


# ---------------------------------------------------------------------------
# vectores aleatorios
# ---------------------------------------------------------------------------


@_con_discrepancia
def _vector_aleatorio(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "tabla", "x": [...], "y": [...], "p": [[...]]}``,
    ``{"calculo": "gauss_lineal", "mu": [...], "cov": [[...]], "A": [[...]], "b": [...]}``
    o ``{"calculo": "gauss_condicional", "mu": ..., "cov": ..., "observadas": {"3": 2}}``."""
    from academic_core.domain.circuits.mathlab import prob_basica as B

    e = _dict(peticion, "vector_aleatorio")
    calculo = str(e.get("calculo", "tabla"))
    trace = Trace()
    if calculo == "tabla":
        c = B.tabla_conjunta(e["x"], e["y"], e["p"], trace)
        exacto = {"p_X": [str(v) for v in c.px], "p_Y": [str(v) for v in c.py],
                  "E[X]": str(c.EX), "E[Y]": str(c.EY), "Var X": str(c.VX), "Var Y": str(c.VY),
                  "Cov": str(c.cov), "ρ²": str(c.rho2), "ρ": f"{c.rho():.10g}",
                  "independientes": "sí" if c.independientes else "no",
                  "E[Y|X]": [str(v) for v in c.condicionada]}
        if c.recta:
            exacto["Ŷ"] = f"{c.recta[0]} + {c.recta[1]}·X"
        return _ok(peticion, trace, exacto, "covarianza por dos fórmulas y ortogonalidad del "
                   "error, exactas", "")
    if calculo == "gauss_lineal":
        r = B.gaussiano_lineal(e["mu"], e["cov"], e["A"], e.get("b"), trace)
        exacto = {"μ_Y": [str(v) for v in r["media"]],
                  "Σ_Y": [[str(v) for v in f] for f in r["cov"]]}
        grafica = None
        if len(r["media"]) == 2:
            f = B.densidad_gaussiana_2d(r["media"], r["cov"])
            s1 = math.sqrt(float(r["cov"][0][0]))
            m1, m2 = float(r["media"][0]), float(r["media"][1])
            grafica = _grafica([_serie(f"f(y₁, {m2:g})", lambda y: f(y, m2), m1 - 3 * s1,
                                       m1 + 3 * s1)], "y₁", "densidad",
                               "corte de la densidad conjunta de Y por y₂ = μ₂")
        return _ok(peticion, trace, exacto, "AΣAᵀ por elementos (exacto)", "", grafica=grafica)
    if calculo == "gauss_condicional":
        r = B.gaussiano_condicional(e["mu"], e["cov"], {str(k): v for k, v in e["observadas"].items()},
                                    trace)
        exacto = {"índices": r["indices"], "media": [str(v) for v in r["media"]],
                  "cov": [[str(v) for v in f] for f in r["cov"]]}
        return _ok(peticion, trace, exacto, "ortogonalidad del error (exacta)", "")
    if calculo in ("trinomial", "multinomial"):
        r = B.distribucion_trinomial(e["n"], e["p1"], e["p2"], e.get("k"), e.get("m"), trace)
        exacto = {k: (str(v) if isinstance(v, (Fraction, int)) else v) for k, v in r.items() if k != "condicionada"}
        if "condicionada" in r:
            exacto["condicionada"] = {k: str(v) for k, v in r["condicionada"].items()}
        return _ok(peticion, trace, exacto, "suma sobre el símplex discreto y covarianza analítica (exactas)", "")
    if calculo in ("continuo_2d", "geometrico_2d"):
        from academic_core.domain.circuits.mathlab import va_bidimensional
        if e.get("densidad") or e.get("limites") or "rect" in str(e.get("region", "")).lower():
            from academic_core.domain.circuits.mathlab.va_densidad_conjunta import densidad_conjunta
            r = densidad_conjunta({"densidad": "1"} | e, trace)
            exacto = {k: v if isinstance(v, (str, bool, float)) else mvexpr_presentacion.text(v) for k, v in r.items()}
            decimales = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in exacto.items()}
            sello = _numerico if any(isinstance(v, float) for v in exacto.values()) else _ok
            return sello(peticion, trace, decimales, "integrales dobles contrastadas con su cuadratura", "")
        r = va_bidimensional.vector_continuo_2d(e, trace)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "integración simbólica y cuadratura 2D adaptativa independiente", "")
    if calculo in ("jacobiano", "transformacion_2d"):
        from academic_core.domain.circuits.mathlab import va_bidimensional
        r = va_bidimensional.transformacion_jacobiano_2d(e, trace)
        exacto = {k: str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "determinante Jacobiano y cuadratura numérica de la densidad transformada", "")
    if calculo in ("orden", "estadisticos_orden", "orden_2d"):
        from academic_core.domain.circuits.mathlab import va_bidimensional
        r = va_bidimensional.estadisticos_orden_2d(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "estadísticos de orden y geometría de la diferencia en [a, b]²", "")
    if calculo in ("regresion_mmse", "mmse_continuo", "cola_sistema"):
        from academic_core.domain.circuits.mathlab import va_bidimensional
        r = va_bidimensional.regresion_continua_mmse(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "curva MMSE óptima y recta LMMSE", "")
    raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")


@_con_discrepancia
def _aproximacion_normal(peticion: C.Peticion) -> C.Resultado:
    """``{"dist": "binomial", "parametros": {"n": 100, "p": "0.3"}, "suceso": "P(X<=35)"}``
    o ``{"tcl": {"n": 50, "media": 2, "varianza": 4}, "suceso": "P(X<=110)"}``."""
    from academic_core.domain.circuits.mathlab import procesos_aprox_normal

    e = _dict(peticion, "aproximacion_normal")
    trace = Trace()
    if "tcl" in e:
        t = e["tcl"]
        r = procesos_aprox_normal.tcl_suma(int(t["n"]), t["media"], t["varianza"], str(e["suceso"]), trace)
        trace.aviso("tcl.sin_exacta", "sin la ley de cada sumando no hay valor exacto con el que "
                                      "comparar: el resultado es una aproximación")
        return _numerico(peticion, trace, None, "teorema central del límite",
                         f"S ≈ N({r['media']:.6g}, {r['varianza']:.6g})", aproximado=r["p"],
                         avisos=("aproximación por el TCL",))
    r = procesos_aprox_normal.aproximacion_normal(str(e["dist"]), dict(e.get("parametros", {})), str(e["suceso"]),
                               trace)
    exacto = {"exacta": r.exacta_txt if r.exacta_txt and len(r.exacta_txt) < 90
              else f"{r.exacta:.10g}",
              "normal (con corrección)": f"{r.aproximada:.10g}",
              "normal (sin corrección)": f"{r.sin_correccion:.10g}",
              "error de la aproximación": f"{abs(r.aproximada - r.exacta):.3g}"}
    if r.exacta_txt and 12 < len(r.exacta_txt) < 90:
        exacto = {"exacta": exacto["exacta"], "exacta, en decimales": f"{float(r.exacta):.10g}"} | exacto
    return _ok(peticion, trace, exacto, "valor exacto al lado de la aproximación", r.texto(),
               aproximado=r.aproximada)


# ---------------------------------------------------------------------------
# estadística
# ---------------------------------------------------------------------------


@_con_discrepancia
def _estadistica(peticion: C.Peticion) -> C.Resultado:
    """``{"datos": [2, 4, 4, 5, ...]}`` (o el texto con los datos); y ``clases``, ``cambio`` y ``tipificar``: ver ``datos_agrupados``."""
    from academic_core.domain.circuits.mathlab import estadistica as E
    from academic_core.domain.circuits.mathlab import valores_exactos

    e = peticion.entrada
    if isinstance(e, dict) and (que := next((k for k in ("clases", "cambio", "tipificar") if e.get(k)), "")):
        return _agrupada_o_a_escala(peticion, e, que)
    datos = e.get("datos") if isinstance(e, dict) else e
    if not isinstance(datos, (list, tuple)):
        raise C.error("BAD_INPUT",
                      f"«estadistica» necesita una lista de datos; se "
                      f"recibió {type(datos).__name__}")
    trace = Trace()
    trace.metodo("estadistica.descriptiva",
                 "mediana y cuartiles por posición, y dispersión con el "
                 "divisor que se declara",
                 why="la media y la mediana no dicen lo mismo cuando hay "
                     "valores extremos: por eso se calculan las dos. Y la "
                     "varianza aparece con divisor n y con n − 1 porque dan "
                     "valores distintos, y cada una es la correcta según el "
                     "uso que se vaya a hacer")
    if isinstance(e, dict) and e.get("pesos"):              # {"datos": [5, 7, 9], "pesos": [1, 2, 3]}
        return _ponderada(peticion, datos, e["pesos"])
    if isinstance(e, dict) and e.get("frecuencias"):        # cada dato, tantas veces como diga su frecuencia
        veces = [probabilidad_base.fraccion(v) for v in e["frecuencias"]]
        if len(veces) != len(datos) or any(v < 0 or v.denominator != 1 for v in veces) or not 0 < sum(veces) <= 100000:
            raise C.error("BAD_INPUT", "hace falta una frecuencia por dato: un número entero de veces, y no más de 100.000 en total")
        datos = [x for x, v in zip(datos, veces, strict=True) for _ in range(int(v))]
        trace.regla("estadistica.frecuencias", f"Cada dato se repite las veces que dice su frecuencia: {len(datos)} datos en total")
    d = E.descriptiva(datos, trace)
    exacto = {"n": d.n, "media": str(d.media), "mediana": str(d.mediana),
              "moda": [str(m) for m in d.modas], "Q1": str(d.q1), "Q3": str(d.q3),
              "varianza (n)": str(d.var_n),
              "cuasivarianza (n − 1)": None if d.var_n1 is None else str(d.var_n1),
              "atípicos": [str(a) for a in d.atipicos]}
    raiz = lambda v: valores_exactos.exactos(expresiones_ast.Root(2, expresiones_ast.Num(Fraction(v))))  # noqa: E731
    exacto["desviación típica (n)"] = f"{mvexpr_presentacion.pretty(raiz(d.var_n))} ≈ {math.sqrt(d.var_n):.10g}" if d.var_n else "0"
    if d.var_n1:
        exacto["desviación típica (n − 1)"] = f"{mvexpr_presentacion.pretty(raiz(d.var_n1))} ≈ {math.sqrt(d.var_n1):.10g}"
    if isinstance(e, dict) and e.get("pide"):               # lo que se ha pedido, lo primero
        pides = [str(p).lower() for p in (e["pide"] if isinstance(e["pide"], (list, tuple)) else [e["pide"]])]
        for pide in pides:
            if extra := E.otra_medida(pide, datos, d):
                exacto["coeficiente de variación" if pide.startswith("coeficiente") else pide] = extra
        exacto = dict(sorted(exacto.items(), key=lambda kv: next((i for i, p in enumerate(pides) if re.match(re.escape(p) + r"(?![a-zñáéíóú])", kv[0].lower())), len(pides))))
    xs, ys = [], []
    for lo, hi, c in d.histograma:
        xs += [lo, lo, hi, hi]
        ys += [0, c, c, 0]
    caja = C.Serie("caja", (float(d.bigotes[0]), float(d.q1), float(d.mediana), float(d.q3),
                            float(d.bigotes[1])), (0.5, 0.5, 0.5, 0.5, 0.5))
    grafica = C.Graph(series=(C.Serie("histograma", tuple(xs), tuple(ys)), caja), x_label="x",
                      y_label="frecuencia",
                      description=f"histograma ({len(d.histograma)} clases, Sturges) y diagrama "
                                  f"de caja: bigotes {d.bigotes[0]}–{d.bigotes[1]}, caja "
                                  f"{d.q1}–{d.q3}, mediana {d.mediana}")
    return _ok(peticion, trace, exacto, "Σ(x − x̄)² = Σx² − n·x̄² y recuento de la mediana "
               "(exactos)", d.texto(), grafica=grafica)


def _agrupada_o_a_escala(peticion: C.Peticion, e: dict, que: str) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import datos_agrupados as DA

    trace = Trace()
    if que != "clases":
        return _ok(peticion, trace, (DA.cambio_de_escala if que == "cambio" else DA.tipificar)(e, trace), "cuenta exacta, con fracciones")
    exacto = DA.agrupados(e, trace)
    clases = [[float(probabilidad_base.fraccion(v)) for v in c] for c in e["clases"]]
    alto = [float(probabilidad_base.fraccion(v)) / (b - a) for v, (a, b) in zip(e["frecuencias"], clases, strict=True)]
    k = clases[0][1] - clases[0][0] if len({round(b - a, 9) for a, b in clases}) == 1 else 1.0
    xs, ys = [v for a, b in clases for v in (a, a, b, b)], [v for h in alto for v in (0.0, h * k, h * k, 0.0)]
    grafica = _grafica([C.Serie("histograma", tuple(xs), tuple(ys))], "x", "frecuencia" if k != 1.0 else "frecuencia por unidad de anchura", "histograma de los datos agrupados")
    return _ok(peticion, trace, exacto, "la varianza, por sus dos fórmulas", grafica=grafica)


def _ponderada(peticion: C.Peticion, datos, pesos) -> C.Resultado:
    x, w = [probabilidad_base.fraccion(v) for v in datos], [probabilidad_base.fraccion(v) for v in pesos]
    if len(x) != len(w) or any(v < 0 for v in w) or not sum(w):
        raise C.error("BAD_INPUT", "hace falta un peso por dato, ninguno negativo y no todos 0")
    trace = Trace()
    trace.metodo("estadistica.ponderada", "Se multiplica cada dato por su peso, se suma y se divide entre la suma de los pesos", why="un dato con el doble de peso cuenta como si estuviera dos veces")
    arriba, abajo = sum((a * b for a, b in zip(x, w, strict=True)), Fraction(0)), sum(w, Fraction(0))
    media = arriba / abajo
    trace.regla("estadistica.ponderada", f"({' + '.join(f'{a}·{b}' for a, b in zip(x, w, strict=True))})/({' + '.join(map(str, w))}) = {arriba}/{abajo} = {media}")
    if sum(((a - media) * b for a, b in zip(x, w, strict=True)), Fraction(0)):
        raise C.error("DISCREPANT", "las diferencias con la media no se compensan")
    return _ok(peticion, trace, {"Media ponderada": str(media), "Sin pesos": str(sum(x, Fraction(0)) / len(x))}, "las diferencias con la media, cada una por su peso, suman 0", "cuenta exacta, con fracciones", aproximado=float(media))


@_con_discrepancia
def _intervalo_confianza(peticion: C.Peticion) -> C.Resultado:
    """``{"parametro": "media", "n": 20, "media": "10.2", "s": "1.5", "nivel": "0.95"}`` y
    variantes (``sigma``, ``datos``, varianza, proporcion, dif_medias, dif_proporciones,
    tamano_media, tamano_proporcion)."""
    from academic_core.domain.circuits.mathlab import estadistica as E

    e = _dict(peticion, "intervalo_confianza")
    trace = Trace()
    I = E.intervalo(e, trace, peticion.semilla)
    exacto: dict = {"intervalo": [f"{I.lo:.10g}", f"{I.hi:.10g}"] if I.lo != I.hi else I.exacto,
                    "estimación": f"{I.estimacion:.10g}"}
    for k, v in I.cuantiles.items():
        exacto[k] = f"{v:.10g}" if isinstance(v, float) else str(v)
    exacto.update({k: (list(v) if isinstance(v, tuple) else v) for k, v in I.extra.items()})
    if str(e.get("parametro", "")).startswith("tamano_"):       # no es un intervalo: es cuánta gente hace falta
        exacto = {"Tamaño de la muestra": f"{int(I.estimacion)}"} | {k: v for k, v in exacto.items() if k not in ("intervalo", "estimación")}
    if I.cobertura is not None:
        trace.verificacion("ic.cobertura", f"cobertura del método en {I.cobertura.muestras} "
                                           f"muestras simuladas: {I.cobertura.texto()} (nominal "
                                           f"{float(I.nivel):g})")
    grafica = None
    if I.lo != I.hi:
        grafica = _grafica([C.Serie("intervalo", (I.lo, I.estimacion, I.hi), (0.0, 0.0, 0.0))],
                           "valor", "", f"{I.texto()}; el punto central es la estimación")
    metodo = "cuantil comprobado por cuadratura" + (" y cobertura simulada del método"
                                                    if I.cobertura is not None else "")
    return _ok(peticion, trace, exacto, metodo, I.texto(), grafica=grafica)


@_con_discrepancia
def _contraste(peticion: C.Peticion) -> C.Resultado:
    """``{"tipo": "media", "n": 25, "media": 52, "s": 5, "mu0": 50, "alternativa": "mayor"}``;
    tipos: media, proporcion, varianza, bondad, independencia."""
    from academic_core.domain.circuits.mathlab import estadistica as E

    e = _dict(peticion, "contraste")
    trace = Trace()
    c = E.contraste(e, trace)
    exacto = {"hipótesis": c.nombre, "estadístico": f"{c.estadistico:.10g}", "ley": c.ley,
              "p-valor": f"{c.p_valor:.10g}", "región crítica": [f"{v:.6g}" for v in c.critico],
              "decisión": "se rechaza H₀" if c.rechaza else "no se rechaza H₀"}
    exacto.update(c.detalle)
    return _ok(peticion, trace, exacto, "p-valor por la función especial y por cuadratura; "
               "región crítica coherente", c.texto(), aproximado=c.p_valor,
               avisos=(f"Hay {c.pocas} casilla{'s' * (c.pocas > 1)} con menos de 5 casos esperados: con tan pocos, el contraste χ² no es de fiar",) if c.pocas else ())


@_con_discrepancia
def _regresion(peticion: C.Peticion) -> C.Resultado:
    """``{"x": [...], "y": [...]}``; con ``"desde"`` (datos, resumen o rectas), las dos rectas, estimaciones y otras curvas: ver ``dos_variables``."""
    from academic_core.domain.circuits.mathlab import estadistica as E

    e = _dict(peticion, "regresion")
    trace = Trace()
    if e.get("desde"):
        return _dos_variables(peticion, e, trace)
    r = E.regresion(e["x"], e["y"], trace)
    xs = [float(probabilidad_base.fraccion(v)) for v in e["x"]]
    ys = [float(probabilidad_base.fraccion(v)) for v in e["y"]]
    a, b = float(r.a), float(r.b)
    grafica = C.Graph(series=(C.Serie("datos", tuple(xs), tuple(ys)),
                              _serie("recta", lambda x: a + b * x, min(xs), max(xs), 2)),
                      x_label="x", y_label="y", description=f"nube de puntos y {r.texto()}")
    exacto = {"a": str(r.a), "b": str(r.b), "r²": str(r.r2), "r": f"{r.r():.10g}",
              "residuos": [str(v) for v in r.residuos],
              "covarianza (n)": str(r.sxy / len(xs)), "covarianza (n − 1)": str(r.sxy / (len(xs) - 1))}
    if e.get("pide"):                                       # lo que se ha pedido, lo primero
        exacto = dict(sorted(exacto.items(), key=lambda kv: (kv[0] != str(e["pide"]), not kv[0].startswith(str(e["pide"])))))
    return _ok(peticion, trace, exacto, "Xᵀe = 0 y Σe² = Syy(1 − r²) exactos", r.texto(),
               grafica=grafica)


def _dos_variables(peticion: C.Peticion, e: dict, trace: Trace) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import dos_variables as DV

    d = DV.dos_variables(e, trace)
    xs, ys = [p[0] for p in d.puntos], [p[1] for p in d.puntos]
    en_x = float(probabilidad_base.fraccion(e["en_x"])) if e.get("en_x") is not None else None
    lejos = [v for v in (*xs, en_x, d.centro[0] if d.centro else None) if v is not None]
    a, b = (min(lejos), max(lejos)) if lejos else (0.0, 1.0)
    if b - a < 1e-9:                                         # solo el punto de las medias: una ventana a su alrededor
        ancho = max(1.0, abs(a) / 2)
        a, b = a - ancho, b + ancho
    series = [C.Serie("datos", tuple(xs), tuple(ys))] if xs else []
    if d.curva is not None:
        series.append(_serie("Y sobre X" if d.otra else "ajuste", d.curva, a, b, 2 if str(e.get("modelo") or "recta") == "recta" else 160))
    if d.otra is not None:
        series.append(_serie("X sobre Y", d.otra, a, b, 2))
    return _ok(peticion, trace, d.exacto, d.como, "", aproximado=d.aproximado, grafica=_grafica(series, "x", "y", "los datos y lo que se ajusta a ellos"))


@_con_discrepancia
def _estimador(peticion: C.Peticion) -> C.Resultado:
    """``{"familia": "poisson", "datos": [2, 3, 1]}`` o ``{"familia": "densidad", "datos":
    [...], "f": "t*x^(t-1)", "parametro": "t", "desde": 0, "hasta": 1, "rango": [0.1, 20]}``."""
    from academic_core.domain.circuits.mathlab import estadistica as E

    e = _dict(peticion, "estimador")
    trace = Trace()
    if e.get("asintotico") or e.get("comparar_ecm"):
        res = E.comparar_ecm_asintotico(str(e["familia"]), str(e.get("parametro", "b")),
                                        int(e.get("n", 100)), e)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in res.items()}
        return _ok(peticion, trace, exacto, "comparación analítica formal de tasas asintóticas de ECM",
                   res["justificacion"])
    r = E.estimadores(str(e["familia"]), e["datos"], trace, e)
    momentos, mv = {f"momentos {k}": _t(v) for k, v in r.momentos.items()}, {f"MV {k}": _t(v) for k, v in r.mv.items()}
    exacto = mv | momentos if e.get("primero") == "mv" else momentos | mv
    lo, hi = r.rango
    grafica = _grafica([_serie("log L", r.logL, lo, hi)], next(iter(r.mv)), "log L",
                       "log-verosimilitud; su máximo es el estimador MV")
    if r.numerico:
        return _numerico(peticion, trace, exacto, "sección áurea sobre log L y bisección de la "
                         "ecuación de momentos", "", grafica=grafica,
                         aproximado=float(next(iter(r.mv.values()))))
    return _ok(peticion, trace, exacto, "fórmula cerrada y máximo numérico de log L "
               "(sección áurea)", "", grafica=grafica)


# ---------------------------------------------------------------------------
# procesos, tablas, comunicaciones, simulación
# ---------------------------------------------------------------------------


@_con_discrepancia
def _proceso(peticion: C.Peticion) -> C.Resultado:
    """``{"tipo": "poisson", "lambda": 2, "consulta": "conteo", "t": 3, "k": 4}``,
    ``{"tipo": "paseo", "p": "1/2", "n": 6, "k": 2}``, ``{"tipo": "wiener", ...}``,
    ``{"tipo": "telegrafo", ...}`` o ``{"tipo": "va", "X": "A*cos(w*t+x)", ...}``."""
    from academic_core.domain.circuits.mathlab import procesos_aprox_normal
    from academic_core.domain.circuits.mathlab import procesos_armonico_fsm
    from academic_core.domain.circuits.mathlab import procesos_estocasticos
    from academic_core.domain.circuits.mathlab import procesos_va

    e = _dict(peticion, "proceso")
    trace = Trace()
    tipo = str(e.get("tipo", "poisson")).lower()
    if tipo == "poisson":
        trace.metodo("proceso.poisson",
                     "conteo de llegadas por la fórmula de Poisson, "
                     "contrastado con una simulación sembrada",
                     why="un proceso de Poisson cuenta eventos en un "
                         "intervalo y su ley depende solo de la longitud del "
                         "intervalo (propiedad de incremento independiente); "
                         "por eso la fórmula da la exacta y la simulación "
                         "solo sirve de segundo camino")
        r = procesos_aprox_normal.poisson_proceso(e, trace, peticion.semilla)
        if r["simulacion"] is None:
            return _numerico(peticion, trace, {"valor": r["exacto"]}, "fórmula exacta sin "
                             "simulación (demasiadas llegadas)", "", aproximado=r["valor"])
        return _ok(peticion, trace, {"valor": r["exacto"]}, "fórmula exacta y simulación "
                   "sembrada de las llegadas", r["simulacion"].texto(), aproximado=r["valor"])
    if tipo in ("wiener", "browniano"):
        r = procesos_estocasticos.proceso_wiener(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "propiedades canónicas del proceso de Wiener y simulación sembrada", "")
    if tipo in ("telegrafo", "telegrafica", "senal_telegrafica"):
        r = procesos_estocasticos.proceso_telegrafo(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "deducción analítica y simulación de saltos Poisson", "")
    if tipo in ("media_movil", "ma"):
        r = procesos_estocasticos.media_movil_discreta(e, trace)
        exacto = {k: str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "autocorrelación analítica y cota de Schwarz", "")
    if tipo in ("estimacion", "estimacion_estocastica", "lmmse", "mmse"):
        r = procesos_estocasticos.estimacion_estocastica(e, trace)
        exacto = {k: str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "principio de ortogonalidad (exacto)", "")
    if tipo in ("puente", "poisson_puente"):
        r = procesos_estocasticos.poisson_puente(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items() if k != "simulacion"}
        return _ok(peticion, trace, exacto, "puente de Poisson por ley binomial e incrementos independientes", "")
    if tipo in ("thinning", "poisson_thinning"):
        r = procesos_estocasticos.poisson_thinning(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "Poisson thinning y teorema multinomial", "")
    if tipo in ("competicion", "competicion_exponenciales", "race"):
        r = procesos_estocasticos.competicion_exponenciales(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "competición de exponenciales y falta de memoria", "")
    if tipo in ("armonico", "cuadratura", "armonico_cuadratura"):
        r = procesos_armonico_fsm.proceso_armonico_cuadratura(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "proceso armónico en cuadratura y WSS", "")
    if tipo in ("fsm_binario", "memoria_finita", "xor_bernoulli"):
        r = procesos_armonico_fsm.proceso_fsm_binario(e, trace, peticion.semilla)
        exacto = {k: f"{v:.10g}" if isinstance(v, float) else str(v) for k, v in r.items()}
        return _ok(peticion, trace, exacto, "FSM estocástica y condición de independencia", "")
    if tipo in ("paseo", "bernoulli", "pm1"):
        trace.metodo("proceso.paseo",
                     "distribución del valor tras n pasos, por enumeración de "
                     "caminos cuando caben",
                     why="con p y 1−p el valor tras n pasos es la suma de n "
                         "saltos, y enumerar los caminos da la ley exacta; "
                         "cuando 2ⁿ es demasiado grande se cambia a las "
                         "fórmulas y se **dice**, porque el coste crece de "
                         "forma exponencial")
        e2 = dict(e)
        e2["tipo"] = "bernoulli" if tipo == "bernoulli" or e.get("modelo") == "bernoulli" else "pm1"
        r = procesos_aprox_normal.paseo(e2, trace)
        exacto = {k: str(v) for k, v in r.items()}
        enumerado = any(s.rule == "paseo.enumeracion" for s in trace)
        if enumerado:
            return _ok(peticion, trace, exacto, "enumeración exacta de los caminos", "")
        return _numerico(peticion, trace, exacto, "fórmulas (sin enumeración, n > 16)", "")
    if tipo == "va":
        trace.metodo("proceso.va",
                     "media, autocorrelación y estacionariedad de un proceso "
                     "definido por X(t, ω)",
                     why="con las variables aleatorias de ω se integra sobre "
                         "la ley de cada una, y R(τ) sale de⟨X(t)·X(t+τ)⟩: "
                         "la estacionariedad se decide comparando R(τ) con "
                         "R(0), no suponiéndola")
        r = procesos_va.proceso_va(str(e["X"]), e["variables"], str(e.get("var", "t")), trace,
                          peticion.semilla)
        exacto = {"E[X(t)]": mvexpr_presentacion.text(r.media), "R(t1, t2)": mvexpr_presentacion.text(r.R),
                  "estacionario (sentido amplio)": "sí" if r.estacionario else "no",
                  "motivo": r.motivo}
        grafica = None
        if r.R_tau is not None:
            exacto["R(τ)"] = mvexpr_presentacion.text(r.R_tau)
            exacto["potencia R(0)"] = mvexpr_presentacion.text(r.potencia)
            libres = sorted(mvexpr_walk.variables(r.R_tau) - {"τ"})
            env = {n: 1.0 for n in libres}
            grafica = _grafica([_serie("R(τ)", lambda tau: float(mvexpr_evaluacion_especiales.valor_real(
                r.R_tau, {**env, "τ": tau}) or 0.0), -6.0, 6.0)], "τ", "R",
                "autocorrelación" + (f" (con {', '.join(libres)} = 1)" if libres else ""))
        return _ok(peticion, trace, exacto, "esperanzas exactas y simulación sembrada de "
                   "R(t1, t2)", "", grafica=grafica)
    raise C.error("BAD_INPUT", f"proceso «{tipo}» (poisson, paseo, wiener, telegrafo, media_movil, estimacion o va)")


@_con_discrepancia
def _tabla_estadistica(peticion: C.Peticion) -> C.Resultado:
    """``{"ley": "t", "gl": 19, "p": "0.975"}`` (cuantil) o ``{"ley": "normal", "x": 1.96}``
    (F); leyes normal, t, chi2, f (``d1``, ``d2``)."""
    e = _dict(peticion, "tabla_estadistica")
    trace = Trace()
    ley = str(e.get("ley", "normal"))
    trace.metodo("tabla.cuantil",
                 f"el cuantil se busca invirtiendo la {ley} con los "
                 "parámetros declarados",
                 why="una tabla de cuantiles es la F de esa ley evaluada en "
                     "un punto, y consultarla es invertir F. El cuantil de t "
                     "y el de normal se parecen pero solo coinciden con "
                     "muchos grados de libertad: por eso los gl son parte del "
                     "enunciado y no un detalle")
    params = {k: v for k, v in e.items() if k in ("gl", "nu", "k", "d1", "d2")}
    if ley in ("t", "student") and "gl" in params:
        params = {"nu": params["gl"]}
    if ley in ("chi2",) and "gl" in params:
        params = {"k": params["gl"]}
    d = probabilidad_distribuciones.distribucion(ley, params, trace)
    if e.get("p") is not None:
        p = float(probabilidad_base.fraccion(e["p"], "p"))
        q = d.cuantil(p)
        Fq = probabilidad_intervalos.F_por_cuadratura(d, q)
        if abs(Fq - p) > 1e-7:
            raise C.error("DISCREPANT", f"F({q}) = {Fq} ≠ {p}")
        trace.regla("tabla.cuantil", f"{d.titulo()}: F(x) = {p} ⇒ x = {q:.10g}; "
                                     f"en tabla {probabilidad_intervalos.redondeo_tabla(q, 3)}",
                    why=f"F por {d.especial or 'su forma cerrada'}; se resuelve F(x) = p")
        trace.verificacion("tabla.cuadratura", f"F({q:.10g}) = {Fq:.12f} integrando la densidad")
        return _ok(peticion, trace, {"cuantil": f"{q:.10g}", "tabla": probabilidad_intervalos.redondeo_tabla(q, 3)},
                   "cuantil por la función especial, comprobado por cuadratura", d.titulo(),
                   aproximado=q)
    x = float(probabilidad_base.fraccion(e["x"], "x"))
    F = d.F(x)
    Fq = probabilidad_intervalos.F_por_cuadratura(d, x)
    if abs(F - Fq) > 1e-8:
        raise C.error("DISCREPANT", f"F({x}) = {F} frente a cuadratura {Fq}")
    trace.regla("tabla.F", f"{d.titulo()}: F({x:g}) = {F:.10g}; en tabla {probabilidad_intervalos.redondeo_tabla(F, 4)}")
    trace.verificacion("tabla.cuadratura", f"cuadratura de la densidad: {Fq:.12f}")
    return _ok(peticion, trace, {"F": f"{F:.10g}", "tabla": probabilidad_intervalos.redondeo_tabla(F, 4),
                                 "1 − F": f"{1 - F:.10g}"},
               "función especial frente a cuadratura", d.titulo(), aproximado=F)


@_con_discrepancia
def _comunicaciones(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "ber", "modulacion": "bpsk", "EbN0_dB": 6}`` (o ``"objetivo": 1e-5``),
    ``{"calculo": "aloha", "G": 0.5, "ranurado": false}``,
    ``{"calculo": "desvanecimiento", "modelo": "rayleigh", "snr_media_db": 20,
    "umbral_db": 10}`` o ``{"calculo": "arq", "protocolo": "retroceso_n", "P": 0.1,
    "a": 2, "N": 7}``."""
    from academic_core.domain.circuits.mathlab import procesos_comunicaciones

    e = _dict(peticion, "comunicaciones")
    trace = Trace()
    calculo = str(e.get("calculo", "ber"))
    if calculo == "ber":
        obj = e.get("objetivo")
        r = procesos_comunicaciones.ber(str(e.get("modulacion", "bpsk")),
                   None if e.get("EbN0_dB") is None else float(probabilidad_base.fraccion(e["EbN0_dB"])),
                   None if obj is None else float(obj), trace, peticion.semilla)
        f = procesos_comunicaciones.BER_MODULACIONES[str(e.get("modulacion", "bpsk")).lower()][1]
        grafica = _grafica([_serie("P_b", lambda db: math.log10(max(f(procesos_comunicaciones.db_a_lineal(db)), 1e-300)),
                                   0.0, 16.0, 160)], "Eb/N0 (dB)", "log₁₀ P_b",
                           f"curva BER de {e.get('modulacion', 'bpsk')} frente a Eb/N0")
        return _ok(peticion, trace, {"P_b": f"{r['P_b']:.6g}", "Eb/N0 (dB)": f"{r['EbN0_dB']:.6g}",
                                     "fórmula": r["formula"]},
                   "fórmula con Q y simulación o cuadratura", "", aproximado=r["P_b"],
                   grafica=grafica)
    if calculo == "aloha":
        ranurado = bool(e.get("ranurado", False))
        G = float(probabilidad_base.fraccion(e.get("G", 0.5), "G"))
        r = procesos_comunicaciones.aloha(G, ranurado, trace, peticion.semilla)
        fun = (lambda g: g * math.exp(-g)) if ranurado else (lambda g: g * math.exp(-2 * g))
        grafica = _grafica([_serie("S(G)", fun, 0.0, 4.0)], "G", "S",
                           f"caudal de ALOHA {'ranurado' if ranurado else 'puro'}")
        return _ok(peticion, trace, {"S": f"{r['S']:.10g}", "S máx": "1/e" if ranurado else "1/(2e)",
                                     "G óptima": f"{r['Gopt']:g}"},
                   "fórmula y simulación sembrada", "", aproximado=r["S"], grafica=grafica)
    if calculo == "desvanecimiento":
        r = procesos_comunicaciones.desvanecimiento(e, trace)
        return _ok(peticion, trace, {"P(fallo)": f"{r['P_fallo']:.10g}"},
                   "forma cerrada (o Q de Marcum) frente a cuadratura", "",
                   aproximado=r["P_fallo"])
    if calculo == "arq":
        r = procesos_comunicaciones.arq(e, trace, peticion.semilla)
        return _ok(peticion, trace, {"U": f"{r['U']:.10g}", "fórmula": r["formula"],
                                     "a": f"{r['a']:.6g}"},
                   "fórmula y simulación sembrada del mismo modelo", "", aproximado=r["U"])
    raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")


@_con_discrepancia
def _montecarlo(peticion: C.Peticion) -> C.Resultado:
    """``{"dist": "exponencial", "parametros": {"lambda": 2}, "suceso": "P(X>1)",
    "muestras": 50000}``: simulación sembrada (semilla de la petición) frente al valor
    exacto, para contrastar cualquier resultado (§8.2 G, «Simulación»)."""
    e = _dict(peticion, "montecarlo")
    trace = Trace()
    d = probabilidad_distribuciones.distribucion(str(e["dist"]), dict(e.get("parametros", {})), trace)
    A, B = probabilidad_intervalos.lee_suceso(str(e["suceso"]))
    n = int(e.get("muestras", 20000))
    if not 100 <= n <= 2_000_000:
        raise C.error("BAD_INPUT", "entre 100 y 2·10⁶ muestras")
    if n * d.coste > 4e7:
        raise C.error("BAD_INPUT", f"{n} muestras de {d.titulo()} son demasiado trabajo "
                                   f"(máximo {int(4e7 / d.coste)})")
    I = A if B is None else A.interseca(B)

    def ind(g):
        while True:
            x = d.muestra(g)
            if B is None or probabilidad_intervalos.en_intervalo(B, x):
                return 1.0 if probabilidad_intervalos.en_intervalo(I, x) else 0.0
    sim = probabilidad_intervalos.simula(ind, n, peticion.semilla)
    v, _ = probabilidad_intervalos.probabilidad_intervalo(d, I)
    if B is not None:
        v /= probabilidad_intervalos.probabilidad_intervalo(d, B)[0]
    trace.metodo("mc.simulacion", f"{n} muestras de {d.titulo()} con semilla {peticion.semilla}",
                 why="cada muestra se genera con el mecanismo de la ley (no invirtiendo F), así "
                     "que contrasta la fórmula de forma independiente")
    dentro = sim.dentro(v, 5)
    trace.verificacion("mc.contraste", f"estimación {sim.texto()}; exacto {v:.10g}: "
                                       f"{'dentro' if dentro else 'FUERA'} de 5 errores típicos")
    sello = V.Seal(V.NUMERIC_ONLY if dentro else V.DISCREPANT, "Monte Carlo sembrado",
                   f"{sim.texto()} frente a {v:.10g}")
    return _finalizar(peticion, trace, {"estimación": f"{sim.valor:.6g}",
                                        "error típico": f"{sim.error_tipico:.2g}",
                                        "exacto": f"{v:.10g}"}, aproximado=sim.valor,
                      error=sim.error_tipico, sello=sello)


C.registrar("probabilidad", _probabilidad)
C.registrar("variable_aleatoria", _variable_aleatoria)
C.registrar("vector_aleatorio", _vector_aleatorio)
C.registrar("aproximacion_normal", _aproximacion_normal)
C.registrar("estadistica", _estadistica)
C.registrar("intervalo_confianza", _intervalo_confianza)
C.registrar("contraste", _contraste)
C.registrar("regresion", _regresion)
C.registrar("estimador", _estimador)
C.registrar("proceso", _proceso)
C.registrar("tabla_estadistica", _tabla_estadistica)
C.registrar("comunicaciones", _comunicaciones)
C.registrar("montecarlo", _montecarlo)
