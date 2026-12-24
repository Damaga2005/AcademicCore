# SPDX-License-Identifier: MIT
"""Inversa general con retardos, en el bloque escindido de ``laplace.py``.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``laplace_inversa.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: inversa.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.laplace_base import (
    Fraccion,
    S,
    _como_q,
    _error,
    _hojas,
    _no,
    _p_expr,
    _q_a_expr,
    _racional,
    limpio,
    transformada_termino,
)
from academic_core.domain.circuits.mathlab.laplace_inversa_parcial import (
    Inversa,
    _factores_grado_alto,
    _numeraliza_raices,
    inversa_racional,
    inversa_simple,
    simples,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def _coeficiente_lineal_s(arg: mx.Expr, s: str) -> mx.Expr | None:
    """Si arg es de la forma k·s (o −k·s), devuelve k."""
    if isinstance(arg, mx.Sym) and arg.name == s:
        return mx.Num(Fraction(1))
    if isinstance(arg, mx.Neg):
        sub = _coeficiente_lineal_s(arg.arg, s)
        return limpio(mx.Neg(sub)) if sub is not None else None
    if isinstance(arg, mx.Mul):
        if isinstance(arg.right, mx.Sym) and arg.right.name == s and not mx.depends(arg.left, s):
            return limpio(arg.left)
        if isinstance(arg.left, mx.Sym) and arg.left.name == s and not mx.depends(arg.right, s):
            return limpio(arg.right)
    if isinstance(arg, mx.Div) and not mx.depends(arg.right, s):
        sub = _coeficiente_lineal_s(arg.left, s)
        return limpio(mx.Div(sub, arg.right)) if sub is not None else None
    return None


def _es_exp(e: mx.Expr) -> mx.Expr | None:
    if isinstance(e, mx.Call) and e.name == "exp" and len(e.args) == 1:
        return e.args[0]
    if isinstance(e, mx.Pow) and e.base == mx.Const("e"):
        return e.exponent
    return None


def _es_factor_periodico(d: mx.Expr, s: str) -> tuple[mx.Expr, mx.Expr] | None:
    """(T, mult_num) si d es un factor de periodicidad (1 - e^(-Ts) o 1 + e^(-Ts))."""
    if isinstance(d, mx.Sub):
        v_l = mx.exact_value(d.left)
        arg_r = _es_exp(d.right)
        if v_l == 1 and arg_r is not None:
            k = _coeficiente_lineal_s(arg_r, s)
            if k is not None:
                T = limpio(mx.Neg(k))
                val = mx.valor_real(T, {})
                if val is None or val > 0:
                    return T, mx.Num(Fraction(1))
        v_r = mx.exact_value(d.right)
        arg_l = _es_exp(d.left)
        if v_r == 1 and arg_l is not None:
            k = _coeficiente_lineal_s(arg_l, s)
            if k is not None:
                T = limpio(mx.Neg(k))
                val = mx.valor_real(T, {})
                if val is None or val > 0:
                    return T, mx.Num(Fraction(-1))
    if isinstance(d, mx.Add):
        for uno_cand, exp_cand in ((d.left, d.right), (d.right, d.left)):
            if mx.exact_value(uno_cand) == 1:
                arg = _es_exp(exp_cand)
                if arg is not None:
                    k = _coeficiente_lineal_s(arg, s)
                    if k is not None:
                        a = limpio(mx.Neg(k))
                        val = mx.valor_real(a, {})
                        if val is None or val > 0:
                            T = limpio(mx.Mul(mx.Num(Fraction(2)), a))
                            mult = mx.Sub(mx.Num(Fraction(1)), mx.Call("exp", (arg,)))
                            return T, mult
    return None


def _separa_retardos(F: mx.Expr, s: str) -> list[tuple[mx.Expr, mx.Expr]]:
    """F = Σ e^{−aₖs}·Rₖ(s)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    terminos = []

    def suma(e, signo):
        if isinstance(e, mx.Div) and isinstance(e.left, (mx.Add, mx.Sub, mx.Neg)):
            n = e.left
            if isinstance(n, mx.Neg):
                suma(mx.Div(n.arg, e.right), -signo)
            else:
                suma(mx.Div(n.left, e.right), signo)
                suma(mx.Div(n.right, e.right), signo if isinstance(n, mx.Add) else -signo)
            return
        if isinstance(e, mx.Mul) and isinstance(e.left, (mx.Add, mx.Sub)) and \
                any(isinstance(x, mx.Call) and x.name == "exp" or
                    isinstance(x, mx.Pow) and x.base == mx.Const("e") for x in _hojas(e.left)):
            suma(mx.Mul(e.left.left, e.right), signo)
            suma(mx.Mul(e.left.right, e.right), signo if isinstance(e.left, mx.Add) else -signo)
            return
        if isinstance(e, mx.Add):
            suma(e.left, signo)
            suma(e.right, signo)
        elif isinstance(e, mx.Sub):
            suma(e.left, signo)
            suma(e.right, -signo)
        elif isinstance(e, mx.Neg):
            suma(e.arg, -signo)
        else:
            terminos.append(e if signo > 0 else mx.Neg(e))

    suma(F, 1)
    grupos: dict[str, list] = {}

    def retardo_de(e):
        """(a, resto) con e = e^{−as}·resto."""
        a = mx.Num(Fraction(0))
        factores = []

        def recorre(n, dividir=False):
            nonlocal a
            if isinstance(n, mx.Mul) and not dividir:
                recorre(n.left)
                recorre(n.right)
                return
            if isinstance(n, mx.Neg):
                factores.append(mx.Num(Fraction(-1)))
                recorre(n.arg, dividir)
                return
            arg = None
            if isinstance(n, mx.Call) and n.name == "exp":
                arg = n.args[0]
            elif isinstance(n, mx.Pow) and n.base == mx.Const("e"):
                arg = n.exponent
            if arg is not None and mx.depends(arg, s):
                lin = Q._lineal(arg, s)
                if lin is None or not Q.es_cero(lin[1]):
                    raise _no(f"«{mx.text(n)}»: solo exponenciales e^(−a·s)")
                a = limpio(mx.Add(a, mx.Neg(lin[0])))
                return
            factores.append(n)

        signo = 1
        while isinstance(e, mx.Neg):
            e, signo = e.arg, -signo
        if isinstance(e, mx.Div):
            recorre(e.left)
            resto = mx.Div(_prod(factores), e.right)
        else:
            recorre(e)
            resto = _prod(factores)
        return a, (resto if signo > 0 else mx.Neg(resto))

    for e in terminos:
        a, resto = retardo_de(e)
        clave = mx.text(a)
        grupos.setdefault(clave, [a, []])[1].append(resto)
    out = []
    for a, restos in grupos.values():
        total = restos[0]
        for r in restos[1:]:
            total = mx.Add(total, r)
        out.append((a, _racional(total)))
    out.sort(key=lambda g: float(mx.valor_real(g[0], {}) or 0.0))
    _ = P
    return out




