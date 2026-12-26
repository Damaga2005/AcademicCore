# SPDX-License-Identifier: MIT
"""Tokenizador, parser y entrada de calculo, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_parser.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: num, raiz, normaliza_entrada, parse, parse_calculus.
"""

from __future__ import annotations

import functools

import re
from dataclasses import dataclass
from fractions import Fraction
from academic_core.domain.circuits.mathlab import funciones_pegadas
from academic_core.domain.circuits.mathlab.mvexpr_base import (I, MAX_CALL_ARGS, MAX_DEPTH, MAX_ROOT_DEGREE, MAX_SOURCE, PI, _FUNCTIONS, _RESERVED, _SPELLING_TO_NAME)
from academic_core.domain.circuits.mathlab.expresiones_ast import (Add, Call, Const, Derivative, Div, Expr, Integral, Limit, Mul, Neg, Num, Pow, RealRoot, Root, RootSum, Sub, Sum, Sym, invalid)
from academic_core.domain.circuits.mathlab.mvexpr_valor_exacto import (_exact_root, exact_integer, exact_value)


def num(value) -> Num:
    return Num(Fraction(value))


def raiz(degree: int, radicando: Expr) -> Expr:
    """``Root`` que se queda en número cuando el radicando es una potencia exacta.

    El nodo ``Root`` es un dataclass y no simplifica: ``mx.Root(2, mx.Num(4))`` da
    «sqrt(4)» y no «2». Eso no se nota en un coeficiente suelto, pero la fórmula de
    Cardano lleva un ``√(−p/3)`` que es 1 en cuanto −p/3 es un cuadrado —que es en
    casi todos los cúbicos de coeficientes enteros— y «sqrt(1)» repetido dentro de
    cada aparición de la raíz es ruido en la respuesta.
    """
    if isinstance(radicando, Num):
        exacto = _exact_root(radicando.value, degree)
        if exacto is not None:
            return Num(exacto)
    return Root(degree, radicando)


# ---------------------------------------------------------------------------
# tokeniser
# ---------------------------------------------------------------------------

#: ``,`` is ALWAYS a separate token. A decimal comma is not a lexical fact:
#: ``f(8,3)`` is two arguments while ``0,5`` is one half, and only the parser
#: can tell them apart (it knows whether it is reading a call's argument list).
_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+(?![A-Za-z_]))?)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*|[α-ωΔΘΛΞΣΦΨΩ][0-9]*)"
    r"|(?P<op>\*\*|\^|[-+*/()=,])"
    r")"
)


#: letras que se usan para datos, no para funciones: «p(x+1)», «c(t+1)» o «f(a+b)» no se adivinan
_DATOS = frozenset("abdkmABDKLMRVωc")


@dataclass(frozen=True)
class _Token:
    kind: str
    value: str
    pos: int


def _tokenize(source: str) -> list[_Token]:
    out: list[_Token] = []
    pos = 0
    while pos < len(source):
        m = _TOKEN.match(source, pos)
        if not m or m.end() == pos:
            rest = source[pos:]
            if rest.strip() == "":
                break
            raise invalid("PARSE_ERROR", f"carácter no válido {source[pos]!r} en la posición {pos + 1}")
        kind = m.lastgroup
        assert kind is not None
        out.append(_Token(kind, m.group(kind), m.start(kind)))
        pos = m.end()
    return out


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------


