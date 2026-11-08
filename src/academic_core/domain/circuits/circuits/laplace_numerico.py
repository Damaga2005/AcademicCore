# SPDX-License-Identifier: MIT
"""CI-2: antitransformada de Laplace **numérica** de alta precisión (límite 3, parte «sin raíces racionales»).

`laplace.fracciones_parciales` es exacta y rehúsa el grado > 2 sin raíces
racionales (y con más de una cuadrática irreducible). Esto cubre ese hueco **sin
fingir exactitud**: las raíces de `D(s)` salen por Aberth–Ehrlich en `Decimal`
(desde 60 cifras y, sin tope de grado, más si hace falta: ver `antitransformada_numerica`), los residuos por `r_k = N(p_k)/D′(p_k)` y la respuesta es

    x(t) = Σ_k r_k·e^{p_k·t}        (parte real; los polos complejos vienen en pares)

El resultado es **aproximado y se rotula así** (`exacto = False`); no
sustituye al camino exacto, que sigue mandando cuando existe.

Alcance (lo demás se rehúsa con motivo):

* `N/D` estrictamente propia (`gr N < gr D`), coeficientes `Fraction`;
* polos **simples**: `mcd(D, D′)` constante, comprobado en exacto. Un polo múltiple
  no racional haría perder precisión a Aberth (convergencia lineal) y no se intenta.

Verificación (falla cerrado, `InvarianteRota`):

1. **Recombinación**: `Σ r_k/(s − p_k)` frente a `N(s)/D(s)` (exacto, Fraction → Decimal) en
   puntos `s` reales fuera de los polos; desvío relativo ≤ 10⁻³⁰;
2. **Valor inicial**: `Σ r_k` = `lím s·X(s)` (cociente de coeficientes líderes si `gr D − gr N = 1`, si no 0);
3. **Polos reales o en pares conjugados**: la parte imaginaria de `x(t)` es ~0 por construcción.

No cubre: polos múltiples no racionales, impropias, ni la comprobación contra el MNA
(eso lo hace `resolver_laplace`, que llama aquí solo con `numerico=True`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.laplace import _deriv, mcd
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex

__all__ = ["RespuestaNumerica", "antitransformada_numerica"]

_PREC = 60                      # precisión de partida (antes, la única)
_TOL = Decimal("1e-30")
_MAX_ITER = 500                 # iteraciones de Aberth por precisión, más 20 por grado


def _prec() -> int:
    """La precisión de trabajo en curso (la fija `antitransformada_numerica`)."""
    return max(getcontext().prec, _PREC)


def _dec(x: Fraction) -> Decimal:
    """Fraction → Decimal con la precisión de trabajo (la ambiente son 28 cifras y daría error ~1e-28)."""
    with localcontext() as ctx:
        ctx.prec = _prec()
        return Decimal(x.numerator) / Decimal(x.denominator)


class _C:
    """Complejo de `Decimal` a la precisión del contexto en curso.

    `DecimalComplex` trabaja a 50 cifras fijas (lo comparte todo el repositorio);
    sin tope de grado hacen falta más (2026-11-08), así que Aberth, residuos y
    recombinación van con este, a la precisión que fija la llamada.
    """
    __slots__ = ("re", "im")

    def __init__(self, re, im=Decimal(0)):
        self.re, self.im = re, im

    def __add__(self, o):
        return _C(self.re + o.re, self.im + o.im)

    def __sub__(self, o):
        return _C(self.re - o.re, self.im - o.im)

    def __mul__(self, o):
        return _C(self.re * o.re - self.im * o.im, self.re * o.im + self.im * o.re)

    def __truediv__(self, o):
        d = o.re * o.re + o.im * o.im
        return _C((self.re * o.re + self.im * o.im) / d, (self.im * o.re - self.re * o.im) / d)

    def modulus(self) -> Decimal:
        return (self.re * self.re + self.im * self.im).sqrt()

    def is_zero_exact(self) -> bool:
        return self.re == 0 and self.im == 0


def _dc(x: Fraction) -> _C:
    return _C(_dec(x), Decimal(0))


def _horner(p, z):
    acc = _C(Decimal(0))
    for c in p:
        acc = acc * z + _dc(c)
    return acc


def _pi() -> Decimal:
    """π a la precisión en curso (Machin), para cos/sen de `evalua`."""
    def arctan_inv(x: int) -> Decimal:
        x2, term, total, k = x * x, Decimal(1) / x, Decimal(1) / x, 1
        eps = Decimal(10) ** (-(getcontext().prec + 2))
        while abs(term) > eps:
            term = -term / x2
            total += term / (2 * k + 1)
            k += 1
        return total
    with localcontext() as ctx:
        ctx.prec += 10
        v = 16 * arctan_inv(5) - 4 * arctan_inv(239)
    return +v


def _cos_sen(x: Decimal) -> tuple:
    """(cos x, sen x) a la precisión en curso: reducción a [−π, π] y Taylor."""
    with localcontext() as ctx:
        ctx.prec += 10 + max(0, x.adjusted())
        dos_pi = 2 * _pi()
        r = x - dos_pi * (x / dos_pi).to_integral_value()
        eps = Decimal(10) ** (-(ctx.prec + 2))
        c = s = Decimal(0)
        term, k = Decimal(1), 0         # term = r^k / k!
        while True:
            signo = -1 if (k // 2) % 2 else 1
            if k % 2 == 0:
                c += signo * term
            else:
                s += signo * term
            k += 1
            term = term * r / k
            if abs(term) < eps:
                break
    return +c, +s


@dataclass
class RespuestaNumerica:
    polos: tuple                    # DecimalComplex
    residuos: tuple                 # DecimalComplex
    exacto: bool = False
    comprobaciones: list = field(default_factory=list)
    cifras: int = _PREC             # precisión con la que se hallaron (y se evalúan)

    def evalua(self, t) -> Decimal:
        """x(t), t ≥ 0, Decimal (parte real de Σ r·e^{pt})."""
        if isinstance(t, float):
            raise EntradaInvalida("t como float no entra")
        with localcontext() as ctx:
            ctx.prec = self.cifras
            td = t if isinstance(t, Decimal) else (_dec(t) if isinstance(t, Fraction) else Decimal(t))
            if td < 0:
                return Decimal(0)
            total = Decimal(0)
            for p, r in zip(self.polos, self.residuos):
                modulo = (p.re * td).exp()
                c, s = _cos_sen(p.im * td) if p.im else (Decimal(1), Decimal(0))
                total += modulo * (r.re * c - r.im * s)
            return total

    def texto(self) -> str:
        """Descripción corta (no exacta) de la respuesta."""
        partes = []
        for p, r in zip(self.polos, self.residuos):
            if p.im == 0:
                partes.append(f"{_c(r.re)}·e^({_c(p.re)}·t)")
            elif p.im > 0:
                partes.append(f"2·e^({_c(p.re)}·t)·[{_c(r.re)}·cos({_c(p.im)}·t) − {_c(r.im)}·sen({_c(p.im)}·t)]")
        return " + ".join(partes) + f"   (numérico, {self.cifras} cifras; no exacto)"


def _c(x: Decimal) -> str:
    return f"{x:.10g}"


def _aberth(den) -> list:
    """Raíces de `den` por Aberth–Ehrlich a la precisión en curso; None si no converge."""
    n = len(den) - 1
    dd = _deriv(den)
    lead = den[0]
    # Cota de Fujiwara: |z| ≤ 2·max(|a_k/a_0|^(1/k), |a_n/(2·a_0)|^(1/n)).
    # La de Cauchy (1 + max|a_i/a_0|) llegaba a 1e52 con raíces de 1e6 en una
    # escalera RLC de grado 14 y Aberth no bajaba en 500 iteraciones (2026-11-07)
    partes = []
    for k, c in enumerate(den[1:], 1):
        if c == 0:
            continue
        x = abs(c / lead) / (2 if k == n else 1)
        partes.append((_dec(x).ln() / k).exp())
    radio = 2 * max(partes) if partes else Decimal(1)
    pi = _pi()
    zs = []
    for k in range(n):
        # puntos en una circunferencia, con un desfase irracional para no caer en simetrías
        c, s = _cos_sen(2 * pi * k / n + Decimal("0.4"))
        zs.append(_C(radio * c / 2, radio * s / 2))
    # parada relativa al módulo de cada raíz, 2 cifras por encima de lo que pide
    # la recombinación; el ruido de redondeo queda ~10^{−(cifras − grado)}
    umbral = Decimal(10) ** -min(getcontext().prec - 15, 40)
    uno = _C(Decimal(1))
    for _ in range(_MAX_ITER + 20 * n):
        mayor = Decimal(0)
        nuevos = []
        for k in range(n):
            pz = _horner(den, zs[k])
            dpz = _horner(dd, zs[k])
            if dpz.is_zero_exact():
                zs[k] = zs[k] + _C(Decimal("1e-20"), Decimal("1e-20"))
                nuevos.append(zs[k])
                mayor = Decimal(1)
                continue
            w = pz / dpz
            suma = _C(Decimal(0))
            for j in range(n):
                if j != k:
                    suma = suma + uno / (zs[k] - zs[j])
            corr = w / (uno - w * suma)
            nuevos.append(zs[k] - corr)
            escala = max(Decimal(1), zs[k].modulus())
            mayor = max(mayor, corr.modulus() / escala)
        zs = nuevos
        if mayor < umbral:
            return zs
    return None


def _cifras_suficientes(den) -> int:
    """Cifras con las que Aberth separa seguro las raíces de `den` (sin factores múltiples).

    Cota de separación de Mahler para un polinomio entero libre de cuadrados de
    grado n: `sep ≥ √3·n^{−(n+2)/2}·‖D‖₂^{1−n}`. Con `c = −log₁₀ sep` cifras se
    distinguen las raíces; se piden `2c + 60` (residuos `N(p)/D′(p)` incluidos).
    No es un tope arbitrario: es la precisión que la teoría da por suficiente.
    """
    import math
    m = 1
    for c in den:
        m = m * c.denominator // math.gcd(m, c.denominator)
    enteros = [abs(int(c * m)) for c in den]
    n = len(den) - 1
    log_norma = 0.5 * math.log10(sum(e * e for e in enteros))
    c = (n + 2) / 2 * math.log10(n) + (n - 1) * log_norma - 0.5 * math.log10(3)
    return int(2 * max(c, 0) + 60)


def antitransformada_numerica(num, den) -> RespuestaNumerica:
    """`N(s)/D(s)` (tuplas de Fraction, mayor grado primero) → `RespuestaNumerica`.

    Sin tope de grado (2026-11-08; antes 24): se empieza a 60 cifras y, si Aberth
    no converge o la recombinación no pasa, se dobla la precisión hasta las
    cifras que la cota de separación de raíces da por suficientes
    (`_cifras_suficientes`). Si ni así, se rehúsa (falla cerrado).
    """
    num = tuple(Fraction(c) for c in num)
    den = tuple(Fraction(c) for c in den)
    while len(num) > 1 and num[0] == 0:
        num = num[1:]
    if not den or den[0] == 0:
        raise EntradaInvalida("denominador nulo")
    grado = len(den) - 1
    if grado < 1:
        raise EntradaInvalida("denominador constante: no hay polos")
    if len(num) - 1 >= grado:
        raise EntradaInvalida("N/D no es estrictamente propia (gr N ≥ gr D): sin camino numérico")
    g = mcd(den, _deriv(den))
    if len(g) - 1 > 0:
        raise EntradaInvalida(
            "D tiene factores múltiples (mcd(D, D′) no constante): polos múltiples no se resuelven "
            "numéricamente (convergencia lineal de Aberth); factoriza antes por el camino exacto")
    cota = max(_cifras_suficientes(den), _PREC)
    cifras, intentos = _PREC, []
    while True:
        with localcontext() as ctx:
            ctx.prec = cifras     # toda la aritmética de abajo (incluido `2 * r`) a esta precisión
            polos = _aberth(den)
            if polos is None:
                intentos.append(f"{cifras} cifras: Aberth no converge")
            else:
                try:
                    resp = _resuelve(num, den, polos, cifras)
                    if intentos:
                        resp.comprobaciones.insert(
                            0, f"precisión subida a {cifras} cifras ({'; '.join(intentos)})")
                    return resp
                except InvarianteRota as exc:
                    intentos.append(f"{cifras} cifras: {exc}")
        if cifras >= cota:
            raise InvarianteRota(
                f"grado {grado}: sin resultado verificado ni con {cifras} cifras (la cota de "
                f"separación da {cota}): {'; '.join(intentos)}")
        cifras = min(2 * cifras, cota)


def _resuelve(num, den, polos, cifras) -> RespuestaNumerica:
    # reales exactos: la parte imaginaria residual es ruido (D real ⇒ pares conjugados)
    ruido = Decimal(10) ** -(cifras - 20)
    limpios = []
    for p in polos:
        escala = max(Decimal(1), p.modulus())
        re = Decimal(0) if abs(p.re) < ruido else p.re      # un polo en 0 (integrador) sale ~1e-70
        im = Decimal(0) if abs(p.im) < ruido * 10 ** 5 * escala else p.im
        limpios.append(_C(re, im))
    dd = _deriv(den)
    residuos = []
    for p in limpios:
        r = _horner(num, p) / _horner(dd, p)
        residuos.append(r if p.im != 0 else _C(r.re, Decimal(0)))
    _verifica(num, den, limpios, residuos)
    # se conservan solo los polos reales y los de parte imaginaria > 0 (el conjugado va en el «2·Re»)
    sel_p, sel_r = [], []
    for p, r in zip(limpios, residuos):
        if p.im == 0:
            sel_p.append(DecimalComplex(p.re, p.im)); sel_r.append(DecimalComplex(r.re, r.im))
        elif p.im > 0:
            sel_p.append(DecimalComplex(p.re, p.im))
            sel_r.append(DecimalComplex(2 * r.re, 2 * r.im))
    resp = RespuestaNumerica(tuple(sel_p), tuple(sel_r), cifras=cifras)
    resp.comprobaciones.append(
        f"recombinación en 7 puntos exactos a ≤ {_TOL} (relativo); {cifras} cifras")
    resp.comprobaciones.append("valor inicial = lím s·X(s)")
    return resp


def _verifica(num, den, polos, residuos) -> None:
    puntos = [Fraction(1, 2), Fraction(3), Fraction(7, 3), Fraction(-5, 4), Fraction(11, 5),
              Fraction(2, 7), Fraction(-9, 2)]
    peor = Decimal(0)
    for s in puntos:
        sd = _dc(s)
        exacto_den = sum((c * s ** (len(den) - 1 - i) for i, c in enumerate(den)), Fraction(0))
        if exacto_den == 0:
            continue
        exacto_num = sum((c * s ** (len(num) - 1 - i) for i, c in enumerate(num)), Fraction(0))
        ref_d = _dec(exacto_num / exacto_den)
        suma = _C(Decimal(0))
        for p, r in zip(polos, residuos):
            suma = suma + r / (sd - p)
        escala = max(abs(ref_d), Decimal(1))
        peor = max(peor, max(abs(suma.re - ref_d), abs(suma.im)) / escala)
    if peor > _TOL:
        raise InvarianteRota(f"la recombinación se aparta de N/D en {peor:.3g} (> {_TOL})")
    x0 = sum((r.re for r in residuos), Decimal(0))
    esperado = (num[0] / den[0]) if len(num) == len(den) - 1 else Fraction(0)
    esp = _dec(esperado)
    if abs(x0 - esp) > _TOL * max(abs(esp), Decimal(1)):
        raise InvarianteRota(f"valor inicial Σ r_k = {x0} ≠ {esp}")
