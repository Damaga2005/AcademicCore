# SPDX-License-Identifier: MIT
"""What Barrow's rule needs before it may be applied, checked instead of assumed.

``∫_a^b f = F(b) - F(a)`` holds when ``f`` is continuous on ``[a, b]`` **and** ``F`` is
an antiderivative of ``f`` on the whole interval, which in particular means
continuous on it. Both conditions used to be taken for granted, and both failed
on exam-level inputs (found 2026-10-05, auditing against SymPy):

* **a pole of the integrand between the probe points.** The old check evaluated
  ``f`` at 17 equally spaced points. ``1/(x - 1/10)`` on ``[0, 1]`` and ``tan(x)`` on
  ``[0, 2]`` have their pole off that grid, so Barrow returned a finite number —
  ``2.197`` and ``0.877`` — for integrals that diverge.
* **a jump of the antiderivative.** The universal substitution produces terms
  like ``atan(tan(x/2))``, a correct antiderivative on each interval between odd
  multiples of ``π`` and discontinuous at them. ``∫_0^{2π} sin(x)·sin(x)`` came out
  ``0`` instead of ``π``, and ``∫_0^{2π} dx/(2 + cos x)`` ``0`` instead of ``2π/√3``.

The fix is structural. The *dangerous* subexpressions are read off the tree —
every denominator, every base of a negative or fractional power, every argument
of ``ln``, every ``cos`` hidden in a ``tan`` — and their zeros on the interval are
located; a zero is a singularity of ``f`` (refuse: the integral is improper) or a
removable point, and a zero of a danger of ``F`` is a candidate jump, whose size
is measured and subtracted. A final check against an adaptive quadrature that
shares nothing with the symbolic path decides whether the value may be shown.

Spec: MATH_LAB, precondiciones verificadas de la regla de Barrow (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: peligros, ceros, ceros_numericos, RaizNumerica, raiz_certificada, sin_ceros_en, no_cubiertos, es_singular, puntos_singulares, Salto, saltos, cuadratura.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales

#: grid used to bracket the zeros of a dangerous subexpression
MALLA = 4000
MAX_PELIGROS = 400


def _valor(e: mx.Expr, var: str, x: float) -> float | None:
    try:
        v = mx.evaluate(e, {var: x})
    except Exception:  # noqa: BLE001 - a point where it does not evaluate
        return None
    if v is None or not math.isfinite(v.real) or abs(v.imag) > 1e-9 * max(1.0, abs(v.real)):
        return None
    return v.real if mvexpr_evaluacion_especiales._en_los_reales(e, {var: x}) else None      # e^x·ln x en −20 es casi real, y no existe


def peligros(e: mx.Expr, var: str) -> list[mx.Expr]:
    """The subexpressions whose zeros can make ``e`` undefined or discontinuous."""
    salida: list[mx.Expr] = []

    def visita(n: mx.Expr) -> None:
        if var not in mx.variables(n):
            return
        if isinstance(n, mx.Div):
            salida.append(n.right)
        elif isinstance(n, mx.Pow):
            k = mx.exact_value(n.exponent)
            if k is None or k < 0 or getattr(k, "denominator", 1) != 1:
                salida.append(n.base)
        elif isinstance(n, mx.Root):
            salida.append(n.radicand)
        elif isinstance(n, mx.Call) and n.args:
            u = n.args[-1]
            if n.name in ("tan", "sec"):
                salida.append(mx.Call("cos", (u,)))
            elif n.name in ("cot", "csc"):
                salida.append(mx.Call("sin", (u,)))
            elif n.name in ("coth", "csch"):
                salida.append(mx.Call("sinh", (u,)))
            elif n.name in ("ln", "log", "log10"):
                salida.append(u)
            elif n.name in ("asin", "acos", "atanh"):
                salida.append(mx.Sub(mx.ONE, mx.Pow(u, mx.Num(2))))
            elif n.name == "acosh":
                salida.append(mx.Sub(u, mx.ONE))
            elif n.name in ("floor", "ceil", "sign"):
                # a jump wherever the argument crosses an integer (or 0 for sign)
                salida.append(u if n.name == "sign" else mx.Call("sin", (mx.Mul(mx.PI, u),)))
        for hijo in _hijos(n):
            visita(hijo)

    visita(e)
    return salida


def _hijos(n: mx.Expr):
    for nombre in ("left", "right", "base", "exponent", "arg", "radicand"):
        h = getattr(n, nombre, None)
        if isinstance(h, mx.Expr):
            yield h
    if isinstance(n, mx.Call):
        yield from n.args


def ceros(g: mx.Expr, var: str, a: float, b: float, juntos: bool = False) -> list[float]:
    """The zeros of ``g`` on ``[a, b]``, from a fine grid, refined.

    A zero is found where ``g`` changes sign, where it stops being evaluable (the
    edge of a domain), or where ``|g|`` has a local minimum that refines to 0 — the
    last one catches double roots such as ``(x - 1)^2``, which do not change sign.
    Con ``juntos`` no se quita ninguno por estar cerca de otro.
    """
    if b <= a:
        return []
    if var not in mx.variables(g):
        # constante: o no se anula nunca, o es 0 en todo el intervalo (se avisa con a)
        v = _valor(g, var, a)
        return [a] if v == 0 else []
    h = (b - a) / MALLA
    xs = [a + i * h for i in range(MALLA + 1)]
    ys = [_valor(g, var, x) for x in xs]
    escala = max((abs(y) for y in ys if y is not None), default=1.0) or 1.0
    encontrados: list[float] = []
    for i in range(MALLA):
        y0, y1 = ys[i], ys[i + 1]
        if y0 is None or y1 is None:
            # only the EDGES of a region where g does not exist: every node inside
            # it was being reported, hundreds of «zeros» for x^(2/3) on [-1, 0]
            if (y0 is None) != (y1 is None):
                encontrados.append(_borde(g, var, xs[i], xs[i + 1], y0 is None))
            continue
        if y0 == 0:
            encontrados.append(xs[i])
        elif y0 * y1 < 0:
            encontrados.append(_biseccion(g, var, xs[i], xs[i + 1]))
    if ys[-1] == 0:
        encontrados.append(b)
    for i in range(1, MALLA):
        y_1, y0, y1 = ys[i - 1], ys[i], ys[i + 1]
        if None in (y_1, y0, y1):
            continue
        # mínimo local de |g|, estricto al menos por un lado: en una meseta (|g|
        # constante) cada nodo cumplía la condición y lanzaba una búsqueda áurea
        if abs(y0) <= abs(y_1) and abs(y0) <= abs(y1) and y_1 * y1 > 0 and                 (abs(y0) < abs(y_1) or abs(y0) < abs(y1)):
            x, v = _minimo(g, var, xs[i - 1], xs[i + 1])
            if v is not None and abs(v) <= 1e-9 * escala:
                encontrados.append(x)
    return sorted(encontrados) if juntos else _unicos(sorted(encontrados), h)


def _biseccion(g, var, lo, hi):
    flo = _valor(g, var, lo)
    for _ in range(80):
        mid = (lo + hi) / 2
        fm = _valor(g, var, mid)
        if fm is None or fm == 0:
            return mid
        if (fm < 0) == (flo < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def _borde(g, var, lo, hi, izquierda_indefinida):
    for _ in range(80):
        mid = (lo + hi) / 2
        indefinido = _valor(g, var, mid) is None
        if indefinido == izquierda_indefinida:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _minimo(g, var, lo, hi):
    """Golden-section search of ``|g|`` on ``[lo, hi]``."""
    r = (math.sqrt(5) - 1) / 2
    c, d = hi - r * (hi - lo), lo + r * (hi - lo)
    for _ in range(100):
        fc, fd = _valor(g, var, c), _valor(g, var, d)
        if fc is None or fd is None:
            break
        if abs(fc) < abs(fd):
            hi, d = d, c
            c = hi - r * (hi - lo)
        else:
            lo, c = c, d
            d = lo + r * (hi - lo)
    x = (lo + hi) / 2
    return x, _valor(g, var, x)


def _unicos(xs: list[float], h: float) -> list[float]:
    salida: list[float] = []
    for x in xs:
        if not salida or abs(x - salida[-1]) > 2 * h:
            salida.append(x)
    return salida


def ceros_numericos(f: mx.Expr, var: str, a: float, b: float) -> list[float]:
    """Points of ``[a, b)`` where ``f`` is defined and vanishes, found numerically.

    Not an answer to show as exact: a CHECK on an exact answer. A list of exact
    solutions that misses one of these is incomplete, and has to say so.
    """
    escala = 1.0
    salida = []
    for c in sorted(ceros(f, var, a, b, juntos=True) + _junto_a_los_peligros(f, var, a, b)):
        if not (a <= c < b):
            continue
        v = _valor(f, var, c)
        if v is None:
            continue
        cerca = [_valor(f, var, c + d) for d in (-1e-4, 1e-4)]
        escala = max([1.0] + [abs(y) for y in cerca if y is not None])
        if abs(v) <= 1e-9 * escala and (not salida or abs(c - salida[-1]) > 1e-6 * max(1.0, abs(c))):
            salida.append(c)
    return salida


def _junto_a_los_peligros(f: mx.Expr, var: str, a: float, b: float) -> list[float]:
    """Los cambios de signo pegados a una asíntota o al borde del dominio, donde la malla no llega.

    ``tan(3x) + eˣ⁻³ = 2`` tiene una solución a dos centésimas de cada asíntota, y ``ln(x+1) − x³ − …`` una a cuatro milésimas
    de ``x = −1``: caen en la misma celda que el salto y no se veían. Se mira a distancias cada vez más cortas de cada punto."""
    h = (b - a) / MALLA
    puntos = sorted({round(c, 12) for g in peligros(f, var) for c in ceros(g, var, a - 2 * h, b + 2 * h)}, key=abs)[:MAX_PELIGROS]
    salida = []
    for c in puntos:
        for lado in (-1, 1):
            antes = None
            d = 3 * h
            while d > 1e-10 * max(1.0, abs(c)):
                x = c + lado * d
                y = _valor(f, var, x)
                if y == 0:
                    salida.append(x)
                elif antes is not None and y is not None and antes[1] * y < 0:
                    salida.append(_biseccion(f, var, *sorted((antes[0], x))))
                antes = None if y is None or y == 0 else (x, y)
                d *= 0.6
    return [x for x in salida if a <= x < b]


@dataclass(frozen=True)
class RaizNumerica:
    """A root known to lie in ``[valor - error, valor + error]``.

    ``certificada`` is True when that interval comes from a sign change of a
    continuous function — Bolzano then guarantees a root inside it, and the
    bisection narrows it to the last bit. A double root (the curve touches 0
    without crossing) has no sign change; it is found by minimising ``|f|`` and
    its ``error`` is an estimate, said as such.
    """

    valor: float
    error: float
    certificada: bool


def raiz_certificada(f: mx.Expr, var: str, c: float, ancho: float = 1e-3) -> RaizNumerica:
    """Bracket and bisect around an approximate root ``c``."""
    lo, hi = c - ancho, c + ancho
    flo, fhi = _valor(f, var, lo), _valor(f, var, hi)
    for _ in range(12):
        if flo is not None and fhi is not None and flo * fhi < 0:
            break
        ancho /= 4
        lo, hi = c - ancho, c + ancho
        flo, fhi = _valor(f, var, lo), _valor(f, var, hi)
    if flo is None or fhi is None or flo * fhi >= 0:
        return RaizNumerica(c, max(1e-8, abs(c) * 1e-8), False)
    for _ in range(200):
        medio = (lo + hi) / 2
        if medio in (lo, hi):
            break
        fm = _valor(f, var, medio)
        if fm is None:
            break
        if fm == 0:
            lo = hi = medio
            break
        if (fm < 0) == (flo < 0):
            lo, flo = medio, fm
        else:
            hi = medio
    return RaizNumerica((lo + hi) / 2, max((hi - lo) / 2, 1e-16 * max(1.0, abs(lo))), True)


def sin_ceros_en(f: mx.Expr, var: str, a: float, b: float) -> bool:
    """Whether ``f`` has no zero on ``[a, b]``, by a bound on its derivative.

    On a grid of step ``h`` every point is within ``h/2`` of a node, so if
    ``min|f(node)| > M·h/2`` with ``M`` a bound on ``|f'|``, ``f`` cannot reach 0.
    ``M`` is the largest sampled ``|f'|`` on a grid four times finer, doubled. It
    is only claimed where ``f`` is defined on the whole interval.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as Dv

    try:
        derivada = Dv.differentiate(f, var)
    except Exception:  # noqa: BLE001
        return False
    n = 4000
    h = (b - a) / n
    minimo = math.inf
    for i in range(n + 1):
        v = _valor(f, var, a + i * h)
        if v is None:
            return False
        minimo = min(minimo, abs(v))
    pendiente = 0.0
    for i in range(4 * n + 1):
        d = _valor(derivada, var, a + i * h / 4)
        if d is None:
            return False
        pendiente = max(pendiente, abs(d))
    return minimo > 2 * pendiente * h / 2 + 1e-12


