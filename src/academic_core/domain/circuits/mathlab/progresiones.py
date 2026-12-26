# SPDX-License-Identifier: MIT
"""Progresiones aritméticas y geométricas a partir de los datos que se den, y el término general de una lista de números."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

_n = A.Sym("n")


def _malo(t: str) -> ValidationError:
    return ValidationError("BAD_INPUT: " + t)


def _q(v: object, que: str) -> Fraction:
    try:
        return Fraction(str(v).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise _malo(f"{que} tiene que ser un número") from None


def _indice(v: object, que: str) -> int:
    k = _q(v, que)
    if k.denominator != 1 or not 1 <= k <= 100000:
        raise _malo(f"{que} tiene que ser un entero desde 1")
    return int(k)


def _raices(q: Fraction, k: int) -> list[Fraction]:
    """Las fracciones r con rᵏ = q."""
    def entera(m: int) -> int | None:
        r = round(m ** (1 / k)) if m < 2**1000 else 0
        return next((c for c in (r - 1, r, r + 1) if c >= 0 and c**k == m), None)
    signo = -1 if q < 0 else 1
    if signo < 0 and k % 2 == 0:
        return []
    a, b = entera(abs(q.numerator)), entera(q.denominator)
    if a is None or b is None:
        return []
    r = Fraction(signo * a, b)
    return [r, -r] if k % 2 == 0 and r else [r]


@dataclass(frozen=True)
class Progresion:
    tipo: str
    a1: Fraction
    paso: Fraction

    def termino(self, n: int) -> Fraction:
        return self.a1 + (n - 1) * self.paso if self.tipo == "aritmetica" else self.a1 * self.paso ** (n - 1)

    def suma(self, n: int) -> Fraction:
        if self.tipo == "aritmetica":
            return n * (self.a1 + self.termino(n)) / 2
        return n * self.a1 if self.paso == 1 else self.a1 * (self.paso**n - 1) / (self.paso - 1)

    def general(self) -> A.Expr:
        if self.tipo == "aritmetica":
            return P.ordenado(P.as_poly(A.Add(A.Num(self.a1), A.Mul(A.Sub(_n, A.Num(Fraction(1))), A.Num(self.paso)))))
        if self.paso == 1:
            return A.Num(self.a1)
        k = next((k for k in range(-6, 7) if self.paso not in (0, -1) and self.paso**k == self.a1), None)
        if k is not None:                                   # 2·2ⁿ⁻¹ es 2ⁿ
            return A.Pow(A.Num(self.paso), P.ordenado(P.as_poly(A.Add(_n, A.Num(Fraction(k - 1))))))
        potencia = A.Pow(A.Num(self.paso), A.Sub(_n, A.Num(Fraction(1))))
        return potencia if self.a1 == 1 else A.Mul(A.Num(self.a1), potencia)


def halla(tipo: str, e: dict, trace: Trace) -> list[Progresion]:
    """Con a1 y el paso, o con dos términos cualesquiera: {"lugar": 3, "termino": 8, "lugar2": 7, "termino2": 128}."""
    paso = "d" if tipo == "aritmetica" else "razon"
    datos: list[tuple[int, Fraction]] = []
    if e.get("a1") not in (None, ""):
        datos.append((1, _q(e["a1"], "a₁")))
    for i, v in (("lugar", "termino"), ("lugar2", "termino2")):
        if e.get(v) not in (None, ""):
            datos.append((_indice(e.get(i), "el lugar del término"), _q(e[v], "el término")))
    if e.get(paso) not in (None, "") and datos:
        p = _q(e[paso], "la diferencia" if paso == "d" else "la razón")
        if paso == "razon" and not p:
            raise _malo("la razón no puede ser 0")
        i, v = datos[0]
        a1 = v - (i - 1) * p if paso == "d" else v / p ** (i - 1)
        out = [Progresion(tipo, a1, p)]
    elif len(datos) >= 2:
        (i, u), (j, v) = datos[:2]
        if i == j:
            raise _malo("los dos términos tienen que ser distintos")
        if paso == "d":
            p = (v - u) / (j - i)
            trace.regla("progresion.diferencia", f"d = ({v} − {u})/({j} − {i}) = {p}".replace("− -", "+ "), why="de un término a otro se suma d tantas veces como lugares hay entre ellos")
            out = [Progresion(tipo, u - (i - 1) * p, p)]
        else:
            if not u or not v:
                raise _malo("en una progresión geométrica ningún término es 0")
            if i > j:
                (i, u), (j, v) = (j, v), (i, u)
            razones = _raices(v / u, j - i)
            if not razones:
                raise UnsupportedError(f"UNSUPPORTED: la razón es la raíz {j - i} de {v / u}, que no es una fracción" if v / u > 0 or (j - i) % 2 else "UNSUPPORTED: no hay ninguna razón real que lleve de un término al otro")
            trace.regla("progresion.razon", f"r^{j - i} = {v}/({u}) = {v / u}, así que r = " + " o r = ".join(map(str, razones)), why="de un término a otro se multiplica por r tantas veces como lugares hay entre ellos")
            out = [Progresion(tipo, u / r ** (i - 1), r) for r in razones]
    else:
        raise _malo(f"faltan datos: hacen falta a₁ y {'la diferencia' if paso == 'd' else 'la razón'}, o dos términos con su lugar")
    if any(p.termino(i) != v for p in out for i, v in datos):
        out = [p for p in out if all(p.termino(i) == v for i, v in datos)]
        if not out:
            raise _malo("los datos no cuadran entre sí")
    return out


def cuenta(tipo: str, e: dict, trace: Trace) -> dict[str, object]:
    nombre = "la diferencia" if tipo == "aritmetica" else "la razón"
    trace.metodo("progresion.formulas", f"Se hallan el primer término y {nombre}", why="aₙ = a₁ + (n − 1)·d y Sₙ = n·(a₁ + aₙ)/2" if tipo == "aritmetica" else "aₙ = a₁·rⁿ⁻¹ y Sₙ = a₁·(rⁿ − 1)/(r − 1)")
    ps = halla(tipo, e, trace)
    out: dict[str, object] = {}
    n = _indice(e["n"], "n") if e.get("n") not in (None, "") else None
    for p in ps:
        con = f" (r = {p.paso})" if len(ps) > 1 else ""
        out["Término general" + con] = "aₙ = " + mvexpr_presentacion.pretty(p.general())
        out["a₁" + con] = str(p.a1)
        if not con:
            out["Diferencia" if tipo == "aritmetica" else "Razón"] = str(p.paso)
        if n is not None:
            if n > 5000 and tipo == "geometrica":
                raise _malo("ese término tiene demasiadas cifras")
            s = p.suma(n)
            if n <= 2000 and s != sum((p.termino(i) for i in range(1, n + 1)), Fraction(0)):
                raise ValidationError("DISCREPANT: la fórmula de la suma no da lo mismo que sumar")
            out[f"Término {n}" + con], out[f"Suma de los {n} primeros" + con] = _corto(p.termino(n)), _corto(s)
        if e.get("vale") not in (None, ""):
            v = _q(e["vale"], "el valor que se busca")
            k = _lugar(p, v)
            out[f"El lugar de {_corto(v)}" + con] = str(k) if k else "ninguno: no es un término de esta progresión"
            como = f"{p.a1} + (n − 1)·({p.paso}) = {v}" if tipo == "aritmetica" else f"{p.a1}·({p.paso})ⁿ⁻¹ = {v}"
            trace.regla("progresion.lugar", como + (f", y sale n = {k}" if k else ", y no sale un n entero positivo"), why="se iguala el término general al valor y se despeja n")
        if tipo == "geometrica" and abs(p.paso) < 1:
            out["Suma de todos" + con] = str(p.a1 / (1 - p.paso))
            trace.regla("progresion.infinita", f"Suma de todos: a₁/(1 − r) = {p.a1 / (1 - p.paso)}", why="|r| < 1: los términos se hacen tan pequeños que la suma no pasa de ahí")
    return out


def _lugar(p: Progresion, v: Fraction) -> int | None:
    """El primer n con aₙ = v; None si no hay ninguno."""
    if p.a1 == v:
        return 1
    if p.tipo == "aritmetica":
        n = 1 + (v - p.a1) / p.paso if p.paso else Fraction(0)
        return int(n) if n.denominator == 1 and n > 1 else None
    if not p.a1 or p.paso == 1:
        return None
    if p.paso == -1:
        return 2 if v == -p.a1 else None
    x, crece = p.a1, abs(p.paso) > 1
    for n in range(2, 10001):
        x *= p.paso
        if x == v:
            return n
        if abs(x) > abs(v) if crece else abs(x) < abs(v):   # ya se ha pasado
            return None
    return None


def _corto(v: Fraction) -> str:
    t = str(v)
    return t if len(t) <= 40 else f"≈ {float(v):.10g}" if abs(v) < 10**300 else f"un número de {len(str(abs(int(v))))} cifras"


def termino_general(valores: list[object], trace: Trace) -> dict[str, object]:
    """La ley más sencilla que cumplen todos: un polinomio de grado bajo, una geométrica, o una y una constante. Sin un término de sobra que la confirme, no se afirma."""
    v = [_q(x, "cada término") for x in valores]
    if len(v) < 3:
        raise _malo("hacen falta al menos tres términos")
    try:
        return _ley(v, trace)
    except UnsupportedError:
        if (hecho := _por_partes(valores, v, trace) or _de_las_dos_anteriores(v, trace)) is None:
            raise
        return hecho


def _de_las_dos_anteriores(v: list[Fraction], trace: Trace) -> dict[str, object] | None:
    """aₙ = p·aₙ₋₁ + q·aₙ₋₂, como la de Fibonacci: p y q salen de cuatro términos, y tiene que haber al menos dos más que lo confirmen."""
    if len(v) < 6:
        return None
    det = v[1] * v[1] - v[0] * v[2]
    if not det:
        return None
    p, q = (v[2] * v[1] - v[0] * v[3]) / det, (v[1] * v[3] - v[2] * v[2]) / det
    if not q or any(v[i] != p * v[i - 1] + q * v[i - 2] for i in range(2, len(v))):
        return None

    def con(c: Fraction, a: str) -> str:
        return a if c == 1 else f"-{a}" if c == -1 else f"{c}·{a}"
    ley = con(q, "aₙ₋₂") if not p else con(p, "aₙ₋₁") + (" + " if q > 0 else " - ") + con(abs(q), "aₙ₋₂")
    trace.regla("sucesion.recurrencia", f"Cada término sale de los dos anteriores: {ley}", why="p y q se sacan de los cuatro primeros términos y se comprueban con todos los demás")
    from academic_core.domain.circuits.mathlab import recurrencia_general

    out: dict[str, object] = {"Ley": f"cada término es {ley}, desde a₁ = {v[0]} y a₂ = {v[1]}"}
    try:
        f, lista = recurrencia_general.formula([p, q], 0, v[:2], 1, trace)
        if list(map(Fraction, lista[:len(v)])) == v:
            out["Término general"] = "aₙ = " + mvexpr_presentacion.pretty(f)
    except (UnsupportedError, ValidationError):
        pass
    return out | {"El siguiente": str(p * v[-1] + q * v[-2])}


def _por_partes(valores: list[object], v: list[Fraction], trace: Trace) -> dict[str, object] | None:
    """El signo que cambia, el numerador y el denominador, cada uno con su ley: −1/2, 2/3, −3/4… = (−1)ⁿ·n/(n + 1)."""
    if len(v) < 4 or not all(v):
        return None
    signos = [1 if x > 0 else -1 for x in v]
    alterna = all(a == -b for a, b in zip(signos, signos[1:], strict=False))
    if not alterna and len(set(signos)) > 1:
        return None
    w = [abs(x) for x in v]
    escritas = [str(x).strip().lstrip("-−").split("/") for x in valores]
    comunes = [([Fraction(t[0]) for t in escritas], [Fraction(t[1]) if len(t) == 2 else Fraction(1) for t in escritas])] if all(len(t) <= 2 for t in escritas) and all(x.strip().isdigit() for t in escritas for x in t) else []
    comunes.append(([Fraction(x.numerator) for x in w], [Fraction(x.denominator) for x in w]))
    for num, den in comunes:
        try:
            a, b = _ley(num, Trace()), _ley(den, Trace())
        except UnsupportedError:
            continue
        ea, eb = a["_"], b["_"]
        e: A.Expr = ea if eb == A.Num(Fraction(1)) else A.Div(ea, eb)
        siguiente = Fraction(str(a["El siguiente"])) / Fraction(str(b["El siguiente"]))
        if not alterna and signos[0] < 0:
            e, siguiente = A.Neg(e), -siguiente
        if alterna:
            e = A.Mul(A.Pow(A.Neg(A.Num(Fraction(1))), _n if signos[0] < 0 else A.Add(_n, A.Num(Fraction(1)))), e)
            siguiente *= -signos[-1]
        for i, x in enumerate(v, 1):                            # la ley entera, contra cada término
            if mvexpr_valor_exacto.exact_value(mvexpr_walk.substitute(e, "n", A.Num(Fraction(i)))) != x:
                break
        else:
            trace.regla("sucesion.partes", "El numerador y el denominador se miran por separado" + (", y el signo aparte" if alterna else ""), why=f"numeradores: {', '.join(map(str, num))}; denominadores: {', '.join(map(str, den))}")
            return {"Término general": "aₙ = " + mvexpr_presentacion.pretty(e), "Tipo": "de signo alterno" if alterna else "un cociente", "El siguiente": str(siguiente)}
    return None


def _ley(v: list[Fraction], trace: Trace) -> dict[str, object]:
    trace.metodo("sucesion.diferencias", "Se miran las diferencias y los cocientes entre términos seguidos", why="si las diferencias son iguales, es aritmética; si lo son los cocientes, geométrica; si lo son las diferencias de las diferencias, es un polinomio de segundo grado")
    niveles = [v]
    while len(niveles[-1]) > 1 and any(x != niveles[-1][0] for x in niveles[-1]):
        niveles.append([b - a for a, b in zip(niveles[-1], niveles[-1][1:], strict=False)])
        trace.regla("sucesion.nivel", "Diferencias: " + ", ".join(map(str, niveles[-1])))
    grado = len(niveles) - 1
    geometrica = all(v) and len({b / a for a, b in zip(v, v[1:], strict=False)}) == 1
    if len(niveles[-1]) >= 2 and grado <= 4 and not (geometrica and grado > 1):      # al menos dos iguales: hay algo que comprobar
        total: A.Expr = A.Num(Fraction(0))
        binomio: A.Expr = A.Num(Fraction(1))
        for k, fila in enumerate(niveles):
            total = A.Add(total, A.Mul(A.Num(fila[0]), binomio))
            binomio = A.Div(A.Mul(binomio, A.Sub(_n, A.Num(Fraction(k + 1)))), A.Num(Fraction(k + 1)))
        e = P.ordenado(P.as_poly(total))
        que = ("constante", "progresión aritmética", "segundo grado", "tercer grado", "cuarto grado")[grado]
        extra = {"Diferencia": str(niveles[1][0])} if grado == 1 else {}
        siguiente = sum((fila[0] * _comb(len(v), k) for k, fila in enumerate(niveles)), Fraction(0))
    elif geometrica:
        r = v[1] / v[0]
        p = Progresion("geometrica", v[0], r)
        e, que, extra, siguiente = p.general(), "progresión geométrica", {"Razón": str(r)}, p.termino(len(v) + 1)
    elif len(v) >= 4 and (hecho := _geometrica_mas(v)):
        e, siguiente = hecho
        que, extra = "una geométrica más una constante", {}
    else:
        raise UnsupportedError("UNSUPPORTED: no es aritmética, geométrica ni un polinomio de grado bajo que quede confirmado con esos términos: prueba a dar más")
    return _Ley({"Término general": "aₙ = " + mvexpr_presentacion.pretty(e), "Tipo": que, **extra, "El siguiente": str(siguiente)}, e)


class _Ley(dict):
    """Lo que se contesta, y en «_» la fórmula como cuenta."""

    def __init__(self, d: dict[str, object], e: A.Expr) -> None:
        super().__init__(d)
        self.e = e

    def __missing__(self, k: str) -> object:
        if k == "_":
            return self.e
        raise KeyError(k)


def _comb(n: int, k: int) -> int:
    from math import comb

    return comb(n, k)


def _geometrica_mas(v: list[Fraction]) -> tuple[A.Expr, Fraction] | None:
    d = [b - a for a, b in zip(v, v[1:], strict=False)]
    if not all(d) or len({b / a for a, b in zip(d, d[1:], strict=False)}) != 1:
        return None
    r = d[1] / d[0]
    c = d[0] / (r - 1)                                      # aₙ = c·rⁿ⁻¹ + k
    k = v[0] - c
    e = Progresion("geometrica", c, r).general()
    total = e if not k else A.Add(e, A.Num(k)) if k > 0 else A.Sub(e, A.Num(-k))
    return total, c * r ** len(v) + k


__all__ = ["Progresion", "cuenta", "halla", "termino_general"]
