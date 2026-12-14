# SPDX-License-Identifier: MIT
"""Polinomio caracteristico, autovalores y autovectores exactos, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: polinomio_caracteristico, Autovalor, texto_autovalor, autovalores, autovalores_numericos, raices_complejas, autovectores.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab.algebra_lineal_base import (
    MAX_N,
    _a_frac,
    _cuadrada,
    _error,
    _no,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def polinomio_caracteristico(A, trace: Trace | None = None) -> list[Fraction]:
    """Coeficientes [c0..cn] del mónico det(λI − A), exactos (Faddeev-Leverrier)."""
    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    if n > MAX_N:
        raise _no(f"característico de {n}×{n}: hasta {MAX_N}×{MAX_N}")
    coefs = _leverrier(A)
    trace.regla("algebra.caracteristico", f"p(λ) = {_texto_poli(coefs)}",
                why="Faddeev-Leverrier exacto: Mₖ = A·Mₖ₋₁ + cₙ₋ₖ₊₁·I, cₙ₋ₖ = −tr(A·Mₖ)/k")
    if coefs[0] != (-1) ** n * _det_frac(A):
        raise _error("INTERNAL", "p(0) ≠ (−1)ⁿ·det(A)")
    return coefs


def _leverrier(A) -> list[Fraction]:
    n = len(A)
    c = [Fraction(0)] * (n + 1)
    c[n] = Fraction(1)
    Mk = [[Fraction(0)] * n for _ in range(n)]
    for k in range(1, n + 1):
        AM = [[sum(A[i][t] * Mk[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        Mk = [[AM[i][j] + (c[n - k + 1] if i == j else 0) for j in range(n)] for i in range(n)]
        AMk = [[sum(A[i][t] * Mk[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        c[n - k] = -sum(AMk[i][i] for i in range(n)) / k
    return c


def _texto_poli(coefs: list[Fraction]) -> str:
    partes = []
    for k in range(len(coefs) - 1, -1, -1):
        c = coefs[k]
        if c == 0:
            continue
        if k == 0:
            partes.append(f"{c}")
        elif k == 1:
            partes.append(f"{c}·λ" if c not in (1, -1) else ("λ" if c == 1 else "−λ"))
        else:
            partes.append(f"{c}·λ^{k}" if c not in (1, -1)
                          else (f"λ^{k}" if c == 1 else f"−λ^{k}"))
    return " + ".join(partes).replace("+ −", "− ").replace("+ -", "− ")


@dataclass(frozen=True)
class Autovalor:
    valor: object  # Fraction, mx.Expr real o (re, im) complejo
    multiplicidad: int

    def texto(self) -> str:
        base = texto_autovalor(self.valor)
        return base if self.multiplicidad == 1 else f"{base} (mult. {self.multiplicidad})"


def texto_autovalor(v) -> str:
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    def t(x):
        return str(x) if isinstance(x, Fraction) else mx.pretty(x)
    if isinstance(v, tuple):
        re, im = v
        neg = (im < 0) if isinstance(im, Fraction) else isinstance(im, mx.Neg)
        mag = (-im if isinstance(im, Fraction) else im.arg) if neg else im
        mag_t = "" if mag == 1 else t(mag) + "·"
        pre = "" if re == 0 else f"{t(re)} "
        return f"{pre}{'−' if neg else ('+' if pre else '')}{' ' if pre else ''}{mag_t}i"
    return t(v)


def _quitar_racionales(p: list[Fraction]) -> tuple[list[Fraction], list[Fraction]]:
    """Raíces racionales con multiplicidad (regla de Ruffini) y el cociente restante."""
    import math

    from academic_core.domain.circuits.mathlab import raices as RZ

    raices: list[Fraction] = []
    while p[0] == 0 and len(p) > 1:
        p = p[1:]
        raices.append(Fraction(0))
    if len(p) > 1:
        comun = math.lcm(*[c.denominator for c in p])
        enteros = [int(c * comun) for c in p]
        candidatos = sorted({Fraction(s * a, b) for a in RZ._divisores(enteros[0])
                             for b in RZ._divisores(enteros[-1]) for s in (1, -1)})
        for r in candidatos:
            while len(p) > 1 and RZ._eval(p, r) == 0:
                p, _ = RZ._divmod(p, [-r, Fraction(1)])
                raices.append(r)
    return raices, p


def _cuadratica_exacta(q: list[Fraction]) -> list:
    """Las dos raíces exactas de c + b·λ + a·λ² sin raíces racionales."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    c, b, a = q
    disc = b * b - 4 * a * c
    re = -b / (2 * a)
    k, libre = RZ._raiz_simplificada(abs(disc))
    rk = k / (2 * a)
    if disc > 0:
        return sorted([RZ._mas_raiz(re, rk, libre), RZ._mas_raiz(re, -rk, libre)],
                      key=lambda e: _float(e))
    im = RZ._mas_raiz(Fraction(0), abs(rk), libre)
    if libre == 1:
        im = abs(rk)
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    return [(re, im), (re, -im if isinstance(im, Fraction) else mx.Neg(im))]


