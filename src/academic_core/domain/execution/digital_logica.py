# SPDX-License-Identifier: MIT
"""E0 de la lógica combinacional del laboratorio (DL-7, §12.1).

Cuatro operaciones, cada una ejecuta **una vez** el motor del laboratorio y anota solo lo que
ese motor produjo; las comprobaciones usan caminos distintos:

- ``digital.truth-table`` (``explicar_tabla``): la tabla de ``truth_table`` (máscaras de bits
  sobre todas las filas a la vez) y las columnas intermedias; un STEP por fila con lo que vale
  cada subexpresión. CHECK: evaluación recursiva fila a fila (``evaluate``) de la expresión y
  de cada subexpresión.
- ``digital.canonical`` (``explicar_canonica``): los pasos de ``tabla_a_funcion_pasos`` (filas
  a 1, minitérmino de cada una, suma) y la POS por maxitérminos. CHECK: Σ, Π y d parten las
  filas; la SOP y la POS canónicas, evaluadas fila a fila, dan la función.
- ``digital.kmap`` (``explicar_karnaugh``): mapa, grupos de la solución mínima con la variable
  que se elimina. CHECK: cada grupo es un rectángulo válido (potencia de 2 celdas = minitérminos
  de un cubo) sin ceros (o sin unos en POS); la expresión, evaluada fila a fila, da la función.
- ``digital.quine-mccluskey`` (``explicar_qm``): tabulación, primos, esenciales, Petrick y
  soluciones. CHECK: los primos coinciden con los de la **fuerza bruta** sobre los 3ⁿ cubos
  (cubos máximos dentro de unos ∪ indiferentes; n ≤ 8, si no ``NOT_APPLICABLE``); la solución
  da la función.

``reproducir(traza)`` vuelve a ejecutar desde las entradas registradas (texto de la función y
opciones); con ``replay`` de E0 se comparan.
"""

from __future__ import annotations

from itertools import product

