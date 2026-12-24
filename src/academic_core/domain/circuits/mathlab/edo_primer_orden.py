# SPDX-License-Identifier: MIT
"""Euler-cauchy y ecuaciones especiales, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: PrimerOrden, primer_orden, euler_cauchy, clairaut.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.edo_base import (
    Ecuacion,
    _bonito,
    _d,
    _eq0,
    _error,
    _no,
    _nodos,
    _prim,
    _simbolo,
    _sin_abs,
    leer,
    limpio,
)
from academic_core.domain.circuits.mathlab.edo_lineal_constante import (
    _verifica_simbolica,
    variacion_parametros,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


@dataclass
class PrimerOrden:
    tipo: str
    solucion: str            # explícita «y = …» o implícita «Φ(t, y) = C»
    explicita: expresiones_ast.Expr | None
    implicita: expresiones_ast.Expr | None
    pasos: list = field(default_factory=list)




#: f(0) y f(1) exactos de las funciones que aparecen en las soluciones de EDO.




















def primer_orden(texto: str, t: str = "t", y: str = "y", inicial: tuple | None = None,
                 trace: Trace | None = None) -> PrimerOrden:
    """Clasifica y resuelve M(t, y) + N(t, y)·y′ = 0; ``inicial`` = (t₀, y₀)."""
    trace = trace if trace is not None else Trace()
    ec = leer(texto, t, y)
    if ec.orden != 1:
        raise _error("BAD_INPUT", "no es de primer orden")
    Y0, Y1 = _simbolo(0), _simbolo(1)
    N = _d(ec.E, Y1)
    if Y1 in mvexpr_walk.variables(N):
        try:
            r = clairaut(texto, t, y, trace)
        except UnsupportedError:
            try:
                r = _lagrange(ec, t, y, trace)
            except UnsupportedError:
                raise _no("la ecuación no es lineal en y′ ni de Clairaut: sin método exacto (usa "
                          "los métodos numéricos)") from None
        return r
    M = limpio(mvexpr_walk.substitute(ec.E, Y1, expresiones_ast.Num(Fraction(0))))
    Ys = expresiones_ast.Sym(y)
    M = limpio(mvexpr_walk.substitute(M, Y0, Ys))
    N = limpio(mvexpr_walk.substitute(N, Y0, Ys))
    F = _bonito(expresiones_ast.Neg(expresiones_ast.Div(M, N)))
    trace.regla("edo1.forma", f"y′ = F({t}, {y}) = {mvexpr_presentacion.text(F)}; M = {mvexpr_presentacion.text(M)}, "
                f"N = {mvexpr_presentacion.text(N)}", why="M + N·y′ = 0")
    for metodo in (_lineal1, _separable, _bernoulli, _exacta, _homogenea, _mu_mixto,
                   _homogenea_desplazada, _argumento_lineal, _riccati):
        try:
            r = metodo(F, M, N, t, y, trace)
        except UnsupportedError:
            r = None
        if r is not None:
            break
    else:
        raise _no("no es de ningún tipo con solución exacta conocido (separable, lineal, "
                  "Bernoulli, exacta con μ(t), μ(y), μ(ty), μ(t+y), homogénea o reducible, "
                  "y′ = f(at+by), Riccati con particular sencilla, Clairaut): usa los métodos "
                  "numéricos")
    if inicial is not None:
        r = _con_inicial(r, t, y, inicial, trace)
    _verifica1(r, F, t, y, trace)
    return r


def _lineal1(F, M, N, t, y, trace):
    dF = _d(F, y)
    if mvexpr_walk.depends(_bonito(dF), y) and not _eq0(_d(dF, y)):
        return None
    if mvexpr_walk.depends(_bonito(dF), y):
        return None
    P = _bonito(expresiones_ast.Neg(dF))
    q = _bonito(mvexpr_walk.substitute(F, y, expresiones_ast.Num(Fraction(0))))
    if Q.es_cero(P) if not mvexpr_walk.variables(P) else False:
        sol = _bonito(expresiones_ast.Add(_prim(q, t), expresiones_ast.Sym("C")))
        trace.regla("edo1.integral", f"y′ = {mvexpr_presentacion.text(q)} ⇒ y = {mvexpr_presentacion.text(sol)}")
        return PrimerOrden("integración directa", f"y = {mvexpr_presentacion.text(sol)}", sol, None)
    mu = _sin_abs(_bonito(expresiones_ast.Call("exp", (_sin_abs(_prim(P, t)),))))
    trace.regla("edo1.lineal", f"y′ + ({mvexpr_presentacion.text(P)})·y = {mvexpr_presentacion.text(q)}: μ = e^(∫P) = {mvexpr_presentacion.text(mu)}",
                why="lineal de primer orden: (μ·y)′ = μ·q con el factor integrante μ")
    integral = _prim(expresiones_ast.Mul(mu, q), t) if not Q.es_cero(q) else expresiones_ast.Num(Fraction(0))
    sol = _bonito(expresiones_ast.Div(expresiones_ast.Add(integral, expresiones_ast.Sym("C")), mu))
    trace.regla("edo1.solucion", f"y = (∫μq dt + C)/μ = {mvexpr_presentacion.text(sol)}")
    return PrimerOrden("lineal", f"y = {mvexpr_presentacion.text(sol)}", sol, None)


def _separable(F, M, N, t, y, trace):
    from academic_core.domain.circuits.mathlab import multiple as MI

    if Q.es_cero(F) if not mvexpr_walk.variables(F) else False:
        return None
    try:
        # F = g(t)·h(y) ⇔ F·F_ty − F_t·F_y ≡ 0 (∂²ln|F|/∂t∂y = 0 sin logaritmos)
        cruzada = expresiones_ast.Sub(expresiones_ast.Mul(F, _d(_d(F, t), y)), expresiones_ast.Mul(_d(F, t), _d(F, y)))
    except Exception:  # noqa: BLE001
        return None
    if not _eq0(cruzada):
        return None
    # F = g(t)·h(y): h(y) = F(t₀, y), g(t) = F/h
    for t0 in (Fraction(0), Fraction(1), Fraction(2), Fraction(1, 2)):
        try:
            h = _bonito(mvexpr_walk.substitute(F, t, Q.num(t0)))
        except Exception:  # noqa: BLE001
            continue
        if Q.es_cero(h) if not mvexpr_walk.variables(h) else False:
            continue
        vars_h = mvexpr_walk.variables(h) - {y, t}
        env_params = {v: 1.23 + 0.17 * i for i, v in enumerate(sorted(vars_h))}
        if any(mvexpr_evaluacion_especiales.valor_real(h, {**env_params, y: z}) is None for z in (0.37, 1.3)):
            continue        # F(t₀, y) no está definida (t₀ = 0 en 1/t)
        try:
            g = _bonito(expresiones_ast.Div(F, h))
            dg = _d(g, y)
        except Exception:  # noqa: BLE001
            continue
        if not mvexpr_walk.depends(MI._limpio(g), y) or _eq0(dg):
            g = _bonito(mvexpr_walk.substitute(g, y, expresiones_ast.Num(Fraction(1, 3)))) if mvexpr_walk.depends(g, y) else g
            break
    else:
        return None
    trace.regla("edo1.separable", f"y′ = ({mvexpr_presentacion.text(g)})·({mvexpr_presentacion.text(h)})",
                why="∂²(ln|F|)/∂t∂y = 0: F separa en g(t)·h(y)")
    H = _prim(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), h), y)
    G = _prim(g, t)
    trace.regla("edo1.integra", f"∫dy/h(y) = ∫g(t)dt: {mvexpr_presentacion.text(H)} = {mvexpr_presentacion.text(G)} + C",
                why="separando variables (h(y) ≠ 0; los ceros de h son soluciones constantes)")
    explicita = _despeja(H, G, y)
    ceros = _ceros_h(h, y)
    pasos = [f"soluciones constantes: y = {', '.join(ceros)}"] if ceros else []
    if pasos:
        trace.regla("edo1.equilibrios", pasos[0], why="h(y) = 0 anula y′")
    imp = _bonito(expresiones_ast.Sub(H, G))
    if explicita is not None:
        return PrimerOrden("separable", f"y = {mvexpr_presentacion.text(explicita)}", explicita, imp, pasos)
    return PrimerOrden("separable", f"{mvexpr_presentacion.text(imp)} = C", None, imp, pasos)




def _exp_de_logs(H):
    """e^H con H = Σ cᵢ·ln uᵢ + resto: Π uᵢ^cᵢ·e^resto."""
    if isinstance(H, expresiones_ast.Add):
        return expresiones_ast.Mul(_exp_de_logs(H.left), _exp_de_logs(H.right))
    if isinstance(H, expresiones_ast.Sub):
        return expresiones_ast.Div(_exp_de_logs(H.left), _exp_de_logs(H.right))
    if isinstance(H, expresiones_ast.Neg):
        return expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), _exp_de_logs(H.arg))
    if isinstance(H, expresiones_ast.Call) and H.name == "ln":
        return H.args[0]
    if isinstance(H, expresiones_ast.Mul) and not mvexpr_walk.variables(H.left) and isinstance(H.right, expresiones_ast.Call) \
            and H.right.name == "ln":
        return expresiones_ast.Pow(H.right.args[0], H.left)
    return expresiones_ast.Call("exp", (H,))


def _ceros_h(h, y) -> list[str]:
    from academic_core.domain.circuits.mathlab import raices as RZ

    try:
        c = RZ.ceros(h, y)
    except Exception:  # noqa: BLE001
        return []
    return [mvexpr_presentacion.text(r.valor) for r in c.raices if r.exacta][:6]


def _despeja(H: expresiones_ast.Expr, G: expresiones_ast.Expr, y: str) -> expresiones_ast.Expr | None:
    """H(y) = G(t) + C → y explícita en los casos de clase (ln|y|, 1/y, yⁿ, lineal)."""
    C = expresiones_ast.Sym("C")
    K = expresiones_ast.Sym("K")
    Hs = limpio(H)
    # ln|y| (o ln y) + c₀ = G + C  →  y = K·e^G
    if isinstance(Hs, expresiones_ast.Call) and Hs.name == "ln":
        arg = Hs.args[0]
        if isinstance(arg, expresiones_ast.Call) and arg.name == "abs":
            arg = arg.args[0]
        lin = Q._lineal(arg, y)
        if lin is not None and not Q.es_cero(lin[0]):
            m, c = lin
            return _bonito(expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Mul(K, expresiones_ast.Call("exp", (G,))), c), m))
    lin = Q._lineal(Hs, y)
    if lin is not None and not Q.es_cero(lin[0]):
        m, c = lin
        return _bonito(expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Add(G, C), c), m))
    # a·y^k + b = G + C
    try:
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

        p = P.as_poly(Hs)
        if len(p) == 1:
            (mono, coef), = p.items()
            if len(mono) == 1 and mono[0][0] == y:
                k = mono[0][1]
                if k == -1:
                    return _bonito(expresiones_ast.Div(expresiones_ast.Num(coef), expresiones_ast.Add(G, C)))
    except Exception:  # noqa: BLE001
        pass
    # suma de logaritmos: e^H = (a·y + b)/(c·y + d) = K·e^G  →  y despejada
    if any(isinstance(n, expresiones_ast.Call) and n.name == "ln" for n in _nodos(Hs)):
        from academic_core.domain.circuits.mathlab import multiple as MI
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

        try:
            R = MI._racional(MI._limpio(_exp_de_logs(_sin_abs(Hs))))
            num, den = (R.left, R.right) if isinstance(R, expresiones_ast.Div) else (R, expresiones_ast.Num(Fraction(1)))
            ln_ = Q._lineal(num, y)
            ld = Q._lineal(den, y)
        except Exception:  # noqa: BLE001
            ln_ = ld = None
        if ln_ is not None and ld is not None and not (mvexpr_walk.variables(R) - {y}):
            (a, b), (c, d) = ln_, ld
            E_ = expresiones_ast.Mul(K, expresiones_ast.Call("exp", (G,)))
            sol = _bonito(expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Mul(E_, d), b), expresiones_ast.Sub(a, expresiones_ast.Mul(E_, c))))
            if mvexpr_walk.depends(sol, y):
                return None
            return sol
        _ = P
    if isinstance(Hs, (expresiones_ast.Div, expresiones_ast.Neg, expresiones_ast.Mul)):
        # −1/y = G + C
        inv = _bonito(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), Hs))
        lin = Q._lineal(inv, y)
        if lin is not None and not Q.es_cero(lin[0]):
            m, c = lin
            return _bonito(expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expresiones_ast.Add(G, C)), c), m))

    # Factores multiplicativos generales: c1·exp(k·y) = G + C o c1·y^2 = G + C
    from academic_core.domain.circuits.mathlab import impropia_base
    nums, dens = impropia_base._factores_mul_div(Hs)
    y_facs_num = [x for x in nums if mvexpr_walk.depends(x, y)]
    y_facs_den = [x for x in dens if mvexpr_walk.depends(x, y)]
    c_num = [x for x in nums if not mvexpr_walk.depends(x, y)]
    c_den = [x for x in dens if not mvexpr_walk.depends(x, y)]

    c_prod = c_num[0] if c_num else expresiones_ast.Num(Fraction(1))
    for c in c_num[1:]:
        c_prod = expresiones_ast.Mul(c_prod, c)
    den_prod = c_den[0] if c_den else expresiones_ast.Num(Fraction(1))
    for d in c_den[1:]:
        den_prod = expresiones_ast.Mul(den_prod, d)
    c1 = _bonito(expresiones_ast.Div(c_prod, den_prod))

    if len(y_facs_num) == 1 and not y_facs_den:
        yf = y_facs_num[0]
        # c1·exp(k·y) = G + C  →  y = (1/k)·ln((G + C)/c1)
        if isinstance(yf, expresiones_ast.Call) and yf.name == "exp":
            arg = yf.args[0]
            lin_arg = Q._lineal(arg, y)
            if lin_arg is not None and not Q.es_cero(lin_arg[0]):
                k_val, _ = lin_arg
                ratio = _bonito(expresiones_ast.Div(expresiones_ast.Add(G, C), c1))
                return _bonito(expresiones_ast.Div(expresiones_ast.Call("ln", (ratio,)), k_val))

        # c1·y^2 = G + C  →  y = sqrt((G + C)/c1)
        if isinstance(yf, expresiones_ast.Pow) and isinstance(yf.base, expresiones_ast.Sym) and yf.base.name == y and mvexpr_valor_exacto.exact_value(yf.exponent) == 2:
            ratio = _bonito(expresiones_ast.Div(expresiones_ast.Add(G, C), c1))
            return _bonito(expresiones_ast.Root(2, ratio))

    elif not y_facs_num and len(y_facs_den) == 1:
        yf = y_facs_den[0]
        # c1 / exp(k·y) = G + C  →  exp(k·y) = c1 / (G + C)  →  y = (1/k)·ln(c1 / (G + C))
        if isinstance(yf, expresiones_ast.Call) and yf.name == "exp":
            arg = yf.args[0]
            lin_arg = Q._lineal(arg, y)
            if lin_arg is not None and not Q.es_cero(lin_arg[0]):
                k_val, _ = lin_arg
                ratio = _bonito(expresiones_ast.Div(c1, expresiones_ast.Add(G, C)))
                return _bonito(expresiones_ast.Div(expresiones_ast.Call("ln", (ratio,)), k_val))

        # c1 / y^2 = G + C  →  y = sqrt(c1 / (G + C))
        if isinstance(yf, expresiones_ast.Pow) and isinstance(yf.base, expresiones_ast.Sym) and yf.base.name == y and mvexpr_valor_exacto.exact_value(yf.exponent) == 2:
            ratio = _bonito(expresiones_ast.Div(c1, expresiones_ast.Add(G, C)))
            return _bonito(expresiones_ast.Root(2, ratio))

    # ln|sqrt(y^2 + 1) + y| = G + C (arcsinh)
    if isinstance(Hs, expresiones_ast.Call) and Hs.name == "ln":
        arg = Hs.args[0]
        if isinstance(arg, expresiones_ast.Call) and arg.name == "abs":
            arg = arg.args[0]
        if isinstance(arg, expresiones_ast.Add):
            for r_cand, s_cand in ((arg.left, arg.right), (arg.right, arg.left)):
                if isinstance(s_cand, expresiones_ast.Sym) and s_cand.name == y:
                    rad = r_cand.radicand if isinstance(r_cand, expresiones_ast.Root) else (r_cand.base if isinstance(r_cand, expresiones_ast.Pow) else None)
                    if rad is not None and isinstance(rad, expresiones_ast.Add) and any(mvexpr_valor_exacto.exact_value(u) == 1 for u in (rad.left, rad.right)):
                        other = rad.right if mvexpr_valor_exacto.exact_value(rad.left) == 1 else rad.left
                        if isinstance(other, expresiones_ast.Pow) and isinstance(other.base, expresiones_ast.Sym) and other.base.name == y and mvexpr_valor_exacto.exact_value(other.exponent) == 2:
                            if isinstance(G, expresiones_ast.Call) and G.name == "ln":
                                t_var = G.args[0]
                                return _bonito(expresiones_ast.Sub(expresiones_ast.Div(expresiones_ast.Mul(K, t_var), expresiones_ast.Num(Fraction(2))),
                                                      expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), expresiones_ast.Mul(K, t_var)))))
                            return _bonito(expresiones_ast.Call("sinh", (expresiones_ast.Add(G, C),)))
    return None


def _bernoulli(F, M, N, t, y, trace):
    from academic_core.domain.circuits.mathlab import multiple as MI

    exps = set()
    for n in MI._nodos(F):
        if isinstance(n, expresiones_ast.Pow) and n.base == expresiones_ast.Sym(y):
            k = mvexpr_valor_exacto.exact_value(n.exponent)
            if k is not None and k not in (0, 1):
                exps.add(Fraction(k))
        if isinstance(n, expresiones_ast.Root) and n.radicand == expresiones_ast.Sym(y):
            exps.add(Fraction(1, n.degree))
    for n_ in sorted(exps):
        # F = A(t)·y + B(t)·yⁿ: A y B de F(t,1) = A + B, F(t,2) = 2A + 2ⁿB
        f1 = mvexpr_walk.substitute(F, y, expresiones_ast.Num(Fraction(1)))
        f2 = mvexpr_walk.substitute(F, y, expresiones_ast.Num(Fraction(2)))
        dosn = expresiones_ast.Pow(expresiones_ast.Num(Fraction(2)), Q.num(n_))
        B = _bonito(expresiones_ast.Div(expresiones_ast.Sub(f2, expresiones_ast.Mul(expresiones_ast.Num(2), f1)), expresiones_ast.Sub(dosn, expresiones_ast.Num(2))))
        A = _bonito(expresiones_ast.Sub(f1, B))
        recon = expresiones_ast.Add(expresiones_ast.Mul(A, expresiones_ast.Sym(y)), expresiones_ast.Mul(B, expresiones_ast.Pow(expresiones_ast.Sym(y), Q.num(n_))))
        if mvexpr_walk.depends(A, y) or mvexpr_walk.depends(B, y) or not _eq0(expresiones_ast.Sub(recon, F)):
            continue
        uno_n = 1 - n_
        trace.regla("edo1.bernoulli", f"y′ = ({mvexpr_presentacion.text(A)})·y + ({mvexpr_presentacion.text(B)})·y^{n_}: "
                    f"v = y^{uno_n}", why="Bernoulli: v = y^(1−n) la convierte en lineal "
                    "v′ = (1−n)·A·v + (1−n)·B")
        P = _bonito(expresiones_ast.Mul(Q.num(-uno_n), A))
        q = _bonito(expresiones_ast.Mul(Q.num(uno_n), B))
        mu = _sin_abs(_bonito(expresiones_ast.Call("exp", (_sin_abs(_prim(P, t)),))))
        v = _bonito(expresiones_ast.Div(expresiones_ast.Add(_prim(expresiones_ast.Mul(mu, q), t), expresiones_ast.Sym("C")), mu))
        trace.regla("edo1.bernoulli_v", f"v = {mvexpr_presentacion.text(v)}")
        sol = _bonito(expresiones_ast.Pow(v, Q.num(Fraction(1) / uno_n)))
        extra = ["y = 0 también es solución"] if n_ > 0 else []
        return PrimerOrden("Bernoulli", f"y = {mvexpr_presentacion.text(sol)}", sol, None, extra)
    return None


def _exacta(F, M, N, t, y, trace):
    My, Nt = _d(M, y), _d(N, t)
    mu = None
    if not _eq0(expresiones_ast.Sub(My, Nt)):
        r1 = _bonito(expresiones_ast.Div(expresiones_ast.Sub(My, Nt), N))
        r2 = _bonito(expresiones_ast.Div(expresiones_ast.Sub(Nt, My), M))
        if not mvexpr_walk.depends(r1, y) or _eq0(_d(r1, y)):
            r1 = _bonito(mvexpr_walk.substitute(r1, y, expresiones_ast.Num(Fraction(1, 3)))) if mvexpr_walk.depends(r1, y) else r1
            mu = _sin_abs(_bonito(expresiones_ast.Call("exp", (_sin_abs(_prim(r1, t)),))))
            trace.regla("edo1.mu", f"(M_y − N_t)/N = {mvexpr_presentacion.text(r1)} solo depende de {t}: "
                        f"μ({t}) = {mvexpr_presentacion.text(mu)}", why="factor integrante μ(t)")
        elif not mvexpr_walk.depends(r2, t) or _eq0(_d(r2, t)):
            r2 = _bonito(mvexpr_walk.substitute(r2, t, expresiones_ast.Num(Fraction(1, 3)))) if mvexpr_walk.depends(r2, t) else r2
            mu = _sin_abs(_bonito(expresiones_ast.Call("exp", (_sin_abs(_prim(r2, y)),))))
            trace.regla("edo1.mu", f"(N_t − M_y)/M = {mvexpr_presentacion.text(r2)} solo depende de {y}: "
                        f"μ({y}) = {mvexpr_presentacion.text(mu)}", why="factor integrante μ(y)")
        else:
            return None
        M, N = _bonito(expresiones_ast.Mul(mu, M)), _bonito(expresiones_ast.Mul(mu, N))
        if not _eq0(expresiones_ast.Sub(_d(M, y), _d(N, t))):
            return None
    trace.regla("edo1.exacta", f"M_y = N_t = {mvexpr_presentacion.text(_bonito(_d(M, y)))}",
                why="la forma M dt + N dy es exacta: es dΦ")
    phi_t = _prim(M, t)
    resto = _bonito(expresiones_ast.Sub(N, _d(phi_t, y)))
    if mvexpr_walk.depends(resto, t) and not _eq0(_d(resto, t)):
        return None
    if mvexpr_walk.depends(resto, t):
        resto = _bonito(mvexpr_walk.substitute(resto, t, expresiones_ast.Num(Fraction(1, 3))))
    phi = _bonito(expresiones_ast.Add(phi_t, _prim(resto, y) if not Q.es_cero(resto) else expresiones_ast.Num(0)))
    trace.regla("edo1.potencial", f"Φ = ∫M dt + h({y}) = {mvexpr_presentacion.text(phi)}",
                why="h′(y) = N − ∂/∂y∫M dt")
    tipo = "exacta" if mu is None else "exacta con factor integrante"
    return PrimerOrden(tipo, f"{mvexpr_presentacion.text(phi)} = C", None, phi)


def _homogenea(F, M, N, t, y, trace):
    lam = expresiones_ast.Sym("lam__")
    escalada = mvexpr_walk.substitute(mvexpr_walk.substitute(F, t, expresiones_ast.Mul(lam, expresiones_ast.Sym(t))), y,
                             expresiones_ast.Mul(lam, expresiones_ast.Sym(y)))
    if not _eq0(expresiones_ast.Sub(escalada, F)):
        return None
    v = expresiones_ast.Sym("v")
    G = _bonito(mvexpr_walk.substitute(mvexpr_walk.substitute(F, y, v), t, expresiones_ast.Num(Fraction(1))))
    trace.regla("edo1.homogenea", f"F(λt, λy) = F(t, y): y = t·v, t·v′ = {mvexpr_presentacion.text(G)} − v",
                why="homogénea de grado 0: el cambio y = t·v separa variables")
    den = _bonito(expresiones_ast.Sub(G, v))
    if Q.es_cero(den) if not mvexpr_walk.variables(den) else False:
        return None
    H = _prim(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), den), "v")
    imp = _bonito(expresiones_ast.Sub(mvexpr_walk.substitute(H, "v", expresiones_ast.Div(expresiones_ast.Sym(y), expresiones_ast.Sym(t))),
                         expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (expresiones_ast.Sym(t),)),))))
    return PrimerOrden("homogénea", f"{mvexpr_presentacion.text(imp)} = C", None, imp)


def _con_inicial(r: PrimerOrden, t, y, inicial, trace) -> PrimerOrden:
    t0, y0 = (mvexpr_parser.parse(str(inicial[0])), mvexpr_parser.parse(str(inicial[1])))
    if r.explicita is not None:
        e = r.explicita
        cte = "C" if "C" in mvexpr_walk.variables(e) else "K" if "K" in mvexpr_walk.variables(e) else None
        if cte is None:
            return r
        from academic_core.domain.circuits.mathlab import ecuacion_general as EG

        valor = None
        # Vía 1: potencial implícito r.implicita(t0, y0) fija la constante directamente si satisface la condición
        if r.implicita is not None and cte in mvexpr_walk.variables(e):
            cand_c = limpio(mvexpr_walk.substitute(mvexpr_walk.substitute(r.implicita, t, t0), y, y0))
            cand_sol = _bonito(mvexpr_walk.substitute(e, cte, cand_c))
            diff = expresiones_ast.Sub(mvexpr_walk.substitute(cand_sol, t, t0), y0)
            if _eq0(diff):
                valor = cand_c

        # Vía 2: resolvedor de ecuaciones generales o despeje lineal
        if valor is None:
            ecu = _bonito(expresiones_ast.Sub(mvexpr_walk.substitute(e, t, t0), y0))
            sols = []
            try:
                sols = EG.resolver(ecu, cte).soluciones
                sols = [s_ for s_ in sols if s_.exacta is not None]
            except Exception:  # noqa: BLE001
                sols = []
            if not sols:
                # p. ej. 4·ln2 + 4·C = 0: lineal con constante trascendente o parámetros libres
                sols = _despeje_lineal(ecu, cte, trace)
            if sols:
                valor = sols[0].exacta

        if valor is None:
            raise _no(f"la condición inicial no fija {cte}")
        sol = _bonito(mvexpr_walk.substitute(e, cte, valor))
        trace.regla("edo1.pvi", f"{y}({mvexpr_presentacion.text(t0)}) = {mvexpr_presentacion.text(y0)} ⇒ {cte} = {mvexpr_presentacion.text(valor)}")
        intervalo = _intervalo_maximo(sol, t, t0)
        texto = f"y = {mvexpr_presentacion.text(sol)}"
        if intervalo:
            # y′ = y², y(0) = 1: y = −1/(t − 1) solo vale en (−∞, 1), donde explota
            # (auditoría 2026-10-12)
            texto += f", {t} ∈ {intervalo}"
            trace.regla("edo1.intervalo", f"intervalo máximo de existencia: {t} ∈ {intervalo}",
                        why="la solución de un PVI es la del intervalo que contiene a "
                            f"{mvexpr_presentacion.text(t0)} donde la fórmula existe; más allá de un polo "
                            "la fórmula describe otra solución distinta")
        return PrimerOrden(r.tipo, texto, sol, r.implicita, r.pasos)
    phi0 = _bonito(mvexpr_walk.substitute(mvexpr_walk.substitute(r.implicita, t, t0), y, y0))
    trace.regla("edo1.pvi", f"Φ({mvexpr_presentacion.text(t0)}, {mvexpr_presentacion.text(y0)}) = {mvexpr_presentacion.text(phi0)} = C")
    return PrimerOrden(r.tipo, f"{mvexpr_presentacion.text(r.implicita)} = {mvexpr_presentacion.text(phi0)}", None,
                       r.implicita, r.pasos)


def _intervalo_maximo(sol: expresiones_ast.Expr, t: str, t0: expresiones_ast.Expr) -> str | None:
    """El tramo del dominio de ``sol`` que contiene t0; None si es todo ℝ o no se sabe."""
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    try:
        conjunto = inequaciones_resolucion.dominio(sol, t)
        x0 = float(mvexpr_evaluacion_especiales.valor_real(t0, {}))
    except Exception:  # noqa: BLE001 - sin dominio exacto no se inventa uno
        return None
    if len(conjunto.intervalos) == 1 and conjunto.intervalos[0].izq is None \
            and conjunto.intervalos[0].der is None:
        return None
    for iv in conjunto.intervalos:
        try:
            a = -math.inf if iv.izq is None else iv.izq.valor()
            b = math.inf if iv.der is None else iv.der.valor()
        except Exception:  # noqa: BLE001
            return None
        if a <= x0 <= b:
            izq = "(−∞" if iv.izq is None else ("(" if iv.abierto_izq else "[") + iv.izq.texto()
            der = "∞)" if iv.der is None else iv.der.texto() + (")" if iv.abierto_der else "]")
            return f"{izq}, {der}"
    return None


def _despeje_lineal(ecu, cte, trace):
    """Despeja una constante que entra lineal: A·C + B = 0 ⇒ C = −B/A.

    Cubre lo que el resolvedor general no ve (p. ej. A o B con ln 2 de una
    condición en x = 2): se comprueba que no queda C ni en A ni en el resto.
    """
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    uno, cero = expresiones_ast.Num(Fraction(1)), expresiones_ast.Num(Fraction(0))
    coef = limpio(expresiones_ast.Sub(mvexpr_walk.substitute(ecu, cte, uno), mvexpr_walk.substitute(ecu, cte, cero)))
    resto = limpio(mvexpr_walk.substitute(ecu, cte, cero))
    if cte in mvexpr_walk.variables(coef) or cte in mvexpr_walk.variables(resto):
        return []
    if _eq0(expresiones_ast.Sub(ecu, expresiones_ast.Add(expresiones_ast.Mul(coef, expresiones_ast.Sym(cte)), resto))):
        if _eq0(coef):
            return []
        valor = _bonito(expresiones_ast.Div(expresiones_ast.Neg(resto), coef))
        trace.regla("edo1.pvi_lineal", f"{cte} = {mvexpr_presentacion.text(valor)} (lineal con "
                    "constante trascendente)",
                    why="A·C + B = 0 se despeja aunque B no sea racional")
        try:
            num = mvexpr_evaluacion_especiales.valor_real(valor, {})
            num = float(num.real if isinstance(num, complex) else num)
        except Exception:  # noqa: BLE001
            num = 0.0
        return [EG.Solucion(valor, num)]
    return []


def _verifica1(r: PrimerOrden, F, t, y, trace) -> None:
    if r.explicita is not None:
        sol = r.explicita
        res = expresiones_ast.Sub(_d(sol, t), mvexpr_walk.substitute(F, y, sol))
        if not _eq0(res):
            _verifica_puntos(res, t, sol)
        trace.verificacion("edo1.sustitucion", "y′ − F(t, y) = 0 con la solución sustituida",
                           why="definición de solución")
        return
    phi = r.implicita
    res = expresiones_ast.Add(_d(phi, t), expresiones_ast.Mul(_d(phi, y), F))
    if not _eq0(res):
        _verifica_puntos(res, t, None, y)
    trace.verificacion("edo1.implicita", "dΦ/dt = Φ_t + Φ_y·F = 0: Φ es constante sobre las "
                       "soluciones", why="derivada de la solución implícita")


def _verifica_puntos(res, t, sol, y=None) -> None:
    """Último recurso: el residuo se anula en puntos (constantes C, K = valores)."""
    vars_res = mvexpr_walk.variables(res)
    params = sorted(vars_res - {t, y or "", "C", "K", "C1", "C2"})
    env_base = {"C": 0.7, "K": 1.3, "C1": 1.1, "C2": 0.9}
    for i, p_name in enumerate(params):
        env_base[p_name] = 2.0 + 0.5 * i
    malos = 0
    probados = 0
    for tv in (0.2, 0.5, 0.8, 1.4):
        for yv in ((0.5, 1.2) if y else (None,)):
            env = dict(env_base)
            env[t] = tv
            if y:
                env[y] = yv
            if sol is not None and mvexpr_evaluacion_especiales.valor_real(sol, env) is None:
                continue
            v = mvexpr_evaluacion_especiales.valor_real(res, env)
            if v is None:
                continue
            probados += 1
            if abs(v) > 1e-8:
                malos += 1
    if malos or not probados:
        raise _error("DISCREPANT", "la solución no verifica la ecuación")


def euler_cauchy(ecuacion: str, t: str = "t", trace: Trace | None = None) -> str:
    """a·t²y″ + b·t·y′ + c·y = 0: y = tʳ con a·r(r − 1) + b·r + c = 0."""
    trace = trace if trace is not None else Trace()
    ec = leer(ecuacion, t)
    if ec.orden != 2:
        raise _no("Euler-Cauchy de orden 2")
    T = expresiones_ast.Sym(t)
    a = _bonito(expresiones_ast.Div(ec.coefs[2], expresiones_ast.Pow(T, expresiones_ast.Num(2))))
    b = _bonito(expresiones_ast.Div(ec.coefs[1], T))
    c = ec.coefs[0]
    if any(mvexpr_walk.depends(x, t) for x in (a, b, c)):
        raise _no("no es de Euler-Cauchy (coeficientes a·t², b·t, c)")
    aq, bq, cq = (Fraction(mvexpr_valor_exacto.exact_value(x)) for x in (a, b, c))
    # a r² + (b − a) r + c = 0
    A, B, C = aq, bq - aq, cq
    disc = B * B - 4 * A * C
    r0 = Q.num(-B / (2 * A))
    lnT = expresiones_ast.Call("ln", (T,))
    if disc > 0:
        raiz = _bonito(expresiones_ast.Root(2, Q.num(disc)))
        r1 = _bonito(expresiones_ast.Div(expresiones_ast.Add(Q.num(-B), raiz), Q.num(2 * A)))
        r2 = _bonito(expresiones_ast.Div(expresiones_ast.Sub(Q.num(-B), raiz), Q.num(2 * A)))
        base = [_bonito(expresiones_ast.Pow(T, r1)), _bonito(expresiones_ast.Pow(T, r2))]
    elif disc == 0:
        base = [_bonito(expresiones_ast.Pow(T, r0)), _bonito(expresiones_ast.Mul(expresiones_ast.Pow(T, r0), lnT))]
    else:
        beta = _bonito(expresiones_ast.Div(expresiones_ast.Root(2, Q.num(-disc)), Q.num(2 * A)))
        tr = expresiones_ast.Pow(T, r0)
        base = [_bonito(expresiones_ast.Mul(tr, expresiones_ast.Call("cos", (expresiones_ast.Mul(beta, lnT),)))),
                _bonito(expresiones_ast.Mul(tr, expresiones_ast.Call("sin", (expresiones_ast.Mul(beta, lnT),))))]
    sol_e = _bonito(expresiones_ast.Add(expresiones_ast.Mul(expresiones_ast.Sym("C1"), base[0]), expresiones_ast.Mul(expresiones_ast.Sym("C2"), base[1])))
    sol = f"y = {mvexpr_presentacion.text(sol_e)} ({t} > 0)"
    trace.regla("euler_cauchy", f"y = {t}^r: {aq}·r(r − 1) + {bq}·r + {cq} = 0 ⇒ {sol}",
                why="t = e^x la convierte en coeficientes constantes")
    homog = Ecuacion(t, "y", 2, ec.coefs, expresiones_ast.Num(Fraction(0)), "", True, ec.E)
    for f in base:
        _verifica_simbolica(homog, f, trace)
    if not Q.es_cero(ec.f):
        yp = variacion_parametros(ec, base, trace)
        sol = f"y = {mvexpr_presentacion.text(sol_e)} + {mvexpr_presentacion.text(yp)} ({t} > 0)"
        trace.regla("euler_cauchy.particular", f"y_p = {mvexpr_presentacion.text(yp)} por variación de parámetros",
                    why="con la base tʳ de la homogénea")
    return sol


# ---------------------------------------------------------------------------
# primer orden: más tipos
# ---------------------------------------------------------------------------


def _depende_solo_de(e, var):
    return not (mvexpr_walk.variables(e) - {var})


def _argumento_lineal(F, M, N, t, y, trace):
    """y′ = G(k·t + y): u = kt + y da u′ = k + G(u), separable."""
    Ft, Fy = _d(F, t), _d(F, y)
    if not mvexpr_walk.depends(F, y) or not mvexpr_walk.depends(F, t):
        return None
    k = _bonito(expresiones_ast.Div(Ft, Fy))
    if mvexpr_walk.variables(k) - set() and (mvexpr_walk.depends(k, t) or mvexpr_walk.depends(k, y)):
        return None
    u = expresiones_ast.Sym("u")
    G = _bonito(mvexpr_walk.substitute(mvexpr_walk.substitute(F, y, expresiones_ast.Sub(u, expresiones_ast.Mul(k, expresiones_ast.Sym(t)))), t,
                              expresiones_ast.Num(Fraction(0))))
    if not _eq0(expresiones_ast.Sub(mvexpr_walk.substitute(G, "u", expresiones_ast.Add(expresiones_ast.Mul(k, expresiones_ast.Sym(t)), expresiones_ast.Sym(y))), F)):
        return None
    den = _bonito(expresiones_ast.Add(k, G))
    trace.regla("edo1.argumento_lineal", f"F depende solo de u = {mvexpr_presentacion.text(k)}·{t} + {y}: "
                f"u′ = {mvexpr_presentacion.text(den)}", why="cambio de variable que separa")
    H = _prim(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), den), "u")
    imp = _bonito(expresiones_ast.Sub(mvexpr_walk.substitute(H, "u", expresiones_ast.Add(expresiones_ast.Mul(k, expresiones_ast.Sym(t)), expresiones_ast.Sym(y))),
                         expresiones_ast.Sym(t)))
    return PrimerOrden("argumento lineal (u = kt + y)", f"{mvexpr_presentacion.text(imp)} = C", None, imp)


def _homogenea_desplazada(F, M, N, t, y, trace):
    """y′ = R((a₁t + b₁y + c₁)/(a₂t + b₂y + c₂)): traslado al punto de corte."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        R = MI._racional(F)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(R, expresiones_ast.Div):
        return None

    def lineal(e):
        a, b = _d(e, t), _d(e, y)
        if mvexpr_walk.variables(a) or mvexpr_walk.variables(b):
            return None
        c = _bonito(mvexpr_walk.substitute(mvexpr_walk.substitute(e, t, expresiones_ast.Num(0)), y, expresiones_ast.Num(0)))
        if mvexpr_walk.variables(c):
            return None
        return [Fraction(mvexpr_valor_exacto.exact_value(x) or 0) for x in (a, b, c)]
    l1, l2 = lineal(R.left), lineal(R.right)
    if l1 is None or l2 is None or (l1[2] == 0 and l2[2] == 0):
        return None
    det = l1[0] * l2[1] - l1[1] * l2[0]
    if det == 0:
        return None
    h = (-l1[2] * l2[1] + l1[1] * l2[2]) / det
    k = (-l1[0] * l2[2] + l1[2] * l2[0]) / det
    T, Yv = expresiones_ast.Sym("T"), expresiones_ast.Sym("Y")
    F2 = _bonito(mvexpr_walk.substitute(mvexpr_walk.substitute(F, t, expresiones_ast.Add(T, Q.num(h))), y, expresiones_ast.Add(Yv, Q.num(k))))
    trace.regla("edo1.traslacion", f"{t} = T + {h}, {y} = Y + {k} (punto de corte de las "
                "rectas): queda homogénea en T, Y", why="las constantes desaparecen")
    r = _homogenea(F2, None, None, "T", "Y", trace)
    if r is None:
        return None
    imp = _bonito(mvexpr_walk.substitute(mvexpr_walk.substitute(r.implicita, "T", expresiones_ast.Sub(expresiones_ast.Sym(t), Q.num(h))),
                                "Y", expresiones_ast.Sub(expresiones_ast.Sym(y), Q.num(k))))
    return PrimerOrden("reducible a homogénea", f"{mvexpr_presentacion.text(imp)} = C", None, imp)


