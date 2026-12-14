# SPDX-License-Identifier: MIT
"""Quínticas resolubles por radicales: la fórmula, no solo el certificado.

Abel–Ruffini dice que no hay fórmula GENERAL; un quíntico irreducible sobre ℚ
tiene fórmula por radicales exactamente cuando su grupo de Galois es resoluble,
es decir, está contenido (con una ordenación cíclica de las raíces) en el grupo de
Frobenius F₂₀ = ⟨(0 1 2 3 4), (1 2 4 3)⟩. El camino, sin dependencias externas:

1. **Raíces en alta precisión** (Durand–Kerner en coma flotante y Newton en
   complejos :class:`decimal.Decimal` a 60 cifras).
2. **Resolvente séxtica.** u = Σ xₖxₖ₊₁ − Σ xₖxₖ₊₂ (índices mod 5) es invariante
   por D₅ y cambia de signo con (1 2 4 3), así que θ = u² es invariante por F₂₀ y
   toma 6 valores sobre las ordenaciones. R(T) = Π(T − θᵢ) tiene coeficientes
   ENTEROS (polinomio simétrico con coeficientes enteros en raíces enteras
   algebraicas): se calculan en alta precisión y se redondean con un margen
   enorme. Si R es libre de cuadrados, **Gal ⊆ F₂₀ ⇔ R tiene una raíz entera**,
   que se comprueba en aritmética entera exacta.
3. **Resolventes de Lagrange.** Con la ordenación cuyo θ es entero,
   rⱼ = Σ ζ^{jk} xₖ (ζ = e^{2πi/5}, j = 1..4) y ρⱼ = rⱼ⁵. El conjunto {ρ₁, …, ρ₄}
   es estable por Galois (un elemento de F₂₀ y la acción sobre ζ solo permutan los
   índices j), así que Q(T) = Π(T − ρⱼ) ∈ ℤ[T]: una cuártica.
4. **Fórmula.** ρⱼ por Ferrari (con la cúbica resolvente por Cardano) y
   xₖ = −a₄/5 + (1/(5D))·Σⱼ ζ^{−jk}·ωⱼ·⁵√ρⱼ, con ⁵√ la raíz principal y ωⱼ la raíz
   quinta de la unidad que fija la rama (sin elegir ramas no hay fórmula: la
   expresión «⁵√» sola es ambigua).
5. **Verificación.** La fórmula se evalúa desde sus coeficientes enteros (no
   desde las raíces numéricas) y se sustituye en el polinomio original: el residuo
   tiene que ser < 10⁻⁴⁰.

Qué es prueba y qué no: la irreducibilidad y la raíz entera de R son exactas; los
coeficientes de R y Q son enteros por teoría y se obtienen redondeando un cálculo
a 60 cifras (el margen se registra); la fórmula se comprueba numéricamente a 40
cifras, que es un segundo camino, no una demostración simbólica.

Spec: MATH_LAB, quínticas resolubles por radicales (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: DC, Quintica, resolver.
"""

from __future__ import annotations

import cmath
import itertools
import math
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError

PREC = 60
MAX_COEF = 10 ** 12


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# complejos en Decimal
# ---------------------------------------------------------------------------


