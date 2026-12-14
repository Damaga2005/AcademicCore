# SPDX-License-Identifier: MIT
"""Momentos y unidades, en el bloque escindido de ``grandes_numeros.py``.

Procedencia: escisión por tema de ``grandes_numeros.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``grandes_numeros_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-25/ML-26, ley de los grandes números (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: analiza_momentos.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.domain.circuits.mathlab.grandes_numeros_extremos import (
    _extremos_intervalo,
)

CALCULOS_MOMENTOS = ("chebyshev_intervalo", "tamano_desviacion", "tamano_chebyshev",
                     "extremos_intervalo")


_UNIDADES = {"m": Fraction(1), "cm": Fraction(1, 100), "mm": Fraction(1, 1000),
             "km": Fraction(1000)}


def _con_unidad(valor, clave: str) -> tuple[Fraction, str | None]:
    """``"1.5 m"`` → (3/2, "m"); ``"5 cm"`` → (1/20, "m"): las longitudes se pasan a
    metros en el motor, para que la entrada transcriba el enunciado tal cual."""
    if isinstance(valor, str):
        partes = valor.strip().split()
        if len(partes) == 2:
            if partes[1] not in _UNIDADES:
                raise C.error("BAD_INPUT", f"{clave}: unidad «{partes[1]}» no reconocida "
                                           f"({', '.join(_UNIDADES)})")
            return probabilidad_base.fraccion(partes[0], clave) * _UNIDADES[partes[1]], "m"
    return probabilidad_base.fraccion(valor, clave), None


def _positiva(entrada: dict, clave: str, unidades: set | None = None) -> Fraction:
    v, u = _con_unidad(entrada.get(clave), clave)
    if unidades is not None:
        unidades.add(u)
    if v <= 0:
        raise C.error("BAD_INPUT", f"{clave} tiene que ser positiva")
    return v


def _sigma2(entrada: dict, unidades: set) -> Fraction:
    """Varianza dada directamente o como cota de la desviación típica."""
    if "varianza" in entrada:
        return _positiva(entrada, "varianza")
    if "desviacion" in entrada:
        s = _positiva(entrada, "desviacion", unidades)
        return s * s
    raise C.error("BAD_INPUT", "hace falta «varianza» o «desviacion»")


def _mismas_unidades(unidades: set) -> None:
    """O todas las longitudes llevan unidad (y se pasan a metros) o ninguna."""
    if len(unidades) > 1:
        raise C.error("BAD_INPUT", "mezcla de cantidades con y sin unidad")


def analiza_momentos(entrada: dict) -> dict:
    """Cálculos que solo usan E[X] y Var(X) (o una cota de σ), sin ley:

    * ``chebyshev_intervalo``: cota inferior de P(a ≤ X ≤ b) con μ ∈ (a, b).
      Con c = mín(μ − a, b − μ), {|X − μ| < c} ⊆ [a, b] y Chebyshev da
      P ≥ máx(0, 1 − σ²/c²). Si el intervalo no es simétrico la cota es la del
      simétrico interior (se dice).
    * ``tamano_desviacion``: menor n con σ/√n < objetivo ⇔ n > (σ/objetivo)².
    * ``tamano_chebyshev``: menor n con 1 − σ²/(n·ε²) ≥ confianza
      ⇔ n ≥ σ²/(ε²·(1 − confianza)).

    Todo en ``Fraction``: los decimales de la entrada se leen exactos.
    """
    calculo = str(entrada.get("calculo"))
    unidades: set = set()
    s2 = _sigma2(entrada, unidades)
    if calculo == "chebyshev_intervalo":
        mu = probabilidad_base.fraccion(entrada.get("media"), "media")
        a = probabilidad_base.fraccion(entrada.get("a"), "a")
        b = probabilidad_base.fraccion(entrada.get("b"), "b")
        if not a < mu < b:
            raise C.unsupported("Chebyshev solo acota intervalos que contienen la media "
                                "en su interior")
        c = min(mu - a, b - mu)
        cola = s2 / (c * c)
        cota = max(Fraction(0), 1 - cola)
        nota = ("" if mu - a == b - mu else
                f"; intervalo no simétrico: se usa el simétrico ({mu - c}, {mu + c})")
        return {"calculo": calculo, "media": str(mu), "varianza": str(s2), "c": str(c),
                "cota_cola": str(cola), "cota_inferior": str(cota),
                "informativa": cota > 0,
                "detalle": f"P(|X − {mu}| ≥ {c}) ≤ {s2}/{c}² = {cola}; "
                           f"P({a} ≤ X ≤ {b}) ≥ 1 − {cola} → {cota}"
                           + (" (cota trivial, no informativa)" if cota == 0 else "") + nota}
    if calculo == "tamano_desviacion":
        t = _positiva(entrada, "objetivo", unidades)
        _mismas_unidades(unidades)
        umbral = s2 / (t * t)                  # n > umbral
        n_min = math.floor(umbral) + 1
        return {"calculo": calculo, "varianza": str(s2), "objetivo": str(t),
                "umbral": str(umbral), "n_minimo": n_min,
                "detalle": f"σ/√n < {t} ⇔ n > σ²/({t})² = {umbral}; n mínimo = {n_min}"}
    if calculo == "tamano_chebyshev":
        eps = _positiva(entrada, "eps", unidades)
        _mismas_unidades(unidades)
        conf = probabilidad_base.fraccion(entrada.get("confianza"), "confianza")
        if not 0 < conf < 1:
            raise C.error("BAD_INPUT", "confianza tiene que estar en (0, 1)")
        umbral = s2 / (eps * eps * (1 - conf))  # n ≥ umbral
        n_min = math.ceil(umbral)
        # comprobación exacta: n_min cumple y n_min − 1 no
        cumple = 1 - s2 / (n_min * eps * eps) >= conf
        anterior = n_min - 1 < 1 or 1 - s2 / ((n_min - 1) * eps * eps) < conf
        if not (cumple and anterior):
            raise C.error("INTERNAL", "el n mínimo no es el mínimo")
        return {"calculo": calculo, "varianza": str(s2), "eps": str(eps),
                "confianza": str(conf), "umbral": str(umbral), "n_minimo": n_min,
                "detalle": f"1 − σ²/(n·ε²) ≥ {conf} ⇔ n ≥ σ²/(ε²·(1 − {conf})) = {umbral}; "
                           f"n mínimo = {n_min}"}
    if calculo == "extremos_intervalo":
        return _extremos_intervalo(entrada, s2)
    raise C.error("BAD_INPUT", f"calculo tiene que ser uno de {', '.join(CALCULOS_MOMENTOS)}")
