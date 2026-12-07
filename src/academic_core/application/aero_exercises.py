# SPDX-License-Identifier: MIT
"""AE: ejercicios de transferencias y maniobras (servicio de aplicación, sin Qt).

Banco de ejercicios **originales** de práctica (redactados para AcademicCore; no son
problemas oficiales y no cuentan para la validación de la regla 11). Para cada uno:

    cargar → resolver con el motor (entrada de enunciado + traza E0) → comparar la
    respuesta del estudiante → devolver veredicto, valor del motor y traza.

La respuesta del estudiante se acepta si su error relativo respecto al valor del motor es
<= ``ANSWER_REL_TOL`` (0,5 %): margen para el redondeo a 3–4 cifras de un cálculo a mano,
no para errores de método (p. ej. confundir altitud con radio da errores de varios %).
Nada aquí calcula física: todo valor viene del motor.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.application.correction import AttemptEvidence, ItemEvidence
from academic_core.domain.execution import maneuvers as maneuver_trace
from academic_core.errors import ConfigurationError, ValidationError

ANSWER_REL_TOL = Decimal("0.005")
ENGINE = "aero-exercises/1"
_GM = "3.986004418E14 m^3/s^2"
_RE = "6378.137 km"


@dataclass(frozen=True)
class AeroExercise:
    key: str
    statement: str
    kind: str
    data: tuple  # ((clave, texto), ...) tal como se entregan al motor
    asked: str   # atributo del resultado del motor
    unit: str


@dataclass(frozen=True)
class AeroAnswer:
    key: str
    correct: bool
    engine_value: Decimal
    unit: str
    relative_error: Decimal
    verified: bool
    trace_json: str


_BANK = (
    AeroExercise("hohmann-leo-meo", "Un satélite en órbita circular a 500 km de altitud pasa con "
                 "una transferencia de Hohmann a una órbita circular de 20 000 km. ¿Cuál es el Δv total? "
                 "(μ = 3,986004418·10¹⁴ m³/s², R = 6 378,137 km)", "hohmann",
                 (("mu", _GM), ("body_radius", _RE), ("altitude_1", "500 km"),
                  ("altitude_2", "20000 km")), "dv_total_m_s", "m/s"),
    AeroExercise("hohmann-time", "Para la transferencia anterior (500 km → 20 000 km), ¿cuánto dura "
                 "la transferencia, en segundos?", "hohmann",
                 (("mu", _GM), ("body_radius", _RE), ("altitude_1", "500 km"),
                  ("altitude_2", "20000 km")), "transfer_time_s", "s"),
    AeroExercise("plane-change-leo", "Una nave en órbita circular de 400 km cambia su inclinación "
                 "de 51,6° a 45° con un único impulso. ¿Qué Δv necesita?", "plane-change",
                 (("mu", _GM), ("body_radius", _RE), ("altitude", "400 km"),
                  ("inclination_1", "51.6 deg"), ("inclination_2", "45 deg")), "dv_m_s", "m/s"),
    AeroExercise("hohmann-plane-geo", "Desde una órbita de aparcamiento de 300 km e inclinación 5,2°, "
                 "Hohmann a la altitud geoestacionaria (35 786 km) con todo el cambio de plano en el "
                 "apogeo. ¿Δv total?", "hohmann-plane",
                 (("mu", _GM), ("body_radius", _RE), ("altitude_1", "300 km"),
                  ("altitude_2", "35786 km"), ("inclination_1", "5.2 deg"),
                  ("inclination_2", "0 deg")), "dv_total_m_s", "m/s"),
    AeroExercise("one-tangent-meo", "De 300 km a 20 000 km de altitud con un impulso tangente y elipse "
                 "de transferencia de semieje 22 000 km. ¿Ángulo de trayectoria en la llegada (grados)?",
                 "one-tangent",
                 (("mu", _GM), ("body_radius", _RE), ("altitude_1", "300 km"),
                  ("altitude_2", "20000 km"), ("a_transfer", "22000 km")),
                 "flight_path_angle_deg", "deg"),
    AeroExercise("bielliptic-vs-hohmann", "De r₁ = 7 000 km a r₂ = 140 000 km con una bielíptica de "
                 "apocentro 280 000 km. ¿Δv total?", "bielliptic",
                 (("mu", _GM), ("r1", "7000 km"), ("r2", "140000 km"), ("rb", "280000 km")),
                 "dv_total_m_s", "m/s"),
    AeroExercise("escape-excess", "Una sonda apaga motores a 250 km de altitud con 11,2 km/s. ¿Qué "
                 "velocidad hiperbólica de exceso V∞ le queda?", "hyperbolic-excess",
                 (("mu", _GM), ("body_radius", _RE), ("altitude", "250 km"),
                  ("burnout_speed", "11.2 km/s")), "v_inf_m_s", "m/s"),
    AeroExercise("ellipse-apogee", "Un satélite pasa por el perigeo a 300 km de altitud con 7,9 km/s. "
                 "¿Radio del apogeo (m)?", "ellipse-perigee",
                 (("mu", _GM), ("body_radius", _RE), ("altitude_perigee", "300 km"),
                  ("v_perigee", "7.9 km/s")), "ra_m", "m"),
    AeroExercise("kepler-time-leo", "Órbita de a = 8 000 km y e = 0,15: ¿cuánto tarda en ir de ν = 0° "
                 "a ν = 120°?", "kepler-time",
                 (("mu", _GM), ("a", "8000 km"), ("e", "0.15"), ("true_anomaly_0", "0 deg"),
                  ("true_anomaly", "120 deg")), "dt_s", "s"),
)


class AeroExerciseService:
    """Carga, resuelve (motor + E0) y corrige ejercicios de maniobras."""

    def keys(self) -> tuple:
        return tuple(e.key for e in _BANK)

    def get(self, key: str) -> AeroExercise:
        for e in _BANK:
            if e.key == key:
                return e
        raise ConfigurationError(f"unknown aero exercise: {key}")

    def solve(self, key: str):
        """Traza E0 del motor para el ejercicio (resultado, pasos y comprobaciones)."""
        ex = self.get(key)
        return maneuver_trace.explain_maneuver(ex.kind, **dict(ex.data))

    def engine_value(self, key: str) -> tuple:
        ex = self.get(key)
        trace = self.solve(key)
        steps = {name: val.number for e in trace.events for name, val in e.values
                 if e.kind.name == "STEP"}
        failed = [e for e in trace.events if e.kind.name == "ERROR"]
        if failed or ex.asked not in steps:
            raise ValidationError(f"ENGINE_FAILED: el motor no resolvió {key}")
        verified = all(e.check.status.name == "PASS" for e in trace.checks()) and bool(trace.checks())
        return steps[ex.asked], verified, trace

    def check(self, key: str, answer: str) -> AeroAnswer:
        ex = self.get(key)
        try:
            given = Decimal(str(answer).strip().replace(",", "."))
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError(f"invalid answer: {str(answer)[:40]!r}") from exc
        if not given.is_finite():
            raise ValidationError("invalid answer: must be finite")
        value, verified, trace = self.engine_value(key)
        rel = (given - value).copy_abs() / value.copy_abs() if value != 0 else given.copy_abs()
        return AeroAnswer(key, bool(verified and rel <= ANSWER_REL_TOL), value, ex.unit, rel,
                          verified, trace.to_json())

    def evidence(self, key: str, answer: str | None, *, student_id: str, session_id: str,
                 assessment_id: str, attempt_number: int = 1, concepts: tuple = (),
                 topic_ref: str = "") -> AttemptEvidence:
        """Corrige y empaqueta como evidencia F9 para ``MasteryService.apply_evidence``.

        Los conceptos los pone quien llama: si no hay, no se inventa ninguno. Sin respuesta
        (``None`` o vacía) → ítem omitido sin veredicto; un motor sin verificar → sin
        veredicto (``needs_review``) y ``verified=False``: no actualiza la maestría.
        """
        ex = self.get(key)
        if concepts and not topic_ref:
            raise ValidationError("con conceptos hace falta topic_ref (la maestría lo exige)")
        digest = hashlib.sha256(repr((ex.key, ex.kind, ex.data, ex.asked)).encode()).hexdigest()
        raw = None if answer is None else str(answer)
        if raw is None or not raw.strip():
            verdict, ratio, reason, verified = None, Decimal(0), "omitted", True
        else:
            res = self.check(key, raw)
            verified = res.verified
            verdict = res.correct if verified else None
            ratio = Decimal(1) if verdict else Decimal(0)
            reason = ("aero:dentro_de_tolerancia" if verdict else "aero:fuera_de_tolerancia") \
                if verified else "needs_review"
        item = ItemEvidence(
            question_id=f"aero-exercise:{ex.key}", qtype="numeric", content_version=1,
            question_digest=digest, topic_ref=topic_ref, given_raw=raw,
            given_normalized=(raw or "").strip() or None, is_correct=verdict, ratio=ratio,
            score=ratio, reason=reason, engine=ENGINE, concepts=tuple(concepts), verified=verified)
        return AttemptEvidence(
            session_id=session_id, assessment_id=assessment_id, student_id=student_id,
            attempt_number=attempt_number, outcome="scored", total_score=ratio,
            max_possible=Decimal(1), percentage=ratio * 100, passed=bool(verdict), items=(item,))