def no_cubiertos(raices: list[float], valores: list[tuple[float, float]],
                 tolerancia: float = 1e-6, f: mx.Expr | None = None, var: str = "x") -> list[float]:
    """The roots not of the form ``base + k·paso`` for any ``(base, paso)`` given.

    With ``f``, a root next to a given one is also covered when ``f`` is lost in
    rounding all the way between them: (1 − cos x)² is 5·10⁻¹⁷ at x = 10⁻⁴, and
    the scan reported that as another solution beside x = 0.
    """
    def llano(r: float, cerca: float) -> bool:
        if f is None or not 0 < abs(r - cerca) < 1e-2:
            return False
        def y(x: float) -> float:
            v = mx.valor_real(f, {var: x})
            return math.inf if v is None else abs(v)
        escala = max([1.0] + [v for v in (y(cerca + 0.3), y(cerca - 0.7)) if v < math.inf])
        return all(y(r + (cerca - r) * t) < 1e-14 * escala for t in (0.0, 0.2, 0.4, 0.6, 0.8))

    faltan = []
    for r in raices:
        cubierta = False
        for base, paso in valores:
            if paso:
                cerca = base + round((r - base) / paso) * paso
            else:
                cerca = base
            cubierta = abs(r - cerca) < tolerancia or llano(r, cerca)
            if cubierta:
                break
        if not cubierta:
            faltan.append(r)
    return faltan