from academic_core.domain.digital.boolean import evaluate, parse_function, to_text
from academic_core.domain.digital.boolean.canonical import (
    pi_texto,
    pos_canonica,
    sigma_texto,
    sop_canonica,
    tabla_a_funcion_pasos,
)
from academic_core.domain.digital.boolean.kmap import explicar_grupo, mapa
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.boolean.truth import intermediate_columns
from academic_core.domain.digital.mensajes import Nombre, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import recorta as _recorta
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
    _invalid,
)
from academic_core.errors import AcademicCoreError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "ex.log.paso_ley": "{i}. {ley}: {antes} → {despues}",
    "ex.log.ninguna": "ninguna",
    "ex.log.primos": "Primos: {lista}",
    "ex.log.esenciales": "Esenciales: {lista}",
    "ex.log.ninguno": "ninguno",
    "ex.log.funcion_texto_1_caracteres": "la función es un texto de 1 a {max_texto} caracteres",
    "ex.log.funcion_texto_alumno": "Función (texto del alumno)",
    "ex.log.no_pudo_leer_funcion": "No se pudo leer la función",
    "ex.log.tabla_filas_sobre": "Tabla de {v} filas sobre {v2}",
    "ex.log.convenio_primera_variable_bit": "Convenio: la primera variable es el bit de más peso; cada subexpresión se "
                                            "calcula sobre todas las filas a la vez (máscaras de bits).",
    "ex.log.detallan_filas_m_m": "Se detallan {max_filas} de {v} filas; Σm y ΠM las resumen todas.",
    "ex.log.funcion_dio_indices_no": "la función se dio por índices: no hay expresión que evaluar",
    "ex.log.evaluacion_recursiva_fila_fila": "evaluación recursiva fila a fila = tabla por máscaras",
    "ex.log.columnas_intermedias_evaluadas_fila": "columnas intermedias evaluadas fila a fila",
    "ex.log.fila_m_1_variable": "Fila {i} = {v} → M{i2} (1 = variable negada, 0 = sin negar)",
    "ex.log.m_m_d_parten": "Σm, ΠM y d parten las filas",
    "ex.log.sop_canonica_evaluada_fila": "SOP canónica evaluada fila a fila = función",
    "ex.log.pos_canonica_evaluada_fila": "POS canónica evaluada fila a fila = función",
    "ex.log.mapa_variables": "Mapa de {n} variables ({v})",
    "ex.log.filas_columnas_codigo_gray": "Filas y columnas en código Gray: celdas vecinas difieren en una variable.",
    "ex.log.cada_grupo_2_k": "cada grupo: 2^k celdas de un cubo, sin celdas prohibidas",
    "ex.log.expresion_mapa_evaluada_fila": "la expresión del mapa, evaluada fila a fila, da la función",
    "ex.log.tabulacion_desde": "Tabulación desde {letra}({v})",
    "ex.log.primos_fuerza_bruta_sobre": "primos = fuerza bruta sobre los 3^n cubos",
    "ex.log.motor_fuerza_bruta": "motor {n}, fuerza bruta {n2}",
    "ex.log.mas_variables_no_enumera": "más de {max_fuerza_bruta} variables: no se enumera",
    "ex.log.parte": "Se parte de {v}",
    "ex.log.funcion_indices_indiferentes_parte": "Una función por índices o con indiferentes parte de su canónica; los "
                                                 "indiferentes se fijan donde reducen.",
    "ex.log.pasos_encadenan_desde_expresion": "los pasos se encadenan desde la expresión de partida hasta el resultado",
    "ex.log.cada_paso_equivalente_fila": "cada paso es equivalente (fila a fila)",
    "ex.log.cada_paso_su_subtermino": "cada paso y su subtérmino son equivalentes en las {n} filas",
    "ex.log.resultado_da_funcion_filas": "el resultado da la función en las filas especificadas",
    "ex.log.no_traza_logica_combinacional": "no es una traza de lógica combinacional del laboratorio",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.log.a.filas_no_detalladas": "Filas no detalladas",
    "ex.log.a.evaluacion_fila_fila": "evaluación fila a fila",
    "ex.log.a.sin_expresion": "sin expresión",
    "ex.log.a.filas": "Filas con ",
    "ex.log.a.no_pudo_resolver": "No se pudo resolver",
    "ex.log.a.columna_implicantes_combinan": "Columna {numero}: {filas} implicantes, {comb} se combinan",
    "ex.log.a.solucion_evaluada_fila_fila": "la solución, evaluada fila a fila, da la función",
    "ex.log.a.objetivo_sop_pos": "objetivo «sop» o «pos»",
    "ex.log.a.no_pudo_reducir": "No se pudo reducir",
    "ex.log.a.sin_enumerar": "sin enumerar",
    "ex.log.a.resultado_da_funcion": "el resultado da la función",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.log.b.opcion": "Opción {k}",
    "ex.log.b.filas": "filas {v}",
    "ex.log.b.fila": "Fila {i} = {v}: {v2} = {val}",
    "ex.log.b.eslabones": "eslabones {v}",
    "ex.log.b.variables": "{n} variables > {max_enumerar}",
    "ex.log.b.pasos": "pasos {v}",
}
registrar(TEXTOS)

TABLA, CANONICA, KMAP, QM = ("digital.truth-table", "digital.canonical", "digital.kmap",
                             "digital.quine-mccluskey")
ALGEBRA = "digital.boolean-simplify"
OPERACIONES = (TABLA, CANONICA, KMAP, QM, ALGEBRA)
MAX_ENUMERAR = 12         # variables para comprobar cada paso del álgebra fila a fila
MAX_FILAS = 64            # filas detalladas en la traza (más, con aviso)
MAX_TEXTO = 400
MAX_FUERZA_BRUTA = 8      # variables para enumerar los 3ⁿ cubos


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _n(x: int) -> TraceValue:
    return TraceValue.of_number(x)


def _corta(t: str) -> str:
    return _recorta(t)


def _entrada(rec: TraceRecorder, texto: str, opciones: dict) -> list[str]:
    if not isinstance(texto, str) or not texto.strip() or len(texto) > MAX_TEXTO:
        raise _invalid("INVALID_INPUT", _m("ex.log.funcion_texto_1_caracteres", max_texto=_v(MAX_TEXTO)))
    ids = [rec.input("funcion", _txt(texto), _m("ex.log.funcion_texto_alumno"))]
    for k, v in opciones.items():
        ids.append(rec.input(k, _txt(v), _m("ex.log.b.opcion", k=_v(k))))
    return ids


