# SPDX-License-Identifier: MIT
"""CI-9 (olas 13 y 16): filtros activos paso bajo, paso alto y paso banda (§10.11).

La ola 13 dio el primer tramo del §10.11: **sintetizar** un filtro paso bajo a
partir de sus especificaciones y **realizarlo** con las dos topologías que el
temario usa para las secciones de segundo orden. La ola 16 añade las
respuestas **paso alto** y **paso banda** por transformación de frecuencia
del mismo prototipo, sus topologías, y la comprobación por **MNA del circuito
realizado** (etapa a etapa y la cascada entera), que la ola 13 declaraba
pendiente. El rechazo de banda, el paso todo, Chebyshev II, el elíptico y el
biquad de estado siguen fuera y se declaran en la puerta; no se finge que
estén hechos.

Lo que sí queda cerrado:

- **orden y polos** del prototipo de Butterworth, Chebyshev I y
  Bessel-Thomson, normalizado a `Ωp = 1`. Butterworth y Chebyshev I calculan
  el orden mínimo por la fórmula de la atenuación con la selectividad `Ωs`
  del prototipo (`fs/fp` en paso bajo, `fp/fs` en paso alto y
  `min |f² − f0²|/(B·f)` sobre los dos bordes de rechazo en paso banda);
  Bessel no tiene fórmula cerrada de orden y exige que se le diga `n`.
- **transformaciones**: paso bajo `s → s/ωp`; paso alto `s → ωp/s` (cada
  polo `p` del prototipo pasa a `ωp/p` y aparecen `n` ceros en el origen);
  paso banda `s → (s² + ω0²)/(B·s)` con `ω0² = ωp1·ωp2` y `B = ωp2 − ωp1`
  (cada polo real del prototipo da un biquad y cada par conjugado da dos).
- **secciones**: un polo real (orden impar, paso bajo o alto) y pares
  conjugados; cada par se convierte en un biquad con su `f0` y su `Q`,
  ordenados por `Q` creciente.
- **topologías**: paso bajo con RC + seguidor, Sallen-Key de ganancia unidad
  (`Q ≤ 10`) y MFB (`10 < Q ≤ 50`); paso alto con CR + seguidor,
  Sallen-Key paso alto de condensadores iguales (`Q ≤ 10`) y MFB paso alto
  (`10 < Q ≤ 50`); paso banda con MFB (Delyiannis-Friend) de condensadores
  iguales para todo `Q ≤ 50`. La ganancia de referencia (continua, infinito
  o centro de la banda) es la del prototipo; lo que las etapas no dan lo
  pone una **ganancia de ajuste** declarada, que no se dibuja.
- **respuesta**: Bode muestreado, retardo de grupo por derivada numérica de
  la fase y, solo en paso bajo, escalón con el motor de control.
- **GBW**: se compara la GBW disponible con la regla `GBW ≥ 20·f0·Q` de la
  sección más exigente y se estima el desplazamiento `≈f0·Q/GBW` como
  hipótesis marcada (no es una simulación del op-amp).

Todo el cálculo es Decimal; no se usa `float` ni se redondea a series E. Hay
tres comprobaciones con caminos distintos: el motor `control` (raíces del
denominador con `durand_kerner_roots`, `TransferFunctionTF.evaluate`,
`step_response`), la magnitud del producto de las etapas frente a la ideal y
el **MNA de alterna** (`ac.response.frequency_response`) sobre el netlist de
cada etapa y de la cascada, que no usa ninguna de las fórmulas cerradas de
las topologías: solo las conexiones y los valores de los componentes.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from fractions import Fraction
from math import factorial

from academic_core.domain.engineering.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.engineering.control.response import step_response
from academic_core.domain.engineering.control.tf import (
    TransferFunctionTF,
    make_tf,
    series,
)
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.pasos import Traza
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
    "Etapa",
    "Filtro",
    "PuntoBode",
    "PuntoMna",
    "RESPUESTAS",
    "Seccion",
    "TIPOS",
    "circuito_etapa",
    "circuito_filtro",
    "contrasta_mna",
    "disena_filtro",
]

#: Las aproximaciones que se resuelven. Chebyshev II y elíptico se declaran
#: pendientes en la puerta: no se implementan a medias.
TIPOS = ("butterworth", "chebyshev1", "bessel")

#: Las respuestas que se resuelven (ola 13: paso bajo; ola 16: paso alto y
#: paso banda). El rechazo de banda y el paso todo se declaran pendientes.
RESPUESTAS = ("paso_bajo", "paso_alto", "paso_banda")

#: Q máximo de una sección: por encima hace falta el biquad de estado.
_Q_MAX = Decimal(50)

#: Tolerancia relativa del contraste por MNA. Los dos caminos son Decimal de
#: 50 cifras con el mismo π; la diferencia medida es del orden de 1e-27.
_TOL_MNA = Decimal("1e-15")

_DB3 = Decimal("3.0102999566398119521373889472449302676818988146211")


# ---------------------------------------------------------------------------
# 0. Helpers numéricos
# ---------------------------------------------------------------------------

def _decimal(valor, que: str) -> Decimal:
    if isinstance(valor, bool):
        raise EntradaInvalida(f"{que} no admite un booleano")
    if isinstance(valor, Decimal):
        salida = valor
    elif isinstance(valor, int):
        salida = Decimal(valor)
    elif isinstance(valor, Fraction):
        salida = Decimal(valor.numerator) / Decimal(valor.denominator)
    elif isinstance(valor, str):
        try:
            salida = Decimal(valor.strip())
        except Exception as exc:  # noqa: BLE001 - el texto se explica
            raise EntradaInvalida(f"{que} no es un número: {valor!r}") from exc
    else:
        try:
            salida = Decimal(str(valor))
        except Exception as exc:  # noqa: BLE001
            raise EntradaInvalida(f"{que} no es un número: {valor!r}") from exc
    if not salida.is_finite():
        raise EntradaInvalida(f"{que} tiene que ser finito, y es {valor!r}")
    return salida


def _positivo(valor, que: str) -> Decimal:
    numero = _decimal(valor, que)
    if numero <= 0:
        raise EntradaInvalida(f"{que} tiene que ser positivo, y es {numero}")
    return numero


def _w(f: Decimal) -> Decimal:
    return Decimal(2) * decimal_pi() * f


def _f(w: Decimal) -> Decimal:
    return w / (Decimal(2) * decimal_pi())


def _db(magnitud: Decimal) -> Decimal:
    if magnitud <= 0:
        return Decimal("-Infinity")
    return Decimal(20) * decimal_log10(magnitud)


def _eval_poly_desc(coefs: tuple, z: DecimalComplex) -> DecimalComplex:
    """Evalúa un polinomio en coeficientes descendentes (Horner)."""
    acc = DecimalComplex(Decimal(0), Decimal(0))
    for coef in coefs:
        acc = acc * z + DecimalComplex(coef, Decimal(0))
    return acc


def _geomspace(low: Decimal, high: Decimal, n: int) -> tuple:
    if n < 1:
        raise EntradaInvalida("la rejilla de Bode necesita al menos un punto")
    if n == 1:
        return (low,)
    ctx = make_context()
    ln_low = ctx.ln(low)
    ln_high = ctx.ln(high)
    paso = ctx.divide(ctx.subtract(ln_high, ln_low), Decimal(n - 1))
    return tuple(ctx.exp(ctx.add(ln_low, ctx.multiply(paso, Decimal(i))))
                 for i in range(n))


# ---------------------------------------------------------------------------
# 1. Polos de las tres aproximaciones (escalados a `ωp`)
# ---------------------------------------------------------------------------
#
# Las tres funciones reciben la frecuencia angular de paso `wp`: el paso bajo
# les da `2π·fp`; el paso alto y el paso banda, `1` (el prototipo
# normalizado), y transforman después.

def _polos_butterworth(n: int, wp: Decimal, ap_db: Decimal) -> tuple:
    """Polos de Butterworth con `Ap` exacto en `fp`.

    El prototipo normalizado tiene los polos en la circunferencia unidad. La
    escala no es `ωp` sino `ωp/(10^(Ap/10)−1)^(1/(2n))`: así en `fp` la
    atenuación es exactamente `Ap` y no los 3,01 dB del prototipo. La fórmula
    del orden del temario usa esta misma escala, de modo que el ejemplo
    `Ap = 1 dB`, `As = 40 dB`, `fs/fp = 2` sigue dando `n = 8`.
    """
    ctx = make_context()
    factor = ctx.power(ctx.subtract(
        ctx.power(Decimal(10), ctx.divide(ap_db, Decimal(10))), Decimal(1)),
        ctx.divide(Decimal(1), Decimal(2 * n)))
    wc = ctx.divide(wp, factor)
    polos = []
    for k in range(n):
        angulo = ctx.divide(
            ctx.multiply(decimal_pi(),
                         Decimal(2 * k + n + 1)),
            Decimal(2 * n))
        polos.append(DecimalComplex(
            ctx.multiply(decimal_cos(angulo), wc),
            ctx.multiply(decimal_sin(angulo), wc)))
    return tuple(polos)


def _polos_chebyshev1(n: int, wp: Decimal, ap_db: Decimal) -> tuple:
    """Polos de Chebyshev I con rizado `Ap` en la banda de paso.

    `ε = √(10^(Ap/10)−1)`; los polos normalizados son
    `−sinh(a)·sin(θk) + j·cosh(a)·cos(θk)`, con
    `a = asinh(1/ε)/n` y `θk = (2k+1)π/(2n)`. Se escalan por `ωp`.
    """
    ctx = make_context()
    eps = decimal_sqrt(ctx.subtract(
        ctx.power(Decimal(10), ctx.divide(ap_db, Decimal(10))), Decimal(1)), ctx)
    a = ctx.divide(decimal_asinh(ctx.divide(Decimal(1), eps), ctx), Decimal(n))
    polos = []
    for k in range(n):
        theta = ctx.divide(ctx.multiply(decimal_pi(), Decimal(2 * k + 1)),
                           Decimal(2 * n))
        re = ctx.multiply(
            ctx.multiply(Decimal(-1), decimal_sinh(a, ctx)),
            decimal_sin(theta, ctx))
        im = ctx.multiply(decimal_cosh(a, ctx), decimal_cos(theta, ctx))
        polos.append(DecimalComplex(ctx.multiply(re, wp), ctx.multiply(im, wp)))
    return tuple(polos)


def _coeficientes_bessel(n: int) -> tuple:
    """Coeficientes ascendentes del polinomio de Bessel inverso `θn(s)`.

    `θn(s) = Σ (2n−k)! / (2^(n−k)·k!·(n−k)!) · s^k`. Es el denominador
    del filtro de Bessel-Thomson normalizado a retardo unitario.
    """
    coefs = []
    for k in range(n + 1):
        numerador = Decimal(factorial(2 * n - k))
        denominador = (Decimal(2) ** (n - k)
                       * Decimal(factorial(k))
                       * Decimal(factorial(n - k)))
        coefs.append(numerador / denominador)
    return tuple(coefs)


def _escala_bessel(coefs_asc: tuple) -> Decimal:
    """Frecuencia normalizada a la que el Bessel cae 3,01 dB.

    No hay tabla ni fórmula cerrada que no dependa de `n`; se busca por
    bisección sobre `|θn(0)/θn(jω)| = 1/√2`. La función es monótona en el
    tramo de interés, y la bisección se hace con Decimal.
    """
    ctx = make_context()
    desc = tuple(reversed(coefs_asc))
    objetivo = decimal_sqrt(Decimal("0.5"), ctx)
    a0 = coefs_asc[0]

    def magnitud(w: Decimal) -> Decimal:
        valor = _eval_poly_desc(desc, DecimalComplex(Decimal(0), w))
        return (DecimalComplex(a0, Decimal(0)) / valor).modulus()

    lo = Decimal(0)
    hi = Decimal(1)
    while magnitud(hi) > objetivo:
        hi *= 2
    for _ in range(120):
        medio = ctx.divide(ctx.add(lo, hi), Decimal(2))
        if magnitud(medio) > objetivo:
            lo = medio
        else:
            hi = medio
    return ctx.divide(ctx.add(lo, hi), Decimal(2))


def _polos_bessel(n: int, wp: Decimal) -> tuple:
    """Polos de Bessel escalados para que `wp` sea el punto de −3,01 dB."""
    coefs = _coeficientes_bessel(n)
    desc = tuple(reversed(coefs))
    resultado = durand_kerner_roots(make_polynomial(desc))
    if resultado.status != "completed":
        raise EntradaInvalida(
            f"el motor de control no pudo con las raíces de Bessel: {resultado}")
    w3 = _escala_bessel(coefs)
    escala = wp / w3
    return tuple(DecimalComplex(raiz.re * escala, raiz.im * escala)
                 for raiz in resultado.roots)


# ---------------------------------------------------------------------------
# 2. Secciones ideales y función de transferencia
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Seccion:
    """Una sección ideal del filtro: un polo real o un par conjugado."""

    f0: Decimal
    q: Decimal | None
    polos: tuple
    tf: TransferFunctionTF

    @property
    def tipo(self) -> str:
        return "primer orden" if self.q is None else "biquad"


def _producto_menos_polos(polos: tuple) -> Decimal:
    """`∏(−p)` de un conjunto de polos cerrado por conjugación (es real).

    Es la ganancia de continua de `1/∏(s−p)` invertida: para un polo real,
    `−Re(p)`; para cada par conjugado, `|p|²`.
    """
    producto = Decimal(1)
    for polo in polos:
        if abs(polo.im) <= Decimal("1e-30"):
            producto *= -polo.re
        elif polo.im > 0:
            producto *= (polo.re * polo.re + polo.im * polo.im)
    return producto


def _tf_de_polos(polos: tuple, ganancia: Decimal,
                 ceros_en_origen: int = 0) -> TransferFunctionTF:
    """Construye `H(s) = ganancia·s^m / ∏(s−p)` con polos complejos conjugados.

    `m = ceros_en_origen`: 0 en paso bajo, `n` en paso alto y en paso banda.
    """
    den = make_polynomial((Decimal(1),))
    for polo in polos:
        if abs(polo.im) <= Decimal("1e-30"):
            factor = make_polynomial((Decimal(1), -polo.re))
            den = den.multiply(factor)
    vistos = set()
    for polo in polos:
        if abs(polo.im) <= Decimal("1e-30"):
            continue
        if polo.im < 0:
            continue
        clave = (polo.re, abs(polo.im))
        if clave in vistos:
            continue
        vistos.add(clave)
        w2 = polo.re * polo.re + polo.im * polo.im
        factor = make_polynomial((Decimal(1), Decimal(-2) * polo.re, w2))
        den = den.multiply(factor)
    num = (ganancia,) + (Decimal(0),) * ceros_en_origen
    return make_tf(num, den.coeffs)


def _tf_seccion(respuesta: str, w0: Decimal, q: Decimal | None) -> TransferFunctionTF:
    """La sección ideal normalizada a ganancia 1 en su referencia.

    Paso bajo: 1 en continua; paso alto: 1 en infinito; paso banda: 1 en su
    centro `ω0`.
    """
    if q is None:
        if respuesta == "paso_alto":
            return make_tf((Decimal(1) / w0, Decimal(0)),
                           (Decimal(1) / w0, Decimal(1)))
        return make_tf((Decimal(1),), (Decimal(1) / w0, Decimal(1)))
    den = (Decimal(1) / (w0 * w0), Decimal(1) / (q * w0), Decimal(1))
    if respuesta == "paso_alto":
        return make_tf((Decimal(1) / (w0 * w0), Decimal(0), Decimal(0)), den)
    if respuesta == "paso_banda":
        return make_tf((Decimal(1) / (q * w0), Decimal(0)), den)
    return make_tf((Decimal(1),), den)


def _secciones_de_polos(polos: tuple, respuesta: str = "paso_bajo") -> tuple:
    """Agrupa polos en secciones y las ordena por `Q` creciente."""
    secciones = []
    reales = [p for p in polos if abs(p.im) <= Decimal("1e-30")]
    pares = [p for p in polos if p.im > Decimal("1e-30")]
    for polo in sorted(reales, key=lambda p: -p.re):
        f0 = _f(-polo.re)
        tf = _tf_seccion(respuesta, -polo.re, None)
        secciones.append(Seccion(f0=f0, q=None, polos=(polo,), tf=tf))
    pares.sort(key=lambda p: (p.re * p.re + p.im * p.im)
               / (Decimal(2) * abs(p.re)))
    for polo in pares:
        w0 = decimal_sqrt(polo.re * polo.re + polo.im * polo.im)
        q = w0 / (Decimal(2) * abs(polo.re))
        tf = _tf_seccion(respuesta, w0, q)
        secciones.append(Seccion(f0=_f(w0), q=q, polos=(polo, polo.conjugate()),
                                 tf=tf))
    return tuple(secciones)


# ---------------------------------------------------------------------------
# 2b. Transformaciones de frecuencia del prototipo (ola 16)
# ---------------------------------------------------------------------------

def _a_paso_alto(prototipo: tuple, wp: Decimal) -> tuple:
    """`s → ωp/s`: cada polo `p` del prototipo (`Ωp = 1`) pasa a `ωp/p`.

    `H_LP(s) = g·∏(−p)/∏(s−p)` se convierte en
    `H_HP(s) = g·s^n/∏(s − ωp/p)`: la ganancia en infinito es la de continua
    del prototipo y aparecen `n` ceros en el origen.
    """
    escala = DecimalComplex(wp, Decimal(0))
    return tuple(escala / polo for polo in prototipo)


def _a_paso_banda(prototipo: tuple, w0: Decimal, b: Decimal) -> tuple:
    """`s → (s² + ω0²)/(B·s)`: los biquads paso banda del prototipo.

    Cada factor `S − p` del prototipo se convierte en
    `(s² − p·B·s + ω0²)/(B·s)`. Un polo real `p` da un biquad de centro `ω0`
    y `Q = ω0/(−p·B)`; un par conjugado da dos biquads, uno por cada raíz
    `r` de `s² − p·B·s + ω0² = 0` (su conjugada sale del polo conjugado), con
    `ω = |r|` y `Q = |r|/(−2·Re r)`. Devuelve `(ω, Q, polos)` por biquad.
    """
    ctx = make_context()
    w02 = ctx.multiply(w0, w0)
    cuatro_w02 = DecimalComplex(ctx.multiply(Decimal(4), w02), Decimal(0))
    dos = DecimalComplex(Decimal(2), Decimal(0))
    biquads = []
    for polo in prototipo:
        if abs(polo.im) <= Decimal("1e-30"):
            pb = ctx.multiply(polo.re, b)
            q = ctx.divide(w0, -pb)
            disc = ctx.subtract(ctx.multiply(pb, pb), ctx.multiply(Decimal(4), w02))
            if disc < 0:
                im = ctx.divide(decimal_sqrt(-disc, ctx), Decimal(2))
                raiz = DecimalComplex(ctx.divide(pb, Decimal(2)), im)
                polos = (raiz, raiz.conjugate())
            else:
                raiz_d = decimal_sqrt(disc, ctx)
                polos = (
                    DecimalComplex(ctx.divide(ctx.add(pb, raiz_d), Decimal(2)),
                                   Decimal(0)),
                    DecimalComplex(ctx.divide(ctx.subtract(pb, raiz_d),
                                              Decimal(2)), Decimal(0)))
            biquads.append((w0, q, polos))
            continue
        if polo.im < 0:
            continue
        pb = polo * DecimalComplex(b, Decimal(0))
        raiz_disc = (pb * pb - cuatro_w02).sqrt()
        for raiz in ((pb + raiz_disc) / dos, (pb - raiz_disc) / dos):
            if raiz.im < 0:
                raiz = raiz.conjugate()
            w = raiz.modulus()
            q = ctx.divide(w, ctx.multiply(Decimal(-2), raiz.re))
            biquads.append((w, q, (raiz, raiz.conjugate())))
    return tuple(biquads)


def _secciones_paso_banda(biquads: tuple) -> tuple:
    """Secciones paso banda ordenadas por `Q` creciente."""
    secciones = [Seccion(f0=_f(w), q=q, polos=polos,
                         tf=_tf_seccion("paso_banda", w, q))
                 for w, q, polos in biquads]
    secciones.sort(key=lambda s: s.q)
    return tuple(secciones)


def _tf_de_biquads(biquads: tuple, ganancia: Decimal,
                   ceros_en_origen: int) -> TransferFunctionTF:
    """`H(s) = ganancia·s^m / ∏(s² + (ω/Q)·s + ω²)`."""
    den = make_polynomial((Decimal(1),))
    for w, q, _polos in biquads:
        den = den.multiply(make_polynomial((Decimal(1), w / q, w * w)))
    num = (ganancia,) + (Decimal(0),) * ceros_en_origen
    return make_tf(num, den.coeffs)


# ---------------------------------------------------------------------------
# 3. Topologías (paso bajo: ola 13; paso alto y paso banda: ola 16)
# ---------------------------------------------------------------------------

#: Topologías que invierten la señal (ganancia negativa en su referencia).
_INVERSORAS = ("mfb", "mfb-pa", "mfb-pbanda")

@dataclass(frozen=True)
class Etapa:
    """Una etapa realizada: topología, componentes y su función de red."""

    topologia: str
    f0: Decimal
    q: Decimal | None
    componentes: tuple
    tf: TransferFunctionTF
    filas: tuple

    @property
    def magnitudes(self) -> dict:
        return {nombre: valor for nombre, valor, _unidad in self.componentes}

    @property
    def invierte(self) -> bool:
        return self.topologia in _INVERSORAS


def _etapa_rc(f0: Decimal, c: Decimal) -> Etapa:
    """RC paso bajo de primer orden; se elige C y sale R.

    En el circuito (`circuito_etapa`) el RC lleva un seguidor: sin él, la
    etapa siguiente lo cargaría y la cascada dejaría de ser el producto de
    las funciones de red. La ola 13 lo daba por supuesto sin decirlo.
    """
    r = Decimal(1) / (_w(f0) * c)
    tf = make_tf((Decimal(1),), (r * c, Decimal(1)))
    componentes = (("R", r, "Ω"), ("C", c, "F"))
    filas = (
        ("RC · R", r, "Ω", "1/(2π·f0·C)"),
        ("RC · C", c, "F", "elegido"),
        ("RC · seguidor", "op-amp", "", "evita la carga de la etapa siguiente"),
    )
    return Etapa("rc", f0, None, componentes, tf, filas)


def _etapa_sallen_key(f0: Decimal, q: Decimal, c2: Decimal) -> Etapa:
    """Sallen-Key paso bajo de ganancia unidad con R1 = R2 = R.

    Para R iguales, `f0 = 1/(2πR√(C1C2))` y `Q = ½√(C1/C2)`. Se elige C2 y
    salen `C1 = 4Q²C2` y `R = 1/(2πf0·2Q·C2)`. Es la realización que usa el
    ejemplo del temario: con `Q = 0,707`, `C1 = 2C2`.
    """
    if q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
    c1 = Decimal(4) * q * q * c2
    r = Decimal(1) / (_w(f0) * Decimal(2) * q * c2)
    den = (r * r * c1 * c2,
           c2 * (Decimal(2) * r),
           Decimal(1))
    tf = make_tf((Decimal(1),), den)
    componentes = (("R1", r, "Ω"), ("R2", r, "Ω"),
                   ("C1", c1, "F"), ("C2", c2, "F"))
    filas = (
        ("Sallen-Key · R1 = R2", r, "Ω", "1/(2π·f0·2Q·C2)"),
        ("Sallen-Key · C1", c1, "F", "4Q²·C2"),
        ("Sallen-Key · C2", c2, "F", "elegido"),
    )
    return Etapa("sallen-key", f0, q, componentes, tf, filas)


def _etapa_mfb(f0: Decimal, q: Decimal, c2: Decimal) -> Etapa:
    """MFB paso bajo con R1 = R2 = R3 = R y ganancia unitaria.

    La forma del temario es
    `H = −(R2/R1)/[1+sC2(R2+R3+R2R3/R1)+s²R2R3C1C2]`.
    Con R iguales y `G = R2/R1 = 1`, `ω0 = 1/(R·C2·3Q)` y
    `C1 = (3Q)²C2`; se elige C2 y sale R. Para `Q > 10` la relación C1/C2
    crece como 9Q²: se declara, y por eso no se usa para todo.
    """
    if q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
    r = Decimal(1) / (_w(f0) * c2 * Decimal(3) * q)
    c1 = Decimal(9) * q * q * c2
    r1 = r
    r2 = r
    r3 = r
    den = (r2 * r3 * c1 * c2,
           c2 * (r2 + r3 + r2 * r3 / r1),
           Decimal(1))
    tf = make_tf((-r2 / r1,), den)
    componentes = (("R1", r1, "Ω"), ("R2", r2, "Ω"),
                   ("R3", r3, "Ω"), ("C1", c1, "F"),
                   ("C2", c2, "F"))
    filas = (
        ("MFB · R1 = R2 = R3", r, "Ω", "1/(2π·f0·C2·3Q)"),
        ("MFB · C1", c1, "F", "(3Q)²·C2"),
        ("MFB · C2", c2, "F", "elegido"),
        ("MFB · ganancia", Decimal(-1), "", "−R2/R1"),
    )
    return Etapa("mfb", f0, q, componentes, tf, filas)


def _etapa_cr(f0: Decimal, c: Decimal) -> Etapa:
    """CR paso alto de primer orden con seguidor; se elige C y sale R."""
    r = Decimal(1) / (_w(f0) * c)
    tf = make_tf((r * c, Decimal(0)), (r * c, Decimal(1)))
    componentes = (("R", r, "Ω"), ("C", c, "F"))
    filas = (
        ("CR · R", r, "Ω", "1/(2π·f0·C)"),
        ("CR · C", c, "F", "elegido"),
        ("CR · seguidor", "op-amp", "", "evita la carga de la etapa siguiente"),
    )
    return Etapa("cr", f0, None, componentes, tf, filas)


def _etapa_sallen_key_pa(f0: Decimal, q: Decimal, c: Decimal) -> Etapa:
    """Sallen-Key paso alto de ganancia unidad con C1 = C2 = C.

    Entrada → C1 → nudo A → C2 → nudo B (entrada + del seguidor); R1 de A a
    la salida y R2 de B a tierra. Su función de red es
    `H = s²/(s² + s·(C1+C2)/(R2·C1·C2) + 1/(R1·R2·C1·C2))`; con C iguales,
    `ω0 = 1/(C·√(R1·R2))` y `Q = ½·√(R2/R1)`, así que
    `R1 = 1/(2Q·ω0·C)` y `R2 = 2Q/(ω0·C)`. La relación `R2/R1 = 4Q²` es el
    precio de esta topología; por eso solo se usa hasta `Q = 10`.
    """
    if q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
    w0 = _w(f0)
    r1 = Decimal(1) / (Decimal(2) * q * w0 * c)
    r2 = Decimal(2) * q / (w0 * c)
    a2 = r1 * r2 * c * c
    tf = make_tf((a2, Decimal(0), Decimal(0)),
                 (a2, Decimal(2) * r1 * c, Decimal(1)))
    componentes = (("R1", r1, "Ω"), ("R2", r2, "Ω"),
                   ("C1", c, "F"), ("C2", c, "F"))
    filas = (
        ("Sallen-Key PA · R1", r1, "Ω", "1/(2Q·2π·f0·C)"),
        ("Sallen-Key PA · R2", r2, "Ω", "2Q/(2π·f0·C)"),
        ("Sallen-Key PA · C1 = C2", c, "F", "elegido"),
    )
    return Etapa("sallen-key-pa", f0, q, componentes, tf, filas)


def _etapa_mfb_pa(f0: Decimal, q: Decimal, c: Decimal) -> Etapa:
    """MFB paso alto con C1 = C2 = C3 = C y ganancia −1.

    Entrada → C1 → nudo A; R1 de A a tierra; C3 de A a la salida; C2 de A a
    la entrada inversora N; R2 de N a la salida; la entrada + a tierra. Su
    función de red es
    `H = −(C1/C3)·s²/(s² + s·(C1+C2+C3)/(R2·C2·C3) + 1/(R1·R2·C2·C3))`;
    con C iguales, `ω0 = 1/(C·√(R1·R2))` y `Q = ⅓·√(R2/R1)`, así que
    `R1 = 1/(3Q·ω0·C)` y `R2 = 3Q/(ω0·C)` (relación `9Q²`, declarada).
    """
    if q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
    w0 = _w(f0)
    r1 = Decimal(1) / (Decimal(3) * q * w0 * c)
    r2 = Decimal(3) * q / (w0 * c)
    a2 = r1 * r2 * c * c
    tf = make_tf((-a2, Decimal(0), Decimal(0)),
                 (a2, Decimal(3) * r1 * c, Decimal(1)))
    componentes = (("R1", r1, "Ω"), ("R2", r2, "Ω"),
                   ("C1", c, "F"), ("C2", c, "F"), ("C3", c, "F"))
    filas = (
        ("MFB PA · R1", r1, "Ω", "1/(3Q·2π·f0·C)"),
        ("MFB PA · R2", r2, "Ω", "3Q/(2π·f0·C)"),
        ("MFB PA · C1 = C2 = C3", c, "F", "elegido"),
        ("MFB PA · ganancia", Decimal(-1), "", "−C1/C3"),
    )
    return Etapa("mfb-pa", f0, q, componentes, tf, filas)


def _etapa_mfb_pbanda(f0: Decimal, q: Decimal, c: Decimal) -> Etapa:
    """MFB paso banda (Delyiannis-Friend) con C1 = C2 = C.

    Entrada → R1 → nudo A; R2 de A a tierra; C1 de A a la entrada inversora
    N; C2 de A a la salida; R3 de N a la salida; la entrada + a tierra. Su
    función de red es
    `H = −(s/(R1·C2))/(s² + s·(C1+C2)/(R3·C1·C2) + (1/R1+1/R2)/(R3·C1·C2))`.
    Con C iguales y ganancia `H0` en el centro: `R3 = 2Q/(ω0·C)`,
    `R1 = Q/(H0·ω0·C)` y `R2 = Q/((2Q² − H0)·ω0·C)`, que exige
    `H0 < 2Q²`. Se toma `H0 = min(1, Q²)`; lo que falte lo pone la ganancia
    de ajuste.
    """
    if q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
    w0 = _w(f0)
    h0 = min(Decimal(1), q * q)
    r3 = Decimal(2) * q / (w0 * c)
    r1 = q / (h0 * w0 * c)
    r2 = q / ((Decimal(2) * q * q - h0) * w0 * c)
    # Denominador mónico: s² + s·2/(R3·C) + (G1+G2)/(R3·C²).
    tf = make_tf((-Decimal(1) / (r1 * c), Decimal(0)),
                 (Decimal(1), Decimal(2) / (r3 * c),
                  (Decimal(1) / r1 + Decimal(1) / r2) / (r3 * c * c)))
    componentes = (("R1", r1, "Ω"), ("R2", r2, "Ω"), ("R3", r3, "Ω"),
                   ("C1", c, "F"), ("C2", c, "F"))
    filas = (
        ("MFB PB · R1", r1, "Ω", "Q/(H0·2π·f0·C)"),
        ("MFB PB · R2", r2, "Ω", "Q/((2Q²−H0)·2π·f0·C)"),
        ("MFB PB · R3", r3, "Ω", "2Q/(2π·f0·C)"),
        ("MFB PB · C1 = C2", c, "F", "elegido"),
        ("MFB PB · ganancia en el centro", -h0, "", "−R3/(2·R1) = −min(1, Q²)"),
    )
    return Etapa("mfb-pbanda", f0, q, componentes, tf, filas)


def _disena_etapa(f0: Decimal, q: Decimal | None,
                  *, c: Decimal, q_max: Decimal,
                  respuesta: str = "paso_bajo") -> Etapa:
    if q is not None and q > q_max:
        raise EntradaInvalida(
            f"Q = {q} supera el máximo ({q_max}); una sección "
            "tan selectiva pide el biquad de estado, que se declara pendiente")
    if respuesta == "paso_banda":
        return _etapa_mfb_pbanda(f0, q, c)
    if respuesta == "paso_alto":
        if q is None:
            return _etapa_cr(f0, c)
        if q > Decimal(10):
            return _etapa_mfb_pa(f0, q, c)
        return _etapa_sallen_key_pa(f0, q, c)
    if q is None:
        return _etapa_rc(f0, c)
    if q > Decimal(10):
        return _etapa_mfb(f0, q, c)
    return _etapa_sallen_key(f0, q, c)


# ---------------------------------------------------------------------------
# 3b. El circuito realizado y su contraste por MNA (ola 16)
# ---------------------------------------------------------------------------

def _componentes_etapa(etapa: Etapa, entrada: str, salida: str,
                       prefijo: str, cuenta: dict) -> list:
    """Los componentes (`Component`) de una etapa entre dos redes.

    Solo describe conexiones y valores; no usa ninguna de las fórmulas de la
    topología. `cuenta` numera las referencias para que una cascada no las
    repita.
    """
    from academic_core.domain.engineering.circuit import Component
    from academic_core.domain.engineering.units import Quantity, parse_unit

    unidades = {"R": parse_unit("ohm"), "C": parse_unit("F")}

    def ref(letra: str) -> str:
        cuenta[letra] = cuenta.get(letra, 0) + 1
        return f"{letra}{cuenta[letra]}"

    def pasivo(nombre: str, a: str, b: str):
        letra = nombre[0]
        valor = etapa.magnitudes[nombre]
        return Component(ref(letra), letra, Quantity(valor, unidades[letra]),
                         {"1": a, "2": b})

    def opamp(mas: str, menos: str, out: str):
        return Component(ref("O"), "O", None, {"+": mas, "-": menos, "o": out})

    na, nb, nn = f"{prefijo}a", f"{prefijo}b", f"{prefijo}n"
    t = etapa.topologia
    if t == "rc":
        return [pasivo("R", entrada, na), pasivo("C", na, "0"),
                opamp(na, salida, salida)]
    if t == "cr":
        return [pasivo("C", entrada, na), pasivo("R", na, "0"),
                opamp(na, salida, salida)]
    if t == "sallen-key":
        return [pasivo("R1", entrada, na), pasivo("R2", na, nb),
                pasivo("C1", na, salida), pasivo("C2", nb, "0"),
                opamp(nb, salida, salida)]
    if t == "mfb":
        return [pasivo("R1", entrada, na), pasivo("C1", na, "0"),
                pasivo("R2", na, salida), pasivo("R3", na, nn),
                pasivo("C2", nn, salida), opamp("0", nn, salida)]
    if t == "sallen-key-pa":
        return [pasivo("C1", entrada, na), pasivo("C2", na, nb),
                pasivo("R1", na, salida), pasivo("R2", nb, "0"),
                opamp(nb, salida, salida)]
    if t == "mfb-pa":
        return [pasivo("C1", entrada, na), pasivo("R1", na, "0"),
                pasivo("C3", na, salida), pasivo("C2", na, nn),
                pasivo("R2", nn, salida), opamp("0", nn, salida)]
    if t == "mfb-pbanda":
        return [pasivo("R1", entrada, na), pasivo("R2", na, "0"),
                pasivo("C1", na, nn), pasivo("C2", na, salida),
                pasivo("R3", nn, salida), opamp("0", nn, salida)]
    raise EntradaInvalida(f"topología sin circuito: {t!r}")


def _circuito(etapas: tuple, nombre: str):
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import Quantity, parse_unit

    circuito = Circuit(nombre)
    circuito.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")),
                           {"+": "in", "-": "0"}))
    cuenta: dict = {}
    entrada = "in"
    for i, etapa in enumerate(etapas, start=1):
        salida = "out" if i == len(etapas) else f"s{i}"
        for componente in _componentes_etapa(etapa, entrada, salida,
                                             f"e{i}", cuenta):
            circuito.add(componente)
        entrada = salida
    return circuito


def circuito_etapa(etapa: Etapa):
    """El netlist de una etapa sola, excitada con `V1` entre `in` y tierra."""
    return _circuito((etapa,), f"filtro-{etapa.topologia}")


def circuito_filtro(filtro: "Filtro"):
    """El netlist de la cascada entera (sin la ganancia de ajuste)."""
    return _circuito(filtro.etapas, f"filtro-{filtro.respuesta}")


@dataclass(frozen=True)
class PuntoMna:
    """Un punto del contraste: la función de diseño frente al MNA."""

    frecuencia: Decimal
    diseno: DecimalComplex | None
    mna: DecimalComplex | None
    error_relativo: Decimal | None
    motivo: str = ""

    @property
    def coincide(self) -> bool:
        return (self.error_relativo is not None
                and self.error_relativo <= _TOL_MNA)


def _h_mna(circuito, frecuencias: tuple) -> list:
    """`V(out)/V(in)` por el MNA de alterna; `None` con su motivo si falla."""
    from academic_core.domain.engineering.ac.response import (
        ResponseDefinition, frequency_response, voltage_between,
    )
    from academic_core.domain.engineering.units import Quantity, parse_unit

    hz = parse_unit("Hz")
    definicion = ResponseDefinition(
        "transfer", (voltage_between("in", "0"), voltage_between("out", "0"),
                     "V1"))
    barrido = frequency_response(
        circuito, definicion, [Quantity(f, hz) for f in frecuencias])
    salida = []
    for punto in barrido.points:
        valor = punto.value
        if valor is None or not valor.defined:
            salida.append((None, punto.diagnostic or "sin valor"))
            continue
        fasor = valor.value
        if not isinstance(fasor, DecimalComplex):
            fasor = DecimalComplex(Decimal(fasor.re.numerator)
                                   / Decimal(fasor.re.denominator),
                                   Decimal(fasor.im.numerator)
                                   / Decimal(fasor.im.denominator))
        salida.append((fasor, ""))
    return salida


def contrasta_mna(circuito, tf: TransferFunctionTF, frecuencias: tuple,
                  factor: Decimal = Decimal(1)) -> tuple:
    """Compara `factor·H_MNA(jω)` con `H(jω)` en cada frecuencia (Hz).

    Falla cerrado: si el MNA no da valor o lanza, el punto no coincide y
    lleva el motivo; nunca se da por bueno.
    """
    try:
        valores = _h_mna(circuito, frecuencias)
    except Exception as exc:  # noqa: BLE001 - el motor lo explica
        return tuple(PuntoMna(f, None, None, None, f"MNA: {exc}")
                     for f in frecuencias)
    puntos = []
    escala = DecimalComplex(factor, Decimal(0))
    for f, (mna, motivo) in zip(frecuencias, valores):
        diseno = tf.evaluate(DecimalComplex(Decimal(0), _w(f)))
        if mna is None:
            puntos.append(PuntoMna(f, diseno, None, None, f"MNA: {motivo}"))
            continue
        mna = mna * escala
        referencia = diseno.modulus()
        if referencia == 0:
            puntos.append(PuntoMna(f, diseno, mna, None,
                                   "|H| = 0: no hay error relativo"))
            continue
        error = (mna - diseno).modulus() / referencia
        puntos.append(PuntoMna(f, diseno, mna, error))
    return tuple(puntos)


# ---------------------------------------------------------------------------
# 4. Respuesta: Bode, retardo de grupo y escalón
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PuntoBode:
    frecuencia: Decimal
    magnitud_db: Decimal
    fase_deg: Decimal
    retardo_s: Decimal


def _respuesta_bode(tf: TransferFunctionTF, fp: Decimal, fs: Decimal,
                    puntos: int = 25) -> tuple:
    """Bode con fase desenrollada y retardo de grupo por diferencia central.

    `fp` y `fs` son el borde más bajo y el más alto de las especificaciones
    (en paso bajo, fp y fs; en paso alto, fs y fp; en paso banda, fs1 y fs2).
    """
    bajo = fp / Decimal(100)
    alto = fs * Decimal(10)
    if alto <= bajo:
        alto = fp * Decimal(100)
    frecuencias = _geomspace(bajo, alto, puntos)
    ctx = make_context()
    pi = decimal_pi()
    fases = []
    for f in frecuencias:
        valor = tf.evaluate(DecimalComplex(Decimal(0), _w(f)))
        magnitud = valor.modulus()
        fase = decimal_atan2(valor.im, valor.re)
        fases.append((_db(magnitud), fase))
    # Desenrollado: la fase de un paso bajo baja de 0 a −n·90°. El retardo
    # de grupo se calcula con la fase **desenrollada**; usar el `atan2` crudo
    # mete saltos de 2π y convierte un retardo positivo en uno negativo.
    desenrolladas = []
    desenrolladas_rad = []
    anterior = None
    for _dbv, fase in fases:
        grados = fase * Decimal(180) / pi
        if anterior is not None:
            while grados - anterior > Decimal(180):
                grados -= Decimal(360)
            while grados - anterior < Decimal(-180):
                grados += Decimal(360)
            # Un filtro de fase mínima de solo polos (con ceros en el
            # origen en paso alto y en paso banda) no puede subir de fase:
            # la fase del denominador de Hurwitz crece con ω. La rejilla
            # logarítmica puede dar saltos de más de 180° en un Q alto; en
            # ese caso el desenrollado por vecino más próximo se queda corto
            # y hay que seguir bajando hasta recuperar la monotonía.
            while grados > anterior:
                grados -= Decimal(360)
        desenrolladas.append(grados)
        desenrolladas_rad.append(grados * pi / Decimal(180))
        anterior = grados
    puntos_bode = []
    for i, f in enumerate(frecuencias):
        if i == 0:
            phi1, phi2 = desenrolladas_rad[0], desenrolladas_rad[1]
            f1, f2 = frecuencias[0], frecuencias[1]
        elif i == len(frecuencias) - 1:
            phi1, phi2 = desenrolladas_rad[i - 1], desenrolladas_rad[i]
            f1, f2 = frecuencias[i - 1], frecuencias[i]
        else:
            phi1, phi2 = desenrolladas_rad[i - 1], desenrolladas_rad[i + 1]
            f1, f2 = frecuencias[i - 1], frecuencias[i + 1]
        retardo = ctx.divide(
            -ctx.subtract(phi2, phi1),
            ctx.multiply(Decimal(2) * pi, ctx.subtract(f2, f1)))
        puntos_bode.append(PuntoBode(f, fases[i][0], desenrolladas[i], retardo))
    return tuple(puntos_bode)


@dataclass(frozen=True)
class MetricasEscalon:
    final: Decimal
    sobreimpulso_pct: Decimal | None
    tiempo_subida: Decimal | None
    tiempo_asentamiento: Decimal | None
    tiempo_pico: Decimal | None
    motivo: str = ""


def _metricas_escalon(tf: TransferFunctionTF, f_min: Decimal) -> MetricasEscalon:
    """Escalón del filtro con el motor `control.response.step_response`."""
    if f_min <= 0:
        f_min = Decimal(1)
    t_final = Decimal(50) / (_w(f_min))
    muestras = 161
    tiempos = tuple(t_final * Decimal(i) / Decimal(muestras - 1)
                    for i in range(muestras))
    final = tf.evaluate(DecimalComplex(Decimal(0), Decimal(0))).re
    try:
        resultado = step_response(tf, tiempos)
    except Exception as exc:  # noqa: BLE001 - el motor de control lo explica
        # El motor de control resuelve el escalón por fracciones parciales y
        # puede rechazar un orden alto por error numérico. El filtro sigue
        # siendo válido; el escalón se declara no disponible en vez de romper
        # el diseño entero o inventar una curva.
        return MetricasEscalon(final, None, None, None, None,
                               motivo=str(exc))
    valores = [Decimal(v) for v in resultado.values]
    if final == 0:
        return MetricasEscalon(final, Decimal(0), None, None, None)
    maximo = max(valores)
    sobre = (maximo / final - Decimal(1)) * Decimal(100)
    if sobre < 0:
        sobre = Decimal(0)

    def cruce(nivel: Decimal) -> Decimal | None:
        for i in range(1, len(valores)):
            if valores[i - 1] < nivel <= valores[i]:
                ancho = valores[i] - valores[i - 1]
                if ancho == 0:
                    return tiempos[i]
                fraccion = (nivel - valores[i - 1]) / ancho
                return tiempos[i - 1] + fraccion * (tiempos[i] - tiempos[i - 1])
        return None

    t10 = cruce(final * Decimal("0.1"))
    t90 = cruce(final * Decimal("0.9"))
    subida = None if t10 is None or t90 is None else t90 - t10
    pico = tiempos[valores.index(maximo)] if maximo != final else None
    banda = abs(final) * Decimal("0.02")
    ultimo_fuera = None
    for i, valor in enumerate(valores):
        if abs(valor - final) > banda:
            ultimo_fuera = i
    asentamiento = (None if ultimo_fuera is None
                    else tiempos[min(ultimo_fuera + 1, len(tiempos) - 1)])
    return MetricasEscalon(final, sobre, subida, asentamiento, pico)


# ---------------------------------------------------------------------------
# 5. El diseño completo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Filtro:
    """Un filtro sintetizado y realizado (paso bajo, paso alto o paso banda).

    En paso banda, `fp`/`fp2` son los bordes de la banda de paso y `fs`/`fs2`
    los de rechazo (`fs < fp < fp2 < fs2`); en paso bajo y paso alto,
    `fp2` y `fs2` son `None`. `orden` es el de `H(s)` (en paso banda, el doble
    del prototipo) y `orden_prototipo` el del paso bajo de partida.
    """

    tipo: str
    orden: int
    fp: Decimal
    fs: Decimal
    ap_db: Decimal
    as_db: Decimal
    ap_real: Decimal
    as_real: Decimal
    ganancia: Decimal
    polos: tuple
    secciones: tuple
    etapas: tuple
    tf: TransferFunctionTF
    tf_realizado: TransferFunctionTF
    bode: tuple
    metricas: MetricasEscalon
    filas: tuple
    verificacion: tuple
    pasos: tuple
    convencion: str
    motivo: str = ""
    respuesta: str = "paso_bajo"
    orden_prototipo: int = 0
    fp2: Decimal | None = None
    fs2: Decimal | None = None
    f0: Decimal | None = None
    ancho_banda: Decimal | None = None
    ajuste: Decimal = Decimal(1)
    inversiones: int = 0
    mna_etapas: tuple = ()
    mna_cascada: tuple = ()

    @property
    def magnitudes(self) -> dict:
        return {fila[0]: fila[1] for fila in self.filas}


def _fila(nombre: str, valor, unidad: str, de_donde: str) -> tuple:
    return (nombre, valor, unidad, de_donde)


def _traza(traza: Traza | None, pasos: tuple) -> None:
    if traza is None:
        return
    for fase, metodo, regla, despues, motivo in pasos:
        traza.anade(fase, metodo, regla, despues=despues, motivo=motivo)


_ALIAS_TIPO = {
    "butterworth": "butterworth",
    "chebyshev": "chebyshev1",
    "cheby1": "chebyshev1",
    "chebyshev1": "chebyshev1",
    "chebyshevi": "chebyshev1",
    "bessel": "bessel",
    "besselthomson": "bessel",
}

_ALIAS_RESPUESTA = {
    "pasobajo": "paso_bajo",
    "pb": "paso_bajo",
    "lowpass": "paso_bajo",
    "pasoalto": "paso_alto",
    "pa": "paso_alto",
    "highpass": "paso_alto",
    "pasobanda": "paso_banda",
    "bandpass": "paso_banda",
}

_NOMBRE_RESPUESTA = {
    "paso_bajo": "paso bajo",
    "paso_alto": "paso alto",
    "paso_banda": "paso banda",
}


def _normaliza(texto: str) -> str:
    return ((texto or "").strip().lower().replace("-", "").replace("_", "")
            .replace(" ", ""))


def _atenuacion(tf: TransferFunctionTF, f: Decimal) -> Decimal:
    """Atenuación en dB respecto de 1 (el máximo normalizado de la banda)."""
    return -_db(tf.evaluate(DecimalComplex(Decimal(0), _w(f))).modulus())


def _disena_filtro(tipo: str, fp, ap_db, fs, as_db, n=None,
                   gbw=None, c=Decimal("10e-9"),
                   traza: Traza | None = None, respuesta: str = "paso_bajo",
                   fp2=None, fs2=None) -> Filtro:
    """Sintetiza y realiza un filtro de Butterworth/Chebyshev I/Bessel.

    `respuesta` es `paso_bajo` (`fp < fs`), `paso_alto` (`fs < fp`) o
    `paso_banda` (`fs < fp < fp2 < fs2`: `fp`/`fp2` bordes de paso, `fs`/`fs2`
    bordes de rechazo). Frecuencias en Hz; `ap_db` y `as_db` en dB
    (positivos). `n` es el orden del **prototipo**: opcional en Butterworth y
    Chebyshev I (vacío = orden mínimo); Bessel lo exige. `gbw` es opcional,
    en Hz: si se da, se comprueba `GBW ≥ 20·f0·Q`. `c` es la capacidad de
    referencia de las etapas (F); por defecto 10 nF.
    """
    t = _normaliza(tipo)
    if t not in _ALIAS_TIPO:
        raise EntradaInvalida(
            f"tipo de filtro desconocido {tipo!r}; los admitidos son "
            f"{', '.join(TIPOS)}")
    t = _ALIAS_TIPO[t]
    r = _normaliza(respuesta)
    if r not in _ALIAS_RESPUESTA:
        raise EntradaInvalida(
            f"respuesta desconocida {respuesta!r}; las admitidas son "
            f"{', '.join(RESPUESTAS)} (el rechazo de banda y el paso todo "
            "están pendientes)")
    r = _ALIAS_RESPUESTA[r]
    fp_d = _positivo(fp, "fp")
    fs_d = _positivo(fs, "fs")
    ap_d = _positivo(ap_db, "Ap")
    as_d = _positivo(as_db, "As")
    fp2_d = fs2_d = None
    if r == "paso_bajo":
        if fs_d <= fp_d:
            raise EntradaInvalida(
                f"fs tiene que ser mayor que fp ({fs_d} ≤ {fp_d})")
    elif r == "paso_alto":
        if fs_d >= fp_d:
            raise EntradaInvalida(
                f"en paso alto fs tiene que ser menor que fp ({fs_d} ≥ {fp_d})")
    else:
        if fp2 is None or fs2 is None:
            raise EntradaInvalida(
                "el paso banda necesita los dos bordes de paso (fp, fp2) y "
                "los dos de rechazo (fs, fs2)")
        fp2_d = _positivo(fp2, "fp2")
        fs2_d = _positivo(fs2, "fs2")
        if not fs_d < fp_d < fp2_d < fs2_d:
            raise EntradaInvalida(
                "en paso banda tiene que ser fs < fp < fp2 < fs2 "
                f"({fs_d}, {fp_d}, {fp2_d}, {fs2_d})")
    if as_d <= ap_d:
        raise EntradaInvalida(f"As tiene que ser mayor que Ap ({as_d} ≤ {ap_d})")
    c_d = _positivo(c, "C")
    if c_d < Decimal("1e-15") or c_d > Decimal("1e-3"):
        raise EntradaInvalida(f"C = {c_d} F queda fuera de [1 fF, 1 mF]")
    if n is None:
        n_d = None
    else:
        n_dec = _decimal(n, "n")
        if n_dec != n_dec.to_integral_value():
            raise EntradaInvalida(f"n tiene que ser entero, y es {n_dec}")
        n_d = int(n_dec)
    gbw_d = None if gbw is None else _positivo(gbw, "GBW")

    ctx = make_context()
    # Selectividad del prototipo paso bajo (Ωp = 1).
    f0_d = ancho_d = None
    if r == "paso_bajo":
        omega_s = fs_d / fp_d
    elif r == "paso_alto":
        omega_s = fp_d / fs_d
    else:
        f0_d = decimal_sqrt(ctx.multiply(fp_d, fp2_d), ctx)
        ancho_d = ctx.subtract(fp2_d, fp_d)
        f02 = ctx.multiply(fp_d, fp2_d)
        omega_s = min(
            ctx.divide(abs(ctx.subtract(ctx.multiply(f, f), f02)),
                       ctx.multiply(ancho_d, f))
            for f in (fs_d, fs2_d))
        if omega_s <= 1:
            raise EntradaInvalida(
                f"la selectividad del prototipo es Ωs = {omega_s} ≤ 1: los "
                "bordes de rechazo no quedan fuera de la banda de paso")

    n_exacto = None
    if t == "butterworth":
        if n_d is None:
            numerador = ctx.subtract(
                ctx.power(Decimal(10), ctx.divide(as_d, Decimal(10))),
                Decimal(1))
            denominador = ctx.subtract(
                ctx.power(Decimal(10), ctx.divide(ap_d, Decimal(10))),
                Decimal(1))
            n_exacto = ctx.divide(
                decimal_log10(ctx.divide(numerador, denominador), ctx),
                ctx.multiply(Decimal(2), decimal_log10(omega_s, ctx)))
            n_d = int(n_exacto.to_integral_value(rounding=ROUND_CEILING))
    elif t == "chebyshev1":
        if n_d is None:
            eps2 = ctx.subtract(
                ctx.power(Decimal(10), ctx.divide(ap_d, Decimal(10))),
                Decimal(1))
            num = decimal_sqrt(ctx.divide(
                ctx.subtract(
                    ctx.power(Decimal(10), ctx.divide(as_d, Decimal(10))),
                    Decimal(1)), eps2), ctx)
            n_exacto = ctx.divide(decimal_acosh(num, ctx),
                                  decimal_acosh(omega_s, ctx))
            n_d = int(n_exacto.to_integral_value(rounding=ROUND_CEILING))
    elif n_d is None:
        raise EntradaInvalida(
            "Bessel no tiene fórmula cerrada de orden por Ap/As; da n "
            "explícito (por ejemplo, 4)")

    if n_d is None or n_d < 1:
        raise EntradaInvalida(f"el orden tiene que ser ≥ 1, y es {n_d}")
    if n_d > 12:
        raise EntradaInvalida(
            f"n = {n_d} supera el máximo (12): más secciones "
            "exigen una puerta propia")

    # Polos: el paso bajo se escala directamente a ωp; el paso alto y el
    # paso banda parten del prototipo normalizado (ωp = 1) y lo transforman.
    wp_escala = _w(fp_d) if r == "paso_bajo" else Decimal(1)
    if t == "butterworth":
        prototipo = _polos_butterworth(n_d, wp_escala, ap_d)
        ganancia = Decimal(1)
        eps2 = Decimal(0)
    elif t == "chebyshev1":
        prototipo = _polos_chebyshev1(n_d, wp_escala, ap_d)
        eps2 = ctx.subtract(
            ctx.power(Decimal(10), ctx.divide(ap_d, Decimal(10))), Decimal(1))
        # Chebyshev de orden par: el máximo de la banda de paso está entre
        # los lóbulos, no en la referencia. Se normaliza el máximo a 1 y se
        # declara el atenuador de entrada.
        ganancia = (Decimal(1) if n_d % 2
                    else ctx.divide(Decimal(1), decimal_sqrt(ctx.add(
                        Decimal(1), eps2), ctx)))
    else:
        prototipo = _polos_bessel(n_d, wp_escala)
        ganancia = Decimal(1)
        eps2 = Decimal(0)

    # `ganancia` es la de la referencia: continua (paso bajo), infinito (paso
    # alto) o el centro ω0 (paso banda); en las tres vale H_LP(0).
    if r == "paso_bajo":
        polos = prototipo
        tf = _tf_de_polos(polos, ganancia * _producto_menos_polos(polos))
        secciones = _secciones_de_polos(polos, r)
        orden_total = n_d
    elif r == "paso_alto":
        polos = _a_paso_alto(prototipo, _w(fp_d))
        tf = _tf_de_polos(polos, ganancia, ceros_en_origen=n_d)
        secciones = _secciones_de_polos(polos, r)
        orden_total = n_d
    else:
        biquads = _a_paso_banda(prototipo, _w(f0_d), _w(ancho_d))
        polos = tuple(p for _w0, _q, par in biquads for p in par)
        k = (ganancia * _producto_menos_polos(prototipo)
             * ctx.power(_w(ancho_d), n_d))
        tf = _tf_de_biquads(biquads, k, ceros_en_origen=n_d)
        secciones = _secciones_paso_banda(biquads)
        orden_total = 2 * n_d

    q_maxima = max((s.q for s in secciones if s.q is not None), default=None)
    etapas = tuple(
        _disena_etapa(s.f0, s.q, c=c_d, q_max=_Q_MAX, respuesta=r)
        for s in secciones)
    producto = etapas[0].tf
    for etapa in etapas[1:]:
        producto = series(producto, etapa.tf)
    inversiones = sum(1 for etapa in etapas if etapa.invierte)
    # Ganancia de ajuste: lo que las etapas no dan en la referencia. En paso
    # bajo y paso alto cada etapa da ±1 en su referencia, así que es la
    # ganancia del prototipo; en paso banda cada MFB da −min(1, Q²) en su
    # propio centro y el ajuste sale de comparar los coeficientes
    # principales de numerador y denominador (es el mismo `s^n/s^(2n)`).
    if r == "paso_banda":
        principal_ideal = tf.num.coeffs[0] / tf.den.coeffs[0]
        principal_real = producto.num.coeffs[0] / producto.den.coeffs[0]
        ajuste = abs(principal_ideal / principal_real)
    else:
        ajuste = ganancia
    tf_realizado = producto
    if ajuste != 1:
        tf_realizado = make_tf(
            tuple(ajuste * coef for coef in producto.num.coeffs),
            producto.den.coeffs)

    if r == "paso_bajo":
        borde_bajo, borde_alto = fp_d, fs_d
        bordes_paso = (fp_d,)
        bordes_rechazo = (fs_d,)
        frecuencias_contraste = (fp_d, fs_d, fp_d * Decimal(3))
    elif r == "paso_alto":
        borde_bajo, borde_alto = fs_d, fp_d
        bordes_paso = (fp_d,)
        bordes_rechazo = (fs_d,)
        frecuencias_contraste = (fp_d, fs_d, fs_d / Decimal(3))
    else:
        borde_bajo, borde_alto = fs_d, fs2_d
        bordes_paso = (fp_d, fp2_d)
        bordes_rechazo = (fs_d, fs2_d)
        frecuencias_contraste = (fs_d, fp_d, f0_d, fp2_d, fs2_d)
    bode = _respuesta_bode(tf, borde_bajo, borde_alto)
    if r == "paso_bajo":
        f_minima = min(s.f0 for s in secciones) if secciones else fp_d
        metricas = _metricas_escalon(tf, f_minima)
    else:
        metricas = MetricasEscalon(
            Decimal(0), None, None, None, None,
            motivo=("no aplica: el sobreimpulso, la subida y el asentamiento "
                    f"son métricas de un paso bajo; en {_NOMBRE_RESPUESTA[r]} "
                    "el escalón tiende a 0"))
    # La atenuación se mide respecto de 1, el máximo normalizado de la banda
    # de paso (como en la ola 13).
    ap_real = max(_atenuacion(tf, f) for f in bordes_paso)
    as_real = min(_atenuacion(tf, f) for f in bordes_rechazo)

    necesidad = None
    error_gbw = None
    if gbw_d is not None:
        necesidad = Decimal(0)
        error_gbw = Decimal(0)
        for etapa in etapas:
            if etapa.q is None:
                necesidad = max(necesidad, Decimal(20) * etapa.f0)
                error_gbw = max(error_gbw, etapa.f0 / gbw_d)
            else:
                necesidad = max(necesidad,
                                Decimal(20) * etapa.f0 * etapa.q)
                error_gbw = max(error_gbw, etapa.f0 * etapa.q / gbw_d)

    # Contraste por MNA: cada etapa con su netlist y la cascada entera.
    mna_etapas = tuple(
        contrasta_mna(circuito_etapa(etapa), etapa.tf, frecuencias_contraste)
        for etapa in etapas)
    signo = Decimal(-1) if inversiones % 2 else Decimal(1)
    mna_cascada = contrasta_mna(
        _circuito(etapas, f"filtro-{r}"), tf, frecuencias_contraste,
        factor=signo * ajuste)

    # Filas de la tabla y comprobaciones.
    referencia = {
        "paso_bajo": ("Ganancia en continua", "H(0)"),
        "paso_alto": ("Ganancia a alta frecuencia", "H(∞)"),
        "paso_banda": ("Ganancia en el centro", "H(jω0)"),
    }[r]
    filas = [
        _fila("Solver", "CI-AN-FILT", "",
              "§10.11 (ola 13)" if r == "paso_bajo" else "§10.11 (ola 16)"),
        _fila("Tipo", t, "", "Butterworth / Chebyshev I / Bessel"),
        _fila("Respuesta", _NOMBRE_RESPUESTA[r], "",
              "paso bajo / paso alto / paso banda"),
        _fila("Orden", orden_total, "",
              ("mínimo por Ap y As" if n_exacto is not None
               else "dado por el usuario") if r != "paso_banda"
              else "2·n del prototipo"),
    ]
    if r == "paso_banda":
        filas.append(_fila("Orden del prototipo", n_d, "",
                           "mínimo por Ap y As" if n_exacto is not None
                           else "dado por el usuario"))
        filas.extend([
            _fila("fs1", fs_d, "Hz", "especificación"),
            _fila("fp1", fp_d, "Hz", "especificación"),
            _fila("fp2", fp2_d, "Hz", "especificación"),
            _fila("fs2", fs2_d, "Hz", "especificación"),
            _fila("f0", f0_d, "Hz", "√(fp1·fp2), centro geométrico"),
            _fila("Ancho de banda B", ancho_d, "Hz", "fp2 − fp1"),
            _fila("Q del filtro", f0_d / ancho_d, "", "f0/B"),
        ])
    else:
        filas.extend([
            _fila("fp", fp_d, "Hz", "especificación"),
            _fila("fs", fs_d, "Hz", "especificación"),
        ])
    filas.extend([
        _fila("Ap pedido", ap_d, "dB", "especificación"),
        _fila("As pedido", as_d, "dB", "especificación"),
    ])
    if r != "paso_bajo":
        filas.append(_fila(
            "Ωs del prototipo", omega_s, "",
            "fp/fs" if r == "paso_alto"
            else "min |f² − f0²|/(B·f) en fs1 y fs2"))
    filas.extend([
        _fila("Atenuación en fp", ap_real, "dB",
              "|H(j2πfp)|" if r != "paso_banda"
              else "la mayor de |H| en fp1 y fp2"),
        _fila("Atenuación en fs", as_real, "dB",
              "|H(j2πfs)|" if r != "paso_banda"
              else "la menor de |H| en fs1 y fs2"),
        _fila("Ganancia máxima", Decimal(1), "", "normalizada"),
        _fila(referencia[0], ganancia, "", referencia[1]),
    ])
    if n_exacto is not None:
        filas.append(_fila("n mínimo exacto", n_exacto, "",
                           "fórmula de la aproximación"))
    if q_maxima is not None:
        filas.append(_fila("Q máximo", q_maxima, "",
                           "sección más selectiva"))
    if r == "paso_banda":
        filas.append(_fila("Ganancia de ajuste", ajuste, "",
                           "lo que las etapas no dan en el centro; no se dibuja"))
    elif ganancia != 1:
        filas.append(_fila("Atenuador de entrada", ganancia, "",
                           "1/√(1+ε²): normaliza el máximo de banda"))
    if inversiones:
        filas.append(_fila("Etapas inversoras", inversiones, "",
                           "MFB: la fase lleva 180° más si el número es impar"))
    if metricas.motivo:
        filas.append(_fila("Escalón", "no aplica" if r != "paso_bajo"
                           else "no disponible", "", metricas.motivo))
    for i, etapa in enumerate(etapas, start=1):
        filas.append(_fila(f"Etapa {i} · topología", etapa.topologia, "",
                           "RC/CR, Sallen-Key o MFB"))
        filas.append(_fila(f"Etapa {i} · f0", etapa.f0, "Hz", "polo(s)"))
        if etapa.q is not None:
            filas.append(_fila(f"Etapa {i} · Q", etapa.q, "", "polo(s)"))
        filas.extend(
            _fila(f"Etapa {i} · {nombre}", valor, unidad, "componente")
            for nombre, valor, unidad in etapa.componentes)
    if gbw_d is not None:
        filas.append(_fila("GBW necesaria", necesidad, "Hz",
                           "20·f0·Q de la sección más exigente"))
        filas.append(_fila("GBW disponible", gbw_d, "Hz", "dato"))
        filas.append(_fila("Margen GBW", gbw_d / necesidad, "", "GBW/necesidad"))
        filas.append(_fila("Desplazamiento estimado por GBW", error_gbw, "",
                           "≈f0·Q/GBW (hipótesis), no simulación"))

    verificacion = []
    if n_exacto is not None:
        verificacion.append((
            "el orden es el mínimo que cumple las dos atenuaciones",
            n_d == int(n_exacto.to_integral_value(rounding=ROUND_CEILING)),
            f"n exacto = {n_exacto}; n = {n_d}"))
    esperado_fp = _DB3 if t == "bessel" else ap_d
    atenuaciones_paso = [_atenuacion(tf, f) for f in bordes_paso]
    verificacion.append((
        "la atenuación en fp es la pedida",
        all(abs(a - esperado_fp) <= Decimal("1e-7") for a in atenuaciones_paso),
        "; ".join(f"|H(j2π·{f})| = −{a} dB"
                  for f, a in zip(bordes_paso, atenuaciones_paso))
        + f"; se esperaba −{esperado_fp} dB"))
    atenuaciones_rechazo = [_atenuacion(tf, f)
                            for f in bordes_rechazo]
    verificacion.append((
        "la atenuación en fs alcanza As",
        all(a >= as_d - Decimal("1e-7") for a in atenuaciones_rechazo),
        "; ".join(f"|H(j2π·{f})| = −{a} dB"
                  for f, a in zip(bordes_rechazo, atenuaciones_rechazo))
        + f"; se pedía ≥ {as_d} dB"))
    verificacion.append((
        "todos los polos están en el semiplano izquierdo",
        all(p.re < 0 for p in polos),
        "Re(p) < 0 para los " + str(len(polos)) + " polos"))
    # Segundo camino: raíces del denominador del TF ideal. Se buscan sobre
    # el polinomio en `z = s/ωref` (coeficientes `a_k/ωref^k`), con `ωref`
    # la frecuencia de referencia (ωp o ω0): Durand-Kerner arranca en la
    # circunferencia unidad y, con los polos a miles de rad/s y agrupados
    # (paso banda estrecho), sin escalar tardaba decenas de segundos. Las
    # raíces se devuelven a `s` multiplicando por `ωref`.
    w_ref = _w(f0_d if r == "paso_banda" else fp_d)
    escalados = tuple(coef / ctx.power(w_ref, k)
                      for k, coef in enumerate(tf.den.coeffs))
    raices = durand_kerner_roots(make_polynomial(escalados))
    distancia = Decimal(0)
    if raices.status == "completed":
        for polo in polos:
            distancia = max(distancia, min(
                (polo - raiz * DecimalComplex(w_ref, Decimal(0))).modulus()
                for raiz in raices.roots))
    # La tolerancia es relativa a la escala de los polos: en paso banda y
    # paso alto los polos no están a la escala de ωp.
    escala_polos = max(p.modulus() for p in polos)
    verificacion.append((
        "las raíces del denominador coinciden con los polos sintetizados",
        raices.status == "completed"
        and distancia <= Decimal("1e-12") * escala_polos,
        f"error máximo = {distancia} rad/s"))
    # Tercer camino: la topología realizada frente a la ideal.
    error_db = Decimal(0)
    for f in frecuencias_contraste:
        ideal = tf.evaluate(DecimalComplex(Decimal(0), _w(f))).modulus()
        real = tf_realizado.evaluate(DecimalComplex(Decimal(0), _w(f))).modulus()
        if ideal > 0 and real > 0:
            error_db = max(error_db, abs(_db(ideal) - _db(real)))
    verificacion.append((
        "la topología realizada reproduce la magnitud ideal "
        "(con el atenuador o el ajuste declarados)",
        error_db <= Decimal("1e-7"),
        f"error máximo = {error_db} dB en "
        + ", ".join(str(f) for f in frecuencias_contraste) + " Hz"))
    # Cuarto camino: el MNA del circuito, etapa a etapa y la cascada.
    peor_etapa = max((p.error_relativo for puntos in mna_etapas
                      for p in puntos if p.error_relativo is not None),
                     default=None)
    fallos_etapa = [p.motivo for puntos in mna_etapas for p in puntos
                    if not p.coincide]
    verificacion.append((
        "cada etapa: su netlist resuelta por MNA reproduce su H(s)",
        not fallos_etapa and bool(mna_etapas),
        (f"error relativo máximo = {peor_etapa}; tolerancia {_TOL_MNA}"
         if not fallos_etapa else
         f"{len(fallos_etapa)} punto(s) no coinciden"
         + (f": {fallos_etapa[0]}" if fallos_etapa[0] else ""))))
    peor_cascada = max((p.error_relativo for p in mna_cascada
                        if p.error_relativo is not None), default=None)
    fallos_cascada = [p for p in mna_cascada if not p.coincide]
    verificacion.append((
        "la cascada entera resuelta por MNA reproduce el H(s) ideal",
        not fallos_cascada,
        (f"error relativo máximo = {peor_cascada} con ajuste {ajuste} y "
         f"{inversiones} etapa(s) inversora(s)"
         if not fallos_cascada else
         f"{len(fallos_cascada)} punto(s) no coinciden"
         + (f": {fallos_cascada[0].motivo}" if fallos_cascada[0].motivo
            else f"; error máximo = {peor_cascada}"))))
    verificacion.append((
        "el retardo de grupo es no negativo",
        all(p.retardo_s >= Decimal("-1e-12") for p in bode),
        "derivada numérica de la fase desenrollada"))
    if gbw_d is not None:
        verificacion.append((
            "la GBW disponible cubre 20·f0·Q",
            gbw_d >= necesidad,
            f"GBW = {gbw_d} Hz; necesaria = {necesidad} Hz"))
        verificacion.append((
            "el desplazamiento estimado por GBW es ≤ 5 %",
            error_gbw <= Decimal("0.05"),
            f"≈f0·Q/GBW = {error_gbw} (regla práctica, no simulación)"))

    transformacion = {
        "paso_bajo": "s → s/ωp",
        "paso_alto": "s → ωp/s",
        "paso_banda": "s → (s² + ω0²)/(B·s)",
    }[r]
    topologias = {
        "paso_bajo": "Sallen-Key si Q≤10; MFB si Q>10; RC + seguidor el polo real",
        "paso_alto": "Sallen-Key PA si Q≤10; MFB PA si Q>10; CR + seguidor el polo real",
        "paso_banda": "MFB paso banda (Delyiannis-Friend) para cada biquad",
    }[r]
    pasos = (
        ("ASSUME", f"filtro {_NOMBRE_RESPUESTA[r]} y topologías ideales",
         "op-amp ideal, componentes sin tolerancia, sin carga a la salida",
         f"{t} de orden {orden_total}"),
        ("SOLVE", "orden y polos",
         f"fórmula de la aproximación con Ωs = {omega_s}; Bessel por raíces "
         f"del polinomio inverso; transformación {transformacion}",
         f"n = {n_d}; {len(polos)} polos"),
        ("SOLVE", "secciones y componentes",
         f"agrupa conjugados; {topologias}",
         f"{len(secciones)} secciones, Q máxima = {q_maxima}"),
        ("SOLVE", "respuesta",
         "H(jω) con el motor de control; retardo de grupo"
         + ("" if r != "paso_bajo" else " y escalón"),
         f"Ap real = {ap_real} dB; As real = {as_real} dB"),
        ("VERIFY", "segundo camino",
         "raíces del denominador, magnitud de la topología realizada y MNA "
         "del circuito (cada etapa y la cascada)",
         f"error de raíces = {distancia}; error de magnitud = {error_db} dB; "
         f"MNA etapas = {peor_etapa}; MNA cascada = {peor_cascada}"),
    )
    _traza(traza, pasos)

    comun = (
        "Las secciones se ordenan por Q creciente. Sallen-Key paso bajo usa "
        "R1=R2 y ganancia unidad; MFB paso bajo usa R1=R2=R3 y ganancia −1; "
        "Sallen-Key paso alto usa C1=C2 y ganancia unidad; MFB paso alto "
        "usa C1=C2=C3 y ganancia −1; MFB paso banda usa C1=C2 y ganancia "
        "−min(1, Q²) en su centro. Un número impar de etapas MFB invierte la "
        "fase de la topología, aunque la magnitud sea la misma. Los polos "
        "reales llevan RC (paso bajo) o CR (paso alto) con un seguidor, para "
        "que la etapa siguiente no los cargue. No se redondea a series E. "
        "Las comprobaciones son el motor de control (raíces, evaluate"
        + (" y step_response" if r == "paso_bajo" else "")
        + ") y el MNA de alterna del circuito realizado (cada etapa y la "
        "cascada), que solo usa las conexiones y los valores. El rechazo de "
        "banda, el paso todo, Chebyshev II, el elíptico y el biquad de "
        "estado se declaran pendientes.")
    if r == "paso_bajo":
        convencion = (
            "filtro paso bajo normalizado: fp es la frecuencia de paso (en "
            "Bessel, el punto de −3,01 dB), fs la de rechazo, Ap el rizado "
            "máximo y As la atenuación mínima. Butterworth escala los polos "
            "para que en fp la atenuación sea Ap; Chebyshev I normaliza el "
            "máximo de la banda a 1 (en orden par eso deja H(0)=1/√(1+ε²) y "
            "un atenuador de entrada); Bessel se escala a −3,01 dB en fp, no "
            "usa Ap y no promete As a fs. En Chebyshev de orden par el "
            "atenuador de entrada se declara en la tabla y no se dibuja. "
            + comun)
    elif r == "paso_alto":
        convencion = (
            "filtro paso alto por la transformación s → ωp/s del prototipo "
            "paso bajo (Ωp = 1): fp es la frecuencia de paso (en Bessel, el "
            "punto de −3,01 dB), fs < fp la de rechazo y Ωs = fp/fs. La "
            "ganancia de referencia es la de alta frecuencia, H(∞) = H_LP(0); "
            "en Chebyshev de orden par es 1/√(1+ε²) y lleva el atenuador "
            "declarado. Con un op-amp real el paso alto deja de pasar por "
            "encima de su GBW: la comprobación de GBW es la regla 20·f0·Q, no "
            "un modelo de ese límite. " + comun)
    else:
        convencion = (
            "filtro paso banda por la transformación s → (s² + ω0²)/(B·s) "
            "del prototipo paso bajo (Ωp = 1): fp1 y fp2 son los bordes de la "
            "banda de paso (en Bessel, los puntos de −3,01 dB), fs1 y fs2 los "
            "de rechazo; ω0 = √(ωp1·ωp2) (simetría geométrica) y B = ωp2 − "
            "ωp1. Ωs es el menor de |f² − f0²|/(B·f) en los dos bordes de "
            "rechazo, de modo que el borde más exigente manda. El orden de "
            "H(s) es 2n. La ganancia de referencia es la del centro, H(jω0) = "
            "H_LP(0); lo que las etapas no dan en el centro lo pone la "
            "ganancia de ajuste, declarada y sin dibujar. La transformación "
            "no conserva el retardo de grupo plano de Bessel. " + comun)
    return Filtro(
        tipo=t, orden=orden_total, fp=fp_d, fs=fs_d, ap_db=ap_d, as_db=as_d,
        ap_real=ap_real, as_real=as_real, ganancia=ganancia,
        polos=polos, secciones=secciones, etapas=etapas, tf=tf,
        tf_realizado=tf_realizado, bode=bode, metricas=metricas,
        filas=tuple(filas), verificacion=tuple(verificacion), pasos=pasos,
        convencion=convencion, respuesta=r, orden_prototipo=n_d,
        fp2=fp2_d, fs2=fs2_d, f0=f0_d, ancho_banda=ancho_d, ajuste=ajuste,
        inversiones=inversiones, mna_etapas=mna_etapas,
        mna_cascada=mna_cascada)


def disena_filtro(tipo: str, fp, ap_db, fs, as_db, n=None,
                  gbw=None, c=Decimal("10e-9"),
                  traza: Traza | None = None, respuesta: str = "paso_bajo",
                  fp2=None, fs2=None) -> Filtro:
    """Entrada pública: el cálculo se hace con la precisión del contrato."""
    with con_precision():
        return _disena_filtro(tipo, fp, ap_db, fs, as_db, n=n, gbw=gbw,
                              c=c, traza=traza, respuesta=respuesta,
                              fp2=fp2, fs2=fs2)
