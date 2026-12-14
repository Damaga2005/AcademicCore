# SPDX-License-Identifier: MIT
"""Calculadoras de quintica, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_quintica.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: quintica.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace


def _quintica(peticion: C.Peticion) -> C.Resultado:
    """Quíntico sobre ℚ: ¿fórmula por radicales? y, si existe, la fórmula.

    ``"x^5-5*x+12"`` o ``{"expr": ..., "var": "x"}``.
    """
    from academic_core.domain.circuits.mathlab import quintica as QU

    e = peticion.entrada
    texto_e = e if isinstance(e, str) else (e.get("expr") if isinstance(e, dict) else None)
    if not texto_e:
        raise C.error("BAD_INPUT", "se espera el polinomio: \"x^5-5*x+12\" o {'expr': ...}")
    var = str(e.get("var", "x")) if isinstance(e, dict) else "x"
    texto_e = str(texto_e)
    if "=" in texto_e:
        izq, _, der = texto_e.partition("=")
        P = expresiones_ast.Sub(mvexpr_parser.parse(izq), mvexpr_parser.parse(der))
    else:
        P = mvexpr_parser.parse(texto_e)
    coefs = mvexpr_valor_exacto._coeficientes(P, var)
    if coefs is None:
        raise C.error("BAD_INPUT", f"no es un polinomio con coeficientes racionales en {var}")
    while coefs and coefs[-1] == 0:
        coefs = coefs[:-1]
    if len(coefs) != 6:
        raise C.error("BAD_INPUT", f"grado {len(coefs) - 1}: esta operación es para grado 5 "
                      "(grados ≤ 4 los resuelve «resolver» por Cardano/Ferrari)")
    trace = Trace()
    trace.metodo("quintica.galois", "resolvente séxtica de F₂₀ y resolventes de Lagrange",
                 why="un quíntico irreducible es resoluble por radicales ⇔ su grupo de Galois "
                     "está en F₂₀ ⇔ la resolvente séxtica tiene una raíz racional")
    r = QU.resolver(coefs, var)
    for d in r.definiciones:
        trace.regla("quintica.paso", d)
    if r.resoluble:
        trace.verificacion("quintica.residuo", f"la fórmula evaluada desde sus coeficientes "
                           f"enteros deja un residuo < {max(r.residuo, 1e-300):.1e} en el "
                           f"polinomio; coeficientes de R y Q redondeados con margen "
                           f"{r.margen:.1e}")
        sello = V.Seal(V.VERIFIED, "raíz entera de la resolvente (exacta) y fórmula "
                       "sustituida en el polinomio a alta precisión", r.texto_grupo)
    elif r.resoluble is False:
        sello = V.Seal(V.VERIFIED, "resolvente séxtica con coeficientes enteros y sin raíz "
                       "entera (aritmética entera)", r.texto_grupo)
    else:
        sello = V.Seal(V.VERIFIED, "factor lineal o cuadrático comprobado por división "
                       "exacta", r.texto_grupo)
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)


C.registrar("quintica", _quintica)
