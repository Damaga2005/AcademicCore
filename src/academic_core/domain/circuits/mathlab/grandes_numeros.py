# SPDX-License-Identifier: MIT
"""Ley de los grandes números para media muestral Bernoulli (ML-25).

La ley débil se demuestra aquí en el caso que nombra ``MATH_LAB.md:271``:
recompensas ``0/1`` independientes con la misma ``p``. La probabilidad exacta
de ``|X̄ₙ − p| ≥ ε`` se enumera con ``Fraction`` sobre la binomial; la cota de
Chebyshev ``p(1−p)/(n·ε²)`` es el segundo camino analítico, independiente de la
enumeración, y una simulación con semilla es el tercero (solo numérico).
"""
from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import probabilidad as P

N_MAX = 200
MUESTRAS_MAX = 20000


def analiza(entrada: object) -> dict:
    if not isinstance(entrada, dict):
        raise C.error("BAD_INPUT", "grandes_numeros espera un diccionario")
    if str(entrada.get("ley", "bernoulli")).strip().lower() not in ("bernoulli", "bernoulli_iid"):
        raise C.unsupported("solo se demuestra la ley débil para recompensas Bernoulli iid")

    p = P.fraccion(entrada.get("p"), "p")
    if not 0 < p < 1:
        raise C.error("BAD_INPUT", f"p = {p} no es una probabilidad estricta (0 < p < 1)")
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
    semilla = P.fraccion(entrada.get("semilla", 20261007), "semilla")
    if semilla.denominator != 1:
        raise C.error("BAD_INPUT", "semilla tiene que ser un entero")
    semilla = int(semilla)

    ley = P.distribucion("bernoulli", {"p": p})
    mu, var = ley.media_f(), ley.varianza_f()
    var_media = var / n
    cota = var_media / (eps * eps)

    binomial = P.distribucion("binomial", {"n": n, "p": p})
    exacta = sum((binomial.pmf_exacta(k) for k in range(n + 1)
                  if abs(Fraction(k, n) - p) >= eps), Fraction(0))
    if exacta > cota:
        raise C.error("DISCREPANT",
                      f"la enumeración {exacta} supera la cota de Chebyshev {cota}")

    pf = float(p)

    def indicador(g):
        aciertos = sum(1 for _ in range(n) if g.uniforme() < pf)
        # La comparación es exacta: en coma flotante |3/10 − 1/2| = 0.199999… < 1/5
        # y el caso límite desaparecía de la simulación.
        return 1.0 if abs(Fraction(aciertos, n) - p) >= eps else 0.0

    sim = P.simula(indicador, muestras, semilla)
    # Con pocos éxitos esperados la simulación no tiene potencia: cero eventos no
    # contradice una probabilidad pequeña, y su error muestral es 0. No se usa
    # como puerta; la comparación analítica (enumeración contra Chebyshev) sí lo es.
    informativa = muestras * float(exacta) >= 20
    if informativa and not sim.dentro(float(exacta), 5.0):
        raise C.error("DISCREPANT",
                      f"la simulación {sim.texto()} no coincide con la enumeración {float(exacta):.6g}")
    simulacion = (sim.texto() if informativa else
                  f"simulación no informativa ({muestras} muestras, "
                  f"éxitos esperados {muestras * float(exacta):.3g})")

    return {
        "ley": "Bernoulli iid",
        "media": str(mu),
        "varianza": str(var),
        "n": n,
        "eps": str(eps),
        "varianza_media": str(var_media),
        "cota": str(cota),
        "probabilidad_exacta": str(exacta),
        "probabilidad_simulada": f"{sim.valor:.9f}",
        "muestras": muestras,
        "semilla": semilla,
        "detalle": f"enumeración {exacta} ≤ cota {cota}; {simulacion}",
    }