# ---------------------------------------------------------------------------
# the integrand: singular, removable, or fine
# ---------------------------------------------------------------------------


def es_singular(f: mx.Expr, var: str, c: float, lados=(-1, 1)) -> bool:
    """Whether ``f`` is unbounded (or undefined on a side) near ``c``.

    A removable point such as ``sin(x)/x`` at 0 keeps ``|f|`` bounded as the
    distance shrinks; a pole makes it grow without bound.
    """
    valores = []
    for d in (1e-3, 1e-5, 1e-7):
        cerca = [_valor(f, var, c + signo * d) for signo in lados]
        if any(v is None for v in cerca):
            return True
        valores.append(max(abs(v) for v in cerca))
    return valores[2] > 50 * max(1.0, valores[0])


def puntos_singulares(f: mx.Expr, var: str, a: float, b: float) -> list[float]:
    """Points of ``[a, b]`` where the integrand is unbounded or undefined."""
    candidatos = sorted({round(c, 12) for g in peligros(f, var)
                         for c in ceros(g, var, a, b)})
    # at an END of the interval only the inside matters: x^(1/3) does not exist
    # left of 0, and that was refusing ∫_0^8 x^(1/3) as improper (2026-10-06)
    def lados_de(c):
        if abs(c - a) < 1e-12:
            return (1,)
        if abs(c - b) < 1e-12:
            return (-1,)
        return (-1, 1)

    malos = [c for c in candidatos if es_singular(f, var, c, lados_de(c))]
    # a region where f does not evaluate at all (ln of a negative, for instance)
    paso = (b - a) / 400 if b > a else 0
    for i in range(401):
        x = a + i * paso
        if _valor(f, var, x) is None and not any(abs(x - m) < 1e-6 for m in malos):
            if not any(abs(x - c) < 1e-9 for c in candidatos) or es_singular(f, var, x):
                malos.append(x)
                break
    return sorted(malos)