def _riccati(F, M, N, t, y, trace, particular: str | None = None):
    """y′ = P + Q·y + R·y² con una particular y₁: y = y₁ + 1/v, v lineal."""
    if not mvexpr_walk.depends(F, y):
        return None
    if not _eq0(_d(_d(_d(F, y), y), y)):
        return None
    R = _bonito(expresiones_ast.Div(_d(_d(F, y), y), expresiones_ast.Num(2)))
    if Q.es_cero(R) if not mvexpr_walk.variables(R) else _eq0(R):
        return None
    Qc = _bonito(mvexpr_walk.substitute(_d(F, y), y, expresiones_ast.Num(0)))
    T = expresiones_ast.Sym(t)
    candidatos = [particular] if particular else []
    candidatos += ["1", "-1", "2", "-2", "t", "-t", "1/t", "-1/t", "2/t", "-2/t", "t^2", "-t^2",
                   "exp(t)", "-exp(t)", "1/2", "-1/2", "2*t", "t+1", "t-1", "-t+1", "-t-1"]
    y1 = None
    for c in candidatos:
        e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(c).replace("t", t) if t != "t" else str(c)))
        if _eq0(expresiones_ast.Sub(_d(e, t), mvexpr_walk.substitute(F, y, e))):
            y1 = e
            break
    if y1 is None:
        return None
    trace.regla("edo1.riccati", f"Riccati y′ = P + Q·y + R·y² con R = {mvexpr_presentacion.text(R)}; "
                f"particular y₁ = {mvexpr_presentacion.text(y1)}", why="y = y₁ + 1/v la vuelve lineal en v")
    # v′ = −(Q + 2R·y₁)·v − R
    P_ = _bonito(expresiones_ast.Add(Qc, expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(2), R), y1)))
    mu = _sin_abs(_bonito(expresiones_ast.Call("exp", (_sin_abs(_prim(P_, t)),))))
    v = _bonito(expresiones_ast.Div(expresiones_ast.Add(_prim(expresiones_ast.Mul(mu, expresiones_ast.Neg(R)), t), expresiones_ast.Sym("C")), mu))
    sol = _bonito(expresiones_ast.Add(y1, expresiones_ast.Div(expresiones_ast.Num(1), v)))
    _ = T
    return PrimerOrden("Riccati", f"y = {mvexpr_presentacion.text(sol)}", sol, None, [f"y = {mvexpr_presentacion.text(y1)} también"])


