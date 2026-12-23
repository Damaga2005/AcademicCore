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
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import AcademicCoreError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.laws.usa_sintetizar_solo_nand": "se usa al sintetizar solo con NAND (DL-2)",
    "dd.bool.laws.usa_sintetizar_solo_nor": "se usa al sintetizar solo con NOR (DL-2)",
    "dd.bool.laws.dual_no_esta_definido": "el dual de {name} no está definido aquí",
    "dd.bool.laws.ley_n_aria_sin": "ley n-aria sin instancia: {i}",
    "dd.bool.laws.id_ley_repetido": "id de ley repetido",
    "dd.bool.laws.reemplazo_introduce_metavariables": "{id}: el reemplazo introduce metavariables",
    "dd.bool.laws.ley_no_valida": "la ley {id} no es válida: {v} ≢ {v2}",
    "dd.bool.laws.dual_desconocido": "{id}: dual desconocido {dual}",
    "dd.bool.laws.no_dual": "{dual} no es el dual de {id}",
    "dd.bool.laws.dualidad_no_reciproca": "dualidad no recíproca {id}/{dual}",
}
registrar(TEXTOS)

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
        nota=_m("dd.bool.laws.usa_sintetizar_solo_nand")),
    Ley("nor_not", "NOT con NOR (universal)", "nand_nor", "A'", "NOR(A, A)", EXPANDE,
        nota=_m("dd.bool.laws.usa_sintetizar_solo_nor")),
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
    raise _err(LawCatalogError, "INTERNAL", _m("dd.bool.laws.dual_no_esta_definido", name=_v(t.__name__)))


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
    raise _err(LawCatalogError, "INTERNAL", _m("dd.bool.laws.ley_n_aria_sin", i=_v(i)))


def _validar_catalogo(leyes: tuple[Ley, ...] = LEYES) -> dict[str, tuple[BoolExpr, BoolExpr]]:
    parsed: dict[str, tuple[BoolExpr, BoolExpr]] = {}
    por_id = {ley.id: ley for ley in leyes}
    ids = [ley.id for ley in leyes]
    if len(set(ids)) != len(ids):
        raise _err(LawCatalogError, "INTERNAL", _m("dd.bool.laws.id_ley_repetido"))
    for ley in leyes:
        pat, rep = parse_expr(ley.patron_txt), parse_expr(ley.reemplazo_txt)
        if not set(variables(rep)) <= set(variables(pat)):
            raise _err(LawCatalogError, "INTERNAL", _m("dd.bool.laws.reemplazo_introduce_metavariables", id=_v(ley.id)))
        parsed[ley.id] = (pat, rep)
        casos = _nario_instances(ley) if ley.nario else [(pat, rep)]
        for a, b in casos:
            if not _equivalentes(a, b):
                raise _err(LawCatalogError, "INTERNAL",
                           _m("dd.bool.laws.ley_no_valida", id=_v(ley.id), v=_v(to_text(a)), v2=_v(to_text(b))))
    for ley in leyes:
        if ley.dual is None:
            continue
        if ley.dual not in parsed:
            raise _err(LawCatalogError, "INTERNAL",
                       _m("dd.bool.laws.dual_desconocido", id=_v(ley.id), dual=_v(ley.dual)))
        pat, rep = parsed[ley.id]
        dpat, drep = parsed[ley.dual]
        if not (_equivalentes(dual_de(pat), dpat) and _equivalentes(dual_de(rep), drep)):
            raise _err(LawCatalogError, "INTERNAL", _m("dd.bool.laws.no_dual", dual=_v(ley.dual), id=_v(ley.id)))
        if por_id[ley.dual].dual != ley.id:
            raise _err(LawCatalogError, "INTERNAL",
                       _m("dd.bool.laws.dualidad_no_reciproca", id=_v(ley.id), dual=_v(ley.dual)))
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


