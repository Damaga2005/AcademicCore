# SPDX-License-Identifier: MIT
"""Reescritura con traza (DL-1, §4.4–§4.6) y modo asistido (§4.5).

Un :class:`PasoAlgebra` registra la ley, la expresión completa antes y después,
el subtérmino afectado, la sustitución de metavariables, el coste y la
comprobación. **Todo paso se verifica al construirse** (equivalencia global de
las expresiones completas y local del subtérmino, por tabla de verdad); si no
es equivalente se lanza ``StepVerificationError`` y el paso no existe.

La traza se exporta en el formato del contrato de MATH_LAB §5.9
(``mathlab.trace.Trace``) con :func:`a_traza`, y como ``Resultado`` del contrato
con :func:`resultado_contrato`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from academic_core.domain.digital.boolean.canonical import StepVerificationError
from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Const,
    Notacion,
    Var,
    to_text,
    variables,
    walk,
)
from academic_core.domain.digital.boolean.laws import (
    LEYES,
    POR_ID,
    Coincidencia,
    Ley,
    coincidencias,
)
from academic_core.domain.digital.boolean.parse import BoolParseError, parse_expr
from academic_core.domain.digital.boolean.truth import (
    MAX_VARIABLES,
    _check_vars,
    _mask,
    column_mask,
    truth_table,
)
from academic_core.domain.digital.mensajes import NombreEnMinusculas as _Min
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.rewrite.mas_variables_comprobacion_exhaustiva": "más de {max_variables} variables: la comprobación "
                                                             "exhaustiva no es posible (BDD/SAT llegan en DL-4)",
    "dd.bool.rewrite.paso_no_equivalente_contraejemplo": "el paso «{nombre}» no es equivalente ({v} → {v2}; "
                                                         "contraejemplo {cx})",
    "dd.bool.rewrite.subtermino_afectado": "         subtérmino afectado: {sub}",
    "dd.bool.rewrite.no_puede_leer_paso": "no se puede leer el paso: {mensaje}",
    "dd.bool.rewrite.ley_desconocida": "ley desconocida {ley_id}",
    "dd.bool.rewrite.paso_no_valido_expresion": "el paso no es válido: con {v} la expresión de antes vale {va} y la de "
                                                "después {vb}",
    "dd.bool.rewrite.paso_valido_equivalente_combinaciones": "paso válido: equivalente ✔ ({filas}/{filas2} "
                                                             "combinaciones)",
    "dd.bool.rewrite.paso_valido": "paso válido: es {v} ({enunciado})",
    "dd.bool.rewrite.paso_valido_aplicada_reves": "paso válido: es {v} aplicada al revés ({reemplazo_txt} = "
                                                  "{patron_txt})",
    "dd.bool.rewrite.resultado_equivalente_combinaciones_pero": "el resultado es equivalente ✔ ({filas}/{filas2} "
                                                                "combinaciones), pero no es una sola aplicación de {v} "
                                                                "({enunciado})",
    "dd.bool.rewrite.comprobacion_tabla_verdad": "Comprobación por tabla de verdad",
    "dd.bool.rewrite.no_hay_ley_aplicable": "no hay ley aplicable",
    "dd.bool.rewrite.tabla_verdad": "tabla de verdad {filas}/{filas2}",
    "dd.bool.rewrite.difiere": "difiere en {cx}",
    "dd.bool.rewrite.variable_no_aparece_expresion": "la variable {var} no aparece en la expresión",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.rewrite.a.literales_puertas": "{literales} literales, {puertas} puertas",
    "dd.bool.rewrite.a.equivalente_combinaciones": "equivalente ✔ ({filas}/{filas2} combinaciones)",
    "dd.bool.rewrite.a.paso": "Paso {i} de {n}",
    "dd.bool.rewrite.a.literales_puertas_2": "Literales: {literales} → {literales2} · Puertas: {puertas} → {puertas2}",
    "dd.bool.rewrite.a.sin_pasos_expresion_ya": "Sin pasos: la expresión ya está reducida",
    "dd.bool.rewrite.a.tabla_verdad": "tabla de verdad",
    "dd.bool.rewrite.a.expansion_shannon": "Expansión de Shannon",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.rewrite.b.texto": "{v} = {v2} por {v3}",
    "dd.bool.rewrite.b.texto_2": " con {sustitucion}",
    "dd.bool.rewrite.b.ley": "[Ley: {nombre}  {enunciado}]",
    "dd.bool.rewrite.b.antes": "Antes:   {nombre} = {antes}",
    "dd.bool.rewrite.b.antes_2": "Antes:   {nombre} = ",
    "dd.bool.rewrite.b.despues": "Después: {nombre} = {despues}",
    "dd.bool.rewrite.b.texto_3": "{sub} = {v} por {v2}",
    "dd.bool.rewrite.b.justificacion": "Justificación: {just}",
    "dd.bool.rewrite.b.comprobacion": "Comprobación: {comprobacion}",
    "dd.bool.rewrite.b.texto_4": " con {sustitucion_texto}",
}
registrar(TEXTOS)

#: Leyes que el modo asistido no ofrece por defecto (síntesis universal, DL-2).
NO_OFRECIDAS = frozenset({"nand_not", "nor_not"})


@dataclass(frozen=True)
class Coste:
    """``literales``: apariciones de variables. ``puertas``: subexpresiones distintas
    con operador (cada AND/OR/XOR… de 2+ entradas y cada NOT, contadas una vez)."""

    literales: int
    puertas: int

    def texto(self) -> str:
        return _m("dd.bool.rewrite.a.literales_puertas", literales=_v(self.literales), puertas=_v(self.puertas))


@lru_cache(maxsize=4096)
def coste(e: BoolExpr) -> Coste:
    lits = 0
    gates: set[BoolExpr] = set()
    for n in walk(e):
        t = type(n)
        if t is Var:
            lits += 1
        elif t is not Const:
            gates.add(n)
    return Coste(lits, len(gates))


@lru_cache(maxsize=512)
def _cols_for(names: tuple[str, ...]) -> tuple[dict[str, int], int, int]:
    n = len(names)
    size = 1 << n
    full = (1 << size) - 1
    return {v: column_mask(n, k) for k, v in enumerate(names)}, size, full


def comparar(a: BoolExpr, b: BoolExpr, names: Sequence[str] | None = None
             ) -> tuple[bool, int, dict[str, int] | None]:
    """(equivalentes, filas comprobadas, contraejemplo o ``None``)."""
    if names is not None:
        names = _check_vars(names)
    else:
        va, vb = variables(a), variables(b)
        names = va if va == vb else tuple(sorted(set(va) | set(vb)))
    if len(names) > MAX_VARIABLES:
        raise _err(ValidationError, "INVALID_EXPR",
                   _m("dd.bool.rewrite.mas_variables_comprobacion_exhaustiva", max_variables=_v(MAX_VARIABLES)))
    if a._key == b._key:
        return True, 1 << len(names), None
    cols, size, full = _cols_for(names)
    ma = _mask(a, cols, full, {})
    mb = _mask(b, cols, full, {})
    diff = ma ^ mb
    if not diff:
        return True, size, None
    row = (diff & -diff).bit_length() - 1
    n = len(names)
    return False, size, {v: (row >> (n - 1 - k)) & 1 for k, v in enumerate(names)}


def _relleno(texto, ancho: int):
    """``texto.ljust(ancho)`` sin perder la plantilla (DL-13): el relleno va aparte."""
    return _junto(texto, " " * max(0, ancho - len(texto)))


@dataclass(frozen=True)
class PasoAlgebra:
    ley: Ley
    antes: BoolExpr
    despues: BoolExpr
    sub_antes: BoolExpr
    sub_despues: BoolExpr
    sustitucion: str
    filas: int
    coste_antes: Coste
    coste_despues: Coste
    sentido: str = "→"   # "←" cuando la ley se usa de derecha a izquierda
    nota: str = ""

    @property
    def enunciado(self) -> str:
        if self.sentido == "←":
            return f"{self.ley.reemplazo_txt} = {self.ley.patron_txt}"
        return self.ley.enunciado

    @property
    def justificacion(self) -> str:
        base = _m("dd.bool.rewrite.b.texto", v=_v(to_text(self.sub_antes)), v2=_v(to_text(self.sub_despues)),
                  v3=_Min(self.ley.nombre))
        if self.sustitucion:
            base = _junto(base, _m("dd.bool.rewrite.b.texto_2", sustitucion=_v(self.sustitucion)))
        return _junto(base, " (", self.nota, ")") if self.nota else base

    @property
    def comprobacion(self) -> str:
        return _m("dd.bool.rewrite.a.equivalente_combinaciones", filas=_v(self.filas), filas2=_v(self.filas))


def paso(ley: Ley, antes: BoolExpr, despues: BoolExpr, sub_antes: BoolExpr,
         sub_despues: BoolExpr, sustitucion: str = "", *, sentido: str = "→",
         nota: str = "") -> PasoAlgebra:
    """Construye un paso **comprobado** (global y local) o lanza ``StepVerificationError``."""
    ok, filas, cx = comparar(antes, despues)
    ok_local, _, _ = comparar(sub_antes, sub_despues)
    if not (ok and ok_local):
        raise _err(StepVerificationError, "INTERNAL",
                   _m("dd.bool.rewrite.paso_no_equivalente_contraejemplo", nombre=_v(ley.nombre), v=_v(to_text(antes)),
                      v2=_v(to_text(despues)), cx=_v(cx)))
    return PasoAlgebra(ley, antes, despues, sub_antes, sub_despues, sustitucion, filas,
                       coste(antes), coste(despues), sentido, nota)


def paso_de(c: Coincidencia, antes: BoolExpr) -> PasoAlgebra:
    return paso(c.ley, antes, c.resultado, c.antes, c.despues, c.sustitucion_texto)


def formatear_paso(p: PasoAlgebra, i: int, n: int, *, nombre: str = "F",
                   notacion: Notacion | None = None) -> str:
    """Bloque de texto con el formato de §4.6 (con los símbolos del usuario si se dan)."""
    def T(e: BoolExpr) -> str:
        return to_text(e, notacion=notacion)
    antes, despues, sub = T(p.antes), T(p.despues), T(p.sub_antes)
    lines = [_junto(_relleno(_m("dd.bool.rewrite.a.paso", i=_v(i), n=_v(n)), 36),
                    _m("dd.bool.rewrite.b.ley", nombre=_v(p.ley.nombre), enunciado=_v(p.enunciado))),
             _m("dd.bool.rewrite.b.antes", nombre=_v(nombre), antes=_v(antes))]
    pos = _buscar_termino(antes, sub)
    if pos >= 0 and sub != antes:
        pad = " " * (len(_m("dd.bool.rewrite.b.antes_2", nombre=_v(nombre))) + pos)
        lines.append(pad + "└" + "─" * max(0, len(sub) - 2) + "┘")
    lines.append(_junto(_m("dd.bool.rewrite.subtermino_afectado", sub=_v(sub)),
                        f"  ({p.sustitucion})" if p.sustitucion else ""))
    lines.append(_m("dd.bool.rewrite.b.despues", nombre=_v(nombre), despues=_v(despues)))
    just = _m("dd.bool.rewrite.b.texto_3", sub=_v(sub), v=_v(T(p.sub_despues)), v2=_Min(p.ley.nombre))
    if p.sustitucion:
        just = _junto(just, _m("dd.bool.rewrite.b.texto_2", sustitucion=_v(p.sustitucion)))
    lines.append(_junto(_m("dd.bool.rewrite.b.justificacion", just=_v(just)), *((" (", p.nota, ")") if p.nota else ())))
    lines.append(_m("dd.bool.rewrite.b.comprobacion", comprobacion=_v(p.comprobacion)))
    lines.append(_m("dd.bool.rewrite.a.literales_puertas_2", literales=_v(p.coste_antes.literales),
                    literales2=_v(p.coste_despues.literales), puertas=_v(p.coste_antes.puertas),
                    puertas2=_v(p.coste_despues.puertas)))
    return _lineas(lines)


def _buscar_termino(texto: str, sub: str) -> int:
    """Posición de ``sub`` en ``texto`` como término completo (no dentro de ``ABC'``)."""
    start = 0
    while (pos := texto.find(sub, start)) >= 0:
        before = texto[pos - 1] if pos else " "
        after = texto[pos + len(sub)] if pos + len(sub) < len(texto) else " "
        if before in " (" and after in " )":
            return pos
        start = pos + 1
    return -1


# -- modo asistido (§4.5) ------------------------------------------------------------------

def leyes_aplicables(e: BoolExpr, ruta: tuple[int, ...] | None = None, *,
                     incluir_universales: bool = False, limite: int = 200) -> list[Coincidencia]:
    """Qué leyes se pueden aplicar (en el subtérmino ``ruta`` o en cualquier sitio)."""
    out: list[Coincidencia] = []
    for ley in LEYES:
        if ley.id in NO_OFRECIDAS and not incluir_universales:
            continue
        out.extend(coincidencias(e, ley, ruta_fija=ruta, limite=limite))
        if len(out) >= limite:
            break
    return out[:limite]


@dataclass(frozen=True)
class Veredicto:
    valido: bool
    mensaje: str
    contraejemplo: dict[str, int] | None = None
    es_la_ley: bool | None = None       # ¿el paso es una aplicación de la ley indicada?
    paso: PasoAlgebra | None = None


def _txt_valores(cx: dict[str, int]) -> str:
    return ", ".join(f"{k}={v}" for k, v in cx.items())


def comprobar_paso(antes: BoolExpr | str, despues: BoolExpr | str,
                   ley_id: str | None = None) -> Veredicto:
    """Corrige un paso propuesto por el alumno (§4.5).

    - Si no es equivalente: contraejemplo concreto («con A=1, B=0 la expresión de
      antes vale 1 y la de después 0»).
    - Si es equivalente y se indicó una ley: dice si el paso es **una** aplicación
      de esa ley (en cualquier subtérmino) o solo una transformación equivalente.
    """
    try:
        a = parse_expr(antes) if isinstance(antes, str) else antes
        b = parse_expr(despues) if isinstance(despues, str) else despues
    except BoolParseError as exc:
        return Veredicto(False, _m("dd.bool.rewrite.no_puede_leer_paso", mensaje=_v(exc.mensaje)))
    if ley_id is not None and ley_id not in POR_ID:
        raise _err(ValidationError, "INVALID_LAW", _m("dd.bool.rewrite.ley_desconocida", ley_id=_campo(ley_id, repr)))
    ok, filas, cx = comparar(a, b)
    if not ok:
        names = tuple(cx)
        va = truth_table(a, names).value(_fila(cx, names))
        vb = truth_table(b, names).value(_fila(cx, names))
        return Veredicto(False,
                         _m("dd.bool.rewrite.paso_no_valido_expresion", v=_v(_txt_valores(cx)), va=_v(va), vb=_v(vb)),
                         cx, False)
    if ley_id is None:
        return Veredicto(True,
                         _m("dd.bool.rewrite.paso_valido_equivalente_combinaciones", filas=_v(filas), filas2=_v(filas)))
    ley = POR_ID[ley_id]
    for c in coincidencias(a, ley, limite=2000):
        if c.resultado == b:
            return Veredicto(True, _junto(_m("dd.bool.rewrite.paso_valido", v=_Min(ley.nombre),
                                             enunciado=_v(ley.enunciado)),
                                          _m("dd.bool.rewrite.b.texto_4",
                                             sustitucion_texto=_v(c.sustitucion_texto)) if c.sustitucion_texto else ""),
                             None, True, paso_de(c, a))
    for c in coincidencias(b, ley, limite=2000):   # la ley usada de derecha a izquierda
        if c.resultado == a:
            return Veredicto(True, _m("dd.bool.rewrite.paso_valido_aplicada_reves", v=_Min(ley.nombre),
                                      reemplazo_txt=_v(ley.reemplazo_txt), patron_txt=_v(ley.patron_txt)), None, True,
                             paso(ley, a, b, c.despues, c.antes, c.sustitucion_texto, sentido="←"))
    return Veredicto(True, _m("dd.bool.rewrite.resultado_equivalente_combinaciones_pero", filas=_v(filas),
                              filas2=_v(filas), v=_Min(ley.nombre), enunciado=_v(ley.enunciado)),
                     None, False)


def _fila(cx: dict[str, int], names: tuple[str, ...]) -> int:
    r = 0
    for v in names:
        r = (r << 1) | cx[v]
    return r


# -- exportación al contrato de MATH_LAB §5.9 -----------------------------------------------

OPERACION = "digital.boolean-simplify"


def a_traza(pasos: Sequence[PasoAlgebra], nivel: str = "paso"):
    from academic_core.domain.circuits.mathlab.trace import REGLA, VERIFICACION, Trace

    tr = Trace(nivel)
    for p in pasos:
        tr.add(REGLA, f"digital.{p.ley.id}", f"{p.ley.nombre}: {p.enunciado}",
               before=to_text(p.antes), after=to_text(p.despues), piece=to_text(p.sub_antes),
               conditions=(p.sustitucion,) if p.sustitucion else (),
               why=p.justificacion)
    if pasos:
        tr.add(VERIFICACION, "digital.equivalencia", _m("dd.bool.rewrite.comprobacion_tabla_verdad"),
               before=to_text(pasos[0].antes), after=to_text(pasos[-1].despues),
               why=pasos[-1].comprobacion)
    return tr


def resultado_contrato(original: BoolExpr, final: BoolExpr, pasos: Sequence[PasoAlgebra],
                       avisos: Sequence[str] = ()):
    """``Resultado`` del contrato de MATH_LAB con sello ✔ solo si original ≡ final."""
    from academic_core.domain.circuits.mathlab import verify as V
    from academic_core.domain.circuits.mathlab.contract import Resultado

    ok, filas, cx = comparar(original, final)
    tr = a_traza(pasos)
    if not len(tr):
        from academic_core.domain.circuits.mathlab.trace import VERIFICACION
        tr.add(VERIFICACION, "digital.equivalencia", _m("dd.bool.rewrite.a.sin_pasos_expresion_ya"),
               before=to_text(original), after=to_text(final), why=_m("dd.bool.rewrite.no_hay_ley_aplicable"))
    sello = V.Seal(V.VERIFIED, _m("dd.bool.rewrite.tabla_verdad", filas=_v(filas), filas2=_v(filas))) if ok else \
        V.Seal(V.DISCREPANT, _m("dd.bool.rewrite.a.tabla_verdad"), _m("dd.bool.rewrite.difiere", cx=_v(cx)))
    return Resultado(OPERACION, exacto=to_text(final), traza=tr, sello=sello,
                     avisos=tuple(avisos))



# -- expansión de Shannon (§4.3) -------------------------------------------------------------

SHANNON = Ley("shannon", _m("dd.bool.rewrite.a.expansion_shannon"), "shannon", "F", "A·F(A=1) + A'·F(A=0)", "expande")


def cofactor(e: BoolExpr, var: str, valor: int) -> BoolExpr:
    """``e`` con la variable ``var`` sustituida por la constante ``valor`` (sin simplificar)."""
    t = type(e)
    if t is Var:
        return Const(valor) if e.name == var else e
    if t is Const:
        return e
    from academic_core.domain.digital.boolean.expr import Not
    if t is Not:
        return Not(cofactor(e.arg, var, valor))
    return t(*(cofactor(a, var, valor) for a in e.args))


def expansion_shannon(e: BoolExpr, var: str) -> PasoAlgebra:
    """``F = A·F(A=1) + A'·F(A=0)`` sobre la variable ``var``, como paso verificado."""
    from academic_core.domain.digital.boolean.expr import And, Not, Or
    if var not in variables(e):
        raise _err(ValidationError, "INVALID_EXPR", _m("dd.bool.rewrite.variable_no_aparece_expresion", var=_v(var)))
    x = Var(var)
    nuevo = Or(And(x, cofactor(e, var, 1)), And(Not(x), cofactor(e, var, 0)))
    return paso(SHANNON, e, nuevo, e, nuevo, f"A := {var}, F := {to_text(e)}")
