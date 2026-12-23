# SPDX-License-Identifier: MIT
"""Parser/evaluador de expresiones de señal (SS-1).

Tema: leer expresiones tipo curso SST — sumas/productos de bases
δ, u, p_L, Λ_L (tri), sinc, exp, cos, sin, diente (tooth_L) con
desplazamientos, escalados por argumento afín y potencias base^arg —
en discreto (variable n) o continuo (variable t), y evaluarlas sobre
una rejilla devolviendo un ``Signal`` del dominio.

Gramática (nivel de precedencia suma < producto < potencia):
  expr    := term (('+'|'-') term)*
  term    := factor (('*'|' ') factor)*        (multiplicacion implicita por espacio)
  factor  := ('+'|'-')factor | '(' expr ')' | NUMBER ('^' exponent)?
           | NAME ('_' NUMBER)? ('(' affine ')' | '[' affine ']')
           | '(' expr ')' '^' exponent
  exponent:= '(' affine ')' | VAR | NUMBER
  affine  := [coef] VAR [('+'|'-') NUMBER] | NUMBER
Bases puntuales (argumento z): delta, u/step, p_L (1 en [0,L)),
tri_L/triangulo (1-|z|/L en [0,L)), tooth_L ((1-z/L) en [0,L), como
library.tooth_n), sinc, exp, cos, sin. Subíndice por defecto L=1.
La variable (n o t) se infiere de la expresión; las constantes numéricas
pueden ir con notación científica y multiplicación implícita (2n, 2cos(n)).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry

_TOKEN_RE = re.compile(
    r"(?P<num>\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op>[+\-*/^()\[\]_])"
)


@dataclass(frozen=True)
class SignalExpressionResult:
    """Resultado de evaluar una expresión de señal sobre una rejilla."""

    signal: Signal
    expression: str
    variable: str
    basis_used: Tuple[str, ...]


def _tokenize(text: str) -> List[Tuple[str, str]]:
    tokens: List[Tuple[str, str]] = []
    pos = 0
    text = text.replace(" ", "")
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise SignalsError(SignalsStatus.INVALID, f"Caracter no reconocido en la expresion: {text[pos:pos+16]!r}")
        kind = m.lastgroup or "op"
        tokens.append((kind, m.group()))
        pos = m.end()
    tokens.append(("end", ""))
    return tokens


class _Parser:
    def __init__(self, tokens: List[Tuple[str, str]], text: str):
        self.tokens = tokens
        self.pos = 0
        self.text = text
        self.basis_used: List[str] = []
        self.variable: Optional[str] = None

    def _peek(self) -> Tuple[str, str]:
        return self.tokens[self.pos]

    def _next(self) -> Tuple[str, str]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, value: str) -> None:
        kind, val = self._next()
        if val != value:
            raise SignalsError(SignalsStatus.INVALID, f"Se esperaba {value!r} en la expresion: {self.text!r}")

    # expr := term (('+'|'-') term)*
    def parse_expr(self):
        node = self.parse_term()
        while self._peek()[1] in ("+", "-"):
            op = self._next()[1]
            rhs = self.parse_term()
            node = ("add" if op == "+" else "sub", node, rhs)
        return node

    def parse_term(self):
        node = self.parse_factor()
        while True:
            kind, val = self._peek()
            if val == "*":
                self._next()
                rhs = self.parse_factor()
                node = ("mul", node, rhs)
            elif kind in ("num", "name") or val == "(":
                # Multiplicacion implicita: 2n, 2cos(n), )( calculo
                rhs = self.parse_factor()
                node = ("mul", node, rhs)
            else:
                break
        return node

    def parse_factor(self):
        kind, val = self._peek()
        if val in ("+", "-"):
            self._next()
            inner = self.parse_factor()
            return ("neg", inner) if val == "-" else inner
        if val == "(":
            self._next()
            inner = self.parse_expr()
            self._expect(")")
            node = inner
            # Potencia sobre parentesis: (expr)^affine
            if self._peek()[1] == "^":
                self._next()
                exp_node = self._parse_exponent()
                node = ("pow", node, exp_node)
            return node
        if kind == "num":
            self._next()
            base = float(val)
            node: object = ("const", base)
            if self._peek()[1] == "^":
                self._next()
                exp_node = self._parse_exponent()
                node = ("pow", node, exp_node)
            return node
        if kind == "name":
            return self._parse_basis_or_var()
        raise SignalsError(SignalsStatus.INVALID, f"Factor inesperado en la expresion: {val!r} en {self.text!r}")

    def _parse_exponent(self):
        # exponente: '(' affine ')' | VAR | NUMBER
        kind, val = self._peek()
        if val == "(":
            self._next()
            node = self.parse_expr()
            self._expect(")")
            return node
        if kind == "num":
            self._next()
            return ("const", float(val))
        if kind == "name" and val in ("n", "t"):
            self._next()
            self._set_var(val)
            return ("var",)
        raise SignalsError(SignalsStatus.INVALID, "Exponente no soportado (usa (afine), n o un numero)")

    def _set_var(self, v: str) -> None:
        if self.variable is None:
            self.variable = v
        elif self.variable != v:
            raise SignalsError(SignalsStatus.INVALID, f"Mezcla de variables {self.variable!r} y {v!r} en la expresion")

    def _parse_basis_or_var(self):
        _kind, name = self._next()
        # Subindice fusionado en el token: p_4, tri_8, tooth_10
        _m_sub = re.fullmatch(r'([A-Za-z]+)_(\d+(?:\.\d+)?)', name)
        _sub_from_name: Optional[float] = None
        if _m_sub:
            name = _m_sub.group(1)
            _sub_from_name = float(_m_sub.group(2))
        if name in ("n", "t") and self._peek()[1] not in ("(", "["):
            self._set_var(name)
            return ("var",)
        # Subscript _L (separado o fusionado en el token)
        subscript: Optional[float] = _sub_from_name
        if self._peek()[1] == "_":
            self._next()
            k2, v2 = self._next()
            if k2 != "num":
                raise SignalsError(SignalsStatus.INVALID, "Subindice debe ser numerico (p_L, tri_L, tooth_L)")
            subscript = float(v2)
        if self._peek()[1] not in ("(", "["):
            raise SignalsError(SignalsStatus.INVALID, f"La base {name!r} necesita argumento entre () o []")
        open_tok = self._next()[1]
        close_tok = ")" if open_tok == "(" else "]"
        arg = self.parse_expr()
        self._expect(close_tok)
        self.basis_used.append(name)
        node: object = ("basis", name, subscript, arg)
        if self._peek()[1] == "^":
            self._next()
            node = ("pow", node, self._parse_exponent())
        return node


def _eval_node(node, z: float) -> float:
    kind = node[0]
    if kind == "const":
        return float(node[1])
    if kind == "var":
        return float(z)
    if kind == "neg":
        return -_eval_node(node[1], z)
    if kind == "add":
        return _eval_node(node[1], z) + _eval_node(node[2], z)
    if kind == "sub":
        return _eval_node(node[1], z) - _eval_node(node[2], z)
    if kind == "mul":
        return _eval_node(node[1], z) * _eval_node(node[2], z)
    if kind == "pow":
        return _eval_node(node[1], z) ** _eval_node(node[2], z)
    if kind == "basis":
        _k, name, subscript, arg_node = node
        a = _eval_node(arg_node, z)
        return _basis_value(name, subscript, a)
    raise SignalsError(SignalsStatus.INVALID, f"Nodo de expresion desconocido: {kind!r}")


def _basis_value(name: str, subscript: Optional[float], a: float) -> float:
    lname = name.lower()
    if lname == "delta":
        return 1.0 if a == 0.0 else 0.0
    if lname in ("u", "step", "escalon"):
        return 1.0 if a >= 0.0 else 0.0
    if lname in ("p", "rect"):
        width = subscript if subscript is not None else 1.0
        return 1.0 if 0.0 <= a < width else 0.0
    if lname in ("tri", "triangulo", "lambda", "lam"):
        width = subscript if subscript is not None else 1.0
        return max(0.0, 1.0 - abs(a) / width) if width > 0 else 0.0
    if lname == "tooth":
        width = subscript if subscript is not None else 1.0
        return (1.0 - a / width) if 0.0 <= a < width else 0.0
    if lname == "sinc":
        return 1.0 if a == 0.0 else math.sin(math.pi * a) / (math.pi * a)
    if lname == "exp":
        return math.exp(a)
    if lname == "cos":
        return math.cos(a)
    if lname == "sin":
        return math.sin(a)
    raise SignalsError(SignalsStatus.INVALID, f"Base de señal desconocida: {name!r} (usa delta, u, p_L, tri_L, tooth_L, sinc, exp, cos, sin)")


def compile_signal_expression(text: str) -> Tuple[Callable[[float], float], str, Tuple[str, ...]]:
    """Compila una expresión a una función puntual f(z) -> valor.

    Devuelve (funcion, variable, bases_usadas). La variable es 'n'
    (discreta) o 't' (continua); si la expresión no la usa, 'n'.
    """
    if not isinstance(text, str) or not text.strip():
        raise SignalsError(SignalsStatus.EMPTY, "Expresion vacia")
    parser = _Parser(_tokenize(text), text)
    node = parser.parse_expr()
    if parser._peek()[0] != "end":
        raise SignalsError(SignalsStatus.INVALID, f"Sobran tokens en la expresion: {text!r}")
    variable = parser.variable or "n"
    basis = tuple(sorted(set(parser.basis_used)))
    return (lambda z: _eval_node(node, float(z))), variable, basis


@engine_entry
def evaluate_signal_expression(text: str, n_start: int = -20, n_end: int = 20) -> SignalExpressionResult:
    """Evalua una expresión discreta sobre la rejilla n_start..n_end."""
    fn, variable, basis = compile_signal_expression(text)
    if variable != "n":
        raise SignalsError(SignalsStatus.INVALID, "Para expresiones en t usa evaluate_continuous_expression")
    if n_end < n_start:
        raise SignalsError(SignalsStatus.INVALID, "Rango n invalido")
    points = list(range(n_start, n_end + 1))
    values = tuple(fn(float(n)) for n in points)
    sig = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=float(n_start), step=1.0, count=len(points), unit="samples"),
        values=values,
        fm=None,
        name="expr",
    )
    return SignalExpressionResult(signal=sig, expression=text, variable=variable, basis_used=basis)


def evaluate_continuous_expression(text: str, t_points: Sequence[float]) -> SignalExpressionResult:
    """Evalúa una expresión continua en t sobre los puntos dados (paso uniforme)."""
    require_finite("evaluate_continuous_expression", locals())
    fn, variable, basis = compile_signal_expression(text)
    pts = [float(t) for t in t_points]
    if len(pts) < 2:
        raise SignalsError(SignalsStatus.INVALID, "Se necesitan al menos 2 puntos t")
    step = pts[1] - pts[0]
    if step <= 0 or any(abs((pts[i + 1] - pts[i]) - step) > 1e-12 * (1.0 + abs(step)) for i in range(len(pts) - 1)):
        raise SignalsError(SignalsStatus.INVALID, "Los puntos t deben ser equiespaciados crecientes")
    values = tuple(fn(t) for t in pts)
    sig = Signal(
        kind=SignalKind.ANALOG_MODEL,
        axis=Axis(origin=pts[0], step=step, count=len(pts), unit="s"),
        values=values,
        fm=1.0 / step,
        name="expr_cont",
    )
    return SignalExpressionResult(signal=sig, expression=text, variable=variable, basis_used=basis)