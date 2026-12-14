# SPDX-License-Identifier: MIT
"""Factores irreducibles, extensiones y descomposicion en bloques, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Extension, factores_irreducibles, Bloque, Descomposicion, descomponer, indice_nilpotencia.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab.algebra_lineal_base import (
    _a_frac,
    _cuadrada,
    _error,
)
from academic_core.domain.circuits.mathlab.autovalores_exactos import (
    _quitar_racionales,
    _texto_poli,
    polinomio_caracteristico,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _p_divmod(a: list[Fraction], b: list[Fraction]):
    from academic_core.domain.circuits.mathlab import raices as RZ

    return RZ._divmod(a, b)


def _p_recorta(p: list[Fraction]) -> list[Fraction]:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def _p_mul(a, b):
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _p_gcd(a, b):
    a, b = _p_recorta(a), _p_recorta(b)
    while any(b):
        _, r = _p_divmod(a, b)
        a, b = b, _p_recorta(r) if r else [Fraction(0)]
    return [c / a[-1] for c in a]


class Extension:
    """ℚ(α) = ℚ[x]/(q) con q mónico irreducible; elementos = tuplas de grado < d.
    Se usa como cuerpo del motor lineal (núcleo exacto de A − αI)."""

    nombre = "ℚ(α)"

    def __init__(self, q: list[Fraction]):
        self.q = [c / q[-1] for c in q]
        self.d = len(q) - 1

    def de(self, valor):
        return self._red([Fraction(valor)])

    def cero(self):
        return self._red([Fraction(0)])

    def uno(self):
        return self._red([Fraction(1)])

    def alfa(self):
        return self._red([Fraction(0), Fraction(1)])

    def _red(self, p):
        p = list(p)
        for k in range(len(p) - 1, self.d - 1, -1):
            c = p[k]
            if c:
                for i in range(self.d + 1):
                    p[k - self.d + i] -= c * self.q[i]
        p = (p + [Fraction(0)] * self.d)[:self.d]
        return tuple(p)

    def suma(self, a, b):
        return tuple(x + y for x, y in zip(a, b))

    def resta(self, a, b):
        return tuple(x - y for x, y in zip(a, b))

    def mul(self, a, b):
        return self._red(_p_mul(list(a), list(b)))

    def inv(self, a):
        # Euclides extendido: s·a + t·q = 1
        r0, r1 = list(self.q), _p_recorta(list(a))
        s0, s1 = [Fraction(0)], [Fraction(1)]
        while _p_recorta(r1) != [Fraction(0)] and len(_p_recorta(r1)) > 1:
            cociente, resto = _p_divmod(r0, r1)
            resto = _p_recorta(resto) if resto else [Fraction(0)]
            r0, r1 = r1, resto
            prod = _p_mul(cociente, s1)
            s0, s1 = s1, [x - y for x, y in zip(
                s0 + [Fraction(0)] * (len(prod) - len(s0)), prod + [Fraction(0)] * (len(s0) - len(prod)))]
        c = _p_recorta(r1)[0]
        if c == 0:
            raise ZeroDivisionError("no invertible en ℚ(α)")
        return self._red([x / c for x in s1])

    def es_cero(self, a) -> bool:
        return all(x == 0 for x in a)

    def igual(self, a, b) -> bool:
        return a == b

    def preparar(self, M) -> None:
        pass

    def elegir_pivote(self, M, desde: int, c: int):
        return next((i for i in range(desde, len(M)) if not self.es_cero(M[i][c])), None)

    def texto(self, a) -> str:
        return _texto_en_alfa(a)


def _texto_en_alfa(a, nombre: str = "λ") -> str:
    partes = []
    for k, c in enumerate(a):
        if c == 0:
            continue
        pot = "" if k == 0 else nombre if k == 1 else f"{nombre}^{k}"
        if not pot:
            partes.append(str(c))
        elif c == 1:
            partes.append(pot)
        elif c == -1:
            partes.append("-" + pot)
        else:
            partes.append(f"{c}·{pot}")
    return " + ".join(partes).replace("+ -", "- ") or "0"


def factores_irreducibles(p: list[Fraction]) -> list[tuple[list[Fraction], int]]:
    """p ∈ ℚ[λ] = c·∏ qᵢ^mᵢ con qᵢ mónicos irreducibles. Racionales por Ruffini; el
    resto se parte libre de cuadrados (mcd con p′) y cada parte se trocea probando
    productos de sus raíces numéricas: un factor solo se acepta si DIVIDE
    exactamente (con coeficientes racionales) — nunca por aproximación."""
    p = _p_recorta([Fraction(c) for c in p])
    racionales, resto = _quitar_racionales(p)
    salida: dict[tuple, int] = {}
    for r in racionales:
        clave = (-r, Fraction(1))
        salida[clave] = salida.get(clave, 0) + 1
    resto = _p_recorta(resto)
    if len(resto) <= 1:
        return [(list(k), m) for k, m in salida.items()]
    resto = [c / resto[-1] for c in resto]
    der = [k * resto[k] for k in range(1, len(resto))]
    g = _p_gcd(resto, der)
    libre = _p_recorta(_p_divmod(resto, g)[0]) if len(g) > 1 else resto
    for q in _trocea(libre):
        m, actual = 0, resto
        while True:
            cociente, r = _p_divmod(actual, q)
            if r and any(_p_recorta(r)):
                break
            m, actual = m + 1, _p_recorta(cociente)
            if len(actual) <= 1:
                break
        salida[tuple(q)] = salida.get(tuple(q), 0) + m
    return [(list(k), m) for k, m in salida.items()]


def _trocea(p: list[Fraction]) -> list[list[Fraction]]:
    """p mónico libre de cuadrados sin raíces racionales → factores irreducibles."""
    import itertools

    p = [c / p[-1] for c in p]
    n = len(p) - 1
    if n <= 3:
        return [p]
    raices = _raices_complejas(p)
    for k in range(2, n // 2 + 1):
        for sub in itertools.combinations(range(n), k):
            poli = [complex(1)]
            for i in sub:
                poli = [a - raices[i] * b for a, b in
                        zip([0j] + poli, poli + [0j])]
            if any(abs(c.imag) > 1e-7 for c in poli):
                continue
            cand = [Fraction(c.real).limit_denominator(10 ** 6) for c in poli]
            cociente, resto = _p_divmod(p, cand)
            if resto and any(_p_recorta(resto)):
                continue
            return _trocea(cand) + _trocea(_p_recorta(cociente))
    return [p]


def _raices_complejas(p: list[Fraction]) -> list[complex]:
    coefs = [float(c) for c in p]
    n = len(coefs) - 1
    z = [complex(0.4, 0.9) ** k for k in range(n)]

    def ev(x):
        t = 0j
        for c in reversed(coefs):
            t = t * x + c
        return t
    for _ in range(3000):
        nuevo = []
        for i, zi in enumerate(z):
            den = 1 + 0j
            for j, zj in enumerate(z):
                if i != j:
                    den *= zi - zj
            nuevo.append(zi - ev(zi) / den if den != 0 else zi + 1e-9)
        listo = max(abs(a - b) for a, b in zip(nuevo, z)) < 1e-15
        z = nuevo
        if listo:
            break
    return z


def _matriz_menos(A, lam, K):
    n = len(A)
    return [[K.resta(K.de(A[i][j]), lam) if i == j else K.de(A[i][j]) for j in range(n)]
            for i in range(n)]


def _mat_mul(X, Y, K):
    n, m, p = len(X), len(Y), len(Y[0])
    out = []
    for i in range(n):
        fila = []
        for j in range(p):
            t = K.cero()
            for k in range(m):
                t = K.suma(t, K.mul(X[i][k], Y[k][j]))
            fila.append(t)
        out.append(fila)
    return out


def _cadenas(A, lam, m: int, K, trace) -> list[list]:
    """Cadenas de Jordan de λ (multiplicidad algebraica m) sobre K: listas
    [N^{k−1}v, …, Nv, v] con N = A − λI."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    n = len(A)
    N = _matriz_menos(A, lam, K)
    potencias = [None, N]
    nucleos = [[], L.nucleo([list(f) for f in N], K, Trace())]
    while len(nucleos[-1]) < m:
        potencias.append(_mat_mul(potencias[-1], N, K))
        nucleos.append(L.nucleo([list(f) for f in potencias[-1]], K, Trace()))
        if len(potencias) > n + 1:
            raise _error("INTERNAL", "la cadena de núcleos no se estabiliza")
    s = len(nucleos) - 1
    cadenas: list[list] = []

    def rango(vs):
        if not vs:
            return 0
        return L.rango([list(v) for v in vs], K, Trace())

    for k in range(s, 0, -1):
        cubiertos = list(nucleos[k - 1])
        for c in cadenas:
            if len(c) > k:
                cubiertos.append(c[k - 1])
        r = rango(cubiertos)
        for v in nucleos[k]:
            if rango(cubiertos + [v]) > r:
                cadena = [v]
                for _ in range(k - 1):
                    cadena.insert(0, [_dot_k(f, cadena[0], K) for f in N])
                cadenas.append(cadena)
                cubiertos.append(v)
                r += 1
    if sum(len(c) for c in cadenas) != m:
        raise _error("INTERNAL", "las cadenas de Jordan no suman la multiplicidad")
    return cadenas