def _leer(rec, texto, ids):
    try:
        return parse_function(texto)
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.log.no_pudo_leer_funcion"), refs=tuple(ids))
        return None


def _env(nombres, i):
    n = len(nombres)
    return {v: (i >> (n - 1 - k)) & 1 for k, v in enumerate(nombres)}


def _bits(i: int, n: int) -> str:
    return format(i, f"0{n}b") if n else ""


def _funcion_ok(rec, e, spec, refs, que: str, forma: str = "sop") -> None:
    """La expresión ``e``, evaluada fila a fila, da la función en todas las filas
    especificadas (los indiferentes no cuentan)."""
    dc, unos = set(spec.indiferentes), set(spec.unos)
    malas = [i for i in range(1 << len(spec.variables)) if i not in dc
             and evaluate(e, _env(spec.variables, i)) != (i in unos)]
    rec.check(que, _txt(len(malas)), _txt(0), not malas, refs=refs,
              detail=_m("ex.log.b.filas", v=_v(malas[:8])) if malas else "")


# -- tabla de verdad ----------------------------------------------------------------------------
def explicar_tabla(texto: str) -> ExecutionTrace:
    rec = TraceRecorder(TABLA)
    ids = _entrada(rec, texto, {})
    spec = _leer(rec, texto, ids)
    if spec is None:
        return rec.finish()
    nombres, n = spec.variables, len(spec.variables)
    t = spec.table()
    inter = intermediate_columns(spec.expr, nombres) if spec.expr is not None else ()
    sets = [(c, set(rows)) for c, rows in inter]
    base = rec.event(EventKind.STEP, _m("ex.log.tabla_filas_sobre", v=_v(2 ** n), v2=_v(', '.join(nombres))),
                     refs=tuple(ids),
                     why=_m("ex.log.convenio_primera_variable_bit"),
                     values=(("variables", _txt(" ".join(nombres))), ("filas", _n(2 ** n))))
    for i in range(min(2 ** n, MAX_FILAS)):
        v = t.value(i)
        val = "X" if v is None else str(v)
        partes = [f"{c} = {int(i in s)}" for c, s in sets]
        rec.event(EventKind.STEP, _corta(_m("ex.log.b.fila", i=_v(i), v=_v(_bits(i, n)), v2=_v(t.outputs[0]),
                                            val=_v(val))),
                  refs=(base,), why=_corta("; ".join(partes)) or None,
                  values=(("fila", _n(i)), ("valor", _txt(val))), result=_txt(val))
    if 2 ** n > MAX_FILAS:
        rec.event(EventKind.WARNING, _m("ex.log.a.filas_no_detalladas"), refs=(base,),
                  why=_m("ex.log.detallan_filas_m_m", max_filas=_v(MAX_FILAS), v=_v(2 ** n)))
    res = rec.event(EventKind.RESULT, f"{t.outputs[0]} = {sigma_texto(t.minterms(), t.dont_cares())}",
                    refs=(base,), values=(("sigma", _txt(sigma_texto(t.minterms(), t.dont_cares()))),
                                          ("pi", _txt(pi_texto(t.maxterms(), t.dont_cares())))),
                    result=_txt(sigma_texto(t.minterms(), t.dont_cares())))
    if spec.expr is None:
        rec.check(_m("ex.log.a.evaluacion_fila_fila"), _txt(_m("ex.log.a.sin_expresion")),
                  _txt(_m("ex.log.a.sin_expresion")), None,
                  refs=(res,), detail=_m("ex.log.funcion_dio_indices_no"))
    else:
        malas = [i for i in range(2 ** n) if evaluate(spec.expr, _env(nombres, i)) != t.value(i)]
        rec.check(_m("ex.log.evaluacion_recursiva_fila_fila"), _txt(len(malas)), _txt(0),
                  not malas, refs=(res,), detail=_m("ex.log.b.filas", v=_v(malas[:8])) if malas else "")
        malas = [(c, i) for c, s in sets for i in range(2 ** n)
                 if evaluate(parse_expr(c), _env(nombres, i)) != (i in s)]
        rec.check(_m("ex.log.columnas_intermedias_evaluadas_fila"), _txt(len(malas)), _txt(0), not malas,
                  refs=(res,), detail=_corta(str(malas[:4])) if malas else "")
    return rec.finish()


