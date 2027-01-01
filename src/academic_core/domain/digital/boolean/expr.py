# SPDX-License-Identifier: MIT
"""``BoolExpr``: árbol inmutable y *hashable* de expresiones booleanas (DL-0, §4.1).

Normalización sintáctica (la única que se hace al construir):

- ``And``, ``Or`` y ``Xor`` son n-arios, se **aplanan** (asociatividad) y sus
  operandos se **ordenan** con un orden total canónico (conmutatividad). Dos
  expresiones que solo difieren en asociatividad o conmutatividad de esos tres
  operadores son, por tanto, el mismo objeto (``==`` y ``hash``).
- ``Xnor``, ``Nand`` y ``Nor`` son conmutativos pero **no** asociativos: se
  ordenan, no se aplanan (``XNOR(XNOR(a,b),c) = a⊕b⊕c`` ≠ ``XNOR(a,b,c)``).
- ``Implies`` e ``Iff`` son binarios; ``Implies`` no se reordena.
- **No** se eliminan duplicados ni constantes: ``A·A`` o ``A+0`` siguen ahí,
  porque idempotencia e identidad son leyes que DL-1 mostrará como pasos.

Semántica n-aria (coincide con ``GATE_SEMANTICS`` del motor F8-Q): XOR vale 1
si hay un número impar de operandos a 1; XNOR, si es par.
"""

from __future__ import annotations

from functools import lru_cache
import re
from collections.abc import Iterable, Mapping
from functools import lru_cache

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.expr.necesita_o_mas": "{tipo} necesita {n} operandos o más",
    "dd.bool.expr.necesita_exactamente": "{tipo} necesita exactamente {n} operandos",
    "dd.bool.expr.expresion_supera_profundidad_maxima": "la expresión supera la profundidad máxima ({max_expr_depth})",
    "dd.bool.expr.expresion_supera_tamano_maximo": "la expresión supera el tamaño máximo ({max_expr_nodes} nodos)",
    "dd.bool.expr.constante_0_1_no": "una constante es 0 o 1, no {value}",
    "dd.bool.expr.nombre_variable_no_valido": "nombre de variable no válido: {name} (una letra y, si acaso, un "
                                              "subíndice numérico: A, x1, B_2)",
    "dd.bool.expr.esperaba_boolexpr_no": "se esperaba BoolExpr, no {name}",
    "dd.bool.expr.variable_debe_valer_0": "la variable {k} debe valer 0 o 1, no {v}",
    "dd.bool.expr.falta_valor_variable": "falta el valor de la variable {name}",
    "dd.bool.expr.nodo_desconocido": "nodo desconocido {name}",
    "dd.bool.expr.simbolo_no_admitido": "símbolo no admitido para {v}: {v2}",
    "dd.bool.expr.notacion_debe_ser_notacion": "notacion debe ser una Notacion",
    "dd.bool.expr.estilo_desconocido": "estilo desconocido: {style}",
}
registrar(TEXTOS)

#: Profundidad máxima de un árbol (garantiza que la recursión no desborda).
MAX_EXPR_DEPTH = 400
#: Número máximo de nodos de un árbol.
MAX_EXPR_NODES = 200_000
#: Nombre de variable: una letra y, opcionalmente, subíndice numérico (``A``, ``x1``, ``B_12``).
VAR_RE = re.compile(r"[A-Za-z](?:_?[0-9]{1,4})?\Z")
#: Palabras clave del lector (sin distinguir mayúsculas). Un tramo de letras que
#: coincide con una de ellas es operador, no un producto de variables.
KEYWORDS = frozenset({"NOT", "AND", "OR", "XOR", "XNOR", "NAND", "NOR", "IMPLIES", "IFF"})
_LETTER_RUN = re.compile(r"[A-Za-z]+(?![0-9_])")


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_EXPR: {msg}"), msg)


@lru_cache(maxsize=2048)
def _natural(name: str) -> tuple:
    return tuple((p.isdigit(), int(p) if p.isdigit() else p)
                 for p in re.findall(r"[0-9]+|[^0-9]+", name))


