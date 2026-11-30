# SPDX-License-Identifier: MIT
"""CI-14: servicio de explicación y tutor de Circuitos (§16).

Orquesta, sin lógica propia de cálculo, lo que hay en ``domain/circuits/tutor/``:

- ``explica``: una resolución del laboratorio (``InformeDC``, ``Resultado`` de una calculadora o
  ``ExecutionTrace`` E0) → explicación en uno de los cinco niveles, con sello, hipótesis y
  verificador de cifras. El nivel se elige por pregunta y **se recuerda por usuario** (migración 029).
- ``pregunta``: las preguntas frecuentes de §16.8 con plantilla trazable; lo que no encaja se
  contesta con el LLM **restringido a la traza** (solo si hay proveedor y su texto pasa el
  verificador) o con «no puedo responder con la información de esta resolución». **Por defecto no
  hay LLM** (``NullProvider``).
- los modos didácticos (§16.4) y el cuaderno (§16.7): guardar, listar, cargar y exportar.

El tutor **no calcula, no califica y no elige método** (§16.5): reformula y ordena lo que la traza
dijo. El modelo de lenguaje, si lo hay, solo recibe la traza serializada (sin datos del alumno).
"""

from __future__ import annotations

import json

from academic_core.application.circuits_tutor_e0 import desde_e0
from academic_core.domain.circuits.tutor import cifras as CF
from academic_core.domain.circuits.tutor import cuaderno as CU
from academic_core.domain.circuits.tutor import explicable as XP
from academic_core.domain.circuits.tutor import faq as FQ
from academic_core.domain.circuits.tutor import honestidad as HO
from academic_core.domain.circuits.tutor import modos as MO
from academic_core.domain.circuits.tutor import niveles as NV
from academic_core.errors import ValidationError
from academic_core.infrastructure.llm import LLMRequest, NullProvider

POLITICA_LLM = (
    "Reformulas una explicación de circuitos a partir de la traza que se te da. No calculas, no "
    "corriges, no eliges método y no das la solución de un ejercicio. Usa SOLO las cifras, las "
    "unidades y los nombres de componente que aparecen en el contexto; si algo no está, no lo "
    "digas. Responde en español con un objeto JSON {\"texto\": \"…\"} y nada más.")
POLITICA_ENUNCIADO = (
    "Redactas de otra forma el enunciado de un ejercicio de circuitos. Usa EXACTAMENTE los datos que "
    "se te dan (mismo número y misma unidad o la misma cantidad con otro prefijo), todos ellos, y "
    "ningún número más. No resuelvas nada ni des resultados. Responde en español con un objeto JSON "
    "{\"texto\": \"…\"} y nada más.")
POLITICA_TEORIA = (
    "Explicas un concepto de teoría de circuitos o electrónica a un estudiante universitario, de forma breve y "
    "correcta: definición, la fórmula principal con el significado de cada símbolo y cuándo vale. No resuelvas "
    "ejercicios con números concretos ni inventes datos. Si no sabes la respuesta, dilo. Responde en español con un "
    "objeto JSON {\"texto\": \"…\"} y nada más.")
ESQUEMA_TEXTO = "circuits-tutor-texto/1"
MAX_CONTEXTO_LLM = 7500


def texto_del_modelo(raw: str) -> str | None:
    """El texto de la respuesta del modelo. ``OllamaProvider`` le pide un objeto JSON: se acepta
    ``{"texto": "…"}``; un texto plano (otros proveedores) se toma tal cual; cualquier otro JSON
    (otra clave, una lista, un número) se descarta (``None``)."""
    t = (raw or "").strip()
    if t.startswith("```"):
        t = t.strip("`").removeprefix("json").strip()
    if not t:
        return None
    if t[:1] in "{[\"" or t[:1].isdigit():
        try:
            d = json.loads(t)
        except ValueError:
            return t if t[:1] not in "{[" else None
        if isinstance(d, dict) and isinstance(d.get("texto"), str) and d["texto"].strip():
            return d["texto"].strip()
        return None
    return t


