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
    A = _a_frac(A)
    n = _cuadrada(A)
    if n > MAX_N:
        raise _no(f"característico de {n}×{n}: hasta {MAX_N}×{MAX_N}")
    coefs = _leverrier(A)
    if trace is not None:
        trace.regla("algebra.caracteristico", f"p(λ) = {_texto_poli(coefs)}",
                    why="Faddeev-Leverrier exacto: Mₖ = A·Mₖ₋₁ + cₙ₋ₖ₊₁·I, cₙ₋ₖ = −tr(A·Mₖ)/k")
    if coefs[0] != (-1) ** n * _det_frac(A):
        raise _error("INTERNAL", "p(0) ≠ (−1)ⁿ·det(A)")
    return coefs


def _leverrier(A) -> list[Fraction]:
    from math import lcm as _lcm

    n = len(A)
    den = 1
    for fila in A:
        for v in fila:
            if type(v) is Fraction and v.denominator != 1:
                den = _lcm(den, v.denominator)
    if den == 1:
        Ai = [[int(v.numerator) if type(v) is Fraction else int(v) for v in fila] for fila in A]
    else:
        Ai = [
            [
                v.numerator * (den // v.denominator) if type(v) is Fraction else int(v) * den
                for v in fila
            ]
            for fila in A
        ]
    c_int = [0] * (n + 1)
    c_int[n] = 1
    # M_1 = I -> A*M_1 = A -> c_{n-1} = -tr(A)
    # En general: M_k = A*M_{k-1} + c_{n-k+1}*I, luego AM = A*M_k y c_{n-k} = -tr(AM)//k
    # Solo 1 multiplicación matricial por paso (y en k=n solo la traza diagonal!)
    AM = [[0] * n for _ in range(n)]
    for k in range(1, n + 1):
        ck_prev = c_int[n - k + 1]
        if k == 1:
            # M_1 = I -> AM = A_i
            AM = Ai
        else:
            # M_k = AM + ck_prev * I
            Mk = [row[:] for row in AM]
            for i in range(n):
                Mk[i][i] += ck_prev
            if k == n:
                # En el último paso solo hace falta la traza de A_i @ Mk
                tr = sum(Ai[i][t] * Mk[t][i] for i in range(n) for t in range(n))
                c_int[0] = -tr // n
                break
            AM = [
                [sum(Ai[i][t] * Mk[t][j] for t in range(n)) for j in range(n)]
                for i in range(n)
            ]
        tr = sum(AM[i][i] for i in range(n))
        c_int[n - k] = -tr // k

    if den == 1:
        return [Fraction(v) for v in c_int]
    out: list[Fraction] = [Fraction(0)] * (n + 1)
    out[n] = Fraction(1)
    pot = 1
    for k in range(1, n + 1):
        pot *= den
        out[n - k] = Fraction(c_int[n - k], pot)
    return out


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
        if not isinstance(mag, Fraction) and isinstance(mag, (mx.Add, mx.Sub, mx.Neg)):
            mag_t = f"({t(mag)})·"                         # −½·∛a·√3 + ½·∛b·√3, todo por i: sin paréntesis se lee otro número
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

    A = _a_frac(A)
    _cuadrada(A)
    coefs = polinomio_caracteristico(A, trace)
    racionales, resto = _quitar_racionales(list(coefs))
    if racionales and trace is not None:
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
                if trace is not None:
                    trace.regla("algebra.cardano" if len(libre) == 4 else "algebra.ferrari",
                                f"{_texto_poli(libre)} = 0 sin raíces racionales: "
                                + ("Cardano / forma trigonométrica" if len(libre) == 4 else "Ferrari"),
                                why="el característico de grado 3 o 4 se resuelve por radicales; "
                                    "la forma trigonométrica evita los complejos cuando las tres "
                                    "raíces son reales")
                for v in exactas:
                    vals.extend([v] * mult)
                if trace is not None:
                    trace.regla("algebra.autovalores", "λ = " + ", ".join(texto_autovalor(v) for v in vals))
                _verifica_autovalores(A, coefs, vals, trace)
                return vals
        if len(libre) != 3:
            raise _no(f"factor irreducible de grado {len(libre) - 1} sin raíces racionales: "
                      "sin forma exacta; usa los autovalores numéricos")
        pares = _cuadratica_exacta(libre)
        if trace is not None:
            trace.regla("algebra.cuadratica", f"{_texto_poli(libre)} = 0 → λ = " + ", ".join(
                texto_autovalor(v) for v in pares) + (f" (mult. {mult})" if mult > 1 else ""),
                why="discriminante " + ("> 0: reales en ℚ(√r)" if not isinstance(pares[0], tuple)
                                        else "< 0: par complejo conjugado exacto"))
        for v in pares:
            vals.extend([v] * mult)
    if trace is not None:
        trace.regla("algebra.autovalores", "λ = " + ", ".join(texto_autovalor(v) for v in vals))
    _verifica_autovalores(A, coefs, vals, trace)
    return vals


def autovalores_numericos(A) -> list[complex]:
    """Todas las raíces de p(λ) en coma flotante (Durand-Kerner), para el caso sin
    forma exacta; el llamador sella NUMERIC_ONLY."""
    return raices_complejas(polinomio_caracteristico(A))


def raices_complejas(p) -> list[complex]:
    """Aberth-Ehrlich (convergencia cúbica, actualización Gauss-Seidel) sobre un
    polinomio MÓNICO (coeficientes de grado 0 en adelante)."""
    import cmath
    import math

    coefs = [float(c) for c in p]
    n = len(coefs) - 1
    if n <= 0:
        return []
    lead = coefs[-1]
    if lead != 1.0 and lead != 0.0:
        coefs = [c / lead for c in coefs]
    if n == 1:
        r = -coefs[0]
        return [complex(round(r, 12), 0.0)]

    # Centro de masas de las raíces y cota de Fujiwara para el radio inicial
    center = -coefs[n - 1] / n
    r_max = 0.0
    for k in range(1, n + 1):
        ak = abs(coefs[n - k])
        if ak > 0.0:
            val = ak ** (1.0 / k)
            if val > r_max:
                r_max = val
    radius = max(1.0, 2.0 * r_max)
    two_pi_n = 2.0 * math.pi / n
    z = [center + radius * cmath.exp(1j * (two_pi_n * k + 0.1234567)) for k in range(n)]

    rev = coefs[::-1]
    rev_tail = rev[1:]
    abs_tail = [abs(c) for c in rev_tail]
    c0 = rev[0]
    abs_c0 = abs(c0)
    # Criterio de parada de Adams: error de redondeo de Horner ≤ 8·n·ε·Σ|c_k||z|^k
    eps_bound = 8.0 * n * 2.220446049250313e-16
    for _ in range(500):
        max_rel = 0.0
        for i in range(n):
            zi = z[i]
            azi = abs(zi)
            val = c0
            der = 0j
            err = abs_c0
            for c, ac in zip(rev_tail, abs_tail):
                der = der * zi + val
                val = val * zi + c
                err = err * azi + ac
            if abs(val) <= eps_bound * err:
                continue
            if der == 0j:
                z[i] = zi + (1e-9 + 1e-9j)
                max_rel = 1.0
                continue
            w = val / der
            s = 0j
            for j in range(n):
                if j != i:
                    d = zi - z[j]
                    if d != 0j:
                        s += 1.0 / d
            denom = 1.0 - w * s
            delta = w / denom if denom != 0j else w
            z[i] = zi - delta
            rel = abs(delta) / (1.0 + azi)
            if rel > max_rel:
                max_rel = rel
        if max_rel < 1e-13:
            break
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
    # polinomio_caracteristico ya verificó coefs[0] == (-1)^n * det(A)
    det_a = coefs[0] if (n & 1) == 0 else -coefs[0]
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
    if trace is not None:
        trace.verificacion("algebra.traza_det", "Σλ = traza, Πλ = det y p(λ) = 0 para cada λ")


def _det_frac(A) -> Fraction:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    K = L.cuerpo("Q")
    return L.determinante(A, K)


def autovectores(A, lam, trace: Trace | None = None) -> list[list[Fraction]]:
    """Base del núcleo de (A − λI) con el motor lineal; λ tiene que ser racional."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    A = _a_frac(A)
    n = _cuadrada(A)
    try:
        lam = lam if type(lam) is Fraction else Fraction(lam)
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise _error("BAD_INPUT", f"λ = {lam}: tiene que ser racional exacto") from exc
    M = [[A[i][j] - lam if i == j else A[i][j] for j in range(n)] for i in range(n)]
    K = L.cuerpo("Q")
    base = L.nucleo(M, K, trace)
    if not base:
        raise _error("DEFECTIVE", f"λ = {lam} no tiene autovector (¿multiplicidad mal?)")
    if trace is not None:
        trace.regla("algebra.autovectores", f"dim ker(A − {lam}I) = {len(base)}",
                    why="autovector = núcleo de (A − λI) por Gauss exacto")
    for v in base:
        for i in range(n):
            Ai = A[i]
            s = Fraction(0)
            for j in range(n):
                if Ai[j] and v[j]:
                    s += Ai[j] * v[j]
            if s != lam * v[i]:
                raise _error("INTERNAL", "A·v ≠ λ·v")
    if trace is not None:
        trace.verificacion("algebra.av_sub", "A·v = λ·v para cada vector de la base")
    return base