class BoolExpr:
    """Base común. Las subclases fijan ``RANK`` (orden canónico entre tipos)."""

    __slots__ = ("_hash", "_key", "depth", "size")
    RANK = -1

    def _finish(self, key: tuple, children: tuple[BoolExpr, ...]) -> None:
        if children:
            max_d = 0
            total_s = 1
            for c in children:
                cd = c.depth
                if cd > max_d:
                    max_d = cd
                total_s += c.size
            depth = 1 + max_d
            size = total_s
            h = hash((type(self), tuple(c._hash for c in children)))
        else:
            depth = 1
            size = 1
            h = hash(key)
        if depth > MAX_EXPR_DEPTH:
            raise _bad(_m("dd.bool.expr.expresion_supera_profundidad_maxima", max_expr_depth=_v(MAX_EXPR_DEPTH)))
        if size > MAX_EXPR_NODES:
            raise _bad(_m("dd.bool.expr.expresion_supera_tamano_maximo", max_expr_nodes=_v(MAX_EXPR_NODES)))
        object.__setattr__(self, "_key", key)
        object.__setattr__(self, "_hash", h)
        object.__setattr__(self, "depth", depth)
        object.__setattr__(self, "size", size)

    def __setattr__(self, name, value):
        raise AttributeError("BoolExpr es inmutable")

    def __eq__(self, other):
        if self is other:
            return True
        return isinstance(other, BoolExpr) and self._hash == other._hash and self._key == other._key

    def __hash__(self):
        return self._hash

    def __lt__(self, other: BoolExpr) -> bool:
        return self._key < other._key

    @property
    def children(self) -> tuple[BoolExpr, ...]:
        return ()

    def __repr__(self) -> str:
        return f"{type(self).__name__}({to_text(self)!r})"


_CONST_CACHE: dict[int, Const] = {}
_VAR_CACHE: dict[str, Var] = {}
_NOT_VAR_CACHE: dict[str, Not] = {}


class Const(BoolExpr):
    __slots__ = ("value",)
    RANK = 0

    def __new__(cls, value: int):
        if not isinstance(value, bool) and value in (0, 1):
            cached = _CONST_CACHE.get(int(value))
            if cached is not None:
                return cached
        return super().__new__(cls)

    def __init__(self, value: int):
        if hasattr(self, "_hash"):
            return
        if isinstance(value, bool) or value not in (0, 1):
            raise _bad(_m("dd.bool.expr.constante_0_1_no", value=_campo(value, repr)))
        iv = int(value)
        object.__setattr__(self, "value", iv)
        self._finish((self.RANK, iv), ())
        _CONST_CACHE[iv] = self


class Var(BoolExpr):
    __slots__ = ("name",)
    RANK = 1

    def __new__(cls, name: str):
        if isinstance(name, str):
            cached = _VAR_CACHE.get(name)
            if cached is not None:
                return cached
        return super().__new__(cls)

    def __init__(self, name: str):
        if hasattr(self, "_hash"):
            return
        if not isinstance(name, str) or not VAR_RE.fullmatch(name):
            raise _bad(_m("dd.bool.expr.nombre_variable_no_valido", name=_campo(name, repr)))
        object.__setattr__(self, "name", name)
        # El último campo coloca ``x'`` (0) justo antes de ``x`` (1): los literales
        # se ordenan por variable y las sumas de minitérminos salen en orden creciente.
        self._finish((self.RANK, _natural(name), name, 1), ())
        if len(_VAR_CACHE) < 4096:
            _VAR_CACHE[name] = self


class Not(BoolExpr):
    __slots__ = ("arg",)
    RANK = 2

    def __new__(cls, arg: BoolExpr):
        if type(arg) is Var:
            cached = _NOT_VAR_CACHE.get(arg.name)
            if cached is not None:
                return cached
        return super().__new__(cls)

    def __init__(self, arg: BoolExpr):
        if hasattr(self, "_hash"):
            return
        _check(arg)
        object.__setattr__(self, "arg", arg)
        is_var = type(arg) is Var
        key = (*arg._key[:3], 0) if is_var else (self.RANK, (arg._key,))
        self._finish(key, (arg,))
        if is_var and len(_NOT_VAR_CACHE) < 4096:
            _NOT_VAR_CACHE[arg.name] = self

    @property
    def children(self):
        return (self.arg,)


