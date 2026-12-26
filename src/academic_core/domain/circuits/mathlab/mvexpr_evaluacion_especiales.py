# SPDX-License-Identifier: MIT
"""Funciones especiales y evaluacion numerica, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_evaluacion_especiales.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: evaluate, valor_real.
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction
from functools import lru_cache

from academic_core.domain.circuits.mathlab.mvexpr_base import (MAX_DEPTH)
from academic_core.domain.circuits.mathlab.expresiones_ast import (Add, Call, Const, Div, Expr, Integral, Mul, Neg, Num, Pow, RealRoot, Root, RootSum, Sub, Sum, Sym)
from academic_core.domain.circuits.mathlab.mvexpr_valor_exacto import (_CONST_NUMERIC, _lambert, _raices_rootsum, _raiz_real, _real, _reciproca)


def _integral_0(f, x: float, n: int = 2000) -> float:
    """∫₀ˣ f por Simpson compuesto (para las especiales con |x| grande)."""
    if x == 0:
        return 0.0
    h = x / n
    s = f(0.0) + f(x)
    for k in range(1, n):
        s += (4 if k % 2 else 2) * f(k * h)
    return s * h / 3


def _serie(term, x: float, maximo: int = 400) -> float:
    total, n = 0.0, 0
    while n < maximo:
        t = term(n, x)
        total += t
        if abs(t) < 1e-17 * max(1.0, abs(total)) and n > 3:
            break
        n += 1
    return total


_EULER_GAMMA = 0.5772156649015329


def _erfi(x: float) -> float:
    if abs(x) > 6:
        return _integral_0(lambda t: 2 / math.sqrt(math.pi) * math.exp(t * t), x, 20000)
    return 2 / math.sqrt(math.pi) * _serie(
        lambda n, y: y ** (2 * n + 1) / (math.factorial(n) * (2 * n + 1)), x)


def _si(x: float) -> float:
    if abs(x) > 1e4:
        # asintótica: Si(x) = π/2 − cos x/x·(1 − 2/x²) − sin x/x²·(1 − 6/x²); con
        # x = 2¹⁰⁰⁰ la cuadratura pedía 10³⁰⁰ nodos y colgaba (auditoría 2026-10-12)
        s = 1.0 if x > 0 else -1.0
        y = abs(x)
        return s * (math.pi / 2 - math.cos(y) / y * (1 - 2 / y ** 2)
                    - math.sin(y) / y ** 2 * (1 - 6 / y ** 2))
    if abs(x) > 12:
        return _integral_0(lambda t: math.sin(t) / t if t else 1.0, x, max(2000, int(abs(x) * 60)))
    return _serie(lambda n, y: (-1) ** n * y ** (2 * n + 1) /
                  ((2 * n + 1) * math.factorial(2 * n + 1)), x)


def _ci(x: float) -> float:
    if x <= 0:
        raise ValueError("Ci solo para x > 0")
    if x > 1e4:
        return math.sin(x) / x * (1 - 2 / x ** 2) - math.cos(x) / x ** 2 * (1 - 6 / x ** 2)
    if x > 12:
        return _EULER_GAMMA + math.log(x) + _integral_0(
            lambda t: (math.cos(t) - 1) / t if t else 0.0, x, max(2000, int(x * 60)))
    return _EULER_GAMMA + math.log(x) + _serie(
        lambda n, y: 0.0 if n == 0 else (-1) ** n * y ** (2 * n) / (2 * n * math.factorial(2 * n)), x)


def _factorial(x: float) -> float:
    if x < 0 and x == int(x):
        raise ValueError("factorial de un entero negativo")
    return math.gamma(x + 1)


def _suma(e: "Sum", env: dict, depth: int) -> complex:
    """Σ con extremos enteros; con ``oo`` arriba, hasta que los términos dejan de
    contar (y si no dejan de contar en 2000, no es un valor: ValueError)."""
    lo = _eval(e.lower, env, depth + 1)
    if lo.imag or lo.real != int(lo.real):
        raise ValueError("extremo inferior de la suma no entero")
    k = int(lo.real)
    if e.upper == Const("oo"):
        total, pequenos = 0j, 0
        for j in range(k, k + 2000):
            t = _eval(e.body, {**env, e.var: j}, depth + 1)
            total += t
            pequenos = pequenos + 1 if abs(t) <= 1e-17 * max(abs(total), 1e-300) else 0
            if pequenos >= 8:
                return total
        raise ValueError("la serie no converge numéricamente en 2000 términos")
    hi = _eval(e.upper, env, depth + 1)
    if hi.imag or hi.real != int(hi.real) or hi.real - k > 100000:
        raise ValueError("extremo superior de la suma no entero o demasiado lejano")
    return sum((_eval(e.body, {**env, e.var: j}, depth + 1) for j in range(k, int(hi.real) + 1)),
               0j)


def _ei(x: float) -> float:
    if x == 0:
        raise ValueError("Ei(0) no existe")
    if x < -1:
        # Ei(x) = −E₁(−x), y E₁ por su fracción continua: la serie alterna en −x
        # se come las cifras (Ei(−39.9) salía 0.019 en vez de −1e−19)
        z, f = -x, 0.0
        for k in range(300, 0, -1):
            f = k * k / (z + 2 * k + 1 - f)
        return -math.exp(-z) / (z + 1 - f)
    if abs(x) > 40:
        # serie asintótica e^x/x·Σ k!/x^k, cortada en su término mínimo (k ≈ |x|):
        # el error es del orden de e^(−|x|) relativo, por debajo del redondeo
        total, t = 1.0, 1.0
        for k in range(1, int(abs(x))):
            t *= k / x
            total += t
        return math.exp(x) / x * total
    return _EULER_GAMMA + math.log(abs(x)) + _serie(
        lambda n, y: 0.0 if n == 0 else y ** n / (n * math.factorial(n)), x)


def _fresnel(x: float, seno: bool) -> float:
    if abs(x) > 100:
        # ∫₀^x sin t², ∫₀^x cos t² para x grande: √(π/8) más la cola asintótica
        s, y = (1.0 if x > 0 else -1.0), abs(x)
        base = math.sqrt(math.pi / 8)
        if seno:
            return s * (base - math.cos(y * y) / (2 * y) - math.sin(y * y) / (4 * y ** 3))
        return s * (base + math.sin(y * y) / (2 * y) - math.cos(y * y) / (4 * y ** 3))
    if abs(x) > 5:
        return _integral_0(lambda t: math.sin(t * t) if seno else math.cos(t * t), x,
                           max(4000, int(x * x * 80)))
    if seno:
        return _serie(lambda n, y: (-1) ** n * y ** (4 * n + 3) /
                      (math.factorial(2 * n + 1) * (4 * n + 3)), x)
    return _serie(lambda n, y: (-1) ** n * y ** (4 * n + 1) /
                  (math.factorial(2 * n) * (4 * n + 1)), x)


def _gamma(x: float) -> float:
    if x <= 0 and x == int(x):
        raise ValueError("Γ tiene un polo en los enteros ≤ 0")
    return math.gamma(x)


def _sin_menos_cero(v: complex) -> complex:
    """−1 llega como (−1, −0) y el logaritmo se iba a −πi: el valor principal de ln(−1) es +πi."""
    return complex(v.real, v.imag + 0.0)


def _ln(v: complex) -> complex:
    return cmath.log(_sin_menos_cero(complex(v)))


def _log10(v: complex) -> complex:
    return cmath.log10(_sin_menos_cero(complex(v)))


_FN_NUMERIC = {
    "W": lambda z: complex(_lambert(_real(z), 0)),
    "Wm1": lambda z: complex(_lambert(_real(z), -1)),
    "erf": lambda z: complex(math.erf(_real(z))),
    "gamma": lambda z: complex(_gamma(_real(z))),
    "erfi": lambda z: complex(_erfi(_real(z))),
    "Si": lambda z: complex(_si(_real(z))),
    "Ci": lambda z: complex(_ci(_real(z))),
    "Ei": lambda z: complex(_ei(_real(z))),
    "factorial": lambda z: complex(_factorial(_real(z))),
    "FresnelS": lambda z: complex(_fresnel(_real(z), True)),
    "FresnelC": lambda z: complex(_fresnel(_real(z), False)),
    "heaviside": lambda z: complex(1.0 if _real(z) > 0 else (0.0 if _real(z) < 0 else 0.5)),
    "sin": cmath.sin, "cos": cmath.cos, "tan": cmath.tan,
    # cot, sec and csc are reciprocals, and the trig engine produces them: a
    # verification that could not evaluate them would silently check nothing.
    "cot": lambda z: _reciproca(cmath.tan(z)),
    "sec": lambda z: _reciproca(cmath.cos(z)),
    "csc": lambda z: _reciproca(cmath.sin(z)),
    "asin": cmath.asin, "acos": cmath.acos, "atan": cmath.atan,
    "sinh": cmath.sinh, "cosh": cmath.cosh, "tanh": cmath.tanh,
    # same reasoning for the hyperbolic reciprocals: T-14 emits them
    "coth": lambda z: _reciproca(cmath.tanh(z)),
    "sech": lambda z: _reciproca(cmath.cosh(z)),
    "csch": lambda z: _reciproca(cmath.sinh(z)),
    "asinh": cmath.asinh, "acosh": cmath.acosh, "atanh": cmath.atanh,
    "exp": cmath.exp, "ln": _ln, "log10": _log10,
    "abs": lambda z: complex(abs(z)),
    "sign": lambda z: complex(0 if z == 0 else (1 if z.real > 0 else -1)),
    "floor": lambda z: complex(math.floor(z.real), 0),
    "ceil": lambda z: complex(math.ceil(z.real), 0),
}


def evaluate(e: Expr, env: dict[str, complex | float | int | Fraction] | None = None) -> complex | None:
    """Numeric value, or ``None`` when undefined/unclosed.

    Used only to *verify* (§5.3) and to draw graphs (§6). A displayed exact
    result never comes from here.
    """
    env = env or {}
    try:
        f = _compilada(e)
    except (TypeError, RecursionError, ValueError):
        f = None                       # no hashable o demasiado profunda: el intérprete
    try:
        return f(env) if f is not None else _eval(e, env, 0)
    except (ArithmeticError, ValueError, OverflowError, RecursionError):
        return None


_COMPILADAS: dict[int, tuple] = {}


def _compilada(e: "Expr"):
    """Caché por identidad: el hash de un dataclass congelado recorre el árbol entero
    en cada llamada y costaba tanto como evaluarlo. Se guarda la expresión junto a
    su clausura para que su id no pueda reutilizarse mientras esté en la caché."""
    hit = _COMPILADAS.get(id(e))
    if hit is not None and hit[0] is e:
        return hit[1]
    if len(_COMPILADAS) > 8192:
        _COMPILADAS.clear()
    f = _compilar(e)
    _COMPILADAS[id(e)] = (e, f)
    return f


def _compilar(e: "Expr"):
    """La expresión como clausura ``env → complex`` con la MISMA semántica que
    :func:`_eval` (mismos errores, mismas ramas). Evaluar el árbol nodo a nodo con
    isinstance costaba ~30 µs por punto; las búsquedas de ceros y las cuadraturas
    piden cientos de miles de puntos (una integral tardaba 70 s en eso)."""
    return _comp(e, 0)


def _comp(e, depth):
    if depth > MAX_DEPTH:
        raise ValueError("too deep")
    if isinstance(e, Num):
        v = complex(e.value.numerator / e.value.denominator)
        return lambda env: v
    if isinstance(e, Const):
        v = _CONST_NUMERIC[e.name]
        return lambda env: v
    if isinstance(e, Sym):
        nombre = e.name

        def sym(env):
            if nombre not in env:
                raise ValueError(f"variable libre {nombre}")
            return complex(env[nombre])
        return sym
    if isinstance(e, Neg):
        a = _comp(e.arg, depth + 1)
        return lambda env: -a(env)
    if isinstance(e, (Add, Sub, Mul, Pow)):
        a, b = _comp(e.left if not isinstance(e, Pow) else e.base, depth + 1), \
            _comp(e.right if not isinstance(e, Pow) else e.exponent, depth + 1)
        if isinstance(e, Add):
            return lambda env: a(env) + b(env)
        if isinstance(e, Sub):
            return lambda env: a(env) - b(env)
        if isinstance(e, Mul):
            return lambda env: a(env) * b(env)
        return lambda env: a(env) ** b(env)
    if isinstance(e, Div):
        a, b = _comp(e.left, depth + 1), _comp(e.right, depth + 1)

        def div(env):
            d = b(env)
            if d == 0:
                raise ZeroDivisionError("división por cero")
            return a(env) / d
        return div
    if isinstance(e, Root):
        a, n = _comp(e.radicand, depth + 1), e.degree

        def raiz(env):
            r = a(env)
            if r.imag != 0:
                return _croot(r, n)
            if r.real < 0:
                if n % 2 == 0:
                    raise ValueError("raíz par de un número negativo")
                return -((-r.real) ** (1.0 / n))
            return r.real ** (1.0 / n)
        return raiz
    if isinstance(e, Call):
        if e.name == "log":
            base, arg = _comp(e.args[0], depth + 1), _comp(e.args[1], depth + 1)

            def log(env):
                bb, aa = base(env), arg(env)
                if bb in (0, 1):
                    raise ValueError("base de logaritmo inválida")
                if aa == 0:
                    raise ValueError("logaritmo de cero")
                return _ln(aa) / _ln(bb)
            return log
        if e.name not in _FN_NUMERIC:
            raise ValueError(f"función no evaluable {e.name}")
        fn, a = _FN_NUMERIC[e.name], _comp(e.args[0], depth + 1)
        if e.name == "ln":
            def ln(env):
                v = a(env)
                if v == 0:
                    raise ValueError("logaritmo de cero")
                return fn(v)
            return ln
        return lambda env: fn(a(env))
    if isinstance(e, RootSum):
        # the roots do not depend on env: found once, at compile time, and the
        # seal evaluates at dozens of points against the same compiled closure
        zs = _raices_rootsum(e)
        cuerpo = _comp(e.cuerpo, depth + 1)
        var = e.var

        def suma_raices(env):
            total = 0j
            for z in zs:
                total += cuerpo({**env, var: z})
            # the REAL part: d/dy Re = Re d/dy = Re f = f for real f, so this is
            # always a real primitive where the sum is smooth (proven in the
            # prototype, not assumed)
            return complex(total.real)
        return suma_raices
    # integrales y demás: el intérprete da el error de siempre
    return lambda env: _eval(e, env, depth)


def valor_real(e: Expr, env: dict[str, complex | float | int | Fraction] | None = None
              ) -> float | None:
    """The real value when there is one, and ``None`` when there is not.

    :func:`evaluate` answers in COMPLEX numbers for everything — ``Num(0)`` arrives
    as ``0j`` — because it exists to *verify* (§5.3), not to decide. So a guard like
    ``isinstance(valor, complex)`` rejects every single comparison and says nothing
    about why anything was rejected, which is how ``x = pi + 2k·pi`` and
    ``x = -pi + 2k·pi`` stayed two families when they are one.

    This is the accessor for the other question: «is this a real number, and which?».
    The imaginary part is allowed to be rounding and nothing else.
    """
    valor = evaluate(e, env)
    if valor is None:
        return None
    if isinstance(valor, complex) and abs(valor.imag) > 1e-12:
        return None
    if env and not _en_los_reales(e, env):
        return None
    return float(valor.real if isinstance(valor, complex) else valor)


#: Dónde existe cada función en los reales. Fuera, cmath da un complejo.
_EXISTE = {"ln": lambda v: v > 0, "log10": lambda v: v > 0, "log": lambda v: v > 0,
           "asin": lambda v: abs(v) <= 1, "acos": lambda v: abs(v) <= 1, "acosh": lambda v: v >= 1, "atanh": lambda v: abs(v) < 1, "raíz par": lambda v: v >= -1e-12}


@lru_cache(maxsize=4096)
def _delicadas(e: Expr, variables: frozenset[str]) -> tuple[tuple[str, Expr], ...]:
    """Los logaritmos, arcosenos, raíces cuadradas… de ``e`` que llevan una variable: (función, argumento)."""
    out: dict[tuple[str, Expr], None] = {}

    def usa(n: Expr) -> bool:
        if isinstance(n, Sym):
            return n.name in variables
        hijos = [usa(h) for h in _hijos(n)]                  # todos, sin atajos: dentro puede haber más
        if any(hijos) and isinstance(n, Call) and n.name in _EXISTE:
            out[n.name, n.args[-1]] = None
        elif isinstance(n, Root) and n.degree % 2 == 0 and any(hijos):
            out["raíz par", n.radicand] = None
        return any(hijos)

    usa(e)
    return tuple(out)


def _hijos(n: Expr) -> list[Expr]:
    if isinstance(n, (Integral, Sum, RealRoot, RootSum)):    # con su propia variable dentro
        return []
    hijos = [c for h in ("left", "right", "arg", "base", "exponent", "radicand") if isinstance(c := getattr(n, h, None), Expr)]
    return hijos + [a for a in getattr(n, "args", ()) if isinstance(a, Expr)]


def _en_los_reales(e: Expr, env: dict) -> bool:
    """ln(x)² en x = −1 es (iπ)², que es un número real: el resultado engaña, así que se mira cada logaritmo por separado."""
    if any(isinstance(v, complex) and v.imag for v in env.values()):
        return True                                          # se ha pedido con complejos: no es una pregunta de ℝ
    for nombre, arg in _delicadas(e, frozenset(env)):
        v = evaluate(arg, env)
        if v is None or abs(complex(v).imag) > 1e-12 or not _EXISTE[nombre](complex(v).real):
            return False
    return True


def _eval(e: Expr, env: dict, depth: int) -> complex:
    if depth > MAX_DEPTH:
        raise ValueError("too deep")
    if isinstance(e, Num):
        return complex(e.value.numerator / e.value.denominator)
    if isinstance(e, Const):
        return _CONST_NUMERIC[e.name]
    if isinstance(e, Sym):
        if e.name not in env:
            raise ValueError(f"variable libre {e.name}")
        return complex(env[e.name])
    if isinstance(e, Neg):
        return -_eval(e.arg, env, depth + 1)
    if isinstance(e, Add):
        return _eval(e.left, env, depth + 1) + _eval(e.right, env, depth + 1)
    if isinstance(e, Sub):
        return _eval(e.left, env, depth + 1) - _eval(e.right, env, depth + 1)
    if isinstance(e, Mul):
        return _eval(e.left, env, depth + 1) * _eval(e.right, env, depth + 1)
    if isinstance(e, Div):
        d = _eval(e.right, env, depth + 1)
        if d == 0:
            raise ZeroDivisionError("división por cero")
        return _eval(e.left, env, depth + 1) / d
    if isinstance(e, Pow):
        return _eval(e.base, env, depth + 1) ** _eval(e.exponent, env, depth + 1)
    if isinstance(e, Root):
        r = _eval(e.radicand, env, depth + 1)
        if r.imag != 0:
            return _croot(r, e.degree)
        if r.real < 0:
            if e.degree % 2 == 0:
                raise ValueError("raíz par de un número negativo")
            return -((-r.real) ** (1.0 / e.degree))  # odd root of a negative: real
        return r.real ** (1.0 / e.degree)
    if isinstance(e, Call):
        if e.name == "log":
            base, arg = _eval(e.args[0], env, depth + 1), _eval(e.args[1], env, depth + 1)
            if base in (0, 1):
                raise ValueError("base de logaritmo inválida")
            if arg == 0:
                raise ValueError("logaritmo de cero")
            return _ln(arg) / _ln(base)
        if e.name not in _FN_NUMERIC:
            raise ValueError(f"función no evaluable {e.name}")
        if e.name == "ln" and _eval(e.args[0], env, depth + 1) == 0:
            raise ValueError("logaritmo de cero")
        return _FN_NUMERIC[e.name](_eval(e.args[0], env, depth + 1))
    if isinstance(e, Integral):
        if e.lower is None or e.upper is None:
            raise ValueError("integral indefinida: no es un valor")
        raise ValueError("integral: se resuelve con el motor, no se evalúa")
    if isinstance(e, Sum):
        return _suma(e, env, depth)
    if isinstance(e, RealRoot):
        return complex(_raiz_real(e))
    if isinstance(e, RootSum):
        total = 0j
        for z in _raices_rootsum(e):
            total += _eval(e.cuerpo, {**env, e.var: z}, depth + 1)
        return complex(total.real)
    raise ValueError(f"no evaluable: {type(e).__name__}")


def _croot(z: complex, degree: int) -> complex:
    """Principal ``degree``-th root on the whole plane."""
    return cmath.exp(_ln(z) / degree)
