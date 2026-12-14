# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``grandes_numeros.py``.

Procedencia: escisión por tema de ``grandes_numeros.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``grandes_numeros_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-25/ML-26, ley de los grandes números (`docs/labs/MATH_LAB.md`).
Incluye: Helpers compartidos: _exacta, _no_disponible, _numerica, _binom_cdf_le, _nb_ge, _nb_le, _colas_binomial, _colas_uniforme, _irwin_hall_cdf, _colas_uniforme_continua, _colas_negbin.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C

N_MAX = 2000
N_MAX_CONTINUA = 20000        # tope de n para la uniforme continua (solo cotas si n > 300)
MUESTRAS_MAX = 20000
PRESUPUESTO = 2_000_000
COSTE_MAX = 20_000_000        # coste total de simulación (n·muestras·coste por muestra)
ESTADOS_MAX = 2000
BINOM_N_MAX = 20000           # tope de ensayos de la suma binomial exacta
TOL_REL = 1e-12               # tolerancia relativa declarada para las cotas numéricas

LEYES = ("bernoulli", "binomial", "uniforme_discreta",
         "geometrica", "binomial_negativa", "poisson", "uniforme")
IRWIN_HALL_N_MAX = 300        # tope de n para la cola exacta de la uniforme continua

_NOTA_NUMERICAS = ("Cotas analíticas calculadas con math.exp: valores NUMÉRICOS "
                   "aproximados, NO probabilidades racionales exactas. Se contrastan "
                   "con la cola exacta con la tolerancia declarada.")


def _exacta(valor: Fraction, formula: str, suceso: str, **extra) -> dict:
    """Cota racional exacta, con su precisión y su suceso declarados."""
    return {"disponible": True, "valor": str(valor), "precision": "exacta (Fraction)",
            "formula": formula, "suceso": suceso, **extra}


def _no_disponible(motivo: str, **extra) -> dict:
    """Cota que no se afirma: se dice por qué, nunca se rellena con un número."""
    return {"disponible": False, "motivo": motivo, **extra}


def _numerica(valor: float, formula: str, suceso: str, **extra) -> dict:
    """Cota numérica: queda explícito que no es un valor racional exacto."""
    v = float(valor)
    if not math.isfinite(v):
        raise C.unsupported("una cota analítica dio un valor no finito")
    return {"disponible": True, "valor": v, "precision": "numerica (math.exp)",
            "tolerancia_relativa": TOL_REL, "formula": formula, "suceso": suceso, **extra}


def _binom_cdf_le(N: int, p: Fraction, c: int) -> Fraction:
    """``P(Bin(N, p) ≤ c)`` por recurrencia exacta sobre ``Fraction``.

    Solo se recorren ``c + 1`` términos (aunque ``N`` sea grande), partiendo de
    ``q**N``. ``N`` se acota: por encima la fracción crece sin límite y no se
    afirmaría exactitud, así que se falla cerrado con ``C.unsupported``.
    """
    if c < 0:
        return Fraction(0)
    if c >= N:
        return Fraction(1)
    if N > BINOM_N_MAX:
        raise C.unsupported(
            f"la cola exacta necesita Bin({N}, {p}): más de {BINOM_N_MAX} ensayos, "
            "no se afirma un valor racional")
    q = 1 - p
    termino = q ** N
    total = termino
    for j in range(c):
        termino *= Fraction(N - j, j + 1) * p / q
        total += termino
    return total


def _nb_ge(k: int, alpha: int, p: Fraction) -> Fraction:
    """``P(M ≥ k)`` con ``M ~ BinNeg(alpha, p)`` = fallos antes del éxito ``alpha``.

    Identidad cerrada: ``P(M ≥ k) = P(Bin(k + alpha − 1, p) ≤ alpha − 1)``.
    Es una fracción exacta: no hay truncamiento ni resto sin acotar.
    """
    if k <= 0:
        return Fraction(1)
    return _binom_cdf_le(k + alpha - 1, p, alpha - 1)