def _prod(fs):
    if not fs:
        return mx.Num(Fraction(1))
    r = fs[0]
    for f in fs[1:]:
        r = mx.Mul(r, f)
    return r


def _num_den(R: mx.Expr, s: str) -> tuple[list, list[Fraction]]:
    """R = num/den con den ∈ ℚ[s] y num con coeficientes constantes (expresión)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    R = _racional(R)
    if isinstance(R, mx.Div):
        n_e, d_e = R.left, R.right
    else:
        n_e, d_e = R, mx.Num(Fraction(1))
    den = _coefs(d_e, s)
    dq = _como_q(den)
    if dq is None:
        # factor constante común no racional en el denominador: se pasa al numerador
        lider = den[-1]
        den2 = [limpio(mx.Div(c, lider)) for c in den]
        dq = _como_q(den2)
        if dq is None:
            raise _no(f"el denominador {mx.text(d_e)} no tiene coeficientes racionales")
        n_e = mx.Div(n_e, lider)
    num = _coefs(n_e, s)
    _ = DM
    return num, dq


def _coefs(e: mx.Expr, s: str) -> list:
    """Coeficientes de e como polinomio en s (derivando en 0)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    out = []
    g = limpio(e)
    fact = 1
    for k in range(40):
        if not mx.depends(g, s):
            out.append(limpio(mx.Div(g, mx.Num(Fraction(fact)))))
            break
        out.append(limpio(mx.Div(Q.sin_ceros(mx.substitute(g, s, mx.Num(Fraction(0)))), mx.Num(Fraction(fact)))))
        g = limpio(DM.differentiate(g, s))
        fact *= k + 1
    else:
        raise _no(f"«{mx.text(e)}» no es un polinomio en {s}")
    while len(out) > 1 and Q.es_cero(out[-1]):
        out.pop()
    # comprobación: el polinomio reconstruido coincide con e
    if _p_comprueba(out, e, s):
        return out
    raise _no(f"«{mx.text(e)}» no es un polinomio en {s}")


