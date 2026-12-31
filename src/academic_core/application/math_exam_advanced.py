# SPDX-License-Identifier: MIT
"""Cadenas simbólicas avanzadas para Matemáticas: EDOs de orden superior, Laplace/Fourier, cálculo vectorial y autovalores."""

from __future__ import annotations

import ast
import re

from academic_core.application.exam_solver import ExamPartResult, ExamQuantity, ExamStep

_FUNC_RE = re.compile(
    r"\b([fghypFGH])\s*\(\s*([a-zA-Z])\s*\)\s*=\s*([^\n.;,]+?)(?=(?:\s+(?:en|at|para|cuando|entre|calcula|halla|obt[eé]n|determina)\b)|[.;,\n]|$)",
    re.I,
)
_MAT_RE = re.compile(r"\b([A-Z])\s*=\s*(\[\s*\[[^\]]+\](?:\s*,\s*\[[^\]]+\])*\s*\])")


def solve_advanced_math_part(
    asks: str, full_text: str, ctx: dict[str, str], label: str, inherited: tuple[str, ...],
) -> ExamPartResult | None:
    """Resuelve EDOs de orden superior, Laplace/Fourier simbólicas, cálculo vectorial (div/rot) y autovalores/diagonalización."""
    low = asks.lower()
    if not re.search(
        r"\bedo\b|ecuaci[oó]n\s+diferencial|y''|y'''|d\^2y|laplace|fourier|divergencia|rotacional|\bdiv\b|\bcurl\b|\brot\b|autovalor|valor(?:es)?\s+propio|diagonaliz|autovector|vector(?:es)?\s+propio|integral\s+de\s+l[ií]nea|circulaci[oó]n|trabajo.*campo|integral\s+de\s+superficie|flujo.*superficie",
        low,
    ) and not re.search(r"y''|y'''", full_text):
        return None
    import sympy as sp

    src = f"apartado {label})" if label else "motor"

    # 1) EDO de orden superior: y'' + a*y' + b*y = g(t) con condiciones iniciales opcionales y(0)=..., y'(0)=...
    if not re.search(r"laplace|fourier", low) and (
        re.search(r"\bedo\b|ecuaci[oó]n\s+diferencial|y''|y'''|d\^2y", low)
        or (re.search(r"y''|y'''", full_text) and re.search(r"resuelve|soluci[oó]n|halla\s+y", low))
    ):
        ode_m = re.search(
            r"([yY0-9\+\-\*/\^\s\(\)'t]+?)\s*=\s*([0-9a-zA-Z\+\-\*/\^\s\(\)\.]+?)"
            r"(?=[,.;]|(?:\s+(?:con|si|para|calcula|halla)\b)|$)",
            full_text,
        )
        if ode_m and ("'" in ode_m[1]):
            t = sp.Symbol("t", real=True)
            y = sp.Function("y")

            def _parse_ode(side: str) -> sp.Expr:
                s = side.strip().replace("^", "**")
                s = re.sub(r"y'''", "Derivative(y(t), (t, 3))", s)
                s = re.sub(r"y''", "Derivative(y(t), (t, 2))", s)
                s = re.sub(r"y'", "Derivative(y(t), t)", s)
                s = re.sub(r"\by\b(?!\s*\()", "y(t)", s)
                s = re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", s)
                return sp.sympify(
                    s,
                    locals={"t": t, "y": y, "Derivative": sp.Derivative, "exp": sp.exp, "sin": sp.sin, "cos": sp.cos},
                )

            try:
                eq = sp.Eq(_parse_ode(ode_m[1]), _parse_ode(ode_m[2]))
                ics: dict[sp.Expr, sp.Expr] = {}
                if m0 := re.search(r"y\(\s*0\s*\)\s*=\s*([-+]?\d+(?:[.,]\d+)?)", full_text):
                    ics[y(0)] = sp.sympify(m0[1].replace(",", "."))
                if m1 := re.search(r"y'\(\s*0\s*\)\s*=\s*([-+]?\d+(?:[.,]\d+)?)", full_text):
                    ics[y(t).diff(t).subs(t, 0)] = sp.sympify(m1[1].replace(",", "."))
                sol = sp.dsolve(eq, y(t), ics=ics or None)
                rhs = sp.simplify(sol.rhs)
                ctx["expr"] = str(rhs)
                ctx["var"] = "t"
                rhs_txt = str(rhs)
                steps = (
                    ExamStep(title="Planteamiento de la EDO", formula=f"{eq.lhs} = {eq.rhs}", result=f"CI: {ics or 'general'}", source="cálculo previo"),
                    ExamStep(title="Solución simbólica (dsolve)", formula="y(t)", result=f"y(t) = {rhs_txt}", source=src),
                )
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="maths",
                    summary=f"y(t) = {rhs_txt}",
                    values=(ExamQuantity("y_t", "y(t)", rhs_txt, source=src),),
                    steps=steps, inherited=inherited,
                )
            except Exception:  # noqa: BLE001
                pass

    # 2) Transformada de Laplace / Laplace inversa / Fourier simbólica (encadenable con ctx["expr"])
    if re.search(r"laplace|fourier", low):
        expr_raw = ctx.get("expr", "")
        var_name = ctx.get("var", "t")
        if fm := _FUNC_RE.search(asks):
            expr_raw, var_name = fm[3].strip(), fm[2].strip()
        if expr_raw:
            t_sym = sp.Symbol(var_name, real=True, positive=True)
            s_sym = sp.Symbol("s")
            w_sym = sp.Symbol("w", real=True)
            try:
                expr_sp = sp.sympify(
                    re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", expr_raw.replace("^", "**")),
                    locals={var_name: t_sym, "s": s_sym, "t": t_sym, "exp": sp.exp, "sin": sp.sin, "cos": sp.cos, "pi": sp.pi},
                )
                if "inversa" in low and "laplace" in low:
                    res_sp = sp.simplify(sp.inverse_laplace_transform(expr_sp, s_sym, t_sym))
                    key, lbl = "f_t", "L⁻¹{F(s)}"
                    ctx["expr"], ctx["var"] = str(res_sp), "t"
                elif "laplace" in low:
                    res_sp, _, _ = sp.laplace_transform(expr_sp, t_sym, s_sym)
                    res_sp = sp.simplify(res_sp)
                    key, lbl = "F_s", "L{f(t)}"
                    ctx["F_s"] = str(res_sp)
                    ctx["expr"], ctx["var"] = str(res_sp), "s"
                else:
                    res_sp = sp.simplify(sp.fourier_transform(expr_sp, t_sym, w_sym))
                    key, lbl = "F_w", "F{f(t)}"
                    ctx["expr"], ctx["var"] = str(res_sp), "w"
                res_txt = str(res_sp)
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="maths",
                    summary=f"{lbl} = {res_txt}",
                    values=(ExamQuantity(key, lbl, res_txt, source=src),),
                    steps=(ExamStep(title=f"Transformada simbólica {lbl}", formula=f"{lbl}({expr_raw})", result=f"{lbl} = {res_txt}", source=src),),
                    inherited=inherited,
                )
            except Exception:  # noqa: BLE001
                pass

    # 3) Cálculo vectorial: divergencia y rotacional de F = (Fx, Fy, Fz)
    if re.search(r"divergencia|rotacional|\bdiv\b|\bcurl\b|\brot\b", low):
        vf_re = re.compile(r"[FG]\s*(?:\(\s*x\s*,\s*y\s*,\s*z\s*\))?\s*=\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*,\s*([^,()]+)\s*\)")
        vf_m = vf_re.search(asks) or vf_re.search(full_text)
        if vf_m:
            ctx["vf_x"], ctx["vf_y"], ctx["vf_z"] = vf_m[1].strip(), vf_m[2].strip(), vf_m[3].strip()
        if all(k in ctx for k in ("vf_x", "vf_y", "vf_z")):
            x, y, z = sp.symbols("x y z", real=True)
            loc = {"x": x, "y": y, "z": z, "sin": sp.sin, "cos": sp.cos, "exp": sp.exp}
            try:
                fx = sp.sympify(re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", ctx["vf_x"].replace("^", "**")), locals=loc)
                fy = sp.sympify(re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", ctx["vf_y"].replace("^", "**")), locals=loc)
                fz = sp.sympify(re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", ctx["vf_z"].replace("^", "**")), locals=loc)
                steps_v: list[ExamStep] = []
                qs_v: list[ExamQuantity] = []
                if re.search(r"divergencia|\bdiv\b", low):
                    div_f = sp.simplify(sp.diff(fx, x) + sp.diff(fy, y) + sp.diff(fz, z))
                    ctx["div_F"] = str(div_f)
                    steps_v.append(ExamStep(title="Divergencia ∇·F", formula="∂Fx/∂x + ∂Fy/∂y + ∂Fz/∂z", result=f"div(F) = {div_f}", source=src))
                    qs_v.append(ExamQuantity("div_F", "div(F)", str(div_f), source=src))
                if re.search(r"rotacional|\bcurl\b|\brot\b", low):
                    rx = sp.simplify(sp.diff(fz, y) - sp.diff(fy, z))
                    ry = sp.simplify(sp.diff(fx, z) - sp.diff(fz, x))
                    rz = sp.simplify(sp.diff(fy, x) - sp.diff(fx, y))
                    curl_txt = f"({rx}, {ry}, {rz})"
                    ctx["curl_F"] = curl_txt
                    steps_v.append(ExamStep(title="Rotacional ∇×F", formula="(∂Fz/∂y−∂Fy/∂z, ∂Fx/∂z−∂Fz/∂x, ∂Fy/∂x−∂Fx/∂y)", result=f"rot(F) = {curl_txt}", source=src))
                    qs_v.append(ExamQuantity("curl_F", "rot(F)", curl_txt, source=src))
                if qs_v:
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary="; ".join(f"{q.label} = {q.formatted()}" for q in qs_v),
                        values=tuple(qs_v), steps=tuple(steps_v), inherited=inherited,
                    )
            except Exception:  # noqa: BLE001
                pass

    # 4) Autovalores, autovectores y diagonalización de matrices (encadenable con mat_A)
    if re.search(r"autovalor|valor(?:es)?\s+propio|diagonaliz|autovector|vector(?:es)?\s+propio", low):
        if mm := _MAT_RE.search(asks):
            ctx[f"mat_{mm[1]}"] = mm[2].strip()
        mat_str = ctx.get("mat_A")
        if mat_str:
            try:
                mat = sp.Matrix(ast.literal_eval(mat_str))
                if mat.rows == mat.cols:
                    eigs = mat.eigenvals()
                    eig_list = sorted(
                        [float(k.evalf()) for k, mult in eigs.items() for _ in range(mult) if k.is_real is not False],
                        reverse=True,
                    )
                    eig_txt = ", ".join(f"{k} (mult {m})" for k, m in eigs.items())
                    steps_e = [ExamStep(title="Autovalores de A", formula="det(A − λI) = 0", result=f"λ = {eig_txt}", source=src)]
                    qs_e = [ExamQuantity("eigenvals", "Autovalores", eig_txt, source=src)]
                    for idx, ev in enumerate(eig_list, 1):
                        qs_e.append(ExamQuantity(f"lambda_{idx}", f"λ_{idx}", ev, source=src))
                    if re.search(r"diagonaliz", low):
                        p_mat, d_mat = mat.diagonalize()
                        ctx["mat_P"], ctx["mat_D"] = str(p_mat.tolist()), str(d_mat.tolist())
                        steps_e.append(ExamStep(title="Diagonalización A = P·D·P⁻¹", formula="D = P⁻¹·A·P", result=f"D = {d_mat.tolist()}", source=src))
                        qs_e.append(ExamQuantity("mat_D", "Matriz diagonal D", str(d_mat.tolist()), source=src))
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary="; ".join(f"{q.label} = {q.formatted()}" for q in qs_e[:3]),
                        values=tuple(qs_e), steps=tuple(steps_e), inherited=inherited,
                    )
            except Exception:  # noqa: BLE001
                pass

    # 5) Integrales de línea parametrizadas ∫_C F(r(t))·r'(t) dt y de superficie ∬_S F(r(u,v))·(r_u × r_v) du dv
    if re.search(r"integral\s+de\s+l[ií]nea|circulaci[oó]n|trabajo.*campo|integral\s+de\s+superficie|flujo.*superficie", low):
        vf_re = re.compile(r"[FG]\s*(?:\(\s*x\s*,\s*y\s*,\s*z\s*\))?\s*=\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*,\s*([^,()]+)\s*\)")
        vf_m = vf_re.search(asks) or vf_re.search(full_text)
        if vf_m:
            ctx["vf_x"], ctx["vf_y"], ctx["vf_z"] = vf_m[1].strip(), vf_m[2].strip(), vf_m[3].strip()
        if all(k in ctx for k in ("vf_x", "vf_y", "vf_z")):
            x, y, z, t, u, v = sp.symbols("x y z t u v", real=True)
            loc = {"x": x, "y": y, "z": z, "t": t, "u": u, "v": v, "sin": sp.sin, "cos": sp.cos, "exp": sp.exp, "pi": sp.pi, "sqrt": sp.sqrt}

            def _sym(expr_s: str) -> sp.Expr:
                return sp.sympify(re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", expr_s.replace("^", "**")), locals=loc)

            # 5a) Integral de superficie: r(u, v) = (rx, ry, rz), u en [u0, u1], v en [v0, v1]
            rs_m = re.search(r"r\s*\(\s*u\s*,\s*v\s*\)\s*=\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*,\s*([^,()]+)\s*\)", full_text)
            if rs_m and re.search(r"superficie|flujo", low):
                u_m = re.search(r"\bu\s*(?:en|∈|entre|=)\s*\[?\s*([^,\]]+?)\s*(?:,|y)\s*([^\].\s;]+)\s*\]?", full_text, re.I)
                v_m = re.search(r"\bv\s*(?:en|∈|entre|=)\s*\[?\s*([^,\]]+?)\s*(?:,|y)\s*([^\].\s;]+)\s*\]?", full_text, re.I)
                if u_m and v_m:
                    try:
                        rx, ry, rz = _sym(rs_m[1]), _sym(rs_m[2]), _sym(rs_m[3])
                        fx, fy, fz = _sym(ctx["vf_x"]), _sym(ctx["vf_y"]), _sym(ctx["vf_z"])
                        sub_r = {x: rx, y: ry, z: rz}
                        f_vec = sp.Matrix([fx.subs(sub_r), fy.subs(sub_r), fz.subs(sub_r)])
                        ru = sp.Matrix([sp.diff(rx, u), sp.diff(ry, u), sp.diff(rz, u)])
                        rv = sp.Matrix([sp.diff(rx, v), sp.diff(ry, v), sp.diff(rz, v)])
                        normal = ru.cross(rv)
                        integrand = sp.simplify(f_vec.dot(normal))
                        val_sp = sp.simplify(sp.integrate(integrand, (u, _sym(u_m[1]), _sym(u_m[2])), (v, _sym(v_m[1]), _sym(v_m[2]))))
                        val_num = float(val_sp.evalf()) if val_sp.is_number else str(val_sp)
                        ctx["flux_S"] = str(val_sp)
                        steps_s = (
                            ExamStep(title="Vector normal r_u × r_v", formula="r_u × r_v", result=str(tuple(normal)), source="cálculo previo"),
                            ExamStep(title="Integrando de flujo F(r(u,v))·(r_u × r_v)", formula="∬ F·dS", result=str(integrand), source="cálculo previo"),
                            ExamStep(title="Integral de superficie exacta", formula="∬_S F·dS", result=f"Φ = {val_sp}", source=src),
                        )
                        return ExamPartResult(
                            label=label, asks=asks, solved=True, domain="maths",
                            summary=f"Φ = {val_sp}",
                            values=(ExamQuantity("flux_S", "Flujo ∬_S F·dS", val_num, source=src),),
                            steps=steps_s, inherited=inherited,
                        )
                    except Exception:  # noqa: BLE001
                        pass

            # 5b) Integral de línea: r(t) = (rx, ry, rz), t en [a, b]
            rt_m = re.search(r"r\s*\(\s*t\s*\)\s*=\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*,\s*([^,()]+)\s*\)", full_text)
            t_m = re.search(r"\bt\s*(?:en|∈|entre|=)\s*\[?\s*([^,\]]+?)\s*(?:,|y)\s*([^\].\s;]+)\s*\]?", full_text, re.I)
            if rt_m and t_m:
                try:
                    rx, ry, rz = _sym(rt_m[1]), _sym(rt_m[2]), _sym(rt_m[3])
                    fx, fy, fz = _sym(ctx["vf_x"]), _sym(ctx["vf_y"]), _sym(ctx["vf_z"])
                    sub_r = {x: rx, y: ry, z: rz}
                    f_vec = sp.Matrix([fx.subs(sub_r), fy.subs(sub_r), fz.subs(sub_r)])
                    dr = sp.Matrix([sp.diff(rx, t), sp.diff(ry, t), sp.diff(rz, t)])
                    integrand = sp.simplify(f_vec.dot(dr))
                    val_sp = sp.simplify(sp.integrate(integrand, (t, _sym(t_m[1]), _sym(t_m[2]))))
                    val_num = float(val_sp.evalf()) if val_sp.is_number else str(val_sp)
                    ctx["line_int"] = str(val_sp)
                    steps_l = (
                        ExamStep(title="Derivada de la curva r'(t)", formula="r'(t)", result=str(tuple(dr)), source="cálculo previo"),
                        ExamStep(title="Integrando F(r(t))·r'(t)", formula="∫ F·dr", result=str(integrand), source="cálculo previo"),
                        ExamStep(title="Integral de línea exacta", formula="∫_C F·dr", result=f"W = {val_sp}", source=src),
                    )
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary=f"∫_C F·dr = {val_sp}",
                        values=(ExamQuantity("line_int", "∫_C F·dr", val_num, source=src),),
                        steps=steps_l, inherited=inherited,
                    )
                except Exception:  # noqa: BLE001
                    pass

            # 5c) Curvas estándar sin parametrización explícita: segmento de P1 a P2, circunferencia de radio R, elipse de semiejes a y b
            seg_m = re.search(
                r"segmento\s+(?:recto\s+)?(?:de|desde)\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*,\s*([^,()]+)\s*\)\s*(?:a|hasta)\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*,\s*([^,()]+)\s*\)",
                full_text,
                re.I,
            )
            circ_m = re.search(r"circunferencia\s+de\s+radio\s+(?:R\s*=\s*)?(\d+(?:[.,]\d+)?)", full_text, re.I)
            ell_m = re.search(r"elipse\s+de\s+semiejes\s+(?:a\s*=\s*)?(\d+(?:[.,]\d+)?)\s+y\s+(?:b\s*=\s*)?(\d+(?:[.,]\d+)?)", full_text, re.I)
            if seg_m or circ_m or ell_m:
                try:
                    fx, fy, fz = _sym(ctx["vf_x"]), _sym(ctx["vf_y"]), _sym(ctx["vf_z"])
                    if seg_m:
                        p1 = [_sym(seg_m[1]), _sym(seg_m[2]), _sym(seg_m[3])]
                        p2 = [_sym(seg_m[4]), _sym(seg_m[5]), _sym(seg_m[6])]
                        rx, ry, rz = [p1[i] + t * (p2[i] - p1[i]) for i in range(3)]
                        t0, t1 = sp.Integer(0), sp.Integer(1)
                        desc = f"r(t) = ({rx}, {ry}, {rz}), t ∈ [0, 1]"
                    elif ell_m:
                        sa, sb = sp.sympify(ell_m[1].replace(",", ".")), sp.sympify(ell_m[2].replace(",", "."))
                        rx, ry, rz = sa * sp.cos(t), sb * sp.sin(t), sp.Integer(0)
                        t0, t1 = sp.Integer(0), 2 * sp.pi
                        desc = f"r(t) = ({rx}, {ry}, 0), t ∈ [0, 2π]"
                    else:
                        rad = sp.sympify(circ_m[1].replace(",", "."))
                        rx, ry, rz = rad * sp.cos(t), rad * sp.sin(t), sp.Integer(0)
                        t0, t1 = sp.Integer(0), 2 * sp.pi
                        desc = f"r(t) = ({rx}, {ry}, 0), t ∈ [0, 2π]"
                    sub_r = {x: rx, y: ry, z: rz}
                    f_vec = sp.Matrix([fx.subs(sub_r), fy.subs(sub_r), fz.subs(sub_r)])
                    dr = sp.Matrix([sp.diff(rx, t), sp.diff(ry, t), sp.diff(rz, t)])
                    integrand = sp.simplify(f_vec.dot(dr))
                    val_sp = sp.simplify(sp.integrate(integrand, (t, t0, t1)))
                    val_num = float(val_sp.evalf()) if val_sp.is_number else str(val_sp)
                    ctx["line_int"] = str(val_sp)
                    steps_c = (
                        ExamStep(title="Parametrización automática de la curva", formula="r(t)", result=desc, source="cálculo previo"),
                        ExamStep(title="Integral de línea exacta", formula="∫_C F·dr", result=f"W = {val_sp}", source=src),
                    )
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary=f"∫_C F·dr = {val_sp}",
                        values=(ExamQuantity("line_int", "∫_C F·dr", val_num, source=src),),
                        steps=steps_c, inherited=inherited,
                    )
                except Exception:  # noqa: BLE001
                    pass

            # 5d) Superficies cerradas estándar por Teorema de la Divergencia (Gauss): esfera, cubo, cilindro, cono
            sph_m = re.search(r"esfera\s+de\s+radio\s+(?:R\s*=\s*)?(\d+(?:[.,]\d+)?)", full_text, re.I)
            cube_m = re.search(r"cubo\s+de\s+lado\s+(?:L\s*=\s*)?(\d+(?:[.,]\d+)?)", full_text, re.I)
            cyl_m = re.search(r"cilindro\s+de\s+radio\s+(?:R\s*=\s*)?(\d+(?:[.,]\d+)?)\s+y\s+altura\s+(?:H\s*=\s*)?(\d+(?:[.,]\d+)?)", full_text, re.I)
            cone_m = re.search(r"cono\s+de\s+radio\s+(?:R\s*=\s*)?(\d+(?:[.,]\d+)?)\s+y\s+altura\s+(?:H\s*=\s*)?(\d+(?:[.,]\d+)?)", full_text, re.I)
            if (sph_m or cube_m or cyl_m or cone_m) and re.search(r"superficie|flujo|gauss", low):
                try:
                    fx, fy, fz = _sym(ctx["vf_x"]), _sym(ctx["vf_y"]), _sym(ctx["vf_z"])
                    div_f = sp.simplify(sp.diff(fx, x) + sp.diff(fy, y) + sp.diff(fz, z))
                    if sph_m:
                        rad = sp.sympify(sph_m[1].replace(",", "."))
                        rr, phi, th = sp.symbols("rr phi th", real=True, positive=True)
                        div_sph = div_f.subs({x: rr * sp.sin(phi) * sp.cos(th), y: rr * sp.sin(phi) * sp.sin(th), z: rr * sp.cos(phi)})
                        val_sp = sp.simplify(sp.integrate(div_sph * rr ** 2 * sp.sin(phi), (rr, 0, rad), (phi, 0, sp.pi), (th, 0, 2 * sp.pi)))
                        vol_desc = f"esfera R = {rad}"
                    elif cyl_m:
                        rad, h_cyl = sp.sympify(cyl_m[1].replace(",", ".")), sp.sympify(cyl_m[2].replace(",", "."))
                        rr, th = sp.symbols("rr th", real=True, positive=True)
                        div_cyl = div_f.subs({x: rr * sp.cos(th), y: rr * sp.sin(th)})
                        val_sp = sp.simplify(sp.integrate(div_cyl * rr, (rr, 0, rad), (th, 0, 2 * sp.pi), (z, 0, h_cyl)))
                        vol_desc = f"cilindro R = {rad}, H = {h_cyl}"
                    elif cone_m:
                        rad, h_con = sp.sympify(cone_m[1].replace(",", ".")), sp.sympify(cone_m[2].replace(",", "."))
                        rr, th = sp.symbols("rr th", real=True, positive=True)
                        div_con = div_f.subs({x: rr * sp.cos(th), y: rr * sp.sin(th)})
                        val_sp = sp.simplify(sp.integrate(div_con * rr, (rr, 0, rad * (1 - z / h_con)), (th, 0, 2 * sp.pi), (z, 0, h_con)))
                        vol_desc = f"cono R = {rad}, H = {h_con}"
                    else:
                        side = sp.sympify(cube_m[1].replace(",", "."))
                        val_sp = sp.simplify(sp.integrate(div_f, (x, 0, side), (y, 0, side), (z, 0, side)))
                        vol_desc = f"cubo [0, {side}]³"
                    val_num = float(val_sp.evalf()) if val_sp.is_number else str(val_sp)
                    ctx["flux_S"] = str(val_sp)
                    steps_g = (
                        ExamStep(title="Divergencia ∇·F", formula="∂Fx/∂x + ∂Fy/∂y + ∂Fz/∂z", result=f"∇·F = {div_f}", source="cálculo previo"),
                        ExamStep(title=f"Teorema de Gauss ({vol_desc})", formula="∬_S F·dS = ∭_V (∇·F) dV", result=f"Φ = {val_sp}", source=src),
                    )
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary=f"Φ = {val_sp}",
                        values=(ExamQuantity("flux_S", "Flujo ∬_S F·dS", val_num, source=src),),
                        steps=steps_g, inherited=inherited,
                    )
                except Exception:  # noqa: BLE001
                    pass

            # 5e) Superficie explícita z = g(x, y) sobre rectángulo [x0, x1] x [y0, y1]
            zg_m = re.search(
                r"superficie\s+z\s*=\s*([^\n,;]+?)\s+sobre\s*\[\s*([^,\]]+)\s*,\s*([^\]]+)\s*\]\s*[x×\*]\s*\[\s*([^,\]]+)\s*,\s*([^\]]+)\s*\]",
                full_text,
                re.I,
            )
            if zg_m and re.search(r"superficie|flujo", low):
                try:
                    g_xy = _sym(zg_m[1])
                    fx, fy, fz = _sym(ctx["vf_x"]), _sym(ctx["vf_y"]), _sym(ctx["vf_z"])
                    sub_z = {z: g_xy}
                    integrand = sp.simplify(
                        -fx.subs(sub_z) * sp.diff(g_xy, x) - fy.subs(sub_z) * sp.diff(g_xy, y) + fz.subs(sub_z)
                    )
                    val_sp = sp.simplify(sp.integrate(integrand, (x, _sym(zg_m[2]), _sym(zg_m[3])), (y, _sym(zg_m[4]), _sym(zg_m[5]))))
                    val_num = float(val_sp.evalf()) if val_sp.is_number else str(val_sp)
                    ctx["flux_S"] = str(val_sp)
                    steps_z = (
                        ExamStep(title="Normal hacia arriba (−g_x, −g_y, 1)", formula=f"z = {g_xy}", result=f"Integrando = {integrand}", source="cálculo previo"),
                        ExamStep(title="Flujo sobre superficie explícita", formula="∬_D F·(−g_x, −g_y, 1) dx dy", result=f"Φ = {val_sp}", source=src),
                    )
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary=f"Φ = {val_sp}",
                        values=(ExamQuantity("flux_S", "Flujo ∬_S F·dS", val_num, source=src),),
                        steps=steps_z, inherited=inherited,
                    )
                except Exception:  # noqa: BLE001
                    pass

    return None


__all__ = ["solve_advanced_math_part"]
