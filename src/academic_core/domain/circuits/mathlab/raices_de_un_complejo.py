# SPDX-License-Identifier: MIT
"""Raíces de un complejo sin pasar por el ángulo: √(3 + 4i) = 2 + i, ∛(2 + 11i) = 2 + i, y ⁿ√(c·aⁿ) = a·ⁿ√c con letras.

La fórmula de De Moivre siempre vale, pero con un ángulo que no es de los conocidos deja cos(½·arctan(4/3))·√5. Aquí:

* si hay una raíz con partes racionales, se encuentra redondeando y se **demuestra** elevándola a n con fracciones; las demás salen de girarla;
* una raíz cuadrada es siempre √((|z| + a)/2) ± i·√((|z| − a)/2).
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as A
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.errors import UnsupportedError

_DENOMINADOR = 60


def _por(z: tuple[Fraction, Fraction], w: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
    return z[0] * w[0] - z[1] * w[1], z[0] * w[1] + z[1] * w[0]


def racional(a: Fraction, b: Fraction, n: int) -> tuple[Fraction, Fraction] | None:
    """Una raíz n-ésima de a + bi con partes racionales, la primera girando desde el ángulo principal; None si no hay ninguna."""
    if not (a or b) or not 2 <= n <= 12:
        return None
    try:
        r, t = cmath.polar(complex(a, b))
        candidatas = [cmath.rect(r ** (1 / n), (t + 2 * math.pi * k) / n) for k in range(n)]
    except OverflowError:
        return None
    for c in candidatas:
        w = Fraction(c.real).limit_denominator(_DENOMINADOR), Fraction(c.imag).limit_denominator(_DENOMINADOR)
        p = (Fraction(1), Fraction(0))
        for _ in range(n):
            p = _por(p, w)
        if p == (a, b):
            return w
    return None


def exactas(z, n: int) -> tuple | None:
    """Las n raíces, empezando por la principal, si se escriben sin el ángulo de z; None si no compensa."""
    from academic_core.domain.circuits.mathlab import numeros_complejos_base as N

    a, b = A.exact_value(z.real), A.exact_value(z.imag)
    if a is None or b is None or not (a or b):
        return None
    a, b = Fraction(a), Fraction(b)
    w = racional(a, b, n)
    if w is not None:
        base = N.Complejo(A.Num(w[0]), A.Num(w[1]))
        giros = [k for k in range(n)]
        principal = cmath.phase(complex(a, b)) / n
        # la que se ha encontrado puede no ser la principal: se cuenta cuántos pasos le lleva
        salto = round((cmath.phase(complex(*map(float, w))) - principal) * n / (2 * math.pi)) % n
        return tuple(base if (k - salto) % n == 0 else _girada(base, (k - salto) % n, n) for k in giros)
    if n != 2 or not any(isinstance(m, A.Call) and m.name == "atan" for m in mvexpr_walk._walk(z.argumento())):
        return None
    mod = z.modulo()
    u, v = (N._fuerte(A.Root(2, N._fuerte(A.Div(op(mod, A.Num(a)), A.Num(Fraction(2)))))) for op in (A.Add, A.Sub))
    v = N._fuerte(A.Neg(v)) if b < 0 else v
    return N.Complejo(u, v), N.Complejo(N._fuerte(A.Neg(u)), N._fuerte(A.Neg(v)))


def _girada(z, k: int, n: int):
    from academic_core.domain.circuits.mathlab import numeros_complejos_base as N

    angulo = N._normaliza(A.Mul(A.Num(Fraction(2 * k, n)), A.PI))
    r = z * N.Complejo(N._fuerte(A.Call("cos", (angulo,))), N._fuerte(A.Call("sin", (angulo,))))
    return N.Complejo(N._fuerte(r.real), N._fuerte(r.imag))


def con_letras(partes: tuple[A.Expr, A.Expr], n: int, trace) -> tuple[list[str], list[str], int]:
    """(las raíces, condiciones, comprobaciones) de c·m con c un número complejo y m un producto de potencias de las letras."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion as P
    from academic_core.domain.circuits.mathlab import numeros_complejos_base as N
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
    from academic_core.domain.circuits.mathlab.complejos_con_letras import escrito
    from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
    from academic_core.errors import AcademicCoreError

    try:
        re_, im_ = (PM.as_poly(p) for p in partes)
    except AcademicCoreError as e:
        raise UnsupportedError("con letras solo saco las raíces de un número por potencias de las letras, como 8·a³·i") from e
    monomios = {m for p in (re_, im_) for m, c in p.items() if c}
    if len(monomios) != 1:
        raise UnsupportedError("con letras solo saco las raíces de un número por potencias de las letras, como 8·a³·i: en una suma dependen del ángulo")
    (m,) = monomios
    c = N.Complejo(A.Num(Fraction(re_.get(m, 0))), A.Num(Fraction(im_.get(m, 0))))
    sale = exactas(c, n) or N.de_moivre(c.modulo(), c.argumento(), n)
    fuera: A.Expr = A.Num(Fraction(1))
    condiciones = []
    for v, k in m:
        q = Fraction(k, n)
        fuera = A.Mul(fuera, A.Pow(A.Sym(v), A.Num(q)) if q != 1 else A.Sym(v))
        if q.denominator != 1:
            condiciones.append(f"{v} > 0")
    fuera = limpio(fuera)
    trace.regla("complejo.raiz_de_producto", f"{P.pretty(fuera)} elevado a {n} da la parte con letras; queda sacar las {n} raíces de {c.texto()}", why="la raíz de un producto es el producto de las raíces")
    textos, bien = [], 0
    for r in sale:
        z = limpio(A.Mul(r.real, fuera)), limpio(A.Mul(r.imag, fuera))
        for t in (Fraction(3, 2), Fraction(5, 7)) if condiciones else (Fraction(3, 2), Fraction(-5, 7)):
            env = {v: float(t) + i for i, (v, _k) in enumerate(m)}
            x, y, a, b = (E.valor_real(q, env) for q in (*z, *partes))
            if None in (x, y, a, b) or abs(complex(x, y) ** n - complex(a, b)) > 1e-8 * (1 + abs(complex(a, b))):
                raise UnsupportedError("las raíces con letras no han pasado la comprobación")
            bien += 1
        textos.append(escrito(tuple(mvexpr_parser.parse(P.text(q)) for q in z)))
    return textos, [f"Con {' y '.join(condiciones)}"] if condiciones else [], bien