def _asignaciones(cls, pargs, targs, b) -> Iterator[tuple[int, ...]]:
    """Las asignaciones operando → operando del patrón de ``itertools.product(range(k),
    repeat=n)``, en el mismo orden, sin las que no pueden casar (DL-13: con 8 literales
    eran 256 grupos construidos por intento):

    - un operando del patrón que no es metavariable recibe exactamente un operando;
    - una metavariable ya ligada a ``v`` solo recibe operandos de ``v`` (sus factores si
      es del mismo tipo n-ario), sin pasar de cuántas veces aparecen.

    Lo que se poda es justo lo que ``_seq`` rechazaría después."""
    k, n = len(pargs), len(targs)
    cupo: list = []                    # None: libre; 1: uno solo; dict: multiconjunto ligado
    for pa in pargs:
        if type(pa) is not Var:
            cupo.append(1)
            continue
        v = b.get(pa.name)
        if v is None:
            cupo.append(None)
            continue
        m: dict = {}
        for x in (v.args if type(v) is cls else (v,)):
            m[x] = m.get(x, 0) + 1
        cupo.append(m)
    usados: list[dict] = [{} for _ in range(k)]
    cuenta = [0] * k
    asign = [0] * n

    def rec(j: int) -> Iterator[tuple[int, ...]]:
        if j == n:
            yield tuple(asign)
            return
        x = targs[j]
        for i in range(k):
            c = cupo[i]
            if (c == 1 and cuenta[i]) or (isinstance(c, dict) and usados[i].get(x, 0) >= c.get(x, 0)):
                continue
            # quedan n - j - 1 operandos; los vacíos tienen que poder llenarse
            vacios = sum(1 for q in range(k) if not cuenta[q] and q != i)
            if vacios > n - j - 1:
                continue
            asign[j] = i
            cuenta[i] += 1
            usados[i][x] = usados[i].get(x, 0) + 1
            yield from rec(j + 1)
            usados[i][x] -= 1
            cuenta[i] -= 1

    yield from rec(0)


def _emparejar_ac(cls, pargs, targs, b) -> Iterator[Binding]:
    """Cada operando del objetivo va a un operando del patrón; un grupo de varios
    operandos solo puede ir a una metavariable (que vale ``cls(*grupo)``)."""
    k, n = len(pargs), len(targs)
    if n < k or n > MAX_ARGS_MATCH:
        return
    seen: set = set()
    for assign in _asignaciones(cls, pargs, targs, b):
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


#: Coincidencias **locales** de cada ley en cada nodo (DL-13): dependen solo de la ley y
#: del nodo (inmutable), no del resto de la expresión, así que se reutilizan entre pasos.
#: Con 8 variables, cada paso de la reducción revisaba otra vez los ~100 productos.
_LOCALES: dict[tuple, tuple] = {}
MAX_CACHE_LOCALES = 200_000


def _sustituciones(ley: Ley, sub: BoolExpr) -> tuple:
    """Las sustituciones (sin repetir) que hacen casar el patrón con ``sub``, en caché: los
    mismos pares de términos se vuelven a probar en cada paso aunque la raíz cambie."""
    clave = ("sub", ley.id, ley.patron, sub)
    hit = _LOCALES.get(clave)
    if hit is None:
        hit = tuple(_unicas(emparejar(ley.patron, sub, {})))
        if len(_LOCALES) >= MAX_CACHE_LOCALES:
            _LOCALES.clear()
        _LOCALES[clave] = hit
    return hit