# -- formas canónicas ---------------------------------------------------------------------------
def explicar_canonica(texto: str) -> ExecutionTrace:
    rec = TraceRecorder(CANONICA)
    ids = _entrada(rec, texto, {})
    spec = _leer(rec, texto, ids)
    if spec is None:
        return rec.finish()
    t = spec.table()
    n = len(spec.variables)
    prev = ids[0]
    for p in tabla_a_funcion_pasos(t):
        prev = rec.event(EventKind.STEP, _corta(p.texto), refs=(prev,),
                         values=(("fila", _n(p.fila)),) if p.fila is not None else ())
    ceros = t.maxterms()
    prev = rec.event(EventKind.STEP,
                     _corta(_junto(_m("ex.log.a.filas"), t.outputs[0], " = 0: ",
                                   ", ".join(map(str, ceros)) or _m("ex.log.ninguna"))),
                     refs=(prev,))
    for i in ceros[:MAX_FILAS]:
        prev = rec.event(EventKind.STEP, _m("ex.log.fila_m_1_variable", i=_v(i), v=_v(_bits(i, n)), i2=_v(i)),
                         refs=(prev,), values=(("fila", _n(i)),))
    sop, pos = sop_canonica(t), pos_canonica(t)
    res = rec.event(EventKind.RESULT, _corta(f"{sigma_texto(t.minterms(), t.dont_cares())} = "
                                             f"{pi_texto(ceros, t.dont_cares())}"), refs=(prev,),
                    values=(("sop", _txt(_corta(to_text(sop)))), ("pos", _txt(_corta(to_text(pos))))),
                    result=_txt(sigma_texto(t.minterms(), t.dont_cares())))
    todas = set(t.minterms()) | set(ceros) | set(t.dont_cares())
    disj = len(t.minterms()) + len(ceros) + len(t.dont_cares()) == len(todas) == 2 ** n
    rec.check(_m("ex.log.m_m_d_parten"), _txt(disj), _txt(True), disj, refs=(res,))
    _funcion_ok(rec, sop, spec, (res,), _m("ex.log.sop_canonica_evaluada_fila"))
    _funcion_ok(rec, pos, spec, (res,), _m("ex.log.pos_canonica_evaluada_fila"))
    return rec.finish()


# -- Karnaugh y Quine-McCluskey -----------------------------------------------------------------
def _resolver(rec, texto, forma, criterio, ids, con_mapa=True):
    spec = _leer(rec, texto, ids)
    if spec is None:
        return None, None, None
    try:
        m = mapa(spec.variables, spec.unos, spec.indiferentes) if con_mapa else None
        r = (m.resolver(forma, criterio) if con_mapa else
             quine_mccluskey(len(spec.variables), spec.unos, spec.indiferentes,
                             nombres=spec.variables, forma=forma, criterio=criterio))
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.log.a.no_pudo_resolver"), refs=tuple(ids))
        return None, None, None
    return spec, m, r


