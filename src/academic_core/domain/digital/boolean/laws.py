# SPDX-License-Identifier: MIT
"""Catálogo de leyes del álgebra de Boole (DL-1, §4.3 y Anexo A).

Cada ley es un **dato**: identificador estable, nombre en español, patrón y
reemplazo escritos como texto del propio lector, familia, dirección y dual. Las
variables del patrón (``A``, ``B``, ``C``) son **metavariables**: casan con
cualquier subexpresión.

Al importar el módulo el catálogo **se autovalida** (Anexo A):

- cada ley se comprueba por tabla de verdad: patrón ≡ reemplazo como funciones
  de las metavariables (si vale para toda asignación de las metavariables, vale
  para toda sustitución por subexpresiones);
- cada ley con dual declarado se comprueba contra el dual calculado
  (AND↔OR, 0↔1) de su patrón y su reemplazo.

Una ley inválida hace fallar la importación (y por tanto las pruebas).

Leyes **n-arias** (``nario=True``): De Morgan y las definiciones de NAND/NOR/XNOR
se aplican a todos los operandos a la vez; se validan con 2 y 3 operandos.

Emparejamiento (``coincidencias``): asociativo-conmutativo sobre los nodos
n-arios aplanados. Una metavariable puede abarcar **varios** operandos de un
nodo del mismo tipo (``A := A·B'`` en ``A·B' + A·B'·C``, como en §4.6). Topes:
nodos de más de ``MAX_ARGS_MATCH`` operandos no se exploran por dentro (se
declara en la traza como límite, nunca se inventa un resultado).
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Implies,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    Xnor,
    Xor,
    and_,
    or_,
    to_text,
    variables,
)
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.truth import truth_table
from academic_core.domain.digital.control import comprobar
from academic_core.errors import AcademicCoreError

#: Operandos máximos de un nodo n-ario para explorar asignaciones (k^n).
MAX_ARGS_MATCH = 9

REDUCE, EXPANDE, NEUTRA = "reduce", "expande", "neutra"


class LawCatalogError(AcademicCoreError):
    """El catálogo de leyes no es válido (fallo de construcción, no del usuario)."""

    code = "AC-INT-001"
    category = "internal"


@dataclass(frozen=True)
class Ley:
    id: str
    nombre: str
    familia: str
    patron_txt: str
    reemplazo_txt: str
    direccion: str = REDUCE
    dual: str | None = None
    nario: bool = False
    nota: str = ""

    @property
    def patron(self) -> BoolExpr:
        return _PARSED[self.id][0]

    @property
    def reemplazo(self) -> BoolExpr:
        return _PARSED[self.id][1]

    @property
    def enunciado(self) -> str:
        return f"{self.patron_txt} = {self.reemplazo_txt}"


# -- el catálogo como datos ------------------------------------------------------------

LEYES: tuple[Ley, ...] = (
    # Identidad, nulo, idempotencia, complemento, involución
    Ley("identidad_or", "Identidad", "identidad", "A + 0", "A", dual="identidad_and"),
    Ley("identidad_and", "Identidad", "identidad", "A·1", "A", dual="identidad_or"),
    Ley("nulo_or", "Elemento nulo (dominación)", "nulo", "A + 1", "1", dual="nulo_and"),
    Ley("nulo_and", "Elemento nulo (dominación)", "nulo", "A·0", "0", dual="nulo_or"),
    Ley("idempotencia_or", "Idempotencia", "idempotencia", "A + A", "A", dual="idempotencia_and"),
    Ley("idempotencia_and", "Idempotencia", "idempotencia", "A·A", "A", dual="idempotencia_or"),
    Ley("complemento_or", "Complemento", "complemento", "A + A'", "1", dual="complemento_and"),
    Ley("complemento_and", "Complemento", "complemento", "A·A'", "0", dual="complemento_or"),
    Ley("involucion", "Involución (doble negación)", "involucion", "A''", "A", dual="involucion"),
    Ley("negacion_0", "Negación de una constante", "constantes", "0'", "1", dual="negacion_1"),
    Ley("negacion_1", "Negación de una constante", "constantes", "1'", "0", dual="negacion_0"),
    # Distributiva (las dos direcciones)
    Ley("distributiva_and", "Distributiva", "distributiva", "A·(B + C)", "A·B + A·C",
        EXPANDE, dual="distributiva_or"),
    Ley("distributiva_or", "Distributiva", "distributiva", "A + B·C", "(A + B)·(A + C)",
        EXPANDE, dual="distributiva_and"),
    Ley("factor_comun_or", "Distributiva (factor común)", "distributiva", "A·B + A·C",
        "A·(B + C)", NEUTRA, dual="factor_comun_and"),
    Ley("factor_comun_and", "Distributiva (factor común)", "distributiva", "(A + B)·(A + C)",
        "A + B·C", NEUTRA, dual="factor_comun_or"),
    # Absorción y adyacencia
    Ley("absorcion_or", "Absorción", "absorcion", "A + A·B", "A", dual="absorcion_and"),
    Ley("absorcion_and", "Absorción", "absorcion", "A·(A + B)", "A", dual="absorcion_or"),
    Ley("absorcion_gen_or", "Absorción generalizada", "absorcion_gen", "A + A'·B", "A + B",
        dual="absorcion_gen_and"),
    Ley("absorcion_gen_and", "Absorción generalizada", "absorcion_gen", "A·(A' + B)", "A·B",
        dual="absorcion_gen_or"),
    Ley("adyacencia_or", "Adyacencia (combinación)", "adyacencia", "A·B + A·B'", "A",
        dual="adyacencia_and"),
    Ley("adyacencia_and", "Adyacencia (combinación)", "adyacencia", "(A + B)·(A + B')", "A",
        dual="adyacencia_or"),
    # Consenso
    Ley("consenso_or", "Consenso", "consenso", "A·B + A'·C + B·C", "A·B + A'·C",
        dual="consenso_and"),
    Ley("consenso_and", "Consenso", "consenso", "(A + B)·(A' + C)·(B + C)",
        "(A + B)·(A' + C)", dual="consenso_or"),
    # De Morgan (n-aria)
    Ley("demorgan_and", "De Morgan", "demorgan", "(A·B)'", "A' + B'", NEUTRA,
        dual="demorgan_or", nario=True),
    Ley("demorgan_or", "De Morgan", "demorgan", "(A + B)'", "A'·B'", NEUTRA,
        dual="demorgan_and", nario=True),
    # XOR
    Ley("xor_def", "Definición de XOR", "xor", "A ⊕ B", "A·B' + A'·B", EXPANDE),
    Ley("xor_0", "XOR con 0", "xor", "A ⊕ 0", "A"),
    Ley("xor_1", "XOR con 1", "xor", "A ⊕ 1", "A'"),
    Ley("xor_aa", "XOR consigo misma", "xor", "A ⊕ A", "0"),
    Ley("xor_aa_neg", "XOR con su negación", "xor", "A ⊕ A'", "1"),
    Ley("xnor_def", "Definición de XNOR", "xor", "A ⊙ B", "(A ⊕ B)'", NEUTRA, nario=True),
    # Implicación y equivalencia
    Ley("implicacion", "Implicación", "implicacion", "A → B", "A' + B", NEUTRA),
    Ley("equivalencia", "Equivalencia (bicondicional)", "implicacion", "A ↔ B", "(A ⊕ B)'",
        NEUTRA),
    # NAND / NOR
    Ley("nand_def", "Definición de NAND", "nand_nor", "NAND(A, B)", "(A·B)'", NEUTRA, nario=True),
    Ley("nor_def", "Definición de NOR", "nand_nor", "NOR(A, B)", "(A + B)'", NEUTRA, nario=True),
    Ley("nand_not", "NOT con NAND (universal)", "nand_nor", "A'", "NAND(A, A)", EXPANDE,
        nota="se usa al sintetizar solo con NAND (DL-2)"),
    Ley("nor_not", "NOT con NOR (universal)", "nand_nor", "A'", "NOR(A, A)", EXPANDE,
        nota="se usa al sintetizar solo con NOR (DL-2)"),
)

POR_ID: Mapping[str, Ley] = {ley.id: ley for ley in LEYES}


# -- dualidad ----------------------------------------------------------------------------

def dual_de(e: BoolExpr) -> BoolExpr:
    """Dual sintáctico: AND↔OR, 0↔1; NOT y variables se conservan. Solo AND/OR/NOT/const."""
    t = type(e)
    if t is Var:
        return e
    if t is Const:
        return Const(1 - e.value)
    if t is Not:
        return Not(dual_de(e.arg))
    if t is And:
        return Or(*(dual_de(a) for a in e.args))
    if t is Or:
        return And(*(dual_de(a) for a in e.args))
    raise LawCatalogError(f"INTERNAL: el dual de {t.__name__} no está definido aquí")


# -- validación del catálogo --------------------------------------------------------------

def _equivalentes(a: BoolExpr, b: BoolExpr) -> bool:
    names = sorted(set(variables(a)) | set(variables(b)))
    return truth_table(a, names).ones == truth_table(b, names).ones


def _nario_instances(ley: Ley) -> list[tuple[BoolExpr, BoolExpr]]:
    """Instancias de una ley n-aria con 2 y 3 operandos."""
    out = []
    for n in (2, 3):
        xs = [Var(c) for c in "ABC"[:n]]
        out.append(_instanciar_nario(ley, xs))
    return out


def _instanciar_nario(ley: Ley, xs: list[BoolExpr]) -> tuple[BoolExpr, BoolExpr]:
    i = ley.id
    if i == "demorgan_and":
        return Not(And(*xs)), Or(*(Not(x) for x in xs))
    if i == "demorgan_or":
        return Not(Or(*xs)), And(*(Not(x) for x in xs))
    if i == "nand_def":
        return Nand(*xs), Not(And(*xs))
    if i == "nor_def":
        return Nor(*xs), Not(Or(*xs))
    if i == "xnor_def":
        return Xnor(*xs), Not(Xor(*xs))
    raise LawCatalogError(f"INTERNAL: ley n-aria sin instancia: {i}")


def _validar_catalogo(leyes: tuple[Ley, ...] = LEYES) -> dict[str, tuple[BoolExpr, BoolExpr]]:
    parsed: dict[str, tuple[BoolExpr, BoolExpr]] = {}
    por_id = {ley.id: ley for ley in leyes}
    ids = [ley.id for ley in leyes]
    if len(set(ids)) != len(ids):
        raise LawCatalogError("INTERNAL: id de ley repetido")
    for ley in leyes:
        pat, rep = parse_expr(ley.patron_txt), parse_expr(ley.reemplazo_txt)
        if not set(variables(rep)) <= set(variables(pat)):
            raise LawCatalogError(f"INTERNAL: {ley.id}: el reemplazo introduce metavariables")
        parsed[ley.id] = (pat, rep)
        casos = _nario_instances(ley) if ley.nario else [(pat, rep)]
        for a, b in casos:
            if not _equivalentes(a, b):
                raise LawCatalogError(f"INTERNAL: la ley {ley.id} no es válida: "
                                      f"{to_text(a)} ≢ {to_text(b)}")
    for ley in leyes:
        if ley.dual is None:
            continue
        if ley.dual not in parsed:
            raise LawCatalogError(f"INTERNAL: {ley.id}: dual desconocido {ley.dual}")
        pat, rep = parsed[ley.id]
        dpat, drep = parsed[ley.dual]
        if not (_equivalentes(dual_de(pat), dpat) and _equivalentes(dual_de(rep), drep)):
            raise LawCatalogError(f"INTERNAL: {ley.dual} no es el dual de {ley.id}")
        if por_id[ley.dual].dual != ley.id:
            raise LawCatalogError(f"INTERNAL: dualidad no recíproca {ley.id}/{ley.dual}")
    return parsed


_PARSED = _validar_catalogo()


# -- emparejamiento AC con metavariables -------------------------------------------------

Binding = dict[str, BoolExpr]
_NARY_FLAT = (And, Or, Xor)


def _group(cls, items: list[BoolExpr]) -> BoolExpr:
    return items[0] if len(items) == 1 else cls(*items)


def emparejar(pat: BoolExpr, t: BoolExpr, b: Binding) -> Iterator[Binding]:
    """Todas las sustituciones que hacen ``pat`` igual a ``t`` (extendiendo ``b``)."""
    tp = type(pat)
    if tp is Var:
        bound = b.get(pat.name)
        if bound is None:
            yield {**b, pat.name: t}
        elif bound == t:
            yield b
        return
    if tp is Const:
        if t == pat:
            yield b
        return
    if type(t) is not tp:
        return
    if tp is Not:
        yield from emparejar(pat.arg, t.arg, b)
        return
    pargs, targs = pat.args, t.args
    if tp in _NARY_FLAT:
        yield from _emparejar_ac(tp, pargs, targs, b)
        return
    # Xnor/Nand/Nor (conmutativos) e Iff: permutaciones; Implies: en orden
    if len(pargs) != len(targs):
        return
    perms = [targs] if tp is Implies else itertools.permutations(targs)
    seen = set()
    for perm in perms:
        yield from _seq(pargs, perm, b, seen)


def _seq(pargs, targs, b, seen) -> Iterator[Binding]:
    def rec(i, cur):
        if i == len(pargs):
            key = tuple(sorted((k, v._key) for k, v in cur.items()))
            if key not in seen:
                seen.add(key)
                yield cur
            return
        for nb in emparejar(pargs[i], targs[i], cur):
            yield from rec(i + 1, nb)
    yield from rec(0, b)


def _emparejar_ac(cls, pargs, targs, b) -> Iterator[Binding]:
    """Cada operando del objetivo va a un operando del patrón; un grupo de varios
    operandos solo puede ir a una metavariable (que vale ``cls(*grupo)``)."""
    k, n = len(pargs), len(targs)
    if n < k or n > MAX_ARGS_MATCH:
        return
    seen: set = set()
    for assign in itertools.product(range(k), repeat=n):
        groups: list[list[BoolExpr]] = [[] for _ in range(k)]
        for j, pi in enumerate(assign):
            groups[pi].append(targs[j])
        if any(not g for g in groups):
            continue
        if any(len(g) > 1 and not isinstance(pargs[i], Var) for i, g in enumerate(groups)):
            continue
        vals = [_group(cls, g) for g in groups]
        yield from _seq(pargs, vals, b, seen)


@dataclass(frozen=True)
class Coincidencia:
    """Una forma de aplicar una ley en un nodo concreto."""

    ley: Ley
    ruta: tuple[int, ...]          # índices de hijo desde la raíz hasta el nodo
    indices: tuple[int, ...]       # operandos del nodo n-ario que intervienen (todos si ())
    sustitucion: tuple[tuple[str, BoolExpr], ...]
    antes: BoolExpr                # subtérmino afectado
    despues: BoolExpr              # su reemplazo
    resultado: BoolExpr            # expresión completa tras aplicar

    @property
    def sustitucion_texto(self) -> str:
        return ", ".join(f"{k} := {to_text(v)}" for k, v in self.sustitucion)


def instanciar(rep: BoolExpr, b: Mapping[str, BoolExpr]) -> BoolExpr:
    t = type(rep)
    if t is Var:
        return b[rep.name]
    if t is Const:
        return rep
    if t is Not:
        return Not(instanciar(rep.arg, b))
    return t(*(instanciar(a, b) for a in rep.args))


def _aplicar_nario(ley: Ley, t: BoolExpr) -> BoolExpr | None:
    """Ley n-aria sobre el nodo ``t`` completo, o ``None`` si no casa."""
    i = ley.id
    if i in ("demorgan_and", "demorgan_or") and isinstance(t, Not):
        inner = t.arg
        if i == "demorgan_and" and isinstance(inner, And):
            return Or(*(Not(x) for x in inner.args))
        if i == "demorgan_or" and isinstance(inner, Or):
            return And(*(Not(x) for x in inner.args))
        return None
    if i == "nand_def" and isinstance(t, Nand):
        return Not(And(*t.args))
    if i == "nor_def" and isinstance(t, Nor):
        return Not(Or(*t.args))
    if i == "xnor_def" and isinstance(t, Xnor):
        return Not(Xor(*t.args))
    return None


def _nodo(e: BoolExpr, ruta: tuple[int, ...]) -> BoolExpr:
    for i in ruta:
        e = e.children[i]
    return e


def reemplazar(e: BoolExpr, ruta: tuple[int, ...], nuevo: BoolExpr) -> BoolExpr:
    """Copia de ``e`` con el nodo de ``ruta`` sustituido por ``nuevo`` (renormaliza)."""
    if not ruta:
        return nuevo
    i, rest = ruta[0], ruta[1:]
    t = type(e)
    if t is Not:
        return Not(reemplazar(e.arg, rest, nuevo))
    args = list(e.args)
    args[i] = reemplazar(args[i], rest, nuevo)
    return t(*args)


def _subconjuntos(n: int, k: int, maxn: int) -> Iterator[tuple[int, ...]]:
    if n > maxn:
        return
    yield from itertools.combinations(range(n), k)


def coincidencias(e: BoolExpr, ley: Ley, *, ruta_fija: tuple[int, ...] | None = None,
                  limite: int = 200) -> list[Coincidencia]:
    """Aplicaciones de ``ley`` en ``e`` (en un nodo concreto si ``ruta_fija``)."""
    out: list[Coincidencia] = []
    pat, rep = ley.patron, ley.reemplazo
    nodos = [(ruta_fija, _nodo(e, ruta_fija))] if ruta_fija is not None else list(_recorrer(e))
    for ruta, t in nodos:
        if len(out) >= limite:
            break
        comprobar()                       # cancelación (DL-13): la UI calcula en un hilo
        if ley.nario:
            nuevo = _aplicar_nario(ley, t)
            if nuevo is not None:
                out.append(Coincidencia(ley, ruta, (), (), t, nuevo, reemplazar(e, ruta, nuevo)))
            continue
        tp = type(pat)
        # Ley cuyo patrón es un nodo n-ario aplanado: puede casar con parte de los operandos.
        if tp in _NARY_FLAT and type(t) is tp and len(t.args) > len(pat.args):
            k = len(pat.args)
            for idx in _subconjuntos(len(t.args), k, MAX_ARGS_MATCH + 3):
                sub = tp(*(t.args[i] for i in idx))
                resto = [a for i, a in enumerate(t.args) if i not in idx]
                for b in _unicas(emparejar(pat, sub, {})):
                    nuevo_sub = instanciar(rep, b)
                    nuevo = _rehacer(tp, resto, nuevo_sub)
                    out.append(Coincidencia(ley, ruta, idx, tuple(sorted(b.items())), sub,
                                            nuevo_sub, reemplazar(e, ruta, nuevo)))
            # además, el nodo entero (una metavariable puede abarcar varios operandos)
        for b in _unicas(emparejar(pat, t, {})):
            nuevo = instanciar(rep, b)
            out.append(Coincidencia(ley, ruta, (), tuple(sorted(b.items())), t, nuevo,
                                    reemplazar(e, ruta, nuevo)))
    # Sin duplicados (mismo resultado y mismo subtérmino) y en orden determinista.
    uniq: dict = {}
    for c in out:
        uniq.setdefault((c.ruta, c.indices, c.resultado._key, c.antes._key), c)
    return list(uniq.values())[:limite]


def coincidencia_en(e: BoolExpr, ley: Ley, ruta: tuple[int, ...],
                    indices: tuple[int, ...]) -> Coincidencia | None:
    """La primera aplicación de ``ley`` sobre los operandos ``indices`` del nodo n-ario
    de ``ruta`` (sin explorar el resto de la expresión)."""
    t = _nodo(e, ruta)
    tp = type(t)
    if tp not in _NARY_FLAT or ley.nario or type(ley.patron) is not tp:
        return None
    sub = tp(*(t.args[i] for i in indices)) if len(indices) > 1 else None
    if sub is None:
        return None
    resto = [a for i, a in enumerate(t.args) if i not in indices]
    for b in _unicas(emparejar(ley.patron, sub, {})):
        nuevo_sub = instanciar(ley.reemplazo, b)
        nuevo = _rehacer(tp, resto, nuevo_sub)
        return Coincidencia(ley, ruta, tuple(indices), tuple(sorted(b.items())), sub, nuevo_sub,
                            reemplazar(e, ruta, nuevo))
    return None


def _unicas(gen: Iterator[Binding]) -> Iterator[Binding]:
    seen = set()
    for b in gen:
        key = tuple(sorted((k, v._key) for k, v in b.items()))
        if key not in seen:
            seen.add(key)
            yield b


def _rehacer(cls, resto: list[BoolExpr], nuevo: BoolExpr) -> BoolExpr:
    items = [*resto, nuevo]
    if cls is And:
        return and_(*items)
    if cls is Or:
        return or_(*items)
    return items[0] if len(items) == 1 else Xor(*items)


def _recorrer(e: BoolExpr, ruta: tuple[int, ...] = ()) -> Iterator[tuple[tuple[int, ...], BoolExpr]]:
    """Nodos en preorden con su ruta (iterativo)."""
    stack = [(ruta, e)]
    while stack:
        r, n = stack.pop()
        yield r, n
        for i in reversed(range(len(n.children))):
            stack.append(((*r, i), n.children[i]))