def _p_comprueba(p, e, s) -> bool:
    params = sorted((mx.variables(_p_expr(p, s)) | mx.variables(e)) - {s})
    env_base = {p_name: 1.37 + 0.5 * i for i, p_name in enumerate(params)}
    for x in (0.37, 1.91, -2.3):
        env = dict(env_base)
        env[s] = x
        a = mx.valor_real(_p_expr(p, s), env)
        b = mx.valor_real(e, env)
        if a is None or b is None or abs(a - b) > 1e-9 * max(1.0, abs(b)):
            return False
    return True


def inversa(F: mx.Expr | str, s: str = S, t: str = "t", trace: Trace | None = None) -> Inversa:
    """L⁻¹{F} para F = Σ e^{−as}·R(s) con R racional (denominador en ℚ[s])."""
    trace = trace if trace is not None else Trace()
    if isinstance(F, str):
        F = mx.parse(mx.normaliza_entrada(F))

    # 1. Comprobar si F(s) contiene operadores trascendentes: ln, atan, etc.
    ops_transc = {"ln", "log", "atan", "arctan", "arccot"}
    if any(isinstance(x, mx.Call) and x.name in ops_transc for x in _hojas(F)):
        from academic_core.domain.circuits.mathlab import derive_mv as DM
        dF = limpio(mx.Neg(DM.differentiate(F, s)))
        G = _racional(dF)
        trace.regla("laplace.inversa_derivada_s",
                    f"F(s) contiene funciones trascendentes: L⁻¹{{F(s)}} = (1/{t})·L⁻¹{{−F'(s)}} con "
                    f"−F'(s) = {mx.text(G)}",
                    why="propiedad de diferenciación en frecuencia: L{t·f(t)} = −F'(s)")
        g_inv = inversa(G, s=s, t=t, trace=trace)
        r = Inversa(piezas=g_inv.piezas, t=t, texto_simples=g_inv.texto_simples,
                    aproximada=g_inv.aproximada, simbolicas=g_inv.simbolicas,
                    definiciones=g_inv.definiciones, dividido_por_t=True)
        trace.regla("laplace.inversa", r.texto(),
                    why="división por t según L{t·f(t)} = −F'(s)")
        _verifica_inversa(F, r, s, trace)
        return r

    # 2. Comprobar si F(s) contiene factor periódico en el denominador
    from academic_core.domain.circuits.mathlab import impropia_base
    nums, dens = impropia_base._factores_mul_div(F)
    factor_per = None
    idx_per = -1
    for i, d in enumerate(dens):
        fper = _es_factor_periodico(d, s)
        if fper is not None:
            factor_per = fper
            idx_per = i
            break

    if factor_per is not None:
        T, mult_num = factor_per
        dens_resto = [d for i, d in enumerate(dens) if i != idx_per]
        nums_total = list(nums)
        if not (isinstance(mult_num, mx.Num) and mult_num.value == 1):
            nums_total.append(mult_num)

        prod_num = nums_total[0]
        for n in nums_total[1:]:
            prod_num = mx.Mul(prod_num, n)

        if dens_resto:
            prod_den = dens_resto[0]
            for d in dens_resto[1:]:
                prod_den = mx.Mul(prod_den, d)
            F0 = limpio(mx.Div(prod_num, prod_den))
        else:
            F0 = limpio(prod_num)

        trace.regla("laplace.inversa_periodica",
                    f"F(s) tiene factor de periodicidad 1 − e^(−{mx.text(T)}·s) en el denominador: "
                    f"señal periódica de período T = {mx.text(T)} con pulso base F₀(s) = {mx.text(F0)}",
                    why="teorema de la transformada de funciones periódicas: L{f_periódica} = F₀(s)/(1 − e^(−sT))")
        f0_inv = inversa(F0, s=s, t=t, trace=trace)
        r = Inversa(piezas=f0_inv.piezas, t=t, texto_simples=f0_inv.texto_simples,
                    aproximada=f0_inv.aproximada, simbolicas=f0_inv.simbolicas,
                    definiciones=f0_inv.definiciones, periodo=T)
        trace.regla("laplace.inversa", r.texto(),
                    why="señal periódica construida a partir de su pulso fundamental")
        _verifica_inversa(F, r, s, trace)
        return r

    piezas = []
    textos = []
    aproximada = False
    simbolicas: list = []
    definiciones: list = []
    for a, R in _separa_retardos(F, s):
        num, den = _num_den(R, s)
        try:
            entera, fs = simples(num, den)
        except UnsupportedError as exc:
            if "grado ≥ 3" not in str(exc):
                raise
            g, simb, defs, entera, aprox = inversa_racional(num, den)
            impulsos = [(k, c) for k, c in enumerate(entera) if not Q.es_cero(c)]
            piezas.append((a, g, impulsos))
            simbolicas.append(simb)
            definiciones.extend(defs)
            aproximada = aproximada or aprox
            if aprox:
                trace.aviso("laplace.numerica", f"{mx.text(R)}: factor irreducible sin raíces "
                            "reales exactas; residuos en raíces numéricas")
            elif _factores_grado_alto(_num_den(R, s)[1]):
                trace.regla("laplace.abel", f"{mx.text(R)}: factor irreducible de grado ≥ 5 "
                            "con todas sus raíces reales; inversa modal Σ_r A(r)·e^(rt) con "
                            "r = raíz certificada por Sturm y A(r) = N(r)/P′(r) en ℚ[r]/(P)",
                            why="Abel–Ruffini prohíbe la fórmula por radicales, no el número exacto: "
                                "el polinomio y el índice de la raíz lo determinan; Bézout separa "
                                "el factor del resto y el cociente da el residuo")
            else:
                trace.regla("laplace.cardano", f"{mx.text(R)}: cúbica irreducible resuelta "
                            "exactamente (Cardano / forma trigonométrica); residuos "
                            "A = N(r)/P′(r) en cada raíz",
                            why="Bézout separa la cúbica del resto del denominador")
            textos.append("residuos exactos" if not aprox else "residuos numéricos")
            continue
        texto = " + ".join(
            [f"{mx.text(_p_expr([c]))}·s^{k}" for k, c in enumerate(entera) if not Q.es_cero(c)] +
            [f"({mx.text(_p_expr(f.A))})/({mx.text(_q_a_expr(f.q))})" + (f"^{f.k}" if f.k > 1 else "")
             for f in fs])
        textos.append(texto)
        trace.regla("laplace.simples", f"{mx.text(R)} = {texto}" + (
            "" if Q.es_cero(a) else f" (multiplicado por e^(−{mx.text(a)}s))"),
            why="factores irreducibles de ℚ[s] y coeficientes por un sistema lineal exacto")
        g: Q.Cuasi = []
        for f in fs:
            g = Q.suma(g, inversa_simple(f))
        impulsos = [(k, c) for k, c in enumerate(entera) if not Q.es_cero(c)]
        piezas.append((a, g, impulsos))
        simbolicas.append(None)
    r = Inversa(piezas, t, textos, aproximada, simbolicas, definiciones)
    trace.regla("laplace.inversa", r.texto(),
                why="tabla inversa: A/(s−r)ᵏ → A·t^(k−1)e^(rt)/(k−1)!; (B·s+C)/((s−p)²+ω²) → "
                    "e^(pt)[B cos ωt + (C+Bp)/ω·sen ωt]; e^(−as)·G(s) → u(t−a)·g(t−a)")
    _verifica_inversa(F, r, s, trace)
    return r


