# SPDX-License-Identifier: MIT
"""¿Está acotado {x ∈ ℝⁿ : g₁ ◁ 0, …}? ¿Es vacío, abierto, cerrado? Con polinomios (y |x|) y aritmética exacta; cada «sí» y cada «no» lleva su prueba.

* Acotado: se sacan cotas de cada variable, unas de otras (de y ≤ 4 y x² ≤ y sale |x| ≤ 2…), y todas acaban siendo finitas. Con condiciones de primer
  grado las cotas salen eliminando variables (Fourier y Motzkin), y entonces una cota que falta también prueba que no lo está.
* No acotado: una curva (c₁tᵃ + e₁, c₂tᵇ + e₂, …) que se va al infinito y desde algún t cumple todas las condiciones. O, si solo hay una ecuación g = 0 en dos
  o más variables, dos curvas que se van al infinito, una con g > 0 y otra con g < 0: fuera de una bola el espacio es de una pieza, así que entre las dos
  g se anula, tan lejos como se quiera.
* No cerrado / no abierto: un punto y una dirección por la que se entra en el conjunto sin que el punto esté, o se sale de él estando.

Si nada de esto sale, None.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
from academic_core.errors import AcademicCoreError

_0, _1 = Fraction(0), Fraction(1)
#: monomio: exponentes de cada variable y de cada |variable|
Poli = dict[tuple[int, ...], Fraction]
Cota = tuple[Fraction | None, Fraction | None]


@dataclass(frozen=True)
class Condicion:
    p: Poli
    op: str                 # «<», «<=» o «=»


def lee(gs: list[tuple[mx.Expr, str]], vars: list[str]) -> list[Condicion] | None:
    """Cada g como polinomio en x₁…xₙ, |x₁|…|xₙ|; None si alguna no lo es."""
    n = len(vars)

    def cambia(e: mx.Expr) -> mx.Expr:
        if isinstance(e, mx.Call) and e.name == "abs" and isinstance(e.args[0], mx.Sym) and e.args[0].name in vars:
            return mx.Sym(f"abs_{vars.index(e.args[0].name)}")
        for campo in ("left", "right", "base", "exponent", "arg", "radicand"):
            if hasattr(e, campo) and isinstance(getattr(e, campo), mx.Expr):
                e = type(e)(**{**e.__dict__, campo: cambia(getattr(e, campo))})
        return e

    nombres = {**{v: i for i, v in enumerate(vars)}, **{f"abs_{i}": n + i for i in range(n)}}
    fuera = []
    for g, op in gs:
        try:
            p = PM.as_poly(cambia(g))
        except AcademicCoreError:
            return None
        q: Poli = {}
        for m, c in p.items():
            k = [0] * (2 * n)
            for nombre, e in m:
                if nombre not in nombres:
                    return None
                k[nombres[nombre]] += e
            for i in range(n):                                  # |x|² = x²
                k[i], k[n + i] = k[i] + 2 * (k[n + i] // 2), k[n + i] % 2
            q[tuple(k)] = q.get(tuple(k), _0) + c
        fuera.append(Condicion({m: c for m, c in q.items() if c}, op))
    return fuera


# -- cotas ---------------------------------------------------------------------------------------------------------------------------------------------------
def _por(a: Cota, b: Cota) -> Cota:
    """Producto de intervalos, con None por infinito."""
    inf = float("inf")
    x = [(-inf if a[0] is None else a[0]), (inf if a[1] is None else a[1])]
    y = [(-inf if b[0] is None else b[0]), (inf if b[1] is None else b[1])]
    ps = [_0 if not u or not v else u * v if abs(u) != inf and abs(v) != inf else inf * (1 if (u > 0) == (v > 0) else -1) for u in x for v in y]
    lo, hi = min(ps), max(ps)
    return None if lo == -inf else Fraction(lo), None if hi == inf else Fraction(hi)


def _potencia(a: Cota, k: int) -> Cota:
    if k % 2:
        return None if a[0] is None else a[0] ** k, None if a[1] is None else a[1] ** k
    lo, hi = a
    m = max(abs(lo), abs(hi)) ** k if lo is not None and hi is not None else None
    if lo is not None and lo > 0:
        return lo ** k, m
    if hi is not None and hi < 0:
        return (-hi) ** k, m
    return _0, m


def _raiz_mayor(q: dict[int, Fraction]) -> Fraction:
    """Cota de Cauchy: más allá de ella en valor absoluto, manda el término de mayor grado."""
    g = max(q)
    return _1 + max((abs(c / q[g]) for e, c in q.items() if e != g), default=_0)


def _raiz_por_arriba(b: Fraction, g: int) -> Fraction:
    """Un racional que no baja de b^(1/g), y que es la raíz cuando es exacta con pocos decimales."""
    e = 1000
    lo, hi = 0, e * (int(b) + 2)
    while lo < hi:
        m = (lo + hi) // 2
        lo, hi = (lo, m) if Fraction(m, e) ** g >= b else (m + 1, hi)
    return Fraction(lo, e)


def _minimo(q: dict[int, Fraction], a: Cota) -> Fraction | None:
    """Una cota por debajo de Σ q_e·vᵉ (sin término suelto) con v en el intervalo; None si no la hay."""
    if not q:
        return _0
    g = max(q)
    lo, hi = a
    if (hi is None and q[g] < 0) or (lo is None and q[g] * (-1) ** g < 0):
        return None
    r = _raiz_mayor(q)                                           # más allá de ±r, q > 0 por donde el intervalo es infinito
    dentro: Cota = (max(lo, -r) if lo is not None and hi is None else -r if lo is None else lo, min(hi, r) if hi is not None and lo is None else r if hi is None else hi)
    if dentro[0] > dentro[1]:                                    # type: ignore[operator]
        return _0
    total = _0
    for e, c in q.items():
        s = _por((c, c), _potencia(dentro, e))[0]
        total += s                                                # type: ignore[operator]
    if set(q) == {1, 2} and q[2] > 0:                             # x² − 2x: el vértice, exacto
        total = max(total, -q[1] ** 2 / (4 * q[2]))
    return min(total, _0) if lo is None or hi is None else total


def _separa(p: Poli) -> tuple[Fraction, dict[int, dict[int, Fraction]], Poli]:
    suelto, solos, mixtos = _0, {}, {}
    for m, c in p.items():
        con = [i for i, e in enumerate(m) if e]
        if not con:
            suelto += c
        elif len(con) == 1:
            solos.setdefault(con[0], {})[m[con[0]]] = c
        else:
            mixtos[m] = c
    return suelto, solos, mixtos


def _junta(a: Cota, b: Cota) -> Cota:
    lo = a[0] if b[0] is None else b[0] if a[0] is None else max(a[0], b[0])
    hi = a[1] if b[1] is None else b[1] if a[1] is None else min(a[1], b[1])
    return lo, hi


def _cotas(cs: list[Condicion], n: int, partida: list[Cota]) -> tuple[list[Cota], bool]:
    """(cotas de x₁…xₙ, ¿vacío?). Cada condición Σ q_v(v) + mixtos + c ≤ 0 acota q_v con el mínimo de lo demás."""
    caja: list[Cota] = [*partida, *([(_0, None)] * n)]
    lados = [(c.p, c.op == "<") for c in cs] + [({m: -k for m, k in c.p.items()}, False) for c in cs if c.op == "="]
    finita = 0
    for _ in range(12):
        antes = list(caja)
        for p, estricta in lados:
            suelto, solos, mixtos = _separa(p)
            mins: dict[int, Fraction | None] = {v: _minimo(q, caja[v]) for v, q in solos.items()}
            mix: Fraction | None = _0
            for m, c in mixtos.items():
                t: Cota = (c, c)
                for i, e in enumerate(m):
                    if e:
                        t = _por(t, _potencia(caja[i], e))
                mix = None if mix is None or t[0] is None else mix + t[0]
            if mix is None:
                continue
            malos = [v for v, x in mins.items() if x is None]
            if not malos:
                total = suelto + mix + sum(mins.values())         # type: ignore[arg-type]
                if total > 0 or estricta and total == 0:
                    return caja[:n], True
            for v, q in solos.items():
                if [w for w in malos if w != v]:
                    continue
                resto = suelto + mix + sum(x for w, x in mins.items() if w != v)      # type: ignore[misc]
                g = max(q)
                if g == 1:
                    b = -resto / q[1]
                    nueva: Cota = (None, b) if q[1] > 0 else (b, None)
                else:
                    r = _raiz_por_arriba(-resto / q[g], g) if len(q) == 1 and q[g] * resto <= 0 else _raiz_mayor({**q, 0: resto}) if resto else _raiz_mayor(q)
                    nueva = (-r if q[g] * (-1) ** g > 0 else None, r if q[g] > 0 else None)
                caja[v] = _junta(caja[v], nueva)
        for i in range(n):                                        # |x| ≤ M ⇔ −M ≤ x ≤ M
            if caja[n + i][1] is not None:
                caja[i] = _junta(caja[i], (-caja[n + i][1], caja[n + i][1]))
            if None not in caja[i]:
                caja[n + i] = _junta(caja[n + i], (None, max(abs(caja[i][0]), abs(caja[i][1]))))      # type: ignore[arg-type]
        if any(lo is not None and hi is not None and lo > hi for lo, hi in caja):
            return caja[:n], True
        if caja == antes:
            break
        finita += all(None not in c for c in caja[:n])
        if finita > 2:                                           # dos vueltas más, por si las cotas se contradicen
            break
    return caja[:n], False


def _motzkin(cs: list[Condicion], n: int) -> tuple[list[Cota], bool] | None:
    """Las cotas exactas de cada variable con solo las condiciones de primer grado, y si con ellas ya no queda nada."""
    filas: list[tuple[tuple[Fraction, ...], Fraction, bool]] = []            # a·x + b ≤ 0 (o < 0)
    for c in cs:
        if any(sum(m) > 1 or any(m[n:]) for m in c.p):
            continue
        a = tuple(c.p.get(tuple(int(j == i) for j in range(2 * n)), _0) for i in range(n))
        b = c.p.get((0,) * (2 * n), _0)
        filas.append((a, b, c.op == "<"))
        if c.op == "=":
            filas.append((tuple(-x for x in a), -b, False))
    if not filas:
        return None
    cotas: list[Cota] = []
    for v in range(n):
        fs = set(filas)
        for w in range(n):
            if w == v:
                continue
            mas, menos, cero = ([f for f in fs if s(f[0][w])] for s in (lambda x: x > 0, lambda x: x < 0, lambda x: x == 0))
            nuevas = set(cero)
            for p, q in itertools.product(mas, menos):
                k, m = -q[0][w], p[0][w]
                a = tuple(k * x + m * y for x, y in zip(p[0], q[0], strict=True))
                b = k * p[1] + m * q[1]
                esc = next((abs(x) for x in a if x), _1)
                nuevas.add((tuple(x / esc for x in a), b / esc, p[2] or q[2]))
            fs = nuevas
            if len(fs) > 400:
                return None
        c: Cota = (None, None)
        estricto = {}
        for a, b, es in fs:
            if not a[v]:
                if b > 0 or es and b == 0:
                    return cotas, True
                continue
            t = -b / a[v]
            c = _junta(c, (None, t) if a[v] > 0 else (t, None))
            estricto[t, a[v] > 0] = estricto.get((t, a[v] > 0), False) or es
        if None not in c and (c[0] > c[1] or c[0] == c[1] and (estricto.get((c[0], False)) or estricto.get((c[1], True)))):      # type: ignore[operator]
            return cotas, True
        cotas.append(c)
    return cotas, False


# -- curvas que se van al infinito ---------------------------------------------------------------------------------------------------------------------------
_CONSTANTES = [[_0], [Fraction(1, 2)], [Fraction(-1, 2)], [_1], [-_1], [Fraction(2)], [Fraction(-2)]]
_LARGAS = [[_0, s * k] for k in (_1, Fraction(2), Fraction(1, 2)) for s in (1, -1)] + [[_0, _0, s * k] for k in (_1, Fraction(2), Fraction(1, 2)) for s in (1, -1)] + [[_0, _0, _0, s] for s in (_1, -_1)] + [[s * Fraction(1, 2), _0, k] for k in (_1, -_1) for s in (1, -1)]


def _mul(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    r = [_0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                r[i + j] += x * y
    return r


def _sobre(p: Poli, curva: list[list[Fraction]], n: int, sentido: int = 1) -> list[Fraction]:
    """g a lo largo de la curva, por potencias de t. El signo de cada coordenada es el de su término más alto (t → ∞) o más bajo (t → 0⁺)."""
    total = [_0]
    for m, c in p.items():
        t = [c]
        for i, e in enumerate(m):
            q = curva[i % n]
            if i >= n and e:
                q = [-x for x in q] if next((x for x in (reversed(q) if sentido > 0 else q) if x), _0) < 0 else q
            for _ in range(e):
                t = _mul(t, q)
        total = [(total[i] if i < len(total) else _0) + (t[i] if i < len(t) else _0) for i in range(max(len(total), len(t)))]
    return total


def _signo(q: list[Fraction], sentido: int = 1) -> int:
    x = next((x for x in (reversed(q) if sentido > 0 else q) if x), _0)
    return (x > 0) - (x < 0)


def _vale(op: str, s: int) -> bool:
    return s < 0 if op == "<" else s <= 0 if op == "<=" else s == 0


def _curvas(n: int) -> Iterator[list[list[Fraction]]]:
    if n > 3:
        return
    piezas = _CONSTANTES + _LARGAS if n < 3 else [_CONSTANTES[0], _CONSTANTES[3], _CONSTANTES[4], *_LARGAS[:2], *_LARGAS[6:8]]
    for c in itertools.product(piezas, repeat=n):
        if any(len(q) > 1 for q in c):
            yield list(c)


def _escrita(curva: list[list[Fraction]]) -> str:
    def una(q: list[Fraction]) -> str:
        e = next((i for i in range(len(q) - 1, -1, -1) if q[i]), 0)
        if not e:
            return str(q[0])
        c = {_1: "", -_1: "-"}.get(q[e], f"{q[e]}·")
        return c + "t" + ("" if e == 1 else "⁰¹²³⁴⁵"[e])
    return "(" + ", ".join(map(una, curva)) + ")"


def _escapa(cs: list[Condicion], n: int, vars: list[str]) -> str | None:
    for curva in _curvas(n):
        if all(_vale(c.op, _signo(_sobre(c.p, curva, n))) for c in cs):
            return f"los puntos {_escrita(curva)} con t grande cumplen todas las condiciones"
    if len(cs) == 1 and cs[0].op == "=" and n >= 2:
        lados: dict[int, str] = {}
        for curva in _curvas(n):
            s = _signo(_sobre(cs[0].p, curva, n))
            if s and s not in lados:
                lados[s] = _escrita(curva)
            if len(lados) == 2:
                return f"lejos del origen, por {lados[1]} el lado izquierdo menos el derecho es positivo y por {lados[-1]} negativo: entre los dos se anula, tan lejos como se quiera"
    for c in cs:                                                  # una ecuación de primer grado en una variable: se despeja y = −N/D
        if c.op != "=" or n < 2:
            continue
        for v in range(n):
            if any(m[v] > 1 or m[n + v] for m in c.p) or not any(m[v] for m in c.p):
                continue
            if any(m[n + v] for o in cs for m in o.p):
                continue
            den = {tuple(0 if i == v else e for i, e in enumerate(m)): k for m, k in c.p.items() if m[v]}
            num = {m: -k for m, k in c.p.items() if not m[v]}
            for otras in _curvas(n - 1) if n > 2 else ([q] for q in _LARGAS + _CONSTANTES[1:]):
                curva = [*otras[:v], [_0], *otras[v:]]
                N, D = _sobre(num, curva, n), _sobre(den, curva, n)
                gn, gd = (max((i for i, x in enumerate(q) if x), default=-1) for q in (N, D))
                if gd < 0 or not (any(len(q) > 1 for q in otras) or gn > gd):
                    continue
                if all(_signo(_despejada(o.p, v, curva, N, D, n)) in ({-1} if o.op == "<" else {-1, 0} if o.op == "<=" else {0}) for o in cs):
                    return f"despejando {vars[v]} de la ecuación, hay puntos con {', '.join(f'{x} = {_escrita([q])[1:-1]}' for x, q in zip(vars, curva, strict=True) if x != vars[v])} y t tan grande como se quiera que cumplen lo demás"
    return None


def _despejada(p: Poli, v: int, curva: list[list[Fraction]], N: list[Fraction], D: list[Fraction], n: int) -> list[Fraction]:
    """g con x_v = N/D, por D elevado a un exponente par (no cambia el signo)."""
    g = max((m[v] for m in p), default=0)
    g += g % 2
    total = [_0]
    for m, c in p.items():
        t = _sobre({tuple(0 if i == v else e for i, e in enumerate(m)): c}, curva, n)
        for q, k in ((N, m[v]), (D, g - m[v])):
            for _ in range(k):
                t = _mul(t, q)
        total = [(total[i] if i < len(total) else _0) + (t[i] if i < len(t) else _0) for i in range(max(len(total), len(t)))]
    return total


def _coerciva(cs: list[Condicion], n: int) -> str | None:
    """x⁴ + y⁴ − xy ≤ 1: cada variable tiene una potencia par con signo + y ninguno de los demás términos llega a crecer tanto como ellas."""
    for c in cs:
        for s in (1, -1) if c.op == "=" else (1,):
            alto = {}
            for i in range(n):
                es = [m[i] for m, k in c.p.items() if k * s > 0 and m[i] % 2 == 0 and m[i] and sum(m) == m[i]]
                if not es:
                    break
                alto[i] = max(es)
            else:
                pares = {tuple(alto[i] if j == i else 0 for j in range(2 * n)) for i in range(n)}
                if all(sum(Fraction(m[i] + m[n + i], alto[i]) for i in range(n)) < 1 for m in c.p if m not in pares):
                    return "las potencias pares de una condición crecen más que todos sus otros términos: lejos del origen no se puede cumplir"
    return None


def punto(cs: list[Condicion], vars: list[str], dentro: bool) -> tuple[Fraction, ...] | None:
    """Un punto sencillo que está (o que no está) en el conjunto."""
    n = len(vars)
    for p in itertools.product([_0, Fraction(1, 4), _1, -_1, Fraction(2), Fraction(-2), Fraction(10), Fraction(-10)][:8 if n < 4 else 5], repeat=n):
        if all(_vale(c.op, _signo(_sobre(c.p, [[x] for x in p], n))) for c in cs) == dentro:
            return p
    return None


def acotado(cs: list[Condicion], vars: list[str]) -> tuple[bool | None, bool, str]:
    """(acotado o None, ¿vacío?, por qué)."""
    n = len(vars)
    fm = _motzkin(cs, n)
    if fm and fm[1]:
        return True, True, "las condiciones de primer grado se contradicen: no hay ningún punto"
    partida: list[Cota] = fm[0] if fm else [(None, None)] * n
    caja, vacio = _cotas(cs, n, partida)
    if vacio:
        return True, True, "las cotas que salen se contradicen: no hay ningún punto"
    if all(None not in c for c in caja):
        return True, False, "de unas condiciones salen cotas para las otras: " + ", ".join(f"{_n(lo)} ≤ {v} ≤ {_n(hi)}" for v, (lo, hi) in zip(vars, caja, strict=True)) + " (no tienen por qué ser las mejores)"
    if por := _coerciva(cs, n):
        return True, False, por
    por = _escapa(cs, n, vars)
    if por:
        return False, False, por
    if fm and all(sum(m) <= 1 and not any(m[n:]) for c in cs for m in c.p):
        v, (lo, hi) = next((v, c) for v, c in zip(vars, caja, strict=True) if None in c)
        return False, False, f"son condiciones de primer grado que se cumplen a la vez, y al eliminar las demás variables {v} se queda sin cota {'por debajo' if lo is None else 'por encima'}"
    return None, False, ""


def _n(q: Fraction | None) -> str:
    return str(q if q is None or q.denominator == 1 or q.denominator < 1000 else round(float(q), 3))


# -- bordes --------------------------------------------------------------------------------------------------------------------------------------------------
def borde(cs: list[Condicion], vars: list[str], entrar: bool) -> str | None:
    """Un punto de fuera al que se llega desde dentro (no es cerrado) o uno de dentro desde el que se sale (no es abierto)."""
    n = len(vars)
    if n > 3:
        return None
    valores = [_0, _1, -_1, Fraction(2), Fraction(-2), Fraction(1, 2), Fraction(-1, 2), Fraction(3), Fraction(-3)][:9 if n < 3 else 5]
    # también los valores que salen al poner a cero cada condición de una sola variable de primer grado
    for c in cs:
        for i in range(n):
            u = tuple(int(j == i) for j in range(2 * n))
            if set(c.p) <= {u, (0,) * (2 * n)} and u in c.p:
                x = -c.p.get((0,) * (2 * n), _0) / c.p[u]
                if x not in valores and len(valores) < 14:
                    valores.append(x)
    dirs = [d for d in itertools.product((_0, _1, -_1), repeat=n) if any(d)]
    for p in itertools.product(valores, repeat=n):
        en = [_signo(_sobre(c.p, [[x] for x in p], n)) for c in cs]
        esta = all(_vale(c.op, s) for c, s in zip(cs, en, strict=True))
        if esta == entrar or entrar and any(s > 0 or s < 0 and c.op == "=" for c, s in zip(cs, en, strict=True)):
            continue
        if not entrar and all(s < 0 for s in en):
            continue
        for d in dirs:
            curva = [[x, y] for x, y in zip(p, d, strict=True)]
            cerca = all(_vale(c.op, _signo(_sobre(c.p, curva, n, -1), -1)) for c in cs)
            if cerca == entrar:
                punto, hacia = "(" + ", ".join(map(str, p)) + ")", "(" + ", ".join(map(str, d)) + ")"
                return (f"{punto} no está, pero los puntos cercanos en la dirección {hacia} sí" if entrar else f"{punto} está, pero los puntos cercanos en la dirección {hacia} no")
    return None


__all__ = ["Condicion", "acotado", "borde", "lee", "punto"]