class DC:
    __slots__ = ("re", "im")

    def __init__(self, re, im=0):
        self.re = re if isinstance(re, Decimal) else Decimal(re) if not isinstance(re, float) \
            else Decimal(repr(re))
        self.im = im if isinstance(im, Decimal) else Decimal(im) if not isinstance(im, float) \
            else Decimal(repr(im))

    @staticmethod
    def de(z) -> "DC":
        if isinstance(z, DC):
            return z
        if isinstance(z, Fraction):
            return DC(Decimal(z.numerator) / Decimal(z.denominator))
        if isinstance(z, complex):
            return DC(z.real, z.imag)
        return DC(z)

    def __add__(self, o):
        o = DC.de(o)
        return DC(self.re + o.re, self.im + o.im)

    __radd__ = __add__

    def __sub__(self, o):
        o = DC.de(o)
        return DC(self.re - o.re, self.im - o.im)

    def __rsub__(self, o):
        return DC.de(o) - self

    def __neg__(self):
        return DC(-self.re, -self.im)

    def __mul__(self, o):
        o = DC.de(o)
        return DC(self.re * o.re - self.im * o.im, self.re * o.im + self.im * o.re)

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = DC.de(o)
        d = o.re * o.re + o.im * o.im
        if d == 0:
            raise ZeroDivisionError("división por 0 en ℂ")
        return DC((self.re * o.re + self.im * o.im) / d, (self.im * o.re - self.re * o.im) / d)

    def __rtruediv__(self, o):
        return DC.de(o) / self

    def __pow__(self, n: int):
        r = DC(1)
        b = self
        k = n
        while k:
            if k & 1:
                r = r * b
            b = b * b
            k >>= 1
        return r

    def abs(self) -> Decimal:
        return (self.re * self.re + self.im * self.im).sqrt()

    def c(self) -> complex:
        return complex(float(self.re), float(self.im))


def _raiz_n(w: DC, n: int, k: int = 0) -> DC:
    """Raíz n-ésima PRINCIPAL de w (la de cmath, argumento en (−π/n, π/n]) por la
    rama k: principal·e^{2πik/n}, refinada con Newton en Decimal."""
    if w.abs() == 0:
        return DC(0)
    z0 = cmath.exp(cmath.log(w.c()) / n) * cmath.exp(2j * math.pi * k / n)
    z = DC.de(z0)
    for _ in range(12):
        z = z - (z ** n - w) / (n * z ** (n - 1))
    return z


def _zeta(n: int = 5) -> DC:
    return _raiz_n(DC(1), n, 1)


# ---------------------------------------------------------------------------
# polinomio de entrada
# ---------------------------------------------------------------------------


def _horner(coefs: list, x: DC) -> DC:
    """coefs ascendentes."""
    r = DC(0)
    for c in reversed(coefs):
        r = r * x + DC.de(Fraction(c))
    return r


