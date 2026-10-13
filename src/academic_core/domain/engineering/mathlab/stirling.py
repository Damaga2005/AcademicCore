# SPDX-License-Identifier: MIT
"""Límites en n → ∞ con ln(k!) sumado a otras cosas: su serie asintótica con resto.

De Moivre (k! ~ √(2πk)·(k/e)^k) solo conserva el límite en productos y cocientes.
En una suma como n·(ln n! − (n ln n − n + ½ln(2πn))) el valor lo decide justo lo
que De Moivre tira, así que aquí se usa la serie completa con su cota:

    ln k! = k ln k − k + ½ln(2πk) + Σ_{j=1..m} B₂ⱼ/(2j(2j−1)·k^(2j−1)) + Rₘ(k),
    |Rₘ(k)| ≤ |B₂ₘ₊₂|/((2m+2)(2m+1)·k^(2m+1))   (k > 0)

Si la expresión es afín en cada ln(kᵢ!) —E = Σ Aᵢ·ln(kᵢ!) + B— el error de truncar
es Σ Aᵢ·Rₘ(kᵢ), y basta que Aᵢ/kᵢ^(2m+1) → 0 para que no cambie el límite. Se sube
m hasta que eso se cumple, y la cota queda dicha en la traza. Lo que no es afín en
ln(k!) (un k! sumado sin logaritmo, ln(k! + 1)) se sigue negando.

La suma truncada se reduce en un álgebra pequeña y exacta: términos c·n^p·(ln n)^q
con c combinación racional de átomos constantes (π, e, ln 2, ln π…), donde los
logaritmos se cancelan por construcción —que es justo lo que el motor general de
límites no hace («los términos principales se cancelan y hay logaritmos en juego»).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction

from academic_core.domain.engineering.mathlab import mvexpr as mx

# B₂ⱼ/(2j(2j−1)), j = 1..7
COEFICIENTES = (Fraction(1, 12), Fraction(-1, 360), Fraction(1, 1260), Fraction(-1, 1680),
                Fraction(1, 1188), Fraction(-691, 360360), Fraction(1, 156))
M_MAX = len(COEFICIENTES) - 1


class NoAplica(Exception):
    """La expresión no tiene la forma que este camino sabe tratar."""


# ---------------------------------------------------------------------------
# álgebra de términos c·n^p·(ln n)^q
# ---------------------------------------------------------------------------

Clave = tuple[Fraction, int, tuple[str, ...]]   # (p, q, átomos constantes ordenados)


def _uno(coef: Fraction = Fraction(1), p: Fraction = Fraction(0), q: int = 0,
         atomos: tuple[str, ...] = ()) -> dict[Clave, Fraction]:
    return {(Fraction(p), q, tuple(sorted(atomos))): Fraction(coef)} if coef else {}


def _suma(a: dict, b: dict, signo: int = 1) -> dict:
    r = dict(a)
    for k, v in b.items():
        r[k] = r.get(k, Fraction(0)) + signo * v
        if not r[k]:
            del r[k]
    return r


def _producto(a: dict, b: dict) -> dict:
    r: dict = {}
    for (p1, q1, c1), v1 in a.items():
        for (p2, q2, c2), v2 in b.items():
            k = (p1 + p2, q1 + q2, tuple(sorted(c1 + c2)))
            r[k] = r.get(k, Fraction(0)) + v1 * v2
            if not r[k]:
                del r[k]
    return r


def _escala(a: dict, c: Fraction) -> dict:
    return {k: v * c for k, v in a.items() if v * c}


def _monomio(a: dict) -> tuple[Fraction, Fraction, int, tuple[str, ...]]:
    if len(a) != 1:
        raise NoAplica("se esperaba un único término c·n^p")
    (p, q, c), v = next(iter(a.items()))
    return v, p, q, c


def _potencia_monomio(a: dict, r: Fraction) -> dict:
    v, p, q, c = _monomio(a)
    if r.denominator == 1:
        if r >= 0:
            return _uno(v ** int(r), p * r, q * int(r), c * int(r))
        if q == 0 and not c:
            return _uno(v ** int(r), p * r)
        raise NoAplica("potencia negativa de algo con logaritmos o constantes")
    if q or c or v != 1:
        raise NoAplica("raíz de algo que no es una potencia pura de la variable")
    return _uno(Fraction(1), p * r)


def _primos(n: int) -> dict[int, int]:
    f: dict[int, int] = {}
    d = 2
    while d * d <= n:
        while n % d == 0:
            f[d] = f.get(d, 0) + 1
            n //= d
        d += 1
    if n > 1:
        f[n] = f.get(n, 0) + 1
    return f


def _ln(a: dict) -> dict:
    """ln(c·π^a·e^b·n^p) = ln c + a·ln π + b + p·ln n, con c > 0 racional."""
    v, p, q, c = _monomio(a)
    if q or v <= 0 or any(t not in ("π", "e") for t in c):
        raise NoAplica("logaritmo de algo que no es c·n^p")
    r = _uno(p, Fraction(0), 1) if p else {}
    for t in c:
        r = _suma(r, _uno(Fraction(1)) if t == "e" else _uno(Fraction(1), atomos=("ln π",)))
    for numero, signo in ((v.numerator, 1), (v.denominator, -1)):
        if numero > 10 ** 12:
            raise NoAplica("número demasiado grande para factorizar")
        for pr, k in _primos(numero).items():
            r = _suma(r, _uno(Fraction(signo * k), atomos=(f"ln {pr}",)))
    return r


def a_terminos(e: mx.Expr, var: str) -> dict:
    """mx → suma de c·n^p·(ln n)^q, o NoAplica."""
    if isinstance(e, mx.Num):
        return _uno(e.value)
    if isinstance(e, mx.Sym):
        if e.name == var:
            return _uno(Fraction(1), Fraction(1))
        raise NoAplica(f"símbolo libre {e.name}")
    if isinstance(e, mx.Const) and e.name in ("pi", "e"):
        return _uno(atomos=("π" if e.name == "pi" else "e",))
    if isinstance(e, mx.Add):
        return _suma(a_terminos(e.left, var), a_terminos(e.right, var))
    if isinstance(e, mx.Sub):
        return _suma(a_terminos(e.left, var), a_terminos(e.right, var), -1)
    if isinstance(e, mx.Neg):
        return _escala(a_terminos(e.arg, var), Fraction(-1))
    if isinstance(e, mx.Mul):
        return _producto(a_terminos(e.left, var), a_terminos(e.right, var))
    if isinstance(e, mx.Div):
        den = a_terminos(e.right, var)
        return _producto(a_terminos(e.left, var), _potencia_monomio(den, Fraction(-1)))
    if isinstance(e, mx.Pow):
        r = mx.exact_value(e.exponent) if not mx.variables(e.exponent) else None
        if r is None:
            raise NoAplica("exponente que no es un número racional")
        base = a_terminos(e.base, var)
        if r.denominator == 1 and r >= 0:
            out = _uno(Fraction(1))
            for _ in range(int(r)):
                out = _producto(out, base)
            return out
        return _potencia_monomio(base, Fraction(r))
    if isinstance(e, mx.Root):
        return _potencia_monomio(a_terminos(e.radicand, var), Fraction(1, e.degree))
    if isinstance(e, mx.Call) and len(e.args) == 1:
        if e.name == "ln":
            return _ln(a_terminos(e.args[0], var))
        if e.name == "sqrt":
            return _potencia_monomio(a_terminos(e.args[0], var), Fraction(1, 2))
    raise NoAplica(f"no sé reducir {mx.text(e)}")


_VALOR_ATOMO = {"π": math.pi, "e": math.e, "ln π": math.log(math.pi)}


def _atomo_valor(t: str) -> float:
    if t in _VALOR_ATOMO:
        return _VALOR_ATOMO[t]
    return math.log(int(t.split()[1]))


def _atomo_expr(t: str) -> mx.Expr:
    if t == "π":
        return mx.Const("pi")
    if t == "e":
        return mx.Const("e")
    if t == "ln π":
        return mx.Call("ln", (mx.Const("pi"),))
    return mx.Call("ln", (mx.Num(Fraction(int(t.split()[1]))),))


@dataclass(frozen=True)
class Valor:
    texto: str              # «+∞», «−∞» o el valor exacto
    expr: mx.Expr | None


def limite_terminos(t: dict) -> Valor:
    grupos: dict[tuple[Fraction, int], dict] = {}
    for (p, q, c), v in t.items():
        grupos.setdefault((p, q), {})[c] = v
    for (p, q) in sorted(grupos, reverse=True):
        g = grupos[(p, q)]
        if (p, q) > (0, 0):
            val = sum(float(v) * math.prod(_atomo_valor(a) for a in c) for c, v in g.items())
            if abs(val) < 1e-12:
                raise NoAplica("no sé decidir el signo de un coeficiente que casi se anula")
            return Valor("+∞" if val > 0 else "−∞", None)
        if (p, q) == (0, 0):
            expr: mx.Expr | None = None
            for c, v in sorted(g.items()):
                termino: mx.Expr = mx.Num(v)
                for a in c:
                    termino = mx.Mul(termino, _atomo_expr(a))
                expr = termino if expr is None else mx.Add(expr, termino)
            from academic_core.domain.engineering.mathlab import multiple as MI

            expr = MI._limpio(expr)
            return Valor(mx.text(expr), expr)
        break
    return Valor("0", mx.Num(Fraction(0)))


# ---------------------------------------------------------------------------
# la expresión: ln(F_i) → L_i y descomposición afín
# ---------------------------------------------------------------------------

def _ln_de(x: mx.Expr, nf: int) -> mx.Expr:
    if isinstance(x, mx.Sym) and x.name.startswith("F_"):
        return mx.Sym("L_" + x.name[2:])
    if isinstance(x, mx.Mul):
        return mx.Add(_ln_de(x.left, nf), _ln_de(x.right, nf))
    if isinstance(x, mx.Div):
        return mx.Sub(_ln_de(x.left, nf), _ln_de(x.right, nf))
    if isinstance(x, mx.Pow) and not any(v.startswith("F_") for v in mx.variables(x.exponent)):
        return mx.Mul(x.exponent, _ln_de(x.base, nf))
    return mx.Call("ln", (_reescribe(x, nf),))


def _reescribe(e: mx.Expr, nf: int) -> mx.Expr:
    if isinstance(e, mx.Call):
        if e.name == "ln" and len(e.args) == 1 and \
                any(v.startswith("F_") for v in mx.variables(e.args[0])):
            return _ln_de(e.args[0], nf)
        return mx.Call(e.name, tuple(_reescribe(a, nf) for a in e.args))
    for tipo in (mx.Add, mx.Sub, mx.Mul, mx.Div):
        if isinstance(e, tipo):
            return tipo(_reescribe(e.left, nf), _reescribe(e.right, nf))
    if isinstance(e, mx.Pow):
        return mx.Pow(_reescribe(e.base, nf), _reescribe(e.exponent, nf))
    if isinstance(e, mx.Neg):
        return mx.Neg(_reescribe(e.arg, nf))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _reescribe(e.radicand, nf))
    return e


def _afin(e: mx.Expr, L: str) -> tuple[mx.Expr, mx.Expr]:
    """e = A·L + B con A y B libres de L, leído de la estructura."""
    cero, uno = mx.Num(Fraction(0)), mx.Num(Fraction(1))
    if L not in mx.variables(e):
        return cero, e
    if isinstance(e, mx.Sym):
        return uno, cero
    if isinstance(e, (mx.Add, mx.Sub)):
        a1, b1 = _afin(e.left, L)
        a2, b2 = _afin(e.right, L)
        return type(e)(a1, a2), type(e)(b1, b2)
    if isinstance(e, mx.Neg):
        a, b = _afin(e.arg, L)
        return mx.Neg(a), mx.Neg(b)
    if isinstance(e, mx.Mul):
        if L not in mx.variables(e.left):
            a, b = _afin(e.right, L)
            return mx.Mul(e.left, a), mx.Mul(e.left, b)
        if L not in mx.variables(e.right):
            a, b = _afin(e.left, L)
            return mx.Mul(a, e.right), mx.Mul(b, e.right)
    if isinstance(e, mx.Div) and L not in mx.variables(e.right):
        a, b = _afin(e.left, L)
        return mx.Div(a, e.right), mx.Div(b, e.right)
    raise NoAplica("ln(k!) entra de forma no lineal")


def _serie(a: dict, m: int) -> dict:
    """k ln k − k + ½ln(2πk) + Σ_{j≤m} cⱼ/k^(2j−1), con k = a (un monomio)."""
    lnk = _ln(a)
    s = _suma(_producto(a, lnk), a, -1)
    s = _suma(s, _escala(_suma(_ln(_uno(Fraction(2), atomos=("π",))), lnk), Fraction(1, 2)))
    for j in range(1, m + 1):
        s = _suma(s, _escala(_potencia_monomio(a, Fraction(1 - 2 * j)), COEFICIENTES[j - 1]))
    return s


@dataclass(frozen=True)
class Resultado:
    valor: Valor
    m: int
    pasos: tuple[tuple[str, str], ...]     # (etiqueta, porqué)


def limite(texto: str) -> Resultado:
    """lím_{n→∞} de un término con factoriales dentro de logaritmos (NoAplica si no)."""
    from academic_core.domain.engineering.mathlab import series_numericas as SN

    T = SN.leer(texto, "n")
    nf = len(T.factoriales)
    if not nf:
        raise NoAplica("no hay factoriales")
    e = _reescribe(T.expr, nf)
    if any(v.startswith("F_") for v in mx.variables(e)):
        raise NoAplica("un factorial fuera de un logaritmo")
    args = [a_terminos(a, "n") for a in T.factoriales]
    for a in args:
        v, p, q, c = _monomio(a)
        if v <= 0 or p <= 0 or q or c:
            raise NoAplica("el argumento del factorial no es c·n^p con c, p > 0")
    coef: list[mx.Expr] = []
    resto = e
    for i in range(nf):
        A, resto = _afin(resto, f"L_{i}")
        if any(v.startswith("L_") for v in mx.variables(A)):
            raise NoAplica("productos de dos ln(k!)")
        coef.append(A)
    A_t = [a_terminos(A, "n") for A in coef]
    B_t = a_terminos(resto, "n")
    for m in range(M_MAX + 1):
        cota = COEFICIENTES[m]
        ok = all(limite_terminos(_producto(A, _potencia_monomio(a, Fraction(-(2 * m + 1)))))
                 .texto == "0" for A, a in zip(A_t, args) if A)
        if not ok:
            continue
        total = B_t
        for A, a in zip(A_t, args):
            total = _suma(total, _producto(A, _serie(a, m)))
        val = limite_terminos(total)
        serie = "k ln k − k + ½ln(2πk)" + "".join(
            f" {'+' if c > 0 else '−'} {abs(c.numerator)}/({c.denominator}k{mx.superindice(2 * j + 1) if j else ''})"
            for j, c in enumerate(COEFICIENTES[:m]))
        pasos = (
            (f"serie asintótica con {m} término(s) de corrección: ln k! = {serie} + Rₘ(k), "
             f"|Rₘ(k)| ≤ {abs(cota.numerator)}/({cota.denominator}k{mx.superindice(2 * m + 1)})",
             "en una suma De Moivre no conserva el límite; la serie con su cota sí"),
            ("el error que se tira multiplica a " +
             ", ".join(mx.text(A) for A in coef if A != mx.Num(Fraction(0))) +
             f", y por k^{2 * m + 1} → 0",
             "la expresión es afín en ln(k!): E = Σ Aᵢ·ln(kᵢ!) + B, el error es Σ Aᵢ·Rₘ(kᵢ)"),
            (f"con los logaritmos agrupados y cancelados exactos, el límite es {val.texto}",
             "dominante en orden n^p·(ln n)^q"),
        )
        return Resultado(val, m, pasos)
    raise NoAplica(f"ni con {M_MAX} términos de la serie queda acotado el resto")


# ---------------------------------------------------------------------------
# segundo camino: el término original en decimal de 60 cifras, con k! exacto
# ---------------------------------------------------------------------------

_PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628")


def _dec(e: mx.Expr, env: dict[str, Decimal]) -> Decimal:
    if isinstance(e, mx.Num):
        return Decimal(e.value.numerator) / Decimal(e.value.denominator)
    if isinstance(e, mx.Sym):
        return env[e.name]
    if isinstance(e, mx.Const):
        if e.name == "pi":
            return +_PI
        if e.name == "e":
            return Decimal(1).exp()
    if isinstance(e, mx.Add):
        return _dec(e.left, env) + _dec(e.right, env)
    if isinstance(e, mx.Sub):
        return _dec(e.left, env) - _dec(e.right, env)
    if isinstance(e, mx.Mul):
        return _dec(e.left, env) * _dec(e.right, env)
    if isinstance(e, mx.Div):
        return _dec(e.left, env) / _dec(e.right, env)
    if isinstance(e, mx.Neg):
        return -_dec(e.arg, env)
    if isinstance(e, mx.Pow):
        b = _dec(e.base, env)
        r = mx.exact_value(e.exponent) if not mx.variables(e.exponent) else None
        if r is not None and r.denominator == 1:
            return b ** int(r)
        return (_dec(e.exponent, env) * b.ln()).exp()
    if isinstance(e, mx.Root):
        return (_dec(e.radicand, env).ln() / e.degree).exp()
    if isinstance(e, mx.Call) and len(e.args) == 1:
        x = _dec(e.args[0], env)
        if e.name == "ln":
            return x.ln()
        if e.name == "exp":
            return x.exp()
        if e.name == "sqrt":
            return x.sqrt()
    raise NoAplica(f"no sé evaluar {mx.text(e)} en decimal")


def comprueba(texto: str, valor: Valor) -> tuple[bool, str]:
    """El término original en n = 10², 10³, 10⁴ con k! entero exacto y 60 cifras."""
    from academic_core.domain.engineering.mathlab import series_numericas as SN

    T = SN.leer(texto, "n")
    vals: list[Decimal] = []
    with localcontext(Context(prec=60, Emax=10 ** 8, Emin=-10 ** 8)):
        for n in (100, 1000, 10000):
            env = {"n": Decimal(n)}
            for i, a in enumerate(T.factoriales):
                k = mx.exact_value(mx.substitute(a, "n", mx.Num(Fraction(n))))
                if k is None or k.denominator != 1 or k < 0:
                    return False, "el argumento del factorial no es un entero"
                env[f"F_{i}"] = Decimal(math.factorial(int(k)))
            try:
                vals.append(_dec(T.expr, env))
            except (NoAplica, ArithmeticError) as exc:
                return False, f"no se pudo evaluar: {exc}"
    detalle = "término en n = 10², 10³, 10⁴ (k! exacto, 60 cifras): " + \
        ", ".join(f"{float(v):.12g}" for v in vals)
    v1, v2, v3 = (float(v) for v in vals)
    if valor.texto == "+∞":
        return v1 < v2 < v3 and (v3 - v2) >= 0.5 * (v2 - v1), detalle
    if valor.texto == "−∞":
        return v1 > v2 > v3 and (v2 - v3) >= 0.5 * (v1 - v2), detalle
    objetivo = float(mx.valor_real(valor.expr, {}))
    d1, d3 = abs(v1 - objetivo), abs(v3 - objetivo)
    return d3 <= d1 and d3 < 1e-3 * max(1.0, abs(objetivo)), detalle