class _Nary(BoolExpr):
    __slots__ = ("args",)
    FLATTEN = False
    SORT = True
    MIN = 2
    MAX = None

    def __init__(self, *args: BoolExpr):
        if len(args) == 1 and isinstance(args[0], (tuple, list)):
            args = tuple(args[0])
        for a in args:
            _check(a)
        if self.FLATTEN:
            flat: list[BoolExpr] = []
            for a in args:
                flat.extend(a.args if type(a) is type(self) else (a,))
            args = tuple(flat)
        if self.SORT:
            args = tuple(sorted(args))
        if len(args) < self.MIN or (self.MAX is not None and len(args) > self.MAX):
            raise _bad(_m("dd.bool.expr.necesita_o_mas", tipo=type(self).__name__, n=_v(self.MIN))
                       if self.MAX is None else
                       _m("dd.bool.expr.necesita_exactamente", tipo=type(self).__name__, n=_v(self.MAX)))
        object.__setattr__(self, "args", tuple(args))
        self._finish((self.RANK, tuple(a._key for a in args)), tuple(args))

    @property
    def children(self):
        return self.args


class And(_Nary):
    __slots__ = ()
    RANK = 3
    FLATTEN = True


class Or(_Nary):
    __slots__ = ()
    RANK = 4
    FLATTEN = True


class Xor(_Nary):
    __slots__ = ()
    RANK = 5
    FLATTEN = True


class Xnor(_Nary):
    __slots__ = ()
    RANK = 6


class Nand(_Nary):
    __slots__ = ()
    RANK = 7


class Nor(_Nary):
    __slots__ = ()
    RANK = 8


class Implies(_Nary):
    __slots__ = ()
    RANK = 9
    SORT = False
    MAX = 2

    @property
    def antecedent(self):
        return self.args[0]

    @property
    def consequent(self):
        return self.args[1]


class Iff(_Nary):
    __slots__ = ()
    RANK = 10
    MAX = 2


def _check(e) -> None:
    if not isinstance(e, BoolExpr):
        raise _bad(_m("dd.bool.expr.esperaba_boolexpr_no", name=_v(type(e).__name__)))


def and_(*xs: BoolExpr) -> BoolExpr:
    """``And`` que admite 0 operandos (``1``) o 1 (el propio operando)."""
    return Const(1) if not xs else xs[0] if len(xs) == 1 else And(*xs)


def or_(*xs: BoolExpr) -> BoolExpr:
    """``Or`` que admite 0 operandos (``0``) o 1 (el propio operando)."""
    return Const(0) if not xs else xs[0] if len(xs) == 1 else Or(*xs)


def xor_(*xs: BoolExpr) -> BoolExpr:
    return Const(0) if not xs else xs[0] if len(xs) == 1 else Xor(*xs)


# -- consultas ------------------------------------------------------------------

def walk(e: BoolExpr) -> Iterable[BoolExpr]:
    """Recorrido en preorden (iterativo, sin crear tuplas en hojas)."""
    stack = [e]
    while stack:
        n = stack.pop()
        yield n
        t = type(n)
        if t is Var or t is Const:
            continue
        if t is Not:
            stack.append(n.arg)
            continue
        stack.extend(reversed(n.children))


@lru_cache(maxsize=4096)
def variables(e: BoolExpr) -> tuple[str, ...]:
    """Variables en orden canónico (alfabético natural: ``A < B < a < x2 < x10``)."""
    names = {n.name for n in walk(e) if type(n) is Var}
    return tuple(sorted(names, key=lambda s: (_natural(s), s)))


def evaluate(e: BoolExpr, env: Mapping[str, int]) -> int:
    """Valor 0/1 de ``e`` con la asignación ``env`` (evaluación recursiva directa)."""
    _check(e)
    for k, v in env.items():
        if isinstance(v, bool) or v not in (0, 1):
            raise _bad(_m("dd.bool.expr.variable_debe_valer_0", k=_v(k), v=_campo(v, repr)))
    return _ev(e, env)


