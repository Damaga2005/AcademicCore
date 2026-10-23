# SPDX-License-Identifier: MIT
"""CI-9 (ola 13): filtros activos paso bajo (§10.11).

Esta ola da el primer tramo del §10.11: **sintetizar** un filtro paso bajo a
partir de sus especificaciones y **realizarlo** con las dos topologías que el
temario usa para las secciones de segundo orden. El resto del §10.11 (paso
alto, paso banda, rechazo, paso todo y el biquad de estado) se declara fuera
de esta ola en la puerta, no se finge que esté hecho.

Lo que sí queda cerrado:

- **orden y polos** de Butterworth, Chebyshev I y Bessel-Thomson. Butterworth
  y Chebyshev I calculan el orden mínimo por la fórmula de la atenuación;
  Bessel no tiene fórmula cerrada de orden y exige que se le diga `n`.
- **secciones**: los polos se agrupan en un polo real (si `n` es impar) y en
  pares conjugados; cada par se convierte en un biquad con su `f0` y su `Q`,
  ordenados por `Q` creciente.
- **topologías paso bajo**: Sallen-Key de ganancia unidad con resistencias
  iguales para `Q ≤ 10`, y múltiple realimentación (MFB) para `Q > 10`.
  La primera etapa de un filtro impar es un RC. La ganancia de continua es
  unitaria salvo en Chebyshev de orden par, donde se normaliza el **máximo**
  de la banda de paso a 1 y se declara el atenuador de entrada.
- **respuesta**: Bode muestreado, retardo de grupo por derivada numérica de
  la fase y escalón calculado con el motor de control (`step_response`).
- **GBW**: se compara la GBW disponible con la regla `GBW ≥ 20·f0·Q` de la
  sección más exigente y se estima el desplazamiento `≈f0·Q/GBW` como
  hipótesis marcada (no es una simulación del op-amp).

Todo el cálculo es Decimal; no se usa `float` ni se redondea a series E
(eso queda para una ola posterior, porque cambiaría los valores y la
verificación). El segundo camino es el motor `control`: se evalúa `H(jω)`
con `TransferFunctionTF.evaluate`, se leen las raíces del denominador con
`durand_kerner_roots` y se calcula el escalón con `step_response`; la
topología realizada se contrasta con la ideal en magnitud. No se usa MNA
porque las dos topologías se resuelven aquí en forma cerrada; el análisis
nodal de un filtro concreto es una comprobación aparte que se declara.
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
    "Seccion",
    "TIPOS",
    "disena_filtro",
]

#: Las aproximaciones que resuelve esta ola. Chebyshev II y elíptico se
#: declaran pendientes en la puerta: no se implementan a medias.
TIPOS = ("butterworth", "chebyshev1", "bessel")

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
# 1. Polos de las tres aproximaciones
# ---------------------------------------------------------------------------

def _polos_butterworth(n: int, fp: Decimal, ap_db: Decimal) -> tuple:
    """Polos de Butterworth con `Ap` exacto en `fp`.

    El prototipo normalizado tiene los polos en la circunferencia unidad. La
    escala no es `ωp` sino `ωp/(10^(Ap/10)−1)^(1/(2n))`: así en `fp` la
    atenuación es exactamente `Ap` y no los 3,01 dB del prototipo. La fórmula
    del orden del temario usa esta misma escala, de modo que el ejemplo
    `Ap = 1 dB`, `As = 40 dB`, `fs/fp = 2` sigue dando `n = 8`.
    """
    ctx = make_context()
    wp = _w(fp)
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


def _polos_chebyshev1(n: int, fp: Decimal, ap_db: Decimal) -> tuple:
    """Polos de Chebyshev I con rizado `Ap` en la banda de paso.

    `ε = √(10^(Ap/10)−1)`; los polos normalizados son
    `−sinh(a)·sin(θk) + j·cosh(a)·cos(θk)`, con
    `a = asinh(1/ε)/n` y `θk = (2k+1)π/(2n)`. Se escalan por `ωp`.
    """
    ctx = make_context()
    wp = _w(fp)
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


def _polos_bessel(n: int, fp: Decimal) -> tuple:
    """Polos de Bessel escalados para que `fp` sea el punto de −3,01 dB."""
    coefs = _coeficientes_bessel(n)
    desc = tuple(reversed(coefs))
    resultado = durand_kerner_roots(make_polynomial(desc))
    if resultado.status != "completed":
        raise EntradaInvalida(
            f"el motor de control no pudo con las raíces de Bessel: {resultado}")
    w3 = _escala_bessel(coefs)
    escala = _w(fp) / w3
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


def _tf_de_polos(polos: tuple, ganancia: Decimal) -> TransferFunctionTF:
    """Construye `H(s) = ganancia / ∏(s−p)` con polos complejos conjugados."""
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
    return make_tf((ganancia,), den.coeffs)


def _secciones_de_polos(polos: tuple) -> tuple:
    """Agrupa polos en secciones y las ordena por `Q` creciente."""
    secciones = []
    reales = [p for p in polos if abs(p.im) <= Decimal("1e-30")]
    pares = [p for p in polos if p.im > Decimal("1e-30")]
    for polo in sorted(reales, key=lambda p: -p.re):
        f0 = _f(-polo.re)
        tf = make_tf((Decimal(1),), (Decimal(1) / (-polo.re), Decimal(1)))
        secciones.append(Seccion(f0=f0, q=None, polos=(polo,), tf=tf))
    pares.sort(key=lambda p: (p.re * p.re + p.im * p.im)
               / (Decimal(2) * abs(p.re)))
    for polo in pares:
        w0 = decimal_sqrt(polo.re * polo.re + polo.im * polo.im)
        q = w0 / (Decimal(2) * abs(polo.re))
        tf = make_tf(
            (Decimal(1),),
            (Decimal(1) / (w0 * w0),
             Decimal(1) / (q * w0),
             Decimal(1)))
        secciones.append(Seccion(f0=_f(w0), q=q, polos=(polo, polo.conjugate()),
                                 tf=tf))
    return tuple(secciones)


# ---------------------------------------------------------------------------
# 3. Topologías paso bajo
# ---------------------------------------------------------------------------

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


def _etapa_rc(f0: Decimal, c: Decimal) -> Etapa:
    """RC paso bajo de primer orden; se elige C y sale R."""
    r = Decimal(1) / (_w(f0) * c)
    tf = make_tf((Decimal(1),), (r * c, Decimal(1)))
    componentes = (("R", r, "Ω"), ("C", c, "F"))
    filas = (
        ("RC · R", r, "Ω", "1/(2π·f0·C)"),
        ("RC · C", c, "F", "elegido"),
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


def _disena_etapa(f0: Decimal, q: Decimal | None,
                  *, c: Decimal, q_max: Decimal) -> Etapa:
    if q is None:
        return _etapa_rc(f0, c)
    if q > q_max:
        raise EntradaInvalida(
            f"Q = {q} supera el máximo de esta ola ({q_max}); una sección "
            "tan selectiva pide el biquad de estado, que se declara pendiente")
    if q > Decimal(10):
        return _etapa_mfb(f0, q, c)
    return _etapa_sallen_key(f0, q, c)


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
    """Bode con fase desenrollada y retardo de grupo por diferencia central."""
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
            # Un paso bajo de fase mínima no puede subir de fase. La rejilla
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
    """Un filtro paso bajo sintetizado y realizado."""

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


def _disena_filtro(tipo: str, fp, ap_db, fs, as_db, n=None,
                   gbw=None, c=Decimal("10e-9"),
                   traza: Traza | None = None) -> Filtro:
    """Sintetiza y realiza un filtro paso bajo de Butterworth/Chebyshev I/Bessel.

    `fp` y `fs` en Hz; `ap_db` y `as_db` en dB (positivos). `n` es opcional
    en Butterworth y Chebyshev I (vacío = orden mínimo); Bessel lo exige.
    `gbw` es opcional, en Hz: si se da, se comprueba `GBW ≥ 20·f0·Q`.
    `c` es la capacidad de referencia de las etapas (F); por defecto 10 nF.
    """
    t = ((tipo or "").strip().lower().replace("-", "").replace("_", "")
         .replace(" ", ""))
    alias = {
        "butterworth": "butterworth",
        "chebyshev": "chebyshev1",
        "cheby1": "chebyshev1",
        "chebyshev1": "chebyshev1",
        "chebyshevi": "chebyshev1",
        "bessel": "bessel",
        "besselthomson": "bessel",
    }
    if t not in alias:
        raise EntradaInvalida(
            f"tipo de filtro desconocido {tipo!r}; los de esta ola son "
            f"{', '.join(TIPOS)}")
    t = alias[t]
    fp_d = _positivo(fp, "fp")
    fs_d = _positivo(fs, "fs")
    ap_d = _positivo(ap_db, "Ap")
    as_d = _positivo(as_db, "As")
    if fs_d <= fp_d:
        raise EntradaInvalida(f"fs tiene que ser mayor que fp ({fs_d} ≤ {fp_d})")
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
                ctx.multiply(Decimal(2), decimal_log10(fs_d / fp_d, ctx)))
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
                                  decimal_acosh(fs_d / fp_d, ctx))
            n_d = int(n_exacto.to_integral_value(rounding=ROUND_CEILING))
    elif n_d is None:
        raise EntradaInvalida(
            "Bessel no tiene fórmula cerrada de orden por Ap/As; da n "
            "explícito (por ejemplo, 4)")

    if n_d is None or n_d < 1:
        raise EntradaInvalida(f"el orden tiene que ser ≥ 1, y es {n_d}")
    if n_d > 12:
        raise EntradaInvalida(
            f"n = {n_d} supera el máximo de esta ola (12): más secciones "
            "exigen una puerta propia")

    if t == "butterworth":
        polos = _polos_butterworth(n_d, fp_d, ap_d)
        ganancia = Decimal(1)
        eps2 = Decimal(0)
    elif t == "chebyshev1":
        polos = _polos_chebyshev1(n_d, fp_d, ap_d)
        eps2 = ctx.subtract(
            ctx.power(Decimal(10), ctx.divide(ap_d, Decimal(10))), Decimal(1))
        # Chebyshev de orden par: el máximo de la banda de paso está entre
        # los lóbulos, no en continua. Se normaliza el máximo a 1 y se
        # declara el atenuador de entrada.
        ganancia = (Decimal(1) if n_d % 2
                    else ctx.divide(Decimal(1), decimal_sqrt(ctx.add(
                        Decimal(1), eps2), ctx)))
    else:
        polos = _polos_bessel(n_d, fp_d)
        ganancia = Decimal(1)
        eps2 = Decimal(0)

    # Ganancia de continua del denominador mónico: ∏(−p). Para Chebyshev
    # par se multiplica por el factor que normaliza el máximo a 1.
    ganancia_dc = Decimal(1)
    for polo in polos:
        if abs(polo.im) <= Decimal("1e-30"):
            ganancia_dc *= -polo.re
        elif polo.im > 0:
            ganancia_dc *= (polo.re * polo.re + polo.im * polo.im)
    ganancia_total = ganancia * ganancia_dc
    tf = _tf_de_polos(polos, ganancia_total)
    secciones = _secciones_de_polos(polos)

    q_maxima = max((s.q for s in secciones if s.q is not None), default=None)
    etapas = tuple(
        _disena_etapa(s.f0, s.q, c=c_d,
                      q_max=Decimal(50)) for s in secciones)
    tf_realizado = etapas[0].tf
    for etapa in etapas[1:]:
        tf_realizado = series(tf_realizado, etapa.tf)
    if ganancia != 1:
        tf_realizado = make_tf(
            tuple(ganancia * coef for coef in tf_realizado.num.coeffs),
            tf_realizado.den.coeffs)

    bode = _respuesta_bode(tf, fp_d, fs_d)
    f_minima = min(s.f0 for s in secciones) if secciones else fp_d
    metricas = _metricas_escalon(tf, f_minima)
    ap_real = -_db(tf.evaluate(DecimalComplex(
        Decimal(0), _w(fp_d))).modulus())
    as_real = -_db(tf.evaluate(DecimalComplex(
        Decimal(0), _w(fs_d))).modulus())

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

    # Filas de la tabla y comprobaciones.
    filas = [
        _fila("Solver", "CI-AN-FILT", "", "§10.11 (ola 13)"),
        _fila("Tipo", t, "", "Butterworth / Chebyshev I / Bessel"),
        _fila("Orden", n_d, "", "mínimo por Ap y As" if n_exacto is not None
              else "dado por el usuario"),
        _fila("fp", fp_d, "Hz", "especificación"),
        _fila("fs", fs_d, "Hz", "especificación"),
        _fila("Ap pedido", ap_d, "dB", "especificación"),
        _fila("As pedido", as_d, "dB", "especificación"),
        _fila("Atenuación en fp", ap_real, "dB", "|H(j2πfp)|"),
        _fila("Atenuación en fs", as_real, "dB", "|H(j2πfs)|"),
        _fila("Ganancia máxima", Decimal(1), "", "normalizada"),
        _fila("Ganancia en continua", ganancia, "", "H(0)"),
    ]
    if n_exacto is not None:
        filas.append(_fila("n mínimo exacto", n_exacto, "",
                           "fórmula de la aproximación"))
    if q_maxima is not None:
        filas.append(_fila("Q máximo", q_maxima, "",
                           "sección más selectiva"))
    if ganancia != 1:
        filas.append(_fila("Atenuador de entrada", ganancia, "",
                           "1/√(1+ε²): normaliza el máximo de banda"))
    if metricas.motivo:
        filas.append(_fila("Escalón", "no disponible", "", metricas.motivo))
    for i, etapa in enumerate(etapas, start=1):
        filas.append(_fila(f"Etapa {i} · topología", etapa.topologia, "",
                           "Sallen-Key, MFB o RC"))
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
    verificacion.append((
        "la atenuación en fp es la pedida",
        abs(ap_real - esperado_fp) <= Decimal("1e-7"),
        f"|H(j2πfp)| = −{ap_real} dB; se esperaba −{esperado_fp} dB"))
    verificacion.append((
        "la atenuación en fs alcanza As",
        as_real >= as_d - Decimal("1e-7"),
        f"|H(j2πfs)| = −{as_real} dB; se pedía ≥ {as_d} dB"))
    verificacion.append((
        "todos los polos están en el semiplano izquierdo",
        all(p.re < 0 for p in polos),
        "Re(p) < 0 para los " + str(len(polos)) + " polos"))
    # Segundo camino: raíces del denominador del TF ideal.
    raices = durand_kerner_roots(tf.den)
    distancia = Decimal(0)
    if raices.status == "completed":
        for polo in polos:
            distancia = max(distancia, min(
                (polo - raiz).modulus() for raiz in raices.roots))
    verificacion.append((
        "las raíces del denominador coinciden con los polos sintetizados",
        raices.status == "completed" and distancia <= Decimal("1e-9"),
        f"error máximo = {distancia} rad/s"))
    # Tercer camino: la topología realizada frente a la ideal.
    error_db = Decimal(0)
    for f in (fp_d, fs_d, fp_d * Decimal(3)):
        ideal = tf.evaluate(DecimalComplex(Decimal(0), _w(f))).modulus()
        real = tf_realizado.evaluate(DecimalComplex(Decimal(0), _w(f))).modulus()
        if ideal > 0 and real > 0:
            error_db = max(error_db, abs(_db(ideal) - _db(real)))
    verificacion.append((
        "la topología realizada reproduce la magnitud ideal (con el atenuador declarado)",
        error_db <= Decimal("1e-7"),
        f"error máximo = {error_db} dB en fp, fs y 3fp"))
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

    pasos = (
        ("ASSUME", "filtro paso bajo y topologías ideales",
         "op-amp ideal, componentes sin tolerancia, sin carga",
         f"{t} de orden {n_d}"),
        ("SOLVE", "orden y polos",
         "fórmula de la aproximación; Bessel por raíces del polinomio inverso",
         f"n = {n_d}; {len(polos)} polos"),
        ("SOLVE", "secciones y componentes",
         "agrupa conjugados; Sallen-Key si Q≤10; MFB si Q>10; RC el polo real",
         f"{len(secciones)} secciones, Q máxima = {q_maxima}"),
        ("SOLVE", "respuesta",
         "H(jω) con el motor de control; retardo de grupo y escalón",
         f"Ap real = {ap_real} dB; As real = {as_real} dB"),
        ("VERIFY", "segundo camino",
         "raíces del denominador y magnitud de la topología realizada",
         f"error de raíces = {distancia}; error de magnitud = {error_db} dB"),
    )
    _traza(traza, pasos)

    convencion = (
        "filtro paso bajo normalizado: fp es la frecuencia de paso (en "
        "Bessel, el punto de −3,01 dB), fs la de rechazo, Ap el rizado "
        "máximo y As la atenuación mínima. Butterworth escala los polos "
        "para que en fp la atenuación sea Ap; Chebyshev I normaliza el "
        "máximo de la banda a 1 (en orden par eso deja H(0)=1/√(1+ε²) y "
        "un atenuador de entrada); Bessel se escala a −3,01 dB en fp, no "
        "usa Ap y no promete As a fs. Las secciones se ordenan por Q "
        "creciente. Sallen-Key usa "
        "R1=R2 y ganancia unidad; MFB usa R1=R2=R3 y ganancia −1 (por eso "
        "un número impar de etapas MFB invierte la fase de la topología, "
        "aunque la magnitud sea la misma); la primera etapa de un orden "
        "impar es un RC. En Chebyshev de orden par el atenuador de entrada "
        "se declara en la tabla y no se dibuja. No se redondea a series "
        "E y no se incluye todavía el paso alto, el paso banda, el rechazo, "
        "el paso todo ni el biquad de estado: se declaran en la puerta. La "
        "segunda comprobación es el motor de control (evaluate, raíces y "
        "step_response); no se usa MNA en esta ola.")
    return Filtro(
        tipo=t, orden=n_d, fp=fp_d, fs=fs_d, ap_db=ap_d, as_db=as_d,
        ap_real=ap_real, as_real=as_real, ganancia=ganancia,
        polos=polos, secciones=secciones, etapas=etapas, tf=tf,
        tf_realizado=tf_realizado, bode=bode, metricas=metricas,
        filas=tuple(filas), verificacion=tuple(verificacion), pasos=pasos,
        convencion=convencion)


def disena_filtro(tipo: str, fp, ap_db, fs, as_db, n=None,
                  gbw=None, c=Decimal("10e-9"),
                  traza: Traza | None = None) -> Filtro:
    """Entrada pública: el cálculo se hace con la precisión del contrato."""
    with con_precision():
        return _disena_filtro(tipo, fp, ap_db, fs, as_db, n=n, gbw=gbw,
                              c=c, traza=traza)
