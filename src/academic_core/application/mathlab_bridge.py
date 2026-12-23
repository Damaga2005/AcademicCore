# SPDX-License-Identifier: MIT
"""Bridge between MathLab exercises/correction and D6 Question Bank / F10 Mastery.

Converts MathLab `Ejercicio` and `Veredicto` into certified neutral D6 `Question`
entities and F9 `ItemEvidence` / `AttemptEvidence` DTOs, allowing deterministic
scoring and probabilistic Bayesian mastery tracking (F10) without modifying
MathLab domain code or violating architectural boundaries.
"""

from __future__ import annotations

import hashlib
from decimal import Decimal
from typing import Any

from academic_core.application.correction import AttemptEvidence, ItemEvidence
from academic_core.domain.circuits.mathlab import ejercicios as EJ
from academic_core.domain.question_bank import Question, make_question_id


def _hash_statement(statement: str) -> str:
    """Computes SHA-256 digest of question statement."""
    return hashlib.sha256(statement.encode("utf-8")).hexdigest()


def _map_dificultad(dificultad: str) -> str:
    """Maps MathLab difficulty to D6 difficulty vocabulary."""
    d = (dificultad or "").lower().strip()
    if d == "facil":
        return "easy"
    if d == "dificil":
        return "hard"
    return "medium"


def _map_qtype_and_spec(ejercicio: EJ.Ejercicio) -> tuple[str, dict[str, Any]]:
    """Maps MathLab exercise type and solution into neutral D6 (qtype, answer_spec)."""
    t = ejercicio.tipo
    sol_str = str(ejercicio.solucion) if ejercicio.solucion is not None else ""

    if t == "numero":
        # Ensure value is valid decimal string
        try:
            val_dec = str(Decimal(sol_str.replace(",", ".")))
        except ArithmeticError:                             # 1/3, π o √2: exacto, no redondeado
            return "symbolic", {"expression": sol_str or "0"}
        return "numeric", {"value": val_dec}

    if t == "expresion":
        expr = sol_str if sol_str else "0"
        return "symbolic", {"expression": expr}

    # "matriz", "vector", "conjunto", "demostracion", "grafica"
    expected = sol_str if sol_str else "N/A"
    return "short_text", {"expected": expected}


def ejercicio_a_question(
    ejercicio: EJ.Ejercicio,
    bank_slug: str = "mathlab-banco",
    numero: int = 1,
) -> Question:
    """Translates a MathLab `Ejercicio` into a valid D6 `Question` entity."""
    bank_id = f"bank:{bank_slug}"
    qid = make_question_id(bank_id, numero)
    qtype, answer_spec = _map_qtype_and_spec(ejercicio)
    topic_clean = ejercicio.tema.lower().replace(" ", "-")
    concept_ref = f"concept:mathlab:c:{numero:05d}"

    tags = (
        f"tema-{topic_clean}",
        f"tipo-{ejercicio.tipo}",
        f"respaldo-{ejercicio.respaldo.lower()}",
    )

    return Question(
        question_id=qid,
        statement=ejercicio.enunciado,
        qtype=qtype,
        answer_spec=answer_spec,
        concepts=(concept_ref,),
        difficulty=_map_dificultad(ejercicio.dificultad),
        tags=tags,
        language="es",
        owner_slug=bank_slug,
    )


def evalua_ejercicio_mathlab(
    ejercicio: EJ.Ejercicio,
    respuesta: object,
    student_id: str,
    session_id: str,
    bank_slug: str = "mathlab-banco",
    numero: int = 1,
) -> tuple[EJ.Veredicto, ItemEvidence]:
    """Evaluates student answer with MathLab deterministic engine and returns ItemEvidence."""
    veredicto = EJ.corrige(ejercicio, respuesta)
    q = ejercicio_a_question(ejercicio, bank_slug=bank_slug, numero=numero)
    topic_ref = f"topic:mathlab:t{(numero % 90) + 1:02d}"

    is_correct = bool(veredicto.correcto)
    score = Decimal("1.0") if is_correct else Decimal("0.0")
    ratio = Decimal("1.0") if is_correct else Decimal("0.0")

    item_evidence = ItemEvidence(
        question_id=q.question_id,
        qtype=q.qtype,
        content_version=1,
        question_digest=_hash_statement(ejercicio.enunciado),
        topic_ref=topic_ref,
        given_raw=str(respuesta),
        given_normalized=str(respuesta).strip(),
        is_correct=is_correct,
        ratio=ratio,
        score=score,
        reason=f"{veredicto.metodo}: {veredicto.detalle}",
        engine=f"mathlab-{veredicto.sello}",
        concepts=q.concepts,
        formulas=q.formulas,
        verified=True,
    )

    return veredicto, item_evidence


def construir_attempt_evidence(
    session_id: str,
    assessment_id: str,
    student_id: str,
    attempt_number: int,
    items: list[ItemEvidence],
) -> AttemptEvidence:
    """Packages a list of ItemEvidence items into an AttemptEvidence DTO for MasteryService."""
    total_score = sum((i.score for i in items), Decimal(0))
    max_possible = Decimal(len(items)) if items else Decimal(0)
    pct = (total_score / max_possible * Decimal(100)) if max_possible > Decimal(0) else Decimal(0)
    passed = bool(pct >= Decimal(50))

    return AttemptEvidence(
        session_id=session_id,
        assessment_id=assessment_id,
        student_id=student_id,
        attempt_number=attempt_number,
        outcome="scored",
        total_score=total_score,
        max_possible=max_possible,
        percentage=pct,
        passed=passed,
        items=tuple(items),
    )
