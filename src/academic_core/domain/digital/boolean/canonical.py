# SPDX-License-Identifier: MIT
"""Formas canónicas SOP/POS, notación Σm/ΠM y pasos «tabla → función» (DL-0, §5.2).

Convenio: ``mᵢ`` es el producto que vale 1 **solo** en la fila ``i``; ``Mᵢ`` es
la suma que vale 0 **solo** en la fila ``i``; por tanto ``mᵢ = Mᵢ'``.

Cada lista de pasos se **comprueba** antes de devolverla: toda expresión
intermedia debe tener la misma tabla que la de partida (en las filas
especificadas). Si no, se lanza un error interno en vez de enseñar una
demostración falsa (regla de honestidad, §11.4 / §12.5).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Not,
    Or,
    Var,
    and_,
    or_,
    to_text,
    variables,
)
from academic_core.domain.digital.boolean.truth import (
    TruthTable,
    _check_vars,
    truth_table,
)
from academic_core.errors import AcademicCoreError, ValidationError


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_CANONICAL: {msg}")


class StepVerificationError(AcademicCoreError):
    """Un paso no es equivalente al anterior: fallo interno, nunca se muestra el paso."""

    code = "AC-INT-001"
    category = "internal"


@dataclass(frozen=True)
class Paso:
    """Un paso mostrado al alumno: qué se hace y la expresión resultante (verificada)."""

    descripcion: str
    expr: BoolExpr | None = None
    #: ``None``: ``expr`` se afirma equivalente a la función. Un entero ``i``:
    #: ``expr`` es el minitérmino ``mᵢ`` (se comprueba que vale 1 solo en la fila ``i``).
    fila: int | None = None

    @property
    def texto(self) -> str:
        return self.descripcion if self.expr is None else f"{self.descripcion}: {to_text(self.expr)}"


def _literal(name: str, bit: int, negate_on: int) -> BoolExpr:
    return Not(Var(name)) if bit == negate_on else Var(name)


def minterm(i: int, names: Sequence[str]) -> BoolExpr:
    """``mᵢ``: producto de literales; la variable aparece negada donde el bit es 0."""
    names = _check_vars(names)
    _row(i, len(names))
    n = len(names)
    return and_(*(_literal(v, (i >> (n - 1 - k)) & 1, 0) for k, v in enumerate(names)))


def maxterm(i: int, names: Sequence[str]) -> BoolExpr:
    """``Mᵢ``: suma de literales; la variable aparece negada donde el bit es 1."""
    names = _check_vars(names)
    _row(i, len(names))
    n = len(names)
    return or_(*(_literal(v, (i >> (n - 1 - k)) & 1, 1) for k, v in enumerate(names)))


def _row(i: int, n: int) -> None:
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < (1 << n):
        raise _bad(f"fila {i!r} fuera de rango (0..{(1 << n) - 1})")


def sop_canonica(table: TruthTable, output: str | None = None) -> BoolExpr:
    """Suma de minitérminos (``0`` si no hay ninguno). Los indiferentes se toman como 0."""
    return or_(*(minterm(i, table.variables) for i in table.minterms(output)))


def pos_canonica(table: TruthTable, output: str | None = None) -> BoolExpr:
    """Producto de maxitérminos (``1`` si no hay ninguno). Los indiferentes se toman como 1."""
    return and_(*(maxterm(i, table.variables) for i in table.maxterms(output)))


def _lista(xs: Iterable[int]) -> str:
    return ",".join(str(x) for x in xs)


def sigma_texto(unos: Iterable[int], indiferentes: Iterable[int] = ()) -> str:
    d = tuple(indiferentes)
    return f"Σm({_lista(unos)})" + (f" + d({_lista(d)})" if d else "")


def pi_texto(ceros: Iterable[int], indiferentes: Iterable[int] = ()) -> str:
    d = tuple(indiferentes)
    return f"ΠM({_lista(ceros)})" + (f" · d({_lista(d)})" if d else "")


def sigma_a_pi(unos: Iterable[int], n: int, indiferentes: Iterable[int] = ()) -> tuple[int, ...]:
    """Índices de ``ΠM`` equivalentes a ``Σm(unos) + d(indiferentes)``: el complemento."""
    if not 0 <= n <= 20:
        raise _bad(f"número de variables fuera de rango: {n}")
    u, d = set(unos), set(indiferentes)
    for i in u | d:
        _row(i, n)
    if u & d:
        raise _bad("un índice no puede ser 1 e indiferente a la vez")
    return tuple(i for i in range(1 << n) if i not in u and i not in d)


# -- verificación de pasos --------------------------------------------------------

def _agrees(e: BoolExpr, ref: TruthTable, output: str | None = None) -> bool:
    """``e`` coincide con ``ref`` en todas las filas especificadas (los X no cuentan)."""
    j = ref._o(output)
    extra = [v for v in variables(e) if v not in ref.variables]
    if extra:
        return False
    got = truth_table(e, ref.variables).ones[0]
    care = ref.full & ~ref.dont_care[j]
    return (got & care) == (ref.ones[j] & care)


def _verified(pasos: list[Paso], ref: TruthTable, output: str | None = None) -> list[Paso]:
    for p in pasos:
        if p.expr is not None and p.fila is not None:
            got = truth_table(p.expr, ref.variables).minterms()
            if got != (p.fila,):
                raise StepVerificationError(f"INTERNAL: el paso «{p.descripcion}» no es el "
                                            f"minitérmino m{p.fila}")
        elif p.expr is not None and not _agrees(p.expr, ref, output):
            raise StepVerificationError(f"INTERNAL: el paso «{p.descripcion}» no es equivalente "
                                        "a la función de partida")
    return pasos


# -- tabla → función ---------------------------------------------------------------

def tabla_a_funcion_pasos(table: TruthTable, output: str | None = None) -> list[Paso]:
    """Pasos «tabla → función» (§5.2): filas a 1, minitérmino de cada una y suma."""
    name = output or table.outputs[table._o(output)]
    ones = table.minterms(output)
    dcs = table.dont_cares(output)
    pasos = [Paso(f"Filas con {name} = 1: " + (", ".join(map(str, ones)) or "ninguna")
                  + (f" (indiferentes: {', '.join(map(str, dcs))}, se toman como 0)" if dcs
                     else ""))]
    for i in ones:
        bits = "".join(map(str, table.bits(i)))
        pasos.append(Paso(f"Fila {i} = {bits} → m{i} (0 = variable negada, 1 = sin negar)",
                          minterm(i, table.variables), fila=i))
    pasos.append(Paso(f"{name} = {sigma_texto(ones, dcs)}, suma de los minitérminos",
                      sop_canonica(table, output)))
    return _verified(pasos, table, output)


# -- expansión de una suma de productos a canónica ------------------------------------

def _sop_terms(e: BoolExpr) -> list[tuple[BoolExpr, ...]] | None:
    """Términos de una suma de productos de literales, o ``None`` si no lo es."""
    terms = e.args if isinstance(e, Or) else (e,)
    out = []
    for t in terms:
        lits = t.args if isinstance(t, And) else (t,)
        if not all(isinstance(x, Var) or (isinstance(x, Not) and isinstance(x.arg, Var))
                   for x in lits):
            return None
        out.append(tuple(lits))
    return out


def expandir_a_canonica(expr: BoolExpr, variables_order: Sequence[str] | None = None
                        ) -> tuple[BoolExpr, list[Paso]]:
    """Expande una suma de productos a SOP canónica multiplicando por ``(X + X')`` (§5.2).

    Si ``expr`` no es una suma de productos de literales, primero se lleva a una con
    las leyes de DL-1 (definiciones, De Morgan, distributiva; cada paso verificado). Solo
    si eso supera el tope de pasos, la canónica se obtiene de la tabla y así se dice.
    """
    names = _check_vars(variables_order if variables_order is not None else variables(expr))
    missing_vars = [v for v in variables(expr) if v not in names]
    if missing_vars:
        raise _bad(f"la variable {missing_vars[0]} no está en el orden de variables dado")
    ref = truth_table(expr, names)
    final = sop_canonica(ref)
    if isinstance(expr, Const):
        return final, _verified([Paso("Constante: no hay términos que expandir", final)], ref)
    terms = _sop_terms(expr)
    if terms is None:
        previos, sop = _a_dos_niveles(expr, "sop")
        if sop is not None:
            _, resto = expandir_a_canonica(sop, names)
            return final, _verified(previos + resto[1:], ref)
        return final, _verified([
            Paso("La expresión no es una suma de productos de literales; la forma canónica se "
                 "obtiene de su tabla de verdad (" + sigma_texto(ref.minterms()) + ")", final)],
            ref)

    pasos: list[Paso] = [Paso("Expresión de partida (suma de productos)", expr)]
    clean: list[dict[str, int]] = []
    notes = []
    for lits in terms:
        lit: dict[str, int] = {}
        contradiction = False
        for x in lits:
            v, pol = (x.name, 1) if isinstance(x, Var) else (x.arg.name, 0)
            if lit.get(v, pol) != pol:
                contradiction = True
            lit[v] = pol
        txt = to_text(and_(*lits))
        if contradiction:
            notes.append(f"{txt} contiene una variable y su negación: vale 0 (X·X' = 0) y se quita")
        else:
            if len(lit) < len(lits):
                notes.append(f"{txt}: literal repetido, X·X = X")
            clean.append(lit)
    if notes:
        cleaned = or_(*(and_(*(Var(v) if p else Not(Var(v)) for v, p in t.items()))
                        for t in clean))
        pasos.append(Paso("; ".join(notes), cleaned))

    def lit_expr(v: str, p: int) -> BoolExpr:
        return Var(v) if p else Not(Var(v))

    mult = []
    for t in clean:
        fac = [lit_expr(v, p) for v, p in t.items()]
        fac += [Or(Var(v), Not(Var(v))) for v in names if v not in t]
        mult.append(and_(*fac))
    if any(len(t) < len(names) for t in clean):
        pasos.append(Paso("Cada término se multiplica por (X + X') = 1 por cada variable X que "
                          "le falta", or_(*mult)))
        expanded: list[int] = []
        for t in clean:
            free = [v for v in names if v not in t]
            for combo in range(1 << len(free)):
                row = 0
                for k, v in enumerate(names):
                    bit = t[v] if v in t else (combo >> (len(free) - 1 - free.index(v))) & 1
                    row |= bit << (len(names) - 1 - k)
                expanded.append(row)
        # Or aplana y ordena; los repetidos se conservan hasta el paso de idempotencia.
        pasos.append(Paso("Se aplica la distributiva: cada término queda como suma de "
                          "minitérminos", or_(*(minterm(i, names) for i in expanded))))
        if len(set(expanded)) < len(expanded):
            reps = sorted({i for i in expanded if expanded.count(i) > 1})
            pasos.append(Paso("Se quitan los minitérminos repetidos (X + X = X): "
                              + ", ".join(f"m{i}" for i in reps), final))
    pasos.append(Paso(f"Forma canónica {sigma_texto(ref.minterms())}", final))
    return final, _verified(pasos, ref)


def _a_dos_niveles(expr: BoolExpr, objetivo: str, max_pasos: int = 300
                   ) -> tuple[list[Paso], BoolExpr | None]:
    """Lleva ``expr`` a suma de productos (o producto de sumas) con las leyes de DL-1:
    definiciones, De Morgan, doble negación y distributiva, cada paso verificado. Devuelve
    los pasos (empezando por la expresión de partida) y la forma obtenida, o ``None`` si
    se supera el tope (entonces la canónica sale de la tabla y se dice)."""
    from academic_core.domain.digital.boolean.simplify import _Limite, _Motor
    m = _Motor(expr, objetivo, max_pasos, 256)
    try:
        m.normalizar()
        while True:
            c = m.primera(m.p1)
            if c is not None:
                m.aplica(c)
                continue
            if not m.distribuir():
                break
    except _Limite:
        return [], None
    forma = _sop_terms(m.cur) if objetivo == "sop" else _pos_terms(m.cur)
    if forma is None and not isinstance(m.cur, Const):
        return [], None
    nombre = "una suma de productos" if objetivo == "sop" else "un producto de sumas"
    pasos = [Paso("Expresión de partida", expr)]
    pasos += [Paso(f"{p.ley.nombre} (DL-1)", p.despues) for p in m.pasos]
    pasos.append(Paso(f"Ya es {nombre}", m.cur))
    return pasos, m.cur


# -- expansión de un producto de sumas a canónica ------------------------------------

def _pos_terms(e: BoolExpr) -> list[tuple[BoolExpr, ...]] | None:
    """Factores de un producto de sumas de literales, o ``None`` si no lo es."""
    factors = e.args if isinstance(e, And) else (e,)
    out = []
    for f in factors:
        lits = f.args if isinstance(f, Or) else (f,)
        if not all(isinstance(x, Var) or (isinstance(x, Not) and isinstance(x.arg, Var))
                   for x in lits):
            return None
        out.append(tuple(lits))
    return out


def expandir_a_canonica_pos(expr: BoolExpr, variables_order: Sequence[str] | None = None
                            ) -> tuple[BoolExpr, list[Paso]]:
    """Expande un producto de sumas a POS canónica sumando ``X·X'`` (= 0) por cada
    variable que le falta a cada suma y aplicando ``A + BC = (A + B)(A + C)``.

    Si ``expr`` no es un producto de sumas de literales, primero se lleva a uno con las
    leyes de DL-1; solo si eso supera el tope, la canónica sale de la tabla y se dice.
    """
    names = _check_vars(variables_order if variables_order is not None else variables(expr))
    missing_vars = [v for v in variables(expr) if v not in names]
    if missing_vars:
        raise _bad(f"la variable {missing_vars[0]} no está en el orden de variables dado")
    ref = truth_table(expr, names)
    final = pos_canonica(ref)
    if isinstance(expr, Const):
        return final, _verified([Paso("Constante: no hay sumas que expandir", final)], ref)
    terms = _pos_terms(expr)
    if terms is None:
        previos, pos = _a_dos_niveles(expr, "pos")
        if pos is not None:
            _, resto = expandir_a_canonica_pos(pos, names)
            return final, _verified(previos + resto[1:], ref)
        return final, _verified([
            Paso("La expresión no es un producto de sumas de literales; la forma canónica se "
                 "obtiene de su tabla de verdad (" + pi_texto(ref.maxterms()) + ")", final)], ref)

    pasos: list[Paso] = [Paso("Expresión de partida (producto de sumas)", expr)]
    clean: list[dict[str, int]] = []
    notes = []
    for lits in terms:
        lit: dict[str, int] = {}
        tautology = False
        for x in lits:
            v, pol = (x.name, 1) if isinstance(x, Var) else (x.arg.name, 0)
            if lit.get(v, pol) != pol:
                tautology = True
            lit[v] = pol
        txt = to_text(or_(*lits))
        if tautology:
            notes.append(f"{txt} contiene una variable y su negación: vale 1 (X + X' = 1) y se quita")
        else:
            if len(lit) < len(lits):
                notes.append(f"{txt}: literal repetido, X + X = X")
            clean.append(lit)

    def lit_expr(v: str, p: int) -> BoolExpr:
        return Var(v) if p else Not(Var(v))

    if notes:
        pasos.append(Paso("; ".join(notes),
                          and_(*(or_(*(lit_expr(v, p) for v, p in t.items())) for t in clean))))
    if any(len(t) < len(names) for t in clean):
        added = [or_(*([lit_expr(v, p) for v, p in t.items()]
                       + [And(Var(v), Not(Var(v))) for v in names if v not in t]))
                 for t in clean]
        pasos.append(Paso("A cada suma se le añade X·X' = 0 por cada variable X que le falta",
                          and_(*added)))
        expanded: list[int] = []
        for t in clean:
            free = [v for v in names if v not in t]
            for combo in range(1 << len(free)):
                row = 0
                for k, v in enumerate(names):
                    # en Mᵢ, la variable sin negar significa bit 0 en la fila i
                    bit = (1 - t[v]) if v in t else (combo >> (len(free) - 1 - free.index(v))) & 1
                    row |= bit << (len(names) - 1 - k)
                expanded.append(row)
        pasos.append(Paso("Se aplica la distributiva A + BC = (A + B)(A + C): cada suma queda "
                          "como producto de maxitérminos",
                          and_(*(maxterm(i, names) for i in expanded))))
        if len(set(expanded)) < len(expanded):
            reps = sorted({i for i in expanded if expanded.count(i) > 1})
            pasos.append(Paso("Se quitan los maxitérminos repetidos (X·X = X): "
                              + ", ".join(f"M{i}" for i in reps), final))
    pasos.append(Paso(f"Forma canónica {pi_texto(ref.maxterms())}", final))
    return final, _verified(pasos, ref)


def digest_pasos(pasos: Iterable) -> str:
    """Huella reproducible de una lista de pasos (``dl-steps/1``, §18.2 criterio 6).

    Acepta pasos de canónicas (:class:`Paso`) y de álgebra (``rewrite.PasoAlgebra``):
    se serializa la descripción o la ley y las expresiones con ``repr`` (forma canónica
    del árbol, independiente de la notación de pantalla)."""
    import hashlib
    import json
    filas = []
    for p in pasos:
        if isinstance(p, Paso):
            filas.append(["paso", p.descripcion, repr(p.expr), p.fila])
        else:
            filas.append(["ley", p.ley.id, repr(p.antes), repr(p.despues), repr(p.sub_antes),
                          repr(p.sub_despues), p.sustitucion, p.sentido])
    texto = json.dumps({"schema": "dl-steps/1", "pasos": filas}, ensure_ascii=False,
                       separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()