class _Parser:
    """Recursive descent. Products may be implicit (§8.1 convenience)."""

    def __init__(self, tokens: list[_Token], reserved: frozenset[str],
                 nombres: frozenset[str] = frozenset()):
        self.tokens = tokens
        self.pos = 0
        self.reserved = reserved
        #: declared multi-letter variable names, never split into products
        self.nombres = nombres
        # inside a call's argument list, ',' separates arguments (never a decimal)
        self.in_args = False

    # -- token helpers
    def peek(self) -> _Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> _Token | None:
        tok = self.peek()
        self.pos += 1
        return tok

    def at_op(self, *ops: str) -> bool:
        tok = self.peek()
        return tok is not None and tok.kind == "op" and tok.value in ops

    def at_name(self, *names: str) -> bool:
        tok = self.peek()
        return tok is not None and tok.kind == "name" and tok.value in names

    def expect_op(self, op: str, what: str) -> _Token:
        tok = self.take()
        if tok is None or tok.kind != "op" or tok.value != op:
            where = "al final de la expresión" if tok is None else f"en la posición {tok.pos + 1}"
            raise invalid("PARSE_ERROR", f"falta «{op}» {what} ({where})")
        return tok

    # -- grammar
    def expression(self, depth: int) -> Expr:
        if depth > MAX_DEPTH:
            raise invalid("EXPRESSION_LIMIT", f"anidamiento mayor que {MAX_DEPTH}")
        node = self.additive(depth)
        if self.at_op("="):
            tok = self.take()
            assert tok is not None
            raise invalid(
                "PARSE_ERROR",
                f"una igualdad no es una expresión (posición {tok.pos + 1}); "
                "usa la calculadora de ecuaciones",
            )
        return node

    def additive(self, depth: int) -> Expr:
        node = self.multiplicative(depth)
        while self.at_op("+", "-"):
            op = self.take().value
            rhs = self.multiplicative(depth)
            node = Add(node, rhs) if op == "+" else Sub(node, rhs)
        return node

    def multiplicative(self, depth: int) -> Expr:
        node = self.unary(depth)
        while True:
            if self.at_op("*", "/"):
                op = self.take().value
                rhs = self.unary(depth)
                node = Mul(node, rhs) if op == "*" else Div(node, rhs)
                continue
            # implicit products must be re-checked after each explicit one, so
            # that "(x+2)(x+3)/(x+3)" groups as ((x+2)*(x+3))/(x+3)
            stepped = self._implicit(node, depth)
            if stepped is node:
                return node
            node = stepped

    def _is_call_ahead(self) -> bool:
        nxt = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else None
        return nxt is not None and nxt.kind == "op" and nxt.value == "("

    def _implicit(self, left: Expr, depth: int) -> Expr:
        """``2x``, ``3pi``, ``2sin(x)``, ``(x+1)(x-1)``, ``xy``.

        A function name not followed by ``(`` ends the product, so a typo like
        ``2 sin x`` is reported instead of silently becoming ``2*sen(x)``.
        """
        while True:
            tok = self.peek()
            if tok is None:
                return left
            if tok.kind == "op" and tok.value == "(":
                right = self.unary(depth + 1)
            elif tok.kind == "name":
                # a reserved word that is not being called is pi, e or i; either
                # way it is a factor, so the product continues
                right = self.unary(depth + 1)
            else:
                return left
            if depth > MAX_DEPTH:
                raise invalid("EXPRESSION_LIMIT", f"anidamiento mayor que {MAX_DEPTH}")
            left = Mul(left, right)

    def unary(self, depth: int) -> Expr:
        if self.at_op("-"):
            self.take()
            return Neg(self.unary(depth + 1))
        if self.at_op("+"):
            self.take()
            return self.unary(depth + 1)
        return self.power(depth)

    def power(self, depth: int) -> Expr:
        inicio = self.peek()
        base = self.primary(depth)
        if self.at_op("^", "**") and inicio is not None and inicio.kind == "name" and isinstance(base, Mul):
            self.take()                                     # xy^2 es x·y², no (x·y)²: el exponente es de la última letra
            return Mul(base.left, _make_pow(base.right, self.unary(depth + 1)))
        if self.at_op("^", "**"):
            self.take()
            exponent = self.unary(depth + 1)  # right-associative
            return _make_pow(base, exponent)
        return base

    def primary(self, depth: int) -> Expr:
        tok = self.take()
        if tok is None:
            raise invalid("PARSE_ERROR",
                          "la expresión termina antes de tiempo, donde se esperaba un valor")
        if tok.kind == "num":
            return self._number(tok)
        if tok.kind == "name":
            return self._name(tok, depth)
        if tok.value == "(":
            node = self.expression(depth + 1)
            self.expect_op(")", "al cerrar el paréntesis")
            return node
        raise invalid("PARSE_ERROR", f"no se esperaba {tok.value!r} en la posición {tok.pos + 1}")

    def _name(self, tok: _Token, depth: int) -> Expr:
        name = tok.value
        if name == "j":
            return I  # engineering spelling of the imaginary unit
        if name in ("pi",):
            return PI
        if name in ("e", "i"):
            return Const(name)
        if name in ("gamma", "euler_gamma") and not self.at_op("("):
            return Const("gamma")
        if name in _SPELLING_TO_NAME:
            return self._call(_SPELLING_TO_NAME[name], self._args(tok, depth), depth)
        if self.at_op("(") and not self._letra_por_parentesis(name):
            raise invalid(
                "PARSE_ERROR",
                f"«{name}» no es una función conocida (posición {tok.pos + 1}; "
                f"disponibles: {', '.join(sorted(_SPELLING_TO_NAME))})",
            )
        if len(name) > 32:
            raise invalid("PARSE_ERROR", f"nombre de variable demasiado largo en la posición {tok.pos + 1}")
        if name in _GRIEGAS and name not in self.nombres:   # tau es τ, y no t·a·u
            return Sym(_GRIEGAS[name])
        producto = None if name in self.nombres else _split_letters(name)
        return producto if producto is not None else Sym(name)

    def _letra_por_parentesis(self, name: str) -> bool:
        """``x(x+1)``, ``2n(n-1)``: la misma letra dentro, con una cuenta, es un producto; ``f(x)`` o ``x(t+1)`` no se adivinan."""
        nivel, dentro = 0, []
        for t in self.tokens[self.pos:]:
            nivel += {"(": 1, ")": -1}.get(t.value, 0) if t.kind == "op" else 0
            dentro.append(t)
            if not nivel:
                break
        if any(t.kind == "op" and t.value in "+-" for t in dentro) and not any(t.value == "," for t in dentro):
            letras = {c for t in dentro if t.kind == "name" and t.value not in _SPELLING_TO_NAME for c in ("y" if re.fullmatch(r"Y\d+__", t.value) else t.value) if c.isalpha()}       # Y0__ es la y de una ecuación diferencial
            if letras and (name in _DATOS and letras <= _DATOS | {"x", "y"} or name in ("x", "y") and letras <= _DATOS or name in ("A", "K") and letras <= _DATOS | {"x", "y", "t", "T", "ω"}):       # a(b+c), k(x+1), x(a+b)
                return True
        if len(name) > 3 or not name.isalpha() or name in self.nombres:      # ab(a+b) también; con más letras parece una palabra
            return False
        return any(t.kind == "name" and any(c in t.value for c in name) and t.value not in _SPELLING_TO_NAME for t in dentro) and any(t.kind == "op" and t.value not in "()," for t in dentro) and not any(t.value == "," for t in dentro)

    def _args(self, tok: _Token, depth: int) -> list[Expr]:
        if not self.at_op("("):
            # «sen x», «ln x», «sen x^2», «2 sen x»: el argumento es la potencia que sigue
            if self.peek() is None:
                raise invalid("PARSE_ERROR", f"falta el argumento de «{tok.value}»")
            return [self.power(depth + 1)]
        self.expect_op("(", f"después de «{tok.value}»")
        outer, self.in_args = self.in_args, True
        try:
            args = [self.expression(depth + 1)]
            while self.at_op(","):
                self.take()
                if len(args) >= MAX_CALL_ARGS:
                    raise invalid("EXPRESSION_LIMIT", f"más de {MAX_CALL_ARGS} argumentos")
                args.append(self.expression(depth + 1))
        finally:
            self.in_args = outer
        self.expect_op(")", f"al cerrar la llamada a «{tok.value}»")
        return args

    def _number(self, tok: _Token) -> "Num":
        """Read a number, accepting a Spanish decimal comma outside arguments.

        The comma must be glued to both sides (``0,5``), otherwise ``f(1, 2)``
        would be read as the single number ``1.2`` with a stray ``2``.
        """
        literal = tok.value
        if not self.in_args:
            nxt = self.tokens[self.pos] if self.pos < len(self.tokens) else None
            after = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else None
            if (nxt is not None and nxt.kind == "op" and nxt.value == ","
                    and nxt.pos == tok.pos + len(literal)
                    and after is not None and after.kind == "num"
                    and after.pos == nxt.pos + 1):
                self.pos += 2
                literal = f"{literal},{after.value}"
        return _number(literal)

    def _call(self, name: str, args: list[Expr], depth: int) -> Expr:
        if name == "root":
            if len(args) == 1:
                return Root(2, args[0])                       # raiz(x), sin índice, es la cuadrada
            if len(args) != 2:
                raise invalid("PARSE_ERROR", "raiz(x, n) necesita 1 o 2 argumentos")
            degree = exact_integer(args[1])
            if degree is None or not 1 <= degree <= MAX_ROOT_DEGREE:
                raise invalid(
                    "PARSE_ERROR",
                    f"el índice de la raíz debe ser un entero entre 1 y "
                    f"{MAX_ROOT_DEGREE} (posición {self.pos + 1})",
                )
            return Root(degree, args[0])
        if name == "sqrt":
            return Root(2, args[0])
        if name == "cbrt":
            if len(args) != 1:
                raise invalid("PARSE_ERROR", "«cbrt» necesita 1 argumento")
            return Root(3, args[0])
        if name == "raizsuma":
            if len(args) != 3 or not isinstance(args[1], Sym):
                raise invalid("PARSE_ERROR", "raizsuma(polinomio, variable, cuerpo)")
            return RootSum(args[0], args[1].name, args[2])
        if name == "raizpol":
            k = exact_integer(args[2]) if len(args) == 3 else None
            if len(args) != 3 or not isinstance(args[1], Sym) or k is None or k < 1:
                raise invalid("PARSE_ERROR", "raizpol(polinomio, variable, k) con k ≥ 1")
            return RealRoot(args[0], args[1].name, k)
        if name == "log" and len(args) == 1:
            # log(x) con un argumento: logaritmo neperiano (convenio de los textos de
            # cálculo universitarios en castellano); log10(x) y log(b, x) siguen igual
            return Call("ln", tuple(args))
        arity = _FUNCTIONS[name][1]
        if arity is not None and len(args) != arity:
            raise invalid("PARSE_ERROR", f"«{name}» necesita {arity} argumento(s), recibió {len(args)}")
        return Call(name, tuple(args))