# ---------------------------------------------------------------------------
# the antiderivative: its jumps
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Salto:
    punto: float
    tamano: float


def saltos(F: mx.Expr, f: mx.Expr, var: str, a: float, b: float) -> list[Salto]:
    """Jumps of ``F`` inside ``(a, b)``: ``lim F(c+) - lim F(c-)``, measured.

    ``F(c+ε) - F(c-ε) = J + 2ε·f(c) + O(ε³)`` when ``F' = f`` on both sides, so the
    jump is that difference minus ``2ε·f(c)``. Two values of ``ε`` are compared: a
    real jump does not depend on ``ε``, a continuous point gives 0 in both.
    """
    salida: list[Salto] = []
    candidatos = sorted({round(c, 12) for g in peligros(F, var)
                         for c in ceros(g, var, a, b)})
    for c in candidatos:
        if not (a < c < b):
            continue
        fc = _valor(f, var, c)
        estimaciones = []
        for eps in (1e-5, 1e-6):
            mas, menos = _valor(F, var, c + eps), _valor(F, var, c - eps)
            if mas is None or menos is None:
                break
            estimaciones.append(mas - menos - 2 * eps * (fc or 0.0))
        if len(estimaciones) == 2 and abs(estimaciones[1]) > 1e-7:
            salida.append(Salto(c, estimaciones[1]))
    return salida