def _mu_mixto(F, M, N, t, y, trace):
    """Factor integrante μ(t·y) o μ(t + y)."""
    My, Nt = _d(M, y), _d(N, t)
    dif = _bonito(expresiones_ast.Sub(My, Nt))
    if _eq0(dif):
        return None
    z = expresiones_ast.Sym("z")
    for nombre, den, sustitucion in (
            ("t·y", expresiones_ast.Sub(expresiones_ast.Mul(expresiones_ast.Sym(y), N), expresiones_ast.Mul(expresiones_ast.Sym(t), M)), expresiones_ast.Div(z, expresiones_ast.Sym(t))),
            ("t + y", expresiones_ast.Sub(N, M), expresiones_ast.Sub(z, expresiones_ast.Sym(t)))):
        try:
            f = _bonito(expresiones_ast.Div(dif, den))
            fz = _bonito(mvexpr_walk.substitute(f, y, sustitucion))
        except Exception:  # noqa: BLE001
            continue
        if mvexpr_walk.depends(fz, t) and not _eq0(_d(fz, t)):
            continue
        if mvexpr_walk.depends(fz, t):
            fz = _bonito(mvexpr_walk.substitute(fz, t, expresiones_ast.Num(Fraction(1, 3))))
        zexp = expresiones_ast.Mul(expresiones_ast.Sym(t), expresiones_ast.Sym(y)) if nombre == "t·y" else expresiones_ast.Add(expresiones_ast.Sym(t), expresiones_ast.Sym(y))
        mu = _sin_abs(_bonito(mvexpr_walk.substitute(expresiones_ast.Call("exp", (_sin_abs(_prim(fz, "z")),)), "z", zexp)))
        M2, N2 = _bonito(expresiones_ast.Mul(mu, M)), _bonito(expresiones_ast.Mul(mu, N))
        if not _eq0(expresiones_ast.Sub(_d(M2, y), _d(N2, t))):
            continue
        trace.regla("edo1.mu_mixto", f"factor integrante μ({nombre}) = {mvexpr_presentacion.text(mu)}",
                    why="(M_y − N_t) dividido por el factor adecuado solo depende de z")
        r = _exacta(None, M2, N2, t, y, trace)
        if r is not None:
            return PrimerOrden(f"exacta con factor integrante μ({nombre})", r.solucion, None,
                               r.implicita)
    return None


