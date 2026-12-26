# SPDX-License-Identifier: MIT
"""Calculadoras de vectorial, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_vectorial.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: vectorial.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _expr, _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _vectorial_calc(peticion: C.Peticion) -> C.Resultado:
    """ML-7: integrales de línea y de superficie, potencial y teoremas.

    ``{"calculo": "circulacion"|"linea_escalar"|"potencial"|"rotacional"|
    "divergencia"|"flujo"|"superficie_escalar"|"green"|"stokes"|"gauss"|
    "cuadrica"|"parametriza"|"tangente_curva"|"plano_tangente", "campo",
    "f", "curva", "superficie", "region", "sistema", "borde", "superficies",
    "matriz", "b", "c"}``.
    """
    from academic_core.domain.circuits.mathlab import vectorial_cuadricas
    from academic_core.domain.circuits.mathlab import vectorial_curvas
    from academic_core.domain.circuits.mathlab import vectorial_potencial
    from academic_core.domain.circuits.mathlab import vectorial_superficies
    from academic_core.domain.circuits.mathlab import vectorial_teoremas

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: circulacion, "
                      "linea_escalar, potencial, rotacional, divergencia, flujo, "
                      "superficie_escalar, green, stokes, gauss")
    calculo = str(e["calculo"])
    trace = Trace()
    if calculo != "curvatura":                              # esa trae su propia explicación
        trace.metodo(f"vectorial.{calculo}",
                     "el cálculo se hace sobre la curva o la superficie "
                     "parametrizada, con la normal orientada",
                     why="una integral de línea o de superficie es un integral "
                         "paramétrico, y la orientación decide el signo: por eso "
                         "la normal es r_u × r_v y no «la que toque». En los "
                         "teoremas se calculan los dos lados y se comparan, que "
                         "es lo que hace visible un error de orientación")
    _METODO_VECTORIAL = {
        "circulacion": "circulación por Green cuando la curva es cerrada",
        "potencial": "potencial por integración línea a línea, comprobando rot F = 0",
        "flujo": "flujo por la superficie, con el sentido elegido",
        "green": "Green: el mismo valor por la curva y por el doble integral",
        "stokes": "Stokes: el mismo valor por la curva y por la superficie",
        "gauss": "Gauss: el mismo valor por la superficie y por el volumen",
    }
    if calculo in _METODO_VECTORIAL:
        trace.metodo(f"vectorial.{calculo}.metodo", _METODO_VECTORIAL[calculo],
                     why="el teorema convierte un integral difícil en otro "
                         "fácil: conviene elegir el que se pueda calcular y "
                         "comparar los dos, porque la coincidencia es la "
                         "prueba de que la orientación es la correcta")

    def dato(k):
        if k not in e:
            raise C.error("BAD_INPUT", f"falta '{k}' para «{calculo}»")
        return e[k]

    def escalar():
        """La función que se integra, «f» o «campo»; sin ella, 1 (la longitud o el área)."""
        f = e.get("f", e.get("campo", "1"))
        if isinstance(f, (list, tuple)):
            raise C.error("BAD_INPUT", f"«{calculo}» integra una función, no un campo de vectores: para F·dr o F·dS están circulacion y flujo")
        return f
    valores = []
    if calculo == "circulacion":
        v = vectorial_curvas.circulacion(dato("campo"), dato("curva"), trace)
        texto, valores = "∫ F·dr = " + v.texto(), [v]
        try:
            w = vectorial_curvas.circulacion_por_potencial(e["campo"], e["curva"], Trace())
            if abs(w.numerico - v.numerico) <= 1e-7 * max(1.0, abs(v.numerico)):
                trace.verificacion("vect.potencial_coincide",
                                   "φ(final) − φ(inicio) da lo mismo (campo conservativo)")
        except (ValidationError, UnsupportedError):
            pass
    elif calculo == "linea_escalar":
        v = vectorial_curvas.linea_escalar(escalar(), dato("curva"), trace)
        texto, valores = "∫ f ds = " + v.texto(), [v]
    elif calculo == "potencial":
        phi = vectorial_potencial.potencial(dato("campo"), trace)
        sello = V.Seal(V.VERIFIED, "∇φ = F comprobado", mvexpr_presentacion.text(phi))
        local = "vect.potencial_local" in trace.to_text()
        return _finalizar(peticion, trace, "φ = " + mvexpr_presentacion.text(phi) + " + C"
                          + (" (potencial LOCAL: F es singular en parte del plano/espacio)"
                             if local else ""), aproximado=None, sello=sello,
                          avisos=(("rot F = 0 con F singular: el potencial solo vale en "
                                   "regiones simplemente conexas que eviten la singularidad",)
                                  if local else ()))
    elif calculo in ("potencial_vectorial", "vector_potencial"):
        G = vectorial_potencial.potencial_vectorial(dato("campo"), trace)
        texto = "(" + ", ".join(mvexpr_presentacion.text(c) for c in G) + ")"
        sello = V.Seal(V.VERIFIED, "∇ × G = F comprobado", texto)
        return _finalizar(peticion, trace, "G = " + texto, aproximado=None, sello=sello)
    elif calculo in ("rotacional", "divergencia"):
        r = (vectorial_potencial.rotacional(dato("campo"), trace) if calculo == "rotacional"
             else [vectorial_potencial.divergencia(dato("campo"), trace)])
        texto = "(" + ", ".join(mvexpr_presentacion.text(c) for c in r) + ")" if len(r) > 1 else mvexpr_presentacion.text(r[0])
        sello = V.Seal(V.VERIFIED, "derivadas exactas", texto)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
    elif calculo == "cuadrica":
        r = vectorial_cuadricas.cuadrica(dato("matriz"), e.get("b"), e.get("c", 0), trace)
        mas, menos, ceros = r["signatura"]
        out = {"Tipo": r["tipo"], "Signos de los autovalores": f"{mas} positivos, {menos} negativos y {ceros} nulos"}
        if r["centro"] is not None and r["tipo"] != "no tiene ningún punto real":
            out["Punto" if r["tipo"] == "un punto" else "Centro"] = "(" + ", ".join(str(v) for v in r["centro"]) + ")"
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "contando los signos de la parte cuadrática y de la matriz ampliada, con fracciones", ""))
    elif calculo == "curvas_nivel":
        from academic_core.domain.circuits.mathlab import conicas_cuadricas

        r = conicas_cuadricas.curvas_nivel(dato("f"), e.get("variables", ("x", "y")), str(e.get("k", "k")),
                            trace)
        texto = (f"f = {r.forma_canonica}; centro ({r.centro[0]}, {r.centro[1]}); "
                 + "; ".join(f"{cond}: {tipo}" for cond, tipo in r.familias)
                 + (f"; radio = {r.radio}" if r.radio else ""))
        sello = V.Seal(V.VERIFIED, "forma canónica comprobada como identidad de polinomios",
                       texto)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
    elif calculo == "angulo_curvas":
        from academic_core.domain.circuits.mathlab import geometria_local_rn as DF

        cos, theta, u, v, ok = DF.angulo_curvas(dato("curvas"), dato("punto"), trace)
        texto = f"cos θ = {mvexpr_presentacion.text(cos)}; θ = {mvexpr_presentacion.text(theta)}"
        sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT,
                       "tangentes exactas en P; ángulo contrastado en coma flotante", texto)
        return _finalizar(peticion, trace, texto, aproximado=mvexpr_evaluacion_especiales.evaluate(theta), sello=sello)
    elif calculo == "curvatura":
        # {"calculo": "curvatura", "r": ["t", "t^2"], "var": "t", "t0": "1"}
        from academic_core.domain.circuits.mathlab import curvatura as CU

        if not isinstance(dato("r"), (list, tuple)):
            raise C.error("BAD_INPUT", "la curva va por componentes: ['t', 't^2']")
        t_ = str(e.get("var") or "t")
        r_ = [_expr(str(x)) for x in e["r"]]
        donde = e.get("t0")
        punto_ = None if donde in (None, "") else _expr(str(donde))
        out = CU.calcula(r_, t_, punto_, trace)
        x_ = 0.7 if punto_ is None else mvexpr_evaluacion_especiales.valor_real(punto_, {})
        otra = None if x_ is None else CU.por_puntos(r_, t_, x_)
        k_ = None if x_ is None else mvexpr_evaluacion_especiales.valor_real(out["Curvatura"], {t_: x_})
        bien = None not in (otra, k_) and abs(otra - k_) < 1e-3 * max(1.0, abs(k_))
        sello = V.Seal(V.VERIFIED if bien else V.NUMERIC_ONLY if None in (otra, k_) else V.DISCREPANT, "la circunferencia por tres puntos muy juntos de la curva", "" if None in (otra, k_) else f"{k_:.6g} / {otra:.6g}")
        return _finalizar(peticion, trace, out, aproximado=None, sello=sello)
    elif calculo in ("tangente_curva", "plano_tangente"):
        from academic_core.domain.circuits.mathlab import geometria_local_rn as DF

        if calculo == "tangente_curva":
            curva = dato("curva")
            if isinstance(curva, dict) and "F" in curva and "G" in curva:
                # curva como intersección de dos superficies F = 0, G = 0
                r = DF.tangente_interseccion(curva["F"], curva["G"], dato("punto"), trace)
            elif not isinstance(curva, dict) or "r" not in curva:
                raise C.error("BAD_INPUT", "curva: {'r': [...], 't': 't'} y 't0', o "
                              "{'F': ..., 'G': ...} y 'punto'")
            else:
                t_ = str(curva.get("t", "t"))
                t0 = (dato("t0") if "t0" in e else
                      DF.parametro_en_punto(curva["r"], t_, dato("punto"), trace))
                r = DF.recta_tangente(curva["r"], t_, t0, trace)
        else:
            tipo = str(e.get("tipo", "parametrico"))
            if tipo == "parametrico":
                S = dato("superficie")
                if not isinstance(S, dict) or "r" not in S:
                    raise C.error("BAD_INPUT", "superficie: {'r': [...], 'u', 'v'} con "
                                  "'u0', 'v0'")
                r = DF.plano_tangente_parametrico(S["r"], str(S.get("u", "u")),
                                                  str(S.get("v", "v")), dato("u0"),
                                                  dato("v0"), trace)
            elif tipo == "implicito":
                r = DF.plano_tangente_implicito(dato("F"), dato("punto"), trace)
            elif tipo == "grafica":
                r = DF.plano_tangente_grafica(dato("f"), dato("punto"), e.get("valor"), trace)
            else:
                raise C.error("BAD_INPUT", "tipo: parametrico, implicito o grafica")
        texto = r.texto()
        sello = V.Seal(V.VERIFIED, "derivadas exactas evaluadas en el punto; regularidad "
                       "comprobada", texto)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello,
                          avisos=(() if r.regular else
                                  ("punto singular: la fórmula no da recta/plano tangente",)))
    elif calculo == "parametriza":
        r = vectorial_cuadricas.parametriza(dato("curva"), trace)
        texto = "r(t) = (" + ", ".join(r["r"]) + "), t ∈ [" + r["t"][0] + ", " + r["t"][1] + "]"
        sello = V.Seal(V.VERIFIED, "curva estándar con ecuación conocida", texto)
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
    elif calculo == "flujo":
        S = dato("superficie")
        if isinstance(S, dict) and "frontera_de" in S:
            # una pieza de la frontera de un sólido dado por desigualdades: la
            # parametrización y la normal exterior las pone el motor
            R = vectorial_cuadricas.region_revolucion(S["frontera_de"], trace)
            pieza = str(S.get("pieza", "lateral exterior"))
            if pieza not in R["piezas"]:
                raise C.error("BAD_INPUT", f"pieza «{pieza}»; hay: {', '.join(R['piezas'])}")
            S = R["piezas"][pieza]
            e = {**e, "superficie": S}
        v = vectorial_superficies.flujo(dato("campo"), S, trace)
        texto, valores = "∬ F·dS = " + v.texto(), [v]
    elif calculo == "superficie_escalar":
        v = vectorial_superficies.superficie_escalar(escalar(), dato("superficie"), trace)
        texto, valores = "∬ f dS = " + v.texto(), [v]
    elif calculo in ("green", "stokes", "gauss"):
        if calculo == "green":
            T = vectorial_teoremas.green(dato("campo"), dato("region"), str(e.get("sistema", "cartesianas")),
                         e.get("borde"), trace)
        elif calculo == "stokes":
            T = vectorial_teoremas.stokes(dato("campo"), dato("superficie"), e.get("borde"), trace)
        else:
            reg = dato("region")
            extra = ""
            if isinstance(reg, dict) and "desigualdades" in reg:
                R = vectorial_cuadricas.region_revolucion(reg["desigualdades"], trace)
                piezas = R["piezas"]
                T = vectorial_teoremas.gauss(dato("campo"), R["limites"], "cilindricas",
                             e.get("superficies") or list(piezas.values()), trace)
                if not e.get("superficies"):
                    extra = "; " + "; ".join(
                        f"flujo por {n} = {vectorial_superficies.flujo(dato('campo'), S_, Trace()).texto()}"
                        for n, S_ in piezas.items())
            else:
                T = vectorial_teoremas.gauss(dato("campo"), reg, str(e.get("sistema", "cartesianas")),
                             e.get("superficies"), trace)
        texto = T.texto() + (extra if calculo == "gauss" else "")
        valores = [T.lado_a[1]] + ([T.lado_b[1]] if T.lado_b else [])
        if T.coinciden is False:
            sello = V.Seal(V.DISCREPANT, "los dos lados del teorema no coinciden", texto)
            return _finalizar(peticion, trace, texto, aproximado=T.lado_a[1].numerico,
                              sello=sello, avisos=("revisa orientación e hipótesis",))
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    grafica = None
    if calculo in ("circulacion", "linea_escalar") and "curva" in e:
        curvas = vectorial_curvas.grafica_curva(e["curva"])
        if curvas:
            grafica = C.Graph(series3d=tuple(curvas),
                              description="el camino parametrizado que se recorre")
    elif calculo in ("flujo", "superficie_escalar") and "superficie" in e:
        mallas = vectorial_curvas.grafica_superficie(e["superficie"])
        if mallas:
            grafica = C.Graph(mallas=tuple(mallas),
                              description="la superficie parametrizada que se integra")
    if all(v.exacto is not None for v in valores):
        sello = V.Seal(V.VERIFIED, "primitivas comprobadas y cuadratura independiente"
                       + ("; los dos lados del teorema coinciden" if len(valores) > 1 else ""),
                       texto)
        return _finalizar(peticion, trace, texto, aproximado=valores[0].numerico, sello=sello,
                          grafica=grafica)
    sello = V.Seal(V.NUMERIC_ONLY, "cuadratura tanh-sinh", texto)
    return _finalizar(peticion, trace, texto, aproximado=valores[0].numerico, sello=sello,
                      avisos=("sin primitiva exacta en algún paso: valor numérico",),
                      grafica=grafica)


C.registrar("vectorial", _vectorial_calc)
