# SPDX-License-Identifier: MIT
"""Ajuste de una ley a unas medidas, con sus incertidumbres: mínimos cuadrados ponderados, parámetros con su error y ji cuadrado.

Con errores dados, la covarianza es la de esos errores; sin ellos, sale de la dispersión de los puntos. El error de x entra
como varianza efectiva: σ² = σy² + (f'(x)·σx)².
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import cos, erfc, exp, fsum, inf, isfinite, lgamma, log, pi, sin, sqrt

from .contrato import error

Punto = tuple[float, float]


@dataclass(frozen=True)
class Ley:
    """y = Σ cᵢ·baseᵢ(x; forma) + extra(x; forma). Los parámetros son los coeficientes y después la forma."""

    id: str
    base: Callable[[tuple[float, ...], float], tuple[float, ...]]
    coefs: int
    forma: Callable[[Sequence[float], Sequence[float]], list[tuple[float, ...]]] = lambda _x, _y: [()]
    extra: Callable[[tuple[float, ...], float], float] | None = None

    def f(self, p: Sequence[float], x: float) -> float:
        g = tuple(p[self.coefs:])
        v = fsum(c * b for c, b in zip(p, self.base(g, x))) if self.coefs else 0.0
        return v + (self.extra(g, x) if self.extra else 0.0)


@dataclass(frozen=True)
class Ajustada:
    ley: str
    p: tuple[float, ...]
    cov: tuple[tuple[float, ...], ...]
    ji2: float                                              # suma de residuos ponderados al cuadrado
    grados: int
    desviacion: float                                       # desviación típica residual, en unidades de y
    r2: float
    bic: float
    con_errores: bool
    residuos: tuple[float, ...]                             # y − f(x)
    normales: tuple[float, ...]                             # los mismos, en desviaciones típicas

    def u(self, i: int) -> float:
        return sqrt(max(self.cov[i][i], 0.0))


def _ancho(X: Sequence[float]) -> float:
    return max(X) - min(X)


def _escalas(X, _y) -> list[tuple[float, ...]]:
    a = _ancho(X)
    return [(s * a * 10 ** (k / 8),) for s in (1, -1) for k in range(-16, 13)]


def _potencias(_x, _y) -> list[tuple[float, ...]]:
    return [(k / 4,) for k in range(-16, 25) if k]


def _periodos(X, _y) -> list[tuple[float, ...]]:
    a, n = _ancho(X), len(set(X))
    tope = min(int(4 * n), 1200)                            # de un cuarto de vuelta a dos puntos por vuelta
    return [(a / (k / 8),) for k in range(2, tope + 1)]


def _amortiguadas(X, _y) -> list[tuple[float, ...]]:
    a, n = _ancho(X), len(set(X))
    return [(a / (k / 6), a * t) for k in range(3, min(3 * n, 400) + 1) for t in (0.15, 0.4, 1.0, 3.0)]


def _campanas(X, _y) -> list[tuple[float, ...]]:
    lo, a = min(X), _ancho(X)
    return [(lo + a * i / 24, a * s) for i in range(25) for s in (0.03, 0.07, 0.15, 0.3, 0.6)]


def _resonancias(X, _y) -> list[tuple[float, ...]]:
    lo, hi = min(X), max(X)
    return [(lo + (hi - lo) * i / 40, q) for i in range(41) if lo + (hi - lo) * i / 40 > 0 for q in (0.3, 0.7, 1.5, 4, 10, 30, 100, 300)] if lo >= 0 else []


def _focales(X, Y) -> list[tuple[float, ...]]:
    f = sorted(x * y / (x + y) for x, y in zip(X, Y) if x + y)
    return [(v,) for v in {f[len(f) // 2], f[0], f[-1]} if v] if f else []


def _e(u: float) -> float:
    return exp(u) if u < 700 else inf


def _pot(x: float, n: float) -> float:
    return x ** n if x > 0 else 0.0 if x == 0 and n > 0 else inf


LEYES: dict[str, Ley] = {ley.id: ley for ley in (
    Ley("proporcional", lambda _g, x: (x,), 1),
    Ley("recta", lambda _g, x: (x, 1.0), 2),
    Ley("cuadrado", lambda _g, x: (x * x,), 1),
    Ley("parabola", lambda _g, x: (1.0, x, x * x), 3),
    Ley("raiz", lambda _g, x: (sqrt(x) if x >= 0 else inf,), 1),
    Ley("inversa", lambda _g, x: (1 / x if x else inf,), 1),
    Ley("inversa_cuadrado", lambda _g, x: (1 / (x * x) if x else inf,), 1),
    Ley("potencia", lambda g, x: (_pot(x, g[0]),), 1, _potencias),
    Ley("exponencial", lambda g, x: (_e(-x / g[0]),), 1, _escalas),
    Ley("exponencial_nivel", lambda g, x: (_e(-x / g[0]), 1.0), 2, _escalas),
    Ley("carga", lambda g, x: (1 - _e(-x / g[0]),), 1, _escalas),
    Ley("seno", lambda g, x: (sin(2 * pi * x / g[0]), cos(2 * pi * x / g[0]), 1.0), 3, _periodos),
    Ley("amortiguada", lambda g, x: (_e(-x / g[1]) * sin(2 * pi * x / g[0]), _e(-x / g[1]) * cos(2 * pi * x / g[0]), 1.0), 3, _amortiguadas),
    Ley("campana", lambda g, x: (exp(-((x - g[0]) / g[1]) ** 2 / 2), 1.0), 2, _campanas),
    Ley("resonancia", lambda g, x: (1 / sqrt(1 + (g[1] * (x / g[0] - g[0] / x)) ** 2) if x else 0.0,), 1, _resonancias),
    Ley("conjugadas", lambda _g, _x: (), 0, _focales, lambda g, x: g[0] * x / (x - g[0]) if x != g[0] else inf),
)}


def _resuelve(M: list[list[float]], B: list[list[float]]) -> list[list[float]] | None:
    """Gauss-Jordan con pivote, con varios términos independientes."""
    n = len(M)
    A = [list(f) + list(b) for f, b in zip(M, B)]
    for i in range(n):
        k = max(range(i, n), key=lambda r: abs(A[r][i]))
        if not isfinite(A[k][i]) or abs(A[k][i]) < 1e-13:
            return None
        A[i], A[k] = A[k], A[i]
        d = A[i][i]
        A[i] = [v / d for v in A[i]]
        for r in range(n):
            if r != i and A[r][i]:
                q = A[r][i]
                A[r] = [a - q * b for a, b in zip(A[r], A[i])]
    return [f[n:] for f in A]


def _lineal(columnas: list[list[float]], y: list[float], w: list[float]) -> list[float] | None:
    """Σ w·(y − Σ c·col)² mínimo, con las columnas a la misma escala y un repaso con el residuo."""
    esc = [sqrt(fsum(k * v * v for k, v in zip(w, c))) for c in columnas]
    if not all(isfinite(e) and e > 0 for e in esc):
        return None
    C = [[v / e for v in c] for c, e in zip(columnas, esc)]
    M = [[fsum(k * a * b for k, a, b in zip(w, p, q)) for q in C] for p in C]
    total = [0.0] * len(C)
    resto = y
    for _ in range(3):
        s = _resuelve(M, [[fsum(k * a * b for k, a, b in zip(w, p, resto))] for p in C])
        if s is None:
            return None
        total = [t + v[0] for t, v in zip(total, s)]
        resto = [v - fsum(t * c[i] for t, c in zip(total, C)) for i, v in enumerate(y)]
    return [t / e for t, e in zip(total, esc)]


def _suma(ley: Ley, p: Sequence[float], P: list[Punto], w: list[float]) -> float:
    try:
        s = fsum(k * (y - ley.f(p, x)) ** 2 for (x, y), k in zip(P, w))
    except (OverflowError, ValueError, ZeroDivisionError):
        return inf
    return s if isfinite(s) else inf


def _con_forma(ley: Ley, g: tuple[float, ...], P: list[Punto], w: list[float]) -> tuple[float, tuple[float, ...]] | None:
    if not ley.coefs:
        return _suma(ley, g, P, w), g
    try:
        filas = [ley.base(g, x) for x, _y in P]
        y = [q[1] - (ley.extra(g, q[0]) if ley.extra else 0.0) for q in P]
    except (OverflowError, ValueError, ZeroDivisionError):
        return None
    if not all(isfinite(v) for f in filas for v in f):
        return None
    c = _lineal([list(f) for f in zip(*filas)], y, w)
    return None if c is None else (_suma(ley, (*c, *g), P, w), (*c, *g))


def _jacobiano(ley: Ley, p: Sequence[float], P: list[Punto]) -> list[list[float]] | None:
    """Derivadas respecto a cada parámetro, por columnas. Los coeficientes, exactas; la forma, con cuatro puntos."""
    n, g = ley.coefs, tuple(p[ley.coefs:])
    try:
        J = [list(c) for c in zip(*(ley.base(g, x) for x, _y in P))] if n else []
        for i in range(n, len(p)):
            h = 1e-3 * (abs(p[i]) or 1.0)

            def en(k: float) -> list[float]:
                q = [*p[:i], p[i] + k * h, *p[i + 1:]]
                return [ley.f(q, x) for x, _y in P]
            a, b, c, d = en(-2), en(-1), en(1), en(2)
            J.append([(s - 8 * t + 8 * u - v) / (12 * h) for s, t, u, v in zip(a, b, c, d)])
    except (OverflowError, ValueError, ZeroDivisionError):
        return None
    return J if all(isfinite(v) for c in J for v in c) else None


def _afina(ley: Ley, p: tuple[float, ...], P: list[Punto], w: list[float], vueltas: int = 100) -> tuple[float, tuple[float, ...]]:
    """Levenberg-Marquardt."""
    s, lam = _suma(ley, p, P, w), 1e-3
    for _ in range(vueltas):
        J = _jacobiano(ley, p, P)
        if J is None or s == 0:
            break
        r = [y - ley.f(p, x) for x, y in P]
        esc = [sqrt(fsum(k * v * v for k, v in zip(w, c))) or 1.0 for c in J]
        C = [[v / e for v in c] for c, e in zip(J, esc)]
        M = [[fsum(k * a * b for k, a, b in zip(w, u, v)) for v in C] for u in C]
        b = [[fsum(k * a * q for k, a, q in zip(w, u, r))] for u in C]
        antes = s
        while lam < 1e12:
            d = _resuelve([[v * (1 + lam) if i == j else v for j, v in enumerate(f)] for i, f in enumerate(M)], b)
            q = tuple(v + t[0] / e for v, t, e in zip(p, d, esc)) if d else p
            t = _suma(ley, q, P, w)
            if t <= s and q != p:
                p, s, lam = q, t, max(lam / 10, 1e-15)
                break
            lam *= 10
        else:
            break
        if antes - s <= 1e-15 * antes and lam < 1e-9:
            break
    return s, p


def _busca(ley: Ley, P: list[Punto], w: list[float], cerca: tuple[float, ...] | None) -> tuple[float, tuple[float, ...]] | None:
    X, Y = [q[0] for q in P], [q[1] for q in P]
    formas = [cerca[ley.coefs:]] if cerca else ley.forma(X, Y)
    muestra = P if len(P) <= 240 else P[:: len(P) // 200]
    wm = w if len(P) <= 240 else w[:: len(P) // 200]
    hechas = sorted((r for g in formas if (r := _con_forma(ley, tuple(g), muestra, wm)) and isfinite(r[0])), key=lambda r: r[0])
    mejor = None
    sin_forma = not formas or not formas[0]
    for _s, p in hechas[:1 if sin_forma else 4]:
        fin = _con_forma(ley, p[ley.coefs:], P, w) if sin_forma else _afina(ley, p, P, w)
        if fin and isfinite(fin[0]) and (mejor is None or fin[0] < mejor[0]):
            mejor = fin
    return mejor


def ajustar(ley_id: str, P: Sequence[Punto], uy: Sequence[float] | None = None, ux: Sequence[float] | None = None) -> Ajustada | None:
    """La ley que mejor pasa por las medidas, o None si con ellas no se puede determinar."""
    ley = LEYES.get(ley_id)
    if ley is None:
        raise error("BAD_INPUT", f"ley no soportada: {ley_id!r}")
    P = [(float(x), float(y)) for x, y in P]
    if not all(isfinite(v) for q in P for v in q):
        raise error("BAD_INPUT", "hay medidas que no son números finitos")
    dados = bool(uy and any(uy)) or bool(ux and any(ux))
    if dados and any(v < 0 for v in (*(uy or ()), *(ux or ()))):
        raise error("BAD_INPUT", "un error de medida no puede ser negativo")
    sy, sx = list(uy or [0.0] * len(P)), list(ux or [0.0] * len(P))
    if dados and any(not a and not b for a, b in zip(sy, sx)):
        raise error("BAD_INPUT", "hay medidas sin error y otras con él: pon el error de todas o de ninguna")
    alto = max((abs(y) for _x, y in P), default=0.0)
    if len({x for x, _y in P}) < 2 or alto == 0:
        return None
    # con el error solo en x, la primera vuelta va sin pesos: aún no hay pendiente
    w = [1 / v ** 2 for v in sy] if dados and all(sy) else [1 / alto ** 2] * len(P)
    hallado = _busca(ley, P, w, None)
    if hallado is None:
        return None
    if any(sx):
        for _ in range(30):
            p = hallado[1]
            h = 1e-5 * (_ancho([q[0] for q in P]))
            try:
                pend = [(ley.f(p, x + h) - ley.f(p, x - h)) / (2 * h) for x, _y in P]
            except (OverflowError, ValueError, ZeroDivisionError):
                return None
            var = [a * a + (m * b) ** 2 for a, b, m in zip(sy, sx, pend)]
            if not all(isfinite(v) and v > 0 for v in var):
                return None                                 # donde la ley es plana, un error solo en x no pesa nada
            w = [1 / v for v in var]
            nuevo = _busca(ley, P, w, p)
            if nuevo is None:
                return None
            quieto = all(abs(a - b) <= 1e-10 * abs(b) for a, b in zip(nuevo[1], p))
            hallado = nuevo
            if quieto:
                break
    s, p = hallado
    n, k = len(P), len(p)
    nu = n - k
    if nu < 0 or len({x for x, _y in P}) < k:
        return None
    J = _jacobiano(ley, p, P)
    if J is None:
        return None
    esc = [sqrt(fsum(q * v * v for q, v in zip(w, c))) for c in J]
    if not all(esc):
        return None
    C = [[v / e for v in c] for c, e in zip(J, esc)]
    inversa = _resuelve([[fsum(q * a * b for q, a, b in zip(w, u, v)) for v in C] for u in C], [[float(i == j) for j in range(k)] for i in range(k)])
    if inversa is None:
        return None
    factor = 1.0 if dados else (s / nu if nu else 0.0)
    cov = tuple(tuple(factor * v / (esc[i] * esc[j]) for j, v in enumerate(f)) for i, f in enumerate(inversa))
    r = tuple(y - ley.f(p, x) for x, y in P)
    sse = fsum(v * v for v in r)
    media = fsum(y for _x, y in P) / n
    sst = fsum((y - media) ** 2 for _x, y in P)
    tipica = sqrt(s / nu) if nu and s else 0.0
    normales = tuple(v * sqrt(q) / (1.0 if dados else tipica or 1.0) for v, q in zip(r, w))
    piso = n * (1e-15) ** 2
    bic = (s if dados else n * log(max(s / n, piso))) + k * log(n)
    return Ajustada(ley_id, p, cov, s, nu, sqrt(sse / nu) if nu else 0.0, 1 - sse / sst if sst else 0.0, bic, dados, r, normales)


def valor(a: Ajustada, x: float) -> float:
    return LEYES[a.ley].f(a.p, x)


def derivado(a: Ajustada, g: Callable[[Sequence[float]], float]) -> tuple[float, float]:
    """Una magnitud que sale de los parámetros, con su error: u² = ∇g·cov·∇g."""
    v = g(a.p)
    grad = []
    for i, q in enumerate(a.p):
        h = 1e-5 * abs(q) or a.u(i) * 1e-3 or 1e-9
        grad.append((g([*a.p[:i], q + h, *a.p[i + 1:]]) - g([*a.p[:i], q - h, *a.p[i + 1:]])) / (2 * h))
    return v, sqrt(max(fsum(grad[i] * grad[j] * a.cov[i][j] for i in range(len(grad)) for j in range(len(grad))), 0.0))


def probabilidad(ji2: float, grados: int) -> float:
    """P(χ² ≥ ji2): lo raro que sería un ajuste así de malo si la ley y los errores son correctos."""
    a, x = grados / 2, ji2 / 2
    if x <= 0 or a <= 0:
        return 1.0
    cabeza = exp(-x + a * log(x) - lgamma(a))
    if x < a + 1:
        t = s = 1 / a
        n = a
        while abs(t) > 1e-16 * abs(s):
            n += 1
            t *= x / n
            s += t
        return max(0.0, 1 - s * cabeza)
    b = x + 1 - a
    c, d = 1e300, 1 / b
    h = d
    for i in range(1, 10_000):
        an = -i * (i - a)
        b += 2
        d = 1 / (an * d + b or 1e-300)
        c = b + an / c or 1e-300
        h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return cabeza * h


def rachas(r: Sequence[float]) -> float:
    """Prueba de rachas: probabilidad de que los residuos cambien de signo tan pocas veces por azar. 1 si hay menos de ocho."""
    s = [v > 0 for v in r if v]
    mas, menos = sum(s), len(s) - sum(s)
    if len(s) < 8 or min(mas, menos) < 2:
        return 1.0
    n = mas + menos
    cuantas = 1 + sum(a != b for a, b in zip(s, s[1:]))
    media = 1 + 2 * mas * menos / n
    var = (media - 1) * (media - 2) / (n - 1)
    return erfc(-(cuantas + 0.5 - media) / sqrt(2 * var)) / 2 if var > 0 else 1.0


__all__ = ["Ajustada", "LEYES", "Ley", "ajustar", "derivado", "probabilidad", "rachas", "valor"]
