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

* coeficientes `Fraction`; `N/D` propia o, desde el 2026-11-09, **impropia** (el
  cociente exacto da impulsos `δ^{(k)}`, exactos);
* polos simples y, desde el 2026-11-09, **múltiples no racionales**: Yun exacto
  separa `D = c·Π P_k^k` y Aberth va sobre cada `P_k` (raíces simples); la
  respuesta lleva `t^m·e^{pt}` (`potencias`).

Verificación (falla cerrado, `InvarianteRota`):

1. **Recombinación**: `Σ r_k/(s − p_k)` frente a `N(s)/D(s)` (exacto, Fraction → Decimal) en
   puntos `s` reales fuera de los polos; desvío relativo ≤ 10⁻³⁰;
2. **Valor inicial**: `Σ r_k` = `lím s·X(s)` (cociente de coeficientes líderes si `gr D − gr N = 1`, si no 0);
3. **Polos reales o en pares conjugados**: la parte imaginaria de `x(t)` es ~0 por construcción.

No cubre: la comprobación contra el MNA (eso lo hace `resolver_laplace`, que llama
aquí solo con `numerico=True`); el valor de los impulsos en t = 0 (son
distribuciones: se dan aparte, no se suman en `evalua`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction
from functools import lru_cache

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.laplace import (
    _deriv,
    _divmod,
    _eval,
    _mul,
    _yun,
)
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
    zr, zi = z.re, z.im
    ar = ai = Decimal(0)
    for c in p:
        cd = c if isinstance(c, Decimal) else _dec(c)
        ar, ai = ar * zr - ai * zi + cd, ar * zi + ai * zr
    return _C(ar, ai)


def _horner_y_deriv_dec(p_dec: tuple[Decimal, ...], z: _C) -> tuple[_C, _C]:
    """Evalúa P(z) y P'(z) en una sola pasada de Horner con coeficientes ya en Decimal."""
    zr, zi = z.re, z.im
    pr = p_dec[0]
    pi = Decimal(0)
    dr = di = Decimal(0)
    for c in p_dec[1:]:
        dr, di = dr * zr - di * zi + pr, dr * zi + di * zr + pi
        pr, pi = pr * zr - pi * zi + c, pr * zi + pi * zr
    return _C(pr, pi), _C(dr, di)


@lru_cache(maxsize=64)
def _pi_a_prec(prec: int) -> Decimal:
    """π a `prec` cifras (Machin), cacheado por precisión."""
    def arctan_inv(x: int, work_prec: int) -> Decimal:
        x2, term, total, k = x * x, Decimal(1) / x, Decimal(1) / x, 1
        eps = Decimal(10) ** (-(work_prec + 2))
        while abs(term) > eps:
            term = -term / x2
            total += term / (2 * k + 1)
            k += 1
        return total
    with localcontext() as ctx:
        ctx.prec = prec + 10
        v = 16 * arctan_inv(5, ctx.prec) - 4 * arctan_inv(239, ctx.prec)
    with localcontext() as ctx:
        ctx.prec = prec
        return +v


def _pi() -> Decimal:
    """π a la precisión en curso (Machin), para cos/sen de `evalua`."""
    return _pi_a_prec(getcontext().prec)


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
    """`x(t) = Σ_k Re(r_k·t^{m_k}·e^{p_k·t})` para t > 0, más impulsos en t = 0.

    `polos`/`residuos` (DecimalComplex) llevan ya el factor 2 de los pares
    conjugados (solo se guarda el de parte imaginaria > 0) y el 1/m! de cada
    potencia; `potencias` son los `m_k` (0 en un polo simple). `impulsos` son
    `(orden, coef)` exactos (`Fraction`): `coef·δ^{(orden)}(t)`, del cociente de
    una N/D impropia; no tienen valor en t > 0 y `evalua` no los suma.
    """
    polos: tuple                    # DecimalComplex
    residuos: tuple                 # DecimalComplex
    exacto: bool = False
    comprobaciones: list = field(default_factory=list)
    cifras: int = _PREC             # precisión con la que se hallaron (y se evalúan)
    potencias: tuple = ()           # m_k de t^{m_k}; vacío = todos 0
    impulsos: tuple = ()            # ((orden, Fraction), ...)

    def __post_init__(self):
        if not self.potencias:
            self.potencias = (0,) * len(self.polos)
        if len(self.potencias) != len(self.polos):
            raise EntradaInvalida("potencias y polos no casan")

    def evalua(self, t) -> Decimal:
        """x(t), t ≥ 0, Decimal (parte real de Σ r·t^m·e^{pt}; sin los impulsos)."""
        if isinstance(t, float):
            raise EntradaInvalida("t como float no entra")
        with localcontext() as ctx:
            ctx.prec = self.cifras
            td = t if isinstance(t, Decimal) else (_dec(t) if isinstance(t, Fraction) else Decimal(t))
            if td < 0:
                return Decimal(0)
            total = Decimal(0)
            for p, r, m in zip(self.polos, self.residuos, self.potencias):
                modulo = (p.re * td).exp()
                if m:
                    modulo *= td ** m
                c, s = _cos_sen(p.im * td) if p.im else (Decimal(1), Decimal(0))
                total += modulo * (r.re * c - r.im * s)
            return total

    def texto(self) -> str:
        """Descripción corta (no exacta) de la respuesta."""
        partes = []
        for orden, k in self.impulsos:
            partes.append(f"{k}·δ{chr(39) * orden}(t)" if orden else f"{k}·δ(t)")
        for p, r, m in zip(self.polos, self.residuos, self.potencias):
            tm = "" if m == 0 else ("t·" if m == 1 else f"t^{m}·")
            if p.im == 0:
                partes.append(f"{_c(r.re)}·{tm}e^({_c(p.re)}·t)")
            elif p.im > 0:
                partes.append(f"{tm}e^({_c(p.re)}·t)·[{_c(r.re)}·cos({_c(p.im)}·t) − "
                              f"{_c(r.im)}·sen({_c(p.im)}·t)]")
        return " + ".join(partes or ["0"]) + f"   (numérico, {self.cifras} cifras; no exacto)"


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
    # Preconvertir coeficientes Fraction -> Decimal una sola vez a la precisión en curso
    den_d = tuple(Decimal(c.numerator) / Decimal(c.denominator) for c in den)
    cero = Decimal(0)
    uno_d = Decimal(1)
    for _ in range(_MAX_ITER + 20 * n):
        mayor = cero
        nuevos = []
        for k in range(n):
            zk = zs[k]
            pz, dpz = _horner_y_deriv_dec(den_d, zk)
            if dpz.is_zero_exact():
                zk = zk + _C(Decimal("1e-20"), Decimal("1e-20"))
                zs[k] = zk
                nuevos.append(zk)
                mayor = uno_d
                continue
            w = pz / dpz
            sr = si = cero
            zkr, zki = zk.re, zk.im
            for j in range(n):
                if j != k:
                    zj = zs[j]
                    dr = zkr - zj.re
                    di = zki - zj.im
                    den_j = dr * dr + di * di
                    sr += dr / den_j
                    si -= di / den_j
            corr = w / (uno - w * _C(sr, si))
            nuevos.append(zk - corr)
            escala = max(uno_d, zk.modulus())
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

    Desde el 2026-11-09 (L9) también:

    * **impropia**: `N = q·D + R` exacto; `q` da los impulsos `q_k·δ^{(k)}(t)`
      (exactos) y `R/D` sigue por aquí;
    * **polos múltiples no racionales**: descomposición libre de cuadrados
      exacta (Yun, `D = c·Π P_k^k`); Aberth va sobre cada `P_k`, cuyas raíces son
      simples (convergencia cuadrática), y los coeficientes de `1/(s − p)^j` salen
      de la serie de Taylor de `R(s)/Q(s)` en `p`, con `Q = D/(s − p)^k` montado
      como `c·(P_k/(s − p))^k·Π_{i≠k} P_i^i`.
    """
    num = tuple(Fraction(c) for c in num)
    den = tuple(Fraction(c) for c in den)
    while len(num) > 1 and num[0] == 0:
        num = num[1:]
    while len(den) > 1 and den[0] == 0:
        den = den[1:]
    if not den or den[0] == 0:
        raise EntradaInvalida("denominador nulo")
    grado = len(den) - 1
    if grado < 1:
        raise EntradaInvalida("denominador constante: no hay polos")
    impulsos: tuple = ()
    if len(num) - 1 >= grado:
        coc, num = _divmod(num, den)
        g_q = len(coc) - 1
        impulsos = tuple((g_q - i, c) for i, c in enumerate(coc) if c != 0)
    factores = _yun(den)
    kmax = max(k for _f, k in factores)
    libre = (Fraction(1),)
    for f, _k in factores:
        libre = _mul(libre, f)
    cota = max(_cifras_suficientes(libre), _PREC) + 20 * (kmax - 1)
    if all(c == 0 for c in num):
        resp = RespuestaNumerica((), (), impulsos=impulsos)
        resp.comprobaciones.append("N es múltiplo exacto de D: solo impulsos (exactos)")
        return resp
    cifras, intentos = _PREC, []
    while True:
        with localcontext() as ctx:
            ctx.prec = cifras     # toda la aritmética de abajo (incluido `2 * r`) a esta precisión
            try:
                if kmax == 1:
                    polos = _aberth(den)
                    if polos is None:
                        raise _NoConverge
                    resp = _resuelve(num, den, polos, cifras)
                else:
                    resp = _resuelve_multiple(num, den, factores, cifras)
                if intentos:
                    resp.comprobaciones.insert(
                        0, f"precisión subida a {cifras} cifras ({'; '.join(intentos)})")
                if impulsos:
                    resp.impulsos = impulsos
                    resp.comprobaciones.insert(
                        0, "impropia: cociente exacto N = q·D + R; q da los impulsos δ^(k)")
                if kmax > 1:
                    resp.comprobaciones.append(
                        "polos múltiples: Yun exacto (multiplicidades "
                        + ", ".join(f"{len(f) - 1} raíz(es) ×{k}" for f, k in factores) + ")")
                return resp
            except _NoConverge:
                intentos.append(f"{cifras} cifras: Aberth no converge")
            except InvarianteRota as exc:
                intentos.append(f"{cifras} cifras: {exc}")
        if cifras >= cota:
            raise InvarianteRota(
                f"grado {grado}: sin resultado verificado ni con {cifras} cifras (la cota de "
                f"separación da {cota}): {'; '.join(intentos)}")
        cifras = min(2 * cifras, cota)


class _NoConverge(Exception):
    pass


def _poli_c(p) -> list:
    return [_dc(c) if isinstance(c, Fraction) else c for c in p]


def _mul_c(a: list, b: list) -> list:
    out = [_C(Decimal(0)) for _ in range(len(a) + len(b) - 1)]
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] = out[i + j] + x * y
    return out


def _taylor_c(p: list, z: _C, n: int) -> list:
    """Los `n` primeros coeficientes de Taylor de `p` en `z` (división sintética repetida)."""
    out, q = [], list(p)
    for _ in range(n):
        if not q:
            out.append(_C(Decimal(0)))
            continue
        acc, nuevo = _C(Decimal(0)), []
        for c in q:
            acc = acc * z + c
            nuevo.append(acc)
        out.append(nuevo.pop())       # el último acumulado es p(z); el resto, el cociente
        q = nuevo
    return out


def _limpia_polo(p: _C, cifras: int) -> _C:
    ruido = Decimal(10) ** -(cifras - 20)
    escala = max(Decimal(1), p.modulus())
    re = Decimal(0) if abs(p.re) < ruido else p.re
    im = Decimal(0) if abs(p.im) < ruido * 10 ** 5 * escala else p.im
    return _C(re, im)


def _resuelve_multiple(num, den, factores, cifras) -> RespuestaNumerica:
    """Polos con multiplicidad (Yun): `[(p, j, c_j)]` con `c_j` el coeficiente de `1/(s − p)^j`."""
    import math
    lead = den[0]
    terminos = []                                     # (p, j, c_j), todos los polos
    for idx, (f, k) in enumerate(factores):
        raices = _aberth(f) if len(f) > 2 else [_C(_dec(-f[1] / f[0]))]
        if raices is None:
            raise _NoConverge
        otros = [_poli_c((lead,))]
        for jdx, (g, kg) in enumerate(factores):
            if jdx != idx:
                for _ in range(kg):
                    otros = [_mul_c(otros[0], _poli_c(g))]
        for p in raices:
            p = _limpia_polo(p, cifras)
            # f/(s − p) por división sintética (el resto, f(p) ≈ 0, se descarta)
            acc, cociente = _C(Decimal(0)), []
            for c in _poli_c(f):
                acc = acc * p + c
                cociente.append(acc)
            cociente.pop()
            q = otros[0]
            for _ in range(k):
                q = _mul_c(q, cociente)
            nt = _taylor_c(_poli_c(num), p, k)
            qt = _taylor_c(q, p, k)
            if qt[0].is_zero_exact():
                raise InvarianteRota("Q(p) = 0: factores de Yun no coprimos")
            a = []
            for i in range(k):
                acc2 = nt[i]
                for l in range(1, i + 1):
                    acc2 = acc2 - qt[l] * a[i - l]
                a.append(acc2 / qt[0])
            for j in range(1, k + 1):
                c = a[k - j]
                terminos.append((p, j, c if p.im != 0 else _C(c.re, Decimal(0))))
    _verifica_multiple(num, den, terminos)
    sel_p, sel_r, sel_m = [], [], []
    for p, j, c in terminos:
        if p.im < 0:
            continue
        f = Decimal(math.factorial(j - 1))
        k2 = 1 if p.im == 0 else 2
        sel_p.append(DecimalComplex(p.re, p.im))
        sel_r.append(DecimalComplex(k2 * c.re / f, k2 * c.im / f))
        sel_m.append(j - 1)
    resp = RespuestaNumerica(tuple(sel_p), tuple(sel_r), cifras=cifras, potencias=tuple(sel_m))
    resp.comprobaciones.append(
        f"recombinación Σ c_j/(s − p)^j en 7 puntos exactos a ≤ {_TOL} (relativo); {cifras} cifras")
    resp.comprobaciones.append("valor inicial = lím s·X(s)")
    return resp


def _verifica_multiple(num, den, terminos) -> None:
    puntos = [Fraction(1, 2), Fraction(3), Fraction(7, 3), Fraction(-5, 4), Fraction(11, 5),
              Fraction(2, 7), Fraction(-9, 2)]
    peor = Decimal(0)
    for s in puntos:
        exacto_den = _eval(den, s)
        if exacto_den == 0:
            continue
        ref_d = _dec(_eval(num, s) / exacto_den)
        sd = _dc(s)
        suma = _C(Decimal(0))
        for p, j, c in terminos:
            base = sd - p
            pot = base
            for _ in range(j - 1):
                pot = pot * base
            suma = suma + c / pot
        escala = max(abs(ref_d), Decimal(1))
        peor = max(peor, max(abs(suma.re - ref_d), abs(suma.im)) / escala)
    if peor > _TOL:
        raise InvarianteRota(f"la recombinación se aparta de N/D en {peor:.3g} (> {_TOL})")
    x0 = sum((c.re for _p, j, c in terminos if j == 1), Decimal(0))
    esperado = (num[0] / den[0]) if len(num) == len(den) - 1 else Fraction(0)
    esp = _dec(esperado)
    if abs(x0 - esp) > _TOL * max(abs(esp), Decimal(1)):
        raise InvarianteRota(f"valor inicial Σ c_1 = {x0} ≠ {esp}")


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
