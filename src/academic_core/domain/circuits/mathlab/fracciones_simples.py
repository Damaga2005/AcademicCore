# SPDX-License-Identifier: MIT
"""Descomponer una fracción de polinomios en fracciones simples, y completar cuadrados.

    (x + 1)/(x² − 4)  →  3/(4·(x − 2)) + 1/(4·(x + 2))

El denominador se factoriza sobre ℚ. Cada factor (x − a)ᵐ da m fracciones con una constante arriba, y cada factor de segundo grado sin raíces
racionales, otras tantas con «A·x + B». Los números salen de un sistema lineal; se comprueba volviendo a sumar las fracciones.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

Poli = list[Fraction]                                       # el término independiente primero
_LETRAS = "ABCDEFGHJKLMNPQRSTUVW"


def _mal(texto: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {texto}")


def _lista(p: P.Polynomial, var: str) -> Poli | None:
    out: dict[int, Fraction] = {}
    for mono, c in p.items():
        if any(n != var for n, _k in mono) or any(k != int(k) or k < 0 for _n, k in mono):
            return None
        out[int(dict(mono).get(var, 0))] = Fraction(c)
    return [out.get(i, Fraction(0)) for i in range(max(out, default=0) + 1)]


def expresion(p: Poli, var: str) -> A.Expr:
    return P.ordenado({((var, i),) if i else (): c for i, c in enumerate(p) if c})


def _por(a: Poli, b: Poli) -> Poli:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _resuelve(m: list[Poli], b: Poli) -> Poli:
    """Gauss con fracciones; el sistema es cuadrado y tiene solución única."""
    n = len(b)
    m = [[*f, v] for f, v in zip(m, b, strict=True)]
    for i in range(n):
        k = next(j for j in range(i, n) if m[j][i])
        m[i], m[k] = m[k], m[i]
        m[i] = [v / m[i][i] for v in m[i]]
        for j in range(n):
            if j != i and m[j][i]:
                m[j] = [x - m[j][i] * y for x, y in zip(m[j], m[i], strict=True)]
    return [f[-1] for f in m]


def descompone(e: A.Expr, var: str, trace: Trace) -> A.Expr:
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    razon = P.as_ratio(e, var)
    num, den = (_lista(razon.numerator, var), _lista(razon.denominator, var)) if razon is not None else (None, None)
    if num is None or den is None:
        raise UnsupportedError(f"NO_RULE: hace falta una fracción de polinomios en {var} con números racionales")
    if len(den) == 1:
        raise _mal("no hay ningún polinomio en el denominador: no se puede partir en fracciones")
    escrito = mvexpr_presentacion.text
    entera: Poli = []
    if len(num) >= len(den):
        entera, num = RZ._divmod(num, den)
        entera, num = RZ._recorta(entera), RZ._recorta(num) or [Fraction(0)]
        trace.regla("simples.division", "El grado de arriba no es menor que el de abajo: primero se divide", after=f"{escrito(expresion(entera, var))} + ({escrito(expresion(num, var))})/({escrito(expresion(den, var))})")
    lider, factores = _factores_q(den)
    num = [c / lider for c in num]
    if any(len(f) > 3 for f, _m in factores):
        raise UnsupportedError("NO_RULE: en el denominador queda un factor de grado mayor que dos que no se parte con números racionales")
    factores.sort(key=lambda fm: (len(fm[0]), [-c for c in fm[0]] if len(fm[0]) == 2 else fm[0]))
    abajo = [f"({escrito(expresion(f, var))})" + (f"^{m}" if m > 1 else "") for f, m in factores]
    trace.regla("simples.factoriza", "Se factoriza el denominador", after="*".join(abajo) if lider == 1 else f"{lider}*" + "*".join(abajo))
    piezas: list[tuple[Poli, int, int]] = []                # (factor, potencia, grado de arriba)
    plan, letra = [], iter(_LETRAS)
    for f, m in factores:
        for k in range(1, m + 1):
            for g in range(len(f) - 1):
                piezas.append((f, k, g))
            arriba = next(letra, "A") if len(f) == 2 else f"({next(letra, 'A')}*{var} + {next(letra, 'B')})"
            plan.append(f"{arriba}/({escrito(expresion(f, var))})" + (f"^{k}" if k > 1 else ""))
    trace.metodo("simples.forma", "Se escribe como suma de fracciones con letras por hallar", after=" + ".join(plan), why="una constante sobre cada factor de grado uno, repetida por cada potencia; «A·x + B» sobre los de segundo grado")
    monico = [c / den[-1] for c in den]
    columnas = []
    for f, k, g in piezas:
        resto = monico
        for _ in range(k):
            resto = RZ._divmod(resto, f)[0]
        columnas.append([Fraction(0)] * g + list(resto))
    n = len(monico) - 1
    matriz = [[c[i] if i < len(c) else Fraction(0) for c in columnas] for i in range(n)]
    valores = _resuelve(matriz, [num[i] if i < len(num) else Fraction(0) for i in range(n)])
    trace.regla("simples.sistema", f"Se quitan denominadores y se igualan los coeficientes de cada potencia de {var}: salen {', '.join(str(v) for v in valores)}")
    total: Poli = [Fraction(0)]                             # se vuelven a sumar
    for v, c in zip(valores, columnas, strict=True):
        total = [a + b for a, b in zip([*total, *[Fraction(0)] * (len(c) - len(total))], [*[v * x for x in c], *[Fraction(0)] * (len(total) - len(c))], strict=True)]
    if (RZ._recorta(total) or [Fraction(0)]) != (RZ._recorta(num) or [Fraction(0)]):
        raise ValidationError("DISCREPANT: al sumar las fracciones no sale la de partida")
    sumandos: list[tuple[bool, A.Expr]] = [(False, expresion(entera, var))] if any(entera) else []
    i = 0
    while i < len(piezas):
        f, k, _g = piezas[i]
        arriba = valores[i:i + len(f) - 1]
        i += len(arriba)
        if not any(arriba):
            continue
        m = 1                                               # 2·s + 5 y no s + 5/2
        for c in f:
            m = m * c.denominator // _mcd(m, c.denominator)
        f, arriba = [c * m for c in f], [c * m ** k for c in arriba]
        d = 1
        for c in arriba:
            d = d * c.denominator // _mcd(d, c.denominator)
        signo = next(c for c in reversed(arriba) if c) < 0
        cima = expresion([c * d * (-1 if signo else 1) for c in arriba], var)
        base: A.Expr = expresion(f, var)
        if k > 1:
            base = A.Pow(base, A.Num(Fraction(k)))
        sumandos.append((signo, A.Div(cima, base if d == 1 else A.Mul(A.Num(Fraction(d)), base))))
    if not sumandos:
        return A.Num(Fraction(0))
    signo, fuera = sumandos[0]
    out: A.Expr = A.Neg(fuera) if signo else fuera
    for signo, s in sumandos[1:]:
        out = A.Sub(out, s) if signo else A.Add(out, s)
    return out


def _mcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a


def completa_cuadrado(e: A.Expr, var: str, trace: Trace) -> A.Expr:
    """a·x² + b·x + c  →  a·(x + b/2a)² + (c − b²/4a)."""
    c = RZ._polinomio_de(e, var)
    if c is None or len(c) != 3:
        raise _mal(f"hace falta un polinomio de segundo grado en {var}, por ejemplo x^2 + 6*x + 5")
    a, h, k = c[2], c[1] / (2 * c[2]), c[0] - c[1] ** 2 / (4 * c[2])
    if a != 1:
        trace.regla("cuadrado.factor", f"Se saca {a} de los dos primeros términos", after=f"{a}*({var}^2 + ({c[1] / a})*{var}) + ({c[0]})")
    trace.regla("cuadrado.mitad", f"La mitad del coeficiente de {var} es {h}; se suma y se resta su cuadrado, {h * h}", why=f"({var} + h)² = {var}² + 2h{var} + h²")
    x = A.Sym(var)
    dentro = x if not h else A.Add(x, A.Num(h)) if h > 0 else A.Sub(x, A.Num(-h))
    out: A.Expr = A.Pow(dentro, A.Num(Fraction(2)))
    if a != 1:
        out = A.Neg(out) if a == -1 else A.Neg(A.Mul(A.Num(-a), out)) if a < 0 else A.Mul(A.Num(a), out)
    if k:
        out = A.Add(out, A.Num(k)) if k > 0 else A.Sub(out, A.Num(-k))
    trace.regla("cuadrado.vertice", f"El {'mínimo' if a > 0 else 'máximo'} está en {var} = {-h} y vale {k}")
    return out


def variable(e: A.Expr, pedida: object) -> str:
    libres = sorted(mvexpr_walk.variables(e))
    if pedida and str(pedida) in libres:
        return str(pedida)
    if len(libres) != 1:
        raise _mal("no hay ninguna letra" if not libres else f"hay varias letras ({', '.join(libres)}): di cuál es la variable")
    return libres[0]


__all__ = ["completa_cuadrado", "descompone", "variable"]
