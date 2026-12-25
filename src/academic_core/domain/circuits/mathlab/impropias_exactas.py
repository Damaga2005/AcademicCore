# SPDX-License-Identifier: MIT
"""Integrales impropias con valor exacto y sin primitiva elemental.

* ∫ R(x)·cos(ax) y ∫ R(x)·sen(ax) en toda la recta, con R un cociente de polinomios sin más polo real que x = 0, por residuos. Con R partida en
  fracciones (B·u + C)/(u² + q²)ᵏ, u = x − p, basta J_k = ∫ cos(au)/(u² + q²)ᵏ du = π·e^(−aq)·(…)/q^(2k−1). En [0, ∞), la mitad, si el integrando es par.
* ∫₀^∞ xⁿ/(e^(ax) ∓ 1) con n impar: n!·ζ(n + 1)/a^(n+1), y con el + multiplicado por 1 − 2⁻ⁿ.
* Frullani, e^(−ax)·sen(bx)/x, e^(−ax²)·cos(bx) y ln x/(x² + q²).

Que converge ya lo ha dicho el criterio de comparación; quien llama contrasta además el valor con la cuadratura.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import factorial, gcd, isqrt, lcm, pi

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace

_GRADO_MAX = 12


def _limpio(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio

    return limpio(e)


def _num(v) -> mx.Expr:
    return mx.Num(Fraction(v))


def _por(*es: mx.Expr) -> mx.Expr:
    sale: mx.Expr = mx.ONE
    for e in es:
        sale = e if sale == mx.ONE else sale if e == mx.ONE else mx.Mul(sale, e)
    return sale


def _coeficientes(e: mx.Expr, var: str) -> list[Fraction] | None:
    from academic_core.domain.circuits.mathlab import raices

    p = raices._polinomio_de(e, var)
    return None if p is None else [Fraction(c) for c in p]


def _producto(p: list[Fraction], q: list[Fraction]) -> list[Fraction]:
    r = [Fraction(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            r[i + j] += a * b
    return r


def _factores(e: mx.Expr) -> tuple[list[mx.Expr], list[mx.Expr]]:
    """Los factores de arriba y los de abajo."""
    if isinstance(e, mx.Mul):
        (a, b), (c, d) = _factores(e.left), _factores(e.right)
        return a + c, b + d
    if isinstance(e, mx.Div):
        (a, b), (c, d) = _factores(e.left), _factores(e.right)
        return a + d, b + c
    if isinstance(e, mx.Neg):
        a, b = _factores(e.arg)
        return [_num(-1), *a], b
    return [e], []


def _resuelve(m: list[list[Fraction]]) -> list[Fraction] | None:
    n = len(m)
    for c in range(n):
        k = next((i for i in range(c, n) if m[i][c]), None)
        if k is None:
            return None
        m[c], m[k] = m[k], m[c]
        m[c] = [v / m[c][c] for v in m[c]]
        for i in range(n):
            if i != c and m[i][c]:
                m[i] = [v - m[i][c] * w for v, w in zip(m[i], m[c])]
    return [fila[-1] for fila in m]


def _fracciones(arriba: list[Fraction], abajo: list[Fraction]) -> list[tuple[list[Fraction], int, list[Fraction]]] | None:
    """[(factor, potencia, numerador)] del cociente, con factores x y de grado 2 sin raíces reales; ``None`` si hay otros."""
    from academic_core.domain.circuits.mathlab.factores_bloques import factores_irreducibles

    piezas: list[tuple[list[Fraction], int]] = []
    total = [Fraction(1)]
    for f, k in factores_irreducibles(abajo):
        f = [Fraction(c) / f[-1] for c in f]
        if len(f) == 1:
            continue
        if len(f) == 2 and f[0] or len(f) > 3 or len(f) == 3 and f[1] ** 2 >= 4 * f[0]:
            return None
        piezas.append((f, k))
        for _ in range(k):
            total = _producto(total, f)
    n = len(total) - 1
    if len(arriba) > n or n > _GRADO_MAX:
        return None
    incognitas = []                                                     # (factor, j, grado del término) y la columna que aporta
    for f, k in piezas:
        for j in range(1, k + 1):
            resto = [Fraction(1)]
            for g, l in piezas:
                for _ in range(l - (j if g is f else 0)):
                    resto = _producto(resto, g)
            for s in range(len(f) - 1):
                incognitas.append((f, j, s, [Fraction(0)] * s + resto))
    lider = abajo[-1]
    m = [[c[i] if i < len(c) else Fraction(0) for *_x, c in incognitas] + [arriba[i] / lider if i < len(arriba) else Fraction(0)] for i in range(n)]
    sol = _resuelve(m)
    if sol is None:
        return None
    sale: dict[tuple, list[Fraction]] = {}
    for (f, j, _s, _c), v in zip(incognitas, sol):
        sale.setdefault((tuple(f), j), []).append(v)
    return [(list(f), j, num) for (f, j), num in sale.items() if any(num)]


def _raiz(q2: Fraction) -> mx.Expr:
    r = Fraction(isqrt(q2.numerator), isqrt(q2.denominator))
    return _num(r) if r * r == q2 else mx.Root(2, _num(q2))


def _j(k: int, a: mx.Expr, q2: Fraction) -> mx.Expr:
    """∫ cos(au)/(u² + q²)ᵏ du en toda la recta."""
    q = _raiz(q2)
    suma: mx.Expr = mx.ZERO
    for j in range(k):
        c = Fraction(factorial(2 * k - 2 - j) * 2 ** j, factorial(j) * factorial(k - 1 - j))
        t = _por(_num(c), *([mx.Pow(mx.Mul(a, q), _num(j))] if j else []))
        suma = t if suma == mx.ZERO else mx.Add(suma, t)
    fuera = Fraction(2, 2 ** (2 * k - 1) * factorial(k - 1)) / q2 ** k     # 1/q^(2k−1) = q/q^(2k)
    return _por(_num(fuera), q, mx.PI, mx.Call("exp", (mx.Neg(mx.Mul(a, q)),)), suma)


@dataclass(frozen=True)
class _Onda:
    """p(x)·cos(rκx + φ), o con el seno; con r = 0 y coseno, solo p(x)."""

    p: tuple[Fraction, ...]
    seno: bool
    r: Fraction
    fi: mx.Expr


def _suma_p(p, q) -> tuple[Fraction, ...]:
    n = max(len(p), len(q))
    r = [(p[i] if i < len(p) else Fraction(0)) + (q[i] if i < len(q) else Fraction(0)) for i in range(n)]
    while len(r) > 1 and not r[-1]:
        r.pop()
    return tuple(r)


def _junta(ondas: list[_Onda]) -> list[_Onda] | None:
    """Sin fases negativas ni repetidas; ``None`` si queda una constante cos φ."""
    sale: dict[tuple, _Onda] = {}
    for o in ondas:
        if o.r < 0:
            o = _Onda(tuple(-c for c in o.p) if o.seno else o.p, o.seno, -o.r, _limpio(mx.Neg(o.fi)))
        if o.r == 0:
            if o.fi != mx.ZERO:
                return None
            if o.seno:
                continue
        k = (o.seno, o.r, o.fi)
        sale[k] = _Onda(_suma_p(sale[k].p, o.p), o.seno, o.r, o.fi) if k in sale else o
    return [o for o in sale.values() if any(o.p)]


def _ondas(e: mx.Expr, var: str, k: list[mx.Expr]) -> list[_Onda] | None:
    """El numerador como suma de polinomios por senos y cosenos, con los productos y las potencias pasados a sumas. ``k[0]`` es la frecuencia κ."""
    p = _coeficientes(e, var)
    if p is not None:
        return [_Onda(tuple(p), False, Fraction(0), mx.ZERO)] if any(p) else []
    if isinstance(e, (mx.Add, mx.Sub)):
        a, b = _ondas(e.left, var, k), _ondas(e.right, var, k)
        if a is None or b is None:
            return None
        return _junta(a + [_Onda(tuple(-c for c in o.p), o.seno, o.r, o.fi) if isinstance(e, mx.Sub) else o for o in b])
    if isinstance(e, mx.Neg):
        a = _ondas(e.arg, var, k)
        return None if a is None else [_Onda(tuple(-c for c in o.p), o.seno, o.r, o.fi) for o in a]
    if isinstance(e, mx.Pow) and isinstance(e.exponent, mx.Num) and e.exponent.value.denominator == 1 and 2 <= e.exponent.value <= 6:
        sale = base = _ondas(e.base, var, k)
        for _ in range(int(e.exponent.value) - 1):
            sale = None if sale is None else _por_ondas(sale, base)
        return sale
    if isinstance(e, mx.Mul):
        a, b = _ondas(e.left, var, k), _ondas(e.right, var, k)
        return None if a is None or b is None else _por_ondas(a, b)
    if isinstance(e, mx.Call) and e.name in ("sin", "cos") and mx.variables(e.args[0]) == {var}:
        from academic_core.domain.circuits.mathlab import verify as V

        fi = _limpio(mx.substitute(e.args[0], var, mx.ZERO))
        a = _limpio(mx.Sub(mx.substitute(e.args[0], var, mx.ONE), fi))
        if not isinstance(a, mx.Num):
            k[:] = k or [a]
        r = a.value if isinstance(a, mx.Num) else _cociente(a, k[0])
        if r is None or not r or k and isinstance(a, mx.Num) or mx.valor_real(fi, {}) is None \
                or not V.check_equivalence(e.args[0], mx.Add(mx.Mul(a, mx.Sym(var)), fi))[0]:
            return None
        return _junta([_Onda((Fraction(1),), e.name == "sin", Fraction(r), fi)])
    return None


def _cociente(a: mx.Expr, b: mx.Expr) -> Fraction | None:
    if a == b:
        return Fraction(1)
    c = _limpio(mx.Div(a, b))
    return c.value if isinstance(c, mx.Num) else None


def _por_ondas(a: list[_Onda], b: list[_Onda]) -> list[_Onda] | None:
    sale = []
    for u in a:
        for v in b:
            p = tuple(c / 2 for c in _producto(list(u.p), list(v.p)))
            menos = tuple(-c for c in p)
            suma, resta = (u.r + v.r, _limpio(mx.Add(u.fi, v.fi))), (u.r - v.r, _limpio(mx.Sub(u.fi, v.fi)))
            if u.seno == v.seno:                                         # 2·cos A·cos B = cos(A − B) + cos(A + B); con senos, restando
                sale += [_Onda(p, False, *resta), _Onda(menos if u.seno else p, False, *suma)]
            else:                                                       # 2·sen A·cos B = sen(A + B) + sen(A − B)
                sale += [_Onda(p, True, *suma), _Onda(p if u.seno else menos, True, *resta)]
    return _junta(sale)


def _trig(seno: bool, angulo: mx.Expr, cuartos: int = 0) -> mx.Expr:
    """sen o cos de (ángulo + cuartos·π/2)."""
    menos = False
    for _ in range(cuartos % 4):                                        # sen → cos → −sen → −cos
        seno, menos = not seno, menos != (not seno)
    if menos:
        return mx.Neg(_trig(seno, angulo))
    if angulo == mx.ZERO:
        return mx.ZERO if seno else mx.ONE
    return mx.Call("sin" if seno else "cos", (angulo,))


def _con_seno_o_coseno(f: mx.Expr, var: str, trace: Trace) -> tuple[mx.Expr, bool] | None:
    """(valor en toda la recta, si el integrando es par), con la convergencia demostrada de paso."""
    arriba, abajo = _factores(f)
    q = _coeficientes(_por(*abajo), var)
    if not q or len(q) < 2 or not any(isinstance(n, mx.Call) for e in arriba for n in mx._walk(e)):
        return None
    k: list[mx.Expr] = []
    ondas = _ondas(_por(*arriba), var, k)
    if not ondas or all(o.r == 0 for o in ondas):
        return None
    ka = k[0] if k else mx.ONE
    if (mx.valor_real(ka, {}) or 0) <= 0:
        return None
    total: mx.Expr = mx.ZERO
    en_cero: dict[int, mx.Expr] = {}                                      # lo que acompaña a 1/xʲ cerca de 0: tiene que anularse
    for o in ondas:
        if len(o.p) >= len(q) - (o.r == 0):                              # con onda basta 1/x en el infinito (Dirichlet); sin ella, 1/x²
            return None
        partes = _fracciones(list(o.p), q)
        if partes is None:
            return None
        a = _limpio(_por(_num(o.r), ka))
        for fac, m, num in partes:
            if len(fac) == 2:                                            # c·onda/xᵐ
                for n in range(m):
                    t = _por(_num(num[0] / factorial(n)), mx.Pow(a, _num(n)) if n else mx.ONE, _trig(o.seno, o.fi, n)) if o.r or not n else mx.ZERO
                    en_cero[m - n] = mx.Add(en_cero.get(m - n, mx.ZERO), t)
                if o.r:
                    total = mx.Add(total, _por(_num(num[0] / factorial(m - 1)), mx.PI, mx.Pow(a, _num(m - 1)) if m > 1 else mx.ONE, _trig(o.seno, o.fi, m)))
                continue
            centro = -fac[1] / 2
            q2 = fac[0] - centro ** 2
            B = num[1]
            C = num[0] + B * centro
            if not o.r:
                total = mx.Add(total, _por(_num(C), _j(m, mx.ZERO, q2)))
                continue
            coseno = _j(m, a, q2)                                        # ∫ cos(au)/(…)ᵐ, y con u·sen(au), por partes
            con_u = _por(mx.PI, mx.Call("exp", (mx.Neg(mx.Mul(a, _raiz(q2))),))) if m == 1 else _por(_num(Fraction(1, 2 * (m - 1))), a, _j(m - 1, a, q2))
            giro = _limpio(mx.Add(mx.Mul(a, _num(centro)), o.fi))
            for peso, trig, integral in ((C, _trig(o.seno, giro), coseno), (B if o.seno else -B, _trig(not o.seno, giro), con_u)):
                if peso and trig != mx.ZERO:
                    total = mx.Add(total, _por(_num(peso), trig, integral))
    if any(_limpio(t) != mx.ZERO for t in en_cero.values()):
        return None
    par = all(o.fi == mx.ZERO and _paridad(o.p) is not None for o in ondas) and _paridad(q) is not None \
        and all((_paridad(o.p) + _paridad(q) + o.seno) % 2 == 0 for o in ondas)
    trace.regla("impropia.residuos", f"∫ de −∞ a ∞ de {mx.pretty(f)} por residuos: las raíces del denominador que están por encima del eje real"
                + (", y la mitad de la de x = 0" if en_cero else ""),
                why="sen y cos son las partes imaginaria y real de e^(iax), que se anula en el semicírculo de arriba cuando su radio crece"
                + ("; los productos y potencias de senos y cosenos se pasan antes a sumas" if len(ondas) > 1 else ""))
    return total, par


def _paridad(p) -> int | None:
    pares = {i % 2 for i, c in enumerate(p) if c}
    return pares.pop() if len(pares) == 1 else None


def _sumandos(e: mx.Expr) -> list[tuple[int, mx.Expr]]:
    if isinstance(e, (mx.Add, mx.Sub)):
        s = -1 if isinstance(e, mx.Sub) else 1
        return _sumandos(e.left) + [(s * k, t) for k, t in _sumandos(e.right)]
    if isinstance(e, mx.Neg):
        return [(-k, t) for k, t in _sumandos(e.arg)]
    return [(1, e)]


def _de_frullani(f: mx.Expr, var: str, trace: Trace) -> mx.Expr | None:
    """∫₀^∞ (e^(−ax) − e^(−bx))/x dx = ln(b/a), y lo mismo con cosenos: −Σ cᵢ·ln aᵢ si Σ cᵢ = 0."""
    arriba, abajo = _factores(f)
    q = _coeficientes(_por(*abajo), var)
    if not q or len(q) != 2 or q[0]:
        return None
    pesos: list[tuple[Fraction, Fraction]] = []
    for signo, t in _sumandos(_por(*arriba)):
        dentro, _nada = _factores(t)
        fases = [e for e in dentro if isinstance(e, mx.Call) and e.name in ("exp", "cos")]
        c = _coeficientes(_por(*[e for e in dentro if e not in fases]), var)
        fase = _coeficientes(fases[0].args[0], var) if len(fases) == 1 else None
        if _nada or c is None or len(c) != 1 or fase is None or len(fase) != 2 or fase[0] or fases[0].name == "exp" and fase[1] > 0:
            return None
        pesos.append((signo * c[0] / q[1], abs(fase[1])))
    if len(pesos) < 2 or sum(c for c, _a in pesos):
        return None
    dentro = {}
    for c, a in pesos:
        dentro[a] = dentro.get(a, Fraction(0)) - c
    total: mx.Expr = mx.ZERO
    if len(pesos) == 2:
        (c, a), (_c, b) = pesos
        total = _por(_num(c), mx.Call("ln", (_num(b / a),)))
    else:
        for a, c in dentro.items():
            if c and a != 1:
                total = mx.Add(total, _por(_num(c), mx.Call("ln", (_num(a),))))
    trace.regla("impropia.frullani", "∫₀^∞ (g(ax) − g(bx))/x dx = g(0)·ln(b/a)", why="integral de Frullani: 1/x no nota el cambio de escala, y g(ax) y g(bx) solo se distinguen en los extremos")
    return total


def _con_exponencial(f: mx.Expr, var: str, desde_cero: bool, trace: Trace) -> mx.Expr | None:
    """e^(−ax)·sen(bx)/x en [0, ∞): arctan(b/a). e^(−ax²)·cos(bx) en toda la recta: √(π/a)·e^(−b²/4a)."""
    arriba, abajo = _factores(f)
    e, o = ([t for t in arriba if isinstance(t, mx.Call) and t.name in n] for n in (("exp",), ("sin", "cos")))
    if len(e) != 1 or len(o) != 1:
        return None
    resto = _coeficientes(_por(*[t for t in arriba if t not in (e[0], o[0])]), var)
    fase, giro, q = _coeficientes(e[0].args[0], var), _coeficientes(o[0].args[0], var), _coeficientes(_por(*abajo), var)
    if None in (resto, fase, giro, q) or len(resto) != 1 or len(giro) != 2 or giro[0] or fase[0] or fase[-1] >= 0:
        return None
    a, b = -fase[-1], giro[1]
    if o[0].name == "sin" and len(fase) == 2 and len(q) == 2 and not q[0] and desde_cero:
        trace.regla("impropia.parametro", f"I(b) = ∫₀^∞ e^(−{a}x)·sen(bx)/x dx cumple I′(b) = {a}/({a ** 2} + b²), con I(0) = 0", why="se deriva respecto de b dentro de la integral y se vuelve a integrar")
        return _por(_num(resto[0] / q[1]), mx.Call("atan", (_num(b / a),)))
    if o[0].name == "cos" and len(fase) == 3 and not fase[1] and len(q) == 1:
        trace.regla("impropia.parametro", "∫ e^(−ax²)·cos(bx) dx de −∞ a ∞ = √(π/a)·e^(−b²/(4a))", why="se completa el cuadrado en el exponente: queda la campana de Gauss, trasladada")
        c = resto[0] / q[0] / (2 if desde_cero else 1)
        return _por(_num(c), mx.Root(2, mx.Div(mx.PI, _num(a)) if a != 1 else mx.PI), mx.Call("exp", (_num(-b * b / (4 * a)),)))
    return None


def _con_logaritmo(f: mx.Expr, var: str, trace: Trace) -> mx.Expr | None:
    """∫₀^∞ ln x/(x² + q²) dx = π·ln q/(2q)."""
    arriba, abajo = _factores(f)
    ln = [t for t in arriba if t == mx.Call("ln", (mx.Sym(var),))]
    c, q = _coeficientes(_por(*[t for t in arriba if t not in ln]), var), _coeficientes(_por(*abajo), var)
    if len(ln) != 1 or not c or len(c) != 1 or not q or len(q) != 3 or q[1] or q[0] * q[2] <= 0:
        return None
    q2 = q[0] / q[2]
    trace.regla("impropia.logaritmo", f"Con {var} = q²/u la integral de ln({var})/({var}² + q²) pasa a ser la de (2·ln q − ln u)/(u² + q²): vale π·ln q/(2q)",
                why="sumando las dos formas se va el logaritmo de la variable")
    if q2 == 1:
        return mx.ZERO
    raiz = _raiz(q2)
    return _por(_num(c[0] / q[2] / 2 / q2), mx.PI, raiz, mx.Call("ln", (raiz,))) if isinstance(raiz, mx.Num) else _por(_num(c[0] / q[2] / 4 / q2), mx.PI, raiz, mx.Call("ln", (_num(q2),)))


def _de_planck(f: mx.Expr, var: str, trace: Trace) -> mx.Expr | None:
    from academic_core.domain.circuits.mathlab.suma_series import _bernoulli

    arriba, abajo = _factores(f)
    if len(abajo) != 1 or not isinstance(abajo[0], (mx.Add, mx.Sub)):
        return None
    d = abajo[0]
    e, uno = (d.left, d.right) if isinstance(d.left, mx.Call) else (d.right, d.left)
    if not isinstance(e, mx.Call) or e.name != "exp" or uno not in (_num(1), _num(-1), mx.Neg(_num(1))):
        return None
    menos = isinstance(d, mx.Sub) != (uno != _num(1))
    alreves = isinstance(d, mx.Sub) and e is d.right                     # 1 − e^x
    fase, p = _coeficientes(e.args[0], var), _coeficientes(_por(*arriba), var)
    if fase is None or len(fase) != 2 or fase[0] or fase[1] <= 0 or not p:
        return None
    n = len(p) - 1
    if any(p[:-1]) or n % 2 == 0 or n > 2 * _GRADO_MAX:
        return None
    m = n + 1
    # n!·ζ(m) = n!·|B_m|·(2π)^m/(2·m!) = |B_m|·(2π)^m/(2m)
    c = p[-1] * abs(_bernoulli(m)) * Fraction(2 ** m, 2 * m) / fase[1] ** m
    if alreves:
        c = -c
    if not menos:
        c *= 1 - Fraction(1, 2 ** n)
    trace.regla("impropia.serie", f"1/(e^u {'−' if menos else '+'} 1) = Σ {'' if menos else '(−1)^(k+1)·'}e^(−ku), y ∫₀^∞ x^{n}·e^(−kx) dx = {n}!/k^{m}",
                why=f"queda {n}!·Σ {'' if menos else '(−1)^(k+1)'}{'1' if menos else ''}/k^{m}, que se sabe con π^{m}")
    return _por(_num(c), mx.Pow(mx.PI, _num(m)))


def _periodo(frecuencias: list[float]) -> float:
    """El periodo común de cos(rᵢx), con las rᵢ en razón racional."""
    r = [Fraction(v).limit_denominator(1000) for v in frecuencias]
    return 2 * pi * lcm(*(v.denominator for v in r)) / gcd(*(v.numerator * lcm(*(w.denominator for w in r)) // v.denominator for v in r))


def por_periodos(f: mx.Expr, var: str, desde_cero: bool, periodo: float) -> tuple[float, float] | None:
    """(valor, error) integrando un número entero de periodos y extrapolando: lo que falta hasta el infinito va como c₁/T + c₂/T² + …"""
    from academic_core.domain.circuits.mathlab.impropia_numerica import _gauss_legendre

    nodos = _gauss_legendre(16)

    def F(t: float) -> float:
        v = mx.valor_real(f, {var: t})
        return float(v) + (0.0 if desde_cero else float(mx.valor_real(f, {var: -t})))

    partes = 8                                                         # trozos por periodo
    h = periodo / partes
    total, sumas = 0.0, []
    for n in range(1, 129):
        for k in range(partes):
            c = (n - 1) * periodo + (k + 0.5) * h
            total += h / 2 * sum(b * F(c + a * h / 2) for a, b in nodos)
        if n in (4, 8, 16, 32, 64, 128):
            sumas.append(total)
    tabla = [sumas]
    for j in range(1, len(sumas)):
        tabla.append([(2 ** j * b - a) / (2 ** j - 1) for a, b in zip(tabla[-1], tabla[-1][1:])])
    return tabla[-1][0], abs(tabla[-1][0] - tabla[-2][-1])


def periodo(f: mx.Expr, var: str) -> float | None:
    """El de los senos y cosenos del integrando, si es de los que convergen por oscilar (o por restarse) y no por el criterio de comparación."""
    fases = {n.args[0] for n in mx._walk(f) if isinstance(n, mx.Call) and n.name in ("sin", "cos")}
    pendientes = [abs(float(mx.valor_real(a, {var: 1}) - mx.valor_real(a, {var: 0}))) for a in fases]
    if not pendientes or min(pendientes) == 0:
        return None
    base = min(pendientes)
    return _periodo([v / base for v in pendientes]) / base


def valor(f: mx.Expr, var: str, a: str, b: str, trace: Trace) -> mx.Expr | None:
    """El valor exacto, o ``None`` si no es de estas."""
    abajo, arriba = (t.strip().replace("−", "-").lstrip("+").replace("∞", "oo").replace("inf", "oo") for t in (a, b))
    if arriba != "oo" or abajo not in ("0", "-oo"):
        return None
    if abajo == "0":
        for prueba in (_de_planck, _de_frullani, _con_logaritmo):
            if (sale := prueba(f, var, trace)) is not None:
                return _limpio(sale)
    if (sale := _con_exponencial(f, var, abajo == "0", trace)) is not None:
        return _limpio(sale)
    propio = Trace()
    sale = _con_seno_o_coseno(f, var, propio)
    if sale is None or abajo == "0" and not sale[1]:
        return None
    trace.steps.extend(propio.steps)
    if abajo == "0":
        trace.regla("impropia.par", "En [0, ∞), la mitad", why="el integrando es par")
        return _limpio(mx.Mul(_num(Fraction(1, 2)), sale[0]))
    return _limpio(sale[0])


__all__ = ["periodo", "por_periodos", "valor"]