def _a_dict(ex: NV.Explicacion) -> dict:
    return {"nivel": ex.nivel, "texto": ex.texto, "verificado_cifras": ex.verificado_cifras,
            "motivo": ex.motivo, "crudo": ex.crudo, "sello": ex.sello,
            "hipotesis": [{"texto": t, "estado": e} for t, e in ex.hipotesis], "digest": ex.digest,
            "pasos": list(ex.pasos_referidos)}


def _cuaderno_a_dict(c: CU.Cuaderno) -> dict:
    return {"titulo": c.titulo, "enunciado": c.enunciado, "esquema": c.esquema, "nivel": c.nivel,
            "explicacion": c.explicacion, "sello": c.sello, "resultados": [list(x) for x in c.resultados],
            "hipotesis": [list(x) for x in c.hipotesis], "convenciones": [list(x) for x in c.convenciones],
            "notas": c.notas, "digest_traza": c.digest_traza, "verificado_cifras": c.verificado_cifras,
            "diferencias": list(c.diferencias)}


def _cuaderno_de_dict(d: dict) -> CU.Cuaderno:
    return CU.Cuaderno(d["titulo"], d["enunciado"], d["esquema"], d["nivel"], d["explicacion"], d["sello"],
                       tuple(tuple(x) for x in d["resultados"]), tuple(tuple(x) for x in d["hipotesis"]),
                       tuple((k, v, bool(g)) for k, v, g in d["convenciones"]), d["notas"],
                       d["digest_traza"], bool(d["verificado_cifras"]), tuple(d.get("diferencias", ())))


