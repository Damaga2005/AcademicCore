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
    parse_con_notacion,
    sigma_texto,
    to_text,
    truth_table,
    variables,
)
from academic_core.domain.digital.boolean.laws import LEYES
from academic_core.domain.digital.boolean.rewrite import (
    NO_OFRECIDAS,
    PasoAlgebra,
    comprobar_paso,
    formatear_paso,
)
from academic_core.domain.digital.boolean.simplify import simplificar
from academic_core.errors import AcademicCoreError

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
        out.append(PasoVista(i, p.ley.nombre, f"{i}. {p.ley.nombre}: {T(p.despues)}",
                             formatear_paso(p, i, n, notacion=notacion), T(p.antes),
                             T(p.despues), T(p.sub_antes)))
    return tuple(out)


def reducir(texto: str, objetivo: str = "sop") -> ReduccionVista:
    """Reduce la expresión escrita por el alumno, con pasos verificados.

    También admite una función con indiferentes (``F(A,B,C) = Σm(…) + d(…)``): entonces
    se parte de la canónica con los indiferentes elegidos donde reducen (§4.8)."""
    from academic_core.domain.digital.boolean import parse_function
    from academic_core.domain.digital.boolean.simplify import simplificar_funcion
    spec = None
    if any(t in texto for t in ("Σ", "∑", "Π", "∏", "d(", "=")) and "<=>" not in texto:
        spec = parse_function(texto)
    if spec is not None and (spec.indiferentes or spec.forma != "expresion"):
        nota = Notacion()
        r = simplificar_funcion(spec.variables, spec.unos, spec.indiferentes, objetivo)
        names = spec.variables
        mts = sigma_texto(spec.unos, spec.indiferentes)
    else:
        expr, nota = parse_con_notacion(spec.expr and texto.split("=", 1)[1] if spec else texto)
        r = simplificar(expr, objetivo)
        names = spec.variables if spec else variables(expr)
        mts = sigma_texto(truth_table(expr, names).minterms()) if names else ""
    res = r.resultado_contrato()
    return ReduccionVista(texto, to_text(r.final, notacion=nota), res.sello.as_text(),
                          _pasos(r.pasos, nota), tuple(r.avisos), mts, r.parcial)


def leyes_para_elegir() -> tuple[tuple[str, str], ...]:
    """(id, «Nombre: enunciado») de las leyes que el modo asistido ofrece."""
    return tuple((ley.id, f"{ley.nombre}: {ley.enunciado}") for ley in LEYES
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
            raise ValidationError(f"INVALID_GROUPS: el grupo {k} debe ser una lista de números "
                                  "de celda separados por comas") from None
    if not grupos:
        raise ValidationError("INVALID_GROUPS: escribe al menos un grupo, p. ej. 0,1,4,5; 3,7")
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
        raise ValidationError("INVALID_FUNCTION: escribe una función por línea")
    nombres = specs[0].variables
    if any(s.variables != nombres for s in specs):
        raise ValidationError("INVALID_FUNCTION: todas las funciones deben usar las mismas "
                              "variables, en el mismo orden")
    from academic_core.domain.digital.boolean.multinivel import extraer_comunes
    fs = [(s.nombre or f"F{i}", s.unos, s.indiferentes) for i, s in enumerate(specs, 1)]
    res = qm_multisalida(len(nombres), fs, nombres=nombres)
    try:
        ml = extraer_comunes([(n, e) for n, e in res.exprs]).explicacion()
    except AcademicCoreError as exc:   # p. ej. una salida constante 1: sin factorizar
        ml = "Sin factorización multinivel: " + exc.message.split(": ", 1)[-1]
    return (res.explicacion() + _mapas_paralelos(nombres, fs, res)
            + "\n\nMultinivel (subexpresiones comunes):\n" + ml)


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
    out = ["", "Mapas en paralelo (la misma letra es el mismo término; en mayúscula, compartido):"]
    for (nombre, unos, indif), (_, ts) in zip(fs, res.usados):
        m = mapa(nombres, unos, indif)
        out += ["", f"{nombre}:", m.texto(list(ts), "".join(letra[p] for p in ts))]
    return "\n".join(out)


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
        return "\n".join([f"F = {r.texto()}   ({r.coste.texto()})", *r.registro, r.sello])
    raise ValidationError(f"INVALID_MAPPING: realización desconocida {tipo!r}")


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
        raise ValidationError("INVALID_FUNCTION: un valor 0, 1 o X por fila")
    unos = [i for i, v in enumerate(valores) if v == "1"]
    dc = [i for i, v in enumerate(valores) if v == "X"]
    return f"{nombre}({','.join(nombres)}) = {sigma_texto(unos, dc)}"