def explicar_karnaugh(texto: str, forma: str = "sop", criterio: str = "literales") -> ExecutionTrace:
    rec = TraceRecorder(KMAP)
    ids = _entrada(rec, texto, {"forma": forma, "criterio": criterio})
    spec, m, r = _resolver(rec, texto, forma, criterio, ids)
    if r is None:
        return rec.finish()
    base = rec.event(EventKind.STEP, _m("ex.log.mapa_variables", n=_v(m.n), v=_v(', '.join(m.nombres))),
                     refs=tuple(ids),
                     why=_m("ex.log.filas_columnas_codigo_gray"),
                     values=(("unos", _txt(",".join(map(str, spec.unos)) or "-")),
                             ("indiferentes", _txt(",".join(map(str, spec.indiferentes)) or "-"))))
    sol = r.soluciones[0]
    grupos = []
    for k, imp in enumerate(sol.implicantes, 1):
        grupos.append(rec.event(EventKind.STEP, _corta(explicar_grupo(m, imp, k, forma)), refs=(base,),
                                values=(("celdas", _txt(",".join(map(str, imp.minterminos())))),)))
    res = rec.event(EventKind.RESULT, _corta(f"F = {sol.texto()}"), refs=tuple(grupos) or (base,),
                    values=(("soluciones", _n(len(r.soluciones))), ("sello", _txt(_corta(r.sello)))),
                    result=_txt(_corta(sol.texto())))
    objetivo = set(spec.unos) if forma == "sop" else set(spec.ceros)
    dc = set(spec.indiferentes)
    malos = []
    for imp in sol.implicantes:
        cs = imp.minterminos()
        k = len(cs)
        if k & (k - 1) or not set(cs) <= objetivo | dc:
            malos.append(cs)
    rec.check(_m("ex.log.cada_grupo_2_k"), _txt(len(malos)), _txt(0),
              not malos, refs=(res,), detail=_corta(str(malos[:3])) if malos else "")
    _funcion_ok(rec, sol.expr, spec, (res,), _m("ex.log.expresion_mapa_evaluada_fila"))
    return rec.finish()


def _primos_fuerza_bruta(n, objetivo, dc):
    """Cubos de los 3ⁿ contenidos en objetivo ∪ d que no caben en otro mayor. Convenio de la
    tabulación clásica (el del motor): también cuenta un primo hecho solo de indiferentes; la
    tabla de cobertura ya no lo elige porque no cubre ningún objetivo."""
    permitidas = objetivo | dc
    imps = []
    for trits in product((0, 1, 2), repeat=n):
        cs = [0]
        for t in trits:
            cs = [c * 2 + b for c in cs for b in ((0, 1) if t == 2 else (t,))]
        s = frozenset(cs)
        if s <= permitidas:
            imps.append(s)
    return {s for s in imps if not any(s < o for o in imps)}


def explicar_qm(texto: str, forma: str = "sop", criterio: str = "literales") -> ExecutionTrace:
    rec = TraceRecorder(QM)
    ids = _entrada(rec, texto, {"forma": forma, "criterio": criterio})
    spec, _mapa, r = _resolver(rec, texto, forma, criterio, ids, con_mapa=False)
    if r is None:
        return rec.finish()
    letra = "m" if forma == "sop" else "M"
    prev = rec.event(EventKind.STEP, _corta(_junto(_m("ex.log.tabulacion_desde", letra=_v(letra),
                                                      v=_v(','.join(map(str, r.unos)))), f" + d({','.join(map(str, r.indiferentes))})"
                                               if r.indiferentes else "")), refs=tuple(ids))
    for col in r.columnas:
        filas = sum(len(g) for _, g in col.grupos)
        comb = sum(f.combinado for _, g in col.grupos for f in g)
        prev = rec.event(EventKind.STEP, _m("ex.log.a.columna_implicantes_combinan", numero=_v(col.numero),
                                            filas=_v(filas), comb=_v(comb)),
                         refs=(prev,), values=(("filas", _n(filas)), ("combinados", _n(comb))))
    nombres = r.nombres
    primos = rec.event(EventKind.STEP, _corta(_m("ex.log.primos", lista=", ".join(
        f"{r.etiquetas[p]} = {to_text(p.expr(nombres, forma))}" for p in r.primos))), refs=(prev,),
        values=(("primos", _n(len(r.primos))),))
    prev = rec.event(EventKind.STEP, _corta(_m("ex.log.esenciales", lista=", ".join(r.etiquetas[p]
                                                                                    for p in r.esenciales)
                                                  or _m("ex.log.ninguno"))), refs=(primos,))
    for linea in (*r.pasos, *r.petrick)[:MAX_FILAS]:
        prev = rec.event(EventKind.STEP, _corta(linea), refs=(prev,))
    sol = r.soluciones[0]
    res = rec.event(EventKind.RESULT, _corta(f"F = {sol.texto()}"), refs=(prev,),
                    values=(("soluciones", _n(len(r.soluciones))), ("certificado", _txt(r.certificado))),
                    result=_txt(_corta(sol.texto())))
    n = len(nombres)
    if n <= MAX_FUERZA_BRUTA:
        objetivo = set(r.unos)
        bruta = _primos_fuerza_bruta(n, objetivo, set(r.indiferentes))
        motor = {frozenset(p.minterminos()) for p in r.primos}
        rec.check(_m("ex.log.primos_fuerza_bruta_sobre"), _txt(len(motor ^ bruta)), _txt(0),
                  motor == bruta, refs=(primos,),
                  detail=_m("ex.log.motor_fuerza_bruta", n=_v(len(motor)), n2=_v(len(bruta))) if motor != bruta else "")
    else:
        rec.check(_m("ex.log.primos_fuerza_bruta_sobre"), _txt(f"n = {n}"), _txt(f"n ≤ {MAX_FUERZA_BRUTA}"),
                  None, refs=(primos,), detail=_m("ex.log.mas_variables_no_enumera",
                                                  max_fuerza_bruta=_v(MAX_FUERZA_BRUTA)))
    _funcion_ok(rec, sol.expr, spec, (res,), _m("ex.log.a.solucion_evaluada_fila_fila"))
    return rec.finish()


