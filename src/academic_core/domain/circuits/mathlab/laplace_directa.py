# SPDX-License-Identifier: MIT
"""Transformada directa, en el bloque escindido de ``laplace.py``.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``laplace_directa.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Directa, prepara, transformada, valor_senal.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.cociente_ordenado import cociente, entera, suma
from academic_core.domain.circuits.mathlab.laplace_base import (
    Fraccion,
    S,
    _como_q,
    _error,
    _exp_retardo,
    _hojas,
    _no,
    _p_expr,
    _p_suma,
    _poli_txt,
    _q_a_expr,
    _racional,
    limpio,
    transformada_termino,
)
from academic_core.domain.circuits.mathlab.laplace_inversa_parcial import _cuadratura
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


@dataclass
class Directa:
    fracciones: list                  # list[Fraccion]
    abscisa: float | None             # Re s > abscisa (None: toda s)
    abscisa_txt: str
    señal: object                     # la distribución leída
    especiales: list = field(default_factory=list)  # list[(retardo, expr_s)]
    periodo: mx.Expr | None = None

    def expr(self) -> mx.Expr:
        total = None
        grupos: dict[tuple[str, str], list] = {}            # las de igual retardo y denominador, en una sola
        for f in self.fracciones:
            clave = mx.text(f.retardo), " ".join(str(c) if isinstance(c, Fraction) else mx.text(c) for c in f.den)
            if clave in grupos:
                grupos[clave][1] = _p_suma(grupos[clave][1], f.num)
            else:
                grupos[clave] = [f.retardo, f.num, f.den]
        juntas: dict[str, list] = {}                         # con ½ sueltos se juntan: 2/(s² − 4) y no ½/(s − 2) − ½/(s + 2)
        for a, num, den in grupos.values():
            juntas.setdefault(mx.text(a), []).append((a, num, den))
        fracciones = []
        for g in juntas.values():
            sueltos = any(c.denominator != 1 for _a, num, den in g if all(isinstance(d, Fraction) for d in den)
                          and (par := entera(num, den, False)) for c in _como_q(par[0]) or ())
            if len(g) > 1 and sueltos and all(isinstance(d, Fraction) for _a, _n, den in g for d in den):
                g = [(g[0][0], *suma([(num, den) for _a, num, den in g]))]
            fracciones += g
        fracciones = [f for f in fracciones if not isinstance(cociente(f[1], f[2], S), mx.Neg)] + [
            f for f in fracciones if isinstance(cociente(f[1], f[2], S), mx.Neg)]            # 1/s − 1/(s + a), sin un menos delante
        for a, num, den in fracciones:
            e = cociente(num, den, S)
            if e == mx.Num(Fraction(0)):
                continue
            if not Q.es_cero(a):
                exp = mx.Call("exp", (limpio(mx.Neg(mx.Mul(a, mx.Sym(S)))),))
                menos, e = isinstance(e, mx.Neg), e.arg if isinstance(e, mx.Neg) else e
                n, d = (e.left, e.right) if isinstance(e, mx.Div) else (e, None)
                e = exp if n == mx.Num(Fraction(1)) else mx.Mul(exp, n)
                e = e if d is None else mx.Div(e, d)
                e = mx.Neg(e) if menos else e
            if total is None:
                total = e
            else:
                total = mx.Sub(total, e.arg) if isinstance(e, mx.Neg) else mx.Add(total, e)
        for a, e in self.especiales:
            term = e
            if not Q.es_cero(a):
                term = mx.Mul(mx.Call("exp", (limpio(mx.Neg(mx.Mul(a, mx.Sym(S)))),)), term)
            total = term if total is None else mx.Add(total, term)
        total_e = total if total is not None else mx.Num(Fraction(0))
        if self.periodo is not None:
            den_per = mx.Sub(mx.Num(Fraction(1)), mx.Call("exp", (limpio(mx.Neg(mx.Mul(self.periodo, mx.Sym(S)))),)))
            return limpio(mx.Div(total_e, den_per))
        return total_e

    def agrupada_texto(self) -> list[tuple[mx.Expr, str]]:
        """[(a, «N(s)/D(s)»)] sumando las fracciones de cada retardo sobre ℚ[s]."""

        grupos: dict[str, list] = {}
        for f in self.fracciones:
            grupos.setdefault(mx.text(f.retardo), [f.retardo, []])[1].append(f)
        out = []
        for a, fs in sorted(grupos.values(), key=lambda g: float(mx.valor_real(g[0], {}) or 0.0)):
            if not all(isinstance(f.den[0], Fraction) for f in fs):
                out.append((a, mx.text(_racional(mx.Add(*[f.expr() for f in fs]))
                                       if len(fs) == 2 else self._suma_expr(fs))))
                continue
            N, D = suma([(f.num, f.den) for f in fs])
            par = entera(N, D)
            if par is None:
                continue
            N, D = par
            nt, dt = _poli_txt(N), _poli_txt([Q.num(c) for c in D])
            if " " in nt.strip("-"):
                nt = f"({nt})"
            if " " in dt or "·" in dt:
                dt = f"({dt})"
            out.append((a, nt if dt == "1" else f"{nt}/{dt}"))
        return out

    @staticmethod
    def _suma_expr(fs):
        total = fs[0].expr()
        for f in fs[1:]:
            total = mx.Add(total, f.expr())
        return limpio(total)

    def agrupada(self) -> list[tuple[mx.Expr, mx.Expr]]:
        """[(a, Rₐ(s))] con Rₐ en una sola fracción por retardo."""
        grupos: dict[str, tuple[mx.Expr, mx.Expr]] = {}
        for f in self.fracciones:
            clave = mx.text(f.retardo)
            r = mx.Div(_p_expr(f.num), _p_expr(f.den) if not isinstance(f.den[0], Fraction)
                       else _q_a_expr(f.den))
            if clave in grupos:
                grupos[clave] = (f.retardo, mx.Add(grupos[clave][1], r))
            else:
                grupos[clave] = (f.retardo, r)
        return [(a, _racional(r)) for a, r in sorted(
            grupos.values(), key=lambda g: float(mx.valor_real(g[0], {}) or 0.0))]

    def texto(self) -> str:
        partes = []
        for a, r in self.agrupada_texto():
            if Q.es_cero(a):
                partes.append(r)
            elif r.startswith("-") and " " not in r:
                partes.append(f"-{_exp_retardo(a)}·{r[1:]}")
            else:
                partes.append(f"{_exp_retardo(a)}·{r if r.startswith('(') or ' ' not in r else '(' + r + ')'}")
        for a, e in self.especiales:
            et = mx.text(e)
            if Q.es_cero(a):
                partes.append(et)
            else:
                partes.append(f"{_exp_retardo(a)}·({et})")
        cuerpo = " + ".join(partes).replace("+ -e^", "- e^") or "0"
        if self.periodo is not None:
            cuerpo = f"({cuerpo}) / (1 - {_exp_retardo(self.periodo)})"
        return f"F(s) = {cuerpo}; región de convergencia: {self.abscisa_txt}"


def prepara(texto: str, t: str = "t") -> str:
    """u(·), H(·) → heaviside(·); δ(·) → delta(·); notación de pizarra normalizada."""
    import re

    texto = texto.replace("δ", "delta").replace("**", "^")
    texto = re.sub(r"(?<![A-Za-z_])(u|H)\s*\(", "heaviside(", texto)
    return mx.normaliza_entrada(texto)


def _expande(e: mx.Expr) -> mx.Expr:
    """Distribuye productos sobre sumas: t·(u(t) − u(t − 1)) = t·u(t) − t·u(t − 1)."""
    if isinstance(e, (mx.Add, mx.Sub)):
        return type(e)(_expande(e.left), _expande(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_expande(e.arg))
    if isinstance(e, mx.Mul):
        a, b = _expande(e.left), _expande(e.right)
        for x, y, izq in ((a, b, True), (b, a, False)):
            if isinstance(x, (mx.Add, mx.Sub)):
                l_ = _expande(mx.Mul(x.left, y) if izq else mx.Mul(y, x.left))
                r_ = _expande(mx.Mul(x.right, y) if izq else mx.Mul(y, x.right))
                return type(x)(l_, r_)
            if isinstance(x, mx.Neg):
                return mx.Neg(_expande(mx.Mul(x.arg, y) if izq else mx.Mul(y, x.arg)))
        return mx.Mul(a, b)
    if isinstance(e, mx.Div) and not mx.variables(e.right):
        n = _expande(e.left)
        if isinstance(n, (mx.Add, mx.Sub)):
            return type(n)(_expande(mx.Div(n.left, e.right)), _expande(mx.Div(n.right, e.right)))
        return mx.Div(n, e.right)
    return e


def _lee_senal(texto: str, t: str, trace: Trace):
    from academic_core.domain.circuits.mathlab import distribuciones as DI

    if "'" in texto or "′" in texto:
        # δ′, δ″…: el lector de distribuciones las entiende; el de expresiones no
        import re

        crudo = texto.replace("′", "'").replace("δ", "delta").replace("**", "^")
        crudo = re.sub(r"(?<![A-Za-z_])(u|H)\s*\(", "heaviside(", crudo)
        return DI.leer(crudo, t, trace)
    e = _expande(mx.parse(prepara(texto, t)))
    planos: list[tuple[int, mx.Expr]] = []

    def aplana(n, signo):
        if isinstance(n, mx.Add):
            aplana(n.left, signo)
            aplana(n.right, signo)
        elif isinstance(n, mx.Sub):
            aplana(n.left, signo)
            aplana(n.right, -signo)
        elif isinstance(n, mx.Neg):
            aplana(n.arg, -signo)
        elif not Q.es_cero(n) if not mx.variables(n) else True:
            planos.append((signo, n))

    aplana(e, 1)
    if not planos:
        return DI.leer("0", t, trace)
    texto_plano = ""
    for i, (signo, n) in enumerate(planos):
        tt = mx.text(n)
        if i == 0:
            texto_plano = ("-" if signo < 0 else "") + tt
        else:
            texto_plano += (" - " if signo < 0 else " + ") + tt
    return DI.leer(texto_plano, t, trace)


def _separa_sumandos(e: mx.Expr) -> list[tuple[int, mx.Expr]]:
    out = []
    def rec(nd, s):
        if isinstance(nd, mx.Add):
            rec(nd.left, s)
            rec(nd.right, s)
        elif isinstance(nd, mx.Sub):
            rec(nd.left, s)
            rec(nd.right, -s)
        elif isinstance(nd, mx.Neg):
            rec(nd.arg, -s)
        else:
            out.append((s, nd))
    rec(e, 1)
    return out


def _potencia_t(e: mx.Expr, t: str) -> tuple[Fraction | None, mx.Expr] | None:
    if isinstance(e, mx.Sym) and e.name == t:
        return Fraction(1), mx.Num(Fraction(1))
    if isinstance(e, mx.Root) and isinstance(e.radicand, mx.Sym) and e.radicand.name == t:
        return Fraction(1, e.degree), mx.Div(mx.Num(Fraction(1)), mx.Num(Fraction(e.degree)))
    if isinstance(e, mx.Pow) and isinstance(e.base, mx.Sym) and e.base.name == t:
        v = mx.exact_value(e.exponent)
        return (Fraction(v), e.exponent) if v is not None else (None, e.exponent)
    if isinstance(e, mx.Div) and not mx.depends(e.left, t):
        p = _potencia_t(e.right, t)
        if p is not None:
            val, expr = p
            return (-val if val is not None else None), mx.Neg(expr)
    if isinstance(e, mx.Mul):
        p1 = _potencia_t(e.left, t)
        p2 = _potencia_t(e.right, t)
        if p1 is not None and p2 is not None:
            v1, e1 = p1
            v2, e2 = p2
            v_tot = (v1 + v2) if (v1 is not None and v2 is not None) else None
            return v_tot, mx.Add(e1, e2)
        if p1 is not None and not mx.depends(e.right, t):
            return p1
        if p2 is not None and not mx.depends(e.left, t):
            return p2
    return None


def _extrae_factores_especial(e: mx.Expr, t: str):
    consts = []
    beta = mx.Num(Fraction(0))
    t_terms = []

    def walk(nd):
        nonlocal beta
        if isinstance(nd, mx.Mul):
            walk(nd.left)
            walk(nd.right)
            return
        if isinstance(nd, mx.Neg):
            consts.append(mx.Num(Fraction(-1)))
            walk(nd.arg)
            return
        if not mx.depends(nd, t):
            consts.append(nd)
            return
        arg = None
        if isinstance(nd, mx.Call) and nd.name == "exp":
            arg = nd.args[0]
        elif isinstance(nd, mx.Pow) and nd.base == mx.Const("e"):
            arg = nd.exponent
        if arg is not None:
            lin = Q._lineal(arg, t)
            if lin is not None:
                m, c0 = lin
                if not Q.es_cero(c0):
                    consts.append(mx.Call("exp", (c0,)))
                beta = mx.Add(beta, m)
                return
        t_terms.append(nd)

    walk(e)
    c_tot = mx.Num(Fraction(1))
    for c in consts:
        c_tot = mx.Mul(c_tot, c)
    t_tot = mx.Num(Fraction(1))
    for tt in t_terms:
        t_tot = mx.Mul(t_tot, tt)
    return Q.limpio(c_tot), Q.limpio(beta), Q.limpio(t_tot)


def _transforma_especial(expr: mx.Expr, t: str, trace: Trace | None = None) -> tuple[mx.Expr, float | None, mx.Expr | None] | None:
    from academic_core.domain.circuits.mathlab import gamma as GM

    c, beta, tt = _extrae_factores_especial(expr, t)
    S_sym = mx.Sym(S)
    s_shift = S_sym if Q.es_cero(beta) else mx.Sub(S_sym, beta)
    al_val = float(mx.valor_real(beta, {})) if mx.valor_real(beta, {}) is not None else None
    al_simb = beta if mx.variables(beta) else None

    # Caso 1: ln(t)
    if isinstance(tt, mx.Call) and tt.name == "ln" and tt.args and isinstance(tt.args[0], mx.Sym) and tt.args[0].name == t:
        num = mx.Sub(mx.Neg(mx.Const("gamma")), mx.Call("ln", (s_shift,)))
        res = limpio(mx.Mul(c, mx.Div(num, s_shift)))
        if trace:
            trace.regla("laplace.logaritmo", f"L{{{mx.text(expr)}}} = {mx.text(res)}",
                        why="L{ln(t)} = (−γ − ln s)/s y traslación en s")
        return res, al_val or 0.0, al_simb

    # Caso 2: t^alpha
    pot = _potencia_t(tt, t)
    if pot is not None:
        al_num, al_expr = pot
        if al_num is not None and al_num <= -1:
            raise _no(f"t^{al_num} no es integrable en el origen (se requiere α > −1)")
        a_mas_1 = al_num + 1 if al_num is not None else None
        if a_mas_1 is not None and a_mas_1.denominator in (1, 2) and a_mas_1 > 0:
            g_val = GM.gamma(mx.Num(a_mas_1))
        elif a_mas_1 is not None and a_mas_1 == int(a_mas_1) and a_mas_1 >= 1:
            g_val = mx.Num(Fraction(math.factorial(int(a_mas_1) - 1)))
        else:
            g_val = mx.Call("gamma", (limpio(mx.Add(al_expr, mx.Num(Fraction(1)))),))

        if a_mas_1 == Fraction(1, 2):
            den = mx.Root(2, s_shift)
        elif a_mas_1 == Fraction(3, 2):
            den = mx.Mul(s_shift, mx.Root(2, s_shift))
        elif a_mas_1 == Fraction(5, 2):
            den = mx.Mul(mx.Pow(s_shift, mx.Num(2)), mx.Root(2, s_shift))
        elif a_mas_1 is not None:
            den = mx.Pow(s_shift, mx.Num(a_mas_1))
        else:
            den = mx.Pow(s_shift, limpio(mx.Add(al_expr, mx.Num(Fraction(1)))))

        res = limpio(mx.Mul(c, mx.Div(g_val, den)))
        if trace:
            trace.regla("laplace.potencia_fraccionaria", f"L{{{mx.text(expr)}}} = {mx.text(res)}",
                        why="L{t^α} = Γ(α+1)/s^(α+1) con α > −1 y traslación en s")
        return res, al_val or 0.0, al_simb

    return None


def _es_singular_en_cero(D) -> bool:
    for tr in D.tramos:
        if tr.desde is None or (tr.desde.x is not None and tr.desde.x <= 0):
            for n in _hojas(tr.expr):
                if isinstance(n, mx.Call) and n.name == "ln":
                    return True
                if isinstance(n, mx.Div) and mx.depends(n.right, D.var):
                    return True
                if isinstance(n, mx.Pow) and isinstance(n.base, mx.Sym) and n.base.name == D.var:
                    v = mx.exact_value(n.exponent)
                    if v is not None and v < 0:
                        return True
    return False


def transformada(texto: str, t: str = "t", trace: Trace | None = None, periodo: float | str | mx.Expr | None = None) -> Directa:
    """L{f}(s) = ∫₀⁻^∞ e^{−st} f(t) dt."""
    if not isinstance(trace, Trace) and trace is not None and periodo is None:
        periodo = trace
        trace = Trace()
    else:
        trace = trace if trace is not None else Trace()
    T_expr = None
    if periodo is not None:
        T_expr = mx.parse(str(periodo)) if isinstance(periodo, (str, int, float, Fraction)) else periodo
        val_T = mx.valor_real(T_expr, {})
        if val_T is not None and val_T <= 0:
            raise _error("PARAMETRO_INVALIDO", f"El período T = {mx.text(T_expr)} debe ser estrictamente positivo")

    D = _lee_senal(texto, t, trace)
    if T_expr is not None:
        val_T = mx.valor_real(T_expr, {})
        necesita_recorte = False
        if val_T is not None:
            for tr in D.tramos:
                if not Q.es_cero(tr.expr):
                    if tr.hasta is None or tr.hasta.x > val_T:
                        necesita_recorte = True
                        break
            for imp in D.impulsos:
                if imp.posicion.x >= val_T:
                    necesita_recorte = True
                    break
        if necesita_recorte:
            texto_rec = f"({texto}) * (u({t}) - u({t} - ({mx.text(T_expr)})))"
            D = _lee_senal(texto_rec, t, trace)

    fracs: list[Fraccion] = []
    especiales: list[tuple[mx.Expr, mx.Expr]] = []
    abscisa = None
    alfas_simb = []

    for tramo in D.tramos:
        if Q.es_cero(tramo.expr):
            continue
        a = tramo.desde
        b = tramo.hasta
        if b is not None and b.x <= 0:
            continue
        a_expr = mx.Num(Fraction(0)) if a is None or a.x <= 0 else a.expr

        subst_total = mx.substitute(tramo.expr, t, mx.Sym("t")) if t != "t" else tramo.expr
        es_cuasi_total = False
        try:
            g_total = Q.leer(subst_total, "t")
            es_cuasi_total = True
        except UnsupportedError:
            pass

        if es_cuasi_total:
            if not g_total:
                continue
            desde = Q.desplaza(g_total, a_expr)
            for term in desde:
                fr = transformada_termino(term)
                fracs.append(Fraccion(a_expr, fr.num, fr.den))
            trace.regla("laplace.tramo", f"{mx.text(tramo.expr)} en ({mx.text(a_expr)}, "
                        f"{'+∞' if b is None else mx.text(b.expr)}): e^(−{mx.text(a_expr)}s)·"
                        f"L{{g({t} + {mx.text(a_expr)})}}" + ("" if b is None else
                                                             f" − e^(−{mx.text(b.expr)}s)·L{{g({t} + "
                                                             f"{mx.text(b.expr)})}}"),
                        why="g·[u(t − a) − u(t − b)] y el segundo teorema de traslación: "
                            "L{g(t)·u(t − a)} = e^(−as)·L{g(t + a)}")
            if b is None:
                for term in g_total:
                    al = mx.valor_real(term.alfa, {})
                    if al is not None and (abscisa is None or al > abscisa):
                        abscisa = float(al)
                    elif mx.variables(term.alfa):
                        alfas_simb.append(term.alfa)
            else:
                hasta = Q.desplaza(g_total, b.expr)
                for term in hasta:
                    fr = transformada_termino(term)
                    fracs.append(Fraccion(b.expr, [limpio(mx.Neg(c)) for c in fr.num], fr.den))
        else:
            sumandos = _separa_sumandos(tramo.expr)
            for signo, s_expr in sumandos:
                c_term = s_expr if signo > 0 else mx.Neg(s_expr)
                subst = mx.substitute(c_term, t, mx.Sym("t")) if t != "t" else c_term
                es_cuasi = False
                try:
                    g = Q.leer(subst, "t")
                    es_cuasi = True
                except UnsupportedError:
                    pass

                if es_cuasi:
                    if not g:
                        continue
                    desde = Q.desplaza(g, a_expr)
                    for term in desde:
                        fr = transformada_termino(term)
                        fracs.append(Fraccion(a_expr, fr.num, fr.den))
                    trace.regla("laplace.tramo", f"{mx.text(c_term)} en ({mx.text(a_expr)}, "
                                f"{'+∞' if b is None else mx.text(b.expr)}): e^(−{mx.text(a_expr)}s)·"
                                f"L{{g({t} + {mx.text(a_expr)})}}" + ("" if b is None else
                                                                     f" − e^(−{mx.text(b.expr)}s)·L{{g({t} + "
                                                                     f"{mx.text(b.expr)})}}"),
                                why="g·[u(t − a) − u(t − b)] y el segundo teorema de traslación: "
                                    "L{g(t)·u(t − a)} = e^(−as)·L{g(t + a)}")
                    if b is None:
                        for term in g:
                            al = mx.valor_real(term.alfa, {})
                            if al is not None and (abscisa is None or al > abscisa):
                                abscisa = float(al)
                            elif mx.variables(term.alfa):
                                alfas_simb.append(term.alfa)
                    else:
                        hasta = Q.desplaza(g, b.expr)
                        for term in hasta:
                            fr = transformada_termino(term)
                            fracs.append(Fraccion(b.expr, [limpio(mx.Neg(c)) for c in fr.num], fr.den))
                else:
                    spec = _transforma_especial(c_term, t, trace)
                    if spec is None:
                        raise _no(f"«{mx.text(c_term)}» no tiene transformada conocida en la tabla")
                    F_s, al_val, al_simb = spec
                    especiales.append((a_expr, F_s))
                    if b is None:
                        if al_val is not None and (abscisa is None or al_val > abscisa):
                            abscisa = float(al_val)
                        if al_simb is not None:
                            alfas_simb.append(al_simb)
                    else:
                        especiales.append((b.expr, limpio(mx.Neg(F_s))))

    for imp in D.impulsos:
        if imp.posicion.x < 0:
            continue
        num = [mx.Num(Fraction(0))] * imp.orden + [imp.area]
        fracs.append(Fraccion(imp.posicion.expr if imp.posicion.x > 0 else mx.Num(Fraction(0)),
                              num, [Fraction(1)]))
        trace.regla("laplace.delta", f"L{{δ{'′' * imp.orden}({t} − {imp.posicion})}} = "
                    f"s^{imp.orden}·e^(−{imp.posicion}·s)",
                    why="propiedad de criba de la delta (convenio 0⁻: la delta en 0 cuenta)")

    if T_expr is not None:
        txt = "Re s > 0"
        abscisa = 0.0 if abscisa is None or abscisa < 0.0 else abscisa
        trace.regla("laplace.periodica",
                    f"f({t}) periódica de período T = {mx.text(T_expr)}: F(s) = F₀(s) / (1 − e^(−{mx.text(T_expr)}·s))",
                    why="teorema de la transformada de funciones periódicas: "
                        "L{f}(s) = 1/(1 − e^(−sT)) · ∫₀ᵀ f(t)e^(−st) dt")
    elif abscisa is None and not alfas_simb:
        txt = "toda s (señal de soporte acotado)"
    elif alfas_simb:
        partes = list(dict.fromkeys(mx.text(al) for al in alfas_simb))
        partes = [f"Re({p})" for p in partes]
        if abscisa is not None:                             # e^(−at) + 1 pide las dos cosas
            partes.insert(0, str(Fraction(abscisa).limit_denominator(10 ** 6)))
        txt = f"Re s > {partes[0]}" if len(partes) == 1 else f"Re s > máx({', '.join(partes)})"
    else:
        al = Fraction(abscisa).limit_denominator(10 ** 6)
        txt = f"Re s > {al if abs(float(al) - abscisa) < 1e-12 else f'{abscisa:.10g}'}"
    r = Directa(fracs, abscisa, txt, D, especiales, periodo=T_expr)
    trace.regla("laplace.resultado", r.texto(),
                why="tabla operacional de Laplace (cuasipolinomios, potencias fraccionarias, logaritmos)")
    _verifica_directa(D, r, t, trace)
    return r


def valor_senal(D, t: float, env: dict | None = None) -> float:
    env_eval = {D.var: t}
    if env:
        env_eval.update(env)
    total = 0.0
    for tramo in D.tramos:
        if tramo.contiene(t):
            try:
                v = mx.valor_real(tramo.expr, env_eval)
            except (OverflowError, ValueError):
                v = None
            total += float(v) if v is not None else 0.0
    return total


def _verifica_directa(D, r: Directa, t: str, trace: Trace) -> None:
    F = r.expr()
    vars_senal = {v for tr in D.tramos for v in mx.variables(tr.expr)}
    params = sorted((mx.variables(F) | vars_senal) - {S, t, D.var})
    param_env = {p_name: 0.7 + 0.4 * i for i, p_name in enumerate(params)}

    base = 0.0 if r.abscisa is None else r.abscisa
    for tr in D.tramos:
        if tr.hasta is None and not Q.es_cero(tr.expr):
            subst = mx.substitute(tr.expr, t, mx.Sym("t")) if t != "t" else tr.expr
            try:
                for term in Q.leer(subst, "t"):
                    val = mx.valor_real(term.alfa, param_env)
                    if val is not None and float(val) > base:
                        base = float(val)
            except UnsupportedError:
                pass

    peor = 0.0
    probados = 0
    cortes = sorted({0.0} | {p.x for tr in D.tramos for p in (tr.desde, tr.hasta)
                             if p is not None and p.x > 0})
    singular = _es_singular_en_cero(D)

    for s in (base + 1.3, base + 2.7, base + 4.1):
        total = 0.0
        tramos = list(zip(cortes, cortes[1:])) + [(cortes[-1], None)]
        for a, b in tramos:
            if b is None:
                # [a, ∞): t = a + u/(1 − u) o regularización t = (u/(1−u))²
                if a == 0.0 and singular:
                    def g_sing(u, s=s):
                        if u <= 0 or u >= 1:
                            return 0.0
                        tt = (u / (1 - u)) ** 2
                        try:
                            val = math.exp(-s * tt) * valor_senal(D, tt, param_env)
                            return val * 2 * u / (1 - u) ** 3
                        except (OverflowError, ValueError):
                            return 0.0
                    total += _cuadratura(g_sing, 0.0, 1.0)
                else:
                    def g(u, a=a, s=s):
                        if u >= 1:
                            return 0.0
                        tt = a + u / (1 - u)
                        try:
                            return math.exp(-s * tt) * valor_senal(D, tt, param_env) / (1 - u) ** 2
                        except (OverflowError, ValueError):
                            return 0.0
                    total += _cuadratura(g, 0.0, 1.0)
            else:
                if a == 0.0 and singular:
                    def g_finito(u, b=b, s=s):
                        if u <= 0 or u >= 1:
                            return 0.0
                        tt = b * (u ** 2)
                        try:
                            val = math.exp(-s * tt) * valor_senal(D, tt, param_env)
                            return val * 2 * b * u
                        except (OverflowError, ValueError):
                            return 0.0
                    total += _cuadratura(g_finito, 0.0, 1.0)
                else:
                    total += _cuadratura(lambda x, s=s: math.exp(-s * x) * valor_senal(D, x, param_env), a, b)
        for imp in D.impulsos:
            if imp.posicion.x >= 0:
                area = float(mx.valor_real(imp.area, param_env) or 0.0)
                total += area * (s ** imp.orden) * math.exp(-s * imp.posicion.x)

        if r.periodo is not None:
            T_val = mx.valor_real(r.periodo, param_env)
            if T_val is not None:
                try:
                    total = total / (1.0 - math.exp(-s * float(T_val)))
                except (OverflowError, ZeroDivisionError):
                    pass

        env_s = dict(param_env)
        env_s[S] = s
        exacto = mx.valor_real(F, env_s)
        if exacto is None:
            continue
        probados += 1
        peor = max(peor, abs(total - exacto) / max(1.0, abs(exacto)))
    if probados and peor < 1e-7:
        trace.verificacion("laplace.cuadratura", f"F(s) frente a ∫₀^∞ e^(−st)f(t)dt por "
                           f"cuadratura en {probados} valores de s: desviación {peor:.2g}",
                           why="la definición calculada por otro camino")
        return
    raise _error("DISCREPANT", f"la transformada no coincide con la integral (desviación "
                 f"{peor:.3g})")