def _dot_k(f, v, K):
    t = K.cero()
    for a, b in zip(f, v):
        t = K.suma(t, K.mul(a, b))
    return t


@dataclass
class Bloque:
    valor: str          # texto del autovalor
    tamano: int
    veces: int = 1      # un bloque «genérico» por cada raíz de un factor de grado ≥ 3


@dataclass
class Descomposicion:
    """A = P·J·P⁻¹: J diagonal si diagonaliza; columnas de P como textos."""

    diagonaliza: bool
    bloques: list
    columnas: list      # textos de cada columna de P (mismo orden que los bloques)
    sobre: str          # «ℚ», «ℝ» o «ℂ»
    notas: list

    def texto(self) -> str:
        if self.diagonaliza:
            vals = [b.valor + (f" (×{b.veces})" if b.veces > 1 else "") for b in self.bloques]
            t = f"D = diag({', '.join(vals)})"
        else:
            t = "no diagonaliza; forma de Jordan J = " + " ⊕ ".join(
                (f"J{b.tamano}({b.valor})" if b.tamano > 1 else f"({b.valor})")
                + (f" (×{b.veces})" if b.veces > 1 else "")
                for b in self.bloques)
        t += "; P = [" + " | ".join(self.columnas) + "]"
        if self.sobre != "ℚ":
            t += f" (sobre {self.sobre})"
        if self.notas:
            t += "; " + "; ".join(self.notas)
        return t


