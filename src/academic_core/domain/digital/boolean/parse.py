# SPDX-License-Identifier: MIT
"""Lector de expresiones booleanas con errores en español (DL-0, §4.2).

Notaciones aceptadas (se pueden mezclar):

=============  ==========================================================
NOT            ``A'`` ``A’`` ``!A`` ``~A`` ``¬A`` ``NOT A`` ``Ā`` (barra combinada)
AND            ``A·B`` ``A⋅B`` ``A*B`` ``A&B`` ``A∧B`` ``A AND B`` ``AB``
OR             ``A+B`` ``A|B`` ``A∨B`` ``A OR B``
XOR / XNOR     ``A⊕B`` ``A^B`` ``A XOR B`` / ``A⊙B`` ``A XNOR B``
→ / ↔          ``A→B`` ``A->B`` ``A=>B`` / ``A↔B`` ``A<->B`` ``A<=>B``
Funciones      ``NAND(A,B,C)`` ``NOR(A,B)`` ``XNOR(A,B,C)`` ``AND(..)`` ``NOT(A)``
Constantes     ``0`` ``1`` (y ``V``/``H`` = 1, ``F``/``L`` = 0 con ``letras_constantes``)
Agrupación     ``( )`` ``[ ]``
=============  ==========================================================

Precedencia: NOT > AND > XOR/XNOR > OR > → > ↔ (``→`` asocia a la derecha).

Nombres de variable: **una letra** con subíndice numérico opcional (``A``,
``x1``, ``B_12``). Por eso ``AB`` es ``A·B`` (yuxtaposición) y ``A1B`` es
``A1·B``. Un tramo de letras que es palabra clave (``AND``, ``or``, ``Not``…)
se lee como operador.

La barra combinada se aplica a la letra que la lleva: ``A̅B̅`` es ``A'·B'``
(no ``(AB)'``; en texto plano no hay forma de escribir una barra larga).

``V/F/H/L`` como constantes están **desactivadas por defecto** (decisión de
DL-0): con ellas ``F(A,B)=…`` y las variables ``F``, ``H``, ``L``, ``V`` serían
ambiguas.

Las formas ``Σm(…)``, ``ΠM(…)``, ``+d(…)`` y la cabecera ``F(A,B,C)=`` son
especificaciones de función, no expresiones: las lee ``parse_function``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.expr import (
    KEYWORDS,
    VAR_RE,
    And,
    BoolExpr,
    Const,
    Iff,
    Implies,
    Nand,
    Nor,
    Not,
    Notacion,
    Or,
    Var,
    Xnor,
    Xor,
    variables,
)
from academic_core.errors import ValidationError

#: Longitud máxima del texto de entrada.
MAX_TEXT = 4096
#: Anidamiento máximo de paréntesis / operadores unarios. Cada paréntesis cuesta
#: ~7 marcos de pila en el descenso recursivo: 100 deja margen con el límite de
#: 1000 de CPython aunque el lector se llame desde una pila ya profunda.
MAX_DEPTH = 100
#: Máximo de índices en una lista Σm/ΠM/d.
MAX_INDICES = 1 << 16

_OVERLINES = {"̄", "̅"}
_SYMBOLS = [  # (texto, tipo); los de varios caracteres primero
    ("<->", "IFF"), ("<=>", "IFF"), ("->", "IMP"), ("=>", "IMP"),
    ("↔", "IFF"), ("⇔", "IFF"), ("→", "IMP"), ("⇒", "IMP"),
    ("·", "AND"), ("⋅", "AND"), ("∙", "AND"), ("*", "AND"), ("&", "AND"), ("∧", "AND"),
    ("+", "OR"), ("|", "OR"), ("∨", "OR"),
    ("⊕", "XOR"), ("^", "XOR"), ("⊙", "XNOR"),
    ("!", "NOTPRE"), ("~", "NOTPRE"), ("¬", "NOTPRE"),
    ("'", "NOTPOST"), ("’", "NOTPOST"), ("′", "NOTPOST"),
    ("(", "LP"), ("[", "LP"), (")", "RP"), ("]", "RP"), (",", "COMMA"),
]
_KW_KIND = {"NOT": "NOTPRE", "AND": "AND", "OR": "OR", "XOR": "XOR", "XNOR": "XNOR",
            "IMPLIES": "IMP", "IFF": "IFF", "NAND": "KWINFIX", "NOR": "KWINFIX"}
_FUNCS = {"NOT": (Not, 1, 1), "AND": (And, 2, None), "OR": (Or, 2, None),
          "XOR": (Xor, 2, None), "XNOR": (Xnor, 2, None), "NAND": (Nand, 2, None),
          "NOR": (Nor, 2, None), "IMPLIES": (Implies, 2, 2), "IFF": (Iff, 2, 2)}
_LETTER_CONST = {"V": 1, "H": 1, "F": 0, "L": 0}


class BoolParseError(ValidationError):
    """Error de sintaxis: ``mensaje`` en español y ``posicion`` (1-based) o ``None``."""

    def __init__(self, mensaje: str, posicion: int | None = None):
        super().__init__(f"INVALID_EXPR: {mensaje}")
        self.mensaje = mensaje
        self.posicion = posicion


@dataclass(frozen=True)
class _Tok:
    kind: str
    value: object
    pos: int  # índice 0-based en el texto original
    text: str


def _base_with_overline(ch: str) -> str | None:
    """``Ā`` precompuesta → ``A``; ``None`` si no es letra con macrón."""
    dec = unicodedata.decomposition(ch).split()
    if len(dec) == 2 and chr(int(dec[1], 16)) in _OVERLINES:
        base = chr(int(dec[0], 16))
        if base.isascii() and base.isalpha():
            return base
    return None


def _tokenize(text: str, letras_constantes: bool) -> list[_Tok]:
    toks: list[_Tok] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "01" and not (i + 1 < n and text[i + 1].isdigit()):
            toks.append(_Tok("CONST", int(ch), i, ch))
            i += 1
            while i < n and text[i] in _OVERLINES:
                toks.append(_Tok("NOTPOST", None, i, "̄"))
                i += 1
            continue
        if ch.isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            raise BoolParseError(f"«{text[i:j]}» no es válido: las constantes son 0 y 1",
                                 i + 1)
        if ch == "=" and not text.startswith("=>", i):
            raise BoolParseError("«=» solo se admite en la cabecera F(A,B,…)=…; "
                                 "usa parse_function", i + 1)
        sym = next(((s, k) for s, k in _SYMBOLS if text.startswith(s, i)), None)
        if sym:
            toks.append(_Tok(sym[1], sym[0], i, sym[0]))
            i += len(sym[0])
            continue
        if (ch.isascii() and ch.isalpha()) or _base_with_overline(ch):
            i = _letters(text, i, toks, letras_constantes)
            continue
        if ch in _OVERLINES:
            raise BoolParseError("la barra de negación debe ir sobre una letra o constante",
                                 i + 1)
        raise BoolParseError(f"carácter no reconocido «{ch}»", i + 1)
    return toks


def _letters(text: str, i: int, toks: list[_Tok], letras_constantes: bool) -> int:
    n = len(text)
    j = i
    while j < n and text[j].isascii() and text[j].isalpha():
        j += 1
    run = text[i:j]
    after = text[j] if j < n else ""
    if run and run.upper() in KEYWORDS and not (after.isdigit() or after == "_"
                                                 or after in _OVERLINES):
        kw = run.upper()
        toks.append(_Tok("KW", kw, i, run))
        return j
    # Tramo de variables de una letra: letra [subíndice] [barras]*
    k = i
    while k < n:
        ch = text[k]
        base = ch if (ch.isascii() and ch.isalpha()) else _base_with_overline(ch)
        if base is None:
            break
        start = k
        k += 1
        m = re.compile(r"_?[0-9]{1,4}(?![0-9])").match(text, k)
        sub = ""
        if m and ch == base:  # una precompuesta no lleva subíndice detrás
            sub = m.group()
            k = m.end()
        elif m is None and k < n and (text[k] == "_" or text[k].isdigit()):
            raise BoolParseError("subíndice no válido: usa hasta 4 cifras (x1, B_12)", k + 1)
        name = base + sub
        if letras_constantes and not sub and base in _LETTER_CONST:
            toks.append(_Tok("CONST", _LETTER_CONST[base], start, name))
        else:
            if not VAR_RE.fullmatch(name):  # pragma: no cover - garantizado por la regex
                raise BoolParseError(f"nombre de variable no válido «{name}»", start + 1)
            toks.append(_Tok("VAR", name, start, name))
        if ch != base:
            toks.append(_Tok("NOTPOST", None, start, "̄"))
        while k < n and text[k] in _OVERLINES:
            toks.append(_Tok("NOTPOST", None, k, "̄"))
            k += 1
    return k


class _Parser:
    def __init__(self, toks: list[_Tok], text: str):
        self.t = toks
        self.i = 0
        self.text = text
        self.depth = 0
        self.juxt_pos: int | None = None  # primera yuxtaposición (para la notación)

    # utilidades -----------------------------------------------------------------
    def peek(self, off: int = 0) -> _Tok | None:
        j = self.i + off
        return self.t[j] if j < len(self.t) else None

    def kind(self, off: int = 0) -> str | None:
        tok = self.peek(off)
        if tok is None:
            return None
        if tok.kind == "KW":
            nxt = self.peek(off + 1)
            if tok.value in _FUNCS and tok.value != "NOT" and nxt is not None and nxt.kind == "LP" \
                    and self._func_position(off):
                return "FUNC"
            return _KW_KIND[tok.value]
        return tok.kind

    def _func_position(self, off: int) -> bool:
        """``AND(`` es función solo donde empieza un operando (no tras otro operando)."""
        prev = self.peek(off - 1) if self.i + off - 1 >= 0 else None
        return prev is None or prev.kind in ("LP", "COMMA", "NOTPRE") or (
            prev.kind == "KW" and _KW_KIND.get(prev.value) not in (None, "FUNC")
        ) or prev.kind in ("AND", "OR", "XOR", "XNOR", "IMP", "IFF")

    def take(self) -> _Tok:
        tok = self.t[self.i]
        self.i += 1
        return tok

    def enter(self, tok: _Tok | None) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise BoolParseError(f"la expresión anida demasiado (máximo {MAX_DEPTH} niveles)",
                                 tok.pos + 1 if tok else None)

    def leave(self) -> None:
        self.depth -= 1

    def need_operand(self, after: _Tok | None) -> None:
        if self.peek() is None:
            if after is None:
                raise BoolParseError("la expresión está vacía")
            raise BoolParseError(f"falta un operando después de «{after.text}» "
                                 f"(posición {after.pos + 1})", after.pos + 1)
        k = self.kind()
        if k in ("AND", "OR", "XOR", "XNOR", "IMP", "IFF", "NOTPOST", "COMMA"):
            tok = self.peek()
            raise BoolParseError(f"falta un operando antes de «{tok.text}» "
                                 f"en la posición {tok.pos + 1}", tok.pos + 1)
        if k == "RP":
            tok = self.peek()
            if after is not None and after.kind == "LP":
                raise BoolParseError(f"paréntesis vacío en la posición {after.pos + 1}",
                                     after.pos + 1)
            raise BoolParseError(f"falta un operando antes de «{tok.text}» "
                                 f"en la posición {tok.pos + 1}", tok.pos + 1)

    # gramática ------------------------------------------------------------------
    def parse(self) -> BoolExpr:
        self.need_operand(None)
        e = self.iff()
        tok = self.peek()
        if tok is not None:
            if tok.kind == "KW" and tok.value in ("NAND", "NOR"):
                raise BoolParseError(f"«{tok.text}» no es asociativa: escríbela como función, "
                                     f"{tok.value}(A, B)", tok.pos + 1)
            if tok.kind == "RP":
                raise BoolParseError(f"sobra el «{tok.text}» de la posición {tok.pos + 1}: "
                                     "no hay ningún paréntesis abierto", tok.pos + 1)
            raise BoolParseError(f"sobra «{tok.text}» en la posición {tok.pos + 1}",
                                 tok.pos + 1)
        return e

    def iff(self) -> BoolExpr:
        e = self.imp()
        while self.kind() == "IFF":
            op = self.take()
            self.need_operand(op)
            e = Iff(e, self.imp())
        return e

    def imp(self) -> BoolExpr:
        e = self.or_()
        if self.kind() == "IMP":
            op = self.take()
            self.need_operand(op)
            self.enter(op)
            rhs = self.imp()
            self.leave()
            return Implies(e, rhs)
        return e

    def or_(self) -> BoolExpr:
        items = [self.xor()]
        while self.kind() == "OR":
            op = self.take()
            self.need_operand(op)
            items.append(self.xor())
        return items[0] if len(items) == 1 else Or(*items)

    def xor(self) -> BoolExpr:
        e = self.and_()
        while self.kind() in ("XOR", "XNOR"):
            op = self.take()
            self.need_operand(op)
            rhs = self.and_()
            e = Xor(e, rhs) if op_kind(op) == "XOR" else Xnor(e, rhs)
        return e

    def _starts_operand(self) -> bool:
        return self.kind() in ("VAR", "CONST", "LP", "NOTPRE", "FUNC")

    def and_(self) -> BoolExpr:
        items = [self.unary()]
        while True:
            if self.kind() == "AND":
                op = self.take()
                self.need_operand(op)
                items.append(self.unary())
            elif self._starts_operand():  # yuxtaposición
                if self.juxt_pos is None:
                    self.juxt_pos = self.peek().pos
                items.append(self.unary())
            else:
                break
        return items[0] if len(items) == 1 else And(*items)

    def unary(self) -> BoolExpr:
        if self.kind() == "NOTPRE":
            op = self.take()
            self.need_operand(op)
            self.enter(op)
            e = Not(self.unary())
            self.leave()
            return e
        e = self.primary()
        while self.kind() == "NOTPOST":
            self.take()
            e = Not(e)
        return e

    def primary(self) -> BoolExpr:
        tok = self.peek()
        k = self.kind()
        if k == "VAR":
            self.take()
            return Var(tok.value)
        if k == "CONST":
            self.take()
            return Const(tok.value)
        if k == "LP":
            self.take()
            self.enter(tok)
            self.need_operand(tok)
            e = self.iff()
            self.close(tok)
            self.leave()
            return e
        if k == "FUNC":
            return self.func()
        if tok is not None and tok.kind == "KW":
            raise BoolParseError(f"«{tok.text}» necesita sus operandos entre paréntesis: "
                                 f"{tok.value}(A, B)", tok.pos + 1)
        self.need_operand(self.t[self.i - 1] if self.i else None)
        raise BoolParseError(f"sobra «{tok.text}» en la posición {tok.pos + 1}",
                             tok.pos + 1)  # pragma: no cover - need_operand ya lanza

    def close(self, opener: _Tok) -> None:
        tok = self.peek()
        if tok is None:
            raise BoolParseError(f"falta cerrar el paréntesis abierto en la posición "
                                 f"{opener.pos + 1}", opener.pos + 1)
        if tok.kind != "RP":
            raise BoolParseError(f"sobra «{tok.text}» en la posición {tok.pos + 1} "
                                 f"(¿falta cerrar el paréntesis de la posición "
                                 f"{opener.pos + 1}?)", tok.pos + 1)
        pair = {"(": ")", "[": "]"}[opener.text]
        if tok.text != pair:
            raise BoolParseError(f"el «{tok.text}» de la posición {tok.pos + 1} no cierra el "
                                 f"«{opener.text}» de la posición {opener.pos + 1}",
                                 tok.pos + 1)
        self.take()

    def func(self) -> BoolExpr:
        name_tok = self.take()
        cls, lo, hi = _FUNCS[name_tok.value]
        lp = self.take()
        self.enter(lp)
        args = []
        self.need_operand(lp)
        args.append(self.iff())
        while self.kind() == "COMMA":
            comma = self.take()
            self.need_operand(comma)
            args.append(self.iff())
        self.close(lp)
        self.leave()
        if len(args) < lo or (hi is not None and len(args) > hi):
            want = f"{lo}" if hi == lo else f"al menos {lo}" if hi is None else f"{lo}"
            raise BoolParseError(f"{name_tok.value} necesita {want} operando(s) y tiene "
                                 f"{len(args)}", name_tok.pos + 1)
        return cls(*args)


def op_kind(tok: _Tok) -> str:
    return _KW_KIND.get(tok.value, tok.kind) if tok.kind == "KW" else tok.kind


def parse_expr(text: str, *, letras_constantes: bool = False) -> BoolExpr:
    """Lee una expresión booleana. Errores: ``BoolParseError`` (posición 1-based)."""
    return _parse(text, letras_constantes)[0]


def parse_con_notacion(text: str, *, letras_constantes: bool = False
                       ) -> tuple[BoolExpr, Notacion]:
    """Como :func:`parse_expr`, y además la :class:`Notacion` del usuario: para cada
    operador, el **primer** símbolo que aparece en el texto (la yuxtaposición
    cuenta como AND ``""``). Los operadores que no aparecen toman el valor por
    defecto de ``Notacion()``. Con ``to_text(e, notacion=n)`` los pasos se
    escriben con esos símbolos (§4.1)."""
    expr, toks, parser = _parse(text, letras_constantes)
    first: dict[str, tuple[int, str]] = {}

    def see(kind: str, pos: int, sym: str) -> None:
        if kind not in first or pos < first[kind][0]:
            first[kind] = (pos, sym)

    kinds = {"NOTPRE": "not", "NOTPOST": "not", "AND": "and", "OR": "or", "XOR": "xor",
             "XNOR": "xnor", "IMP": "imp", "IFF": "iff"}
    for t in toks:
        kind = _KW_KIND.get(t.value) if t.kind == "KW" else t.kind
        if kind not in kinds:
            continue
        sym = t.text
        if t.kind == "KW":
            sym = t.value.lower() if t.text.islower() else t.value
        elif t.kind == "NOTPOST" and sym not in ("'", "’", "′"):
            sym = "\u0305"  # barra combinada (o letra precompuesta con macrón)
        see(kinds[kind], t.pos, sym)
    if parser.juxt_pos is not None:
        see("and", parser.juxt_pos, "")
    args = {k: v[1] for k, v in first.items()}
    return expr, Notacion(not_=args.get("not", "'"), and_=args.get("and", ""),
                          or_=args.get("or", "+"), xor=args.get("xor", "⊕"),
                          xnor=args.get("xnor", "⊙"), imp=args.get("imp", "→"),
                          iff=args.get("iff", "↔"))


def _parse(text: str, letras_constantes: bool):
    if not isinstance(text, str):
        raise BoolParseError(f"se esperaba texto, no {type(text).__name__}")
    if len(text) > MAX_TEXT:
        raise BoolParseError(f"la expresión es demasiado larga (máximo {MAX_TEXT} caracteres)")
    toks = _tokenize(text, letras_constantes)
    parser = _Parser(toks, text)
    try:
        return parser.parse(), toks, parser
    except RecursionError:  # red de seguridad: nunca una excepción cruda
        raise BoolParseError("la expresión anida demasiado para leerla") from None
    except BoolParseError:
        raise
    except ValidationError as exc:  # tope de tamaño/profundidad del árbol (expr.py)
        raise BoolParseError(str(exc).removeprefix("INVALID_EXPR: ")) from None


# -- especificaciones de función: F(A,B,C) = …, Σm(…), ΠM(…), d(…) ------------------

@dataclass(frozen=True)
class FunctionSpec:
    """Función leída de un texto.

    ``forma`` es ``"expresion"``, ``"sigma"`` o ``"pi"``. ``unos`` y
    ``indiferentes`` son índices de fila (variable de más peso a la izquierda).
    En la forma ``"pi"`` los unos se obtienen complementando ceros y ``d``.
    """

    nombre: str | None
    variables: tuple[str, ...]
    forma: str
    unos: tuple[int, ...]
    indiferentes: tuple[int, ...] = ()
    expr: BoolExpr | None = None
    avisos: tuple[str, ...] = field(default=())

    @property
    def ceros(self) -> tuple[int, ...]:
        taken = set(self.unos) | set(self.indiferentes)
        return tuple(i for i in range(1 << len(self.variables)) if i not in taken)

    def table(self):
        from academic_core.domain.digital.boolean.truth import truth_table_from_indices
        return truth_table_from_indices(self.variables, self.unos, self.indiferentes,
                                        output=self.nombre or "F")


_HEADER = re.compile(r"\s*([A-Za-z][A-Za-z0-9_]{0,15})\s*\(([^()]*)\)\s*=(?!>)(.*)\Z", re.DOTALL)
_LIST = r"\(\s*([0-9\s,]*)\)"
_SIGMA = re.compile(r"\s*(?:(?:Σ|∑)\s*m?|m)\s*" + _LIST, re.DOTALL)
_PI = re.compile(r"\s*(?:(?:Π|∏)\s*M?|M)\s*" + _LIST, re.DOTALL)
_DC = re.compile(r"\s*[+·*]?\s*(?:d|D|dc|X)\s*" + _LIST + r"\s*\Z", re.DOTALL)
_DEFAULT_NAMES = "ABCDEFGHIJKLMNOPQRST"


def _indices(body: str, where: int) -> tuple[int, ...]:
    parts = [p.strip() for p in body.split(",")]
    if parts == [""]:
        return ()
    if any(p == "" for p in parts):
        raise BoolParseError("lista de índices con un hueco entre comas", where + 1)
    if len(parts) > MAX_INDICES:
        raise BoolParseError(f"demasiados índices (máximo {MAX_INDICES})", where + 1)
    vals = []
    for p in parts:
        if not p.isdigit() or len(p) > 7:
            raise BoolParseError(f"«{p}» no es un índice de fila válido", where + 1)
        vals.append(int(p))
    seen: set[int] = set()
    for v in vals:
        if v in seen:
            raise BoolParseError(f"índice repetido en la lista: {v}", where + 1)
        seen.add(v)
    return tuple(sorted(vals))


def parse_function(text: str, *, letras_constantes: bool = False) -> FunctionSpec:
    """Lee ``F(A,B,C) = expr``, ``Σm(…)[+d(…)]``, ``ΠM(…)[+d(…)]`` o una expresión suelta."""
    from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, truth_table

    if not isinstance(text, str):
        raise BoolParseError(f"se esperaba texto, no {type(text).__name__}")
    if len(text) > MAX_TEXT:
        raise BoolParseError(f"el texto es demasiado largo (máximo {MAX_TEXT} caracteres)")
    nombre, cab, body, offset = None, None, text, 0
    m = _HEADER.match(text)
    if m:
        nombre = m.group(1)
        names = [v.strip() for v in m.group(2).split(",")]
        if names == [""] or any(not VAR_RE.fullmatch(v) for v in names):
            raise BoolParseError("la cabecera debe listar variables válidas: F(A,B,C)=…",
                                 m.start(2) + 1)
        if len(set(names)) != len(names):
            raise BoolParseError("variable repetida en la cabecera", m.start(2) + 1)
        if len(names) > MAX_VARIABLES:
            raise BoolParseError(f"demasiadas variables (máximo {MAX_VARIABLES})",
                                 m.start(2) + 1)
        cab = tuple(names)
        body, offset = m.group(3), m.start(3)

    avisos: list[str] = []
    for regex, forma in ((_SIGMA, "sigma"), (_PI, "pi")):
        mm = regex.match(body)
        if not mm:
            continue
        main = _indices(mm.group(1), offset + mm.start(1))
        rest = body[mm.end():]
        dcs: tuple[int, ...] = ()
        if rest.strip():
            md = _DC.match(rest)
            if not md:
                raise BoolParseError("tras la lista solo se admite «+ d(…)» (indiferentes)",
                                     offset + mm.end() + 1)
            dcs = _indices(md.group(1), offset + mm.end() + md.start(1))
        both = sorted(set(main) & set(dcs))
        if both:
            raise BoolParseError(f"el índice {both[0]} aparece a la vez en la lista principal y "
                                 "en d(…)")
        top = max(main + dcs, default=0)
        if cab is None:
            nvar = max(1, top.bit_length())
            if nvar > MAX_VARIABLES:
                raise BoolParseError(f"el índice {top} necesita más de {MAX_VARIABLES} variables")
            cab = tuple(_DEFAULT_NAMES[:nvar])
            avisos.append(f"sin cabecera: se suponen {nvar} variable(s) {', '.join(cab)} "
                          f"(la de más peso a la izquierda)")
        elif top >= 1 << len(cab):
            raise BoolParseError(f"el índice {top} no existe con {len(cab)} variable(s) "
                                 f"(máximo {(1 << len(cab)) - 1})")
        if forma == "pi":
            zeros = set(main)
            ones = tuple(i for i in range(1 << len(cab)) if i not in zeros and i not in dcs)
        else:
            ones = main
        return FunctionSpec(nombre, cab, forma, ones, dcs, None, tuple(avisos))

    try:
        expr = parse_expr(body, letras_constantes=letras_constantes)
    except BoolParseError as exc:
        if offset and exc.posicion is not None:
            raise BoolParseError(exc.mensaje.replace(f"posición {exc.posicion}",
                                                     f"posición {exc.posicion + offset}"),
                                 exc.posicion + offset) from None
        raise
    used = variables(expr)
    if cab is None:
        cab = used
    else:
        extra = [v for v in used if v not in cab]
        if extra:
            raise BoolParseError(f"la variable {extra[0]} no está en la cabecera "
                                 f"{nombre}({', '.join(cab)})")
    tt = truth_table(expr, cab)
    return FunctionSpec(nombre, tuple(cab), "expresion", tt.minterms(), (), expr, tuple(avisos))