def _float(v) -> float:
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    return float(v) if isinstance(v, Fraction) else float(mx.valor_real(v, {}))


def autovalores(A, trace: Trace | None = None) -> list:
    """Espectro exacto, con multiplicidad (cada λ repetido tantas veces como su
    multiplicidad algebraica): racionales (Fraction), reales en ℚ(√r) (mx.Expr) y
    complejos como (re, im) con im ≠ 0. Si queda un factor irreducible de grado ≥ 3
    no hay forma exacta sencilla: UNSUPPORTED (ver ``autovalores_numericos``)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    _cuadrada(A)
    coefs = polinomio_caracteristico(A, trace)
    racionales, resto = _quitar_racionales(list(coefs))
    if racionales:
        trace.regla("algebra.ruffini", "raíces racionales: " + ", ".join(
            str(v) for v in racionales), why="regla de las raíces racionales y Ruffini exacto")
    vals: list = sorted(racionales)
    if len(resto) > 1:
        # parte libre de cuadrados: cada factor irreducible repetido se trata una vez
        g = RZ._mcd(resto, RZ._deriv(resto)) if len(resto) > 2 else [Fraction(1)]
        libre = RZ._divmod(resto, g)[0] if len(g) > 1 else resto
        libre = [x / libre[-1] for x in libre]
        mult = (len(resto) - 1) // (len(libre) - 1)
        if len(libre) in (4, 5):
            # cúbica (Cardano o forma trigonométrica) y cuártica (Ferrari): forma exacta
            # en radicales; antes salía solo el número (auditoría 2026-10-12)
            from academic_core.domain.circuits.mathlab import cubica as CU

            try:
                trozos = CU.raices(libre) if len(libre) == 4 else CU.raices_cuartica(libre)
            except UnsupportedError:
                trozos = None
            if trozos is not None:
                exactas: list = []
                for t in trozos:
                    if t[0] == "real":
                        exactas.append(t[1])
                    else:
                        from academic_core.domain.circuits.mathlab import mvexpr as mx

                        exactas.extend([(t[1], t[2]), (t[1], mx.Neg(t[2]))])
                trace.regla("algebra.cardano" if len(libre) == 4 else "algebra.ferrari",
                            f"{_texto_poli(libre)} = 0 sin raíces racionales: "
                            + ("Cardano / forma trigonométrica" if len(libre) == 4 else "Ferrari"),
                            why="el característico de grado 3 o 4 se resuelve por radicales; "
                                "la forma trigonométrica evita los complejos cuando las tres "
                                "raíces son reales")
                for v in exactas:
                    vals.extend([v] * mult)
                trace.regla("algebra.autovalores", "λ = " + ", ".join(texto_autovalor(v) for v in vals))
                _verifica_autovalores(A, coefs, vals, trace)
                return vals
        if len(libre) != 3:
            raise _no(f"factor irreducible de grado {len(libre) - 1} sin raíces racionales: "
                      "sin forma exacta; usa los autovalores numéricos")
        pares = _cuadratica_exacta(libre)
        trace.regla("algebra.cuadratica", f"{_texto_poli(libre)} = 0 → λ = " + ", ".join(
            texto_autovalor(v) for v in pares) + (f" (mult. {mult})" if mult > 1 else ""),
            why="discriminante " + ("> 0: reales en ℚ(√r)" if not isinstance(pares[0], tuple)
                                    else "< 0: par complejo conjugado exacto"))
        for v in pares:
            vals.extend([v] * mult)
    trace.regla("algebra.autovalores", "λ = " + ", ".join(texto_autovalor(v) for v in vals))
    _verifica_autovalores(A, coefs, vals, trace)
    return vals


def autovalores_numericos(A) -> list[complex]:
    """Todas las raíces de p(λ) en coma flotante (Durand-Kerner), para el caso sin
    forma exacta; el llamador sella NUMERIC_ONLY."""
    return raices_complejas(polinomio_caracteristico(A))


def raices_complejas(p) -> list[complex]:
    """Durand-Kerner sobre un polinomio MÓNICO (coeficientes de grado 0 en adelante)."""
    coefs = [float(c) for c in p]
    n = len(coefs) - 1
    z = [complex(0.4, 0.9) ** k for k in range(n)]

    def p(x):
        t = 0j
        for c in reversed(coefs):
            t = t * x + c
        return t
    for _ in range(2000):
        nuevo = []
        for i, zi in enumerate(z):
            den = 1 + 0j
            for j, zj in enumerate(z):
                if i != j:
                    den *= zi - zj
            nuevo.append(zi - p(zi) / den if den != 0 else zi + 1e-9)
        if max(abs(a - b) for a, b in zip(nuevo, z)) < 1e-15:
            z = nuevo
            break
        z = nuevo
    z = [complex(round(w.real, 12), round(w.imag, 12)) for w in z]
    return sorted(z, key=lambda w: (w.real, w.imag))


def _verifica_autovalores(A, coefs, vals, trace) -> None:
    """Segundo camino: Σλ = traza(A) y Πλ = det(A) (exacto si todos son racionales,
    en coma flotante compleja si no) y cada λ racional anula p(λ)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    n = len(A)
    if len(vals) != n:
        raise _error("INTERNAL", f"{len(vals)} autovalores para una {n}×{n}")
    for v in vals:
        if isinstance(v, Fraction) and RZ._eval(coefs, v) != 0:
            raise _error("INTERNAL", f"λ = {v} no anula el característico")
    traza_a = sum(A[i][i] for i in range(n))
    det_a = _det_frac(A)
    if all(isinstance(v, Fraction) for v in vals):
        prod = Fraction(1)
        for v in vals:
            prod *= v
        if sum(vals) != traza_a or prod != det_a:
            raise _error("INTERNAL", "Σλ ≠ traza o Πλ ≠ det")
    else:
        zs = [complex(_float(v[0]), _float(v[1])) if isinstance(v, tuple) else complex(_float(v))
              for v in vals]
        prod = 1 + 0j
        for z in zs:
            prod *= z
        escala = max(1.0, max(abs(z) for z in zs)) ** n
        if abs(sum(zs) - float(traza_a)) > 1e-9 * escala or \
                abs(prod - float(det_a)) > 1e-9 * escala:
            raise _error("INTERNAL", "Σλ ≠ traza o Πλ ≠ det")
        for z in zs:
            pz = 0j
            for c in reversed(coefs):
                pz = pz * z + float(c)
            if abs(pz) > 1e-8 * escala:
                raise _error("INTERNAL", "un λ no anula el característico")
    trace.verificacion("algebra.traza_det", "Σλ = traza, Πλ = det y p(λ) = 0 para cada λ")