def _number(literal: str) -> Num:
    return Num(Fraction(literal.replace(",", ".")))


#: las que se escriben con su nombre; xi y nu no están: pueden ser x·i y n·u
_GRIEGAS = {"alpha": "α", "alfa": "α", "beta": "β", "delta": "δ", "epsilon": "ε", "eta": "η", "theta": "θ", "kappa": "κ", "lambda": "λ", "mu": "μ", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "psi": "ψ", "omega": "ω"}


def _split_letters(name: str) -> Expr | None:
    """``xy`` -> ``x*y``; ``x1`` and ``t_0`` stay whole (``x1y1`` y ``v0t`` ya llegan separados por ``funciones_pegadas``).

    Splitting applies only to a run of plain letters longer than one. A digit or
    an underscore marks an indexed variable (``x1``, ``t_0``), which must not be
    torn apart into a product — and a reserved name (``pi``, ``sen``) never
    reaches here, because the parser resolves those first.
    """
    if len(name) < 2 or not name.isalpha() or not name.isascii():
        return None
    partes = [_CONSTANTES.get(p) or Sym(p) for p in re.findall("pi|[A-Za-z]", name)]     # 2pir es 2·π·r; xe^x es x·e^x
    node: Expr = partes[0]
    for p in partes[1:]:
        node = Mul(node, p)
    return node


