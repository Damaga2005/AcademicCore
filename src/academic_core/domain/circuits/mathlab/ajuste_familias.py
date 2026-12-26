# SPDX-License-Identifier: MIT
"""Qué función describe unos puntos: se ajustan familias conocidas por mínimos cuadrados y se ordenan por BIC.

Las polinómicas salen de las ecuaciones normales en fracciones. Las demás parten de una estimación (linealizando, o probando el
parámetro que no es lineal) y se afinan sobre los propios datos con Levenberg-Marquardt, no sobre su logaritmo. Los coeficientes se
escriben con las cifras que hacen falta para no perder ajuste, y R² y el error se miden con la función escrita.

Que una familia salga la primera dice que es la que mejor explica estos puntos con pocos parámetros; no demuestra que sea la ley.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from math import atan2, ceil, cos, degrees, exp, floor, hypot, inf, isfinite, log, log10, pi, sin, sqrt
from typing import Callable

MAX_PUNTOS = 600                                            # con más, el ajuste usa una muestra repartida
_EXP_MAX = 60.0

Punto = tuple[float, float]
Modelo = Callable[[tuple, float], float]


@dataclass(frozen=True)
class Ajuste:
    familia: str
    expr: str                                               # en la sintaxis del motor, con la variable x
    p: tuple[float, ...]
    modelo: Modelo = field(repr=False, compare=False)
    r2: float = 0.0
    rms: float = 0.0
    peor: float = 0.0
    bic: float = 0.0

    @property
    def k(self) -> int:
        return len(self.p)

    def f(self, x: float) -> float:
        """El valor en x, o NaN donde no está definida."""
        try:
            v = self.modelo(self.p, x)
        except (ValueError, ZeroDivisionError, OverflowError):
            return float("nan")
        return v if isinstance(v, float) and isfinite(v) else float("nan")


# --- escribir números

def _texto(v: float) -> str:
    if v == 0:
        return "0"
    plano = format(Decimal(repr(v)), "f")
    if "." in plano:
        plano = plano.rstrip("0").rstrip(".")
    if len(plano.lstrip("-").replace(".", "").strip("0")) + 6 >= len(plano) or len(plano) <= 8:
        return plano
    e = floor(log10(abs(v)))
    cabeza = _texto(_cifras(v / 10**e, 12))
    return {"1": "", "-1": "-"}.get(cabeza, cabeza + "*") + f"10^({e})"


def _cifras(v: float, n: int) -> float:
    return float(f"{v:.{n - 1}e}") if v else 0.0


def _suma(terminos: list[tuple[float, str]]) -> str:
    """«2*x^2-3*x+1»: quita ceros y unos."""
    out = ""
    for c, s in terminos:
        if c == 0:
            continue
        a = _texto(abs(c))
        cuerpo = a if not s else s if a == "1" else f"{a}*{s}"
        out += ("-" if c < 0 else "+" if out else "") + cuerpo
    return out or "0"


def _pi(v: float) -> str:
    """Un múltiplo sencillo de π, o vacío."""
    q = Fraction(v / pi).limit_denominator(12)
    if q == 0 or (abs(q.numerator) > 24 and q.denominator > 1) or abs(float(q) * pi - v) > 1e-9 * abs(v):
        return ""
    n, d = q.numerator, q.denominator
    return ("-" if n < 0 else "") + ("" if abs(n) == 1 else f"{abs(n)}*") + "pi" + ("" if d == 1 else f"/{d}")


def _base(b: float) -> int:
    """n si e^b es un entero pequeño o su inverso (2^x, 10^(-x)); si no, 0."""
    n = round(_e(min(abs(b), 20.0)))
    return n if 2 <= n <= 1000 and abs(log(n) - abs(b)) < 1e-12 else 0


def _por_x(c: float, menos: float = 0.0) -> str:
    """«c*x» o «c*(x-m)», con π si lo es."""
    dentro = "x" if menos == 0 else f"({_suma([(1.0, 'x'), (-menos, '')])})"
    a = _pi(c) or _texto(c)
    return dentro if a == "1" else f"-{dentro}" if a == "-1" else f"{a}*{dentro}"


# --- mínimos cuadrados

def _resuelve(M: list[list], b: list) -> list | None:
    """Gauss con pivote; sirve igual con fracciones que con reales."""
    n = len(b)
    A = [list(f) + [v] for f, v in zip(M, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda i: abs(A[i][c]))
        if A[p][c] == 0:
            return None
        A[c], A[p] = A[p], A[c]
        for i in range(n):
            if i != c and A[i][c] != 0:
                q = A[i][c] / A[c][c]
                A[i] = [u - q * v for u, v in zip(A[i], A[c])]
    return [A[i][n] / A[i][i] for i in range(n)]


def _normales(columnas: list[list[float]], y: list[float]) -> list[float] | None:
    """Coeficientes de una combinación lineal de columnas, con las columnas a la misma escala."""
    esc = [sqrt(sum(v * v for v in c)) for c in columnas]
    if not all(isfinite(s) and s > 0 for s in esc):
        return None
    N = [[v / s for v in c] for c, s in zip(columnas, esc)]
    M = [[sum(a * b for a, b in zip(u, v)) for v in N] for u in N]
    for i in range(len(M)):
        M[i][i] += 1e-13
    c = _resuelve(M, [sum(a * b for a, b in zip(u, y)) for u in N])
    return None if c is None or not all(isfinite(v) for v in c) else [v / s for v, s in zip(c, esc)]


def _polinomio(X: list[float], Y: list[float], grado: int) -> tuple[float, ...] | None:
    fx, fy = [Fraction(repr(v)) for v in X], [Fraction(repr(v)) for v in Y]
    pot = [[x**j for x in fx] for j in range(2 * grado + 1)]
    S = [sum(p) for p in pot]
    c = _resuelve([[S[2 * grado - i - j] for j in range(grado + 1)] for i in range(grado + 1)],
                  [sum(p * y for p, y in zip(pot[grado - i], fy)) for i in range(grado + 1)])
    return None if c is None else tuple(float(v) for v in c)


def _sse(m: Modelo, p: tuple, P: list[Punto]) -> float:
    s = 0.0
    try:
        for x, y in P:
            d = m(p, x) - y
            s += d * d
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        return inf
    return s if isfinite(s) else inf


def _afina(m: Modelo, p: tuple, P: list[Punto], vueltas: int = 60) -> tuple[float, ...]:
    """Levenberg-Marquardt con derivadas numéricas."""
    p, mejor, lam = tuple(map(float, p)), _sse(m, p, P), 1e-3
    if not isfinite(mejor):
        return p
    k = len(p)
    for _ in range(vueltas):
        h = [1e-6 * max(abs(v), 1e-6) for v in p]
        try:
            r = [y - m(p, x) for x, y in P]
            J = [[(m((*p[:j], p[j] + h[j], *p[j + 1:]), x) - m((*p[:j], p[j] - h[j], *p[j + 1:]), x)) / (2 * h[j]) for j in range(k)] for x, _y in P]
        except (ValueError, ZeroDivisionError, OverflowError):
            break
        A = [[sum(f[i] * f[j] for f in J) for j in range(k)] for i in range(k)]
        g = [sum(f[i] * e for f, e in zip(J, r)) for i in range(k)]
        antes = mejor
        for _intento in range(12):
            d = _resuelve([[A[i][j] + (lam * A[i][i] + 1e-300 if i == j else 0) for j in range(k)] for i in range(k)], g)
            q = tuple(a + b for a, b in zip(p, d)) if d else p
            s = _sse(m, q, P) if d and all(map(isfinite, q)) else inf
            if s < mejor:
                p, mejor, lam = q, s, max(lam / 5, 1e-12)
                break
            lam *= 5
        else:
            break
        if antes - mejor <= 1e-13 * antes:
            break
    return p


# --- las familias: cada una devuelve sus parámetros de partida

def _e(u: float) -> float:
    if u > _EXP_MAX * 10:
        raise OverflowError
    return exp(u)


def _m_poli(p, x):
    v = 0.0
    for c in p:
        v = v * x + c
    return v


def _m_exp(p, x):
    return p[0] * _e(p[1] * x)


def _m_exp_nivel(p, x):
    return p[0] * _e(p[1] * x) + p[2]


def _m_log(p, x):
    return p[0] * log(x) + p[1]


def _m_potencia(p, x):
    if x == 0 and p[1] > 0:
        return 0.0
    if x <= 0:
        raise ValueError
    return p[0] * x ** p[1]


def _m_inversa(p, x):
    return p[0] / x + p[1]


def _m_hiperbola(p, x):
    return p[0] / (x - p[1]) + p[2]


def _m_seno(p, x):
    return p[0] * sin(p[1] * x + p[2]) + p[3]


def _m_amortiguada(p, x):
    return p[0] * _e(-p[1] * x) * sin(p[2] * x + p[3]) + p[4]


def _m_logistica(p, x):
    return p[0] / (1 + _e(-p[1] * (x - p[2])))


def _m_gauss(p, x):
    return p[0] * _e(-((x - p[1]) ** 2) / (2 * p[2] ** 2))


def _barre(P: list[Punto], candidatos: list, columnas: Callable) -> tuple | None:
    """El parámetro no lineal que da menos error, con los lineales resueltos en cada uno."""
    y, mejor = [q[1] for q in P], None
    for w in candidatos:
        try:
            C = columnas(w)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        c = _normales(C, y)
        if c is None:
            continue
        s = sum((sum(a * b[i] for a, b in zip(c, C)) - v) ** 2 for i, v in enumerate(y))
        if mejor is None or s < mejor[0]:
            mejor = (s, w, c)
    return mejor


def _onda(P: list[Punto], amort: list[float]) -> tuple | None:
    X = [x for x, _y in P]
    ancho, n = max(X) - min(X), len(set(X))
    a, b = pi / ancho, pi * (n - 1) / ancho
    pasos = min(400, 60 + 6 * n)
    w = [a + (b - a) * i / pasos for i in range(pasos + 1)]
    x0 = min(X)

    def cols(q):
        d, v = q
        env = [exp(-d * (x - x0)) for x in X]
        return [[e * sin(v * x) for e, x in zip(env, X)], [e * cos(v * x) for e, x in zip(env, X)], [1.0] * len(X)]
    alcance = max(y for _x, y in P) - min(y for _x, y in P)
    y, mejor = [q[1] for q in P], None
    for d in amort:
        for v in w:
            C = cols((d, v))
            c = _normales(C, y)
            if c is None or hypot(c[0], c[1]) > 4 * alcance:
                continue
            s = sum((sum(p * q[i] for p, q in zip(c, C)) - t) ** 2 for i, t in enumerate(y))
            if mejor is None or s < mejor[0]:
                mejor = (s, d, v, c, x0)
    return mejor


def _vuelta(a: float, fase: float) -> tuple[float, float]:
    """Amplitud positiva y fase en (−π, π]."""
    if a < 0:
        a, fase = -a, fase + pi
    fase = fase - 2 * pi * ceil((fase - pi) / (2 * pi) - 1e-12)
    return a, 0.0 if abs(fase) < 1e-12 else fase


def _partidas(P: list[Punto]) -> list[tuple[str, Modelo, tuple]]:
    X, Y = [p[0] for p in P], [p[1] for p in P]
    n, distintos = len(P), len(set(X))
    out: list[tuple[str, Modelo, tuple]] = []
    if max(Y) == min(Y):
        return [("Constante", _m_poli, (Y[0],))]
    for g, nombre in ((1, "Lineal"), (2, "Cuadrática"), (3, "Cúbica")):
        if distintos > g and (c := _polinomio(X, Y, g)):
            out.append((nombre, _m_poli, c))
    ancho, lo, hi = max(X) - min(X), min(X), max(X)
    signo = 1 if min(Y) > 0 else -1 if max(Y) < 0 else 0
    # un cero al final de una campana o de una descarga no la descarta: para estimar bastan los puntos con altura
    mayor = max(map(abs, Y))
    altos = [(x, y) for x, y in P if abs(y) > 0.02 * mayor]
    if not signo and len({x for x, _y in altos}) >= 3 and len({y > 0 for _x, y in altos}) == 1:
        signo = 1 if altos[0][1] > 0 else -1
    else:
        altos = P

    def afinada(nombre, m, p):
        if n > len(p) and distintos > len(p):
            out.append((nombre, m, _afina(m, p, P)))
    if signo:
        XA, YA = [p[0] for p in altos], [p[1] for p in altos]
        L = [log(signo * y) for y in YA]
        pesos = [y * y for y in YA]                          # el error de ln y es el de y partido por y

        def pesada(cols):
            raiz = [sqrt(p) for p in pesos]
            return _normales([[r * v for r, v in zip(raiz, c)] for c in cols], [r * v for r, v in zip(raiz, L)])
        uno = [1.0] * len(altos)
        if (c := pesada([XA, uno])) and abs(c[1]) < 300 and c[0] * ancho:
            afinada("Exponencial", _m_exp, (signo * exp(c[1]), c[0]))
        if lo > 0 and (c := pesada([[log(x) for x in XA], uno])) and abs(c[1]) < 300:
            afinada("Potencia", _m_potencia, (signo * exp(c[1]), c[0]))
        if distintos > 3 and (c := pesada([[(x - lo) ** 2 for x in XA], [x - lo for x in XA], uno])) and c[0] < 0:
            m, s = -c[1] / (2 * c[0]), sqrt(-1 / (2 * c[0]))
            if lo - ancho < lo + m < hi + ancho and abs(c[2] + m * m / (2 * s * s)) < 300:
                afinada("Campana de Gauss", _m_gauss, (signo * exp(c[2] + m * m / (2 * s * s)), lo + m, s))
        if distintos > 3:
            mejor = None
            for t in (1.02, 1.1, 1.3, 1.8, 3.0, 8.0):
                techo = t * max(abs(y) for y in YA)
                z = [log(abs(y) / (techo - abs(y))) for y in YA]
                q = [abs(y) * (techo - abs(y)) for y in YA]
                c = _normales([[a * x for a, x in zip(q, XA)], q], [a * b for a, b in zip(q, z)])
                if c and c[0]:
                    p = _afina(_m_logistica, (signo * techo, c[0], -c[1] / c[0]), P, 30)
                    s = _sse(_m_logistica, p, P)
                    if isfinite(s) and (mejor is None or s < mejor[0]):
                        mejor = (s, p)
            if mejor:
                afinada("Logística", _m_logistica, mejor[1])
    if distintos > 3:
        b = [s * v / ancho for s in (1, -1) for v in (0.1, 0.3, 0.6, 1, 1.5, 2, 3, 4, 6, 8, 12, 18, 28, 45)]
        if m := _barre(P, b, lambda w: [[exp(w * (x - (hi if w > 0 else lo))) for x in X], [1.0] * n]):
            _s, w, c = m
            if abs(w * (hi if w > 0 else lo)) < 300:
                afinada("Exponencial con nivel", _m_exp_nivel, (c[0] * exp(-w * (hi if w > 0 else lo)), w, c[1]))
        polos = [lo - ancho * v for v in (0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3)] + [hi + ancho * v for v in (0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3)]
        S = sorted(set(X))
        polos += [(a + b) / 2 for a, b in zip(S, S[1:])][:: max(1, len(S) // 60)]
        if m := _barre(P, polos, lambda w: [[1 / (x - w) for x in X], [1.0] * n]):
            afinada("Hipérbola", _m_hiperbola, (m[2][0], m[1], m[2][1]))
    if all(X) and n > 2 and (c := _normales([[1 / x for x in X], [1.0] * n], Y)):
        out.append(("Inversa", _m_inversa, tuple(c)))
    if lo > 0 and n > 2 and (c := _normales([[log(x) for x in X], [1.0] * n], Y)):
        out.append(("Logarítmica", _m_log, tuple(c)))
    if distintos >= 6:
        muestra = P[:: max(1, len(P) // 200)]
        if m := _onda(muestra, [0.0]):
            _s, _d, w, c, _x0 = m
            afinada("Senoidal", _m_seno, (hypot(c[0], c[1]), w, atan2(c[1], c[0]), c[2]))
        if distintos >= 8 and (m := _onda(P[:: max(1, len(P) // 80)], [v / ancho for v in (0.7, 1.5, 3, 6)])):
            _s, d, w, c, x0 = m
            if abs(d * x0) < 300:
                afinada("Senoidal amortiguada", _m_amortiguada, (hypot(c[0], c[1]) * exp(d * x0), d, w, atan2(c[1], c[0]), c[2]))
    return out


def _escribe(nombre: str, p: tuple) -> str:
    if nombre in ("Constante", "Lineal", "Cuadrática", "Cúbica"):
        n = len(p) - 1
        return _suma([(c, "" if n == i else "x" if n - i == 1 else f"x^{n - i}") for i, c in enumerate(p)])
    if nombre == "Exponencial":
        base = _base(p[1])
        return _suma([(p[0], f"exp({_por_x(p[1])})" if not base else f"{base}^x" if p[1] > 0 else f"{base}^(-x)")])
    if nombre == "Exponencial con nivel":
        return _suma([(p[0], f"exp({_por_x(p[1])})"), (p[2], "")])
    if nombre == "Logarítmica":
        return _suma([(p[0], "ln(x)"), (p[1], "")])
    if nombre == "Potencia":
        return _suma([(p[0], "sqrt(x)" if p[1] == 0.5 else "x" if p[1] == 1 else f"x^({_texto(p[1])})" if p[1] < 0 or p[1] % 1 else f"x^{_texto(p[1])}")])
    if nombre in ("Inversa", "Hipérbola"):
        polo, nivel = (0.0, p[1]) if nombre == "Inversa" else (p[1], p[2])
        abajo = "x" if polo == 0 else f"({_suma([(1.0, 'x'), (-polo, '')])})"
        cola = _suma([(nivel, "")]) if nivel else ""
        return f"{_texto(p[0])}/{abajo}" + ("" if not cola else cola if cola[0] == "-" else "+" + cola)
    if nombre in ("Senoidal", "Senoidal amortiguada"):
        a, w, fase, nivel = p if nombre == "Senoidal" else (p[0], *p[2:])
        f = _pi(fase) or _texto(fase)
        arg = _por_x(w) + ("" if fase == 0 else f if f[0] == "-" else "+" + f)
        s = f"sin({arg})" if nombre == "Senoidal" or p[1] == 0 else f"exp({_por_x(-p[1])})*sin({arg})"
        return _suma([(a, s), (nivel, "")])
    if nombre == "Logística":
        return f"{_texto(p[0])}/(1+exp({_por_x(-p[1], p[2])}))"
    ancho = 2 * p[2] ** 2
    dentro = "x^2" if p[1] == 0 else f"({_suma([(1.0, 'x'), (-p[1], '')])})^2"
    return _suma([(p[0], f"exp(-{dentro}/{_texto(_cifras(ancho, 10))})")])


def _redondea(nombre: str, m: Modelo, p: tuple, P: list[Punto], suelo: float) -> tuple:
    """Las cifras justas: quitar una más empeoraría el ajuste a ojos de los datos."""
    s0 = _sse(m, p, P)
    # mover un coeficiente dos veces su error típico, o menos de lo que pueden fallar los datos, no se nota
    tope = s0 + 4 * s0 / len(P) + len(P) * suelo**2
    for d in range(1, 16):
        q = tuple(_cifras(v, d) for v in p)
        if _sse(m, q, P) <= tope:
            break
    else:
        return p
    onda = {"Senoidal": (1, 2), "Senoidal amortiguada": (2, 3)}.get(nombre, ())
    for i in range(len(q)):
        opciones = [0.0] if i or nombre in ("Lineal", "Cuadrática", "Cúbica") else []
        opciones += [_cifras(p[i], j) for j in range(1, min(d, 3))]
        if i in onda:
            opciones += [float(Fraction(round(p[i] / pi * n), n)) * pi for n in (1, 2, 3, 4, 6)]
        if nombre == "Exponencial" and i == 1 and 0.6 < abs(p[1]) < 7:
            opciones.append((1 if p[1] > 0 else -1) * log(round(exp(abs(p[1])))))
        opciones += [_cifras(p[i], j) for j in range(3, d)]
        for v in opciones:
            otra = (*q[:i], v, *q[i + 1:])
            if _sse(m, otra, P) <= tope and not (i == 0 and v == 0 and len(q) == 1):
                q = otra
                break
    return q


def _sirve(nombre: str, p: tuple, X: list[float]) -> bool:
    """Fuera lo degenerado: una familia que se ha quedado en otra más simple o que no cabe en los datos."""
    ancho = max(X) - min(X)
    if not all(map(isfinite, p)):
        return False
    if nombre in ("Lineal", "Cuadrática", "Cúbica", "Constante"):
        return p[0] != 0 or nombre == "Constante"
    if p[0] == 0:
        return False
    if nombre in ("Exponencial", "Potencia", "Logística"):
        return p[1] != 0
    if nombre == "Exponencial con nivel":
        return p[1] != 0 and p[2] != 0 and abs(p[1]) * ancho > 0.05
    if nombre == "Hipérbola":
        return p[1] != 0 and min(X) - 5 * ancho < p[1] < max(X) + 5 * ancho and p[1] not in X
    if nombre == "Senoidal":
        return p[1] * ancho > 0.9 * pi
    if nombre == "Senoidal amortiguada":
        return p[2] * ancho > 1.5 * pi and p[1] > 0
    return len(p) < 3 or p[2] != 0


def ajusta(puntos: list[Punto], suelo: float = 0.0) -> list[Ajuste]:
    """Las familias que caben, la más probable primero. ``suelo``: lo que puede fallar cada y por cómo se ha leído (redondeo, píxel, pulso)."""
    P = sorted((float(x), float(y)) for x, y in puntos if isfinite(x) and isfinite(y))
    if len({x for x, _y in P}) < 3:
        return []
    if len(P) > MAX_PUNTOS:
        P = [P[round(i * (len(P) - 1) / (MAX_PUNTOS - 1))] for i in range(MAX_PUNTOS)]
    X, Y = [p[0] for p in P], [p[1] for p in P]
    n, media = len(P), sum(Y) / len(P)
    alcance = max(Y) - min(Y)
    suelo = max(suelo, 1e-9 * (alcance or abs(media) or 1.0))
    sst = sum((y - media) ** 2 for y in Y)
    out: list[Ajuste] = []
    for nombre, m, p in _partidas(P):
        q = _redondea(nombre, m, p, P, suelo)
        if nombre in ("Senoidal", "Senoidal amortiguada"):
            i = 1 if nombre == "Senoidal" else 2
            a, fase = _vuelta(q[0], q[i + 1])
            if q[i] < 0:
                a, fase = _vuelta(-a, -fase)
                q = (*q[:i], -q[i], *q[i + 1:])
            q = (a, *q[1:i + 1], fase if fase == q[i + 1] or _pi(fase) else _cifras(fase, 6), *q[i + 2:])
        if nombre == "Campana de Gauss":
            q = (q[0], q[1], abs(q[2]))
        if nombre == "Logística" and abs(q[0]) > 5 * max(map(abs, Y)):
            continue                                        # un tope tan lejos no se ve en los datos: es una exponencial
        if not _sirve(nombre, q, X):
            continue
        s = _sse(m, q, P)
        if not isfinite(s):
            continue
        peor = max(abs(m(q, x) - y) for x, y in P)
        out.append(Ajuste(nombre, _escribe(nombre, q), q, m, 1 - s / sst if sst else 1.0, sqrt(s / n), peor, n * log(s / n + suelo**2) + len(q) * log(n)))
    distintos = len(set(X))
    mejor = min((a.bic for a in out if a.k < distintos), default=0.0)
    # las que pasan por todos por fuerza, al final; y con un BIC casi igual, la que tiene menos coeficientes
    out.sort(key=lambda a: (a.k >= distintos, a.bic > mejor + 3, a.k if a.bic <= mejor + 3 else 0, a.bic))
    vistas: dict[str, Ajuste] = {}
    for a in sorted(out, key=lambda a: a.k):
        vistas.setdefault(a.expr, a)
    return [a for a in out if vistas[a.expr] is a]


# --- lo que dice la función

def _cruces(g: Callable[[float], float], a: float, b: float, pasos: int = 800) -> list[float]:
    """Dónde cambia de signo sin saltar: una asíntota vertical no es un cero."""
    out: list[float] = []
    xs = [a + (b - a) * i / pasos for i in range(pasos + 1)]
    v = [g(x) for x in xs]
    escala = max((abs(q) for q in v if q == q), default=0.0) or 1.0
    for i, (x, y) in enumerate(zip(xs, v)):
        if y == 0:
            out.append(x)
        elif i and v[i - 1] * y < 0:
            l, r, sl = xs[i - 1], x, v[i - 1]
            for _ in range(80):
                m = (l + r) / 2
                gm = g(m)
                if gm != gm:
                    break
                if sl * gm <= 0:
                    r = m
                else:
                    l, sl = m, gm
            else:
                if abs(g((l + r) / 2)) < 1e-6 * escala:
                    out.append((l + r) / 2)
    return out


@dataclass(frozen=True)
class Rasgos:
    desde: float
    hasta: float
    ceros: tuple[float, ...]
    extremos: tuple[tuple[float, float, bool], ...]         # (x, y, es máximo)
    crece: bool | None                                      # None si hay extremos o no es monótona
    corte: float | None                                     # f(0)
    asintotas: tuple[tuple[str, float], ...]                # ("horizontal" | "vertical", dónde)


def rasgos(a: Ajuste, desde: float, hasta: float) -> Rasgos:
    """Ceros y extremos de la función escrita entre dos x."""
    h = (hasta - desde) * 1e-5

    def d(x):
        return (a.f(x + h) - a.f(x - h)) / (2 * h)
    ext = []
    for x in _cruces(d, desde, hasta) if a.familia != "Constante" else ():
        m = a.f(x)
        w = (hasta - desde) * 1e-3
        ladoi, ladod = a.f(x - w), a.f(x + w)
        if (ladoi < m) == (ladod < m) and ladoi != m:
            ext.append((x, m, ladoi < m))
    vals = [d(desde + (hasta - desde) * (i + 0.5) / 200) for i in range(200)]
    vals = [v for v in vals if v == v]
    crece = None if ext or not vals or a.familia == "Constante" else True if min(vals) >= 0 else False if max(vals) <= 0 else None
    asin: list[tuple[str, float]] = []
    p = a.p
    if a.familia == "Exponencial":
        asin = [("horizontal", 0.0)]
    elif a.familia == "Exponencial con nivel":
        asin = [("horizontal", p[2])]
    elif a.familia == "Senoidal amortiguada":
        asin = [("horizontal", p[4])]
    elif a.familia == "Campana de Gauss":
        asin = [("horizontal", 0.0)]
    elif a.familia == "Logística":
        asin = [("horizontal", 0.0), ("horizontal", p[0])]
    elif a.familia == "Logarítmica":
        asin = [("vertical", 0.0)]
    elif a.familia == "Inversa":
        asin = [("vertical", 0.0), ("horizontal", p[1])]
    elif a.familia == "Hipérbola":
        asin = [("vertical", p[1]), ("horizontal", p[2])]
    elif a.familia == "Potencia" and p[1] < 0:
        asin = [("vertical", 0.0), ("horizontal", 0.0)]
    cero = a.f(0.0)

    def limpio(v, escala):
        return 0.0 if abs(v) < 1e-9 * escala else v
    ancho, alto = hasta - desde, max((abs(y) for _x, y, _m in ext), default=1.0) or 1.0
    ext = [(limpio(x, ancho), limpio(y, alto), m) for x, y, m in ext]
    return Rasgos(desde, hasta, tuple(limpio(x, ancho) for x in _cruces(a.f, desde, hasta)), tuple(ext), crece, cero if cero == cero else None, tuple(asin))


def parametros(a: Ajuste) -> list[tuple[str, float, str]]:
    """Lo que se suele leer de cada familia: (qué, cuánto, en qué: «x», «y», «y/x», «1/x», «°» o vacío)."""
    p = a.p
    if a.familia == "Lineal":
        return [("Pendiente", p[0], "y/x"), ("Valor en 0", p[1], "y")]
    if a.familia == "Cuadrática":
        x = -p[1] / (2 * p[0])
        return [("Vértice, x", x, "x"), ("Vértice, y", a.f(x), "y")]
    if a.familia == "Cúbica":
        return [("Punto de inflexión, x", -p[1] / (3 * p[0]) + 0.0, "x")]
    if a.familia in ("Exponencial", "Exponencial con nivel"):
        cola = [("Nivel final" if p[1] < 0 else "Nivel de partida", p[2], "y")] if len(p) == 3 else []
        return [("Constante de tiempo", 1 / abs(p[1]), "x"), *([("Se reduce a la mitad cada" if p[1] < 0 else "Se duplica cada", log(2) / abs(p[1]), "x")] if len(p) == 2 else []), ("Valor en 0", a.f(0.0), "y"), *cola]
    if a.familia == "Potencia":
        return [("Exponente", p[1], "")]
    if a.familia == "Logarítmica":
        return [("Sube por década" if p[0] > 0 else "Baja por década", abs(p[0]) * log(10), "y")]
    if a.familia in ("Senoidal", "Senoidal amortiguada"):
        w, fase, nivel = (p[1], p[2], p[3]) if len(p) == 4 else (p[2], p[3], p[4])
        extra = [] if len(p) == 4 else [("Constante de tiempo", 1 / p[1], "x"), ("Amortiguamiento ζ", p[1] / hypot(p[1], w), "")]
        return [("Amplitud", p[0], "y"), ("Periodo", 2 * pi / w, "x"), ("Frecuencia", w / (2 * pi), "1/x"), ("Fase", degrees(fase), "°"), ("Valor medio" if len(p) == 4 else "Nivel final", nivel, "y"), *extra]
    if a.familia == "Logística":
        return [("Tope", p[0], "y"), ("Mitad del tope en", p[2], "x")]
    if a.familia == "Campana de Gauss":
        return [("Centro", p[1], "x"), ("Altura", p[0], "y"), ("Desviación típica", p[2], "x"), ("Anchura a media altura", 2 * sqrt(2 * log(2)) * p[2], "x")]
    return []


def donde_vale(a: Ajuste, y: float, desde: float, hasta: float) -> list[float]:
    """Las x entre dos límites en las que la función vale y."""
    return _cruces(lambda x: a.f(x) - y, desde, hasta)


__all__ = ["Ajuste", "Rasgos", "ajusta", "rasgos", "parametros", "donde_vale", "MAX_PUNTOS"]
