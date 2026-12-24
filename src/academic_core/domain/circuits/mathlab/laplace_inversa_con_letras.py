# SPDX-License-Identifier: MIT
"""Inversa de Laplace de una fracción con letras: 1/(s + a), ω/(s² + ω²), 1/(s·(s + a)), 1/(s² + 2as + a² + b²).

El denominador se parte en factores; los de grado 1 dan exponenciales (con
potencias de t si se repiten) y los de grado 2, si no se repiten, senos y
cosenos. Fuera queda lo que tenga grado mayor, se repita con grado 2 o lleve retardos.
"""

from __future__ import annotations

import math
from math import factorial

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.contrato import unsupported
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, reducida
from academic_core.domain.circuits.mathlab.taylor_con_letras import _CERO, _UNO, _n, _por, _Series
from academic_core.domain.circuits.mathlab.trace import Trace


def _coeficientes(f: A.Expr, s: str) -> list[A.Expr]:
    por_grado: dict[int, P.Polynomial] = {}
    for m, c in P.as_poly(f).items():
        k = P.mono_exp(m, s)
        por_grado.setdefault(k, {})[tuple((v, e) for v, e in m if v != s)] = c
    return [P.ordenado(por_grado[k]) if k in por_grado else _CERO for k in range(max(por_grado) + 1)]


def _termino(c: A.Expr, potencia: int, t: str, *funciones: A.Expr) -> A.Expr | None:
    if c == _CERO:
        return None
    negado = isinstance(c, A.Neg) or isinstance(c, A.Num) and c.value < 0
    m = (c.arg if isinstance(c, A.Neg) else A.Num(-c.value)) if negado else c
    if potencia:
        m = _por(m, A.Sym(t) if potencia == 1 else A.Pow(A.Sym(t), _n(potencia)))
    for f in funciones:
        m = _por(m, f)
    return A.Neg(m) if negado else m


def _exp(r: A.Expr, t: str) -> A.Expr:
    if r == _CERO:
        return _UNO
    negado = isinstance(r, A.Neg) or isinstance(r, A.Num) and r.value < 0
    m = (r.arg if isinstance(r, A.Neg) else A.Num(-r.value)) if negado else r
    k = _por(m, A.Sym(t))
    return A.Pow(A.Const("e"), A.Neg(k) if negado else k)