def _locales(ley: Ley, t: BoolExpr) -> tuple:
    """(índices, sustitución, antes, después, nodo nuevo) de ``ley`` en el nodo ``t``, en el
    orden en que se encuentran."""
    clave = (ley.id, ley.patron, ley.reemplazo, t)
    hit = _LOCALES.get(clave)
    if hit is not None:
        return hit
    out = []
    pat, rep = ley.patron, ley.reemplazo
    if ley.nario:
        nuevo = _aplicar_nario(ley, t)
        if nuevo is not None:
            out.append(((), (), t, nuevo, nuevo))
    else:
        tp = type(pat)
        # Ley cuyo patrón es un nodo n-ario aplanado: puede casar con parte de los operandos.
        if tp in _NARY_FLAT and type(t) is tp and len(t.args) > len(pat.args):
            k = len(pat.args)
            for idx in _indices(ley, t, k):
                sub = tp(*(t.args[i] for i in idx))
                resto = [a for i, a in enumerate(t.args) if i not in idx]
                for b in _sustituciones(ley, sub):
                    nuevo_sub = instanciar(rep, b)
                    out.append((idx, tuple(sorted(b.items())), sub, nuevo_sub,
                                _rehacer(tp, resto, nuevo_sub)))
        # además, el nodo entero (una metavariable puede abarcar varios operandos)
        for b in _unicas(emparejar(pat, t, {})):
            nuevo = instanciar(rep, b)
            out.append(((), tuple(sorted(b.items())), t, nuevo, nuevo))
    res = tuple(out)
    if len(_LOCALES) >= MAX_CACHE_LOCALES:
        _LOCALES.clear()
    _LOCALES[clave] = res
    return res


#: Hasta aquí se prueban todos los subconjuntos de operandos de un nodo n-ario.
MAX_SUBCONJUNTOS = MAX_ARGS_MATCH + 3
_BINARIAS_FILTRADAS = ("idempotencia", "complemento", "nulo", "identidad", "absorcion",
                       "adyacencia", "absorcion_gen")


def _base(ley_id: str) -> str:
    for suf in ("_or", "_and"):
        if ley_id.endswith(suf):
            return ley_id[: -len(suf)]
    return ley_id


def _neg(x: BoolExpr) -> BoolExpr:
    return x.arg if type(x) is Not else Not(x)


def _complementa(a: frozenset, b: frozenset, dentro) -> bool:
    """¿Hay en ``a`` un operando cuya negación está en ``b``? También ``Not(producto)`` con
    todos los factores del producto en ``b`` (una metavariable que abarca un grupo)."""
    for x in a:
        if _neg(x) in b:
            return True
        if type(x) is Not and type(x.arg) is dentro and frozenset(x.arg.args) <= b:
            return True
    return False


def _indices(ley: Ley, t: BoolExpr, k: int) -> Iterator[tuple[int, ...]]:
    """Subconjuntos de ``k`` operandos del nodo ``t`` donde probar ``ley``.

    Hasta ``MAX_SUBCONJUNTOS`` operandos, todos. Con más (DL-13: antes, ninguno, y la
    reducción de una suma de más de 12 términos no absorbía ni combinaba nada), solo los
    que cumplen una condición **necesaria** para que el patrón case; el emparejamiento
    de siempre decide después. Mismo orden que ``itertools.combinations``. Una ley sin
    filtro conocido sigue sin probarse en nodos grandes."""
    args = t.args
    n = len(args)
    if n <= MAX_SUBCONJUNTOS:
        yield from itertools.combinations(range(n), k)
        return
    base = _base(ley.id)
    dentro = Or if type(t) is And else And          # el tipo de los productos (o sumas)
    P = [frozenset(a.args) if type(a) is dentro else frozenset((a,)) for a in args]
    if k == 2 and base in _BINARIAS_FILTRADAS:
        pos: dict[BoolExpr, list[int]] = {}
        for i, a in enumerate(args):
            pos.setdefault(a, []).append(i)
        cands: set[tuple[int, int]] = set()
        if base == "idempotencia":                  # A + A: dos operandos iguales
            for ix in pos.values():
                cands.update(itertools.combinations(ix, 2))
        elif base == "complemento":                 # A' + A: uno es la negación del otro
            for i, a in enumerate(args):
                for j in pos.get(_neg(a), ()):
                    cands.add((min(i, j), max(i, j)))
        elif base in ("nulo", "identidad"):         # 1 + A, 0 + A: una constante
            cs = [i for i, a in enumerate(args) if type(a) is Const]
            for i in cs:
                cands.update((min(i, j), max(i, j)) for j in range(n) if j != i)
        else:
            for i, j in itertools.combinations(range(n), 2):
                a, b = P[i], P[j]
                if base == "absorcion":             # A + AB: uno contiene al otro
                    ok = a <= b or b <= a
                elif base == "adyacencia":          # AB' + AB: el de B' tiene, como
                    ok = type(args[i]) is dentro and type(args[j]) is dentro and \
                        ((len(a - b) <= 1 and _complementa(a, b, dentro))   # mucho, un
                         or (len(b - a) <= 1 and _complementa(b, a, dentro)))  # operando más
                else:                               # A + A'B: la negación de uno en el otro
                    ok = _neg(args[i]) in b or _neg(args[j]) in a
                if ok:
                    cands.add((i, j))
        yield from sorted(cands)
        return
    if k == 3 and base == "consenso":               # A'C + AB + BC
        prod = [i for i in range(n) if type(args[i]) is dentro]
        trios: set[tuple[int, int, int]] = set()
        for x, i in enumerate(prod):
            for j in prod[x + 1:]:
                a, b = P[i], P[j]
                if not (_complementa(a, b, dentro) or _complementa(b, a, dentro)):
                    continue
                u = a | b                           # BC sale de los otros dos
                for r in prod:                      # y A'C tiene, como mucho, un
                    if r != i and r != j and P[r] <= u and \
                            (len(a - P[r]) <= 1 or len(b - P[r]) <= 1):   # operando fuera de BC
                        trios.add(tuple(sorted((i, j, r))))
        yield from sorted(trios)
        return


