# SPDX-License-Identifier: MIT
"""ML-25: sustituciones de Euler y ley de los grandes números (HUECOS §3, filas 3-4)."""
from __future__ import annotations

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import euler as EU
from academic_core.domain.circuits.mathlab import grandes_numeros as GN
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import _finalizar, con_discrepancia
from academic_core.domain.circuits.mathlab.trace import Trace


def _sustitucion_euler(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict) or "f" not in e:
        raise C.error("BAD_INPUT", "sustitucion_euler espera {'f': '1/sqrt(x^2+1)'}")
    datos = EU.integra(str(e["f"]), str(e.get("var", "x")))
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


@con_discrepancia
def _grandes_numeros(peticion: C.Peticion) -> C.Resultado:
    datos = GN.analiza(peticion.entrada, semilla_peticion=peticion.semilla)
    traza = Trace()
    traza.hipotesis("gn.iid", "n ensayos de Bernoulli independientes y con la misma p",
                    "se asume; es la condición de la ley débil")
    traza.metodo("gn.chebyshev", f"P(|X̄ₙ − p| ≥ ε) ≤ {datos['cota']}",
                 why="Var(X̄ₙ) = p(1−p)/n y Chebyshev no depende de la forma de la ley")
    traza.regla("gn.enumeracion",
                f"P exacta = {datos['probabilidad_exacta']} sobre la binomial de n = {datos['n']}",
                latex=f"P\\left(\\left|\\bar X_{{{datos['n']}}}-p\\right|\\geq"
                      f"{datos['eps']}\\right)={datos['probabilidad_exacta']}")
    traza.verificacion("gn.dos_caminos", datos["detalle"], after=datos["detalle"])
    return _finalizar(peticion, traza, datos,
                      sello=V.Seal(V.VERIFIED, "enumeración exacta + cota + simulación",
                                   datos["detalle"]))


C.registrar("sustitucion_euler", _sustitucion_euler)
C.registrar("grandes_numeros", _grandes_numeros)