def _raices_cuadratica(q):
    """q = λ² + bλ + c mónico: raíces a ± b′√D (a, b′ ∈ ℚ, D libre de cuadrados)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    c, b = q[0], q[1]
    disc = b * b - 4 * c
    k, libre = RZ._raiz_simplificada(abs(disc))
    D = libre if disc > 0 else -libre
    return [(-b / 2, k / 2, D), (-b / 2, -k / 2, D)]


def _en_raiz(a, raiz):
    """Σ cₖαᵏ evaluado en α = r + s√D: (x, y) con x + y√D."""
    r, s, D = raiz
    x, y = Fraction(0), Fraction(0)
    px, py = Fraction(1), Fraction(0)
    for c in a:
        x += c * px
        y += c * py
        px, py = px * r + py * s * D, px * s + py * r
    return x, y


def _texto_cuad(x, y, D) -> str:
    if y == 0:
        return str(x)
    rad = f"√{abs(D)}" if abs(D) != 1 else ""
    unidad = (rad + ("·i" if rad else "i")) if D < 0 else rad
    mag = abs(y)
    coef = "" if mag == 1 else f"{mag}·"
    if D > 0 and mag != 1 and mag.denominator != 1:
        coef = f"({mag})·"
    cuerpo = coef + unidad
    if x == 0:
        return ("-" if y < 0 else "") + cuerpo
    return f"{x} {'-' if y < 0 else '+'} {cuerpo}"


def descomponer(A, trace: Trace | None = None) -> Descomposicion:
    """Diagonalización exacta sobre ℚ, ℝ o ℂ (autovalores en ℚ(√D)) o, si no
    diagonaliza, la forma de Jordan con su base de cadenas; A·P = P·J comprobado
    exactamente en el cuerpo ℚ(α) de cada factor irreducible."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    coefs = polinomio_caracteristico(A, trace)
    factores = factores_irreducibles(coefs)
    trace.regla("algebra.factores", "p(λ) = " + " · ".join(
        f"({_texto_poli(q)})" + (f"^{m}" if m > 1 else "") for q, m in factores),
        why="Ruffini para las raíces racionales; el resto, en factores irreducibles "
            "sobre ℚ comprobados por división exacta")
    bloques, columnas, notas = [], [], []
    sobre = "ℚ"
    diagonaliza = True
    for q, m in sorted(factores, key=lambda t: (len(t[0]), [float(c) for c in t[0]])):
        d = len(q) - 1
        K = L.cuerpo("Q") if d == 1 else Extension(q)
        lam = K.de(-q[0]) if d == 1 else K.alfa()
        cadenas = _cadenas(A, lam, m, K, trace)
        if any(len(c) > 1 for c in cadenas):
            diagonaliza = False
        # comprobación exacta en K: A·v₁ = λv₁ y A·vₖ = λvₖ + vₖ₋₁
        for c in cadenas:
            for i, v in enumerate(c):
                Av = [_dot_k([K.de(x) for x in f], v, K) for f in A]
                esperado = [K.mul(lam, x) for x in v]
                if i:
                    esperado = [K.suma(a, b) for a, b in zip(esperado, c[i - 1])]
                if any(not K.igual(a, b) for a, b in zip(Av, esperado)):
                    raise _error("INTERNAL", "A·P ≠ P·J en ℚ(α)")
        if d == 1:
            val = str(-q[0])
            for c in cadenas:
                bloques.append(Bloque(val, len(c)))
                columnas.extend("(" + ", ".join(str(x) for x in v) + ")" for v in c)
        elif d == 2:
            for raiz in _raices_cuadratica(q):
                if raiz[2] < 0:
                    sobre = "ℂ"
                elif sobre == "ℚ":
                    sobre = "ℝ"
                val = _texto_cuad(raiz[0], raiz[1], raiz[2])
                for c in cadenas:
                    bloques.append(Bloque(val, len(c)))
                    columnas.extend("(" + ", ".join(
                        _texto_cuad(*_en_raiz(x, raiz), raiz[2]) for x in v) + ")" for v in c)
        else:
            sobre = "ℂ" if any(abs(z.imag) > 1e-9 for z in _raices_complejas(q)) else (
                "ℝ" if sobre == "ℚ" else sobre)
            texto_q = _texto_poli(q)
            notas.append(f"λ recorre las {d} raíces de {texto_q} = 0 (sin radicales "
                         "sencillos: se dejan en función de λ)")
            for c in cadenas:
                bloques.append(Bloque(f"λ [{texto_q} = 0]", len(c), d))
                columnas.extend("(" + ", ".join(_texto_en_alfa(x) for x in v) + ")" for v in c)
    if sum(b.tamano * b.veces for b in bloques) != n:
        raise _error("INTERNAL", "los bloques no suman n")
    trace.regla("algebra.jordan" if not diagonaliza else "algebra.diagonalizar",
                ("A diagonaliza" if diagonaliza else
                 "A no diagonaliza: alguna multiplicidad geométrica < algebraica") +
                f" sobre {sobre}",
                why="núcleos de (A − λI)ᵏ exactos en ℚ(λ); cada cadena v, Nv, … da un "
                    "bloque de Jordan")
    trace.verificacion("algebra.jordan_sub", "A·P = P·J comprobado exactamente en ℚ(λ) "
                       "(A·v₁ = λv₁, A·vₖ = λvₖ + vₖ₋₁)")
    return Descomposicion(diagonaliza, bloques, columnas, sobre, notas)


def indice_nilpotencia(M, trace: Trace | None = None) -> int | None:
    """Índice de nilpotencia k de una matriz cuadrada M (mínimo k tal que M^k = 0, k <= n).
    Devuelve None si M no es nilpotente."""
    from academic_core.domain.circuits.mathlab import espacios_gram_polinomios

    trace = trace if trace is not None else Trace()
    bandera = espacios_gram_polinomios.nucleos_iterados(M, trace)
    n = len(M)
    if len(bandera[-1]) == n:
        return len(bandera)
    return None