# -- reproducción -------------------------------------------------------------------------------
# -- simplificación algebraica (DL-1) -----------------------------------------------------------
def resolver_simplificacion(texto: str, objetivo: str = "sop"):
    """La reducción de la pestaña «Álgebra» (DL-1): ``(Simplificacion, notación, variables,
    filas a 1, indiferentes)``. Una función dada por índices o con indiferentes parte de su
    canónica (§4.8); una expresión, de sí misma con la notación del alumno."""
    from academic_core.domain.digital.boolean import (
        parse_con_notacion,
        truth_table,
        variables,
    )
    from academic_core.domain.digital.boolean.expr import Notacion
    from academic_core.domain.digital.boolean.simplify import (
        simplificar,
        simplificar_funcion,
    )
    spec = None
    if any(t in texto for t in ("Σ", "∑", "Π", "∏", "d(", "=")) and "<=>" not in texto:
        spec = parse_function(texto)
    if spec is not None and (spec.indiferentes or spec.forma != "expresion"):
        r = simplificar_funcion(spec.variables, spec.unos, spec.indiferentes, objetivo)
        return r, Notacion(), tuple(spec.variables), tuple(spec.unos), tuple(spec.indiferentes)
    expr, nota = parse_con_notacion(spec.expr and texto.split("=", 1)[1] if spec else texto)
    r = simplificar(expr, objetivo)
    names = tuple(spec.variables if spec else variables(expr))
    unos = tuple(truth_table(expr, names).minterms()) if names else ((0,) if evaluate(expr, {}) else ())
    return r, nota, names, unos, ()


