# SPDX-License-Identifier: MIT
"""Fase 2 (pasos LaTeX), tanda MathLab-A: LaTeX de una expresión ``mvexpr`` para KaTeX.

Sustituye al antiguo estilo ``"latex"`` de ``mvexpr._print``, que no tenía
llamadores y producía LaTeX que KaTeX rechaza o lee mal: ``\\arcsen`` no existe,
``\\lfloor(x)`` queda sin cerrar, y escribía ``*`` y ``/`` en lugar de producto
y ``\\frac``.

Convenciones
------------

- **Notación castellana**, la misma que ``mvexpr.pretty``: sen, tg no (se deja
  ``\\tan``, como en ``pretty``), cotg, cosec, arcsen, senh, arcsenh… Lo que
  tiene comando propio en LaTeX y coincide con esa notación (``\\cos``,
  ``\\tan``, ``\\ln``, ``\\arctan``…) usa el comando; lo demás va con
  ``\\operatorname``.
- Constantes en redonda: ``\\pi``, ``\\mathrm{e}``, ``\\mathrm{i}``, ``\\gamma``, ``\\infty``.
- Cociente con ``\\frac``. Producto por yuxtaposición (``2 x``, ``x \\sin(x)``)
  salvo que el segundo factor empiece por cifra, por signo o por ``\\frac``, en
  cuyo caso va ``\\cdot``: ``2 \\cdot 3`` y ``2 \\cdot \\frac{1}{3}`` no se pueden
  confundir con 23 ni con el número mixto 2⅓.
- Los paréntesis se ponen solo donde la precedencia los exige, siempre con
  ``\\left( … \\right)``.
- ``log(b, x)`` es el logaritmo en base ``b`` de ``x`` (orden de ``mvexpr``):
  ``\\log_{b}\\left(x\\right)``.

Qué no hace
-----------

- No simplifica ni reordena: escribe el árbol que recibe. Que el LaTeX
  signifique lo mismo que el árbol se comprueba en
  ``tests/test_mathlab_latex_expr.py`` con un oráculo independiente
  (``sympy.parsing.latex`` con antlr, más evaluación numérica).
- Si el resultado supera ``MAX_LATEX`` caracteres, lanza ``EXPRESSION_LIMIT``:
  un paso con una fórmula enorme se queda sin LaTeX (y cuenta como no migrado)
  antes que llevar un documento que la vista no puede mostrar.

Spec: MATH_LAB Fase 2 (MathLab-A), LaTeX de expresiones (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: latex, latex_o_vacio, de_texto, une, integral_igual, paso.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_parser

#: igual que ``trace.MAX_FIELD``: el LaTeX viaja en un campo de la traza
MAX_LATEX = 3000

#: funciones con comando propio de LaTeX que coincide con la notación de la app
_COMANDO = {
    "cos": r"\cos", "tan": r"\tan", "sec": r"\sec", "cosh": r"\cosh", "tanh": r"\tanh",
    "acos": r"\arccos", "atan": r"\arctan", "exp": r"\exp", "ln": r"\ln",
}
#: funciones escritas con \operatorname, con su nombre castellano
_OPERADOR = {
    "sin": "sen", "cot": "cotg", "csc": "cosec", "asin": "arcsen", "sinh": "senh",
    "coth": "cotgh", "sech": "sech", "csch": "csch", "asinh": "arcsenh",
    "acosh": "arccosh", "atanh": "arctanh", "sign": "sgn", "erf": "erf", "erfi": "erfi",
    "Si": "Si", "Ci": "Ci", "Ei": "Ei", "FresnelS": "S", "FresnelC": "C",
    "W": "W", "heaviside": "H", "gcd": "mcd", "lcm": "mcm",
}
#: las que admiten la potencia sobre el nombre: sen²(x)
_POTENCIA_SOBRE_NOMBRE = {"sin", "cos", "tan", "cot", "sec", "csc",
                          "sinh", "cosh", "tanh", "coth", "sech", "csch"}

_GRIEGAS = {
    "alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta", "theta",
    "vartheta", "iota", "kappa", "lambda", "mu", "nu", "xi", "rho", "sigma", "tau",
    "upsilon", "phi", "varphi", "chi", "psi", "omega",
    "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma", "Phi", "Psi", "Omega",
}
_IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")

# precedencias propias del LaTeX (no las de ``mvexpr``: aquí el cociente es \frac,
# que no necesita paréntesis, y el límite o la suma no tienen cierre)
_SUMA, _PRODUCTO, _NEGACION, _POTENCIA, _ATOMO = 1, 2, 3, 4, 5


#: ω escrita con su signo es \\omega
_SIGNOS = dict(zip("αβγδεζηθικλμνξπρστυφχψωΔΘΛΞΣΦΨΩ", "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon varphi chi psi omega Delta Theta Lambda Xi Sigma Phi Psi Omega".split(), strict=True))


def _ident(nombre: str) -> str:
    if nombre[:1] in _SIGNOS and (nombre[1:].isdigit() or len(nombre) == 1):
        return "\\" + _SIGNOS[nombre[0]] + (f"_{{{nombre[1:]}}}" if nombre[1:] else "")
    if nombre in _GRIEGAS:
        return "\\" + nombre
    if not _IDENT.match(nombre):
        # mvexpr no produce estos nombres; si llegan, se escriben como texto
        # escapado y no como órdenes LaTeX
        return r"\mathrm{" + re.sub(r"[^A-Za-z0-9]", "?", nombre) + "}"
    if len(nombre) == 1:
        return nombre
    m = re.match(r"^([A-Za-z])([0-9]+)$", nombre)
    if m:  # x1 -> x_{1}
        return f"{m.group(1)}_{{{m.group(2)}}}"
    return r"\mathit{" + nombre + "}"


def _simbolo(nombre: str) -> str:
    if nombre.isdigit():
        return nombre
    if "_" in nombre:
        cabeza, _, sub = nombre.partition("_")
        if cabeza and sub:
            return f"{_ident(cabeza)}_{{{_simbolo(sub)}}}"
    return _ident(nombre)


def _numero(v: Fraction) -> str:
    if v.denominator == 1:
        return str(v.numerator)
    signo = "-" if v < 0 else ""
    return f"{signo}\\frac{{{abs(v.numerator)}}}{{{v.denominator}}}"


def _prec(e) -> int:
    if isinstance(e, (int, Fraction)):
        e = expresiones_ast.Num(Fraction(e))
    if isinstance(e, expresiones_ast.Num):
        return _NEGACION if e.value < 0 else _ATOMO
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Limit, expresiones_ast.Sum, expresiones_ast.RootSum)):
        return _SUMA
    if isinstance(e, (expresiones_ast.Mul, expresiones_ast.Integral)):
        return _PRODUCTO
    if isinstance(e, expresiones_ast.Neg):
        return _NEGACION
    if isinstance(e, expresiones_ast.Div):
        return _POTENCIA  # \frac{..}{..} es un bloque
    if isinstance(e, expresiones_ast.Pow):
        return _POTENCIA
    return _ATOMO


def _par(s: str) -> str:
    return rf"\left({s}\right)"


def _envuelve(e, minimo: int) -> str:
    s = _latex(e)
    return _par(s) if _prec(e) < minimo else s


def _empieza_con_signo(s: str) -> bool:
    return s.startswith("-")


def _base_atomica(e) -> bool:
    if isinstance(e, expresiones_ast.Num):
        return e.value.denominator == 1 and e.value >= 0
    return isinstance(e, (expresiones_ast.Sym, expresiones_ast.Const))


def _args(e: expresiones_ast.Call) -> str:
    return _par(", ".join(_latex(a) for a in e.args))


def _llamada(e: expresiones_ast.Call) -> str:
    n = e.name
    if n == "abs":
        return rf"\left|{_latex(e.args[0])}\right|"
    if n == "floor":
        return rf"\left\lfloor {_latex(e.args[0])} \right\rfloor"
    if n == "ceil":
        return rf"\left\lceil {_latex(e.args[0])} \right\rceil"
    if n == "factorial":
        a = e.args[0]
        base = _latex(a) if _base_atomica(a) else _par(_latex(a))
        return base + "!"
    if n == "binomial" and len(e.args) == 2:
        return rf"\binom{{{_latex(e.args[0])}}}{{{_latex(e.args[1])}}}"
    if n == "log" and len(e.args) == 2:
        return rf"\log_{{{_latex(e.args[0])}}}{_par(_latex(e.args[1]))}"
    if n == "log10":
        return r"\log_{10}" + _args(e)
    if n == "gamma":
        return r"\Gamma" + _args(e)
    if n == "Wm1":
        return r"\operatorname{W}_{-1}" + _args(e)
    if n == "delta":
        return r"\delta" + _args(e)
    if n in _COMANDO:
        return _COMANDO[n] + _args(e)
    nombre = _OPERADOR.get(n, n)
    if not _IDENT.match(nombre):
        nombre = re.sub(r"[^A-Za-z0-9]", "?", nombre)
    return r"\operatorname{" + nombre + "}" + _args(e)


def _nombre_funcion(e: expresiones_ast.Call) -> str:
    """La parte de la llamada sin argumentos (para sen²(x))."""
    if e.name in _COMANDO:
        return _COMANDO[e.name]
    return r"\operatorname{" + _OPERADOR.get(e.name, e.name) + "}"


def _producto(e: expresiones_ast.Mul) -> str:
    # una integral a la izquierda se cierra con dx, pero «∫ x dx y» se lee mal
    izq = _latex(e.left) if _prec(e.left) >= _PRODUCTO and not isinstance(e.left, expresiones_ast.Integral) \
        else _par(_latex(e.left))
    der_cruda = _latex(e.right)
    negativo = _prec(e.right) == _NEGACION
    der = _par(der_cruda) if _prec(e.right) < _PRODUCTO or negativo else der_cruda
    if negativo or der[:1].isdigit() or der.startswith("\\frac") or der.startswith("-") \
            or isinstance(e.right, expresiones_ast.Num):
        return f"{izq} \\cdot {der}"
    return f"{izq} {der}"


def _latex(e) -> str:  # noqa: C901 - un caso por tipo de nodo
    if isinstance(e, (int, Fraction)):
        return _numero(Fraction(e))
    if isinstance(e, expresiones_ast.Num):
        return _numero(e.value)
    if isinstance(e, expresiones_ast.Sym):
        return _simbolo(e.name)
    if isinstance(e, expresiones_ast.Const):
        return {"pi": r"\pi", "e": r"\mathrm{e}", "i": r"\mathrm{i}",
                "gamma": r"\gamma", "oo": r"\infty"}.get(e.name, _simbolo(e.name))
    if isinstance(e, expresiones_ast.Neg):
        dentro = _latex(e.arg)
        # -(a + b), -(-a) y -(-2) llevan paréntesis; -a·b y -a/b no los necesitan
        if _prec(e.arg) <= _SUMA or _empieza_con_signo(dentro):
            dentro = _par(dentro)
        return "-" + dentro
    if isinstance(e, expresiones_ast.Add):
        izq = _envuelve(e.left, _SUMA + (1 if isinstance(e.left, (expresiones_ast.Limit, expresiones_ast.Sum, expresiones_ast.RootSum)) else 0))
        der = _latex(e.right)
        if isinstance(e.right, (expresiones_ast.Limit, expresiones_ast.Sum, expresiones_ast.RootSum)):
            der = _par(der)
        if _empieza_con_signo(der):
            return f"{izq} - {der[1:]}"
        return f"{izq} + {der}"
    if isinstance(e, expresiones_ast.Sub):
        izq = _envuelve(e.left, _SUMA + (1 if isinstance(e.left, (expresiones_ast.Limit, expresiones_ast.Sum, expresiones_ast.RootSum)) else 0))
        der = _latex(e.right)
        if _prec(e.right) <= _SUMA or _empieza_con_signo(der):
            der = _par(der)
        return f"{izq} - {der}"
    if isinstance(e, expresiones_ast.Mul):
        return _producto(e)
    if isinstance(e, expresiones_ast.Div):
        return rf"\frac{{{_latex(e.left)}}}{{{_latex(e.right)}}}"
    if isinstance(e, expresiones_ast.Pow):
        exp = _latex(e.exponent)
        b = e.base
        if isinstance(b, expresiones_ast.Call) and b.name in _POTENCIA_SOBRE_NOMBRE \
                and isinstance(e.exponent, expresiones_ast.Num) and e.exponent.value.denominator == 1 \
                and e.exponent.value > 0:
            return f"{_nombre_funcion(b)}^{{{exp}}}{_args(b)}"
        base = _latex(b) if _base_atomica(b) else _par(_latex(b))
        return f"{base}^{{{exp}}}"
    if isinstance(e, expresiones_ast.Root):
        dentro = _latex(e.radicand)
        return rf"\sqrt{{{dentro}}}" if e.degree == 2 else rf"\sqrt[{e.degree}]{{{dentro}}}"
    if isinstance(e, expresiones_ast.Call):
        return _llamada(e)
    if isinstance(e, expresiones_ast.Integral):
        cuerpo = _envuelve(e.integrand, _PRODUCTO)
        d = rf"\,\mathrm{{d}}{_simbolo(e.var)}"
        if e.lower is None or e.upper is None:
            return rf"\int {cuerpo}{d}"
        return rf"\int_{{{_latex(e.lower)}}}^{{{_latex(e.upper)}}} {cuerpo}{d}"
    if isinstance(e, expresiones_ast.Limit):
        lado = {"+": "^{+}", "-": "^{-}"}.get(e.side or "", "")
        punto = _latex(e.point)
        return rf"\lim_{{{_simbolo(e.var)} \to {punto}{lado}}} {_envuelve(e.expr, _PRODUCTO)}"
    if isinstance(e, expresiones_ast.Sum):
        return (rf"\sum_{{{_simbolo(e.var)}={_latex(e.lower)}}}^{{{_latex(e.upper)}}} "
                f"{_envuelve(e.body, _PRODUCTO)}")
    if isinstance(e, expresiones_ast.Derivative):
        orden = max(e.order, 1)
        v = _simbolo(e.var)
        if orden == 1:
            op = rf"\frac{{\mathrm{{d}}}}{{\mathrm{{d}}{v}}}"
        else:
            op = rf"\frac{{\mathrm{{d}}^{{{orden}}}}}{{\mathrm{{d}}{v}^{{{orden}}}}}"
        return op + _par(_latex(e.expr))
    if isinstance(e, expresiones_ast.RootSum):
        return (rf"\sum_{{{_simbolo(e.var)} :\, {_latex(e.poli)} = 0}} "
                f"{_envuelve(e.cuerpo, _PRODUCTO)}")
    if isinstance(e, expresiones_ast.RealRoot):
        return rf"\operatorname{{raiz}}_{{{e.indice}}}{_par(_latex(e.poli))}"
    raise expresiones_ast.no_rule(f"no se sabe escribir en LaTeX {type(e).__name__}")


def latex(e) -> str:
    """LaTeX de ``e`` para KaTeX. Lanza ``EXPRESSION_LIMIT`` si pasa de ``MAX_LATEX``."""
    out = _latex(e)
    if len(out) > MAX_LATEX:
        raise expresiones_ast.invalid("EXPRESSION_LIMIT",
                         f"el LaTeX de la expresión pasa de {MAX_LATEX} caracteres")
    return out


def latex_o_vacio(e) -> str:
    """Como :func:`latex`, pero ``""`` si la expresión no se puede escribir.

    Para los productores de pasos: un paso sin LaTeX cuenta como no migrado y se
    ve en texto; un error al escribir la fórmula no debe tumbar el cálculo.
    """
    try:
        return latex(e)
    except Exception:  # noqa: BLE001 - ValidationError, UnsupportedError, RecursionError
        return ""


def de_texto(texto: str) -> str:
    """LaTeX de una expresión escrita en la sintaxis de ``mvexpr``, o ``""``.

    Para pasos que solo traen texto (los de E0.1, que no se pueden editar). Si
    el texto no se lee como expresión, devuelve ``""``: no se adivina.
    """
    if not texto or not texto.strip():
        return ""
    try:
        return latex(mvexpr_parser.parse(texto))
    except Exception:  # noqa: BLE001
        return ""


def une(*partes: str, sep: str = r"\;=\;") -> str:
    """Une trozos de LaTeX con ``sep``; ``""`` si alguno está vacío (no se muestra media fórmula)."""
    return sep.join(partes) if partes and all(partes) else ""


def integral_igual(f, var: str, F, *, mas_c: bool = False) -> str:
    """``∫ f dvar = F`` (indefinida); ``+ C`` si ``mas_c``. ``""`` si algo falla."""
    izq = latex_o_vacio(expresiones_ast.Integral(f, var))
    der = latex_o_vacio(F)
    return une(izq, der + " + C" if (der and mas_c) else der)


#: relación entre el «antes» y el «después» de un paso
TRANSFORMA = r"\;\longrightarrow\;"
IGUAL = r"\;=\;"


def paso(antes, despues, *, relacion: str = TRANSFORMA) -> str:
    """LaTeX de un paso «antes → después».

    ``antes`` y ``despues`` pueden ser ``expresiones_ast.Expr`` o texto en la sintaxis de
    ``mvexpr``. Si alguno de los dos no se puede escribir, devuelve ``""`` (el
    paso queda como no migrado, visible en texto) en vez de mostrar la mitad.
    Con solo uno de los dos, devuelve ese.
    """
    def uno(x) -> str | None:
        if x is None or (isinstance(x, str) and not x.strip()):
            return None
        return de_texto(x) if isinstance(x, str) else latex_o_vacio(x)

    a, d = uno(antes), uno(despues)
    if a == "" or d == "":
        return ""
    if a is None and d is None:
        return ""
    if a is None:
        return d
    if d is None:
        return a
    return f"{a}{relacion}{d}"
