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
    return A.Pow(A.Const("e"), A.Neg(A.Mul(k.arg, A.Sym(t))) if isinstance(k, A.Neg) else A.Mul(k, A.Sym(t)))


def _mas(a: A.Expr, yp: A.Expr) -> A.Expr:
    return a if yp == _CERO else A.Add(a, yp)


def _positivo(e: A.Expr) -> A.Expr:
    p = P.as_poly(e)
    return min((P.ordenado(p), P.ordenado(p, ascendente=True)), key=lambda x: mvexpr_presentacion.text(x).startswith("-"))


def resuelve(a: A.Expr, b: A.Expr, c: A.Expr, f: A.Expr, t: str, trace: Trace) -> PorCasos:
    letras = sorted(set().union(*(mvexpr_walk.variables(x) for x in (a, b, c))))
    if t in letras or t in mvexpr_walk.variables(f):
        raise unsupported("con letras, el segundo miembro tiene que ser constante")
    try:
        alfa = reducida(A.Neg(A.Div(b, A.Mul(A.Num(Fraction(2)), a))))
        d = reducida(A.Sub(A.Div(c, a), A.Mul(alfa, alfa)))         # c/a − (b/2a)²: > 0, oscila
        signo, duda = (0, None) if d == _CERO else _signo(d, letras)
    except _NoEs:
        raise unsupported("los coeficientes tienen que ser cuentas de sumar, restar, multiplicar y dividir") from None
    if d != _CERO and signo == 0:
        raise unsupported("con esas letras no sé escribir cuándo oscila y cuándo no: dales un número")
    yp = _CERO if f == _CERO else reducida(A.Div(f, c))
    C1, C2, x = A.Sym("C1"), A.Sym("C2"), A.Sym(t)
    trace.regla("edo.caracteristico", f"las raíces de la ecuación característica son {mvexpr_presentacion.pretty(alfa)} ± √({mvexpr_presentacion.pretty(reducida(A.Neg(d)) if d != _CERO else _CERO)})", why="con números complejos, senos y cosenos; con raíces reales, dos exponenciales; con una doble, aparece t·e^(λt)")

    def dos_reales() -> A.Expr:
        r, _c = _raiz(reducida(A.Neg(d)))
        lo, hi = A.Add(alfa, r), A.Sub(alfa, r)
        if not any(isinstance(n, A.Root) for n in mvexpr_walk._walk(r)):
            lo, hi = reducida(lo), reducida(hi)
        return _mas(A.Add(A.Mul(C1, _exp(lo, t)), A.Mul(C2, _exp(hi, t))), yp)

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
    bien = comprueba(a, b, c, f, t, d, casos, doble)
    if not bien:
        raise unsupported("la solución con letras no ha pasado la comprobación: dales un número")
    trace.verificacion("edo.letras", "cada solución, puesta en la ecuación con números en las letras, la cumple")
    return PorCasos([], yp, "característico con letras, por casos", t=t, casos=casos, letras=tuple(letras))


def comprueba(a: A.Expr, b: A.Expr, c: A.Expr, f: A.Expr, t: str, d: A.Expr, casos: list[tuple[str, A.Expr]], doble: A.Expr) -> bool:
    """a·y″ + b·y′ + c·y − f = 0 con números; la doble solo lo cumple si d = 0: fuera de ahí tiene que sobrar justo a·d·(y − yp)."""
    letras = sorted(set().union(*(mvexpr_walk.variables(x) for x in (a, b, c, f))))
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
                vs = [valor(x, env) for x in (a, b, c, f, y, y1, y2, d)]
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            if None in vs:
                continue
            va, vb, vc, vf, v0, v1, v2, vd = vs
            sobra = va * v2 + vb * v1 + vc * v0 - vf
            if y is doble:
                sobra -= va * vd * (v0 - vf / vc)
            if abs(sobra) > 1e-7 * (1 + abs(va * v2) + abs(vb * v1) + abs(vc * v0)):
                return False
            vistos += 1
        if vistos < 3:
            return False
    return True


__all__ = ["PorCasos", "resuelve"]