def _raices_float(coefs: list[int]) -> list[complex]:
    """Durand–Kerner para un mónico (ascendentes)."""
    n = len(coefs) - 1
    a = [complex(c) for c in coefs]
    zs = [(0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(2000):
        nuevas = []
        for i, z in enumerate(zs):
            num = sum(a[k] * z ** k for k in range(n + 1))
            den = 1
            for j, w in enumerate(zs):
                if j != i:
                    den *= (z - w)
            nuevas.append(z - num / den if den != 0 else z + 1e-9)
        if max(abs(u - v) for u, v in zip(nuevas, zs)) < 1e-15:
            zs = nuevas
            break
        zs = nuevas
    return zs


def _refina(coefs: list[int], z: complex) -> DC:
    x = DC.de(z)
    deriv = [k * coefs[k] for k in range(1, len(coefs))]
    for _ in range(30):
        f = _horner(coefs, x)
        d = _horner(deriv, x)
        if d.abs() == 0:
            break
        x = x - f / d
    return x


def _entero(z: DC, que: str, margen: list) -> int:
    re = z.re
    k = int(re.to_integral_value())
    err = max(abs(re - k), abs(z.im))
    margen.append(float(err))
    if err > Decimal("1e-25"):
        raise _no(f"{que} no sale entero en alta precisión (error {float(err):.2e}): "
                  "precisión insuficiente para estos coeficientes")
    return k


def _poli_de_raices(rs: list[DC]) -> list[DC]:
    """Coeficientes ascendentes de Π(T − r)."""
    p = [DC(1)]
    for r in rs:
        q = [DC(0)] * (len(p) + 1)
        for i, c in enumerate(p):
            q[i + 1] = q[i + 1] + c
            q[i] = q[i] - c * r
        p = q
    return p


def _eval_int(coefs: list[int], x: int) -> int:
    r = 0
    for c in reversed(coefs):
        r = r * x + c
    return r


# ---------------------------------------------------------------------------
# resultado
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Quintica:
    resoluble: bool | None
    grupo: str
    entero: tuple[int, ...]            # el quíntico entero deprimido z⁵ + … (ascendentes)
    desplazamiento: Fraction           # x = (z / D) + desplazamiento
    escala: int                        # D
    resolvente: tuple[int, ...]        # R(T), ascendentes
    theta: int | None
    cuartica: tuple[int, ...]          # Q(T), ascendentes
    definiciones: tuple[str, ...]      # la fórmula, paso a paso
    raices: tuple[complex, ...]
    residuo: float
    margen: float
    texto_grupo: str

    def texto(self) -> str:
        if not self.resoluble:
            return self.texto_grupo
        return (self.texto_grupo + "; " + "; ".join(self.definiciones)
                + "; raíces ≈ " + ", ".join(_txt_c(z) for z in self.raices)
                + f"; residuo de la fórmula en el polinomio original < {max(self.residuo, 1e-300):.1e}")


def _txt_c(z: complex) -> str:
    if abs(z.imag) < 1e-12:
        return f"{z.real:.12g}"
    return f"{z.real:.12g} {'+' if z.imag >= 0 else '−'} {abs(z.imag):.12g}i"


def _txt_poli(coefs, var: str = "T") -> str:
    partes = []
    n = len(coefs) - 1
    for k in range(n, -1, -1):
        c = coefs[k]
        if c == 0:
            continue
        mono = "" if k == 0 else var if k == 1 else f"{var}^{k}"
        if mono and abs(c) == 1:
            s = mono
        else:
            s = f"{abs(c)}" + (f"·{mono}" if mono else "")
        partes.append(("−" if c < 0 else "+") + " " + s)
    t = " ".join(partes) or "0"
    return t[2:] if t.startswith("+ ") else "−" + t[2:]


def _txt_q(q: Fraction) -> str:
    q = Fraction(q)
    t = str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"
    return f"({t})" if q < 0 or q.denominator != 1 else t


def _mas(q: Fraction, cola: str = "") -> str:
    """« + q·cola» o « − |q|·cola» (sin «+ -»)."""
    q = Fraction(q)
    a = abs(q)
    t = str(a.numerator) if a.denominator == 1 else f"{a.numerator}/{a.denominator}"
    return f" {'−' if q < 0 else '+'} {t}{cola}"


# ---------------------------------------------------------------------------
# el método
# ---------------------------------------------------------------------------


def _deprime(coefs) -> tuple[list[int], Fraction, int]:
    """x = z/D − a₄/5 con z⁵ + c₃z³ + c₂z² + c₁z + c₀ de coeficientes enteros."""
    a = [Fraction(c) for c in coefs]
    if len(a) != 6 or a[5] == 0:
        raise _error("BAD_INPUT", "se espera un polinomio de grado exactamente 5")
    a = [c / a[5] for c in a]
    h = -a[4] / 5
    # p(y + h): binomio
    b = [Fraction(0)] * 6
    for k, c in enumerate(a):
        for j in range(k + 1):
            b[j] += c * math.comb(k, j) * h ** (k - j)
    b[4] = Fraction(0)
    D = 1
    for k in range(5):
        if b[k]:
            # b_k·D^(5−k) entero
            m = 1
            while (b[k] * (D * m) ** (5 - k)).denominator != 1:
                m += 1
                if m > 10 ** 6:
                    raise _no("escala demasiado grande")
            D *= m
    ints = [int(b[k] * D ** (5 - k)) for k in range(5)] + [1]
    if max(abs(c) for c in ints) > MAX_COEF:
        raise _no(f"coeficientes mayores que {MAX_COEF} tras normalizar: fuera de alcance")
    return ints, h, D


def _irreducible(ints: list[int], rs: list[DC]) -> tuple[bool, str]:
    """Factor lineal o cuadrático sobre ℤ (Gauss): raíz entera, o par de raíces con
    suma y producto enteros; cada candidato se comprueba con división exacta."""
    for r in rs:
        k = int(round(float(r.re)))
        if abs(r.c() - k) < 1e-6 and _eval_int(ints, k) == 0:
            return False, f"z = {k} es raíz: el polinomio es reducible"
    for r1, r2 in itertools.combinations(rs, 2):
        s, p = (r1 + r2).c(), (r1 * r2).c()
        if abs(s.imag) < 1e-6 and abs(p.imag) < 1e-6:
            a, b = -int(round(s.real)), int(round(p.real))
            if abs(s.real + a) < 1e-6 and abs(p.real - b) < 1e-6:
                # división exacta por z² + a z + b
                q = list(ints)
                cociente = [0] * 4
                for k in range(5, 1, -1):
                    c = q[k]
                    cociente[k - 2] = c
                    q[k] -= c
                    q[k - 1] -= c * a
                    q[k - 2] -= c * b
                if q[0] == 0 and q[1] == 0:
                    return False, f"factor z² {'+' if a >= 0 else '−'} {abs(a)}z " \
                                  f"{'+' if b >= 0 else '−'} {abs(b)}: reducible"
    return True, "sin factor lineal ni cuadrático sobre ℤ (Gauss): irreducible sobre ℚ"


def _theta(xs: list[DC], orden: tuple[int, ...]) -> DC:
    x = [xs[i] for i in orden]
    u = DC(0)
    for k in range(5):
        u = u + x[k] * x[(k + 1) % 5] - x[k] * x[(k + 2) % 5]
    return u * u


def resolver(coefs, var: str = "x") -> Quintica:
    """``coefs`` ascendentes (a₀, …, a₅) racionales."""
    ints, _, _ = _deprime(coefs)
    # |raíz| ≤ M (Cauchy); θ ≲ (10M²)² y los coeficientes de R ≲ 20·θ⁶: se dan
    # cifras de sobra para redondearlos a enteros con margen
    M = 1 + max(abs(c) for c in ints[:5])
    prec = PREC + int(26 * math.log10(M + 1))
    with localcontext(Context(prec=prec, Emax=10 ** 6, Emin=-10 ** 6)):
        return _resolver(coefs, var)


def _resolver(coefs, var: str) -> Quintica:
    ints, h, D = _deprime(coefs)
    rs = [_refina(ints, z) for z in _raices_float(ints)]
    for r in rs:
        if _horner(ints, r).abs() > Decimal("1e-45"):
            raise _no("las raíces numéricas no convergen a la precisión pedida")
    irred, porque = _irreducible(ints, rs)
    if not irred:
        return Quintica(None, "reducible", tuple(ints), h, D, (), None, (), (porque,),
                        tuple(r.c() for r in rs), 0.0, 0.0,
                        f"{porque}: sus raíces salen de factores de grado ≤ 3 (Cardano o "
                        "factorización), no hace falta la teoría de quínticas")
    margen: list[float] = []
    ordenes = [(0,) + p for p in itertools.permutations(range(1, 5))]
    thetas = [(o, _theta(rs, o)) for o in ordenes]
    distintos: list[tuple[tuple[int, ...], DC]] = []
    for o, t in thetas:
        if all((t - u).abs() > Decimal("1e-30") for _, u in distintos):
            distintos.append((o, t))
    if len(distintos) != 6:
        raise _no(f"la resolvente séxtica no es libre de cuadrados ({len(distintos)} valores "
                  "distintos de θ): haría falta una transformación de Tschirnhaus")
    R = [_entero(c, "un coeficiente de la resolvente séxtica", margen)
         for c in _poli_de_raices([t for _, t in distintos])]
    texto_R = _txt_poli(R)
    raiz_entera = None
    orden_bueno = None
    for o, t in distintos:
        k = int(t.re.to_integral_value())
        if abs(t.im) < Decimal("1e-30") and abs(t.re - k) < Decimal("1e-30") and _eval_int(R, k) == 0:
            raiz_entera, orden_bueno = k, o
            break
    if raiz_entera is None:
        return Quintica(False, "A₅ o S₅", tuple(ints), h, D, tuple(R), None, (), (),
                        tuple(r.c() for r in rs), 0.0, max(margen),
                        f"resolvente séxtica R(T) = {texto_R} sin raíz entera (comprobado "
                        "con aritmética entera): el grupo de Galois no está en F₂₀, no es "
                        "resoluble y NO existe fórmula por radicales")
    # discriminante cuadrado ⇒ C₅ o D₅
    prod = DC(1)
    for i, j in itertools.combinations(range(5), 2):
        prod = prod * (rs[i] - rs[j])
    disc_c = prod * prod
    disc_i = _entero(disc_c, "el discriminante", margen)
    cuadrado = disc_i >= 0 and math.isqrt(disc_i) ** 2 == disc_i
    grupo = "C₅ o D₅" if cuadrado else "F₂₀"
    # resolventes de Lagrange
    x = [rs[i] for i in orden_bueno]
    z5 = _zeta(5)
    rj = []
    for j in range(1, 5):
        s = DC(0)
        for k in range(5):
            s = s + (z5 ** ((j * k) % 5)) * x[k]
        rj.append(s)
    rho = [r ** 5 for r in rj]
    Qc = [_entero(c, "un coeficiente de la cuártica de Lagrange", margen)
          for c in _poli_de_raices(rho)]
    defs, rho_formula = _ferrari(Qc, rho)
    # ramas de las raíces quintas
    ramas = []
    for j in range(4):
        principal = _raiz_n(rho_formula[j], 5, 0)
        mejor = min(range(5), key=lambda m: (principal * z5 ** m - rj[j]).abs())
        if (principal * z5 ** mejor - rj[j]).abs() > Decimal("1e-35"):
            raise _no("no se encuentra la rama de la raíz quinta: la fórmula no casa")
        ramas.append(mejor)
    # la fórmula desde los ρ de Ferrari (no desde las raíces numéricas)
    raices_formula = []
    for k in range(5):
        s = DC(0)
        for j in range(4):
            s = s + z5 ** ((-(j + 1) * k) % 5) * z5 ** ramas[j] * _raiz_n(rho_formula[j], 5, 0)
        zk = s / 5
        raices_formula.append(zk / D + DC.de(h))
    a = [Fraction(c) for c in coefs]
    residuo = max(float(_horner([c / a[5] for c in a], r).abs()) for r in raices_formula)
    if residuo > 1e-40:
        raise _no(f"la fórmula evaluada deja un residuo {residuo:.1e} en el polinomio: no se "
                  "publica")
    zeta_txt = "ζ = e^(2πi/5) = (√5 − 1)/4 + i·√(10 + 2√5)/4"
    ramas_txt = ", ".join(f"ω{j + 1} = ζ^{m}" for j, m in enumerate(ramas))
    xform = (f"{var}ₖ = (1/{5 * D})·Σⱼ₌₁⁴ ζ^(−jk)·ωⱼ·⁵√ρⱼ{_mas(h) if h else ''}, k = 0..4 "
             f"(⁵√ principal; {ramas_txt})")
    cambio = (f"{var} = z" if D == 1 else f"{var} = z/{D}") + (_mas(h) if h else "")
    definiciones = (
        f"deprimido y entero: {_txt_poli(ints, 'z')} = 0 con {cambio}",
        f"resolvente séxtica R(T) = {texto_R} con raíz entera θ = {raiz_entera}: Gal ⊆ F₂₀ "
        f"({grupo}), resoluble",
        f"resolventes de Lagrange rⱼ = Σₖ ζ^(jk)·zₖ en la ordenación cíclica de θ; ρⱼ = rⱼ⁵ son "
        f"las raíces de Q(T) = {_txt_poli(Qc)}",
        *defs,
        zeta_txt,
        xform,
    )
    texto = (f"grupo de Galois {grupo} (resoluble): fórmula por radicales construida con "
             "resolventes de Lagrange")
    return Quintica(True, grupo, tuple(ints), h, D, tuple(R), raiz_entera, tuple(Qc),
                    definiciones, tuple(r.c() for r in raices_formula), residuo,
                    max(margen), texto)


def _ferrari(Q: list[int], rho_num: list[DC]) -> tuple[list[str], list[DC]]:
    """Raíces de T⁴ + bT³ + cT² + dT + e por radicales, emparejadas con los ρ
    numéricos. Devuelve las definiciones (texto) y los valores EVALUADOS DESDE LA
    FÓRMULA, en el orden de ``rho_num``."""
    e_, d_, c_, b_ = (Fraction(Q[0]), Fraction(Q[1]), Fraction(Q[2]), Fraction(Q[3]))
    p = c_ - 3 * b_ ** 2 / 8
    q = d_ - b_ * c_ / 2 + b_ ** 3 / 8
    r = e_ - b_ * d_ / 4 + b_ ** 2 * c_ / 16 - 3 * b_ ** 4 / 256
    defs = [f"Ferrari: T = s{_mas(-b_ / 4)}, s⁴{_mas(p, '·s²')}{_mas(q, '·s')}{_mas(r)} = 0"]
    candidatos: list[tuple[str, DC]] = []
    if q == 0:
        Dd = p * p - 4 * r
        w = _raiz_n(DC.de(Dd), 2, 0)
        m1 = (DC.de(-p) + w) / 2
        m2 = (DC.de(-p) - w) / 2
        defs.append(f"bicuadrada: w = √{_txt_q(Dd)}, s² = (−{_txt_q(p)} ± w)/2")
        for nombre, m in (("+", m1), ("−", m2)):
            for sg in (1, -1):
                s = _raiz_n(m, 2, 0) * sg
                candidatos.append((f"s = {'+' if sg > 0 else '−'}√((−{_txt_q(p)} {nombre} w)/2)",
                                   s - DC.de(b_ / 4)))
    else:
        A, B, C = 2 * p, p * p - 4 * r, -q * q
        P = B - A * A / 3
        Qq = 2 * A ** 3 / 27 - A * B / 3 + C
        defs.append(f"cúbica resolvente y³{_mas(A, '·y²')}{_mas(B, '·y')}{_mas(C)} = 0; "
                    f"y = t{_mas(-A / 3)}, t³{_mas(P, '·t')}{_mas(Qq)} = 0")
        if P == 0:
            t = _raiz_n(DC.de(-Qq), 3, 0)
            defs.append(f"Cardano: t = ∛({_txt_q(-Qq)}) (principal)")
        else:
            Delta = Qq * Qq / 4 + P ** 3 / 27
            S = _raiz_n(DC.de(Delta), 2, 0)
            base = DC.de(-Qq / 2) + S
            signo = "+"
            if base.abs() < Decimal("1e-40"):
                base, signo = DC.de(-Qq / 2) - S, "−"
            U = _raiz_n(base, 3, 0)
            V = DC.de(-P / 3) / U
            t = U + V
            defs.append(f"Cardano: Δ = {_txt_q(Delta)}, U = ∛({_txt_q(-Qq / 2)} {signo} √Δ) "
                        f"(principal), t = U{_mas(-P / 3, '/U')}")
        y0 = t - DC.de(A / 3)
        sy = _raiz_n(y0, 2, 0)
        defs.append(f"y₀ = t{_mas(-A / 3)}, a = √y₀ (principal)")
        for e1 in (1, -1):
            inner = DC.de(-2 * p) - y0 - DC.de(2 * q) * e1 / sy
            ri = _raiz_n(inner, 2, 0)
            for e2 in (1, -1):
                s = (sy * e1 + ri * e2) / 2
                candidatos.append((f"s = ({'' if e1 > 0 else '−'}a {'+' if e2 > 0 else '−'} "
                                   f"√({_txt_q(-2 * p)} − y₀{_mas(-2 * q * e1, '/a')}))/2",
                                   s - DC.de(b_ / 4)))
    # emparejar con los ρ numéricos (cada ρ con su fórmula)
    salida: list[DC] = []
    usados: set[int] = set()
    for j, rn in enumerate(rho_num):
        mejor = min((i for i in range(len(candidatos)) if i not in usados),
                    key=lambda i: (candidatos[i][1] - rn).abs())
        if (candidatos[mejor][1] - rn).abs() > Decimal("1e-30") * max(Decimal(1), rn.abs()):
            raise _no("Ferrari no reproduce las raíces de la cuártica de Lagrange")
        usados.add(mejor)
        salida.append(candidatos[mejor][1])
        defs.append(f"ρ{j + 1}: T = {candidatos[mejor][0].split('s = ', 1)[1]}{_mas(-b_ / 4)}")
    return defs, salida
