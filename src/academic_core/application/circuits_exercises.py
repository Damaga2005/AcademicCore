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
from academic_core.domain.circuits.exercises.ejercicio import canonico
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.domain.circuits.exercises import adaptativo as AD
from academic_core.domain.circuits.exercises import conceptos as CO
from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR
from academic_core.domain.circuits.exercises import importa as IM
from academic_core.domain.circuits.exercises import restricciones as RS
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
                      "notas": list(p.notas), "errores": list(p.errores),
                      "contraejemplo": (dict(vars(p.contraejemplo))
                                        if getattr(p, "contraejemplo", None) is not None else None)}
                     for p in c.por_paso],
        "errores_tipicos": list(c.errores_tipicos), "pistas": list(c.pistas),
        "arrastre": c.arrastre, "digest": c.digest, "modo": c.modo,
        "pendiente_revision": list(c.revision),
    }


def _item(ej, paso, objetivo_tipo: str, student_id: str, conceptos: dict, topic_ref: str,
          pista: int = 0):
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
    score = paso.puntos
    if pista:
        # CI-14 (§16.4): una pista penaliza la maestría; ver `tutor.modos.efecto_pista`
        from academic_core.domain.circuits.tutor.modos import efecto_pista
        verdict2, factor = efecto_pista(pista, verdict)
        if verdict2 is None and verdict is not None:
            reason = f"hint_level_{pista}"
        verdict, ratio, score = verdict2, ratio * factor, paso.puntos * factor
    digest = hashlib.sha256(
        f"{ej.digest}/{paso.id}/{paso.esperado}".encode()).hexdigest()
    return ItemEvidence(
        question_id=f"circuits-exercise:{ej.id}:{paso.id}", qtype=objetivo_tipo,
        content_version=1, question_digest=digest, topic_ref=topic_ref,
        given_raw=paso.dado, given_normalized=(paso.dado or "").strip() or None,
        is_correct=verdict, ratio=ratio, score=score, reason=reason, engine=ENGINE,
        concepts=tuple(conceptos.get(paso.id, ())), verified=True)