def explicar_simplificacion(texto: str, objetivo: str = "sop") -> ExecutionTrace:
    """``digital.boolean-simplify``: un STEP por ley aplicada (antes → después, subtérmino y
    sustitución). CHECK, por evaluación recursiva fila a fila (no por la comparación de tablas
    con la que el motor construye cada paso): los pasos se encadenan desde la expresión de
    partida hasta el resultado; cada paso y su subtérmino son equivalentes (n ≤
    ``MAX_ENUMERAR``, si no ``NOT_APPLICABLE``); el resultado da la función en las filas
    especificadas."""
    from academic_core.domain.digital.boolean.expr import variables as _vars
    rec = TraceRecorder(ALGEBRA)
    if objetivo not in ("sop", "pos"):
        raise _invalid("INVALID_INPUT", _m("ex.log.a.objetivo_sop_pos"))
    ids = _entrada(rec, texto, {"objetivo": objetivo})
    try:
        r, nota, names, unos, dc = resolver_simplificacion(texto, objetivo)
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.log.a.no_pudo_reducir"), refs=tuple(ids))
        return rec.finish()

    def T(e):
        return to_text(e, notacion=nota)
    prev = rec.event(EventKind.STEP, _corta(_m("ex.log.parte", v=_v(T(r.original)))), refs=tuple(ids),
                     why=_m("ex.log.funcion_indices_indiferentes_parte")
                     if dc or any(c in texto for c in "Σ∑Π∏") else None)
    for i, p in enumerate(r.pasos, 1):
        prev = rec.event(EventKind.STEP, _corta(_m("ex.log.paso_ley", i=_v(i), ley=Nombre(p.ley.nombre),
                                                   antes=T(p.antes), despues=T(p.despues))),
                         refs=(prev,), formula=_corta(p.enunciado), why=_corta(p.justificacion),
                         values=(("paso", _n(i)), ("ley", _txt(p.ley.id)),
                                 ("subtermino", _txt(T(p.sub_antes)))))
    for a in r.avisos:
        prev = rec.event(EventKind.WARNING, _corta(a), refs=(prev,))
    res = rec.event(EventKind.RESULT, _corta(f"F = {T(r.final)}"), refs=(prev,),
                    values=(("pasos", _n(len(r.pasos))),), result=_txt(T(r.final)))
    cadena = [r.original] + [x for p in r.pasos for x in (p.antes, p.despues)] + [r.final]
    rotos = [k for k in range(0, len(cadena), 2) if cadena[k] != cadena[k + 1]]
    rec.check(_m("ex.log.pasos_encadenan_desde_expresion"),
              _txt(len(rotos)), _txt(0), not rotos, refs=(res,),
              detail=_m("ex.log.b.eslabones", v=_v(rotos[:8])) if rotos else "")
    todas = tuple(sorted(set(names) | {v for p in r.pasos
                                       for e in (p.antes, p.despues, p.sub_antes, p.sub_despues)
                                       for v in _vars(e)}))
    if len(todas) > MAX_ENUMERAR:
        rec.check(_m("ex.log.cada_paso_equivalente_fila"), _txt(_m("ex.log.a.sin_enumerar")), _txt(0), None,
                  refs=(res,), detail=_m("ex.log.b.variables", n=_v(len(todas)), max_enumerar=_v(MAX_ENUMERAR)))
    else:
        filas = [_env(todas, i) for i in range(1 << len(todas))]
        malos = [i for i, p in enumerate(r.pasos, 1)
                 if any(evaluate(p.antes, f) != evaluate(p.despues, f) or
                        evaluate(p.sub_antes, f) != evaluate(p.sub_despues, f) for f in filas)]
        rec.check(_m("ex.log.cada_paso_su_subtermino", n=_v(len(filas))),
                  _txt(len(malos)), _txt(0), not malos, refs=(res,),
                  detail=_m("ex.log.b.pasos", v=_v(malos[:8])) if malos else "")
    if len(names) > MAX_ENUMERAR:
        rec.check(_m("ex.log.a.resultado_da_funcion"), _txt(_m("ex.log.a.sin_enumerar")), _txt(0), None, refs=(res,),
                  detail=_m("ex.log.b.variables", n=_v(len(names)), max_enumerar=_v(MAX_ENUMERAR)))
    else:
        dcs, unos_s = set(dc), set(unos)
        malas = [i for i in range(1 << len(names)) if i not in dcs
                 and evaluate(r.final, _env(names, i)) != (i in unos_s)]
        rec.check(_m("ex.log.resultado_da_funcion_filas"), _txt(len(malas)),
                  _txt(0), not malas, refs=(res,), detail=_m("ex.log.b.filas", v=_v(malas[:8])) if malas else "")
    return rec.finish()


def reproducir(traza: ExecutionTrace) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or traza.operation not in OPERACIONES:
        raise _invalid("INVALID_TRACE", _m("ex.log.no_traza_logica_combinacional"))
    e = {k: v.text for k, v in traza.inputs}
    if traza.operation == TABLA:
        return explicar_tabla(e["funcion"])
    if traza.operation == CANONICA:
        return explicar_canonica(e["funcion"])
    if traza.operation == ALGEBRA:
        return explicar_simplificacion(e["funcion"], e.get("objetivo", "sop"))
    f = explicar_karnaugh if traza.operation == KMAP else explicar_qm
    return f(e["funcion"], e.get("forma", "sop"), e.get("criterio", "literales"))


__all__ = ["ALGEBRA", "CANONICA", "KMAP", "OPERACIONES", "QM", "TABLA", "explicar_canonica", "explicar_karnaugh",
           "explicar_qm", "explicar_simplificacion", "explicar_tabla", "reproducir",
           "resolver_simplificacion"]
