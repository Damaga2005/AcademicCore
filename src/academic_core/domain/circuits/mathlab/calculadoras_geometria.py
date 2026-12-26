# SPDX-License-Identifier: MIT
"""Geometría analítica: puntos, rectas, planos y cónicas.

Spec: MATH_LAB §8.2 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: geometria.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import conicas_elementos, contrato as C
from academic_core.domain.circuits.mathlab import cuasipolinomios, mvexpr_parser, mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab import rectas_del_espacio as R
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar, con_discrepancia
from academic_core.domain.circuits.mathlab.trace import VERIFICACION, Trace

_CALCULOS = "dos_puntos, punto_pendiente, tres_puntos, cuatro_puntos, centro_radio, foco_directriz, dos_focos, punto_recta, punto_plano, dos_rectas, dos_planos, recta_plano, rectas_espacio, punto_recta_espacio, conica, cuadrica, coordenadas"

#: cálculo → (qué se hace, por qué)
_METODOS = {
    "dos_puntos": ("Se resta un punto del otro", "la diferencia es el vector que lleva de uno a otro: da la dirección de la recta y, con su módulo, la distancia"),
    "punto_pendiente": ("Se escribe la recta con el punto y la pendiente", "y − y₀ = m·(x − x₀) pasa por el punto y sube m por cada unidad que avanza"),
    "centro_radio": ("Se escribe que la distancia al centro es el radio", "elevada al cuadrado, la distancia de (x, y) al centro es (x − a)² + (y − b)²"),
    "foco_directriz": ("Se igualan la distancia al foco y la distancia a la directriz", "es lo que define a una parábola"),
    "dos_focos": ("Se escribe lo que cumplen las distancias a los dos focos", "en la elipse la suma no cambia, y en la hipérbola, la diferencia; siempre es 2a"),
    "cuatro_puntos": ("Se toman tres aristas que salen del mismo vértice", "su producto mixto es, sin el signo, seis veces el volumen del tetraedro"),
    "tres_puntos": ("Se toman dos lados del triángulo como vectores", "su producto vectorial es perpendicular a los dos y su módulo es el doble del área"),
    "punto_recta": ("Se usa el vector normal de la recta", "la distancia se mide en perpendicular, y los coeficientes de x e y dan esa dirección"),
    "punto_plano": ("Se usa el vector normal del plano", "la distancia se mide en perpendicular, y los coeficientes de x, y, z dan esa dirección"),
    "dos_rectas": ("Se comparan los vectores normales", "si son proporcionales, las rectas son paralelas o la misma; si no, se cortan en un punto"),
    "dos_planos": ("Se comparan los vectores normales", "si son proporcionales, los planos son paralelos o el mismo; si no, se cortan en una recta"),
    "recta_plano": ("Se sustituye el punto que recorre la recta en el plano", "queda una ecuación con una sola incógnita, el parámetro t"),
    "rectas_espacio": ("Se miran los vectores directores y el que une las rectas", "su producto mixto es cero justo cuando las dos rectas caben en un mismo plano"),
    "punto_recta_espacio": ("Se busca el punto de la recta más cercano", "el vector que los une es perpendicular al vector director"),
    "cuadrica": ("Se completan cuadrados y se cuentan los signos", "la forma de la superficie solo depende de cuántos cuadrados suman, cuántos restan y qué número queda"),
    "conica": ("Se busca el centro y se quitan los términos que sobran", "con los ejes de la propia curva la ecuación queda en su forma reducida, y ahí se leen los elementos"),
}


@con_discrepancia
def _geometria(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "dos_puntos", "A": [1, 2], "B": [3, 6]}``, ``tres_puntos`` (A, B, C), ``punto_recta`` y ``punto_plano`` (P y la ecuación),
    ``dos_rectas`` y ``dos_planos`` (dos ecuaciones), ``recta_plano`` (P, v y la ecuación), ``rectas_espacio`` (P, u, Q, v, o las dos rectas escritas),
    ``punto_recta_espacio`` (P y la recta), ``conica`` (ecuación) y ``construye`` (una recta o un plano con condiciones)."""
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", f"se espera {{'calculo': ...}}; cálculos: {_CALCULOS}")
    calculo, trace = str(e.get("calculo", "")), Trace()

    def dato(clave: str) -> object:
        if e.get(clave) in (None, "", []):
            raise C.error("BAD_INPUT", f"falta «{clave}»")
        return e[clave]

    def pt(clave: str) -> G.Punto:
        return G.punto(dato(clave), f"«{clave}»")
    if calculo in _METODOS:
        trace.metodo(f"geometria.{calculo}", _METODOS[calculo][0], why=_METODOS[calculo][1])
    grafica, avisos = None, []
    from academic_core.domain.circuits.mathlab import geometria_con_letras as L

    otra = {"dos_puntos": "B", "punto_recta": "recta", "punto_plano": "plano"}.get(calculo)
    if otra and L.con_letras(dato("A" if otra == "B" else "P"), dato(otra)):
        out = L.dos_puntos(dato("A"), dato("B"), trace) if otra == "B" else L.punto_y_objeto(dato("P"), str(dato(otra)), trace)
        return _finalizar(peticion, trace, out, sello=V.Seal(V.VERIFIED, "con números en las letras, la geometría exacta da lo mismo", ""))
    if calculo == "dos_puntos":
        out = G.dos_puntos(pt("A"), pt("B"), trace)
        detalle = "los puntos cumplen la ecuación"
    elif calculo == "punto_pendiente":
        out = G.punto_pendiente(pt("P"), dato("m"), trace)
        detalle = "el punto cumple la ecuación"
    elif calculo == "centro_radio":
        out = G.centro_radio(pt("O"), pt("P") if e.get("P") else dato("radio"), trace)
        detalle = "los puntos cumplen la ecuación"
    elif calculo == "cuatro_puntos":
        out = G.cuatro_puntos(pt("A"), pt("B"), pt("C"), pt("D"), trace)
        detalle = "un tercio del área de la base por la altura da el mismo volumen"
    elif calculo == "tres_puntos":
        out = G.tres_puntos(pt("A"), pt("B"), pt("C"), trace)
        if "Área del triángulo" in out:
            from academic_core.domain.circuits.mathlab import geometria_del_triangulo

            out |= geometria_del_triangulo.elementos(pt("A"), pt("B"), pt("C"), trace)
        detalle = "los tres puntos cumplen la ecuación"
    elif calculo in ("punto_recta", "punto_plano"):
        p, clave = pt("P"), calculo.removeprefix("punto_")
        if len(p) != (2 if clave == "recta" else 3):
            raise C.error("BAD_INPUT", "con una recta del plano el punto lleva dos coordenadas; con un plano, tres")
        out = G.punto_y_objeto(p, G.ecuacion(str(dato(clave)), len(p)), trace)
        detalle = "la proyección cumple la ecuación y está a esa distancia"
    elif calculo in ("dos_rectas", "dos_planos"):
        n = 2 if calculo == "dos_rectas" else 3
        r, s = (("recta", "recta2") if n == 2 else ("plano", "plano2"))
        out = G.dos_objetos(G.ecuacion(str(dato(r)), n), G.ecuacion(str(dato(s)), n), trace)
        detalle = "el corte cumple las dos ecuaciones"
    elif calculo == "recta_plano":
        out = G.recta_y_plano(*(R.lee(str(e["recta"])) if e.get("recta") else (pt("P"), pt("v"))), G.ecuacion(str(dato("plano")), 3), trace)
        detalle = "el corte cumple la ecuación"
    elif calculo == "rectas_espacio":
        r, s = (R.lee(str(dato("recta"))), R.lee(str(dato("recta2")))) if e.get("recta") else ((pt("P"), pt("u")), (pt("Q"), pt("v")))
        if e.get("recta"):
            trace.regla("geometria.directores", f"Un punto y el vector de cada recta: {G.parametricas(*r)}; y {G.parametricas(*s)}")
        out = G.dos_rectas(*r, *s, trace)
        detalle = "los puntos más cercanos están a esa distancia, en perpendicular"
    elif calculo == "punto_recta_espacio":
        out = R.punto_y_recta(pt("P"), *R.lee(str(dato("recta"))), trace)
        detalle = "la distancia sale igual por dos caminos"
    elif calculo == "construye":
        from academic_core.domain.circuits.mathlab import rectas_y_planos_pedidos

        out = rectas_y_planos_pedidos.construye(e, trace)
        detalle = "cada condición, mirada en lo que ha salido"
    elif calculo == "triangulo_rectangulo":
        from academic_core.domain.circuits.mathlab import geometria_encadenada

        largo = mvexpr_valor_exacto.exact_value(cuasipolinomios.limpio(mvexpr_parser.parse(f"({dato('longitud_hipotenusa')})^2")))
        if largo is None:
            raise C.error("BAD_INPUT", "la longitud tiene que ser un número, como 3 o sqrt(2)")
        out = geometria_encadenada.triangulo_rectangulo(R.lee(str(dato("cateto"))), R.lee(str(dato("hipotenusa"))), Fraction(largo), trace)
        detalle = "el ángulo recto y la longitud de la hipotenusa, medidos en el triángulo que ha salido"
    elif calculo == "letra":
        # {"calculo": "letra", "que": "perpendiculares", "ecuaciones": ["y = k*x + 1", "y = 2*x - 3"], "letra": "k"}
        from academic_core.domain.circuits.mathlab import letra_en_vectores

        if e.get("puntos"):                                     # {"calculo": "letra", "que": "alineados", "puntos": [[1, 2], [2, 4], [3, "k"]], "letra": "k"}
            out = letra_en_vectores.alineados(e["puntos"], str(dato("letra")), trace)
            return _finalizar(peticion, trace, out, sello=V.Seal(V.VERIFIED, "cada valor, puesto en los puntos y medido", ""))
        dadas = dato("ecuaciones")
        out, avisos = letra_en_vectores.objetos(str(dato("que")), dadas if isinstance(dadas, list) else [q.strip() for q in str(dadas).split(";") if q.strip()], str(dato("letra")), trace)
        avisos = list(avisos)
        detalle = "cada valor, puesto en las ecuaciones y medido"
    elif calculo == "coordenadas":
        # {"calculo": "coordenadas", "P": [1, "sqrt(3)"], "origen": "cartesianas", "sistema": "polares"}, o con "ecuacion" en vez de P
        from academic_core.domain.circuits.mathlab import cambio_de_coordenadas

        de, a = str(e.get("origen") or "cartesianas"), str(e.get("sistema") or "polares")
        if e.get("ecuacion"):
            if {de, a} != {"cartesianas", "polares"}:
                raise C.error("BAD_INPUT", "una ecuación se pasa de cartesianas a polares o al revés")
            ec = str(e["ecuacion"])
            sale = cambio_de_coordenadas.a_polares(ec, trace) if a == "polares" else cambio_de_coordenadas.a_cartesianas(ec, trace)
            bien = cambio_de_coordenadas.comprueba(ec, sale) if a == "polares" else cambio_de_coordenadas.comprueba(sale, ec)
            return _finalizar(peticion, trace, {f"En {a}": sale}, sello=V.Seal(V.VERIFIED if bien else V.NUMERIC_ONLY if bien is None else V.DISCREPANT, "puntos de una, puestos en la otra", ""))
        p = dato("P")
        out = cambio_de_coordenadas.punto(p if isinstance(p, list) else [c for c in str(p).strip("()[] ").split(",")], de, a, trace)
        detalle = "el módulo y el ángulo, con el cuadrante de los signos"
    elif calculo == "tres_planos":
        from academic_core.domain.circuits.mathlab import tres_planos

        out = tres_planos.posicion([G.ecuacion(str(dato(k)), 3) for k in ("plano", "plano2", "plano3")], trace)
        detalle = "los rangos y cada pareja de planos cuentan lo mismo"
    elif calculo == "figura":
        # {"calculo": "figura", "figura": "rectángulo", "datos": {"perímetro": 20, "base": 4}, "pide": "área"}
        from academic_core.domain.circuits.mathlab import figuras_y_cuerpos

        medidas = dato("datos")
        if not isinstance(medidas, dict):
            medidas = dict((p.strip() for p in t.split("=", 1)) for t in str(medidas).split(";") if t.count("=") == 1)
        out = figuras_y_cuerpos.mide(str(dato("figura")), medidas, str(e.get("pide") or ""), trace)
        detalle = "las medidas que salen dan los datos de partida"
    elif calculo == "cubo":
        from academic_core.domain.circuits.mathlab import geometria_encadenada

        out = geometria_encadenada.cubo(pt("P"), G.ecuacion(str(dato("plano")), 3), trace)
        detalle = "el otro vértice está en el plano, en perpendicular, y a la distancia que da la fórmula"
    elif calculo == "cadena":
        # {"calculo": "cadena", "objetos": ["A = (1, 0, 2)", "π = x + y + z = 1"], "pide": "distancia(A, π)"}
        from academic_core.domain.circuits.mathlab import geometria_encadenada

        lista = dato("objetos")
        out = geometria_encadenada.encadena(lista if isinstance(lista, list) else [o for o in str(lista).split(";") if o.strip()], str(dato("pide")), trace)
        detalle = "cada cosa construida, puesta en las condiciones que la definen"
    elif calculo == "cuadrica":                             # {"calculo": "cuadrica", "ecuacion": "x^2 + y^2 - z^2 = 1"}
        from academic_core.domain.circuits.mathlab import cuadricas_por_ecuacion

        out = cuadricas_por_ecuacion.analiza(str(dato("ecuacion")), trace)
        if not cuadricas_por_ecuacion.comprueba(str(dato("ecuacion")), out["Tipo"]):
            raise C.error("DISCREPANT", "los signos no coinciden con los de los autovalores")
        detalle = "los signos de los autovalores, hallados aparte, son los mismos"
    elif calculo in ("conica", "foco_directriz", "dos_focos"):
        if calculo == "dos_focos":                          # {"calculo": "dos_focos", "F1": [3, 0], "F2": [-3, 0], "a2": 25}: a2 es el semieje, al cuadrado
            ecuacion = G.dos_focos(pt("F1"), pt("F2"), 4 * G.punto([dato("a2"), 0], "«a2»")[0], trace)
        else:
            ecuacion = str(dato("ecuacion")) if calculo == "conica" else G.foco_directriz(pt("foco"), G.ecuacion(str(dato("directriz")), 2), trace)
        con = conicas_elementos.analiza(ecuacion, trace)
        if calculo != "conica":
            con.datos = {"Ecuación": ecuacion.replace("^2", "²").replace("*", "·")} | con.datos
        out = con.datos
        detalle = f"{con.comprobada} puntos de la curva medidos hasta los focos" if con.focos else f"{con.comprobada} puntos probados en la ecuación de partida"
        ramas = conicas_elementos.trazo(con)
        if ramas:
            grafica = C.Graph(series=tuple(C.Serie(con.tipo if i == 0 else "", tuple(xs), tuple(ys), ()) for i, (xs, ys) in enumerate(ramas)), x_label="x", y_label="y", description=con.tipo)
        if not con.exacta:
            avisos.append("los ejes están girados un ángulo sin valor exacto sencillo: los focos, los vértices y los semiejes van con decimales")
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»; cálculos: {_CALCULOS}")
    if isinstance(e.get("pide"), (list, tuple)) or e.get("pide") and calculo in ("punto_recta", "punto_plano"):      # varias cosas, por su nombre o por un trozo
        pides = [str(p) for p in (e["pide"] if isinstance(e["pide"], (list, tuple)) else [e["pide"]])]
        out = {k: v for k, v in sorted(out.items(), key=lambda kv: next((i for i, p in enumerate(pides) if p.lower() in kv[0].lower()), len(pides)) if kv[0] else -1)}
    elif (primero := str(e.get("pide") or "")) and calculo in ("dos_puntos", "tres_puntos"):
        if primero == "¿Alineados?":
            out = {"¿Están alineados?": "Sí" if "" in out else "No"} | {k: v for k, v in out.items() if k}
        elif primero in out:
            out = {primero: out[primero]} | out
    if trace.steps and trace.steps[-1].kind == VERIFICACION:       # la comprobación ya dice con qué: que no salga dos veces seguidas
        detalle = trace.steps.pop().label
        detalle = detalle[:1].lower() + detalle[1:]
    return _finalizar(peticion, trace, out, sello=V.Seal(V.VERIFIED, detalle, ""), grafica=grafica, avisos=tuple(avisos))


C.registrar("geometria", _geometria)
