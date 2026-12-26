# SPDX-License-Identifier: MIT
"""Transformada de Fourier por la tabla, también con letras y en ω: e^(−a·t)·u(t) → 1/(a + iω), e^(−a|t|) → 2a/(a² + ω²).

X(ω) = ∫x(t)·e^(−iωt) dt. Sabe exponenciales con escalón (con potencias de t, senos y cosenos), e^(−a|t|), la campana, el pulso
entre dos escalones y, con impulsos, las constantes, los senos y los cosenos. Se comprueba integrando con números; los impulsos, al revés.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import laplace_directa, limite_con_letras, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.contrato import unsupported
from academic_core.domain.circuits.mathlab.fracciones_con_letras import reducida
from academic_core.domain.circuits.mathlab.primitivas_con_letras import _coeficientes, _constante, _entre, _por
from academic_core.domain.circuits.mathlab.trace import Trace

_0, _1, _2 = (A.Num(Fraction(k)) for k in range(3))
_W, _I, _PI = A.Sym("ω"), A.Const("i"), A.Const("pi")
_IW = A.Mul(_I, _W)
_NO = ("esa señal no está en la tabla: con letras salen e^(-a·t)·u(t) (también por tⁿ, sen o cos), e^(-a|t|), e^(-a·t²), un pulso entre dos escalones, "
       "constantes, senos y cosenos")


@dataclass
class Espectro:
    expr: A.Expr
    condiciones: list[str]
    integrables: list[A.Expr] = field(default_factory=list)              # lo que se puede integrar de −∞ a ∞
    suma: list[A.Expr] = field(default_factory=list)                     # su transformada
    ondas: list[tuple[A.Expr, list[tuple[A.Expr, A.Expr]]]] = field(default_factory=list)      # (x, [(área del impulso, dónde)])


def _sumandos(e: A.Expr, signo: int = 1) -> list[A.Expr]:
    if isinstance(e, A.Add | A.Sub):
        return _sumandos(e.left, signo) + _sumandos(e.right, signo if isinstance(e, A.Add) else -signo)
    if isinstance(e, A.Neg):
        return _sumandos(e.arg, -signo)
    return [e if signo > 0 else A.Neg(e)]


def _suma(ts: list[A.Expr]) -> A.Expr:
    ts = sorted(ts, key=lambda x: isinstance(x, A.Neg))
    out = ts[0]
    for x in ts[1:]:
        out = A.Sub(out, x.arg) if isinstance(x, A.Neg) else A.Add(out, x)
    return out


def _lineal(u: A.Expr, t: str) -> tuple[A.Expr, A.Expr] | None:
    """u = m·t + n → (m, n)."""
    n, d = limite_con_letras._fraccion(u)
    c = None if mvexpr_walk.depends(d, t) else _coeficientes(n, t)
    if c is None or 1 not in c or not set(c) <= {0, 1}:
        return None
    m, k = (reducida(A.Div(P.ordenado(c[j]), d)) if c.get(j) else _0 for j in (1, 0))
    return m, k


def _positivo(a: A.Expr, condiciones: list[str]) -> bool:
    if not mvexpr_walk.variables(a):
        return float(mvexpr_evaluacion_especiales.valor_real(a, {}) or 0) > 0
    if isinstance(a, A.Div) and not mvexpr_walk.variables(a.left) and _positivo(a.left, []):
        return _positivo(a.right, condiciones)              # 1/T > 0 es T > 0
    n, _d = limite_con_letras._fraccion(a)
    if mvexpr_presentacion.text(a).startswith("-"):
        raise unsupported("esa exponencial crece si la letra es positiva, y entonces no tiene transformada: escríbela con el menos delante, como e^(-a·t)·u(t)")
    p = P.as_poly(n)
    if len(p) == 1 and all(e % 2 == 0 for _v, e in next(iter(p))):                # 2·s² > 0 es s ≠ 0
        condiciones += [f"Si {v} ≠ 0" for v, _e in next(iter(p))]
    else:
        condiciones.append(f"Si {mvexpr_presentacion.pretty(a)} > 0")
    return True


def _con(k: A.Expr, arriba: A.Expr, abajo: A.Expr = _1) -> A.Expr:
    """k·arriba/abajo, en una sola fracción y con el signo delante."""
    n, d = limite_con_letras._fraccion(k)
    signo = 1
    r = reducida(A.Div(n, d)) if mvexpr_walk.variables(k) else k
    n, d = limite_con_letras._fraccion(r)
    if isinstance(n, A.Neg):
        n, signo = n.arg, -1
    if isinstance(n, A.Num):
        if n.value < 0:
            n, signo = A.Num(-n.value), -signo
        if n.value.denominator != 1:
            n, d = A.Num(Fraction(n.value.numerator)), _por(A.Num(Fraction(n.value.denominator)), d)
    e = _entre(_por(n, arriba), _por(d, abajo))
    return A.Neg(e) if signo < 0 else e


def _mas(a: A.Expr, b: A.Expr) -> A.Expr:
    return b if a == _0 else A.Add(a, b)


def _exponente(f: A.Expr) -> A.Expr | None:
    if isinstance(f, A.Pow) and f.base == A.Const("e"):
        return f.exponent
    return f.args[0] if isinstance(f, A.Call) and f.name == "exp" else None


def _cuadrado(e: A.Expr) -> A.Expr:
    return reducida(A.Pow(e, _2))


def _termino(x: A.Expr, t: str, out: Espectro) -> None:
    if isinstance(x, A.Neg):
        k, g = _constante(x.arg, t)
        k = A.Neg(k)
    else:
        k, g = _constante(x, t)
    n, alfa, modulo, campana, onda, escalon = 0, None, None, None, None, False
    for f in _planos(g):
        u = _exponente(f)
        if f == _1:
            continue
        if f == A.Sym(t):
            n += 1
        elif isinstance(f, A.Pow) and f.base == A.Sym(t) and isinstance(f.exponent, A.Num) and f.exponent.value.denominator == 1 and 0 < f.exponent.value <= 8:
            n += int(f.exponent.value)
        elif isinstance(f, A.Call) and f.name == "heaviside" and f.args[0] == A.Sym(t) and not escalon:
            escalon = True
        elif isinstance(f, A.Call) and f.name in ("sin", "cos") and onda is None and (r := _lineal(f.args[0], t)) and r[1] == _0:
            onda = f.name, r[0]
        elif u is not None and alfa is modulo is campana is None:
            c, h = _constante(u, t)
            if h == A.Call("abs", (A.Sym(t),)):
                modulo = reducida(A.Neg(c))
            elif h == A.Pow(A.Sym(t), _2):
                campana = reducida(A.Neg(c))
            elif r := _lineal(u, t):
                alfa = reducida(A.Neg(r[0]))
                k = k if r[1] == _0 else _por(k, A.Call("exp", (r[1],)))
            else:
                raise unsupported(_NO)
        else:
            raise unsupported(_NO)
    if onda is not None and mvexpr_presentacion.text(onda[1]).startswith("-"):
        k, onda = A.Neg(k) if onda[0] == "sin" else k, (onda[0], reducida(A.Neg(onda[1])))
    if alfa is not None and escalon and _positivo(alfa, out.condiciones) and (onda is None or n == 0):
        p = _mas(alfa, _IW)
        arriba, abajo = limite_con_letras._fraccion(alfa)
        if isinstance(alfa, A.Num):
            arriba, abajo = A.Num(Fraction(alfa.value.numerator)), A.Num(Fraction(alfa.value.denominator))
        if onda is None and n == 0 and abajo != _1:         # 1/(1/T + iω) es T/(1 + iωT)
            X = _con(_por(k, abajo), _1, _mas(arriba, _por(_I, _W, abajo) if mvexpr_walk.variables(abajo) else _por(abajo, _IW)))
        elif onda is None:
            X = _con(_por(k, A.Num(Fraction(math.factorial(n)))), _1, p if n == 0 else A.Pow(p, A.Num(Fraction(n + 1))))
        else:
            X = _con(k, p if onda[0] == "cos" else onda[1], A.Add(A.Pow(p, _2), _cuadrado(onda[1])))
    elif modulo is not None and not escalon and n == 0 and _positivo(modulo, out.condiciones):
        def pico(donde: A.Expr) -> A.Expr:
            return A.Add(_cuadrado(modulo), A.Pow(donde, _2))
        if onda is None:
            X = _con(_por(k, _2, modulo) if mvexpr_walk.variables(modulo) else reducida(_por(k, _2, modulo)), _1, pico(_W))
        elif onda[0] == "cos":
            X = A.Add(_con(k, modulo, pico(A.Sub(_W, onda[1]))), _con(k, modulo, pico(A.Add(_W, onda[1]))))
        else:
            raise unsupported(_NO)
    elif campana is not None and not escalon and n == 0 and onda is None and _positivo(campana, out.condiciones):
        X = _con(k, A.Mul(A.Root(2, reducida(A.Div(_PI, campana)) if mvexpr_walk.variables(campana) else _por(reducida(A.Div(_1, campana)), _PI)),
                          A.Call("exp", (A.Neg(_con(reducida(A.Div(_1, A.Mul(A.Num(Fraction(4)), campana))), A.Pow(_W, _2))),))))
    elif alfa is modulo is campana is None and not escalon and n == 0:
        d = lambda q: A.Call("delta", (q,))  # noqa: E731
        if onda is None:
            impulsos = [(_por(_2, _PI, k), _0)]
            X = _con(_por(k, _2) if mvexpr_walk.variables(k) else reducida(_por(k, _2)), _por(_PI, d(_W)))
        else:
            v = onda[1]
            dos = (A.Add if onda[0] == "cos" else A.Sub)(d(A.Sub(_W, v)), d(A.Add(_W, v)))
            X = _con(k, _por(_PI, dos) if onda[0] == "cos" else _por(_PI, _I, dos))
            X = X if onda[0] == "cos" else X.arg if isinstance(X, A.Neg) else A.Neg(X)
            i = _1 if onda[0] == "cos" else A.Neg(_I)
            impulsos = [(_por(_PI, i, k), v), (_por(_PI, i if onda[0] == "cos" else _I, k), A.Neg(v))]
        out.ondas.append((x, impulsos))
        out.expr = X if out.expr == _0 else _suma([*_sumandos(out.expr), X])
        return
    else:
        raise unsupported(_NO)
    out.integrables.append(x)
    out.suma.append(X)
    out.expr = X if out.expr == _0 else _suma([*_sumandos(out.expr), X])


def _planos(g: A.Expr) -> list[A.Expr]:
    return _planos(g.left) + _planos(g.right) if isinstance(g, A.Mul) else [g]


def _pulso(escalones: list[tuple[A.Expr, A.Expr]], xs: list[A.Expr], out: Espectro, trace: Trace) -> None:
    """c·(u(t − t₁) − u(t − t₂)): 2c·sen(ωT/2)/ω, girado si el pulso no está centrado en 0."""
    if len(escalones) != 2:
        raise unsupported("un escalón suelto no baja a 0 y no está en la tabla: hacen falta los dos lados del pulso, como u(t) - u(t - T)")
    (k1, t1), (k2, t2) = sorted(escalones, key=lambda q: mvexpr_presentacion.text(q[0]).startswith("-"))
    if reducida(A.Add(k1, k2)) != _0:
        raise unsupported("los dos escalones tienen que cancelarse al final")
    medio, centro = reducida(A.Div(A.Sub(t2, t1), _2)), reducida(A.Div(A.Add(t1, t2), _2))
    X = _con(_por(_2, k1), A.Call("sin", (_con(medio, _W),)), _W)
    if centro != _0:
        giro = A.Call("exp", (A.Neg(_con(centro, _por(_I, _W))),))
        X = A.Mul(X, giro)
        trace.regla("fourier.retardo", f"El pulso está centrado en {mvexpr_presentacion.pretty(centro)}: se multiplica por {mvexpr_presentacion.pretty(giro)}", why="retrasar una señal solo gira la fase")
    out.integrables += xs
    out.suma.append(X)
    out.expr = X if out.expr == _0 else _suma([*_sumandos(out.expr), X])


def espectro(senal: str, t: str, trace: Trace) -> Espectro:
    e = laplace_directa._expande(mvexpr_parser.parse(laplace_directa.prepara(senal, t)))
    if "ω" in mvexpr_walk.variables(e):
        e = mvexpr_walk.substitute(e, "ω", A.Sym("ω₀")) if "ω₀" not in mvexpr_walk.variables(e) else e
        trace.regla("fourier.nombre", "La ω de la señal se llama aquí ω₀, para no confundirla con la variable de X(ω)")
    out, escalones, bordes = Espectro(_0, []), [], []
    trace.regla("fourier.tabla", "Se busca cada sumando en la tabla, con X(ω) = ∫x(t)·e^(-iωt) dt", why="la transformada de una suma es la suma de las transformadas")
    for x in _sumandos(e):
        k, g = _constante(x.arg if isinstance(x, A.Neg) else x, t)
        if isinstance(g, A.Call) and g.name == "heaviside" and (r := _lineal(g.args[0], t)) and r[0] == _1:
            escalones.append((A.Neg(k) if isinstance(x, A.Neg) else k, reducida(A.Neg(r[1]))))
            bordes.append(x)
            continue
        _termino(x, t, out)
    if escalones:
        _pulso(escalones, bordes, out, trace)
    out.condiciones = list(dict.fromkeys(out.condiciones))
    trace.regla("fourier.resultado", texto(out.expr))
    return out


def texto(e: A.Expr) -> str:
    return f"X(ω) = {mvexpr_presentacion.pretty(e).replace('delta(', 'δ(')}"


def valor(e: A.Expr, env: dict[str, float]) -> complex:
    if isinstance(e, A.Num):
        return complex(float(e.value))
    if isinstance(e, A.Const):
        return {"i": 1j, "pi": complex(math.pi), "e": complex(math.e)}[e.name]
    if isinstance(e, A.Sym):
        return complex(env[e.name])
    if isinstance(e, A.Neg):
        return -valor(e.arg, env)
    if isinstance(e, A.Root):
        return valor(e.radicand, env) ** (1 / e.degree)
    if isinstance(e, A.Pow):
        return valor(e.base, env) ** valor(e.exponent, env)
    if isinstance(e, A.Call):
        return {"exp": cmath.exp, "sin": cmath.sin, "cos": cmath.cos}[e.name](valor(e.args[0], env))
    a, b = valor(e.left, env), valor(e.right, env)
    return a + b if isinstance(e, A.Add) else a - b if isinstance(e, A.Sub) else a * b if isinstance(e, A.Mul) else a / b


def comprueba(X: Espectro, t: str) -> bool:
    """La integral medida con números (Simpson a trozos) tiene que dar X(ω); y los impulsos, al deshacerlos, la onda."""
    letras = sorted({v for x in [*X.integrables, *(o[0] for o in X.ondas)] for v in mvexpr_walk.variables(x)} - {t})
    vistos = 0
    for base in (0.8, 1.45):
        env = {v: base + 0.33 * i for i, v in enumerate(letras)}
        for x, impulsos in X.ondas:
            for s in (-0.7, 0.4, 1.9):
                vuelve = sum(valor(k, env) * cmath.exp(1j * valor(donde, env) * s) for k, donde in impulsos) / (2 * math.pi)
                if abs(vuelve - valor(x, {**env, t: s})) > 1e-9:
                    return False
                vistos += 1
        if not X.integrables:
            continue
        cortes = {0.0}
        for x in X.integrables:
            for n in mvexpr_walk._walk(x):
                if isinstance(n, A.Call) and n.name == "heaviside" and (r := _lineal(n.args[0], t)):
                    cortes.add(float((-valor(r[1], env) / valor(r[0], env)).real))
        puntos = [-60.0, -8.0, *sorted(cortes), 8.0, 60.0]
        medidas = [0j, 0j]
        frecuencias = (0.6, 1.7)
        for a, b in zip(puntos, puntos[1:], strict=False):
            if b - a < 1e-12:
                continue
            m = 2 * max(60, int((b - a) * 25))
            for j in range(m + 1):
                s = a + (b - a) * j / m
                dentro = s + 1e-9 if j == 0 else s - 1e-9 if j == m else s
                y = sum(float(mvexpr_evaluacion_especiales.valor_real(x, {**env, t: dentro}) or 0.0) for x in X.integrables)
                peso = (1 if j in (0, m) else 4 if j % 2 else 2) * (b - a) / m / 3
                medidas = [z + peso * y * cmath.exp(-1j * w * s) for z, w in zip(medidas, frecuencias, strict=True)]
        for z, w in zip(medidas, frecuencias, strict=True):
            debe = sum(valor(e, {**env, "ω": w}) for e in X.suma)
            if abs(z - debe) > 1e-5 * (1 + abs(debe)):
                return False
            vistos += 1
    return vistos > 0


__all__ = ["Espectro", "comprueba", "espectro", "texto", "valor"]
