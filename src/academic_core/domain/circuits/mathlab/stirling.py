# SPDX-License-Identifier: MIT
"""Límites en n → ∞ con ln(k!) sumado a otras cosas: su serie asintótica con resto.

De Moivre (k! ~ √(2πk)·(k/e)^k) solo conserva el límite en productos y cocientes.
En una suma como n·(ln n! − (n ln n − n + ½ln(2πn))) el valor lo decide justo lo
que De Moivre tira, así que aquí se usa la serie completa con su cota:

    ln k! = k ln k − k + ½ln(2πk) + Σ_{j=1..m} B₂ⱼ/(2j(2j−1)·k^(2j−1)) + Rₘ(k),
    |Rₘ(k)| ≤ |B₂ₘ₊₂|/((2m+2)(2m+1)·k^(2m+1))   (k > 0)

Si la expresión es afín en cada ln(kᵢ!) —E = Σ Aᵢ·ln(kᵢ!) + B— el error de truncar
es Σ Aᵢ·Rₘ(kᵢ), y basta que Aᵢ/kᵢ^(2m+1) → 0 para que no cambie el límite. Desde
2026-10-13 vale también si E es POLINÓMICA en los ln(kᵢ!) (como (ln n!)²): con
ln(kᵢ!) = Sᵢ + Rᵢ, cada término del error de Π(Sᵢ + Rᵢ)^αᵢ − ΠSᵢ^αᵢ lleva al menos
un Rᵢ, así que basta A_α·ΠSⱼ^αⱼ/Sᵢ·kᵢ^−(2m+1) → 0 con |Sᵢ| ≲ kᵢ ln kᵢ. Se sube m
hasta que eso se cumple, y la cota queda dicha en la traza. Lo que no es
polinómico en ln(k!) (un k! sumado sin logaritmo, ln(k! + 1), √(ln n!)) se sigue
negando.

La suma truncada se reduce en un álgebra pequeña y exacta: términos c·n^p·(ln n)^q
con c combinación racional de átomos constantes (π, e, ln 2, ln π…), donde los
logaritmos se cancelan por construcción —que es justo lo que el motor general de
límites no hace («los términos principales se cancelan y hay logaritmos en juego»).

Spec: MATH_LAB, serie asintótica de Stirling para límites en n→∞ (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: NoAplica, a_terminos, Valor, limite_terminos, Resultado, limite, comprueba.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk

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
        if not c:
            # c·n^p·(ln n)^q con q entero: la potencia negativa sigue en el álgebra
            return _uno(v ** int(r), p * r, q * int(r))
        raise NoAplica("potencia negativa de algo con constantes como π o ln 2")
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


def a_terminos(e: expresiones_ast.Expr, var: str) -> dict:
    """mx → suma de c·n^p·(ln n)^q, o NoAplica."""
    if isinstance(e, expresiones_ast.Num):
        return _uno(e.value)
    if isinstance(e, expresiones_ast.Sym):
        if e.name == var:
            return _uno(Fraction(1), Fraction(1))
        raise NoAplica(f"símbolo libre {e.name}")
    if isinstance(e, expresiones_ast.Const) and e.name in ("pi", "e"):
        return _uno(atomos=("π" if e.name == "pi" else "e",))
    if isinstance(e, expresiones_ast.Add):
        return _suma(a_terminos(e.left, var), a_terminos(e.right, var))
    if isinstance(e, expresiones_ast.Sub):
        return _suma(a_terminos(e.left, var), a_terminos(e.right, var), -1)
    if isinstance(e, expresiones_ast.Neg):
        return _escala(a_terminos(e.arg, var), Fraction(-1))
    if isinstance(e, expresiones_ast.Mul):
        return _producto(a_terminos(e.left, var), a_terminos(e.right, var))
    if isinstance(e, expresiones_ast.Div):
        den = a_terminos(e.right, var)
        return _producto(a_terminos(e.left, var), _potencia_monomio(den, Fraction(-1)))
    if isinstance(e, expresiones_ast.Pow):
        r = mvexpr_valor_exacto.exact_value(e.exponent) if not mvexpr_walk.variables(e.exponent) else None
        if r is None:
            raise NoAplica("exponente que no es un número racional")
        base = a_terminos(e.base, var)
        if r.denominator == 1 and r >= 0:
            out = _uno(Fraction(1))
            for _ in range(int(r)):
                out = _producto(out, base)
            return out
        return _potencia_monomio(base, Fraction(r))
    if isinstance(e, expresiones_ast.Root):
        return _potencia_monomio(a_terminos(e.radicand, var), Fraction(1, e.degree))
    if isinstance(e, expresiones_ast.Call) and len(e.args) == 1:
        if e.name == "ln":
            return _ln(a_terminos(e.args[0], var))
        if e.name == "sqrt":
            return _potencia_monomio(a_terminos(e.args[0], var), Fraction(1, 2))
    raise NoAplica(f"no sé reducir {mvexpr_presentacion.text(e)}")


_VALOR_ATOMO = {"π": math.pi, "e": math.e, "ln π": math.log(math.pi)}


def _atomo_valor(t: str) -> float:
    if t in _VALOR_ATOMO:
        return _VALOR_ATOMO[t]
    return math.log(int(t.split()[1]))


def _atomo_expr(t: str) -> expresiones_ast.Expr:
    if t == "π":
        return expresiones_ast.Const("pi")
    if t == "e":
        return expresiones_ast.Const("e")
    if t == "ln π":
        return expresiones_ast.Call("ln", (expresiones_ast.Const("pi"),))
    return expresiones_ast.Call("ln", (expresiones_ast.Num(Fraction(int(t.split()[1]))),))


@dataclass(frozen=True)
class Valor:
    texto: str              # «+∞», «−∞» o el valor exacto
    expr: expresiones_ast.Expr | None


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
            expr: expresiones_ast.Expr | None = None
            for c, v in sorted(g.items()):
                termino: expresiones_ast.Expr = expresiones_ast.Num(v)
                for a in c:
                    termino = expresiones_ast.Mul(termino, _atomo_expr(a))
                expr = termino if expr is None else expresiones_ast.Add(expr, termino)
            from academic_core.domain.circuits.mathlab import multiple_integrando

            expr = multiple_integrando._limpio(expr)
            return Valor(mvexpr_presentacion.text(expr), expr)
        break
    return Valor("0", expresiones_ast.Num(Fraction(0)))


# ---------------------------------------------------------------------------
# la expresión: ln(F_i) → L_i y descomposición afín
# ---------------------------------------------------------------------------

def _ln_de(x: expresiones_ast.Expr, nf: int) -> expresiones_ast.Expr:
    if isinstance(x, expresiones_ast.Sym) and x.name.startswith("F_"):
        return expresiones_ast.Sym("L_" + x.name[2:])
    if isinstance(x, expresiones_ast.Mul):
        return expresiones_ast.Add(_ln_de(x.left, nf), _ln_de(x.right, nf))
    if isinstance(x, expresiones_ast.Div):
        return expresiones_ast.Sub(_ln_de(x.left, nf), _ln_de(x.right, nf))
    if isinstance(x, expresiones_ast.Pow) and not any(v.startswith("F_") for v in mvexpr_walk.variables(x.exponent)):
        return expresiones_ast.Mul(x.exponent, _ln_de(x.base, nf))
    return expresiones_ast.Call("ln", (_reescribe(x, nf),))


def _reescribe(e: expresiones_ast.Expr, nf: int) -> expresiones_ast.Expr:
    if isinstance(e, expresiones_ast.Call):
        if e.name == "ln" and len(e.args) == 1 and \
                any(v.startswith("F_") for v in mvexpr_walk.variables(e.args[0])):
            return _ln_de(e.args[0], nf)
        return expresiones_ast.Call(e.name, tuple(_reescribe(a, nf) for a in e.args))
    for tipo in (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div):
        if isinstance(e, tipo):
            return tipo(_reescribe(e.left, nf), _reescribe(e.right, nf))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_reescribe(e.base, nf), _reescribe(e.exponent, nf))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_reescribe(e.arg, nf))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _reescribe(e.radicand, nf))
    return e


def _afin(e: expresiones_ast.Expr, L: str) -> tuple[expresiones_ast.Expr, expresiones_ast.Expr]:
    """e = A·L + B con A y B libres de L, leído de la estructura."""
    cero, uno = expresiones_ast.Num(Fraction(0)), expresiones_ast.Num(Fraction(1))
    if L not in mvexpr_walk.variables(e):
        return cero, e
    if isinstance(e, expresiones_ast.Sym):
        return uno, cero
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub)):
        a1, b1 = _afin(e.left, L)
        a2, b2 = _afin(e.right, L)
        return type(e)(a1, a2), type(e)(b1, b2)
    if isinstance(e, expresiones_ast.Neg):
        a, b = _afin(e.arg, L)
        return expresiones_ast.Neg(a), expresiones_ast.Neg(b)
    if isinstance(e, expresiones_ast.Mul):
        if L not in mvexpr_walk.variables(e.left):
            a, b = _afin(e.right, L)
            return expresiones_ast.Mul(e.left, a), expresiones_ast.Mul(e.left, b)
        if L not in mvexpr_walk.variables(e.right):
            a, b = _afin(e.left, L)
            return expresiones_ast.Mul(a, e.right), expresiones_ast.Mul(b, e.right)
    if isinstance(e, expresiones_ast.Div) and L not in mvexpr_walk.variables(e.right):
        a, b = _afin(e.left, L)
        return expresiones_ast.Div(a, e.right), expresiones_ast.Div(b, e.right)
    raise NoAplica("ln(k!) entra de forma no lineal")


MAX_GRADO = 6


def _polinomio(e: expresiones_ast.Expr, Ls: list[str]) -> dict[tuple[int, ...], expresiones_ast.Expr]:
    """e = Σ A_α·Π L_i^αᵢ con A_α libres de los L, leído de la estructura."""
    n = len(Ls)
    cero = tuple(0 for _ in Ls)
    if not (mvexpr_walk.variables(e) & set(Ls)):
        return {cero: e}
    if isinstance(e, expresiones_ast.Sym):
        return {tuple(1 if L == e.name else 0 for L in Ls): expresiones_ast.Num(Fraction(1))}

    def suma(a, b, signo=1):
        r = dict(a)
        for k, v in b.items():
            v = v if signo > 0 else expresiones_ast.Neg(v)
            r[k] = expresiones_ast.Add(r[k], v) if k in r else v
        return r

    def producto(a, b):
        r: dict = {}
        for ka, va in a.items():
            for kb, vb in b.items():
                k = tuple(x + y for x, y in zip(ka, kb))
                if sum(k) > MAX_GRADO:
                    raise NoAplica(f"grado mayor que {MAX_GRADO} en ln(k!)")
                t = expresiones_ast.Mul(va, vb)
                r[k] = expresiones_ast.Add(r[k], t) if k in r else t
        return r
    if isinstance(e, expresiones_ast.Add):
        return suma(_polinomio(e.left, Ls), _polinomio(e.right, Ls))
    if isinstance(e, expresiones_ast.Sub):
        return suma(_polinomio(e.left, Ls), _polinomio(e.right, Ls), -1)
    if isinstance(e, expresiones_ast.Neg):
        return {k: expresiones_ast.Neg(v) for k, v in _polinomio(e.arg, Ls).items()}
    if isinstance(e, expresiones_ast.Mul):
        return producto(_polinomio(e.left, Ls), _polinomio(e.right, Ls))
    if isinstance(e, expresiones_ast.Div) and not (mvexpr_walk.variables(e.right) & set(Ls)):
        return {k: expresiones_ast.Div(v, e.right) for k, v in _polinomio(e.left, Ls).items()}
    if isinstance(e, expresiones_ast.Pow) and not mvexpr_walk.variables(e.exponent):
        r = mvexpr_valor_exacto.exact_value(e.exponent)
        if r is not None and Fraction(r).denominator == 1 and 0 <= r <= MAX_GRADO:
            out = {cero: expresiones_ast.Num(Fraction(1))}
            base = _polinomio(e.base, Ls)
            for _ in range(int(r)):
                out = producto(out, base)
            return out
    del n
    raise NoAplica("ln(k!) entra de forma no polinómica")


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
    from academic_core.domain.circuits.mathlab import convergencia_base

    T = convergencia_base.leer(texto, "n")
    nf = len(T.factoriales)
    if not nf:
        raise NoAplica("no hay factoriales")
    e = _reescribe(T.expr, nf)
    if any(v.startswith("F_") for v in mvexpr_walk.variables(e)):
        raise NoAplica("un factorial fuera de un logaritmo")
    args = [a_terminos(a, "n") for a in T.factoriales]
    for a in args:
        v, p, q, c = _monomio(a)
        if v <= 0 or p <= 0 or q or c:
            raise NoAplica("el argumento del factorial no es c·n^p con c, p > 0")
    Ls = [f"L_{i}" for i in range(nf)]
    poli = _polinomio(e, Ls)
    grado = max(sum(a) for a in poli)
    terminos = {a: a_terminos(A, "n") for a, A in poli.items()}
    # cota de |Sᵢ| para el resto: Sᵢ ~ kᵢ·ln kᵢ (basta el orden; las constantes no
    # cambian que el producto tienda a 0)
    cotas = [_suma(_producto(a, _ln(a)), a) for a in args]
    for m in range(M_MAX + 1):
        cota = COEFICIENTES[m]
        ok = True
        for alfa, A in terminos.items():
            if not A or not any(alfa):
                continue
            for i, ai in enumerate(alfa):
                if not ai:
                    continue
                t = _producto(A, _potencia_monomio(args[i], Fraction(-(2 * m + 1))))
                for j, aj in enumerate(alfa):
                    for _ in range(aj - (1 if j == i else 0)):
                        t = _producto(t, cotas[j])
                if limite_terminos(t).texto != "0":
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            continue
        total: dict = {}
        series = [_serie(a, m) for a in args]
        for alfa, A in terminos.items():
            t = A
            for i, ai in enumerate(alfa):
                for _ in range(ai):
                    t = _producto(t, series[i])
            total = _suma(total, t)
        val = limite_terminos(total)
        serie = "k ln k − k + ½ln(2πk)" + "".join(
            f" {'+' if c > 0 else '−'} {abs(c.numerator)}/({c.denominator}k{mvexpr_presentacion.superindice(2 * j + 1) if j else ''})"
            for j, c in enumerate(COEFICIENTES[:m]))
        if grado <= 1:
            coef = [poli.get(tuple(1 if j == i else 0 for j in range(nf)), expresiones_ast.Num(Fraction(0)))
                    for i in range(nf)]
            paso_error = (
                "el error que se tira multiplica a " +
                ", ".join(mvexpr_presentacion.text(A) for A in coef if A != expresiones_ast.Num(Fraction(0))) +
                f", y por k^{2 * m + 1} → 0",
                "la expresión es afín en ln(k!): E = Σ Aᵢ·ln(kᵢ!) + B, el error es Σ Aᵢ·Rₘ(kᵢ)")
        else:
            paso_error = (
                f"E es un polinomio de grado {grado} en ln(kᵢ!): E = Σ A_α·Π ln(kᵢ!)^αᵢ. Con "
                "ln(kᵢ!) = Sᵢ + Rₘ(kᵢ), cada término del error lleva al menos un Rₘ, y "
                "A_α·Π|Sⱼ|^αⱼ/|Sᵢ|·kᵢ^−" + str(2 * m + 1) + " → 0 (|Sᵢ| ≲ kᵢ ln kᵢ) para cada "
                "término y cada i: el error tiende a 0",
                "los productos de ln(k!) no cambian la serie; solo cambian la cota del error, "
                "que se comprueba término a término en el mismo álgebra")
        pasos = (
            (f"serie asintótica con {m} término(s) de corrección: ln k! = {serie} + Rₘ(k), "
             f"|Rₘ(k)| ≤ {abs(cota.numerator)}/({cota.denominator}k{mvexpr_presentacion.superindice(2 * m + 1)})",
             "en una suma De Moivre no conserva el límite; la serie con su cota sí"),
            paso_error,
            (f"con los logaritmos agrupados y cancelados exactos, el límite es {val.texto}",
             "dominante en orden n^p·(ln n)^q"),
        )
        return Resultado(val, m, pasos)
    raise NoAplica(f"ni con {M_MAX} términos de la serie queda acotado el resto")


# ---------------------------------------------------------------------------
# segundo camino: el término original en decimal de 60 cifras, con k! exacto
# ---------------------------------------------------------------------------

_PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628")


def _dec(e: expresiones_ast.Expr, env: dict[str, Decimal]) -> Decimal:
    if isinstance(e, expresiones_ast.Num):
        return Decimal(e.value.numerator) / Decimal(e.value.denominator)
    if isinstance(e, expresiones_ast.Sym):
        return env[e.name]
    if isinstance(e, expresiones_ast.Const):
        if e.name == "pi":
            return +_PI
        if e.name == "e":
            return Decimal(1).exp()
    if isinstance(e, expresiones_ast.Add):
        return _dec(e.left, env) + _dec(e.right, env)
    if isinstance(e, expresiones_ast.Sub):
        return _dec(e.left, env) - _dec(e.right, env)
    if isinstance(e, expresiones_ast.Mul):
        return _dec(e.left, env) * _dec(e.right, env)
    if isinstance(e, expresiones_ast.Div):
        return _dec(e.left, env) / _dec(e.right, env)
    if isinstance(e, expresiones_ast.Neg):
        return -_dec(e.arg, env)
    if isinstance(e, expresiones_ast.Pow):
        b = _dec(e.base, env)
        r = mvexpr_valor_exacto.exact_value(e.exponent) if not mvexpr_walk.variables(e.exponent) else None
        if r is not None and r.denominator == 1:
            return b ** int(r)
        return (_dec(e.exponent, env) * b.ln()).exp()
    if isinstance(e, expresiones_ast.Root):
        return (_dec(e.radicand, env).ln() / e.degree).exp()
    if isinstance(e, expresiones_ast.Call) and len(e.args) == 1:
        x = _dec(e.args[0], env)
        if e.name == "ln":
            return x.ln()
        if e.name == "exp":
            return x.exp()
        if e.name == "sqrt":
            return x.sqrt()
    raise NoAplica(f"no sé evaluar {mvexpr_presentacion.text(e)} en decimal")


_CACHE_FACTORIAL: dict[int, Decimal] = {}


def _factorial_decimal(k: int) -> Decimal:
    """k! como producto 1·2·…·k redondeado a la precisión del contexto (70 cifras):
    error relativo ≤ k·10⁻⁶⁹, independiente de la serie asintótica y sin convertir un entero
    de cientos de miles de cifras."""
    if k in _CACHE_FACTORIAL:
        return +_CACHE_FACTORIAL[k]
    r = Decimal(1)
    for j in range(2, k + 1):
        r *= j
    if len(_CACHE_FACTORIAL) < 32:
        _CACHE_FACTORIAL[k] = r
    return r


def comprueba(texto: str, valor: Valor) -> tuple[bool, str]:
    """El término original en n = 10², 10³, …, 10⁶ con k! calculado como producto.

    Un límite finito se confirma si el término se acerca al valor (|error| < 10⁻³
    en 10⁶ y menor que en 10²) o, cuando la convergencia es logarítmica —(ln n! −
    n ln n + n)²/ln²n → 1/4 va por 0.36 en n = 10⁴—, si la extrapolación
    cuadrática en x = 1/ln n de los tres últimos valores da el límite (|Δ| < 10⁻³).
    Eso es un segundo camino numérico, no una prueba, y así se dice."""
    from academic_core.domain.circuits.mathlab import convergencia_base

    T = convergencia_base.leer(texto, "n")
    ns = (100, 1000, 10000, 100000, 1000000)
    vals: list[Decimal] = []
    with localcontext(Context(prec=70, Emax=10 ** 9, Emin=-10 ** 9)):
        for n in ns:
            env = {"n": Decimal(n)}
            for i, a in enumerate(T.factoriales):
                k = mvexpr_valor_exacto.exact_value(mvexpr_walk.substitute(a, "n", expresiones_ast.Num(Fraction(n))))
                if k is None or k.denominator != 1 or k < 0:
                    return False, "el argumento del factorial no es un entero"
                if k > 4 * 10 ** 6:
                    return False, "factorial demasiado grande para evaluarlo"
                env[f"F_{i}"] = _factorial_decimal(int(k))
            try:
                vals.append(_dec(T.expr, env))
            except (NoAplica, ArithmeticError) as exc:
                return False, f"no se pudo evaluar: {exc}"
    detalle = "término en n = 10², …, 10⁶ (k! como producto con 70 cifras): " + \
        ", ".join(f"{float(v):.12g}" for v in vals)
    v = [float(x) for x in vals]
    if valor.texto == "+∞":
        return all(a < b for a, b in zip(v, v[1:])), detalle
    if valor.texto == "−∞":
        return all(a > b for a, b in zip(v, v[1:])), detalle
    objetivo = float(mvexpr_evaluacion_especiales.valor_real(valor.expr, {}))
    d = [abs(x - objetivo) for x in v]
    if d[-1] <= d[0] and d[-1] < 1e-3 * max(1.0, abs(objetivo)):
        return True, detalle
    # convergencia logarítmica: extrapolación cuadrática en x = 1/ln n
    xs = [1 / math.log(n) for n in ns[-3:]]
    ys = v[-3:]
    est = 0.0
    for i in range(3):
        li = 1.0
        for j in range(3):
            if j != i:
                li *= (0 - xs[j]) / (xs[i] - xs[j])
        est += ys[i] * li
    monotono = all(a > b for a, b in zip(d, d[1:]))
    if monotono and abs(est - objetivo) < 1e-3 * max(1.0, abs(objetivo)):
        return True, (detalle + f"; convergencia lenta (logarítmica): la extrapolación "
                      f"cuadrática en 1/ln n da {est:.10g}")
    return False, detalle + f"; extrapolación en 1/ln n: {est:.10g}"