def coincidencias(e: BoolExpr, ley: Ley, *, ruta_fija: tuple[int, ...] | None = None,
                  limite: int = 200) -> list[Coincidencia]:
    """Aplicaciones de ``ley`` en ``e`` (en un nodo concreto si ``ruta_fija``), sin
    duplicados (mismo resultado y mismo subtérmino), en orden determinista: preorden de
    los nodos y, en cada nodo, el orden de :func:`_locales`. Como mucho ``limite``."""
    tp_pat = None if ley.nario else type(ley.patron)
    filtrar_tipo = (tp_pat is not None and tp_pat is not Var)
    nodos = [(ruta_fija, _nodo(e, ruta_fija))] if ruta_fija is not None else _recorrer(e)
    if limite == 1:
        for ruta, t in nodos:
            if filtrar_tipo and type(t) is not tp_pat:
                continue
            comprobar()
            loc = _locales(ley, t)
            if loc:
                idx, sus, antes, despues, nuevo = loc[0]
                return [Coincidencia(ley, ruta, idx, sus, antes, despues, reemplazar(e, ruta, nuevo))]
        return []
    uniq: dict = {}
    crudas = 0                            # con repetidas: el corte entre nodos de siempre
    for ruta, t in nodos:
        if crudas >= limite:
            break
        if filtrar_tipo and type(t) is not tp_pat:
            continue
        comprobar()                       # cancelación (DL-13): la UI calcula en un hilo
        for idx, sus, antes, despues, nuevo in _locales(ley, t):
            if len(uniq) >= limite:       # lo que siga ya no entraría en la lista
                break
            c = Coincidencia(ley, ruta, idx, sus, antes, despues, reemplazar(e, ruta, nuevo))
            uniq.setdefault((c.ruta, c.indices, c.resultado._key, c.antes._key), c)
            crudas += 1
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
    """Nodos en preorden con su ruta (iterativo, sin construir tuplas temporales en hojas)."""
    stack = [(ruta, e)]
    while stack:
        r, n = stack.pop()
        yield r, n
        tn = type(n)
        if tn is Var or tn is Const:
            continue
        if tn is Not:
            stack.append(((*r, 0), n.arg))
            continue
        ch = n.children
        for i in range(len(ch) - 1, -1, -1):
            stack.append(((*r, i), ch[i]))