def _nb_le(m: int, alpha: int, p: Fraction) -> Fraction:
    """``P(M ≤ m) = 1 − P(Bin(m + alpha, p) ≤ alpha − 1)``, exacta."""
    if m < 0:
        return Fraction(0)
    return Fraction(1) - _binom_cdf_le(m + alpha, p, alpha - 1)


def _colas_binomial(total: int, p: Fraction, media: Fraction,
                    eps: Fraction, n: int) -> tuple[Fraction, Fraction]:
    """``(cola_inferior, cola_superior)`` de ``|S/n − μ| ≥ ε``, S ~ Bin(total, p)."""
    objetivo, umbral = n * media, n * eps
    actual = (1 - p) ** total
    ratio = p / (1 - p)
    inf = sup = Fraction(0)
    for k in range(total + 1):
        desviacion = Fraction(k) - objetivo
        if desviacion >= umbral:
            sup += actual
        if desviacion <= -umbral:
            inf += actual
        if k < total:
            actual *= Fraction(total - k, k + 1) * ratio
    return inf, sup


def _colas_uniforme(a: int, b: int, n: int, media: Fraction,
                    eps: Fraction) -> tuple[Fraction, Fraction]:
    """Convolución n-ésima exacta de U{a,…,b}; devuelve (inf, sup)."""
    m = b - a + 1
    dist = {0: Fraction(1)}
    for _ in range(n):
        nuevo: dict[int, Fraction] = {}
        for s, prob in dist.items():
            for k in range(a, b + 1):
                nuevo[s + k] = nuevo.get(s + k, Fraction(0)) + prob / m
        dist = nuevo
    inf = sup = Fraction(0)
    for s, prob in dist.items():
        desviacion = Fraction(s, n) - media
        if desviacion >= eps:
            sup += prob
        if desviacion <= -eps:
            inf += prob
    return inf, sup


def _irwin_hall_cdf(n: int, x: Fraction) -> Fraction:
    """P(U₁ + … + Uₙ ≤ x), Uᵢ ~ U[0,1] iid: (1/n!)·Σ_{k ≤ ⌊x⌋} (−1)ᵏ·C(n,k)·(x − k)ⁿ.

    Suma alterna exacta en ``Fraction`` (en coma flotante pierde todas las cifras
    para n ≳ 30); solo se usa con n ≤ ``IRWIN_HALL_N_MAX``.
    """
    if x <= 0:
        return Fraction(0)
    if x >= n:
        return Fraction(1)
    total = Fraction(0)
    for k in range(math.floor(x) + 1):
        total += (-1) ** k * math.comb(n, k) * (x - k) ** n
    return total / math.factorial(n)


def _colas_uniforme_continua(a: Fraction, b: Fraction, n: int, centro: Fraction,
                             eps: Fraction) -> tuple[Fraction, Fraction]:
    """(P(X̄ₙ − centro ≤ −ε), P(X̄ₙ − centro ≥ ε)) con Xᵢ ~ U[a,b]: X̄ₙ = a + (b−a)·T/n,
    T de Irwin–Hall. Ley continua: ≤ y < dan lo mismo."""
    ancho = b - a
    t_inf = n * (centro - eps - a) / ancho
    t_sup = n * (centro + eps - a) / ancho
    return _irwin_hall_cdf(n, t_inf), 1 - _irwin_hall_cdf(n, t_sup)


def _colas_negbin(shift: int, alpha: int, p: Fraction, media: Fraction,
                  eps: Fraction, n: int) -> tuple[Fraction, Fraction]:
    """Colas de ``S = shift + M``, M ~ BinNeg(alpha, p), con comparación en ``Fraction``.

    ``S ≥ n(μ+ε)`` equivale a ``S ≥ ceil(n(μ+ε))`` (S es entera); análogamente
    ``S ≤ floor(n(μ−ε))``. La cola de M se evalúa en forma cerrada, así que el
    resultado es exacto: no hay resto truncado que justificar.
    """
    umbral = n * eps
    centro = n * media
    U = math.ceil(centro + umbral)
    L = math.floor(centro - umbral)
    sup = Fraction(1) if U - shift <= 0 else _nb_ge(U - shift, alpha, p)
    inf = Fraction(0) if L - shift < 0 else _nb_le(L - shift, alpha, p)
    return inf, sup
