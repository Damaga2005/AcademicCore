# SPDX-License-Identifier: MIT
"""e^{A·t}, exacta, a partir de los autovalores: fracciones (también repetidos), o raíces de un factor de grado dos que no se repita (complejas o con una raíz cuadrada). Y las normas y el número de condición."""

from __future__ import annotations

import math
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.mathlab import autovalores_exactos, mvexpr_evaluacion_especiales, mvexpr_presentacion, valores_exactos
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import numeros_con_raices as NR
from academic_core.domain.circuits.mathlab.propiedades_matriz import _por
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

Matriz = list[list[Fraction]]
Poli = list[Fraction]                                       # de menor a mayor grado


# -- polinomios con fracciones
def _corta(p: Poli) -> Poli:
    while p and not p[-1]:
        p.pop()
    return p


def _mult(p: Poli, q: Poli) -> Poli:
    out = [Fraction(0)] * max(0, len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return _corta(out)


def _resta(p: Poli, q: Poli) -> Poli:
    n = max(len(p), len(q))
    return _corta([(p[i] if i < len(p) else Fraction(0)) - (q[i] if i < len(q) else Fraction(0)) for i in range(n)])


def _divide(p: Poli, q: Poli) -> tuple[Poli, Poli]:
    resto, coc = list(p), [Fraction(0)] * max(0, len(p) - len(q) + 1)
    while len(resto) >= len(q):
        k, d = resto[-1] / q[-1], len(resto) - len(q)
        coc[d] = k
        resto = [x - (k * q[i - d] if i >= d else 0) for i, x in enumerate(resto)][:-1]
        _corta(resto)
    return _corta(coc), resto


def _inverso(g: Poli, f: Poli) -> Poli:
    """h con h·g ≡ 1 (mód f): Euclides."""
    r0, r1, s0, s1 = list(f), _divide(g, f)[1], [], [Fraction(1)]
    while len(r1) > 1:
        q, r = _divide(r0, r1)
        r0, r1, s0, s1 = r1, r, s1, _resta(s0, _mult(q, s1))
    return [x / r1[0] for x in s1]


# -- matrices
def _ident(n: int) -> Matriz:
    return [[Fraction(i == j) for j in range(n)] for i in range(n)]


def _comb(a: Matriz, k: Fraction, b: Matriz) -> Matriz:
    return [[x + k * y for x, y in zip(f, g, strict=True)] for f, g in zip(a, b, strict=True)]


def _en(p: Poli, a: Matriz) -> Matriz:
    out = [[Fraction(0)] * len(a) for _ in a]
    for c in reversed(p):
        out = _comb(_por(out, a), c, _ident(len(a)))
    return out


Trozo = tuple[A.Expr | None, int, Matriz]                   # función · tᵏ · matriz


def _num(q: Fraction) -> A.Expr:
    return A.Num(q)


def _prod(a: A.Expr | None, b: A.Expr | None) -> A.Expr | None:
    return b if a is None else a if b is None else A.Mul(a, b)


def exponencial(a: Matriz, t: A.Expr, trace: Trace) -> list[list[A.Expr]]:
    """e^{A·t}; ``t`` es una letra o un número."""
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    n = len(a)
    if any(len(f) != n for f in a):
        raise ValidationError("BAD_INPUT: la matriz tiene que ser cuadrada")
    if n > 5:
        raise UnsupportedError("UNSUPPORTED: la exponencial se da para matrices de hasta 5×5")
    p = autovalores_exactos.polinomio_caracteristico(a, trace)
    factores = _factores_q(p)[1]
    if any(len(f) > 3 or len(f) == 3 and m > 1 for f, m in factores):
        raise UnsupportedError("UNSUPPORTED: algún autovalor sale de una ecuación de grado tres o más, o es complejo o irracional y se repite: sin forma exacta sencilla (con t puesto en números sale con decimales)")
    entero = [Fraction(1)]
    for f, m in factores:
        for _ in range(m):
            entero = _mult(entero, list(f))
    trozos: list[Trozo] = []
    for f, m in factores:
        fm = [Fraction(1)]
        for _ in range(m):
            fm = _mult(fm, list(f))
        g = _divide(entero, fm)[0]
        P = _en(_divide(_mult(_inverso(g, fm), g), entero)[1], a)      # proyección sobre lo que toca a este factor
        if len(f) == 2:
            v = -f[0] / f[1]
            N, M = _comb(a, -v, _ident(n)), P
            for k in range(m):
                trozos.append((_exp(v, t), k, [[x / math.factorial(k) for x in fila] for fila in M]))
                M = _por(N, M)
            trace.regla("exponencial.autovalor", f"λ = {v}" + (f" (repetido {m} veces)" if m > 1 else "") + ": pone " + ("e^(λt)" if m == 1 else "e^(λt) por un polinomio en t de grado menor que " + str(m)))
            continue
        c, b, k2 = f
        centro, d = -b / (2 * k2), (b * b - 4 * k2 * c) / (4 * k2 * k2)          # raíces: centro ± √d
        raiz = valores_exactos.exactos(A.Root(2, _num(abs(d))))
        arg = NR.expresion(NR.por(NR.leer(A.Root(2, _num(abs(d)))), {1: t.value} if t.value else {})) if isinstance(t, A.Num) else (t if abs(d) == 1 else A.Mul(raiz, t))
        fc, fs = ("cos", "sin") if d < 0 else ("cosh", "sinh")
        e = _exp(centro, t)
        trozos.append((_prod(e, A.Call(fc, (arg,))), 0, P))
        Q = _por(_comb(a, -centro, _ident(n)), P)
        (s, k), = NR.leer(A.Root(2, _num(abs(d)))).items()   # √|d| = k·√s, y 1/(k·√s) = √s/(k·s)
        trozos.append((_prod(_prod(None if s == 1 else A.Root(2, _num(Fraction(s))), e), A.Call(fs, (arg,))), 0, [[x / (k * s) for x in fila] for fila in Q]))
        trace.regla("exponencial.pareja", f"λ = {centro} ± " + ("i·" if d < 0 else "") + mvexpr_presentacion.pretty(raiz) + ": pone " + ("coseno y seno" if d < 0 else "coseno y seno hiperbólicos"))
    out = [[_casilla(trozos, i, j, t) for j in range(n)] for i in range(n)]
    _comprueba(a, out, t, trace)
    return out


def con_decimales(a: Matriz, t: Fraction, trace: Trace) -> list[list[Decimal]]:
    """e^{A·t} sin forma exacta: la serie con 60 cifras, partiendo la matriz de dos maneras; se dan diez cifras solo si las dos coinciden en quince."""
    n = len(a)
    if any(len(f) != n for f in a):
        raise ValidationError("BAD_INPUT: la matriz tiene que ser cuadrada")
    tamano = max(sum(abs(x * t) for x in f) for f in a)
    if n > 5 or tamano > 200:
        raise UnsupportedError("UNSUPPORTED: la exponencial con decimales se da para matrices de hasta 5×5 y con números que no pasen de 200 por fila")

    def por(x: list[list[Decimal]], y: list[list[Decimal]]) -> list[list[Decimal]]:
        return [[sum((x[i][k] * y[k][j] for k in range(n)), Decimal(0)) for j in range(n)] for i in range(n)]

    def serie(s: int) -> list[list[Decimal]]:
        b = [[Decimal((x * t).numerator) / Decimal((x * t).denominator) / 2**s for x in f] for f in a]
        paso = out = [[Decimal(i == j) for j in range(n)] for i in range(n)]
        for k in range(1, 60):
            paso = [[x / k for x in f] for f in por(paso, b)]
            out = [[x + y for x, y in zip(f, g, strict=True)] for f, g in zip(out, paso, strict=True)]
        for _ in range(s):
            out = por(out, out)
        return out
    with localcontext() as ctx:
        ctx.prec = 60
        s = max(0, math.ceil(math.log2(max(1.0, float(tamano)))))
        uno, otro = serie(s + 1), serie(s + 4)
        mayor = max(abs(x) for f in uno for x in f)
        if any(abs(x - y) > mayor * Decimal("1e-15") for f, g in zip(uno, otro, strict=True) for x, y in zip(f, g, strict=True)):
            raise UnsupportedError("UNSUPPORTED: la serie de la exponencial no se asienta con esta matriz")
    trace.regla("exponencial.serie", "Algún autovalor no tiene forma exacta sencilla: se suma I + At + (At)²/2! + (At)³/3! + …", why="partiendo antes la matriz entre 2ˢ y elevando al cuadrado s veces la serie se asienta enseguida")
    trace.verificacion("exponencial.serie.dos_veces", "partiendo la matriz entre dos números distintos sale lo mismo")
    return uno


def _exp(v: Fraction, t: A.Expr) -> A.Expr | None:
    if not v:
        return None
    if isinstance(t, A.Num):
        return A.Call("exp", (_num(v * t.value),)) if t.value else None
    return A.Call("exp", (t if v == 1 else A.Neg(t) if v == -1 else A.Mul(_num(v), t),))


def _casilla(trozos: list[Trozo], i: int, j: int, t: A.Expr) -> A.Expr:
    if isinstance(t, A.Num):                                 # con un número, lo que lleva la misma función se junta
        junto: dict[str, tuple[A.Expr | None, Fraction]] = {}
        for f, k, M in trozos:
            clave = "" if f is None else mvexpr_presentacion.text(f)
            junto[clave] = (f, junto.get(clave, (f, Fraction(0)))[1] + M[i][j] * t.value**k)
        lista = [(f, 0, c) for f, c in junto.values()]
    else:
        lista = [(f, k, M[i][j]) for f, k, M in trozos]
    total: A.Expr | None = None
    for f, k, c in sorted((x for x in lista if x[2]), key=lambda x: x[2] < 0):
        x = _prod(None if not k else t if k == 1 else A.Pow(t, _num(Fraction(k))), f)
        w = _num(abs(c)) if x is None else x if abs(c) == 1 else A.Mul(_num(abs(c)), x)
        total = (A.Neg(w) if c < 0 else w) if total is None else A.Sub(total, w) if c < 0 else A.Add(total, w)
    return total if total is not None else _num(Fraction(0))


def _serie(a: list[list[float]]) -> list[list[float]]:
    """e^A con decimales: la serie, con la matriz partida entre 2ˢ y elevada al cuadrado s veces."""
    n = len(a)
    s = max(0, math.ceil(math.log2(max(1e-9, max(sum(abs(x) for x in f) for f in a)))) + 2)
    b = [[x / 2**s for x in f] for f in a]

    def por(x, y):
        return [[sum(x[i][k] * y[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    out, paso = [[float(i == j) for j in range(n)] for i in range(n)], [[float(i == j) for j in range(n)] for i in range(n)]
    for k in range(1, 22):
        paso = [[x / k for x in f] for f in por(paso, b)]
        out = [[x + y for x, y in zip(f, g, strict=True)] for f, g in zip(out, paso, strict=True)]
    for _ in range(s):
        out = por(out, out)
    return out


def _comprueba(a: Matriz, e: list[list[A.Expr]], t: A.Expr, trace: Trace) -> None:
    for v in ([float(t.value)] if isinstance(t, A.Num) else [0.0, 0.7, -0.4]):
        try:
            serie = _serie([[float(x) * v for x in f] for f in a])
        except OverflowError:
            raise UnsupportedError("UNSUPPORTED: los números son demasiado grandes para comprobar el resultado") from None
        tope = max(1.0, max(abs(x) for f in serie for x in f))
        env = {} if isinstance(t, A.Num) else {t.name: v}
        for f, g in zip(serie, e, strict=True):
            for x, y in zip(f, g, strict=True):
                w = mvexpr_evaluacion_especiales.valor_real(y, env)
                if w is None or not abs(w - x) <= 1e-8 * tope:
                    raise ValidationError("DISCREPANT: la fórmula no coincide con la suma de la serie de la exponencial")
    trace.verificacion("exponencial.serie", "Coincide con la suma I + A + A²/2! + A³/3! + …, hecha con decimales" + ("" if isinstance(t, A.Num) else " en t = 0, 0,7 y −0,4"))


# -- normas
def _mayor(a: Matriz, trace: Trace) -> tuple[A.Expr | None, float]:
    """El valor singular más grande: (exacto si sale de grado uno o dos, con decimales)."""
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    B = _por([list(c) for c in zip(*a, strict=True)], a)
    x = [[float(v) for v in f] for f in B]
    n, u = len(x), [1.0 + i / 7 for i in range(len(x))]
    escala = max((abs(v) for f in x for v in f), default=0.0) or 1.0
    vale = 0.0
    for _ in range(20000):                                   # la potencia iterada
        w = [sum(x[i][k] / escala * u[k] for k in range(n)) for i in range(n)]
        m = math.sqrt(sum(v * v for v in w))
        if not m:
            return _num(Fraction(0)), 0.0
        if abs(m - vale) < 1e-16 * m:
            break
        vale, u = m, [v / m for v in w]
    vale = math.sqrt(vale * escala)
    for f, _m in _factores_q(autovalores_exactos.polinomio_caracteristico(B, Trace()))[1]:
        if len(f) == 2:
            r = -f[0] / f[1]
        elif len(f) == 3:
            c, b, k = f
            r = A.Add(_num(-b / (2 * k)), A.Root(2, _num((b * b - 4 * k * c) / (4 * k * k))))
        else:
            continue
        e = valores_exactos.exactos(A.Root(2, _num(r) if isinstance(r, Fraction) else valores_exactos.exactos(r)))
        v = mvexpr_evaluacion_especiales.valor_real(e, {})
        if v is not None and abs(v - vale) <= 1e-7 * max(1.0, vale):
            return e, v
    return None, vale


def _con_decimal(e: A.Expr | None, v: float) -> str:
    if e is None:
        return f"≈ {v:.10g}"
    t = mvexpr_presentacion.pretty(e)
    return t if isinstance(e, A.Num) else f"{t} ≈ {v:.10g}"


def normas(a: Matriz, trace: Trace) -> dict[str, str]:
    cuadrados = sum((x * x for f in a for x in f), Fraction(0))
    frob = valores_exactos.exactos(A.Root(2, _num(cuadrados)))
    e, v = _mayor(a, trace)
    trace.regla("norma.frobenius", f"Frobenius: la raíz de la suma de los cuadrados, √{cuadrados}")
    trace.regla("norma.dos", "Norma 2: la raíz del mayor autovalor de Aᵀ·A", why="es lo máximo que la matriz puede alargar un vector de longitud 1")
    return {"Norma 2": _con_decimal(e, v), "Frobenius": _con_decimal(frob, math.sqrt(cuadrados)), "Norma 1": str(_norma1(a)) + " (la columna que más suma)", "Norma ∞": str(_norma1([list(c) for c in zip(*a, strict=True)])) + " (la fila que más suma)"}


def _norma1(a: Matriz) -> Fraction:
    return max(sum(abs(x) for x in c) for c in zip(*a, strict=True))


def condicion(a: Matriz, trace: Trace) -> dict[str, str]:
    Q = L.Racionales()
    if any(len(f) != len(a) for f in a):
        raise ValidationError("BAD_INPUT: la matriz tiene que ser cuadrada")
    if not L.determinante(a, Q, Trace()):
        trace.regla("condicion.singular", "El determinante es 0: no hay inversa", why="el número de condición es ‖A‖·‖A⁻¹‖")
        return {"Número de condición": "infinito: la matriz no tiene inversa"}
    b = L.inversa(a, Q, trace)
    (e, v), (f, w) = _mayor(a, trace), _mayor(b, trace)
    exacto = None if e is None or f is None else valores_exactos.en_corto(valores_exactos.exactos(A.Mul(e, f)))
    if exacto is not None:
        x = mvexpr_evaluacion_especiales.valor_real(exacto, {})
        if x is None or abs(x - v * w) > 1e-7 * v * w:
            exacto = None
    t = lambda m: [list(c) for c in zip(*m, strict=True)]  # noqa: E731
    trace.regla("condicion.producto", "Se multiplica la norma de A por la de su inversa", why="dice cuánto puede crecer, como mucho, un error relativo en los datos al resolver A·x = b")
    return {"Con la norma 2": _con_decimal(exacto, v * w), "Con la norma 1": str(_norma1(a) * _norma1(b)), "Con la norma ∞": str(_norma1(t(a)) * _norma1(t(b)))}


__all__ = ["con_decimales", "condicion", "exponencial", "normas"]
