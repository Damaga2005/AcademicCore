# SPDX-License-Identifier: MIT
"""CI-13 ola 7: servicio de ejercicios de circuitos (§15.3, §15.4.5, §15.6).

Une, sin lógica de corrección propia, lo que ya hay en el dominio:

- ``corrige``: ejercicio B.2 + respuestas → la salida de §15.4.5 como diccionario
  serializable (decimales como texto). Determinista; el modelo de lenguaje no
  interviene.
- ``genera`` / ``siguiente``: el generador sembrado de ``exercises/templates``;
  ``siguiente`` no repite lo ya entregado al alumno (§15.3.6) y lo registra.
- ``evidencia``: la corrección como ``AttemptEvidence`` de F9 para que
  ``MasteryService`` la consuma con el mismo mecanismo que MathLab (§15.6). Solo
  un paso **decidido** (todos los puntos o ninguno) cuenta; un paso parcial,
  sin verificar o sin respuesta no actualiza la maestría («sin veredicto, sin
  masa»). Los conceptos los pone quien llama: si no hay, no se inventa ninguno
  y ese paso no actualiza nada.

No hace: adaptar el siguiente ejercicio a los fallos recientes (§15.3.5), abrir
el ejercicio en el laboratorio (§15.5) ni importar enunciados (§15.7).
"""

from __future__ import annotations

import hashlib
from decimal import Decimal

from academic_core.application.correction import AttemptEvidence, ItemEvidence
from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.domain.circuits.exercises import adaptativo as AD
from academic_core.domain.circuits.exercises import importa as IM
from academic_core.domain.circuits.exercises import pistas as PI
from academic_core.domain.circuits.exercises.corrector import (
    MODOS, Correccion, RespuestasInvalidas,
)
from academic_core.errors import ValidationError

ENGINE = "circuits-exercises/1"
_ESTADOS_NEGATIVOS = ("incorrecto", "dimension", "ilegible", "cifras")


def _dec(x) -> str:
    return format(Decimal(x), "f")


def correccion_a_dict(c: Correccion) -> dict:
    """§15.4.5: veredicto, puntos, por_paso, errores_tipicos, pistas, arrastre, digest."""
    return {
        "veredicto": c.veredicto,
        "puntos": _dec(c.puntos), "total": _dec(c.total),
        "por_paso": [{"id": p.id, "magnitud": p.magnitud, "esperado": p.esperado,
                      "dado": p.dado, "ok": p.ok, "estado": p.estado,
                      "puntos": _dec(p.puntos), "maximo": _dec(p.maximo),
                      "notas": list(p.notas), "errores": list(p.errores)}
                     for p in c.por_paso],
        "errores_tipicos": list(c.errores_tipicos), "pistas": list(c.pistas),
        "arrastre": c.arrastre, "digest": c.digest, "modo": c.modo,
        "pendiente_revision": list(c.revision),
    }


def _item(ej, paso, objetivo_tipo: str, student_id: str, conceptos: dict, topic_ref: str):
    ratio = (paso.puntos / paso.maximo) if paso.maximo else Decimal(0)
    if paso.estado == "sin_respuesta":
        verdict, reason = None, "omitted"
    elif paso.estado == "no_verificado":
        verdict, reason = None, "needs_review"
    elif ratio == 1:
        verdict, reason = True, f"circuits:{paso.estado}"
    elif ratio == 0 and paso.estado in _ESTADOS_NEGATIVOS:
        verdict, reason = False, f"circuits:{paso.estado}"
    else:
        verdict, reason = None, "needs_review"        # parcial: no hay veredicto binario
    digest = hashlib.sha256(
        f"{ej.digest}/{paso.id}/{paso.esperado}".encode()).hexdigest()
    return ItemEvidence(
        question_id=f"circuits-exercise:{ej.id}:{paso.id}", qtype=objetivo_tipo,
        content_version=1, question_digest=digest, topic_ref=topic_ref,
        given_raw=paso.dado, given_normalized=(paso.dado or "").strip() or None,
        is_correct=verdict, ratio=ratio, score=paso.puntos, reason=reason, engine=ENGINE,
        concepts=tuple(conceptos.get(paso.id, ())), verified=True)


