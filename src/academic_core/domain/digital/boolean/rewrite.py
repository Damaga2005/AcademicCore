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
from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, truth_table
from academic_core.errors import ValidationError

#: Leyes que el modo asistido no ofrece por defecto (síntesis universal, DL-2).
NO_OFRECIDAS = frozenset({"nand_not", "nor_not"})


@dataclass(frozen=True)
class Coste:
    """``literales``: apariciones de variables. ``puertas``: subexpresiones distintas
    con operador (cada AND/OR/XOR… de 2+ entradas y cada NOT, contadas una vez)."""

    literales: int
    puertas: int

    def texto(self) -> str:
        return f"{self.literales} literales, {self.puertas} puertas"


def coste(e: BoolExpr) -> Coste:
    lits = sum(1 for n in walk(e) if isinstance(n, Var))
    gates = {n for n in walk(e) if not isinstance(n, (Var, Const))}
    return Coste(lits, len(gates))


def comparar(a: BoolExpr, b: BoolExpr, names: Sequence[str] | None = None
             ) -> tuple[bool, int, dict[str, int] | None]:
    """(equivalentes, filas comprobadas, contraejemplo o ``None``)."""
    names = tuple(names) if names is not None else tuple(
        sorted(set(variables(a)) | set(variables(b))))
    if len(names) > MAX_VARIABLES:
        raise ValidationError(f"INVALID_EXPR: más de {MAX_VARIABLES} variables: la comprobación "
                              "exhaustiva no es posible (BDD/SAT llegan en DL-4)")
    ta, tb = truth_table(a, names), truth_table(b, names)
    diff = ta.ones[0] ^ tb.ones[0]
    if not diff:
        return True, ta.size, None
    row = (diff & -diff).bit_length() - 1
    return False, ta.size, dict(zip(names, ta.bits(row)))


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
        base = f"{to_text(self.sub_antes)} = {to_text(self.sub_despues)} por {self.ley.nombre.lower()}"
        if self.sustitucion:
            base += f" con {self.sustitucion}"
        return base + (f" ({self.nota})" if self.nota else "")

    @property
    def comprobacion(self) -> str:
        return f"equivalente ✔ ({self.filas}/{self.filas} combinaciones)"


def paso(ley: Ley, antes: BoolExpr, despues: BoolExpr, sub_antes: BoolExpr,
         sub_despues: BoolExpr, sustitucion: str = "", *, sentido: str = "→",
         nota: str = "") -> PasoAlgebra:
    """Construye un paso **comprobado** (global y local) o lanza ``StepVerificationError``."""
    ok, filas, cx = comparar(antes, despues)
    ok_local, _, _ = comparar(sub_antes, sub_despues)
    if not (ok and ok_local):
        raise StepVerificationError(
            f"INTERNAL: el paso «{ley.nombre}» no es equivalente "
            f"({to_text(antes)} → {to_text(despues)}; contraejemplo {cx})")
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
    lines = [f"Paso {i} de {n}".ljust(36) + f"[Ley: {p.ley.nombre}  {p.enunciado}]",
             f"Antes:   {nombre} = {antes}"]
    pos = _buscar_termino(antes, sub)
    if pos >= 0 and sub != antes:
        pad = " " * (len(f"Antes:   {nombre} = ") + pos)
        lines.append(pad + "└" + "─" * max(0, len(sub) - 2) + "┘")
    lines.append(f"         subtérmino afectado: {sub}"
                 + (f"  ({p.sustitucion})" if p.sustitucion else ""))
    lines.append(f"Después: {nombre} = {despues}")
    just = f"{sub} = {T(p.sub_despues)} por {p.ley.nombre.lower()}"
    if p.sustitucion:
        just += f" con {p.sustitucion}"
    lines.append(f"Justificación: {just}" + (f" ({p.nota})" if p.nota else ""))
    lines.append(f"Comprobación: {p.comprobacion}")
    lines.append(f"Literales: {p.coste_antes.literales} → {p.coste_despues.literales} · "
                 f"Puertas: {p.coste_antes.puertas} → {p.coste_despues.puertas}")
    return "\n".join(lines)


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
        return Veredicto(False, f"no se puede leer el paso: {exc.mensaje}")
    if ley_id is not None and ley_id not in POR_ID:
        raise ValidationError(f"INVALID_LAW: ley desconocida {ley_id!r}")
    ok, filas, cx = comparar(a, b)
    if not ok:
        names = tuple(cx)
        va = truth_table(a, names).value(_fila(cx, names))
        vb = truth_table(b, names).value(_fila(cx, names))
        return Veredicto(False, f"el paso no es válido: con {_txt_valores(cx)} la expresión de "
                         f"antes vale {va} y la de después {vb}", cx, False)
    if ley_id is None:
        return Veredicto(True, f"paso válido: equivalente ✔ ({filas}/{filas} combinaciones)")
    ley = POR_ID[ley_id]
    for c in coincidencias(a, ley, limite=2000):
        if c.resultado == b:
            return Veredicto(True, f"paso válido: es {ley.nombre.lower()} ({ley.enunciado})"
                             + (f" con {c.sustitucion_texto}" if c.sustitucion_texto else ""),
                             None, True, paso_de(c, a))
    for c in coincidencias(b, ley, limite=2000):   # la ley usada de derecha a izquierda
        if c.resultado == a:
            return Veredicto(True, f"paso válido: es {ley.nombre.lower()} aplicada al revés "
                             f"({ley.reemplazo_txt} = {ley.patron_txt})", None, True,
                             paso(ley, a, b, c.despues, c.antes, c.sustitucion_texto, sentido="←"))
    return Veredicto(True, f"el resultado es equivalente ✔ ({filas}/{filas} combinaciones), pero "
                     f"no es una sola aplicación de {ley.nombre.lower()} ({ley.enunciado})",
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
        tr.add(VERIFICACION, "digital.equivalencia", "Comprobación por tabla de verdad",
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
        tr.add(VERIFICACION, "digital.equivalencia", "Sin pasos: la expresión ya está reducida",
               before=to_text(original), after=to_text(final), why="no hay ley aplicable")
    sello = V.Seal(V.VERIFIED, f"tabla de verdad {filas}/{filas}") if ok else \
        V.Seal(V.DISCREPANT, "tabla de verdad", f"difiere en {cx}")
    return Resultado(OPERACION, exacto=to_text(final), traza=tr, sello=sello,
                     avisos=tuple(avisos))



# -- expansión de Shannon (§4.3) -------------------------------------------------------------

SHANNON = Ley("shannon", "Expansión de Shannon", "shannon", "F", "A·F(A=1) + A'·F(A=0)", "expande")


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
        raise ValidationError(f"INVALID_EXPR: la variable {var} no aparece en la expresión")
    x = Var(var)
    nuevo = Or(And(x, cofactor(e, var, 1)), And(Not(x), cofactor(e, var, 0)))
    return paso(SHANNON, e, nuevo, e, nuevo, f"A := {var}, F := {to_text(e)}")
