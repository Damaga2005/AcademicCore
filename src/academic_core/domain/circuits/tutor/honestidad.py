# SPDX-License-Identifier: MIT
"""CI-14 (§16.6): garantía de honestidad.

1. Una explicación solo se muestra si la traza **verificó** (segundo camino coincidente) o lleva el
   sello ``⚠ no verificado`` con la causa (``sello_texto``).
2. Las **hipótesis** son visibles (``hipotesis_visibles``): también las refutadas.
3. **Límites de modelo**: cuando el resultado depende de un modelo aproximado se dice y se ofrece
   la comparación con la simulación del modelo completo (``limite_de_modelo``).
4. **Discrepancias** con la solución oficial: se explican, no se ocultan (``discrepancia``).
5. Nunca se afirma «óptimo» o «mínimo» sin certificación (``afirmaciones_no_certificadas``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.tutor.explicable import (
    NO_VERIFICADO, NUMERICO, VERIFICADO, Explicable,
)

_PROHIBIDAS = re.compile(r"\b(?:[óo]ptim[oa]s?|m[ií]nim[oa]s?|optimiz\w+|minimiz\w+)\b", re.I)


def sello_texto(e: Explicable) -> str:
    s = e.sello
    det = f": {s.detalle}" if s.detalle else ""
    if s.veredicto == VERIFICADO:
        return f"✔ Verificado por segundo camino ({s.segundo_camino}){det}."
    if s.veredicto == NUMERICO:
        return (f"≈ Verificado numéricamente ({s.segundo_camino}){det}. Es una comprobación "
                "numérica, no una demostración.")
    if s.veredicto == NO_VERIFICADO:
        return f"⚠ no verificado: el segundo camino no confirma el resultado{det}."
    return f"⚠ no verificado: el motor no dejó un segundo camino{det}."


def hipotesis_visibles(e: Explicable) -> tuple:
    """Todas las hipótesis de la resolución, con su estado, sin repetir."""
    out = list(e.hipotesis)
    for p in e.pasos:
        for h in p.hipotesis:
            if h not in out:
                out.append(h)
    return tuple(out)


@dataclass(frozen=True)
class LimiteModelo:
    depende_de_modelo: bool
    motivos: tuple
    ofrece_simulacion: bool
    texto: str


def limite_de_modelo(e: Explicable) -> LimiteModelo:
    """¿El resultado depende de un modelo aproximado? Sí si hay hipótesis aún **supuestas** o
    **refutadas** (una refutada significa que el modelo no vale), o si la validez declarada lo dice."""
    motivos = []
    for t, est in hipotesis_visibles(e):
        if est == "SUPUESTA":
            motivos.append(f"supuesta y no comprobada: {t}")
        elif est == "REFUTADA":
            motivos.append(f"refutada: {t}")
    if e.validez and re.search(r"aproxim|despreci|ideal|pequeñ[ao] se[ñn]al|modelo", e.validez, re.I):
        motivos.append(f"validez declarada: {e.validez}")
    if not motivos:
        return LimiteModelo(False, (), False, "El resultado no depende de un modelo aproximado "
                            "declarado por el motor.")
    return LimiteModelo(True, tuple(motivos), True,
                        "El resultado depende de un modelo aproximado ("
                        + "; ".join(motivos) + "). Contrástalo con la simulación del modelo completo (§8).")


def afirmaciones_no_certificadas(texto: str, certificado: bool = False, dicho_por_el_motor=None) -> tuple:
    """Palabras como «óptimo» o «mínimo» en ``texto`` sin certificación. Las que el propio motor
    escribió (``dicho_por_el_motor``: conjunto de palabras de su traza) no cuentan: no las inventa
    el tutor."""
    if certificado:
        return ()
    permitidas = {w.lower() for w in (dicho_por_el_motor or ())}
    return tuple(sorted({m.group(0).lower() for m in _PROHIBIDAS.finditer(texto)
                         if m.group(0).lower() not in permitidas}))


def discrepancia(oficial: Decimal, motor: Decimal, cifras_oficial: int | None = None,
                 convenciones: tuple = ()) -> dict:
    """Por qué el motor difiere de la solución oficial (§16.6.4). Nunca dice «coinciden» si no;
    la causa es una **hipótesis explicada**, no una certeza: ``causa`` ∈ {coincide, redondeo,
    convencion, errata_o_desconocida}."""
    from academic_core.domain.circuits.exercises import mistakes as M
    if oficial == motor:
        return {"causa": "coincide", "texto": "El motor y la solución oficial dan el mismo valor."}
    if cifras_oficial is not None and oficial != 0:
        from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext
        for modo in (ROUND_HALF_EVEN, ROUND_HALF_UP):
            with localcontext() as ctx:
                ctx.prec, ctx.rounding = cifras_oficial, modo
                if +motor == oficial:
                    return {"causa": "redondeo", "texto": (
                        f"Coinciden salvo el redondeo: la solución oficial está a {cifras_oficial} "
                        "cifras y el motor da más.")}
    if oficial != 0:
        for e in M.CATALOGO:
            try:
                if M.aplica(e, motor) == oficial:
                    return {"causa": "convencion", "texto": (
                        f"La solución oficial coincide con el resultado del motor tras «{e.id}»: "
                        f"{e.mensaje}. Puede ser una convención distinta o un error de la oficial; "
                        "revisa el enunciado."), "indicio": e.id}
            except Exception:  # noqa: BLE001 - una transformación inaplicable no es evidencia
                continue
    conv = f" Convenciones declaradas: {', '.join(f'{k}={v}' for k, v in convenciones)}." if convenciones else ""
    return {"causa": "errata_o_desconocida", "texto": (
        "El motor y la solución oficial difieren y no se explica por redondeo ni por un error "
        "típico del catálogo. Puede ser una errata de la oficial o un dato mal leído: no se "
        "oculta, hay que revisarlo." + conv)}
