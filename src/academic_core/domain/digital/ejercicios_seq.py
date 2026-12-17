# SPDX-License-Identifier: MIT
"""DL-12 §15.3: el **enunciado** de un ejercicio secuencial ``digital-seq-exercise/1``.

Solo datos y validación (``cargar``), sin simular: es lo que el banco de preguntas general
(``domain/question_bank``) necesita para admitir el ejercicio. La **corrección** simula el
circuito con el motor de la capa de aplicación (``application/digital_ejercicios_seq``,
que reexporta todo lo de aquí); el dominio la recibe por
``domain.correction.registrar_corrector_secuencial`` y, si nadie la registra, da
``needs_review`` (falla cerrado).
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.ejercicios_seq.lista_no_vacia": "{k}: una lista no vacía de {v}",
    "dd.ejercicios_seq.entero_1": "{k}: un entero ≥ 1",
    "dd.ejercicios_seq.esperaba_objeto": "se esperaba un objeto",
    "dd.ejercicios_seq.esquema_desconocido_espera": "esquema {v} desconocido (se espera {esquema})",
    "dd.ejercicios_seq.claves_desconocidas": "claves desconocidas: {v}",
    "dd.ejercicios_seq.falta_id_texto_1": "falta el id (texto de 1 a 200 caracteres)",
    "dd.ejercicios_seq.enunciado_tiene_ser_texto": "el enunciado tiene que ser texto (máximo 20 000 caracteres)",
    "dd.ejercicios_seq.fsm_texto_maquina_estados": "fsm: el texto de la máquina de estados",
    "dd.ejercicios_seq.fsm": "fsm: {v}",
    "dd.ejercicios_seq.fsm_entradas_orden_alfabetico": "fsm: entradas en orden alfabético y ningún nombre «CLK»",
    "dd.ejercicios_seq.fsm_menos_salida": "fsm: al menos una salida",
    "dd.ejercicios_seq.restricciones_solo": "restricciones: solo {v}",
}
registrar(TEXTOS)

ESQUEMA = "digital-seq-exercise/1"
TIPOS_BIESTABLE = ("DFF", "TFF", "JKFF", "SRFF")
_CLAVES = {"esquema", "id", "enunciado", "fsm", "restricciones", "fuente", "bloque",
           "solucion"}
_CLAVES_R = {"biestables", "max_biestables", "max_puertas", "tipos"}


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_EXERCISE: {msg}"), msg)


def _sha(partes) -> str:
    return hashlib.sha256(json.dumps(partes, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RestriccionesSeq:
    biestables: tuple[str, ...] | None = None
    max_biestables: int | None = None
    max_puertas: int | None = None
    tipos: tuple[str, ...] | None = None


@dataclass(frozen=True)
class EjercicioSeq:
    id: str
    enunciado: str
    fsm_texto: str
    restricciones: RestriccionesSeq
    crudo: dict = field(compare=False, repr=False)
    entrega: str = "circuito"

    @property
    def fsm(self):
        from academic_core.domain.digital.seq.texto import desde_texto
        return desde_texto(self.fsm_texto)

    @property
    def digest(self) -> str:
        return _sha([ESQUEMA, self.id, self.fsm_texto, self.restricciones.__dict__])


@dataclass(frozen=True)
class CorreccionSeq:
    veredicto: str
    secuencia: tuple[str, ...] | None          # combinaciones de entrada del contraejemplo
    esperado: tuple[str, ...] | None           # salidas paso a paso según el enunciado
    dado: tuple[str, ...] | None               # … y según el circuito
    incumplimientos: tuple[str, ...]
    biestables: int
    puertas: int
    pistas: tuple[str, ...]
    mensaje: str
    digest: str
    ejercicio: str

    @property
    def funcion_correcta(self):
        return None if self.veredicto == "ilegible" else self.secuencia is None

    def a_dict(self) -> dict:
        return {"veredicto": self.veredicto, "funcion_correcta": self.funcion_correcta,
                "contraejemplo": None if self.secuencia is None else {
                    "secuencia": list(self.secuencia), "esperado": list(self.esperado),
                    "dado": list(self.dado)},
                "incumplimientos": list(self.incumplimientos),
                "medidas": {"biestables": self.biestables, "puertas": self.puertas},
                "pistas": list(self.pistas), "mensaje": self.mensaje,
                "digest": self.digest, "ejercicio": self.ejercicio}


def _lista(r, k, validos):
    v = r.get(k)
    if v is None:
        return None
    if not isinstance(v, (list, tuple)) or not v or any(t not in validos for t in v):
        raise _bad(_m("dd.ejercicios_seq.lista_no_vacia", k=_v(k), v=_v(', '.join(validos))))
    return tuple(sorted(set(v), key=validos.index))


def _entero(v, k):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise _bad(_m("dd.ejercicios_seq.entero_1", k=_v(k)))
    return v


def cargar(crudo: Mapping) -> EjercicioSeq:
    from academic_core.domain.digital.ejercicios import TIPOS_PUERTA
    from academic_core.domain.digital.seq.texto import a_texto, desde_texto
    if not isinstance(crudo, Mapping):
        raise _bad(_m("dd.ejercicios_seq.esperaba_objeto"))
    if crudo.get("esquema") != ESQUEMA:
        raise _bad(_m("dd.ejercicios_seq.esquema_desconocido_espera", v=_campo(crudo.get('esquema'), repr),
                      esquema=_v(ESQUEMA)))
    sobran = set(crudo) - _CLAVES
    if sobran:
        raise _bad(_m("dd.ejercicios_seq.claves_desconocidas", v=_v(', '.join(sorted(sobran)))))
    id_ = crudo.get("id")
    if not isinstance(id_, str) or not id_.strip() or len(id_) > 200:
        raise _bad(_m("dd.ejercicios_seq.falta_id_texto_1"))
    enunciado = crudo.get("enunciado", "")
    if not isinstance(enunciado, str) or len(enunciado) > 20_000:
        raise _bad(_m("dd.ejercicios_seq.enunciado_tiene_ser_texto"))
    if not isinstance(crudo.get("fsm"), str):
        raise _bad(_m("dd.ejercicios_seq.fsm_texto_maquina_estados"))
    try:
        m = desde_texto(crudo["fsm"])
    except ValidationError as e:
        raise _bad(_m("dd.ejercicios_seq.fsm", v=_v(str(e).split(': ', 1)[-1]))) from e
    if list(m.entradas) != sorted(m.entradas) or "CLK" in m.entradas or "CLK" in m.salidas:
        raise _bad(_m("dd.ejercicios_seq.fsm_entradas_orden_alfabetico"))
    if not m.salidas:
        raise _bad(_m("dd.ejercicios_seq.fsm_menos_salida"))
    r = crudo.get("restricciones", {}) or {}
    if not isinstance(r, Mapping) or set(r) - _CLAVES_R:
        raise _bad(_m("dd.ejercicios_seq.restricciones_solo", v=_v(', '.join(sorted(_CLAVES_R)))))
    restr = RestriccionesSeq(
        _lista(r, "biestables", TIPOS_BIESTABLE),
        None if r.get("max_biestables") is None else _entero(r["max_biestables"],
                                                             "max_biestables"),
        None if r.get("max_puertas") is None else _entero(r["max_puertas"], "max_puertas"),
        _lista(r, "tipos", TIPOS_PUERTA))
    return EjercicioSeq(id_.strip(), enunciado, a_texto(m), restr, dict(crudo))
