"""∫N/D dx con letras: x²/(x² + a²), 1/(x·(x + a)²), (x + 1)/(x² + a²)².

Se parte en fracciones simples resolviendo el sistema de los coeficientes con las letras como números fijos. En el denominador, factores
de grado 1 con cualquier exponente y de grado 2 hasta el cuadrado; lo demás se deja.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, reducida
from academic_core.errors import AcademicCoreError

_CERO, _1, _2 = (A.Num(Fraction(k)) for k in (0, 1, 2))
_p = mvexpr_presentacion.pretty


def _nulo(e: A.Expr) -> bool:
    return isinstance(e, A.Num) and e.value == 0


def _resuelve(filas: list[list[A.Expr]]) -> list[A.Expr] | None:
    """Gauss con fracciones de letras; None si no hay una sola solución."""
    n = len(filas[0]) - 1
    for k in range(n):
        candidatas = [i for i in range(k, len(filas)) if not _nulo(filas[i][k])]
        if not candidatas:
            return None
        i = min(candidatas, key=lambda i: len(mvexpr_presentacion.text(filas[i][k])))
        filas[k], filas[i] = filas[i], filas[k]
        pivote = filas[k][k]
        filas[k] = [reducida(A.Div(v, pivote)) for v in filas[k]]
        for j, fila in enumerate(filas):
            if j != k and not _nulo(fila[k]):
                por = fila[k]
                filas[j] = [reducida(A.Sub(v, A.Mul(por, w))) for v, w in zip(fila, filas[k])]
    if any(not _nulo(f[n]) for f in filas[n:]):
        return None
    return [filas[k][n] for k in range(n)]


def _poder(p: P.Polynomial, n: int) -> P.Polynomial:
    out = P.const(Fraction(1))
    for _ in range(n):
        out = P.mul(out, p)
    return out


def _signo(k: A.Expr) -> tuple[bool, A.Expr]:
    if isinstance(k, A.Neg):
        return True, k.arg
    if isinstance(k, A.Num) and k.value < 0:
        return True, A.Num(-k.value)
    if isinstance(k, A.Div):
        menos, arriba = _signo(k.left)
        return menos, A.Div(arriba, k.right)
    if isinstance(k, A.Mul):
        menos, izq = _signo(k.left)
        return menos, A.Mul(izq, k.right) if izq != _1 else k.right
    return False, k


def _veces(k: A.Expr, t: A.Expr) -> A.Expr:
    if k == _1:
        return t
    if isinstance(k, A.Div):
        return A.Div(t if k.left == _1 else A.Mul(k.left, t), k.right)
    return A.Mul(k, t)


def _uno_entre(q: A.Expr, c: dict[int, P.Polynomial], x: str) -> tuple[A.Expr, list[str]] | None:
    """∫dx/Q."""
    from academic_core.domain.circuits.mathlab import primitivas_con_letras as T

    if not c.get(1):
        return T._cuadratica(q, x, "inversa")
    delta = P.add(P.scale(P.mul(c[2], c.get(0, {})), 4), P.mul(c[1], c[1]), -1)
    if not delta:
        return None
    if len(delta) == 1:
        s, raiz, _c, letras = T._raiz(delta)
        if s < 0:
            return None
        donde = [f"Si {k} ≠ 0" for k in letras] if letras else [f"Si {_p(P.ordenado(delta))} > 0"]
    elif all((v / 4).denominator == 1 for v in map(Fraction, delta.values())):       # √(4b − 4a²) = 2·√(b − a²)
        cuarto = P.ordenado(P.scale(delta, Fraction(1, 4)))
        raiz, donde = A.Mul(_2, A.Root(2, cuarto)), [f"Si {_p(cuarto)} > 0"]
        dentro = P.ordenado(P.scale(P.add(P.mul(P.scale(c[2], 2), P.variable(x)), c[1]), Fraction(1, 2)))
        return A.Div(A.Call("atan", (A.Div(dentro, raiz.right),)), raiz.right), donde
    else:
        raiz, donde = A.Root(2, P.ordenado(delta)), [f"Si {_p(P.ordenado(delta))} > 0"]
    dentro = A.Add(A.Mul(A.Num(Fraction(2)), A.Mul(P.ordenado(c[2]), A.Sym(x))) if P.ordenado(c[2]) != _1 else A.Mul(_2, A.Sym(x)), P.ordenado(c[1]))
    return A.Div(A.Mul(_2, A.Call("atan", (A.Div(dentro, raiz),))), raiz), donde


def integra(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    from academic_core.domain.circuits.mathlab import primitivas_con_letras as T

    letras = sorted(mvexpr_walk.variables(f))
    try:
        n, d = _lee(f, [])
        if not n:
            return None
        (kn, arriba), (kd, abajo) = _parte(n, letras), _parte(d, letras)
    except (_NoEs, AcademicCoreError):
        return None
    comun = {q: min(v, abajo.get(q, 0)) for q, v in arriba.items()}
    arriba = {q: v - comun[q] for q, v in arriba.items() if v > comun[q]}
    abajo = {q: v - comun.get(q, 0) for q, v in abajo.items() if v > comun.get(q, 0)}
    con_x = [(q, v, T._coeficientes(q, x)) for q, v in abajo.items() if x in mvexpr_walk.variables(q)]
    if not con_x or any(max(c) > 2 or max(c) == 2 and v > 2 for _q, v, c in con_x):
        return None
    num = P.const(Fraction(kn) / Fraction(kd))
    for q, v in arriba.items():
        num = P.mul(num, _poder(P.as_poly(q), v))
    fuera = _1
    for q, v in abajo.items():
        if x not in mvexpr_walk.variables(q):
            fuera = A.Mul(fuera, A.Pow(q, A.Num(Fraction(v))))
    den = P.const(Fraction(1))
    for q, v, _c in con_x:
        den = P.mul(den, _poder(P.as_poly(q), v))
    gn, gd = P.degree_in(num, x), P.degree_in(den, x)
    if max(gn, gd) > 7:
        return None
    # incógnitas: los coeficientes del cociente y los numeradores de cada fracción simple
    que: list[tuple[str, object, int, int]] = []
    columnas: list[P.Polynomial] = []
    xs = P.variable(x)
    for g in range(gn - gd + 1):
        que.append(("x", None, 0, g))
        columnas.append(P.mul(_poder(xs, g), den))
    for i, (q, v, c) in enumerate(con_x):
        for m in range(1, v + 1):
            resto = _poder(P.as_poly(q), v - m)
            for j, (otra, w, _c) in enumerate(con_x):
                if j != i:
                    resto = P.mul(resto, _poder(P.as_poly(otra), w))
            for g in range(max(c)):
                que.append(("f", i, m, g))
                columnas.append(P.mul(_poder(xs, g), resto))

    def coeficiente(p: P.Polynomial, g: int) -> A.Expr:
        de = {tuple((v, k) for v, k in mono if v != x): c for mono, c in p.items() if P.mono_exp(mono, x) == g}
        return P.ordenado(de) if de else _CERO

    valores = _resuelve([[coeficiente(p, g) for p in (*columnas, num)] for g in range(max(gn, gd - 1) + 1)])
    if valores is None:
        return None
    juntos: dict[A.Expr, A.Expr] = {}                       # lo que lleva x → su coeficiente
    donde: list[str] = [f"Si {_p(q)} ≠ 0" for q in abajo if x not in mvexpr_walk.variables(q)]

    def suma(k: A.Expr, t: A.Expr) -> None:
        suelto, t = T._constante(t, x)
        juntos[t] = A.Add(juntos.get(t, _CERO), A.Div(A.Mul(k, suelto), fuera))

    X = A.Sym(x)
    tabla = dict(zip(que, valores, strict=True))
    for (tipo, _i, _m, g), k in tabla.items():
        if tipo == "x":
            suma(A.Div(k, A.Num(Fraction(g + 1))), X if g == 0 else A.Pow(X, A.Num(Fraction(g + 1))))
    for i, (q, v, c) in enumerate(con_x):
        for m in range(1, v + 1):
            C0 = tabla[("f", i, m, 0)]
            if max(c) == 1:
                a = P.ordenado(c[1])
                if m == 1:
                    suma(A.Div(C0, a), A.Call("ln", (A.Call("abs", (q,)),)))
                else:
                    suma(A.Neg(A.Div(C0, A.Mul(A.Num(Fraction(m - 1)), a))), A.Div(_1, q if m == 2 else A.Pow(q, A.Num(Fraction(m - 1)))))
                continue
            B, dos_a, b = tabla[("f", i, m, 1)], P.ordenado(P.scale(c[2], 2)), P.ordenado(c[1]) if c.get(1) else _CERO
            queda = reducida(A.Sub(C0, A.Div(A.Mul(B, b), dos_a)))          # Bx + C = B/(2a)·Q′ + (C − Bb/(2a))
            suma(A.Div(B, dos_a), A.Call("ln", (A.Call("abs", (q,)),)) if m == 1 else A.Neg(A.Div(_1, q)))
            if _nulo(queda):
                continue
            base = _uno_entre(q, c, x)
            if base is None:
                return None
            donde += base[1]
            if m == 1:
                suma(queda, base[0])
            else:                                           # ∫dx/Q² = (2ax + b)/(Δ·Q) + 2a/Δ·∫dx/Q, con Δ = 4ac − b²
                delta = P.ordenado(P.add(P.scale(P.mul(c[2], c.get(0, {})), 4), P.mul(c.get(1, {}), c.get(1, {})), -1))
                lineal = P.ordenado(P.add(P.mul(P.scale(c[2], 2), xs), c.get(1, {})))
                suma(A.Div(A.Mul(queda, _2 if not c.get(1) else _1), delta), A.Div(A.Mul(P.ordenado(c[2]), X) if not c.get(1) and c[2] != P.const(Fraction(1)) else X if not c.get(1) else lineal, q))
                suma(A.Div(A.Mul(queda, dos_a), delta), base[0])
    sumandos: list[A.Expr] = []
    for t, k in juntos.items():
        k = reducida(k)
        if not _nulo(k):
            menos, k = _signo(k)
            if isinstance(t, A.Div):                        # todo en una fracción
                de_k, bajo_k = (k.left, k.right) if isinstance(k, A.Div) else (k, _1)
                s = A.Div(T._por(de_k, t.left), T._por(bajo_k, t.right))
            else:
                s = _veces(k, t)
            sumandos.append(A.Neg(s) if menos else s)
            donde.extend(T.divisores(k, x))
    if not sumandos:
        return None
    out = sumandos[0]
    for s in sumandos[1:]:
        out = A.Sub(out, s.arg) if isinstance(s, A.Neg) else A.Add(out, s)
    return out, [c for c in dict.fromkeys(donde) if not c.startswith("Si √(")]


__all__ = ["integra"]
