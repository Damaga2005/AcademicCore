# SPDX-License-Identifier: MIT
"""CI-14 (§16.8): preguntas frecuentes sobre una traza, con plantilla trazable.

Cada tipo de pregunta tiene una **plantilla** que apunta al paso y a la hipótesis implicados; la
respuesta lleva esas referencias (``paso``, ``hipotesis``), así que es **trazable**. Lo que no
encaja devuelve ``None`` y el llamador decide: el LLM restringido a la traza (§16.5, opcional) o
«no puedo responder con la información de esta resolución».

Tipos: ``por_que_metodo``, ``por_que_equivalente`` (p. ej. «¿por qué C es un cortocircuito?»),
``que_pasa_si`` (delegado a ``modos.que_pasaria_si`` por el llamador: aquí solo se reconoce y se
extraen componente y factor), ``es_valido_despreciar`` y ``por_que_hipotesis``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from academic_core.domain.circuits.tutor.explicable import Explicable

TIPOS = ("por_que_metodo", "por_que_equivalente", "que_pasa_si", "es_valido_despreciar",
         "por_que_hipotesis")
SIN_RESPUESTA = "No puedo responder con la información de esta resolución."


@dataclass(frozen=True)
class Respuesta:
    tipo: str
    texto: str
    paso: int | None = None
    hipotesis: str | None = None
    parametros: tuple = ()          # ((clave, valor), …) para los tipos delegados


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


_METODO_DE = {"nodos": "NODAL", "nodal": "NODAL", "mallas": "MALLAS", "mna": "MNA",
              "thevenin": "THEVENIN", "norton": "NORTON", "superposicion": "SUPERPOSICION",
              "millman": "MILLMAN", "serie": "SERIE_PARALELO", "paralelo": "SERIE_PARALELO"}


def clasifica(pregunta: str):
    """(tipo, parámetros) o ``None``. Determinista; reconoce las preguntas tipo de §16.8."""
    if not isinstance(pregunta, str) or not pregunta.strip() or len(pregunta) > 500:
        return None
    q = _norm(pregunta)
    m = re.search(r"que pasa(?:ria)? si\s+(?:el\s+|la\s+)?(\S+)\s+(?:cae|baja|sube|se duplica|se reduce|pasa|se hace|es|vale)"
                  r"(?:\s+a)?\s*(?:la\s+)?(mitad|doble|el doble|\S+)?", q)
    if m:
        comp = m.group(1).strip("?¿,.")
        factor = {"mitad": "0.5", "doble": "2", "el doble": "2"}.get(m.group(2) or "", None)
        if "duplica" in q:
            factor = "2"
        return "que_pasa_si", (("componente", comp), ("factor", factor or ""))
    if re.search(r"(es valido|se puede|puedo|vale la pena)\s+(despreciar|ignorar|omitir)", q) or \
            re.search(r"despreciar", q):
        mm = re.search(r"despreciar\s+(?:el\s+|la\s+|los\s+|las\s+)?(?:efecto\s+)?(\S+)", q)
        return "es_valido_despreciar", (("que", (mm.group(1) if mm else "").strip("?¿,.")),)
    if re.search(r"por que (usas|uso|elige|se elige|se usa|has elegido)\s+(el\s+)?(metodo\s+)?(de\s+)?"
                 r"(nodos|nodal|mallas|mna|thevenin|norton|superposicion|millman|serie|paralelo)", q) or \
            re.search(r"por que (este|ese) metodo", q):
        return "por_que_metodo", ()
    m = re.search(r"por que (?:el\s+|la\s+)?(\S+?)\s+(?:es|se (?:comporta|trata) como|actua como|queda)\s+"
                  r"(?:un\s+|una\s+)?(cortocircuito|circuito abierto|abierto|corto)", q)
    if m:
        return "por_que_equivalente", (("componente", m.group(1)), ("equivalente", m.group(2)))
    if re.search(r"por que (se )?(supone|asume|supones|asumes|hipotesis)", q):
        return "por_que_hipotesis", ()
    return None


def responde(e: Explicable, pregunta: str):
    """``Respuesta`` trazable o ``None`` si la pregunta no encaja con ninguna plantilla."""
    c = clasifica(pregunta)
    if c is None:
        return None
    tipo, params = c
    if tipo == "por_que_metodo":
        p = next((p for p in e.pasos if p.fase == "CHOOSE_METHOD"), None)
        if p is None:
            return Respuesta(tipo, f"{SIN_RESPUESTA} La traza no registra una elección de método.")
        citado = next((m for k, m in _METODO_DE.items() if re.search(rf"\b{k}\b", _norm(pregunta))), None)
        previo = (f"En esta resolución no se usó {citado}, sino {e.metodo}. "
                  if citado and citado != e.metodo else "")
        txt = previo + (f"Se usa {e.metodo} porque {p.motivo}." if p.motivo else f"Se usa {e.metodo}.")
        if p.motivo_no:
            txt += f" Los otros se descartan así: {p.motivo_no}."
        return Respuesta(tipo, txt, p.n)
    if tipo == "por_que_equivalente":
        d = dict(params)
        comp = d["componente"].upper()
        for p in e.pasos:
            blob = " ".join((p.regla, p.antes, p.despues, p.sustitucion, p.motivo)).lower()
            if comp.lower() in blob and re.search(r"cortocircuito|abierto|short|open", blob):
                why = p.motivo or p.regla
                return Respuesta(tipo, f"Según el paso {p.n}: {p.regla}. {why}.".replace("..", "."), p.n)
        return Respuesta(tipo, f"{SIN_RESPUESTA} Ningún paso trata a {comp} como cortocircuito o circuito abierto.")
    if tipo == "es_valido_despreciar":
        que = dict(params)["que"].lower()
        for h, est in _hipotesis(e):
            if que and que in h.lower():
                marca = {"CONFIRMADA": "Sí: la hipótesis se comprobó", "REFUTADA": "No: la hipótesis se refutó",
                         "SUPUESTA": "No está comprobado: la hipótesis solo se supuso"}[est]
                return Respuesta(tipo, f"{marca} («{h}»).", None, h)
        return Respuesta(tipo, f"{SIN_RESPUESTA} La traza no registra ninguna hipótesis sobre «{que or '…'}».")
    if tipo == "por_que_hipotesis":
        hs = _hipotesis(e)
        if not hs:
            return Respuesta(tipo, f"{SIN_RESPUESTA} La traza no declara hipótesis.")
        h, est = hs[0]
        paso = next((p for p in e.pasos if p.fase == "ASSUME"), None)
        why = f" Motivo: {paso.motivo}." if paso is not None and paso.motivo else ""
        return Respuesta(tipo, f"Se supone «{h}» [{est}].{why}", paso.n if paso else None, h)
    # que_pasa_si: se reconoce aquí y lo resuelve `modos.que_pasaria_si`
    return Respuesta(tipo, "Se calcula con la sensibilidad del motor (modo «qué pasaría si»).", None, None, params)


def _hipotesis(e: Explicable) -> list:
    out = list(e.hipotesis)
    for p in e.pasos:
        for h in p.hipotesis:
            if h not in out:
                out.append(h)
    return out
