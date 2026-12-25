# SPDX-License-Identifier: MIT
"""Un punto o una curva, de unas coordenadas a otras: cartesianas, polares, cilíndricas y esféricas.

En las esféricas, θ es el ángulo en el plano XY y φ el que se abre desde el eje Z; hay libros que cambian las letras, y por eso se dice cada vez. El ángulo del plano
va en (−π, π]. Las ecuaciones se tratan como polinomios: en polares se agrupan por potencias de r, y al revés se multiplica por r hasta que solo queden x = r·cos θ e y = r·sen θ.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError

SISTEMAS = ("cartesianas", "polares", "cilindricas", "esfericas")
_X, _Y, _R, _T = (mx.Sym(v) for v in ("x", "y", "r", "θ"))


def _n(k) -> mx.Expr:
    return mx.Num(Fraction(k))


def _corto(e: mx.Expr) -> mx.Expr:
    """El valor escrito más corto entre los que valen lo mismo."""
    from academic_core.domain.circuits.mathlab import trig_motor_reglas, valores_exactos

    v = mx.valor_real(e, {})
    salen = [e]
    for prueba in (limpio, valores_exactos.en_corto, trig_motor_reglas.simplify, lambda u: limpio(trig_motor_reglas.simplify(limpio(u)))):
        try:
            u = prueba(e)
        except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
            continue
        w = mx.valor_real(u, {})
        if v is not None and w is not None and abs(v - w) <= 1e-12 * max(1.0, abs(v)):
            salen.append(u)
    return min(salen, key=lambda u: len(mx.pretty(u)))


def _lee(p: list) -> list[mx.Expr]:
    sale = [mx.parse(str(c)) for c in p]
    if any(mx.variables(c) for c in sale) or any(mx.valor_real(c, {}) is None for c in sale):
        raise ValidationError("BAD_INPUT: las coordenadas tienen que ser números")
    return sale


def _plano(x: mx.Expr, y: mx.Expr) -> tuple[mx.Expr, mx.Expr | None]:
    from academic_core.domain.circuits.mathlab.numeros_complejos_base import Complejo

    x, y = _corto(x), _corto(y)
    if x == mx.ZERO and y == mx.ZERO:
        return mx.ZERO, None
    r = _corto(mx.Root(2, mx.Add(mx.Pow(x, _n(2)), mx.Pow(y, _n(2)))))
    angulo = _corto(Complejo(x, y).argumento())
    exacto = math.atan2(float(mx.valor_real(y, {})), float(mx.valor_real(x, {})))
    for k in range(-24, 25):                                              # los de la tabla, reconocidos por su valor y comprobados con x·sen = y·cos
        if abs(exacto - k * math.pi / 12) < 1e-12:
            angulo = _corto(mx.Mul(_n(Fraction(k, 12)), mx.PI))
    return r, angulo


def punto(p: list, de: str, a: str, trace: Trace) -> dict[str, str]:
    """{coordenada: valor} del punto en el sistema ``a``."""
    c = _lee(p)
    n = {"polares": 2, "cilindricas": 3, "esfericas": 3}.get(a if de == "cartesianas" else de)
    if de not in SISTEMAS or a not in SISTEMAS or de == a or "cartesianas" not in (de, a):
        raise ValidationError("BAD_INPUT: de cartesianas a polares, cilíndricas o esféricas, o al revés")
    if len(c) != n:
        raise ValidationError(f"BAD_INPUT: {'en el plano' if n == 2 else 'en el espacio'} hacen falta {n} coordenadas")
    if de == "cartesianas":
        r, t = _plano(c[0], c[1])
        angulo = mx.pretty(t) if t is not None else "cualquiera (el punto está en el " + ("origen)" if n == 2 else "eje Z)")
        trace.regla("coordenadas.plano", "r = √(x² + y²), tan θ = y/x", why="el cuadrante lo dicen los signos de x e y, no solo la tangente")
        if a == "polares":
            return {"r": mx.pretty(r), "θ": angulo}
        if a == "cilindricas":
            return {"r": mx.pretty(r), "θ": angulo, "z": mx.pretty(c[2])}
        rho, fi = _plano(c[2], r)
        trace.regla("coordenadas.esfericas", "ρ = √(x² + y² + z²), cos φ = z/ρ", why="φ se mide desde el eje Z hacia abajo: 0 arriba, π/2 en el plano XY")
        return {"ρ": mx.pretty(rho), "θ (en el plano XY)": angulo, "φ (desde el eje Z)": mx.pretty(fi) if fi is not None else "cualquiera (es el origen)"}

    def sen(u: mx.Expr) -> mx.Expr:
        return mx.Call("sin", (u,))

    def cos(u: mx.Expr) -> mx.Expr:
        return mx.Call("cos", (u,))
    if de == "esfericas":
        trace.regla("coordenadas.de_esfericas", "x = ρ·sen φ·cos θ, y = ρ·sen φ·sen θ, z = ρ·cos φ", why="con θ en el plano XY y φ desde el eje Z")
        rho, t, fi = c
        xyz = [mx.Mul(mx.Mul(rho, sen(fi)), cos(t)), mx.Mul(mx.Mul(rho, sen(fi)), sen(t)), mx.Mul(rho, cos(fi))]
    else:
        trace.regla("coordenadas.de_polares", "x = r·cos θ, y = r·sen θ", why="el coseno y el seno son las proyecciones del radio sobre los ejes")
        xyz = [mx.Mul(c[0], cos(c[1])), mx.Mul(c[0], sen(c[1])), *c[2:]]
    return dict(zip("xyz", (mx.pretty(_corto(v)) for v in xyz)))


def _miembros(ecuacion: str) -> tuple[mx.Expr, mx.Expr]:
    lados = ecuacion.split("=")
    if len(lados) != 2:
        raise ValidationError("BAD_INPUT: escribe la curva como una igualdad, como x^2 + y^2 = 4")
    return mx.parse(lados[0]), mx.parse(lados[1])


def _polinomio(e: mx.Expr, letras: set[str]) -> dict[tuple, Fraction]:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = {m: Fraction(c) for m, c in P.as_poly(e).items() if c}
    except (AcademicCoreError, TypeError, ValueError):
        p = {(("?", 1),): Fraction(1)}
    if any(v not in letras or Fraction(k).denominator != 1 for m in p for v, k in m):
        raise UnsupportedError("UNSUPPORTED: solo sé cambiar de coordenadas curvas escritas con sumas, productos y potencias")
    return p


def _suma(terminos: list[tuple[Fraction, mx.Expr]]) -> mx.Expr:
    """c₁·e₁ ± c₂·e₂ …, en el orden en que vienen, pero sin empezar por un signo menos si se puede."""
    primero = next((i for i, (c, _e) in enumerate(terminos) if c > 0), 0)
    terminos = [terminos[primero], *terminos[:primero], *terminos[primero + 1:]] if terminos else []
    total: mx.Expr | None = None
    for c, e in terminos:
        if not c:
            continue
        k = abs(c) if total is not None else c
        t = mx.Num(k) if e == mx.ONE else e if k == 1 else mx.Neg(e) if k == -1 else mx.Mul(mx.Num(k), e)
        total = t if total is None else mx.Add(total, t) if c > 0 else mx.Sub(total, t)
    return total if total is not None else mx.ZERO


def _producto(*fs: tuple[mx.Expr, int]) -> mx.Expr:
    e: mx.Expr = mx.ONE
    for b, n in fs:
        if n:
            t = b if n == 1 else mx.Pow(b, _n(n))
            e = t if e == mx.ONE else mx.Mul(e, t)
    return e


def _en_poly(p: dict[tuple, Fraction]) -> mx.Expr:
    """El polinomio en x e y, de mayor a menor grado."""
    def clave(m: tuple) -> tuple:
        g = dict(m)
        return (-sum(int(k) for k in g.values()), -int(g.get("x", 0)))
    orden = sorted(p, key=clave)
    if p and all(c < 0 for c in p.values()):
        return _opuesta(_suma([(-p[m], _producto((_X, int(dict(m).get("x", 0))), (_Y, int(dict(m).get("y", 0))))) for m in orden]))
    return _suma([(p[m], _producto((_X, int(dict(m).get("x", 0))), (_Y, int(dict(m).get("y", 0))))) for m in orden])


def _angular(h: dict[int, Fraction], grado: int) -> tuple[mx.Expr, int]:
    """La parte en θ de un grupo Σ hᵢ·xⁱ·y^(grado−i), con los x² + y² = r² sacados."""
    v = [h.get(i, Fraction(0)) for i in range(grado + 1)]
    while grado >= 2:                                                  # entre x² + 1, con y = 1
        c, w = [Fraction(0)] * (grado - 1), list(v)
        for i in range(grado, 1, -1):
            c[i - 2] = w[i]
            w[i - 2] -= w[i]
        if w[0] or w[1]:
            break
        v, grado = c, grado - 2
    cos, sen = mx.Call("cos", (_T,)), mx.Call("sin", (_T,))
    if grado == 2 and not v[1] and v[0] == -v[2]:
        return _suma([(v[2], mx.Call("cos", (mx.Mul(_n(2), _T),)))]), grado
    if grado == 2 and not v[0] and not v[2]:
        return _suma([(v[1] / 2, mx.Call("sin", (mx.Mul(_n(2), _T),)))]), grado
    return _suma([(v[i], _producto((cos, i), (sen, grado - i))) for i in range(grado, -1, -1)]), grado


def _opuesta(e: mx.Expr) -> mx.Expr:
    if isinstance(e, mx.Neg):
        return e.arg
    if isinstance(e, mx.Num):
        return mx.Num(-e.value)
    if isinstance(e, mx.Add):
        return mx.Sub(_opuesta(e.left), e.right)
    if isinstance(e, mx.Sub):
        return mx.Add(_opuesta(e.left), e.right)
    if isinstance(e, mx.Mul) and isinstance(e.left, mx.Num):
        return e.right if e.left.value == -1 else mx.Mul(mx.Num(-e.left.value), e.right)
    return mx.Neg(e)


def a_polares(ecuacion: str, trace: Trace) -> str:
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    izq, der = _miembros(ecuacion)
    p = _polinomio(mx.Sub(izq, der), {"x", "y"})
    por_grado: dict[int, dict[int, Fraction]] = {}
    for m, k in p.items():
        g = dict(m)
        i, j = int(g.get("x", 0)), int(g.get("y", 0))
        por_grado.setdefault(i + j, {})[i] = k
    if not por_grado:
        raise ValidationError("BAD_INPUT: la igualdad se cumple siempre: no es una curva")
    if list(por_grado) == [0]:
        raise ValidationError("BAD_INPUT: no hay ni x ni y en la igualdad")
    grupos = {k: _angular(h, k)[0] for k, h in por_grado.items()}
    trace.regla("coordenadas.a_polares", "x = r·cos θ, y = r·sen θ, x² + y² = r²", why="cada término de grado k lleva rᵏ delante")
    m = min(grupos)
    if len(grupos) == 1:
        h = por_grado[m]
        if m == 1 and h.get(0):
            return f"tan(θ) = {mx.pretty(mx.Num(-h.get(1, Fraction(0)) / h[0]))}"
        return "r = 0" if isinstance(grupos[m], mx.Num) else f"{mx.pretty(grupos[m])} = 0"
    if len(grupos) == 2:                                                 # sin quebrados dentro del quebrado
        veces = math.lcm(*(c.denominator for h in por_grado.values() for c in h.values()), 2 if any("2·θ" in mx.pretty(g) and "sen" in mx.pretty(g) for g in grupos.values()) else 1)
        comun = math.gcd(*(int(c * veces) for g in grupos.values() for c, _e in _terminos(g)))
        grupos = {k: _suma([(c * veces / comun, e) for c, e in _terminos(g)]) for k, g in grupos.items()}
    if m:
        trace.regla("coordenadas.sin_r", f"Se divide por r{'' if m == 1 else f'^{m}'}", why="r = 0 es el origen: si la ecuación que queda no lo da, se añade aparte")
    if len(grupos) == 2:
        k = max(grupos) - m
        arriba, abajo = grupos[m], grupos[m + k]
        if isinstance(abajo, mx.Num) and isinstance(arriba, mx.Num):
            v = -arriba.value / abajo.value
            if v < 0 and k % 2 == 0:
                raise ValidationError("BAD_INPUT: esa igualdad no la cumple ningún punto")
            if k == 2:
                return f"r = {mx.pretty(_corto(mx.Root(2, mx.Num(v))))}"
        if isinstance(abajo, mx.Num):
            otro = _suma([(-c / abajo.value, e) for c, e in _terminos(arriba)])
        else:
            variantes = [mx.Div(_opuesta(arriba), abajo), mx.Div(arriba, _opuesta(abajo))]
            otro = min(variantes, key=lambda e: (len(mx.pretty(e)), mx.pretty(e).startswith("-")))
        return f"{mx.pretty(_producto((_R, k)))} = {mx.pretty(otro)}"
    total: mx.Expr | None = None
    for k in sorted(grupos, reverse=True):
        partes = _terminos(grupos[k])
        if k != m and len(partes) > 1:
            menos = all(c < 0 for c, _e in partes)
            partes = [(Fraction(-1 if menos else 1), _suma([(-c, e) for c, e in partes]) if menos else grupos[k])]
        for c, e in partes:
            t = _producto((_R, k - m)) if e == mx.ONE else mx.Mul(_producto((_R, k - m)), e) if k > m else e
            pieza = _suma([(abs(c) if total is not None else c, t)])
            total = pieza if total is None else mx.Add(total, pieza) if c > 0 else mx.Sub(total, pieza)
    return f"{mx.pretty(total)} = 0"


def _terminos(e: mx.Expr) -> list[tuple[Fraction, mx.Expr]]:
    if isinstance(e, mx.Add):
        return _terminos(e.left) + _terminos(e.right)
    if isinstance(e, mx.Sub):
        return _terminos(e.left) + [(-c, t) for c, t in _terminos(e.right)]
    if isinstance(e, mx.Neg):
        return [(-c, t) for c, t in _terminos(e.arg)]
    if isinstance(e, mx.Num):
        return [(e.value, mx.ONE)]
    if isinstance(e, mx.Mul) and isinstance(e.left, mx.Num):
        return [(e.left.value, e.right)]
    return [(Fraction(1), e)]


def a_cartesianas(ecuacion: str, trace: Trace) -> str:
    izq, der = _miembros(ecuacion.replace("theta", "θ"))
    angulos = {n.args[0] for lado in (izq, der) for n in mx._walk(lado) if isinstance(n, mx.Call) and len(n.args) == 1}
    letras = (mx.variables(izq) | mx.variables(der)) - {"r"}

    def _veces(u: mx.Expr) -> int:
        """n si el ángulo es n·θ, con n de 1 a 6; si no, 0."""
        if isinstance(u, mx.Sym):
            return 1
        return int(u.left.value) if isinstance(u, mx.Mul) and isinstance(u.left, mx.Num) and isinstance(u.right, mx.Sym) and u.left.value in range(1, 7) else 0
    if len(letras) > 1 or not all(_veces(u) and mx.variables(u) <= letras for u in angulos):
        raise UnsupportedError("UNSUPPORTED: solo sé pasar a cartesianas lo que lleva r y senos y cosenos de θ o de un múltiplo entero suyo")

    def fraccion(e: mx.Expr) -> tuple[mx.Expr, mx.Expr]:
        if isinstance(e, mx.Call):
            c, s = mx.Sym("C_"), mx.Sym("S_")
            tabla = {"cos": (c, mx.ONE), "sin": (s, mx.ONE), "tan": (s, c), "sec": (mx.ONE, c), "csc": (mx.ONE, s), "cot": (c, s)}
            if (n := _veces(e.args[0])) > 1 and e.name in ("sin", "cos", "tan"):
                cn, sn = c, s
                for _ in range(n - 1):                                  # cos(nθ) y sen(nθ), sumando ángulos
                    cn, sn = mx.Sub(mx.Mul(cn, c), mx.Mul(sn, s)), mx.Add(mx.Mul(sn, c), mx.Mul(cn, s))
                return {"cos": (cn, mx.ONE), "sin": (sn, mx.ONE), "tan": (sn, cn)}[e.name]
            if e.name not in tabla or n != 1:
                raise UnsupportedError("UNSUPPORTED: solo sé pasar a cartesianas lo que lleva r, sen θ y cos θ")
            return tabla[e.name]
        if isinstance(e, (mx.Add, mx.Sub)):
            (a, b), (c_, d) = fraccion(e.left), fraccion(e.right)
            return type(e)(mx.Mul(a, d), mx.Mul(c_, b)), mx.Mul(b, d)
        if isinstance(e, mx.Mul):
            (a, b), (c_, d) = fraccion(e.left), fraccion(e.right)
            return mx.Mul(a, c_), mx.Mul(b, d)
        if isinstance(e, mx.Div):
            (a, b), (c_, d) = fraccion(e.left), fraccion(e.right)
            return mx.Mul(a, d), mx.Mul(b, c_)
        if isinstance(e, mx.Neg):
            a, b = fraccion(e.arg)
            return mx.Neg(a), b
        if isinstance(e, mx.Pow) and isinstance(e.exponent, mx.Num) and e.exponent.value.denominator == 1 and e.exponent.value > 0:
            a, b = fraccion(e.base)
            return mx.Pow(a, e.exponent), mx.Pow(b, e.exponent)
        return e, mx.ONE

    if any(v in letras for v in (letras & (mx.variables(fraccion(mx.Sub(izq, der))[0])))):       # «θ = π/4», «r = θ»: el ángulo suelto
        if izq == mx.Sym(next(iter(letras))) and not mx.variables(der):
            v = mx.valor_real(der, {})
            c, s = (_corto(mx.Call(f, (der,))) for f in ("cos", "sin"))
            if v is None:
                raise UnsupportedError("UNSUPPORTED: ese ángulo no es un número")
            trace.regla("coordenadas.recta", "y·cos θ = x·sen θ", why="los puntos con el mismo ángulo están en una recta por el origen")
            if abs(math.cos(v)) < 1e-12:
                return "x = 0"
            pendiente = _corto(mx.Div(s, c))
            return "y = 0" if pendiente == mx.ZERO else f"y = {mx.pretty(limpio(mx.Mul(pendiente, _X)))}"
        raise UnsupportedError("UNSUPPORTED: con el ángulo suelto (una espiral, r = θ) no queda una ecuación con sumas y potencias")
    arriba, _abajo = fraccion(mx.Sub(izq, der))
    p = _polinomio(arriba, {"r", "C_", "S_"})
    if not p:
        raise ValidationError("BAD_INPUT: la igualdad se cumple siempre: no es una curva")
    q: dict[tuple[int, int, int], Fraction] = {}
    for m, k in p.items():
        g = dict(m)
        i, j = int(g.get("C_", 0)), int(g.get("S_", 0))
        clave = (int(g.get("r", 0)) - i - j, i, j)                         # cos θ = x/r, sen θ = y/r
        q[clave] = q.get(clave, Fraction(0)) + k
    q = {k: v for k, v in q.items() if v}
    base = min(k[0] for k in q)
    trace.regla("coordenadas.a_cartesianas", "cos θ = x/r, sen θ = y/r, r² = x² + y²", why="se multiplica por r lo que haga falta para quitar los denominadores")
    xy2 = mx.Add(mx.Pow(_X, _n(2)), mx.Pow(_Y, _n(2)))

    def suma(paridad: int) -> dict[tuple, Fraction]:
        e: mx.Expr = mx.ZERO
        for (n, i, j), k in q.items():
            n -= base
            if n % 2 == paridad:
                e = mx.Add(e, mx.Mul(mx.Mul(mx.Num(k), mx.Pow(xy2, _n(n // 2))), mx.Mul(mx.Pow(_X, _n(i)), mx.Pow(_Y, _n(j)))))
        return _polinomio(e, {"x", "y"})
    pares, conr = suma(0), suma(1)
    if not conr or not pares:
        return _ordenada(pares or conr)
    if set(pares) == set(conr) == {()}:                                    # r = 3
        v = -pares[()] / conr[()]
        if v < 0:
            v = -v                                                      # r = −3 es la misma circunferencia
        return f"{mx.pretty(xy2)} = {mx.pretty(mx.Num(v * v))}"
    if not _delante_positivo(conr):
        pares, conr = ({m: -c for m, c in h.items()} for h in (pares, conr))
    r = mx.Root(2, xy2)
    trace.regla("coordenadas.raiz", "r = √(x² + y²)", why="queda un r suelto, y se toma positivo")
    izquierda = mx.pretty(_en_poly({m: -c for m, c in pares.items()}))
    derecha = mx.pretty(r) if conr == {(): Fraction(1)} else f"{mx.pretty(_en_poly(conr))}·{mx.pretty(r)}" if len(conr) == 1 else f"({mx.pretty(_en_poly(conr))})·{mx.pretty(r)}"
    return f"{izquierda} = {derecha}"


def _delante_positivo(p: dict[tuple, Fraction]) -> bool:
    return not mx.pretty(_en_poly(p)).startswith("-")


def _ordenada(p: dict[tuple, Fraction]) -> str:
    """Los números, a la derecha."""
    p = dict(p)
    k = p.pop((), Fraction(0))
    if not p:
        raise ValidationError("BAD_INPUT: no queda ninguna curva")
    if not _delante_positivo(p):
        p, k = {m: -c for m, c in p.items()}, -k
    return f"{mx.pretty(_en_poly(p))} = {mx.pretty(mx.Num(-k))}"


def comprueba(cartesiana: str, polar: str) -> bool | None:
    """Puntos de la polar, puestos en la cartesiana."""
    (a, b), (c, d) = _miembros(cartesiana), _miembros(polar.replace("theta", "θ"))
    letra = next(iter((mx.variables(c) | mx.variables(d)) - {"r"}), "θ")
    F = mx.Sub(c, d)
    G = mx.Sub(a, b)
    vistos = 0
    for k in range(1, 40):
        t = 0.157 * k
        antes = None
        for n in range(0, 121):                                           # cambios de signo en r
            r = n / 20 + 0.0137
            v = mx.valor_real(F, {"r": r, letra: t})
            if v is not None and antes is not None and antes[1] * v < 0:
                lo, hi, flo = antes[0], r, antes[1]
                for _ in range(60):
                    m = (lo + hi) / 2
                    fm = mx.valor_real(F, {"r": m, letra: t})
                    if fm is None:
                        break
                    if fm * flo <= 0:
                        hi = m
                    else:
                        lo, flo = m, fm
                else:
                    g = mx.valor_real(G, {"x": lo * math.cos(t), "y": lo * math.sin(t)})
                    if g is not None and abs(mx.valor_real(F, {"r": lo, letra: t})) < 1e-6:
                        if abs(g) > 1e-6 * (1 + lo ** 4):
                            return False
                        vistos += 1
            antes = (r, v) if v is not None else None
    return True if vistos >= 5 else None


__all__ = ["SISTEMAS", "a_cartesianas", "a_polares", "comprueba", "punto"]