def _ev(e: BoolExpr, env: Mapping[str, int]) -> int:
    t = type(e)
    if t is Const:
        return e.value
    if t is Var:
        try:
            return int(env[e.name])
        except KeyError:
            raise _bad(_m("dd.bool.expr.falta_valor_variable", name=_v(e.name))) from None
    if t is Not:
        return 1 - _ev(e.arg, env)
    vals = [_ev(a, env) for a in e.args]
    if t is And:
        return int(all(vals))
    if t is Or:
        return int(any(vals))
    if t is Xor:
        return sum(vals) & 1
    if t is Xnor:
        return 1 - (sum(vals) & 1)
    if t is Nand:
        return 1 - int(all(vals))
    if t is Nor:
        return 1 - int(any(vals))
    if t is Implies:
        return int((not vals[0]) or vals[1])
    if t is Iff:
        return int(vals[0] == vals[1])
    raise _bad(_m("dd.bool.expr.nodo_desconocido", name=_v(t.__name__)))  # pragma: no cover


# -- impresión ------------------------------------------------------------------

_PREC = {Const: 9, Var: 9, Not: 9, Nand: 9, Nor: 9, And: 5, Xor: 4, Xnor: 4,
         Or: 3, Implies: 2, Iff: 1}
_STYLES = {
    "unicode": {"and": "·", "or": " + ", "xor": " ⊕ ", "xnor": " ⊙ ", "imp": " → ",
                "iff": " ↔ ", "not": "'", "juxt": True},
    "ascii": {"and": "*", "or": " + ", "xor": " ^ ", "xnor": " XNOR ", "imp": " -> ",
              "iff": " <-> ", "not": "'", "juxt": True},
}
#: Símbolos admitidos por operador en una :class:`Notacion` (los mismos que lee el lector).
NOT_POSTFIX = ("'", "’", "′", "\u0305")
NOT_PREFIX = ("¬", "!", "~", "NOT", "not")
SIMBOLOS = {
    "not": NOT_POSTFIX + NOT_PREFIX,
    "and": ("", "·", "⋅", "∙", "*", "&", "∧", "AND", "and"),
    "or": ("+", "|", "∨", "OR", "or"),
    "xor": ("⊕", "^", "XOR", "xor"),
    "xnor": ("⊙", "XNOR", "xnor"),
    "imp": ("→", "->", "=>", "⇒", "IMPLIES", "implies"),
    "iff": ("↔", "<->", "<=>", "⇔", "IFF", "iff"),
}


class Notacion:
    """Símbolos que eligió el usuario para cada operador (§4.1, «notación de origen»).

    ``and_ == ""`` significa yuxtaposición (``AB``). La barra combinada
    (``"\u0305"``) solo puede ir sobre una letra o constante: sobre una
    subexpresión se escribe ``(…)'``, porque en texto plano no hay barra larga.
    El orden de los operandos sigue siendo el canónico del árbol.
    """

    __slots__ = ("and_", "iff", "imp", "not_", "or_", "xnor", "xor")

    def __init__(self, not_: str = "'", and_: str = "", or_: str = "+", xor: str = "⊕",
                 xnor: str = "⊙", imp: str = "→", iff: str = "↔"):
        vals = {"not": not_, "and": and_, "or": or_, "xor": xor, "xnor": xnor,
                "imp": imp, "iff": iff}
        for k, v in vals.items():
            if v not in SIMBOLOS[k]:
                raise _bad(_m("dd.bool.expr.simbolo_no_admitido", v=_v(k.upper()), v2=_campo(v, repr)))
        for name, v in zip(("not_", "and_", "or_", "xor", "xnor", "imp", "iff"), vals.values()):
            object.__setattr__(self, name, v)

    def __setattr__(self, name, value):
        raise AttributeError("Notacion es inmutable")

    def __eq__(self, other):
        return isinstance(other, Notacion) and self._t() == other._t()

    def __hash__(self):
        return hash(self._t())

    def _t(self):
        return (self.not_, self.and_, self.or_, self.xor, self.xnor, self.imp, self.iff)

    def __repr__(self):
        return "Notacion(" + ", ".join(repr(x) for x in self._t()) + ")"

    def _style(self) -> dict:
        def infix(sym: str) -> str:
            return f" {sym} "
        and_sym = self.and_
        if and_sym.isalpha():
            and_sym = f" {and_sym} "
        return {"and": and_sym or "·", "or": infix(self.or_), "xor": infix(self.xor),
                "xnor": infix(self.xnor), "imp": infix(self.imp), "iff": infix(self.iff),
                "not": self.not_,
                # «NOT» como prefijo no se puede yuxtaponer («ANOT B» serían letras).
                "juxt": self.and_ == "" and self.not_ not in ("NOT", "not")}


