# SPDX-License-Identifier: MIT
"""CI-9 (olas 13 y 17): los prototipos paso bajo de los filtros activos (§10.11).

Cada aproximación da su prototipo **normalizado a la frecuencia de paso**
`Ωp = 1 rad/s` como ceros, polos y ganancia de referencia (`H(0)` del
prototipo, que es el máximo de la banda de paso salvo en Chebyshev I y
elíptico de orden par):

- **Butterworth**: polos en una circunferencia de radio
  `1/(10^(Ap/10)−1)^(1/(2n))`, de modo que en `Ωp = 1` la atenuación es
  exactamente `Ap`.
- **Chebyshev I**: `ε = √(10^(Ap/10)−1)`, polos
  `−sinh(a)·sin θk + j·cosh(a)·cos θk`, `a = asinh(1/ε)/n`.
- **Bessel-Thomson**: raíces del polinomio de Bessel inverso escaladas para
  que `|H(j·1)| = 1/√2`.
- **Chebyshev II** (ola 17): los polos son los inversos de los de un
  Chebyshev I de rizado `δ = 1/√(10^(As/10)−1)` y los ceros están en
  `±j/cos θk`; el conjunto se escala por `Ωs` para que la atenuación sea
  **exactamente `As` en `Ωs`**. En `Ωp = 1` la atenuación es ≤ `Ap`.
- **Elíptico (Cauer)** (ola 17): el método de Orfanidis («Lecture notes on
  elliptic filter design», 2006) con las funciones elípticas de Jacobi por la
  transformación descendente de Landen. `Ap` es exacto en `Ωp = 1`; el orden
  entero se cubre resolviendo la ecuación del grado, de modo que la banda de
  rechazo empieza en `Ωs' ≤ Ωs` con atenuación exactamente `As` (es lo que
  hace también `scipy.signal.ellipap`).

Todo en `Decimal` con la precisión de trabajo (50 cifras); los números
complejos son `DecimalComplex`. No se usa `float`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from math import factorial

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.logarithm import decimal_log10
from academic_core.domain.engineering.math.trig import (
    decimal_acosh,
    decimal_asinh,
    decimal_atan2,
    decimal_cos,
    decimal_cosh,
    decimal_pi,
    decimal_sin,
    decimal_sinh,
    decimal_sqrt,
    make_context,
)

__all__ = [
    "Prototipo",
    "TIPOS",
    "ellipk",
    "orden_minimo",
    "prototipo",
]

#: Las aproximaciones que se resuelven.
TIPOS = ("butterworth", "chebyshev1", "chebyshev2", "eliptico", "bessel")

#: Tipos con ceros finitos en el eje jω.
CON_CEROS = ("chebyshev2", "eliptico")

#: Iteraciones de la transformación de Landen: el módulo decrece de forma
#: cuadrática, así que 12 pasos bastan para llegar por debajo de 1e-50 con
#: cualquier `k ≤ 1 − 1e-12` (el límite que se admite).
_LANDEN_MAX = 40
_LANDEN_TOL = Decimal("1e-60")

_CERO = Decimal(0)
_UNO = Decimal(1)
_J = DecimalComplex(_CERO, _UNO)


@dataclass(frozen=True)
class Prototipo:
    """Un prototipo paso bajo normalizado a `Ωp = 1`.

    `ceros` y `polos` son `DecimalComplex` (conjuntos cerrados por
    conjugación). `ganancia` es `H(0)`. `omega_s` es el borde real de la
    banda de rechazo del prototipo (en Cauer, el que da el orden entero;
    en los demás, el pedido o `None`). `ap` y `as_` las atenuaciones con las
    que se ha normalizado.
    """

    tipo: str
    orden: int
    ceros: tuple
    polos: tuple
    ganancia: Decimal
    omega_s: Decimal | None
    nota: str = ""


def _diez_a(db: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.power(Decimal(10), ctx.divide(db, Decimal(10)))


def _eps(db: Decimal) -> Decimal:
    """`√(10^(A/10) − 1)`."""
    ctx = make_context()
    return decimal_sqrt(ctx.subtract(_diez_a(db), _UNO), ctx)


# ---------------------------------------------------------------------------
# Funciones elípticas de Jacobi (Orfanidis, por Landen descendente)
# ---------------------------------------------------------------------------

def _landen(k: Decimal) -> tuple:
    """Módulos descendentes `v_n` de Landen hasta que son despreciables."""
    ctx = make_context(10)
    vs = []
    actual = k
    for _ in range(_LANDEN_MAX):
        if actual <= _LANDEN_TOL:
            break
        kp = decimal_sqrt(ctx.subtract(_UNO, ctx.multiply(actual, actual)), ctx)
        actual = ctx.divide(actual, ctx.add(_UNO, kp))
        actual = ctx.multiply(actual, actual)
        vs.append(actual)
    return tuple(vs)


def ellipk(k: Decimal) -> Decimal:
    """Integral elíptica completa de primera especie `K(k)` (módulo `k`).

    `K = (π/2)·∏(1 + v_n)` con los módulos de Landen.
    """
    if k < 0 or k >= 1:
        raise EntradaInvalida(f"K(k) exige 0 ≤ k < 1, y k = {k}")
    ctx = make_context(10)
    producto = _UNO
    for v in _landen(k):
        producto = ctx.multiply(producto, ctx.add(_UNO, v))
    return ctx.multiply(ctx.divide(decimal_pi(ctx), Decimal(2)), producto)


def _ccos(z: DecimalComplex) -> DecimalComplex:
    ctx = make_context(10)
    return DecimalComplex(
        ctx.multiply(decimal_cos(z.re, ctx), decimal_cosh(z.im, ctx)),
        -ctx.multiply(decimal_sin(z.re, ctx), decimal_sinh(z.im, ctx)))


def _csin(z: DecimalComplex) -> DecimalComplex:
    ctx = make_context(10)
    return DecimalComplex(
        ctx.multiply(decimal_sin(z.re, ctx), decimal_cosh(z.im, ctx)),
        ctx.multiply(decimal_cos(z.re, ctx), decimal_sinh(z.im, ctx)))


def _cln(z: DecimalComplex) -> DecimalComplex:
    ctx = make_context(10)
    return DecimalComplex(ctx.ln(z.modulus()), decimal_atan2(z.im, z.re, ctx))


def _cacos(z: DecimalComplex) -> DecimalComplex:
    """`acos(z) = −j·ln(z + j·√(1 − z²))` (rama principal)."""
    uno = DecimalComplex(_UNO, _CERO)
    raiz = (uno - z * z).sqrt()
    valor = _cln(z + _J * raiz)
    return DecimalComplex(valor.im, -valor.re)


def _real(x) -> DecimalComplex:
    return x if isinstance(x, DecimalComplex) else DecimalComplex(Decimal(x), _CERO)


def _cde(u, k: Decimal) -> DecimalComplex:
    """`cd(uK, k)`: se parte de `cos(uπ/2)` y se asciende por Landen."""
    u = _real(u)
    medio_pi = DecimalComplex(decimal_pi() / Decimal(2), _CERO)
    w = _ccos(u * medio_pi)
    uno = DecimalComplex(_UNO, _CERO)
    for v in reversed(_landen(k)):
        vv = DecimalComplex(v, _CERO)
        w = (uno + vv) * w / (uno + vv * w * w)
    return w


def _sne(u, k: Decimal) -> DecimalComplex:
    """`sn(uK, k)`: se parte de `sin(uπ/2)` y se asciende por Landen."""
    u = _real(u)
    medio_pi = DecimalComplex(decimal_pi() / Decimal(2), _CERO)
    w = _csin(u * medio_pi)
    uno = DecimalComplex(_UNO, _CERO)
    for v in reversed(_landen(k)):
        vv = DecimalComplex(v, _CERO)
        w = (uno + vv) * w / (uno + vv * w * w)
    return w


def _acde(w: DecimalComplex, k: Decimal) -> DecimalComplex:
    """Inversa de `cde`: `u` tal que `cd(uK, k) = w` (descenso de Landen)."""
    uno = DecimalComplex(_UNO, _CERO)
    dos = DecimalComplex(Decimal(2), _CERO)
    anterior = k
    for v in _landen(k):
        ka = DecimalComplex(anterior, _CERO)
        w = w / (uno + (uno - w * w * ka * ka).sqrt()) * dos / (
            uno + DecimalComplex(v, _CERO))
        anterior = v
    u = _cacos(w)
    escala = Decimal(2) / decimal_pi()
    return DecimalComplex(u.re * escala, u.im * escala)


def _asne(w: DecimalComplex, k: Decimal) -> DecimalComplex:
    """Inversa de `sne`: `asne(w) = 1 − acde(w)`."""
    u = _acde(w, k)
    return DecimalComplex(_UNO - u.re, -u.im)


def _ellipdeg(n: int, k1: Decimal) -> Decimal:
    """Resuelve la ecuación del grado: el `k` que da orden exacto `n`.

    `k' = (k1')^n · ∏ sne(ui, k1')^4`, `ui = (2i−1)/n`, `i = 1..⌊n/2⌋`.
    """
    ctx = make_context(10)
    k1p = decimal_sqrt(ctx.subtract(_UNO, ctx.multiply(k1, k1)), ctx)
    kp = ctx.power(k1p, n)
    for i in range(1, n // 2 + 1):
        ui = ctx.divide(Decimal(2 * i - 1), Decimal(n))
        s = _sne(ui, k1p).re
        kp = ctx.multiply(kp, ctx.power(s, 4))
    return decimal_sqrt(ctx.subtract(_UNO, ctx.multiply(kp, kp)), ctx)


# ---------------------------------------------------------------------------
# Orden mínimo
# ---------------------------------------------------------------------------

def orden_minimo(tipo: str, ap: Decimal, as_: Decimal, omega_s: Decimal):
    """`(n, n_exacto)` para las aproximaciones con fórmula de orden.

    Bessel no la tiene: devuelve `(None, None)` y el llamador exige `n`.
    """
    ctx = make_context()
    if tipo == "bessel":
        return None, None
    ap_l = ctx.subtract(_diez_a(ap), _UNO)
    as_l = ctx.subtract(_diez_a(as_), _UNO)
    if tipo == "butterworth":
        exacto = ctx.divide(decimal_log10(ctx.divide(as_l, ap_l), ctx),
                            ctx.multiply(Decimal(2), decimal_log10(omega_s, ctx)))
    elif tipo in ("chebyshev1", "chebyshev2"):
        exacto = ctx.divide(
            decimal_acosh(decimal_sqrt(ctx.divide(as_l, ap_l), ctx), ctx),
            decimal_acosh(omega_s, ctx))
    elif tipo == "eliptico":
        k = ctx.divide(_UNO, omega_s)
        k1 = ctx.divide(decimal_sqrt(ap_l, ctx), decimal_sqrt(as_l, ctx))
        kp = decimal_sqrt(ctx.subtract(_UNO, ctx.multiply(k, k)), ctx)
        k1p = decimal_sqrt(ctx.subtract(_UNO, ctx.multiply(k1, k1)), ctx)
        _limite_modulo(kp, "Ωs demasiado cerca de 1")
        exacto = ctx.divide(ctx.multiply(ellipk(k), ellipk(k1p)),
                            ctx.multiply(ellipk(kp), ellipk(k1)))
    else:
        raise EntradaInvalida(f"aproximación desconocida: {tipo!r}")
    return int(exacto.to_integral_value(rounding=ROUND_CEILING)), exacto


def _limite_modulo(k: Decimal, motivo: str) -> None:
    if k <= Decimal("1e-12"):
        raise EntradaInvalida(
            f"módulo elíptico {k} fuera del dominio admitido ({motivo})")


# ---------------------------------------------------------------------------
# Prototipos
# ---------------------------------------------------------------------------

def _butterworth(n: int, ap: Decimal) -> Prototipo:
    ctx = make_context()
    factor = ctx.power(ctx.subtract(_diez_a(ap), _UNO),
                       ctx.divide(_UNO, Decimal(2 * n)))
    wc = ctx.divide(_UNO, factor)
    polos = []
    for k in range(n):
        angulo = ctx.divide(ctx.multiply(decimal_pi(), Decimal(2 * k + n + 1)),
                            Decimal(2 * n))
        polos.append(DecimalComplex(ctx.multiply(decimal_cos(angulo), wc),
                                    ctx.multiply(decimal_sin(angulo), wc)))
    return Prototipo("butterworth", n, (), tuple(polos), _UNO, None)


def _polos_chebyshev(n: int, eps: Decimal) -> tuple:
    ctx = make_context()
    a = ctx.divide(decimal_asinh(ctx.divide(_UNO, eps), ctx), Decimal(n))
    polos = []
    for k in range(n):
        theta = ctx.divide(ctx.multiply(decimal_pi(), Decimal(2 * k + 1)),
                           Decimal(2 * n))
        re = -ctx.multiply(decimal_sinh(a, ctx), decimal_sin(theta, ctx))
        im = ctx.multiply(decimal_cosh(a, ctx), decimal_cos(theta, ctx))
        if abs(re) < Decimal("1e-45"):
            re = _CERO
        if abs(im) < Decimal("1e-45"):
            im = _CERO
        polos.append(DecimalComplex(re, im))
    return tuple(polos)


def _chebyshev1(n: int, ap: Decimal) -> Prototipo:
    ctx = make_context()
    eps = _eps(ap)
    ganancia = (_UNO if n % 2 else
                ctx.divide(_UNO, decimal_sqrt(ctx.add(_UNO, ctx.multiply(eps, eps)),
                                              ctx)))
    return Prototipo("chebyshev1", n, (), _polos_chebyshev(n, eps), ganancia, None)


def _chebyshev2(n: int, as_: Decimal, omega_s: Decimal) -> Prototipo:
    """Chebyshev II con `As` exacto en `Ωs` (prototipo con `Ωp = 1`).

    Normalizado al borde de rechazo `Ωr = 1`: los polos son `1/p` con `p`
    los de Chebyshev I de `ε = 1/√(10^(As/10)−1)`, y los ceros `±j/cos θk`
    (`θk = (2k+1)π/(2n)`, sin el `cos θ = 0` del orden impar). Se escala
    por `Ωs`. `H(0) = 1`.
    """
    ctx = make_context()
    delta = ctx.divide(_UNO, _eps(as_))
    escala = DecimalComplex(omega_s, _CERO)
    uno = DecimalComplex(_UNO, _CERO)
    polos = tuple(escala * (uno / p) for p in _polos_chebyshev(n, delta))
    ceros = []
    for k in range(n):
        if 2 * k + 1 == n:
            continue
        theta = ctx.divide(ctx.multiply(decimal_pi(), Decimal(2 * k + 1)),
                           Decimal(2 * n))
        c = decimal_cos(theta, ctx)
        ceros.append(DecimalComplex(_CERO, ctx.divide(omega_s, c)))
    return Prototipo("chebyshev2", n, tuple(ceros), polos, _UNO, omega_s)


def _coeficientes_bessel(n: int) -> tuple:
    coefs = []
    for k in range(n + 1):
        coefs.append(Decimal(factorial(2 * n - k))
                     / (Decimal(2) ** (n - k) * Decimal(factorial(k))
                        * Decimal(factorial(n - k))))
    return tuple(coefs)


def _escala_bessel(coefs_asc: tuple) -> Decimal:
    ctx = make_context()
    desc = tuple(reversed(coefs_asc))
    objetivo = decimal_sqrt(Decimal("0.5"), ctx)
    a0 = DecimalComplex(coefs_asc[0], _CERO)

    def magnitud(w: Decimal) -> Decimal:
        acc = DecimalComplex(_CERO, _CERO)
        z = DecimalComplex(_CERO, w)
        for coef in desc:
            acc = acc * z + DecimalComplex(coef, _CERO)
        return (a0 / acc).modulus()

    lo, hi = _CERO, _UNO
    while magnitud(hi) > objetivo:
        hi *= 2
    for _ in range(120):
        medio = ctx.divide(ctx.add(lo, hi), Decimal(2))
        if magnitud(medio) > objetivo:
            lo = medio
        else:
            hi = medio
    return ctx.divide(ctx.add(lo, hi), Decimal(2))


def _bessel(n: int) -> Prototipo:
    coefs = _coeficientes_bessel(n)
    resultado = durand_kerner_roots(make_polynomial(tuple(reversed(coefs))))
    if resultado.status != "completed":
        raise EntradaInvalida(
            f"el motor de control no pudo con las raíces de Bessel: {resultado}")
    w3 = _escala_bessel(coefs)
    polos = tuple(DecimalComplex(r.re / w3, r.im / w3) for r in resultado.roots)
    return Prototipo("bessel", n, (), polos, _UNO, None)


def _eliptico(n: int, ap: Decimal, as_: Decimal) -> Prototipo:
    """Prototipo elíptico (Orfanidis) con `Ap` exacto en 1 y `As` exacto en `Ωs'`."""
    ctx = make_context()
    ep = _eps(ap)
    es = _eps(as_)
    k1 = ctx.divide(ep, es)
    _limite_modulo(k1, "Ap/As")
    k = _ellipdeg(n, k1)
    if k >= 1:
        raise EntradaInvalida("la ecuación del grado no dio un módulo < 1")
    _limite_modulo(ctx.subtract(_UNO, k), "orden demasiado alto para Ap/As")
    l_ = n // 2
    r = n % 2
    ceros = []
    polos = []
    # v0 = −j·asne(j/εp, k1)/n es real.
    v0 = _asne(DecimalComplex(_CERO, ctx.divide(_UNO, ep)), k1)
    v0 = ctx.divide(v0.im, Decimal(n))   # −j·(j·b) = b; asne es imaginario puro
    v0 = -v0 if v0 < 0 else v0
    for i in range(1, l_ + 1):
        ui = ctx.divide(Decimal(2 * i - 1), Decimal(n))
        zeta = _cde(ui, k).re
        wz = ctx.divide(_UNO, ctx.multiply(k, zeta))
        ceros.append(DecimalComplex(_CERO, wz))
        ceros.append(DecimalComplex(_CERO, -wz))
        p = _J * _cde(DecimalComplex(ui, -v0), k)
        polos.append(p)
        polos.append(p.conjugate())
    if r:
        p0 = _J * _sne(DecimalComplex(_CERO, v0), k)
        polos.append(DecimalComplex(p0.re, _CERO))
    ganancia = (_UNO if r else
                ctx.divide(_UNO, decimal_sqrt(ctx.add(_UNO, ctx.multiply(ep, ep)),
                                              ctx)))
    omega_s_real = ctx.divide(_UNO, k)
    return Prototipo("eliptico", n, tuple(ceros), tuple(polos), ganancia,
                     omega_s_real,
                     nota=f"Ωs efectivo = {omega_s_real} (k = {k})")


def prototipo(tipo: str, n: int, ap: Decimal, as_: Decimal,
              omega_s: Decimal | None) -> Prototipo:
    """El prototipo de `tipo` y orden `n` normalizado a `Ωp = 1`."""
    if tipo == "butterworth":
        return _butterworth(n, ap)
    if tipo == "chebyshev1":
        return _chebyshev1(n, ap)
    if tipo == "chebyshev2":
        if omega_s is None:
            raise EntradaInvalida("Chebyshev II necesita Ωs")
        return _chebyshev2(n, as_, omega_s)
    if tipo == "bessel":
        return _bessel(n)
    if tipo == "eliptico":
        return _eliptico(n, ap, as_)
    raise EntradaInvalida(f"aproximación desconocida: {tipo!r}")
