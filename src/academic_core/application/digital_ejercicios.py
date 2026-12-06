# SPDX-License-Identifier: MIT
"""DL-12: servicio de ejercicios «circuito digital» (§15.2–§15.4), sin Qt.

Une, sin lógica de corrección propia, lo que hay en el dominio:

- ``corrige``: ejercicio ``digital-exercise/1`` (o ``digital-seq-exercise/1``, secuencial:
  ``digital_ejercicios_seq``) + entrega (texto de la expresión, o el
  diseño del editor: ``DigitalDesign`` o su JSON) → diccionario serializable
  (``ejercicios.Correccion.a_dict``). Determinista; el modelo de lenguaje no califica.
- ``genera``: el generador sembrado (``domain/digital/generador``).
- ``evidencia``: la corrección como ``AttemptEvidence`` de F9, para que ``MasteryService`` la
  aplique con el mismo mecanismo que Circuitos y MathLab. Solo cuentan los veredictos
  decididos: ``correcto`` (acierto) e ``incorrecto``/``incumple`` (fallo). ``ilegible`` y
  ``sin_verificar`` no actualizan nada («sin veredicto, sin masa»). Con pistas, la misma
  política que Circuitos (``tutor.modos.efecto_pista``): nivel 1 conserva el veredicto,
  nivel 2 anula un acierto y nivel 3 anula los dos.
- ``registra_conceptos``: da de alta la asignatura, los temas y los conceptos de
  ``domain/digital/conceptos`` sin pisar lo que ya exista.

- ``siguiente`` / ``corrige_entregado`` / ``siguiente_adaptado`` (con el repositorio de la
  migración 034): no repetir un contenido ya entregado al alumno y elegir plantilla y nivel
  con la regla de ``domain/digital/adaptativo``.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from academic_core.application.correction import AttemptEvidence, ItemEvidence
from academic_core.domain.digital import conceptos as CO
from academic_core.domain.digital import ejercicios as EJ
from academic_core.domain.digital import generador as GEN
from academic_core.errors import ValidationError

ENGINE = "digital-exercises/1"


def _es_seq(crudo) -> bool:
    from academic_core.application import digital_ejercicios_seq as SQ
    return isinstance(crudo, dict) and crudo.get("esquema") == SQ.ESQUEMA


def _corregir(ej, entrega):
    from academic_core.application import digital_ejercicios_seq as SQ
    if isinstance(ej, SQ.EjercicioSeq):
        from academic_core.application.digital_design import DigitalDesign
        if not isinstance(entrega, (str, bytes, DigitalDesign)):
            raise ValidationError("INVALID_EXERCISE: este ejercicio se entrega como circuito")
        return SQ.corregir(ej, entrega)
    return _corregir_comb(ej, entrega)


def _corregir_comb(ej: EJ.Ejercicio, entrega) -> EJ.Correccion:
    """Corrige la entrega: texto (expresión) o el diseño del editor (``DigitalDesign``, su
    JSON o ``(elements, wires)``). Un diseño que no se puede leer o aplanar es ilegible."""
    if ej.entrega == "expresion":
        if not isinstance(entrega, str):
            raise ValidationError("INVALID_EXERCISE: este ejercicio se entrega como expresión")
        return EJ.corregir_expresion(ej, entrega)
    from academic_core.application.digital_design import DigitalDesign
    if isinstance(entrega, tuple) and len(entrega) == 2:
        return EJ.corregir_circuito(ej, *entrega)
    if not isinstance(entrega, (str, bytes, DigitalDesign)):
        raise ValidationError("INVALID_EXERCISE: este ejercicio se entrega como circuito")
    try:
        d = entrega if isinstance(entrega, DigitalDesign) else DigitalDesign.from_json(entrega)
        planos = d.datos_planos()
    except ValidationError as e:
        return EJ.ilegible(ej, str(e))
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        # un JSON con campos que faltan o de otro tipo: ilegible, nunca una excepción
        return EJ.ilegible(ej, f"el diseño no se puede leer ({type(e).__name__})")
    return EJ.corregir_circuito(ej, *planos)


MAX_SEMILLAS = 300


def contenido_de(crudo: dict) -> str:
    """Huella del ejercicio sin id, solución ni fuente: dos semillas que dan la misma
    función (o la misma FSM) con el mismo enunciado son el mismo ejercicio."""
    import json as _json
    base = {k: v for k, v in crudo.items() if k not in ("id", "solucion", "fuente")}
    return hashlib.sha256(_json.dumps(base, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


class DigitalExercisesService:
    def __init__(self, repo=None):
        """``repo``: ``DigitalExercisesRepository`` (entregados e intentos); sin él no hay
        «no repetir» ni siguiente adaptado."""
        self.repo = repo

    def _repo(self, que: str):
        if self.repo is None:
            raise ValidationError(f"{que} necesita el repositorio de ejercicios entregados")
        return self.repo

    @staticmethod
    def _alumno(student_id) -> str:
        if not isinstance(student_id, str) or not student_id.strip():
            raise ValidationError("student_id obligatorio")
        return student_id

    def siguiente(self, student_id: str, plantilla: str, nivel: int = 1,
                  semilla_base=None) -> dict:
        """El primer ejercicio de ``plantilla``/``nivel`` (semillas ``base:0``, ``base:1``…)
        cuyo contenido no se le ha entregado ya a ``student_id``; se registra como
        entregado. Si en ``MAX_SEMILLAS`` no hay ninguno nuevo, error (no se repite)."""
        from datetime import UTC, datetime
        repo = self._repo("siguiente()")
        self._alumno(student_id)
        base = student_id if semilla_base is None else str(semilla_base)
        vistos = repo.contenidos(student_id)
        for k in range(MAX_SEMILLAS):
            semilla = f"{base}:{k}"
            c = self.genera(plantilla, semilla, nivel)
            h = contenido_de(c)
            if h not in vistos:
                repo.registra(student_id, h, plantilla, nivel, semilla,
                              datetime.now(UTC).isoformat())
                return {"ejercicio": c, "contenido": h, "plantilla": plantilla,
                        "nivel": nivel, "semilla": semilla}
        raise ValidationError(f"no quedan ejercicios nuevos de {plantilla} (nivel {nivel}) "
                              f"en {MAX_SEMILLAS} semillas")

    def corrige_entregado(self, student_id: str, crudo: dict, entrega, pista: int = 0) -> dict:
        """Corrige y guarda el intento si el ejercicio se le entregó a ese alumno (si no,
        se rehúsa: no se puede atribuir el intento a una plantilla y un nivel)."""
        from datetime import UTC, datetime
        repo = self._repo("corrige_entregado()")
        self._alumno(student_id)
        if isinstance(pista, bool) or pista not in (0, 1, 2, 3):
            raise ValidationError("pista: 0 (ninguna), 1, 2 o 3")
        h = contenido_de(crudo)
        e = repo.entrega(student_id, h)
        if e is None:
            raise ValidationError("ese ejercicio no consta como entregado a este alumno")
        r = self.corrige(crudo, entrega)
        repo.registra_intento(student_id, h, r["digest"], e["plantilla"], e["nivel"],
                              r["veredicto"], pista, datetime.now(UTC).isoformat())
        return r

    def recomienda(self, student_id: str) -> dict:
        from academic_core.domain.digital.adaptativo import recomienda
        return recomienda(self._repo("recomienda()").intentos(self._alumno(student_id)),
                          [k for k, _ in self.plantillas()])

    def siguiente_adaptado(self, student_id: str, semilla_base=None) -> dict:
        r = self.recomienda(student_id)
        out = self.siguiente(student_id, r["plantilla"], r["nivel"], semilla_base)
        out["motivo"] = r["motivo"]
        return out

    def carga(self, crudo: dict):
        """``digital-exercise/1`` (combinacional) o ``digital-seq-exercise/1``."""
        if _es_seq(crudo):
            from academic_core.application import digital_ejercicios_seq as SQ
            return SQ.cargar(crudo)
        return EJ.cargar(crudo)

    def corrige(self, crudo: dict, entrega) -> dict:
        ej = self.carga(crudo)
        return _corregir(ej, entrega).a_dict()

    def solucion_como_diseno(self, crudo: dict):
        """La solución de un ejercicio de circuito generado, como diseño del editor (con
        los estímulos por defecto en las entradas), para abrirla en el lienzo."""
        from academic_core.application.digital_design import DigitalDesign, default_stim
        if _es_seq(crudo):
            dis = (crudo.get("solucion") or {}).get("diseno")
            if not dis:
                raise ValidationError("INVALID_EXERCISE: el ejercicio no trae un circuito "
                                      "solución")
            return DigitalDesign.from_json(json.dumps(dis))
        sol = (crudo.get("solucion") or {}).get("circuito")
        if not sol:
            raise ValidationError("INVALID_EXERCISE: el ejercicio no trae un circuito solución")
        d = DigitalDesign(f"solucion {crudo.get('id', '')}".strip())
        k = 0
        for eid, e in sol["elements"].items():
            e = dict(e)
            if e["type"] == "INPUT":
                e.update(default_stim(k))
                k += 1
            d.elements[eid] = e
        d.wires = [tuple(w) for w in sol["wires"]]
        return DigitalDesign.from_json(d.to_json())       # revalida como cualquier fichero

    def plantillas(self) -> list[tuple[str, str]]:
        from academic_core.application import digital_ejercicios_seq as SQ
        return list(GEN.PLANTILLAS.items()) + list(SQ.PLANTILLAS.items())

    def genera(self, plantilla: str, semilla, nivel: int = 1) -> dict:
        from academic_core.application import digital_ejercicios_seq as SQ
        if plantilla in SQ.PLANTILLAS:
            return SQ.generar(plantilla, semilla, nivel)
        return GEN.generar(plantilla, semilla, nivel)

    def registra_conceptos(self, academic, personal) -> dict:
        """Idempotente: lo que ya existe conserva su estado. Devuelve cuántos creó."""
        from academic_core.domain import entities as E
        from academic_core.domain.planning import StudyConcept
        creados = {"asignatura": 0, "temas": 0, "conceptos": 0}
        if academic.get_subject(CO.SUBJECT) is None:
            academic.add_subject(E.Subject(CO.SUBJECT, "DD", "Diseño Digital", "DD"))
            creados["asignatura"] = 1
        temas = {t.stable_id for t in academic.topics_of(CO.SUBJECT)}
        existentes = {c.stable_id for c in personal.concepts(CO.SUBJECT)}
        for k, (_b, concepto, tema, nombre) in enumerate(CO.catalogo(), start=1):
            if tema not in temas:
                academic.add_topic(E.Topic(tema, CO.SUBJECT, f"{k:02d}", nombre))
                creados["temas"] += 1
            if concepto not in existentes:
                personal.add_concept(StudyConcept(concepto, CO.SUBJECT, nombre))
                creados["conceptos"] += 1
        return creados

    def evidencia(self, crudo: dict, entrega, *, student_id: str, session_id: str,
                  assessment_id: str, attempt_number: int = 1,
                  conceptos: list | None = None, topic_ref: str = "",
                  pista: int = 0) -> AttemptEvidence:
        """Corrige y empaqueta como evidencia F9 (un ítem). Sin ``conceptos`` se imputa al
        concepto del ``bloque`` del ejercicio; un bloque desconocido no tiene concepto y no
        se inventa ninguno (entonces la maestría no cambia). ``pista``: nivel 0-3 de la
        pista más profunda que se usó (``Correccion.pistas``)."""
        from academic_core.domain.circuits.tutor.modos import efecto_pista
        if isinstance(pista, bool) or pista not in (0, 1, 2, 3):
            raise ValidationError("pista: 0 (ninguna), 1, 2 o 3")
        ej = self.carga(crudo)
        c = _corregir(ej, entrega)
        bloque = crudo.get("bloque")
        if conceptos is None:
            conceptos = [CO.concepto_de(bloque)] if CO.concepto_de(bloque) else []
        if not topic_ref and CO.tema_de(bloque):
            topic_ref = CO.tema_de(bloque)
        if c.veredicto == "correcto":
            verdict, reason = True, "digital:correcto"
        elif c.veredicto in ("incorrecto", "incumple"):
            verdict, reason = False, f"digital:{c.veredicto}"
        else:
            verdict, reason = None, "needs_review"      # ilegible / sin_verificar
        ratio = Decimal(1) if verdict else Decimal(0)
        if pista:
            v2, factor = efecto_pista(pista, verdict)
            if v2 is None and verdict is not None:
                reason = f"hint_level_{pista}"
            verdict, ratio = v2, ratio * factor
        dado = entrega if isinstance(entrega, str) else c.digest
        item = ItemEvidence(
            question_id=f"digital-exercise:{ej.id}", qtype=f"digital-{ej.entrega}",
            content_version=1,
            question_digest=hashlib.sha256(ej.digest.encode()).hexdigest(),
            topic_ref=topic_ref, given_raw=dado, given_normalized=dado.strip() or None,
            is_correct=verdict, ratio=ratio, score=ratio, reason=reason, engine=ENGINE,
            concepts=tuple(conceptos), verified=True,
            provenance={"correccion": c.digest, "veredicto": c.veredicto})
        return AttemptEvidence(
            session_id=session_id, assessment_id=assessment_id, student_id=student_id,
            attempt_number=attempt_number, outcome="scored", total_score=ratio,
            max_possible=Decimal(1), percentage=ratio * 100, passed=bool(verdict),
            items=(item,))


def servicio(db=None) -> DigitalExercisesService:
    """El servicio con el repositorio de entregados e intentos (migración 034) si hay base."""
    if db is None:
        return DigitalExercisesService()
    from academic_core.infrastructure.digital_store import DigitalExercisesRepository
    return DigitalExercisesService(DigitalExercisesRepository(db))
