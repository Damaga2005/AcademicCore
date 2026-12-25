# SPDX-License-Identifier: MIT
"""El área que encierra una curva r = f(θ), o r² = f(θ): ½·∫ r² dθ.

La cuenta es corta; lo difícil es de dónde a dónde. Un punto con r negativa se dibuja en el lado contrario, así que r = 2·cos θ se recorre
dos veces en una vuelta y r = 1 + 2·cos θ hace un lazo por dentro. Se mira hasta dónde llega la curva en cada dirección φ, que es lo
mayor de r(φ), −r(φ + π) y 0, y se integra eso. Con letras, solo si multiplican a toda la curva.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk, valores_exactos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_p = mvexpr_presentacion.pretty
_t = mvexpr_presentacion.text
_valor = mvexpr_evaluacion_especiales.valor_real
_N = 720


def _da_la_vuelta(e: A.Expr, var: str) -> bool:
    """Si θ solo aparece dentro de senos y cosenos como n·θ + número: entonces r se repite en cada vuelta."""
    if isinstance(e, A.Call) and e.name in ("sin", "cos") and var in mvexpr_walk.variables(e):
        u = e.args[0]
        v = [_valor(u, {var: x}) for x in (0.0, 1.0, 2.0, 3.5)]
        if None in v:
            return False
        k = v[1] - v[0]                                       # type: ignore[operator]
        return abs(k - round(k)) < 1e-12 and 0 < abs(round(k)) <= 12 and abs(v[2] - v[0] - 2 * k) < 1e-10 and abs(v[3] - v[0] - 3.5 * k) < 1e-10      # type: ignore[operator]
    if isinstance(e, A.Sym):
        return e.name != var
    partes = [x for x in (getattr(e, n, None) for n in ("left", "right", "arg", "base", "exponent", "radicand")) if isinstance(x, A.Expr)] + list(getattr(e, "args", ()))
    return all(_da_la_vuelta(x, var) for x in partes)


def _k_pi(k: Fraction) -> A.Expr:
    return A.Num(Fraction(0)) if not k else A.Mul(A.Num(k), A.Const("pi"))


def _cero_exacto(f: A.Expr, var: str, a: float, b: float) -> Fraction:
    """El cambio de signo entre a y b, como fracción de π comprobada en la fórmula."""
    fa = _valor(f, {var: a})
    for _ in range(60):
        m = (a + b) / 2
        fm = _valor(f, {var: m})
        if fm is None:
            raise UnsupportedError("la curva no existe en algún ángulo")
        if (fm > 0) == (fa > 0):                              # type: ignore[operator]
            a = m
        else:
            b = m
    k = Fraction(a / math.pi).limit_denominator(120)
    v = valores_exactos.en_corto(mvexpr_walk.substitute(f, var, _k_pi(k)))
    if abs(float(k) * math.pi - a) > 1e-9 or not (isinstance(v, A.Num) and v.value == 0):
        raise UnsupportedError("la curva pasa por el origen en un ángulo que no es una fracción de π: di entre qué ángulos se mide")
    return k


def _integral(e: A.Expr, var: str, a: A.Expr, b: A.Expr) -> A.Expr:
    r = C.calcular(C.Peticion("integrar", {"expr": _t(e), "var": var, "a": _t(a), "b": _t(b)}))
    if not isinstance(r.exacto_expr, A.Expr) or r.sello.verdict != "verificado":
        raise UnsupportedError("la integral de r² no me sale exacta")
    return r.exacto_expr


def _solo_tamano(r: A.Expr, var: str, letras: list[str]) -> None:
    """Falla si alguna letra cambia la forma de la curva."""
    for n in letras:                                      # cada una por separado: en a + b·cos θ importa cuál es mayor
        for k in (0.4, 2.0, 3.7):
            razones = []
            for x in (0.1, 0.7, 1.9, 3.3, 5.1):
                u, v = (_valor(r, {**{m: 1.3 for m in letras}, var: x, n: q}) for q in (1.0, k))
                if u is not None and v is not None and abs(u) > 1e-9:
                    razones.append(v / u)
            if not razones or min(razones) <= 0 or max(razones) - min(razones) > 1e-9 * max(razones):
                raise UnsupportedError(f"la letra {n} cambia la forma de la curva, no solo su tamaño: dale un valor")


def calcula(r: A.Expr, var: str, a: A.Expr | None, b: A.Expr | None, cuadrado: bool, trace: Trace) -> tuple[A.Expr, float | None, tuple[str, ...]]:
    """(el área, su valor si no hay letras, avisos). ``cuadrado``: lo que se da es r²."""
    letras = sorted(mvexpr_walk.variables(r) - {var})
    avisos: list[str] = []
    f = r
    if letras:
        _solo_tamano(r, var, letras)
        for n in letras:
            f = mvexpr_walk.substitute(f, n, A.Num(Fraction(1)))
        avisos.append(" y ".join(f"{n} > 0" for n in letras))
    trace.metodo("polares.area", "El área barrida desde el origen es ½·∫ r² dθ", why="cada trocito es un sector de radio r y ángulo dθ, y un sector mide ½·r²·dθ")
    al_cuadrado = r if cuadrado else A.Pow(r, A.Num(Fraction(2)))
    if a is not None and b is not None:
        va, vb = _valor(a, {}), _valor(b, {})
        if va is None or vb is None or not va < vb or vb - va > 2 * math.pi + 1e-9:
            raise C.error("BAD_INPUT", "los ángulos van de menor a mayor y como mucho dan una vuelta: si da más, la curva pasa dos veces por el mismo sitio")
        signos = [_valor(f, {var: va + (vb - va) * i / _N}) for i in range(1, _N)]
        if None in signos or min(signos) < -1e-9:             # type: ignore[type-var,operator]
            raise UnsupportedError("r se hace negativa entre esos ángulos y la curva pasa al lado contrario")
        trozos = [(a, b)]
        numero = _simpson(lambda x: _r2(f, var, x, cuadrado), va, vb)
        veces = Fraction(1, 2)
    else:
        if not _da_la_vuelta(f, var):
            raise UnsupportedError("la curva no se cierra en una vuelta: di entre qué ángulos se mide")
        trozos, veces = _una_vuelta(f, var, cuadrado, trace)
        numero = _simpson(lambda x: _hasta(f, var, x, cuadrado) ** 2, 0.0, 2 * math.pi)
    suma: A.Expr | None = None
    for x, y in trozos:
        parte = _integral(al_cuadrado, var, x, y)
        trace.regla("polares.integral", f"∫ de {_p(x)} a {_p(y)} de {_p(al_cuadrado)} = {_p(parte)}")
        suma = parte if suma is None else A.Add(suma, parte)
    area = valores_exactos.en_corto(A.Mul(A.Num(veces), suma))                                # type: ignore[arg-type]
    v = _valor(area, {n: 1.0 for n in letras})
    if v is None or abs(v - numero / 2) > 2e-4 * max(1.0, abs(v)):
        raise UnsupportedError("el área no concuerda con la que sale midiendo la curva")
    trace.verificacion("polares.medida", f"midiendo hasta dónde llega la curva en cada dirección sale {numero / 2:.5g}".replace(".", ",") + (f" con {' = '.join(letras)} = 1" if letras else ""))
    return area, None if letras else v, tuple(avisos)


def _r2(f: A.Expr, var: str, x: float, cuadrado: bool) -> float:
    v = _valor(f, {var: x})
    if v is None:
        raise UnsupportedError("la curva no existe en algún ángulo")
    return max(v, 0.0) if cuadrado else v * v


def _hasta(f: A.Expr, var: str, x: float, cuadrado: bool) -> float:
    u, w = _valor(f, {var: x}), _valor(f, {var: x + math.pi})
    if u is None or w is None:
        raise UnsupportedError("la curva no existe en algún ángulo")
    return math.sqrt(max(u, w, 0.0)) if cuadrado else max(u, -w, 0.0)


def _simpson(g, a: float, b: float) -> float:
    n = 4 * _N
    h = (b - a) / n
    return h / 3 * sum(g(a + i * h) * (1 if i in (0, n) else 4 if i % 2 else 2) for i in range(n + 1))


def _una_vuelta(f: A.Expr, var: str, cuadrado: bool, trace: Trace) -> tuple[list[tuple[A.Expr, A.Expr]], Fraction]:
    """Los ángulos que hay que integrar y por cuánto se multiplica."""
    vuelta = (_k_pi(Fraction(0)), _k_pi(Fraction(2)))
    xs = [2 * math.pi * (i + 0.37) / _N for i in range(_N)]
    v = [_valor(f, {var: x}) for x in xs]
    if None in v:
        raise UnsupportedError("la curva no existe en algún ángulo")
    otra = v[_N // 2:] + v[:_N // 2]
    tope = max(map(abs, v))                                    # type: ignore[arg-type]
    if min(v) > -1e-12 * tope and not cuadrado:               # type: ignore[operator]
        trace.regla("polares.vuelta", "r no es negativa en ningún ángulo: la curva se recorre una vez al dar la vuelta, de 0 a 2π")
        return [vuelta], Fraction(1, 2)
    if not cuadrado and all(abs(x + y) < 1e-9 * tope for x, y in zip(v, otra, strict=True)):      # type: ignore[operator]
        trace.regla("polares.media", f"r({var} + π) = −r({var}): la segunda media vuelta repite la curva, así que basta de 0 a π")
        return [(vuelta[0], _k_pi(Fraction(1)))], Fraction(1, 2)
    if not cuadrado and all(abs(x - y) < 1e-9 * tope for x, y in zip(v, otra, strict=True)):      # type: ignore[operator]
        trace.regla("polares.rosa", f"r({var} + π) = r({var}): donde r es negativa se dibuja el pétalo de enfrente; entre 0 y 2π sale cada pétalo una vez")
        return [vuelta], Fraction(1, 2)
    if cuadrado and not all(abs(x - y) < 1e-9 * tope for x, y in zip(v, otra, strict=True)):      # type: ignore[operator]
        raise UnsupportedError("los dos lados de la curva se montan uno sobre otro")
    if not cuadrado and any(x + y < -1e-9 * tope for x, y in zip(v, otra, strict=True)):           # type: ignore[operator]
        raise UnsupportedError("el lazo de la curva sale por fuera: di entre qué ángulos se mide")
    cortes = [_cero_exacto(f, var, xs[i - 1] if i else xs[-1] - 2 * math.pi, xs[i]) for i in range(_N) if (v[i] > 0) != (v[i - 1] > 0)]       # type: ignore[operator]
    trozos = []
    for a, b in zip(cortes, [*cortes[1:], cortes[0] + 2], strict=True):
        if (_valor(f, {var: float(a + b) / 2 * math.pi}) or 0.0) > 0:
            c = a - 2 if b > 2 else a                          # −2π/3 a 2π/3, mejor que 4π/3 a 8π/3
            trozos.append((_k_pi(c), _k_pi(b - (a - c))))
    trace.regla("polares.positiva", f"{'r²' if cuadrado else 'r'} es positiva entre " + " y entre ".join(f"{_p(valores_exactos.en_corto(a))} y {_p(valores_exactos.en_corto(b))}" for a, b in trozos)
                + ("" if cuadrado else ": ahí está el borde de fuera; donde es negativa, la curva hace un lazo por dentro"))
    return trozos, Fraction(1, 2)


def longitud(r: A.Expr, var: str, a: A.Expr | None, b: A.Expr | None, trace: Trace) -> tuple[A.Expr | None, float | None, tuple[str, ...]]:
    """(lo que mide la curva, su valor si no hay letras, avisos): ∫ √(r² + r′²) dθ. Sin forma exacta, solo el número."""
    letras = sorted(mvexpr_walk.variables(r) - {var})
    f = r
    if letras:
        _solo_tamano(r, var, letras)
        for n in letras:
            f = mvexpr_walk.substitute(f, n, A.Num(Fraction(1)))
    d = C.calcular(C.Peticion("derivar", {"expr": _t(f), "var": var})).exacto_expr
    if not isinstance(d, A.Expr):
        raise UnsupportedError("no me sale la derivada de r")

    def rapidez(x: float) -> float:
        u, v = _valor(f, {var: x}), _valor(d, {var: x})
        if u is None or v is None:
            raise UnsupportedError("la curva no existe en algún ángulo")
        return math.hypot(u, v)
    trace.metodo("polares.longitud", "La longitud es ∫ √(r² + r′²) dθ", why="en un ángulo dθ se avanza r·dθ alrededor del origen y r′·dθ alejándose de él")
    cerrada = a is None or b is None
    if cerrada:
        if not _da_la_vuelta(f, var):
            raise UnsupportedError("la curva no se cierra en una vuelta: di entre qué ángulos se mide")
        doble = all(abs(_valor(f, {var: x}) + _valor(f, {var: x + math.pi})) < 1e-10 for x in (0.013 + k * math.pi / 60 for k in range(120)))      # type: ignore[operator]
        a, b = _k_pi(Fraction(0)), _k_pi(Fraction(1 if doble else 2))
        trace.regla("polares.recorrido", "la segunda media vuelta repite la curva: de 0 a π" if doble else "la curva se recorre una vez de 0 a 2π")
    va, vb = _valor(a, {}), _valor(b, {})                     # type: ignore[arg-type]
    if va is None or vb is None or not va < vb:
        raise C.error("BAD_INPUT", "los ángulos van de menor a mayor")
    numero = _simpson(rapidez, va, vb)
    v2 = [rapidez(x) ** 2 for x in (va + (vb - va) * (k + 0.31) / 40 for k in range(40))]
    sale: A.Expr | None = None
    if max(v2) - min(v2) < 1e-10 * max(v2):                   # una circunferencia: siempre a la misma velocidad
        c = Fraction(v2[0]).limit_denominator(10000)
        if abs(float(c) - v2[0]) < 1e-9 * v2[0]:
            sale = A.Mul(A.Root(2, A.Num(c)), A.Sub(b, a))      # type: ignore[arg-type]
            trace.regla("polares.constante", f"r² + r′² = {_p(A.Num(c))} en todos los ángulos")
    elif cerrada and abs(vb - va - 2 * math.pi) < 1e-12 and (k := _media_vuelta(rapidez)) is not None:
        n, c = k
        sale = A.Mul(A.Num(Fraction(4)), A.Root(2, A.Num(2 * c)))
        trace.regla("polares.mitad", f"r² + r′² = {_p(A.Num(c))}·(1 + cos u), con u = {'' if n == 1 else n}{var} salvo un giro: es {_p(A.Num(2 * c))}·cos²(u/2), y |cos(u/2)| sumado en una vuelta da 4")
    if sale is None:
        try:
            sale = _integral(A.Root(2, A.Add(A.Pow(f, A.Num(Fraction(2))), A.Pow(d, A.Num(Fraction(2))))), var, a, b)       # type: ignore[arg-type]
        except Exception:  # noqa: BLE001 - queda el número
            sale = None
    if sale is not None:
        sale = valores_exactos.en_corto(sale)
        v = _valor(sale, {})
        if v is None or abs(v - numero) > 1e-5 * max(1.0, abs(v)):
            sale = None
    if sale is None:
        if letras:
            raise UnsupportedError("la longitud no me sale exacta: da un valor a la letra")
        return None, numero, ()
    trace.verificacion("polares.simpson", f"sumando trocitos sale {numero:.6g}".replace(".", ","))
    if letras:
        factor = _valor(r, {**{n: 1.0 for n in letras}, var: 0.7})
        if len(letras) != 1 or not factor or abs((_valor(r, {letras[0]: 2.0, var: 0.7}) or 0.0) / factor - 2) > 1e-9:
            raise UnsupportedError("la longitud no me sale exacta: da un valor a la letra")
        sale = valores_exactos.en_corto(A.Mul(sale, A.Sym(letras[0])))
    return sale, None if letras else numero, (f"{letras[0]} > 0",) if letras else ()


def _media_vuelta(rapidez) -> tuple[int, Fraction] | None:
    """(n, c) si r² + r′² es c·(1 + cos(n·θ + giro)); se compara en 97 ángulos, más de los que hacen falta para esas ondas."""
    m = 97
    s = [rapidez(2 * math.pi * i / m) ** 2 for i in range(m)]
    media = sum(s) / m
    c = Fraction(media).limit_denominator(10000)
    if abs(float(c) - media) > 1e-9 * media:
        return None
    for n in range(1, 13):
        p, q = (2 / m * sum(v * g(2 * math.pi * n * i / m) for i, v in enumerate(s)) for g in (math.cos, math.sin))
        if abs(math.hypot(p, q) - media) < 1e-9 * media:
            bien = all(abs(v - media - p * math.cos(2 * math.pi * n * i / m) - q * math.sin(2 * math.pi * n * i / m)) < 1e-9 * media for i, v in enumerate(s))
            return (n, c) if bien else None
    return None


def dibujo(f: A.Expr, var: str, a: A.Expr | None, b: A.Expr | None, cuadrado: bool, rellena: bool = False) -> C.Graph | None:
    """La curva en x, y; con letras no hay dibujo."""
    if mvexpr_walk.variables(f) - {var}:
        return None
    lo, hi = (_valor(a, {}), _valor(b, {})) if a is not None and b is not None else (0.0, 2 * math.pi)
    xs, ys, cortes = [], [], []
    dentro = True
    for i in range(_N + 1):
        t = lo + (hi - lo) * i / _N                            # type: ignore[operator]
        r = _valor(f, {var: t})
        if r is None or cuadrado and r < 0:
            dentro = False
            continue
        if not dentro and xs:
            cortes.append(len(xs))
        dentro = True
        r = math.sqrt(r) if cuadrado else r
        xs.append(r * math.cos(t))
        ys.append(r * math.sin(t))
    if len(xs) < 3:
        return None
    bordes = [0, *cortes, len(xs)]                             # cada trozo barre desde el origen
    zonas = tuple(C.Serie("Área", (0.0, *xs[i:j], 0.0), (0.0, *ys[i:j], 0.0)) for i, j in zip(bordes, bordes[1:], strict=False) if j - i > 1) if rellena else ()
    return C.Graph((C.Serie("Curva", tuple(xs), tuple(ys), tuple(cortes)),), "x", "y", "la curva en el plano, con el origen en (0, 0)", zonas=zonas)


__all__ = ["calcula", "dibujo", "longitud"]
