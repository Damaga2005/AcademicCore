# SPDX-License-Identifier: MIT
"""Qué superficie es una ecuación de segundo grado en x, y, z.

El tipo sale de contar signos con fracciones (ley de inercia de Sylvester), en la parte cuadrática y en la matriz ampliada: así se separa
un hiperboloide de una hoja del de dos, y una superficie de las que se quedan en una recta, un punto o nada.
Spec: MATH_LAB ML-3 y ML-7 (`docs/labs/MATH_LAB.md`).
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, ValidationError

_EJES = ("x", "y", "z")


def signos(M: list[list[Fraction]]) -> tuple[int, int]:
    """Cuántos positivos y cuántos negativos quedan al diagonalizar M por filas y columnas a la vez."""
    M = [list(f) for f in M]
    pos = neg = 0
    while M:
        n = len(M)
        k = next((i for i in range(n) if M[i][i]), None)
        if k is None:
            par = next(((i, j) for i in range(n) for j in range(i) if M[i][j]), None)
            if par is None:
                break
            i, j = par                                      # sin cuadrados: fila i + fila j, y columna i + columna j
            M[i] = [a + b for a, b in zip(M[i], M[j], strict=True)]
            for f in M:
                f[i] += f[j]
            k = i
        p = M[k][k]
        pos, neg = pos + (p > 0), neg + (p < 0)
        M = [[M[i][j] - M[i][k] * M[k][j] / p for j in range(n) if j != k] for i in range(n) if i != k]
    return pos, neg


def tipo(A: list[list[Fraction]], b: list[Fraction], c: Fraction) -> str:
    """El nombre de xᵀAx + bᵀx + c = 0 en el espacio."""
    ampliada = [[*f, v / 2] for f, v in zip(A, b, strict=True)] + [[*(v / 2 for v in b), c]]
    (p, n), (P, N) = signos(A), signos(ampliada)
    if p < n:                                               # cambiando la ecuación de signo es la misma superficie
        p, n, P, N = n, p, N, P
    r, sobra = p + n, P + N - p - n
    if r == 0:
        return "un plano" if any(b) else "todo el espacio" if not c else "no tiene ningún punto real"
    if sobra == 2:
        return {2: "paraboloide hiperbólico" if n else "paraboloide elíptico", 1: "cilindro parabólico"}[r]
    if sobra == 0:
        return {(3, 0): "un punto", (2, 1): "cono elíptico", (2, 0): "una recta", (1, 1): "dos planos que se cortan", (1, 0): "un plano doble"}[p, n]
    mas = P > p                                             # el número que queda al centrar tiene el signo de la mayoría
    if n == 0:
        return "no tiene ningún punto real" if mas else {3: "elipsoide", 2: "cilindro elíptico", 1: "dos planos paralelos"}[r]
    if r == 2:
        return "cilindro hiperbólico"
    return "hiperboloide de dos hojas" if mas else "hiperboloide de una hoja"


def lee(ecuacion: str) -> tuple[list[list[Fraction]], list[Fraction], Fraction]:
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import polinomios_multivariables

    lados = ecuacion.split("=")
    if len(lados) != 2:
        raise ValidationError("BAD_INPUT: hace falta una ecuación con un igual, como x^2 + y^2 - z^2 = 1")
    try:
        p = polinomios_multivariables.as_poly(mvexpr_parser.parse(f"({lados[0]}) - ({lados[1]})"))
    except ArithmeticError as exc:
        raise ValidationError(f"BAD_INPUT: «{ecuacion}» no se puede leer") from exc
    A, b, c = [[Fraction(0)] * 3 for _ in range(3)], [Fraction(0)] * 3, Fraction(0)
    for monomio, k in p.items():
        letras = [v for v, e in monomio for _ in range(e)]
        if any(v not in _EJES for v in letras) or len(letras) > 2:
            raise ValidationError(f"BAD_INPUT: «{ecuacion}» no es una ecuación de segundo grado en x, y, z")
        i = [_EJES.index(v) for v in letras]
        if not i:
            c += k
        elif len(i) == 1:
            b[i[0]] += k
        else:
            A[i[0]][i[1]] += k / 2
            A[i[1]][i[0]] += k / 2
    if not any(v for f in A for v in f):
        raise ValidationError(f"BAD_INPUT: «{ecuacion}» no tiene términos de segundo grado")
    return A, b, c


def _centro(A, b) -> list[Fraction] | None:
    """El único punto con 2Ax + b = 0, si lo hay."""
    M = [[2 * v for v in f] + [-w] for f, w in zip(A, b, strict=True)]
    for k in range(3):
        i = next((i for i in range(k, 3) if M[i][k]), None)
        if i is None:
            return None
        M[k], M[i] = M[i], M[k]
        M[k] = [v / M[k][k] for v in M[k]]
        for j in range(3):
            if j != k:
                M[j] = [u - M[j][k] * v for u, v in zip(M[j], M[k], strict=True)]
    return [f[3] for f in M]


def _nucleo(A) -> list[list[Fraction]]:
    """Las direcciones en las que la parte cuadrática no cambia, con enteros."""
    from math import gcd, lcm

    M, cols = [list(f) for f in A], []
    for k in range(3):
        i = next((i for i in range(len(cols), 3) if M[i][k]), None)
        if i is None:
            continue
        f = len(cols)
        M[f], M[i] = M[i], M[f]
        M[f] = [v / M[f][k] for v in M[f]]
        for j in range(3):
            if j != f:
                M[j] = [u - M[j][k] * v for u, v in zip(M[j], M[f], strict=True)]
        cols.append(k)
    out = []
    for libre in (k for k in range(3) if k not in cols):
        v = [Fraction(int(k == libre)) for k in range(3)]
        for f, k in enumerate(cols):
            v[k] = -M[f][libre]
        m = lcm(*(x.denominator for x in v))
        d = gcd(*(int(x * m) for x in v))
        out.append([x * m / d for x in v])
    return out


def _vertice(A, b, c, n) -> list[Fraction]:
    """En el vértice de un paraboloide el gradiente va en la dirección del eje: 2Ax + b = t·n."""
    t = sum((u * v for u, v in zip(b, n, strict=True)), Fraction(0)) / sum(v * v for v in n)
    # A + n·nᵀ ya se puede invertir, y con n·x = 0 da la misma solución
    B = [[A[i][j] + n[i] * n[j] / 2 for j in range(3)] for i in range(3)]
    x = _centro(B, [u - t * v for u, v in zip(b, n, strict=True)])
    F = sum(x[i] * A[i][j] * x[j] for i in range(3) for j in range(3)) + sum((u * v for u, v in zip(b, x, strict=True)), Fraction(0)) + c
    k = -F / sum((u * v for u, v in zip(b, n, strict=True)), Fraction(0))
    return [u + k * v for u, v in zip(x, n, strict=True)]


def _reducida(A, resto: Fraction, trace: Trace) -> tuple[str, str]:
    """(la ecuación centrada y con los ejes de la superficie, los semiejes), o vacías si los autovalores no son fracciones."""
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    try:
        ls = autovalores_exactos.autovalores(A, trace)
    except AcademicCoreError:
        return "", ""
    if not all(isinstance(v, Fraction) for v in ls):
        return "", ""
    if resto:
        ls = [-v / resto for v in ls]
    elif sum(v > 0 for v in ls) < 2:
        ls = [-v for v in ls]
    ls.sort(key=lambda v: (v < 0, abs(v)))

    def pieza(v: Fraction, letra: str) -> str:
        v = abs(v)
        arriba = f"{letra}²" if v.numerator == 1 else f"{v.numerator}·{letra}²"
        return arriba if v.denominator == 1 else f"{arriba}/{v.denominator}"
    out = ""
    for v, letra in zip(ls, "XYZ", strict=True):
        out += ("-" if v < 0 else "") if not out else " - " if v < 0 else " + "
        out += pieza(v, letra)
    from academic_core.domain.circuits.mathlab import expresiones_ast as E
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion, valores_exactos

    ejes = ", ".join(mvexpr_presentacion.pretty(valores_exactos.exactos(E.Root(2, E.Num(1 / v)))) for v in ls) if resto and all(v > 0 for v in ls) else ""
    return f"{out} = {1 if resto else 0}", ejes


def analiza(ecuacion: str, trace: Trace) -> dict[str, str]:
    A, b, c = lee(ecuacion)
    que = tipo(A, b, c)
    p, n = signos(A)
    trace.regla("cuadrica.signos", f"En la parte de segundo grado hay {p} signo{'s' if p != 1 else ''} más y {n} menos", why="se completan cuadrados: el número de signos de cada clase no depende de cómo se haga (Sylvester)")
    centro = _centro(A, b)
    out = {}
    if centro is not None:
        resto = c + sum((u * v for u, v in zip(b, centro, strict=True)), Fraction(0)) / 2
        texto = "(" + ", ".join(str(v) for v in centro) + ")"
        trace.regla("cuadrica.centro", f"El centro es {texto}, y al llevar allí el origen queda el número {resto}", why="en el centro se anulan las tres derivadas")
        reducida, ejes = _reducida(A, resto, trace)
        if que == "elipsoide" and len(set(ejes.split(", "))) == 1 and ejes:
            que = "esfera"
            out = {"Centro": texto, "Radio": ejes.split(", ")[0]}
        elif que == "un punto":
            out = {"Punto": texto}
        elif que != "no tiene ningún punto real":
            out = {"Vértice" if que == "cono elíptico" else "Centro": texto} | ({"Ecuación reducida": reducida} if reducida else {}) | ({"Semiejes": ejes} if ejes else {})
    else:
        trace.regla("cuadrica.sin_centro", "No tiene un único centro", why="el sistema de las tres derivadas igualadas a 0 no tiene una sola solución")
        sueltas = _nucleo(A)
        if que.startswith("paraboloide"):
            out = {"Vértice": "(" + ", ".join(str(v) for v in _vertice(A, b, c, sueltas[0])) + ")", "Dirección del eje": "(" + ", ".join(str(v) for v in sueltas[0]) + ")"}
        elif que in ("cilindro elíptico", "cilindro hiperbólico", "una recta"):
            out = {"Dirección de la recta" if que == "una recta" else "Dirección del eje": "(" + ", ".join(str(v) for v in sueltas[0]) + ")"}
    trace.regla("cuadrica.tipo", f"Con el número que queda, es: {que}")
    return {"Tipo": que} | out


def comprueba(ecuacion: str, que: str) -> bool:
    """Otro camino: los signos de los autovalores hallados en coma flotante, en la parte cuadrática y en la ampliada."""
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    A, b, c = lee(ecuacion)
    for M in (A, [[*f, v / 2] for f, v in zip(A, b, strict=True)] + [[*(v / 2 for v in b), c]]):
        zs = [z.real for z in autovalores_exactos.autovalores_numericos([[float(x) for x in f] for f in M])]
        tol = 1e-7 * max(1.0, *(abs(z) for z in zs))
        if (sum(z > tol for z in zs), sum(z < -tol for z in zs)) != signos(M):
            return False
    return que in (tipo(A, b, c), "esfera")
