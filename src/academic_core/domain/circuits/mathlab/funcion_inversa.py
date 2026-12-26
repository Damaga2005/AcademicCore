# SPDX-License-Identifier: MIT
"""La función inversa, despejando: y = 2·x + 3  →  f⁻¹(x) = (x − 3)/2.

Si la x sale una sola vez se van quitando operaciones de fuera adentro. Si sale más, se despeja cuando la función es un cociente de grado uno
arriba y abajo, o de segundo grado (completando el cuadrado). Cuando dos x dan el mismo valor no hay inversa en todo ℝ: se da la de un tramo
y se dice cuál. Se comprueba componiendo: f(f⁻¹(x)) = x en puntos repartidos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import fracciones_simples, mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

_UNO, _DOS = A.Num(Fraction(1)), A.Num(Fraction(2))
#: f(u) = y → u = g(y), y dónde vale
_DESHACE = {"exp": ("ln", ""), "ln": ("exp", ""), "sinh": ("asinh", ""), "asinh": ("sinh", ""), "tanh": ("atanh", ""), "atanh": ("tanh", ""),
            "sin": ("asin", "[-π/2, π/2]"), "cos": ("acos", "[0, π]"), "tan": ("atan", "(-π/2, π/2)"), "asin": ("sin", ""), "acos": ("cos", ""), "atan": ("tan", ""), "cosh": ("acosh", "[0, +∞)")}

#: los valores que toman las que no llegan a todos
_VALE = {"asin": "en [-π/2, π/2]", "acos": "en [0, π]", "atan": "en (-π/2, π/2)"}


@dataclass
class Inversa:
    expr: A.Expr
    #: tramos elegidos: «x ≥ 0», «2·x en [-π/2, π/2]»
    tramos: list[str] = field(default_factory=list)
    #: dónde se puede usar la fórmula, si no es siempre: (lo que se mira, «≥ 0»)
    donde: list[tuple[A.Expr, str]] = field(default_factory=list)
    puntos: int = 0


def _veces(e: A.Expr, var: str) -> int:
    if isinstance(e, A.Sym):
        return int(e.name == var)
    hijos = [v for k in e.__dataclass_fields__ for v in (getattr(e, k) if isinstance(getattr(e, k), tuple) else (getattr(e, k),))]
    return sum(_veces(h, var) for h in hijos if isinstance(h, A.Expr))


def _paso(trace: Trace, que: str, izquierda: A.Expr, derecha: A.Expr) -> None:
    trace.regla("inversa.despeja", que, after=f"{mvexpr_presentacion.text(izquierda)} = {mvexpr_presentacion.text(derecha)}")


def despeja(f: A.Expr, var: str, trace: Trace) -> Inversa:
    if var not in mvexpr_walk.variables(f):
        raise ValidationError(f"BAD_INPUT: la función no depende de {var}: es constante y no tiene inversa")
    y = "y" if var != "y" and "y" not in mvexpr_walk.variables(f) else "w"
    out = Inversa(A.Sym(y))
    trace.metodo("inversa.igual", f"Se escribe {y} = f({var}) y se despeja {var}", after=f"{y} = {mvexpr_presentacion.text(f)}", why="la inversa deshace la función: da la x de la que salió cada y")
    if _veces(f, var) > 1:
        f, out.expr = _junta(f, var, y, trace, out)
    while not isinstance(f, A.Sym):
        f, out.expr = _quita(f, out.expr, var, trace, out)
    final = mvexpr_walk.substitute(out.expr, y, A.Sym(var))
    trace.regla("inversa.cambia", f"Se cambia el nombre: la variable de la inversa vuelve a llamarse {var}", after=mvexpr_presentacion.text(final))
    out.expr = final
    out.donde = [(mvexpr_walk.substitute(e, y, A.Sym(var)), que) for e, que in out.donde]
    return out


def _quita(f: A.Expr, y: A.Expr, var: str, trace: Trace, out: Inversa) -> tuple[A.Expr, A.Expr]:
    dentro = lambda e: var in mvexpr_walk.variables(e)
    if isinstance(f, A.Neg):
        f, y = f.arg, A.Neg(y)
        _paso(trace, "Se cambia el signo a los dos lados", f, y)
    elif isinstance(f, A.Add):
        fijo, f = (f.right, f.left) if dentro(f.left) else (f.left, f.right)
        y = A.Sub(y, fijo)
        _paso(trace, f"Se resta {mvexpr_presentacion.text(fijo)}", f, y)
    elif isinstance(f, A.Sub):
        if dentro(f.left):
            fijo, f, y = f.right, f.left, A.Add(y, f.right)
            _paso(trace, f"Se suma {mvexpr_presentacion.text(fijo)}", f, y)
        else:
            y, f = A.Sub(f.left, y), f.right
            _paso(trace, "Se pasa la incógnita a un lado y lo demás al otro", f, y)
    elif isinstance(f, A.Mul):
        fijo, f = (f.right, f.left) if dentro(f.left) else (f.left, f.right)
        y = A.Div(y, fijo)
        _paso(trace, f"Se divide entre {mvexpr_presentacion.text(fijo)}", f, y)
    elif isinstance(f, A.Div):
        if dentro(f.left):
            y, f = A.Mul(y, f.right), f.left
            _paso(trace, "Se multiplica por el denominador", f, y)
        else:
            y, f = A.Div(f.left, y), f.right
            _paso(trace, "La incógnita está abajo: se le da la vuelta", f, y)
    elif isinstance(f, A.Root):
        n, f = f.degree, f.radicand
        if n % 2 == 0:
            out.donde.append((y, "≥ 0"))
        y = A.Pow(y, A.Num(Fraction(n)))
        _paso(trace, f"Se eleva a {n}", f, y)
    elif isinstance(f, A.Pow) and dentro(f.base) and not dentro(f.exponent):
        k = mvexpr_valor_exacto.exact_value(f.exponent)
        if k is None or k == 0:
            raise UnsupportedError("NO_RULE: el exponente no es un número")
        k = Fraction(k)
        base = f.base
        if k.numerator % 2 == 0:
            out.tramos.append(f"{mvexpr_presentacion.pretty(base)} ≥ 0")
        if k.denominator % 2 == 0:
            out.donde.append((y, "≥ 0"))
        valor = A.Pow(y, A.Num(Fraction(abs(k.denominator)))) if k.denominator != 1 else y
        if k < 0:
            valor = A.Div(_UNO, valor)
        n = abs(k.numerator)
        y, f = (A.Root(n, valor) if n > 1 else valor), base
        _paso(trace, f"Se toma la raíz de índice {n}" if n > 1 else "Se deshace la potencia", f, y)
    elif isinstance(f, A.Pow) and dentro(f.exponent) and not dentro(f.base):
        base, f = f.base, f.exponent
        y = A.Call("ln", (y,)) if isinstance(base, A.Const) and base.name == "e" else A.Div(A.Call("ln", (y,)), A.Call("ln", (base,)))
        _paso(trace, "Se toman logaritmos", f, y)
    elif isinstance(f, A.Call) and f.name in _DESHACE and len(f.args) == 1:
        otra, tramo = _DESHACE[f.name]
        if f.name in _VALE:
            out.donde.append((y, _VALE[f.name]))
        if tramo:
            out.tramos.append(f"{mvexpr_presentacion.pretty(f.args[0])} en {tramo}")
        f, y = f.args[0], A.Call(otra, (y,))
        _paso(trace, "Se aplica la función que la deshace", f, y)
    else:
        raise UnsupportedError(f"NO_RULE: no sé despejar {var} de «{mvexpr_presentacion.text(f)}»")
    return f, y


def _letras(texto: str) -> set[str]:
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    return mvexpr_walk.variables(mvexpr_parser.parse(texto))


def _junta(f: A.Expr, var: str, y: str, trace: Trace, out: Inversa) -> tuple[A.Expr, A.Expr]:
    """La x sale varias veces: se junta en una."""
    razon = P.as_ratio(f, var)
    if razon is not None and any(var in _letras(P.atom_text(u)) for p in (razon.numerator, razon.denominator) for u in P.atoms_of(p)):
        razon = None                                        # x·eˣ: la x está también dentro de otra función
    if razon is not None and max(P.degree_in(razon.numerator, var), P.degree_in(razon.denominator, var)) == 1:
        def partes(p: P.Polynomial) -> tuple[P.Polynomial, P.Polynomial]:
            uno = {tuple(q for q in m if q[0] != var): c for m, c in p.items() if dict(m).get(var)}
            return uno, {m: c for m, c in p.items() if not dict(m).get(var)}
        (a, b), (c, d) = partes(razon.numerator), partes(razon.denominator)
        letra = P.variable(y)
        arriba, abajo = P.add(b, P.mul(letra, d), -1), P.add(P.mul(letra, c), a, -1)
        sol = A.Div(P.to_expr(arriba), P.to_expr(abajo))
        trace.regla("inversa.junta", f"Se quita el denominador y se pasan a un lado los términos con {var}", after=f"{var}*({mvexpr_presentacion.text(P.to_expr(abajo))}) = {mvexpr_presentacion.text(P.to_expr(arriba))}")
        _paso(trace, f"Se divide entre lo que multiplica a {var}", A.Sym(var), sol)
        return A.Sym(var), sol
    if razon is not None and P.degree_in(razon.numerator, var) == 2 and not P.degree_in(razon.denominator, var):
        cuadrado = fracciones_simples.completa_cuadrado(f, var, trace)
        _paso(trace, "Se completa el cuadrado, y así la incógnita sale una sola vez", A.Sym(y), cuadrado)
        return cuadrado, A.Sym(y)
    raise UnsupportedError(f"NO_RULE: {var} aparece varias veces y no se puede juntar: no hay una fórmula sencilla para la inversa")


def comprueba(f: A.Expr, inv: Inversa, var: str) -> int:
    """Puntos donde f(f⁻¹(x)) = x. Los valores se toman de la propia función, para que estén en su recorrido."""
    vistos = 0
    otras = {v: 1.7 + 0.6 * i for i, v in enumerate(sorted(mvexpr_walk.variables(f) - {var}))}
    for i in range(-40, 41):
        x = 0.173 + i * 0.31
        y = mvexpr_evaluacion_especiales.valor_real(f, {**otras, var: x})
        if y is None or abs(y) > 1e6:
            continue
        atras = mvexpr_evaluacion_especiales.valor_real(inv.expr, {**otras, var: y})
        if atras is None:
            raise ValidationError(f"DISCREPANT: la inversa no existe en {y:.6g}, que es un valor de la función")
        otra_vez = mvexpr_evaluacion_especiales.valor_real(f, {**otras, var: atras})
        if otra_vez is None or abs(otra_vez - y) > 1e-6 * (1 + abs(y)):
            raise ValidationError(f"DISCREPANT: f(f⁻¹({y:.6g})) no da {y:.6g}")
        if not inv.tramos and abs(atras - x) > 1e-5 * (1 + abs(x)):
            raise ValidationError(f"DISCREPANT: dos puntos distintos dan {y:.6g}: la función no tiene inversa")
        vistos += 1
    inv.puntos = vistos
    return vistos


__all__ = ["Inversa", "comprueba", "despeja"]
