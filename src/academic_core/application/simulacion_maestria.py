# SPDX-License-Identifier: MIT
"""CI-6 §8.11: el `SimulationReport` enlazado con el ejercicio/tema y con la
maestría, por el **mismo mecanismo del corrector certificado**: la evidencia
F9 (`ItemEvidence` / `AttemptEvidence`) que consume `MasteryService`.

Uso típico (práctica de laboratorio): el estudiante **predice** una medida
(la tensión de un nudo en el OP, la media de un Monte Carlo…) y la simulación
sellada es la referencia. `evidencia(...)` compara la predicción con el valor
simulado con una tolerancia declarada y devuelve el `ItemEvidence`;
`aplica(...)` lo empaqueta y lo pasa a `MasteryService.apply_evidence`
(idempotente: misma sesión, mismo ítem, no suma dos veces).

Fallo cerrado: si la corrida **no** trae informe o **no** tiene segundo
camino, la evidencia sale con `is_correct=None` y motivo `needs_review`, y la
maestría no se mueve (no hay veredicto que dar). Una predicción vacía es
`omitted`. Los conceptos tienen que existir en la taxonomía (lo comprueba
`MasteryService`, `AC-ACD-002`); aquí solo se valida su forma.

Persistencia (`guarda` / `enlaces`): el enlace va a la tabla
`simulation_links` (migración 026) con su huella como clave; al leerlo se
**recalcula** la huella y una fila que no casa se rehúsa (`ValueError`), no
se enseña como buena. La pantalla lo lista (`ui/simulacion_cola.PanelEnlaces`).

Lo que **no** hace: no decide qué ejercicio toca (eso es `adaptive`).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.application.correction import ItemEvidence

_EJERCICIO = re.compile(r"^CI-[A-Z]+-\d{2}$")
_TEMA = re.compile(r"^topic:[a-z0-9-]+:[a-z0-9-]+$")
_CONCEPTO = re.compile(r"^concept:[a-z0-9-]+:c:[A-Za-z0-9-]+$")

TOLERANCIA_REL = Decimal("0.02")
TOLERANCIA_ABS = Decimal("1e-9")


@dataclass(frozen=True)
class EnlaceEjercicio:
    """Tipo de ejercicio del catálogo (`CI-<área>-<nn>`), tema y conceptos."""

    ejercicio: str
    tema: str
    conceptos: tuple

    def __post_init__(self):
        if not _EJERCICIO.match(self.ejercicio or ""):
            raise ValueError(f"ejercicio {self.ejercicio!r}: se espera CI-<ÁREA>-<nn>")
        if not _TEMA.match(self.tema or ""):
            raise ValueError(f"tema {self.tema!r}: se espera topic:<asignatura>:<tema>")
        if not self.conceptos or not all(_CONCEPTO.match(c or "") for c in self.conceptos):
            raise ValueError(f"conceptos {self.conceptos!r}: concept:<asignatura>:c:<id>")


@dataclass(frozen=True)
class InformeEnlazado:
    informe_digest: str
    circuit_hash: str
    analisis: str
    ejercicio: str
    tema: str
    conceptos: tuple

    @property
    def digest(self) -> str:
        partes = (self.informe_digest, self.circuit_hash, self.analisis, self.ejercicio,
                  self.tema, self.conceptos)
        return hashlib.sha256(repr(partes).encode()).hexdigest()[:16]


def enlaza(resultado, enlace: EnlaceEjercicio) -> InformeEnlazado:
    rep = getattr(resultado, "informe", None)
    if rep is None:
        raise ValueError("la corrida no trae SimulationReport (¿no pasó por corre?)")
    return InformeEnlazado(rep.digest, rep.circuit_hash, rep.analisis, enlace.ejercicio,
                           enlace.tema, tuple(enlace.conceptos))


def valor_simulado(resultado, medida: str) -> Decimal:
    """La medida pedida: un nudo del OP o una clave numérica de `medidas`."""
    if resultado.tipo == "OP":
        puntos = dict(resultado.puntos)
        if medida in puntos:
            return Decimal(puntos[medida])
    med = resultado.medidas if isinstance(resultado.medidas, dict) else {}
    v = med.get(medida)
    if isinstance(v, (int, Decimal)) and not isinstance(v, bool):
        return Decimal(v)
    raise ValueError(f"la corrida {resultado.tipo} no tiene la medida {medida!r}")


def evidencia(resultado, enlace: EnlaceEjercicio, medida: str, prediccion,
              tolerancia_rel: Decimal = TOLERANCIA_REL,
              tolerancia_abs: Decimal = TOLERANCIA_ABS) -> ItemEvidence:
    rep = getattr(resultado, "informe", None)
    simulado = valor_simulado(resultado, medida)
    qid = (f"question:simulacion:{enlace.ejercicio.lower()}:"
           f"{(rep.circuit_hash if rep else 'sin-informe')[:12]}:{medida}")
    procedencia = {"ejercicio": enlace.ejercicio, "tema": enlace.tema, "medida": medida,
                   "simulado": str(simulado),
                   "simulation_report": rep.digest if rep else None,
                   "tolerancia": f"{tolerancia_rel} relativa + {tolerancia_abs}"}
    base = dict(question_id=qid, qtype="numeric", content_version=1,
                question_digest=rep.digest if rep else "", topic_ref=enlace.tema,
                engine=f"circuits-sim-{rep.backend if rep else 'desconocido'}",
                concepts=tuple(enlace.conceptos), provenance=procedencia, verified=True)
    texto = "" if prediccion is None else str(prediccion).strip().replace(",", ".")
    if not texto:
        return ItemEvidence(**base, given_raw=None, reason="omitted")
    if rep is None or not resultado.segundo:
        return ItemEvidence(**base, given_raw=str(prediccion), given_normalized=texto,
                            is_correct=None,
                            reason="needs_review: la simulación no tiene informe ni segundo "
                                   "camino; no es referencia certificada")
    try:
        dado = Decimal(texto)
    except InvalidOperation:
        return ItemEvidence(**base, given_raw=str(prediccion), given_normalized=texto,
                            is_correct=False, ratio=Decimal(0), score=Decimal(0),
                            reason="no es un número")
    error = abs(dado - simulado)
    ok = error <= tolerancia_rel * abs(simulado) + tolerancia_abs
    return ItemEvidence(**base, given_raw=str(prediccion), given_normalized=str(dado),
                        is_correct=ok, ratio=Decimal(1) if ok else Decimal(0),
                        score=Decimal(1) if ok else Decimal(0),
                        reason=(f"simulado {simulado}; |error| = {error} "
                                f"{'≤' if ok else '>'} tolerancia "
                                f"(segundo camino: {resultado.segundo})"))


def aplica(mastery, items, *, student_id: str, session_id: str, assessment_id: str,
           intento: int = 1) -> dict:
    """Empaqueta las evidencias y las pasa a `MasteryService.apply_evidence`."""
    from academic_core.application.mathlab_bridge import construir_attempt_evidence
    att = construir_attempt_evidence(session_id, assessment_id, student_id, intento, list(items))
    return mastery.apply_evidence(att)


def guarda(repo, enlazado: InformeEnlazado, *, creado: str, project: str = "",
           circuit: str = "", item: ItemEvidence | None = None) -> str:
    """Guarda el enlace (y, si se da, la predicción comparada) en
    `simulation_links` por `repo.save_simulation_link`. Devuelve la huella."""
    import json
    evid = ""
    if item is not None:
        evid = json.dumps({"dado": item.given_raw, "correcto": item.is_correct,
                           "motivo": item.reason, "pregunta": item.question_id},
                          ensure_ascii=False, sort_keys=True)
    repo.save_simulation_link({
        "digest": enlazado.digest, "informe_digest": enlazado.informe_digest,
        "circuit_hash": enlazado.circuit_hash, "analisis": enlazado.analisis,
        "ejercicio": enlazado.ejercicio, "tema": enlazado.tema,
        "conceptos": enlazado.conceptos, "project": project, "circuit": circuit,
        "creado": creado, "evidencia": evid})
    return enlazado.digest


def enlaces(repo, project: str | None = None, circuit: str | None = None) -> list:
    """[(InformeEnlazado, fila)] guardados; `ValueError` si la huella de una
    fila no es la de su contenido (alterada o de otra versión)."""
    out = []
    for fila in repo.simulation_links(project, circuit):
        e = InformeEnlazado(fila["informe_digest"], fila["circuit_hash"], fila["analisis"],
                            fila["ejercicio"], fila["tema"], tuple(fila["conceptos"]))
        if e.digest != fila["digest"]:
            raise ValueError(f"enlace {fila['digest']}: la huella no casa con su contenido "
                             f"({e.digest})")
        out.append((e, fila))
    return out


__all__ = ["EnlaceEjercicio", "InformeEnlazado", "aplica", "enlaces", "enlaza", "evidencia",
           "guarda", "valor_simulado", "TOLERANCIA_REL", "TOLERANCIA_ABS"]