def clairaut(texto: str, t: str = "t", y: str = "y", trace: Trace | None = None) -> PrimerOrden:
    """y = t·y′ + g(y′): general y = C·t + g(C); singular por t = −g′(p), y = tp + g(p)."""
    trace = trace if trace is not None else Trace()
    ec = leer(texto, t, y)
    Y0, Y1 = _simbolo(0), _simbolo(1)
    a = _d(ec.E, Y0)
    if mvexpr_walk.variables(a) or Q.es_cero(a):
        raise _no("no es de Clairaut (y no aparece despejable)")
    resto = _bonito(expresiones_ast.Div(expresiones_ast.Neg(mvexpr_walk.substitute(ec.E, Y0, expresiones_ast.Num(0))), a))   # y = resto(t, p)
    g = _bonito(expresiones_ast.Sub(resto, expresiones_ast.Mul(expresiones_ast.Sym(t), expresiones_ast.Sym(Y1))))
    if mvexpr_walk.depends(g, t):
        raise _no("no es de Clairaut: y − t·y′ depende de t")
    p = expresiones_ast.Sym("p")
    gp = _bonito(mvexpr_walk.substitute(g, Y1, p))
    general = _bonito(expresiones_ast.Add(expresiones_ast.Mul(expresiones_ast.Sym("C"), expresiones_ast.Sym(t)), mvexpr_walk.substitute(gp, "p", expresiones_ast.Sym("C"))))
    tsing = _bonito(expresiones_ast.Neg(_d(gp, "p")))
    ysing = _bonito(expresiones_ast.Add(expresiones_ast.Mul(tsing, p), gp))
    trace.regla("edo1.clairaut", f"y = t·p + g(p) con g(p) = {mvexpr_presentacion.text(gp)}: familia de rectas "
                f"y = {mvexpr_presentacion.text(general)}; envolvente t = {mvexpr_presentacion.text(tsing)}, y = {mvexpr_presentacion.text(ysing)}",
                why="derivando: (t + g′(p))·p′ = 0")
    pasos = [f"solución singular (envolvente): t = {mvexpr_presentacion.text(tsing)}, y = {mvexpr_presentacion.text(ysing)}"]
    return PrimerOrden("Clairaut", f"y = {mvexpr_presentacion.text(general)}", general, None, pasos)