_CONSTANTES = {"pi": PI, "e": Const("e"), "i": Const("i"), "j": I}




def _make_pow(base: Expr, exponent: Expr) -> Expr:
    """``x^(1/2)`` is stored as an exact root, so ``sqrt(x)^2`` is exactly ``x``.

    The exponent is read as a *value* (``1/3`` parses as a ``Div``), and a
    negative base is left as a power: ``(-8)^(1/3)`` is a real root but not a
    ``Root`` node, and pretending otherwise would hide the sign case (§5.4).
    """
    if not isinstance(exponent, Num):
        value = exact_value(exponent)
        if value is None:
            return Pow(base, exponent)
        exponent = Num(value)
    if exponent.value.denominator > 1:
        degree = exponent.value.denominator
        numerador = exponent.value.numerator
        if 2 <= degree <= MAX_ROOT_DEGREE:
            whole = exact_value(base)
            if whole is None or whole > 0:
                entero, resto = divmod(numerador, degree)
                if resto == 0:
                    return Pow(base, Num(Fraction(entero)))
                if resto == 1:
                    # x^(3/2) is x·√x and NOT x^3·√x: the integer part goes
                    # BELOW the root and not above it. Getting that backwards gave
                    # x^(7/2), and the derivative of the primitive of √x came out
                    # 35 times too big — an answer that looked fine and was not.
                    raiz = Root(degree, base)
                    return raiz if entero == 0 else Mul(Pow(base, Num(Fraction(entero))), raiz)
                if degree % 2 == 1:
                    # an ODD root is real for every base: x^(2/3) is (∛x)², and left
                    # as a power it evaluated on the complex branch for x < 0 while
                    # x^(1/3) was already the real root (found 2026-10-06)
                    return Pow(Root(degree, base), Num(Fraction(numerador)))
                return Pow(base, exponent)
    return Pow(base, exponent)