def argumento_con_letras(partes: tuple[A.Expr, A.Expr]) -> tuple[dict[str, str], list[str]]:
    """El argumento principal según los signos de las dos partes: arctan(b/a) solo vale con a > 0."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion as P
    from academic_core.domain.circuits.mathlab.complejos_con_letras import _bonita, _r
    from academic_core.domain.circuits.mathlab.numeros_complejos_base import _fuerte

    a, b = partes
    a, b, cociente = _r(a), _r(b), None if a == A.Num(Fraction(0)) else _r(A.Div(b, a))
    imposible = isinstance(a, A.Div) and not mvexpr_walk.variables(a.left)                     # 1/a no es 0 nunca, y tiene el signo de a
    if imposible:
        a = _r(A.Mul(a.left, a.right))
    (ta, va), (tb, vb) = ((P.pretty(t.arg), True) if isinstance(t, A.Neg) else (P.pretty(t), False) for t in (_bonita(a), _bonita(b)))     # −a > 0 es a < 0
    sa, sb = _signo(a), _signo(b)

    def si(*cs: tuple[str, str, int | None]) -> str | None:
        """La condición escrita, sin lo que ya se sabe; None si es imposible."""
        dichas = []
        for texto, pide, signo in cs:
            cumple = {">": (1,), "<": (-1,), "=": (0,), "≥": (0, 1)}[pide]
            if signo is None:
                dichas.append(f"{texto} {({'>': '<', '<': '>', '≥': '≤'}.get(pide, pide) if (va if texto is ta else vb) else pide)} 0")
            elif signo not in cumple:
                return None
        return " y ".join(dichas)

    casos: list[tuple[str | None, str]] = []
    q = cociente if sa != 0 else None
    if sb == 0:
        casos = [(si((ta, ">", sa)), "0"), (si((ta, "<", sa)), "π")]
    elif q is not None and not mvexpr_walk.variables(q):                    # a + a·i: el cociente no depende de la letra
        angulo = _fuerte(A.Call("atan", (q,)))
        otro = _fuerte((A.Sub if (E.valor_real(q, {}) or 0) > 0 else A.Add)(angulo, A.PI))
        casos = [(si((ta, ">", sa)), P.pretty(angulo)), (si((ta, "<", sa)), P.pretty(otro))]
    else:
        if q is not None:
            t = P.pretty(A.Call("atan", (_bonita(q),)))
            casos = [(si((ta, ">", sa)), t), (si((ta, "<", sa), (tb, "≥", sb)), f"{t} + π"), (si((ta, "<", sa), (tb, "<", sb)), f"{t} - π")]
        casos += [] if imposible else [(si((ta, "=", sa), (tb, ">", sb)), "π/2"), (si((ta, "=", sa), (tb, "<", sb)), "-π/2")]
    _comprueba_angulos(partes, casos)
    filas = {f"Argumento si {c}" if c else "Argumento": t for c, t in casos if c is not None}
    return filas, ["El argumento es el principal, en (−π, π]; el 0 no tiene"]


def _comprueba_angulos(partes: tuple[A.Expr, A.Expr], casos: list[tuple[str | None, str]]) -> None:
    """Con números en las letras, el ángulo medido tiene que ser el de alguno de los casos escritos."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    letras = sorted(set().union(*(mvexpr_walk.variables(p) for p in partes)))
    angulos = [mvexpr_parser.parse(t.replace("·", "*").replace("π", "pi")) for c, t in casos if c is not None]
    mirados = 0
    for i in range(24):
        env = {v: ((37 * (i + 2) * (j + 3)) % 41 - 20.5) / 7 for j, v in enumerate(letras)}
        x, y = (E.valor_real(p, env) for p in partes)
        if x is None or y is None or not (x or y):
            continue
        if not any(v is not None and abs(v - math.atan2(y, x)) < 1e-9 for v in (E.valor_real(t, env) for t in angulos)):
            raise UnsupportedError("el argumento con letras no ha pasado la comprobación")
        mirados += 1
    if not mirados:
        raise UnsupportedError("el argumento con letras no se ha podido comprobar")


