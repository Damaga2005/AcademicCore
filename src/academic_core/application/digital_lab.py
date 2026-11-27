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
    """Reduce la expresión escrita por el alumno, con pasos verificados."""
    expr, nota = parse_con_notacion(texto)
    r = simplificar(expr, objetivo)
    res = r.resultado_contrato()
    names = variables(expr)
    mts = sigma_texto(truth_table(expr, names).minterms()) if names else ""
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
            ("nand", "Solo NAND"), ("nor", "Solo NOR"))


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
    fs = [(s.nombre or f"F{i}", s.unos, s.indiferentes) for i, s in enumerate(specs, 1)]
    return qm_multisalida(len(nombres), fs, nombres=nombres).explicacion()