# ---------------------------------------------------------------------------
# public parsing entry points
# ---------------------------------------------------------------------------

#: calculus objects that are *stated* rather than computed (§5.1)
STATEMENTS = ("integral", "int", "limite", "limit", "suma", "sum", "derivada", "diff")


_SUPER = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6",
          "⁷": "7", "⁸": "8", "⁹": "9", "⁻": "-"}
_SIMBOLOS = {"π": " pi ", "γ": "gamma", "·": "*", "⋅": "*", "×": "*", "÷": "/", "−": "-", "–": "-",
             "∞": "oo", "\u00a0": " ", "ℯ": "e"}


def normaliza_entrada(texto: str) -> str:
    """La escritura de la pizarra a la del parser: π, ·, ×, ÷, el menos tipográfico,
    superíndices (x² → x^(2)), raíz (√x, √(…)), barras de valor absoluto |…| y
    llaves/corchetes como paréntesis."""
    for a, b in _SIMBOLOS.items():
        texto = texto.replace(a, b)
    texto = texto.replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    texto = re.sub(r"(?<![A-Za-z])log_?\(?([0-9]+|[a-z])\)?\s*\((?=[^()]*(?:\([^()]*\)[^()]*)*\))", lambda m: f"log({m[1]}, " if "_" in m[0] else m[0], texto)      # log_3(x)
    # superíndices
    out, i = [], 0
    while i < len(texto):
        if texto[i] in _SUPER:
            j = i
            while j < len(texto) and texto[j] in _SUPER:
                j += 1
            out.append("^(" + "".join(_SUPER[c] for c in texto[i:j]) + ")")
            i = j
        else:
            out.append(texto[i])
            i += 1
    texto = "".join(out)
    # raíces: ∛ y ∜ también
    for simbolo, indice in (("√", None), ("∛", 3), ("∜", 4)):
        while simbolo in texto:
            k = texto.index(simbolo)
            resto = texto[k + 1:].lstrip()
            if resto.startswith("("):
                nivel, j = 0, 0
                for j, c in enumerate(resto):
                    nivel += {"(": 1, ")": -1}.get(c, 0)
                    if nivel == 0:
                        break
                arg, cola = resto[1:j], resto[j + 1:]
            else:
                m = re.match(r"[A-Za-z0-9_.]+", resto)
                if not m:
                    raise invalid("PARSE_ERROR", f"«{simbolo}» sin radicando")
                arg, cola = m.group(0), resto[m.end():]
                if re.fullmatch(r"[0-9.]+i", arg):       # √3i es √3·i: la unidad imaginaria no va dentro, como pi en √2π
                    arg, cola = arg[:-1], "*i" + cola
            pref = f"sqrt({arg})" if indice is None else f"raiz({arg}, {indice})"
            texto = texto[:k] + pref + cola
    # n! → factorial(n): número, nombre o paréntesis seguido de «!» (no «!=»)
    while re.search(r"(\b[0-9A-Za-z_]+|\))!(?!=)", texto):
        m = re.search(r"(\b[0-9A-Za-z_]+|\))!(?!=)", texto)
        fin = m.end() - 1
        if texto[m.start():fin].endswith(")"):
            nivel, j = 0, fin - 1
            while j >= 0:
                nivel += {")": 1, "(": -1}.get(texto[j], 0)
                if nivel == 0:
                    break
                j -= 1
            # incluye el nombre de función delante del paréntesis, si lo hay
            k = j
            while k > 0 and (texto[k - 1].isalnum() or texto[k - 1] == "_"):
                k -= 1
            texto = texto[:k] + "factorial(" + texto[k:fin] + ")" + texto[fin + 1:]
        else:
            texto = texto[:m.start()] + f"factorial({texto[m.start():fin]})" + texto[fin + 1:]
    # |…| → abs(…): una barra abre si lo anterior es inicio, operador o «(»
    if "|" in texto:
        out, pila = [], []
        for k, c in enumerate(texto):
            if c != "|":
                out.append(c)
                continue
            previo = "".join(out).rstrip()
            abre = not previo or previo[-1] in "+-*/^(,=" or not pila
            if abre:
                funcion = bool(re.search(r"(ln|log|exp|sqrt|sen|sin|cos|tan|tg)$", previo))      # ln|x| es ln(|x|)
                letras = re.search(r"[A-Za-z]+$", previo)                       # a|t| es a·|t|; en ln|x| no
                if letras and not any(letras[0].endswith(f) for f in _SPELLING_TO_NAME):
                    out.append("*")
                out.append("(abs(" if funcion else "abs(")
                pila.append(funcion)
            else:
                out.append("))" if pila.pop() else ")")
        if pila:
            raise invalid("PARSE_ERROR", "barras de valor absoluto sin cerrar")
        texto = "".join(out)
    return texto


