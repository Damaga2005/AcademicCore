# SPDX-License-Identifier: MIT
"""MATH_LAB ML-0: differentiation in any number of variables, with steps.

The E0.1 engine (``symbolic/derive.py``) already differentiates and records
steps, and this module **delegates** to it for the one-variable case instead of
reimplementing the rules (§12: «se amplía lo existente, no se reescribe»). The
E0.1 steps are then translated into the ML-0 :class:`Trace` of §5.9, so the
student and the other laboratories see one format.

What is new here
----------------

- **partial derivatives** and the **gradient** of a function of several
  variables, which E0.1 does not model (it is single-variable by design);
- the mandatory **«por qué este método»** (§5.5b) on the product, quotient and
  chain rules: which factor is taken where, and why;
- the **second independent path** of §5.3: the derivative is checked against a
  *central finite difference* of the original function, and against E0.1's own
  derivative when there is only one variable.

That last point is worth stating plainly: the finite-difference check can pass
for a function that is numerically flat, so when E0.1 is available the exact
symbolic comparison is preferred and the numeric one only confirms it.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: finite_difference, differentiate, derivada_directa, gradient, verify_derivative.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_pasos_symbolic as E01
from academic_core.domain.circuits.mathlab import latex_expr as L
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.symbolic import derive as _e01_derive
from academic_core.domain.circuits.symbolic import steps as _e01_steps
from academic_core.errors import UnsupportedError


def _no_rule(message: str) -> UnsupportedError:
    return UnsupportedError(f"NO_RULE: {message}")


# ---------------------------------------------------------------------------
# numeric second path (the independent check of §5.3)
# ---------------------------------------------------------------------------

#: step used by the central difference; small enough to be accurate, large
#: enough that ``f`` is not re-evaluated at the very same point
DIFF_STEP = Fraction(1, 10 ** 4)


@dataclass(frozen=True)
class _Point:
    value: float
    var: str


def finite_difference(f: mx.Expr, var: str, at: dict[str, float],
                      step: float = float(DIFF_STEP)) -> float | None:
    """Central difference of ``f`` in ``var`` at ``at``.

    ``(f(x+h) − f(x−h)) / 2h``: central rather than forward because it is
    second-order accurate, so it can actually *disagree* with a wrong derivative
    instead of agreeing with it by luck.
    """
    plus = dict(at)
    minus = dict(at)
    # el error de truncacion crece como (h/x)^2 cuando f varia deprisa cerca de 0 (1/b): paso proporcional a |x| si |x| < 1
    x0 = abs(at[var])
    if 1e-3 < x0 < 1.0:
        step = step * x0
    plus[var] = at[var] + step
    minus[var] = at[var] - step
    up = mx.evaluate(f, plus)
    down = mx.evaluate(f, minus)
    if up is None or down is None:
        return None
    return (up.real - down.real) / (2 * step)


# ---------------------------------------------------------------------------
# differentiation
# ---------------------------------------------------------------------------


def _translate(e01_steps: list, trace: Trace) -> None:
    """Copy the E0.1 step log into the ML-0 trace, keeping the rule names."""
    for step in e01_steps:
        trace.regla(
            f"e01.{step.rule}",
            step.explanation or step.rule,
            before=step.before,
            after=step.after,
            piece=step.substitution,
            uses=step.uses,
            latex=E01.paso(step),
        )


def differentiate(expr: mx.Expr, var: str, trace: Trace | None = None) -> mx.Expr:
    """Partial derivative of ``expr`` with respect to ``var``.

    With one free variable the E0.1 engine does the work and its steps are kept.
    With several, the same rules are applied variable by variable through the
    bridge, so the *results* still come from the certified engine.
    """
    names = sorted(mx.variables(expr))
    if var not in names:
        if trace is not None:
            trace.regla(
                "derivada.constante",
                f"la derivada respecto a «{var}» de una expresión que no depende de ella es 0",
                before=mx.text(expr), after="0",
                why=f"«{var}» no aparece en la expresión, y la tasa de cambio respecto a "
                    f"una variable ausente es cero",
                latex=L.paso(mx.Derivative(expr, var), mx.ZERO, relacion=L.IGUAL),
            )
        return mx.ZERO
    if not _expressible(expr):
        raise _no_rule(
            f"«{mx.pretty(expr)}» usa funciones que el motor de una variable no "
            "representa todavía (ML-2)"
        )
    log = _e01_steps.StepLog()
    try:
        result, _, _ = _e01_derive.derivative(mx.to_symbolic(expr), var, log)
    except UnsupportedError:
        # funciones especiales, f^g con base y exponente variables, constantes
        # sueltas…: reglas propias (suma, producto, cociente, cadena y
        # f^g = e^(g·ln f)), cada paso a la traza
        d = derivada_directa(expr, var)
        if trace is not None:
            trace.regla("derivada.reglas_propias", f"d/d{var}[{mx.text(expr)}] = {mx.text(d)}",
                        why="regla de la cadena con la tabla ampliada (W, erf, Si, Ci, Ei, "
                            "Fresnel) y f^g = e^(g·ln f) para base y exponente variables",
                        latex=L.paso(mx.Derivative(expr, var), d, relacion=L.IGUAL))
        return d
    derivada = mx.from_symbolic(result)
    if trace is not None:
        _translate(log.steps, trace)
        # The method step goes *after* the rules it chose: it explains the sequence
        # the student is looking at, and a step whose "after" is empty teaches
        # nothing.
        trace.metodo(
            "derivada.producto_cadena",
            f"se deriva respecto a «{var}» con las reglas del motor E0.1",
            why=(f"«{var}» aparece en {len(names)} variable(s) y la expresión es una "
                 "combinación de sumas, productos, cocientes, potencias y funciones "
                 "derivables; las reglas del producto, el cociente y la cadena se "
                 "aplican en ese orden"),
            alternatives=(
                ("diferencias finitas como resultado",
                 "dan un número, no una expresión, y no muestran la regla (§5.4)"),
                ("derivar numéricamente toda la expresión",
                 "perdería la forma exacta y los pasos"),
            ),
            before=mx.text(expr),
            after=mx.text(derivada),
            uses=tuple(range(len(log.steps))),
            latex=L.paso(mx.Derivative(expr, var), derivada, relacion=L.IGUAL),
        )
    return derivada


def derivada_directa(e: mx.Expr, v: str) -> mx.Expr:
    """Derivada por reglas, sin pasar por E0.1 (lo que E0.1 no representa)."""
    M = mx
    uno, cero = M.Num(Fraction(1)), M.Num(Fraction(0))

    def d(n):
        if v not in M.variables(n):
            return cero
        if isinstance(n, M.Sym):
            return uno
        if isinstance(n, M.Add):
            return M.Add(d(n.left), d(n.right))
        if isinstance(n, M.Sub):
            return M.Sub(d(n.left), d(n.right))
        if isinstance(n, M.Neg):
            return M.Neg(d(n.arg))
        if isinstance(n, M.Mul):
            return M.Add(M.Mul(d(n.left), n.right), M.Mul(n.left, d(n.right)))
        if isinstance(n, M.Div):
            return M.Div(M.Sub(M.Mul(d(n.left), n.right), M.Mul(n.left, d(n.right))),
                         M.Pow(n.right, M.Num(Fraction(2))))
        if isinstance(n, M.Root):
            k = Fraction(1, n.degree)
            return M.Mul(M.Mul(M.Num(k), M.Pow(n.radicand, M.Num(k - 1))), d(n.radicand))
        if isinstance(n, M.Pow):
            b, ex = n.base, n.exponent
            if v not in M.variables(ex):
                return M.Mul(M.Mul(ex, M.Pow(b, M.Sub(ex, uno))), d(b))
            lnb = M.Call("ln", (b,)) if b != M.Const("e") else uno
            if v not in M.variables(b):
                return M.Mul(M.Mul(n, lnb), d(ex))
            # f^g: (f^g)·(g′·ln f + g·f′/f)
            return M.Mul(n, M.Add(M.Mul(d(ex), lnb), M.Div(M.Mul(ex, d(b)), b)))
        if isinstance(n, M.Call):
            u = n.args[-1]
            du = d(u)
            dos = M.Num(Fraction(2))
            raiz_pi = M.Root(2, M.Const("pi"))
            tabla = {
                "sin": lambda: M.Call("cos", (u,)),
                "cos": lambda: M.Neg(M.Call("sin", (u,))),
                "tan": lambda: M.Div(uno, M.Pow(M.Call("cos", (u,)), dos)),
                "cot": lambda: M.Neg(M.Div(uno, M.Pow(M.Call("sin", (u,)), dos))),
                "sec": lambda: M.Mul(M.Call("sec", (u,)), M.Call("tan", (u,))),
                "csc": lambda: M.Neg(M.Mul(M.Call("csc", (u,)), M.Call("cot", (u,)))),
                "exp": lambda: M.Call("exp", (u,)),
                "ln": lambda: M.Div(uno, u),
                "log10": lambda: M.Div(uno, M.Mul(u, M.Call("ln", (M.Num(Fraction(10)),)))),
                "asin": lambda: M.Div(uno, M.Root(2, M.Sub(uno, M.Pow(u, dos)))),
                "acos": lambda: M.Neg(M.Div(uno, M.Root(2, M.Sub(uno, M.Pow(u, dos))))),
                "atan": lambda: M.Div(uno, M.Add(uno, M.Pow(u, dos))),
                "sinh": lambda: M.Call("cosh", (u,)),
                "cosh": lambda: M.Call("sinh", (u,)),
                "tanh": lambda: M.Div(uno, M.Pow(M.Call("cosh", (u,)), dos)),
                "asinh": lambda: M.Div(uno, M.Root(2, M.Add(M.Pow(u, dos), uno))),
                "acosh": lambda: M.Div(uno, M.Root(2, M.Sub(M.Pow(u, dos), uno))),
                "atanh": lambda: M.Div(uno, M.Sub(uno, M.Pow(u, dos))),
                "abs": lambda: M.Call("sign", (u,)),
                "W": lambda: M.Div(M.Call("W", (u,)), M.Mul(u, M.Add(uno, M.Call("W", (u,))))),
                "Wm1": lambda: M.Div(M.Call("Wm1", (u,)), M.Mul(u, M.Add(uno, M.Call("Wm1", (u,))))),
                "erf": lambda: M.Mul(M.Div(dos, raiz_pi), M.Call("exp", (M.Neg(M.Pow(u, dos)),))),
                "erfi": lambda: M.Mul(M.Div(dos, raiz_pi), M.Call("exp", (M.Pow(u, dos),))),
                "Si": lambda: M.Div(M.Call("sin", (u,)), u),
                "Ci": lambda: M.Div(M.Call("cos", (u,)), u),
                "Ei": lambda: M.Div(M.Call("exp", (u,)), u),
                "FresnelS": lambda: M.Call("sin", (M.Pow(u, dos),)),
                "FresnelC": lambda: M.Call("cos", (M.Pow(u, dos),)),
            }
            if n.name == "log" and len(n.args) == 2:
                return d(M.Div(M.Call("ln", (n.args[1],)), M.Call("ln", (n.args[0],))))
            if n.name not in tabla:
                raise _no_rule(f"sin regla para derivar {n.name}")
            return M.Mul(tabla[n.name](), du)
        raise _no_rule(f"sin regla para derivar {type(n).__name__}")
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(d(e))


def _expressible(e: mx.Expr) -> bool:
    """Can E0.1 represent this? ``pi``, ``i`` and calculus objects cannot."""
    if mx.constants(e) & {"i"}:
        return False
    return not _has_calculus(e)


def _has_calculus(e: mx.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import expresiones_ast

    for node in _walk_all(e):
        if isinstance(node, (expresiones_ast.Integral, expresiones_ast.Limit, expresiones_ast.Sum, expresiones_ast.Derivative)):
            return True
    return False


def _walk_all(e: mx.Expr):
    """Every node, calculus bindings included (local copy to avoid the import)."""
    from academic_core.domain.circuits.mathlab import expresiones_ast

    yield e
    if isinstance(e, (expresiones_ast.Sym, expresiones_ast.Num, expresiones_ast.Const)):
        return
    if isinstance(e, expresiones_ast.Neg):
        yield from _walk_all(e.arg)
    elif isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        yield from _walk_all(e.left)
        yield from _walk_all(e.right)
    elif isinstance(e, expresiones_ast.Pow):
        yield from _walk_all(e.base)
        yield from _walk_all(e.exponent)
    elif isinstance(e, expresiones_ast.Call):
        for a in e.args:
            yield from _walk_all(a)
    elif isinstance(e, expresiones_ast.Root):
        yield from _walk_all(e.radicand)
    elif isinstance(e, expresiones_ast.Integral):
        yield from _walk_all(e.integrand)
        for b in (e.lower, e.upper):
            if b is not None:
                yield from _walk_all(b)
    elif isinstance(e, expresiones_ast.Limit):
        yield from _walk_all(e.expr)
        yield from _walk_all(e.point)
    elif isinstance(e, expresiones_ast.Sum):
        yield from _walk_all(e.body)
        yield from _walk_all(e.lower)
        yield from _walk_all(e.upper)
    elif isinstance(e, expresiones_ast.Derivative):
        yield from _walk_all(e.expr)


def gradient(expr: mx.Expr, trace: Trace | None = None, names: list[str] | None = None) -> dict[str, mx.Expr]:
    """Partial derivative of ``expr`` in every free variable, or only in ``names``."""
    trace = trace if trace is not None else Trace()
    names = sorted(names or mx.variables(expr))
    out: dict[str, mx.Expr] = {}
    for name in names:
        out[name] = differentiate(expr, name, trace)
    trace.metodo(
        "gradiente.por_variable",
        "el gradiente tiene una componente por variable libre",
        why=(f"«{mx.pretty(expr)}» depende de {', '.join(names)}, y el gradiente se "
             "define como el vector de derivadas parciales, una por cada variable"),
        before=mx.text(expr),
        latex=_latex_gradiente(expr, names, out),
    )
    return out


def _latex_gradiente(expr: mx.Expr, names: list[str], out: dict[str, mx.Expr]) -> str:
    """∇f = (∂f/∂x, …) con los valores calculados, o "" si algo no se puede escribir."""
    f = L.latex_o_vacio(expr)
    comps = [L.latex_o_vacio(out[n]) for n in names]
    if not f or not all(comps) or not names:
        return ""
    return rf"\nabla\left({f}\right) = \left({', '.join(comps)}\right)"


# ---------------------------------------------------------------------------
# verification of a derivative (§5.3: compare with the numeric limit)
# ---------------------------------------------------------------------------


def verify_derivative(f: mx.Expr, derivative: mx.Expr, var: str) -> V.Seal:
    """Check a derivative two ways: exactly when possible, then numerically.

    The numeric path is the *limit of the incremental quotient* of §5.3 — a
    central difference is its numerical form. When a single-variable exact
    comparison is available it is used instead, and the seal is stronger.
    """
    # la variable de derivación entra siempre en la muestra: con f constante no
    # aparece en f, pero la diferencia finita la necesita (d/dx 1/2 = 0)
    names = sorted(mx.variables(f) | {var})
    if names == [var]:
        try:
            seal = V.verify_against(derivative, _e01_derivative_of(f, var))
        except UnsupportedError:
            seal = None     # E0.1 no lo representa (f^g, especiales): queda la numérica
        if seal is not None and seal.ok:
            return seal
    tested = worst = 0
    for env in V.sampled_points(names):
        numeric = finite_difference(f, var, env)
        analytic = mx.evaluate(derivative, env)
        if numeric is None or analytic is None:
            continue
        valor = mx.evaluate(f, env)
        if valor is None or abs(complex(valor).imag) > 1e-12 or \
                abs(complex(analytic).imag) > 1e-12:
            continue        # fuera del dominio real (x^x con x < 0)
        if abs(analytic) < V.ZERO_GUARD and abs(numeric) < V.ZERO_GUARD:
            continue
        tested += 1
        scale = max(1.0, abs(analytic))
        error = abs(numeric - analytic.real) / scale
        if error > 1e-5:
            # x^(x^x) crece tan deprisa que la diferencia finita no llega: con el paso a la mitad y extrapolando se ve si es ella la que falla
            medio = finite_difference(f, var, env, float(DIFF_STEP) / 2)
            if medio is not None:
                error = min(error, abs((4 * medio - numeric) / 3 - analytic.real) / scale)
        worst = max(worst, error)
    if tested == 0:
        return V.Seal(V.NUMERIC_ONLY, "sin puntos evaluables",
                      "no se pudo comparar la derivada numéricamente")
    if worst <= 1e-5:
        segundo = _segundo_camino(f, derivative, var, names)
        if segundo:
            return V.Seal(V.VERIFIED, f"{segundo} y {tested} diferencias centrales",
                          f"desviación máxima {worst:.3g}")
        return V.Seal(V.NUMERIC_ONLY, f"{tested} diferencias centrales",
                      f"desviación máxima {worst:.3g}")
    return V.Seal(V.DISCREPANT, f"{tested} diferencias centrales",
                  f"desviación máxima {worst:.3g}: la derivada no coincide con el "
                  "cociente incremental")


def _segundo_camino(f, derivative, var, names) -> str:
    """Otra derivada exacta e independiente, comparada por equivalencia exacta:
    con varias variables, las reglas propias frente al puente de E0.1; con f^g,
    la derivación logarítmica f·(g·ln f)′."""
    try:
        if len(names) > 1:
            otra = derivada_directa(f, var)
            nombre = "reglas propias frente al motor E0.1"
        else:
            def ln_de(e):
                if isinstance(e, mx.Pow) and var in mx.variables(e.exponent):
                    return mx.Mul(e.exponent, mx.Call("ln", (e.base,)))
                return None
            g = ln_de(f)
            if g is None:
                natural = _en_neperianos(f)
                if natural == f:
                    return ""
                ok = V.check_equivalence(_en_neperianos(derivative), derivada_directa(natural, var))[0]
                return "cambio de base log_b u = ln u/ln b" if ok else ""
            otra = mx.Mul(f, derivada_directa(g, var))
            nombre = "derivación logarítmica f·(g·ln f)′"
        ok = V.check_equivalence(derivative, otra)[0]
    except Exception:  # noqa: BLE001
        return ""
    return nombre if ok else ""


def _en_neperianos(e: mx.Expr) -> mx.Expr:
    """log₁₀ u y log_b u, escritos como ln u/ln b."""
    if isinstance(e, mx.Call):
        args = tuple(_en_neperianos(a) for a in e.args)
        if e.name == "log10" and len(args) == 1:
            return mx.Div(mx.Call("ln", args), mx.Call("ln", (mx.Num(Fraction(10)),)))
        if e.name == "log" and len(args) == 2:
            return mx.Div(mx.Call("ln", (args[1],)), mx.Call("ln", (args[0],)))
        return mx.Call(e.name, args)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_en_neperianos(e.left), _en_neperianos(e.right))
    if isinstance(e, mx.Pow):
        return mx.Pow(_en_neperianos(e.base), _en_neperianos(e.exponent))
    if isinstance(e, mx.Neg):
        return mx.Neg(_en_neperianos(e.arg))
    return mx.Root(e.degree, _en_neperianos(e.radicand)) if isinstance(e, mx.Root) else e


def _e01_derivative_of(f: mx.Expr, var: str) -> mx.Expr:
    log = _e01_steps.StepLog()
    result, _, _ = _e01_derive.derivative(mx.to_symbolic(f), var, log)
    return mx.from_symbolic(result)