class CircuitExercisesService:
    def __init__(self, repo=None):
        self.repo = repo      # CircuitExercisesRepository o None (sin «no repetir»)

    # -- carga y corrección --------------------------------------------------
    def carga(self, crudo: dict):
        try:
            return carga(crudo)
        except EjercicioInvalido as e:
            raise ValidationError(f"ejercicio inválido: {e}") from None

    def corrige(self, crudo: dict, respuestas: dict, modo: str = "estudio") -> dict:
        ej = self.carga(crudo)
        try:
            return correccion_a_dict(corrige(ej, respuestas, modo=modo))
        except RespuestasInvalidas as e:
            raise ValidationError(str(e)) from None

    def pista(self, crudo: dict, objetivo: str, nivel: int, modo: str = "estudio") -> str:
        """Pista graduada (1 método, 2 valor, 3 solución); sin pistas en modo examen."""
        ej = self.carga(crudo)
        try:
            return PI.pista(ej, objetivo, nivel, modo)
        except PI.PistaDenegada as e:
            raise ValidationError(str(e)) from None

    def importa(self, texto: str) -> list:
        """Importa un ejercicio o un conjunto B.2 (JSON); todo o nada. Devuelve
        ``[{id, digest, objetivos, puntos}]``. No guarda nada: guardar es del llamador."""
        try:
            imp = IM.importa_json(texto)
        except IM.ImportacionInvalida as e:
            raise ValidationError(str(e)) from None
        return [{"id": e.id, "digest": e.digest, "objetivos": [o.id for o in e.objetivos],
                 "puntos": _dec(e.puntos), "ejercicio": c}
                for e, c in zip(imp.ejercicios, imp.crudos)]

    # -- generación ----------------------------------------------------------
    def plantillas(self) -> list:
        return [{"id": p.id, "version": p.version, "trampas": list(p.trampas),
                 "parametros": p.parametros, "niveles": list(TP.NIVELES)}
                for p in sorted(TP.PLANTILLAS.values(), key=lambda p: p.id)]

    def genera(self, plantilla: str, semilla, nivel: int = 1, trampas=()) -> dict:
        try:
            g = TP.genera(plantilla, semilla, nivel, tuple(trampas))
        except TP.GeneradorError as e:
            raise ValidationError(str(e)) from None
        return {"ejercicio": g.crudo, "digest": g.digest, "plantilla": g.plantilla,
                "version": g.version, "semilla": g.semilla, "nivel": g.nivel,
                "trampas": list(g.trampas)}

    def siguiente(self, student_id: str, plantilla: str, nivel: int = 1, trampas=(),
                  semilla_base=None) -> dict:
        """El próximo ejercicio de ``plantilla`` que ``student_id`` no ha recibido; se
        registra como entregado. Sin repositorio no se puede garantizar «no repetir»."""
        if self.repo is None:
            raise ValidationError("siguiente() necesita el repositorio de entregados")
        if not isinstance(student_id, str) or not student_id.strip():
            raise ValidationError("student_id obligatorio")
        base = student_id if semilla_base is None else semilla_base
        entregados = self.repo.digests(student_id, plantilla)
        try:
            g = TP.genera_nuevo(plantilla, base, entregados, nivel, tuple(trampas))
        except TP.GeneradorError as e:
            raise ValidationError(str(e)) from None
        self.repo.registra(student_id, g.digest, g.plantilla, g.version, g.semilla,
                           g.nivel, g.trampas)
        return {"ejercicio": g.crudo, "digest": g.digest, "plantilla": g.plantilla,
                "version": g.version, "semilla": g.semilla, "nivel": g.nivel,
                "trampas": list(g.trampas)}

    # -- intentos y siguiente adaptado (§15.3.5) --------------------------------
    def corrige_entregado(self, student_id: str, crudo: dict, respuestas: dict,
                          modo: str = "estudio") -> dict:
        """Corrige un ejercicio **entregado a ese alumno** y guarda el intento. Un ejercicio
        que no se le entregó (otro digest) se rehúsa: no se puede atribuir un intento
        a una plantilla que no consta."""
        if self.repo is None:
            raise ValidationError("corrige_entregado() necesita el repositorio")
        ej = self.carga(crudo)
        entrega = self.repo.entrega(student_id, ej.digest)
        if entrega is None:
            raise ValidationError("ese ejercicio no consta como entregado a este alumno")
        try:
            c = corrige(ej, respuestas, modo=modo)
        except RespuestasInvalidas as e:
            raise ValidationError(str(e)) from None
        errores = sorted({e for p in c.por_paso for e in p.errores})
        fallados = [p.id for p in c.por_paso if p.puntos < p.maximo]
        self.repo.registra_intento(student_id, ej.digest, c.digest, entrega["plantilla"],
                                   entrega["nivel"], c.veredicto, str(c.puntos), str(c.total),
                                   errores, fallados)
        return correccion_a_dict(c)

    def corrige_auto(self, student_id: str, crudo: dict, respuestas: dict,
                     modo: str = "estudio") -> dict:
        """Corrige y, si el ejercicio se le entregó a ese alumno, guarda el intento; si es
        importado o ajeno, solo corrige (``registrado`` lo dice)."""
        ej = self.carga(crudo)
        if self.repo is not None and self.repo.entrega(student_id, ej.digest) is not None:
            r = self.corrige_entregado(student_id, crudo, respuestas, modo)
            r["registrado"] = True
        else:
            r = self.corrige(crudo, respuestas, modo)
            r["registrado"] = False
        return r

    def descripcion(self, crudo: dict) -> dict:
        """Lo que la interfaz enseña: enunciado, datos y los objetivos con su tipo."""
        ej = self.carga(crudo)
        return {"id": ej.id, "enunciado": ej.enunciado,
                "datos": {k: q.format() for k, q in ej.datos.items()},
                "objetivos": [{"id": o.id, "tipo": getattr(o, "tipo", "numerico"),
                               "magnitud": getattr(o, "magnitud", ""),
                               "unidad": getattr(o, "unidad", ""), "puntos": _dec(o.puntos)}
                              for o in ej.objetivos],
                "digest": ej.digest}

    # -- abrir en el laboratorio (§15.5) y cargar la respuesta (§15.4.3.4) -----
    def abre_en_laboratorio(self, engineering, project: str, crudo: dict) -> str:
        """Guarda el circuito adjunto del ejercicio como circuito nuevo del proyecto y devuelve
        su nombre. Sin ``esquema`` se rehúsa. No oculta la solución ni bloquea «resolver»: las
        herramientas restringidas de §15.5 **no** están hechas."""
        ej = self.carga(crudo)
        esquema = ej.crudo.get("esquema")
        if esquema is None:
            raise ValidationError("este ejercicio no trae circuito adjunto")
        return self._guarda(engineering, project, esquema, f"{ej.id}")

    def abre_respuesta(self, engineering, project: str, crudo: dict, objetivo: str,
                       respuesta: str) -> dict:
        """Carga la red que entregó el alumno en un objetivo ``circuito`` como circuito del
        proyecto, con el estímulo del corrector (1 V entre la entrada y 0), y dice qué nudo mirar
        (el de salida). **No** lo destaca en el lienzo."""
        ej = self.carga(crudo)
        try:
            o = ej.objetivo(objetivo)
        except KeyError:
            raise ValidationError(f"objetivo {objetivo!r} desconocido") from None
        if getattr(o, "tipo", "") != "circuito":
            raise ValidationError("solo los objetivos de tipo circuito tienen una red que cargar")
        from academic_core.domain.circuits.exercises import circuito as CI
        try:
            CI.lee_red(respuesta, o.entrada, o.salida, o.entradas is not None)
        except CI.RespuestaIlegible as e:
            raise ValidationError(f"la respuesta no se puede cargar: {e}") from None
        texto = respuesta.strip()
        if not texto.startswith("{"):
            texto = f"{ej.id} (respuesta)\n{texto}\n{CI.REF_ESTIMULO} {o.entrada} 0 1\n"
        nombre = self._guarda(engineering, project, texto, f"{ej.id} (respuesta)")
        return {"circuito": nombre, "nudo": o.salida, "entrada": o.entrada}

    def _guarda(self, engineering, project: str, texto: str, nombre: str) -> str:
        try:
            if texto.lstrip().startswith("{"):
                from academic_core.domain.circuits.circuits.schematic import SchematicDoc
                c = SchematicDoc.from_json(texto).to_circuit()
                existentes = set(engineering.repo.circuits_of(project))
                base, n = nombre, 2
                while base in existentes:
                    base, n = f"{nombre} ({n})", n + 1
                c.name = base
                engineering.save_circuit(project, c, notes="Ejercicio de circuitos")
                return base
            nombre_final, _inf = engineering.importar_spice(project, texto, nombre)
            return nombre_final
        except ValueError as e:
            raise ValidationError(str(e)) from None

    def recomienda(self, student_id: str) -> dict:
        if self.repo is None:
            raise ValidationError("recomienda() necesita el repositorio")
        return AD.recomienda(self.repo.intentos(student_id), TP.PLANTILLAS)

    def siguiente_adaptado(self, student_id: str, semilla_base=None) -> dict:
        r = self.recomienda(student_id)
        out = self.siguiente(student_id, r["plantilla"], r["nivel"], r["trampas"], semilla_base)
        out["motivo"] = r["motivo"]
        return out

    # -- maestría ------------------------------------------------------------
    def evidencia(self, crudo: dict, respuestas: dict, *, student_id: str, session_id: str,
                  assessment_id: str, attempt_number: int = 1, conceptos: dict | None = None,
                  topic_ref: str = "", modo: str = "estudio") -> AttemptEvidence:
        """Corrige y empaqueta como evidencia F9. ``conceptos``: {id de objetivo: [refs]}."""
        if modo not in MODOS:
            raise ValidationError(f"modo desconocido {modo!r}")
        ej = self.carga(crudo)
        try:
            c = corrige(ej, respuestas, modo=modo)
        except RespuestasInvalidas as e:
            raise ValidationError(str(e)) from None
        tipos = {o.id: getattr(o, "tipo", "numerico") for o in ej.objetivos}
        items = tuple(_item(ej, p, tipos[p.id], student_id, conceptos or {}, topic_ref)
                      for p in c.por_paso)
        pct = (c.puntos / c.total * 100) if c.total else Decimal(0)
        return AttemptEvidence(
            session_id=session_id, assessment_id=assessment_id, student_id=student_id,
            attempt_number=attempt_number, outcome="scored", total_score=c.puntos,
            max_possible=c.total, percentage=pct, passed=bool(pct >= 50), items=items)