def _lagrange(ec: Ecuacion, t: str = "t", y: str = "y", trace: Trace | None = None) -> PrimerOrden:
    """Familia de Lagrange/d'Alembert acotada: y = (2/3)·t·p + (λ/6)·p², p = y′, λ ∈ ℚ∖{0}.

    Hipótesis exacta (se comprueba, no se supone): la ecuación dada es un múltiplo
    no nulo de esa forma, con λ racional no nulo y sin términos en y, t o p que
    no estén en ella. Se decide por derivación simbólica: ∂²(E/c)/∂p² = λ/3 y
    E/c − (y − (2/3)t·p + (λ/6)p²) ≡ 0 (identidad demostrada por ``_eq0``).

    Derivando y = (2/3)t·p + (λ/6)p² se obtiene p = (2t − λp)·p′, es decir
    dt/dp − (2/p)·t = −λ; el factor integrante p⁻² da t = C·p² + λ·p. De ahí
    p = (−λ + √(λ² + 4Ct))/(2C) (rama regular, p ≠ 0) y la solución explícita

        y = (u − λ)²·(2u + λ)/(24·C²),  u = √(λ² + 4Ct),  C ≠ 0.

    p = 0 es el punto singular donde se dividió por p: da la solución aparte y = 0.
    Si la ecuación no cae en la hipótesis, o la sustitución no cierra exactamente,
    se falla cerrado con UnsupportedError / ValidationError: nunca se inventa una
    solución para una familia no reconocida.
    """
    trace = trace if trace is not None else Trace()
    Y0, Y1 = _simbolo(0), _simbolo(1)
    c = _d(ec.E, Y0)
    if mvexpr_walk.variables(c) or Q.es_cero(c) or mvexpr_valor_exacto.exact_value(c) is None:
        raise _no("Lagrange: y no aparece con coeficiente racional no nulo")
    E0 = limpio(expresiones_ast.Div(ec.E, c))
    segundo = mvexpr_valor_exacto.exact_value(_d(_d(E0, Y1), Y1))
    if segundo is None:
        raise _no("Lagrange: el coeficiente de (y′)² no es racional")
    lam = Fraction(segundo) * 3
    if lam == 0:
        raise _no("Lagrange: λ = 0 degenera en una ecuación lineal en y′, fuera de la familia")
    T, P = expresiones_ast.Sym(t), expresiones_ast.Sym(Y1)
    candidato = expresiones_ast.Sub(expresiones_ast.Sym(Y0), expresiones_ast.Sub(
        expresiones_ast.Mul(mvexpr_parser.num(Fraction(2, 3)), expresiones_ast.Mul(T, P)),
        expresiones_ast.Mul(mvexpr_parser.num(lam), expresiones_ast.Div(expresiones_ast.Pow(P, expresiones_ast.Num(2)), expresiones_ast.Num(6)))))
    if not _eq0(limpio(expresiones_ast.Sub(E0, candidato))):
        raise _no("Lagrange: la ecuación no es exactamente y = (2/3)t·y′ + (λ/6)(y′)²")
    trace.regla("edo1.lagrange.hipotesis",
                f"y = (2/3)·t·p + ({lam}/6)·p² con p = y′: la ecuación coincide exactamente "
                f"con esa forma (λ = {lam} racional no nulo, sin términos extraños)",
                why="se normaliza E/c y se exige ∂²(E/c)/∂p² = λ/3 y E/c − (y − (2/3)t·p + "
                    "(λ/6)p²) ≡ 0, demostrado por el verificador simbólico")
    trace.regla("edo1.lagrange.derivada",
                "derivando: p = (2/3)p + ((2/3)t − (λ/3)p)·p′ ⇒ dt/dp − (2/p)t = −λ; "
                "μ = p⁻² ⇒ t = C·p² + λ·p",
                why="la familia es de Lagrange/d'Alembert: al derivar aparece p′ y el cambio "
                    "p → t(p) la vuelve lineal; se divide por p ≠ 0")
    trace.regla("edo1.lagrange.singular",
                "p = 0 es singular (se dividió por p): la solución aparte es y = 0; "
                "la familia general se da para C ≠ 0",
                why="p = 0 satisfacía (2/3)t·p + (λ/6)p² = 0 solo con y = 0")

    C = expresiones_ast.Sym("C")
    u = expresiones_ast.Root(2, expresiones_ast.Add(mvexpr_parser.num(lam ** 2), expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(4), C), T)))
    sol = _bonito(expresiones_ast.Div(
        expresiones_ast.Mul(expresiones_ast.Pow(expresiones_ast.Sub(u, mvexpr_parser.num(lam)), expresiones_ast.Num(2)),
               expresiones_ast.Add(expresiones_ast.Mul(expresiones_ast.Num(2), u), mvexpr_parser.num(lam))),
        expresiones_ast.Mul(expresiones_ast.Num(24), expresiones_ast.Pow(C, expresiones_ast.Num(2)))))
    residuo = mvexpr_walk.substitute(mvexpr_walk.substitute(ec.E, Y0, sol), Y1, _d(sol, t))
    if not _eq0(residuo):
        raise _error("DISCREPANT", "Lagrange: la solución propuesta no verifica la ecuación")
    trace.verificacion("edo1.lagrange.sustitucion",
                       "y′ − [(2/3)t·y′ + (λ/6)(y′)²] = 0 tras sustituir la solución",
                       why="sustitución exacta en la ecuación original, sin muestreo")
    pasos = [f"familia: y = (2/3)·t·y′ + ({-lam / 6})·(y′)²; auxiliar t = C·p² + {lam}·p",
             "solución singular descartada por el cambio: y = 0 (p = 0)"]
    return PrimerOrden("Lagrange (d'Alembert)", f"y = {mvexpr_presentacion.text(sol)}", sol, None, pasos)
