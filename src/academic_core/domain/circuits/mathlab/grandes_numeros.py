# SPDX-License-Identifier: MIT
"""Ley de los grandes números: media muestral iid (ML-25, ampliada ML-26).

La ley débil se demuestra en los casos con probabilidad exacta racional:
Bernoulli/binomial (suma cerrada) y uniforme discreta (convolución exacta).
La cota de Chebyshev ``Var(X)/n·ε²`` es el segundo camino analítico,
independiente de la enumeración y válido para cualquier ley iid con varianza
exacta. La simulación con semilla es un tercer camino y solo se usa como puerta
cuando tiene potencia estadística.
"""
from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import probabilidad as P

N_MAX = 2000
MUESTRAS_MAX = 20000
PRESUPUESTO = 2_000_000
ESTADOS_MAX = 2000
LEYES = ("bernoulli", "binomial", "uniforme_discreta")


def _cola_binomial(total: int, p: Fraction, media: Fraction,
                   eps: Fraction, n: int) -> Fraction:
    """P(|S/total · ensayos − μ| ≥ ε) con S ~ Bin(total, p), por recurrencia exacta."""
    objetivo, umbral = n * media, n * eps
    actual = (1 - p) ** total
    cola = Fraction(0)
    ratio = p / (1 - p)
    for k in range(total + 1):
        if abs(Fraction(k) - objetivo) >= umbral:
            cola += actual
        if k < total:
            actual *= Fraction(total - k, k + 1) * ratio
    return cola


def _cola_uniforme(a: int, b: int, n: int, media: Fraction,
                   eps: Fraction) -> Fraction:
    """Convolución n-ésima exacta de U{a,…,b} sobre Fraction."""
    m = b - a + 1
    dist = {0: Fraction(1)}
    for _ in range(n):
        nuevo: dict[int, Fraction] = {}
        for s, prob in dist.items():
            for k in range(a, b + 1):
                nuevo[s + k] = nuevo.get(s + k, Fraction(0)) + prob / m
        dist = nuevo
    return sum((prob for s, prob in dist.items()
                if abs(Fraction(s, n) - media) >= eps), Fraction(0))


def analiza(entrada: object, semilla_peticion: int | None = None) -> dict:
    if not isinstance(entrada, dict):
        raise C.error("BAD_INPUT", "grandes_numeros espera un diccionario")
    ley = str(entrada.get("ley", "bernoulli")).strip().lower()
    if ley not in LEYES:
        raise C.unsupported(
            f"ley «{ley}» fuera de alcance; se demuestra la ley débil para: {', '.join(LEYES)}")

    n = P.fraccion(entrada.get("n"), "n")
    if n.denominator != 1 or not 1 <= n <= N_MAX:
        raise C.error("BAD_INPUT", f"n tiene que ser un entero entre 1 y {N_MAX}")
    n = int(n)
    eps = P.fraccion(entrada.get("eps"), "eps")
    if eps <= 0:
        raise C.error("BAD_INPUT", "eps tiene que ser positiva")
    muestras = P.fraccion(entrada.get("muestras", 2000), "muestras")
    if muestras.denominator != 1 or not 100 <= muestras <= MUESTRAS_MAX:
        raise C.error("BAD_INPUT", f"muestras tiene que ser un entero entre 100 y {MUESTRAS_MAX}")
    muestras = int(muestras)
    if n * muestras > PRESUPUESTO:
        raise C.error("BAD_INPUT",
                      f"presupuesto excedido: n·muestras = {n * muestras} > {PRESUPUESTO}")
    semilla = P.fraccion(entrada.get("semilla", semilla_peticion), "semilla")
    if semilla.denominator != 1:
        raise C.error("BAD_INPUT", "semilla tiene que ser un entero")
    semilla = int(semilla)

    if ley in ("bernoulli", "binomial"):
        p = P.fraccion(entrada.get("p"), "p")
        if not 0 < p < 1:
            raise C.error("BAD_INPUT", f"p = {p} no es una probabilidad estricta (0 < p < 1)")
        ensayos = 1 if ley == "bernoulli" else P.fraccion(entrada.get("ensayos"), "ensayos")
        if ensayos.denominator != 1 or ensayos < 1:
            raise C.error("BAD_INPUT", "ensayos tiene que ser un entero ≥ 1")
        ensayos = int(ensayos)
        total = n * ensayos
        if total > N_MAX:
            raise C.error("BAD_INPUT",
                          f"n·ensayos = {total} supera {N_MAX}; la cola exacta no se afirma")
        d = P.distribucion(ley, {"p": p} if ley == "bernoulli" else
                           {"p": p, "n": ensayos})
        cola = _cola_binomial(total, p, d.media_f(), eps, n)
        descripcion = (f"Bernoulli iid" if ley == "bernoulli" else
                       f"Bin({ensayos}, {p}) iid, suma Bin({total}, {p})")
    else:
        a = P.fraccion(entrada.get("a"), "a")
        b = P.fraccion(entrada.get("b"), "b")
        if a.denominator != 1 or b.denominator != 1 or b <= a:
            raise C.error("BAD_INPUT", "a y b tienen que ser enteros con b > a")
        a, b = int(a), int(b)
        if n * (b - a) + 1 > ESTADOS_MAX:
            raise C.error("BAD_INPUT",
                          f"la convolución tiene {n * (b - a) + 1} estados, límite {ESTADOS_MAX}")
        d = P.distribucion("uniforme_discreta", {"a": a, "b": b})
        cola = _cola_uniforme(a, b, n, d.media_f(), eps)
        descripcion = f"U{{{a}…{b}}} iid, convolución de {n} leyes"

    mu, var = d.media_f(), d.varianza_f()
    if not isinstance(mu, Fraction) or not isinstance(var, Fraction):
        raise C.unsupported("la ley no da media y varianza exactas")
    varianza_media = var / n
    cota = varianza_media / (eps * eps)
    if cola > cota:
        raise C.error("DISCREPANT",
                      f"la enumeración {cola} supera la cota de Chebyshev {cota}")

    def indicador(g):
        media_muestral = sum(d.muestra(g) for _ in range(n)) / n
        # Tolerancia solo en la simulación: el cálculo exacto de la cola usa Fraction.
        return 1.0 if abs(media_muestral - float(mu)) >= float(eps) - 1e-12 else 0.0

    sim = P.simula(indicador, muestras, semilla)
    # Con pocos éxitos esperados la simulación no tiene potencia: cero eventos no
    # contradice una probabilidad pequeña, y su error muestral es 0.
    informativa = muestras * float(cola) >= 20
    if informativa and not sim.dentro(float(cola), 5.0):
        raise C.error("DISCREPANT",
                      f"la simulación {sim.texto()} no coincide con la enumeración {float(cola):.6g}")
    simulacion = (sim.texto() if informativa else
                  f"simulación no informativa ({muestras} muestras, "
                  f"éxitos esperados {muestras * float(cola):.3g})")

    return {
        "ley": descripcion,
        "media": str(mu),
        "varianza": str(var),
        "n": n,
        "eps": str(eps),
        "varianza_media": str(varianza_media),
        "cota": str(cota),
        "probabilidad_exacta": str(cola),
        "probabilidad_simulada": f"{sim.valor:.9f}",
        "muestras": muestras,
        "semilla": semilla,
        "detalle": f"enumeración {cola} ≤ cota {cota}; {simulacion}",
    }