@functools.lru_cache(maxsize=8192)
def _parse_cacheada(source: str, reserved: frozenset[str], nombres: frozenset[str]) -> Expr:
    """Parse a formula typed by the student into an exact multivariate ``Expr``.

    ``reserved`` optionally removes names from the constant/function set so a
    variable may be called ``i`` or ``e`` (``reserved=...`` is *added* to).
    ``nombres`` declares multi-letter variables (``Lb``, ``m1``, ``Vcc``) that must
    stay whole instead of reading as the implicit product ``L·b``.
    """
    if not isinstance(source, str) or not source.strip():
        raise invalid("PARSE_ERROR", "expresión vacía")
    if len(source) > MAX_SOURCE:
        raise invalid("EXPRESSION_LIMIT", f"expresión de más de {MAX_SOURCE} caracteres")
    keep = reserved
    source = normaliza_entrada(source)
    tokens = funciones_pegadas.separa(_tokenize(source), nombres | keep, lambda v, p: _Token("op", v, p), lambda v, p: _Token("num", v, p))
    parser = _Parser(tokens, _RESERVED - keep, frozenset(nombres or ()))
    node = parser.expression(0)
    if parser.pos != len(parser.tokens):
        tok = parser.peek()
        assert tok is not None
        raise invalid("PARSE_ERROR", f"sobra {tok.value!r} en la posición {tok.pos + 1}")
    return node