# ---------------------------------------------------------------------------
# the independent second path
# ---------------------------------------------------------------------------


_NODOS_K = (0.991455371120813, 0.949107912342759, 0.864864423359769,
            0.741531185599394, 0.586087235467691, 0.405845151377397,
            0.207784955007898, 0.0)
_PESOS_K = (0.022935322010529, 0.063092092629979, 0.104790010322250,
            0.140653259715525, 0.169004726639267, 0.190350578064785,
            0.204432940075298, 0.209482141084728)
_PESOS_G = (0.0, 0.129484966168870, 0.0, 0.279705391489277, 0.0,
            0.381830050505119, 0.0, 0.417959183673469)


def _gk15(f, a, b):
    centro, radio = (a + b) / 2, (b - a) / 2
    k = g = 0.0
    for x, wk, wg in zip(_NODOS_K, _PESOS_K, _PESOS_G):
        puntos = (centro,) if x == 0.0 else (centro - radio * x, centro + radio * x)
        for p in puntos:
            v = f(p)
            if v is None:
                raise ValueError
            k += wk * v
            g += wg * v
    return k * radio, abs(k - g) * radio


def cuadratura(f: mx.Expr, var: str, a: float, b: float,
               tolerancia: float = 1e-11) -> tuple[float, float] | None:
    """Adaptive Gauss–Kronrod (7-15): ``(value, error estimate)`` or ``None``.

    Shares nothing with the symbolic path — no antiderivative, no simplification —
    which is what makes it a second path in the sense of §5.3.
    """
    def evalua(x):
        return _valor(f, var, x)

    pila = [(a, b)]
    total = error = 0.0
    evaluaciones = 0
    while pila:
        lo, hi = pila.pop()
        try:
            valor, err = _gk15(evalua, lo, hi)
        except ValueError:
            return None
        evaluaciones += 15
        if evaluaciones > 200_000:
            return None
        if err <= max(tolerancia * abs(valor), 1e-14) or hi - lo < 1e-9 * max(1.0, abs(b - a)):
            total += valor
            error += err
        else:
            mid = (lo + hi) / 2
            pila.extend([(lo, mid), (mid, hi)])
    return total, error
