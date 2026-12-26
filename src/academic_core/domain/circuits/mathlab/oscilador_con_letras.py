# SPDX-License-Identifier: MIT
"""m·x″ + b·x′ + k·x = F con letras positivas: subamortiguado, crítico y sobreamortiguado, cada uno con su condición."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv as DM
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.contrato import unsupported
from academic_core.domain.circuits.mathlab.edo_lineal_constante import General
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, reducida
from academic_core.domain.circuits.mathlab.laplace_inversa_con_letras import _raiz
from academic_core.domain.circuits.mathlab.trace import Trace

_CERO, _UNO = A.Num(Fraction(0)), A.Num(Fraction(1))


@dataclass
class PorCasos(General):
    casos: list = field(default_factory=list)               # [(condición, solución)]
    letras: tuple = ()                                      # las que se toman positivas

    def texto(self) -> str:
        bonito = mvexpr_presentacion.pretty
        return "; ".join((f"Si {c}: " if c else "") + f"y = {bonito(y)}" for c, y in self.casos)


def _signo(d: A.Expr, letras: list[str]) -> tuple[int, A.Expr | None]:
    """(signo, factor que lo decide) con todas las letras positivas; el factor es None si el signo no depende de ellas."""
    n, m = _lee(d, [])
    (kn, fn), (kd, fd) = _parte(n, letras), _parte(m, letras)
    signo, duda = (1 if kn / kd > 0 else -1), None
    for f, v in [*fn.items(), *fd.items()]:
        cs = set(c > 0 for c in P.as_poly(f).values())
        if v % 2 == 0 or cs == {True}:
            continue
        if cs == {False}:
            signo = -signo
        elif duda is not None:
            return 0, None
        else:
            duda = f
    return signo, duda


def _exp(k: A.Expr, t: str) -> A.Expr:
    if k == _CERO:
        return _UNO
    return A.Pow(A.Const("e"), A.Neg(A.Mul(k.arg, A.Sym(t))) if isinstance(k, A.Neg) else A.Mul(k, A.Sym(t)))


def _mas(a: A.Expr, yp: A.Expr) -> A.Expr:
    return a if yp == _CERO else A.Add(a, yp)


def _positivo(e: A.Expr) -> A.Expr:
    p = P.as_poly(e)
    return min((P.ordenado(p), P.ordenado(p, ascendente=True)), key=lambda x: mvexpr_presentacion.text(x).startswith("-"))


def resuelve(a: A.Expr, b: A.Expr, c: A.Expr, f: A.Expr, t: str, trace: Trace) -> PorCasos:
    letras = sorted(set().union(*(mvexpr_walk.variables(x) for x in (a, b, c))))
    if t in letras:
        raise unsupported("los coeficientes tienen que ser constantes")
    try:
        alfa = reducida(A.Neg(A.Div(b, A.Mul(A.Num(Fraction(2)), a))))
        d = reducida(A.Sub(A.Div(c, a), A.Mul(alfa, alfa)))         # c/a − (b/2a)²: > 0, oscila
        signo, duda = (0, None) if d == _CERO else _signo(d, letras)
    except _NoEs:
        raise unsupported("los coeficientes tienen que ser cuentas de sumar, restar, multiplicar y dividir") from None
    if d != _CERO and signo == 0:
        raise unsupported("con esas letras no sé escribir cuándo oscila y cuándo no: dales un número")
    yp, donde = _CERO if f == _CERO else reducida(A.Div(f, c)), []
    if mvexpr_walk.depends(f, t):
        from academic_core.domain.circuits.mathlab import edo_forzada_con_letras

        yp, donde = edo_forzada_con_letras.particular_o_no(a, b, c, f, t)
        trace.regla("edo.particular", f"Solución particular: {mvexpr_presentacion.pretty(yp)}", why="se prueba una función de la misma forma que el segundo miembro y se igualan los coeficientes")
    C1, C2, x = A.Sym("C1"), A.Sym("C2"), A.Sym(t)
    trace.regla("edo.caracteristico", f"las raíces de la ecuación característica son {mvexpr_presentacion.pretty(alfa)} ± √({mvexpr_presentacion.pretty(reducida(A.Neg(d)) if d != _CERO else _CERO)})", why="con números complejos, senos y cosenos; con raíces reales, dos exponenciales; con una doble, aparece t·e^(λt)")

    def dos_reales() -> A.Expr:
        r, _c = _raiz(reducida(A.Neg(d)))
        lo, hi = A.Add(alfa, r), A.Sub(alfa, r)
        if not any(isinstance(n, A.Root) for n in mvexpr_walk._walk(r)):
            lo, hi = reducida(lo), reducida(hi)
        return _mas(A.Add(C1 if lo == _CERO else A.Mul(C1, _exp(lo, t)), C2 if hi == _CERO else A.Mul(C2, _exp(hi, t))), yp)

    def oscila() -> A.Expr:
        w, _c = _raiz(d)
        angulo = x if w == _UNO else A.Mul(w, x)
        return _mas(A.Mul(_exp(alfa, t), A.Add(A.Mul(C1, A.Call("cos", (angulo,))), A.Mul(C2, A.Call("sin", (angulo,))))), yp)
    doble = _mas(A.Mul(A.Add(C1, A.Mul(C2, x)), _exp(alfa, t)), yp)
    casos: list[tuple[str, A.Expr]] = []
    if d == _CERO:
        casos = [("", doble)]
    elif duda is None:
        r, _c = _raiz(reducida(A.Neg(d))) if signo < 0 else (_CERO, "")
        igual = ""
        if signo < 0 and not any(isinstance(n, A.Root) for n in mvexpr_walk._walk(r)):      # (a − b)²: puede ser 0
            fs = [f for f in _parte(_lee(r, [])[0], letras)[1] if len({v > 0 for v in P.as_poly(f).values()}) == 2]
            igual = mvexpr_presentacion.pretty(fs[0]) if fs else ""
        casos = [(f"{igual} ≠ 0" if igual else "", dos_reales() if signo < 0 else oscila())] + ([(f"{igual} = 0", doble)] if igual else [])
    else:
        q = P.ordenado(P.scale(P.as_poly(duda), signo))
        mayor, menor = _positivo(q), _positivo(P.ordenado(P.scale(P.as_poly(q), -1)))
        casos = [(f"{mvexpr_presentacion.pretty(mayor)} > 0", oscila()), (f"{mvexpr_presentacion.pretty(mayor)} = 0", doble), (f"{mvexpr_presentacion.pretty(menor)} > 0", dos_reales())]
    if donde:
        casos = [(" y ".join(x for x in (cond, *donde) if x), y) for cond, y in casos]
    bien = comprueba(a, b, c, f, t, d, casos, doble, yp)
    if not bien:
        raise unsupported("la solución con letras no ha pasado la comprobación: dales un número")
    trace.verificacion("edo.letras", "cada solución, puesta en la ecuación con números en las letras, la cumple")
    return PorCasos([], yp, "característico con letras, por casos", t=t, casos=casos, letras=tuple(letras))


def con_datos(ec, g: PorCasos, y0: A.Expr, v0: A.Expr, trace: Trace) -> str:
    """Cada caso con y(0) e y′(0): C1 y C2 salen de un sistema de dos ecuaciones que el valor en 0 deja casi resuelto."""
    from academic_core.domain.circuits.mathlab.edo_forzada_con_letras import en_cero, pliega

    bonito = mvexpr_presentacion.pretty
    y0 = pliega(A.Sub(y0, en_cero(g.particular, g.t)))
    v0 = pliega(A.Sub(v0, en_cero(DM.differentiate(g.particular, g.t), g.t)))
    fuera, cortas, casos = [], [], []
    for cond, y in g.casos:
        h = y if g.particular == _CERO else y.left              # la parte sin el segundo miembro
        vale, sube = en_cero(h, g.t), en_cero(DM.differentiate(h, g.t), g.t)
        # vale = p·C1 + q·C2 y sube = r·C1 + s·C2
        uno = {"C1": (_UNO, _CERO), "C2": (_CERO, _UNO)}
        (p, q), (r, s) = ([pliega(mvexpr_walk.substitute(mvexpr_walk.substitute(e, "C1", u), "C2", w)) for u, w in uno.values()] for e in (vale, sube))
        if q == _CERO:                                      # el valor en 0 da C1 a solas
            c1 = pliega(A.Div(y0, p))
            c2 = pliega(A.Div(A.Sub(v0, A.Mul(r, c1)), s))
        else:
            det = pliega(A.Sub(A.Mul(p, s), A.Mul(q, r)))
            c1 = pliega(A.Div(A.Sub(A.Mul(y0, s), A.Mul(q, v0)), det))
            c2 = pliega(A.Div(A.Sub(A.Mul(p, v0), A.Mul(r, y0)), det))
        nueva = pliega(mvexpr_walk.substitute(mvexpr_walk.substitute(h, "C1", c1), "C2", c2))
        nueva = _mas(nueva, g.particular) if nueva != _CERO else g.particular
        trace.regla("edo.iniciales", (f"Si {cond}: " if cond else "") + f"C1 = {bonito(c1)}, C2 = {bonito(c2)}", why="y(0) e y′(0) fijan las dos constantes")
        casos.append((cond, y, c1, c2))
        delante = f"Si {cond}: " if cond else ""
        fuera.append(f"{delante}y = {bonito(nueva)}")
        cortas.append(f"{delante}y = {bonito(y)}, con C1 = {bonito(c1)}, C2 = {bonito(c2)}")
    if not _cumple_los_datos(casos, ec, y0, v0, g):
        raise unsupported("la solución con letras no ha pasado la comprobación: dales un número")
    trace.verificacion("edo.letras.datos", "cada solución cumple la ecuación y los dos datos, con números en las letras")
    return "; ".join(fuera if len("".join(fuera)) < 900 else cortas)              # con las constantes dentro no hay quien la lea


def _cumple_los_datos(casos: list[tuple[str, A.Expr, A.Expr, A.Expr]], ec, y0: A.Expr, v0: A.Expr, g: PorCasos) -> bool:
    """Con números, cada caso donde vale: la ecuación y los dos datos en 0. La del caso crítico, para cualquier C1 y C2, ya la miró ``comprueba``."""
    c, b, a = ec.coefs
    t, valor = g.t, mvexpr_evaluacion_especiales.valor_real
    letras = sorted(set().union(*(mvexpr_walk.variables(x) for x in (a, b, c, ec.f, y0, v0))) - {t})
    vistos = {k: 0 for k in range(len(casos))}
    derivadas = [(d1, DM.differentiate(d1, t)) for d1 in (DM.differentiate(y, t) for _c, y, _1, _2 in casos)]
    yp1 = DM.differentiate(g.particular, t)
    for k in range(1, 300):
        if min(vistos.values()) >= 4:
            break
        env = {v: 0.17 + (k * (0.7548, 0.5698, 0.4142, 0.3247, 0.2361)[i % 5]) % 2.3 for i, v in enumerate(letras)}
        for i, (cond, y, c1, c2) in enumerate(casos):
            if vistos[i] >= 4:
                continue
            ks = [valor(e, env) for e in (c1, c2)]
            if None in ks:
                continue
            con = {**env, "C1": ks[0], "C2": ks[1]}
            y1, y2 = derivadas[i]
            en0 = [valor(e, {**con, t: 0.0}) for e in (y, y1, A.Add(y0, g.particular), A.Add(v0, yp1))]
            punto = [valor(e, {**con, t: 0.6}) for e in (a, b, c, ec.f, y, y1, y2)]
            if None in en0 or None in punto:
                continue
            va, vb, vc, vf, u0, u1, u2 = punto
            escala = 1 + abs(va * u2) + abs(vb * u1) + abs(vc * u0) + abs(en0[0]) + abs(en0[1])
            if abs(en0[0] - en0[2]) > 1e-7 * escala or abs(en0[1] - en0[3]) > 1e-7 * escala or " = 0" not in cond and abs(va * u2 + vb * u1 + vc * u0 - vf) > 1e-7 * escala:
                return False
            vistos[i] += 1
    return min(vistos.values()) >= 3


def comprueba(a: A.Expr, b: A.Expr, c: A.Expr, f: A.Expr, t: str, d: A.Expr, casos: list[tuple[str, A.Expr]], doble: A.Expr, yp: A.Expr) -> bool:
    """a·y″ + b·y′ + c·y − f = 0 con números; la doble solo lo cumple si d = 0: fuera de ahí tiene que sobrar justo a·d·(y − yp)."""
    letras = sorted(set().union(*(mvexpr_walk.variables(x) for x in (a, b, c, f))) - {t})
    valor = mvexpr_evaluacion_especiales.valor_real
    for _cond, y in casos:
        y1 = DM.differentiate(y, t)
        y2 = DM.differentiate(y1, t)
        vistos = 0
        for k in range(1, 400):
            if vistos >= 8:
                break
            env = {v: 0.17 + (k * (0.7548, 0.5698, 0.4142, 0.3247, 0.2361)[i % 5]) % 2.3 for i, v in enumerate(letras)} | {"C1": 1.3, "C2": -0.7, t: 0.2 + 0.11 * (k % 5)}
            try:
                vs = [valor(x, env) for x in (a, b, c, f, y, y1, y2, d, yp)]
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            if None in vs:
                continue
            va, vb, vc, vf, v0, v1, v2, vd, vp = vs
            sobra = va * v2 + vb * v1 + vc * v0 - vf
            if y is doble:
                sobra -= va * vd * (v0 - vp)
            if abs(sobra) > 1e-7 * (1 + abs(va * v2) + abs(vb * v1) + abs(vc * v0)):
                return False
            vistos += 1
        if vistos < 3:
            return False
    return True


__all__ = ["PorCasos", "resuelve"]