def _raiz(d: A.Expr) -> tuple[A.Expr, str]:
    """√d con los cuadrados fuera, y la condición. El signo de lo que sale no importa: cos(wt) y sen(wt)/w no cambian con −w."""
    letras = sorted(mvexpr_walk.variables(d))
    try:
        n, m = _lee(d, [])
    except _NoEs:
        return A.Root(2, d), f"Si {mvexpr_presentacion.pretty(d)} > 0"
    (kn, fn), (kd, fd) = _parte(n, letras), _parte(m, letras)
    k = kn / kd
    fuera: A.Expr = _UNO
    signo, partes = (-1 if k < 0 else 1), []
    arriba = (abs(k.numerator), fn)
    for par in (arriba, (k.denominator, fd)):
        numero, fs = par
        r = math.isqrt(numero)
        sale, queda = (_n(r), _UNO) if r * r == numero else (_UNO, _n(numero))
        for f, v in fs.items():
            sale = _por(sale, _UNO if v < 2 else f if v < 4 else A.Pow(f, _n(v // 2)))
            queda = _por(queda, f if v % 2 else _UNO)
        p = P.scale(P.as_poly(queda), signo if par is arriba else 1)
        queda = P.ordenado(p)
        if isinstance(queda, A.Add | A.Sub) and mvexpr_presentacion.text(queda).startswith("-"):
            queda = min((queda, P.ordenado(p, ascendente=True)), key=lambda x: mvexpr_presentacion.text(x).startswith("-"))      # 1 − ζ²
        partes.append((sale, queda))
    (a, b), (c, e) = partes
    fuera = reducida(A.Div(a, c)) if mvexpr_walk.variables(A.Div(a, c)) else A.Num(a.value / c.value)
    if (b, e) == (_UNO, _UNO):
        return fuera, ""
    dentro = b if e == _UNO else A.Div(b, e)
    condicion = f"Si {mvexpr_presentacion.pretty(dentro)} > 0" if mvexpr_walk.variables(dentro) else ""
    if isinstance(dentro, A.Div) and dentro.left == _UNO:
        return A.Div(fuera, A.Root(2, dentro.right)), condicion
    return _por(fuera, A.Root(2, dentro)), condicion


def _hiperbolicas(w: A.Expr) -> bool:
    """El cuadrado ha salido negativo sea cual sea la letra: s² − 3."""
    return any(isinstance(n, A.Root) and isinstance(n.radicand, A.Neg | A.Num) and (not isinstance(n.radicand, A.Num) or n.radicand.value < 0) and not mvexpr_walk.variables(n.radicand) for n in mvexpr_walk._walk(w))


def inversa(F: A.Expr, s: str, t: str, trace: Trace) -> tuple[A.Expr, list[str]]:
    letras = sorted(mvexpr_walk.variables(F))
    try:
        n, d = _lee(F, [])
    except _NoEs:
        raise unsupported("con letras, la inversa se hace si F(s) es un cociente de polinomios") from None
    if t in letras:
        raise unsupported(f"F(s) ya lleva la letra {t}, que es la del tiempo")
    (kn, fn), (kd, fd) = _parte(n, letras), _parte(d, letras)
    for f in set(fn) & set(fd):
        k = min(fn[f], fd[f])
        fn[f] -= k
        fd[f] -= k
    con_s = {f: v for f, v in fd.items() if v and s in mvexpr_walk.variables(f)}
    fuera: A.Expr = A.Num(kn / kd)
    for f, v in fd.items():
        if v and f not in con_s:
            fuera = A.Div(fuera, A.Pow(f, _n(v)))
    arriba: A.Expr = fuera
    for f, v in fn.items():
        if v:
            arriba = A.Mul(arriba, A.Pow(f, _n(v)))
    grados = {f: len(_coeficientes(f, s)) - 1 for f in con_s}
    if sum(grados[f] * v for f, v in con_s.items()) <= sum((len(_coeficientes(f, s)) - 1) * v for f, v in fn.items() if v and s in mvexpr_walk.variables(f)):
        raise unsupported("el numerador tiene que ser de menor grado que el denominador: si no, salen impulsos")
    if any(g > 2 or g == 2 and v > 1 for (f, v) in con_s.items() for g in (grados[f],)):
        raise unsupported("con letras, el denominador tiene que partirse en factores de grado 1, o de grado 2 sin repetir")
    if sum(g == 2 for g in grados.values()) > 1:
        raise unsupported("con letras, como mucho un factor de grado 2 en el denominador")
    trace.regla("laplace.factores", "polos: " + ", ".join(f"{mvexpr_presentacion.pretty(f)} = 0" + (f" ({v} veces)" if v > 1 else "") for f, v in con_s.items()))

    def cociente(sin: A.Expr | None) -> A.Expr:
        out = arriba
        for f, v in con_s.items():
            if f != sin:
                out = A.Div(out, A.Pow(f, _n(v)))
        return out
    trozos: list[A.Expr] = []
    simples: list[A.Expr] = []
    condiciones: list[str] = []
    raices: list[A.Expr] = []
    for f, v in con_s.items():
        if grados[f] == 2:
            continue
        b, a = _coeficientes(f, s)
        r = _CERO if b == _CERO else reducida(A.Neg(A.Div(b, a)))
        raices.append(r)
        serie = _Series(s, r, v - 1).de(reducida(A.Div(cociente(f), A.Pow(a, _n(v)))))
        for j, c in enumerate(serie):                       # c/(s − r)^(v − j)
            grado = v - 1 - j
            c = c if c == _CERO else reducida(c)
            if c == _CERO:
                continue
            polo = A.Sym(s) if r == _CERO else A.Sub(A.Sym(s), r)
            simples.append(A.Div(c, polo if grado == 0 else A.Pow(polo, _n(grado + 1))))
            trozos.append(_termino(reducida(A.Div(c, _n(factorial(grado)))), grado, t, _exp(r, t)))
            trace.regla("laplace.residuo", f"en {s} = {mvexpr_presentacion.pretty(r)} el coeficiente es {mvexpr_presentacion.pretty(c)}")
    for i, r in enumerate(raices):
        for q in raices[:i]:
            dif = reducida(A.Sub(r, q))
            if mvexpr_walk.variables(dif):
                condiciones += [f"Si {mvexpr_presentacion.pretty(x)} ≠ 0" for x in _parte(_lee(dif, [])[0], sorted(mvexpr_walk.variables(dif)))[1]]
    for f in con_s:
        if grados[f] != 2:
            continue
        c0, c1, c2 = _coeficientes(f, s)

        def recta(x: int) -> A.Expr:                        # lo que queda arriba de s² + bs + c, en s = x
            en = lambda e: mvexpr_walk.substitute(e, s, _n(x))  # noqa: E731
            resta = en(A.Div(cociente(f), c2))
            for q in simples:
                resta = A.Sub(resta, A.Mul(en(q), A.Div(en(f), c2)))
            return reducida(resta)
        en2, en3 = recta(2), recta(3)
        B = reducida(A.Sub(en3, en2))
        C0 = reducida(A.Sub(en2, A.Mul(_n(2), B)))
        alfa = _CERO if c1 == _CERO else reducida(A.Neg(A.Div(c1, A.Mul(_n(2), c2))))
        w, condicion = _raiz(reducida(A.Sub(A.Div(c0, c2), A.Mul(alfa, alfa))))
        if _hiperbolicas(w):
            raise unsupported("ese factor de grado 2 tiene raíces reales que no son fracciones: con letras no está hecho")
        if condicion:
            condiciones.append(condicion)
        trace.regla("laplace.cuadrado", f"se completa el cuadrado: ({s} - ({mvexpr_presentacion.pretty(alfa)}))² + ({mvexpr_presentacion.pretty(w)})²" if alfa != _CERO else f"{s}² + ({mvexpr_presentacion.pretty(w)})²: un seno y un coseno")
        angulo = _por(w, A.Sym(t))
        seno = reducida(A.Div(A.Add(C0, A.Mul(B, alfa)), w))
        trozos += [_termino(B, 0, t, _exp(alfa, t), A.Call("cos", (angulo,))), _termino(seno, 0, t, _exp(alfa, t), A.Call("sin", (angulo,)))]
    trozos = [x for x in trozos if x is not None]
    trozos.sort(key=lambda x: isinstance(x, A.Neg))
    out = trozos[0]
    for x in trozos[1:]:
        out = A.Sub(out, x.arg) if isinstance(x, A.Neg) else A.Add(out, x)
    return out, list(dict.fromkeys(condiciones))


def retardo(F: A.Expr, s: str) -> tuple[A.Expr, A.Expr] | None:
    """e^(−T·s)·R(s) → (R, T); None si no hay esa exponencial."""
    from academic_core.domain.circuits.mathlab import impropia_base

    arriba, abajo = impropia_base._factores_mul_div(F)
    for i, f in enumerate(arriba):
        k = f.exponent if isinstance(f, A.Pow) and f.base == A.Const("e") else f.args[0] if isinstance(f, A.Call) and f.name == "exp" else None
        if k is None or s not in mvexpr_walk.variables(k):
            continue
        cs = _coeficientes(k, s)
        if len(cs) != 2 or cs[0] != _CERO:
            return None
        r: A.Expr = _UNO
        for x in arriba[:i] + arriba[i + 1:]:
            r = _por(r, x)
        for x in abajo:
            r = A.Div(r, x)
        return r, reducida(A.Neg(cs[1]))
    return None


def comprueba(F: A.Expr, f: A.Expr, s: str, t: str) -> bool:
    """La transformada de lo que ha salido, medida con números (regla de Simpson) en varias letras, vuelve a dar F(s)."""
    letras = sorted(mvexpr_walk.variables(F) - {s})
    vistos = 0
    for env in L._entornos(letras):
        for s0 in (9.0, 11.5):
            debe = L._valor(F, {**env, s: s0})
            hasta, n = 7.0, 2800
            ys = [L._valor(f, {**env, t: hasta * k / n}) for k in range(n + 1)]
            if debe is None or None in ys:
                continue
            ys = [y * math.exp(-s0 * hasta * k / n) for k, y in enumerate(ys)]
            area = (ys[0] + ys[-1] + 4 * sum(ys[1:-1:2]) + 2 * sum(ys[2:-1:2])) * hasta / n / 3
            if abs(area - debe) > 1e-7 * (abs(debe) + 1e-3):
                return False
            vistos += 1
    return vistos >= 4


__all__ = ["comprueba", "inversa", "retardo"]