def _det_frac(A) -> Fraction:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    K = L.cuerpo("Q")
    M = [[K.de(x) for x in fila] for fila in A]
    return L.determinante(M, K)


def autovectores(A, lam, trace: Trace | None = None) -> list[list[Fraction]]:
    """Base del núcleo de (A − λI) con el motor lineal; λ tiene que ser racional."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    try:
        lam = Fraction(lam)
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise _error("BAD_INPUT", f"λ = {lam}: tiene que ser racional exacto") from exc
    M = [[L.cuerpo("Q").de(A[i][j] - (lam if i == j else 0)) for j in range(n)]
         for i in range(n)]
    K = L.cuerpo("Q")
    base = L.nucleo([list(f) for f in M], K, trace)
    if not base:
        raise _error("DEFECTIVE", f"λ = {lam} no tiene autovector (¿multiplicidad mal?)")
    trace.regla("algebra.autovectores", f"dim ker(A − {lam}I) = {len(base)}",
                why="autovector = núcleo de (A − λI) por Gauss exacto")
    for v in base:
        Av = [sum(A[i][j] * v[j] for j in range(n)) for i in range(n)]
        if any(Av[i] != lam * v[i] for i in range(n)):
            raise _error("INTERNAL", "A·v ≠ λ·v")
    trace.verificacion("algebra.av_sub", "A·v = λ·v para cada vector de la base")
    return [[Fraction(x) for x in v] for v in base]