def to_text(e: BoolExpr, style: str = "unicode", compact: bool = True,
            notacion: Notacion | None = None) -> str:
    """Texto que el lector vuelve a leer como la misma expresión (``parse(to_text(e)) == e``).

    ``compact`` escribe la yuxtaposición (``AB'C``) cuando todos los factores
    de un producto son literales; si no, usa el símbolo de AND. Los paréntesis
    se ponen cuando la precedencia lo exige y **siempre** entre operadores del
    mismo nivel, para que nunca haya ambigüedad. Con ``notacion`` se usan los
    símbolos del usuario (y ``style`` se ignora).
    """
    if notacion is not None:
        if not isinstance(notacion, Notacion):
            raise _bad(_m("dd.bool.expr.notacion_debe_ser_notacion"))
        st = notacion._style()
        return _txt(e, st, compact and st["juxt"])
    if style not in _STYLES:
        raise _bad(_m("dd.bool.expr.estilo_desconocido", style=_campo(style, repr)))
    return _txt(e, _STYLES[style], compact)


def _lit(e: BoolExpr) -> bool:
    return isinstance(e, Var) or (isinstance(e, Not) and isinstance(e.arg, Var))


def _neg(inner_txt: str, arg: BoolExpr, sym: str) -> str:
    atomic = _PREC[type(arg)] == 9
    if sym in NOT_PREFIX:
        body = inner_txt if atomic else f"({inner_txt})"
        return f"{sym} {body}" if sym.isalpha() else f"{sym}{body}"
    if sym == "\u0305":
        if isinstance(arg, (Var, Const)) or (isinstance(arg, Not) and inner_txt.endswith("\u0305")
                                             and isinstance(_base(arg), (Var, Const))):
            return f"{inner_txt}\u0305"
        sym = "'"
    return f"{inner_txt}{sym}" if atomic else f"({inner_txt}){sym}"


def _base(e: BoolExpr) -> BoolExpr:
    while isinstance(e, Not):
        e = e.arg
    return e


def _txt(e: BoolExpr, s: dict, compact: bool) -> str:
    t = type(e)
    if t is Const:
        return str(e.value)
    if t is Var:
        return e.name
    if t is Not:
        return _neg(_txt(e.arg, s, compact), e.arg, s["not"])
    if t in (Nand, Nor) or (t is Xnor and len(e.args) > 2):
        return f"{t.__name__.upper()}({', '.join(_txt(a, s, compact) for a in e.args)})"
    p = _PREC[t]
    parts = []
    for a in e.args:
        txt = _txt(a, s, compact)
        parts.append(txt if _PREC[type(a)] > p else f"({txt})")
    if t is And:
        if compact and all(_lit(a) for a in e.args):
            joined = "".join(parts)
            # «N·O·T» o «O·R» yuxtapuestos se leerían como palabra clave.
            if not any(m.group().upper() in KEYWORDS for m in _LETTER_RUN.finditer(joined)):
                return joined
        return s["and"].join(parts)
    sep = {Or: "or", Xor: "xor", Xnor: "xnor", Implies: "imp", Iff: "iff"}[t]
    return s[sep].join(parts)