def parse(source: str, *, reserved: frozenset[str] | None = None,
          nombres: frozenset[str] | set[str] | None = None) -> Expr:
    return _parse_cacheada(source, frozenset(reserved) if reserved else frozenset(), frozenset(nombres or ()))


def parse_calculus(source: str) -> Expr:
    """Parse a *stated* calculus object into its first-class node.

    Accepted forms, as §5.1 writes them::

        int(x^2*sin(x), x, 0, pi)      integral(f, x) | integral(f, x, a, b)
        limite(sin(x)/x, x, 0)        limite(f, x, a, '+') | limite(f, x, a, '-')
        suma(k^2, k, 1, n)             derivada(x^3, x) | derivada(x^3, x, 2)
    """
    if not isinstance(source, str) or not source.strip():
        raise invalid("PARSE_ERROR", "expresión vacía")
    if len(source) > MAX_SOURCE:
        raise invalid("EXPRESSION_LIMIT", f"expresión de más de {MAX_SOURCE} caracteres")
    head, _, rest = source.partition("(")
    name = head.strip().lower()
    if name not in STATEMENTS:
        raise invalid(
            "PARSE_ERROR",
            f"objeto de cálculo desconocido {name!r} (disponibles: integral, limite, suma, derivada)",
        )
    if not rest.endswith(")"):
        raise invalid("PARSE_ERROR", f"falta el paréntesis de cierre de «{name}»")
    args = _split_args(rest[:-1])
    if len(args) < 2:
        raise invalid("PARSE_ERROR", f"«{name}» necesita al menos el integrando y la variable")
    integrand = parse(args[0])
    var = args[1].strip()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        raise invalid("PARSE_ERROR", f"«{var}» no es un nombre de variable válido")
    if name in ("integral", "int"):
        if len(args) == 2:
            return Integral(integrand, var)
        if len(args) == 4:
            return Integral(integrand, var, parse(args[2]), parse(args[3]))
        raise invalid("PARSE_ERROR", "integral(f, x) o integral(f, x, a, b)")
    if name in ("derivada", "diff"):
        if len(args) == 2:
            return Derivative(integrand, var)
        if len(args) == 3 and exact_integer(parse(args[2])) is not None:
            return Derivative(integrand, var, exact_integer(parse(args[2])))
        raise invalid("PARSE_ERROR", "derivada(f, x) o derivada(f, x, n)")
    if name == "suma" or name == "sum":
        if len(args) != 4:
            raise invalid("PARSE_ERROR", "suma(f, x, a, b)")
        alto = args[3].strip()
        return Sum(integrand, var, parse(args[2]),
                   Const("oo") if alto in ("oo", "+oo", "∞", "inf") else parse(alto))
    # limite(f, x, a) or limite(f, x, a, '+')
    side = ""
    if len(args) == 4:
        side = args[3].strip().strip("'\"")
        if side not in ("", "+", "-"):
            raise invalid("PARSE_ERROR", "el lado del límite debe ser «+» o «-»")
    elif len(args) != 3:
        raise invalid("PARSE_ERROR", "limite(f, x, a) o limite(f, x, a, '+')")
    return Limit(integrand, var, parse(args[2]), side)


def _split_args(body: str) -> list[str]:
    """Split on top-level commas, keeping nested parentheses intact."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(body):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise invalid("PARSE_ERROR", "paréntesis desbalanceado")
        elif ch == "," and depth == 0:
            out.append(body[start:i])
            start = i + 1
    out.append(body[start:])
    if depth != 0:
        raise invalid("PARSE_ERROR", "paréntesis desbalanceado")
    return [a.strip() for a in out]