class CircuitTutorService:
    def __init__(self, repo=None, proveedor=None, proveedor_vision=None):
        self.repo = repo
        self.proveedor = proveedor or NullProvider()
        #: modelo con visión para leer el circuito de una figura (``AIConfig.vision_model``); None = sin visión
        self.proveedor_vision = proveedor_vision

    # -- el circuito a partir de la figura del ejercicio (2026-11-30) ------------------------------
    def detectar_circuito(self, imagen: bytes, enunciado: str = "") -> dict:
        """Figura del ejercicio (PNG/JPEG) → netlist SPICE **borrador** para revisar.

        El modelo con visión solo transcribe el dibujo; no resuelve. La netlist se comprueba con el
        importador SPICE del laboratorio y se compara con los datos del enunciado (``revisa_netlist``).
        Devuelve ``{"disponible", "netlist", "dudas", "avisos", "componentes", "nodos", "valida"}``.
        ``valida`` solo significa que la netlist es sintácticamente importable y coherente con el
        enunciado, **no** que sea el circuito del dibujo: eso lo confirma el alumno."""
        from academic_core.domain.circuits.circuits.figura import POLITICA_FIGURA, lee_respuesta, revisa_netlist
        if not isinstance(imagen, (bytes, bytearray)) or not imagen:
            raise ValidationError("imagen: se esperan los bytes de una imagen PNG o JPEG")
        if self.proveedor_vision is None or not self.proveedor_vision.metadata().available:
            return {"disponible": False, "netlist": "", "dudas": [], "componentes": [], "nodos": [],
                    "valida": False,
                    "avisos": ["No hay un modelo con visión configurado (ajuste ai.vision_model o la variable "
                               "ACORE_VISION_MODEL, p. ej. «qwen2.5vl» en Ollama). Escribe la netlist a mano."]}
        try:
            req = LLMRequest(POLITICA_FIGURA, (enunciado or "")[:MAX_CONTEXTO_LLM],
                             "Transcribe el circuito de la figura a netlist SPICE.", "circuits-figura-netlist/1",
                             max_tokens=1500, timeout_s=180.0, images=(bytes(imagen),))
        except ValueError as e:
            raise ValidationError(f"imagen: {e}") from None
        raw = self.proveedor_vision.generate(req)
        if not raw.available:
            return {"disponible": False, "netlist": "", "dudas": [], "componentes": [], "nodos": [],
                    "valida": False, "avisos": [f"El modelo con visión no respondió ({raw.error_code})."]}
        netlist, dudas = lee_respuesta(raw.raw_text)
        r = revisa_netlist(netlist, enunciado)
        r.update({"disponible": True, "netlist": netlist, "dudas": dudas})
        return r

    # -- de la traza a lo explicable ---------------------------------------------------------
    def explicable(self, fuente) -> XP.Explicable:
        """``InformeDC``, ``Resultado`` o ``ExecutionTrace`` → ``Explicable``."""
        try:
            if isinstance(fuente, XP.Explicable):
                return fuente
            nombre = type(fuente).__name__
            if nombre == "InformeDC":
                return XP.desde_informe_dc(fuente)
            if nombre == "Resultado":
                return XP.desde_resultado(fuente)
            if nombre == "ExecutionTrace":
                return desde_e0(fuente)
            if nombre == "InformeFasorial":
                return XP.desde_fasorial(fuente)
        except XP.ExplicableInvalido as e:
            raise ValidationError(str(e)) from None
        raise ValidationError(f"no sé explicar un {type(fuente).__name__}: se espera InformeDC, "
                              "InformeFasorial, Resultado o ExecutionTrace")

    def resuelve_dc(self, circuito, objetivo: str = "DC_OP", metodo: str | None = None):
        """La resolución DC del laboratorio (§4.2) de un ``Circuit`` o de un netlist en texto."""
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        try:
            if isinstance(circuito, str):
                from academic_core.domain.circuits.circuits.spice import parse_spice
                circuito, _inf = parse_spice(circuito)
            return resolver_dc(circuito, objetivo, None, metodo)
        except (EntradaInvalida, ValueError, KeyError) as e:
            raise ValidationError(f"no se pudo resolver el circuito: {e}") from None
        except Exception as e:  # noqa: BLE001 - los errores del motor (singular, no soportado) se muestran
            if type(e).__module__.startswith("academic_core"):
                raise ValidationError(f"el motor no resuelve este circuito: {e}") from None
            raise

    # -- niveles ----------------------------------------------------------------------------
    def nivel_de(self, student_id: str, pregunta: str | None = None) -> str:
        """El nivel de ``pregunta`` si lo hay, si no el del usuario, si no ``pasos``."""
        if self.repo is not None and student_id:
            for clave in ((pregunta,) if pregunta else ()) + ("",):
                n = self.repo.nivel(student_id, clave)
                if n in NV.NIVELES:
                    return n
        return NV.NIVEL_POR_DEFECTO

    def fija_nivel(self, student_id: str, nivel: str, pregunta: str | None = None) -> None:
        if self.repo is None:
            raise ValidationError("fija_nivel() necesita el repositorio")
        if not isinstance(student_id, str) or not student_id.strip():
            raise ValidationError("student_id obligatorio")
        try:
            NV.valida_nivel(nivel)
        except NV.NivelDesconocido as e:
            raise ValidationError(str(e)) from None
        self.repo.fija_nivel(student_id, nivel, pregunta or "")

    # -- explicar ---------------------------------------------------------------------------
    def explica(self, fuente, nivel: str | None = None, student_id: str | None = None,
                pregunta: str | None = None, certificado: bool = False) -> dict:
        e = self.explicable(fuente)
        n = nivel or self.nivel_de(student_id or "", pregunta)
        try:
            ex = NV.explica(e, n, certificado)
        except NV.NivelDesconocido as err:
            raise ValidationError(str(err)) from None
        out = _a_dict(ex)
        lm = HO.limite_de_modelo(e)
        out["limite_de_modelo"] = {"depende": lm.depende_de_modelo, "motivos": list(lm.motivos),
                                   "ofrece_simulacion": lm.ofrece_simulacion, "texto": lm.texto}
        out["verificada_por_el_motor"] = e.verificada
        return out

    def explica_dc(self, circuito, nivel: str | None = None, student_id: str | None = None,
                   pregunta: str | None = None, objetivo: str = "DC_OP") -> dict:
        return self.explica(self.resuelve_dc(circuito, objetivo), nivel, student_id, pregunta)

    # -- preguntas (§16.8) y LLM restringido (§16.5) -------------------------------------------
    def pregunta(self, fuente, texto: str) -> dict:
        e = self.explicable(fuente)
        r = FQ.responde(e, texto)
        if r is not None:
            return {"origen": "plantilla", "tipo": r.tipo, "texto": r.texto, "paso": r.paso,
                    "hipotesis": r.hipotesis, "verificada": True,
                    "parametros": [list(p) for p in r.parametros]}
        llm = self._llm(e, texto)
        if llm is not None:
            return llm
        return {"origen": "ninguno", "tipo": None, "texto": FQ.SIN_RESPUESTA, "paso": None,
                "hipotesis": None, "verificada": True, "parametros": []}

    def _llm(self, e: XP.Explicable, pregunta: str):
        """Respuesta del modelo **restringido a la traza**; ``None`` si no hay proveedor, si el
        contexto no cabe o si el texto no pasa el verificador (entonces no se muestra)."""
        if not self.proveedor.metadata().available or not isinstance(pregunta, str) or len(pregunta) > 500:
            return None
        ctx = json.dumps({"titulo": e.titulo, "metodo": e.metodo,
                          "pasos": [{"n": p.n, "regla": p.regla, "antes": p.antes, "despues": p.despues,
                                     "con": p.sustitucion, "porque": p.motivo} for p in e.pasos],
                          "resultados": [{"nombre": r.nombre, "valor": r.mostrar} for r in e.resultados],
                          "hipotesis": [{"texto": t, "estado": s} for t, s in e.hipotesis]},
                         ensure_ascii=False)
        if len(ctx) > MAX_CONTEXTO_LLM:
            return None
        raw = self.proveedor.generate(LLMRequest(POLITICA_LLM, ctx, f"Pregunta del alumno: {pregunta}",
                                                 ESQUEMA_TEXTO))
        if not raw.available or not raw.raw_text.strip():
            return None
        texto = texto_del_modelo(raw.raw_text)
        if texto is None:
            return {"origen": "llm-descartado", "tipo": None, "verificada": False,
                    "texto": ("⚠ no verificada: la respuesta del modelo no tiene el formato pedido. "
                              + FQ.SIN_RESPUESTA), "paso": None, "hipotesis": None, "parametros": []}
        c = e.contexto()
        c.anade_texto(pregunta)            # lo que el alumno escribió también es contexto
        v = CF.verifica(texto, c)
        if not v.ok or HO.afirmaciones_no_certificadas(texto, False, c.nombres):
            return {"origen": "llm-descartado", "tipo": None, "verificada": False,
                    "texto": ("⚠ no verificada: la respuesta del modelo se descartó "
                              f"({v.motivo or 'afirma «óptimo/mínimo» sin certificación'}). "
                              + FQ.SIN_RESPUESTA),
                    "paso": None, "hipotesis": None, "parametros": []}
        return {"origen": "llm", "tipo": None, "verificada": True, "texto": texto,
                "paso": None, "hipotesis": None, "parametros": []}

    # -- teoría: primero el laboratorio; fuera de él, el modelo marcado como no verificado (2026-11-30) --
    def teoria(self, tema: str, maximo: int = 6) -> dict:
        """``{"origen": "laboratorio"|"llm"|"ninguno", "verificada": bool, "texto": …}``.

        Busca en la teoría del laboratorio (``circuits.resolutor.teoria``: métodos, temas, catálogo de ecuaciones,
        fichas de calculadoras). Si no encuentra nada y hay un modelo de lenguaje configurado, responde el modelo
        con una política de solo-teoría y la respuesta va marcada como **no verificada por el motor**."""
        from academic_core.domain.circuits.circuits import resolutor as R
        if not isinstance(tema, str) or not tema.strip() or len(tema) > 500:
            raise ValidationError("tema: texto de 1 a 500 caracteres")
        try:
            entradas = R.teoria(tema, maximo)
        except Exception:  # noqa: BLE001 — una consulta sin palabras clave no es un error del alumno
            entradas = []
        if entradas:
            return {"origen": "laboratorio", "verificada": True, "texto": R.teoria_texto(tema, maximo)}
        if self.proveedor.metadata().available:
            raw = self.proveedor.generate(LLMRequest(POLITICA_TEORIA, "", f"Pregunta del alumno: {tema}", ESQUEMA_TEXTO))
            texto = texto_del_modelo(raw.raw_text) if raw.available else None
            if texto:
                return {"origen": "llm", "verificada": False,
                        "texto": "⚠ Respuesta del modelo de lenguaje, NO verificada por el motor del laboratorio:\n" + texto}
        return {"origen": "ninguno", "verificada": True,
                "texto": f"El laboratorio no tiene teoría sobre «{tema}» y no hay un modelo de lenguaje configurado."}

    # -- variantes de enunciado (§16.5) --------------------------------------------------------
    def variante_enunciado(self, enunciado: str, datos: dict) -> dict:
        """Otra redacción del enunciado con **los mismos datos** (los pone el motor, p. ej. el
        generador de CI-13). El modelo solo redacta; ``enunciados.revisa`` exige que cada número
        sea un dato exacto y que estén todos. Sin modelo, o si la redacción no pasa, se devuelve
        la plantilla determinista con ``origen = "plantilla"`` y el motivo."""
        from academic_core.domain.circuits.tutor import enunciados as EN
        if not isinstance(enunciado, str) or not enunciado.strip() or len(enunciado) > EN.MAX_TEXTO:
            raise ValidationError(f"enunciado: texto de 1 a {EN.MAX_TEXTO} caracteres")
        try:
            EN.normaliza_datos(datos)
        except EN.EnunciadoInvalido as e:
            raise ValidationError(str(e)) from None
        base = EN.plantilla(enunciado, datos)
        if not self.proveedor.metadata().available:
            return {"origen": "plantilla", "texto": base, "motivo": "sin modelo de lenguaje"}
        ctx = json.dumps({"enunciado": enunciado, "datos": {str(k): str(v) for k, v in datos.items()}},
                         ensure_ascii=False)
        if len(ctx) > MAX_CONTEXTO_LLM:
            return {"origen": "plantilla", "texto": base, "motivo": "el enunciado no cabe en el contexto"}
        raw = self.proveedor.generate(LLMRequest(POLITICA_ENUNCIADO, ctx, "Redacta una variante.",
                                                 ESQUEMA_TEXTO))
        texto = texto_del_modelo(raw.raw_text) if raw.available else None
        if texto is None:
            return {"origen": "plantilla", "texto": base,
                    "motivo": raw.error_code or "respuesta sin el formato pedido"}
        r = EN.revisa(texto, enunciado, datos)
        if not r.ok:
            return {"origen": "plantilla", "texto": base, "motivo": f"variante descartada: {r.motivo}"}
        return {"origen": "llm", "texto": texto, "motivo": ""}

    # -- modos didácticos (§16.4) ------------------------------------------------------------
    def sesion_estudio(self, fuente, limite: int = 8) -> MO.SesionEstudio:
        try:
            return MO.SesionEstudio(MO.preguntas_de(self.explicable(fuente), limite))
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None

    def sesion_asistida(self, circuito) -> MO.SesionAsistida:
        """«Aplica tú el paso» (§16.4): métodos de DC, así que solo redes DC lineales; lo demás
        (reactivos, no lineales) se rehúsa con el motivo del motor."""
        c = circuito if not isinstance(circuito, str) else self._circuito(circuito)
        try:
            return MO.SesionAsistida(c)
        except ValidationError:
            raise
        except Exception as e:  # noqa: BLE001 - el motor rehúsa el circuito: se dice por qué
            if type(e).__module__.startswith("academic_core"):
                raise ValidationError(f"el modo asistido es de DC lineal: {e}") from None
            raise

    def pista(self, fuente, nivel: int) -> dict:
        try:
            p = MO.pista(self.explicable(fuente), nivel)
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"nivel": p.nivel, "texto": p.texto, "penalizacion": str(p.penalizacion)}

    def factor_maestria(self, niveles) -> str:
        try:
            return str(MO.factor_maestria(niveles))
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None

    def que_pasaria_si(self, circuito, componente: str, factor=None, valor=None, observable: str = "OUT") -> dict:
        try:
            q = MO.que_pasaria_si(self._circuito(circuito), componente, factor, valor, observable)
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"texto": q.texto, "componente": q.componente, "observable": q.observable,
                "valor_nominal": str(q.valor_nominal), "valor_nuevo": str(q.valor_nuevo),
                "y_nominal": str(q.y_nominal), "y_nuevo": str(q.y_nuevo), "derivada": str(q.derivada),
                "sensibilidad_normalizada": str(q.sensibilidad_normalizada), "y_lineal": str(q.y_lineal),
                "error_lineal": str(q.error_lineal)}

    def propaga(self, circuito, cambios: dict) -> dict:
        """Reejecuta la resolución DC con valores cambiados y dice qué se propaga (§16.3)."""
        try:
            p = MO.propaga(self._circuito(circuito), cambios)
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"texto": p.texto, "cambios": [list(c) for c in p.cambios],
                "digest": p.explicable.digest}

    def propaga_calculo(self, productor, entradas: dict, cambios: dict) -> dict:
        """§16.3 para calculadoras y trazas E0: reejecuta ``productor(**entradas)`` con los
        ``cambios`` y dice qué resultados cambian (``modos.propaga_productor``)."""
        try:
            p = MO.propaga_productor(productor, entradas, cambios, self.explicable)
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"texto": p.texto, "cambios": [list(c) for c in p.cambios],
                "digest": p.explicable.digest, "verificada": p.explicable.verificada}

    def cambia_convencion(self, productor, entradas: dict, parametro: str, valor) -> dict:
        """Anexo C: «al cambiar una convención, el sistema recalcula y muestra la diferencia».
        Reejecuta el productor con ``parametro = valor`` (``modos.cambia_convencion``)."""
        try:
            p = MO.cambia_convencion(productor, entradas, parametro, valor, self.explicable)
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None
        return {"texto": p.texto, "cambios": [list(c) for c in p.cambios],
                "digest": p.explicable.digest, "verificada": p.explicable.verificada,
                "convenciones": [list(c) for c in p.explicable.convenciones]}

    def elementos_citados(self, fuente, paso: int, referencias, nudos) -> dict:
        """Componentes y nodos que cita el paso ``paso`` (1-based), para pintarlos en el esquema."""
        e = self.explicable(fuente)
        if isinstance(paso, bool) or not isinstance(paso, int) or not 1 <= paso <= len(e.pasos):
            raise ValidationError(f"paso entre 1 y {len(e.pasos)}")
        refs, nets = XP.elementos_citados(e.pasos[paso - 1], referencias, nudos)
        return {"componentes": list(refs), "nudos": list(nets)}

    def capas_del_paso(self, fuente, paso: int, referencias, nudos, tipos=None) -> dict:
        """Capas del paso ``paso`` (1-based) sobre el esquema (§16.3): roles de la capa L5
        (citado / anulado), texto de cada sustitución, nodos e hipótesis (capa L7)."""
        from academic_core.domain.circuits.tutor.esquema import capas_de_paso
        e = self.explicable(fuente)
        if isinstance(paso, bool) or not isinstance(paso, int) or not 1 <= paso <= len(e.pasos):
            raise ValidationError(f"paso entre 1 y {len(e.pasos)}")
        return capas_de_paso(e.pasos[paso - 1], referencias, nudos, tipos).como_dict()

    def desafio_error(self, fuente, semilla) -> MO.Desafio:
        try:
            return MO.desafio_error(self.explicable(fuente), semilla)
        except MO.ModoInvalido as e:
            raise ValidationError(str(e)) from None

    def compara_metodos(self, circuito, objetivo: str = "DC_OP") -> dict:
        c = MO.compara_metodos(self._circuito(circuito), objetivo)
        return {"texto": c.texto, "mas_corto": c.mas_corto, "elegido_por_el_motor": c.elegido_por_el_motor,
                "coinciden": c.coinciden,
                "filas": [{"metodo": f.metodo, "aplica": f.aplica, "coste": f.coste, "pasos": f.pasos,
                           "motivo": f.motivo, "sello": f.sello} for f in c.filas]}

    def _circuito(self, circuito):
        if isinstance(circuito, str):
            from academic_core.domain.circuits.circuits.spice import parse_spice
            try:
                return parse_spice(circuito)[0]
            except Exception as e:  # noqa: BLE001
                raise ValidationError(f"netlist ilegible: {e}") from None
        return circuito

    # -- discrepancias con la solución oficial (§16.6.4) -------------------------------------
    def discrepancia(self, oficial: str, motor: str, cifras_oficial: int | None = None) -> dict:
        from decimal import Decimal, InvalidOperation
        try:
            return HO.discrepancia(Decimal(oficial), Decimal(motor), cifras_oficial)
        except InvalidOperation:
            raise ValidationError("oficial y motor deben ser números") from None

    # -- cuaderno (§16.7) --------------------------------------------------------------------
    def crea_cuaderno(self, fuente, **kw) -> CU.Cuaderno:
        try:
            return CU.crea(self.explicable(fuente), **kw)
        except CU.CuadernoInvalido as e:
            raise ValidationError(str(e)) from None

    def guarda_cuaderno(self, student_id: str, cuaderno: CU.Cuaderno) -> dict:
        if self.repo is None:
            raise ValidationError("guarda_cuaderno() necesita el repositorio")
        if not isinstance(student_id, str) or not student_id.strip():
            raise ValidationError("student_id obligatorio")
        nuevo = self.repo.guarda_cuaderno(student_id, cuaderno.digest, cuaderno.titulo,
                                          json.dumps(_cuaderno_a_dict(cuaderno), ensure_ascii=False))
        return {"id": cuaderno.digest, "nuevo": nuevo}

    def cuadernos(self, student_id: str) -> list:
        if self.repo is None:
            raise ValidationError("cuadernos() necesita el repositorio")
        return self.repo.cuadernos(student_id)

    def carga_cuaderno(self, student_id: str, id_: str) -> CU.Cuaderno:
        if self.repo is None:
            raise ValidationError("carga_cuaderno() necesita el repositorio")
        t = self.repo.cuaderno(student_id, id_)
        if t is None:
            raise ValidationError(f"no hay cuaderno {id_!r} de este alumno")
        return _cuaderno_de_dict(json.loads(t))

    def borra_cuaderno(self, student_id: str, id_: str) -> bool:
        if self.repo is None:
            raise ValidationError("borra_cuaderno() necesita el repositorio")
        return self.repo.borra_cuaderno(student_id, id_)

    def exporta_cuaderno(self, cuaderno: CU.Cuaderno, formato: str = "md"):
        try:
            return CU.exporta(cuaderno, formato)
        except CU.CuadernoInvalido as e:
            raise ValidationError(str(e)) from None