class CircuitExercisesService:
    def __init__(self, repo=None, answers=None):
        self.repo = repo      # CircuitExercisesRepository o None (sin «no repetir»)
        self.answers = answers  # ErrorNotebookRepository: lo que se contesta, para el cuaderno de errores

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

    def analiza_enunciado(self, texto: str) -> dict:
        """«¿Qué datos y qué se pide?» (§15.7): borrador de un enunciado en texto. No guarda ni
        genera la solución; las unidades de lo que se pide son **sugeridas**."""
        try:
            b = EN.analiza(texto)
        except EN.EnunciadoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"listo": b.listo, "texto": b.texto,
                "datos": [{"nombre": d.nombre, "texto": d.texto, "fragmento": d.fragmento, "fuente": getattr(d, "fuente", "texto")}
                          for d in b.datos],
                "pide": [{"magnitud": p.magnitud, "unidad_sugerida": p.unidad,
                          "fragmento": p.fragmento, "descriptiva": p.descriptiva} for p in b.pide],
                "conflictos": [{"nombre": n, "valores": list(v)} for n, v in b.conflictos],
                "avisos": list(b.avisos)}

    def analiza_pdf_enunciado(self, contenido: bytes) -> dict:
        """Como `analiza_enunciado`, pero desde la capa de texto de un PDF (§15.7)."""
        try:
            b = AR.analiza_pdf(contenido)
        except EN.EnunciadoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"listo": b.listo, "texto": b.texto,
                "datos": [{"nombre": d.nombre, "texto": d.texto, "fragmento": d.fragmento, "fuente": getattr(d, "fuente", "texto")}
                          for d in b.datos],
                "pide": [{"magnitud": p.magnitud, "unidad_sugerida": p.unidad,
                          "fragmento": p.fragmento, "descriptiva": p.descriptiva} for p in b.pide],
                "conflictos": [{"nombre": n, "valores": list(v)} for n, v in b.conflictos],
                "avisos": list(b.avisos)}

    def analiza_imagen_enunciado(self, contenido: bytes) -> dict:
        """Como `analiza_enunciado`, pero desde una imagen con OCR (tesseract si está)."""
        try:
            b = AR.analiza_imagen(contenido)
        except EN.EnunciadoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"listo": b.listo, "texto": b.texto,
                "datos": [{"nombre": d.nombre, "texto": d.texto, "fragmento": d.fragmento, "fuente": getattr(d, "fuente", "texto")}
                          for d in b.datos],
                "pide": [{"magnitud": p.magnitud, "unidad_sugerida": p.unidad,
                          "fragmento": p.fragmento, "descriptiva": p.descriptiva} for p in b.pide],
                "conflictos": [{"nombre": n, "valores": list(v)} for n, v in b.conflictos],
                "avisos": list(b.avisos)}

    def desde_enunciado(self, texto: str, id: str, objetivos: list, datos: dict | None = None,
                        bloque: str | None = None) -> dict:
        """El ejercicio B.2 de un enunciado ya confirmado; los objetivos (con su fórmula o su
        resultado) los trae quien confirma. Devuelve el crudo validado."""
        try:
            return EN.construye(EN.analiza(texto), id, objetivos, datos=datos, bloque=bloque)
        except EN.EnunciadoInvalido as e:
            raise ValidationError(str(e)) from None

    # -- ejercicios propios del alumno (§18.3, migración 032) -------------------
    ORIGENES = ("importado", "enunciado")
    MAX_PROPIO = 4 * 1024 * 1024          # bytes del JSON canónico de un ejercicio

    def _repo_o_error(self):
        if self.repo is None:
            raise ValidationError("guardar ejercicios propios necesita el repositorio")
        return self.repo

    def guarda_propio(self, student_id: str, crudo: dict, origen: str = "importado") -> dict:
        """Guarda un ejercicio creado o importado por el alumno (datos de usuario). Se valida
        antes con el mismo cargador que al abrirlo: lo que se guarda siempre se puede reabrir.
        Devuelve ``{digest, nuevo}``; guardar dos veces el mismo no duplica."""
        repo = self._repo_o_error()
        if origen not in self.ORIGENES:
            raise ValidationError(f"origen desconocido: {str(origen)[:20]!r}")
        ej = self.carga(crudo)
        texto = canonico(crudo)
        if len(texto.encode("utf-8")) > self.MAX_PROPIO:
            raise ValidationError("el ejercicio es demasiado grande para guardarlo (más de 4 MiB)")
        return {"digest": ej.digest,
                "nuevo": repo.guarda_propio(student_id, ej.digest, ej.id, origen, texto)}

    def propios(self, student_id: str) -> list:
        """``[{digest, id, origen, creado, ejercicio}]`` en orden de guardado."""
        import json
        return [{"digest": r["digest"], "id": r["ident"], "origen": r["origen"],
                 "creado": r["creado"], "ejercicio": json.loads(r["crudo"])}
                for r in self._repo_o_error().propios(student_id)]

    def borra_propio(self, student_id: str, digest: str) -> bool:
        return self._repo_o_error().borra_propio(student_id, digest)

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
        r = correccion_a_dict(c)
        self._anota(student_id, ej, respuestas, r, True)
        return r

    def _anota(self, student_id: str, ej, respuestas: dict, r: dict, generado: bool) -> None:
        if self.answers is not None:
            self.answers.record("circuits", student_id, ej.digest, r["digest"], ej.crudo, respuestas, r, generado)

    def corrige_auto(self, student_id: str, crudo: dict, respuestas: dict,
                     modo: str = "estudio") -> dict:
        """Corrige y, si el ejercicio se le entregó a ese alumno, guarda el intento; si es
        importado o ajeno, solo corrige (``registrado`` lo dice). Lo contestado va siempre al
        cuaderno de errores."""
        ej = self.carga(crudo)
        if self.repo is not None and self.repo.entrega(student_id, ej.digest) is not None:
            r = self.corrige_entregado(student_id, crudo, respuestas, modo)
            r["registrado"] = True
        else:
            r = self.corrige(crudo, respuestas, modo)
            self._anota(student_id, ej, respuestas, r, False)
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

    def sesion(self, crudo: dict, modo: str = "estudio", reloj=None):
        """La sesión de un ejercicio en el laboratorio (§15.5): acciones bloqueadas, cronómetro
        y nodo a destacar (``exercises/restricciones.py``). En examen se bloquea siempre lo que
        daría la solución."""
        ej = self.carga(crudo)
        try:
            kw = {"reloj": reloj} if reloj is not None else {}
            return RS.Sesion(dict(ej.crudo.get("restricciones") or {}), modo, **kw)
        except RS.RestriccionInvalida as e:
            raise ValidationError(str(e)) from None

    def abre_ejercicio(self, engineering, project: str, crudo: dict, modo: str = "estudio",
                       reloj=None) -> dict:
        """``abre_en_laboratorio`` + la sesión con sus restricciones. Devuelve ``{circuito,
        sesion}``; aplicar las restricciones a la interfaz es de quien llama."""
        sesion = self.sesion(crudo, modo, reloj)
        nombre = self.abre_en_laboratorio(engineering, project, crudo)
        return {"circuito": nombre, "sesion": sesion}

    def abre_respuesta(self, engineering, project: str, crudo: dict, objetivo: str,
                       respuesta: str, estimulo: str = "1") -> dict:
        """Carga la red que entregó el alumno en un objetivo ``circuito`` como circuito del
        proyecto, con el estímulo indicado (1 V entre la entrada y 0 por defecto; el
        contraejemplo en continua pasa su Vin), y dice qué nodo mirar (el de salida)
        para destacarlo en el lienzo (§15.4.3.4)."""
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
            texto = f"{ej.id} (respuesta)\n{texto}\n{CI.REF_ESTIMULO} {o.entrada} 0 {estimulo}\n"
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
    def registra_conceptos(self, academic, personal) -> dict:
        """Da de alta, **sin pisar lo existente**, la asignatura, los temas y los conceptos de
        los bloques (``exercises/conceptos.py``) para que ``MasteryService`` los conozca.
        Idempotente: un concepto que ya existe conserva su estado. Devuelve cuántos creó."""
        from academic_core.domain import entities as E
        from academic_core.domain.planning import StudyConcept
        creados = {"asignatura": 0, "temas": 0, "conceptos": 0}
        if academic.get_subject(CO.SUBJECT) is None:
            academic.add_subject(E.Subject(CO.SUBJECT, "CI", "Circuitos", "CI"))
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

    def evidencia(self, crudo: dict, respuestas: dict, *, student_id: str, session_id: str,
                  assessment_id: str, attempt_number: int = 1, conceptos: dict | None = None,
                  topic_ref: str = "", modo: str = "estudio",
                  pistas: dict | None = None) -> AttemptEvidence:
        """Corrige y empaqueta como evidencia F9. ``conceptos``: {id de objetivo: [refs]}.

        Sin ``conceptos`` (y sin ``topic_ref``) se imputa al concepto y al tema del **bloque** del
        ejercicio (``exercises/conceptos.py``); un bloque que no está en el catálogo no tiene
        concepto y no se inventa ninguno. Las ``conceptos`` explícitas mandan siempre.

        ``pistas``: ``{objetivo: nivel 1-3}`` de la pista más profunda usada en cada objetivo
        (CI-14); penaliza según ``tutor.modos.efecto_pista`` (nivel 3: ni acierto ni fallo cuentan)."""
        if modo not in MODOS:
            raise ValidationError(f"modo desconocido {modo!r}")
        ej = self.carga(crudo)
        bloque = ej.crudo.get("bloque")
        if conceptos is None and CO.concepto_de(bloque):
            conceptos = {o.id: [CO.concepto_de(bloque)] for o in ej.objetivos}
        if not topic_ref and CO.tema_de(bloque):
            topic_ref = CO.tema_de(bloque)
        try:
            c = corrige(ej, respuestas, modo=modo)
        except RespuestasInvalidas as e:
            raise ValidationError(str(e)) from None
        tipos = {o.id: getattr(o, "tipo", "numerico") for o in ej.objetivos}
        pistas = pistas or {}
        malas = [k for k, v in pistas.items() if k not in tipos or isinstance(v, bool)
                 or not isinstance(v, int) or v not in (0, 1, 2, 3)]
        if malas:
            raise ValidationError(f"pistas: objetivos o niveles no válidos {malas}")
        items = tuple(_item(ej, p, tipos[p.id], student_id, conceptos or {}, topic_ref,
                            pistas.get(p.id, 0)) for p in c.por_paso)
        pct = (c.puntos / c.total * 100) if c.total else Decimal(0)
        return AttemptEvidence(
            session_id=session_id, assessment_id=assessment_id, student_id=student_id,
            attempt_number=attempt_number, outcome="scored", total_score=c.puntos,
            max_possible=c.total, percentage=pct, passed=bool(pct >= 50), items=items)
