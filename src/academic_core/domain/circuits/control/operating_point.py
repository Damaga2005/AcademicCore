# SPDX-License-Identifier: MIT
"""Un sistema no lineal alrededor de un punto de trabajo: sus equilibrios, su modelo lineal y cuánto se parecen los dos.

El sistema va como balances ``F(ẋ, x, u) = 0``, con las derivadas de los estados como letras más. Así caben lo despejado
(``ẋ − f(x, u) = 0``) y lo que no lo está (``M(x)·ẍ + … = F``), siempre que cada balance sea lineal en las derivadas. Al derivar,

    (∂F/∂ẋ)·δẋ + (∂F/∂x)·δx + (∂F/∂u)·δu = 0,   de donde   A = −E⁻¹·∂F/∂x   y   B = −E⁻¹·∂F/∂u.

Las derivadas son simbólicas (``circuits.symbolic``); el punto y los números, en coma flotante. Los equilibrios se buscan desde
muchos puntos de salida: puede haber otros que no salgan. ``nonlinear.linearize`` hace lo mismo, exacto, solo con polinomios."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Callable

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.symbolic.derive import derivative
from academic_core.domain.circuits.symbolic.expr import Add, Div, Expr, Fn, Mul, Neg, Num, Pow, Sub, Sym, depends
from academic_core.domain.circuits.symbolic.steps import StepLog

MAX_STATES = 6
MOST_RESTS = 6
_FAR = 1e9
_FN: dict[str, Callable[[float], float]] = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan, "sec": lambda x: 1 / math.cos(x), "csc": lambda x: 1 / math.sin(x), "cot": lambda x: 1 / math.tan(x),
    "asin": math.asin, "acos": math.acos, "atan": math.atan, "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh, "coth": lambda x: 1 / math.tanh(x),
    "sech": lambda x: 1 / math.cosh(x), "csch": lambda x: 1 / math.sinh(x), "asinh": math.asinh, "acosh": math.acosh, "atanh": math.atanh,
    "exp": math.exp, "log": math.log, "sqrt": math.sqrt, "abs": abs,
}
Env = dict[str, float]


@dataclass(frozen=True)
class Balances:
    """``states`` y ``rates`` van a la par: ``rates[i]`` es la letra de la derivada de ``states[i]``."""

    states: tuple[str, ...]
    rates: tuple[str, ...]
    drive: str                                                # "" si no hay entrada
    balances: tuple[Expr, ...]                                # cada uno, igualado a cero
    output: Expr
    values: Env = field(default_factory=dict)                 # los parámetros


@dataclass(frozen=True)
class Partials:
    """Las derivadas, con letras: por filas, un balance; por columnas, una derivada de estado, un estado o la entrada."""

    e: tuple
    x: tuple
    u: tuple
    c: tuple
    d: Expr


@dataclass(frozen=True)
class Rest:
    """Un equilibrio. ``loose``: el estado que puede valer cualquier cosa, si lo hay."""

    states: tuple[float, ...]
    drive: float
    loose: str = ""


@dataclass(frozen=True)
class Local:
    a: tuple
    b: tuple
    c: tuple
    d: Fraction
    e: tuple                                                  # ∂F/∂ẋ en el punto
    x: tuple                                                  # ∂F/∂x
    u: tuple
    worst: float                                              # lo que se separan las derivadas de unas diferencias centradas, relativo


@dataclass(frozen=True)
class Path:
    times: tuple[float, ...]
    states: tuple
    output: tuple[float, ...]
    cut: str = ""                                             # "domain" o "far": por qué acaba antes de tiempo


def _bad(text: str, status: ControlStatus = ControlStatus.INVALID) -> ControlError:
    return ControlError(status, text)


def compiled(e: Expr) -> Callable[[Env], float]:
    """La expresión, como función de un diccionario de valores. ``ValueError`` u ``OverflowError`` fuera de su dominio."""
    if isinstance(e, Num):
        v = float(e.value)
        return lambda _env: v
    if isinstance(e, Sym):
        name = e.name
        return lambda env: env[name]
    if isinstance(e, Neg):
        f = compiled(e.arg)
        return lambda env: -f(env)
    if isinstance(e, Fn):
        g, f = _FN[e.name], compiled(e.arg)
        return lambda env: g(f(env))
    if isinstance(e, Pow):
        f, g = compiled(e.base), compiled(e.exponent)
        return lambda env: _power(f(env), g(env))
    f, g = compiled(e.left), compiled(e.right)
    if isinstance(e, Add):
        return lambda env: f(env) + g(env)
    if isinstance(e, Sub):
        return lambda env: f(env) - g(env)
    if isinstance(e, Mul):
        return lambda env: f(env) * g(env)
    assert isinstance(e, Div)
    return lambda env: f(env) / g(env)


def _power(a: float, b: float) -> float:
    v = a ** b
    if isinstance(v, complex):
        raise ValueError("raíz de un número negativo")
    return v


_WRONG = (ValueError, ArithmeticError)


def partials(s: Balances) -> Partials:
    """Las derivadas de cada balance respecto de cada letra."""
    if not s.states or len(s.states) > MAX_STATES:
        raise _bad(f"hacen falta de 1 a {MAX_STATES} estados")
    if not len(s.states) == len(s.rates) == len(s.balances):
        raise _bad("hace falta una ecuación por estado")

    def by(e: Expr, name: str) -> Expr:
        return derivative(e, name, StepLog())[1] if name and depends(e, name) else Num(Fraction(0))
    e = tuple(tuple(by(f, r) for r in s.rates) for f in s.balances)
    if any(depends(cell, r) for row in e for cell in row for r in s.rates):
        raise _bad("las derivadas tienen que aparecer sueltas o multiplicadas, no al cuadrado ni dentro de una función")
    return Partials(e, tuple(tuple(by(f, x) for x in s.states) for f in s.balances), tuple(by(f, s.drive) for f in s.balances),
                    tuple(by(s.output, x) for x in s.states), by(s.output, s.drive))


# -------------------------------------------------------------------- álgebra pequeña

def _solve(m: list[list[float]], rhs: list[list[float]]) -> list[list[float]] | None:
    """``m·x = rhs`` con pivote parcial; ``None`` si es singular."""
    n = len(m)
    rows = [[*map(float, a), *b] for a, b in zip(m, rhs, strict=True)]
    size = max((abs(v) for r in m for v in r), default=0.0)
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) <= 1e-13 * size:
            return None
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(n):
            if r != col and rows[r][col]:
                k = rows[r][col] / rows[col][col]
                rows[r] = [v - k * w for v, w in zip(rows[r], rows[col], strict=True)]
    return [[v / rows[i][i] for v in rows[i][n:]] for i in range(n)]


def _loose(j: list[list[float]]) -> int | None:
    """La columna que sobra en ``j`` (la incógnita que puede valer lo que sea), si las columnas no son independientes."""
    kept: list[list[float]] = []
    for k in range(len(j[0]) if j else 0):
        col = [row[k] for row in j]
        size = math.sqrt(sum(v * v for v in col))
        for q in kept:
            dot = sum(a * b for a, b in zip(col, q, strict=True))
            col = [a - dot * b for a, b in zip(col, q, strict=True)]
        left = math.sqrt(sum(v * v for v in col))
        if left <= 1e-9 * max(size, 1e-300):
            return k
        kept.append([v / left for v in col])
    return None


# -------------------------------------------------------------------- equilibrios

def _halton(i: int, base: int) -> float:
    f, out = 1.0, 0.0
    while i:
        f /= base
        out += f * (i % base)
        i //= base
    return out


def _starts(n: int) -> list[list[float]]:
    """De dónde se sale a buscar: el cero, unos pocos tamaños iguales para todas y una nube repartida de 10⁻³ a 10³, con los dos signos."""
    out = [[0.0] * n]
    for v in (1e-3, 0.1, 1.0, 3.0, 10.0, 100.0):
        out += [[v] * n, [-v] * n]
    primes = (2, 3, 5, 7, 11, 13, 17)
    for i in range(1, 121):
        row = []
        for k in range(n):
            h = 2 * _halton(i, primes[k]) - 1
            row.append(math.copysign(10 ** (6 * abs(h) - 3), h))
        out.append(row)
    return out


def rests(s: Balances, given: Env | None = None, p: Partials | None = None) -> list[Rest]:
    """Los equilibrios que cumplen lo dado (valores de estados o de la entrada), los de números más pequeños primero.

    Con más datos que incógnitas, el punto se comprueba: si no es un equilibrio, no sale ninguno."""
    given, p = dict(given or {}), p or partials(s)
    letters = [*s.states, *([s.drive] if s.drive else [])]
    if any(k not in letters for k in given):
        raise _bad("se ha dado el valor de algo que no es un estado ni la entrada")
    free = [k for k in letters if k not in given]
    if len(free) > len(s.states):
        raise _bad("falta un dato del punto de trabajo: el valor de la entrada o el de un estado")
    base = s.values | dict.fromkeys(s.rates, 0.0) | given
    fs = [compiled(f) for f in s.balances]
    columns = {**{x: [row[i] for row in p.x] for i, x in enumerate(s.states)}, s.drive: list(p.u)}
    js = [[compiled(columns[k][r]) for k in free] for r in range(len(fs))]
    parts = [_terms(f) for f in s.balances]

    def off(v: list[float]) -> list[float]:
        env = base | dict(zip(free, v, strict=True))
        return [f(env) for f in fs]

    def small(v: list[float]) -> bool:
        """Cada balance, cero frente a lo que suman sus términos sin signo."""
        env = base | dict(zip(free, v, strict=True))
        return all(abs(f(env)) <= 1e-9 * max([abs(t(env)) for t in ts], default=0.0) + 1e-12 for f, ts in zip(fs, parts, strict=True))
    found: list[Rest] = []

    def slope(v: list[float]) -> list[list[float]]:
        env = base | dict(zip(free, v, strict=True))
        return [[g(env) for g in row] for row in js]

    def line(v: list[float]) -> str:
        """La incógnita que se puede mover sin dejar de estar en equilibrio. Que las derivadas no la vean no basta: en −x³ tampoco se ve."""
        try:
            k = _loose(slope(v)) if free else None
        except _WRONG:
            return ""
        if k is None:
            return ""
        far = v[k] + 0.1 * max(1.0, abs(v[k]))

        def put(w: list[float]) -> list[float]:
            return [*w[:k], far, *w[k:]]
        w = [*v[:k], *v[k + 1:]]
        if w:
            w = _newton(lambda q: off(put(q)), lambda q: [[c for i, c in enumerate(row) if i != k] for row in slope(put(q))], w)
        try:
            return free[k] if w is not None and small(put(w)) else ""
        except _WRONG:
            return ""

    def keep(v: list[float]) -> bool:
        """Lo apunta si es un equilibrio. ``True`` si ya no hay que seguir buscando."""
        try:
            if not all(map(math.isfinite, v)) or max(map(abs, v), default=0.0) > _FAR or not small(v):
                return False
            env = base | dict(zip(free, v, strict=True))
        except _WRONG:
            return False
        at = Rest(tuple(env[x] for x in s.states), env[s.drive] if s.drive else 0.0, line(v))
        size = [max(abs(a), 1e-6) for a in (*at.states, at.drive)]
        if not any(all(abs(a - b) <= 1e-5 * k + 1e-7 for a, b, k in zip((*r.states, r.drive), (*at.states, at.drive), size, strict=True)) for r in found):
            found.append(at)
        return bool(at.loose)
    if not free:
        keep([])
        return found
    if keep([0.0] * len(free)):                                # puede serlo aunque ahí no haya derivada, como en √x
        return found
    for start in _starts(len(free)):
        v = _newton(off, slope, start)
        if v is not None and keep(_tidy(off, v)):
            return found[-1:]                                 # hay toda una recta de ellos: con uno basta
    return sorted(found, key=lambda r: (sum(abs(x) for x in (*r.states, r.drive)), r.states[0] < 0))[:MOST_RESTS]


def _tidy(off, v: list[float]) -> list[float]:
    """El mismo punto con once cifras, si así no cumple peor: 1 y no 1,00000000000001."""
    neat = [0.0 if abs(x) < 1e-12 else float(f"{x:.11g}") for x in v]
    try:
        return neat if max(map(abs, off(neat))) <= max(map(abs, off(v))) else v
    except _WRONG:
        return v


def _terms(e: Expr) -> list[Callable[[Env], float]]:
    if isinstance(e, (Add, Sub)):
        return _terms(e.left) + _terms(e.right)
    return _terms(e.arg) if isinstance(e, Neg) else [compiled(e)]


def _newton(off, slope, v: list[float]) -> list[float] | None:
    """Levenberg-Marquardt: vale con tantas ecuaciones como incógnitas o con más."""
    damp = 1e-3
    try:
        r = off(v)
        cost = sum(x * x for x in r)
        for _ in range(80):
            j = slope(v)
            n = len(v)
            jj = [[sum(row[a] * row[b] for row in j) for b in range(n)] for a in range(n)]
            jr = [[-sum(row[a] * x for row, x in zip(j, r, strict=True))] for a in range(n)]
            for _try in range(12):
                m = [[jj[a][b] + (damp * (jj[a][a] or 1e-12) if a == b else 0.0) for b in range(n)] for a in range(n)]
                step = _solve(m, jr)
                damp *= 4
                if step is None:
                    continue
                w = [x + d[0] for x, d in zip(v, step, strict=True)]
                try:
                    new = off(w)
                    less = sum(x * x for x in new)
                except _WRONG:
                    continue
                if less <= cost:
                    done = max((abs(d[0]) / (abs(x) + 1e-9) for x, d in zip(w, step, strict=True)), default=0.0) < 1e-15
                    v, r, cost, damp = w, new, less, damp / 40
                    if done or cost == 0:
                        return v
                    break
            else:
                return v
    except _WRONG:
        return None
    return v


# -------------------------------------------------------------------- el modelo lineal

def _fraction(v: float, size: float) -> Fraction:
    """Doce cifras, y cero lo que solo es redondeo frente a los demás."""
    return Fraction(0) if abs(v) <= 1e-13 * size else Fraction(f"{v:.12g}")


def linear_at(s: Balances, at: Rest, p: Partials | None = None) -> Local:
    """``A``, ``B``, ``C`` y ``D`` en el equilibrio ``at``."""
    p = p or partials(s)
    env = s.values | dict.fromkeys(s.rates, 0.0) | dict(zip(s.states, at.states, strict=True)) | ({s.drive: at.drive} if s.drive else {})
    n = len(s.states)
    try:
        e, x = ([[compiled(c)(env) for c in row] for row in m] for m in (p.e, p.x))
        u, c, d = [compiled(v)(env) for v in p.u], [compiled(v)(env) for v in p.c], compiled(p.d)(env)
    except _WRONG as exc:
        raise _bad("en ese punto alguna derivada no existe: no hay modelo lineal", ControlStatus.SINGULAR) from exc
    if not all(map(math.isfinite, [*(v for m in (e, x) for row in m for v in row), *u, *c, d])):
        raise _bad("en ese punto alguna derivada no existe: no hay modelo lineal", ControlStatus.SINGULAR)
    got = _solve(e, [[-v for v in row] + [-w] for row, w in zip(x, u, strict=True)])
    if got is None:
        raise _bad("de esas ecuaciones no se pueden despejar las derivadas", ControlStatus.SINGULAR)
    size = [max((abs(row[k]) for row in got), default=0.0) for k in range(n + 1)]
    top = max(size[:n])
    a = tuple(tuple(_fraction(v, top) for v in row[:n]) for row in got)
    b = tuple((_fraction(row[n], size[n]),) for row in got)
    out = max([abs(v) for v in c] + [abs(d)])
    return Local(a, b, (tuple(_fraction(v, out) for v in c),), _fraction(d, out), tuple(map(tuple, e)), tuple(map(tuple, x)), tuple(u), _worst(s, env, x, u, c, d))


def _worst(s: Balances, env: Env, x, u, c, d) -> float:
    """Lo más que se separan las derivadas de unas diferencias centradas, que no saben nada de reglas de derivar."""
    fs = [compiled(f) for f in (*s.balances, s.output)]
    worst = 0.0
    for k, name in enumerate([*s.states, *([s.drive] if s.drive else [])]):
        h = 1e-4 * max(abs(env[name]), 1e-2)
        for r, f in enumerate(fs):
            want = (d if k == len(s.states) else c[k]) if r == len(s.balances) else u[r] if k == len(s.states) else x[r][k]
            try:
                near = [f(env | {name: env[name] + m * h}) for m in (-2, -1, 1, 2)]
            except _WRONG:
                continue                                       # el punto está en el borde de donde existe la función
            got = (near[0] - 8 * near[1] + 8 * near[2] - near[3]) / (12 * h)
            noise = 1e-15 * max(map(abs, near)) / h            # lo que se pierde al restar números casi iguales
            worst = max(worst, max(0.0, abs(got - want) - 20 * noise) / max(abs(want), 1.0))
    return worst


# -------------------------------------------------------------------- el sistema entero, en el tiempo

def follow(s: Balances, start: tuple[float, ...], drive: float, end: float, points: int = 240, p: Partials | None = None) -> Path:
    """El sistema no lineal desde ``start`` con la entrada fija. Runge-Kutta 4 con paso partido hasta que dos mitades y un entero coinciden."""
    p = p or partials(s)
    zero = s.values | dict.fromkeys(s.rates, 0.0) | ({s.drive: drive} if s.drive else {})
    fs, es, out = [compiled(f) for f in s.balances], [[compiled(c) for c in row] for row in p.e], compiled(s.output)
    plain = all(isinstance(c, Num) and c.value == (i == j) for i, row in enumerate(p.e) for j, c in enumerate(row))

    def slope(x: list[float]) -> list[float]:
        env = zero | dict(zip(s.states, x, strict=True))
        rest = [f(env) for f in fs]
        if plain:
            return [-v for v in rest]
        got = _solve([[c(env) for c in row] for row in es], [[-v] for v in rest])
        if got is None:
            raise ValueError("las derivadas no se pueden despejar aquí")
        return [r[0] for r in got]

    def step(x: list[float], h: float) -> list[float]:
        k1 = slope(x)
        k2 = slope([a + h / 2 * b for a, b in zip(x, k1, strict=True)])
        k3 = slope([a + h / 2 * b for a, b in zip(x, k2, strict=True)])
        k4 = slope([a + h * b for a, b in zip(x, k3, strict=True)])
        return [a + h / 6 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(x, k1, k2, k3, k4, strict=True)]
    x, sample = list(start), end / points
    h, t, spent = sample, 0.0, 0
    times, seen, ys = [0.0], [tuple(x)], [out(zero | dict(zip(s.states, x, strict=True)))]
    size = [max(abs(v), 1e-3) for v in x]
    for i in range(1, points + 1):
        goal = i * sample
        while t < goal - 1e-12 * end:
            now = min(h, goal - t)
            spent += 1
            try:
                whole, half = step(x, now), step(step(x, now / 2), now / 2)
                worst = max(abs(a - b) / (1e-9 + 1e-8 * max(abs(b), k)) for a, b, k in zip(whole, half, size, strict=True))
            except _WRONG:
                worst = math.inf
            if not math.isfinite(worst) or worst > 1:
                h = now / (4 if worst > 100 else 2)
                if h < end * 1e-10 or spent > 60_000:
                    return Path(tuple(times), tuple(zip(*seen, strict=True)), tuple(ys), "domain")
                continue
            x, t = [b + (b - a) / 15 for a, b in zip(whole, half, strict=True)], t + now
            size = [max(k, abs(v)) for k, v in zip(size, x, strict=True)]
            if worst < 0.02:
                h = min(now * 2, sample) if now == h else h
        try:
            y = out(zero | dict(zip(s.states, x, strict=True)))
        except _WRONG:
            return Path(tuple(times), tuple(zip(*seen, strict=True)), tuple(ys), "domain")
        if max(abs(v) for v in (*x, y)) > _FAR:
            return Path(tuple(times), tuple(zip(*seen, strict=True)), tuple(ys), "far")
        times.append(goal)
        seen.append(tuple(x))
        ys.append(y)
    return Path(tuple(times), tuple(zip(*seen, strict=True)), tuple(ys))


__all__ = ["MAX_STATES", "Balances", "Local", "Partials", "Path", "Rest", "compiled", "follow", "linear_at", "partials", "rests"]