def _verifica_inversa(F: mx.Expr, r: Inversa, s: str, trace: Trace) -> None:
    """Se vuelve a transformar cada pieza y se compara con F en varios s."""
    total = None
    for a, cuasi, imp in r.piezas:
        for term in cuasi:
            fr = transformada_termino(term)
            e = Fraccion(a, fr.num, fr.den).expr()
            total = e if total is None else mx.Add(total, e)
        for k, c in imp:
            e = mx.Mul(c, mx.Pow(mx.Sym(S), mx.Num(Fraction(k))))
            if not Q.es_cero(a):
                e = mx.Mul(e, mx.Call("exp", (limpio(mx.Neg(mx.Mul(a, mx.Sym(S)))),)))
            total = e if total is None else mx.Add(total, e)
    G = total if total is not None else mx.Num(Fraction(0))
    if s != S:
        G = mx.substitute(G, S, mx.Sym(s))
    # Las raíces exactas ya están certificadas: se evalúan una sola vez y se
    #sustituyen por su valor para no re-aislarlas por Sturm en cada punto.
    mapa = {}
    for _nombre, valor in r.definiciones:
        if isinstance(valor, mx.RealRoot):
            v = mx.valor_real(valor, {})
            if v is not None:
                mapa[(mx.text(valor.poli), valor.var, valor.indice)] = mx.num(float(v))
    if mapa:
        G = _numeraliza_raices(G, mapa)

    if r.periodo is not None:
        den_per = mx.Sub(mx.Num(Fraction(1)), mx.Call("exp", (limpio(mx.Neg(mx.Mul(r.periodo, mx.Sym(s)))),)))
        G = mx.Div(G, den_per)

    peor = 0.0
    if r.dividido_por_t:
        from academic_core.domain.circuits.mathlab import derive_mv as DM
        dF = limpio(mx.Neg(DM.differentiate(F, s)))
        for x in (2.3, 3.7, 5.9, 8.1):
            a = mx.valor_real(G, {s: x})
            b = mx.valor_real(dF, {s: x})
            if a is None or b is None:
                raise _error("DISCREPANT", "la derivada de la inversa no se puede evaluar")
            peor = max(peor, abs(a - b) / max(1.0, abs(b)))
    else:
        for x in (2.3, 3.7, 5.9, 8.1):
            a = mx.valor_real(G, {s: x})
            b = mx.valor_real(F, {s: x})
            if a is None or b is None:
                raise _error("DISCREPANT", "la inversa no se puede volver a transformar")
            peor = max(peor, abs(a - b) / max(1.0, abs(b)))

    if peor > (1e-7 if r.aproximada else 1e-9):
        raise _error("DISCREPANT", f"L{{f}} ≠ F (desviación {peor:.3g})")
    trace.verificacion("laplace.ida_vuelta", f"L{{f}} vuelve a dar F(s) en 4 valores de s "
                       f"(desviación {peor:.2g})", why="la directa de la inversa, por la tabla")