def _signo(e: A.Expr) -> int | None:
    """1, −1 o 0 si se sabe con seguridad (un número, o una suma de cuadrados más algo positivo); None si depende de las letras."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
    from academic_core.errors import AcademicCoreError

    if not mvexpr_walk.variables(e):
        v = E.valor_real(e, {})
        return None if v is None else 0 if abs(v) < 1e-12 else 1 if v > 0 else -1
    try:
        p = {m: c for m, c in PM.as_poly(e).items() if c}
    except AcademicCoreError:
        return None
    if all(k % 2 == 0 for m in p for _v, k in m) and p.get((), 0):
        if all(c > 0 for c in p.values()):
            return 1
        if all(c < 0 for c in p.values()):
            return -1
    return None


def _coeficientes(e: A.Expr, var: str) -> list | None:
    """Los coeficientes complejos de un polinomio en var, de grado 0 en adelante; None si no lo es."""
    from academic_core.domain.circuits.mathlab import numeros_complejos_base as N
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
    from academic_core.errors import AcademicCoreError

    def sin_i(n: A.Expr) -> A.Expr:
        if isinstance(n, A.Const) and n.name == "i":
            return A.Sym("i")
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div, A.Pow)):
            u, v = (n.base, n.exponent) if isinstance(n, A.Pow) else (n.left, n.right)
            return type(n)(sin_i(u), sin_i(v))
        return A.Neg(sin_i(n.arg)) if isinstance(n, A.Neg) else n

    try:
        p = PM.as_poly(sin_i(e))
    except AcademicCoreError:
        return None
    sale: dict[int, list[Fraction]] = {}
    for m, c in p.items():
        grados = dict(m)
        if set(grados) - {"i", var} or not all(isinstance(k, int) or Fraction(k).denominator == 1 for k in grados.values()):
            return None
        k = int(grados.get("i", 0)) % 4
        par = sale.setdefault(int(grados.get(var, 0)), [Fraction(0), Fraction(0)])
        par[k % 2] += Fraction(c) * (1 if k < 2 else -1)
    grado = max((g for g, par in sale.items() if any(par)), default=-1)
    return [N.Complejo(*(A.Num(v) for v in sale.get(g, [Fraction(0), Fraction(0)]))) for g in range(grado + 1)]


def ecuacion(e: A.Expr, var: str, trace) -> list:
    """Las soluciones de un polinomio con coeficientes complejos: de grado 1, de grado 2 y a·zⁿ = b."""
    from academic_core.domain.circuits.mathlab import numeros_complejos_base as N
    from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real

    c = _coeficientes(e, var)
    if c is None or len(c) < 2:
        raise UnsupportedError("hace falta un polinomio con una sola letra y números racionales, con o sin i")
    n = len(c) - 1
    nulos = [N._es_cero(k.modulo()) for k in c]
    if n > 12 or n > 2 and not all(nulos[1:-1]):
        raise UnsupportedError("con números complejos en los coeficientes sé resolver las de grado 1 y 2 y las de la forma a·zⁿ = b")
    menos = N.Complejo(A.Num(Fraction(-1)), A.Num(Fraction(0)))
    if n == 1 or all(nulos[1:-1]):
        w = menos * c[0] / c[n]
        trace.regla("complejo.despejar", f"{var}{'' if n == 1 else f'^{n}'} = {w.texto()}")
        sale = [w] if n == 1 or nulos[0] else list(exactas(w, n) or N.de_moivre(w.modulo(), w.argumento(), n))
    else:
        cuatro, dos = (N.Complejo(A.Num(Fraction(k)), A.Num(Fraction(0))) for k in (4, 2))
        d = c[1] * c[1] - cuatro * c[2] * c[0]
        trace.regla("complejo.discriminante", f"b² − 4ac = {d.texto()}", why="la fórmula de siempre vale igual con números complejos")
        if N._es_cero(d.modulo()):
            sale = [menos * c[1] / (dos * c[2])]
        else:
            r = (exactas(d, 2) or N.de_moivre(d.modulo(), d.argumento(), 2))[0]
            trace.regla("complejo.raiz_discriminante", f"Una raíz cuadrada de {d.texto()} es {r.texto()}; la otra, la contraria")
            sale = [(menos * c[1] + s * r) / (dos * c[2]) for s in (N.Complejo(A.Num(Fraction(1)), A.Num(Fraction(0))), menos)]
    sale = [N.Complejo(N._fuerte(z.real), N._fuerte(z.imag)) for z in sale]
    numeros = [complex(float(valor_real(k.real, {})), float(valor_real(k.imag, {}))) for k in c]
    for z in sale:                                              # cada solución, puesta en la ecuación
        x = complex(float(valor_real(z.real, {})), float(valor_real(z.imag, {})))
        if abs(sum(k * x ** g for g, k in enumerate(numeros))) > 1e-8 * sum(abs(k) * abs(x) ** g for g, k in enumerate(numeros)):
            raise UnsupportedError("las soluciones no han pasado la comprobación")
    return sale


__all__ = ["argumento_con_letras", "ecuacion", "con_letras", "exactas", "racional"]
