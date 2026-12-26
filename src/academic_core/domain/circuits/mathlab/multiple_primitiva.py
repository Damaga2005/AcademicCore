# SPDX-License-Identifier: MIT
"""Primitiva en una variable, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: primitiva.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_symbolic
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.multiple_base import _no
from academic_core.domain.circuits.mathlab.multiple_integrando import _canon, _limpio
from academic_core.domain.circuits.mathlab.trace import Trace


def primitiva(f: expresiones_ast.Expr, var: str, trace: Trace) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import primitivas as PR

    F = _e01(f, var)
    if F is None:
        # sumas: término a término sobre la forma expandida
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

        try:
            p = P.as_poly(f)
        except Exception:  # noqa: BLE001
            p = {}
        if len(p) > 1:
            partes = []
            for m, c in p.items():
                Fi = _e01(P.to_expr({m: c}), var)
                if Fi is None:
                    partes = None
                    break
                partes.append(Fi)
            if partes:
                F = partes[0]
                for Fi in partes[1:]:
                    F = expresiones_ast.Add(F, Fi)
    if F is None:
        lin = _linealiza_trig(f)
        for _ in range(3):                       # cos²(2x) aparece en la segunda vuelta
            if lin is f:
                break
            F = _por_terminos(lin, var)
            if F is not None:
                break
            otra = _linealiza_trig(_canon(lin))
            if mvexpr_presentacion.text(otra) == mvexpr_presentacion.text(lin):
                break
            lin = otra
        if F is not None:
            trace.regla("multiple.linealiza", f"{mvexpr_presentacion.text(f)} = {mvexpr_presentacion.text(_limpio(lin))}",
                        why="potencias de sen y cos (y senh, cosh) a ángulo doble: "
                            "sen²u = (1 − cos 2u)/2, cos²u = (1 + cos 2u)/2, "
                            "sen u·cos u = sen 2u/2")
    if F is None:
        try:
            F = PR.sustitucion_trigonometrica(f, var, Trace())
        except Exception:  # noqa: BLE001
            F = None
    if F is None:
        F = _arcotangente_con_letra(f, var)
    if F is None:
        raise _no(f"sin primitiva exacta de {mvexpr_presentacion.text(f)} en d{var}")
    try:
        bien = _deriva_bien(DM.differentiate(F, var), f, var)
    except Exception:  # noqa: BLE001 - el derivador no acepta algún nodo: diferencias
        bien = _deriva_bien_numerica(F, f, var)
    if not bien:
        raise _no(f"la primitiva de {mvexpr_presentacion.text(f)} en d{var} no se verifica derivando")
    F = _limpio(F)
    trace.regla("multiple.primitiva", f"∫ {mvexpr_presentacion.text(f)} d{var} = {mvexpr_presentacion.text(F)}",
                why="las demás variables son constantes en esta integración (Fubini)" if mvexpr_walk.variables(f) - {var} else "",
                latex=LX.integral_igual(f, var, F))
    return F


def _arcotangente_con_letra(f: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr | None:
    """∫ k/(a·v² + a·m²) dv = k/(a·m)·arctg(v/m), con k y m monomios de las otras variables: x/(x² + y²) en dy."""
    if not isinstance(f, expresiones_ast.Div):
        return None
    try:
        num, den = P.as_poly(f.left), P.as_poly(f.right)
    except Exception:  # noqa: BLE001
        return None
    v2 = ((var, 2),)
    if len(den) != 2 or v2 not in den or len(num) != 1 or P.mono_exp(next(iter(num)), var):
        return None
    otro = next(m for m in den if m != v2)
    q = den[otro] / den[v2]
    if any(P.is_atom(n) or n == var or e % 2 for n, e in otro) or q <= 0:
        return None
    r = Fraction(math.isqrt(q.numerator), math.isqrt(q.denominator))
    if r * r != q:
        return None
    m = P.to_expr({tuple((n, e // 2) for n, e in otro): r})
    fuera = _limpio(expresiones_ast.Div(P.to_expr({k: c / den[v2] for k, c in num.items()}), m))
    return _limpio(expresiones_ast.Mul(fuera, expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Sym(var), m),))))


def _linealiza_trig(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Reescribe sen²u, cos²u y sen u·cos u (también dentro de potencias pares
    mayores) con el ángulo doble; devuelve el mismo objeto si no hay nada que hacer."""
    def dos(u):
        return expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), u)

    def lin(n):
        if isinstance(n, expresiones_ast.Pow) and isinstance(n.base, expresiones_ast.Call) and \
                n.base.name in ("sinh", "cosh"):
            k = mvexpr_valor_exacto.exact_integer(n.exponent)
            if k is not None and k >= 2:
                u = n.base.args[0]
                ch2 = expresiones_ast.Call("cosh", (dos(u),))
                cuadrado = expresiones_ast.Div(expresiones_ast.Sub(ch2, expresiones_ast.Num(Fraction(1))) if n.base.name == "sinh"
                                  else expresiones_ast.Add(ch2, expresiones_ast.Num(Fraction(1))), expresiones_ast.Num(Fraction(2)))
                resto = (expresiones_ast.Num(Fraction(1)) if k == 2 else
                         lin(expresiones_ast.Pow(n.base, expresiones_ast.Num(Fraction(k - 2)))))
                return expresiones_ast.Mul(cuadrado, resto)
        if isinstance(n, expresiones_ast.Pow) and isinstance(n.base, expresiones_ast.Call) and n.base.name in ("sin", "cos"):
            k = mvexpr_valor_exacto.exact_integer(n.exponent)
            if k is not None and k >= 2:
                u = n.base.args[0]
                signo = expresiones_ast.Sub if n.base.name == "sin" else expresiones_ast.Add
                cuadrado = expresiones_ast.Div(signo(expresiones_ast.Num(Fraction(1)), expresiones_ast.Call("cos", (dos(u),))),
                                  expresiones_ast.Num(Fraction(2)))
                resto = (expresiones_ast.Num(Fraction(1)) if k == 2 else
                         lin(expresiones_ast.Pow(n.base, expresiones_ast.Num(Fraction(k - 2)))))
                return expresiones_ast.Mul(cuadrado, resto)
        if isinstance(n, expresiones_ast.Mul):
            a, b = n.left, n.right
            if (isinstance(a, expresiones_ast.Call) and isinstance(b, expresiones_ast.Call) and {a.name, b.name} ==
                    {"sin", "cos"} and a.args == b.args):
                return expresiones_ast.Div(expresiones_ast.Call("sin", (dos(a.args[0]),)), expresiones_ast.Num(Fraction(2)))
            if (isinstance(a, expresiones_ast.Call) and isinstance(b, expresiones_ast.Call) and {a.name, b.name} ==
                    {"sinh", "cosh"} and a.args == b.args):
                return expresiones_ast.Div(expresiones_ast.Call("sinh", (dos(a.args[0]),)), expresiones_ast.Num(Fraction(2)))
            return expresiones_ast.Mul(lin(a), lin(b))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Div)):
            return type(n)(lin(n.left), lin(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(lin(n.arg))
        return n
    out = lin(e)
    return e if mvexpr_presentacion.text(out) == mvexpr_presentacion.text(e) else out


def _por_terminos(e: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr | None:
    """Primitiva término a término de la forma expandida."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001
        return None
    partes = []
    for m, c in p.items():
        Fi = _e01(P.to_expr({m: c}), var)
        if Fi is None:
            return None
        partes.append(Fi)
    if not partes:
        return expresiones_ast.Num(Fraction(0))
    F = partes[0]
    for Fi in partes[1:]:
        F = expresiones_ast.Add(F, Fi)
    return F


def _e01(f: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr | None:
    from academic_core.domain.circuits.symbolic import integrate as I
    from academic_core.domain.circuits.symbolic import steps as S

    if var not in mvexpr_walk.variables(f):
        return expresiones_ast.Mul(f, expresiones_ast.Sym(var))
    # factores constantes (π, e, otras variables), arriba o abajo, fuera
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    nums, dens = LM._factores(f)
    cn = [g for g in nums if var not in mvexpr_walk.variables(g) and mvexpr_valor_exacto.exact_value(g) != 1]
    cd = [g for g in dens if var not in mvexpr_walk.variables(g) and mvexpr_valor_exacto.exact_value(g) != 1]
    nums = [g for g in nums if not (var not in mvexpr_walk.variables(g) and mvexpr_valor_exacto.exact_value(g) == 1)]
    if (cn or cd) and (len(cn) < len(nums) or len(cd) < len(dens)):
        rn = [g for g in nums if var in mvexpr_walk.variables(g)]
        rd = [g for g in dens if var in mvexpr_walk.variables(g)]
        G = LM._reconstruye(rn, rd)
        Fg = _e01(G, var)
        if Fg is None:
            return None
        return expresiones_ast.Mul(LM._reconstruye(cn, cd), Fg)
    if isinstance(f, expresiones_ast.Neg):
        Fg = _e01(f.arg, var)
        return None if Fg is None else expresiones_ast.Neg(Fg)
    try:
        _, G, _ = I.antiderivative(mvexpr_symbolic.to_symbolic(f), var, S.StepLog())
        return mvexpr_symbolic.from_symbolic(G)
    except Exception:  # noqa: BLE001
        return None


def _concuerdan(pares, rel: float) -> bool:
    """Tolerancia RELATIVA a la escala de la funcion (|a-b| <= rel*max|b| de la muestra); el suelo absoluto max(1.0, |b|) aceptaba cualquier
    primitiva de una funcion de orden < 1e-9 (x/1e13 -> x^2/1e13)."""
    escala = max((abs(b) for _, b in pares), default=0.0)
    return all(abs(a - b) <= rel * escala for a, b in pares) if escala > 0 else all(a == b for a, b in pares)


def _deriva_bien_numerica(F: expresiones_ast.Expr, f: expresiones_ast.Expr, var: str) -> bool:
    """F′ = f por diferencias centrales de orden 4 en varios puntos."""
    nombres = sorted(mvexpr_walk.variables(f) | mvexpr_walk.variables(F) | {var})
    pares = []
    for k in range(16):
        env = {n: 0.11 + 0.093 * k + 0.031 * i for i, n in enumerate(nombres)}
        h = 1e-3
        try:
            vals = []
            for d in (-2, -1, 1, 2):
                vals.append(mvexpr_evaluacion_especiales.valor_real(F, {**env, var: env[var] + d * h}))
            b = mvexpr_evaluacion_especiales.valor_real(f, env)
        except (ValueError, OverflowError, ZeroDivisionError):
            continue
        if b is None or any(v is None for v in vals):
            continue
        d = (vals[0] - 8 * vals[1] + 8 * vals[2] - vals[3]) / (12 * h)
        pares.append((d, b))
    return len(pares) >= 3 and _concuerdan(pares, 1e-7)


def _factores(e: expresiones_ast.Expr):
    if isinstance(e, expresiones_ast.Mul):
        yield from _factores(e.left)
        yield from _factores(e.right)
    else:
        yield e


def _deriva_bien(dF: expresiones_ast.Expr, f: expresiones_ast.Expr, var: str) -> bool:
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        iguales, _, _ = V.check_equivalence(dF, f)
        if iguales:
            return True
    except Exception:  # noqa: BLE001
        pass
    nombres = sorted(mvexpr_walk.variables(f) | mvexpr_walk.variables(dF))
    pares = []
    for k in range(16):
        env = {n: 0.11 + 0.093 * k + 0.031 * i for i, n in enumerate(nombres)}
        try:
            a, b = mvexpr_evaluacion_especiales.valor_real(dF, env), mvexpr_evaluacion_especiales.valor_real(f, env)
        except (ValueError, OverflowError, ZeroDivisionError):
            continue
        if a is None or b is None:
            continue                      # fuera del dominio de f: no cuenta
        pares.append((a, b))
    return len(pares) >= 3 and _concuerdan(pares, 1e-9)
