# SPDX-License-Identifier: MIT
"""ML-25: sustituciones de Euler y ley de los grandes números (HUECOS §3, filas 3-4).

Spec: MATH_LAB ML-25 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: sustitucion_euler, grandes_numeros.
"""
from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import euler as EU
from academic_core.domain.circuits.mathlab import grandes_numeros_analiza
from academic_core.domain.circuits.mathlab import grandes_numeros_momentos
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _sustitucion_euler(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict) or "f" not in e:
        raise C.error("BAD_INPUT", "sustitucion_euler espera {'f': '1/sqrt(x^2+1)'}")
    forma = e.get("forma")
    if forma is not None:
        try:
            forma = int(forma)
        except (TypeError, ValueError):
            raise C.error("BAD_INPUT", "forma tiene que ser 1, 2 o 3") from None
    datos = EU.integra(str(e["f"]), str(e.get("var", "x")), forma=forma)
    traza = Trace()
    traza.metodo("euler.forma", f"forma {datos['tipo']}: {datos['sustitucion']}",
                 why="una sustitución de Euler convierte √Q en una función racional del parámetro")
    traza.regla("euler.racionalizacion", f"∫f → ∫ {datos['integrando']} dt",
                after=datos["integrando"], latex=datos["integrando"])
    traza.verificacion("euler.derivacion",
                       "se deriva la primitiva y se compara con la integranda",
                       after=datos["comprobacion"])
    exacto = dict(datos)
    exacto["resultado"] = f"{datos['primitiva']} + C"
    return _finalizar(peticion, traza, exacto,
                      sello=V.Seal(V.VERIFIED, "sustitución de Euler + derivación",
                                   datos["comprobacion"]))


def _momentos(peticion: C.Peticion) -> C.Resultado:
    datos = grandes_numeros_momentos.analiza_momentos(peticion.entrada)
    traza = Trace()
    traza.hipotesis("gn.momentos", "solo se conocen E[X] y Var(X) (o una cota de σ)",
                    "dato del enunciado; no se supone ninguna ley")
    traza.regla(f"gn.{datos['calculo']}", datos["detalle"], after=datos["detalle"])
    return _finalizar(peticion, traza, datos,
                      sello=V.Seal(V.VERIFIED, "Chebyshev / Var(X̄ₙ) = σ²/n en Fraction",
                                   datos["detalle"]))


@con_discrepancia
def _grandes_numeros(peticion: C.Peticion) -> C.Resultado:
    if isinstance(peticion.entrada, dict) and \
            peticion.entrada.get("calculo") in grandes_numeros_momentos.CALCULOS_MOMENTOS:
        return _momentos(peticion)
    datos = grandes_numeros_analiza.analiza(peticion.entrada, semilla_peticion=peticion.semilla)
    traza = Trace()
    traza.hipotesis("gn.iid", f"{datos['ley']}: n extracciones independientes con la misma ley",
                    "se asume; es la condición de la ley débil")
    traza.metodo("gn.chebyshev", f"P(|X̄ₙ − μ| ≥ ε) ≤ {datos['cota']}",
                 why="Var(X̄ₙ) = Var(X)/n y Chebyshev no depende de la forma de la ley")
    exacta = datos["probabilidad_exacta"]
    traza.regla("gn.enumeracion",
                f"P exacta = {exacta if exacta is not None else 'no disponible'} "
                f"(n = {datos['n']}, ε = {datos['eps']})",
                latex=f"P\\left(\\left|\\bar X_{{{datos['n']}}}-\\mu\\right|\\geq"
                      f"{datos['eps']}\\right)={exacta}")
    traza.verificacion("gn.dos_caminos", datos["detalle"], after=datos["detalle"])
    if not datos.get("probabilidad_exacta_disponible", True):
        avisos = tuple(datos.get("avisos", ()))
        for aviso in avisos:
            traza.aviso("gn.sin_cola_exacta", aviso)
        return _finalizar(peticion, traza, datos,
                          sello=V.Seal(V.NUMERIC_ONLY, "solo cota de Chebyshev, sin cola exacta",
                                       datos["detalle"]), avisos=avisos)
    return _finalizar(peticion, traza, datos,
                      sello=V.Seal(V.VERIFIED, "enumeración exacta + cotas + simulación",
                                   datos["detalle"]))


C.registrar("sustitucion_euler", _sustitucion_euler)
C.registrar("grandes_numeros", _grandes_numeros)
