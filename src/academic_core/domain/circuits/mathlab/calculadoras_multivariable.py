# SPDX-License-Identifier: MIT
"""Calculadoras de multivar, espacios y algebra, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_multivariable.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: multivar, algebra, espacios.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import calculadoras_matrices_letras
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _es_constante,
    _expresion_de,
    _finalizar,
    con_discrepancia,
    pliega_constante,
)
from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factorizar
from academic_core.domain.circuits.mathlab.calculadoras_operadores_numericos import _en_un_punto
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _multivar(peticion: C.Peticion) -> C.Resultado:
    """ML-5: varias variables exactas donde son exactas.

    ``{"calculo": "limites"|"direccional"|"jacobiana"|"cadena"|"implicita"|
    "hessiana"|"criticos"|"taylor2"|"lagrange"|"extremos"|"continuidad"|
    "diferenciable", ...}`` con `expr`, `valor` (f(p) si f es a trozos),
    `vars`, `punto`, `direccion`, `fs`, `sust`+`t`, `ligadura`, `centro`,
    `recinto` según el cálculo.
    """
    from academic_core.domain.circuits.mathlab import calculo_hessiano
    from academic_core.domain.circuits.mathlab import criticos_taylor_lagrange
    from academic_core.domain.circuits.mathlab import extremos_recinto
    from academic_core.domain.circuits.mathlab import limites_direccionales

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: limites, "
                      "direccional, jacobiana, cadena, implicita, hessiana, criticos, "
                      "taylor2, lagrange, extremos, continuidad, diferenciable")
    avisos: tuple[str, ...] = ()
    calculo = str(e["calculo"])
    vars = [str(v) for v in e.get("vars", ["x", "y"])]

    def _punto() -> dict:
        p = e.get("punto")
        if not isinstance(p, dict) or any(v not in p for v in vars):
            raise C.error("BAD_INPUT", f"falta el 'punto' con {', '.join(vars)} para «{calculo}»")
        return dict(p)

    trace = Trace()
    numerico = False
    if calculo == "optimiza":
        # {"calculo": "optimiza", "expr": "x*y", "sujeto": "2x + 2y = 20", "busca": "máximo", "nombres": {"x": "base"}, "mide": "Área"}
        from academic_core.domain.circuits.mathlab import optimizacion_con_ligaduras

        datos = [tuple(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(lado)) for lado in d.split("=")) for d in str(e.get("sujeto") or "").split(";") if d.strip()]
        busca = str(e.get("busca") or "").lower().replace("á", "a").replace("í", "i")
        if any(len(d) != 2 for d in datos) or not busca.startswith(("max", "min")):
            raise C.error("BAD_INPUT", "los datos se escriben como igualdades, separadas por punto y coma, y lo que se busca es «máximo» o «mínimo»")
        f = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(e.get("expr") or "")))
        valores, optimo, decimal = optimizacion_con_ligaduras.optimiza(f, datos, busca.startswith("max"), e.get("positivas", True) is not False, trace)
        nombres = e.get("nombres") if isinstance(e.get("nombres"), dict) else {}
        fuera = {str(nombres.get(k) or k): v for k, v in valores.items()}
        if len(fuera) < len(valores):
            fuera = valores
        largos = {k: mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(v)), {}) for k, v in fuera.items() if re.search(r"raiz|√|π|/", v)}
        con_decimales = "con decimales, " + ", ".join(f"{k} ≈ {f'{v:.6g}'.replace('.', ',')}" for k, v in largos.items()) if largos else ""
        fuera[str(e.get("mide") or ("Máximo" if busca.startswith("max") else "Mínimo"))] = optimo
        return _finalizar(peticion, trace, fuera, aproximado=None if re.fullmatch(r"-?\d+", optimo) else decimal, avisos=(con_decimales,) if con_decimales else (), sello=V.Seal(V.VERIFIED, "poniendo los valores en los datos y comparando con otros muchos que los cumplen", ""))
    if calculo == "limites":
        r = limites_direccionales.limites_direccionales(_expresion_de(e, "expr", "f"), vars, _punto(), trace)
        sello = (V.Seal(V.VERIFIED, "dos caminos con distinto valor: no existe", r.texto())
                 if r.existe is False else
                 V.Seal(V.VERIFIED, "existencia probada (cota en polares o composición)",
                        r.prueba)
                 if r.existe is True else
                 V.Seal(V.NUMERIC_ONLY, "indicio en varios caminos, no prueba", r.texto()))
        return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
    if calculo == "direccional":
        v = limites_direccionales.derivada_direccional(_expresion_de(e, "expr", "f"), vars, _punto(),
                                    list(e.get("direccion", [1, 0])), trace)
        texto = str(v) if isinstance(v, Fraction) else mvexpr_presentacion.text(v)
    elif calculo == "jacobiana":
        fs = [_expresion_de({"expr": t}, "expr", "f") for t in e.get("fs", [])]
        if not fs:
            raise C.error("BAD_INPUT", "falta la lista 'fs' para «jacobiana»")
        J = calculo_hessiano.jacobiana(fs, vars, trace)
        texto = "[" + "; ".join(", ".join(mvexpr_presentacion.text(h) for h in fila) for fila in J) + "]"
        if e.get("punto") is not None:
            en = _en_un_punto([h for fila in J for h in fila], e["punto"], vars, trace)
            de = len(J[0])
            return _finalizar(peticion, trace, {"En el punto": "[" + "; ".join(", ".join(en[i:i + de]) for i in range(0, len(en), de)) + "]", "Jacobiana": texto}, aproximado=None, sello=V.Seal(V.VERIFIED, "derivadas exactas", texto))
    elif calculo == "cadena":
        sust = {str(k): mvexpr_parser.parse(str(v)) for k, v in dict(e.get("sust", {})).items()}
        texto = mvexpr_presentacion.text(calculo_hessiano.cadena(_expresion_de(e, "expr", "f"), sust, str(e.get("t", "t")),
                                  trace))
    elif calculo == "tangente_implicita":                   # {"calculo": "tangente_implicita", "expr": "x^2+y^2-25", "punto": [3, 4]}
        from academic_core.domain.circuits.mathlab import tangente_implicita

        filas = tangente_implicita.rectas(_expresion_de(e, "expr", "f"), str(e.get("x", "x")), str(e.get("y", "y")), e.get("punto"), trace)
        return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED, "avanzando un poco por la recta", "la curva y la recta se separan como el cuadrado de lo avanzado"))
    elif calculo == "implicita":
        texto = mvexpr_presentacion.text(calculo_hessiano.implicita(_expresion_de(e, "expr", "f"), str(e.get("x", "x")),
                                     str(e.get("y", "y")), trace))
    elif calculo == "hessiana":
        H, clase = calculo_hessiano.hessiana(_expresion_de(e, "expr", "f"), vars,
                               dict(e["punto"]) if e.get("punto") else None, trace,
                               simbolica=True)
        texto = "[" + "; ".join(", ".join(mvexpr_presentacion.pretty(h) for h in fila) for fila in H) + "]"
        if e.get("punto"):
            en = _en_un_punto([h for fila in H for h in fila], e["punto"], vars, trace)
            de = len(H)
            return _finalizar(peticion, trace, {"En el punto": "[" + "; ".join(", ".join(en[i:i + de]) for i in range(0, len(en), de)) + "]", "Hessiana": texto, "Si el punto es crítico": clase}, aproximado=None, sello=V.Seal(V.VERIFIED, "derivadas exactas", texto))
        texto += f" → {clase}"
    elif calculo == "criticos":
        f_ = _expresion_de(e, "expr", "f")
        if not any(mvexpr_walk.depends(pliega_constante(f_) if not mvexpr_walk.variables(f_) - set(vars)
                              else f_, v) for v in vars) or _es_constante(f_, vars):
            raise C.error("BAD_INPUT", f"f = {mvexpr_presentacion.text(f_)} no depende de {', '.join(vars)}: "
                                       "es constante y todo punto es crítico (ni máximo ni "
                                       "mínimo estrictos)")
        if len(vars) == 2 and mvexpr_walk.variables(f_) - set(vars):
            from academic_core.domain.circuits.mathlab import criticos_con_letras, criticos_por_escala

            if (filas := criticos_con_letras.criticos(f_, *vars, trace)) is not None or (filas := criticos_por_escala.criticos(f_, *vars, trace)) is not None:
                return _finalizar(peticion, trace, filas, aproximado=None, sello=V.Seal(V.VERIFIED, "con números en las letras, el método general da el mismo punto y la misma clase", ""))
        from academic_core.domain.circuits.mathlab import criticos_por_factores

        infinitas = None
        try:
            pts = calculo_hessiano.puntos_criticos(f_, vars, trace)
            curvas = []
        except UnsupportedError as exc:
            if sobran := sorted(mvexpr_walk.variables(f_) - set(vars)):
                raise C.unsupported(f"{C.NO_EXACT}: además de {', '.join(vars)} aparece {', '.join(sobran)}, y con letras sin valor aquí no se sabe qué puntos salen") from None
            if "no están aisladas" in str(exc):
                try:
                    pts, curvas = criticos_taylor_lagrange.conjunto_critico(f_, vars, trace)
                except UnsupportedError:
                    pts, curvas, infinitas = criticos_taylor_lagrange.criticos_composicion(f_, vars, trace)
            else:
                try:
                    pts, curvas, infinitas = criticos_taylor_lagrange.criticos_composicion(f_, vars, trace)
                except UnsupportedError:
                    if len(vars) != 2 or (pts := criticos_por_factores.puntos(f_, *vars, trace)) is None:
                        raise exc from None
                    curvas = []
        if pts and not infinitas and (vueltas := criticos_por_factores.periodicas(f_, vars)):
            avisos = (f"La función se repite cada 2π en {' y en '.join(vueltas)}: estos son los puntos de una vuelta, y sumando 2π salen los demás",)
        numerico = any(isinstance(c, float) for p, _ in pts for c in p)
        texto = "; ".join([f"({', '.join(calculo_hessiano.texto_coord(c) for c in p)}): {c2}"
                           for p, c2 in pts] + [
            (f"{m[1].capitalize()}, no estrictos" if (m := re.match(r"(máximos|mínimos) \(no estrictos\)", cu.clase)) else "Puntos críticos")
            + f": f = {', '.join(mvexpr_presentacion.text(v) for v in cu.valores)} en todos los puntos con {mvexpr_presentacion.text(cu.ecuacion)} = 0"
            + ("" if m else f" ({cu.clase})") for cu in curvas] + ([infinitas] if infinitas else [])) or "sin puntos críticos"
    elif calculo == "taylor2":
        texto = mvexpr_presentacion.text(criticos_taylor_lagrange.taylor2(_expresion_de(e, "expr", "f"), vars,
                                   {str(k): mvexpr_parser.parse(str(v))
                                    for k, v in dict(e.get("centro", {})).items()},
                                   trace))
    elif calculo == "lagrange":
        lig = e.get("ligadura")
        gs = ([_expresion_de({"g": t}, "g", "g") for t in lig] if isinstance(lig, list)
              else _expresion_de(e, "ligadura", "g"))
        f_ = _expresion_de(e, "expr", "f")
        try:
            no_reg: list = []
            pts = criticos_taylor_lagrange.lagrange(f_, gs, vars, trace, no_regulares=no_reg)
            numerico = any(isinstance(c, float) for p, _ in pts for c in p)
            from academic_core.domain.circuits.mathlab import extremos_condicionados

            lista = gs if isinstance(gs, list) else [gs]
            acotada = len(vars) in (2, 3) and len(lista) == 1 and criticos_taylor_lagrange._es_acotada(lista[0], vars)
            que = extremos_condicionados.nombres(f_, lista, vars, pts, acotada, trace) if pts else []
            texto = "; ".join(f"({', '.join(calculo_hessiano.texto_coord(c) for c in p)}): "
                              f"f = {calculo_hessiano.texto_coord(v)}" + (f", {q}" if q else "")
                              + (" [∇g = 0: punto no regular]" if p in no_reg else "")
                              for (p, v), q in zip(pts, que, strict=True)) or "sin candidatos"
        except UnsupportedError as exc:
            if "f es constante" not in str(exc):
                raise
            c = criticos_taylor_lagrange._constante_en_ligadura(f_, gs if isinstance(gs, list) else [gs], vars)
            criticos_taylor_lagrange.comprueba_constante(f_, gs if isinstance(gs, list) else [gs], vars, c, trace)
            numerico = False
            texto = (f"f = {calculo_hessiano.texto_coord(c)} en todos los puntos de la ligadura: cada "
                     "punto es a la vez máximo y mínimo condicionado")
    elif calculo == "extremos":
        rec = tuple(e.get("recinto", ["rectangulo", "-1", "1", "-1", "1"]))
        texto = extremos_recinto.extremos_recinto(_expresion_de(e, "expr", "f"), vars, rec, trace).texto()
    elif calculo in ("continuidad", "diferenciable"):
        from academic_core.domain.circuits.mathlab import geometria_local_rn as DF

        fn = DF.continuidad if calculo == "continuidad" else DF.diferenciable
        r = fn(_expresion_de(e, "expr", "f"), vars, _punto(), e.get("valor"), trace)
        decidido = r.continua if calculo == "continuidad" else r.diferenciable
        if decidido is None:
            sello = V.Seal(V.NUMERIC_ONLY, "no decidido: los caminos probados coinciden "
                           "pero no hay prueba", r.texto())
            return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello,
                              avisos=("no decidido: no se afirma ni se niega",))
        sello = V.Seal(V.VERIFIED, "prueba: criterio C¹, cota en polares o dos caminos "
                       "distintos", r.texto())
        return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    if calculo in ("criticos", "lagrange") and numerico:
        sello = V.Seal(V.NUMERIC_ONLY, "raíces aisladas por Sturm y sustituidas",
                       "alguna coordenada solo se conoce en coma flotante")
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello,
                          avisos=("coordenadas numéricas: sin forma exacta sencilla",))
    sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino",
                   "sustitución, equivalencia exacta, simetría o diferencias según el cálculo")
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, avisos=avisos)


def _espacios(peticion: C.Peticion) -> C.Resultado:
    """ML-3: subespacios como en la carpeta de Álgebra Lineal.

    ``{"calculo": "suma_interseccion"|"ecuaciones"|"cartesianas"|"cambio_base"|
    "matriz_base"|"aplicacion"|"nucleo_imagen"|"antiimagen"|"proyeccion"|
    "ortogonal"|"distancia"|"invariante"|"parametro"|"singulares"|"descomposicion"|
    "gram_schmidt_producto"|"producto_escalar", ...}``; «suma_interseccion» admite
    ``"cuerpo": "C"``.
    """
    from academic_core.domain.circuits.mathlab import espacios_cambio_base
    from academic_core.domain.circuits.mathlab import espacios_discusion
    from academic_core.domain.circuits.mathlab import espacios_ecuaciones
    from academic_core.domain.circuits.mathlab import espacios_gram_polinomios
    from academic_core.domain.circuits.mathlab import espacios_proyecciones
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., ...}; cálculos: "
                      "suma_interseccion, ecuaciones, cartesianas, cambio_base, "
                      "matriz_base, aplicacion, nucleo_imagen, antiimagen, "
                      "proyeccion, ortogonal, distancia, invariante, parametro, "
                      "singulares, descomposicion, gram_schmidt_producto, producto_escalar")
    calculo = str(e["calculo"])
    trace = Trace()
    trace.metodo(f"espacios.{calculo}",
                 "subespacios descritos por las ecuaciones que los cortan",
                 why="un subespacio queda fijado por lo que NO puede contener: "
                     "sus ecuaciones. Calcular la suma por las ecuaciones "
                     "comunes y la intersección por las que hay que cumplir "
                     "todas evita depender de una base concreta, que es lo "
                     "que hace que el resultado no dependa de cómo se escribiera "
                     "el problema")

    def _vecs(clave):
        v = e.get(clave)
        if not isinstance(v, list) or not v:
            raise C.error("BAD_INPUT", f"falta la lista '{clave}'")
        return v

    if calculo in ("subespacio", "matriz_de_paso", "aplicacion_formula"):
        from academic_core.domain.circuits.mathlab import espacios_por_su_definicion as ED

        if calculo == "subespacio":
            return _finalizar(peticion, trace, ED.subespacio(_vecs("generadores"), trace), aproximado=None, sello=V.Seal(V.VERIFIED, "los generadores cumplen las ecuaciones y salen de la base", ""))
        if calculo == "matriz_de_paso":
            m, detalle = ED.matriz_de_paso(_vecs("B1"), _vecs("B2"), trace)
            return _finalizar(peticion, trace, ED._m(m), aproximado=None, sello=V.Seal(V.VERIFIED, detalle, ""))
        f = e.get("formula")
        out = ED.aplicacion([str(x) for x in f] if isinstance(f, list) else [x for x in str(f or "").split(";") if x.strip()], [str(v) for v in _vecs("vars")], trace)
        pide = [p for p in e.get("pide") or [] if p in out]
        out = {p: out[p] for p in pide} | out
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED, "el núcleo se anula, y su dimensión más la de la imagen da la del espacio de partida", ""))
    if calculo == "suma_interseccion" and str(e.get("cuerpo", "Q")).upper() not in ("Q", "R"):
        # sobre ℂ (o un cuerpo finito): {"cuerpo": "C", "F": [["1", "i"]], ...}
        r = espacios_gram_polinomios.suma_interseccion_en(_vecs("F"), _vecs("G"), str(e["cuerpo"]), trace)
        texto = (f"sobre {r['cuerpo']}: F+G = {r['suma']} (dim {r['dim_suma']}); "
                 f"F∩G = {r['interseccion']} (dim {r['dim_int']})"
                 + ("; suma directa" if r["directa"] else ""))
    elif calculo == "suma_interseccion":
        F = _vecs("F")
        G = _vecs("G")
        r = espacios_ecuaciones.suma_interseccion(F, G, trace)
        texto = r.texto()
    elif calculo == "descomposicion":
        r = espacios_gram_polinomios.descomposicion(_vecs("w"), _vecs("F"), _vecs("G"), trace)
        texto = (f"w = ({', '.join(map(str, r['v_F']))}) + ({', '.join(map(str, r['v_G']))})"
                 + ("; única (F ⊕ G)" if r["unica"] else "; no única: F ∩ G ≠ {0}"))
    elif calculo == "gram_schmidt_producto":
        base = espacios_gram_polinomios.gram_schmidt_producto(_vecs("vectores"), _vecs("gram"), trace)
        texto = "⟨" + ", ".join("(" + ", ".join(str(x) for x in u) + ")" for u in base) + \
            "⟩ ortogonal para ⟨u, v⟩ = uᵀGv"
    elif calculo == "producto_escalar":
        r = espacios_gram_polinomios.producto_escalar_parametro(_vecs("gram"), str(e.get("parametro", "a")), trace)
        texto = (f"menores principales {', '.join(r['menores'])}; producto escalar para "
                 f"{e.get('parametro', 'a')} ∈ {r['valores']}")
    elif calculo == "ecuaciones":
        ecs = [str(x) for x in _vecs("ecuaciones")]
        vars = [str(v) for v in e.get("vars", ["x", "y", "z"])]
        base = espacios_ecuaciones.ecuaciones_a_generadores(ecs, vars, trace)
        texto = "generadores = ⟨" + ", ".join("(" + ", ".join(str(x) for x in u) + ")"
                                             for u in base) + "⟩"
    elif calculo == "cartesianas":
        gens = _vecs("generadores")
        vars = [str(v) for v in e.get("vars", ["x", "y", "z"])]
        ecs = espacios_ecuaciones.generadores_a_ecuaciones(gens, vars, trace)
        texto = "; ".join(mvexpr_presentacion.pretty(ec) + " = 0" for ec in ecs) or "0 = 0 (todo el espacio)"
    elif calculo == "cambio_base":
        c1 = [Fraction(str(x)) for x in _vecs("coords")]
        B1 = _vecs("B1")
        B2 = _vecs("B2")
        c2 = espacios_cambio_base.cambio_base_coords(c1, B1, B2, trace)
        texto = "(" + ", ".join(str(x) for x in c2) + ")"
    elif calculo == "matriz_base":
        A = _vecs("matriz")
        P = _vecs("base")
        B = espacios_cambio_base.matriz_en_base(A, P, trace)
        texto = "[" + "; ".join(", ".join(str(x) for x in f) for f in B) + "]"
    elif calculo == "aplicacion":
        ims = _vecs("imagenes")
        B = _vecs("base") if e.get("base") else None
        M = espacios_cambio_base.aplicacion_desde_base(ims, B, trace)
        texto = "[" + "; ".join(", ".join(str(x) for x in f) for f in M) + "]"
    elif calculo == "nucleo_imagen":
        M = _vecs("matriz")
        ker, ima, rango = espacios_cambio_base.nucleo_imagen(M, trace)
        texto = (f"rango = {rango}; núcleo = ⟨" + ", ".join(
            "(" + ", ".join(str(x) for x in u) + ")" for u in ker) + "⟩; imagen = ⟨" +
            ", ".join("(" + ", ".join(str(x) for x in u) + ")" for u in ima) + "⟩")
    elif calculo == "antiimagen":
        M = _vecs("matriz")
        w = [Fraction(str(x)) for x in _vecs("w")]
        p, ker = espacios_cambio_base.antiimagen(M, w, trace)
        texto = ("particular = (" + ", ".join(str(x) for x in p) + "); núcleo = ⟨" +
                 ", ".join("(" + ", ".join(str(x) for x in u) + ")" for u in ker) + "⟩")
    elif calculo == "proyeccion":
        v = [Fraction(str(x)) for x in _vecs("v")]
        H = _vecs("H")
        proy, comp, d2 = espacios_proyecciones.proyeccion(v, H, trace)
        texto = ("pr = (" + ", ".join(str(x) for x in proy) + "); resto = (" +
                 ", ".join(str(x) for x in comp) + "); ‖resto‖² = " + str(d2))
    elif calculo == "ortogonal":
        H = _vecs("H")
        base = espacios_proyecciones.complemento_ortogonal(H, trace)
        texto = "H⊥ = ⟨" + ", ".join("(" + ", ".join(str(x) for x in u) + ")"
                                      for u in base) + "⟩"
    elif calculo == "distancia":
        v = [Fraction(str(x)) for x in _vecs("v")]
        H = _vecs("H")
        comp, d2 = espacios_proyecciones.distancia(v, H, trace)
        texto = "resto = (" + ", ".join(str(x) for x in comp) + "); d² = " + str(d2)
    elif calculo == "invariante":
        M = _vecs("matriz")
        F = e.get("F")
        if F is None:
            raise C.error("BAD_INPUT", "falta 'F' (generadores o ecuaciones+vars)")
        ok = espacios_discusion.invariante(M, F, trace)
        texto = "F es invariante" if ok else "F NO es invariante"
    elif calculo == "parametro":
        M = _vecs("matriz")
        par = str(e.get("parametro", "a"))
        casos = espacios_discusion.discusion_parametro(M, par, trace)
        texto = "; ".join(f"{cond}: rango {r}" for cond, r in casos)
    elif calculo == "rango_parametrico":
        M = _vecs("matriz")
        par = str(e.get("parametro", "a"))
        res = espacios_discusion.rango_parametrico(M, par, trace, cuerpo=str(e.get("cuerpo", "R")))
        piezas = [f"{p.texto}: rango {p.rango}" for p in res.puntos_excepcionales]
        piezas += [f"{f.texto}: rango {f.rango}" for f in res.factores_algebraicos
                   if f.excepcional]
        piezas += [f"{f.texto} no reales: rango {res.rango_generico} en todo ℝ"
                   for f in res.factores_algebraicos if not f.excepcional]
        casos = ", ".join(piezas) or "sin puntos excepcionales"
        texto = f"rango genérico {res.rango_generico}; {casos}"
    elif calculo == "singulares":
        A = _vecs("matriz")
        sigmas = espacios_discusion.valores_singulares(A, trace)
        texto = "σ = " + ", ".join(
            mvexpr_presentacion.pretty(s) + ("" if isinstance(s, expresiones_ast.Num) else f" ≈ {mvexpr_evaluacion_especiales.valor_real(s, {}):.10g}")
            for s in sigmas)
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino",
                   "Grassmann, sustitución, ortogonalidad o traza/det según el cálculo")
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


def _autovectores(A, trace) -> dict[str, str]:
    """Cada autovalor con los vectores que lo cumplen, con enteros cuando se puede."""
    from math import gcd, lcm

    from academic_core.domain.circuits.mathlab import autovalores_exactos, diagonalizacion
    from academic_core.errors import UnsupportedError, ValidationError

    def bonito(v) -> str:
        if all(isinstance(x, (int, Fraction)) for x in v):
            m = lcm(*(Fraction(x).denominator for x in v))
            enteros = [int(Fraction(x) * m) for x in v]
            g = gcd(*enteros) or 1
            g = -g if next((x for x in enteros if x), 1) < 0 else g
            return "(" + ", ".join(str(x // g) for x in enteros) + ")"
        return "(" + ", ".join(autovalores_exactos.texto_autovalor(x) for x in v) + ")"
    grupos: dict[str, list[str]] = {}
    if any(isinstance(v, tuple) for v in autovalores_exactos.autovalores(A, Trace())):      # hay alguno complejo
        from academic_core.domain.circuits.mathlab import autovectores_cuadraticos

        grupos = autovectores_cuadraticos.vectores(A, trace)
        if sum(map(len, grupos.values())) < len(A):
            trace.aviso("algebra.defectiva", "Hay menos vectores propios independientes que filas: la matriz no se puede diagonalizar")
        return {f"λ = {v}": ", ".join(vs) for v, vs in grupos.items()}
    try:
        P, valores = diagonalizacion.diagonalizar(A, trace)
        for j, v in enumerate(valores):
            grupos.setdefault(autovalores_exactos.texto_autovalor(v), []).append(bonito([P[i][j] for i in range(len(P))]))
    except (UnsupportedError, ValidationError) as exc:
        if "DEFECTIVE" not in str(exc) and "diagonaliz" not in str(exc):
            raise
        for v in dict.fromkeys(autovalores_exactos.autovalores(A, trace)):
            grupos[autovalores_exactos.texto_autovalor(v)] = [bonito(w) for w in autovalores_exactos.autovectores(A, v, trace)]
        trace.aviso("algebra.defectiva", "Hay menos vectores propios independientes que filas: la matriz no se puede diagonalizar")
    return {f"λ = {v}": ", ".join(vs) for v, vs in grupos.items()}


def _algebra(peticion: C.Peticion) -> C.Resultado:
    """ML-3: autovalores, diagonalización, Gram-Schmidt, Cramer, mínimos
    cuadrados y pseudoinversa — todo exacto sobre ℚ.

    ``{"calculo": "caracteristico"|"autovalores"|"autovectores"|"diagonalizar"|"gram_schmidt"|"cramer"|
    "minimos"|"pseudoinversa"|"proyector"|"simetria"|"analizar_proyector"|"nilpotente"|"svd",
    "matriz": [[...]], "b": [...]}``. Para «proyector» y «simetria», cada fila de
    ``matriz`` es un generador del subespacio W.
    """
    from academic_core.domain.circuits.mathlab import autovalores_exactos
    from academic_core.domain.circuits.mathlab import descomposicion_svd
    from academic_core.domain.circuits.mathlab import diagonalizacion
    from academic_core.domain.circuits.mathlab import factores_bloques
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores
    from academic_core.errors import UnsupportedError

    e = peticion.entrada
    if isinstance(e, dict) and str(e.get("calculo")) in ("factorizar", "factorizacion"):
        return _factorizar(C.Peticion("factorizar", e, peticion.convenciones, peticion.nivel,
                                      peticion.semilla, peticion.limites, peticion.cifras))
    if not isinstance(e, dict) or "calculo" not in e or "matriz" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'matriz': ...}; cálculos: "
                      "autovalores, diagonalizar, jordan, gram_schmidt, cramer, minimos, "
                      "pseudoinversa, proyector, simetria, analizar_proyector, nilpotente, svd, "
                      "factorizar (con 'expr')")
    from fractions import Fraction

    def _ent(valor, que: str):
        try:
            return Fraction(str(valor))
        except (ValueError, ZeroDivisionError, TypeError) as exc:
            raise C.error("BAD_INPUT", f"«{valor}» no es un número exacto para {que}") from exc

    def _txt(v) -> str:
        if isinstance(v, Fraction):
            return str(v)
        if isinstance(v, expresiones_ast.Expr):      # real irracional: con su valor al lado
            return f"{autovalores_exactos.texto_autovalor(v)} ≈ {mvexpr_evaluacion_especiales.valor_real(v, {}):.10g}"
        return autovalores_exactos.texto_autovalor(v)

    if (r := calculadoras_matrices_letras.calcula(peticion, e, str(e["calculo"]))) is not None:
        return r
    A = [[_ent(v, "la matriz") for v in fila] for fila in e["matriz"]]
    trace = Trace()
    calculo = str(e["calculo"])
    trace.metodo(f"algebra.{calculo}",
                 "polinomio característico exacto y, desde ahí, lo que pida "
                 "el cálculo",
                 why="los autovalores son las raíces del característico, y "
                     "todo lo demás (diagonalización, Jordan, valores "
                     "singulares) sale de ahí; factorizar exactamente el "
                     "polinomio es lo que evita resolver el problema en coma "
                     "flotante y perder la raíz grande")
    if calculo == "caracteristico":
        coefs = autovalores_exactos.polinomio_caracteristico(A, trace)
        texto = f"p(λ) = {autovalores_exactos._texto_poli(coefs)}"
    elif calculo == "autovalores":
        try:
            vals = autovalores_exactos.autovalores(A, trace)
        except UnsupportedError:
            zs = autovalores_exactos.autovalores_numericos(A)
            texto = "λ ≈ " + ", ".join(f"{z.real:.10g}" if abs(z.imag) < 1e-12 else
                                       f"{z.real:.10g} {'+' if z.imag > 0 else '−'} "
                                       f"{abs(z.imag):.10g}i" for z in zs)
            trace.aviso("algebra.numerico", "factor irreducible de grado ≥ 3: Durand-Kerner")
            sello = V.Seal(V.NUMERIC_ONLY, "Durand-Kerner sobre el característico exacto",
                           texto)
            return _finalizar(peticion, trace, texto, aproximado=None, sello=sello,
                              avisos=("sin forma exacta: valores numéricos",))
        texto = "λ = " + ", ".join(_txt(v) for v in vals)
    elif calculo == "autovectores":
        texto = _autovectores(A, trace)
    elif calculo == "diagonalizar":
        try:
            P, D = diagonalizacion.diagonalizar(A, trace)
            texto = (f"D = diag({', '.join(_txt(v) for v in D)}); P = [" + " | ".join(
                "(" + ", ".join(_txt(P[i][j]) for i in range(len(P))) + ")"
                for j in range(len(P))) + "]")
        except (UnsupportedError, ValidationError) as exc:
            if "no racional" not in str(exc) and "DEFECTIVE" not in str(exc):
                raise
            texto = factores_bloques.descomponer(A, trace).texto()
    elif calculo == "jordan":
        texto = factores_bloques.descomponer(A, trace).texto()
    elif calculo == "gram_schmidt":
        base = gram_schmidt_proyectores.gram_schmidt(A, trace=trace)
        texto = "⟨" + ", ".join("(" + ", ".join(str(v) for v in u) + ")" for u in base) + "⟩"
    elif calculo == "cramer":
        if "b" not in e:
            raise C.error("BAD_INPUT", "falta el dato 'b' para «cramer»")
        sol = gram_schmidt_proyectores.cramer(A, [_ent(v, "b") for v in e["b"]], trace)
        texto = "x = (" + ", ".join(str(v) for v in sol) + ")"
    elif calculo == "minimos":
        if "b" not in e:
            raise C.error("BAD_INPUT", "falta el dato 'b' para «minimos»")
        x, r2 = gram_schmidt_proyectores.minimos_cuadrados(A, [_ent(v, "b") for v in e["b"]], trace)
        texto = f"x̂ = ({', '.join(str(v) for v in x)}), ‖r‖² = {r2}"
    elif calculo == "pseudoinversa":
        P = gram_schmidt_proyectores.pseudoinversa(A, trace)
        texto = "[" + "; ".join(", ".join(str(v) for v in f) for f in P) + "]"
    elif calculo in ("proyector", "simetria"):
        # 'matriz': una fila por generador de W
        r = gram_schmidt_proyectores.proyector(A, trace)

        def _m(X):
            return "[" + "; ".join(", ".join(str(v) for v in f) for f in X) + "]"
        if calculo == "proyector":
            texto = f"P = {_m(r['P'])}; I − P = {_m(r['Q'])} (dim W = {r['dim']})"
        else:
            texto = f"S = 2P − I = {_m(r['S'])}; P = {_m(r['P'])} (dim W = {r['dim']})"
    elif calculo == "svd":
        completa = bool(e.get("completa"))
        r = descomposicion_svd.svd_completa(A, trace) if completa else descomposicion_svd.svd(A, trace)
        cols = lambda X: " | ".join("(" + ", ".join(c) + ")" for c in X)
        texto = (f"Σ = diag({', '.join(r['sigma'])}); U = [{cols(r['U'])}]; "
                 f"V = [{cols(r['V'])}] (SVD {'completa' if completa else 'reducida'}, "
                 f"rango {r['rango']}; columnas entre «|»)")
    elif calculo == "nilpotente":
        r = gram_schmidt_proyectores.nilpotente(A, trace)
        if not r["nilpotente"]:
            texto = "no es nilpotente"
        else:
            texto = (f"nilpotente de índice {r['indice']}; rangos de Aʲ: "
                     f"{', '.join(map(str, r['rangos']))}; Jordan: "
                     + ", ".join(f"{c} bloque(s) de tamaño {j}"
                                 for j, c in sorted(r["bloques"].items())))
    elif calculo == "analizar_proyector":
        r = gram_schmidt_proyectores.analiza_proyector(A, trace)
        partes = [("proyector ortogonal" if r["proyector_ortogonal"] else
                   "proyector (oblicuo)" if r["idempotente"] else "no es proyector"),
                  ("simetría ortogonal" if r["simetria_ortogonal"] else
                   "simetría (oblicua)" if r["involutiva"] else "no es simetría")]
        if "rango" in r:
            partes.append(f"rango = traza = {r['rango']}")
        texto = "; ".join(partes)
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    sello = V.Seal(V.VERIFIED, "comprobado por un segundo camino",
                   "A·v = λv, A·P = P·D, ortogonalidad, sustitución o Moore-Penrose")
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


C.registrar("multivar", con_discrepancia(_multivar))
C.registrar("algebra", _algebra)
C.registrar("espacios", _espacios)
