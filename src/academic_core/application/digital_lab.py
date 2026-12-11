# SPDX-License-Identifier: MIT
"""Fachada del laboratorio de Diseño Digital (Anexo C), sin Qt.

Convierte texto del alumno en resultados listos para mostrar: la reducción
algebraica con sus pasos (DL-1), la tabla de verdad y la corrección de un paso
propuesto (modo asistido). Los pasos se escriben con los **símbolos que usó el
alumno** (notación de origen, DL-0). Los errores llegan como ``ValidationError``
con mensaje en español; la UI no inventa mensajes.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.digital.boolean import (
    Notacion,
    sigma_texto,
    to_text,
)
from academic_core.domain.digital.boolean.laws import LEYES
from academic_core.domain.digital.boolean.rewrite import (
    NO_OFRECIDAS,
    PasoAlgebra,
    _buscar_termino,
    comprobar_paso,
    formatear_paso,
)
from academic_core.domain.digital.mensajes import Nombre as _Nombre
from academic_core.domain.digital.mensajes import NombreEnMinusculas as _Min
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import AcademicCoreError, ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    # el texto de un sello del contrato (``Seal.as_text``, común con otros Labs) con plantilla
    "app.lab.sello.verificado": "{marca} Verificado",
    "app.lab.sello.solo_numerico": "{marca} Solo numérico",
    "app.lab.sello.discrepa": "{marca} Discrepa",
    "app.lab.sello.con_metodo": "{base} ({metodo})",
    "app.lab.w.plural": "s",
    "app.lab.w.logico": "lógico",
    "app.lab.resultado_traza": "Resultado: {r}",
    "app.lab.grupo_debe_ser_lista": "el grupo {k} debe ser una lista de números de celda separados por comas",
    "app.lab.escribe_menos_grupo_p": "escribe al menos un grupo, p. ej. 0,1,4,5; 3,7",
    "app.lab.escribe_funcion_linea": "escribe una función por línea",
    "app.lab.todas_funciones_deben_usar": "todas las funciones deben usar las mismas variables, en el mismo orden",
    "app.lab.mapas_paralelo_misma_letra": "Mapas en paralelo (la misma letra es el mismo término; en mayúscula, "
                                          "compartido):",
    "app.lab.realizacion_desconocida": "realización desconocida {tipo}",
    "app.lab.valor_0_1_x": "un valor 0, 1 o X por fila",
    "app.lab.indiferentes_dos_funciones_deben": "con indiferentes en las dos, las funciones deben usar las mismas "
                                                "variables en el mismo orden",
    "app.lab.otra_funcion_usa_variables": "la otra función usa variables que no están en la de los indiferentes",
    "app.lab.circuito_tiene_salidas_llama": "el circuito tiene las salidas {v}; llama a la función como una de ellas",
    "app.lab.funcion_usa_no_son": "la función usa {v}, que no son entradas del circuito",
    "app.lab.circuito_tiene_salidas_llama_2": "el circuito tiene las salidas {v}; llama a la función como una de ellas",
    "app.lab.filas_variables_evaluando_circuito": "{f} filas de {n} variables, evaluando el circuito puerta a puerta: "
                                                  "es más hondo que la profundidad máxima de una expresión",
    "app.lab.escribe_funcion_esperada_modelo": "escribe la función esperada (modelo de referencia) o pega un CSV con "
                                               "las salidas esperadas",
    "app.lab.referencia_usa_no_entrada": "la referencia usa {v}, que no es una entrada del circuito",
    "app.lab.escribe_si_p_entonces": "escribe «si P entonces Q» (o «P -> Q»)",
    "app.lab.definicion_sin": "definición sin «=»: {v}",
    "app.lab.salida_no_depende": "La salida {s} no depende de: {v}",
    "app.lab.inercial_filtra_impulsos_cortos": "Inercial (filtra impulsos cortos)",
    "app.lab.escribe_suma_productos_producto": "escribe una suma de productos (o un producto de sumas)",
    "app.lab.sin_riesgos_estaticos_cambios": "Sin riesgos estáticos de {v} para cambios de una sola variable.",
    "app.lab.comprobado_terminos_anadidos_no": "✔ comprobado: los términos añadidos no cambian la función y la "
                                               "cubierta nueva no tiene riesgos",
    "app.lab.solo_riesgos_estaticos_cambio": "Solo riesgos estáticos de un cambio en dos niveles; los dinámicos, los "
                                             "de varios cambios y los de circuitos multinivel, con «Analizar "
                                             "transición».",
    "app.lab.escribe_puerta_retardo_tplh": "«{trozo}»: escribe puerta=retardo (o =tplh/tphl)",
    "app.lab.no_puerta_circuito": "«{k}» no es una puerta del circuito",
    "app.lab.retardo_tplh_tphl": "«{trozo}»: retardo o tplh/tphl",
    "app.lab.escribe_puerta_retardo_tplh_2": "escribe puerta=retardo (o =tplh/tphl)",
    "app.lab.modelo_ventana_necesita_tcd": "el modelo de ventana necesita el tcd",
    "app.lab.sin_glitches_estos_retardos": "Sin glitches con estos retardos (no demuestra que no haya riesgos).",
    "app.lab.escribe_entrada_0_entrada": "{que}: «{trozo}»: escribe entrada=0 o entrada=1",
    "app.lab.no_entrada": "{que}: «{k}» no es una entrada ({v})",
    "app.lab.circuito_no_tiene_entradas": "el circuito no tiene entradas",
    "app.lab.transicion_estados_explorados": "Transición {cab} — {v}; {estados} estados explorados",
    "app.lab.sin_riesgo_como_mucho": "{n}: sin riesgo ({inicial} → {fin}, como mucho {max_cambios} cambio{v})",
    "app.lab.puede_oscilar_cambios_no": "{n}: puede oscilar (cambios no acotados); finales posibles {v}",
    "app.lab.carrera_critica_puede_acabar": "{n}: carrera crítica, puede acabar en {fin}",
    "app.lab.riesgo_hasta_cambios_produce": "⚠ {n}: riesgo {tipo} ({v}) ({inicial} → {fin}, hasta {max_cambios} "
                                            "cambios); se produce si cambian en este orden: {pasos}",
    "app.lab.maximo_exacto_modelo_elegido": "Máximo exacto en el modelo elegido con retardos inerciales (todos los "
                                            "órdenes de cambio, cualquier retardo). Valor final por simulación "
                                            "ternaria de Eichelberger (conservadora): ",
    "app.lab.reproduccion_desde_entradas": "Reproducción desde las entradas: {status}",
    "app.lab.no_hay_explicacion_fila": "no hay explicación de la fila {fila}",
    "app.lab.falta_valor": "falta el valor de {v}",
    "app.lab.falta_valor_2": "falta el valor de {v}",
    "app.lab.falta_texto_digest": "falta el texto de {k} (digest {v}…)",
    "app.lab.no_hay_circuito_editor": "no hay circuito en el editor",
    "app.lab.diseno_no_traza": "el diseño no es el de la traza",
    "app.lab.origen": "origen «{origen}»",
    "app.lab.operacion": "operación «{op}»",
    "app.lab.carga_antes_diseno_comparar": "carga antes el diseño con el que comparar",
    "app.lab.no_hay_circuito_editor_2": "no hay circuito en el editor",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.lab.a.sin_factorizacion_multinivel": "Sin factorización multinivel: ",
    "app.lab.a.multinivel_subexpresiones_comunes": "\n\nMultinivel (subexpresiones comunes):\n",
    "app.lab.a.sin_riesgos": "Sin riesgos: ",
    "app.lab.a.sin_verificar": "✘ sin verificar",
    "app.lab.a.modelo_retardo": "Modelo {modelo}; retardo {v}",
    "app.lab.a.puertas_laxas": ", puertas laxas",
    "app.lab.a.digital_trace_2": "digital-trace/2 · {v}…",
    "app.lab.a.sin_cambios": "sin cambios",
    "app.lab.a.funcion": "de función",
    "app.lab.a.retardos_transporte_no_filtran": "Con retardos de transporte (no filtran impulsos), cota de cambios: ",
    "app.lab.a.verificacion_comprobaciones_fallidas": "Verificación: {value} ({checks} comprobaciones, {failed} "
                                                      "fallidas)",
    "app.lab.a.traza_e0_verificacion_reproduccion": "Traza E0 {operation} · {v}… · verificación {value} · reproducción "
                                                    "{rep}",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.lab.b.variables": "Variables: {v}",
    "app.lab.b.tcd": ", tcd {contaminacion}",
    "app.lab.b.inicial": "{v} (inicial {v2}): {txt}",
    "app.lab.b.traza_e0": "Traza E0 {operation} · {v}… · {value}",
}
registrar(TEXTOS)


def _sello_texto(sello) -> str:
    """``sello.as_text()`` (el mismo texto) con plantilla: el veredicto y el método, que el
    dominio digital da como ``Mensaje``, se traducen en la interfaz."""
    k = {"verificado": "app.lab.sello.verificado", "solo_numerico": "app.lab.sello.solo_numerico",
         "discrepa": "app.lab.sello.discrepa"}.get(sello.verdict)
    if k is None:
        return sello.as_text()
    base = _m(k, marca=_v(sello.mark))
    r = _m("app.lab.sello.con_metodo", base=_v(base), metodo=_v(sello.method)) if sello.method else base
    return r

OBJETIVOS = (("sop", "Suma de productos (SOP)"), ("pos", "Producto de sumas (POS)"))


@dataclass(frozen=True)
class PasoVista:
    numero: int
    ley: str
    resumen: str        # una línea: «ley → expresión»
    detalle: str        # bloque de §4.6
    antes: str
    despues: str
    subtermino: str
    pos_sub: int = -1    # DL-7: dónde está el subtérmino en ``antes`` (-1: no se localiza)


@dataclass(frozen=True)
class ReduccionVista:
    original: str
    final: str
    sello: str
    pasos: tuple[PasoVista, ...]
    avisos: tuple[str, ...]
    minterminos: str
    parcial: bool


def _pasos(pasos: list[PasoAlgebra], notacion: Notacion) -> tuple[PasoVista, ...]:
    n = len(pasos)
    out = []
    for i, p in enumerate(pasos, 1):
        def T(e):
            return to_text(e, notacion=notacion)
        antes, sub = T(p.antes), T(p.sub_antes)
        pos = _buscar_termino(antes, sub) if sub != antes else -1
        out.append(PasoVista(i, p.ley.nombre, _junto(f"{i}. ", _Nombre(p.ley.nombre), ": ", T(p.despues)),
                             formatear_paso(p, i, n, notacion=notacion), antes,
                             T(p.despues), sub, pos))
    return tuple(out)


def reducir(texto: str, objetivo: str = "sop") -> ReduccionVista:
    """Reduce la expresión escrita por el alumno, con pasos verificados.

    También admite una función con indiferentes (``F(A,B,C) = Σm(…) + d(…)``): entonces
    se parte de la canónica con los indiferentes elegidos donde reducen (§4.8)."""
    from academic_core.domain.execution.digital_logica import resolver_simplificacion
    r, nota, names, unos, dc = resolver_simplificacion(texto, objetivo)
    mts = sigma_texto(unos, dc) if names else ""
    res = r.resultado_contrato()
    return ReduccionVista(texto, to_text(r.final, notacion=nota), _sello_texto(res.sello),
                          _pasos(r.pasos, nota), tuple(r.avisos), mts, r.parcial)


def reducir_controlado(texto: str, objetivo: str = "sop", *, cancelar=None,
                       progreso=None) -> ReduccionVista:
    """``reducir`` para ejecutarlo en un hilo (DL-13): ``cancelar()`` se consulta en los
    bucles largos (álgebra y Quine-McCluskey) y lanza ``Cancelado``; ``progreso(etapa,
    cuenta)`` recibe los pasos del álgebra y los nodos de la búsqueda del mínimo."""
    from academic_core.domain.digital.control import Control, bajo_control
    with bajo_control(Control(cancelar, progreso)):
        return reducir(texto, objetivo)


def controlado(fn, *args, cancelar=None, progreso=None, **kwargs):
    """Ejecuta ``fn(*args, **kwargs)`` bajo el control común (DL-13), para llamarlo desde
    un hilo: síntesis, multisalida y otras realizaciones usan Quine-McCluskey y Petrick,
    que consultan ``cancelar()`` (lanza ``Cancelado``) e informan con ``progreso``."""
    from academic_core.domain.digital.control import Control, bajo_control
    with bajo_control(Control(cancelar, progreso)):
        return fn(*args, **kwargs)


def leyes_para_elegir() -> tuple[tuple[str, str], ...]:
    """(id, «Nombre: enunciado») de las leyes que el modo asistido ofrece."""
    return tuple((ley.id, f"{ley.nombre}: {ley.enunciado}") for ley in LEYES
                 if ley.id not in NO_OFRECIDAS)


def leyes_por_partes() -> tuple[tuple[str, str, str], ...]:
    """(id, nombre, enunciado) de las mismas leyes: la vista traduce el nombre."""
    return tuple((ley.id, ley.nombre, ley.enunciado) for ley in LEYES
                 if ley.id not in NO_OFRECIDAS)


def corregir_paso(antes: str, despues: str, ley_id: str | None = None) -> tuple[bool, str]:
    """(válido, mensaje) para el paso que propone el alumno (§4.5)."""
    v = comprobar_paso(antes, despues, ley_id or None)
    return v.valido, v.mensaje


# -- DL-2: Karnaugh, Quine-McCluskey y síntesis -----------------------------------------

FORMAS = (("sop", "Agrupar unos (SOP)"), ("pos", "Agrupar ceros (POS)"))
CRITERIOS_VISTA = (("literales", "Mínimo de literales"), ("terminos", "Mínimo de términos"),
                   ("puertas", "Mínimo de puertas"), ("entradas", "Mínimo de entradas"),
                   ("ponderado", "Puertas + entradas"))
SINTESIS = (("and_or", "AND-OR (dos niveles)"), ("or_and", "OR-AND (dos niveles)"),
            ("nand", "Solo NAND"), ("nor", "Solo NOR"), ("aoi", "AOI (AND-NOR)"),
            ("oai", "OAI (OR-NAND)"))
REALIZACIONES = (("mux", "Multiplexor (Shannon)"), ("decodificador", "Decodificador + OR"),
                 ("rom", "ROM (tabla → memoria)"), ("multinivel", "Factorización multinivel"),
                 ("espresso", "Espresso (heurística)"))


@dataclass(frozen=True)
class KarnaughVista:
    mapa: object                      # kmap.MapaK
    resultado: object                 # qm.ResultadoQM
    soluciones: tuple[str, ...]
    grupos: tuple[tuple[str, ...], ...]   # explicación de grupos de cada solución
    explicacion: str                  # tabulación, cobertura, Petrick
    sello: str
    primos: tuple[str, ...]
    avisos: tuple[str, ...]


def _funcion(texto: str):
    from academic_core.domain.digital.boolean import parse_function
    return parse_function(texto)


def karnaugh(texto: str, forma: str = "sop", criterio: str = "literales",
             not_gratis: bool = True) -> KarnaughVista:
    """Mapa, mínimo certificado (todas las soluciones) y explicación, desde texto
    (expresión, ``F(A,B,C) = …`` o ``Σm(…) + d(…)``)."""
    from academic_core.domain.digital.boolean.kmap import explicar_solucion, mapa
    spec = _funcion(texto)
    m = mapa(spec.variables, spec.unos, spec.indiferentes)
    r = m.resolver(forma, criterio, not_gratis)
    grupos = tuple(explicar_solucion(m, r, i) for i in range(len(r.soluciones)))
    primos = tuple(f"{r.etiquetas[p]} = {to_text(p.expr(m.nombres, forma))}" for p in r.primos)
    return KarnaughVista(m, r, tuple(s.texto() for s in r.soluciones), grupos, r.explicacion(),
                         r.sello, primos, tuple(spec.avisos) + ((m.aviso,) if m.aviso else ()))


def parse_grupos(texto: str) -> list[list[int]]:
    """``"0,1,4,5; 3,7"`` → ``[[0,1,4,5], [3,7]]`` (grupos separados por ``;``)."""
    from academic_core.errors import ValidationError
    grupos = []
    for k, parte in enumerate(texto.split(";"), 1):
        parte = parte.strip()
        if not parte:
            continue
        try:
            grupos.append([int(x) for x in parte.replace(" ", ",").split(",") if x.strip()])
        except ValueError:
            raise _err(ValidationError, "INVALID_GROUPS", _m("app.lab.grupo_debe_ser_lista", k=_v(k))) from None
    if not grupos:
        raise _err(ValidationError, "INVALID_GROUPS", _m("app.lab.escribe_menos_grupo_p"))
    return grupos


def revisar(texto: str, grupos_texto: str, forma: str = "sop", criterio: str = "literales"):
    """Revisa los grupos que dibuja el alumno (kmap.revisar_grupos)."""
    from academic_core.domain.digital.boolean.kmap import mapa, revisar_grupos
    spec = _funcion(texto)
    m = mapa(spec.variables, spec.unos, spec.indiferentes)
    return revisar_grupos(m, parse_grupos(grupos_texto), forma, criterio)


@dataclass(frozen=True)
class SintesisVista:
    explicacion: str
    informe: str
    diseno: object | None             # DigitalDesign o None si no hay puertas
    avisos: tuple[str, ...]


def diseno_de_red(red, nombre: str = "sintesis"):
    """``DigitalDesign`` del editor a partir de una red sintetizada (estímulos por defecto)."""
    from academic_core.application.digital_design import DigitalDesign, default_stim
    elements, wires = red.a_elementos()
    d = DigitalDesign(nombre)
    k = 0
    for eid, e in elements.items():
        if e["type"] == "INPUT":
            e = {**e, **default_stim(k)}
            k += 1
        d.elements[eid] = e
    d.wires = list(wires)
    return d


def sintesis(texto: str, objetivo: str = "and_or", fan_in: int | None = None,
             criterio: str = "literales") -> SintesisVista:
    from academic_core.domain.digital.boolean.synth import sintetizar
    spec = _funcion(texto)
    s = sintetizar(spec.variables, spec.unos, spec.indiferentes, objetivo=objetivo,
                   fan_in=fan_in, criterio=criterio)
    diseno = None
    avisos = list(s.avisos)
    if s.red.puertas:
        try:
            diseno = diseno_de_red(s.red)
        except Exception as exc:  # noqa: BLE001 - no cabe en el editor: se dice
            avisos.append(getattr(exc, "message", str(exc)).split(": ", 1)[-1])
    return SintesisVista(s.explicacion(), s.informe.texto(), diseno, tuple(avisos))


def multisalida(texto: str) -> str:
    """Varias funciones, una por línea (``F(A,B,C)=Σm(…)``), con las mismas variables."""
    from academic_core.domain.digital.boolean.qm import qm_multisalida
    from academic_core.errors import ValidationError
    specs = [_funcion(linea) for linea in texto.splitlines() if linea.strip()]
    if not specs:
        raise _err(ValidationError, "INVALID_FUNCTION", _m("app.lab.escribe_funcion_linea"))
    nombres = specs[0].variables
    if any(s.variables != nombres for s in specs):
        raise _err(ValidationError, "INVALID_FUNCTION", _m("app.lab.todas_funciones_deben_usar"))
    from academic_core.domain.digital.boolean.multinivel import extraer_comunes
    fs = [(s.nombre or f"F{i}", s.unos, s.indiferentes) for i, s in enumerate(specs, 1)]
    res = qm_multisalida(len(nombres), fs, nombres=nombres)
    try:
        ml = extraer_comunes([(n, e) for n, e in res.exprs]).explicacion()
    except AcademicCoreError as exc:   # p. ej. una salida constante 1: sin factorizar
        ml = _junto(_m("app.lab.a.sin_factorizacion_multinivel"), exc.message.split(": ", 1)[-1])
    return (_junto(res.explicacion(), _mapas_paralelos(nombres, fs, res),
                   _m("app.lab.a.multinivel_subexpresiones_comunes"), ml))


def _mapas_paralelos(nombres, fs, res) -> str:
    """Un mapa por salida con la misma letra para el mismo término (§5.3, salida múltiple);
    en mayúscula los términos compartidos."""
    from academic_core.domain.digital.boolean.kmap import (
        MAX_VARIABLES_K,
        MIN_VARIABLES_K,
        mapa,
    )
    if not MIN_VARIABLES_K <= len(nombres) <= MAX_VARIABLES_K:
        return ""
    todos = []
    for _, ts in res.usados:
        for p in ts:
            if p not in todos:
                todos.append(p)
    letra = {}
    for i, p in enumerate(todos):
        c = "abcdefghijklmnopqrstuvwxyz"[i % 26]
        letra[p] = c.upper() if p in res.compartidos else c
    out = ["", _m("app.lab.mapas_paralelo_misma_letra")]
    for (nombre, unos, indif), (_, ts) in zip(fs, res.usados):
        m = mapa(nombres, unos, indif)
        out += ["", f"{nombre}:", m.texto(list(ts), "".join(letra[p] for p in ts))]
    return _lineas(out)


def realizacion(texto: str, tipo: str, seleccion: str = "") -> str:
    """Otras realizaciones de §5.6 y Espresso (§5.5), como texto explicado y verificado.

    ``seleccion``: variables de selección del multiplexor separadas por comas (vacío:
    todas menos la última)."""
    from academic_core.domain.digital.boolean.espresso import espresso
    from academic_core.domain.digital.boolean.multinivel import factorizar
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    from academic_core.domain.digital.boolean.techmap import (
        a_decodificador,
        a_multiplexor,
        a_rom,
    )
    from academic_core.errors import ValidationError
    spec = _funcion(texto)
    v, u, d = spec.variables, spec.unos, spec.indiferentes
    if tipo == "mux":
        sel = tuple(x.strip() for x in seleccion.split(",") if x.strip()) or None
        return a_multiplexor(v, u, d, seleccion=sel).explicacion()
    if tipo == "decodificador":
        return a_decodificador(v, u, d).explicacion()
    if tipo == "rom":
        return a_rom(v, [(spec.nombre or "F", u, d)]).explicacion()
    if tipo == "multinivel":
        sop = quine_mccluskey(len(v), u, d, nombres=v).minima.expr
        return factorizar(sop).explicacion()
    if tipo == "espresso":
        r = espresso(len(v), u, d, nombres=v)
        return _lineas([f"F = {r.texto()}   ({r.coste.texto()})", *r.registro, r.sello])
    raise _err(ValidationError, "INVALID_MAPPING", _m("app.lab.realizacion_desconocida", tipo=_campo(tipo, repr)))


# -- tabla de verdad (DL-0, §5.1) -------------------------------------------------------------

@dataclass(frozen=True)
class TablaVista:
    variables: tuple[str, ...]
    salida: str
    intermedias: tuple[str, ...]                 # cabeceras de las columnas intermedias
    filas: tuple[tuple[int, tuple[int, ...], tuple[int, ...], str], ...]   # (nº, bits, inter, F)
    sigma: str
    pi: str
    tabla: object                                # TruthTable

    def exportar(self, formato: str, orden: str = "binario") -> str:
        if formato == "csv":
            return self.tabla.to_csv(orden)
        if formato == "latex":
            return self.tabla.to_latex(orden)
        return self.tabla.to_markdown(orden)


def tabla(texto: str, orden: str = "binario", intermedias: bool = False) -> TablaVista:
    """Tabla de verdad de una expresión o de ``F(…) = Σm(…) + d(…)``; filas numeradas,
    Σm y ΠM a la vez y, si se pide, las columnas intermedias (solo desde expresión)."""
    from academic_core.domain.digital.boolean import pi_texto
    from academic_core.domain.digital.boolean.truth import intermediate_columns
    spec = _funcion(texto)
    t = spec.table()
    cols = ()
    if intermedias and spec.expr is not None:
        cols = intermediate_columns(spec.expr, spec.variables)
    filas = []
    for i, bits, vals in t.rows(orden):
        inter = tuple(1 if i in set(rows) else 0 for _, rows in cols)
        v = vals[0]
        filas.append((i, bits, inter, "X" if v is None else str(v)))
    return TablaVista(spec.variables, t.outputs[0], tuple(c for c, _ in cols), tuple(filas),
                      sigma_texto(t.minterms(), t.dont_cares()),
                      pi_texto(t.maxterms(), t.dont_cares()), t)


def funcion_desde_valores(nombres, valores, nombre: str = "F") -> str:
    """Texto ``F(A,B,C) = Σm(…) + d(…)`` a partir de los valores de la columna de salida
    (lista por fila: ``"0"``, ``"1"`` o ``"X"``): para crear una función editando la tabla."""
    from academic_core.errors import ValidationError
    nombres = tuple(nombres)
    if len(valores) != 1 << len(nombres) or any(v not in ("0", "1", "X") for v in valores):
        raise _err(ValidationError, "INVALID_FUNCTION", _m("app.lab.valor_0_1_x"))
    unos = [i for i, v in enumerate(valores) if v == "1"]
    dc = [i for i, v in enumerate(valores) if v == "X"]
    return f"{nombre}({','.join(nombres)}) = {sigma_texto(unos, dc)}"


# -- DL-4: comprobación --------------------------------------------------------------------

METODOS_EQUIV = (("auto", "Automático"), ("tabla", "Tabla de verdad"), ("bdd", "BDD"),
                 ("sat", "SAT"))


def _lado(texto: str):
    """(salidas, nombres, indiferentes) de un texto: expresión o ``F(…) = Σm(…) + d(…)``."""
    from academic_core.domain.digital.boolean.canonical import sop_canonica
    spec = _funcion(texto)
    e = spec.expr if spec.expr is not None else sop_canonica(spec.table())
    return {spec.nombre or "F": e}, spec.variables, spec.indiferentes


def comprobar(texto_a: str, texto_b: str, metodo: str = "auto"):
    """Equivalencia de dos funciones escritas (expresión o Σm/ΠM con indiferentes)."""
    from academic_core.domain.digital.boolean.equiv import equivalencia
    a, va, da = _lado(texto_a)
    b, vb, db = _lado(texto_b)
    (ea,), (eb,) = a.values(), b.values()
    nombres = tuple(dict.fromkeys(va + vb))
    if da and db and va != vb:
        raise _err(ValidationError, "INVALID_FUNCTION", _m("app.lab.indiferentes_dos_funciones_deben"))
    if da or db:   # los índices de los indiferentes se refieren a las variables de su lado
        nombres = va if da else vb
        otras = vb if da else va
        if not set(otras) <= set(nombres):
            raise _err(ValidationError, "INVALID_FUNCTION", _m("app.lab.otra_funcion_usa_variables"))
    return equivalencia(ea, eb, metodo, nombres=nombres, indiferentes=set(da) | set(db))


def comprobar_circuito(diseno, texto: str, metodo: str = "auto"):
    """El circuito (una salida, o la que se llame como la función) frente a una función.
    Las variables de la función son los nombres de las entradas del circuito."""
    from academic_core.domain.digital.boolean.equiv import equivalencia
    try:
        f = diseno.funcion()
    except ValidationError as exc:
        if "profundidad máxima" not in exc.message:
            raise
        return _comprobar_circuito_profundo(diseno, texto, exc)
    b, vb, db = _lado(texto)
    (nombre_b, eb), = b.items()
    salida = nombre_b if nombre_b in f.salidas else (f.salidas[0] if len(f.salidas) == 1 else None)
    if salida is None:
        raise _err(ValidationError, "INVALID_DESIGN",
                   _m("app.lab.circuito_tiene_salidas_llama", v=_v(', '.join(f.salidas))))
    r = equivalencia(f.exprs[salida], eb, metodo, nombres=f.orden if not db else vb,
                     indiferentes=db)
    return r


#: Entradas hasta las que un circuito sin expresión (más hondo que ``MAX_EXPR_DEPTH``) se
#: compara enumerando su tabla con la evaluación puerta a puerta del motor.
MAX_ENTRADAS_PROFUNDO = 12


def _comprobar_circuito_profundo(diseno, texto: str, error):
    """Circuito más hondo que la profundidad máxima de una expresión: se evalúa puerta a puerta
    (``circuit_expr.evaluar_plano``, sin expresiones) en todas las filas y se compara con la
    función escrita. Hasta ``MAX_ENTRADAS_PROFUNDO`` entradas; si no, el error de siempre."""
    from academic_core.domain.digital.boolean import evaluate
    from academic_core.domain.digital.boolean.equiv import Equivalencia
    from academic_core.domain.digital.circuit_expr import evaluar_plano
    els, wires = diseno.datos_planos()
    nombres, salidas = _entradas_y_salidas(els, wires)
    if len(nombres) > MAX_ENTRADAS_PROFUNDO:
        raise error
    b, vb, db = _lado(texto)
    (nombre_b, eb), = b.items()
    orden = tuple(v for _, v in nombres)
    if set(vb) - set(orden):
        raise _err(ValidationError, "INVALID_EXPR",
                   _m("app.lab.funcion_usa_no_son", v=_v(', '.join(sorted(set(vb) - set(orden))))))
    if len(salidas) != 1 and nombre_b not in salidas:
        raise _err(ValidationError, "INVALID_DESIGN",
                   _m("app.lab.circuito_tiene_salidas_llama_2", v=_v(', '.join(salidas))))
    salida = nombre_b if nombre_b in salidas else salidas[0]
    n = len(orden)
    indif = set(db or ())
    for fila in range(1 << n):
        env = {v: (fila >> (n - 1 - k)) & 1 for k, v in enumerate(orden)}
        if indif and sum(env[v] << (len(vb) - 1 - k) for k, v in enumerate(vb)) in indif:
            continue                       # los indiferentes se numeran en el orden de la función
        a = evaluar_plano(els, wires, {i: env[v] for i, v in nombres})[salida]
        bb = int(evaluate(eb, {v: env[v] for v in vb}))
        if a != bb:
            return Equivalencia(False, "tabla", orden, _m("app.lab.filas_variables_evaluando_circuito", n=n, f=1 << n),
                                contraejemplo=env, salidas_que_difieren=(salida,),
                                valores={salida: (a, bb)})
    return Equivalencia(True, "tabla", orden, _m("app.lab.filas_variables_evaluando_circuito", n=n, f=1 << n))


def _entradas_y_salidas(els, wires):
    """``((id, variable), …)`` de las entradas y los ids de las salidas, como los da
    ``design_to_exprs`` pero sin construir expresiones (sirve para circuitos hondos)."""
    from academic_core.domain.digital.circuit_expr import _natural, nombres_de_variables
    nombres = nombres_de_variables(e for e, d in els.items() if d.get("type") == "INPUT")
    usados = {s for s, _, _ in wires}
    clave = lambda g: (_natural(g), g)
    salidas = sorted((g for g, e in els.items() if e.get("type") == "OUTPUT"), key=clave) or \
        sorted((g for g, e in els.items() if e.get("type") not in ("INPUT", "CONST0", "CONST1")
                and g not in usados), key=clave)
    return nombres, tuple(salidas)




def comprobar_circuitos(json_a: str, json_b: str, metodo: str = "auto"):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.boolean.equiv import equivalencia_de_circuitos
    a, b = DigitalDesign.from_json(json_a), DigitalDesign.from_json(json_b)
    return equivalencia_de_circuitos(a.datos_planos(), b.datos_planos(), metodo)


def banco_de_pruebas(diseno, vectores: str = "exhaustivo", referencia: str = "",
                     semilla: int = 1, cantidad: int = 32):
    """Banco sobre el circuito del editor (simulado con F8-Q).

    ``vectores``: ``"exhaustivo"``, ``"aleatorio"`` o un CSV con cabecera (entradas y
    salidas esperadas por id). Sin CSV, las salidas esperadas salen de ``referencia``
    (una expresión sobre los ids de las entradas, o ``F(…) = Σm(…)``)."""
    from academic_core.domain.digital.testbench import (
        aleatorio,
        con_referencia,
        ejecutar_diseno,
        exhaustivo,
        leer_csv,
    )
    f = diseno.funcion()
    ids = [i for i, _ in f.variables]
    if vectores not in ("exhaustivo", "aleatorio"):
        vs = leer_csv(vectores, ids, list(f.salidas))
        return ejecutar_diseno(*diseno.datos_planos(), vs)
    if not referencia.strip():
        raise _err(ValidationError, "INVALID_TESTBENCH", _m("app.lab.escribe_funcion_esperada_modelo"))
    ref, vr, _ = _lado(referencia)
    (e,), = [list(ref.values())]
    from academic_core.domain.digital.boolean.multinivel import _sustituir
    falta = [v for v in vr if v not in ids and v not in dict(f.variables).values()]
    if falta:
        raise _err(ValidationError, "INVALID_TESTBENCH", _m("app.lab.referencia_usa_no_entrada", v=_v(falta[0])))
    var_a_id = {v: i for i, v in f.variables}
    from academic_core.domain.digital.boolean.expr import Var as _V
    e = _sustituir(e, {v: _V(i) for v, i in var_a_id.items() if v != i and v in vr})
    base = exhaustivo(ids) if vectores == "exhaustivo" else aleatorio(ids, cantidad, semilla)
    salida = f.salidas[0]
    return ejecutar_diseno(*diseno.datos_planos(), con_referencia(base, {salida: e}))


def asercion(texto: str, contexto: str = "", metodo: str = "auto"):
    """``si P entonces Q`` (o ``P -> Q``). En ``contexto`` se pueden definir salidas,
    una por línea (``Y = A·B``), que la aserción usa por su nombre."""
    import re as _re

    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.multinivel import _sustituir
    from academic_core.domain.digital.testbench import comprobar_asercion
    m = _re.fullmatch(r"\s*(?:si\s+)?(.+?)\s*(?:entonces|->|=>|⇒)\s*(.+?)\s*", texto,
                      _re.IGNORECASE | _re.DOTALL)
    if not m:
        raise _err(ValidationError, "INVALID_ASSERTION", _m("app.lab.escribe_si_p_entonces"))
    defs = {}
    for linea in contexto.splitlines():
        if not linea.strip():
            continue
        if "=" not in linea:
            raise _err(ValidationError, "INVALID_ASSERTION", _m("app.lab.definicion_sin", v=_v(linea.strip())))
        k, v = linea.split("=", 1)
        defs[k.strip()] = parse_expr(v)
    p, q = (_sustituir(parse_expr(x), defs) for x in m.groups())
    return comprobar_asercion(p, q, metodo)


def testabilidad(diseno, metodo: str = "auto") -> str:
    """Fallos stuck-at con sus vectores (ATPG) y entradas que nunca influyen."""
    from academic_core.domain.digital.testability import atpg, soporte
    f = diseno.funcion()
    lineas = []
    for s in f.salidas:
        _, nunca = soporte(f.exprs[s], f.orden)
        nombre = {v: i for i, v in f.variables}
        if nunca:
            lineas.append(_m("app.lab.salida_no_depende", s=_v(s), v=_v(', '.join(nombre[v] for v in nunca))))
    return _lineas([atpg(*diseno.datos_planos(), metodo).explicacion(), *lineas])



# -- DL-5: riesgos y simulación con retardos ------------------------------------------------------

MODELOS_RETARDO = (("inercial", _m("app.lab.inercial_filtra_impulsos_cortos")),
                   ("transporte", "Transporte (pasa todo)"),
                   ("ventana", "Ventana tcd/tpd (6.004)"))


def riesgos(texto: str, forma: str = "sop") -> str:
    """Riesgos estáticos de la SOP (o POS) escrita, tal como se construiría, y la cubierta
    con los términos de consenso que los quitan."""
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import to_text
    from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
    if not texto.strip():
        raise _err(ValidationError, "INVALID_EXPR", _m("app.lab.escribe_suma_productos_producto"))
    inf = riesgos_estaticos(parse_expr(texto), None, forma)
    lineas = [_m("app.lab.b.variables", v=_v(', '.join(inf.nombres)))]
    if inf.sin_riesgos:
        lineas.append(_m("app.lab.sin_riesgos_estaticos_cambios", v=_v('1' if forma == 'sop' else '0')))
    else:
        lineas += [r.texto(inf.nombres, forma) for r in inf.riesgos]
        lineas.append(_junto(_m("app.lab.a.sin_riesgos"), to_text(inf.arreglada(), "unicode")))
    lineas.append((_m("app.lab.comprobado_terminos_anadidos_no")) if inf.verificado else _m("app.lab.a.sin_verificar"))
    lineas.append(_m("app.lab.solo_riesgos_estaticos_cambio"))
    return _lineas(lineas)


@dataclass(frozen=True)
class SimulacionVista:
    traza: object
    alias: dict
    texto: str
    glitches: tuple
    redes: tuple = ()          # (nombre visible, red de la traza) para la forma de onda


def _retardos_por_puerta(texto: str, origen: dict, puertas: set) -> dict:
    """``and1=2, not1=3/5`` → retardo por puerta del esquema (``tplh/tphl`` o uno común)."""
    out: dict = {}
    for trozo in [x.strip() for x in texto.replace(";", ",").split(",") if x.strip()]:
        if "=" not in trozo:
            raise _err(ValidationError, "INVALID_DELAY", _m("app.lab.escribe_puerta_retardo_tplh", trozo=_v(trozo)))
        k, v = (x.strip() for x in trozo.split("=", 1))
        planas = [p for p in puertas if origen.get(p, p) == k]
        if not planas:
            raise _err(ValidationError, "INVALID_DELAY", _m("app.lab.no_puerta_circuito", k=_v(k)))
        par = tuple(x.strip() for x in v.split("/")) if "/" in v else (v, v)
        if len(par) != 2 or not all(par):
            raise _err(ValidationError, "INVALID_DELAY", _m("app.lab.retardo_tplh_tphl", trozo=_v(trozo)))
        for p in planas:
            out[p] = par
    return out


def guardar_retardos(diseno, por_puerta: str) -> int:
    """Guarda en el diseño los retardos escritos como ``and1=2, not1=3/5`` (DL-5); vuelven
    con el JSON y valen al simular salvo que «por puerta» diga otro. Devuelve cuántas puertas
    cambian. Todo o nada: si una entrada no vale, no se guarda ninguna."""
    els, _ = diseno.datos_planos()
    origen = diseno.plano().origen
    puertas = {e for e, x in els.items() if x["type"] not in ("INPUT", "OUTPUT", "CONST0", "CONST1", "BUS")}
    pares = _retardos_por_puerta(por_puerta, origen, puertas)
    if not pares:
        raise _err(ValidationError, "INVALID_DELAY", _m("app.lab.escribe_puerta_retardo_tplh_2"))
    estado = diseno.snapshot()
    try:
        for p, (lh, hl) in pares.items():
            diseno.set_delay(origen.get(p, p), lh, hl)
    except ValidationError:
        diseno.restore(estado)
        raise
    return len(pares)


def _circuito_ampliado(diseno, retardo: str, modelo: str, contaminacion: str, laxa: bool,
                       por_puerta: str):
    """El circuito del editor en el motor ampliado: ``(circuito, alias de salidas, elementos)``."""
    from academic_core.domain.digital.digital2.puente import desde_plano
    els, wires = diseno.datos_planos()
    if modelo == "ventana" and not str(contaminacion).strip():
        raise _err(ValidationError, "INVALID_DELAY", _m("app.lab.modelo_ventana_necesita_tcd"))
    origen0 = diseno.plano().origen
    puertas = {e for e, x in els.items() if x["type"] not in ("INPUT", "OUTPUT", "CONST0", "CONST1", "BUS")}
    retardos = _retardos_por_puerta(por_puerta, origen0, puertas)
    c, alias = desde_plano(els, wires, retardos=retardos, retardo=retardo.strip() or "0", modelo=modelo,
                           contaminacion=(contaminacion.strip() or None) if modelo == "ventana" else None,
                           laxa=laxa and modelo == "ventana")
    return c, alias, els


def simular_con_retardos(diseno, retardo: str = "1", modelo: str = "inercial",
                         contaminacion: str = "", laxa: bool = False, hasta: str = "",
                         por_puerta: str = "") -> SimulacionVista:
    """El circuito del editor en el motor ampliado (DL-5): un retardo común por puerta
    (``tplh = tphl``), modelo inercial, de transporte o de ventana tcd/tpd (con puertas laxas o
    no), estímulos de las entradas. ``por_puerta`` (``and1=2, not1=3/5``) cambia el retardo
    de puertas concretas. Lista los cambios de cada salida y los glitches."""
    from academic_core.domain.digital.digital2.analisis import (
        cambios_efectivos,
        glitches,
    )
    from academic_core.domain.digital.digital2.motor import Simulador
    c, alias, els = _circuito_ampliado(diseno, retardo, modelo, contaminacion, laxa, por_puerta)
    traza = Simulador(c).ejecutar(hasta=hasta.strip() or None)
    instantes = sorted({t for e in c.estimulos.values() for t, _ in e.cambios})
    origen = diseno.plano().origen
    vistas = alias or {r: r for r in c.redes if els.get(r, {}).get("type") not in ("INPUT",)}
    gl: list = []
    lineas = [_junto(_m("app.lab.a.modelo_retardo", modelo=_palabra(modelo), v=_v(retardo or 0)), _junto(_m("app.lab.b.tcd",
                                                                                                      contaminacion=_v(contaminacion)),
                                                                                                   _m("app.lab.a.puertas_laxas") if laxa else "")
                 if modelo == "ventana" else ""), _m("app.lab.a.digital_trace_2", v=_v(traza.digest[:16]))]
    for nombre, red in sorted(vistas.items()):
        cs = cambios_efectivos(traza, red)
        txt = ", ".join(f"{v}@{t}" for t, v in cs) or _m("app.lab.a.sin_cambios")
        lineas.append(_m("app.lab.b.inicial", v=_v(origen.get(nombre, nombre)), v2=_v(traza.iniciales[red]),
                         txt=_v(txt)))
        for g in glitches(traza, red, instantes):
            gl.append(g)
            lineas.append("  ⚠ " + g.texto(origen.get(nombre, nombre)))
    if not gl:
        lineas.append(_m("app.lab.sin_glitches_estos_retardos"))
    entradas = [(origen.get(r, r), r) for r in els if els[r]["type"] == "INPUT"]
    salidas = [(origen.get(n, n), r) for n, r in sorted(vistas.items())]
    return SimulacionVista(traza, alias, _lineas(lineas), tuple(gl), tuple(entradas + salidas))


MODELOS_CARRERA = (("puertas", "Retardo en las puertas (cables ideales)"),
                   ("puertas_y_cables", "Retardo en puertas y cables"))


def _asignacion(texto: str, nombres: dict, que: str) -> dict:
    """``A=0, B=1`` (nombres visibles de las entradas) → red → valor."""
    out: dict = {}
    for trozo in [x.strip() for x in texto.replace(";", ",").split(",") if x.strip()]:
        if "=" not in trozo:
            raise _err(ValidationError, "INVALID_VALUE",
                       _m("app.lab.escribe_entrada_0_entrada", que=_palabra(que), trozo=_v(trozo)))
        k, v = (x.strip() for x in trozo.split("=", 1))
        if k not in nombres:
            raise _err(ValidationError, "INVALID_VALUE",
                       _m("app.lab.no_entrada", que=_palabra(que), k=_v(k), v=_v(', '.join(sorted(nombres)))))
        out[nombres[k]] = v
    return out


def analizar_transicion(diseno, desde: str, hasta: str, modelo: str = "puertas") -> str:
    """Riesgos de una transición de entradas del circuito del editor para **cualquier**
    retardo (DL-5, ``carreras``): cuántas veces puede cambiar cada salida, si el riesgo es
    estático o dinámico y si es de función o lógico, con un orden de cambios que lo produce.
    ``desde``/``hasta``: ``A=0, B=1``; las entradas que no se escriben en ``hasta`` no cambian."""
    from academic_core.domain.digital.digital2.carreras import (
        cambios_transporte,
        carreras,
        ternario,
    )
    from academic_core.domain.digital.digital2.carreras import nombre as _nombre_riesgo
    from academic_core.domain.digital.digital2.puente import desde_plano
    els, wires = diseno.datos_planos()
    c, alias = desde_plano(els, wires)
    c.estimulos.clear()                         # la transición la dan desde/hasta
    origen = diseno.plano().origen
    entradas = {origen.get(r, r): r for r in els if els[r]["type"] == "INPUT"}
    if not entradas:
        raise _err(ValidationError, "INVALID_VALUE", _m("app.lab.circuito_no_tiene_entradas"))
    a = _asignacion(desde, entradas, "desde")
    b = {**a, **_asignacion(hasta, entradas, "hasta")}
    for r in els:                                # las constantes, fijas
        if els[r]["type"] in ("CONST0", "CONST1"):
            a[r] = b[r] = "1" if els[r]["type"] == "CONST1" else "0"
    salidas = alias or {r: r for r in c.redes if r not in a}
    inf = carreras(c, a, b, modelo, list(dict.fromkeys(salidas.values())))
    _, fin = ternario(c, a, b)
    nombre_red: dict = {}
    for s, r in salidas.items():
        nombre_red.setdefault(r, origen.get(s, s))

    def nom(x: str) -> str:                   # red, entrada o puerta (``c_<id>``, ``c_<id>.k``)
        base, _, pin = x.removeprefix("c_").partition(".")
        n = origen.get(base, base)
        return f"{n}.{pin}" if pin else n

    cab = ", ".join(f"{nom(e)}: {a[e]}→{b[e]}" for e in inf.cambian)
    lineas = [(_m("app.lab.transicion_estados_explorados", cab=_v(cab), v=_Min(dict(MODELOS_CARRERA)[modelo]),
                  estados=_v(inf.estados)))]
    for r, v in inf.veredictos.items():
        n, fin_ = nombre_red[r], "/".join(v.finales)
        if v.tipo == "ninguno":
            lineas.append(_m("app.lab.sin_riesgo_como_mucho", n=_v(n), inicial=_v(v.inicial), fin=_v(fin_),
                             max_cambios=_v(v.max_cambios), v=_m("app.lab.w.plural") if v.max_cambios != 1 else ""))
        elif v.tipo == "oscilación":
            lineas.append(_m("app.lab.puede_oscilar_cambios_no", n=_v(n), v=_v(fin_ or '—')))
        elif v.tipo == "carrera":
            lineas.append(_m("app.lab.carrera_critica_puede_acabar", n=_v(n), fin=_v(fin_)))
        else:
            pasos = " → ".join("{" + ", ".join(nom(x) for x in paso) + "}" for paso in v.testigo)
            lineas.append(_m("app.lab.riesgo_hasta_cambios_produce", n=_v(n), tipo=_nombre_riesgo(v.tipo),
                             v=_m("app.lab.a.funcion") if v.origen == 'función' else _m("app.lab.w.logico"),
                             inicial=_v(v.inicial), fin=_v(fin_), max_cambios=_v(v.max_cambios), pasos=_v(pasos)))
    try:
        tr = cambios_transporte(c, a, b, modelo)
    except ValidationError:                     # con realimentación no se calcula
        tr = None
    if tr is not None:
        lineas.append(_junto(_m("app.lab.a.retardos_transporte_no_filtran"),
                             ", ".join(f"{nombre_red[r]} ≤ {tr[r]}" for r in inf.veredictos)))
    lineas.append(_junto(_m("app.lab.maximo_exacto_modelo_elegido"),
                         ", ".join(f"{nombre_red[r]} = {fin[r]}" for r in inf.veredictos)))
    return _lineas(lineas)


def exportar_vcd(vista: SimulacionVista, unidad: str = "ns") -> str:
    """La simulación (DL-5) como VCD de IEEE 1364 para un visor de ondas: entradas y salidas
    con sus nombres del esquema."""
    from academic_core.domain.digital.digital2.vcd import a_vcd
    return a_vcd(vista.traza, vista.redes, unidad)


# -- DL-7: paso a paso con causas ----------------------------------------------------------------
NIVELES_PASO = (("resumen", "Resumen"), ("paso", "Paso a paso"), ("detallado", "Detallado"))


@dataclass
class PasoAPasoVista:
    historia: object
    nombres: dict           # id del motor (red, puerta c_*, estímulo s_*) → rótulo del esquema
    elementos: dict         # id del motor → id del elemento del esquema (para resaltar)
    redes: tuple            # (rótulo, red), para elegir
    hasta: str | None = None

    @property
    def total(self) -> int:
        return len(self.historia)


def preparar_paso_a_paso(diseno, retardo: str = "1", modelo: str = "inercial",
                         contaminacion: str = "", laxa: bool = False, hasta: str = "",
                         por_puerta: str = "") -> PasoAPasoVista:
    """Simula **una vez** el circuito del editor con el registro de causas (DL-7)."""
    from academic_core.domain.digital.digital2.pasos import historia
    c, alias, els = _circuito_ampliado(diseno, retardo, modelo, contaminacion, laxa, por_puerta)
    h = historia(c, hasta=hasta.strip() or None)
    origen = diseno.plano().origen
    elementos: dict = {}
    for r in c.redes:
        elementos[r] = origen.get(r, r)
    for g in c.puertas:
        elementos[g] = origen.get(g[2:], g[2:])
    for e in c.estimulos:
        elementos[e] = origen.get(e[2:], e[2:])
    nombres = dict(elementos)
    salidas = {}
    for o, r in alias.items():
        salidas.setdefault(r, origen.get(o, o))
    for r, o in salidas.items():
        nombres[r] = f"{nombres[r]}→{o}" if nombres[r] != o else o
    redes = tuple(sorted((nombres[r], r) for r in c.redes if els.get(r, {}).get("type") != "CONST0"
                         and els.get(r, {}).get("type") != "CONST1"))
    return PasoAPasoVista(h, nombres, elementos, redes, hasta.strip() or None)


def explicar_paso(vista: PasoAPasoVista, i: int, nivel: str = "paso") -> str:
    from academic_core.domain.digital.digital2.pasos import explicar
    return explicar(vista.historia, i, nivel, vista.nombres)


def resaltado(vista: PasoAPasoVista, i: int) -> list[str]:
    """Elementos del esquema del camino causal del paso ``i`` (de la causa raíz al paso)."""
    from academic_core.domain.digital.digital2.pasos import camino_causal
    cam = camino_causal(vista.historia, i)
    ids = [vista.elementos.get(x) for x in (*cam.conductores, *cam.redes)]
    return list(dict.fromkeys(x for x in ids if x))


def exportar_demostracion(vista: PasoAPasoVista, formato: str = "markdown", nivel: str = "paso",
                          texto=str) -> str:
    """``texto`` (DL-13): cómo se escriben los textos (la interfaz pasa ``TX.mensaje``)."""
    from academic_core.domain.digital.digital2.pasos import exportar
    return exportar(vista.historia, formato, nivel, vista.nombres, texto=texto)


def comprobar_paso_a_paso(vista: PasoAPasoVista) -> str:
    """Traza E0 ``digital.simulate`` de esa simulación, sus comprobaciones y su reproducción."""
    from academic_core.domain.digital.digital2.motor import (
        circuito_a_json,
        circuito_desde_json,
    )
    from academic_core.domain.execution import replay
    from academic_core.domain.execution.digital2 import explicar_simulacion, reproducir
    h = vista.historia
    tr = explicar_simulacion(h.circuito, vista.hasta, vista.nombres)
    copia = circuito_desde_json(circuito_a_json(h.circuito))
    rep = replay(tr, lambda t: reproducir(t, copia, vista.nombres))
    lineas = [_m("app.lab.b.traza_e0", operation=_v(tr.operation), v=_v(tr.digest()[:16]), value=_v(tr.outcome.value)),
              (_m("app.lab.a.verificacion_comprobaciones_fallidas", value=_v(tr.verification.status.value),
                  checks=_v(tr.verification.checks), failed=_v(tr.verification.failed)))]
    for e in tr.checks():
        marca = {"PASS": "✔", "FAIL": "✘"}.get(e.check.status.value, "·")
        lineas.append(f"  {marca} {e.check.what}")
    lineas.append(_m("app.lab.reproduccion_desde_entradas", status=_v(rep.status)))
    return _lineas(lineas)


# -- DL-7: «Muéstrame por qué» (trazas E0 de la lógica combinacional) ----------------------------
POR_QUE = (("tabla", "digital.truth-table"), ("canonica", "digital.canonical"),
           ("karnaugh", "digital.kmap"), ("qm", "digital.quine-mccluskey"),
           ("algebra", "digital.boolean-simplify"))


@dataclass(frozen=True)
class PorQueVista:
    traza: object            # ExecutionTrace
    texto: str
    reproduccion: str        # EQUIVALENT / RESULT_DIFFERS


def por_que(que: str, texto: str, forma: str = "sop", fila: int | None = None,
            criterio: str = "literales") -> PorQueVista:
    """Explicación de un resultado concreto desde su traza E0 (§12.2, «Muéstrame por qué»):
    ``que`` es ``tabla``, ``canonica``, ``karnaugh`` o ``qm``; con ``fila`` (tabla), solo esa
    fila. Lleva las comprobaciones de la traza y la reproducción desde sus entradas."""
    from academic_core.domain.execution import digital_logica as L
    from academic_core.domain.execution import replay
    fns = {"tabla": lambda: L.explicar_tabla(texto), "canonica": lambda: L.explicar_canonica(texto),
           "karnaugh": lambda: L.explicar_karnaugh(texto, forma, criterio),
           "qm": lambda: L.explicar_qm(texto, forma, criterio),
           "algebra": lambda: L.explicar_simplificacion(texto, forma)}
    if que not in fns:
        raise ValidationError(f"INVALID_INPUT: «{que}» ({', '.join(fns)})")
    tr = fns[que]()
    rep = replay(tr, L.reproducir).status
    lineas = []
    pasos = [e for e in tr.events if e.kind.value in ("STEP", "WARNING")]
    if fila is not None:
        pasos = [e for e in pasos if any(n == "fila" and v.is_number and int(v.number) == fila
                                         for n, v in e.values)]
        if not pasos:
            raise _err(ValidationError, "INVALID_INPUT", _m("app.lab.no_hay_explicacion_fila", fila=_v(fila)))
    for e in pasos:
        lineas.append(_junto("⚠ " if e.kind.value == "WARNING" else "", e.title))
        if e.why:
            lineas.append(_junto("    ", e.why))
    for e in tr.events:
        if e.kind.value == "RESULT":
            lineas.append(_m("app.lab.resultado_traza", r=e.title))
        elif e.kind.value == "ERROR":
            lineas.append(_junto("✘ ", e.error.message))
    for e in tr.checks():
        marca = {"PASS": "✔", "FAIL": "✘"}.get(e.check.status.value, "·")
        lineas.append(_junto(marca, " ", e.check.what, *((" (", e.check.detail, ")") if e.check.detail else ())))
    lineas.append(_m("app.lab.a.traza_e0_verificacion_reproduccion", operation=_v(tr.operation), v=_v(tr.digest()[:16]),
                     value=_v(tr.verification.status.value), rep=_v(rep)))
    return PorQueVista(tr, _lineas(lineas), rep)


# -- DL-7: «Muéstrame por qué» en la comprobación de diseños (DL-4) ------------------------------
POR_QUE_COMPROBACION = (("equivalencia", "digital.equivalence"), ("banco", "digital.testbench"),
                        ("asercion", "digital.assertion"), ("atpg", "digital.atpg"))


def _sha(texto: str) -> str:
    import hashlib
    return hashlib.sha256(texto.encode()).hexdigest()


def _plano_y_oraculo(plano, var_a_id, salidas):
    from academic_core.domain.execution.digital_verif import (
        OraculoNoAplicable,
        oraculo_plano,
    )
    f = oraculo_plano(*plano, var_a_id, salidas)

    def g(env):
        try:
            return f(env)
        except KeyError as exc:
            raise OraculoNoAplicable(_m("app.lab.falta_valor", v=_v(exc.args[0]))) from None

    def columnas(nombres):
        try:
            return f.columnas(nombres)
        except KeyError as exc:
            raise OraculoNoAplicable(_m("app.lab.falta_valor_2", v=_v(exc.args[0]))) from None
    g.columnas = columnas
    return g


def _ejecutar_comprobacion(op: str, e: dict, diseno, textos: dict):
    """Ejecuta el motor de DL-4 de ``op`` con las entradas ``e`` (las largas, por digest en
    ``textos``) y prepara los oráculos de ``digital_verif``. Exige el mismo diseño que la
    traza (digest)."""
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.execution.digital_verif import evaluar_plano, oraculo_expr

    def val(k):
        if k + ".sha256" in e:
            d = e[k + ".sha256"]
            if d not in textos:
                raise _err(ValidationError, "INVALID_TRACE", _m("app.lab.falta_texto_digest", k=_v(k), v=_v(d[:12])))
            return textos[d]
        return e.get(k, "")

    def editor():
        if diseno is None:
            raise _err(ValidationError, "INVALID_DESIGN", _m("app.lab.no_hay_circuito_editor"))
        if e.get("diseno.sha256") != _sha(diseno.to_json()):
            raise _err(ValidationError, "INVALID_TRACE", _m("app.lab.diseno_no_traza"))
        return diseno

    metodo = e.get("metodo", "auto")
    if op == "digital.equivalence":
        origen = e.get("origen", "texto")
        if origen == "texto":
            r = comprobar(val("a"), val("b"), metodo)
            ea, _, da = _lado(val("a"))
            eb, _, db = _lado(val("b"))
            return r, oraculo_expr(ea.values()), oraculo_expr(eb.values()), set(da) | set(db)
        if origen == "circuito":
            d = editor()
            r = comprobar_circuito(d, val("b"), metodo)
            plano = d.datos_planos()
            variables, salidas = _entradas_y_salidas(*plano)   # sin expresiones: vale si es hondo
            b, _, db = _lado(val("b"))
            (nombre_b, eb), = b.items()
            salida = nombre_b if nombre_b in salidas else salidas[0]
            fa = _plano_y_oraculo(plano, {v: i for i, v in variables}, [salida])
            return r, fa, oraculo_expr([eb]), set(db)
        if origen == "diseno":
            d = editor()
            json_b = val("diseno_b")
            r = comprobar_circuitos(d.to_json(), json_b, metodo)
            pa, pb = d.datos_planos(), DigitalDesign.from_json(json_b).datos_planos()
            from academic_core.domain.digital.circuit_expr import design_to_exprs
            fa_, fb_ = design_to_exprs(*pa), design_to_exprs(*pb)
            comun = {i: i for i, _ in fa_.variables}    # el veredicto nombra las entradas por id
            pares = ([(x, x) for x in fa_.salidas] if set(fa_.salidas) == set(fb_.salidas)
                     else list(zip(fa_.salidas, fb_.salidas)))
            return (r, _plano_y_oraculo(pa, comun, [x for x, _ in pares]),
                    _plano_y_oraculo(pb, comun, [y for _, y in pares]), set())
        raise _err(ValidationError, "INVALID_INPUT", _m("app.lab.origen", origen=_v(origen)))
    if op == "digital.testbench":
        d = editor()
        inf = banco_de_pruebas(d, val("vectores"), val("referencia"), int(e.get("semilla", 1)),
                               int(e.get("cantidad", 32)))
        plano = d.datos_planos()
        return inf, lambda env: evaluar_plano(*plano, env)
    if op == "digital.assertion":
        return asercion(val("asercion"), val("definiciones"), metodo)
    if op == "digital.atpg":
        from academic_core.domain.digital.testability import atpg
        d = editor()
        plano = d.datos_planos()
        return atpg(*plano, metodo), plano[0], plano[1], d.funcion().salidas
    raise _err(ValidationError, "INVALID_INPUT", _m("app.lab.operacion", op=_v(op)))


def _texto_por_que(tr, rep: str) -> str:
    lineas = []
    for e in tr.events:
        if e.kind.value in ("STEP", "WARNING"):
            lineas.append(_junto("⚠ " if e.kind.value == "WARNING" else "", e.title))
            if e.why:
                lineas.append(_junto("    ", e.why))
        elif e.kind.value == "RESULT":
            lineas.append(_m("app.lab.resultado_traza", r=e.title))
        elif e.kind.value == "ERROR":
            lineas.append(_junto("✘ ", e.error.message))
    for e in tr.checks():
        marca = {"PASS": "✔", "FAIL": "✘"}.get(e.check.status.value, "·")
        lineas.append(_junto(marca, " ", e.check.what, *((" (", e.check.detail, ")") if e.check.detail else ())))
    lineas.append(_m("app.lab.a.traza_e0_verificacion_reproduccion", operation=_v(tr.operation), v=_v(tr.digest()[:16]),
                     value=_v(tr.verification.status.value), rep=_v(rep)))
    return _lineas(lineas)


def por_que_comprobacion(que: str, diseno=None, *, origen: str = "texto", a: str = "",
                         b: str = "", diseno_b: str | None = None, metodo: str = "auto",
                         vectores: str = "exhaustivo", referencia: str = "", semilla: int = 1,
                         cantidad: int = 32, texto_asercion: str = "",
                         definiciones: str = "") -> PorQueVista:
    """«Muéstrame por qué» de las pestañas de DL-4: ``que`` es ``equivalencia``, ``banco``,
    ``asercion`` o ``atpg``. La traza E0 anota lo que dijo el motor y lo contrasta con oráculos
    propios (evaluador de puertas, enumeración de filas); se reproduce desde sus entradas."""
    from academic_core.domain.execution import digital_verif as V
    from academic_core.domain.execution import replay
    ops = dict(POR_QUE_COMPROBACION)
    if que not in ops:
        raise ValidationError(f"INVALID_INPUT: «{que}» ({', '.join(ops)})")
    op = ops[que]
    textos: dict[str, str] = {}
    entradas: list[tuple[str, str]] = []

    def pon(k, v):
        v = str(v)
        if len(v) > 200:
            textos[_sha(v)] = v
            entradas.append((k + ".sha256", _sha(v)))
        else:
            entradas.append((k, v))

    usa_diseno = (que in ("banco", "atpg")) or (que == "equivalencia" and origen != "texto")
    if que == "equivalencia":
        pon("origen", origen)
        pon("metodo", metodo)
        if origen == "texto":
            pon("a", a)
        if origen in ("texto", "circuito"):
            pon("b", b)
        if origen == "diseno":
            if not diseno_b:
                raise _err(ValidationError, "INVALID_DESIGN", _m("app.lab.carga_antes_diseno_comparar"))
            pon("diseno_b", diseno_b)
    elif que == "banco":
        for k, v in (("vectores", vectores), ("referencia", referencia), ("semilla", semilla),
                     ("cantidad", cantidad)):
            pon(k, v)
    elif que == "asercion":
        pon("metodo", metodo)
        pon("asercion", texto_asercion)
        pon("definiciones", definiciones)
    else:
        pon("metodo", metodo)
    if usa_diseno:
        if diseno is None:
            raise _err(ValidationError, "INVALID_DESIGN", _m("app.lab.no_hay_circuito_editor_2"))
        entradas.append(("diseno.sha256", _sha(diseno.to_json())))
    explicar = {"equivalencia": V.explicar_equivalencia, "banco": V.explicar_banco,
                "asercion": V.explicar_asercion, "atpg": V.explicar_atpg}[que]

    def por_entradas(o, ent):
        return _ejecutar_comprobacion(o, dict(ent), diseno, textos)

    tr = explicar(tuple(entradas), lambda: por_entradas(op, entradas))
    rep = replay(tr, lambda t: V.reproducir(t, por_entradas)).status
    return PorQueVista(tr, _texto_por_que(tr, rep), rep)


def contraejemplo_en_esquema(r, diseno, origen: str, texto_b: str = ""):
    """DL-7 (§11.2 resaltado en el esquema): ``(entradas por id, ids a resaltar)`` para cargar el
    contraejemplo de una equivalencia que **difiere** en el circuito del editor; ``None`` si no
    difiere o si la comparación no usa el circuito. Con dos diseños se resaltan las redes comunes
    (mismo id) que valen distinto y las salidas que difieren; con circuito ↔ función, la salida
    comparada."""
    if r is None or r.equivalentes is not False or origen not in ("circuito", "diseno"):
        return None
    f = diseno.funcion()
    if origen == "circuito":
        entradas = {i: r.contraejemplo[v] for i, v in f.variables}
        nombre_b = next(iter(_lado(texto_b)[0])) if texto_b.strip() else ""
        salida = nombre_b if nombre_b in f.salidas else f.salidas[0]
        return entradas, [salida]
    entradas = dict(r.contraejemplo)
    distintas = [g for g in r.redes_a if g in r.redes_b and r.redes_a[g] != r.redes_b[g]]
    ids = list(dict.fromkeys(distintas + list(r.salidas_que_difieren)))
    return entradas, ids
