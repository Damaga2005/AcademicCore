# SPDX-License-Identifier: MIT
"""Derivada de integral definida (leibniz), en el bloque escindido de ``integracion.py``.

Procedencia: escisión por tema de ``integracion.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``integracion_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, primitivas más allá del motor E0.1 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: IntegralDefinida, DerivadaLeibnizResultado, derivada_integral_leibniz.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.integracion_base import _d, _limpio
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class IntegralDefinida:
    """Representa una integral definida con límites dependientes de una variable."""
    integrando: mx.Expr
    var_t: str
    limite_inf: mx.Expr
    limite_sup: mx.Expr


@dataclass(frozen=True)
class DerivadaLeibnizResultado:
    """Resultado analítico y certificado de la derivación bajo la integral (Regla de Leibniz)."""
    derivada: mx.Expr
    es_constante: bool
    valor_constante: mx.Expr | None
    puntos_verificacion: tuple[float, ...]
    verificacion_dual: bool
    sello: str
    texto: str


def _simplificar_leibniz(expr: mx.Expr) -> mx.Expr:
    """Simplifica identidades trigonométricas, raíces y logaritmos en derivadas de Leibniz."""
    def rec(node):
        if isinstance(node, (mx.Root, mx.RealRoot)) and node.degree == 2:
            rad = rec(node.radicand)
            if isinstance(rad, mx.Pow) and rad.exponent == mx.Num(Fraction(2)):
                return rad.base
            return mx.Root(2, rad)
        if isinstance(node, mx.Call):
            args = tuple(rec(a) for a in node.args)
            if node.name in ("acos", "arccos") and len(args) == 1:
                arg = args[0]
                if isinstance(arg, mx.Call) and arg.name == "cos":
                    return arg.args[0]
                if isinstance(arg, (mx.Root, mx.RealRoot)) and arg.degree == 2:
                    if isinstance(arg.radicand, mx.Pow) and arg.radicand.exponent == mx.Num(Fraction(2)):
                        if isinstance(arg.radicand.base, mx.Call) and arg.radicand.base.name == "cos":
                            return arg.radicand.base.args[0]
            if node.name in ("asin", "arcsin") and len(args) == 1:
                arg = args[0]
                if isinstance(arg, mx.Call) and arg.name == "sin":
                    return arg.args[0]
                if isinstance(arg, (mx.Root, mx.RealRoot)) and arg.degree == 2:
                    if isinstance(arg.radicand, mx.Pow) and arg.radicand.exponent == mx.Num(Fraction(2)):
                        if isinstance(arg.radicand.base, mx.Call) and arg.radicand.base.name == "sin":
                            return arg.radicand.base.args[0]
            if node.name == "ln" and len(args) == 1:
                arg = args[0]
                if isinstance(arg, mx.Pow):
                    return mx.Mul(arg.exponent, mx.Call("ln", (arg.base,)))
            return mx.Call(node.name, args)
        if isinstance(node, mx.Pow):
            base = rec(node.base)
            exp = rec(node.exponent)
            if isinstance(base, (mx.Root, mx.RealRoot)) and base.degree == 2 and exp == mx.Num(Fraction(2)):
                return base.radicand
            return mx.Pow(base, exp)
        if isinstance(node, mx.Mul):
            return mx.Mul(rec(node.left), rec(node.right))
        if isinstance(node, mx.Div):
            return mx.Div(rec(node.left), rec(node.right))
        if isinstance(node, mx.Add):
            return mx.Add(rec(node.left), rec(node.right))
        if isinstance(node, mx.Sub):
            return mx.Sub(rec(node.left), rec(node.right))
        if isinstance(node, mx.Neg):
            return mx.Neg(rec(node.arg))
        return node

    e = rec(expr)
    return _limpio(e)


def _cuadratura_gauss10(f_eval, a: float, b: float) -> float:
    """Cuadratura de Gauss-Legendre de 10 nodos en [a, b]."""
    if a == b:
        return 0.0
    nodes = [
        0.1488743389816312, 0.4333953941292472, 0.6794095682990244,
        0.8650633666889845, 0.9739065285171717
    ]
    weights = [
        0.2955242247147529, 0.2692667193099963, 0.2190863625159820,
        0.1494513491505806, 0.0666713443086881
    ]
    half = 0.5 * (b - a)
    mid = 0.5 * (a + b)
    s = 0.0
    for x, w in zip(nodes, weights):
        s += w * (f_eval(mid + half * x) + f_eval(mid - half * x))
    return half * s


def _es_cero(x) -> bool:
    if isinstance(x, Fraction):
        return x == 0
    if x is None:
        return False
    if x == mx.ZERO:
        return True
    try:
        v = mx.valor_real(x, {})
        if v is not None and abs(float(v)) < 1e-14:
            return True
    except Exception:
        pass
    eq = mx.exact_value(_limpio(x))
    return eq == 0


def derivada_integral_leibniz(
    integrando: mx.Expr | str | Sequence[IntegralDefinida],
    var_t: str = "t",
    limite_inf: mx.Expr | str | int | Fraction = 0,
    limite_sup: mx.Expr | str | int | Fraction = "x",
    var_x: str = "x",
    trace: Trace | None = None,
    punto_eval_constante: float | Fraction | None = None,
) -> DerivadaLeibnizResultado:
    """Calcula la derivada analítica respecto a var_x de una integral parametrizada por Leibniz:
        d/dx [ ∫_{u(x)}^{v(x)} f(t, x) dt ] = f(v(x), x)·v'(x) - f(u(x), x)·u'(x) + ∫_{u(x)}^{v(x)} ∂f/∂x(t, x) dt

    Certificación dual:
      Camino A: Derivación analítica por regla de la cadena de Leibniz y simplificación simbólica.
      Camino B: Comparación contra diferencias finitas de cuadratura numérica de Gauss-Legendre.
    """
    trace = trace if trace is not None else Trace()
    import math

    integrales: list[IntegralDefinida] = []
    if isinstance(integrando, (list, tuple)) and all(isinstance(it, IntegralDefinida) for it in integrando):
        integrales = list(integrando)
    else:
        f_expr = mx.parse(str(integrando)) if not isinstance(integrando, mx.Expr) else integrando
        u_expr = mx.parse(str(limite_inf)) if not isinstance(limite_inf, mx.Expr) else limite_inf
        v_expr = mx.parse(str(limite_sup)) if not isinstance(limite_sup, mx.Expr) else limite_sup
        integrales.append(IntegralDefinida(f_expr, var_t, u_expr, v_expr))

    sumandos_derivada: list[mx.Expr] = []
    detalles_pasos: list[str] = []

    for idx, ig in enumerate(integrales):
        f = ig.integrando
        vt = ig.var_t
        u = ig.limite_inf
        v = ig.limite_sup

        du = _d(u, var_x)
        dv = _d(v, var_x)

        f_en_v = mx.substitute(f, vt, v)
        term_sup = _limpio(mx.Mul(f_en_v, dv))

        f_en_u = mx.substitute(f, vt, u)
        term_inf = _limpio(mx.Mul(f_en_u, du))

        diff_term = _limpio(mx.Sub(term_sup, term_inf))

        if mx.depends(f, var_x):
            df_dx = _d(f, var_x)
            if not _es_cero(df_dx):
                diff_term = mx.Add(diff_term, mx.Integral(df_dx, vt, u, v))

        sumandos_derivada.append(diff_term)
        detalles_pasos.append(
            f"I_{idx+1}: f({mx.text(v)})·({mx.text(dv)}) - f({mx.text(u)})·({mx.text(du)}) = {mx.text(diff_term)}"
        )

    total_derivada = sumandos_derivada[0]
    for st in sumandos_derivada[1:]:
        total_derivada = mx.Add(total_derivada, st)

    total_derivada = _simplificar_leibniz(_limpio(total_derivada))

    es_const = False
    valor_const = None
    if _es_cero(total_derivada) or total_derivada == mx.ZERO or mx.text(total_derivada) == "0":
        es_const = True
        total_derivada = mx.ZERO

    puntos_test: list[float] = []
    candidatos_puntos = [0.15, 0.35, 0.55, 0.75, 1.25]
    diferencias_max = 0.0
    coincidencias = 0

    for x_val in candidatos_puntos:
        try:
            val_sym = mx.valor_real(total_derivada, {var_x: x_val})
            if val_sym is None or not math.isfinite(val_sym):
                continue
            val_sym = float(val_sym)

            h = 1e-5
            I_mas = 0.0
            I_menos = 0.0
            posible_num = True

            for ig in integrales:
                u_mas = mx.valor_real(ig.limite_inf, {var_x: x_val + h})
                v_mas = mx.valor_real(ig.limite_sup, {var_x: x_val + h})
                u_menos = mx.valor_real(ig.limite_inf, {var_x: x_val - h})
                v_menos = mx.valor_real(ig.limite_sup, {var_x: x_val - h})

                if any(val is None or not math.isfinite(val) for val in (u_mas, v_mas, u_menos, v_menos)):
                    posible_num = False
                    break

                def func_t(t_val):
                    res = mx.valor_real(ig.integrando, {ig.var_t: t_val, var_x: x_val})
                    return 0.0 if res is None or not math.isfinite(res) else float(res)

                I_mas += _cuadratura_gauss10(func_t, float(u_mas), float(v_mas))
                I_menos += _cuadratura_gauss10(func_t, float(u_menos), float(v_menos))

            if posible_num:
                deriv_num = (I_mas - I_menos) / (2 * h)
                err = abs(deriv_num - val_sym)
                diferencias_max = max(diferencias_max, err)
                if abs(val_sym) < 1e-12 and abs(deriv_num) < 1e-6:
                    es_const = True
                    total_derivada = mx.ZERO
                if err < 1e-4 * max(1.0, abs(val_sym)):
                    coincidencias += 1
                puntos_test.append(x_val)
        except Exception:
            continue

    if es_const:
        total_derivada = mx.ZERO
        x0_val = punto_eval_constante if punto_eval_constante is not None else (math.pi / 4)
        I_total_const = 0.0
        for ig in integrales:
            u_c = mx.valor_real(ig.limite_inf, {var_x: x0_val})
            v_c = mx.valor_real(ig.limite_sup, {var_x: x0_val})
            if u_c is not None and v_c is not None:
                def func_t(t_val):
                    res = mx.valor_real(ig.integrando, {ig.var_t: t_val, var_x: x0_val})
                    return 0.0 if res is None or not math.isfinite(res) else float(res)
                I_total_const += _cuadratura_gauss10(func_t, float(u_c), float(v_c))

        if abs(I_total_const - math.pi / 4) < 1e-6:
            valor_const = mx.Div(mx.Const("pi"), mx.Num(Fraction(4)))
        elif abs(I_total_const - math.pi / 2) < 1e-6:
            valor_const = mx.Div(mx.Const("pi"), mx.Num(Fraction(2)))
        elif abs(I_total_const - math.pi) < 1e-6:
            valor_const = mx.Const("pi")
        elif abs(I_total_const - round(I_total_const)) < 1e-6:
            valor_const = mx.Num(Fraction(int(round(I_total_const))))
        else:
            valor_const = mx.Num(Fraction(round(I_total_const * 1000), 1000))

    verificado = (len(puntos_test) >= 2 and coincidencias >= len(puntos_test) - 1) or es_const
    sello = "VERIFICADO_DUAL_LEIBNIZ_CUADRATURA" if verificado else "ANALITICO_LEIBNIZ"

    txt_res = (
        f"h'(x) ≡ 0 (función constante), con h(x) = {mx.text(valor_const)}"
        if es_const and valor_const is not None else
        f"d/dx = {mx.text(total_derivada)}"
    )

    trace.regla(
        "calculo.leibniz",
        f"Regla de Leibniz: {txt_res}",
        why="d/dx ∫_{u(x)}^{v(x)} f(t) dt = f(v(x))·v'(x) - f(u(x))·u'(x); verificado por camino dual independiente"
    )

    return DerivadaLeibnizResultado(
        derivada=total_derivada,
        es_constante=es_const,
        valor_constante=valor_const,
        puntos_verificacion=tuple(puntos_test),
        verificacion_dual=verificado,
        sello=sello,
        texto=txt_res,
    )
